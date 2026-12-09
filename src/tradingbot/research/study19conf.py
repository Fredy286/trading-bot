"""Confirmación del Estudio 19 (nota de procedimiento del 2026-12-09 en docs/01, escrita ANTES de abrir el registro):
R = 1 con el modelo congelado de H16b (`BTCUSDT-anticipada-k50-L10-35b764`), solo las velas cuyo vencimiento cae en
:00, :15, :30 o :45, política EV ≥ 0,02 con pago del 87 % y empate reembolsado.

El registro diario solo guarda las velas con EV ≥ 0,02 al 85 % (un subconjunto), así que aquí se recalcula cada día con
`registro.btc_day(..., pago_filtro=0.87)` y los archivos públicos de Binance. Comprobación de paridad: las velas con
EV ≥ 0,02 al 85 % recalculadas deben ser las mismas del registro; si no, no se evalúa.

Criterios (todos): ≥ 300 operaciones; binomial unilateral p < 0,0125 frente a 53,48 %; Wilson 95 % > 53,48 %; límite
inferior del IC 98,75 % del EV (semanas ISO) > 0; EV > 0 en ≥ 60 % de los meses con ≥ 50 operaciones. UNA sola vez,
desde el 2027-01-19 (`tbot research study19conf`, por la cola de GitHub).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .experiment import git_sha, jsonable
from .metrics import binom_pvalue_greater, block_bootstrap_mean, wilson

PAGO = 0.87
EQ = 1 / (1 + PAGO)  # 53,48 %
ALFA = 0.0125
MIN_OPS = 300
MIN_MES = 50
MARGEN = 0.02
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo; también es el sello del registro
MODELO = "BTCUSDT-anticipada-k50-L10-35b764"
REGISTRO = Path("results/registro/btc")
SALIDA = Path("results/estudio19/confirmacion.json")
N_BOOT = 10_000
SEMILLA = 19


def dias() -> list[str]:
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, FIN, freq="D", inclusive="left")]


def recalcular(dia: str) -> list[dict]:
    from ..live import registro

    return registro.btc_day(dia, pago_filtro=PAGO)


def _leer_registro(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {json.loads(ln)["vela"] for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()}


def paridad(filas: list[dict], registro_dia: set[str]) -> dict:
    """Las velas recalculadas con EV ≥ 0,02 al 85 % deben ser exactamente las del registro de ese día."""
    mias = {r["vela"] for r in filas if float(r["ev85"]) >= MARGEN - 1e-9}
    return {"recalculadas": len(mias), "registro": len(registro_dia), "solo_recalculo": len(mias - registro_dia),
            "solo_registro": len(registro_dia - mias), "coinciden": mias == registro_dia}


def _pnl(res: pd.Series, pago: float) -> np.ndarray:
    return np.where(res == "gana", pago, np.where(res == "pierde", -1.0, 0.0))


def _medir(d: pd.DataFrame, pago: float) -> dict:
    sin = int((~d["resultado"].isin(["gana", "pierde", "empate"])).sum())
    d = d[d["resultado"].isin(["gana", "pierde", "empate"])]
    n = int(d["resultado"].isin(["gana", "pierde"]).sum())
    w = int((d["resultado"] == "gana").sum())
    return {"operaciones": int(len(d)), "sin_empate": n, "aciertos": w, "empates": int(len(d)) - n,
            "sin_resultado": sin, "acierto": w / n if n else None,
            "ev": float(_pnl(d["resultado"], pago).mean()) if len(d) else None}


def seleccionar(df: pd.DataFrame) -> pd.DataFrame:
    """Muestra del pre-registro: ventana, modelo congelado, cuarto de hora y EV ≥ 0,02 al 87 %."""
    if df.empty:
        return df
    df = df.copy()
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    m = ((df["vela"] >= INICIO) & (df["vela"] < FIN) & (df["modelo"] == MODELO)
         & df["cuarto_hora"].fillna(False).astype(bool) & (df["ev87"].astype(float) >= MARGEN - 1e-9))
    return df[m].drop_duplicates("vela").sort_values("vela").reset_index(drop=True)


def evaluar(df: pd.DataFrame, n_boot: int = N_BOOT) -> dict:
    d = seleccionar(df)
    out = _medir(d, PAGO)
    d = d[d["resultado"].isin(["gana", "pierde", "empate"])]
    n, w = out["sin_empate"], out["aciertos"]
    if not n:
        out.update({"criterios": {"min_300": False}, "pasa": False})
        return out
    pnl = _pnl(d["resultado"], PAGO)
    velas = pd.DatetimeIndex(d["vela"])
    b = block_bootstrap_mean(pnl, velas.strftime("%G-%V"), n_boot=n_boot, seed=SEMILLA, level=1 - ALFA)
    lo, hi = wilson(w, n)
    p = binom_pvalue_greater(w, n, EQ)
    meses = pd.DataFrame({"mes": velas.strftime("%Y-%m"), "pnl": pnl}).groupby("mes")["pnl"].agg(["count", "mean"])
    validos = meses[meses["count"] >= MIN_MES]
    frac = float((validos["mean"] > 0).mean()) if len(validos) else 0.0
    crit = {"min_300": out["operaciones"] >= MIN_OPS, "binomial": p < ALFA, "wilson95_mayor_equilibrio": lo > EQ,
            "ev_limite_inferior_mayor_0": b["lo"] > 0, "meses_ev_positivo_60": len(validos) > 0 and frac >= 0.6}
    out.update({"wilson95": [lo, hi], "p_binomial": p, "ev_ic_9875": [b["lo"], b["hi"]],
                "ganancia_total": float(pnl.sum()), "por_dia": out["operaciones"] / len(dias()),
                "meses": {m: {"operaciones": int(r["count"]), "ev": float(r["mean"])} for m, r in meses.iterrows()},
                "fraccion_meses_ev_positivo": frac, "criterios": crit, "pasa": all(crit.values()),
                "informativo": {"pago_85": _medir(d, 0.85),
                                "subconjunto_ev85": _medir(d[d["ev85"].astype(float) >= MARGEN - 1e-9], PAGO),
                                "p_ge_060": _medir(d[d["p"].astype(float) >= 0.60 - 1e-9], PAGO)}})
    return out


def run(salida: Path = SALIDA, registro_dir: Path = REGISTRO, hoy: pd.Timestamp | None = None, n_boot: int = N_BOOT,
        calcular=recalcular, log=print) -> dict | None:
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN:
        raise SystemExit(f"Estudio 19: el registro está sellado; la confirmación se evalúa desde el {FIN:%Y-%m-%d}.")
    salida = Path(salida)
    if salida.exists():
        log(f"Estudio 19: ya se evaluó ({salida}); no se repite.")
        return None
    filas, par = [], {}
    for dia in dias():
        try:
            f = calcular(dia)
        except FileNotFoundError as exc:
            raise SystemExit(f"Estudio 19: falta un día de Binance ({exc}). No se evaluó nada.") from exc
        par[dia] = paridad(f, _leer_registro(Path(registro_dir) / f"{dia}.jsonl"))
        filas.extend(f)
    malos = [k for k, v in par.items() if not v["coinciden"]]
    if malos:
        raise SystemExit(f"Estudio 19: el recálculo no coincide con el registro en {len(malos)} días "
                         f"({', '.join(malos[:6])}…). No se evaluó nada; revisar y anotar en docs/04.")
    rep = evaluar(pd.DataFrame(filas, columns=["vela", "lado", "p", "ev85", "ev87", "umbral_060", "cuarto_hora",
                                               "resultado", "modelo"]), n_boot)
    rep["veredicto"] = "CONFIRMA" if rep["pasa"] else "NO CONFIRMA"
    rep.update({"estudio": "Estudio 19 — confirmación de R = 1 (cuarto de hora, pago 87 %) con el modelo congelado H16b",
                "modelo": MODELO, "equilibrio": EQ, "alfa": ALFA, "R": 1, "R5": "no evaluada (nota del 2026-12-09)",
                "velas_periodo": [str(INICIO.date()), str((FIN - pd.Timedelta(days=1)).date())],
                "paridad_con_registro": {"dias": len(par), "velas_ev85": sum(v["recalculadas"] for v in par.values())},
                "git_sha": git_sha(), "evaluado": str(hoy)})
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 19: {rep['veredicto']} | {rep['criterios']}")
    return rep
