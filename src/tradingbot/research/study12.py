"""Confirmación del Estudio 12 (pre-registro del 2026-10-25 en docs/01 y nota de procedimiento del 2026-12-18, escrita
ANTES de este código y sin descargar velas posteriores al 2026-10-25): ¿añadir `eth_r1` y `eth_r5` (Estudio 7) al GBM de
BTC/USDT a 1 minuto mejora la predicción de la vela siguiente?

- Entrenamiento una vez: velas del 2025-10-26 al 2026-10-25 23:59 UTC, último 20 % para la calibración isotónica, con
  purga; referencia = `FEATURES`, prueba = `FEATURES` + `eth_r1` + `eth_r5`, mismas filas.
- Evaluación: decisiones de 1 min del 2026-10-26 00:00 al 2027-01-17 23:59 UTC, `make_labels(h=1, d=1)`, binaria 85 %,
  empate reembolsado.
- Criterio 1: límite inferior unilateral 95 % (cuantil 5 % del remuestreo por días UTC) de la mejora de log-loss
  (referencia − prueba) en las decisiones sin empate > 0. Criterio 2: EV de la política B de la prueba ≥ EV de la
  referencia, en las mismas decisiones. Los dos → CONFIRMA.

UNA sola vez, desde el 2027-01-19 (`tbot research study12`, por la cola de GitHub). Códigos: puerta de fecha → error;
ya evaluado → 0 sin descargar; archivo de 1 min aún sin publicar (≤ 14 días) o fallo de red → `SinEvaluar` (3).
Un zip o un CSV dañado o cortado cuenta como fallo de red; esa espera lleva `::error::` y el tipo de error, para que se
vea en GitHub (revisión independiente del 2026-12-25). El informe guarda las versiones de Python y de las librerías.
"""

from __future__ import annotations

import json
import zipfile
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import requests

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
from .study16 import _read_sec
from .study26 import last_before
from .study26 import label as label_sec
from .walkforward import Fold

ENT_INICIO = pd.Timestamp("2025-10-26", tz="UTC")
INICIO = pd.Timestamp("2026-10-26", tz="UTC")  # fin del entrenamiento (exclusivo) e inicio de las decisiones
FIN = pd.Timestamp("2027-01-18", tz="UTC")  # exclusivo: decisiones hasta la vela de las 2027-01-17 23:59
PUERTA = pd.Timestamp("2027-01-19", tz="UTC")
PLAZO_DIAS = 14
CALIB_FRAC = 0.2
ETH_VARS = ["eth_r1", "eth_r5"]
HORIZON, ENTRY_DELAY = 1, 1
N_BOOT = 10_000
SEMILLA = 12
NIVEL = 0.90  # límite inferior = cuantil 5 %: «unilateral del 95 %» (nota de procedimiento, punto 4)
LAT_S = 10
SIMBOLOS = ("BTCUSDT", "ETHUSDT")
MESES_1M = [p.strftime("%Y-%m") for p in pd.period_range("2025-09", "2026-12", freq="M")]
DIAS_1M = [f"{d:%Y-%m-%d}" for d in pd.date_range("2027-01-01", "2027-01-18", freq="D")]
MESES_1S = ["2026-11", "2026-12"]
DIAS_1S = ([f"{d:%Y-%m-%d}" for d in pd.date_range("2026-10-26", "2026-10-31", freq="D")] + DIAS_1M)
MONTHLY = "https://data.binance.vision/data/spot/monthly/klines/{s}/{i}/{s}-{i}-{p}.zip"
DAILY = "https://data.binance.vision/data/spot/daily/klines/{s}/{i}/{s}-{i}-{p}.zip"
CACHE = Path("data/processed/estudio12")
SALIDA = Path("results/estudio12/confirmacion.json")
REF_DESARROLLO = {"mejora_logloss": 0.00026, "acierto_politica_eth": 0.570, "acierto_politica_base": 0.558}
ERRORES_RED = (RuntimeError, ConnectionError, OSError, requests.RequestException, zipfile.BadZipFile)
# zip o CSV dañado o cortado = fallo de red, como en 15conf y H16a (revisión independiente del 2026-12-25)
ERRORES_DESCARGA = ERRORES_RED + (zlib.error, pd.errors.ParserError, pd.errors.EmptyDataError)


def ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


# ---------------------------------------------------------------- datos ----------------------------------------------

def _archivo(session, simbolo: str, intervalo: str, periodo: str, cache: Path) -> pd.DataFrame:
    """Un archivo de Binance (mensual si `periodo` es AAAA-MM, diario si es AAAA-MM-DD), con caché. NotFound si no
    existe. Un zip sin archivos (`BadZipFile`), un CSV vacío o sin ninguna vela (`EmptyDataError`) o ilegible o con una
    fila incompleta (`ParserError`) es un archivo cortado (`data.binance.velas_del_zip`): los cargadores lo tratan como
    fallo de red (espera, 3) y no se guarda nada en la caché."""
    f = Path(cache) / simbolo / intervalo / f"{periodo}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    url = (MONTHLY if len(periodo) == 7 else DAILY).format(s=simbolo, i=intervalo, p=periodo)
    df = velas_del_zip(get_bytes(session, url, timeout=300), url, _read_klines if intervalo == "1m" else _read_sec)
    f.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(f)
    return df


def cargar_1m(hoy: pd.Timestamp, cache: Path = CACHE, session=None) -> dict[str, pd.DataFrame]:
    """Velas de 1 min (formato de `study3._read_klines`) de BTC y ETH. Sin publicar: espera (3) hasta 14 días después
    de la puerta; luego error. Fallo de red o zip/CSV dañado: espera (3) con `::error::` visible."""
    session = session or make_session()
    out = {}
    for s in SIMBOLOS:
        partes = []
        for p in MESES_1M + DIAS_1M:
            try:
                partes.append(_archivo(session, s, "1m", p, cache))
            except NotFound as exc:
                if hoy < PUERTA + pd.Timedelta(days=PLAZO_DIAS):
                    raise SinEvaluar(f"Estudio 12: Binance aún no publica {s} 1m {p} ({exc}); se espera hasta "
                                     f"{PUERTA + pd.Timedelta(days=PLAZO_DIAS):%Y-%m-%d}.") from exc
                raise SystemExit(f"Estudio 12: Binance no tiene {s} 1m {p} pasados {PLAZO_DIAS} días. No se evaluó "
                                 "nada: decidir en una nota nueva de docs/01 y anotar en docs/04.") from exc
            except ERRORES_DESCARGA as exc:
                raise SinEvaluar(f"::error::Estudio 12: falló la descarga de {s} 1m {p} ({type(exc).__name__}: "
                                 f"{exc}); no se evaluó nada, la cola lo repite.") from exc
        df = pd.concat(partes).sort_index()
        out[s] = df[~df.index.duplicated(keep="last")]
    return out


def cargar_1s(cache: Path = CACHE, session=None) -> pd.DataFrame | None:
    """Velas de 1 s de BTC para lo informativo (+10 s). Si falta un archivo → None (no disponible). Red o zip/CSV
    dañado: espera (3) con `::error::` visible."""
    session = session or make_session()
    partes = []
    for p in MESES_1S + DIAS_1S:
        try:
            partes.append(_archivo(session, "BTCUSDT", "1s", p, cache))
        except NotFound:
            return None
        except ERRORES_DESCARGA as exc:
            raise SinEvaluar(f"::error::Estudio 12: falló la descarga de BTCUSDT 1s {p} ({type(exc).__name__}: "
                             f"{exc}); no se evaluó nada, la cola lo repite.") from exc
    df = pd.concat(partes).sort_index()
    return df[~df.index.duplicated(keep="last")]


# ---------------------------------------------------------------- tabla ----------------------------------------------

def eth_vars(btc_index: pd.DatetimeIndex, eth_bars: pd.DataFrame) -> pd.DataFrame:
    """`eth_r1` y `eth_r5` con la fórmula exacta de `study7.prepare` (ETH alineado a los minutos de BTC)."""
    eth = eth_bars.reindex(btc_index)
    elc = np.log(eth["c"])
    evol = elc.diff().rolling(60, min_periods=50).std()
    evol = evol.where(evol > 0)
    return pd.DataFrame({"eth_r1": (elc - elc.shift(1)) / evol,
                         "eth_r5": (elc - elc.shift(5)) / (evol * np.sqrt(5))}, index=btc_index)


def tabla(m1: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Variables, etiqueta, fin de la etiqueta y q̂ causal por vela de BTC (como `study7.prepare`)."""
    inst = get_instrument("BTCUSDT")
    bars = spot_bars(m1["BTCUSDT"])
    eth = spot_bars(m1["ETHUSDT"])
    pf = compute_features(bars)
    lab = make_labels(bars, HORIZON, ENTRY_DELAY, inst.point)
    tie = (lab["dir"] == 0).astype(float).where(lab["dir"].notna())
    q_hat = tie.shift(HORIZON + ENTRY_DELAY).rolling(1440, min_periods=200).mean()
    t = pd.concat([pf[FEATURES], eth_vars(bars.index, eth)], axis=1)
    t["dir"] = lab["dir"]
    t["label_end"] = lab["label_end"]
    t["q_hat"] = q_hat
    return t


def entrenar(t: pd.DataFrame, cfg: dict, ent_inicio: pd.Timestamp, inicio: pd.Timestamp, fin: pd.Timestamp,
             log=print) -> pd.DataFrame:
    """Ajusta referencia y prueba una vez (mismas filas) y devuelve las decisiones de la evaluación con sus p."""
    st, ec = cfg["study"], cfg["execution"]
    cal_ini = (ent_inicio + (inicio - ent_inicio) * (1 - CALIB_FRAC)).floor("D")
    fold = Fold("estudio12", ent_inicio, cal_ini, inicio, fin)
    fit, cal, _ = fold.masks(t.index, t["label_end"])
    y = t["dir"].to_numpy()
    cols_eth = FEATURES + ETH_VARS
    ok = t[cols_eth].notna().all(axis=1).to_numpy()
    valid = ok & ~np.isnan(y) & (y != 0)
    fit_nt, cal_nt = fit & valid, cal & valid
    # Evaluación: t en [inicio, fin), todas las variables, etiqueta y q̂ (las mismas decisiones para los dos).
    ev = ((t.index >= inicio) & (t.index < fin) & ok & ~np.isnan(y) & t["q_hat"].notna().to_numpy())
    y_fit, y_cal = (y[fit_nt] == 1).astype(int), (y[cal_nt] == 1).astype(int)
    out = pd.DataFrame({"dir": y[ev], "q_hat": t["q_hat"].to_numpy()[ev]}, index=t.index[ev])
    for nombre, cols in (("p_ref", FEATURES), ("p_eth", cols_eth)):
        _, (pc, pt) = fit_predict_proba("gbm", t[fit_nt], y_fit, [t[cal_nt], t[ev]], seed=ec["seed"],
                                        max_rows=st["max_fit_rows"], features=cols)
        out[nombre] = Calibrator().fit(pc, y_cal).transform(pt)
        log(f"  [{nombre}] ajuste={fit_nt.sum():,} calibración={cal_nt.sum():,} decisiones={ev.sum():,}")
    out.attrs["filas"] = {"ajuste": int(fit_nt.sum()), "calibracion": int(cal_nt.sum()),
                          "calibracion_desde": str(cal_ini), "decisiones": int(ev.sum())}
    return out


def etiqueta_10s(sec: pd.DataFrame, minutos: pd.DatetimeIndex, tick: float) -> np.ndarray:
    """Clic a +10 s: entrada = último precio antes de t + 70 s, salida = el de t + 130 s (hueco ≤ 5 s), medio tic."""
    r = last_before(sec, minutos, [60 + LAT_S, 120 + LAT_S])
    return label_sec(r[f"R{60 + LAT_S}"].to_numpy(), r[f"R{120 + LAT_S}"].to_numpy(), tick)


# ---------------------------------------------------------------- evaluación -----------------------------------------

def _ll(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def evaluar(d: pd.DataFrame, contract: BinaryContract, margen: float, n_boot: int = N_BOOT) -> dict:
    """`d`: decisiones (índice = vela t UTC) con `dir`, `q_hat`, `p_ref`, `p_eth` y, si hay, `dir10`."""
    yy = d["dir"].to_numpy()
    q = d["q_hat"].to_numpy()
    nt = yy != 0
    yb = (yy[nt] == 1).astype(int)
    pr, pe = d["p_ref"].to_numpy(), d["p_eth"].to_numpy()
    ll_r, ll_e = _ll(pr[nt], yb), _ll(pe[nt], yb)
    dias = pd.DatetimeIndex(d.index[nt]).strftime("%Y-%m-%d")
    b = block_bootstrap_mean(ll_r - ll_e, dias, n_boot=n_boot, seed=SEMILLA, level=NIVEL)
    pol_r = _policy(pr, yy, q, contract, margen)
    pol_e = _policy(pe, yy, q, contract, margen)
    c1 = bool(b["lo"] > 0)
    c2 = bool(pol_e["ev"] is not None and pol_r["ev"] is not None and pol_e["ev"] >= pol_r["ev"])
    finde = pd.DatetimeIndex(d.index).dayofweek >= 5
    info = {
        "acierto_todas_sin_empate": {"referencia": float(np.mean((pr[nt] >= 0.5) == (yb == 1))) if nt.any() else None,
                                     "eth": float(np.mean((pe[nt] >= 0.5) == (yb == 1))) if nt.any() else None},
        "logloss": {"referencia": float(ll_r.mean()) if nt.any() else None,
                    "eth": float(ll_e.mean()) if nt.any() else None},
        "por_tipo_de_dia": {n: {"referencia": _policy(pr[m], yy[m], q[m], contract, margen),
                                "eth": _policy(pe[m], yy[m], q[m], contract, margen)}
                            for n, m in (("entre_semana", ~finde), ("fin_de_semana", finde))},
        "referencia_desarrollo_estudio7": REF_DESARROLLO,
    }
    if "dir10" in d:
        y10 = d["dir10"].to_numpy()
        m = ~np.isnan(y10)
        info["clic_10s"] = {"decisiones_con_precio": int(m.sum()),
                            "referencia": _policy(pr[m], y10[m], q[m], contract, margen),
                            "eth": _policy(pe[m], y10[m], q[m], contract, margen)}
    else:
        info["clic_10s"] = "no disponible (faltan velas de 1 s de Binance; nota de procedimiento, punto 7)"
    crit = {"c1_mejora_logloss_lim_inf_95_unilateral_mayor_0": c1, "c2_ev_eth_no_menor": c2}
    return {"decisiones": int(len(d)), "sin_empate": int(nt.sum()),
            "mejora_logloss": b["mean"], "lim_inf_95_unilateral": b["lo"], "remuestreo": {
                "n": n_boot, "semilla": SEMILLA, "bloque": "día UTC", "level": NIVEL, "lim_sup": b["hi"]},
            "politica_b": {"referencia": pol_r, "eth": pol_e},
            "criterios": crit, "pasa": c1 and c2, "informativo": info}


def veredicto(r: dict) -> str:
    return "CONFIRMA" if r["pasa"] else "NO CONFIRMA"


def run(salida: Path | None = None, hoy: pd.Timestamp | None = None, cargar=None, cargar_seg=None,
        n_boot: int = N_BOOT, log=print) -> dict | None:
    hoy = hoy or ahora()
    if hoy < PUERTA:
        raise SystemExit(f"Estudio 12: las velas posteriores al 2026-10-25 están reservadas; se evalúa desde el "
                         f"{PUERTA:%Y-%m-%d}.")
    salida = Path(salida or SALIDA)
    if salida.exists():
        log(f"Estudio 12: ya se evaluó ({salida}); no se repite.")
        return None
    cfg = load_config("config/research.toml")  # solo se lee
    cc = cfg["contracts"]
    contract = BinaryContract(cc["binary_payout"], cc["binary_tie_rule"])
    m1 = (cargar or cargar_1m)(hoy)
    sec = (cargar_seg or cargar_1s)()  # antes de entrenar: un fallo de red sale con 3 sin haber calculado nada
    d = entrenar(tabla(m1), cfg, ENT_INICIO, INICIO, FIN, log=log)
    if sec is not None:
        d["dir10"] = etiqueta_10s(sec, pd.DatetimeIndex(d.index), get_instrument("BTCUSDT").point)
    r = evaluar(d, contract, cc["binary_ev_margin"], n_boot)
    rep = {"estudio": "Estudio 12 — ETH (eth_r1, eth_r5) en el GBM de BTC 1 min: confirmación (pre-registro del "
                      "2026-10-25; nota de procedimiento del 2026-12-18)",
           "veredicto": veredicto(r), "H12": r,
           "entrenamiento": {"velas": [str(ENT_INICIO), str(INICIO)], **d.attrs.get("filas", {})},
           "decisiones_periodo": [str(INICIO), str(FIN)], "pago": cc["binary_payout"],
           "empate": cc["binary_tie_rule"], "margen_ev": cc["binary_ev_margin"],
           "git_sha": git_sha(), "versiones": versiones(), "evaluado": str(hoy)}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 12: {rep['veredicto']} | mejora {r['mejora_logloss']:.6f} [lím. inf. {r['lim_inf_95_unilateral']:.6f}]"
        f" | EV ref {r['politica_b']['referencia']['ev']} vs eth {r['politica_b']['eth']['ev']} | {r['criterios']}")
    return rep
