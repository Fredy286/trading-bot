"""Estudio 43 (pre-registro del 2026-10-30, docs/01): confirmación de las señales de alta confianza de BTC 1 min
(las del Estudio 21: modelo congelado H16b, EV ≥ 0,02 al 85 %, p ≥ 0,60) juzgadas con el precio compuesto del
Estudio 41: promedio simple de los cierres de 1 min de BTC/USDT al contado de Binance, Bybit y OKX.

Criterios (todos, α = 0,05): 1) ≥ 300 operaciones; 2) binomial unilateral p < 0,05 frente a 54,05 %; 3) Wilson 95 %
> 54,05 %. Evaluación única desde el 2027-01-19; con menos de 300 operaciones se espera (máximo 6 meses desde el inicio
de la muestra: la última vela posible es la del 2027-04-26).

Detalles fijados en la nota de procedimiento del 2026-12-16 (docs/01, al final del pre-registro del Estudio 43),
escrita antes de este código y sin abrir el registro, y en su precisión del 2026-12-25 (revisión independiente,
también antes de ver datos):
- señales = las del evaluador del 21 (`confirmacion_btc`: mismo modelo, regla, marca `umbral_060`; filas sin resultado
  del registro fuera y contadas en `sin_resultado`), sin cortar en el 2027-01-18 para poder ampliar;
- fin de la muestra contando OPERACIONES, como el criterio 1: señales con resultado en el registro y con precio
  compuesto en t y en t + 1 (solo se mira si el precio existe, nunca si ganan); ampliación de día en día, solo con días
  ya registrados, hasta 300; tope en la vela del 2027-04-26 (antes, la del 2027-07-18: precisión del 2026-12-25);
- compuesto y resultado con `study41.composite` y `study41.outcome`; fuentes: archivos diarios de Binance y Bybit, API
  de OKX (las mismas del registro del blitz);
- un día sin datos de una bolsa: se espera (código 3) hasta 14 días después de terminado; luego se pide 2 veces más con
  pausa y, si sigue sin datos, sus operaciones quedan sin compuesto y el informe lo lista. Si a una bolsa le faltan más
  de 3 días, lo más probable es que la fuente cambió: se espera (3) con ::error:: y no se escribe nada. Un fallo de red
  (no un 404) también espera (código 3, enmienda del 2026-12-16): nunca se escribe nada con descargas a medias.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import requests

from ..data.binance import ARCHIVO_CORTADO
from .confirmacion_btc import COLS, MODELO, p060
from .dias_perdidos import PLAZO_DIAS, archivos, aviso_faltantes, perdidos_en, presentes
from .experiment import git_sha, jsonable
from .metrics import binom_pvalue_greater, wilson
from .sin_evaluar import SinEvaluar
from .study41 import composite, outcome

REGISTRO = Path("results/registro/btc")
SALIDA = Path("results/estudio43/confirmacion.json")
CACHE = Path("data/processed/estudio43")
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN_BASE = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: velas hasta el 2027-01-18
FIN_MAX = pd.Timestamp("2027-04-27", tz="UTC")  # exclusivo: 6 meses desde el inicio, última vela la del 2027-04-26
DIA = pd.Timedelta(days=1)
PAGO = 0.85
EQ = 1 / (1 + PAGO)  # 54,05 %
ALFA = 0.05
MARGEN = 0.02
MIN_OPS = 300
VENUES = ("binance", "bybit", "okx")
RESULTADOS = ("gana", "pierde", "empate")
PAUSAS_REINTENTO = (10.0, 30.0)  # segundos: un día viejo sin datos se pide 2 veces más, tras estas pausas
# Fallo de red pasajero o descarga a medias: «una respuesta que no sea 404» de la enmienda del punto 5 (2026-12-16).
# Revisión final del 2026-12-25 (docs/04, ítem 74): también un zip de Binance cortado o dañado
# (`data.binance.ARCHIVO_CORTADO`) y un gzip de Bybit cortado (EOFError); antes daban error (1).
ERRORES_RED = (RuntimeError, ConnectionError, OSError, requests.RequestException, EOFError) + ARCHIVO_CORTADO
MAX_DIAS_SIN_DATOS = 3  # con más días sin datos en una bolsa, la fuente probablemente cambió: se espera con ::error::
NOMBRE = "Estudio 43 — señales de BTC 1 min con p ≥ 0,60 juzgadas con el promedio de Binance, Bybit y OKX"


def cargar(registro: Path = REGISTRO) -> pd.DataFrame:
    """Señales del 21 (modelo congelado, EV ≥ 0,02, marca p ≥ 0,60) con vela ≥ INICIO, sin cortar al final."""
    rows = []
    for f in archivos(registro):  # sin los días declarados perdidos
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rows.append({k: r.get(k) for k in COLS})
    df = pd.DataFrame(rows, columns=COLS)
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    if df.empty:
        return df
    df = df[(df["vela"] >= INICIO) & (df["modelo"] == MODELO)]
    df = df[df["ev85"].astype(float) >= MARGEN - 1e-9]
    df = df.drop_duplicates("vela").sort_values("vela").reset_index(drop=True)
    return df[p060(df)].reset_index(drop=True)


def fin_de_muestra(df: pd.DataFrame, registrados: set[str], contar: Callable[[pd.Series], int]
                   ) -> tuple[pd.Timestamp | None, str, int]:
    """Fin (exclusivo) de la muestra: «base» si con las velas hasta el 2027-01-18 hay MIN_OPS operaciones; si no, se
    suman días enteros ya registrados (o declarados perdidos), de uno en uno, hasta llegar a MIN_OPS («ampliada») o al
    tope, la vela del 2027-04-26 («tope»). Solo entran señales con resultado en el registro; `contar(velas)` dice
    cuántas de esas velas son operaciones (en `run`: las que tienen precio compuesto en t y en t + 1). Nunca se mira si
    ganan.

    Devuelve (fin, motivo, operaciones contadas); fin = None si antes de llegar aparece un día sin registrar (el motivo
    lo nombra) y el conteo es el de hasta ese día."""
    con = df[df["resultado"].isin(RESULTADOS)] if not df.empty else df
    t = con["vela"] if not con.empty else pd.Series([], dtype="datetime64[ns, UTC]")
    n = contar(t[t < FIN_BASE])
    if n >= MIN_OPS:
        return FIN_BASE, "base", n
    fin = FIN_BASE
    while fin < FIN_MAX:
        if f"{fin:%Y-%m-%d}" not in registrados:
            return None, f"el {fin:%Y-%m-%d} aún no está registrado", n
        n += contar(t[(t >= fin) & (t < fin + DIA)])
        fin = fin + DIA
        if n >= MIN_OPS:
            return fin, "ampliada", n
    return FIN_MAX, "tope", n


def dias_faltantes(fin: pd.Timestamp, registro: Path = REGISTRO) -> list[str]:
    have = presentes(Path(registro))
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, fin, freq="D", inclusive="left")
            if f"{d:%Y-%m-%d}" not in have]


# ------------------------------------------------------------------------------------------------ precios
def cargador_real(venue: str, dia: pd.Timestamp) -> pd.Series:
    """Cierres de 1 min de BTC/USDT de `venue` en el día UTC `dia` (índice = apertura de la vela). FileNotFoundError si
    la fuente aún no lo publica (OKX: si no devuelve ninguna vela)."""
    from ..live import registro as reg
    from ..live.anticipada import download_daily

    d1 = dia + pd.Timedelta(days=1)
    if venue == "binance":
        return download_daily("1m", f"{dia:%Y-%m-%d}", f"{d1:%Y-%m-%d}", CACHE / "binance", "BTCUSDT")["c"]
    if venue == "bybit":
        return reg.bybit_closes(dia, CACHE, "BTCUSDT")
    if venue == "okx":
        s = reg.okx_closes(dia, d1, "BTCUSDT")
        if s.empty:
            raise FileNotFoundError(f"OKX no devolvió velas del {dia:%Y-%m-%d}")
        return s
    raise ValueError(venue)


def _dormir(segundos: float) -> None:
    """Pausa entre pedidos de un día sin datos (las pruebas la reemplazan: nunca duermen de verdad)."""
    time.sleep(segundos)


def _dia(v: str, d: pd.Timestamp, hoy: pd.Timestamp, cargador: Callable) -> pd.Series | None:
    """Cierres de la bolsa `v` en el día `d`, recortados a sus 1 440 minutos, o None si no hay datos.

    Día sin publicar (404, u OKX sin velas): si terminó hace menos de 14 días, `SinEvaluar` (se espera). Si es más
    viejo, se pide 2 veces más, con las pausas de PAUSAS_REINTENTO, antes de darlo por perdido (precisión del
    2026-12-25). Un fallo de red también espera (`SinEvaluar`, 3, con ::error::)."""
    for intento in range(1 + len(PAUSAS_REINTENTO)):
        if intento:
            _dormir(PAUSAS_REINTENTO[intento - 1])
        try:
            s = cargador(v, d)
        except FileNotFoundError as exc:
            if hoy < d + pd.Timedelta(days=1 + PLAZO_DIAS):
                raise SinEvaluar(f"Estudio 43: {v} aún no tiene el {d:%Y-%m-%d} ({exc}); se espera hasta "
                                 f"{PLAZO_DIAS} días después de terminado. No se evaluó.") from exc
            continue  # día viejo: se vuelve a pedir tras una pausa
        except ERRORES_RED as exc:
            # fallo de red pasajero: se espera y la cola repite (enmienda de la nota, 2026-12-16, punto 5)
            raise SinEvaluar(f"::error::Estudio 43: falló la descarga de {v} del {d:%Y-%m-%d} "
                             f"({type(exc).__name__}: {exc}); no se evaluó, la cola lo repite.") from exc
        s = s[(s.index >= d) & (s.index < d + pd.Timedelta(days=1))]
        return s.astype(float)
    return None


def cierres(dias: list[pd.Timestamp], hoy: pd.Timestamp, cargador: Callable = cargador_real, memo: dict | None = None
            ) -> tuple[dict[str, pd.Series], dict[str, list[str]]]:
    """Cierres por bolsa de los `dias` y, por bolsa, los días sin datos (nota de procedimiento, punto 5, y precisión del
    2026-12-25; ver `_dia`). `memo` guarda lo ya pedido en la corrida, (bolsa, 'AAAA-MM-DD') → serie o None: cada bolsa
    y día se pide una sola vez. Si a una bolsa se le juntan más de MAX_DIAS_SIN_DATOS días sin datos en la corrida, la
    fuente probablemente cambió: `SinEvaluar` con ::error:: en ese momento, sin pedir nada más."""
    memo = {} if memo is None else memo
    for v in VENUES:
        for d in dias:
            clave = (v, f"{d:%Y-%m-%d}")
            if clave in memo:  # ya pedido en esta corrida: no se baja dos veces
                continue
            memo[clave] = _dia(v, d, hoy, cargador)
            if memo[clave] is None:
                sin_v = sorted(k for (b, k), s in memo.items() if b == v and s is None)
                if len(sin_v) > MAX_DIAS_SIN_DATOS:
                    raise SinEvaluar(
                        f"::error::Estudio 43: a {v} le faltan {len(sin_v)} días de la muestra ({', '.join(sin_v)}), "
                        f"más de {MAX_DIAS_SIN_DATOS}, aun pidiendo cada uno {1 + len(PAUSAS_REINTENTO)} veces: lo más "
                        "probable es que la fuente cambió (dirección o formato). No se evaluó ni se escribió nada; se "
                        "espera hasta que se revise y se anote en el registro de errores (docs/04).")
    out, sin = {}, {}
    for v in VENUES:
        claves = [(v, f"{d:%Y-%m-%d}") for d in dias]
        parts = [memo[k] for k in claves if memo[k] is not None]
        sin[v] = [k for _, k in claves if memo[(v, k)] is None]
        x = pd.concat(parts).sort_index() if parts else pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))
        out[v] = x[~x.index.duplicated(keep="last")]
    return out, sin


def dias_necesarios(velas: pd.Series) -> list[pd.Timestamp]:
    t = pd.DatetimeIndex(velas)
    return sorted(set(t.normalize()) | set((t + pd.Timedelta(minutes=1)).normalize()))


def con_compuesto(velas: pd.Series, closes: dict[str, pd.Series]) -> np.ndarray:
    """Velas con precio compuesto en t y en t + 1 (`study41.outcome` sobre `study41.composite` no es NaN): las que el
    criterio 1 cuenta como operación. Solo mira si el precio existe, nunca si la señal gana."""
    return ~np.isnan(outcome(composite({v: closes[v] for v in VENUES}), pd.DatetimeIndex(velas)))


def _operaciones(velas: pd.Series, hoy: pd.Timestamp, cargador: Callable, memo: dict) -> int:
    """Cuántas de las `velas` (señales con resultado) son operaciones; baja lo que falte (una vez por bolsa y día)."""
    if velas.empty:
        return 0
    closes, _ = cierres(dias_necesarios(velas), hoy, cargador, memo)
    return int(con_compuesto(velas, closes).sum())


# ------------------------------------------------------------------------------------------------ evaluación
def _medir(lado: np.ndarray, res: np.ndarray) -> dict:
    """Como `study37.evaluate`: operaciones = con resultado (empates incluidos); acierto sin empates."""
    r = lado * res
    m = ~np.isnan(r)
    r = r[m]
    n, w = int((r != 0).sum()), int((r > 0).sum())
    pnl = np.where(r == 0, 0.0, np.where(r > 0, PAGO, -1.0))
    return {"operaciones": int(m.sum()), "sin_empate": n, "aciertos": w, "empates": int(m.sum()) - n,
            "acierto": w / n if n else None, "ev_pago_85": float(pnl.mean()) if len(pnl) else None}


def evaluar(df: pd.DataFrame, closes: dict[str, pd.Series]) -> dict:
    """`df`: señales de la muestra (ya recortada). Cuenta aparte las filas sin resultado en el registro."""
    sin_res = int((~df["resultado"].isin(RESULTADOS)).sum()) if not df.empty else 0
    d = df[df["resultado"].isin(RESULTADOS)].reset_index(drop=True) if not df.empty else df
    idx = pd.DatetimeIndex(d["vela"]) if not d.empty else pd.DatetimeIndex([], tz="UTC")
    lado = np.where(d["lado"] == "CALL", 1.0, -1.0) if not d.empty else np.array([])
    comp = composite({v: closes[v] for v in VENUES})
    rc = outcome(comp, idx)
    out = _medir(lado, rc)
    out.update({"senales": int(len(d)), "sin_resultado": sin_res, "sin_compuesto": int(np.isnan(rc).sum())})
    n, w = out["sin_empate"], out["aciertos"]
    if not n:
        out.update({"wilson95": [None, None], "p_binomial": None,
                    "criterios": {"min_300": out["operaciones"] >= MIN_OPS, "binomial_p_menor_005": False,
                                  "wilson_mayor_equilibrio": False}, "pasa": False})
    else:
        lo, hi = wilson(w, n)
        p = binom_pvalue_greater(w, n, EQ)
        crit = {"min_300": out["operaciones"] >= MIN_OPS, "binomial_p_menor_005": bool(p < ALFA),
                "wilson_mayor_equilibrio": bool(lo > EQ)}
        out.update({"wilson95": [float(lo), float(hi)], "p_binomial": float(p), "criterios": crit,
                    "pasa": all(crit.values())})
    out["informativo"] = informativo(d, lado, closes, rc)
    return out


def informativo(d: pd.DataFrame, lado: np.ndarray, closes: dict[str, pd.Series], rc: np.ndarray) -> dict:
    """No decide."""
    if d.empty:
        return {}
    idx = pd.DatetimeIndex(d["vela"])
    res = {v: outcome(closes[v], idx) for v in VENUES}
    out = {"por_bolsa": {v: _medir(lado, res[v]) for v in VENUES}}
    reg = np.where(d["resultado"] == "gana", 1.0, np.where(d["resultado"] == "pierde", -1.0, 0.0)) * lado
    rb = res["binance"]
    ok = ~np.isnan(rb)
    out["registro_igual_binance_1m"] = float((reg[ok] == rb[ok]).mean()) if ok.any() else None
    both = ~np.isnan(rb) & ~np.isnan(rc) & (rb != 0) & (rc != 0)
    agree = rb[both] == rc[both]
    out["binance_igual_compuesto"] = float(agree.mean()) if both.any() else None
    if (~agree).any():
        out["acierto_binance_cuando_no_coinciden"] = float(((lado[both] * rb[both]) > 0)[~agree].mean())
        out["acierto_compuesto_cuando_no_coinciden"] = float(((lado[both] * rc[both]) > 0)[~agree].mean())
    out["call"] = _medir(lado[lado > 0], rc[lado > 0])
    out["put"] = _medir(lado[lado < 0], rc[lado < 0])
    usuario = np.asarray((idx.hour >= 2) & (idx.hour < 6))
    out["horario_usuario_02_06_utc"] = _medir(lado[usuario], rc[usuario])
    return out


def _ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def run(registro: Path | None = None, salida: Path | None = None, hoy: pd.Timestamp | None = None,
        cargador: Callable | None = None, log=print) -> dict | None:
    """Evalúa UNA sola vez. Devuelve el informe, o None si ya existía o aún no se puede (la CLI da 0 o 3).

    Los valores por defecto se leen del módulo AL LLAMAR (así la prueba de la CLI recorre el mismo camino que la
    cola)."""
    hoy = hoy if hoy is not None else _ahora()
    registro = Path(registro if registro is not None else REGISTRO)
    salida = Path(salida if salida is not None else SALIDA)
    cargador = cargador if cargador is not None else cargador_real
    if hoy < FIN_BASE:  # puerta de fecha ANTES de leer nada del registro
        raise SystemExit(f"Estudio 43: el registro está sellado; se evalúa desde el {FIN_BASE:%Y-%m-%d}, no antes.")
    if salida.exists():
        log(f"Estudio 43: ya se evaluó ({salida}); no se repite.")
        return None
    df = cargar(registro)
    registrados = presentes(registro)
    # 1) Sin bajar nada: las operaciones nunca son más que las señales con resultado. Si con estas aún no se llega a
    #    300 antes de un día sin registrar, con aquellas tampoco (misma decisión: se espera, código 3).
    cota, motivo, n_senales = fin_de_muestra(df, registrados, len)
    if cota is None:
        log(f"Estudio 43: muestra incompleta ({motivo}; {n_senales} señales con resultado desde el {INICIO:%Y-%m-%d}, "
            f"así que como mucho {n_senales} operaciones con precio compuesto; hacen falta {MIN_OPS}). No se evaluó; "
            "los precios se bajan cuando las señales alcancen.")
        return None
    falta = dias_faltantes(cota, registro)
    if falta:  # evaluación única: no gastarla con días sin registrar (y sin bajar nada)
        log(aviso_faltantes("Estudio 43", falta, hoy))
        return None
    # 2) El fin de verdad, contando operaciones como el criterio 1 (precio compuesto en t y en t + 1); se bajan los
    #    cierres que hagan falta, cada bolsa y día una sola vez en la corrida (`memo`). Nunca se mira si ganan.
    memo: dict = {}
    fin, motivo, n = fin_de_muestra(df, registrados, lambda velas: _operaciones(velas, hoy, cargador, memo))
    if fin is None:
        log(f"Estudio 43: muestra incompleta ({motivo}; {n} operaciones con precio compuesto desde el "
            f"{INICIO:%Y-%m-%d}; hacen falta {MIN_OPS}). No se evaluó.")
        return None
    if hoy < fin:
        log(f"Estudio 43: la muestra termina el {fin - pd.Timedelta(days=1):%Y-%m-%d}; no antes. No se evaluó.")
        return None
    falta = dias_faltantes(fin, registro)
    if falta:  # evaluación única: no gastarla con días sin registrar
        log(aviso_faltantes("Estudio 43", falta, hoy))
        return None
    m = df[df["vela"] < fin].reset_index(drop=True) if not df.empty else df
    con = m[m["resultado"].isin(RESULTADOS)] if not m.empty else m
    closes, sin_datos = cierres(dias_necesarios(con["vela"]) if not con.empty else [], hoy, cargador, memo)
    rep = evaluar(m, closes)
    rep["veredicto"] = ("CONFIRMA" if rep["pasa"] else
                        "SIN DATOS SUFICIENTES" if rep["operaciones"] < MIN_OPS else "NO CONFIRMA")
    rep.update({"estudio": NOMBRE, "modelo": MODELO, "alfa": ALFA, "equilibrio": EQ, "muestra": motivo,
                "velas_periodo": [str(INICIO.date()), str((fin - pd.Timedelta(days=1)).date())],
                "dias_sin_datos_por_bolsa": sin_datos,
                "cobertura": {v: int(len(closes[v])) for v in VENUES},
                "dias_perdidos": perdidos_en(registro, INICIO, fin), "git_sha": git_sha(), "evaluado": str(hoy)})
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 43: {rep['veredicto']} | {rep['criterios']}")
    return rep
