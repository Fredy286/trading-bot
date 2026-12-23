"""Confirmación de H16a del Estudio 16 (aviso en el segundo 55, clic a +5 s). Pre-registro dc5ff77 y nota de
procedimiento del 2026-12-23 en docs/01, escrita ANTES de este código y sin descargar nada posterior al 2026-10-25.

H16a no tenía modelo congelado (el 2026-10-27 solo se congeló H16b, el de la demo). Aquí se congela su RECETA:
- `ajustar` es `live/anticipada.train_frozen` (la receta del modelo H16b) sin descargas ni archivos, con k = 55 y L = 5:
  velas de 2025-10-26 a 2026-10-25 con resultado conocido antes del 2026-10-26, corte de calibración en la fila del 80 %
  redondeado al día, purga de 3 min, GBM con semilla 2024, calibración isotónica y q = empates del tramo de calibración.
  Para entrenar solo se descargan archivos de Binance hasta el 2026-10-25 (mensuales 2025-10 → 2026-09 y diarios de
  octubre). `tests/test_study16aconf.py` comprueba que con k = 50 y L = 10 da lo mismo que `train_frozen`.
- Las decisiones salen del MISMO código del registro diario de H16b, `registro.btc_day(día, modelo H16a)`, para cada día
  del 2026-10-26 al 2027-01-18.
- Criterios de H16b (`confirmacion_btc.evaluar(..., "16")`): binomial p < 0,025 frente a 54,05 %, Wilson 95 % > 54,05 %
  y cuantil 2,5 % del EV medio por semanas ISO (10 000, semilla 16) > 0.

UNA sola vez, desde el 2027-01-19 (`tbot research study16aconf`, por la cola de GitHub). Códigos: antes de la puerta →
error; ya evaluado → 0 sin descargar; archivo de Binance aún sin publicar (hasta el 2027-02-02) o fallo de red →
`SinEvaluar` (3); después del 2027-02-02, error. Antes de descargar un año, comprueba que existe el último día.
"""

from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from ..data.http import NotFound, make_session
from .calibration import Calibrator
from .confirmacion_btc import evaluar
from .experiment import git_sha, jsonable
from .features import FEATURES, compute_features
from .models import fit_predict_proba
from .sin_evaluar import SinEvaluar
from .study3 import spot_bars
from .study12 import ERRORES_RED, _archivo
from .study16 import label, partial_features

K, LAT = 55, 5  # H16a
SIMBOLO = "BTCUSDT"
ENT_INICIO = pd.Timestamp("2025-10-26", tz="UTC")
ENT_FIN = pd.Timestamp("2026-10-26", tz="UTC")  # excluido; también es el inicio de las decisiones
INICIO = ENT_FIN
FIN = pd.Timestamp("2027-01-19", tz="UTC")  # excluido: decisiones hasta la vela del 2027-01-18 23:59 (como H16b)
PUERTA = FIN
PLAZO_DIAS = 14
CALIB_FRAC = 0.2
SEMILLA_GBM = 2024
MARGEN_EV = 0.02
PAGO = 0.85
MESES_ENT = [p.strftime("%Y-%m") for p in pd.period_range("2025-10", "2026-09", freq="M")]
DIAS_ENT = [f"{d:%Y-%m-%d}" for d in pd.date_range("2026-10-01", "2026-10-25", freq="D")]
MODELO_ID = "BTCUSDT-anticipada-k55-L5-receta16a"
CACHE = Path("data/processed/estudio16aconf")
SALIDA = Path("results/estudio16/confirmacion_h16a.json")
ERRORES_DESCARGA = ERRORES_RED + (zlib.error, pd.errors.ParserError, pd.errors.EmptyDataError)


def ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def dias() -> list[str]:
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, FIN, freq="D", inclusive="left")]


def _espera_o_error(hoy: pd.Timestamp, que: str, exc: Exception) -> SystemExit:
    limite = PUERTA + pd.Timedelta(days=PLAZO_DIAS)
    if hoy < limite:
        return SinEvaluar(f"Estudio 16 (H16a): Binance aún no publica {que} ({exc}); se espera hasta el "
                          f"{limite:%Y-%m-%d}.")
    return SystemExit(f"Estudio 16 (H16a): Binance no tiene {que} pasados {PLAZO_DIAS} días. No se evaluó nada: decidir "
                      "en una nota nueva de docs/01 y anotar en docs/04.")


def _red(hoy: pd.Timestamp, que: str, exc: Exception) -> SystemExit:
    """Fallo de red, archivo cortado u otro error de E/S: espera (3) hasta el plazo; después, error (revisión
    independiente del 2026-12-23: un fallo permanente no debe repetirse en la cola sin fin)."""
    limite = PUERTA + pd.Timedelta(days=PLAZO_DIAS)
    if hoy < limite:
        return SinEvaluar(f"Estudio 16 (H16a): falló {que} ({exc}); no se evaluó nada, la cola lo repite.")
    return SystemExit(f"Estudio 16 (H16a): sigue fallando {que} ({exc}) pasado el {limite:%Y-%m-%d}. No se evaluó "
                      "nada: revisar y anotar en docs/04.")


# ------------------------------------------------------------------------------------------------- entrenamiento ------
def ajustar(spot: pd.DataFrame, sec_mensual: Path, sec_diario: pd.DataFrame, k: int = K, lat: int = LAT,
            ent_inicio: pd.Timestamp = ENT_INICIO, ent_fin: pd.Timestamp = ENT_FIN, log=print) -> dict:
    """`live/anticipada.train_frozen` sin descargas ni archivos (mismas líneas, con k y L como parámetros).

    `spot`: velas de 1 min (formato de `study3._read_klines`); `sec_mensual`: carpeta con los meses de velas de 1 s
    (formato de `study16._read_sec`); `sec_diario`: velas de 1 s de los días que siguen a esos meses."""
    from ..live.anticipada import _training_table

    spot = spot[~spot.index.duplicated(keep="last")].sort_index()
    bars = spot_bars(spot)
    bars = bars[(bars.index >= ent_inicio - pd.Timedelta(days=3)) & (bars.index < ent_fin)]
    prev = compute_features(bars).shift(1)
    minutes = bars.index[bars.index >= ent_inicio]
    tab = _training_table(sec_mensual, sec_diario, minutes).reindex(bars.index)
    X = pd.concat([prev[FEATURES], partial_features(tab, bars["o"], np.exp(prev["lvol60"]), k)], axis=1)
    y = label(tab, k, lat)
    known = (bars.index + pd.Timedelta(minutes=3)) <= ent_fin  # resultado conocido antes del fin
    ok = (bars.index >= ent_inicio) & known & X.notna().all(axis=1).to_numpy() & ~np.isnan(y)
    rows = np.flatnonzero(ok)
    cut = bars.index[rows[int(len(rows) * (1 - CALIB_FRAC))]].floor("D")
    fit = ok & (bars.index < cut - pd.Timedelta(minutes=3)) & (y != 0)  # purga entre ajuste y calibración
    cal = ok & (bars.index >= cut) & (y != 0)
    model, (pc,) = fit_predict_proba("gbm", X[fit], (y[fit] == 1).astype(int), [X[cal]], seed=SEMILLA_GBM,
                                     features=list(X.columns))
    calib = Calibrator().fit(pc, (y[cal] == 1).astype(int))
    q = float(np.mean(y[ok & (bars.index >= cut)] == 0))  # tasa de empates del tramo de calibración
    log(f"  modelo H16a: ajuste={fit.sum():,} calibración={cal.sum():,} desde {cut} q={q:.4f}")
    return {"model": model, "calibrator": calib, "features": list(X.columns), "k": k, "latencia": lat, "q": q,
            "train_start": str(ent_inicio), "train_end": str(ent_fin), "calib_desde": str(cut),
            "n_ajuste": int(fit.sum()), "n_calibracion": int(cal.sum()), "payout": PAGO, "ev_margin": MARGEN_EV,
            "model_id": MODELO_ID}


def cargar_entrenamiento(hoy: pd.Timestamp, cache: Path = CACHE, session=None) -> tuple[pd.DataFrame, Path, pd.DataFrame]:
    """(velas de 1 min, carpeta de meses de 1 s, velas de 1 s de octubre) con archivos de Binance HASTA el 2026-10-25."""
    session = session or make_session()
    m1, s1 = [], []
    for p in MESES_ENT + DIAS_ENT:
        for intervalo in ("1m", "1s"):
            sub = Path(cache) / ("mensual" if len(p) == 7 else "diario")
            try:
                df = _archivo(session, SIMBOLO, intervalo, p, sub)
            except NotFound as exc:
                raise _espera_o_error(hoy, f"{SIMBOLO} {intervalo} {p}", exc) from exc
            except ERRORES_DESCARGA as exc:
                raise _red(hoy, f"la descarga de {SIMBOLO} {intervalo} {p}", exc) from exc
            if intervalo == "1m":
                m1.append(df)
            elif len(p) == 10:
                s1.append(df)
            del df
    spot = pd.concat(m1).sort_index()
    sec_dia = pd.concat(s1).sort_index()
    carpeta = Path(cache) / "mensual" / SIMBOLO / "1s"
    hay = sorted(f.stem for f in carpeta.glob("*.parquet"))
    if hay != sorted(MESES_ENT):  # `_training_table` lee TODOS los archivos de la carpeta (revisión del 2026-12-23)
        raise SystemExit(f"Estudio 16 (H16a): la carpeta {carpeta} tiene {hay}, no exactamente los meses 2025-10 → "
                         "2026-09. No se evaluó nada: vaciarla y repetir.")
    return spot, carpeta, sec_dia[~sec_dia.index.duplicated(keep="last")]


def comprobar_ultimo_dia(hoy: pd.Timestamp, cache: Path = CACHE / "registro", session=None) -> None:
    """Antes de descargar un año y entrenar: ¿ya publicó Binance el 1 min y el 1 s del último día (2027-01-18)? Si no,
    espera (3) sin más trabajo (revisión independiente del 2026-12-23). Mismo formato y caché que `btc_day`."""
    from ..live.anticipada import download_daily

    ultimo = dias()[-1]
    fin = f"{pd.Timestamp(ultimo) + pd.Timedelta(days=1):%Y-%m-%d}"
    try:
        for intervalo in ("1m", "1s"):
            download_daily(intervalo, ultimo, fin, Path(cache), SIMBOLO)
    except FileNotFoundError as exc:
        raise _espera_o_error(hoy, f"el {ultimo}", exc) from exc
    except ERRORES_DESCARGA as exc:
        raise _red(hoy, f"la descarga del {ultimo}", exc) from exc


# ------------------------------------------------------------------------------------------------- decisiones ---------
def decisiones_del_dia(dia: str, bundle: dict, cache: Path = CACHE / "registro") -> list[dict]:
    """El MISMO código del registro diario de H16b, con el modelo de H16a."""
    from ..live import registro

    return registro.btc_day(dia, cache=cache, bundle=bundle)


def tabla(filas: list[dict]) -> pd.DataFrame:
    """Filas de `btc_day` → tabla de `confirmacion_btc.evaluar` (ventana, EV ≥ 0,02 y sin velas repetidas)."""
    cols = ["vela", "lado", "p", "umbral_060", "ev85", "ev87", "cuarto_hora", "resultado", "modelo"]
    df = pd.DataFrame([{c: r.get(c) for c in cols} for r in filas], columns=cols)
    if df.empty:
        return df
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    df = df[(df["vela"] >= INICIO) & (df["vela"] < FIN) & (df["modelo"] == MODELO_ID)]
    df = df[df["ev85"].astype(float) >= MARGEN_EV - 1e-9]
    return df.drop_duplicates("vela").sort_values("vela").reset_index(drop=True)


def run(salida: Path | None = None, hoy: pd.Timestamp | None = None, cargar=cargar_entrenamiento,
        decidir=decisiones_del_dia, entrenar=ajustar, comprobar=comprobar_ultimo_dia, n_boot: int = 10_000,
        log=print) -> dict | None:
    hoy = hoy or ahora()
    if hoy < PUERTA:
        raise SystemExit(f"Estudio 16 (H16a): las velas posteriores al 2026-10-25 están reservadas; se evalúa desde el "
                         f"{PUERTA:%Y-%m-%d}.")
    salida = Path(salida or SALIDA)
    if salida.exists():
        log(f"Estudio 16 (H16a): ya se evaluó ({salida}); no se repite.")
        return None
    comprobar(hoy)
    spot, sec_mensual, sec_dia = cargar(hoy)
    if spot.index.max() >= ENT_FIN or sec_dia.index.max() >= ENT_FIN:
        raise SystemExit("Estudio 16 (H16a): los datos de entrenamiento pasan del 2026-10-25. No se evaluó nada.")
    bundle = entrenar(spot, sec_mensual, sec_dia, log=log)
    del spot, sec_dia
    if bundle["k"] != K or bundle["latencia"] != LAT:
        raise SystemExit("Estudio 16 (H16a): el modelo no es k = 55, L = 5. No se evaluó nada.")
    filas = []
    for dia in dias():
        try:
            filas.extend(decidir(dia, bundle))
        except FileNotFoundError as exc:
            raise _espera_o_error(hoy, f"el {dia}", exc) from exc
        except ERRORES_DESCARGA as exc:
            raise _red(hoy, f"la descarga del {dia}", exc) from exc
    rep = evaluar(tabla(filas), "16", n_boot)
    rep["veredicto"] = "CONFIRMA" if rep["pasa"] else "NO CONFIRMA"
    meta = {k: v for k, v in bundle.items() if k not in ("model", "calibrator")}
    rep.update({"estudio": "Estudio 16 — confirmación de H16a (aviso en el s 55, clic a +5 s); pre-registro dc5ff77 y "
                           "nota de procedimiento del 2026-12-23",
                "modelo": meta, "equilibrio": 1 / (1 + PAGO), "alfa": 0.025,
                "velas_periodo": [dias()[0], dias()[-1]], "git_sha": git_sha(), "evaluado": str(hoy)})
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 16 (H16a): {rep['veredicto']} | {rep['criterios']}")
    return rep
