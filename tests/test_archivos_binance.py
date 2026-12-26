"""Archivos cortados o dañados de data.binance.vision (revisión final del 2026-12-25; docs/04, ítem 74).

`data.binance.velas_del_zip` nunca deja pasar uno como datos; `anticipada.download_daily` (registro diario y H16a) no lo
guarda en la caché; H16a espera (3) antes del plazo, como con un fallo de red (punto 5 de su nota); el registro diario
lo deja pendiente sin detener el resto de carpetas. Sin red: `get_bytes` falso.
"""

import io
import zipfile
import zlib

import pandas as pd
import pytest

from tradingbot.data.binance import ARCHIVO_CORTADO, velas_del_zip
from tradingbot.data.http import NotFound
from tradingbot.live import anticipada, registro
from tradingbot.research import study16aconf as s16a
from tradingbot.research.sin_evaluar import SinEvaluar
from tradingbot.research.study3 import _read_klines
from tradingbot.research.study16 import _read_sec

T0 = 1793491200000000  # 2026-11-01 00:00 UTC, en microsegundos (Binance desde 2025)
URL = "https://data.binance.vision/x/BTCUSDT-1s-2026-11-01.zip"
CABECERA = (b"open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,"
            b"taker_buy_quote_volume,ignore\n")


def _csv(n: int = 3, t0: int = T0) -> bytes:
    paso = 1_000_000
    return "".join(f"{t0 + i * paso},100.0,101.0,99.0,{100 + i},1.5,{t0 + (i + 1) * paso - 1},150.0,10,0.7,70.0,0\n"
                   for i in range(n)).encode()


def _zip(contenido: bytes | None) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        if contenido is not None:
            z.writestr("x.csv", contenido)
    return b.getvalue()


def _zip_deflate_danado() -> bytes:
    """Un zip cuyo flujo comprimido está dañado (bytes del medio cambiados): `zipfile` da zlib.error o BadZipFile."""
    bueno = bytearray(_zip(_csv(2000)))
    inicio = 30 + len("x.csv")  # cabecera local del único archivo
    for i in range(inicio + 40, inicio + 80):
        bueno[i] ^= 0xFF
    return bytes(bueno)


# El tipo y el texto del error de pandas cambian con su versión (bytes que no son texto: UnicodeDecodeError en 3.0.6 y
# ParserError en 3.1.2, la de GitHub): las pruebas fijan nuestro mensaje y que nombre la causa, no la causa misma.
ILEGIBLE = "el CSV dentro del zip es ilegible ("

DANADOS = {
    "zip_sin_archivos": (_zip(None), zipfile.BadZipFile, "no trae ningún archivo"),
    "csv_vacio": (_zip(b""), pd.errors.EmptyDataError, "está vacío"),
    "solo_espacios": (_zip(b" \n\r\n\t"), pd.errors.EmptyDataError, "está vacío"),
    "solo_cabecera": (_zip(CABECERA), pd.errors.EmptyDataError, "no trae ninguna vela"),
    "comas_sin_valores": (_zip(b",,,,,,,,,,,\n"), pd.errors.EmptyDataError, "no trae ninguna vela"),
    "bytes_no_texto": (_zip(b"\x80\x81\xff\xfe" * 10), pd.errors.ParserError, ILEGIBLE),
    "tiempo_no_numerico": (_zip(_csv(2) + b"abc,1,2,0.5,9,3,1,0,2,1,0,0\n"), pd.errors.ParserError, ILEGIBLE),
    "comilla_sin_cerrar": (_zip(b'"\n'), pd.errors.ParserError, ILEGIBLE),
    "ultima_fila_cortada": (_zip(_csv(2) + b"1793491202000000,100.0,101"), pd.errors.ParserError,
                            "tiene filas incompletas"),
    "fila_cortada_en_el_tiempo": (_zip(_csv(2) + b"17934912"), pd.errors.ParserError, "tiene filas incompletas"),
}


# ------------------------------------------------------------------------------------------------ velas_del_zip -------
@pytest.mark.parametrize("lector", [_read_klines, _read_sec])
def test_un_archivo_bueno_se_lee_igual_que_con_el_lector(lector):
    df = velas_del_zip(_zip(_csv(3)), URL, lector)
    pd.testing.assert_frame_equal(df, lector(_csv(3)))
    assert len(df) == 3 and df.index[0] == pd.Timestamp("2026-11-01", tz="UTC")


@pytest.mark.parametrize("lector", [_read_klines, _read_sec])
@pytest.mark.parametrize("nombre", list(DANADOS))
def test_un_archivo_cortado_nunca_pasa_como_datos(lector, nombre):
    raw, tipo, texto = DANADOS[nombre]
    with pytest.raises(tipo) as e:
        velas_del_zip(raw, URL, lector)
    assert type(e.value) is tipo and isinstance(e.value, ARCHIVO_CORTADO)
    assert str(e.value).startswith(f"{URL}: ") and texto in str(e.value)
    assert str(e.value).endswith("(archivo cortado)")
    causa = e.value.__cause__  # solo lo «ilegible» viene de un error del lector, y el mensaje lo nombra
    assert isinstance(causa, ValueError) if texto == ILEGIBLE else causa is None
    assert causa is None or f"{ILEGIBLE}{type(causa).__name__}: {causa}) (archivo cortado)" in str(e.value)


def test_un_flujo_comprimido_danado_es_archivo_cortado():
    with pytest.raises(ARCHIVO_CORTADO):
        velas_del_zip(_zip_deflate_danado(), URL, _read_sec)


def test_archivo_cortado_son_exactamente_estos_cuatro_tipos():
    assert ARCHIVO_CORTADO == (zipfile.BadZipFile, zlib.error, pd.errors.EmptyDataError, pd.errors.ParserError)


def test_un_error_del_lector_que_no_es_de_lectura_no_se_disfraza():
    """Solo un ValueError del lector es «CSV ilegible»; otro error (p. ej., del propio código) sale tal cual."""
    def roto(_csv):
        raise KeyError("columna")

    with pytest.raises(KeyError):
        velas_del_zip(_zip(_csv(2)), URL, roto)


# ------------------------------------------------------------------------------------------ anticipada.download_daily
def _get_bytes(por_url: dict, pedidos: list):
    def get(_session, url, timeout=30):
        pedidos.append(url)
        raw = por_url.get(url)
        if raw is None:
            raise NotFound(url)
        return raw
    return get


def _url(intervalo: str, dia: str) -> str:
    return anticipada.DAILY_URL.format(s="BTCUSDT", i=intervalo, d=dia)


@pytest.mark.parametrize("intervalo,lector", [("1m", _read_klines), ("1s", _read_sec)])
def test_download_daily_lee_guarda_en_la_cache_y_la_reusa(monkeypatch, tmp_path, intervalo, lector):
    pedidos = []
    monkeypatch.setattr(anticipada, "get_bytes", _get_bytes({_url(intervalo, "2026-11-01"): _zip(_csv(3))}, pedidos))
    df = anticipada.download_daily(intervalo, "2026-11-01", "2026-11-02", tmp_path)
    pd.testing.assert_frame_equal(df, lector(_csv(3)), check_freq=False)
    assert (tmp_path / intervalo / "2026-11-01.parquet").exists() and len(pedidos) == 1
    otra = anticipada.download_daily(intervalo, "2026-11-01", "2026-11-02", tmp_path)  # de la caché, sin pedir
    pd.testing.assert_frame_equal(otra, df)
    assert len(pedidos) == 1


@pytest.mark.parametrize("intervalo", ["1m", "1s"])
@pytest.mark.parametrize("nombre", list(DANADOS))
def test_download_daily_no_guarda_un_archivo_cortado(monkeypatch, tmp_path, intervalo, nombre):
    """Antes: zip o CSV vacío → IndexError (1); solo la cabecera → un día VACÍO en la caché; un CSV ilegible →
    ValueError (1); una fila cortada → huecos (NaN) en la caché. Ahora, un error de `ARCHIVO_CORTADO` y nada guardado,
    también para los días que sí se leyeron antes en la misma llamada."""
    raw, tipo, _texto = DANADOS[nombre]
    por_url = {_url(intervalo, "2026-11-01"): _zip(_csv(3)), _url(intervalo, "2026-11-02"): raw}
    monkeypatch.setattr(anticipada, "get_bytes", _get_bytes(por_url, []))
    with pytest.raises(tipo) as e:
        anticipada.download_daily(intervalo, "2026-11-01", "2026-11-03", tmp_path)
    assert str(e.value).startswith(_url(intervalo, "2026-11-02"))
    assert sorted(f.name for f in tmp_path.rglob("*.parquet")) == ["2026-11-01.parquet"]  # el bueno sí


def test_download_daily_sin_publicar_es_file_not_found_y_no_guarda(monkeypatch, tmp_path):
    monkeypatch.setattr(anticipada, "get_bytes", _get_bytes({}, []))
    with pytest.raises(FileNotFoundError, match="Binance aún no publica 1s del 2026-11-01"):
        anticipada.download_daily("1s", "2026-11-01", "2026-11-02", tmp_path)
    assert not list(tmp_path.rglob("*.parquet"))


# ------------------------------------------------------------------------- H16a: archivo cortado = espera, como la red
@pytest.mark.parametrize("nombre", ["zip_sin_archivos", "csv_vacio", "solo_cabecera", "bytes_no_texto",
                                    "ultima_fila_cortada"])
def test_h16a_con_el_ultimo_dia_cortado_espera_antes_del_plazo_y_es_error_despues(monkeypatch, tmp_path, nombre):
    """Punto 5 de la nota del 2026-12-23: un archivo cortado espera (3), como un fallo de red; pasado el 2027-02-02 es
    error (1), nunca un día sin publicar. Con el `download_daily` REAL (antes: IndexError, error 1 a cualquier hora, o
    un día vacío guardado sin aviso)."""
    raw = DANADOS[nombre][0]
    monkeypatch.setattr(anticipada, "get_bytes", lambda *_a, **_k: raw)
    with pytest.raises(SinEvaluar) as e:
        s16a.comprobar_ultimo_dia(pd.Timestamp("2027-01-20", tz="UTC"), cache=tmp_path, log=lambda *_: None)
    assert e.value.code == 3 and isinstance(e.value.__cause__, ARCHIVO_CORTADO)
    with pytest.raises(SystemExit) as e:
        s16a.comprobar_ultimo_dia(pd.Timestamp("2027-02-02", tz="UTC"), cache=tmp_path, log=lambda *_: None)
    assert not isinstance(e.value, SinEvaluar) and isinstance(e.value.code, str)
    assert e.value.code.startswith("::error::") and isinstance(e.value.__cause__, ARCHIVO_CORTADO)
    assert not list(tmp_path.rglob("*.parquet"))


# ------------------------------------------------------------------------- registro diario: pendiente, sin detenerse
_TAREAS = ("btc_day", "eth_day", "night_day", "blitz_day", "blitz_eth_day", "okx_eth_day", "okx_btc_day",
           "okx15_eth_day", "okx15_btc_day")


def _tareas_simuladas(monkeypatch, falla_btc):
    from tradingbot.live import gran_bot  # sin red: las tareas del gran bot también se simulan

    for name in _TAREAS:
        monkeypatch.setattr(registro, name, lambda day: [])
    for name in ("gran5_day", "gran15_day", "granblitz_day"):
        monkeypatch.setattr(gran_bot, name, lambda day: [])

    def btc(day):
        raise falla_btc

    monkeypatch.setattr(registro, "btc_day", btc)


@pytest.mark.parametrize("exc", [zipfile.BadZipFile("x: el zip no trae ningún archivo (archivo cortado)"),
                                 zlib.error("Error -3 while decompressing data"),
                                 pd.errors.EmptyDataError("x: el CSV dentro del zip está vacío (archivo cortado)"),
                                 pd.errors.ParserError("x: el CSV dentro del zip es ilegible (archivo cortado)")])
def test_registro_un_archivo_danado_queda_pendiente_y_no_detiene_el_resto(monkeypatch, tmp_path, exc):
    """Antes, un zip o un CSV dañado detenía TODO el registro del día (y de los días siguientes en la misma corrida),
    también las carpetas con fuentes de pocos días de historia. Ahora, como un archivo sin publicar: pendiente, sin
    archivo, se repite al día siguiente; con «::error::» visible."""
    _tareas_simuladas(monkeypatch, exc)
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == f"pendiente ({type(exc).__name__}: {exc})"
    assert not (tmp_path / "btc" / "2026-11-01.jsonl").exists()
    assert out["eth"] == 0 and (tmp_path / "eth" / "2026-11-01.jsonl").exists()  # las demás carpetas, normal
    aviso = f"::error::btc 2026-11-01: archivo dañado ({type(exc).__name__}: {exc}); queda pendiente y se repite."
    assert aviso in msgs


@pytest.mark.parametrize("exc", [ValueError("un error del código"), KeyError("vela"), IndexError("fuera")])
def test_registro_otro_error_sigue_deteniendo_la_corrida(monkeypatch, tmp_path, exc):
    """Solo los archivos dañados quedan pendientes: un error del propio código no se disfraza de archivo cortado."""
    _tareas_simuladas(monkeypatch, exc)
    with pytest.raises(type(exc)):
        registro.run_day("2026-11-01", root=tmp_path, log=lambda *_: None)
    assert not (tmp_path / "btc" / "2026-11-01.jsonl").exists()
