"""Registro diario automático (prueba hacia adelante, sin intervención del usuario).

Cada día, con datos públicos del día anterior, se calcula qué señales habría dado cada estrategia congelada y si
acertaron:
- **BTC 1 min** (modelo congelado H16b, aviso en el segundo 50, clic a +10 s) con las velas de 1 s de Binance;
- **reversión nocturna en divisas** (21–24 UTC, variantes «actual» y «fuerte», clic a +10 s) con los precios
  medios de la API pública de Deriv.
- **blitz de BTC de IQ Option** (modelo congelado del Estudio 44, 3 min, pago 86 %) con Binance (archivos diarios),
  Bybit (archivo público de operaciones), OKX (API) y Gate (archivo diario); resultado con el promedio de 3 bolsas y con
  el precio IQ reconstruido (Estudio 47);
- **blitz de ETH** (modelo congelado del Estudio 52), con las mismas fuentes para ETH/USDT.

Se guarda un archivo por día en `results/registro/<estrategia>/AAAA-MM-DD.jsonl`. No envía órdenes.

**Sello:** las confirmaciones pre-registradas (Estudios 16, 21, 29, 44, 46, 52 y 55, entre otras) se evalúan una sola
vez, después del 2027-01-18. `resumen` solo muestra conteos, sea cual sea la fecha (antes, el 2027-01-19 empezaba a
mostrar los aciertos por su cuenta; docs/01, nota común 11): se ven con `abrir=True`, y cada apertura queda anotada.
"""

from __future__ import annotations

import gzip
import json
import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from ..data.binance import ARCHIVO_CORTADO
from ..research.contracts import BinaryContract
from ..research.features import FEATURES, compute_features
from ..research.study3 import spot_bars
from ..research.study16 import label, minute_table, partial_features
from ..timeutil import utcnow
from .anticipada import download_daily, load_bundle, quarter_turn
from .nocturna import LAT_DEFAULT_S, PAIRS, VARIANTES, DerivFeed, band_side, price_before

ROOT = Path("results/registro")
SELLO = pd.Timestamp("2027-01-19", tz="UTC")
CACHE = Path("data/processed/registro")
# Archivo dañado de cualquier fuente: zip o CSV de Binance, y gzip de Bybit o Gate cortado (EOFError) o que no lo es
ARCHIVO_DANADO = ARCHIVO_CORTADO + (EOFError, gzip.BadGzipFile)
SIN_ARCHIVO = (FileNotFoundError,) + ARCHIVO_DANADO  # sin publicar o dañado
INESPERADO = "error inesperado"  # así empieza el estado de una carpeta que falló por algo que no es la fuente ni la red
# Un día que no llega entero espera, porque lo que se escribe ya no cambia. Pasados PLAZO_DIAS desde que terminó se
# registra con lo que haya, antes de que a los 14 la regla mecánica lo declare perdido (docs/01, notas comunes 11 y 12).
PLAZO_DIAS = 10
MINUTOS_MIN = 1397  # 97 % de los 1 440: perder una sola página de OKX del día (100 min) ya lo deja por debajo


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tmp.replace(path)


# ------------------------------------------------------------------------------------- días a medias y archivos vecinos
def en_plazo(d0: pd.Timestamp, dias: int = PLAZO_DIAS, now: pd.Timestamp | None = None) -> bool:
    """¿Se puede esperar todavía? Sí, hasta `dias` días después de terminar el día `d0`."""
    now = pd.Timestamp(now if now is not None else utcnow())
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    return now < d0 + pd.Timedelta(days=1 + dias)


def exige_dia_entero(d0: pd.Timestamp, listos: int) -> None:
    """`listos` = minutos del día `d0` con todas las variables del modelo. Si la fuente lo entregó a medias, error y el
    día queda pendiente; pasado el plazo, solo un aviso."""
    if listos >= MINUTOS_MIN:
        return
    falta = f"solo {listos} de los 1440 minutos del {d0:%Y-%m-%d} tienen todos sus datos"
    if en_plazo(d0):
        raise ConnectionError(falta)
    print(f"::warning::{falta}; pasados {PLAZO_DIAS} días, se registra con lo que hay")


def con_plazo(d0: pd.Timestamp, fn, *args, fallos=SIN_ARCHIVO, opcional: bool = False):
    """`fn(*args)`, que pide algo que no es del propio día `d0` o que solo sirve para su etiqueta reconstruida. Si falla,
    el mismo error y `d0` queda pendiente; pasado el plazo, None con un aviso: `d0` se registra sin eso.

    `opcional`: un archivo del día siguiente. Solo cierra las últimas etiquetas y en un registro puntual aún no existe:
    si no está publicado, None sin esperar."""
    try:
        return fn(*args)
    except fallos as exc:
        if opcional and isinstance(exc, FileNotFoundError):
            return None
        if en_plazo(d0):
            raise
        print(f"::warning::{_linea(exc)}; pasados {PLAZO_DIAS} días, el {d0:%Y-%m-%d} se registra sin eso")
        return None


def velas(intervalo: str, d: pd.Timestamp, cache: Path, symbol: str) -> pd.DataFrame:
    """Las velas de 1m o 1s de Binance del día `d` (archivo diario)."""
    return download_daily(intervalo, f"{d:%Y-%m-%d}", f"{d + pd.Timedelta(days=1):%Y-%m-%d}", cache, symbol)


def velas_1m(d0: pd.Timestamp, cache: Path, symbol: str) -> pd.DataFrame:
    """Velas de 1 min del día `d0` y de los 3 anteriores, de donde arrancan las variables (les bastan unas 4 horas)."""
    antes = [con_plazo(d0, velas, "1m", d0 - pd.Timedelta(days=i), cache, symbol) for i in (3, 2, 1)]
    return pd.concat([*antes, velas("1m", d0, cache, symbol)])


def siguiente(intervalo: str, d0: pd.Timestamp, minutos: int, cache: Path, symbol: str) -> pd.DataFrame | None:
    """Los primeros `minutos` de velas del día siguiente a `d0`, que cierran sus últimas etiquetas; None si no están."""
    d1 = d0 + pd.Timedelta(days=1)
    v = con_plazo(d0, velas, intervalo, d1, cache, symbol, opcional=True)
    return None if v is None else v[v.index < d1 + pd.Timedelta(minutes=minutos)]


# ----------------------------------------------------------------------------------------------------- BTC
def btc_day(day: str, cache: Path = CACHE, bundle: dict | None = None, symbol: str = "BTCUSDT",
            pago_filtro: float = 0.85) -> list[dict]:
    """Señales de un modelo congelado con aviso anticipado (BTC H16b por defecto; ETH en `eth_day`) en el día `day`
    (UTC) y su resultado con las velas de 1 s de Binance. El registro filtra con EV ≥ margen al pago del 85 %;
    `pago_filtro=0.87` da la política del Estudio 19 (solo la usa su evaluador de la confirmación)."""
    b = bundle or load_bundle()
    d0 = pd.Timestamp(day, tz="UTC")
    d1 = d0 + pd.Timedelta(days=1)
    m1 = velas_1m(d0, cache, symbol)
    sec = pd.concat([velas("1s", d0, cache, symbol), siguiente("1s", d0, 5, cache, symbol)])
    bars = spot_bars(m1[~m1.index.duplicated(keep="last")].sort_index())
    minutes = pd.date_range(d0, d1, freq="min", tz="UTC", inclusive="left")
    tab = minute_table(sec, minutes).reindex(bars.index)
    prev = compute_features(bars).shift(1)
    X = pd.concat([prev[FEATURES], partial_features(tab, bars["o"], np.exp(prev["lvol60"]), b["k"])], axis=1)
    X = X[b["features"]]
    day_rows = (bars.index >= d0) & (bars.index < d1) & X.notna().all(axis=1).to_numpy()
    exige_dia_entero(d0, int(day_rows.sum()))
    idx = bars.index[day_rows]
    if not len(idx):  # pasado el plazo, ni un minuto completo
        return []
    p_up = b["calibrator"].transform(b["model"].predict_proba(X[day_rows].to_numpy())[:, 1])
    y = label(tab, b["k"], b["latencia"])[day_rows]
    side = np.where(p_up >= 0.5, 1, -1)
    p_dir = np.where(side == 1, p_up, 1 - p_up)
    q = np.full(len(p_dir), b["q"])
    ev85 = BinaryContract(0.85, "refund").ev(p_dir, q)
    ev87 = BinaryContract(0.87, "refund").ev(p_dir, q)
    rows = []
    ev_filtro = BinaryContract(pago_filtro, "refund").ev(p_dir, q)
    for i in np.flatnonzero(ev_filtro >= b["ev_margin"]):  # con 0,85 es idéntico a ev85
        t = idx[i]
        r = None if np.isnan(y[i]) else ("empate" if y[i] == 0 else ("gana" if y[i] == side[i] else "pierde"))
        rows.append({"vela": t.isoformat(), "lado": "CALL" if side[i] > 0 else "PUT", "p": round(float(p_dir[i]), 4),
                     "ev85": round(float(ev85[i]), 4), "ev87": round(float(ev87[i]), 4),
                     "umbral_060": bool(p_dir[i] >= 0.60), "cuarto_hora": bool(quarter_turn(t, 1)),
                     "resultado": r, "modelo": b["model_id"]})
    return rows


def eth_day(day: str) -> list[dict]:
    """ETH/USDT con su modelo congelado (Estudio 35)."""
    from ..research.study35 import MODEL_PATH, REG_PATH

    return btc_day(day, CACHE / "eth", load_bundle(MODEL_PATH, REG_PATH), "ETHUSDT")


# ----------------------------------------------------------------------------------------------- blitz de IQ Option
# Desde los servidores de GitHub (EE. UU.) la API de Bybit está bloqueada; su archivo público diario de operaciones,
# no. Su último precio de cada minuto coincide con el cierre de sus velas (comprobado el 2026-11-01: 1 440 de 1 440).
BYBIT_URL = "https://public.bybit.com/spot/{s}/{s}_{d}.csv.gz"


def _cached(path: Path, make) -> pd.Series:
    if path.exists():
        return pd.read_parquet(path)["c"]
    s = make()
    path.parent.mkdir(parents=True, exist_ok=True)
    s.to_frame("c").to_parquet(path)
    return s


def bybit_closes(day: pd.Timestamp, cache: Path = CACHE / "blitz", symbol: str = "BTCUSDT") -> pd.Series:
    """Cierres de 1 min al contado de Bybit (BTC/USDT por defecto): último precio de cada minuto de su archivo diario."""
    import io

    from ..data.http import NotFound, get_bytes, make_session

    def make():
        try:
            raw = get_bytes(make_session(), BYBIT_URL.format(s=symbol, d=f"{day:%Y-%m-%d}"), timeout=300)
        except NotFound as exc:
            raise FileNotFoundError(f"Bybit aún no publica el {day:%Y-%m-%d}") from exc
        df = pd.read_csv(io.BytesIO(gzip.decompress(raw)), usecols=["timestamp", "price"])
        if df.empty:  # solo la cabecera: sin esto, el día quedaría registrado como un día sin señales
            raise pd.errors.EmptyDataError(f"Bybit {symbol} {day:%Y-%m-%d}: el archivo no trae ninguna operación")
        s = pd.Series(df["price"].to_numpy(float), index=pd.to_datetime(df["timestamp"], unit="ms", utc=True))
        s = s.sort_index()
        return s.groupby(s.index.floor("min")).last()

    return _cached(Path(cache) / "bybit" / f"{day:%Y-%m-%d}.parquet", make)


def gate_closes(day: pd.Timestamp, cache: Path = CACHE / "blitz", symbol: str = "BTCUSDT") -> pd.Series:
    """Cierres de 1 min de Gate (archivo diario público), para el precio IQ reconstruido (Estudio 47)."""
    from ..data.http import NotFound, get_bytes, make_session
    from ..research.bolsas import GATE_URL
    from ..research.study47 import parse_gate
    from .blitz import NOMBRES

    def make():
        url = GATE_URL.format(ym=f"{day:%Y%m}", pair=NOMBRES[symbol]["gate"], d=f"{day:%Y%m%d}")
        try:
            s = parse_gate(get_bytes(make_session(), url, timeout=120))
        except NotFound as exc:
            raise FileNotFoundError(f"Gate aún no publica el {day:%Y-%m-%d}") from exc
        if s.empty:  # como si no estuviera: se espera y, pasados GATE_ESPERA_DIAS, el día queda sin resultado_iq
            raise FileNotFoundError(f"Gate publicó vacío el {day:%Y-%m-%d}")
        return s

    return _cached(Path(cache) / "gate" / f"{day:%Y-%m-%d}.parquet", make)


def okx_closes(a: pd.Timestamp, b: pd.Timestamp, symbol: str = "BTCUSDT") -> pd.Series:
    """Cierres de 1 min de OKX entre a y b (API pública, con reintentos)."""
    from ..research.bolsas import _okx
    from ..research.study41 import pages
    from .blitz import NOMBRES

    s, rows = requests.Session(), []
    for x, y in pages(a, b, 100):
        rows.extend(r for r in _okx(s, NOMBRES[symbol]["okx"], x, y)
                    if int(x.timestamp() * 1000) <= r[0] <= int(y.timestamp() * 1000))
    ser = pd.Series(dict(rows), dtype=float).sort_index()
    ser.index = pd.to_datetime(ser.index, unit="ms", utc=True)
    return ser


def okx_del_dia(d0: pd.Timestamp, hasta: pd.Timestamp, symbol: str = "BTCUSDT") -> pd.Series:
    """Cierres de OKX desde 2 h antes del día `d0` hasta `hasta`, para el registro. Sin ninguna vela del propio día no
    es un día sin señales, es que la API no lo entregó: queda pendiente (el 43 aplica su regla con `okx_closes`)."""
    s = okx_closes(d0 - pd.Timedelta(hours=2), hasta, symbol)
    if not ((s.index >= d0) & (s.index < d0 + pd.Timedelta(days=1))).any():
        raise ConnectionError(f"OKX no devolvió ninguna vela de {symbol} del {d0:%Y-%m-%d}")
    return s


GATE_ESPERA_DIAS = 5  # Gate publica con 1–2 días de retraso; pasado esto, se da el archivo por perdido (ítem 59)


def gate_or_missing(day: pd.Timestamp, cache: Path, symbol: str = "BTCUSDT", now: pd.Timestamp | None = None,
                    log=print) -> pd.Series:
    """Cierres de Gate del día. Serie vacía si `GATE_ESPERA_DIAS` días después de terminar sigue sin publicarlo, o si
    `PLAZO_DIAS` días después el archivo sigue dañado o Gate sin responder (ítem 79); hasta entonces, el error tal cual
    (el día queda pendiente).

    Solo afecta a `resultado_iq` (H44c / H52), que queda en None ese día. Las señales y el resultado pre-registrado
    (3 bolsas: Binance, Bybit y OKX) no usan Gate. Antes, un archivo que Gate nunca publicó bloqueaba el día para
    siempre (2026-11-06)."""
    try:
        return gate_closes(day, cache, symbol)
    except FileNotFoundError as exc:
        espera, fallo = GATE_ESPERA_DIAS, exc
    except Exception as exc:  # cualquiera: Gate no puede costar el día entero
        espera, fallo = PLAZO_DIAS, exc
    if en_plazo(day, espera, now):
        raise fallo
    log(f"::warning::Gate no dio el {day:%Y-%m-%d} ({symbol}) tras {espera} días ({_linea(fallo)}): resultado_iq vacío "
        "ese día")
    return pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))


def blitz_day(day: str, cache: Path = CACHE, symbol: str = "BTCUSDT") -> list[dict]:
    """Blitz de IQ Option (aviso en el segundo 50, 3 min, pago 86 %) con el modelo congelado de cada moneda: BTC
    (Estudio 44) o ETH (Estudio 52). Señales del día y su resultado con el promedio de 3 bolsas (el pre-registrado) y
    con el precio IQ reconstruido (pesos del Estudio 47)."""
    from ..research.study41 import composite
    from ..research.study42 import comp_features, label3
    from ..research.study47 import iq_price
    from .blitz import MODELOS

    b = load_bundle(*MODELOS[symbol])
    bin_cache = Path(cache) if symbol == "BTCUSDT" else Path(cache) / "eth"  # mismos archivos que btc_day / eth_day
    ven_cache = Path(cache) / ("blitz" if symbol == "BTCUSDT" else "blitz_eth")
    d0 = pd.Timestamp(day, tz="UTC")
    d1 = d0 + pd.Timedelta(days=1)
    # las últimas velas del día cierran su etiqueta de 3 min en el día siguiente
    m1 = pd.concat([velas_1m(d0, bin_cache, symbol), siguiente("1m", d0, 6, bin_cache, symbol)])
    sec = pd.concat([velas("1s", d0, bin_cache, symbol), siguiente("1s", d0, 6, bin_cache, symbol)])
    bars = spot_bars(m1[~m1.index.duplicated(keep="last")].sort_index())
    tab = minute_table(sec, pd.date_range(d0, d1, freq="min", tz="UTC", inclusive="left")).reindex(bars.index)
    prev = compute_features(bars).shift(1)
    vol = np.exp(prev["lvol60"])
    by = pd.concat([con_plazo(d0, bybit_closes, d0 - pd.Timedelta(days=1), ven_cache, symbol),
                    bybit_closes(d0, ven_cache, symbol),
                    con_plazo(d0, bybit_closes, d1, ven_cache, symbol, opcional=True)])
    ok = okx_del_dia(d0, d1 + pd.Timedelta(minutes=5), symbol)
    ga = gate_or_missing(d0, ven_cache, symbol)
    try:
        ga = pd.concat([ga, gate_closes(d1, ven_cache, symbol)])
    except Exception:  # el del día siguiente suele no existir aún; con cualquier otro fallo, lo mismo (nota común 11)
        pass
    bn = bars["c"]
    comp = composite({"binance": bn, "bybit": by[~by.index.duplicated()], "okx": ok})
    X = pd.concat([prev[FEATURES], partial_features(tab, bars["o"], vol, b["k"]), comp_features(comp, bn, vol, bars.index)],
                  axis=1)[b["features"]]
    day_rows = (bars.index >= d0) & (bars.index < d1) & X.notna().all(axis=1).to_numpy()
    exige_dia_entero(d0, int(day_rows.sum()))
    idx = bars.index[day_rows]
    if not len(idx):  # pasado el plazo, ni un minuto completo
        return []
    p_up = b["calibrator"].transform(b["model"].predict_proba(X[day_rows].to_numpy())[:, 1])
    side = np.where(p_up >= 0.5, 1, -1)
    p_dir = np.where(side == 1, p_up, 1 - p_up)
    ev = BinaryContract(b["payout"], "refund").ev(p_dir, np.full(len(p_dir), b["q"]))
    y3 = label3(comp, idx)
    yiq = label3(iq_price({"binance": bn, "bybit": by[~by.index.duplicated()], "okx": ok, "gate": ga[~ga.index.duplicated()]}), idx)

    def res(y, i):
        return None if np.isnan(y[i]) else ("empate" if y[i] == 0 else ("gana" if y[i] == side[i] else "pierde"))

    return [{"vela": idx[i].isoformat(), "lado": "CALL" if side[i] > 0 else "PUT", "p": round(float(p_dir[i]), 4),
             "ev86": round(float(ev[i]), 4), "p057": bool(p_dir[i] >= 0.57),
             "horario_usuario": bool(2 <= idx[i].hour < 6), "resultado": res(y3, i), "resultado_iq": res(yiq, i),
             "modelo": b["model_id"]} for i in np.flatnonzero(ev >= b["ev_margin"])]


def _okx_api(s, url: str, params: dict) -> list:
    """Una página de la API pública de OKX. Un error suyo llega con otro `code` y «data» vacío, igual que el final de
    una lista: se repite con pausa, como un corte de red, y si sigue es un error (RuntimeError), no una lista terminada."""
    for intento in range(6):
        try:
            r = s.get(url, params=params, timeout=20).json()
            if r.get("code") == "0":
                return r.get("data") or []
            motivo = f"{r.get('code')} {r.get('msg')}"
        except requests.RequestException as exc:  # también si la respuesta no es JSON
            motivo = _linea(exc)
        time.sleep(2 * (intento + 1))
    raise RuntimeError(f"OKX no respondió bien: {motivo}")


def okx_resultados(symbol: str, d0: pd.Timestamp, d1: pd.Timestamp, session=None, dur: int = 5) -> dict[str, dict]:
    """Resultados oficiales de los contratos de 5 o 15 min de OKX que vencen en [d0, d1] (API pública, página a página),
    por el nombre que sale de su hora de vencimiento (`inst_vencido`: OKX borra el nombre, no el resultado)."""
    from .okx_eventos import OKX, inst_vencido, serie

    s = session or requests.Session()
    out, after = {}, int((d1 + pd.Timedelta(minutes=10)).timestamp() * 1000)
    for _ in range(40):
        try:
            data = _okx_api(s, OKX + "/api/v5/public/event-contract/markets",
                            {"seriesId": serie(symbol, dur), "state": "expired", "after": after})
        except RuntimeError as exc:
            if en_plazo(d0):  # OKX los guarda 35 días: el día espera
                raise
            # pasado el plazo, lo que falte usa la etiqueta reconstruida, como dicen los pre-registros
            print(f"::warning::Resultados oficiales de {serie(symbol, dur)} incompletos: {exc}")
            break
        if not data:
            break
        for x in data:
            if x.get("settleValue"):
                out[inst_vencido(symbol, x["expTime"], dur)] = {
                    "outcome": x["outcome"], "partida": float(x["floorStrike"]),
                    "liquidacion": float(x["settleValue"]), "vence": int(x["expTime"])}
        oldest = min(int(x["expTime"]) for x in data)
        if oldest <= d0.timestamp() * 1000:
            break
        after = oldest
    return out


def okx_day(day: str, symbol: str = "ETHUSDT", cache: Path = CACHE, dur: int = 5) -> list[dict]:
    """Event contracts de OKX de 5 min (modelo congelado del Estudio 55) o de 15 min (Estudio 60): señales del día
    (decisión en el segundo 50 antes de cada ventana, compra a 0,52 con comisión) y su resultado OFICIAL de OKX."""
    from ..research.study41 import composite
    from ..research.study42 import comp_features
    from .okx_eventos import PRECIO_REF, costo, inst_id, modelos

    b = load_bundle(*modelos(dur)[symbol])
    extra = pd.Timedelta(minutes=b["duracion_min"] + 5)  # la última ventana del día vence después de medianoche
    bin_cache = Path(cache) if symbol == "BTCUSDT" else Path(cache) / "eth"
    ven_cache = Path(cache) / ("blitz" if symbol == "BTCUSDT" else "blitz_eth")
    d0 = pd.Timestamp(day, tz="UTC")
    d1 = d0 + pd.Timedelta(days=1)
    m1 = velas_1m(d0, bin_cache, symbol)
    sec = velas("1s", d0, bin_cache, symbol)
    bars = spot_bars(m1[~m1.index.duplicated(keep="last")].sort_index())
    tab = minute_table(sec, pd.date_range(d0, d1, freq="min", tz="UTC", inclusive="left")).reindex(bars.index)
    prev = compute_features(bars).shift(1)
    vol = np.exp(prev["lvol60"])
    by = pd.concat([con_plazo(d0, bybit_closes, d0 - pd.Timedelta(days=1), ven_cache, symbol),
                    bybit_closes(d0, ven_cache, symbol)])
    okc = okx_del_dia(d0, d1, symbol)
    comp = composite({"binance": bars["c"], "bybit": by[~by.index.duplicated()], "okx": okc[~okc.index.duplicated()]})
    X = pd.concat([prev[FEATURES], partial_features(tab, bars["o"], vol, b["k"]),
                   comp_features(comp, bars["c"], vol, bars.index)], axis=1)[b["features"]]
    listas = (bars.index >= d0) & (bars.index < d1) & X.notna().all(axis=1).to_numpy()
    exige_dia_entero(d0, int(listas.sum()))
    rows_ok = listas & (((bars.index.minute + 1) % b["duracion_min"]) == 0)
    idx = bars.index[rows_ok]
    if not len(idx):
        return []
    p_up = b["calibrator"].transform(b["model"].predict_proba(X[rows_ok].to_numpy())[:, 1])
    side = np.where(p_up >= 0.5, 1, -1)
    p_dir = np.where(side == 1, p_up, 1 - p_up)
    ev = p_dir - costo(PRECIO_REF)
    take = np.flatnonzero(ev >= 0.02)
    oficiales = okx_resultados(symbol, d0, d1 + extra, dur=b["duracion_min"]) if len(take) else {}
    # OKX lista los contratos vencidos unas 5 semanas: si falta el oficial, se usa la etiqueta reconstruida del
    # Estudio 54 (índice de OKX de 1 min + velas de 1 s de Binance), que coincidió con el oficial en 97,8–100 %.
    recon = np.full(len(idx), np.nan)
    faltan = [i for i in take if inst_id(symbol, idx[i] + pd.Timedelta(minutes=1), b["duracion_min"]) not in oficiales]
    if faltan:
        from ..research.study54 import SIMBOLOS, settle_labels

        ix = con_plazo(d0, okx_index_closes, SIMBOLOS[symbol]["indice"], d0 - pd.Timedelta(minutes=30), d1 + extra,
                       fallos=RuntimeError)
        if ix is not None:
            sec2 = pd.concat([sec, siguiente("1s", d0, b["duracion_min"] + 5, bin_cache, symbol)])
            sec2 = sec2[~sec2.index.duplicated(keep="last")].sort_index()
            recon[faltan] = settle_labels(idx[faltan], b["duracion_min"], ix, bars["c"], sec2.index,
                                          sec2["c"].to_numpy(float))
    out = []
    for i in take:
        ventana = idx[i] + pd.Timedelta(minutes=1)
        inst = inst_id(symbol, ventana, b["duracion_min"])
        r = oficiales.get(inst)
        if r is not None:
            res, fuente = ("gana" if (r["outcome"] == "1") == (side[i] == 1) else "pierde"), "oficial"
        elif not np.isnan(recon[i]):
            res, fuente = ("gana" if recon[i] == side[i] else "pierde"), "reconstruido"
        else:
            res, fuente = None, None
        out.append({"ventana": ventana.isoformat(), "instrumento": inst, "lado": "Up" if side[i] > 0 else "Down",
                    "p": round(float(p_dir[i]), 4), "ev_accion": round(float(ev[i]), 4),
                    "horario_usuario": bool(2 <= ventana.hour < 6), "resultado": res, "fuente": fuente,
                    "partida": r and r["partida"], "liquidacion": r and r["liquidacion"], "modelo": b["model_id"]})
    return out


def okx_index_closes(indice: str, a: pd.Timestamp, b: pd.Timestamp) -> pd.Series:
    """Cierres de 1 min del índice de OKX entre a y b (API pública `history-index-candles`)."""
    s, rows, after = requests.Session(), [], int(b.timestamp() * 1000)
    while after > a.timestamp() * 1000:
        data = _okx_api(s, "https://www.okx.com/api/v5/market/history-index-candles",
                        {"instId": indice, "bar": "1m", "after": after, "limit": 100})
        if not data:
            break
        rows += [(int(x[0]), float(x[4])) for x in data]
        after = min(int(x[0]) for x in data)
    if not rows:  # sin esto, la señal quedaría escrita sin resultado: el índice «falta» (nota común 12)
        raise RuntimeError(f"OKX no devolvió ninguna vela del índice {indice}")
    ser = pd.Series(dict(rows), dtype=float).sort_index()
    ser.index = pd.to_datetime(ser.index, unit="ms", utc=True)
    return ser


def okx_eth_day(day: str) -> list[dict]:
    return okx_day(day, "ETHUSDT")


def okx_btc_day(day: str) -> list[dict]:
    return okx_day(day, "BTCUSDT")


def okx15_eth_day(day: str) -> list[dict]:  # Estudio 60
    return okx_day(day, "ETHUSDT", dur=15)


def okx15_btc_day(day: str) -> list[dict]:
    return okx_day(day, "BTCUSDT", dur=15)


# ----------------------------------------------------------------------------------------------- divisas
def night_day(day: str, feed: DerivFeed | None = None, pairs=PAIRS) -> list[dict]:
    """Señales de la reversión nocturna (21–24 UTC del día `day`) con velas y ticks de Deriv, clic a +10 s."""
    f = feed or DerivFeed()
    d0 = pd.Timestamp(day, tz="UTC")
    w0, w1 = d0 + pd.Timedelta(hours=21), d0 + pd.Timedelta(hours=24)
    rows = []
    for pair in pairs:
        r = f._call({"ticks_history": f"frx{pair}", "style": "candles", "granularity": 60, "count": 5000,
                     "start": int((w0 - pd.Timedelta(hours=1)).timestamp()), "end": int(w1.timestamp())})
        c = pd.DataFrame(r.get("candles", []))
        if c.empty:
            continue
        c = c.set_index("epoch")["close"].astype(float)
        # Ticks de toda la ventana en bloques de 15 min (Deriv entrega como mucho 1 000 ticks por petición)
        tt, pp = [], []
        start, stop = int(w0.timestamp()) - 120, int(w1.timestamp()) + max(v[2] for v in VARIANTES.values()) + 30
        for a in range(start, stop, 900):
            ti, pr = f.ticks(pair, a, min(a + 900, stop))
            tt.append(ti)
            pp.append(pr)
        times = np.concatenate(tt) if tt else np.array([])
        order = np.argsort(times, kind="stable")
        times, prices = times[order], (np.concatenate(pp) if pp else np.array([]))[order]
        for var, (n, k, dur) in VARIANTES.items():
            busy = 0
            for t in range(int(w0.timestamp()), int(w1.timestamp()), 60):
                if t < busy:
                    continue
                closed = c[c.index < t]
                if closed.empty or closed.index[-1] != t - 60:
                    continue
                last = closed.iloc[-n:]
                if len(last) < n or (np.diff(last.index.to_numpy()) != 60).any():
                    continue
                side = band_side(closed.to_numpy(), n, k)
                if side == 0:
                    continue
                busy = t + dur
                e_t = t + LAT_DEFAULT_S
                e, x = price_before(times, prices, e_t), price_before(times, prices, e_t + dur)
                res = None if e is None or x is None else (0 if abs(x - e) < 1e-9 else (1 if x > e else -1))
                rows.append({"vela": pd.Timestamp(t, unit="s", tz="UTC").isoformat(), "par": pair, "variante": var,
                             "lado": "CALL" if side > 0 else "PUT", "vencimiento_min": dur // 60,
                             "hora_fuerte": pd.Timestamp(t, unit="s", tz="UTC").hour == 22,
                             "entrada": e, "salida": x,
                             "resultado": None if res is None else ("empate" if res == 0 else
                                                                    ("gana" if res == side else "pierde"))})
    return rows


# --------------------------------------------------------------------------------------------- orquestación
def blitz_eth_day(day: str) -> list[dict]:
    """Blitz de ETH (modelo congelado del Estudio 52)."""
    return blitz_day(day, symbol="ETHUSDT")


def _linea(exc: Exception) -> str:
    """Tipo y mensaje en una sola línea: GitHub corta un «::error::» en el primer salto."""
    return f"{type(exc).__name__}: {' '.join(str(exc).split())}"


def _pendiente(exc: Exception) -> bool:
    """¿Es algo que se arregla solo: sin publicar todavía, o la red? `get_bytes` (RuntimeError), Deriv (ConnectionError)
    y las consultas a OKX que se piden sin reintentos (RequestException, también si la respuesta no es JSON). Un archivo
    que falta en el disco trae su nombre (`filename`): es nuestro (un modelo o su configuración), no de la fuente."""
    if isinstance(exc, FileNotFoundError):
        return exc.filename is None
    return isinstance(exc, (ConnectionError, RuntimeError, requests.RequestException))


SIN_OKX = ("btc", "eth", "nocturna")  # las carpetas que no consultan OKX


def run_day(day: str, root: Path = ROOT, log=print, elegidas=None) -> dict:
    """Registra el día `day` en cada carpeta (o solo en las `elegidas`) que no lo tenga. Cada una va por su cuenta: si
    una falla, no se escribe su archivo (queda pendiente y se repite en la corrida siguiente) y las demás siguen, porque
    un día sin archivo se declara perdido a los 14 días (docs/10, «días perdidos»). Devuelve el estado de cada una."""
    from ..research.dias_perdidos import perdidos
    from . import gran_bot

    tareas = {"btc": btc_day, "eth": eth_day, "nocturna": night_day, "blitz": blitz_day, "blitz_eth": blitz_eth_day,
              "okx_eth": okx_eth_day, "okx_btc": okx_btc_day, "okx15_eth": okx15_eth_day, "okx15_btc": okx15_btc_day,
              "gran5": gran_bot.gran5_day, "gran15": gran_bot.gran15_day, "granblitz": gran_bot.granblitz_day}
    out = {}
    for name in tareas if elegidas is None else elegidas:
        path = Path(root) / name / f"{day}.jsonl"
        if path.exists():
            out[name] = "ya existía"
            continue
        try:
            perdido = day in perdidos(path.parent)
        except ValueError as exc:  # perdidos.txt con una fecha imposible: a la vista, sin frenar el registro del resto
            log(f"::error::{name}: {path.parent / 'perdidos.txt'} tiene una línea inválida ({exc}); se registra igual.")
            perdido = False
        if perdido:
            # Declarado perdido (regla mecánica, research/dias_perdidos.py): cuenta como registrado y SIN señales en
            # las confirmaciones, así que no se registra aunque sus datos aparezcan después (revisión del 2026-12-08).
            out[name] = "declarado perdido"
            continue
        try:
            rows = tareas[name](day)
        except Exception as exc:
            if _pendiente(exc):
                out[name] = f"pendiente ({exc})"
                log(f"{name} {day}: pendiente ({exc})")
            elif isinstance(exc, ARCHIVO_DANADO):
                # zip, gzip o CSV cortado o dañado (docs/04, ítems 74 y 76): como un archivo sin publicar, pero a la vista
                out[name] = f"pendiente ({_linea(exc)})"
                log(f"::error::{name} {day}: archivo dañado ({_linea(exc)}); queda pendiente y se repite.")
            else:  # del propio programa, o una respuesta con otro formato (docs/04, ítem 76)
                # no frena a las demás carpetas, pero tampoco se esconde: `tbot registro` termina con código 1 y la
                # corrida de GitHub queda en rojo después de guardar
                out[name] = f"{INESPERADO} ({_linea(exc)})"
                log("".join(traceback.format_exception(exc)).rstrip())
                log(f"::error::{name} {day}: {INESPERADO} ({_linea(exc)}); queda pendiente y las demás carpetas siguen.")
            continue
        _write(path, rows)
        out[name] = len(rows)
        log(f"{name} {day}: {len(rows)} señales registradas")
    return out


CARPETAS = SIN_OKX + ("blitz", "blitz_eth", "okx_eth", "okx_btc", "okx15_eth", "okx15_btc", "gran5", "gran15",
                      "granblitz")


def run_pending(start: str = "2026-10-26", root: Path = ROOT, log=print) -> dict:
    """Registra todos los días completos desde `start` que aún no tengan archivo. Primero, de todos los días, las
    carpetas que no consultan OKX: si OKX dejara de responder, sus esperas (media hora por día pendiente) agotarían el
    tiempo de la corrida antes de llegar al día nuevo."""
    last = (utcnow() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    dias = [f"{d:%Y-%m-%d}" for d in pd.date_range(start, last, freq="D")]
    primero = {d: run_day(d, root, log, SIN_OKX) for d in dias}
    return {d: {**primero[d], **run_day(d, root, log, CARPETAS[len(SIN_OKX):])} for d in dias}


def inesperados(estados: dict[str, dict]) -> list[str]:
    """«carpeta día» de cada error inesperado en lo que devuelve `run_pending` ({día: {carpeta: estado}})."""
    return [f"{carpeta} {dia}" for dia, r in estados.items() for carpeta, e in r.items()
            if str(e).startswith(INESPERADO)]


def _load(root: Path, name: str) -> pd.DataFrame:
    files = sorted((Path(root) / name).glob("*.jsonl"))
    rows = [json.loads(line) for f in files for line in f.read_text(encoding="utf-8").splitlines() if line]
    return pd.DataFrame(rows)


def resumen(root: Path = ROOT, abrir: bool = False, now: pd.Timestamp | None = None) -> dict:
    """Conteos de cada carpeta. Los aciertos, solo con `abrir=True` (queda anotado), también después de SELLO: ese día
    otras muestras siguen ampliándose y faltan miradas (docs/01, nota común 11)."""
    now = now or pd.Timestamp(utcnow())
    cierre = f"{SELLO:%Y-%m-%d}" if now < SELLO else "que se pidan con --abrir"
    out = {"sellado_hasta": None if abrir else cierre}
    groups = {"btc": [("todas", None), ("p ≥ 0,60", "umbral_060"), ("cuarto de hora", "cuarto_hora")],
              "eth": [("todas", None), ("p ≥ 0,60", "umbral_060")],
              "nocturna": [("actual", ("variante", "actual")), ("fuerte", ("variante", "fuerte")),
                           ("actual, hora fuerte", "hora_fuerte")],
              "blitz": [("todas", None), ("p ≥ 0,57", "p057"), ("horario del usuario", "horario_usuario")],
              "blitz_eth": [("todas", None), ("p ≥ 0,57", "p057"), ("horario del usuario", "horario_usuario")],
              "okx_eth": [("todas", None), ("horario del usuario", "horario_usuario")],
              "okx_btc": [("todas", None), ("horario del usuario", "horario_usuario")],
              "okx15_eth": [("todas", None), ("horario del usuario", "horario_usuario")],
              "okx15_btc": [("todas", None), ("horario del usuario", "horario_usuario")]}
    for name, specs in groups.items():
        df = _load(root, name)
        out[name] = {"dias": len(list((Path(root) / name).glob("*.jsonl")))}
        for lab, cond in specs:
            g = df
            if isinstance(cond, str) and len(df):
                g = (df[df[cond]] if name in ("btc", "eth", "blitz", "blitz_eth", "okx_eth", "okx_btc", "okx15_eth",
                                              "okx15_btc")
                     else df[(df[cond]) & (df["variante"] == "actual")])
            elif isinstance(cond, tuple) and len(df):
                g = df[df[cond[0]] == cond[1]]
            n = int(len(g))
            item = {"senales": n}
            if abrir and n:
                dec = g[g["resultado"].isin(["gana", "pierde"])]
                item["acierto"] = round(float((dec["resultado"] == "gana").mean()), 4) if len(dec) else None
                item["medidas"] = int(len(dec))
            out[name][lab] = item
    # Gran bot (Estudios 64, 68 y 69): solo conteos. Sus aciertos los calculan los propios estudios (su campo
    # `resultado` es la dirección ±1 o el resultado del compuesto, no «gana/pierde»).
    for name in ("gran5", "gran15", "granblitz"):
        df = _load(root, name)
        out[name] = {"dias": len(list((Path(root) / name).glob("*.jsonl")))}
        for lab, col in (("señal del gran bot", "senal_gran"), ("señal de la base", "senal_base")):
            n = int(df[col].astype(bool).sum()) if col in df else 0
            nu = (int((df[col].astype(bool) & df["horario_usuario"].astype(bool)).sum())
                  if col in df and "horario_usuario" in df else 0)
            out[name][lab] = {"senales": n, "horario del usuario": nu}
    if abrir:
        with open(Path(root) / "aperturas_del_sello.log", "a", encoding="utf-8") as fh:
            fh.write(f"{now.isoformat()} se abrieron los aciertos "
                     f"({'antes' if now < SELLO else 'después'} del {SELLO:%Y-%m-%d})\n")
    return out


# ------------------------------------------------------------------------------------------- cruce entre carpetas
# (carpeta, registro del gran bot, su opinión de ese mismo modelo, moneda, archivo del modelo; None = contrato de OKX)
CRUCES = (("okx_eth", "gran5", "propia", "ETHUSDT", None), ("okx_btc", "gran5", "propia", "BTCUSDT", None),
          ("okx15_eth", "gran15", "propia15", "ETHUSDT", None), ("okx15_btc", "gran15", "propia15", "BTCUSDT", None),
          ("blitz", "granblitz", "propia", None, "config/senal_blitz.json"),  # None: una fila para todas las monedas
          ("blitz_eth", "gran5", "p51", "ETHUSDT", "config/senal_blitz_eth.json"),
          ("blitz_eth", "granblitz", "p51", None, "config/senal_blitz_eth.json"),
          ("btc", "gran5", "p20", "BTCUSDT", "config/senal_anticipada.json"),
          ("btc", "granblitz", "p20", None, "config/senal_anticipada.json"),
          ("eth", "granblitz", "e26_eth", None, "config/senal_anticipada_eth.json"))


def _campos(root: Path, name: str, claves: tuple[str, ...]) -> dict[str, list[tuple]]:
    """{día: filas} de una carpeta con SOLO esas claves: el resultado de cada señal ni se copia (registro sellado)."""
    return {f.stem: [tuple(json.loads(x)[k] for k in claves) for x in f.read_text(encoding="utf-8").splitlines() if x]
            for f in sorted((Path(root) / name).glob("*.jsonl"))}


def cruce(root: Path = ROOT) -> tuple[str, int]:
    """¿Quedó algún día escrito con datos a medias? El gran bot vuelve a calcular las opiniones de los mismos modelos
    con sus propias consultas a OKX, así que cada señal suelta debe estar entre las suyas, y al revés. Revisa todas las
    señales de OKX y del blitz de BTC; del blitz de ETH y de BTC 1 min, las de los minutos que terminan en una marca de
    5 (gran5) y las de los minutos que granblitz guardó; de ETH 1 min, solo estas. Mira hora, lado y probabilidad, nunca
    el resultado. Código 0 = todo coincide; 1 = alguna señal falta, sobra o cambia, o a un día del gran bot le faltan más
    de 6 ventanas de 5 min o más de 2 de 15; 2 = nada que cruzar (o, en `tbot`, la revisión falló).

    No revisa `nocturna`. Lo que falte a la vez en las dos carpetas (Binance y Bybit se bajan una sola vez para todas;
    solo OKX se consulta aparte) no sale como señal que falta, sino como ventanas sin fila del gran bot."""
    from .okx_eventos import PRECIO_REF, costo

    minuto = pd.Timedelta(minutes=1)
    gran = {g: _campos(root, g, ("ventana", "moneda", "opiniones")) for g in ("gran5", "gran15")}
    gran["granblitz"] = {d: [(vela, None, op) for vela, op in filas]  # una fila por minuto, con todas las opiniones
                         for d, filas in _campos(root, "granblitz", ("vela", "opiniones")).items()}
    lineas, codigo, cruzados = ["Cruce del registro (solo hora, lado y probabilidad; nunca resultados)."], 0, 0
    for name, g, opinion, moneda, archivo in CRUCES:
        okx = archivo is None
        rejilla = g == "gran5" and not okx  # gran5 solo opina en las velas que terminan en una marca de 5 minutos
        # granblitz solo guarda los minutos con señal del blitz de BTC (la del gran bot o la de su modelo base)
        parcial = g == "granblitz" and name != "blitz"
        if okx:
            ev, margen, arriba = (lambda p: p - costo(PRECIO_REF)), 0.02, "Up"
        else:
            j = json.loads(Path(archivo).read_text(encoding="utf-8"))
            contrato, q = BinaryContract(j["payout"], "refund"), j["q"]
            ev, margen, arriba = (lambda p, c=contrato, q=q: float(c.ev(p, q))), j["ev_margin"], "CALL"
        sueltas = _campos(root, name, ("ventana" if okx else "vela", "lado", "p"))
        dias = sorted(set(sueltas) & set(gran[g]))
        n, mal = 0, {"faltan": set(), "sobran": set(), "cambian": set(), "sin ventana en el gran bot": set()}
        for d in dias:
            suyas = {}
            for ventana, m, op in gran[g][d]:
                if m == moneda:
                    t = (pd.Timestamp(ventana) - minuto).isoformat() if rejilla else ventana
                    p_dir = max(op[opinion], 1 - op[opinion])
                    suyas[t] = (op[opinion] >= 0.5, p_dir, ev(p_dir) - margen)
            vistas = {t: (lado == arriba, p) for t, lado, p in sueltas[d]
                      if (t in suyas if parcial else not rejilla or (pd.Timestamp(t).minute + 1) % 5 == 0)}
            n += len(vistas)
            # las dos carpetas guardan la probabilidad redondeada: a menos de 1e-4 del margen no se puede exigir nada
            mal["faltan"] |= {t for t, (_, _, sobra) in suyas.items() if sobra > 1e-4 and t not in vistas}
            mal["sobran"] |= {t for t in vistas if t in suyas and suyas[t][2] < -1e-4}
            mal["cambian"] |= {t for t, (lado, p) in vistas.items()
                               if t in suyas and (suyas[t][0] != lado or abs(suyas[t][1] - p) > 1e-4)}
            mal["sin ventana en el gran bot"] |= {t for t in vistas if t not in suyas}
        cruzados += len(dias)
        texto = f"  {name} con {g}: {len(dias)} días, {n} de {sum(len(sueltas[d]) for d in dias)} señales"
        if any(mal.values()):
            codigo = 1
            horas = sorted(set().union(*mal.values()))
            texto += ("; ALERTA: " + ", ".join(f"{k} {len(v)}" for k, v in mal.items() if v) + " ("
                      + ", ".join(h[:16] for h in horas[:4]) + ("…" if len(horas) > 4 else "") + ")")
        lineas.append(texto)
    if not cruzados:
        return "No hay ningún día en común que cruzar (¿se corrió fuera de la carpeta del proyecto?).", 2
    for g, por_dia in (("gran5", 2 * 288), ("gran15", 2 * 96)):  # dos monedas, una ventana cada 5 o 15 minutos
        sin_fila = {d: por_dia - len(filas) for d, filas in gran[g].items() if len(filas) != por_dia}
        texto = f"  {g}: {len(gran[g])} días; ventanas sin fila: " + (
            ", ".join(f"{n} el {d}" for d, n in sin_fila.items()) or "ninguna")
        if any(n > por_dia // 96 for n in sin_fila.values()):  # más de 6 o de 2: ya no es un minuto suelto sin velas,
            codigo = 1  # que en gran15 quita 2 (caen las dos monedas)
            texto += "; ALERTA: a algún día le faltan demasiadas"
        lineas.append(texto)
    return "\n".join(lineas), codigo
