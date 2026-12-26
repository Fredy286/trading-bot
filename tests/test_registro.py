"""Registro diario: la reversión nocturna con un proveedor simulado y el sello de los aciertos."""

import gzip
import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.live import registro


class FakeDeriv:
    def __init__(self, day):
        self.w0 = int(pd.Timestamp(day + " 21:00", tz="UTC").timestamp())

    def _call(self, req):
        ep = np.arange(self.w0 - 3600, self.w0 + 3 * 3600, 60)
        close = 1.0 + 1e-4 * np.sin(np.arange(len(ep)) / 3.0)
        close[(ep - self.w0) // 60 == 29] = 0.99  # la vela de las 21:29 se desploma → CALL a las 21:30
        return {"candles": [{"epoch": int(e), "close": float(c)} for e, c in zip(ep, close)]}

    def ticks(self, pair, start, end):
        t = np.arange(start, end, 1.0)
        return t, 1.0 + (t - start) * 1e-7


def test_night_day_registers_and_resolves():
    rows = registro.night_day("2026-07-01", feed=FakeDeriv("2026-07-01"), pairs=("EURGBP",))
    call = [r for r in rows if r["vela"] == "2026-07-01T21:30:00+00:00" and r["variante"] == "actual"]
    assert call and call[0]["lado"] == "CALL" and call[0]["resultado"] == "gana"
    assert all(r["resultado"] is not None for r in rows)


def test_summary_never_opens_by_itself(tmp_path):
    """Docs/01, nota común 11 (ítem 78): el 2027-01-19 el resumen mostraba los aciertos sin pedirlos, y el registro
    diario de GitHub los habría impreso con muestras y miradas todavía abiertas."""
    (tmp_path / "btc").mkdir()
    (tmp_path / "btc" / "2026-10-27.jsonl").write_text(
        json.dumps({"lado": "CALL", "umbral_060": True, "cuarto_hora": False, "resultado": "gana"}) + "\n",
        encoding="utf-8")
    log = tmp_path / "aperturas_del_sello.log"
    for hora, hasta in (("2026-11-01", "2027-01-19"), ("2027-01-18 23:59:59", "2027-01-19"),
                        ("2027-01-19", "que se pidan con --abrir"), ("2027-08-01", "que se pidan con --abrir")):
        s = registro.resumen(tmp_path, now=pd.Timestamp(hora, tz="UTC"))
        assert s["sellado_hasta"] == hasta and s["btc"]["todas"] == s["btc"]["p ≥ 0,60"] == {"senales": 1}
    assert not log.exists()
    for hora in ("2026-11-01", "2027-02-01"):  # abiertos solo si se piden, y siempre queda anotado
        o = registro.resumen(tmp_path, abrir=True, now=pd.Timestamp(hora, tz="UTC"))
        assert o["sellado_hasta"] is None
        assert o["btc"]["todas"] == o["btc"]["p ≥ 0,60"] == {"senales": 1, "acierto": 1.0, "medidas": 1}
    assert log.read_text(encoding="utf-8").splitlines() == [
        "2026-11-01T00:00:00+00:00 se abrieron los aciertos (antes del 2027-01-19)",
        "2027-02-01T00:00:00+00:00 se abrieron los aciertos (después del 2027-01-19)"]


def test_bybit_closes_take_the_last_trade_of_each_minute(tmp_path, monkeypatch):
    csv = ("id,timestamp,price,volume,side,rpi\n"
           "1,1793491200292,100.0,0.1,buy,0\n2,1793491230000,101.5,0.1,sell,0\n3,1793491262000,99.0,0.1,buy,1\n")
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda session, url, timeout=30: gzip.compress(csv.encode()))
    s = registro.bybit_closes(pd.Timestamp("2026-11-01", tz="UTC"), cache=tmp_path)
    assert list(s) == [101.5, 99.0]
    assert (tmp_path / "bybit" / "2026-11-01.parquet").exists()  # la segunda vez sale de la caché


def test_blitz_summary_is_sealed_and_counts_its_groups(tmp_path):
    (tmp_path / "blitz").mkdir()
    rows = [{"lado": "CALL", "p057": True, "horario_usuario": False, "resultado": "gana", "resultado_iq": "gana"},
            {"lado": "PUT", "p057": False, "horario_usuario": True, "resultado": "pierde", "resultado_iq": "pierde"}]
    (tmp_path / "blitz" / "2026-11-02.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    s = registro.resumen(tmp_path, now=pd.Timestamp("2026-11-04", tz="UTC"))
    assert s["blitz"]["todas"] == {"senales": 2} and s["blitz"]["p ≥ 0,57"] == {"senales": 1}
    assert s["blitz"]["horario del usuario"] == {"senales": 1}


def test_blitz_eth_is_in_the_daily_registry_and_summary(tmp_path, monkeypatch):
    calls = []
    for name in ("btc_day", "eth_day", "night_day", "blitz_day", "blitz_eth_day", "okx_eth_day", "okx_btc_day",
                 "okx15_eth_day", "okx15_btc_day"):
        monkeypatch.setattr(registro, name, (lambda n: (lambda day: calls.append((n, day)) or []))(name))
    from tradingbot.live import gran_bot  # sin red: las tareas del gran bot también se simulan

    for name in ("gran5_day", "gran15_day", "granblitz_day"):
        monkeypatch.setattr(gran_bot, name, (lambda n: (lambda day: calls.append((n, day)) or []))(name))
    out = registro.run_day("2026-11-01", root=tmp_path, log=lambda *_: None)
    assert out["blitz_eth"] == 0 and ("blitz_eth_day", "2026-11-01") in calls
    assert (tmp_path / "blitz_eth" / "2026-11-01.jsonl").exists()
    r = registro.resumen(tmp_path, now=pd.Timestamp("2026-11-07", tz="UTC"))
    assert r["blitz_eth"]["dias"] == 1 and r["sellado_hasta"] == "2027-01-19"


@pytest.mark.parametrize("exc,ultimo_no,primer_si,dias", [
    (FileNotFoundError("Gate aún no publica el 2026-11-06"), "2026-11-11 23:59", "2026-11-12", 5),
    (gzip.BadGzipFile("Not a gzipped file"), "2026-11-16 23:59", "2026-11-17", 10),  # dañado
    (RuntimeError("No se pudo descargar… 403"), "2026-11-16 23:59", "2026-11-17", 10),  # sin respuesta
    (ValueError("otro formato"), "2026-11-16 23:59", "2026-11-17", 10)])
def test_gate_missing_day_waits_then_gives_up(tmp_path, monkeypatch, exc, ultimo_no, primer_si, dias):
    """Ítems 59 y 79: Gate solo sirve para `resultado_iq`; un archivo que no publica (5 días) o que sigue dañado o sin
    responder (10) no debe bloquear el día del blitz, que a los 14 días se declararía perdido entero."""
    def falla(day, cache, symbol="BTCUSDT"):
        raise exc

    monkeypatch.setattr(registro, "gate_closes", falla)
    day, avisos = pd.Timestamp("2026-11-06", tz="UTC"), []
    with pytest.raises(type(exc)) as e:  # dentro de la espera: el mismo error, y el día sigue pendiente
        registro.gate_or_missing(day, tmp_path, now=pd.Timestamp(ultimo_no, tz="UTC"), log=avisos.append)
    assert e.value is exc and avisos == []
    s = registro.gate_or_missing(day, tmp_path, "ETHUSDT", now=pd.Timestamp(primer_si, tz="UTC"), log=avisos.append)
    assert s.empty and str(s.index.tz) == "UTC"
    assert avisos == [f"::warning::Gate no dio el 2026-11-06 (ETHUSDT) tras {dias} días ({type(exc).__name__}: {exc}): "
                      "resultado_iq vacío ese día"]
    assert registro.PLAZO_DIAS < 14  # antes de que la regla mecánica declare perdido el día


@pytest.fixture(scope="module")
def bolsas_inventadas():
    """Precio inventado de 5 días (un paseo al azar): velas de 1 s y de 1 min; todas las bolsas cierran igual."""
    rng = np.random.default_rng(3)
    t = pd.date_range("2025-10-25", "2025-10-30", freq="s", tz="UTC", inclusive="left")
    c = 100_000 + np.cumsum(rng.normal(0, 3, len(t)))
    sec = pd.DataFrame({"h": c + 1, "l": c - 1, "c": c, "v": rng.uniform(0.1, 1, len(t)), "tb": 0.05, "n": 3.0},
                       index=t)
    g = sec.resample("min")
    m1 = pd.DataFrame({"o": g["c"].first(), "h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last(),
                       "volume": g["v"].sum(), "trades": g["n"].sum(), "taker_buy_base": g["tb"].sum()})
    return sec, m1


def _bolsas_simuladas(monkeypatch, datos, gate):
    """Las fuentes del registro, con datos inventados y el modelo congelado (todas las velas, para ver sus resultados)."""
    sec, m1 = datos
    pedidos = []

    def dl(intervalo, ini, fin, cache, symbol="BTCUSDT"):
        df = m1 if intervalo == "1m" else sec
        return df[(df.index >= pd.Timestamp(ini, tz="UTC")) & (df.index < pd.Timestamp(fin, tz="UTC"))]

    def cierres(bolsa):
        def f(day, cache, symbol="BTCUSDT"):
            pedidos.append((bolsa, f"{day:%Y-%m-%d}", symbol))
            if bolsa == "gate" and isinstance(gate.get(f"{day:%Y-%m-%d}"), Exception):
                raise gate[f"{day:%Y-%m-%d}"]
            return m1["c"][(m1.index >= day) & (m1.index < day + pd.Timedelta(days=1))]
        return f

    def okx(a, b, symbol="BTCUSDT"):
        pedidos.append(("okx", f"{a:%Y-%m-%d %H:%M}", symbol))
        return m1["c"][(m1.index >= a) & (m1.index <= b)]

    cargar = registro.load_bundle
    monkeypatch.setattr(registro, "load_bundle", lambda *a: {**cargar(*a), "ev_margin": -10.0})
    monkeypatch.setattr(registro, "download_daily", dl)
    monkeypatch.setattr(registro, "bybit_closes", cierres("bybit"))
    monkeypatch.setattr(registro, "gate_closes", cierres("gate"))
    monkeypatch.setattr(registro, "okx_closes", okx)
    return pedidos


def test_blitz_day_pide_su_moneda_y_no_depende_de_gate(monkeypatch, tmp_path, bolsas_inventadas):
    """De punta a punta con datos inventados: cada bolsa se pide con la moneda del registro, y un Gate dañado solo deja
    vacío `resultado_iq`, nunca el resultado de 3 bolsas ni las señales (ítem 79)."""
    danado = gzip.BadGzipFile("Not a gzipped file")
    with monkeypatch.context() as m:
        pedidos = _bolsas_simuladas(m, bolsas_inventadas, {})
        sano = registro.blitz_day("2025-10-28", tmp_path, "ETHUSDT")
    assert len(sano) == 1440 and {s for *_, s in pedidos} == {"ETHUSDT"}
    assert sorted(p[:2] for p in pedidos) == [
        ("bybit", "2025-10-27"), ("bybit", "2025-10-28"), ("bybit", "2025-10-29"), ("gate", "2025-10-28"),
        ("gate", "2025-10-29"), ("okx", "2025-10-27 22:00")]
    assert all(f["resultado"] == f["resultado_iq"] is not None for f in sano)  # mismo precio en las cuatro
    assert {f["resultado"] for f in sano} >= {"gana", "pierde"}
    with monkeypatch.context() as m:  # el Gate del día siguiente, dañado: como si aún no lo hubiera publicado
        _bolsas_simuladas(m, bolsas_inventadas, {"2025-10-29": danado})
        sin_siguiente = registro.blitz_day("2025-10-28", tmp_path, "ETHUSDT")
    assert [f["vela"][11:16] for f in sin_siguiente if f["resultado_iq"] is None] == ["23:57", "23:58", "23:59"]
    assert [{**f, "resultado_iq": 0} for f in sin_siguiente] == [{**f, "resultado_iq": 0} for f in sano]
    with monkeypatch.context() as m:  # el del propio día: 10 días de espera y, después, sin `resultado_iq`
        _bolsas_simuladas(m, bolsas_inventadas, {"2025-10-28": danado})
        m.setattr(registro, "utcnow", lambda: pd.Timestamp("2025-11-07 23:59", tz="UTC"))
        with pytest.raises(gzip.BadGzipFile):
            registro.blitz_day("2025-10-28", tmp_path, "ETHUSDT")
        m.setattr(registro, "utcnow", lambda: pd.Timestamp("2025-11-08", tz="UTC"))
        sin_gate = registro.blitz_day("2025-10-28", tmp_path, "ETHUSDT")
    assert {f["resultado_iq"] for f in sin_gate} == {None}
    assert [{**f, "resultado_iq": 0} for f in sin_gate] == [{**f, "resultado_iq": 0} for f in sano]


@pytest.mark.parametrize("moneda,dur", [("ETHUSDT", 5), ("BTCUSDT", 15)])
def test_okx_day_pide_su_moneda_y_usa_el_oficial_si_esta(monkeypatch, tmp_path, bolsas_inventadas, moneda, dur):
    """De punta a punta con datos inventados: todas las fuentes con la moneda y la duración del registro, el resultado
    oficial de OKX donde está y la etiqueta reconstruida donde falta (ítem 77)."""
    from tradingbot.live import okx_eventos as ev
    from tradingbot.research.study54 import SIMBOLOS

    pedidos, extra = _bolsas_simuladas(monkeypatch, bolsas_inventadas, {}), []
    c1 = bolsas_inventadas[1]["c"]
    d0 = pd.Timestamp("2025-10-28", tz="UTC")
    ventanas = pd.date_range(d0 + pd.Timedelta(minutes=dur), periods=1440 // dur, freq=f"{dur}min")  # la última, 00:00
    oficiales = {ev.inst_id(moneda, v, dur): {"outcome": "1" if i % 3 else "0", "partida": 1.0, "liquidacion": 2.0}
                 for i, v in enumerate(ventanas) if v.hour >= 6}  # las primeras 6 h, sin oficial

    def resultados(symbol, a, b, dur=5):
        extra.append(("resultados", symbol, dur, a, b))
        return oficiales

    def indice(nombre, a, b):
        extra.append(("indice", nombre, a, b))
        return c1[(c1.index >= a) & (c1.index < b)]

    monkeypatch.setattr(registro, "okx_resultados", resultados)
    monkeypatch.setattr(registro, "okx_index_closes", indice)
    monkeypatch.setattr(ev, "costo", lambda *_: -1.0)  # todas las ventanas, no solo las señales
    filas = registro.okx_day("2025-10-28", moneda, tmp_path, dur)
    assert [f["ventana"] for f in filas] == [v.isoformat() for v in ventanas]
    assert [f["instrumento"] for f in filas] == [ev.inst_id(moneda, v, dur) for v in ventanas]
    assert {s for *_, s in pedidos} == {moneda}
    fin = d0 + pd.Timedelta(days=1, minutes=dur + 5)
    assert extra == [("resultados", moneda, dur, d0, fin),
                     ("indice", SIMBOLOS[moneda]["indice"], d0 - pd.Timedelta(minutes=30), fin)]
    ultima = filas.pop()  # vence al día siguiente: sin oficial no se puede reconstruir (faltan esas velas de 1 min)
    assert ultima["ventana"] == "2025-10-29T00:00:00+00:00" and ultima["resultado"] is ultima["fuente"] is None
    for f, v in zip(filas, ventanas[:-1], strict=True):
        of = oficiales.get(f["instrumento"])
        assert f["fuente"] == ("oficial" if of else "reconstruido")
        assert (f["partida"], f["liquidacion"]) == ((1.0, 2.0) if of else (None, None))
        if of:
            assert f["resultado"] == ("gana" if (of["outcome"] == "1") == (f["lado"] == "Up") else "pierde")
        else:  # el índice inventado es el mismo precio: sube si la media de los últimos 30 s supera la partida
            sec = bolsas_inventadas[0]["c"]
            vence = v + pd.Timedelta(minutes=dur)
            media = sec[(sec.index >= vence - pd.Timedelta(seconds=30)) & (sec.index < vence)].mean()
            partida = c1[v - pd.Timedelta(minutes=1)]
            if abs(media - partida) > 5:  # lejos del empate, la aproximación del Estudio 54 no puede fallar
                assert f["resultado"] == ("gana" if (media > partida) == (f["lado"] == "Up") else "pierde")
    assert {f["lado"] for f in filas} == {"Up", "Down"} and {f["resultado"] for f in filas} == {"gana", "pierde"}
    extra.clear()  # con todos los oficiales no se pide el índice, y la última ventana también tiene resultado
    oficiales.update({ev.inst_id(moneda, v, dur): {"outcome": "0", "partida": 1.0, "liquidacion": 2.0} for v in ventanas})
    filas = registro.okx_day("2025-10-28", moneda, tmp_path, dur)
    assert [e[0] for e in extra] == ["resultados"] and {f["fuente"] for f in filas} == {"oficial"}
    assert all(f["resultado"] == ("pierde" if f["lado"] == "Up" else "gana") for f in filas)


def test_gran_bot_registries_show_only_counts(tmp_path):
    """El resumen cuenta las señales del gran bot (Estudios 64, 68, 69) sin calcular aciertos, ni abierto."""
    (tmp_path / "gran5").mkdir()
    rows = [{"senal_gran": True, "senal_base": False, "horario_usuario": True, "resultado": 1},
            {"senal_gran": True, "senal_base": True, "horario_usuario": False, "resultado": -1},
            {"senal_gran": False, "senal_base": False, "horario_usuario": False, "resultado": None}]
    (tmp_path / "gran5" / "2026-11-02.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    s = registro.resumen(tmp_path, now=pd.Timestamp("2026-11-04", tz="UTC"))
    assert s["gran5"]["dias"] == 1
    assert s["gran5"]["señal del gran bot"] == {"senales": 2, "horario del usuario": 1}
    assert s["gran5"]["señal de la base"] == {"senales": 1, "horario del usuario": 0}
    assert s["gran15"] == {"dias": 0, "señal del gran bot": {"senales": 0, "horario del usuario": 0},
                           "señal de la base": {"senales": 0, "horario del usuario": 0}}
    abierto = registro.resumen(tmp_path, abrir=True, now=pd.Timestamp("2027-02-01", tz="UTC"))
    assert "acierto" not in abierto["gran5"]["señal del gran bot"]


def test_a_lost_day_is_never_registered_later(tmp_path, monkeypatch):
    """Revisión del 2026-12-08: un día declarado perdido (perdidos.txt, regla mecánica de research/dias_perdidos.py)
    cuenta como registrado y sin señales; si sus datos aparecen después, el registro diario no lo registra, porque
    un archivo tardío contradiría la regla con la que se cierran las muestras de las confirmaciones."""
    calls = []
    for name in ("btc_day", "eth_day", "night_day", "blitz_day", "blitz_eth_day", "okx_eth_day", "okx_btc_day",
                 "okx15_eth_day", "okx15_btc_day"):
        monkeypatch.setattr(registro, name, (lambda n: (lambda day: calls.append((n, day)) or []))(name))
    from tradingbot.live import gran_bot

    for name in ("gran5_day", "gran15_day", "granblitz_day"):
        monkeypatch.setattr(gran_bot, name, (lambda n: (lambda day: calls.append((n, day)) or []))(name))
    (tmp_path / "btc").mkdir()
    (tmp_path / "btc" / "perdidos.txt").write_text(
        "2026-11-01  # sin archivo 14 días después de terminar; declarado el 2026-11-16 por el registro diario\n",
        encoding="utf-8")
    out = registro.run_day("2026-11-01", root=tmp_path, log=lambda *_: None)
    assert out["btc"] == "declarado perdido" and ("btc_day", "2026-11-01") not in calls
    assert not (tmp_path / "btc" / "2026-11-01.jsonl").exists()
    assert out["eth"] == 0 and (tmp_path / "eth" / "2026-11-01.jsonl").exists()  # las demás carpetas, normal
    out = registro.run_day("2026-11-02", root=tmp_path, log=lambda *_: None)  # otro día de la misma carpeta, normal
    assert out["btc"] == 0 and (tmp_path / "btc" / "2026-11-02.jsonl").exists()


def test_an_invalid_lost_days_file_does_not_stop_the_registry(tmp_path, monkeypatch):
    """Una fecha imposible en perdidos.txt (no la escribe `declarar`, pero podría llegar con un archivo dañado) sale como
    error visible y no frena el registro de ese día ni el de las demás carpetas."""
    for name in ("btc_day", "eth_day", "night_day", "blitz_day", "blitz_eth_day", "okx_eth_day", "okx_btc_day",
                 "okx15_eth_day", "okx15_btc_day"):
        monkeypatch.setattr(registro, name, lambda day: [])
    from tradingbot.live import gran_bot

    for name in ("gran5_day", "gran15_day", "granblitz_day"):
        monkeypatch.setattr(gran_bot, name, lambda day: [])
    (tmp_path / "btc").mkdir()
    (tmp_path / "btc" / "perdidos.txt").write_text("2026-02-30  # dañada\n", encoding="utf-8")
    msgs = []
    out = registro.run_day("2026-11-01", root=tmp_path, log=msgs.append)
    assert out["btc"] == 0 and out["eth"] == 0 and (tmp_path / "btc" / "2026-11-01.jsonl").exists()
    assert any(m.startswith("::error::btc:") and "perdidos.txt" in m for m in msgs)


# ------------------------------------------------------------------------------------------------ `tbot registro cruce`
_NADA = {"propia": 0.5, "otra": 0.5, "p20": 0.5, "p42": 0.5, "p51": 0.5, "p53": 0.5, "propia15": 0.5, "e26_eth": 0.5}


def _cruce(raiz, sueltas, gran5=(), gran15=(), granblitz=(), dia="2026-11-01", quitar=()):
    """Escribe un día: `sueltas` = {carpeta: [(hora, lado, p)]}; `gran5` y `gran15` = [(ventana, moneda, opiniones)], con
    las demás ventanas del día sin opinión (0,5) y sin las de `quitar` = [(registro, ventana, moneda)]; `granblitz` =
    [(vela, opiniones)], solo esos minutos."""
    def escribe(carpeta, filas):
        d = raiz / carpeta
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{dia}.jsonl").write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")

    for c in dict.fromkeys(c for c, *_ in registro.CRUCES):
        clave = "ventana" if c.startswith("okx") else "vela"
        escribe(c, [{clave: f"{dia}T{h}:00+00:00", "lado": lado, "p": pr, "resultado": "gana"}
                    for h, lado, pr in sueltas.get(c, [])])
    for c, filas, cada in (("gran5", gran5, 5), ("gran15", gran15, 15)):
        todas = {(f"{m // 60:02d}:{m % 60:02d}", moneda): {} for m in range(0, 1440, cada)
                 for moneda in ("BTCUSDT", "ETHUSDT")}
        for h, moneda, op in filas:
            todas[h, moneda] = {**todas[h, moneda], **op}
        for r, h, moneda in quitar:
            if r == c:
                del todas[h, moneda]
        escribe(c, [{"ventana": f"{dia}T{h}:00+00:00", "moneda": m, "opiniones": {**_NADA, **op}, "resultado": 1}
                    for (h, m), op in todas.items()])
    escribe("granblitz", [{"vela": f"{dia}T{h}:00+00:00", "opiniones": {**_NADA, **op}, "resultado": 1}
                          for h, op in granblitz])


def _alertas(texto):
    return [x.strip() for x in texto.splitlines() if "ALERTA" in x]


# Márgenes calculados a mano: OKX, 0,52 + 0,045·0,52·0,48 + 0,02 = 0,551232; blitz (pago 86 %), con empates de
# 0,24776 % (BTC), (0,02/0,9975224 + 1)/1,86 = 0,548414 y con 0,36600 % (ETH), (0,02/0,9963400 + 1)/1,86 = 0,548427;
# 1 min (pago 85 %), con empates de 5,09117 % (BTC), (0,02/0,9490883 + 1)/1,85 = 0,551931 y con 2,58075 % (ETH),
# (0,02/0,9741925 + 1)/1,85 = 0,551638
_OKX = {"okx_eth": [("10:05", "Up", 0.5514), ("10:10", "Down", 0.62)]}
_GRAN = [("10:05", "ETHUSDT", {"propia": 0.55135}), ("10:10", "ETHUSDT", {"propia": 0.38004}),
         ("10:15", "ETHUSDT", {"propia": 0.55105})]


def test_el_cruce_del_registro_pasa_si_todo_coincide(tmp_path):
    _cruce(tmp_path, {**_OKX, "okx15_btc": [("10:15", "Down", 0.58)],
                      "btc": [("10:09", "PUT", 0.5521), ("10:06", "CALL", 0.5521), ("10:08", "CALL", 0.9)],
                      "blitz": [("10:04", "CALL", 0.5486), ("10:06", "PUT", 0.7)],
                      "blitz_eth": [("10:04", "CALL", 0.5486), ("10:06", "PUT", 0.7), ("10:08", "PUT", 0.7),
                                    ("10:11", "PUT", 0.9)],
                      "eth": [("10:07", "CALL", 0.5518), ("10:12", "CALL", 0.9)]},
           _GRAN + [("10:05", "ETHUSDT", {"p51": 0.5486}), ("10:10", "BTCUSDT", {"p20": 0.4479})],
           [("10:15", "BTCUSDT", {"propia15": 0.42})],
           [("10:04", {"propia": 0.5486, "p51": 0.5486}), ("10:06", {"propia": 0.3, "p51": 0.3, "p20": 0.5521}),
            ("10:07", {"propia": 0.52, "e26_eth": 0.5518})])
    texto, codigo = registro.cruce(tmp_path)
    assert codigo == 0 and "ALERTA" not in texto
    assert texto.splitlines()[1:] == [
        "  okx_eth con gran5: 1 días, 2 de 2 señales", "  okx_btc con gran5: 1 días, 0 de 0 señales",
        "  okx15_eth con gran15: 1 días, 0 de 0 señales", "  okx15_btc con gran15: 1 días, 1 de 1 señales",
        "  blitz con granblitz: 1 días, 2 de 2 señales",  # en granblitz están todos los minutos con señal del blitz
        "  blitz_eth con gran5: 1 días, 1 de 4 señales",  # solo las 10:04 son de la rejilla de 5
        "  blitz_eth con granblitz: 1 días, 2 de 4 señales",  # granblitz no guardó las 10:08 ni las 10:11
        "  btc con gran5: 1 días, 1 de 3 señales", "  btc con granblitz: 1 días, 1 de 3 señales",
        "  eth con granblitz: 1 días, 1 de 2 señales",
        "  gran5: 1 días; ventanas sin fila: ninguna", "  gran15: 1 días; ventanas sin fila: ninguna"]


@pytest.mark.parametrize("faltan5,faltan15,codigo", [(0, 0, 0), (6, 2, 0), (7, 0, 1), (0, 3, 1)])
def test_el_cruce_avisa_si_a_un_dia_del_gran_bot_le_faltan_muchas_ventanas(tmp_path, faltan5, faltan15, codigo):
    """Es la única pista de lo que faltó a la vez en las dos carpetas. Un minuto suelto sin velas no es una alerta: en
    gran15 quita 2 ventanas, porque caen las dos monedas."""
    _cruce(tmp_path, {}, dia="2026-11-01")
    _cruce(tmp_path, {}, dia="2026-11-02", quitar=[("gran5", f"03:{5 * i:02d}", "BTCUSDT") for i in range(faltan5)]
           + [("gran15", f"03:{15 * i:02d}", "ETHUSDT") for i in range(faltan15)])
    _cruce(tmp_path, {}, dia="2026-11-03", quitar=[("gran5", "03:00", "BTCUSDT")])
    texto, c = registro.cruce(tmp_path)
    aviso = "; ALERTA: a algún día le faltan demasiadas"
    de5 = (f"{faltan5} el 2026-11-02, " if faltan5 else "") + "1 el 2026-11-03" + (aviso if faltan5 > 6 else "")
    de15 = (f"{faltan15} el 2026-11-02" if faltan15 else "ninguna") + (aviso if faltan15 > 2 else "")
    assert c == codigo and texto.splitlines()[-2:] == [f"  gran5: 3 días; ventanas sin fila: {de5}",
                                                       f"  gran15: 3 días; ventanas sin fila: {de15}"]


_FALTA = "1 días, 0 de 0 señales; ALERTA: faltan 1 (2026-11-01T10:04)"


@pytest.mark.parametrize("sueltas,gran5,granblitz,alerta", [
    # un hueco: la señal de las 10:10 no quedó en la carpeta
    ({"okx_eth": _OKX["okx_eth"][:1]}, _GRAN, [],
     "okx_eth con gran5: 1 días, 1 de 1 señales; ALERTA: faltan 1 (2026-11-01T10:10)"),
    # una de más: la opinión no llega al margen
    ({"okx_eth": _OKX["okx_eth"] + [("10:15", "Up", 0.5511)]}, _GRAN, [],
     "okx_eth con gran5: 1 días, 3 de 3 señales; ALERTA: sobran 1 (2026-11-01T10:15)"),
    ({"okx_eth": _OKX["okx_eth"] + [("10:20", "Up", 0.5)]}, _GRAN, [],
     "okx_eth con gran5: 1 días, 3 de 3 señales; ALERTA: sobran 1 (2026-11-01T10:20)"),
    # o el gran bot no tiene esa ventana: le faltó algún dato a él, no a la carpeta
    ({"okx_eth": _OKX["okx_eth"] + [("10:21", "Up", 0.6)]}, _GRAN, [],
     "okx_eth con gran5: 1 días, 3 de 3 señales; ALERTA: sin ventana en el gran bot 1 (2026-11-01T10:21)"),
    ({"blitz": [("10:06", "CALL", 0.6)]}, [], [],
     "blitz con granblitz: 1 días, 1 de 1 señales; ALERTA: sin ventana en el gran bot 1 (2026-11-01T10:06)"),
    # la misma ventana con otro lado o con otra probabilidad
    ({"okx_eth": [("10:05", "Down", 0.5514), ("10:10", "Down", 0.62)]}, _GRAN, [],
     "okx_eth con gran5: 1 días, 2 de 2 señales; ALERTA: cambian 1 (2026-11-01T10:05)"),
    ({"okx_eth": [("10:05", "Up", 0.5514), ("10:10", "Down", 0.6202)]}, _GRAN, [],
     "okx_eth con gran5: 1 días, 2 de 2 señales; ALERTA: cambian 1 (2026-11-01T10:10)"),
    # blitz y 1 min: justo por encima de su margen, la señal debe estar
    ({}, [], [("10:04", {"propia": 0.54855})], f"blitz con granblitz: {_FALTA}"),
    ({}, [("10:05", "ETHUSDT", {"p51": 0.4})], [], f"blitz_eth con gran5: {_FALTA}"),
    ({}, [], [("10:04", {"p51": 0.54855})], f"blitz_eth con granblitz: {_FALTA}"),
    ({}, [("10:05", "BTCUSDT", {"p20": 0.55205})], [], f"btc con gran5: {_FALTA}"),
    ({}, [], [("10:04", {"p20": 0.55205})], f"btc con granblitz: {_FALTA}"),
    ({}, [], [("10:04", {"e26_eth": 0.55175})], f"eth con granblitz: {_FALTA}"),
    # cinco huecos: el aviso nombra los cuatro primeros
    ({}, [(f"10:{m:02d}", "BTCUSDT", {"propia": 0.7}) for m in range(0, 25, 5)], [],
     "okx_btc con gran5: 1 días, 0 de 0 señales; ALERTA: faltan 5 (2026-11-01T10:00, 2026-11-01T10:05, "
     "2026-11-01T10:10, 2026-11-01T10:15…)"),
])
def test_el_cruce_del_registro_ve_lo_que_falta_sobra_o_cambia(tmp_path, sueltas, gran5, granblitz, alerta):
    _cruce(tmp_path, sueltas, gran5, granblitz=granblitz)
    texto, codigo = registro.cruce(tmp_path)
    assert codigo == 1 and _alertas(texto) == [alerta]


def test_un_dia_sano_no_tapa_la_alerta_de_otro(tmp_path):
    malo = {"okx_eth": [("10:05", "Down", 0.5514), ("10:15", "Up", 0.5511), ("10:21", "Up", 0.6)]}
    _cruce(tmp_path, malo, _GRAN, dia="2026-11-01")  # 10:05 cambia, 10:10 falta, 10:15 sobra y 10:21 no tiene ventana
    _cruce(tmp_path, _OKX, _GRAN, dia="2026-11-02")
    texto, codigo = registro.cruce(tmp_path)
    assert codigo == 1 and _alertas(texto) == [
        "okx_eth con gran5: 2 días, 5 de 5 señales; ALERTA: faltan 1, sobran 1, cambian 1, sin ventana en el gran bot 1 "
        "(2026-11-01T10:05, 2026-11-01T10:10, 2026-11-01T10:15, 2026-11-01T10:21)"]


def test_el_cruce_revisa_las_ocho_carpetas(tmp_path):
    """Con todas las opiniones altas y ninguna señal guardada, cada cruce debe dar su alerta."""
    alta = dict.fromkeys(_NADA, 0.7)
    _cruce(tmp_path, {}, [("10:05", m, alta) for m in ("BTCUSDT", "ETHUSDT")],
           [("10:15", m, alta) for m in ("BTCUSDT", "ETHUSDT")], [("10:06", alta)])
    texto, codigo = registro.cruce(tmp_path)
    assert codigo == 1 and [x.split(":")[0].strip() for x in texto.splitlines() if "ALERTA: faltan 1 (" in x] == [
        "okx_eth con gran5", "okx_btc con gran5", "okx15_eth con gran15", "okx15_btc con gran15", "blitz con granblitz",
        "blitz_eth con gran5", "blitz_eth con granblitz", "btc con gran5", "btc con granblitz", "eth con granblitz"]


@pytest.mark.parametrize("carpeta,opinion,p", [
    ("okx_btc", "propia", 0.55123), ("okx_btc", "propia", 0.55128), ("okx_btc", "propia", 0.55118),
    ("blitz", "propia", 0.54841), ("blitz", "propia", 0.54836), ("btc", "p20", 0.55193), ("btc", "p20", 0.55198),
    ("eth", "e26_eth", 0.55164), ("eth", "e26_eth", 0.55159)])
def test_el_cruce_no_exige_nada_a_menos_de_un_redondeo_del_margen(tmp_path, carpeta, opinion, p):
    """Las dos carpetas guardan la probabilidad redondeada: justo en el margen, esté o no la señal, no es una alerta."""
    h, lado = ("10:05", "Up") if carpeta == "okx_btc" else ("10:04", "CALL")
    gran = {"gran5": [("10:05", "BTCUSDT", {opinion: p})]}
    if carpeta in ("blitz", "eth"):
        gran = {"granblitz": [("10:04", {opinion: p})]}
    for sueltas in ({}, {carpeta: [(h, lado, round(p, 4))]}):
        _cruce(tmp_path, sueltas, **gran)
        assert registro.cruce(tmp_path)[1] == 0


def test_el_cruce_solo_mira_dias_en_comun_y_nunca_el_resultado(tmp_path):
    assert registro.cruce(tmp_path)[1] == 2  # nada que cruzar
    _cruce(tmp_path, _OKX, _GRAN)
    antes = registro.cruce(tmp_path)
    for f in tmp_path.rglob("*.jsonl"):  # sin el campo `resultado`, el cruce sale igual
        f.write_text("".join(json.dumps({k: v for k, v in json.loads(x).items() if k != "resultado"}) + "\n"
                             for x in f.read_text(encoding="utf-8").splitlines()), encoding="utf-8")
    assert registro.cruce(tmp_path) == antes and antes[1] == 0
    _cruce(tmp_path, _OKX, [], dia="2026-11-02")
    for g in ("gran5", "gran15", "granblitz"):  # el gran bot aún no registró ese día: no se compara
        (tmp_path / g / "2026-11-02.jsonl").unlink()
    assert registro.cruce(tmp_path) == (antes[0], 0)
    (tmp_path / "eth" / "2026-11-01.jsonl").unlink()  # la última carpeta se queda sin nada que cruzar: no es un 2
    assert registro.cruce(tmp_path)[1] == 0


def test_cli_del_cruce(monkeypatch, capsys):
    from tradingbot import cli

    for codigo in (0, 1, 2):
        monkeypatch.setattr(registro, "cruce", lambda codigo=codigo: ("texto del cruce", codigo))
        assert cli.main(["registro", "cruce"]) == codigo and capsys.readouterr().out == "texto del cruce\n"

    def falla():
        raise ValueError("línea cortada\nen un archivo")

    monkeypatch.setattr(registro, "cruce", falla)  # si falla la propia revisión, 2: el 1 es «alguna señal no coincide»
    assert cli.main(["registro", "cruce"]) == 2
    salida = capsys.readouterr()
    assert salida.out == ("::error::Cruce del registro: la revisión falló (ValueError: línea cortada en un archivo).\n")
    assert "Traceback (most recent call last)" in salida.err
