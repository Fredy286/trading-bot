"""Precios diarios de Yahoo Finance (gráfico público, sin cuenta), para mirar el largo plazo (Estudios 73 y 74).

Una fila por día de mercado, con el cierre (`c`), el mínimo (`l`) y, si se pide, el máximo (`h`). El archivo guardado
queda en `data/raw/diarios/`, que no se sube a GitHub: solo se publican los resultados."""

from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

import pandas as pd

from .http import NotFound, get_bytes, make_session

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=-2208988800&period2={fin}&interval=1d"
AGENTE = "Mozilla/5.0 (X11; Linux x86_64)"  # genérico: Yahoo rechaza los clientes sin nombre de navegador
RAW = Path("data/raw/diarios")


def leer(raw: bytes, maximo: bool = False) -> pd.DataFrame:
    """La respuesta de Yahoo → tabla por fecha con cierre y mínimo (vacíos incluidos; los limpia el estudio)."""
    r = json.loads(raw)["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    # la hora viene en UTC; la fecha del día de mercado es la de su bolsa (Tokio abre el día anterior en UTC)
    t = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(r["meta"]["exchangeTimezoneName"])
    t = pd.DatetimeIndex(t.tz_localize(None).normalize(), name="fecha")
    datos = {"c": q["close"], "l": q["low"], **({"h": q["high"]} if maximo else {})}
    df = pd.DataFrame(datos, index=t).astype(float)
    return df[~df.index.duplicated(keep="last")].sort_index()


def descargar(simbolo: str, hasta: pd.Timestamp, raw: Path = RAW, session=None, maximo: bool = False) -> pd.DataFrame:
    """Serie diaria de `simbolo` hasta `hasta` (incluido); la segunda vez sale del disco."""
    f = Path(raw) / f"{simbolo.strip('^').replace('=', '_')}_{hasta:%Y-%m-%d}.json"
    if not f.exists():
        s = session or make_session()
        s.headers.update({"User-Agent": AGENTE})
        fin = int((hasta + pd.Timedelta(days=1)).tz_localize("UTC").timestamp())
        try:
            datos = get_bytes(s, URL.format(s=urllib.parse.quote(simbolo), fin=fin))
        except NotFound as exc:
            raise FileNotFoundError(f"Yahoo no tiene {simbolo}") from exc
        leer(datos)  # si no es lo esperado, que falle antes de guardarlo
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(datos)
    df = leer(f.read_bytes(), maximo)
    return df[df.index <= hasta]
