"""Confirmación del Estudio 19 (nota de procedimiento del 2026-12-09 en docs/01, escrita ANTES de abrir el registro):
R = 1 con el modelo congelado de H16b (`BTCUSDT-anticipada-k50-L10-35b764`), solo las velas cuyo vencimiento cae en
:00, :15, :30 o :45, política EV ≥ 0,02 con pago del 87 % y empate reembolsado.

El registro diario solo guarda las velas con EV ≥ 0,02 al 85 % (un subconjunto), así que aquí se recalcula cada día con
`registro.btc_day(..., pago_filtro=0.87)` y los archivos públicos de Binance. Comprobación de paridad: las velas con
EV ≥ 0,02 al 85 % recalculadas deben ser las mismas del registro; si no, no se evalúa.

Criterios (todos): ≥ 300 operaciones; binomial unilateral p < 0,0125 frente a 53,48 %; Wilson 95 % > 53,48 %; límite
inferior del IC 98,75 % del EV (semanas ISO) > 0; EV > 0 en ≥ 60 % de los meses con ≥ 50 operaciones. UNA sola vez,
desde el 2027-01-19 (`tbot research study19conf`, por la cola de GitHub).

Precisión del 2026-12-09 (sesión local; nota en docs/01 a continuación de la del Estudio 19; antes de abrir el registro
y sin cambiar ningún criterio):
- paridad: el registro elige las velas con el EV SIN redondear y lo guarda redondeado a 4 decimales; comparar con el EV
  guardado daba por distintas las velas con EV entre 0,01995 y 0,02, y la confirmación no se habría evaluado. Ahora
  cada día se recalcula dos veces con el mismo `btc_day` y el mismo modelo: con el filtro del registro (85 %), que debe
  dar exactamente sus velas, y con el del 87 %, que da la muestra;
- días perdidos (nota común 1 de docs/01): un día declarado en `perdidos.txt` cuenta como registrado y sin señales: no
  se recalcula ni se compara, y el informe lo lista;
- código de salida (nota común 2): si falta un día del registro que aún no está declarado perdido, no se evalúa y la
  CLI sale con 3 (la cola repite la orden); si Binance no tiene un día que el registro sí tiene, si la paridad falla o
  si el modelo cargado no es el congelado, es un error (1): no se evalúa y se anota en docs/04;
- informativos: p ≥ 0,60 con la marca exacta `umbral_060` (nota común 4) y el subconjunto «EV ≥ 0,02 al 85 %» con la
  elección del propio registro, no con el EV redondeado; con todo en empate, `min_300` según las operaciones.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .confirmacion_btc import p060
from .dias_perdidos import archivos, aviso_faltantes, perdidos, perdidos_en, presentes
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
COLS = ["vela", "lado", "p", "ev85", "ev87", "umbral_060", "cuarto_hora", "resultado", "modelo", "en_registro"]
RESULTADOS = ["gana", "pierde", "empate"]


def dias() -> list[str]:
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(INICIO, FIN, freq="D", inclusive="left")]


def dias_faltantes(registro: Path = REGISTRO) -> list[str]:
    """Días de la ventana sin archivo en el registro y sin declarar perdidos (solo mira NOMBRES de archivo)."""
    hay = presentes(registro)
    return [d for d in dias() if d not in hay]


@functools.cache
def _modelo() -> dict:
    """El modelo congelado, cargado una vez (load_bundle comprueba su SHA-256), y el mismo para los dos recálculos."""
    from ..live import registro

    b = registro.load_bundle()
    if b["model_id"] != MODELO:
        raise SystemExit(f"Estudio 19: el modelo cargado es {b['model_id']}, no el congelado {MODELO}. No se evaluó "
                         "nada; revisar y anotar en docs/04.")
    return b


def recalcular(dia: str) -> tuple[list[dict], set[str]]:
    """Las señales del día con la política del 87 % y, aparte, las velas que elige el registro diario: el MISMO
    `btc_day`, con el mismo modelo y su filtro del 85 % sobre el EV sin redondear, para que la paridad compare lo mismo
    (precisión del 2026-12-09)."""
    from ..live import registro

    b = _modelo()
    filas = registro.btc_day(dia, bundle=b, pago_filtro=PAGO)
    del_registro = {r["vela"] for r in registro.btc_day(dia, bundle=b)}
    return filas, del_registro


def _leer_registro(path: Path) -> set[str]:
    """Velas de un archivo del registro (solo la columna «vela»)."""
    return {json.loads(ln)["vela"] for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()}


def paridad(filas: list[dict], del_registro: set[str], registro_dia: set[str]) -> dict:
    """El recálculo con el filtro del registro debe dar exactamente las velas registradas ese día; y todas deben estar
    también en la política del 87 % (con más pago, más EV)."""
    v87 = {r["vela"] for r in filas}
    return {"recalculadas": len(del_registro), "registro": len(registro_dia),
            "solo_recalculo": len(del_registro - registro_dia), "solo_registro": len(registro_dia - del_registro),
            "fuera_del_87": len(del_registro - v87),
            "coinciden": del_registro == registro_dia and del_registro <= v87}


def _pnl(res: pd.Series, pago: float) -> np.ndarray:
    return np.where(res == "gana", pago, np.where(res == "pierde", -1.0, 0.0))


def _medir(d: pd.DataFrame, pago: float) -> dict:
    sin = int((~d["resultado"].isin(RESULTADOS)).sum())
    d = d[d["resultado"].isin(RESULTADOS)]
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
         & df["cuarto_hora"].eq(True) & (df["ev87"].astype(float) >= MARGEN - 1e-9))
    return df[m].drop_duplicates("vela").sort_values("vela").reset_index(drop=True)


def _en_registro(d: pd.DataFrame) -> pd.Series:
    """Velas que elige el registro diario (EV ≥ 0,02 al 85 % sin redondear; marca `en_registro` del recálculo). Solo
    si la tabla no trae la marca (pruebas que llaman a `evaluar` directamente) se usa el EV guardado."""
    if "en_registro" in d:
        return d["en_registro"].eq(True)
    return d["ev85"].astype(float) >= MARGEN - 1e-9


def evaluar(df: pd.DataFrame, n_boot: int = N_BOOT, n_dias: int | None = None) -> dict:
    d = seleccionar(df)
    out = _medir(d, PAGO)
    d = d[d["resultado"].isin(RESULTADOS)]
    n, w = out["sin_empate"], out["aciertos"]
    if not n:  # sin señales o todo en empate: nada que medir; ningún criterio de acierto se cumple
        out.update({"criterios": {"min_300": out["operaciones"] >= MIN_OPS, "binomial": False,
                                  "wilson95_mayor_equilibrio": False, "ev_limite_inferior_mayor_0": False,
                                  "meses_ev_positivo_60": False}, "pasa": False})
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
                "ganancia_total": float(pnl.sum()), "por_dia": out["operaciones"] / (n_dias or len(dias())),
                "meses": {m: {"operaciones": int(r["count"]), "ev": float(r["mean"])} for m, r in meses.iterrows()},
                "fraccion_meses_ev_positivo": frac, "criterios": crit, "pasa": all(crit.values()),
                "informativo": {"pago_85": _medir(d, 0.85),
                                "subconjunto_ev85": _medir(d[_en_registro(d)], PAGO),
                                "p_ge_060": _medir(d[p060(d)], PAGO)}})
    return out


def run(salida: Path = SALIDA, registro_dir: Path = REGISTRO, hoy: pd.Timestamp | None = None, n_boot: int = N_BOOT,
        calcular=recalcular, log=print) -> dict | None:
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < FIN:
        raise SystemExit(f"Estudio 19: el registro está sellado; la confirmación se evalúa desde el {FIN:%Y-%m-%d}.")
    salida, registro_dir = Path(salida), Path(registro_dir)
    if salida.exists():
        log(f"Estudio 19: ya se evaluó ({salida}); no se repite.")
        return None
    falta = dias_faltantes(registro_dir)
    if falta:  # antes de descargar nada; la cola repite la orden (código 3) hasta que el registro diario los complete
        log(aviso_faltantes("Estudio 19", falta, hoy))
        return None
    perd = set(perdidos(registro_dir))
    regs = {f.stem: f for f in archivos(registro_dir)}
    filas, par = [], {}
    for dia in dias():
        if dia in perd:  # cuenta como registrado y sin señales (nota común 1): ni se recalcula ni se compara
            continue
        try:
            f87, del_registro = calcular(dia)
        except FileNotFoundError as exc:
            raise SystemExit(f"Estudio 19: Binance no tiene un archivo del {dia}, que el registro sí tiene ({exc}). No se "
                             "evaluó nada; revisar y anotar en docs/04.") from exc
        par[dia] = paridad(f87, del_registro, _leer_registro(regs[dia]))
        filas.extend({**r, "en_registro": r["vela"] in del_registro} for r in f87)
    malos = [k for k, v in par.items() if not v["coinciden"]]
    if malos:
        detalle = "; ".join(f"{k}: {par[k]['solo_recalculo']} solo en el recálculo, {par[k]['solo_registro']} solo en "
                            f"el registro, {par[k]['fuera_del_87']} fuera del 87 %" for k in malos[:3])
        raise SystemExit(f"Estudio 19: el recálculo no coincide con el registro en {len(malos)} días ({detalle}"
                         f"{'…' if len(malos) > 3 else ''}). No se evaluó nada; revisar y anotar en docs/04.")
    rep = evaluar(pd.DataFrame(filas, columns=COLS), n_boot, n_dias=len(par))
    rep["veredicto"] = "CONFIRMA" if rep["pasa"] else "NO CONFIRMA"
    rep.update({"estudio": "Estudio 19 — confirmación de R = 1 (cuarto de hora, pago 87 %) con el modelo congelado H16b",
                "modelo": MODELO, "equilibrio": EQ, "alfa": ALFA, "R": 1, "R5": "no evaluada (nota del 2026-12-09)",
                "velas_periodo": [str(INICIO.date()), str((FIN - pd.Timedelta(days=1)).date())],
                "paridad_con_registro": {"dias": len(par), "velas_registro": sum(v["registro"] for v in par.values())},
                "dias_perdidos": perdidos_en(registro_dir, INICIO, FIN), "git_sha": git_sha(), "evaluado": str(hoy)})
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"Estudio 19: {rep['veredicto']} | {rep['criterios']}")
    return rep
