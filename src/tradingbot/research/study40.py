"""Confirmación del Estudio 40 (pre-registro en docs/01 del 2026-10-29, nota del mismo día y nota de procedimiento del
2026-12-17, escritas ANTES de descargar velas de Deriv posteriores al 2026-10-25): reversión nocturna de Bollinger
(N = 20, K = 2) con el precio de Deriv, entradas de 22:00 a 22:59 UTC, vencimiento de 15 min, 19 pares, del 2026-10-26
al 2027-01-18. Solo medida científica: aunque pase, NO se propone operar en Deriv (no deja divisas < 5 h de 21 a 24 UTC).

Criterios (todos): ≥ 300 operaciones; binomial unilateral p < 0,05 frente a 54,05 %; Wilson 95 % > 54,05 %.
UNA sola vez, desde el 2027-01-19 (`tbot research study40`, por la cola de GitHub).

Precisión del 2026-12-25 (docs/01; no cambia regla, datos ni criterios): un día que Deriv devuelve sin ninguna vela se
vuelve a pedir 2 veces más, con pausa, salvo los sábados (mercado cerrado); el informe lista también los domingos sin
velas a las 22 h (solo informativo: la integridad sigue con las noches de lunes a jueves).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..live.nocturna import PAIRS, DerivFeed
from .experiment import git_sha, jsonable
from .sin_evaluar import SinEvaluar
from .study22 import BE
from .study36 import summarize
from .study39 import trades

N, K = 20, 2.0
HORA = 22
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo para la fecha de t; también es la fecha desde la que se evalúa
ALFA = 0.05
MIN_OPS = 300
COBERTURA_MIN = 0.80  # fracción mínima de noches de lunes a jueves con velas a las 22 h, por par
VELAS_MIN_22H = 30  # una noche cuenta «con velas» si tiene al menos 30 velas de 22:00 a 22:59
PAUSAS_VACIO = (2.0, 5.0)  # segundos de espera antes del 2.º y del 3.er pedido de un día vacío (precisión 2026-12-25)
SABADO, DOMINGO = 5, 6  # dayofweek en UTC: el sábado el mercado está cerrado; el domingo es la reapertura
REF_DESARROLLO = 0.567  # H39a a las 22 UTC (Estudio 39), solo informativo
WORK = Path("data/raw/deriv_velas_conf")
SALIDA = Path("results/estudio40/confirmacion.json")


def ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def dormir(segundos: float) -> None:
    """Pausa de verdad entre los pedidos de un día vacío (las pruebas la cambian para no esperar)."""
    time.sleep(segundos)


def _pedir(pair: str, a: int, b: int, feed) -> pd.DataFrame:
    """Un pedido a Deriv: velas de 1 min con epoch de `a` a `b` (ambos incluidos). Puede volver vacío."""
    r = feed._call({"ticks_history": f"frx{pair}", "style": "candles", "granularity": 60, "count": 5000,
                    "start": a, "end": b})
    c = pd.DataFrame(r.get("candles", []))
    if len(c):
        c = c[(c["epoch"] >= a) & (c["epoch"] <= b)]  # fuera de su historial Deriv devuelve las de hoy (ítem 48)
    if not len(c):
        return pd.DataFrame({k: pd.Series(dtype=float) for k in "ohlc"}, index=pd.DatetimeIndex([], tz="UTC"))
    c = c.drop_duplicates("epoch").set_index("epoch").sort_index()
    c.index = pd.to_datetime(c.index, unit="s", utc=True)
    return c[["open", "high", "low", "close"]].astype(float).set_axis(["o", "h", "l", "c"], axis=1)


def dia(pair: str, d: pd.Timestamp, feed, work: Path = WORK) -> pd.DataFrame:
    """Velas de 1 min de Deriv de 19:30 a 00:10 UTC del día `d` (medianoche UTC; caché por día; un día vacío no se
    guarda).

    Si Deriv lo devuelve sin ninguna vela, se vuelve a pedir 2 veces más, tras las pausas de `PAUSAS_VACIO`; los
    sábados (mercado cerrado) se pide una sola vez (precisión del 2026-12-25). Fallo de red → ConnectionError."""
    f = Path(work) / pair / f"{d:%Y-%m-%d}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    a = int((d + pd.Timedelta(hours=19, minutes=30)).timestamp())
    b = int((d + pd.Timedelta(hours=24, minutes=10)).timestamp())
    df = _pedir(pair, a, b, feed)
    for pausa in (() if d.dayofweek == SABADO else PAUSAS_VACIO):
        if len(df):
            break
        dormir(pausa)  # una respuesta vacía puede ser pasajera: se espera y se pide otra vez
        df = _pedir(pair, a, b, feed)
    if not len(df):  # vacío: no se guarda, para que una respuesta vacía pasajera no quede fijada (enmienda 2026-12-17)
        return df
    f.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(f)
    return df


def velas(pair: str, feed, work: Path = WORK) -> pd.DataFrame:
    dias = pd.date_range(INICIO, FIN, freq="D", inclusive="left")
    parts = [x for x in (dia(pair, d, feed, work) for d in dias) if len(x)]
    if not parts:
        return pd.DataFrame({k: pd.Series(dtype=float) for k in "ohlc"}, index=pd.DatetimeIndex([], tz="UTC"))
    b = pd.concat(parts).sort_index()
    return b[~b.index.duplicated(keep="last")]


def noches_habiles() -> list[pd.Timestamp]:
    """Noches de lunes a jueves (UTC) de la muestra (enmienda del 2026-12-17: el domingo es la reapertura)."""
    return [d for d in pd.date_range(INICIO, FIN, freq="D", inclusive="left") if d.dayofweek in (0, 1, 2, 3)]


def domingos() -> list[pd.Timestamp]:
    """Noches de domingo (UTC) de la muestra, la reapertura semanal (12). Solo para el informe (precisión del
    2026-12-25): no entran en la comprobación de integridad."""
    return [d for d in pd.date_range(INICIO, FIN, freq="D", inclusive="left") if d.dayofweek == DOMINGO]


def noches_sin_velas(bars: pd.DataFrame, noches: list[pd.Timestamp] | None = None) -> list[str]:
    """Noches de `noches` (por defecto, las de lunes a jueves) con menos de VELAS_MIN_22H velas de 22:00 a 22:59."""
    dias = pd.Series(bars.index[bars.index.hour == HORA].strftime("%Y-%m-%d")).value_counts()
    con = set(dias[dias >= VELAS_MIN_22H].index)
    noches = noches_habiles() if noches is None else noches
    return [f"{d:%Y-%m-%d}" for d in noches if f"{d:%Y-%m-%d}" not in con]


def operaciones(bars: pd.DataFrame, pair: str) -> pd.DataFrame:
    """Regla de H39a (misma función) y solo t de 22:00 a 22:59 UTC con fecha del 2026-10-26 al 2027-01-18."""
    if bars.empty:
        return pd.DataFrame(columns=["dir", "res", "par"], index=pd.DatetimeIndex([], tz="UTC"))
    t = trades(bars, N, K, pair)
    return t[(t.index.hour == HORA) & (t.index >= INICIO) & (t.index < FIN)]


def evaluar(t: pd.DataFrame) -> dict:
    x = summarize(t)
    crit = {"min_300": x["operaciones"] >= MIN_OPS, "p": x["p"] < ALFA, "wilson": x["lo95"] > BE}
    return {**x, "criterios": crit, "pasa": all(crit.values())}


def veredicto(h: dict) -> str:
    return "CONFIRMA" if h["pasa"] else "NO CONFIRMA"


def run(salida: Path | None = None, hoy: pd.Timestamp | None = None, feed=None, work: Path | None = None,
        log=print) -> dict | None:
    hoy = hoy or ahora()
    work = Path(work or WORK)
    if hoy < FIN:
        raise SystemExit(f"Estudio 40: las velas de Deriv posteriores al 2026-10-25 están reservadas; se evalúa desde "
                         f"el {FIN:%Y-%m-%d}.")
    salida = Path(salida or SALIDA)
    if salida.exists():
        log(f"Estudio 40: ya se evaluó ({salida}); no se repite.")
        return None
    feed = feed or DerivFeed()
    barras = {}
    for p in PAIRS:
        try:
            barras[p] = velas(p, feed, work)
        except ConnectionError as exc:  # «::error::» se ve en GitHub aunque la corrida quede en verde (código 3)
            raise SinEvaluar(f"::error::Estudio 40: Deriv no responde ({p}: {type(exc).__name__}: {exc}). No se "
                             f"evaluó nada; la cola lo repite (en un PC local, los días ya descargados quedan en "
                             f"{work}).") from exc
        log(f"  {p}: {len(barras[p]):,} velas")
    huecos = {p: noches_sin_velas(b) for p, b in barras.items()}
    domingos_sin = {p: noches_sin_velas(b, domingos()) for p, b in barras.items()}  # solo informativo
    total = len(noches_habiles())
    malos = {p: h for p, h in huecos.items() if total - len(h) < COBERTURA_MIN * total}
    if malos:
        raise SystemExit(f"Estudio 40: datos de Deriv incompletos (noches de lunes a jueves con menos de "
                         f"{VELAS_MIN_22H} velas a las 22 h, de {total}: {malos}). No se evaluó nada: decidir en una "
                         f"nota nueva de docs/01 antes de evaluar.")
    t = pd.concat([operaciones(barras[p], p) for p in PAIRS]).sort_index()
    h = evaluar(t)
    m = t["res"].notna()
    rep = {
        "estudio": "Estudio 40 — confirmación de la reversión en Deriv a las 22 UTC, 15 min (pre-registro 2026-10-29, "
                   "notas del 2026-10-29 y del 2026-12-17, precisión del 2026-12-25)",
        "veredicto": veredicto(h),
        "H40": h,
        "periodo_t": [str(INICIO.date()), str((FIN - pd.Timedelta(days=1)).date())],
        "regla": {"N": N, "K": K, "hora_utc": HORA, "vencimiento_min": 15, "una_a_la_vez": True},
        "pares": list(PAIRS), "equilibrio": BE, "alfa": ALFA, "minimo_operaciones": MIN_OPS,
        "nota": "Solo medida científica: Deriv no permite contratos de divisas de menos de 5 h de 21:00 a 23:59 UTC; "
                "aunque confirme, no se propone operar en Deriv.",
        "informativo": {
            "por_par": {p: (summarize(g)["acierto"] if g["res"].notna().any() else None)
                        for p, g in t.groupby("par")},
            "operaciones_por_noche_con_operaciones": float(m.sum() / max(len(set(t.index[m].strftime("%Y-%m-%d"))), 1)),
            "referencia_desarrollo_H39a_22h": REF_DESARROLLO,
            "noches_lunes_a_jueves": total,
            "nota_horario": "Desarrollo en horario de verano (22 UTC = 18:00 NY); confirmación casi toda en invierno "
                            "(22 UTC = 17:00 NY, cambio de día; el domingo la banda usa cierres del viernes).",
            "noches_lunes_a_jueves_sin_velas_22h": {p: d for p, d in huecos.items() if d},
            "noches_domingo": len(domingos()),
            "noches_domingo_sin_velas_22h": {p: d for p, d in domingos_sin.items() if d},  # no entra en la integridad
        },
        "git_sha": git_sha(), "evaluado": str(hoy)}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"H40: {rep['veredicto']} | {h['operaciones']} ops, acierto {h['acierto']} [{h['lo95']:.4f}], p {h['p']:.4g} | "
        f"{h['criterios']}")
    return rep
