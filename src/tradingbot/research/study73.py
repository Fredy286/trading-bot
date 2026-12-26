"""Estudio 73 (pre-registro en docs/01, commit 9d21f12): ¿es más predecible el largo plazo? Descriptivo, una sola corrida.

Con precios diarios hasta el 2026-10-25 (acciones de cinco países, oro, divisas y cripto):
1. qué porcentaje de las compras termina arriba según el plazo (del día siguiente a 20 años);
2. qué pasa con 100 (mediana, percentiles 10 y 90, peor caso; mayor caída y tiempo hasta recuperarla);
3. en qué porcentaje de las compras los 100 llegan a 0 con multiplicador (sin contar el costo de mantener: un mínimo);
4. si dos reglas conocidas (media de 10 meses; 12 meses atrás) aciertan el mes siguiente más que decir siempre «sube»;
5. cuántas apuestas hacen falta para comprobar a un predictor a corto y a largo plazo.

No es una señal ni una recomendación de inversión.
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from ..data.diarios import descargar
from .experiment import git_sha, jsonable, versiones

HASTA = pd.Timestamp("2026-10-25")  # incluido; lo posterior está reservado para las confirmaciones
SALIDA = Path("results/estudio73/resultado.json")
INFORMATIVO = Path("results/estudio73/informativo.json")
SEMILLA, REPETICIONES = 73, 1000
ACTIVOS = {"^GSPC": ("S&P 500", "acciones"), "^IXIC": ("Nasdaq Composite", "acciones"),
           "^N225": ("Nikkei 225 (Japón)", "acciones"), "^FTSE": ("FTSE 100 (Reino Unido)", "acciones"),
           "^GDAXI": ("DAX (Alemania)", "acciones"), "^SP500TR": ("S&P 500 con dividendos", "informativo"),
           "GC=F": ("Oro", "oro"), "EURUSD=X": ("EUR/USD", "divisas"), "GBPUSD=X": ("GBP/USD", "divisas"),
           "JPY=X": ("USD/JPY", "divisas"), "BTC-USD": ("Bitcoin", "cripto"), "ETH-USD": ("Ethereum", "cripto")}
# plazo: (salto de calendario, su duración media en días). «1d» es el cierre siguiente.
PLAZOS = {"1d": (None, None), "1s": (pd.DateOffset(weeks=1), 7.0), "1m": (pd.DateOffset(months=1), 365.25 / 12),
          "3m": (pd.DateOffset(months=3), 365.25 / 4), "1a": (pd.DateOffset(years=1), 365.25),
          "3a": (pd.DateOffset(years=3), 3 * 365.25), "5a": (pd.DateOffset(years=5), 5 * 365.25),
          "10a": (pd.DateOffset(years=10), 10 * 365.25), "20a": (pd.DateOffset(years=20), 20 * 365.25)}
CON_INTERVALO = {"1m": 1 / 12, "1a": 1, "5a": 5, "10a": 10}  # años
CABEN_MIN = 3
MULTIPLICADORES = (1, 2, 5, 10, 20, 50, 100)
PLAZOS_RUINA = ("1s", "1m", "1a")
COSTO_CAMBIO = 0.001
CORTO = {"p0": 0.5405, "p1": 0.576, "por_dia": 22_129 / 420}  # BTC 1 min (Estudio 20: 2025-09-01 → 2026-10-25)
LARGO_P1 = 0.80


# ---------------------------------------------------------------------------------------------------- datos
def limpiar(df: pd.DataFrame, divisa: bool) -> tuple[pd.DataFrame, dict]:
    """Sin filas vacías. En divisas, además, sin los cierres que se alejan más de 10 % de sus dos vecinos hacia el mismo
    lado, y con el cierre en lugar del mínimo. En el resto, un mínimo que falte o sea ≤ 0 se cambia por el cierre."""
    n = len(df)
    df = df[df["c"].notna()].copy()
    cuenta = {"filas": n, "sin_cierre": n - len(df), "cierres_erroneos": 0, "minimos_cambiados": 0}
    if divisa:
        c = df["c"]
        a, b = c / c.shift(1) - 1, c / c.shift(-1) - 1
        malo = ((a > 0.10) & (b > 0.10)) | ((a < -0.10) & (b < -0.10))
        cuenta["cierres_erroneos"] = int(malo.sum())
        df = df[~malo]
        df["l"] = df["c"]
    else:
        malo = ~(df["l"] > 0)
        cuenta["minimos_cambiados"] = int(malo.sum())
        df.loc[malo, "l"] = df.loc[malo, "c"]
        df["l"] = df[["l", "c"]].min(axis=1)
    return df, cuenta


def ventas(idx: pd.DatetimeIndex, plazo: str) -> np.ndarray:
    """Posición de la venta de cada compra (el último cierre hasta la fecha del plazo); −1 si el plazo no cabe entero."""
    salto = PLAZOS[plazo][0]
    if salto is None:
        return np.r_[np.arange(1, len(idx)), -1]
    fecha = idx + salto
    j = idx.searchsorted(fecha, side="right") - 1
    return np.where(fecha <= idx[-1], j, -1)


def caben(idx: pd.DatetimeIndex, plazo: str) -> int:
    """Cuántas veces seguidas cabe el plazo en la historia: los periodos que de verdad son distintos."""
    dias = PLAZOS[plazo][1]
    return len(idx) - 1 if dias is None else int((idx[-1] - idx[0]).days / dias)


# --------------------------------------------------------------------------------------------- medidas 1 y 2
def intervalo(c: np.ndarray, por_ano: int, anos: float, rng) -> list[float]:
    """Intervalo del 95 % del porcentaje que termina arriba: remuestreo circular en bloques de un año."""
    r = np.diff(np.log(c))
    h, n = max(int(round(por_ano * anos)), 1), len(r)
    pct = np.empty(REPETICIONES)
    for k in range(REPETICIONES):
        ini = rng.integers(0, n, int(np.ceil(n / por_ano)))
        s = np.r_[0.0, np.cumsum(r[((ini[:, None] + np.arange(por_ano)) % n).ravel()[:n]])]
        pct[k] = np.mean(s[h:] > s[:-h])
    return [float(x) for x in np.quantile(pct, [0.025, 0.975])]


def por_plazo(df: pd.DataFrame, semilla: int = SEMILLA) -> dict:
    """Medidas 1 y 2: por plazo, porcentaje que termina arriba y en qué se convierten 100."""
    c, idx, out = df["c"].to_numpy(float), df.index, {}
    por_ano = int(round(len(c) / ((idx[-1] - idx[0]).days / 365.25)))
    for plazo in PLAZOS:
        k = caben(idx, plazo)
        if k < CABEN_MIN:
            continue
        j = ventas(idx, plazo)
        i = np.flatnonzero(j >= 0)
        r = 100 * c[j[i]] / c[i]
        peor = int(np.argmin(r))
        ic = (intervalo(c, por_ano, CON_INTERVALO[plazo], np.random.default_rng(semilla))
              if plazo in CON_INTERVALO else None)
        out[plazo] = {"arriba": float(np.mean(c[j[i]] > c[i])), "ic95": ic, "compras": int(len(i)), "caben": k,
                      "mediana": float(np.median(r)), "p10": float(np.quantile(r, 0.1)),
                      "p90": float(np.quantile(r, 0.9)), "peor": float(r[peor]),
                      "fecha_peor": f"{idx[i[peor]]:%Y-%m-%d}"}
    return out


def caida(c: pd.Series) -> dict:
    """Mayor caída desde un máximo y el tiempo más largo desde un máximo hasta volver a alcanzarlo."""
    maximo = c.cummax()
    d = c / maximo - 1
    en_maximo = c.index[c.to_numpy() >= maximo.to_numpy()]
    finales = en_maximo[1:].append(pd.DatetimeIndex([c.index[-1]]))
    espera = (finales - en_maximo).days.to_numpy()
    k = int(np.argmax(espera))
    return {"mayor_caida": float(d.min()), "fecha_fondo": f"{d.idxmin():%Y-%m-%d}",
            "anos_hasta_recuperar": float(espera[k] / 365.25), "desde": f"{en_maximo[k]:%Y-%m-%d}",
            "hasta": f"{finales[k]:%Y-%m-%d}", "recuperado": bool(finales[k] in en_maximo)}


# -------------------------------------------------------------------------------------------------- medida 3
def minimo_despues(l: np.ndarray, j: np.ndarray) -> np.ndarray:
    """Mínimo de `l` en (i, j[i]] de cada compra i; NaN si su plazo no cabe. `j` nunca retrocede mientras cabe."""
    out, cola, hasta = np.full(len(l), np.nan), deque(), 0
    for i in np.flatnonzero(j >= 0):
        while hasta < j[i]:
            hasta += 1
            while cola and l[cola[-1]] >= l[hasta]:
                cola.pop()
            cola.append(hasta)
        while cola and cola[0] <= i:
            cola.popleft()
        out[i] = l[cola[0]] if cola else np.inf  # ningún día de mercado dentro del plazo: no pudo caer
    return out


def quedan_en_cero(df: pd.DataFrame) -> dict:
    """Medida 3: porcentaje de compras cuyos 100 llegan a 0 con cada multiplicador (el precio cae 1/L o más)."""
    c, l, out = df["c"].to_numpy(float), df["l"].to_numpy(float), {m: {} for m in MULTIPLICADORES}
    for plazo in PLAZOS_RUINA:
        if caben(df.index, plazo) < CABEN_MIN:
            continue
        m = minimo_despues(l, ventas(df.index, plazo))
        ok = ~np.isnan(m)
        queda = m[ok] / c[ok]
        for mult in MULTIPLICADORES:
            out[mult][plazo] = float(np.mean(queda <= 1 - 1 / mult + 1e-12))
    return out


# -------------------------------------------------------------------------------------------------- medida 4
def cierres_de_mes(c: pd.Series, hasta: pd.Timestamp = HASTA) -> pd.Series:
    """Último cierre de cada mes completo (el mes de `hasta` no terminó y queda fuera)."""
    m = c.groupby(c.index.to_period("M")).last()
    return m[m.index < hasta.to_period("M")]


def _capital(m: np.ndarray, dentro: np.ndarray) -> dict:
    """Capital de estar en el activo solo los meses `dentro` (entre m[k] y m[k+1]); 0,1 % por entrar o salir."""
    cambio = np.abs(np.diff(np.r_[0, dentro.astype(int)]))
    x = np.cumprod(np.where(dentro, m[1:] / m[:-1], 1.0) * (1 - COSTO_CAMBIO * cambio))
    curva = np.r_[1.0, x]
    return {"anual": float(x[-1] ** (12 / len(x)) - 1), "cien_se_vuelven": float(100 * x[-1]),
            "mayor_caida": float(np.min(curva / np.maximum.accumulate(curva) - 1)), "cambios": int(cambio.sum())}


def reglas(m: pd.Series) -> dict:
    """Medida 4. La señal del mes k usa cierres hasta k y se juzga con k + 1; las tres, en los mismos meses."""
    v = m.to_numpy(float)
    k = np.arange(12, len(v) - 1)
    sma = np.array([v[i] > v[i - 9:i + 1].mean() for i in k])
    mom = v[k] > v[k - 12]
    sube = v[k + 1] > v[k]
    tramo = v[12:]
    siempre = np.ones(len(k), bool)
    out = {"meses": int(len(k)), "desde": str(m.index[12]), "hasta": str(m.index[-1])}
    for nombre, s in (("siempre_sube", siempre), ("media_10_meses", sma), ("12_meses_atras", mom)):
        out[nombre] = {"acierto": float(np.mean(s == sube)), "meses_dentro": float(np.mean(s)), **_capital(tramo, s)}
    return out


# -------------------------------------------------------------------------------------------------- medida 5
def apuestas_necesarias(p0: float, p1: float, confianza: float = 0.95, potencia: float = 0.80) -> int:
    """Apuestas independientes para demostrar que se acierta p1 y no p0 (una cola, aproximación normal)."""
    a, b = norm.ppf(confianza), norm.ppf(potencia)
    return int(np.ceil(((a * np.sqrt(p0 * (1 - p0)) + b * np.sqrt(p1 * (1 - p1))) / (p1 - p0)) ** 2))


# --------------------------------------------------------------------------------------------------- lecturas
def lecturas(act: dict) -> dict:
    """Las cuatro lecturas mecánicas del pre-registro, sobre {símbolo: medidas}."""
    grupo = {g: [s for s, (_, x) in ACTIVOS.items() if x == g] for g in ("acciones", "divisas", "oro", "cripto")}
    crecen = [s for s in grupo["acciones"]
              if all(act[s]["plazos"][a]["arriba"] < act[s]["plazos"][b]["arriba"]
                     for a, b in (("1d", "1m"), ("1m", "1a"), ("1a", "10a")))]
    en_medio = [s for s in grupo["divisas"] if 0.35 <= act[s]["plazos"]["1a"]["arriba"] <= 0.65]
    btc, sp = act["BTC-USD"]["en_cero"][10]["1a"], act["^GSPC"]["en_cero"][20]["1a"]
    otros = grupo["acciones"] + grupo["oro"] + grupo["cripto"]
    no_mejoran = [s for s in otros if max(act[s]["reglas"][r]["acierto"] for r in ("media_10_meses", "12_meses_atras"))
                  <= act[s]["reglas"]["siempre_sube"]["acierto"]]
    return {"L1": {"se_cumple": len(crecen) >= 4, "crecen": crecen},
            "L2": {"se_cumple": len(en_medio) == len(grupo["divisas"]), "entre_35_y_65": en_medio},
            "L3": {"se_cumple": btc > 0.5 and sp > 0.5, "BTC x10 a 1 año": btc, "S&P 500 x20 a 1 año": sp},
            "L4": {"se_cumple": len(no_mejoran) >= 6, "ninguna_regla_mejora": no_mejoran, "de": len(otros)}}


# ------------------------------------------------------------- informativo (añadido después de ver las cifras)
def acertar_y_perder(df: pd.DataFrame) -> dict:
    """De las compras que un año después estaban arriba, porcentaje que antes había dejado los 100 en 0."""
    c, l = df["c"].to_numpy(float), df["l"].to_numpy(float)
    j = ventas(df.index, "1a")
    m = minimo_despues(l, j)
    i = np.flatnonzero(j >= 0)
    i = i[c[j[i]] > c[i]]
    return {mult: float(np.mean(m[i] / c[i] <= 1 - 1 / mult + 1e-12)) for mult in MULTIPLICADORES}


def ultimo_ano(df: pd.DataFrame) -> dict:
    """Los 100 puestos el último día que ya cumple un año entero: en qué quedan, o qué día llegan a 0."""
    j = ventas(df.index, "1a")
    i = int(np.flatnonzero(j >= 0)[-1])
    c, tramo = df["c"].iloc[i], df["l"].iloc[i + 1:j[i] + 1]
    out = {"compra": f"{df.index[i]:%Y-%m-%d}", "venta": f"{df.index[j[i]]:%Y-%m-%d}"}
    for mult in MULTIPLICADORES:
        cero = tramo[tramo <= c * (1 - 1 / mult + 1e-12)]
        out[mult] = ({"quedan": 0.0, "llega_a_0": f"{cero.index[0]:%Y-%m-%d}"} if len(cero) else
                     {"quedan": float(max(100 * (1 + mult * (df["c"].iloc[j[i]] / c - 1)), 0)), "llega_a_0": None})
    return out


def informativo(cargar=descargar, salida: Path | None = INFORMATIVO) -> dict:
    rep = {"nota": "añadido el 2026-12-26, después de ver el resultado: no decide nada; sin contar costos", "activos": {}}
    for s, (nombre, grupo) in ACTIVOS.items():
        df, _ = limpiar(cargar(s, HASTA), grupo == "divisas")
        rep["activos"][s] = {"nombre": nombre, "arriba_al_ano_pero_antes_en_0": acertar_y_perder(df),
                             "ultimo_ano_completo": ultimo_ano(df)}
    if salida is not None:
        Path(salida).write_text(json.dumps(jsonable(rep), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return rep


def medir(df: pd.DataFrame, divisa: bool) -> dict:
    df, cuenta = limpiar(df[df.index <= HASTA], divisa)
    return {"desde": f"{df.index[0]:%Y-%m-%d}", "hasta": f"{df.index[-1]:%Y-%m-%d}", "limpieza": cuenta,
            "plazos": por_plazo(df), "caida": caida(df["c"]), "en_cero": quedan_en_cero(df),
            "reglas": reglas(cierres_de_mes(df["c"]))}


def run(cargar=descargar, salida: Path | None = SALIDA, log=print) -> dict:
    act = {}
    for s, (nombre, grupo) in ACTIVOS.items():
        act[s] = {"nombre": nombre, "grupo": grupo, **medir(cargar(s, HASTA), grupo == "divisas")}
        log(f"{nombre}: {act[s]['desde']} → {act[s]['hasta']}")
    p0 = act["^GSPC"]["plazos"]["1a"]["arriba"]
    n_corto, n_largo = apuestas_necesarias(CORTO["p0"], CORTO["p1"]), apuestas_necesarias(p0, LARGO_P1)
    rep = {"estudio": "Estudio 73 — ¿es más predecible el largo plazo? (descriptivo)", "pre_registro": "9d21f12",
           "datos_hasta": f"{HASTA:%Y-%m-%d}", "activos": act, "lecturas": lecturas(act),
           "comprobar_un_predictor": {
               "corto": {**CORTO, "apuestas": n_corto, "dias": n_corto / CORTO["por_dia"]},
               "largo": {"p0": p0, "p1": LARGO_P1, "apuestas": n_largo, "anos": n_largo}},
           "git_sha": git_sha(), "versiones": versiones()}
    if salida is not None:
        Path(salida).parent.mkdir(parents=True, exist_ok=True)
        Path(salida).write_text(json.dumps(jsonable(rep), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return rep
