"""Estudio 68 (pre-registro 238985c y enmienda del 2026-11-15, docs/01): confirmación del gran bot del blitz de BTC.

Lee `results/registro/granblitz/` (velas donde opera el gran bot congelado del blitz o la base p42, con sus marcas
`senal_gran`/`senal_base` y el resultado del compuesto de 3 bolsas a 3 min) y comprueba:
- **H68:** el gran bot gana y mejora a p42 (todas las velas);
- **H68-ab:** lo mismo, solo con las velas cuyo contrato entero cae en el horario abierto de IQ Option.

Criterios de cada una (todos, como el Estudio 64): cuantil α de la ganancia total del gran bot > 0 y cuantil α de ΔG
(pareado) > 0, en 10 000 remuestreos por semanas ISO (semillas 68 y 69); ≥ 300 operaciones del gran bot.
Dos miradas por hipótesis, cada una UNA sola vez: enero (α = 0,01, desde el 2027-01-19) y abril (α = 0,04, desde el
2027-04-27, solo las que no pasaron en enero). Detalles fijados en la nota de procedimiento del 2026-12-14 (docs/01),
escrita antes de este código y sin abrir el registro.

Revisión del 2026-12-25 (docs/01, notas comunes, 9; ningún criterio cambia): el horario de IQ se lee congelado
(`horario_iq.cargar_congelado`: huella SHA-256 y validación); si falla, error (código 1) sin escribir nada.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import study64
from .contracts import BinaryContract
from .dias_perdidos import archivos, aviso_faltantes, perdidos_en
from .experiment import git_sha, jsonable
from .sin_evaluar import SinEvaluar
from .study63 import _boot_semanas
from ..live import horario_iq

REGISTRO = Path("results/registro/granblitz")
SALIDA = Path("results/estudio68")
INICIO = study64.INICIO  # 2026-10-26
MIRADAS = study64.MIRADAS  # enero (2027-01-19, α 0,01) y abril (2027-04-27, α 0,04)
ORDEN = ("enero", "abril")
HIPOTESIS = ("H68", "H68-ab")
MIN_OPS = 300
N_BOOT = 10_000
SEMILLA = 68  # ganancia; ΔG usa SEMILLA + 1
PAGO, MARGEN = 0.86, 0.02
CAMPOS = ("vela", "p_gran", "p_base", "q", "senal_gran", "senal_base", "resultado")


def cargar(registro: Path = REGISTRO, fin: pd.Timestamp | None = None) -> tuple[pd.DataFrame, dict]:
    """Filas del registro en [INICIO, fin), sin duplicados por vela. Devuelve (filas con resultado, conteos)."""
    rows = []
    for f in archivos(registro):  # sin los días declarados perdidos
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rows.append({k: r.get(k) for k in CAMPOS})
    df = pd.DataFrame(rows, columns=list(CAMPOS))
    if df.empty:  # índice de fechas también vacío: evaluar da «sin operaciones», no un error (revisión 2026-12-14)
        return (df.drop(columns="vela").set_index(pd.DatetimeIndex([], tz="UTC", name="vela")),
                {"sin_resultado": {"gran_bot": 0, "base": 0}})
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    fin = fin if fin is not None else MIRADAS["abril"][0]
    df = df[(df["vela"] >= INICIO) & (df["vela"] < fin)]
    df = df.drop_duplicates("vela", keep="first").sort_values("vela").set_index("vela")
    for c in ("senal_gran", "senal_base"):
        df[c] = df[c].fillna(False).astype(bool)
    sin = df["resultado"].isna()
    conteo = {"sin_resultado": {"gran_bot": int((sin & df["senal_gran"]).sum()),
                                "base": int((sin & df["senal_base"]).sum())}}
    df = df[~sin & df["resultado"].isin([1, -1, 0])]
    return df, conteo


def ganancias(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(toma_gran, g_gran, toma_base, g_base) con las marcas del registro: +0,86 / −1 / 0 (empate)."""
    y = df["resultado"].to_numpy(float)
    out = []
    for p, s in (("p_gran", "senal_gran"), ("p_base", "senal_base")):
        toma = df[s].to_numpy(bool)
        lado = np.where(df[p].to_numpy(float) >= 0.5, 1.0, -1.0)
        r = lado * np.sign(y)
        out += [toma, np.where(toma, np.where(r > 0, PAGO, np.where(r < 0, -1.0, 0.0)), 0.0)]
    return tuple(out)


def _resumen(toma: np.ndarray, g: np.ndarray) -> dict:
    n = int(toma.sum())
    if not n:
        return {"operaciones": 0}
    dec = toma & (g != 0)
    return {"operaciones": n, "acierto_sin_empates": float((g[dec] > 0).mean()) if dec.any() else None,
            "empates": int((toma & (g == 0)).sum()), "ev_por_operacion": float(g[toma].mean()),
            "ganancia_total": float(g[toma].sum())}


def _par(df: pd.DataFrame, m: np.ndarray | None = None) -> dict:
    tg, gg, tb, gb = ganancias(df)
    m = np.ones(len(df), bool) if m is None else m
    return {"gran_bot": _resumen(tg & m, gg), "base": _resumen(tb & m, gb)}


def evaluar(df: pd.DataFrame, alfa: float, n_boot: int = N_BOOT, seed: int = SEMILLA) -> dict:
    tg, gg, tb, gb = ganancias(df)
    iso = df.index.isocalendar()
    sem = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    lim_g = float(np.quantile(_boot_semanas(gg, sem, n_boot, seed), alfa)) if len(df) else float("nan")
    lim_d = float(np.quantile(_boot_semanas(gg - gb, sem, n_boot, seed + 1), alfa)) if len(df) else float("nan")
    crit = {"gran_bot_gana": bool(lim_g > 0), "mejora_a_la_base": bool(lim_d > 0), "min_300": int(tg.sum()) >= MIN_OPS}
    return {"filas": int(len(df)), "gran_bot": _resumen(tg, gg), "base": _resumen(tb, gb),
            "principal": {"ganancia_gran": float(gg.sum()), "limite_gran": lim_g,
                          "delta_ganancia": float(gg.sum() - gb.sum()), "limite_delta": lim_d, "alfa": alfa,
                          "semillas": [seed, seed + 1], "criterios": crit},
            "pasa": all(crit.values())}


def marcas_recalculadas(df: pd.DataFrame) -> dict:
    """Informativo: filas cuya marca cambiaría al recalcularla con las p redondeadas del registro."""
    c = BinaryContract(PAGO, "refund")
    out = {}
    for p, s, k in (("p_gran", "senal_gran", "gran_bot"), ("p_base", "senal_base", "base")):
        x = df[p].to_numpy(float)
        ev = c.ev(np.maximum(x, 1 - x), df["q"].to_numpy(float))
        out[k] = int(((ev >= MARGEN) != df[s].to_numpy(bool)).sum())
    return out


def informativo(df: pd.DataFrame, abierto: np.ndarray, horario: dict) -> dict:
    t = df.index
    out = {"horas_cerradas": _par(df, ~abierto),
           "por_dia_semana_utc": {str(d): _par(df, np.asarray(t.dayofweek == d)) for d in range(7)}}
    m_min = t.dayofweek * 1440 + t.hour * 60 + t.minute  # vela de decisión, minutos desde el lunes 00:00 UTC
    viernes = np.asarray((m_min >= 4 * 1440 + 22 * 60) & (m_min < 5 * 1440 + 3 * 60))
    out["viernes_17_22_bogota"] = _par(df, viernes)
    compra = (t + horario_iq.COMPRA)
    c_min = (compra.dayofweek * 1440 + compra.hour * 60 + compra.minute).to_numpy()
    abre = horario["abre"]["dia"] * 1440 + horario_iq._min(horario["abre"]["hora"])
    out["primera_hora_tras_apertura"] = _par(df, (c_min >= abre) & (c_min < abre + 60))
    out["horario_usuario_2_6_utc"] = _par(df, np.asarray((t.hour >= 2) & (t.hour < 6)))
    out["marcas_que_cambiarian_con_p_redondeada"] = marcas_recalculadas(df)
    return out


def _previas(salida: Path, mirada: str) -> set[str]:
    """Hipótesis aprobadas en las miradas anteriores; si falta una previa, espera (`SinEvaluar`)."""
    ya: set[str] = set()
    for m in ORDEN[:ORDEN.index(mirada)]:
        f = Path(salida) / f"{m}.json"
        if not f.exists():
            raise SinEvaluar(f"Estudio 68: primero va la mirada de {m}.")
        ya |= {h for h, x in json.loads(f.read_text(encoding="utf-8")).get("hipotesis", {}).items() if x.get("pasa")}
    return ya


def run(mirada: str, registro: Path = REGISTRO, salida: Path = SALIDA, hoy: pd.Timestamp | None = None,
        n_boot: int = N_BOOT, horario: dict | None = None, log=print) -> dict:
    if mirada not in MIRADAS:
        raise SystemExit(f"Estudio 68: mirada «{mirada}» desconocida (enero o abril).")
    fin, alfa = MIRADAS[mirada]
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < fin:  # puerta de fecha ANTES de leer nada del registro
        raise SystemExit(f"Estudio 68: la mirada de {mirada} se evalúa desde el {fin:%Y-%m-%d}; no antes.")
    salida = Path(salida)
    if (salida / f"{mirada}.json").exists():
        raise SystemExit(f"Estudio 68: la mirada de {mirada} ya se evaluó.")
    ya = _previas(salida, mirada)
    pendientes = [h for h in HIPOTESIS if h not in ya]
    if not pendientes:
        raise SystemExit("Estudio 68: H68 y H68-ab ya pasaron en enero; no hay más miradas.")
    falta = study64.dias_faltantes(registro, fin)
    if falta:  # evaluación única: no gastarla con días sin registrar
        raise SinEvaluar(aviso_faltantes("Estudio 68", falta, hoy))
    # horario CONGELADO (huella SHA-256) y validado ANTES de leer el registro: si falla, error (código 1) sin escribir
    # nada (revisión del 2026-12-25; docs/01, notas comunes, 9)
    horario = horario_iq.validar(horario) if horario is not None else horario_iq.cargar_congelado()
    df, conteo = cargar(registro, fin)
    abierto = horario_iq.abierto_vec(df.index, horario) if len(df) else np.zeros(0, bool)
    res = {}
    for h in pendientes:
        r = evaluar(df if h == "H68" else df[abierto], alfa, n_boot)
        n = r["gran_bot"].get("operaciones", 0)
        r["veredicto"] = ("PASA" if r["pasa"] else "sigue hasta abril" if mirada == "enero" else
                          "SIN CONCLUSIÓN (menos de 300 operaciones)" if n < MIN_OPS else "NO PASA")
        res[h] = r
    aprobadas = ya | {h for h, r in res.items() if r["pasa"]}
    rep = {"estudio": "Estudio 68 — confirmación del gran bot del blitz de BTC (H68 y H68-ab)", "mirada": mirada,
           "alfa": alfa, "pendientes": pendientes, "ya_pasaron": sorted(ya), "hipotesis": res, **conteo,
           "consecuencia_cumplida": set(HIPOTESIS) <= aprobadas,
           "consecuencia": "usar el gran bot del blitz en lugar de p42 en la práctica (solo demo) si pasan H68 y H68-ab",
           "horario_iq": horario, "informativo": informativo(df, abierto, horario) if len(df) else {},
           "git_sha": git_sha(), "velas_periodo": [str(INICIO.date()), str((fin - pd.Timedelta(days=1)).date())],
           "dias_perdidos": perdidos_en(registro, INICIO, fin)}
    salida.mkdir(parents=True, exist_ok=True)
    (salida / f"{mirada}.json").write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    log(f"Estudio 68 ({mirada}): " + " | ".join(f"{h}: {r['veredicto']} {r['principal']['criterios']}"
                                                  for h, r in res.items()))
    return rep
