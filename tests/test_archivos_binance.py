"""Archivos cortados, dañados o vacíos de data.binance.vision, Bybit y Gate, y errores de la API de OKX (docs/04,
ítems 74 y 76).

`data.binance.velas_del_zip` nunca deja pasar uno como datos; `anticipada.download_daily` (registro diario y H16a) no lo
guarda en la caché; H16a espera (3) antes del plazo, como con un fallo de red (punto 5 de su nota); el registro diario
lo deja pendiente sin detener el resto de carpetas, y tampoco lo detiene un error inesperado, que además pone la corrida
en rojo. Sin red: `get_bytes` falso.
"""

import gzip
import io
import json
import zipfile
import zlib

import pandas as pd
import pytest
import requests

from tradingbot import cli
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
    with pytest.raises(zipfile.BadZipFile) as e:
        velas_del_zip(_zip_deflate_danado(), URL, _read_sec)
    causa = e.value.__cause__
    assert isinstance(causa, (zlib.error, zipfile.BadZipFile))
    assert str(e.value) == f"{URL}: el zip está dañado ({type(causa).__name__}: {causa}) (archivo cortado)"


def test_una_pagina_de_error_en_vez_del_zip_dice_que_archivo_es():
    with pytest.raises(zipfile.BadZipFile) as e:
        velas_del_zip(b"<html>502 Bad Gateway</html>", URL, _read_klines)
    assert str(e.value).startswith(f"{URL}: el zip está dañado (BadZipFile: ")


def test_ningun_byte_danado_del_zip_se_escapa_ni_cambia_una_vela():
    """Revisión del 2026-12-26: según qué byte esté dañado, `zipfile` lanza BadZipFile, zlib.error, ValueError
    («negative seek value»), NotImplementedError, RuntimeError («encrypted») o UnicodeDecodeError. Con cada byte
    cambiado (3 máscaras) y con el archivo cortado en cada posición, por el final o por el principio, el resultado es
    un archivo cortado o exactamente las mismas velas (el byte no era de los datos)."""
    bueno = _zip(_csv(3))
    esperado = velas_del_zip(bueno, URL, _read_sec)
    causas, iguales = set(), 0
    casos = [bueno[:i] + bytes([bueno[i] ^ m]) + bueno[i + 1:] for i in range(len(bueno)) for m in (0x01, 0x80, 0xFF)]
    casos += [bueno[:i] for i in range(len(bueno))] + [bueno[i:] for i in range(1, len(bueno))]
    for raw in casos:
        try:
            df = velas_del_zip(raw, URL, _read_sec)
        except ARCHIVO_CORTADO as exc:
            assert str(exc).startswith(f"{URL}: ") and str(exc).endswith("(archivo cortado)")
            causas.add(type(exc.__cause__))
        else:
            pd.testing.assert_frame_equal(df, esperado)
            iguales += 1
    # La prueba sirve: algún daño da un error que no es BadZipFile ni zlib.error (cuál depende de la versión de Python)
    assert zipfile.BadZipFile in causas and causas - {zipfile.BadZipFile, zlib.error}
    assert 0 < iguales < len(casos) / 2


def test_la_falta_de_memoria_no_se_disfraza_de_archivo_danado(monkeypatch):
    def sin_memoria(*_a, **_k):
        raise MemoryError

    monkeypatch.setattr(zipfile.ZipFile, "read", sin_memoria)
    with pytest.raises(MemoryError):
        velas_del_zip(_zip(_csv(2)), URL, _read_sec)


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
                                 pd.errors.ParserError("x: el CSV dentro del zip es ilegible (archivo cortado)"),
                                 EOFError("Compressed file ended before the end-of-stream marker was reached"),
                                 gzip.BadGzipFile("Not a gzipped file (b'<h')")])
def test_registro_un_archivo_danado_queda_pendiente_y_no_detiene_el_resto(monkeypatch, tmp_path, exc):
    """Antes, un zip o un CSV dañado detenía TODO el registro del día (y de los días siguientes en la misma corrida),
    también las carpetas cuyas fuentes estaban bien. Ahora, como un archivo sin publicar: pendiente, sin archivo, se
    repite al día siguiente; con «::error::» visible."""
    _tareas_simuladas(monkeypatch, exc)
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == f"pendiente ({type(exc).__name__}: {exc})"
    assert not (tmp_path / "btc" / "2026-11-01.jsonl").exists()
    assert out["eth"] == 0 and (tmp_path / "eth" / "2026-11-01.jsonl").exists()  # las demás carpetas, normal
    aviso = f"::error::btc 2026-11-01: archivo dañado ({type(exc).__name__}: {exc}); queda pendiente y se repite."
    assert aviso in msgs


def test_registro_el_aviso_de_un_archivo_danado_va_en_una_sola_linea(monkeypatch, tmp_path):
    """GitHub corta un «::error::» en el primer salto de línea, y los mensajes de pandas a veces traen uno."""
    _tareas_simuladas(monkeypatch, pd.errors.ParserError("Error tokenizing data.\n  C error: línea 3\n"))
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == "pendiente (ParserError: Error tokenizing data. C error: línea 3)"
    assert msgs[0] == ("::error::btc 2026-11-01: archivo dañado (ParserError: Error tokenizing data. C error: línea 3)"
                       "; queda pendiente y se repite.")


@pytest.mark.parametrize("exc", [requests.ConnectionError("sin red"), requests.ReadTimeout("20 s"),
                                 requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0),
                                 ConnectionError("Deriv no responde"), RuntimeError("HTTP 503 en x"),
                                 FileNotFoundError("Bybit aún no publica el 2026-11-01")])
def test_registro_un_fallo_de_red_queda_pendiente_y_no_detiene_el_resto(monkeypatch, tmp_path, exc):
    """Algunas consultas a OKX van sin reintentos: un corte (RequestException, que no es ConnectionError) o una
    respuesta que no es JSON detenía toda la corrida."""
    _tareas_simuladas(monkeypatch, exc)
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == f"pendiente ({exc})" and msgs[0] == f"btc 2026-11-01: pendiente ({exc})"
    assert not (tmp_path / "btc" / "2026-11-01.jsonl").exists()
    assert out["eth"] == 0 and (tmp_path / "eth" / "2026-11-01.jsonl").exists()
    assert registro.inesperados({"2026-11-01": out}) == []  # la red no pone la corrida en rojo


_INESPERADOS = [ValueError("un error del código"), KeyError("vela"), IndexError("fuera"), OSError(28, "disco lleno")]


@pytest.mark.parametrize("exc", _INESPERADOS)
def test_registro_un_error_inesperado_no_detiene_el_resto_y_queda_a_la_vista(monkeypatch, tmp_path, exc):
    """Revisión del 2026-12-26: un error del propio programa no se disfraza de archivo cortado, pero tampoco deja sin
    registrar a las demás carpetas, cuyas fuentes están bien."""
    _tareas_simuladas(monkeypatch, exc)
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == f"error inesperado ({type(exc).__name__}: {exc})"
    assert not (tmp_path / "btc" / "2026-11-01.jsonl").exists()
    assert len(out) == 12 and all(v == 0 for k, v in out.items() if k != "btc")
    assert sorted(f.parent.name for f in tmp_path.rglob("2026-11-01.jsonl")) == sorted(set(out) - {"btc"})
    assert msgs[0].startswith("Traceback (most recent call last)") and "raise falla_btc" in msgs[0]
    assert msgs[1] == (f"::error::btc 2026-11-01: error inesperado ({type(exc).__name__}: {exc}); queda pendiente y "
                       "las demás carpetas siguen.")
    assert registro.inesperados({"2026-11-01": out}) == ["btc 2026-11-01"]


@pytest.mark.parametrize("exc", [KeyboardInterrupt(), SystemExit("fin")])
def test_registro_una_orden_de_parar_si_lo_detiene(monkeypatch, tmp_path, exc):
    _tareas_simuladas(monkeypatch, exc)
    with pytest.raises(type(exc)):
        registro.run_day("2026-11-01", root=tmp_path, log=lambda *_: None)


def test_run_pending_sigue_con_los_dias_siguientes(monkeypatch, tmp_path):
    _tareas_simuladas(monkeypatch, KeyError("vela"))
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp("2026-10-29 06:40", tz="UTC"))
    out = registro.run_pending("2026-10-26", root=tmp_path, log=lambda *_: None)
    assert list(out) == ["2026-10-26", "2026-10-27", "2026-10-28"]
    assert registro.inesperados(out) == ["btc 2026-10-26", "btc 2026-10-27", "btc 2026-10-28"]
    assert len(list((tmp_path / "okx_eth").glob("*.jsonl"))) == 3 and not list((tmp_path / "btc").glob("*.jsonl"))


@pytest.mark.parametrize("accion", [["pendientes", "--desde", "2026-11-01"], ["dia", "--fecha", "2026-11-01"]])
@pytest.mark.parametrize("exc,codigo", [(KeyError("vela"), 1), (EOFError("gzip cortado"), 0),
                                        (FileNotFoundError("aún no publica"), 0)])
def test_cli_registro_da_1_solo_si_hubo_un_error_inesperado(monkeypatch, tmp_path, capsys, accion, exc, codigo):
    """El paso de GitHub queda en rojo con el 1, pero los siguientes corren igual y «Guardar» sube lo registrado."""
    _tareas_simuladas(monkeypatch, exc)
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp("2026-11-02 06:40", tz="UTC"))
    for f in (registro.run_day, registro.run_pending):  # la carpeta real no se toca
        d = list(f.__defaults__)
        d[d.index(registro.ROOT)] = tmp_path
        monkeypatch.setattr(f, "__defaults__", tuple(d))
    assert cli.main(["registro", *accion]) == codigo
    salida = capsys.readouterr().out
    assert ("::error::Registro diario: error inesperado en btc 2026-11-01 (ver arriba)" in salida) == (codigo == 1)
    assert (tmp_path / "eth" / "2026-11-01.jsonl").exists() and not (tmp_path / "btc" / "2026-11-01.jsonl").exists()


def test_cli_nombra_todos_los_errores_inesperados(monkeypatch, tmp_path, capsys):
    _tareas_simuladas(monkeypatch, KeyError("vela"))
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp("2026-11-03 06:40", tz="UTC"))
    for f in (registro.run_day, registro.run_pending):
        d = list(f.__defaults__)
        d[d.index(registro.ROOT)] = tmp_path
        monkeypatch.setattr(f, "__defaults__", tuple(d))
    assert cli.main(["registro", "pendientes", "--desde", "2026-11-01"]) == 1
    assert "error inesperado en btc 2026-11-01, btc 2026-11-02 (ver arriba)" in capsys.readouterr().out


def test_registro_un_archivo_propio_que_falta_es_un_error_nuestro(monkeypatch, tmp_path):
    """Si faltara un modelo o su configuración, la carpeta salía como «pendiente», en verde, igual que un día que la
    fuente aún no publica (o ni siquiera se intentaba). El `open` de Python sí dice qué archivo falta."""
    _tareas_simuladas(monkeypatch, FileNotFoundError(2, "No such file or directory", "config/modelos/x.pkl"))
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == ("error inesperado (FileNotFoundError: [Errno 2] No such file or directory: "
                          "'config/modelos/x.pkl')")
    assert registro.inesperados({"2026-11-01": out}) == ["btc 2026-11-01"] and out["eth"] == 0


def test_run_pending_registra_primero_lo_que_no_usa_okx(monkeypatch, tmp_path):
    """Con OKX caído, sus esperas agotaban el tiempo de la corrida antes de llegar al día nuevo de BTC, ETH y divisas."""
    from tradingbot.live import gran_bot

    orden = []
    for modulo, name, carpeta in ([(registro, n, n[:-4]) for n in _TAREAS]
                                  + [(gran_bot, f"{g}_day", g) for g in ("gran5", "gran15", "granblitz")]):
        monkeypatch.setattr(modulo, name, lambda day, c={"night": "nocturna"}.get(carpeta, carpeta):
                            orden.append((c, day[-2:])) or [])
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp("2026-10-28 06:40", tz="UTC"))
    out = registro.run_pending("2026-10-26", root=tmp_path, log=lambda *_: None)
    otras = ["blitz", "blitz_eth", "okx_eth", "okx_btc", "okx15_eth", "okx15_btc", "gran5", "gran15", "granblitz"]
    assert orden == [(c, d) for d in ("26", "27") for c in ("btc", "eth", "nocturna")] + [
        (c, d) for d in ("26", "27") for c in otras]
    assert list(out) == ["2026-10-26", "2026-10-27"]
    assert all(r == dict.fromkeys(["btc", "eth", "nocturna", *otras], 0) for r in out.values())
    orden.clear()  # al día siguiente ya existen: no se repite nada
    out = registro.run_pending("2026-10-26", root=tmp_path, log=lambda *_: None)
    assert orden == [] and {e for r in out.values() for e in r.values()} == {"ya existía"}


# ------------------------------------------------------------------------------- Bybit y Gate: archivos .csv.gz diarios
_BYBIT = ("id,timestamp,price,volume,side,rpi\n"
          + "".join(f"{i},{1793491200000 + i * 1000},{100 + i % 7}.5,0.1,buy,0\n" for i in range(300))).encode()
_GATE = "".join(f"{1793491200 + i * 60},1.5,{100 + i % 7}.5,101,99,100\n" for i in range(300)).encode()


@pytest.mark.parametrize("fn,csv", [("bybit_closes", _BYBIT), ("gate_closes", _GATE)])
@pytest.mark.parametrize("dano", ["cortado", "pagina_html", "flujo_danado", "vacio"])
def test_un_gzip_danado_de_bybit_o_gate_es_archivo_danado_y_no_queda_en_la_cache(monkeypatch, tmp_path, fn, csv, dano):
    """Antes, un gzip cortado (EOFError) o una página de error (BadGzipFile) detenían todo el registro diario."""
    bueno = gzip.compress(csv)
    medio = len(bueno) // 2
    raw = {"cortado": bueno[:medio], "pagina_html": b"<html>502 Bad Gateway</html>",
           "flujo_danado": bueno[:10] + b"\xff" * 20 + bueno[30:], "vacio": b""}[dano]
    dia = pd.Timestamp("2026-11-01", tz="UTC")
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda *_a, **_k: raw)
    # Gate vacío = como si no lo hubiera publicado: se espera y, pasados GATE_ESPERA_DIAS, el día queda sin resultado_iq
    esperado = FileNotFoundError if (fn, dano) == ("gate_closes", "vacio") else registro.ARCHIVO_DANADO
    with pytest.raises(esperado):
        getattr(registro, fn)(dia, cache=tmp_path)
    assert not list(tmp_path.rglob("*.parquet"))
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda *_a, **_k: bueno)  # al día siguiente llega sano
    assert len(getattr(registro, fn)(dia, cache=tmp_path)) == (5 if fn == "bybit_closes" else 300)


def test_archivo_danado_son_los_de_binance_y_los_gzip():
    assert registro.ARCHIVO_DANADO == ARCHIVO_CORTADO + (EOFError, gzip.BadGzipFile)


def test_un_dia_vacio_de_bybit_no_es_un_dia_sin_senales(monkeypatch, tmp_path):
    """Un archivo de Bybit con solo la cabecera dejaba el día registrado con cero señales, para siempre."""
    dia = pd.Timestamp("2026-11-01", tz="UTC")
    solo_cabecera = gzip.compress(_BYBIT.split(b"\n")[0] + b"\n")
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda *_a, **_k: solo_cabecera)
    with pytest.raises(pd.errors.EmptyDataError) as e:
        registro.bybit_closes(dia, cache=tmp_path, symbol="ETHUSDT")
    assert str(e.value) == "Bybit ETHUSDT 2026-11-01: el archivo no trae ninguna operación"
    assert not list(tmp_path.rglob("*.parquet"))


def test_un_dia_vacio_de_gate_espera_y_luego_queda_sin_precio_iq(monkeypatch, tmp_path):
    dia = pd.Timestamp("2026-11-01", tz="UTC")
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda *_a, **_k: gzip.compress(b""))
    with pytest.raises(FileNotFoundError, match="^Gate publicó vacío el 2026-11-01$"):
        registro.gate_or_missing(dia, tmp_path, now=pd.Timestamp("2026-11-06 23:59", tz="UTC"), log=lambda *_: None)
    s = registro.gate_or_missing(dia, tmp_path, now=pd.Timestamp("2026-11-07", tz="UTC"), log=lambda *_: None)
    assert s.empty and not list(tmp_path.rglob("*.parquet"))


# --------------------------------------------------------- OKX: sus errores llegan con HTTP 200, code ≠ "0" y sin datos
_ERROR_OKX = {"code": "50001", "msg": "Service temporarily unavailable", "data": []}


def test_un_error_de_okx_se_repite_y_no_pasa_por_minutos_sin_velas(monkeypatch):
    from tradingbot.research import bolsas

    a, b = pd.Timestamp("2026-10-01", tz="UTC"), pd.Timestamp("2026-10-01 00:01", tz="UTC")
    t = int(a.timestamp() * 1000)
    vela = {"code": "0", "msg": "", "data": [[str(t), "1", "3", "0.5", "2.5", "9"]]}
    pausas, respuestas = [], [_ERROR_OKX, {"msg": "sin code", "data": []}, {"code": "0"}, vela]
    monkeypatch.setattr(bolsas.time, "sleep", pausas.append)
    monkeypatch.setattr(bolsas, "_get", lambda *_a: respuestas.pop(0))
    assert bolsas._okx(None, "BTC-USDT", a, b) == [(t, 2.5)] and pausas == [2, 4, 6] and not respuestas
    monkeypatch.setattr(bolsas, "_get", lambda *_a: {"code": "0", "msg": "", "data": []})
    assert bolsas._okx(None, "BTC-USDT", a, b) == []  # una página sin velas de verdad sí es válida
    pedidos = []
    monkeypatch.setattr(bolsas, "_get", lambda *_a: pedidos.append(1) or _ERROR_OKX)
    with pytest.raises(RuntimeError, match="^OKX no respondió bien: 50001 Service temporarily unavailable$"):
        bolsas._okx(None, "BTC-USDT", a, b)
    assert len(pedidos) == 6


@pytest.mark.parametrize("symbol,inst", [("BTCUSDT", "BTC-USDT"), ("ETHUSDT", "ETH-USDT"), ("SOLUSDT", "SOL-USDT")])
def test_okx_closes_trae_todos_los_minutos_de_su_moneda(monkeypatch, symbol, inst):
    """Contra un servidor simulado con las reglas de la API: «after» y «before» excluyen su propio minuto, de la vela más
    nueva a la más vieja y como mucho 100 por página. Con otra moneda, otro intervalo o un borde mal puesto faltarían
    velas, o serían de otra moneda, sin ningún error (y el cruce no lo ve: las dos carpetas usan esta función)."""
    from tradingbot.research import bolsas

    def servidor(_s, url, q):
        assert url == "https://www.okx.com/api/v5/market/history-candles" and (q["instId"], q["bar"]) == (inst, "1m")
        t = range((q["after"] - 1) // 60_000 * 60_000, q["before"], -60_000)
        velas = [[str(x), "0", "0", "0", str(x // 60_000 % 10_007), "9"] for x in t]
        return {"code": "0", "msg": "", "data": velas[:min(q["limit"], 100)]}

    monkeypatch.setattr(bolsas, "_get", servidor)
    a, b = pd.Timestamp("2026-09-30 22:00", tz="UTC"), pd.Timestamp("2026-10-02 00:05", tz="UTC")
    s = registro.okx_closes(a, b, symbol)
    pide = pd.date_range(a, b, freq="min", inclusive="left")
    assert list(s.index) == list(pide)
    assert list(s) == [int(t.timestamp()) // 60 % 10_007 for t in pide]


class _Sesion:
    """Sesión de mentira: entrega las respuestas en orden y anota lo pedido."""

    def __init__(self, respuestas):
        self.respuestas, self.pedidos = list(respuestas), []

    def get(self, url, params=None, timeout=None):
        self.pedidos.append((url, params))
        r = self.respuestas.pop(0)
        return type("R", (), {"json": lambda _s: r})()


def test_un_error_de_okx_con_el_indice_no_deja_resultados_en_blanco(monkeypatch):
    a, b = pd.Timestamp("2026-10-01", tz="UTC"), pd.Timestamp("2026-10-01 03:00", tz="UTC")
    pausas = []
    monkeypatch.setattr(registro.time, "sleep", pausas.append)

    def pagina(hasta):
        t = int(pd.Timestamp(hasta, tz="UTC").timestamp() * 1000)
        return {"code": "0", "data": [[str(t - 60_000 * i), "1", "1", "1", "2.5"] for i in range(1, 101)]}

    monkeypatch.setattr(registro.requests, "Session",
                        lambda: _Sesion([pagina("2026-10-01 03:00"), *[_ERROR_OKX] * 6]))
    with pytest.raises(RuntimeError, match="^OKX no respondió bien: 50001 Service temporarily unavailable$"):
        registro.okx_index_closes("BTC-USDT", a, b)
    assert pausas == [2, 4, 6, 8, 10, 12]
    monkeypatch.setattr(registro.requests, "Session",  # un error pasajero: se repite la misma página
                        lambda: _Sesion([pagina("2026-10-01 03:00"), _ERROR_OKX, pagina("2026-10-01 01:20")]))
    assert len(registro.okx_index_closes("BTC-USDT", a, b)) == 200
    monkeypatch.setattr(registro.requests, "Session",
                        lambda: _Sesion([pagina("2026-10-01 03:00"), {"code": "0", "data": []}]))
    assert len(registro.okx_index_closes("BTC-USDT", a, b)) == 100  # sin más historia: se queda con lo que hay
    monkeypatch.setattr(registro.requests, "Session", lambda: _Sesion([{"code": "0", "data": []}]))
    with pytest.raises(RuntimeError, match="^OKX no devolvió ninguna vela del índice BTC-USDT$"):
        registro.okx_index_closes("BTC-USDT", a, b)


def _vencidos(hasta: str, n: int, con_nombre: bool, dur: int = 5) -> dict:
    """Una página de contratos vencidos de ETH, del más nuevo al más viejo, con los campos de texto de OKX."""
    fin = pd.Timestamp(hasta, tz="UTC")
    filas = []
    for i in range(n):
        f = fin - pd.Timedelta(minutes=dur * i)
        hk = f + pd.Timedelta(hours=8)
        nombre = f"ETH-UPDOWN-{dur}MIN-{hk - pd.Timedelta(minutes=dur):%y%m%d-%H%M}-{hk:%H%M}"
        filas.append({"instId": nombre if con_nombre else "", "outcome": "1" if i % 2 else "2", "floorStrike": "100.5",
                      "settleValue": "101", "expTime": str(int(f.timestamp() * 1000))})
    return {"code": "0", "msg": "", "data": filas}


@pytest.mark.parametrize("dur", [5, 15])
def test_un_contrato_vencido_se_encuentra_aunque_okx_borre_su_nombre(monkeypatch, dur):
    """OKX borra el nombre de los contratos viejos por tandas, pero sigue publicando su resultado (docs/04, ítem 77)."""
    from tradingbot.live.okx_eventos import inst_id

    monkeypatch.setattr(registro.time, "sleep", lambda _s: None)
    d0, d1 = pd.Timestamp("2026-10-01", tz="UTC"), pd.Timestamp("2026-10-02", tz="UTC")
    n = 1440 // dur
    paginas = [_vencidos("2026-10-02 00:00", n // 2, True, dur), _ERROR_OKX,
               _vencidos("2026-10-01 12:00", n // 2 + 1, False, dur)]
    sin_liquidar = {**_vencidos("2026-10-02 00:15", 1, True, dur)["data"][0], "settleValue": "", "outcome": ""}
    paginas[0]["data"].insert(0, sin_liquidar)  # recién vencido: todavía no tiene resultado
    s = _Sesion(paginas)
    r = registro.okx_resultados("ETHUSDT", d0, d1, session=s, dur=dur)
    ventanas = pd.date_range(d0, d1, freq=f"{dur}min", inclusive="left")
    assert {inst_id("ETHUSDT", t, dur) for t in ventanas} <= set(r) and len(r) == n + 1 and "" not in r
    # la primera ventana de las 12:00 hacia atrás, sin nombre: su resultado es el suyo, no el de otra
    assert r[inst_id("ETHUSDT", d0 + pd.Timedelta(hours=12) - pd.Timedelta(minutes=dur), dur)] == {
        "outcome": "2", "partida": 100.5, "liquidacion": 101.0,
        "vence": int((d0 + pd.Timedelta(hours=12)).timestamp() * 1000)}
    pedidos = [p["after"] for _, p in s.pedidos]
    mitad = int((d0 + pd.Timedelta(hours=12, minutes=dur)).timestamp() * 1000)
    assert pedidos == [int((d1 + pd.Timedelta(minutes=10)).timestamp() * 1000), mitad, mitad]  # repite tras el error


def test_si_okx_no_entrega_la_lista_completa_el_dia_espera_y_a_los_10_dias_usa_lo_que_hay(monkeypatch, capsys):
    pausas = []
    monkeypatch.setattr(registro.time, "sleep", pausas.append)
    d0, d1 = pd.Timestamp("2026-10-01", tz="UTC"), pd.Timestamp("2026-10-02", tz="UTC")
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp("2026-10-11 23:59", tz="UTC"))
    with pytest.raises(RuntimeError, match="^OKX no respondió bien: 50001 Service temporarily unavailable$"):
        registro.okx_resultados("ETHUSDT", d0, d1, session=_Sesion([_vencidos("2026-10-02 00:00", 100, True),
                                                                   *[_ERROR_OKX] * 6]))
    assert capsys.readouterr().out == ""
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp("2026-10-12", tz="UTC"))
    pausas.clear()
    s = _Sesion([_vencidos("2026-10-02 00:00", 100, True), *[_ERROR_OKX] * 6])
    assert len(registro.okx_resultados("ETHUSDT", d0, d1, session=s)) == 100
    assert pausas == [2, 4, 6, 8, 10, 12] and capsys.readouterr().out == (
        "::warning::Resultados oficiales de ETH-UPDOWN-5MIN incompletos: "
        "OKX no respondió bien: 50001 Service temporarily unavailable\n")


@pytest.mark.parametrize("velas,vale", [([], False), (["2026-10-31 22:00", "2026-10-31 23:59"], False),
                                        (["2026-11-02 00:00", "2026-11-02 00:04"], False),
                                        (["2026-11-01 00:00"], True), (["2026-11-01 23:59"], True)])
def test_un_dia_sin_ninguna_vela_de_okx_queda_pendiente(monkeypatch, velas, vale):
    pedidos = []
    serie = pd.Series(1.0, index=pd.DatetimeIndex(pd.to_datetime(velas, utc=True)), dtype=float)
    monkeypatch.setattr(registro, "okx_closes", lambda a, b, sym: pedidos.append((a, b, sym)) or serie)
    dia, hasta = pd.Timestamp("2026-11-01", tz="UTC"), pd.Timestamp("2026-11-02 00:05", tz="UTC")
    if vale:
        assert registro.okx_del_dia(dia, hasta, "ETHUSDT") is serie
    else:
        with pytest.raises(ConnectionError, match="^OKX no devolvió ninguna vela de ETHUSDT del 2026-11-01$"):
            registro.okx_del_dia(dia, hasta, "ETHUSDT")
    assert pedidos == [(pd.Timestamp("2026-10-31 22:00", tz="UTC"), hasta, "ETHUSDT")]


def _mercado(monkeypatch):
    """Binance y Bybit con datos inventados completos, sin red; OKX solo trae las 2 h anteriores al día."""
    from tradingbot.live import anticipada

    def descarga(intervalo, desde, hasta, cache, symbol="BTCUSDT"):
        t = pd.date_range(desde, hasta, freq="min" if intervalo == "1m" else "s", tz="UTC", inclusive="left")
        c = 100 + pd.Series(range(len(t)), index=t) % 7 / 10
        if intervalo == "1s":
            return pd.DataFrame({"o": c, "h": c + 0.1, "l": c - 0.1, "c": c, "v": 1.0, "n": 1, "tb": 0.5})
        return pd.DataFrame({"o": c, "h": c + 0.1, "l": c - 0.1, "c": c, "volume": 1.0, "trades": 1,
                             "taker_buy_base": 0.5})

    def bybit(dia, cache=None, symbol="BTCUSDT"):
        t = pd.date_range(dia, periods=1440, freq="min")
        return pd.Series(100.0, index=t)

    for modulo in (registro, anticipada):
        monkeypatch.setattr(modulo, "download_daily", descarga)
    monkeypatch.setattr(registro, "bybit_closes", bybit)
    monkeypatch.setattr(registro, "gate_closes", bybit)
    monkeypatch.setattr(registro, "okx_closes", lambda a, b, sym: pd.Series(
        100.0, index=pd.date_range(a, periods=120, freq="min")))


@pytest.mark.parametrize("carpeta", ["blitz", "blitz_eth", "okx_eth", "okx_btc", "okx15_eth", "okx15_btc", "gran5",
                                     "gran15", "granblitz"])
def test_sin_las_velas_de_okx_ninguna_carpeta_registra_un_dia_vacio(monkeypatch, tmp_path, carpeta):
    """Con OKX sin datos, el promedio de las tres bolsas no existe y el día quedaba escrito con cero señales."""
    from tradingbot.live import gran_bot

    _mercado(monkeypatch)
    monkeypatch.setattr(gran_bot, "_MEMO", {})
    fn = {"blitz": registro.blitz_day, "blitz_eth": registro.blitz_eth_day, "okx_eth": registro.okx_eth_day,
          "okx_btc": registro.okx_btc_day, "okx15_eth": registro.okx15_eth_day, "okx15_btc": registro.okx15_btc_day,
          "gran5": gran_bot.gran5_day, "gran15": gran_bot.gran15_day, "granblitz": gran_bot.granblitz_day}[carpeta]
    with pytest.raises(ConnectionError, match="^OKX no devolvió ninguna vela de (BTC|ETH)USDT del 2026-11-01$"):
        fn("2026-11-01")


def test_granblitz_tampoco_si_okx_falla_en_su_segunda_consulta(monkeypatch):
    """`granblitz_day` pide OKX dos veces: con las opiniones y, después, para el resultado."""
    from tradingbot.live import gran_bot

    _mercado(monkeypatch)
    t = pd.date_range("2026-11-01", periods=1440, freq="min", tz="UTC")
    velas = pd.DataFrame({"c": 100.0}, index=t)
    op = pd.DataFrame(dict.fromkeys(gran_bot.USADAS_BLITZ, 0.6), index=t)
    crudos = {"BTCUSDT": (velas, None, None, velas["c"], None)}
    monkeypatch.setattr(gran_bot, "_opiniones_extra", lambda day, cache: (op, crudos))
    with pytest.raises(ConnectionError, match="^OKX no devolvió ninguna vela de BTCUSDT del 2026-11-01$"):
        gran_bot.granblitz_day("2026-11-01")


_TRES = [("BTCUSDT", "2026-11-02 00:00"), ("ETHUSDT", "2026-11-02 00:00"), ("SOLUSDT", "2026-11-02 00:00")]


@pytest.mark.parametrize("carpeta,pide", [("gran5", _TRES), ("gran15", _TRES),
                                          ("granblitz", _TRES + [("BTCUSDT", "2026-11-02 00:05")])])
def test_el_gran_bot_pide_a_okx_cada_moneda_hasta_el_final_del_dia(monkeypatch, carpeta, pide):
    from tradingbot.live import gran_bot

    _mercado(monkeypatch)
    monkeypatch.setattr(gran_bot, "_MEMO", {})
    pedidos = []

    def okx(a, b, symbol="BTCUSDT"):
        pedidos.append((symbol, f"{a:%Y-%m-%d %H:%M}", f"{b:%Y-%m-%d %H:%M}"))
        return pd.Series(100.0, index=pd.date_range(a, b, freq="min", inclusive="left"))

    monkeypatch.setattr(registro, "okx_closes", okx)
    monkeypatch.setattr(gran_bot, "resultados_dia", lambda *_a, **_k: {})
    getattr(gran_bot, f"{carpeta}_day")("2026-11-01")
    assert pedidos == [(s, "2026-10-31 22:00", hasta) for s, hasta in pide]
