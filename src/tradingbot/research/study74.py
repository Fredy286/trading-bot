"""Estudio 74 (pre-registro en docs/01, commit 9badaaf): ¿deja ganancia una operación de trading a largo plazo?

Se ponen 100 con multiplicador L, el saldo sube o baja con el precio y la operación se cierra sola si llega a 0. Con
los mismos precios diarios del Estudio 73 (hasta el 2026-10-25) y contando lo que cobran por mantenerla abierta:
1. operación suelta, comprada (o vendida) cualquier día y mantenida 1 semana, 1 mes, 3 meses o 1 año: cuántas ganan,
   cuántas quedan en 0, la de en medio y la ganancia media con su intervalo del 95 %;
2. una operación al mes durante un año: siempre comprar, o seguir una de dos reglas de tendencia.

Descriptivo, una sola corrida. No es una señal ni una recomendación de inversión.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..data.diarios import descargar
from . import study73
from .experiment import git_sha, jsonable, versiones

HASTA = study73.HASTA
SALIDA = Path("results/estudio74/resultado.json")
SEMILLA, REPETICIONES = 74, 2000
ACTIVOS = {s: x for s, x in study73.ACTIVOS.items() if x[1] != "informativo"}
MULTIPLICADORES = (1, 2, 5, 10, 20)
PLAZOS = {"1s": 7 / 365.25, "1m": 1 / 12, "3m": 1 / 4, "1a": 1.0}  # años
LADOS = {"comprar": 1.0, "vender": -1.0}
REGLAS = ("media_10_meses", "12_meses_atras")
# Parte del total de la posición (100 × L): por año al comprar, por año al vender, y abrir y cerrar (una vez).
COSTO_BAJO = {"acciones": (0.025, 0.025, 0.0002), "oro": (0.025, 0.025, 0.0002), "divisas": (0.003, 0.003, 0.0002),
              "cripto": (0.06, -0.06, 0.0004)}
IQ_OPTION = {"acciones": (0.160, 0.110, 0.0002), "oro": (0.121, 0.032, 0.0002), "divisas": (0.009, 0.010, 0.0002),
             "BTC-USD": (0.090, 0.070, 0.0004), "ETH-USD": (0.140, 0.110, 0.0004)}


def costos(simbolo: str) -> dict:
    """Los tres casos del pre-registro: {caso: {comprar, vender, abrir_y_cerrar}}."""
    grupo = ACTIVOS[simbolo][1]
    casos = {"costo_bajo": COSTO_BAJO[grupo], "iq_option": IQ_OPTION.get(simbolo) or IQ_OPTION[grupo],
             "sin_costos": (0.0, 0.0, 0.0)}
    return {caso: dict(zip(("comprar", "vender", "abrir_y_cerrar"), x)) for caso, x in casos.items()}


# ---------------------------------------------------------------------------------------------------- datos
def limpiar(df: pd.DataFrame, divisa: bool) -> pd.DataFrame:
    """La limpieza del Estudio 73, y el máximo: en divisas, el cierre; en el resto, nunca por debajo del cierre."""
    df, _ = study73.limpiar(df, divisa)
    df["h"] = df["c"] if divisa else df[["h", "c"]].max(axis=1)
    return df


# ------------------------------------------------------------------------------------------------ operaciones
def movimientos(df: pd.DataFrame, i: np.ndarray, j: np.ndarray, lado: str, por_ano: float):
    """De cada operación abierta al cierre `i` y cerrada al cierre `j`: el movimiento a favor (parte del precio de
    entrada, ya sin lo cobrado por mantenerla) en su peor momento de los días (i, j] y al cerrarla."""
    c, dias = df["c"].to_numpy(float), (df.index - df.index[0]).days.to_numpy(float)
    extremo, signo = df["l" if lado == "comprar" else "h"].to_numpy(float), LADOS[lado]

    def neto(precio, t, k):
        return signo * (precio[t] / c[i[k]] - 1) - por_ano * (dias[t] - dias[i[k]]) / 365.25

    peor = np.full(len(i), np.inf)
    for paso in range(1, int((j - i).max(initial=0)) + 1):
        k = np.flatnonzero(i + paso <= j)
        peor[k] = np.minimum(peor[k], neto(extremo, i[k] + paso, k))
    return peor, neto(c, j, np.arange(len(i)))


def quedan(peor: np.ndarray, final: np.ndarray, mult: int, abrir_y_cerrar: float) -> np.ndarray:
    """En qué quedan 100: 0 si en algún momento la pérdida llegó a 100; si no, 100 más L veces el movimiento neto."""
    cero = mult * (peor - abrir_y_cerrar) <= -1 + 1e-12
    return np.where(cero, 0.0, np.maximum(100 * (1 + mult * (final - abrir_y_cerrar)), 0.0))


def por_multiplicador(df: pd.DataFrame, i: np.ndarray, j: np.ndarray, lado: str, costo: dict) -> dict:
    """En qué quedan los 100 de cada operación con cada multiplicador. Comprar sin multiplicador es comprar al contado:
    no hay cobro por mantener."""
    por_ano = {mult: 0.0 if mult == 1 and lado == "comprar" else costo[lado] for mult in MULTIPLICADORES}
    mov = {x: movimientos(df, i, j, lado, x) for x in set(por_ano.values())}
    return {mult: quedan(*mov[x], mult, costo["abrir_y_cerrar"]) for mult, x in por_ano.items()}


# --------------------------------------------------------------------------------------------------- resumen
def intervalo(x: np.ndarray, bloque: int, semilla: int = SEMILLA) -> list[float]:
    """Intervalo del 95 % de la media de `x` (en orden de fecha): remuestreo circular en bloques seguidos."""
    n = len(x)
    b = min(max(int(bloque), 1), n)
    suma = np.r_[0.0, np.cumsum(np.r_[x, x])]
    ini = np.random.default_rng(semilla).integers(0, n, (REPETICIONES, int(np.ceil(n / b))))
    medias = (suma[ini + b] - suma[ini]).mean(axis=1) / b
    return [float(v) for v in np.quantile(medias, [0.025, 0.975])]


def veredicto(ganan: float, ic: list[float]) -> str:
    if ic[1] < 0:
        return "pierde"
    if ic[0] <= 0:
        return "sin demostrar"
    return "rentable" if ganan > 0.5 else "solo en promedio"


def resumen(q: np.ndarray, bloque: int) -> dict:
    """Cuántas ganan, cuántas quedan en 0, la de en medio y la ganancia media por cada 100 (y sin el 5 % mejor)."""
    ganan, ic = float(np.mean(q > 100)), intervalo(q - 100, bloque)
    resto = np.sort(q)[: len(q) - int(np.ceil(0.05 * len(q)))]
    return {"operaciones": int(len(q)), "ganan": ganan, "en_cero": float(np.mean(q == 0)),
            "mediana": float(np.median(q)), "ganancia_media": float(np.mean(q) - 100), "ic95": ic,
            "ganancia_media_sin_el_5_mejor": float(np.mean(resto) - 100), "veredicto": veredicto(ganan, ic)}


def sueltas(df: pd.DataFrame, costo: dict) -> dict:
    """Medida 1: {lado: {plazo: {multiplicador: resumen}}}, con todas las operaciones cuyo plazo cabe entero."""
    por_ano = len(df) / ((df.index[-1] - df.index[0]).days / 365.25)
    out = {}
    for lado in LADOS:
        out[lado] = {}
        for plazo, anos in PLAZOS.items():
            j = study73.ventas(df.index, plazo)
            i = np.flatnonzero(j >= 0)
            i = i[j[i] > i]  # sin un día de mercado dentro del plazo no hay operación
            bloque = int(round(por_ano * max(1.0, 2 * anos)))
            q = por_multiplicador(df, i, j[i], lado, costo)
            out[lado][plazo] = {mult: resumen(q[mult], bloque) for mult in MULTIPLICADORES}
    return out


# --------------------------------------------------------------------------------------- una operación al mes
def fines_de_mes(idx: pd.DatetimeIndex) -> np.ndarray:
    """Posición del último cierre de cada mes completo (el mes de HASTA no terminó y queda fuera)."""
    mes = idx.to_period("M")
    ultimo = np.flatnonzero(np.r_[mes[1:] != mes[:-1], True])
    return ultimo[mes[ultimo] < HASTA.to_period("M")]


def mensuales(df: pd.DataFrame, costo: dict) -> dict:
    """Medida 2: 100 nuevos al cierre de cada mes, hasta el cierre del siguiente. «Año» son 12 operaciones seguidas."""
    f = fines_de_mes(df.index)
    v = df["c"].to_numpy(float)[f]
    k = np.arange(12, len(v) - 1)
    i, j = f[k], f[k + 1]
    compra = {"siempre_comprar": np.ones(len(k), bool),
              "media_10_meses": np.array([v[x] > v[x - 9:x + 1].mean() for x in k]),
              "12_meses_atras": v[k] > v[k - 12]}
    out = {"meses": int(len(k)), "desde": f"{df.index[i[0]]:%Y-%m-%d}", "hasta": f"{df.index[j[-1]]:%Y-%m-%d}"}
    comprando, vendiendo = (por_multiplicador(df, i, j, lado, costo) for lado in LADOS)
    for regla, s in compra.items():
        out[regla] = {}
        for mult in MULTIPLICADORES:
            q = np.where(s, comprando[mult], vendiendo[mult])
            ano = np.convolve(q - 100, np.ones(12), "valid")
            out[regla][mult] = {**resumen(q, 12), "anos_con_ganancia": float(np.mean(ano > 0)),
                                "ano_de_en_medio": float(np.median(ano))}
    return out


# --------------------------------------------------------------------------------------------------- lecturas
def lecturas(act: dict) -> dict:
    """Las cinco lecturas mecánicas del pre-registro, sobre {símbolo: medidas} con el costo bajo."""
    grupo = {g: [s for s, (_, x) in ACTIVOS.items() if x == g] for g in ("acciones", "divisas")}

    def celda(s, lado="comprar", mult=10):
        return act[s]["costo_bajo"]["sueltas"][lado]["1a"][mult]

    bolsa = [s for s in grupo["acciones"] if celda(s, mult=1)["ic95"][0] > 0]
    divisas = [s for s in grupo["divisas"] if celda(s, mult=1)["ic95"][0] > 0]
    minoria = [s for s in ACTIVOS if celda(s)["ganan"] < 0.5]
    sin_probar = [s for s in ACTIVOS if celda(s)["ic95"][0] <= 0]
    bajar = [s for s in ACTIVOS if celda(s, "vender")["ic95"][0] > 0]
    reglas = [s for s in ACTIVOS if all(act[s]["costo_bajo"]["mensuales"][r][10]["ic95"][0] <= 0 for r in REGLAS)]
    return {"R1": {"se_cumple": len(bolsa) >= 4 and not divisas, "bolsas_con_ganancia": bolsa,
                   "divisas_con_ganancia": divisas},
            "R2": {"se_cumple": len(minoria) >= 9, "gana_menos_de_la_mitad": minoria},
            "R3": {"se_cumple": len(sin_probar) >= 8, "sin_ganancia_demostrada": sin_probar},
            "R4": {"se_cumple": not bajar, "apostar_a_que_baja_con_ganancia": bajar},
            "R5": {"se_cumple": len(reglas) >= 8, "ninguna_regla_con_ganancia": reglas}}


def medir(df: pd.DataFrame, simbolo: str) -> dict:
    df = limpiar(df[df.index <= HASTA], ACTIVOS[simbolo][1] == "divisas")
    return {"desde": f"{df.index[0]:%Y-%m-%d}", "hasta": f"{df.index[-1]:%Y-%m-%d}", "costos": costos(simbolo),
            **{caso: {"sueltas": sueltas(df, x), "mensuales": mensuales(df, x)}
               for caso, x in costos(simbolo).items()}}


def run(cargar=descargar, salida: Path | None = SALIDA, log=print) -> dict:
    act = {}
    for s, (nombre, grupo) in ACTIVOS.items():
        act[s] = {"nombre": nombre, "grupo": grupo, **medir(cargar(s, HASTA, maximo=True), s)}
        log(f"{nombre}: {act[s]['desde']} → {act[s]['hasta']}")
    rep = {"estudio": "Estudio 74 — ¿deja ganancia una operación de trading a largo plazo? (descriptivo)",
           "pre_registro": "9badaaf", "datos_hasta": f"{HASTA:%Y-%m-%d}", "activos": act, "lecturas": lecturas(act),
           "git_sha": git_sha(), "versiones": versiones()}
    if salida is not None:
        Path(salida).parent.mkdir(parents=True, exist_ok=True)
        Path(salida).write_text(json.dumps(jsonable(rep), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return rep
