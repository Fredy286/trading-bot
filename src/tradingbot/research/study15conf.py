"""Confirmación del Estudio 15 (pre-registro del 2026-10-25 en docs/01 y nota de procedimiento del 2026-12-22, escrita
ANTES de este código y sin descargar velas posteriores al 2026-10-25): ¿el bloque de 6 variables medidas con velas de
1 s dentro de la vela de decisión mejora el GBM de BTC/USDT a 1 minuto con datos nuevos?

- Entrenamiento una vez: velas del 2025-10-26 al 2026-10-25 23:59 UTC, último 20 % para la calibración isotónica, con
  purga; referencia = `FEATURES`, prueba = `FEATURES` + `study15.SEC_FEATURES`, mismas filas.
- Evaluación: decisiones de 1 min del 2026-10-26 00:00 al 2027-01-17 23:59 UTC, `make_labels(h=1, d=1)`, binaria 85 %,
  empate reembolsado.
- Criterio 1: cuantil 5 % del remuestreo por días UTC de la mejora de log-loss (referencia − prueba) > 0. Criterio 2:
  EV de la política B de la prueba ≥ EV de la referencia. Los dos → CONFIRMA.

UNA sola vez, desde el 2027-01-19 (`tbot research study15conf`, por la cola de GitHub). Códigos: puerta de fecha → error;
ya evaluado → 0 sin descargar; archivo de 1 min o de 1 s aún sin publicar (≤ 14 días) o fallo de red → `SinEvaluar` (3).

Revisión independiente del 2026-12-25 (docs/01, notas comunes, 9; ningún criterio cambia): antes de bajar el año de
velas se comprueba que Binance ya publicó el 1 min y el 1 s del 2027-01-18 (`comprobar_ultimo_dia`); la espera por un
fallo de red lleva «::error::» y el tipo de error; el informe guarda las versiones de Python y de las librerías.
"""

from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from ..data.binance import velas_del_zip
from ..data.http import NotFound, get_bytes, make_session
from ..instruments import get_instrument
from .calibration import Calibrator
from .contracts import BinaryContract
from .experiment import git_sha, jsonable, load_config, versiones
from .features import FEATURES, compute_features
from .labels import make_labels
from .metrics import block_bootstrap_mean
from .models import fit_predict_proba
from .sin_evaluar import SinEvaluar
from .study3 import _read_klines, spot_bars
from .study7 import _policy
from .study12 import ERRORES_RED, _archivo, etiqueta_10s
from .study15 import SEC_FEATURES, minute_summary, sec_features
from .walkforward import Fold

ENT_INICIO = pd.Timestamp("2025-10-26", tz="UTC")
INICIO = pd.Timestamp("2026-10-26", tz="UTC")  # fin del entrenamiento (exclusivo) e inicio de las decisiones
FIN = pd.Timestamp("2027-01-18", tz="UTC")  # exclusivo: decisiones hasta la vela de las 2027-01-17 23:59
PUERTA = pd.Timestamp("2027-01-19", tz="UTC")
PLAZO_DIAS = 14
CALIB_FRAC = 0.2
HORIZON, ENTRY_DELAY = 1, 1
N_BOOT = 10_000
SEMILLA = 15
NIVEL = 0.90  # límite inferior = cuantil 5 % (nota de procedimiento, punto 6)
SIMBOLO = "BTCUSDT"
MESES_1M = [p.strftime("%Y-%m") for p in pd.period_range("2025-09", "2026-12", freq="M")]
DIAS_ENERO = [f"{d:%Y-%m-%d}" for d in pd.date_range("2027-01-01", "2027-01-18", freq="D")]
MESES_1S = [p.strftime("%Y-%m") for p in pd.period_range("2025-10", "2026-12", freq="M")]
CRUDO_DESDE = INICIO  # velas de 1 s sin resumir, solo para el clic a +10 s (punto 8)
DAILY = "https://data.binance.vision/data/spot/daily/klines/{s}/{i}/{s}-{i}-{p}.zip"
MONTHLY = "https://data.binance.vision/data/spot/monthly/klines/{s}/{i}/{s}-{i}-{p}.zip"
CACHE = Path("data/processed/estudio15conf")
# zip o CSV corrupto/cortado = fallo de red (nota, punto 9; revisión independiente del 2026-12-22)
ERRORES_DESCARGA = ERRORES_RED + (zlib.error, pd.errors.ParserError, pd.errors.EmptyDataError)
SALIDA = Path("results/estudio15/confirmacion.json")
REF_DESARROLLO = {"mejora_logloss": 0.00206, "politica_b_referencia": {"acierto": 0.5689, "ev": 0.048},
                  "politica_b_prueba": {"acierto": 0.5856, "ev": 0.079},
                  "clic_10s": {"referencia": 0.5396, "prueba": 0.5411}}


def ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


# ---------------------------------------------------------------- datos ----------------------------------------------

def _espera_o_error(hoy: pd.Timestamp, que: str, exc: Exception):
    if hoy < PUERTA + pd.Timedelta(days=PLAZO_DIAS):
        return SinEvaluar(f"Estudio 15: Binance aún no publica {que} ({exc}); se espera hasta "
                          f"{PUERTA + pd.Timedelta(days=PLAZO_DIAS):%Y-%m-%d}.")
    return SystemExit(f"Estudio 15: Binance no tiene {que} pasados {PLAZO_DIAS} días. No se evaluó nada: decidir en "
                      "una nota nueva de docs/01 y anotar en docs/04.")


def _red(que: str, exc: Exception) -> SinEvaluar:
    """Fallo de red, zip o CSV dañado (o de E/S): se espera (3) y la cola repite, como dice la nota (punto 9). El aviso
    empieza con «::error::» y nombra el tipo de error, como en el 43, para que en GitHub salga en rojo y un fallo que
    se repite no pase inadvertido (revisión del 2026-12-25). La espera normal por un 404 no lo lleva."""
    return SinEvaluar(f"::error::Estudio 15: falló la descarga de {que} ({type(exc).__name__}: {exc}); no se evaluó "
                      "nada, la cola lo repite.")


def cargar_1m(hoy: pd.Timestamp, cache: Path = CACHE, session=None) -> pd.DataFrame:
    """Velas de 1 min de BTC (formato de `study3._read_klines`)."""
    session = session or make_session()
    partes = []
    for p in MESES_1M + DIAS_ENERO:
        try:
            partes.append(_archivo(session, SIMBOLO, "1m", p, cache))
        except NotFound as exc:
            raise _espera_o_error(hoy, f"{SIMBOLO} 1m {p}", exc) from exc
        except ERRORES_DESCARGA as exc:
            raise _red(f"{SIMBOLO} 1m {p}", exc) from exc
    df = pd.concat(partes).sort_index()
    return df[~df.index.duplicated(keep="last")]


def _archivo_1s(session, periodo: str, cache: Path) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """(resumen por minuto, velas de 1 s desde `CRUDO_DESDE` o None) de un archivo de 1 s, con caché. Un zip sin
    archivos (`BadZipFile`), un CSV vacío o sin ninguna vela (`EmptyDataError`) o ilegible o con una fila incompleta
    (`ParserError`) es un archivo cortado, como en `study12._archivo` (`data.binance.velas_del_zip`): espera (3) como
    un «zip corrupto» (punto 9 de la nota del 15 y su precisión: «un CSV ilegible») y no se guarda nada en la caché.
    Antes daba IndexError o ValueError, un error (1) que la cola no repite (revisiones del 2026-12-25)."""
    fr = Path(cache) / SIMBOLO / "1s_resumen" / f"{periodo}.parquet"
    fc = Path(cache) / SIMBOLO / "1s" / f"{periodo}.parquet"
    fin_periodo = (pd.Period(periodo, freq="M").end_time if len(periodo) == 7
                   else pd.Timestamp(periodo) + pd.Timedelta(days=1)).tz_localize("UTC")
    crudo = fin_periodo > CRUDO_DESDE
    if fr.exists() and (not crudo or fc.exists()):
        return pd.read_parquet(fr), (pd.read_parquet(fc) if crudo else None)
    url = (MONTHLY if len(periodo) == 7 else DAILY).format(s=SIMBOLO, i="1s", p=periodo)
    sec = velas_del_zip(get_bytes(session, url, timeout=600), url, _read_klines)  # lector de `study15.download_month`
    res = minute_summary(sec)
    fr.parent.mkdir(parents=True, exist_ok=True)
    res.to_parquet(fr)
    cr = None
    if crudo:
        cr = sec.loc[sec.index >= CRUDO_DESDE, ["c"]]
        fc.parent.mkdir(parents=True, exist_ok=True)
        cr.to_parquet(fc)
    return res, cr


def cargar_1s(hoy: pd.Timestamp, cache: Path = CACHE, session=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(resumen por minuto de todo el periodo, velas de 1 s desde el 2026-10-26). Las velas de 1 s son obligatorias."""
    session = session or make_session()
    resumenes, crudos = [], []
    for p in MESES_1S + DIAS_ENERO:
        try:
            r, c = _archivo_1s(session, p, cache)
        except NotFound as exc:
            raise _espera_o_error(hoy, f"{SIMBOLO} 1s {p}", exc) from exc
        except ERRORES_DESCARGA as exc:
            raise _red(f"{SIMBOLO} 1s {p}", exc) from exc
        resumenes.append(r)
        if c is not None:
            crudos.append(c)
    res = pd.concat(resumenes).sort_index()
    cr = pd.concat(crudos).sort_index()
    return res[~res.index.duplicated(keep="last")], cr[~cr.index.duplicated(keep="last")]


def comprobar_ultimo_dia(hoy: pd.Timestamp, cache: Path = CACHE, session=None) -> None:
    """Antes de cualquier descarga grande: ¿ya publicó Binance el 1 min y el 1 s del último día que se necesita
    (2027-01-18)? Si no (404), la misma espera o error de `_espera_o_error`, sin bajar nada más; un fallo de red espera
    con «::error::» (revisión independiente del 2026-12-25; como `study16aconf.comprobar_ultimo_dia`). Usa las MISMAS
    funciones y la MISMA caché que `cargar_1m` y `cargar_1s`: lo que baja aquí no se vuelve a bajar."""
    session = session or make_session()
    ultimo = DIAS_ENERO[-1]
    for intervalo in ("1m", "1s"):
        try:
            if intervalo == "1m":
                _archivo(session, SIMBOLO, "1m", ultimo, cache)
            else:
                _archivo_1s(session, ultimo, cache)
        except NotFound as exc:
            raise _espera_o_error(hoy, f"{SIMBOLO} {intervalo} {ultimo}", exc) from exc
        except ERRORES_DESCARGA as exc:
            raise _red(f"{SIMBOLO} {intervalo} {ultimo}", exc) from exc


# ---------------------------------------------------------------- tabla ----------------------------------------------

def tabla(m1: pd.DataFrame, resumen: pd.DataFrame) -> pd.DataFrame:
    """Variables, etiqueta, fin de la etiqueta y q̂ causal por vela de BTC (como `study15.run`)."""
    bars = spot_bars(m1)
    pf = compute_features(bars)
    sf = sec_features(bars.index, resumen, np.exp(pf["lvol60"]))
    lab = make_labels(bars, HORIZON, ENTRY_DELAY, get_instrument(SIMBOLO).point)
    tie = (lab["dir"] == 0).astype(float).where(lab["dir"].notna())
    q_hat = tie.shift(HORIZON + ENTRY_DELAY).rolling(1440, min_periods=200).mean()
    t = pd.concat([pf[FEATURES], sf], axis=1)
    t["dir"] = lab["dir"]
    t["label_end"] = lab["label_end"]
    t["q_hat"] = q_hat
    t["faltan"] = resumen["faltan"].reindex(bars.index)
    return t


def entrenar(t: pd.DataFrame, cfg: dict, ent_inicio: pd.Timestamp, inicio: pd.Timestamp, fin: pd.Timestamp,
             log=print) -> pd.DataFrame:
    """Ajusta referencia y prueba una vez (mismas filas) y devuelve las decisiones de la evaluación con sus p."""
    st, ec = cfg["study"], cfg["execution"]
    cal_ini = (ent_inicio + (inicio - ent_inicio) * (1 - CALIB_FRAC)).floor("D")
    fold = Fold("estudio15", ent_inicio, cal_ini, inicio, fin)
    fit, cal, _ = fold.masks(t.index, t["label_end"])
    y = t["dir"].to_numpy()
    cols = FEATURES + SEC_FEATURES
    ok = t[cols].notna().all(axis=1).to_numpy()
    valid = ok & ~np.isnan(y) & (y != 0)
    fit_nt, cal_nt = fit & valid, cal & valid
    periodo = (t.index >= inicio) & (t.index < fin)
    ev = periodo & ok & ~np.isnan(y) & t["q_hat"].notna().to_numpy()
    y_fit, y_cal = (y[fit_nt] == 1).astype(int), (y[cal_nt] == 1).astype(int)
    out = pd.DataFrame({"dir": y[ev], "q_hat": t["q_hat"].to_numpy()[ev]}, index=t.index[ev])
    for nombre, c in (("p_ref", FEATURES), ("p_prueba", cols)):
        _, (pc, pt) = fit_predict_proba("gbm", t[fit_nt], y_fit, [t[cal_nt], t[ev]], seed=ec["seed"],
                                        max_rows=st["max_fit_rows"], features=c)
        out[nombre] = Calibrator().fit(pc, y_cal).transform(pt)
        log(f"  [{nombre}] ajuste={fit_nt.sum():,} calibración={cal_nt.sum():,} decisiones={ev.sum():,}")
    if len(out) and np.allclose(out["p_ref"].to_numpy(), out["p_prueba"].to_numpy()):
        raise RuntimeError("Estudio 15: los dos modelos predicen igual; el bloque de 1 s no llegó al ajuste (ítem 39). "
                           "No se escribió nada.")
    falt = t["faltan"].to_numpy(dtype=float)
    out.attrs["filas"] = {"ajuste": int(fit_nt.sum()), "calibracion": int(cal_nt.sum()),
                          "calibracion_desde": str(cal_ini), "decisiones": int(ev.sum()),
                          "minutos_del_periodo": int(periodo.sum()),
                          "minutos_sin_bloque_mas_de_10_s": int((periodo & (falt > 10)).sum()),
                          "minutos_sin_resumen_de_1_s": int((periodo & np.isnan(falt)).sum()),
                          "minutos_sin_variables_otra_causa": int((periodo & (falt <= 10) & ~ok).sum())}
    return out


# ---------------------------------------------------------------- evaluación -----------------------------------------

def _ll(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def evaluar(d: pd.DataFrame, contract: BinaryContract, margen: float, n_boot: int = N_BOOT) -> dict:
    """`d`: decisiones (índice = vela t UTC) con `dir`, `q_hat`, `p_ref`, `p_prueba` y, si hay, `dir10`."""
    yy = d["dir"].to_numpy()
    q = d["q_hat"].to_numpy()
    nt = yy != 0
    yb = (yy[nt] == 1).astype(int)
    pr, pp = d["p_ref"].to_numpy(), d["p_prueba"].to_numpy()
    ll_r, ll_p = _ll(pr[nt], yb), _ll(pp[nt], yb)
    dias = pd.DatetimeIndex(d.index[nt]).strftime("%Y-%m-%d")
    b = block_bootstrap_mean(ll_r - ll_p, dias, n_boot=n_boot, seed=SEMILLA, level=NIVEL)
    pol_r = _policy(pr, yy, q, contract, margen)
    pol_p = _policy(pp, yy, q, contract, margen)
    c1 = bool(b["lo"] > 0)
    c2 = bool(pol_p["ev"] is not None and pol_r["ev"] is not None and pol_p["ev"] >= pol_r["ev"])
    finde = pd.DatetimeIndex(d.index).dayofweek >= 5
    info = {
        "acierto_todas_sin_empate": {"referencia": float(np.mean((pr[nt] >= 0.5) == (yb == 1))) if nt.any() else None,
                                     "prueba": float(np.mean((pp[nt] >= 0.5) == (yb == 1))) if nt.any() else None},
        "logloss": {"referencia": float(ll_r.mean()) if nt.any() else None,
                    "prueba": float(ll_p.mean()) if nt.any() else None},
        "por_tipo_de_dia": {n: {"referencia": _policy(pr[m], yy[m], q[m], contract, margen),
                                "prueba": _policy(pp[m], yy[m], q[m], contract, margen)}
                            for n, m in (("entre_semana", ~finde), ("fin_de_semana", finde))},
        "referencia_desarrollo": REF_DESARROLLO,
    }
    if "dir10" in d:
        y10 = d["dir10"].to_numpy()
        m = ~np.isnan(y10)
        info["clic_10s"] = {"decisiones_con_precio": int(m.sum()),
                            "referencia": _policy(pr[m], y10[m], q[m], contract, margen),
                            "prueba": _policy(pp[m], y10[m], q[m], contract, margen)}
    crit = {"c1_mejora_logloss_cuantil_5_mayor_0": c1, "c2_ev_prueba_no_menor": c2}
    return {"decisiones": int(len(d)), "sin_empate": int(nt.sum()),
            "mejora_logloss": b["mean"], "cuantil_5": b["lo"], "remuestreo": {
                "n": n_boot, "semilla": SEMILLA, "bloque": "día UTC", "level": NIVEL, "lim_sup": b["hi"]},
            "politica_b": {"referencia": pol_r, "prueba": pol_p},
            "criterios": crit, "pasa": c1 and c2, "informativo": info}


def veredicto(r: dict) -> str:
    return "CONFIRMA" if r["pasa"] else "NO CONFIRMA"


def run(salida: Path | None = None, hoy: pd.Timestamp | None = None, cargar=None, cargar_seg=None, comprobar=None,
        n_boot: int = N_BOOT, log=print) -> dict | None:
    """`cargar`, `cargar_seg` y `comprobar` se pueden cambiar en las pruebas; sin ellos (la CLI y la cola) se usan
    `cargar_1m`, `cargar_1s` y `comprobar_ultimo_dia`."""
    hoy = hoy or ahora()
    if hoy < PUERTA:
        raise SystemExit(f"Estudio 15: las velas posteriores al 2026-10-25 están reservadas; se evalúa desde el "
                         f"{PUERTA:%Y-%m-%d}.")
    salida = Path(salida or SALIDA)
    if salida.exists():
        log(f"Estudio 15: ya se evaluó ({salida}); no se repite.")
        return None
    (comprobar or comprobar_ultimo_dia)(hoy)  # sin el 2027-01-18 publicado no se baja el año (revisión 2026-12-25)
    cfg = load_config("config/research.toml")  # solo se lee
    cc = cfg["contracts"]
    contract = BinaryContract(cc["binary_payout"], cc["binary_tie_rule"])
    m1 = (cargar or cargar_1m)(hoy)
    resumen, sec = (cargar_seg or cargar_1s)(hoy)  # todo descargado antes de entrenar
    d = entrenar(tabla(m1, resumen), cfg, ENT_INICIO, INICIO, FIN, log=log)
    d["dir10"] = etiqueta_10s(sec, pd.DatetimeIndex(d.index), get_instrument(SIMBOLO).point)
    r = evaluar(d, contract, cc["binary_ev_margin"], n_boot)
    rep = {"estudio": "Estudio 15 — bloque de velas de 1 s en el GBM de BTC 1 min: confirmación (pre-registro del "
                      "2026-10-25; nota de procedimiento del 2026-12-22)",
           "veredicto": veredicto(r), "H15": r,
           "entrenamiento": {"velas": [str(ENT_INICIO), str(INICIO)], **d.attrs.get("filas", {})},
           "decisiones_periodo": [str(INICIO), str(FIN)], "pago": cc["binary_payout"],
           "empate": cc["binary_tie_rule"], "margen_ev": cc["binary_ev_margin"],
           "git_sha": git_sha(), "versiones": versiones(),  # el modelo se entrena al evaluar (revisión 2026-12-25)
           "evaluado": str(hoy)}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 15: {rep['veredicto']} | mejora {r['mejora_logloss']:.6f} [cuantil 5 % {r['cuantil_5']:.6f}]"
        f" | EV ref {r['politica_b']['referencia']['ev']} vs prueba {r['politica_b']['prueba']['ev']}"
        f" | {r['criterios']}")
    return rep
