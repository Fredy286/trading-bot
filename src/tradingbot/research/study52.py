"""Estudio 52 (pre-registro 706b6ab/ad3ce59, docs/01): confirmación del blitz de ETH con datos nuevos.

Lee las señales del registro diario (`results/registro/blitz_eth/`, modelo congelado ETHUSDT-blitz3-compuesto-5d7319,
pago 86 %, empate reembolsado, política EV ≥ 0,02) desde el 2026-10-26 y evalúa, UNA sola vez cada una
(Bonferroni α = 0,025):
- H52a: todas las operaciones de la política;
- H52b: solo las de p ≥ 0,57.

Criterios (todos): 1) ≥ 300 operaciones; 2) binomial p < 0,025 frente a 53,76 % (compuesto de 3 bolsas); 3) Wilson 95 %
> 53,76 % (3 bolsas); 4) Wilson 95 % > 53,76 % con el compuesto de 4 bolsas (`resultado_iq`); 5) intervalo 97,5 % del EV
(remuestreo de semanas ISO) por encima de 0. Detalles fijados en la nota de procedimiento del 2026-12-08 (docs/01),
copiados de la implementación del Estudio 51 (`study20.evaluate`).

Muestra: velas del 2026-10-26 al 2027-01-18; si no hay 300 operaciones se amplía con días enteros seguidos ya
registrados, como mucho hasta el 2027-04-26 (solo se CUENTAN operaciones). Antes de calcular se exige que estén todos los
días (ítem 54). Código escrito el 2026-12-08, antes de abrir el registro (sellado hasta el 2027-01-19).
Revisión del 2026-12-08 (sesión local; nota en docs/01): un día declarado perdido (`perdidos.txt`,
research/dias_perdidos.py) cuenta como registrado y sin señales, y si la muestra no llega por un día ya terminado sin
archivo, el aviso dice cuántos días de atraso lleva (con «::error::» si pasa de 3). Pruebas de mutación del mismo día
(nota común 6 al final de docs/01): el registro se lee solo si queda alguna hipótesis por evaluar; con todas las
operaciones en empate, criterios coherentes; el informe lista solo los días perdidos de su muestra.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .dias_perdidos import (ARCHIVO, ATRASO_AVISO, PLAZO_DIAS, archivos, atraso, aviso_faltantes, perdidos_en,
                            presentes)
from .experiment import git_sha, jsonable
from .metrics import binom_pvalue_greater, block_bootstrap_mean, wilson

REGISTRO = Path("results/registro/blitz_eth")
SALIDA = Path("results/estudio52")
MODELO = "ETHUSDT-blitz3-compuesto-5d7319"
HIPOTESIS = {"H52a": "todas las operaciones de la política (EV ≥ 0,02)", "H52b": "solo p ≥ 0,57"}
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN_BASE = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: velas hasta el 2027-01-18
FIN_MAX = pd.Timestamp("2027-04-27", tz="UTC")  # exclusivo: ampliación como mucho hasta el 2027-04-26
PAGO = 0.86
EQ = 1 / (1 + PAGO)  # 53,76 %
MARGEN = 0.02
ALFA = 0.025
MIN_OPS = 300
N_BOOT = 1000
SEMILLA = 12345
RESULTADOS = ("gana", "pierde", "empate")
COLS = ["vela", "lado", "p", "ev86", "p057", "horario_usuario", "resultado", "resultado_iq", "modelo"]


def cargar(registro: Path = REGISTRO) -> pd.DataFrame:
    """Señales de la política (modelo congelado, EV ≥ 0,02) con vela ≥ INICIO, sin duplicados."""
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
    df = df[(df["vela"] >= INICIO) & (df["modelo"] == MODELO) & (df["ev86"].astype(float) >= MARGEN - 1e-9)]
    return df.drop_duplicates("vela").sort_values("vela").reset_index(drop=True)


def filtrar(df: pd.DataFrame, h: str) -> pd.DataFrame:
    if h == "H52b" and not df.empty:
        return df[df["p057"].fillna(False).astype(bool)].reset_index(drop=True)
    return df


def dias_registrados(registro: Path = REGISTRO) -> set[str]:
    """Días con archivo o declarados perdidos (research/dias_perdidos.py)."""
    return presentes(Path(registro))


def _aviso_incompleta(etiqueta: str, motivo: str, registrados: set[str], hoy: pd.Timestamp) -> str:
    """Muestra incompleta: si el día que falta (el primero sin archivo desde FIN_BASE) ya terminó, dice su atraso."""
    msg = f"{etiqueta}: muestra incompleta ({motivo}). No se evaluó."
    dia = next((d for d in pd.date_range(FIN_BASE, FIN_MAX, freq="D", inclusive="left")
                if f"{d:%Y-%m-%d}" not in registrados), None)
    if dia is not None and dia + pd.Timedelta(days=1) <= hoy.normalize():
        a = atraso(f"{dia:%Y-%m-%d}", hoy)
        msg += f" El {dia:%Y-%m-%d} ya terminó y lleva {a} días de atraso."
        if a > ATRASO_AVISO:
            msg = ("::error::" + msg + f" Si la fuente nunca lo publica, a los {PLAZO_DIAS} días se declara perdido en "
                   f"{ARCHIVO} de esa carpeta (docs/10, «días perdidos»).")
    return msg


def dias_faltantes(fin: pd.Timestamp, registro: Path = REGISTRO) -> list[str]:
    have = dias_registrados(registro)
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, fin, freq="D", inclusive="left") if f"{d:%Y-%m-%d}" not in have]


def fin_de_muestra(df: pd.DataFrame, registrados: set[str]) -> tuple[pd.Timestamp | None, str]:
    """Fin (exclusivo) de la muestra mirando SOLO cuántas operaciones con resultado hay (nunca si ganan)."""
    con = df[df["resultado"].isin(RESULTADOS)] if not df.empty else df
    t = con["vela"] if not con.empty else pd.Series([], dtype="datetime64[ns, UTC]")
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


def _medir(res: pd.Series) -> dict:
    n = int(res.isin(["gana", "pierde"]).sum())
    w = int((res == "gana").sum())
    return {"operaciones": int(res.isin(RESULTADOS).sum()), "sin_empate": n, "aciertos": w,
            "acierto": w / n if n else None, "wilson95": [float(x) for x in wilson(w, n)] if n else [None, None]}


def evaluar(df: pd.DataFrame, n_boot: int = N_BOOT) -> dict:
    """`df`: señales de una hipótesis, ya recortadas a la muestra. Solo cuentan filas con resultado de 3 bolsas."""
    sin = int((~df["resultado"].isin(RESULTADOS)).sum()) if not df.empty else 0
    d = df[df["resultado"].isin(RESULTADOS)].reset_index(drop=True) if not df.empty else df
    out = _medir(d["resultado"]) if not d.empty else {"operaciones": 0, "sin_empate": 0, "aciertos": 0}
    out["sin_resultado"] = sin
    n, w = out["sin_empate"], out["aciertos"]
    if not n:  # ninguna operación decidida (solo empates o nada): el mínimo cuenta los empates, el resto no se cumple
        out.update({"criterios": {"min_300": out["operaciones"] >= MIN_OPS, "binomial_p_menor_0025": False,
                                  "wilson_3_bolsas": False, "wilson_4_bolsas": False, "ev_ic_mayor_0": False},
                    "pasa": False})
        return out
    p = binom_pvalue_greater(w, n, EQ)
    iq = d[d["resultado_iq"].isin(RESULTADOS)]
    miq = _medir(iq["resultado_iq"]) if not iq.empty else {"operaciones": 0, "sin_empate": 0, "aciertos": 0}
    lo_iq = miq["wilson95"][0] if miq["sin_empate"] else float("nan")
    pnl = np.where(d["resultado"] == "gana", PAGO, np.where(d["resultado"] == "pierde", -1.0, 0.0))
    tt = pd.DatetimeIndex(d["vela"])
    b = block_bootstrap_mean(pnl, tt.strftime("%G-%V"), n_boot=n_boot, seed=SEMILLA, level=1 - ALFA)
    crit = {"min_300": out["operaciones"] >= MIN_OPS, "binomial_p_menor_0025": p < ALFA,
            "wilson_3_bolsas": bool(out["wilson95"][0] > EQ), "wilson_4_bolsas": bool(lo_iq > EQ),
            "ev_ic_mayor_0": bool(b["lo"] > 0)}
    out.update({"p_binomial": p, "ev": b["mean"], "ev_ic97_5": [b["lo"], b["hi"]], "ganancia_total": float(pnl.sum()),
                "semanas": int(len(set(tt.strftime("%G-%V")))), "cuatro_bolsas": miq,
                "sin_resultado_iq": int(len(d) - len(iq)), "criterios": crit, "pasa": all(crit.values())})
    dias_sin_gate = sorted({f"{v:%Y-%m-%d}" for v in d.loc[~d["resultado_iq"].isin(RESULTADOS), "vela"]})
    out["informativo"] = {
        "horario_usuario": _medir(d.loc[d["horario_usuario"].fillna(False).astype(bool), "resultado"]),
        "call": _medir(d.loc[d["lado"] == "CALL", "resultado"]),
        "put": _medir(d.loc[d["lado"] == "PUT", "resultado"]),
        "dias_sin_gate": dias_sin_gate,
    }
    return out


def run(hipotesis: str = "ambas", registro: Path = REGISTRO, salida: Path = SALIDA, hoy: pd.Timestamp | None = None,
        n_boot: int = N_BOOT, log=print) -> dict:
    """Evalúa cada hipótesis cuya muestra ya esté completa, UNA sola vez (results/estudio52/H52x.json)."""
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN_BASE:
        raise SystemExit(f"Estudio 52: el registro está sellado; se evalúa desde el {FIN_BASE:%Y-%m-%d}, no antes.")
    nombres = list(HIPOTESIS) if hipotesis == "ambas" else [hipotesis]
    if any(h not in HIPOTESIS for h in nombres):
        raise SystemExit(f"Estudio 52: hipótesis «{hipotesis}» desconocida (H52a, H52b o ambas).")
    salida = Path(salida)
    todas = None
    hechas = {}
    for h in nombres:
        destino = salida / f"{h}.json"
        if destino.exists():
            log(f"Estudio 52 {h}: ya se evaluó ({destino}); no se repite.")
            continue
        if todas is None:  # se lee el registro solo si queda algo por evaluar (regla 2 de docs/10; revisión 2026-12-08)
            todas = cargar(registro)
        df = filtrar(todas, h)
        registrados = dias_registrados(registro)
        fin, motivo = fin_de_muestra(df, registrados)
        if fin is None:
            log(_aviso_incompleta(f"Estudio 52 {h}", motivo, registrados, hoy))
            continue
        if hoy < fin:
            log(f"Estudio 52 {h}: la muestra termina el {fin - pd.Timedelta(days=1):%Y-%m-%d}; no antes. No se evaluó.")
            continue
        falta = dias_faltantes(fin, registro)
        if falta:  # evaluación única: no gastarla con días sin registrar (ítem 54)
            log(aviso_faltantes(f"Estudio 52 {h}", falta, hoy))
            continue
        rep = evaluar(df[df["vela"] < fin] if not df.empty else df, n_boot)
        rep["veredicto"] = ("CONFIRMA" if rep["pasa"] else
                            "SIN DATOS SUFICIENTES" if rep["operaciones"] < MIN_OPS else "NO CONFIRMA")
        rep.update({"estudio": "Estudio 52 — confirmación del blitz de ETH (pre-registro 706b6ab)", "hipotesis": h,
                    "descripcion": HIPOTESIS[h], "modelo": MODELO, "alfa": ALFA, "equilibrio": EQ, "muestra": motivo,
                    "velas_periodo": [str(INICIO.date()), str((fin - pd.Timedelta(days=1)).date())],
                    "dias_perdidos": perdidos_en(Path(registro), INICIO, fin), "git_sha": git_sha(), "evaluado": str(hoy)})
        salida.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log(f"Estudio 52 {h}: {rep['veredicto']} | {rep['criterios']}")
        hechas[h] = rep
    return hechas
