"""Estudios 44 y 46 (pre-registros del 2026-10-30 y 2026-10-31, Enmiendas 1 y 2 del 44, docs/01): confirmación del
blitz de BTC (IQ Option, 3 min, pago 86 %) con datos nuevos.

Lee las señales del registro diario (`results/registro/blitz/`, modelo congelado BTCUSDT-blitz3-compuesto-0f8694,
política EV ≥ 0,02) desde el 2026-10-26 y evalúa, UNA sola vez cada una (α = 0,025 cada una):
- H44a: todas; H44b: decisión de 02:00 a 05:59 UTC; H44c: H44a con el precio IQ reconstruido (`resultado_iq`);
- H44a-ab, H44b-ab, H44c-ab: lo mismo, solo velas cuyo contrato entero cae en el horario abierto de IQ Option;
- H46: p ≥ 0,57; H46-ab: H46 en horario abierto.

Criterios (todos): 1) ≥ 300 operaciones; 2) binomial p < 0,025 frente a 53,76 %; 3) Wilson 95 % > 53,76 %.
Muestra: velas 2026-10-26 → 2027-01-18; H44b, H44b-ab, H46 y H46-ab, si no llegan a 300, se amplían con días enteros
seguidos ya registrados hasta el 2027-04-26 (solo se CUENTAN operaciones). Detalles en la nota de procedimiento del
2026-12-15 (docs/01, al final de la Enmienda 2 al Estudio 44), escrita antes de este código y sin abrir el registro.

Revisión del 2026-12-25 (docs/01, notas comunes, 9; ningún criterio cambia): el horario de IQ se lee congelado
(`horario_iq.cargar_congelado`: huella SHA-256 y validación; si falla, error sin escribir nada) y, mientras una
hipótesis espera, el aviso dice cuántas operaciones con resultado lleva (nunca los aciertos), como pide el pre-registro.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .dias_perdidos import ARCHIVO, ATRASO_AVISO, PLAZO_DIAS, archivos, atraso, aviso_faltantes, perdidos_en, presentes
from .experiment import git_sha, jsonable
from .metrics import binom_pvalue_greater, wilson
from ..live import horario_iq

REGISTRO = Path("results/registro/blitz")
SALIDAS = {"44": Path("results/estudio44"), "46": Path("results/estudio46")}
MODELO = "BTCUSDT-blitz3-compuesto-0f8694"
INICIO = pd.Timestamp("2026-10-26", tz="UTC")
FIN_BASE = pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: velas hasta el 2027-01-18
FIN_MAX = pd.Timestamp("2027-04-27", tz="UTC")  # exclusivo: ampliación como mucho hasta el 2027-04-26
PAGO = 0.86
EQ = 1 / (1 + PAGO)  # 53,76 %
MARGEN = 0.02
ALFA = 0.025
MIN_OPS = 300
RESULTADOS = ("gana", "pierde", "empate")
COLS = ["vela", "lado", "p", "ev86", "p057", "horario_usuario", "resultado", "resultado_iq", "modelo"]

# hipótesis → (estudio, filtro, columna de resultado, horario abierto, ¿espera hasta 300?)
HIPOTESIS = {
    "H44a": ("44", None, "resultado", False, False),
    "H44b": ("44", "horario_usuario", "resultado", False, True),
    "H44c": ("44", None, "resultado_iq", False, False),
    "H44a-ab": ("44", None, "resultado", True, False),
    "H44b-ab": ("44", "horario_usuario", "resultado", True, True),
    "H44c-ab": ("44", None, "resultado_iq", True, False),
    "H46": ("46", "p057", "resultado", False, True),
    "H46-ab": ("46", "p057", "resultado", True, True),
}
DESCRIPCION = {
    "H44a": "todas las operaciones de la política (EV ≥ 0,02), compuesto de 3 bolsas",
    "H44b": "horario del usuario: decisión de 02:00 a 05:59 UTC (21:00–00:59 Bogotá)",
    "H44c": "H44a juzgada con el precio IQ reconstruido (4 bolsas, pesos del Estudio 47)",
    "H44a-ab": "H44a solo con velas en horario abierto de IQ Option",
    "H44b-ab": "H44b solo con velas en horario abierto de IQ Option",
    "H44c-ab": "H44c solo con velas en horario abierto de IQ Option",
    "H46": "solo p ≥ 0,57",
    "H46-ab": "H46 solo con velas en horario abierto de IQ Option",
}
CONSECUENCIAS = {
    "practicar el blitz en la demo": ("H44a", "H44c", "H44a-ab", "H44c-ab"),
    "avisos en el horario del usuario": ("H44a", "H44c", "H44a-ab", "H44c-ab", "H44b", "H44b-ab"),
    "filtro p ≥ 0,57": ("H46", "H46-ab"),
}


def grupo(estudio: str) -> list[str]:
    return [h for h, v in HIPOTESIS.items() if v[0] == estudio]


def destino(h: str, salidas: dict | None = None) -> Path:
    return Path((salidas or SALIDAS)[HIPOTESIS[h][0]]) / f"{h}.json"


def cargar(registro: Path = REGISTRO) -> pd.DataFrame:
    """Señales de la política (modelo congelado, EV ≥ 0,02) con vela ≥ INICIO, sin duplicados."""
    rows = []
    for f in archivos(registro):  # sin los días declarados perdidos
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rows.append({k: r.get(k) for k in COLS})
    df = pd.DataFrame(rows, columns=COLS)
    if df.empty:
        df["vela"] = pd.to_datetime(df["vela"], utc=True)
        return df
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    df = df[(df["vela"] >= INICIO) & (df["modelo"] == MODELO) & (df["ev86"].astype(float) >= MARGEN - 1e-9)]
    return df.drop_duplicates("vela").sort_values("vela").reset_index(drop=True)


def filtrar(df: pd.DataFrame, h: str, horario: dict) -> pd.DataFrame:
    _, marca, _, ab, _ = HIPOTESIS[h]
    if df.empty:
        return df
    m = np.ones(len(df), bool)
    if marca:
        m &= df[marca].fillna(False).astype(bool).to_numpy()
    if ab:
        m &= horario_iq.abierto_vec(pd.DatetimeIndex(df["vela"]), horario)
    return df[m].reset_index(drop=True)


def con_resultado(df: pd.DataFrame, hasta: pd.Timestamp) -> int:
    """Operaciones con resultado de 3 bolsas y vela anterior a `hasta`: solo se CUENTAN, nunca se mira si ganan."""
    if df.empty:
        return 0
    return int((df["resultado"].isin(RESULTADOS) & (df["vela"] < hasta)).sum())


def fin_de_muestra(df: pd.DataFrame, registrados: set[str], espera: bool) -> tuple[pd.Timestamp | None, str]:
    """Fin (exclusivo) de la muestra mirando SOLO cuántas operaciones con resultado de 3 bolsas hay (nunca si ganan).
    Si todavía no se sabe, el motivo dice cuántas lleva (revisión del 2026-12-25; docs/01, notas comunes, 9)."""
    if not espera:
        return FIN_BASE, "base"
    con = df[df["resultado"].isin(RESULTADOS)] if not df.empty else df
    t = con["vela"] if not con.empty else pd.Series([], dtype="datetime64[ns, UTC]")
    if int((t < FIN_BASE).sum()) >= MIN_OPS:
        return FIN_BASE, "base"
    fin = FIN_BASE
    while fin < FIN_MAX:
        if f"{fin:%Y-%m-%d}" not in registrados:
            return None, (f"menos de {MIN_OPS} operaciones y el {fin:%Y-%m-%d} aún no está registrado; lleva "
                          f"{con_resultado(df, fin)} operaciones con resultado")
        fin = fin + pd.Timedelta(days=1)
        if int((t < fin).sum()) >= MIN_OPS:
            return fin, "ampliada"
    return FIN_MAX, "tope"


def _aviso_incompleta(etiqueta: str, motivo: str, registrados: set[str], hoy: pd.Timestamp) -> str:
    """Muestra incompleta: si el día que falta (el primero sin archivo desde FIN_BASE) ya terminó, dice su atraso.
    Copia del Estudio 52 con las fechas de ESTE módulo (revisión independiente del 2026-12-15)."""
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
    have = presentes(Path(registro))
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, fin, freq="D", inclusive="left") if f"{d:%Y-%m-%d}" not in have]


def _medir(res: pd.Series) -> dict:
    n = int(res.isin(["gana", "pierde"]).sum())
    w = int((res == "gana").sum())
    return {"operaciones": int(res.isin(RESULTADOS).sum()), "sin_empate": n, "aciertos": w,
            "acierto": w / n if n else None, "wilson95": [float(x) for x in wilson(w, n)] if n else [None, None]}


def evaluar(df: pd.DataFrame, col: str) -> dict:
    """`df`: señales de una hipótesis, ya recortadas a la muestra. Solo cuentan filas con resultado en `col`."""
    sin = int((~df[col].isin(RESULTADOS)).sum()) if not df.empty else 0
    d = df[df[col].isin(RESULTADOS)].reset_index(drop=True) if not df.empty else df
    out = _medir(d[col]) if not d.empty else {"operaciones": 0, "sin_empate": 0, "aciertos": 0, "acierto": None,
                                               "wilson95": [None, None]}
    out["sin_resultado"] = sin
    out["columna_resultado"] = col
    n, w = out["sin_empate"], out["aciertos"]
    if not n:  # ninguna operación decidida: el mínimo cuenta los empates, el resto no se cumple
        out.update({"p_binomial": None, "criterios": {"min_300": out["operaciones"] >= MIN_OPS,
                                                      "binomial_p_menor_0025": False, "wilson_mayor_equilibrio": False},
                    "pasa": False})
        return out
    p = binom_pvalue_greater(w, n, EQ)
    pnl = np.where(d[col] == "gana", PAGO, np.where(d[col] == "pierde", -1.0, 0.0))
    crit = {"min_300": out["operaciones"] >= MIN_OPS, "binomial_p_menor_0025": bool(p < ALFA),
            "wilson_mayor_equilibrio": bool(out["wilson95"][0] > EQ)}
    out.update({"p_binomial": p, "ev_por_operacion": float(pnl.mean()), "ganancia_total": float(pnl.sum()),
                "criterios": crit, "pasa": all(crit.values())})
    return out


def informativo(df: pd.DataFrame, col: str, ab: bool, horario: dict) -> dict:
    """No decide. `df`: la muestra de la hipótesis ANTES del filtro de horario abierto."""
    d = df[df[col].isin(RESULTADOS)].reset_index(drop=True) if not df.empty else df
    if d.empty:
        return {}
    t = pd.DatetimeIndex(d["vela"])
    out = {"horario_usuario": _medir(d.loc[d["horario_usuario"].fillna(False).astype(bool), col]),
           "call": _medir(d.loc[d["lado"] == "CALL", col]), "put": _medir(d.loc[d["lado"] == "PUT", col]),
           "dias_sin_gate": sorted({f"{v:%Y-%m-%d}" for v in df.loc[~df["resultado_iq"].isin(RESULTADOS)
                                                                     & df["resultado"].isin(RESULTADOS), "vela"]})}
    if not ab:
        return out
    abierto = horario_iq.abierto_vec(t, horario)
    out["horas_cerradas"] = _medir(d.loc[~abierto, col])
    out["por_dia_semana_utc"] = {str(k): _medir(d.loc[np.asarray(t.dayofweek == k), col]) for k in range(7)}
    m_min = np.asarray(t.dayofweek * 1440 + t.hour * 60 + t.minute)
    out["viernes_17_22_bogota"] = _medir(d.loc[(m_min >= 4 * 1440 + 22 * 60) & (m_min < 5 * 1440 + 3 * 60), col])
    c = t + horario_iq.COMPRA
    c_min = np.asarray(c.dayofweek * 1440 + c.hour * 60 + c.minute)
    abre = horario["abre"]["dia"] * 1440 + horario_iq._min(horario["abre"]["hora"])
    out["primera_hora_tras_apertura"] = _medir(d.loc[(c_min >= abre) & (c_min < abre + 60), col])
    return out


def consecuencias(salidas: dict | None = None) -> dict:
    """Con los archivos ya escritos: qué consecuencias prácticas se cumplen (todas sus hipótesis aprobadas)."""
    ok, faltan = set(), set()
    for h in HIPOTESIS:
        f = destino(h, salidas)
        if not f.exists():
            faltan.add(h)
        elif json.loads(f.read_text(encoding="utf-8")).get("pasa"):
            ok.add(h)
    out = {}
    for c, hs in CONSECUENCIAS.items():
        hs = set(hs)
        out[c] = "se cumple" if hs <= ok else "no se cumple" if hs - ok - faltan else "pendiente"
    return out


def run(estudio: str = "44", registro: Path = REGISTRO, salidas: dict | None = None, hoy: pd.Timestamp | None = None,
        horario: dict | None = None, log=print) -> dict:
    """Evalúa cada hipótesis del estudio cuya muestra ya esté completa, UNA sola vez (results/estudioNN/<H>.json)."""
    if estudio not in SALIDAS:
        raise SystemExit(f"Estudio {estudio}: desconocido (44 o 46).")
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN_BASE:  # puerta de fecha ANTES de leer nada del registro
        raise SystemExit(f"Estudio {estudio}: el registro está sellado; se evalúa desde el {FIN_BASE:%Y-%m-%d}, no antes.")
    salidas = {k: Path(v) for k, v in (salidas or SALIDAS).items()}
    todas = None
    hechas = {}
    for h in grupo(estudio):
        _, marca, col, ab, espera = HIPOTESIS[h]
        dest = destino(h, salidas)
        if dest.exists():
            log(f"Estudio {estudio} {h}: ya se evaluó ({dest}); no se repite.")
            continue
        if todas is None:  # se lee el registro solo si queda algo por evaluar
            # horario CONGELADO (huella SHA-256) y validado ANTES de leer el registro: si falla, error (código 1) sin
            # escribir nada (revisión del 2026-12-25; docs/01, notas comunes, 9)
            hor = horario_iq.validar(horario) if horario is not None else horario_iq.cargar_congelado()
            todas = cargar(registro)
        registrados = presentes(Path(registro))
        sin_ab = filtrar(todas, h.replace("-ab", ""), hor)
        df = filtrar(todas, h, hor)
        fin, motivo = fin_de_muestra(df, registrados, espera)
        if fin is None:
            log(_aviso_incompleta(f"Estudio {estudio} {h}", motivo, registrados, hoy))
            continue
        if hoy < fin:
            log(f"Estudio {estudio} {h}: la muestra termina el {fin - pd.Timedelta(days=1):%Y-%m-%d}; no antes "
                f"(lleva {con_resultado(df, fin)} operaciones con resultado). No se evaluó.")
            continue
        falta = dias_faltantes(fin, registro)
        if falta:  # evaluación única: no gastarla con días sin registrar
            log(aviso_faltantes(f"Estudio {estudio} {h}", falta, hoy))
            continue
        corte = (lambda x: x[x["vela"] < fin] if not x.empty else x)
        rep = evaluar(corte(df), col)
        rep["veredicto"] = ("CONFIRMA" if rep["pasa"] else
                            "SIN DATOS SUFICIENTES" if rep["operaciones"] < MIN_OPS else "NO CONFIRMA")
        rep.update({"estudio": f"Estudio {estudio} — confirmación del blitz de BTC (IQ Option, 3 min, pago 86 %)",
                    "hipotesis": h, "descripcion": DESCRIPCION[h], "modelo": MODELO, "alfa": ALFA, "equilibrio": EQ,
                    "muestra": motivo, "espera_hasta_300": espera,
                    "velas_periodo": [str(INICIO.date()), str((fin - pd.Timedelta(days=1)).date())],
                    "horario_iq": hor if ab else None, "informativo": informativo(corte(sin_ab), col, ab, hor),
                    "dias_perdidos": perdidos_en(Path(registro), INICIO, fin), "git_sha": git_sha(),
                    "evaluado": str(hoy)})
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log(f"Estudio {estudio} {h}: {rep['veredicto']} | {rep['criterios']}")
        hechas[h] = rep
    if hechas:
        log(f"Consecuencias (intersección-unión): {consecuencias(salidas)}")
    return hechas
