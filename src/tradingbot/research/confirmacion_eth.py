"""Confirmación del modelo congelado de ETH 1 min con aviso anticipado (Estudio 35; pre-registro 27f7935, docs/01),
con las señales ya registradas (`results/registro/eth/*.jsonl`, modelo `ETHUSDT-anticipada-k50-L10-02b1e4`).

Regla pre-registrada: velas del 2026-10-26 al 2027-01-18; política EV ≥ 0,02 (pago 85 %, empate reembolsado) y
probabilidad de la dirección ≥ 0,60. H35 (familia de 1, α = 0,05). Criterios (todos): 1) ≥ 100 operaciones;
2) p binomial unilateral < 0,05 frente a 54,05 %. Informativo: Wilson 95 %, EV, todas las señales sin umbral.
Si hay menos de 100 operaciones, el veredicto es «SIN MUESTRA SUFICIENTE» (no refuta la idea; pre-registro).

La etiqueta robusta (promedio de los 5 últimos segundos), también informativa, no está en el registro y no se calcula
aquí (nota de procedimiento del 2026-12-07 en docs/01, Estudio 35). Se evalúa UNA sola vez, desde el 2027-01-19
(sello del registro), y solo si están registrados todos los días. Código escrito el 2026-12-07, antes de abrir el
registro.

Revisión del 2026-12-08 (notas comunes al final de docs/01; antes de abrir el registro, sin mirar resultados), igual que en
las confirmaciones de BTC: «p ≥ 0,60» usa la marca exacta `umbral_060` del registro (no la `p` redondeada a 4
decimales); las señales sin resultado se excluyen y se informa cuántas fueron; un día declarado perdido
(`perdidos.txt`, research/dias_perdidos.py) cuenta como registrado y sin señales.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .confirmacion_btc import EQ, FIN, INICIO, PAGO, RESULTADOS, _medir, p060
from .dias_perdidos import archivos, aviso_faltantes, perdidos_en, presentes
from .experiment import git_sha, jsonable
from .metrics import binom_pvalue_greater, wilson

REGISTRO = Path("results/registro/eth")
MODELO = "ETHUSDT-anticipada-k50-L10-02b1e4"
UMBRAL_P = 0.60
MIN_OPS = 100
ALFA = 0.05
SALIDA = Path("results/estudio35/confirmacion.json")
COLS = ["vela", "lado", "p", "umbral_060", "ev85", "resultado", "modelo"]


def cargar(registro: Path = REGISTRO) -> pd.DataFrame:
    """Todas las señales del modelo congelado con EV ≥ 0,02 en el periodo (sin aplicar aún el umbral de p)."""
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


def evaluar(df: pd.DataFrame) -> dict:
    todas = df
    if UMBRAL_P != 0.60:  # la marca exacta del registro es `umbral_060`
        raise ValueError("solo está programado el umbral 0,60 (marca `umbral_060` del registro)")
    sel = df[p060(df)] if not df.empty else df
    out = _medir(sel)  # cuenta aparte las señales sin resultado y las excluye
    d = sel[sel["resultado"].isin(RESULTADOS)] if not sel.empty else sel
    n, w = out["sin_empate"], out["aciertos"]
    crit = {"min_ops": out["operaciones"] >= MIN_OPS,
            "binomial": bool(n) and binom_pvalue_greater(w, n, EQ) < ALFA}
    out["criterios"] = crit
    out["pasa"] = all(crit.values())
    if n:
        pnl = np.where(d["resultado"] == "gana", PAGO, np.where(d["resultado"] == "pierde", -1.0, 0.0))
        out.update({"p_binomial": binom_pvalue_greater(w, n, EQ), "wilson95_informativo": list(wilson(w, n)),
                    "ganancia_total": float(pnl.sum())})
    out["informativo_todas_sin_umbral"] = _medir(todas)
    out["etiqueta_robusta"] = "no calculada: el registro no la guarda (nota del 2026-12-07)"
    return out


def veredicto(rep: dict) -> str:
    if rep["pasa"]:
        return "CONFIRMA"
    return "SIN MUESTRA SUFICIENTE" if not rep["criterios"]["min_ops"] else "NO CONFIRMA"


def run(registro: Path = REGISTRO, salida: Path = SALIDA, hoy: pd.Timestamp | None = None, log=print) -> dict | None:
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN:
        raise SystemExit(f"Estudio 35: el registro está sellado; se evalúa desde el {FIN:%Y-%m-%d}, no antes.")
    salida = Path(salida)
    if salida.exists():
        log(f"Estudio 35: ya se evaluó ({salida}); no se repite.")
        return None
    falta = dias_faltantes(registro)
    if falta:
        log(aviso_faltantes("Estudio 35", falta, hoy))
        return None
    rep = evaluar(cargar(registro))
    rep["veredicto"] = veredicto(rep)
    rep.update({"estudio": "Estudio 35 — confirmación de ETH con aviso anticipado y umbral p ≥ 0,60",
                "modelo": MODELO, "equilibrio": EQ, "alfa": ALFA, "umbral_p": UMBRAL_P, "min_ops": MIN_OPS,
                "velas_periodo": [str(INICIO.date()), str((FIN - pd.Timedelta(days=1)).date())],
                "dias_perdidos": perdidos_en(registro, INICIO, FIN), "git_sha": git_sha(), "evaluado": str(hoy)})
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 35: {rep['veredicto']} | {rep['criterios']}")
    return rep
