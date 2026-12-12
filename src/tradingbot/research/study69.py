"""Estudio 69 (pre-registro 238985c, docs/01, «Estudios 68 y 69»): confirmación del gran bot de OKX 15 min.

Lee `results/registro/gran15/` (todas las ventanas de 15 min de ETH y BTC desde el 2026-10-26, con la probabilidad del
gran bot congelado de 8 opiniones y la de la base, la opinión propia de 15 min) y comprueba, con ETH y BTC juntos, que
el gran bot gana y que mejora a la base. Regla: p − 0,5312 ≥ 0,02 (gana +0,4688, pierde −0,5312).

El pre-registro dice «criterios como el Estudio 64», así que el cálculo es EL MISMO código (`study64.evaluar`):
1. cuantil α de la ganancia total del gran bot en 10 000 remuestreos por semanas ISO > 0;
2. cuantil α de ΔG (gran bot − base, remuestreos pareados por semanas) > 0;
3. ≥ 300 operaciones del gran bot.
Semilla 69 (la ganancia usa 69 y ΔG 70, la misma convención que el 64 con 64/65; nota de procedimiento del
2026-12-12 en docs/01, escrita antes de abrir el registro).

Dos miradas, cada una UNA sola vez (Bonferroni): enero (ventanas 2026-10-26 → 2027-01-18, α = 0,01, desde el
2027-01-19) y abril (hasta el 2027-04-26, α = 0,04, desde el 2027-04-27, solo si enero no pasó). Antes se comprueba
que estén todos los días; si falta alguno o la mirada previa aún no existe, `SinEvaluar` (código 3). Los días
declarados perdidos cuentan como registrados y sin señales (`dias_perdidos`).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import study64
from .dias_perdidos import aviso_faltantes, perdidos_en
from .experiment import git_sha, jsonable
from .sin_evaluar import SinEvaluar

REGISTRO = Path("results/registro/gran15")
SALIDA = Path("results/estudio69")
INICIO = study64.INICIO  # 2026-10-26
MIRADAS = study64.MIRADAS  # enero (2027-01-19, α 0,01) y abril (2027-04-27, α 0,04)
MIN_OPS = study64.MIN_OPS  # 300
N_BOOT = 10_000
SEMILLA = 69


def run(mirada: str, registro: Path = REGISTRO, salida: Path = SALIDA, hoy: pd.Timestamp | None = None,
        n_boot: int = N_BOOT, log=print) -> dict:
    if mirada not in MIRADAS:
        raise SystemExit(f"Estudio 69: mirada «{mirada}» desconocida (enero o abril).")
    fin, alfa = MIRADAS[mirada]
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < fin:  # puerta de fecha ANTES de leer nada del registro
        raise SystemExit(f"Estudio 69: la mirada de {mirada} se evalúa desde el {fin:%Y-%m-%d}; no antes.")
    salida = Path(salida)
    if (salida / f"{mirada}.json").exists():
        raise SystemExit(f"Estudio 69: la mirada de {mirada} ya se evaluó.")
    if mirada == "abril":
        previa = salida / "enero.json"
        if not previa.exists():
            raise SinEvaluar("Estudio 69: primero va la mirada de enero.")
        if json.loads(previa.read_text(encoding="utf-8")).get("pasa"):
            raise SystemExit("Estudio 69: ya pasó en enero; no hay mirada de abril.")
    falta = study64.dias_faltantes(registro, fin)
    if falta:  # evaluación única: no gastarla con días sin registrar
        raise SinEvaluar(aviso_faltantes("Estudio 69", falta, hoy))
    rep = study64.evaluar(study64.cargar(registro, fin), alfa, n_boot, seed=SEMILLA)
    n = rep["gran_bot"].get("operaciones", 0)
    rep["veredicto"] = ("PASA" if rep["pasa"] else "sigue hasta abril" if mirada == "enero" else
                        "SIN CONCLUSIÓN (menos de 300 operaciones)" if n < MIN_OPS else "NO PASA")
    rep.update({"estudio": "Estudio 69 — confirmación del gran bot de OKX 15 min", "mirada": mirada,
                "git_sha": git_sha(), "semilla": SEMILLA,
                "ventanas_periodo": [str(INICIO.date()), str((fin - pd.Timedelta(days=1)).date())],
                "dias_perdidos": perdidos_en(registro, INICIO, fin)})
    salida.mkdir(parents=True, exist_ok=True)
    (salida / f"{mirada}.json").write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    log(f"Estudio 69 ({mirada}): {rep['veredicto']} | {rep['principal']['criterios']}")
    return rep
