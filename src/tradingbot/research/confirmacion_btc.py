"""Confirmaciones del modelo congelado de BTC 1 min con aviso anticipado (H16b), con las señales ya registradas
(`results/registro/btc/*.jsonl`, modelo `BTCUSDT-anticipada-k50-L10-35b764`).

- **Estudio 16 (confirmación de H16b; pre-registro dc5ff77, docs/01):** todos los minutos del 2026-10-26 al
  2027-01-18, política EV ≥ 0,02 con pago 85 % y empate reembolsado. Criterios 2–4 del desarrollo con IC unilateral
  97,5 %: binomial unilateral p < 0,025 frente a 54,05 %; Wilson 95 % > 54,05 %; cuantil 2,5 % del EV medio
  (remuestreo por semanas ISO) > 0.
- **Estudio 21 (pre-registro del 2026-10-27, docs/01):** la misma muestra, solo señales con probabilidad ≥ 0,60.
  Criterios: ≥ 200 operaciones; binomial unilateral p < 0,05; Wilson 95 % > 54,05 %; límite inferior del IC 95 % del
  EV (remuestreo por semanas ISO) > 0. Meta del usuario (60 %) solo informativa.

Acierto = ganadas / (ganadas + perdidas); los empates cuentan 0 en el EV (reembolso). Se evalúa UNA sola vez cada
estudio, desde el 2027-01-19 (sello del registro), y solo si están registrados todos los días (ítem 54).
Código escrito el 2026-12-06, antes de abrir el registro (nota de procedimiento en docs/01, Estudio 16).

Revisión del 2026-12-08 (nota en docs/01, Estudios 16 y 21; antes de abrir el registro, sin mirar resultados):
- «p ≥ 0,60» usa la marca exacta `umbral_060` del registro (calculada con la probabilidad sin redondear), no la `p`
  redondeada a 4 decimales: una señal con p = 0,59996 se guarda como 0.6 y no entra;
- las señales sin resultado (`null`: p. ej., la vela de las 23:59, porque el registro corre antes de que Binance
  publique el 1 s del día siguiente) se excluyen, como en el desarrollo (`~isnan`), y se informa cuántas fueron;
- un día declarado perdido (`perdidos.txt`, research/dias_perdidos.py) cuenta como registrado y sin señales.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .dias_perdidos import archivos, aviso_faltantes, perdidos_en, presentes
from .experiment import git_sha, jsonable
from .metrics import binom_pvalue_greater, block_bootstrap_mean, wilson

REGISTRO = Path("results/registro/btc")
PAGO = 0.85
EQ = 1 / (1 + PAGO)  # 54,05 %
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: velas hasta el 2027-01-18 23:59
MODELO = "BTCUSDT-anticipada-k50-L10-35b764"
N_BOOT = 10_000
ESTUDIOS = {
    "16": {"nombre": "Estudio 16 — confirmación de H16b (aviso en el s 50, clic a +10 s) con el modelo congelado",
           "alfa": 0.025, "nivel_ev": 0.95, "min_ops": 0, "umbral_p": None, "semilla": 16,
           "salida": Path("results/estudio16/confirmacion.json")},
    "21": {"nombre": "Estudio 21 — umbral p ≥ 0,60 con el modelo congelado de H16b",
           "alfa": 0.05, "nivel_ev": 0.95, "min_ops": 200, "umbral_p": 0.60, "semilla": 21,
           "salida": Path("results/estudio21/confirmacion.json")},
}


COLS = ["vela", "lado", "p", "umbral_060", "ev85", "ev87", "cuarto_hora", "resultado", "modelo"]
RESULTADOS = ["gana", "pierde", "empate"]


def cargar(registro: Path = REGISTRO) -> pd.DataFrame:
    rows = []
    for f in archivos(registro):  # sin los días declarados perdidos (revisión final del 2026-12-08)
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rows.append({k: r.get(k) for k in COLS})
    df = pd.DataFrame(rows, columns=COLS)
    if df.empty:
        return df
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    df = df[(df["vela"] >= INICIO) & (df["vela"] < FIN) & (df["modelo"] == MODELO)]
    df = df[df["ev85"].astype(float) >= 0.02 - 1e-9]
    return df.drop_duplicates("vela").sort_values("vela").reset_index(drop=True)


def dias_faltantes(registro: Path = REGISTRO) -> list[str]:
    have = presentes(registro)  # con archivo o declarados perdidos
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, FIN, freq="D", inclusive="left") if f"{d:%Y-%m-%d}" not in have]


def _medir(d: pd.DataFrame, pago: float = PAGO) -> dict:
    """Acierto y EV de unas señales (filas «gana»/«pierde»/«empate»; las sin resultado se cuentan aparte)."""
    sin = int((~d["resultado"].isin(["gana", "pierde", "empate"])).sum()) if not d.empty else 0
    d = d[d["resultado"].isin(["gana", "pierde", "empate"])] if not d.empty else d
    w = int((d["resultado"] == "gana").sum()) if not d.empty else 0
    n = int(d["resultado"].isin(["gana", "pierde"]).sum()) if not d.empty else 0
    return {"operaciones": int(len(d)), "sin_empate": n, "aciertos": w, "empates": int(len(d)) - n,
            "sin_resultado": sin, "acierto": w / n if n else None,
            "ev": float(np.where(d["resultado"] == "gana", pago, np.where(d["resultado"] == "pierde", -1.0, 0.0)).mean())
            if len(d) else None}


def p060(df: pd.DataFrame) -> pd.Series:
    """Señales con probabilidad ≥ 0,60 según la marca EXACTA del registro (`umbral_060`, calculada sin redondear); solo
    si una fila no la trae se usa la `p` guardada (redondeada a 4 decimales)."""
    if df.empty:
        return pd.Series([], dtype=bool, index=df.index)
    respaldo = df["p"].astype(float) >= 0.60
    if "umbral_060" not in df:  # tabla sin la marca (p. ej., en pruebas de 49 y 58): solo la p guardada
        return respaldo
    marca = df["umbral_060"]
    return marca.where(marca.notna(), respaldo).astype(bool)


def evaluar(df: pd.DataFrame, estudio: str, n_boot: int = N_BOOT) -> dict:
    cfg = ESTUDIOS[estudio]
    if cfg["umbral_p"] not in (None, 0.60):
        raise ValueError("solo está programado el umbral 0,60 (marca `umbral_060` del registro)")
    todas = df if cfg["umbral_p"] is None else df[p060(df)]
    out = _medir(todas)  # cuenta aparte las señales sin resultado y las excluye
    d = todas[todas["resultado"].isin(RESULTADOS)] if not todas.empty else todas
    n, w = out["sin_empate"], out["aciertos"]
    if not n:
        out.update({"criterios": {"min_ops": False}, "pasa": False})
        return out
    pnl = np.where(d["resultado"] == "gana", PAGO, np.where(d["resultado"] == "pierde", -1.0, 0.0))
    semanas = pd.DatetimeIndex(d["vela"]).strftime("%G-%V")
    b = block_bootstrap_mean(pnl, semanas, n_boot=n_boot, seed=cfg["semilla"], level=cfg["nivel_ev"])
    lo, hi = wilson(w, n)
    p = binom_pvalue_greater(w, n, EQ)
    crit = {"binomial": p < cfg["alfa"], "wilson95_mayor_equilibrio": lo > EQ, "ev_limite_inferior_mayor_0": b["lo"] > 0}
    if cfg["min_ops"]:
        crit = {"min_ops": out["operaciones"] >= cfg["min_ops"], **crit}
    out.update({"wilson95": [lo, hi], "p_binomial": p, "ev_ic": [b["lo"], b["hi"]], "semanas": int(len(set(semanas))),
                "ganancia_total": float(pnl.sum()), "criterios": crit, "pasa": all(crit.values())})
    cuarto = todas[todas["cuarto_hora"].fillna(False).astype(bool) & (todas["ev87"].astype(float) >= 0.02 - 1e-9)]
    if estudio == "21":
        out["meta_usuario_informativa"] = {"acierto_ge_060": out["acierto"] >= 0.60, "wilson_lo_ge_058": lo >= 0.58}
        out["informativo_cuarto_hora_pago_87"] = _medir(cuarto, 0.87)
    else:
        out["informativo"] = {"p_ge_060": _medir(todas[p060(todas)]), "cuarto_hora_pago_87": _medir(cuarto, 0.87)}
    return out


def run(estudio: str, registro: Path = REGISTRO, salida: Path | None = None, hoy: pd.Timestamp | None = None,
        n_boot: int = N_BOOT, log=print) -> dict | None:
    if estudio not in ESTUDIOS:
        raise SystemExit(f"Confirmación de BTC: estudio «{estudio}» desconocido (16 o 21).")
    cfg = ESTUDIOS[estudio]
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN:
        raise SystemExit(f"Estudio {estudio}: el registro está sellado; se evalúa desde el {FIN:%Y-%m-%d}, no antes.")
    destino = Path(salida or cfg["salida"])
    if destino.exists():
        log(f"Estudio {estudio}: ya se evaluó ({destino}); no se repite.")
        return None
    falta = dias_faltantes(registro)
    if falta:
        log(aviso_faltantes(f"Estudio {estudio}", falta, hoy))
        return None
    rep = evaluar(cargar(registro), estudio, n_boot)
    rep["veredicto"] = "CONFIRMA" if rep["pasa"] else "NO CONFIRMA"
    rep.update({"estudio": cfg["nombre"], "modelo": MODELO, "equilibrio": EQ, "alfa": cfg["alfa"],
                "velas_periodo": [str(INICIO.date()), str((FIN - pd.Timedelta(days=1)).date())],
                "dias_perdidos": perdidos_en(registro, INICIO, FIN), "git_sha": git_sha(), "evaluado": str(hoy)})
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio {estudio}: {rep['veredicto']} | {rep['criterios']}")
    return rep
