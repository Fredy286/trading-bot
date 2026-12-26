"""Confirmación del Estudio 14 (pre-registro del 2026-10-25 en docs/01 y nota de procedimiento del 2026-12-21, escrita
ANTES de este código y sin descargar velas posteriores al 2026-10-25).

- H14a, selector multimoneda del Estudio 13 (BTC, ETH, SOL, BNB, XRP, DOGE, ADA): en cada minuto, la candidata de mayor
  EV estimado (política B: EV ≥ 0,02, binaria 85 %, empate reembolsado). Criterios: Wilson 95 % > 54,05 %; cuantil
  2,5 % del remuestreo por semanas ISO del EV por operación > 0; EV total por día (definición de `study13._stats`) ≥ el
  de BTC sola.
- H14b, XRP sola con la política B: los dos primeros criterios.
- Bonferroni: α = 0,025 por hipótesis (Wilson 95 % bilateral = 2,5 % por abajo; cuantil 2,5 %).
- Entrenamiento una vez por moneda: velas del 2025-10-26 al 2026-10-25 23:59 UTC, último 20 % para la calibración
  isotónica, con purga. Decisiones: velas de 1 min del 2026-10-26 00:00 al 2027-01-17 23:59 UTC.

UNA sola vez, desde el 2027-01-19 (`tbot research study14`, por la cola de GitHub). Códigos: puerta de fecha → error;
ya evaluado → 0 sin descargar; archivo de 1 min aún sin publicar (≤ 14 días) o fallo de red → `SinEvaluar` (3).
Un zip o un CSV dañado o cortado cuenta como fallo de red (`study12.ERRORES_DESCARGA`); esa espera lleva `::error::` y
el tipo de error, para que se vea en GitHub (revisión independiente del 2026-12-25). El informe guarda las versiones de
Python y de las librerías.

El EV estimado se guarda en float64 (el Estudio 13 lo guardaba en float32 para ahorrar disco; la diferencia solo
podría mover casos a menos de 1e-7 del margen o del empate entre monedas).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..data.http import NotFound, make_session
from ..instruments import get_instrument
from .calibration import Calibrator
from .contracts import BinaryContract
from .experiment import git_sha, jsonable, load_config, versiones
from .features import FEATURES, compute_features
from .labels import make_labels
from .metrics import block_bootstrap_mean, wilson
from .models import fit_predict_proba
from .sin_evaluar import SinEvaluar
from .study3 import spot_bars
from .study12 import DIAS_1M, DIAS_1S, ERRORES_DESCARGA, MESES_1M, MESES_1S, _archivo
from .study13 import UNIVERSE
from .study26 import last_before
from .study26 import label as label_sec
from .walkforward import Fold

ENT_INICIO = pd.Timestamp("2025-10-26", tz="UTC")
INICIO = pd.Timestamp("2026-10-26", tz="UTC")  # fin del entrenamiento (exclusivo) e inicio de las decisiones
FIN = pd.Timestamp("2027-01-18", tz="UTC")  # exclusivo: decisiones hasta la vela de las 2027-01-17 23:59
PUERTA = pd.Timestamp("2027-01-19", tz="UTC")
PLAZO_DIAS = 14
CALIB_FRAC = 0.2
HORIZON, ENTRY_DELAY = 1, 1
N_BOOT = 10_000
SEMILLA = 14
NIVEL = 0.95  # límite inferior = cuantil 2,5 % exacto (nota de procedimiento, punto 6)
LAT_S = 10
BTC, XRP = "BTCUSDT", "XRPUSDT"
CACHE = Path("data/processed/estudio14")
SALIDA = Path("results/estudio14/confirmacion.json")
REF_DESARROLLO = {"selector": {"acierto": 0.5672, "ev": 0.0418, "ev_total_por_dia": 19.99},
                  "btc_sola": {"acierto": 0.5660, "ev": 0.0437, "ev_total_por_dia": 7.18},
                  "xrp_sola": {"acierto": 0.5746, "ev": 0.0526, "ev_total_por_dia": 13.86}}


def ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


# ---------------------------------------------------------------- datos ----------------------------------------------

def cargar_1m(hoy: pd.Timestamp, cache: Path = CACHE, session=None) -> dict[str, pd.DataFrame]:
    """Velas de 1 min (formato de `study3._read_klines`) de las 7 monedas. Sin publicar: espera (3) hasta 14 días
    después de la puerta; luego error. Fallo de red o zip/CSV dañado: espera (3) con `::error::` visible."""
    session = session or make_session()
    out = {}
    for s in UNIVERSE:
        partes = []
        for p in MESES_1M + DIAS_1M:
            try:
                partes.append(_archivo(session, s, "1m", p, cache))
            except NotFound as exc:
                if hoy < PUERTA + pd.Timedelta(days=PLAZO_DIAS):
                    raise SinEvaluar(f"Estudio 14: Binance aún no publica {s} 1m {p} ({exc}); se espera hasta "
                                     f"{PUERTA + pd.Timedelta(days=PLAZO_DIAS):%Y-%m-%d}.") from exc
                raise SystemExit(f"Estudio 14: Binance no tiene {s} 1m {p} pasados {PLAZO_DIAS} días. No se evaluó "
                                 "nada: decidir en una nota nueva de docs/01 y anotar en docs/04.") from exc
            except ERRORES_DESCARGA as exc:
                raise SinEvaluar(f"::error::Estudio 14: falló la descarga de {s} 1m {p} ({type(exc).__name__}: "
                                 f"{exc}); no se evaluó nada, la cola lo repite.") from exc
        df = pd.concat(partes).sort_index()
        out[s] = df[~df.index.duplicated(keep="last")]
    return out


def cargar_1s(simbolo: str, cache: Path = CACHE, session=None) -> pd.DataFrame | None:
    """Velas de 1 s de una moneda para lo informativo (+10 s). Si falta un archivo → None. Red o zip/CSV dañado:
    espera (3) con `::error::` visible."""
    session = session or make_session()
    partes = []
    for p in MESES_1S + DIAS_1S:
        try:
            partes.append(_archivo(session, simbolo, "1s", p, cache))
        except NotFound:
            return None
        except ERRORES_DESCARGA as exc:
            raise SinEvaluar(f"::error::Estudio 14: falló la descarga de {simbolo} 1s {p} ({type(exc).__name__}: "
                             f"{exc}); no se evaluó nada, la cola lo repite.") from exc
    df = pd.concat(partes).sort_index()
    return df[~df.index.duplicated(keep="last")]


# ---------------------------------------------------------------- tabla y modelo -------------------------------------

def tabla(raw: pd.DataFrame, simbolo: str) -> pd.DataFrame:
    """`FEATURES`, etiqueta, fin de la etiqueta y q̂ causal por vela de una moneda (como `study13.coin_probabilities`)."""
    bars = spot_bars(raw)
    pf = compute_features(bars)
    lab = make_labels(bars, HORIZON, ENTRY_DELAY, get_instrument(simbolo).point)
    tie = (lab["dir"] == 0).astype(float).where(lab["dir"].notna())
    t = pf[FEATURES].copy()
    t["dir"] = lab["dir"]
    t["label_end"] = lab["label_end"]
    t["q_hat"] = tie.shift(HORIZON + ENTRY_DELAY).rolling(1440, min_periods=200).mean()
    return t


def mascara_decisiones(t: pd.DataFrame, inicio: pd.Timestamp, fin: pd.Timestamp) -> np.ndarray:
    """Velas t en [inicio, fin) con todas las `FEATURES`, etiqueta y q̂ (nota de procedimiento, punto 3)."""
    return ((t.index >= inicio) & (t.index < fin) & t[FEATURES].notna().all(axis=1).to_numpy()
            & t["dir"].notna().to_numpy() & t["q_hat"].notna().to_numpy())


def sin_etiqueta(t: pd.DataFrame, inicio: pd.Timestamp, fin: pd.Timestamp) -> int:
    """Minutos de la ventana con `FEATURES` y q̂ pero sin etiqueta (informativo)."""
    m = ((t.index >= inicio) & (t.index < fin) & t[FEATURES].notna().all(axis=1).to_numpy()
         & t["q_hat"].notna().to_numpy() & t["dir"].isna().to_numpy())
    return int(m.sum())


def entrenar(t: pd.DataFrame, cfg: dict, ent_inicio: pd.Timestamp, inicio: pd.Timestamp, fin: pd.Timestamp,
             simbolo: str = "", log=print) -> pd.DataFrame:
    """Ajusta el GBM de una moneda una vez y devuelve sus decisiones (`dir`, `q_hat`, `p` y, si hay, `dir10`)."""
    st, ec = cfg["study"], cfg["execution"]
    cal_ini = (ent_inicio + (inicio - ent_inicio) * (1 - CALIB_FRAC)).floor("D")
    fold = Fold(f"estudio14-{simbolo}", ent_inicio, cal_ini, inicio, fin)
    fit, cal, _ = fold.masks(t.index, t["label_end"])
    y = t["dir"].to_numpy()
    ok = t[FEATURES].notna().all(axis=1).to_numpy()
    valid = ok & ~np.isnan(y) & (y != 0)
    fit_nt, cal_nt = fit & valid, cal & valid
    ev = mascara_decisiones(t, inicio, fin)
    _, (pc, pt) = fit_predict_proba("gbm", t[fit_nt], (y[fit_nt] == 1).astype(int), [t[cal_nt], t[ev]],
                                    seed=ec["seed"], max_rows=st["max_fit_rows"], features=FEATURES)
    out = pd.DataFrame({"dir": y[ev], "q_hat": t["q_hat"].to_numpy()[ev]}, index=t.index[ev])
    out["p"] = Calibrator().fit(pc, (y[cal_nt] == 1).astype(int)).transform(pt)
    if "dir10" in t:
        out["dir10"] = t["dir10"].to_numpy()[ev]
    out.attrs["filas"] = {"ajuste": int(fit_nt.sum()), "calibracion": int(cal_nt.sum()),
                          "calibracion_desde": str(cal_ini), "decisiones": int(ev.sum())}
    log(f"  [{simbolo}] ajuste={fit_nt.sum():,} calibración={cal_nt.sum():,} decisiones={ev.sum():,}")
    return out


def etiqueta_10s(sec: pd.DataFrame, minutos: pd.DatetimeIndex, tick: float) -> np.ndarray:
    """Clic a +10 s: entrada = último precio antes de t + 70 s, salida = el de t + 130 s (hueco ≤ 5 s), medio tic."""
    r = last_before(sec, minutos, [60 + LAT_S, 120 + LAT_S])
    return label_sec(r[f"R{60 + LAT_S}"].to_numpy(), r[f"R{120 + LAT_S}"].to_numpy(), tick)


# ---------------------------------------------------------------- política, selector y estadísticas ------------------

def politica(d: pd.DataFrame, contract: BinaryContract) -> pd.DataFrame:
    """Lado (el más probable) y EV estimado de cada decisión de una moneda (política B del Estudio 13)."""
    p = d["p"].to_numpy(dtype=float)
    lado = np.where(p >= 0.5, 1, -1)
    p_lado = np.where(lado == 1, p, 1 - p)
    out = d.copy()
    out["lado"] = lado
    out["ev_est"] = contract.ev(p_lado, d["q_hat"].to_numpy(dtype=float))
    return out


def seleccionar(per: dict[str, pd.DataFrame], margen: float) -> pd.DataFrame:
    """En cada minuto, la candidata (EV estimado ≥ margen) de mayor EV estimado; empate → la primera de `UNIVERSE`."""
    orden = [s for s in UNIVERSE if s in per]
    ev = pd.concat({s: per[s]["ev_est"] for s in orden}, axis=1, sort=True)
    evm = ev.where(ev >= margen)
    has = evm.notna().any(axis=1).to_numpy()
    rows = ev.index[has]
    if not len(rows):
        return pd.DataFrame({"moneda": pd.Series(dtype=object), "lado": pd.Series(dtype=float),
                             "dir": pd.Series(dtype=float), "dir10": pd.Series(dtype=float)},
                            index=pd.DatetimeIndex([], tz="UTC"))
    pick = evm.loc[rows].astype(float).idxmax(axis=1)
    sel = pd.DataFrame({"moneda": pick.to_numpy()}, index=rows)
    for c in ("lado", "dir", "dir10"):
        tab = pd.concat({s: per[s][c] if c in per[s] else pd.Series(np.nan, index=per[s].index) for s in orden},
                        axis=1, sort=True).reindex(rows)
        sel[c] = tab.to_numpy(dtype=float)[np.arange(len(rows)), tab.columns.get_indexer(pick)]
    return sel


def estadisticas(dirs: np.ndarray, lados: np.ndarray, tiempos: pd.DatetimeIndex, contract: BinaryContract,
                 n_boot: int, dias_periodo: int) -> dict:
    """Acierto, Wilson, EV por operación con su remuestreo semanal y EV total por día (definiciones del Estudio 13)."""
    dirs, lados = np.asarray(dirs, float), np.asarray(lados, float)
    tiempos = pd.DatetimeIndex(tiempos)
    res = dirs * lados
    pnl = np.where(res == 0, contract.tie_value, np.where(res > 0, contract.payout, -1.0))
    n_all = len(res)
    nt = res != 0
    wins, n = int((res > 0).sum()), int(nt.sum())
    lo, hi = wilson(wins, n) if n else (float("nan"), float("nan"))
    if n_all:
        b = block_bootstrap_mean(pnl, tiempos.strftime("%G-%V"), n_boot=n_boot, seed=SEMILLA, level=NIVEL)
    else:
        b = {"mean": None, "lo": float("nan"), "hi": float("nan"), "p_le_0": 1.0}
    dias_con = len(set(tiempos.strftime("%Y-%m-%d")))
    return {"operaciones": n_all, "sin_empate": n, "aciertos": wins, "acierto": wins / n if n else None,
            "lo95": float(lo), "hi95": float(hi), "ev": b["mean"], "ev_cuantil_2_5": float(b["lo"]),
            "ev_cuantil_97_5": float(b["hi"]), "p_ev_le_0": b["p_le_0"],
            "dias_con_operaciones": dias_con, "operaciones_por_dia": n_all / dias_con if dias_con else 0.0,
            "ev_total_por_dia": float(pnl.sum() / dias_con) if dias_con else 0.0,
            "ev_total_por_dia_periodo": float(pnl.sum() / dias_periodo)}


def _criterios_comunes(s: dict, contract: BinaryContract) -> dict:
    eq = 1 / (1 + contract.payout)
    return {"c1_wilson_mayor_equilibrio": bool(s["sin_empate"] > 0 and s["lo95"] > eq),
            "c2_cuantil_2_5_ev_mayor_0": bool(s["sin_empate"] > 0 and s["ev_cuantil_2_5"] > 0)}


def _partes(d: pd.DataFrame, lados_col: str, contract, n_boot, dias_periodo) -> dict:
    """Entre semana / fin de semana UTC (informativo)."""
    finde = pd.DatetimeIndex(d.index).dayofweek >= 5
    return {n: estadisticas(d["dir"].to_numpy()[m], d[lados_col].to_numpy()[m], d.index[m], contract, n_boot,
                            dias_periodo)
            for n, m in (("entre_semana", ~finde), ("fin_de_semana", finde))}


def _clic10(d: pd.DataFrame, disponible: bool, contract, n_boot, dias_periodo):
    if not disponible or "dir10" not in d:
        return "no disponible (faltan velas de 1 s de Binance; nota de procedimiento, punto 9)"
    m = d["dir10"].notna().to_numpy()
    return {"decisiones_con_precio": int(m.sum()),
            **estadisticas(d["dir10"].to_numpy()[m], d["lado"].to_numpy()[m], d.index[m], contract, n_boot,
                           dias_periodo)}


def evaluar(per: dict[str, pd.DataFrame], contract: BinaryContract, margen: float, n_boot: int = N_BOOT,
            dias_periodo: int | None = None, sin_1s: tuple[str, ...] = ()) -> dict:
    """`per`: decisiones por moneda (índice = vela t UTC) con `dir`, `q_hat`, `p` y, si hay, `dir10`."""
    dias_periodo = dias_periodo or int((FIN - INICIO) / pd.Timedelta(days=1))
    pol = {s: politica(d, contract) for s, d in per.items()}
    sel = seleccionar(pol, margen)
    solas = {s: d[d["ev_est"] >= margen] for s, d in pol.items()}
    s_sel = estadisticas(sel["dir"].to_numpy(), sel["lado"].to_numpy(), sel.index, contract, n_boot, dias_periodo)
    s_btc = estadisticas(solas[BTC]["dir"].to_numpy(), solas[BTC]["lado"].to_numpy(), solas[BTC].index, contract,
                         n_boot, dias_periodo)
    s_xrp = estadisticas(solas[XRP]["dir"].to_numpy(), solas[XRP]["lado"].to_numpy(), solas[XRP].index, contract,
                         n_boot, dias_periodo)
    ca = _criterios_comunes(s_sel, contract)
    ca["c3_ev_total_por_dia_no_menor_que_btc"] = bool(s_sel["ev_total_por_dia"] >= s_btc["ev_total_por_dia"])
    cb = _criterios_comunes(s_xrp, contract)
    elegidas = sorted(set(sel["moneda"]))
    falta_sel = [s for s in elegidas if s in sin_1s]
    info = {
        "elecciones_por_moneda": {s: int(v) for s, v in sel["moneda"].value_counts().items()},
        "ev_total_por_dia_periodo": {"selector": s_sel["ev_total_por_dia_periodo"],
                                     "btc_sola": s_btc["ev_total_por_dia_periodo"], "dias_periodo": dias_periodo},
        "por_tipo_de_dia": {"selector": _partes(sel, "lado", contract, n_boot, dias_periodo),
                            "btc_sola": _partes(solas[BTC], "lado", contract, n_boot, dias_periodo),
                            "xrp_sola": _partes(solas[XRP], "lado", contract, n_boot, dias_periodo)},
        "clic_10s": {
            "selector": (f"no disponible (sin velas de 1 s de {', '.join(falta_sel)})" if falta_sel
                         else _clic10(sel, True, contract, n_boot, dias_periodo)),
            "btc_sola": _clic10(solas[BTC], BTC not in sin_1s, contract, n_boot, dias_periodo),
            "xrp_sola": _clic10(solas[XRP], XRP not in sin_1s, contract, n_boot, dias_periodo),
            "monedas_sin_1s": list(sin_1s)},
        "cada_moneda_sola": {s: estadisticas(d["dir"].to_numpy(), d["lado"].to_numpy(), d.index, contract, n_boot,
                                             dias_periodo) for s, d in solas.items()},
        "acierto_todas_sin_empate": {s: (float(np.mean((d["p"].to_numpy()[d["dir"].to_numpy() != 0] >= 0.5)
                                                       == (d["dir"].to_numpy()[d["dir"].to_numpy() != 0] == 1)))
                                         if (d["dir"].to_numpy() != 0).any() else None) for s, d in per.items()},
        "referencia_desarrollo_estudio13": REF_DESARROLLO,
    }
    return {"H14a": {"selector": s_sel, "btc_sola": s_btc, "criterios": ca, "pasa": all(ca.values())},
            "H14b": {"xrp_sola": s_xrp, "criterios": cb, "pasa": all(cb.values())},
            "remuestreo": {"n": n_boot, "semilla": SEMILLA, "bloque": "semana ISO (%G-%V) de t", "level": NIVEL},
            "informativo": info}


def veredicto(h: dict) -> str:
    return "APRUEBA" if h["pasa"] else "NO APRUEBA"


def run(salida: Path | None = None, hoy: pd.Timestamp | None = None, cargar=None, cargar_seg=None,
        n_boot: int = N_BOOT, log=print) -> dict | None:
    hoy = hoy or ahora()
    if hoy < PUERTA:
        raise SystemExit(f"Estudio 14: las velas posteriores al 2026-10-25 están reservadas; se evalúa desde el "
                         f"{PUERTA:%Y-%m-%d}.")
    salida = Path(salida or SALIDA)
    if salida.exists():
        log(f"Estudio 14: ya se evaluó ({salida}); no se repite.")
        return None
    cfg = load_config("config/research.toml")  # solo se lee
    cc = cfg["contracts"]
    contract = BinaryContract(cc["binary_payout"], cc["binary_tie_rule"])
    m1 = (cargar or cargar_1m)(hoy)
    tablas = {s: tabla(m1[s], s) for s in UNIVERSE}
    del m1
    # Velas de 1 s ANTES de entrenar (un fallo de red sale con 3 sin haber calculado nada); una moneda a la vez.
    sin_1s = []
    for s in UNIVERSE:
        sec = (cargar_seg or cargar_1s)(s)
        t = tablas[s]
        m = mascara_decisiones(t, INICIO, FIN)
        t["dir10"] = np.nan
        if sec is None:
            sin_1s.append(s)
            continue
        if not m.any():
            continue
        t.loc[m, "dir10"] = etiqueta_10s(sec, pd.DatetimeIndex(t.index[m]), get_instrument(s).point)
        del sec
    per, filas, sin_et = {}, {}, {}
    for s in UNIVERSE:
        sin_et[s] = sin_etiqueta(tablas[s], INICIO, FIN)
        per[s] = entrenar(tablas[s], cfg, ENT_INICIO, INICIO, FIN, simbolo=s, log=log)
        filas[s] = per[s].attrs.get("filas", {})
    r = evaluar(per, contract, cc["binary_ev_margin"], n_boot, sin_1s=tuple(sin_1s))
    r["informativo"]["minutos_sin_etiqueta"] = sin_et
    rep = {"estudio": "Estudio 14 — selector multimoneda por ganancia diaria (H14a) y XRP sola (H14b): confirmación "
                      "(pre-registro del 2026-10-25; nota de procedimiento del 2026-12-21)",
           "veredicto": {"H14a": veredicto(r["H14a"]), "H14b": veredicto(r["H14b"])}, **r,
           "entrenamiento": {"velas": [str(ENT_INICIO), str(INICIO)], "filas": filas},
           "decisiones_periodo": [str(INICIO), str(FIN)], "universo": list(UNIVERSE), "pago": cc["binary_payout"],
           "empate": cc["binary_tie_rule"], "margen_ev": cc["binary_ev_margin"], "alfa_por_hipotesis": 0.025,
           "git_sha": git_sha(), "versiones": versiones(), "evaluado": str(hoy)}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    a, b = r["H14a"], r["H14b"]
    log(f"Estudio 14: H14a {rep['veredicto']['H14a']} {a['criterios']} | H14b {rep['veredicto']['H14b']} "
        f"{b['criterios']}")
    return rep
