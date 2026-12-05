"""Estudio 55 (pre-registro 1067c6f, docs/01): confirmación de los event contracts de OKX a 5 min con datos nuevos.

Lee las señales del registro diario (`results/registro/okx_eth/` y `okx_btc/`, modelos congelados ETHUSDT-okx5-2fffa5 y
BTCUSDT-okx5-da65c6, regla p − 0,5312 ≥ 0,02) desde el 2026-10-26 y evalúa, UNA sola vez cada una (Bonferroni
α = 0,025):
- H55a: ETH a 5 min;
- H55b: BTC a 5 min.

Criterios (todos): ≥ 300 operaciones; binomial unilateral p < 0,025 frente a 53,12 %; Wilson 95 % > 53,12 %; cuantil
2,5 % del EV medio por acción (10 000 remuestreos de semanas ISO) > 0.

Muestra: ventanas del 2026-10-26 al 2027-01-18. Si una hipótesis no llega a 300 operaciones, se amplía con días
seguidos ya registrados (días enteros) hasta llegar a 300, como mucho hasta el 2027-04-26; para decidir dónde termina
solo se CUENTAN operaciones (nunca se mira si ganan). Antes de calcular se exige que estén todos los días (ítem 54).
Código escrito el 2026-12-05, antes de abrir el registro (sellado hasta el 2027-01-19).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from .experiment import git_sha, jsonable

REGISTRO = Path("results/registro")
SALIDA = Path("results/estudio55")
HIPOTESIS = {"H55a": ("okx_eth", "ETHUSDT"), "H55b": ("okx_btc", "BTCUSDT")}
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN_BASE = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: ventanas hasta el 2027-01-18
FIN_MAX = pd.Timestamp("2027-04-27", tz="UTC")  # exclusivo: ampliación como mucho hasta el 2027-04-26
K_TOMADOR = 0.045
ALFA = 0.025
MIN_OPS = 300
MARGEN = 0.02
N_BOOT = 10_000
SEMILLA = 55
Z95 = 1.959964


def costo(precio: float) -> float:
    """Precio + comisión del tomador (0,045 × P × (1 − P)); el contrato paga 1 si acierta."""
    return precio + K_TOMADOR * precio * (1 - precio)


COSTO = costo(0.52)  # 0,5312 → equilibrio 53,12 %


def wilson(k: int, n: int, z: float = Z95) -> list[float]:
    if not n:
        return [float("nan"), float("nan")]
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(c - h), float(c + h)]


def cargar(carpeta: str, registro: Path = REGISTRO) -> pd.DataFrame:
    """Señales de una moneda con ventana ≥ INICIO, sin duplicados por contrato y con la regla del estudio."""
    rows = []
    for f in sorted((Path(registro) / carpeta).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rows.append({k: r.get(k) for k in ("ventana", "instrumento", "lado", "p", "ev_accion", "resultado",
                                                    "fuente", "horario_usuario")})
    cols = ["ventana", "instrumento", "lado", "p", "ev_accion", "resultado", "fuente", "horario_usuario"]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return df
    df["ventana"] = pd.to_datetime(df["ventana"], utc=True)
    df = df[(df["ventana"] >= INICIO) & (df["ev_accion"].astype(float) >= MARGEN - 1e-9)]
    return df.drop_duplicates("instrumento").sort_values("ventana").reset_index(drop=True)


def dias_registrados(carpeta: str, registro: Path = REGISTRO) -> set[str]:
    return {f.stem for f in (Path(registro) / carpeta).glob("*.jsonl")}


def dias_faltantes(carpeta: str, fin: pd.Timestamp, registro: Path = REGISTRO) -> list[str]:
    have = dias_registrados(carpeta, registro)
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, fin, freq="D", inclusive="left") if f"{d:%Y-%m-%d}" not in have]


def fin_de_muestra(df: pd.DataFrame, registrados: set[str]) -> tuple[pd.Timestamp | None, str]:
    """Fin (exclusivo) de la muestra según el pre-registro, mirando SOLO cuántas operaciones con resultado hay.

    Devuelve (fin, motivo). fin = None si todavía no se puede fijar (faltan días por registrar)."""
    con = df[df["resultado"].isin(["gana", "pierde"])] if not df.empty else df
    t = con["ventana"] if not con.empty else pd.Series([], dtype="datetime64[ns, UTC]")
    if int((t < FIN_BASE).sum()) >= MIN_OPS:
        return FIN_BASE, "base"
    fin = FIN_BASE
    while fin < FIN_MAX:
        if f"{fin:%Y-%m-%d}" not in registrados:
            return None, f"menos de {MIN_OPS} operaciones y el {fin:%Y-%m-%d} aún no está registrado"
        fin = fin + pd.Timedelta(days=1)
        if int((t < fin).sum()) >= MIN_OPS:
            return fin, "ampliada"
    return FIN_MAX, "tope"


def evaluar(df: pd.DataFrame, n_boot: int = N_BOOT, seed: int = SEMILLA) -> dict:
    """`df`: señales de la muestra (ya recortada). Solo cuentan las filas con resultado «gana»/«pierde»."""
    sin = int((~df["resultado"].isin(["gana", "pierde"])).sum()) if not df.empty else 0
    d = df[df["resultado"].isin(["gana", "pierde"])] if not df.empty else df
    gana = (d["resultado"] == "gana").to_numpy() if not d.empty else np.zeros(0, bool)
    n, k = int(len(gana)), int(gana.sum())
    g = np.where(gana, 1 - COSTO, -COSTO)
    out: dict = {"operaciones": n, "sin_resultado": sin}
    if not n:
        out.update({"criterios": {"min_300": False}, "pasa": False})
        return out
    p = float(binomtest(k, n, COSTO, alternative="greater").pvalue)
    wl = wilson(k, n)
    iso = pd.DatetimeIndex(d["ventana"]).isocalendar()
    sem = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    ws, inv = np.unique(sem, return_inverse=True)
    sumas = np.bincount(inv, weights=g, minlength=len(ws))
    cuentas = np.bincount(inv, minlength=len(ws)).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(ws), size=(n_boot, len(ws)))
    medias = sumas[idx].sum(axis=1) / np.maximum(cuentas[idx].sum(axis=1), 1)
    lim = float(np.quantile(medias, ALFA))
    crit = {"min_300": n >= MIN_OPS, "binomial_p_menor_0025": p < ALFA, "wilson_mayor_equilibrio": wl[0] > COSTO,
            "ev_limite_mayor_0": lim > 0}
    out.update({"acierto": k / n, "wilson95": wl, "p_binomial": p, "ev_por_accion": float(g.mean()),
                "ev_limite_2_5": lim, "ganancia_total": float(g.sum()), "semanas": int(len(ws)),
                "criterios": crit, "pasa": all(crit.values())})

    def _info(mask: np.ndarray, costo_compra: float = COSTO) -> dict:
        m = int(mask.sum())
        if not m:
            return {"operaciones": 0}
        gg = np.where(gana[mask], 1 - costo_compra, -costo_compra)
        return {"operaciones": m, "acierto": float(gana[mask].mean()), "ev_por_accion": float(gg.mean())}

    out["informativo"] = {
        "solo_oficial": _info((d["fuente"] == "oficial").to_numpy()),
        "horario_usuario": _info(d["horario_usuario"].fillna(False).astype(bool).to_numpy()),
        "comprando_a_051": {**_info(np.ones(n, bool), costo(0.51)), "costo": costo(0.51)},
        "al_alza": _info((d["lado"] == "Up").to_numpy()),
        "a_la_baja": _info((d["lado"] == "Down").to_numpy()),
    }
    return out


def run(hipotesis: str = "ambas", registro: Path = REGISTRO, salida: Path = SALIDA, hoy: pd.Timestamp | None = None,
        n_boot: int = N_BOOT, log=print) -> dict:
    """Evalúa cada hipótesis cuya muestra ya esté completa, UNA sola vez (results/estudio55/H55x.json)."""
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN_BASE:
        raise SystemExit(f"Estudio 55: se evalúa desde el {FIN_BASE:%Y-%m-%d}; no antes.")
    nombres = list(HIPOTESIS) if hipotesis == "ambas" else [hipotesis]
    if any(h not in HIPOTESIS for h in nombres):
        raise SystemExit(f"Estudio 55: hipótesis «{hipotesis}» desconocida (H55a, H55b o ambas).")
    salida = Path(salida)
    hechas = {}
    for h in nombres:
        carpeta, sym = HIPOTESIS[h]
        destino = salida / f"{h}.json"
        if destino.exists():
            log(f"Estudio 55 {h}: ya se evaluó ({destino}); no se repite.")
            continue
        df = cargar(carpeta, registro)
        fin, motivo = fin_de_muestra(df, dias_registrados(carpeta, registro))
        if fin is None:
            log(f"Estudio 55 {h}: muestra incompleta ({motivo}). No se evaluó.")
            continue
        if hoy < fin:
            log(f"Estudio 55 {h}: la muestra termina el {fin - pd.Timedelta(days=1):%Y-%m-%d}; no antes. No se evaluó.")
            continue
        falta = dias_faltantes(carpeta, fin, registro)
        if falta:  # evaluación única: no gastarla con días sin registrar (ítem 54)
            log(f"Estudio 55 {h}: faltan {len(falta)} días en el registro ({', '.join(falta[:6])}…). No se evaluó.")
            continue
        rep = evaluar(df[df["ventana"] < fin], n_boot)
        n = rep["operaciones"]
        rep["veredicto"] = ("CONFIRMA" if rep["pasa"] else
                            f"NO CONFIRMA (menos de {MIN_OPS} operaciones hasta el tope)" if n < MIN_OPS else "NO CONFIRMA")
        rep.update({"estudio": "Estudio 55 — confirmación de los event contracts de OKX a 5 min (pre-registro 1067c6f)",
                    "hipotesis": h, "moneda": sym, "alfa": ALFA, "equilibrio": COSTO, "muestra": motivo,
                    "ventanas_periodo": [str(INICIO.date()), str((fin - pd.Timedelta(days=1)).date())],
                    "git_sha": git_sha(), "evaluado": str(hoy)})
        salida.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log(f"Estudio 55 {h} ({sym}): {rep['veredicto']} | {rep['criterios']}")
        hechas[h] = rep
    return hechas
