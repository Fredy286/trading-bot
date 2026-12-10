"""Confirmación del Estudio 29 (pre-registro en docs/01 del 2026-10-28, enmienda H29c del mismo día y nota de
procedimiento del 2026-12-10, escritas ANTES de existir o descargar los datos): reversión nocturna de Bollinger en
divisas con ticks de HistData (precio medio) del 2026-10-26 al 2027-01-18, 24 pares, clic a +10 s.

- H29a: regla de H28a (Bollinger 20, 2; reversión; 21:00–23:59 UTC; 3 min; una operación a la vez), ≥ 500 operaciones;
- H29b: las operaciones de H29a con t entre 22:00 y 22:59 UTC, ≥ 200;
- H29c: N = 30, K = 2,5, vencimiento 5 min (Estudio 31), ≥ 200.
Criterios (cada una): operaciones mínimas; p de Holm (3 hipótesis) < 0,05 frente a 54,05 %; Wilson 95 % > 54,05 %;
|CALL − PUT| < 0,05. UNA sola vez, desde el 2027-01-19 (`tbot research study29`, por la cola de GitHub).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import study28
from .experiment import git_sha, jsonable
from .metrics import holm
from .study22 import BE, _sma
from .study25 import PAIRS
from .study27 import WORK, price_at, stats
from .study31 import one_at_a_time
from .sin_evaluar import SinEvaluar

MESES = ("2026-10", "2026-11", "2026-12", "2027-01")
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo para t; también es la fecha desde la que se evalúa
COBERTURA = pd.Timestamp("2027-01-19 01:00", tz="UTC")  # los ticks de cada par deben llegar hasta aquí
PLAZO_ENERO = pd.Timestamp("2027-03-01", tz="UTC")  # desde aquí, la falta de enero es error y no «todavía no»
L = 10
ALFA = 0.05
MIN_OPS = {"H29a": 500, "H29b": 200, "H29c": 200}
SALIDA = Path("results/estudio29/confirmacion.json")


def senal_h29c(bars: pd.DataFrame, n: int = 30, k: float = 2.5) -> pd.Series:
    """La señal de `study31.signal` (N = 30, K = 2,5) en la ventana 21–24 UTC, sin el filtro de meses del Estudio 31."""
    real = bars.dropna()
    c = real["c"].to_numpy()
    mid, sd = _sma(c, n), pd.Series(c).rolling(n).std(ddof=0).to_numpy()
    bb = np.where(c > mid + k * sd, -1.0, np.where(c < mid - k * sd, 1.0, np.nan))
    s = pd.Series(bb, index=real.index + pd.Timedelta(minutes=1)).dropna()
    return s[s.index.hour >= 21]


def _resultado(sec: pd.Series, t: pd.DatetimeIndex, minutos: int) -> np.ndarray:
    e = price_at(sec, t + pd.Timedelta(seconds=L))
    x = price_at(sec, t + pd.Timedelta(seconds=L + 60 * minutos))
    d = x - e
    return np.where(np.isnan(d), np.nan, np.sign(np.where(np.abs(d) < 1e-9, 0.0, d)))


def _cargar(pair: str) -> tuple[pd.Series, pd.DataFrame]:
    parts = [study28.seconds(pair, ym) for ym in MESES]
    sec = pd.concat([p[0] for p in parts])["mid"].sort_index()
    bars = pd.concat([p[1] for p in parts]).sort_index()
    return sec[~sec.index.duplicated(keep="last")], bars[~bars.index.duplicated(keep="last")]


def filas_par(pair: str, log=print) -> pd.DataFrame:
    """Filas de H29a (= H28a de `study28.pair_rows`, sin cambios) y de H29c de un par, solo con t en la muestra."""
    a = study28.pair_rows(pair, MESES, lambda *_: None)
    a = a[a["h"] == "H28a"].assign(h="H29a")[["h", "dir", "res", "par"]]
    sec, bars = _cargar(pair)
    bars = bars.reindex(pd.date_range(bars.index[0], bars.index[-1], freq="min", tz="UTC"))
    s = senal_h29c(bars)
    s = s[s.index >= pd.Timestamp(MESES[0] + "-01", tz="UTC")]
    s = s[one_at_a_time(s.index, 5)]
    c = pd.DataFrame({"h": "H29c", "dir": s.to_numpy(), "res": _resultado(sec, s.index, 5), "par": pair}, index=s.index)
    out = pd.concat([a, c])
    out = out[(out.index >= INICIO) & (out.index < FIN)]
    log(f"  {pair}: H29a {int((out['h'] == 'H29a').sum())}, H29c {int((out['h'] == 'H29c').sum())} señales")
    return out


def separar(filas: pd.DataFrame) -> dict[str, pd.DataFrame]:
    a = filas[filas["h"] == "H29a"]
    return {"H29a": a, "H29b": a[a.index.hour == 22], "H29c": filas[filas["h"] == "H29c"]}


def evaluar(filas: pd.DataFrame) -> dict:
    grupos = separar(filas.sort_index())
    hip = {h: stats(g["dir"].to_numpy(dtype=float), g["res"].to_numpy(dtype=float), g.index) for h, g in grupos.items()}
    ajust = holm([hip[h]["p"] for h in hip])
    for (h, x), pa in zip(hip.items(), ajust):
        crit = {f"min_{MIN_OPS[h]}": x["operaciones"] >= MIN_OPS[h], "holm": pa < ALFA,
                "wilson95_mayor_equilibrio": x["acierto"] is not None and x["lo95"] > BE,
                "simetria_call_put": abs(x["call"] - x["put"]) < 0.05}
        x.update({"p_holm": pa, "criterios": crit, "pasa": all(crit.values())})
    a = grupos["H29a"]
    info = {
        "por_hora_H29a": {int(hh): stats(g["dir"].to_numpy(dtype=float), g["res"].to_numpy(dtype=float), g.index)["acierto"]
                          for hh, g in a.groupby(a.index.hour)},
        "por_par_H29a": {p: stats(g["dir"].to_numpy(dtype=float), g["res"].to_numpy(dtype=float), g.index)["acierto"]
                         for p, g in a.groupby("par")},
    }
    return {"hipotesis": hip, "informativo": info}


def dias_sin_ticks(sec: pd.Series) -> list[str]:
    """Días de lunes a viernes de la muestra sin ningún tick entre las 21:00 y las 23:59 UTC (informativo)."""
    noche = sec.index[(sec.index >= INICIO) & (sec.index < FIN) & (sec.index.hour >= 21)]
    con = set(noche.strftime("%Y-%m-%d"))
    habiles = pd.date_range(INICIO, FIN, freq="D", inclusive="left")
    return [f"{d:%Y-%m-%d}" for d in habiles if d.dayofweek < 5 and f"{d:%Y-%m-%d}" not in con]


def comprobar_datos(hoy: pd.Timestamp, work: Path = WORK, log=print) -> dict[str, list[str]]:
    """Descarga (o lee) los 4 meses de los 24 pares y exige que los ticks lleguen a COBERTURA.

    Falta enero (o no llega): SinEvaluar (código 3) antes del PLAZO_ENERO, error después. Falta un mes anterior: error.
    Devuelve los días hábiles sin ticks nocturnos de cada par (informativo)."""
    faltan, huecos = [], {}
    for p in PAIRS:
        for ym in MESES:
            try:
                study28.seconds(p, ym)
            except Exception as exc:  # noqa: BLE001 — HistData aún sin el mes, o fallo de red
                if ym != MESES[-1] or hoy >= PLAZO_ENERO:
                    raise SystemExit(f"Estudio 29: no se pudo obtener {p} {ym} ({exc}). No se evaluó nada.") from exc
                faltan.append(f"{p} (sin archivo de {ym}: {type(exc).__name__})")
                break
        else:
            sec = _cargar(p)[0]
            if sec.index.max() < COBERTURA:
                faltan.append(f"{p} (ticks hasta {sec.index.max()})")
                for f in (Path(work) / p / f"{MESES[-1]}_seg.parquet", Path(work) / p / f"{MESES[-1]}_min.parquet"):
                    f.unlink(missing_ok=True)  # copia incompleta: se vuelve a descargar en la próxima corrida
            else:
                huecos[p] = dias_sin_ticks(sec)
    if faltan:
        msg = (f"Estudio 29: datos incompletos de {len(faltan)} pares ({'; '.join(faltan[:6])}…); se necesitan ticks hasta "
               f"el {COBERTURA:%Y-%m-%d %H:%M} UTC. No se evaluó nada.")
        if hoy >= PLAZO_ENERO:
            raise SystemExit(msg + " Pasó el plazo: decidir en una nota nueva de docs/01 antes de evaluar.")
        raise SinEvaluar(msg)
    return huecos


def run(salida: Path | None = None, hoy: pd.Timestamp | None = None, log=print) -> dict | None:
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN:
        raise SystemExit(f"Estudio 29: los ticks posteriores al 2026-10-25 están reservados; se evalúa desde el "
                         f"{FIN:%Y-%m-%d}.")
    salida = Path(salida or SALIDA)
    if salida.exists():
        log(f"Estudio 29: ya se evaluó ({salida}); no se repite.")
        return None
    huecos = comprobar_datos(hoy, log=log)
    filas = pd.concat([filas_par(p, log) for p in PAIRS]).sort_index()
    rep = evaluar(filas)
    a = separar(filas)["H29a"]
    hip = rep["hipotesis"]
    rep.update({
        "estudio": "Estudio 29 — confirmación de la reversión nocturna (pre-registro 2026-10-28, H29c del 2026-10-28, "
                   "nota del 2026-12-10)",
        "veredicto": {h: ("CONFIRMA" if x["pasa"] else "NO CONFIRMA") for h, x in hip.items()},
        "periodo_t": [str(INICIO.date()), str((FIN - pd.Timedelta(days=1)).date())], "meses_descargados": MESES,
        "pares": list(PAIRS), "equilibrio": BE, "alfa_familia": ALFA, "clic_s": L,
        "dias_habiles_sin_ticks_nocturnos": {p: d for p, d in huecos.items() if d},
        "senales_por_dia_habil_H29a": float(np.isfinite(a["res"].to_numpy(dtype=float)).sum()
                                            / max(len(set(a.index.strftime("%Y-%m-%d"))), 1)),
        "comparacion_deriv": "no calculada aquí (registro `nocturna` sellado hasta el 2027-01-19; se hará aparte)",
        "git_sha": git_sha(), "evaluado": str(hoy)})
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for h, x in hip.items():
        log(f"{h}: {rep['veredicto'][h]} | {x['operaciones']} ops, acierto {x['acierto']} [{x['lo95']:.4f}], "
            f"p Holm {x['p_holm']:.4g} | {x['criterios']}")
    return rep
