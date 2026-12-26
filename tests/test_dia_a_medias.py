"""Nota común 12 de docs/01 (2026-12-26; docs/04, ítem 80): un día que las fuentes entregan a medias espera y, a los 10
días de terminar, se registra con lo que haya. Todo sin red: datos inventados y los modelos congelados de verdad."""

from __future__ import annotations

import gzip
import zipfile

import numpy as np
import pandas as pd
import pytest
import requests

from tradingbot.live import gran_bot, okx_eventos, registro
from tradingbot.live.okx_eventos import inst_id

pytestmark = pytest.mark.filterwarnings("ignore:All-NaN slice encountered:RuntimeWarning")  # los huecos a propósito

DIA = "2026-11-01"
D0 = pd.Timestamp(DIA, tz="UTC")
D1 = D0 + pd.Timedelta(days=1)
DENTRO, FUERA = D0 + pd.Timedelta(days=11, minutes=-1), D0 + pd.Timedelta(days=11)  # del plazo de 10 días
CARPETAS = ["btc", "eth", "blitz", "blitz_eth", "okx_eth", "okx_btc", "okx15_eth", "okx15_btc", "gran5", "gran15",
            "granblitz"]
OKX = {"okx_eth", "okx_btc", "okx15_eth", "okx15_btc"}
GRANES = {"gran5", "gran15", "granblitz"}
DANADO = zipfile.BadZipFile("x: el zip no trae ningún archivo (archivo cortado)")
SIN_PUBLICAR = FileNotFoundError("aún no publica el archivo")


@pytest.fixture(scope="module")
def precio():
    """Un paseo al azar de 5 días (2026-10-29 → 2026-11-02), segundo a segundo, y sus velas de 1 min."""
    rng = np.random.default_rng(12)
    t = pd.date_range("2026-10-29", "2026-11-03", freq="s", tz="UTC", inclusive="left")
    c = 100_000 + np.cumsum(rng.normal(0, 3, len(t)))
    seg = pd.DataFrame({"h": c + 1, "l": c - 1, "c": c, "v": rng.uniform(0.1, 1, len(t)), "tb": 0.05, "n": 3.0}, index=t)
    g = seg.resample("min")
    m1 = pd.DataFrame({"o": g["c"].first(), "h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last(),
                       "volume": g["v"].sum(), "trades": g["n"].sum(), "taker_buy_base": g["tb"].sum()})
    return seg, m1


class Mundo:
    """Las fuentes del registro: todas entregan el mismo precio, salvo lo que se quite o se dañe.

    `quita[(fuente, moneda)] = (inicio, minutos)`: hueco en sus datos. `falla[(fuente, moneda, día)]`: error al pedir ese
    archivo. Fuentes: "1m" y "1s" (Binance), "bybit", "gate" y "okx"."""

    def __init__(self, mp, precio, ahora=DENTRO):
        self.seg, self.m1 = precio
        self.quita, self.falla, self.pedidos, self.consultas = {}, {}, [], []
        self.lista = self.indice = None  # un error, si la lista de resultados o el índice de OKX no responden
        self.sin_oficial = set()  # contratos que la lista de OKX no trae
        self.grabador = {}
        self.ahora = ahora
        mp.setattr(registro, "utcnow", lambda: self.ahora)
        mp.setattr(registro, "download_daily", self.binance)
        mp.setattr(registro, "bybit_closes", lambda d, cache, s="BTCUSDT": self.cierres("bybit", d, s))
        mp.setattr(registro, "gate_closes", lambda d, cache, s="BTCUSDT": self.cierres("gate", d, s))
        mp.setattr(registro, "okx_closes", self.okx)
        mp.setattr(registro, "_okx_api", self.api)
        mp.setattr(registro, "night_day", lambda *_: pytest.fail("la carpeta nocturna no entra en estas pruebas"))
        mp.setattr(gran_bot, "oficiales_dentro", lambda a, b: dict(self.grabador))
        mp.setattr(gran_bot, "_MEMO", {})
        mp.setattr(okx_eventos, "costo", lambda *_: -1.0)  # todas las ventanas son señal, para ver sus resultados
        cargar = registro.load_bundle
        mp.setattr(registro, "load_bundle", lambda *a: {**cargar(*a), "ev_margin": -10.0})  # y todas las velas

    def _sin_hueco(self, df, fuente, moneda):
        if (fuente, moneda) not in self.quita:
            return df
        ini, n = self.quita[fuente, moneda]
        ini = pd.Timestamp(ini, tz="UTC")
        return df[(df.index < ini) | (df.index >= ini + pd.Timedelta(minutes=n))]

    def binance(self, intervalo, ini, fin, cache, symbol="BTCUSDT"):
        assert pd.Timestamp(fin) - pd.Timestamp(ini) == pd.Timedelta(days=1), "un archivo diario por petición"
        self.pedidos.append((intervalo, symbol, ini))
        if (intervalo, symbol, ini) in self.falla:
            raise self.falla[intervalo, symbol, ini]
        df = self.m1 if intervalo == "1m" else self.seg
        df = df[(df.index >= pd.Timestamp(ini, tz="UTC")) & (df.index < pd.Timestamp(fin, tz="UTC"))]
        return self._sin_hueco(df, intervalo, symbol)

    def cierres(self, bolsa, dia, symbol):
        self.pedidos.append((bolsa, symbol, f"{dia:%Y-%m-%d}"))
        if (bolsa, symbol, f"{dia:%Y-%m-%d}") in self.falla:
            raise self.falla[bolsa, symbol, f"{dia:%Y-%m-%d}"]
        c = self.m1["c"]
        return self._sin_hueco(c[(c.index >= dia) & (c.index < dia + pd.Timedelta(days=1))], bolsa, symbol)

    def okx(self, a, b, symbol="BTCUSDT"):
        c = self.m1["c"]
        return self._sin_hueco(c[(c.index >= a) & (c.index < b)], "okx", symbol)

    def api(self, _s, url, q):
        """La API de OKX: contratos vencidos (el alza gana siempre) y velas del índice, de 100 en 100 hacia atrás."""
        if url.endswith("/history-index-candles"):
            self.consultas.append("índice")
            if self.indice:
                raise self.indice
            hasta = pd.Timestamp(q["after"], unit="ms", tz="UTC")
            c = self.m1["c"][self.m1.index < hasta].iloc[-100:]
            return [[str(int(t.timestamp() * 1000)), "0", "0", "0", str(v), "1"] for t, v in c[::-1].items()]
        assert url.endswith("/event-contract/markets")
        self.consultas.append("lista")
        if self.lista:
            raise self.lista
        moneda, dur = q["seriesId"][:3] + "USDT", 15 if "15MIN" in q["seriesId"] else 5
        fin = pd.Timestamp(q["after"] - 1, unit="ms", tz="UTC").floor(f"{dur}min")
        vencen = [fin - pd.Timedelta(minutes=dur * i) for i in range(100)]
        return [{"instId": "", "outcome": "1", "floorStrike": "1", "settleValue": "2",
                 "expTime": str(int(v.timestamp() * 1000))} for v in vencen
                if inst_id(moneda, v - pd.Timedelta(minutes=dur), dur) not in self.sin_oficial]

    def corre(self, root, carpetas=CARPETAS):
        """El estado de cada carpeta al registrar el día, y los avisos."""
        gran_bot._MEMO.clear()  # cada corrida del registro es un proceso nuevo
        msgs = []
        return registro.run_day(DIA, root, msgs.append, sorted(carpetas)), msgs


@pytest.fixture
def mundo(monkeypatch, precio):
    return Mundo(monkeypatch, precio)


def _filas(root, carpeta):
    return registro._load(root, carpeta)


# --------------------------------------------------------------------------------------------- la regla, pieza por pieza
def test_un_dia_entero_son_1397_minutos(monkeypatch, capsys):
    """97 % de 1 440: con 1 396 espera; con 1 397 se registra, y sin ningún aviso."""
    monkeypatch.setattr(registro, "utcnow", lambda: DENTRO)
    for n in (1397, 1440):
        registro.exige_dia_entero(D0, n)
    for n in (1396, 0):
        with pytest.raises(ConnectionError) as e:  # un error de los que dejan el día pendiente
            registro.exige_dia_entero(D0, n)
        assert str(e.value) == f"solo {n} de los 1440 minutos del 2026-11-01 tienen todos sus datos"
        assert registro._pendiente(e.value)
    assert capsys.readouterr().out == ""
    monkeypatch.setattr(registro, "utcnow", lambda: FUERA)
    registro.exige_dia_entero(D0, 1397)
    registro.exige_dia_entero(D0, 1396)
    assert capsys.readouterr().out == (
        "::warning::solo 1396 de los 1440 minutos del 2026-11-01 tienen todos sus datos; pasados 10 días, se registra "
        "con lo que hay\n")


@pytest.mark.parametrize("ahora,si", [("2026-11-02 06:40", True), ("2026-11-11 23:59", True), ("2026-11-12", False),
                                      ("2026-11-16", False)])
def test_el_plazo_son_10_dias_despues_de_terminar(monkeypatch, ahora, si):
    """Con 4 días de margen antes de que la regla mecánica declare perdido el día (14)."""
    assert registro.en_plazo(D0, now=pd.Timestamp(ahora, tz="UTC")) is si
    assert registro.en_plazo(D0, now=pd.Timestamp(ahora)) is si  # sin zona se entiende UTC
    monkeypatch.setattr(registro, "utcnow", lambda: pd.Timestamp(ahora, tz="UTC").to_pydatetime())
    assert registro.en_plazo(D0) is si
    assert registro.PLAZO_DIAS == 10 < 14


@pytest.mark.parametrize("exc", [SIN_PUBLICAR, DANADO, EOFError("cortado"), gzip.BadGzipFile("Not a gzipped file"),
                                 pd.errors.EmptyDataError("sin operaciones")])
def test_con_plazo_espera_y_despues_sigue_sin_ese_archivo(monkeypatch, capsys, exc):
    def falla(*_a):
        raise exc

    monkeypatch.setattr(registro, "utcnow", lambda: DENTRO)
    assert registro.con_plazo(D0, lambda a, b: a + b, 2, 3) == 5
    with pytest.raises(type(exc)) as e:
        registro.con_plazo(D0, falla)
    assert e.value is exc and capsys.readouterr().out == ""
    # del día siguiente: si todavía no existe se sigue sin él, y si llegó dañado se espera igual
    if isinstance(exc, FileNotFoundError):
        assert registro.con_plazo(D0, falla, opcional=True) is None and capsys.readouterr().out == ""
    else:
        with pytest.raises(type(exc)):
            registro.con_plazo(D0, falla, opcional=True)
    monkeypatch.setattr(registro, "utcnow", lambda: FUERA)
    aviso = (f"::warning::{type(exc).__name__}: {exc}; pasados 10 días, el 2026-11-01 se registra sin eso\n")
    assert registro.con_plazo(D0, falla) is None and capsys.readouterr().out == aviso
    assert registro.con_plazo(D0, falla, opcional=True) is None
    assert capsys.readouterr().out == ("" if isinstance(exc, FileNotFoundError) else aviso)


@pytest.mark.parametrize("exc", [RuntimeError("HTTP 503"), requests.ConnectionError("sin red"), ValueError("código")])
def test_con_plazo_no_esconde_otros_errores(monkeypatch, exc):
    """Ni un corte de red ni un error del programa pasan por un archivo que nunca llegó, tampoco pasado el plazo."""
    def falla():
        raise exc

    for ahora in (DENTRO, FUERA):
        monkeypatch.setattr(registro, "utcnow", lambda ahora=ahora: ahora)
        for opcional in (False, True):
            with pytest.raises(type(exc)):
                registro.con_plazo(D0, falla, opcional=opcional)


def test_las_velas_de_1_min_arrancan_3_dias_antes(mundo, tmp_path):
    v = registro.velas_1m(D0, tmp_path, "ETHUSDT")
    assert mundo.pedidos == [("1m", "ETHUSDT", d) for d in ("2026-10-29", "2026-10-30", "2026-10-31", "2026-11-01")]
    assert v.index.equals(pd.date_range(D0 - pd.Timedelta(days=3), D1, freq="min", inclusive="left"))
    for d in ("2026-10-29", "2026-10-30", "2026-10-31", "2026-11-01"):
        mundo.falla = {("1m", "ETHUSDT", d): SIN_PUBLICAR}
        mundo.ahora = DENTRO
        with pytest.raises(FileNotFoundError):
            registro.velas_1m(D0, tmp_path, "ETHUSDT")
        mundo.ahora = FUERA
        if d == DIA:  # sin el archivo del propio día no hay con qué registrar, nunca
            with pytest.raises(FileNotFoundError):
                registro.velas_1m(D0, tmp_path, "ETHUSDT")
        else:
            falta = registro.velas_1m(D0, tmp_path, "ETHUSDT")
            assert len(falta) == 3 * 1440 and not (falta.index.strftime("%Y-%m-%d") == d).any()


def test_del_dia_siguiente_solo_sus_primeros_minutos(mundo, tmp_path):
    s = registro.siguiente("1s", D0, 5, tmp_path, "BTCUSDT")
    assert mundo.pedidos == [("1s", "BTCUSDT", "2026-11-02")]
    assert (s.index[0], s.index[-1], len(s)) == (D1, D1 + pd.Timedelta(minutes=5, seconds=-1), 300)
    mundo.falla = {("1s", "BTCUSDT", "2026-11-02"): SIN_PUBLICAR}
    assert registro.siguiente("1s", D0, 5, tmp_path, "BTCUSDT") is None


# ------------------------------------------------------------------------------------- de punta a punta, las 11 carpetas
def test_un_dia_sano_se_registra_entero(mundo, tmp_path, capsys):
    out, _ = mundo.corre(tmp_path)
    assert {k: out[k] for k in CARPETAS[:-1]} == {
        "btc": 1440, "eth": 1440, "blitz": 1440, "blitz_eth": 1440, "okx_eth": 288, "okx_btc": 288, "okx15_eth": 96,
        "okx15_btc": 96, "gran5": 576, "gran15": 192}
    assert isinstance(out["granblitz"], int)  # esta solo guarda las velas con señal
    assert "::" not in capsys.readouterr().out
    for c in ("okx_eth", "okx_btc", "okx15_eth", "okx15_btc", "gran5", "gran15"):
        assert set(_filas(tmp_path, c)["fuente"]) == {"oficial"}


DE_BTC, DE_ETH = {"btc", "blitz", "okx_btc", "okx15_btc"}, {"eth", "blitz_eth", "okx_eth", "okx15_eth"}


@pytest.mark.parametrize("fuente,moneda,esperan,siguen", [
    ("1s", "BTCUSDT", DE_BTC | GRANES, DE_ETH), ("1m", "ETHUSDT", DE_ETH | GRANES, DE_BTC),
    ("okx", "BTCUSDT", (DE_BTC | GRANES) - {"btc"}, {"btc"} | DE_ETH),
    ("bybit", "ETHUSDT", (DE_ETH | GRANES) - {"eth"}, {"eth"} | DE_BTC), ("okx", "SOLUSDT", GRANES, set()),
    ("1m", "XRPUSDT", {"granblitz"}, {"gran15"}), ("1s", "DOGEUSDT", {"granblitz"}, {"gran15"}),
    ("gate", "BTCUSDT", set(), {"blitz"})])  # Gate solo sirve para `resultado_iq`: tiene su propia regla
def test_un_dia_a_medias_espera_y_a_los_10_dias_se_registra(mundo, tmp_path, capsys, fuente, moneda, esperan, siguen):
    """100 minutos sin datos de una fuente (una página de OKX): espera cada carpeta que la usa, y ninguna más."""
    mundo.quita = {(fuente, moneda): ("2026-11-01 10:00", 100)}
    out, msgs = mundo.corre(tmp_path, esperan | siguen)
    assert {c for c, e in out.items() if not isinstance(e, int)} == esperan
    faltan = {out[c] for c in esperan}
    assert all(e.startswith("pendiente (solo 1") and e.endswith("minutos del 2026-11-01 tienen todos sus datos)")
               for e in faltan), faltan
    if fuente in ("okx", "bybit"):
        # el hueco, más los 45 minutos que tarda en volver la media de 60 del promedio de las tres bolsas
        assert faltan == {"pendiente (solo 1295 de los 1440 minutos del 2026-11-01 tienen todos sus datos)"}
    assert registro.inesperados({DIA: out}) == [] and not any(m.startswith("::") for m in msgs)
    assert "::" not in capsys.readouterr().out
    assert {f.parent.name for f in tmp_path.rglob(f"{DIA}.jsonl")} == siguen
    mundo.ahora = FUERA  # la fuente nunca lo completó
    out, _ = mundo.corre(tmp_path, esperan)
    assert all(isinstance(e, int) for e in out.values())
    assert capsys.readouterr().out.count("; pasados 10 días, se registra con lo que hay") == len(esperan)
    for c, n in (("okx_btc", 288), ("okx15_btc", 96), ("gran5", 576), ("gran15", 192), ("blitz", 1440), ("btc", 1440)):
        if c in esperan:
            assert 0.7 * n < out[c] < n  # con lo que hay, sin inventar lo que falta


def test_un_dia_sin_ningun_minuto_completo_tambien_espera(mundo, tmp_path, capsys):
    """Antes, el modelo recibía cero filas y salía como error inesperado, dentro y fuera del plazo."""
    ini = "2026-10-29 00:00"  # solo quedan las velas de las 23:59 y las del día siguiente
    n = int((D1 - pd.Timestamp(ini, tz="UTC")).total_seconds() / 60) - 1
    mundo.quita = {(f, m): (ini, n) for f in ("1m", "okx") for m in ("BTCUSDT", "ETHUSDT")}
    out, _ = mundo.corre(tmp_path)
    assert set(out.values()) == {"pendiente (solo 0 de los 1440 minutos del 2026-11-01 tienen todos sus datos)"}
    mundo.ahora = FUERA
    out, _ = mundo.corre(tmp_path)
    assert out == dict.fromkeys(sorted(CARPETAS), 0)
    assert capsys.readouterr().out.count("::warning::solo 0 de los 1440 minutos") == len(CARPETAS)


@pytest.mark.parametrize("faltan", [43, 44])
def test_en_cada_carpeta_decide_el_minuto_1397(mundo, tmp_path, faltan):
    """Cuenta todos los minutos del día, no solo los de su rejilla de 5 o 15: aquí el hueco quita 9 minutos de 43 o de
    44 que terminan en una marca de 5, y contando de 5 en 5 los dos casos parecerían iguales."""
    mundo.quita = {("1s", m): ("2026-11-01 10:04", faltan) for m in ("BTCUSDT", "ETHUSDT")}
    out, _ = mundo.corre(tmp_path)
    if faltan == 43:
        assert all(isinstance(e, int) for e in out.values())
        assert out["btc"] == out["eth"] == out["blitz"] == out["blitz_eth"] == 1397
    else:
        assert set(out.values()) == {
            "pendiente (solo 1396 de los 1440 minutos del 2026-11-01 tienen todos sus datos)"}


# ---------------------------------------------------------------------------------------------------- archivos vecinos
@pytest.mark.parametrize("archivo,exc,esperan,siguen", [
    (("1m", "BTCUSDT", "2026-10-31"), SIN_PUBLICAR, DE_BTC | GRANES, {"eth"}),
    (("1m", "ETHUSDT", "2026-10-29"), DANADO, DE_ETH | GRANES, {"btc"}),
    (("1m", "DOGEUSDT", "2026-10-31"), DANADO, {"gran15", "granblitz"}, {"gran5"}),  # comparten las opiniones
    (("bybit", "BTCUSDT", "2026-10-31"), DANADO, (DE_BTC | GRANES) - {"btc"}, {"btc", "blitz_eth"}),
    (("bybit", "SOLUSDT", "2026-10-31"), SIN_PUBLICAR, GRANES, set())])
def test_un_archivo_de_antes_que_no_llega_espera_pero_no_cuesta_el_dia(mundo, tmp_path, archivo, exc, esperan, siguen):
    mundo.falla = {archivo: exc}
    out, _ = mundo.corre(tmp_path, esperan | siguen)
    assert {c for c, e in out.items() if not isinstance(e, int)} == esperan
    assert all(str(exc) in out[c] and out[c].startswith("pendiente (") for c in esperan)
    mundo.ahora = FUERA
    out, _ = mundo.corre(tmp_path, esperan)
    assert all(isinstance(e, int) for e in out.values())
    if "blitz" in esperan:  # se pierde el arranque del día (4 horas sin las velas de 1 min; 47 minutos sin Bybit)
        v = pd.to_datetime(_filas(tmp_path, "blitz")["vela"])
        n = 1440 - out["blitz"]
        assert v.min() == D0 + pd.Timedelta(minutes=n) and v.max() == D1 - pd.Timedelta(minutes=1)
        assert (200 <= n <= 245) if archivo[0] == "1m" else (45 <= n <= 60)


def test_un_archivo_del_dia_siguiente_sin_publicar_no_espera(mundo, tmp_path, capsys):
    """Un registro puntual (06:40 UTC) nunca los tiene: solo cierran las últimas etiquetas."""
    mundo.falla = {(f, m, "2026-11-02"): SIN_PUBLICAR for f in ("1m", "1s", "bybit", "gate")
                   for m in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT")}
    ultima = {dur: inst_id("BTCUSDT", D1, dur) for dur in (5, 15)}  # OKX tampoco da el resultado de la última ventana
    mundo.sin_oficial = set(ultima.values())
    out, _ = mundo.corre(tmp_path)
    assert all(isinstance(e, int) for e in out.values()) and "::" not in capsys.readouterr().out
    for c, dur in (("okx_btc", 5), ("okx15_btc", 15), ("gran5", 5), ("gran15", 15)):
        f = _filas(tmp_path, c)
        assert list(f[f["resultado"].isna()]["instrumento"]) == [ultima[dur]]
    blitz = _filas(tmp_path, "blitz")
    assert list(blitz[blitz["resultado"].isna()]["vela"].str[11:16]) == ["23:57", "23:58", "23:59"]
    btc = _filas(tmp_path, "btc")
    assert list(btc[btc["resultado"].isna()]["vela"].str[11:16]) == ["23:59"]


def test_granblitz_cierra_sus_ultimos_resultados_con_el_dia_siguiente(mundo, monkeypatch, tmp_path):
    monkeypatch.setattr(gran_bot, "_combinar_con", lambda *_: 0.99)  # todas las velas son señal
    mundo.corre(tmp_path, ["granblitz"])
    f = _filas(tmp_path, "granblitz")
    t, c = pd.DatetimeIndex(pd.to_datetime(f["vela"])), mundo.m1["c"]
    assert t.equals(pd.date_range(D0, periods=1440, freq="min"))
    cambio = c.reindex(t + pd.Timedelta(minutes=3)).to_numpy() - c.reindex(t).to_numpy()
    assert list(f["resultado"]) == list(np.sign(cambio))
    (tmp_path / "granblitz" / f"{DIA}.jsonl").unlink()
    mundo.falla = {("1m", "BTCUSDT", "2026-11-02"): SIN_PUBLICAR}
    mundo.corre(tmp_path, ["granblitz"])
    g = _filas(tmp_path, "granblitz")
    assert list(g[g["resultado"].isna()]["vela"].str[11:16]) == ["23:57", "23:58", "23:59"]
    assert list(g["resultado"][:-3]) == list(f["resultado"][:-3])


@pytest.mark.parametrize("archivo,esperan,siguen", [
    (("1s", "BTCUSDT", "2026-11-02"), {"btc", "blitz"}, {"okx_btc", "gran5"}),
    (("1m", "BTCUSDT", "2026-11-02"), {"blitz", "granblitz"}, {"btc", "okx_btc"}),
    (("bybit", "ETHUSDT", "2026-11-02"), {"blitz_eth"} | GRANES, {"okx_eth"}),
    (("gate", "BTCUSDT", "2026-11-02"), set(), {"blitz"})])
def test_un_archivo_del_dia_siguiente_danado_si_espera(mundo, tmp_path, archivo, esperan, siguen):
    mundo.falla = {archivo: DANADO}
    out, _ = mundo.corre(tmp_path, esperan | siguen)
    assert {c for c, e in out.items() if not isinstance(e, int)} == esperan
    mundo.ahora = FUERA
    out, _ = mundo.corre(tmp_path, esperan)
    assert all(isinstance(e, int) for e in out.values())


# -------------------------------------------------------------------------------------------- resultado oficial de OKX
def test_si_la_lista_de_okx_falla_el_dia_espera_y_despues_usa_la_reconstruida(mundo, tmp_path, capsys):
    """Antes se escribía enseguida con la etiqueta reconstruida, aunque OKX guarda los resultados 35 días."""
    mundo.lista = RuntimeError("OKX no respondió bien: 50001 Service temporarily unavailable")
    out, _ = mundo.corre(tmp_path)
    usan = OKX | {"gran5", "gran15"}
    assert {c for c, e in out.items() if not isinstance(e, int)} == usan
    assert {out[c] for c in usan} == {f"pendiente ({mundo.lista})"} and "índice" not in mundo.consultas
    mundo.ahora = FUERA
    capsys.readouterr()
    out, _ = mundo.corre(tmp_path)
    assert all(isinstance(out[c], int) for c in usan)
    assert capsys.readouterr().out.count("incompletos: OKX no respondió bien: 50001") == 4 + 2 * 2
    for c in usan:
        f = _filas(tmp_path, c)
        assert set(f["fuente"].dropna()) == {"reconstruido"}
        # la última ventana vence al día siguiente y su partida es el cierre de las 23:59: también se reconstruye
        assert f["resultado"].notna().mean() > 0.98


@pytest.mark.parametrize("dur,carpeta", [(5, "okx_eth"), (15, "okx15_eth"), (5, "gran5"), (15, "gran15")])
def test_si_el_indice_falla_espera_solo_cuando_hace_falta(mundo, tmp_path, capsys, dur, carpeta):
    mundo.indice = RuntimeError("OKX no respondió bien: 50011 Too Many Requests")
    out, _ = mundo.corre(tmp_path, [carpeta])
    assert isinstance(out[carpeta], int) and "índice" not in mundo.consultas  # con todos los oficiales no se pide
    (tmp_path / carpeta / f"{DIA}.jsonl").unlink()
    falta = inst_id("ETHUSDT", D0 + pd.Timedelta(hours=12), dur)
    mundo.sin_oficial = {falta}
    out, _ = mundo.corre(tmp_path, [carpeta])
    assert out[carpeta] == f"pendiente ({mundo.indice})"
    mundo.ahora = FUERA
    capsys.readouterr()
    out, _ = mundo.corre(tmp_path, [carpeta])
    assert "50011 Too Many Requests; pasados 10 días, el 2026-11-01 se registra sin eso" in capsys.readouterr().out
    f = _filas(tmp_path, carpeta)
    assert len(f) == out[carpeta] and list(f[f["resultado"].isna()]["instrumento"]) == [falta]
    assert set(f[f["resultado"].notna()]["fuente"]) == {"oficial"}


def test_sin_senales_no_hace_falta_la_lista_de_okx(mundo, monkeypatch, tmp_path):
    monkeypatch.setattr(okx_eventos, "costo", lambda *_: 2.0)
    mundo.lista = RuntimeError("OKX no respondió bien: 50001 x")
    out, _ = mundo.corre(tmp_path, OKX)
    assert out == dict.fromkeys(sorted(OKX), 0) and mundo.consultas == []


@pytest.mark.parametrize("dur,carpeta", [(5, "gran5"), (15, "gran15")])
def test_el_gran_bot_usa_primero_lo_que_guardo_el_grabador(mundo, tmp_path, dur, carpeta):
    """Con todos los resultados del grabador no se consulta a OKX, así que su lista no puede frenar el día; si falta
    alguno se pide, y lo del grabador manda."""
    ventanas = pd.date_range(D0 + pd.Timedelta(minutes=dur), D1, freq=f"{dur}min")
    todos = {inst_id(m, v, dur): (-1, "oficial") for m in ("ETHUSDT", "BTCUSDT") for v in ventanas}
    mundo.lista = RuntimeError("OKX no respondió bien: 50001 x")
    mundo.grabador = dict(todos)
    out, _ = mundo.corre(tmp_path, [carpeta])
    assert out[carpeta] == 2 * len(ventanas) and mundo.consultas == []
    assert set(_filas(tmp_path, carpeta)["resultado"]) == {-1}
    (tmp_path / carpeta / f"{DIA}.jsonl").unlink()
    falta = inst_id("BTCUSDT", ventanas[-1], dur)  # la última, que vence al día siguiente
    del mundo.grabador[falta]
    out, _ = mundo.corre(tmp_path, [carpeta])
    assert out[carpeta] == f"pendiente ({mundo.lista})"
    mundo.lista = None
    mundo.corre(tmp_path, [carpeta])
    f = _filas(tmp_path, carpeta)
    assert set(mundo.consultas) == {"lista"} and set(f["fuente"]) == {"oficial"}
    assert list(f[f["resultado"] == 1]["instrumento"]) == [falta]  # el servidor inventado dice «alza» siempre


@pytest.mark.parametrize("exc", [requests.ConnectionError("sin red"), requests.ReadTimeout("20 s"),
                                 requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0)])
def test_un_corte_de_red_con_okx_se_reintenta(monkeypatch, exc):
    """Un solo corte (o una página de error en vez de JSON) dejaba el día pendiente hasta la corrida siguiente."""
    pausas, respuestas = [], [exc, {"msg": "sin code", "data": []}, {"code": "0", "data": [["1"]]}]

    class Sesion:
        def get(self, url, params=None, timeout=None):
            r = respuestas.pop(0) if respuestas else exc
            if isinstance(r, Exception):
                raise r
            return type("R", (), {"json": lambda _s: r})()

    monkeypatch.setattr(registro.time, "sleep", pausas.append)
    assert registro._okx_api(Sesion(), "u", {}) == [["1"]] and pausas == [2, 4]
    pausas.clear()
    with pytest.raises(RuntimeError) as e:
        registro._okx_api(Sesion(), "u", {})
    assert str(e.value) == f"OKX no respondió bien: {registro._linea(exc)}" and pausas == [2, 4, 6, 8, 10, 12]
