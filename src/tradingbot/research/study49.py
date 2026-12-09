"""Estudio 49 (pre-registro en docs/01, 2026-11-05): confirmación del filtro de «racha reciente» del Estudio 48 con las
señales ya registradas del modelo congelado de BTC (H16b, `results/registro/btc/*.jsonl`).

Se evalúa UNA sola vez, después del sello del registro (2027-01-19). Antes de esa fecha `run` se niega a leer los
resultados (salvo en las pruebas, que pasan `hoy`).

Corrección del 2026-12-06 (nota de procedimiento en docs/01), antes de abrir el registro (sin mirar ningún acierto
ni cambiar criterios):
- si falta un día de la ventana base, no se evalúa: `run` devuelve {} y la cola repite la orden (código 3);
- la ampliación usa una rejilla FIJA, que no depende del día en que se corre: cortes END + 7·k días (el último, en
  END_MAX), solo con días seguidos ya registrados. Mientras el siguiente corte no esté registrado, solo el conteo.

Revisión del 2026-12-08 (nota en docs/01): si el corte no llega porque FALTA el archivo de un día ya terminado, el
mensaje nombra ese día y su atraso (con «::error::» si pasa de 3 días); un día declarado perdido (`perdidos.txt`,
research/dias_perdidos.py) cuenta como registrado y sin señales, para que un día que nunca llega no bloquee para siempre.
Pruebas de mutación del 2026-12-08 (nota común 6 al final de docs/01): solo filas del modelo congelado; sin ninguna fila,
conteo 0 en vez de error; «p ≥ 0,60» informativo con la marca exacta `umbral_060`; el informe lista solo los días
perdidos de su ventana. `load_signals` lo usa también el Estudio 58.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..live.registro import SELLO
from .confirmacion_btc import MODELO, p060
from .dias_perdidos import (ARCHIVO, ATRASO_AVISO, PLAZO_DIAS, archivos, atraso, aviso_faltantes, perdidos_en,
                            presentes)
from .experiment import git_sha, jsonable
from .study48 import evaluate_filter, persistence, streak_rates

PAYOUT = 0.85
BE = 1 / (1 + PAYOUT)
START = pd.Timestamp("2026-10-26", tz="UTC")
END = pd.Timestamp("2027-01-19", tz="UTC")  # velas hasta el 2027-01-18 23:59
END_MAX = pd.Timestamp("2027-04-26", tz="UTC")  # ampliación máxima si faltan operaciones
RESOLVED_AFTER = pd.Timedelta(minutes=3)  # vela ≤ t − 3 min → ya resuelta
MIN_OPS = 300
N_BOOT = 10_000
SALIDA = Path("results/estudio49")  # la CLI mira aquí si la evaluación única ya está hecha
_MAP = {"gana": 1.0, "pierde": -1.0, "empate": 0.0}


def load_signals(reg_dir: Path, end: pd.Timestamp = END) -> pd.DataFrame:
    rows = []
    for f in archivos(reg_dir):  # sin los días declarados perdidos (revisión final del 2026-12-08)
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    df = pd.DataFrame(rows, columns=["vela", "resultado", "p", "umbral_060", "modelo"])
    # Sin filas también sale la columna «res» (antes: KeyError), y solo cuenta el modelo congelado, como en los
    # Estudios 16 y 21 (revisión del 2026-12-08; hoy el registro de BTC solo trae ese modelo).
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    df = df[(df["vela"] >= START) & (df["vela"] < end) & df["resultado"].isin(list(_MAP)) & (df["modelo"] == MODELO)]
    df = df.drop_duplicates("vela").sort_values("vela").reset_index(drop=True)
    df["res"] = df["resultado"].map(_MAP).astype(float)
    return df


def missing_days(reg_dir: Path, end: pd.Timestamp = END) -> list[str]:
    """Días de la ventana [START, end) sin archivo `AAAA-MM-DD.jsonl` en el registro (el registro diario los reintenta)
    ni declarados perdidos."""
    have = presentes(reg_dir)
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(START, end, freq="D", inclusive="left") if f"{d:%Y-%m-%d}" not in have]


def _last_contiguous_end(reg_dir: Path) -> pd.Timestamp:
    """Fin (exclusivo) del tramo de días seguidos con archivo (o declarados perdidos), empezando en START: es el primer
    día que falta."""
    have = presentes(reg_dir)
    d = START
    while f"{d:%Y-%m-%d}" in have and d < END_MAX:
        d += pd.Timedelta(days=1)
    return d


def no_llega(reg_dir: Path, nuevo: pd.Timestamp, hoy: pd.Timestamp, exigir_completo: bool = True) -> tuple[str, str]:
    """(prefijo, final del mensaje) cuando el siguiente corte de la ampliación, `nuevo` (exclusivo), aún no se puede
    usar. Si es porque FALTA el archivo de un día que ya terminó, lo nombra con su atraso (y «::error::» si pasa de
    ATRASO_AVISO días); si no, el corte aún no termina. Solo mira nombres de archivo."""
    dia = pd.Timedelta(days=1)
    base = f"No se evaluó: el siguiente corte de la ampliación (de 7 en 7 días) es el {nuevo - dia:%Y-%m-%d}"
    hueco = _last_contiguous_end(reg_dir) if exigir_completo else END_MAX
    if hueco < nuevo and hueco + dia <= hoy.normalize():
        a = atraso(f"{hueco:%Y-%m-%d}", hoy)
        final = f"{base}, pero falta el archivo del registro del {hueco:%Y-%m-%d} ({a} días de atraso)."
        if a > ATRASO_AVISO:
            return "::error::", (final + f" Si la fuente nunca lo publica, a los {PLAZO_DIAS} días se declara perdido "
                                 f"en {ARCHIVO} de esa carpeta (docs/10, «días perdidos»).")
        return "", final
    return "", f"{base} y aún no está registrado."


def evaluate(df: pd.DataFrame, n_boot: int = N_BOOT) -> dict:
    times = pd.DatetimeIndex(df["vela"])
    res = df["res"].to_numpy()
    ra, rb = streak_rates(times, times + RESOLVED_AFTER, res)
    out = {"senales": len(df), "persistencia": persistence(res, times), "hipotesis": {}}
    for h, rate in (("H49a", ra), ("H49b", rb)):
        e = evaluate_filter(res, times, rate, BE, PAYOUT, n_boot)
        nt, ns = e["tomadas"].get("operaciones", 0), e["saltadas"].get("operaciones", 0)
        crit = {"diferencia_ic": e["diferencia_acierto"]["lo"] > 0,
                "ev": nt > 0 and e["tomadas"]["ev"] > e["base"].get("ev", float("nan")),
                "min_300": nt >= MIN_OPS and ns >= MIN_OPS}
        e["ganancia_total"] = {k: (e[k].get("ev", 0.0) * e[k].get("operaciones", 0)) for k in ("base", "tomadas")}
        # p ≥ 0,60 (informativo): la marca exacta `umbral_060`, como en 16, 21 y 35 (nota 4 del 2026-12-08)
        hi = p060(df).to_numpy(dtype=bool)
        e["informativo_p060"] = evaluate_filter(res[hi], times[hi], rate[hi], BE, PAYOUT, min(n_boot, 2000)) \
            if hi.sum() else None
        out["hipotesis"][h] = {**e, "criterios": crit, "pasa": all(crit.values())}
    return out


def run(reg_dir: Path = Path("results/registro/btc"), out_dir: Path = SALIDA,
        hoy: pd.Timestamp | None = None, n_boot: int = N_BOOT, log=print, exigir_completo: bool = True) -> dict:
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    if hoy < SELLO:
        raise SystemExit(f"Estudio 49: el registro está sellado hasta {SELLO:%Y-%m-%d}; no se evalúa antes.")
    out_dir = Path(out_dir)
    destino = out_dir / "resultado.json"
    if destino.exists():  # evaluación única (nota del 2026-12-06 en docs/01): no se vuelve a calcular ni a mostrar
        log(f"Estudio 49: ya se evaluó ({destino}); evaluación única, no se repite.")
        return {}
    # Evaluación única: no gastarla con días sin registrar (nota de procedimiento del 2026-11-07 en docs/01). Sin
    # evaluar, la CLI sale con 3 y la cola repite la orden en su próxima corrida.
    falta = missing_days(reg_dir, END) if exigir_completo else []
    if falta:
        log(aviso_faltantes("Estudio 49", falta, hoy))
        return {}
    # Ampliación («se informa el conteo y se amplía»): rejilla FIJA de cortes END + 7·k días (el último, END_MAX), igual
    # sea cual sea el día en que se corre; solo con días seguidos ya registrados y nunca más allá de hoy.
    disponible = min(_last_contiguous_end(reg_dir) if exigir_completo else END_MAX, hoy.normalize())
    dia = pd.Timedelta(days=1)
    end = END
    while True:
        rep = evaluate(load_signals(reg_dir, end), n_boot)
        if all(h["criterios"]["min_300"] for h in rep["hipotesis"].values()) or end >= END_MAX:
            break
        nuevo = min(end + pd.Timedelta(days=7), END_MAX)
        if nuevo > disponible:
            # Muestra incompleta: solo el conteo (enteros), sin criterios ni archivo (nota del 2026-12-06 en docs/01).
            conteo = {h: {k: int(r[k].get("operaciones", 0)) for k in ("tomadas", "saltadas")}
                      for h, r in rep["hipotesis"].items()}
            pre, final = no_llega(reg_dir, nuevo, hoy, exigir_completo)
            log(f"{pre}Estudio 49: aún no hay {MIN_OPS} tomadas y {MIN_OPS} saltadas hasta el {end - dia:%Y-%m-%d} "
                f"({conteo}). {final}")
            return {}
        end = nuevo
    rep.update({"estudio": "Estudio 49 — confirmación del filtro de racha con señales registradas de H16b",
                "git_sha": git_sha(), "ventana": [str(START.date()), str((end - dia).date())], "equilibrio": BE,
                "dias_perdidos": perdidos_en(reg_dir, START, end)})
    for r in rep["hipotesis"].values():  # sin el mínimo solo se llega aquí en el tope (END_MAX): con lo que haya
        if not r["criterios"]["min_300"]:
            r["veredicto"] = "sin datos suficientes"
    for h, r in rep["hipotesis"].items():
        log(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    out_dir.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False), encoding="utf-8")
    return rep
