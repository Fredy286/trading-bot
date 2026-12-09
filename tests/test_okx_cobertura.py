"""Cobertura del libro de OKX (registro de errores 62): huecos contados solo con los archivos de fotos."""

import builtins
import io
import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.live import okx_cobertura as oc

T0 = pd.Timestamp("2026-12-01 00:00", tz="UTC")  # 2026-11-30 19:00 en Bogotá
W = list(pd.date_range(T0, periods=48, freq="5min"))  # 4 h de ventanas
DIEZ_H = list(pd.date_range(T0, periods=120, freq="5min"))  # 10 h de ventanas: la última empieza a las 09:55 UTC
HUECO_W10 =("    hueco: 2026-12-01 00:50 UTC (11-30 19:50 Bogotá) → 2026-12-01 01:00 UTC (11-30 20:00 Bogotá) "
             "(3 ventanas)")
NORMAL = "(normal: hasta ~5,8 h, lo que dura cada grabación; alerta si pasa de 6,5 h)"


def _iso(t: pd.Timestamp) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _fotos(error_en=(), segs=(-10, -7, -5, -3)):
    """Fotos del grabador del Estudio 56; las de `error_en` fallaron."""
    return [{"seg": s, "error": "timeout"} if s in error_en else {"seg": s, "a": [[0.52, 10.0]], "b": [[0.48, 10.0]]}
            for s in segs]


def _fila_libro(v, eth=(), btc=(), fuente="github", **extra):
    return {"ventana": _iso(v), "fuente": fuente, "ETHUSDT": {"inst": "e", "fotos": _fotos(eth)},
            "BTCUSDT": {"inst": "b", "fotos": _fotos(btc)}, **extra}


def _fila_dentro(v, seg=60, dur=5, moneda="BTCUSDT", fuente="github", error=False, objetivo=None):
    obj = _iso(objetivo if objetivo is not None else v + pd.Timedelta(seconds=seg))
    x = {"t": obj, "objetivo": obj, "fuente": fuente, "dur": dur, "moneda": moneda, "inst": "x", "seg": seg,
         "indice": 1.0}
    x.update({"error": "Timeout"} if error else {"a": [[0.6, 1.0]], "b": [[0.4, 1.0]]})
    return x


def _escribir(archivo: Path, filas):
    archivo.parent.mkdir(parents=True, exist_ok=True)
    lineas = [x if isinstance(x, bytes) else json.dumps(x, ensure_ascii=False).encode("utf-8") for x in filas]
    archivo.write_bytes(b"".join(x + b"\n" for x in lineas))


def _escenario(raiz: Path):
    """Huecos de 3 (W10–W12) y 2 (W20–W21) ventanas; en ellas solo hay filas que NO deben contar."""
    libro = [_fila_libro(v) for i, v in enumerate(W) if i not in (10, 11, 12, 20, 21, 30)]
    libro += [_fila_libro(W[10], fuente="local"),  # grabación local
              _fila_libro(W[11], eth=(-10,), btc=(-10,)),  # la de −10 s con error, aunque la de −7 s esté bien
              {**_fila_libro(W[12]), "ETHUSDT": {"inst": "e", "fotos": _fotos(segs=(-7, -5, -3))},
               "BTCUSDT": {"inst": "b", "fotos": _fotos(segs=(-7, -5, -3))}},  # sin foto de −10 s
              _fila_libro(W[30], eth=(-10,))]  # solo ETH sin foto válida
    _escribir(raiz / "libro" / "2026-12-01_0000.jsonl", libro)
    dentro = [_fila_dentro(v, seg=s, moneda=m) for i, v in enumerate(W) if i not in (10, 11, 12, 20, 21)
              for m in ("BTCUSDT", "ETHUSDT", "SOLUSDT") for s in (60, 150, 240, 285)]
    dentro += [_fila_dentro(W[10], moneda="ETHUSDT"),  # otra moneda
               _fila_dentro(W[11], dur=15),  # otra duración
               _fila_dentro(W[12], error=True),  # foto con error
               _fila_dentro(W[20], fuente="local"),  # grabación local
               _fila_dentro(W[21], seg=150, objetivo=W[21] + pd.Timedelta(seconds=60))]  # otro segundo
    _escribir(raiz / "dentro" / "2026-12-01_0000.jsonl", dentro)
    # si se abriera, llenaría W10 y W11
    _escribir(raiz / "dentro" / "2026-12-01_0000_resultados.jsonl", [_fila_dentro(W[10]), _fila_dentro(W[11])])


def _informe(raiz: Path, **k):
    k.setdefault("dias", 1)
    k.setdefault("ahora", W[-1] + pd.Timedelta(hours=1))
    return oc.informe(libro=raiz / "libro", dentro=raiz / "dentro", **k)


def _parada(raiz: Path, eth: int = 119, btc: int = 119, dentro: int = 119):
    """Las tres series graban 10 h (DIEZ_H) y cada una tiene foto válida hasta la ventana de índice dado (incluida).
    Después, el libro sigue escribiendo filas con la foto de −10 s de esa moneda con error, y «dentro» deja de escribir.
    Se revisa 1 h después de la última ventana: la edad de todas juntas es normal (0,9 h)."""
    _escribir(raiz / "libro" / "a.jsonl", [_fila_libro(v, eth=(-10,) if i > eth else (), btc=(-10,) if i > btc else ())
                                           for i, v in enumerate(DIEZ_H)])
    _escribir(raiz / "dentro" / "a.jsonl", [_fila_dentro(v) for v in DIEZ_H[:dentro + 1]])
    return _informe(raiz, ahora=DIEZ_H[-1] + pd.Timedelta(hours=1))


@pytest.fixture
def vigia(monkeypatch):
    """Al llamarlo (después de escribir los datos) vigila toda apertura de archivos: devuelve la lista de nombres
    abiertos y falla si se abre un «*_resultados.jsonl» por cualquier vía."""
    vistos: list[str] = []

    def vigilar(original):
        def envoltura(archivo, *a, **k):
            if not isinstance(archivo, int):
                nombre = os.fsdecode(archivo)
                assert not nombre.endswith("_resultados.jsonl"), f"abrió un archivo de resultados: {nombre}"
                vistos.append(Path(nombre).name)
            return original(archivo, *a, **k)
        return envoltura

    def activar() -> list[str]:
        for modulo in (builtins, io, os):
            monkeypatch.setattr(modulo, "open", vigilar(modulo.open))
        for metodo in ("open", "read_text", "read_bytes"):
            monkeypatch.setattr(Path, metodo, vigilar(getattr(Path, metodo)))
        return vistos

    return activar


def test_counts_filters_per_coin_and_exact_texts(tmp_path):
    _escenario(tmp_path)
    eth, btc = oc.ventanas_libro(tmp_path / "libro").values()
    assert W[30] in btc and W[30] not in eth
    assert oc.huecos(eth, T0, W[-1] + oc.PASO) == [(W[10], W[12], 3), (W[20], W[21], 2), (W[30], W[30], 1)]
    assert oc.ventanas_dentro(tmp_path / "dentro") == set(W) - {W[i] for i in (10, 11, 12, 20, 21)}
    txt, codigo = _informe(tmp_path)
    lineas = txt.splitlines()
    assert codigo == 0 and "ALERTA" not in txt and "ilegibles" not in txt
    assert lineas[0] == ("Cobertura del libro de OKX (solo fotos; nunca resultados), último día: del 2026-11-30 04:00 "
                         "UTC (11-29 23:00 Bogotá) al 2026-12-01 03:55 UTC (11-30 22:55 Bogotá).")
    assert lineas[1] == f"  Última ventana guardada hace 0,9 h {NORMAL}."
    assert ("  libro ETH (−10 s, Estudio 56): 42 de 48 ventanas (87,5 %); huecos de 3+ ventanas: 1; ventanas sueltas "
            "sin foto: 3") in lineas
    assert ("  libro BTC (−10 s, Estudio 56): 43 de 48 ventanas (89,6 %); huecos de 3+ ventanas: 1; ventanas sueltas "
            "sin foto: 2") in lineas
    assert ("  dentro BTC 5 min (s 60, Estudio 62): 43 de 48 ventanas (89,6 %); huecos de 3+ ventanas: 1; ventanas "
            "sueltas sin foto: 2") in lineas
    assert lineas.count(HUECO_W10) == 3 and txt.count("hueco:") == 3  # el de 2 ventanas no se lista con mínimo 3
    nota = "    sin grabaciones antes del 2026-12-01 00:00 UTC (11-30 19:00 Bogotá): se cuenta desde ahí"
    assert lineas.count(nota) == 3  # con --dias 1 el periodo empieza 20 h antes de la primera grabación
    txt2, _ = _informe(tmp_path, minimo=2)
    assert "huecos de 2+ ventanas: 2; ventanas sueltas sin foto: 1" in txt2 and txt2.count("(2 ventanas)") == 3
    # Bogotá es UTC−5 todo el año (Nueva York, en julio, sería UTC−4)
    assert oc._hora(pd.Timestamp("2026-07-01 12:00", tz="UTC")) == "2026-07-01 12:00 UTC (07-01 07:00 Bogotá)"


def test_never_opens_outcome_files(tmp_path, vigia):
    _escenario(tmp_path)
    abiertos = vigia()
    txt, codigo = _informe(tmp_path)
    assert codigo == 0 and "dentro BTC 5 min (s 60, Estudio 62): 43 de 48 ventanas" in txt
    assert "2026-12-01_0000.jsonl" in abiertos  # la vigilancia sí ve lo que se abre
    assert not any(n.endswith("_resultados.jsonl") for n in abiertos)


def test_each_series_counts_from_its_first_recording(tmp_path):
    dos_dias = list(pd.date_range(T0, periods=576, freq="5min"))
    _escribir(tmp_path / "libro" / "a.jsonl", [_fila_libro(v) for v in dos_dias])
    # dentro empieza a grabar 12 h después del inicio del periodo (T0 + 24 h) y tiene un hueco de 3 ventanas
    _escribir(tmp_path / "dentro" / "a.jsonl", [_fila_dentro(v) for i, v in enumerate(dos_dias)
                                                 if i >= 432 and i not in (500, 501, 502)])
    txt, codigo = _informe(tmp_path, ahora=dos_dias[-1] + pd.Timedelta(hours=1))
    lineas = txt.splitlines()
    assert codigo == 0
    assert ("  libro ETH (−10 s, Estudio 56): 288 de 288 ventanas (100,0 %); huecos de 3+ ventanas: 0; ventanas "
            "sueltas sin foto: 0") in lineas
    assert ("  dentro BTC 5 min (s 60, Estudio 62): 141 de 144 ventanas (97,9 %); huecos de 3+ ventanas: 1; ventanas "
            "sueltas sin foto: 0") in lineas
    assert txt.count("sin grabaciones antes") == 1  # solo dentro: el libro ya grababa al empezar el periodo
    assert "    sin grabaciones antes del 2026-12-02 12:00 UTC (12-02 07:00 Bogotá): se cuenta desde ahí" in lineas
    assert txt.count("hueco:") == 1
    assert ("    hueco: 2026-12-02 17:40 UTC (12-02 12:40 Bogotá) → 2026-12-02 17:50 UTC (12-02 12:50 Bogotá) "
            "(3 ventanas)") in lineas


def test_alert_threshold_exit_codes_and_clamped_age(tmp_path):
    _escribir(tmp_path / "libro" / "a.jsonl", [_fila_libro(v) for v in W])
    _escribir(tmp_path / "dentro" / "a.jsonl", [_fila_dentro(v) for v in W])
    fin = W[-1] + oc.PASO  # la edad se mide desde el final de la última ventana guardada
    txt, codigo = _informe(tmp_path, ahora=fin + pd.Timedelta(hours=6.4))
    assert codigo == 0 and "ALERTA" not in txt
    assert txt.splitlines()[1] == f"  Última ventana guardada hace 6,4 h {NORMAL}."
    txt, codigo = _informe(tmp_path, ahora=fin + pd.Timedelta(hours=6.6))
    assert codigo == 1 and "cortada" in txt and "libro_okx.yml" in txt and "git pull" in txt
    assert txt.splitlines()[1].startswith(f"  ALERTA: la última ventana guardada es de hace 6,6 h {NORMAL}.")
    txt, codigo = _informe(tmp_path, ahora=W[0])  # reloj local atrasado: nunca una edad negativa
    assert codigo == 0 and txt.splitlines()[1] == f"  Última ventana guardada hace 0,0 h {NORMAL}."


def test_age_of_exactly_6_5_hours_is_not_an_alert(tmp_path):
    """El límite de la edad de todas juntas es el mismo que el del atraso de cada serie: avisa si PASA de 6,5 h
    («alerta si pasa de 6,5 h»); 6,5 h exactas, no."""
    _escribir(tmp_path / "libro" / "a.jsonl", [_fila_libro(v) for v in W])
    _escribir(tmp_path / "dentro" / "a.jsonl", [_fila_dentro(v) for v in W])
    txt, codigo = _informe(tmp_path, ahora=W[-1] + oc.PASO + pd.Timedelta(hours=6.5))
    assert codigo == 0 and "ALERTA" not in txt
    assert txt.splitlines()[1] == f"  Última ventana guardada hace 6,5 h {NORMAL}."


def test_damaged_lines_are_cited_and_never_crash(tmp_path):
    raro = _fila_libro(W[11])
    raro["ETHUSDT"]["fotos"][1] = {"seg": -7, "error": "texto\u2028con\x85saltos raros"}  # JSON válido sin escapar
    libro = [_fila_libro(v) for v in W[:6]] + [
        json.dumps(_fila_libro(W[6])).encode()[:40],  # línea 7: JSON cortado
        b"[]",  # 8: no es un objeto
        {**_fila_libro(W[7]), "ETHUSDT": {"inst": "e", "fotos": [{"seg": None}]}},  # 9: «"seg": null»
        _fila_libro(W[8]) | {"ventana": "ayer"},  # 10: hora ilegible
        json.dumps(_fila_libro(W[9])).encode().replace(b'"e"', b'"\xff"'),  # 11: UTF-8 inválido
        _fila_libro(W[9]) | {"ventana": "2026-12-01T00:47:00.000Z"},  # 12: fuera de la rejilla de 5 min
        _fila_libro(W[10]) | {"ventana": "2026-12-01T00:50:00"},  # 13: sin zona horaria
        raro, b"", b"   ",  # 14: cuenta; 15 y 16: vacías, no son ilegibles
    ] + [_fila_libro(v) for v in W[12:]]
    _escribir(tmp_path / "libro" / "a.jsonl", libro)
    (tmp_path / "libro" / "0.jsonl").mkdir()  # no se puede abrir como archivo
    dentro = [_fila_dentro(v) for i, v in enumerate(W) if i != 3] + [
        json.dumps(_fila_dentro(W[3])).encode()[:30],  # JSON cortado
        b"3",
        _fila_dentro(W[3]) | {"objetivo": "nunca"},
        json.dumps(_fila_dentro(W[3])).encode().replace(b'"x"', b'"\xc3\x28"'),  # UTF-8 inválido
    ]
    _escribir(tmp_path / "dentro" / "a.jsonl", dentro)
    txt, codigo = _informe(tmp_path)
    lineas = txt.splitlines()
    assert codigo == 0
    assert ("  libro ETH (−10 s, Estudio 56): 43 de 48 ventanas (89,6 %); huecos de 3+ ventanas: 1; ventanas sueltas "
            "sin foto: 0") in lineas
    assert ("    hueco: 2026-12-01 00:30 UTC (11-30 19:30 Bogotá) → 2026-12-01 00:50 UTC (11-30 19:50 Bogotá) "
            "(5 ventanas)") in lineas
    assert ("  dentro BTC 5 min (s 60, Estudio 62): 47 de 48 ventanas (97,9 %); huecos de 3+ ventanas: 0; ventanas "
            "sueltas sin foto: 1") in lineas
    assert lineas[-1] == ("  AVISO: líneas ilegibles: 12 (libro/0.jsonl (no se pudo abrir: IsADirectoryError), "
                          "libro/a.jsonl:7, libro/a.jsonl:8, libro/a.jsonl:9, libro/a.jsonl:10, …); no se contaron: "
                          "revise esos archivos.")
    malas: list[str] = []
    oc.ventanas_libro(tmp_path / "libro", malas)
    oc.ventanas_dentro(tmp_path / "dentro", malas=malas)
    assert malas[1:] == [f"libro/a.jsonl:{i}" for i in range(7, 14)] + [f"dentro/a.jsonl:{i}" for i in range(48, 52)]


@pytest.mark.parametrize("dias", [0, -1, 3651])
def test_invalid_days_exit_2(tmp_path, dias):
    _escenario(tmp_path)
    txt, codigo = _informe(tmp_path, dias=dias)
    assert codigo == 2 and "--dias debe ser un número entero de 1 a 3650" in txt


def test_cli_exit_codes_for_bad_days_and_missing_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["okx", "cobertura"]) == 2  # fuera de la carpeta del proyecto
    assert "no encuentro las carpetas de fotos results/okx_libro" in capsys.readouterr().out
    (tmp_path / "results" / "okx_libro").mkdir(parents=True)
    assert cli.main(["okx", "cobertura"]) == 2
    out = capsys.readouterr().out
    assert "no encuentro la carpeta de fotos results/okx_dentro" in out and "carpeta del proyecto" in out
    assert "okx_libro" not in out  # solo nombra la que falta
    (tmp_path / "results" / "okx_dentro").mkdir()
    assert cli.main(["okx", "cobertura", "--dias", "0"]) == 2
    assert "--dias debe ser" in capsys.readouterr().out
    assert cli.main(["okx", "cobertura"]) == 1  # carpetas vacías: ninguna foto
    assert "ALERTA, no hay fotos de GitHub guardadas" in capsys.readouterr().out


def test_series_without_photos_is_an_alert(tmp_path):
    _escribir(tmp_path / "libro" / "a.jsonl", [_fila_libro(v) for v in W])
    _escribir(tmp_path / "dentro" / "a.jsonl", [_fila_dentro(v, moneda="ETHUSDT") for v in W])
    txt, codigo = _informe(tmp_path)
    assert codigo == 1 and "  dentro BTC 5 min (s 60, Estudio 62): ALERTA, ninguna foto guardada." in txt.splitlines()


@pytest.mark.parametrize("nombre, parada", [("libro ETH (−10 s, Estudio 56)", "eth"),
                                            ("libro BTC (−10 s, Estudio 56)", "btc"),
                                            ("dentro BTC 5 min (s 60, Estudio 62)", "dentro")],
                         ids=["libro_eth", "libro_btc", "dentro"])
def test_series_that_stops_while_the_others_record_is_an_alert(tmp_path, nombre, parada):
    """Hallazgo D-1 (revisión del 2026-12-08, docs/04 ítem 66): si una sola serie deja de grabar (p. ej., muere
    «dentro», cuyo fallo el flujo se traga a propósito) y las otras siguen, la última ventana de todas juntas se ve
    reciente y antes salía código 0. Ahora cada serie se compara con la última ventana de las otras: más de 6,5 h
    atrás → su propia ALERTA y código 1. La serie se sigue contando: lo que le falta sale como hueco."""
    txt, codigo = _parada(tmp_path, **{parada: 35})  # su última foto, a las 02:55 UTC: 7 h antes que la de las otras
    lineas = txt.splitlines()
    assert codigo == 1
    assert lineas[1] == f"  Última ventana guardada hace 0,9 h {NORMAL}."  # la edad de todas juntas no avisa
    assert (f"  {nombre}: ALERTA, sin fotos desde 2026-12-01 02:55 UTC (11-30 21:55 Bogotá) (7,0 h antes de la "
            "última ventana de las otras series): revise esa grabación en libro_okx.yml.") in lineas
    assert txt.count("ALERTA") == 1  # las dos que siguen grabando no avisan
    assert f"  {nombre}: 36 de 120 ventanas (30,0 %); huecos de 3+ ventanas: 1; ventanas sueltas sin foto: 0" in lineas
    assert ("    hueco: 2026-12-01 03:00 UTC (11-30 22:00 Bogotá) → 2026-12-01 09:55 UTC (12-01 04:55 Bogotá) "
            "(84 ventanas)") in lineas


@pytest.mark.parametrize("atras, codigo_esperado", [
    (77, 0),  # 6 h 25 min: justo por debajo del límite
    (78, 0),  # 6,5 h exactas: el límite mismo no avisa (avisa si PASA de 6,5 h, como la edad de todas juntas)
    (79, 1),  # 6 h 35 min: justo por encima
])
def test_series_delay_alerts_only_past_6_5_hours(tmp_path, atras, codigo_esperado):
    """«dentro» se queda `atras` ventanas de 5 min detrás de las otras. El atraso va del final de su última ventana al
    final de la última de las otras (las dos llevan PASO, así que 78 ventanas son 6,5 h exactas) y solo avisa si
    pasa de ALERTA_H = 6,5 h."""
    txt, codigo = _parada(tmp_path, dentro=119 - atras)
    assert codigo == codigo_esperado
    if codigo_esperado == 0:
        assert "ALERTA" not in txt
    else:
        assert txt.count("ALERTA") == 1 and (
            "  dentro BTC 5 min (s 60, Estudio 62): ALERTA, sin fotos desde 2026-12-01 03:20 UTC (11-30 22:20 Bogotá) "
            "(6,6 h antes de la última ventana de las otras series): revise esa grabación en libro_okx.yml."
        ) in txt.splitlines()


def test_cli_cobertura_does_not_import_the_models(tmp_path, monkeypatch, capsys):
    import tradingbot.live as paquete

    for nombre in ("anticipada", "okx_eventos"):  # cualquier import de estos módulos falla
        monkeypatch.setitem(sys.modules, f"tradingbot.live.{nombre}", None)
        monkeypatch.delattr(paquete, nombre, raising=False)
    with pytest.raises(ImportError):
        from tradingbot.live import anticipada  # noqa: F401
    fin = pd.Timestamp.now(tz="UTC").floor("5min") - pd.Timedelta(hours=1)
    ventanas = list(pd.date_range(fin - pd.Timedelta(minutes=55), fin, freq="5min"))
    _escribir(tmp_path / "results" / "okx_libro" / "a.jsonl", [_fila_libro(v) for v in ventanas])
    _escribir(tmp_path / "results" / "okx_dentro" / "a.jsonl", [_fila_dentro(v) for v in ventanas])
    monkeypatch.chdir(tmp_path)
    assert cli.main(["okx", "cobertura", "--dias", "1"]) == 0
    out = capsys.readouterr().out
    assert out.count("12 de 12 ventanas (100,0 %)") == 3 and "ALERTA" not in out
