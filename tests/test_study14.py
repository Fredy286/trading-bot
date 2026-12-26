"""Evaluador de la confirmación del Estudio 14 con datos sintéticos (nunca descarga de Binance de verdad)."""

import io
import json
import struct
import zipfile
import zlib

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.data.http import NotFound
from tradingbot.research import study12 as s12
from tradingbot.research import study14 as s14
from tradingbot.research.contracts import BinaryContract
from tradingbot.research.features import FEATURES
from tradingbot.research.metrics import wilson
from tradingbot.research.sin_evaluar import SinEvaluar

DESPUES = pd.Timestamp("2027-01-20 15:00", tz="UTC")
C85 = BinaryContract(0.85, "refund")
P_BORDE = 1.02 / 1.85  # EV = 0,02 exacto con q = 0
UNI = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT")


def _prohibido(*_a, **_k):
    raise AssertionError("no debía cargar datos")


# ------------------------------------------------------------------ constantes y puerta ------------------------------

def test_constantes_del_pre_registro_y_de_la_nota():
    assert s14.UNIVERSE == UNI
    assert s14.ENT_INICIO == pd.Timestamp("2025-10-26", tz="UTC")
    assert s14.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s14.FIN == pd.Timestamp("2027-01-18", tz="UTC")
    assert s14.PUERTA == pd.Timestamp("2027-01-19", tz="UTC")
    assert (s14.CALIB_FRAC, s14.N_BOOT, s14.SEMILLA, s14.NIVEL) == (0.2, 10_000, 14, 0.95)
    assert (s14.HORIZON, s14.ENTRY_DELAY, s14.LAT_S, s14.PLAZO_DIAS) == (1, 1, 10, 14)
    assert s14.MESES_1M[0] == "2025-09" and s14.MESES_1M[-1] == "2026-12" and len(s14.MESES_1M) == 16
    assert s14.DIAS_1M[0] == "2027-01-01" and s14.DIAS_1M[-1] == "2027-01-18" and len(s14.DIAS_1M) == 18
    assert s14.MESES_1S == ["2026-11", "2026-12"]
    assert s14.DIAS_1S[:6] == [f"2026-10-{d}" for d in range(26, 32)] and s14.DIAS_1S[-1] == "2027-01-18"
    assert s14.SALIDA.as_posix() == "results/estudio14/confirmacion.json"
    assert int((s14.FIN - s14.INICIO) / pd.Timedelta(days=1)) == 84


def test_puerta_antes_de_la_fecha_sin_cargar(tmp_path):
    with pytest.raises(SystemExit) as e:
        s14.run(tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), cargar=_prohibido,
                cargar_seg=_prohibido)
    assert not isinstance(e.value, SinEvaluar) and e.value.code != 3
    assert not (tmp_path / "c.json").exists()


def test_segunda_corrida_no_carga_ni_muestra_resultados(tmp_path):
    (tmp_path / "c.json").write_text('{"veredicto": "X"}')
    msgs = []
    assert s14.run(tmp_path / "c.json", hoy=DESPUES, cargar=_prohibido, cargar_seg=_prohibido,
                   log=msgs.append) is None
    assert len(msgs) == 1 and "X" not in msgs[0]


def test_ahora_es_el_reloj_real_en_utc():
    a = s14.ahora()
    assert str(a.tz) == "UTC" and abs(a - pd.Timestamp.now(tz="UTC")) < pd.Timedelta(minutes=1)


# ------------------------------------------------------------------ política y selector ------------------------------

def _dec(dirs, p, q=0.0, inicio="2026-11-02", dir10=None):
    t = pd.date_range(inicio, periods=len(dirs), freq="min", tz="UTC")
    d = pd.DataFrame({"dir": np.asarray(dirs, float), "q_hat": q, "p": p}, index=t)
    if dir10 is not None:
        d["dir10"] = np.asarray(dir10, float)
    return d


def _vacio(inicio="2026-11-02", n=1):
    return _dec([1] * n, 0.5, inicio=inicio)  # p = 0,5 → EV estimado −0,075: nunca candidata


def _per(**monedas):
    per = {s: _vacio() for s in UNI}
    per.update({k + "USDT": v for k, v in monedas.items()})
    return per


def test_politica_lado_y_ev_estimado():
    d = s14.politica(_dec([1, 1, 1], [0.7, 0.3, 0.5], q=[0.0, 0.5, 0.0]), C85)
    assert list(d["lado"]) == [1, -1, 1]  # p = 0,5 → sube (p ≥ 0,5)
    np.testing.assert_allclose(d["ev_est"], [0.7 * 0.85 - 0.3, 0.5 * (0.7 * 0.85 - 0.3), 0.5 * 0.85 - 0.5])


def test_selector_elige_mayor_ev_empate_primera_y_borde_del_margen():
    t0 = "2026-11-02 10:00"
    per = _per(BTC=_dec([1, 1, -1, 1], [0.60, 0.60, P_BORDE - 1e-9, 0.5], inicio=t0),
               XRP=_dec([-1, 1, 1, 1], [0.30, 0.60, 0.5, P_BORDE + 1e-12], inicio=t0),
               ETH=_dec([1, 1, 1, 1], [0.65, 0.5, P_BORDE - 1e-9, 0.5], inicio=t0))
    pol = {s: s14.politica(d, C85) for s, d in per.items()}
    sel = s14.seleccionar(pol, 0.02)
    m = pd.date_range(t0, periods=4, freq="min", tz="UTC")
    # 10:00 → XRP (p 0,30 bajista: p_lado 0,70 > 0,65 > 0,60); 10:01 → empate BTC/XRP → BTC (primera); 10:02 nadie;
    # 10:03 → XRP justo sobre el borde.
    assert list(sel.index) == [m[0], m[1], m[3]]
    assert list(sel["moneda"]) == ["XRPUSDT", "BTCUSDT", "XRPUSDT"]
    assert list(sel["lado"]) == [-1, 1, 1] and list(sel["dir"]) == [-1, 1, 1]


def test_margen_exacto_cuenta_como_candidata():
    d = s14.politica(_dec([1], 0.6), C85)
    d["ev_est"] = 0.02
    sel = s14.seleccionar({**{s: s14.politica(_vacio(), C85) for s in UNI}, "SOLUSDT": d}, 0.02)
    assert list(sel["moneda"]) == ["SOLUSDT"]


def test_selector_con_minutos_distintos_por_moneda():
    per = _per(BTC=_dec([1], 0.7, inicio="2026-11-02 10:00"), DOGE=_dec([-1], 0.2, inicio="2026-11-02 10:01"))
    sel = s14.seleccionar({s: s14.politica(d, C85) for s, d in per.items()}, 0.02)
    assert list(sel["moneda"]) == ["BTCUSDT", "DOGEUSDT"] and list(sel["lado"]) == [1, -1]


def test_selector_sin_candidatas_queda_vacio():
    sel = s14.seleccionar({s: s14.politica(d, C85) for s, d in _per().items()}, 0.02)
    assert len(sel) == 0
    r = s14.evaluar(_per(), C85, 0.02, n_boot=50)
    assert r["H14a"]["selector"]["operaciones"] == 0 and not r["H14a"]["pasa"] and not r["H14b"]["pasa"]


# ------------------------------------------------------------------ estadísticas y criterios --------------------------

def test_estadisticas_empate_y_ev_total_por_dia_del_estudio_13():
    t = pd.DatetimeIndex(["2026-11-02 10:00", "2026-11-02 11:00", "2026-11-04 10:00", "2026-11-04 12:00"], tz="UTC")
    s = s14.estadisticas(np.array([1, 0, -1, 1]), np.array([1, 1, 1, -1]), t, C85, 50, 84)
    assert (s["operaciones"], s["sin_empate"], s["aciertos"]) == (4, 3, 1)
    assert s["ev"] == pytest.approx((0.85 - 2) / 4)
    assert s["dias_con_operaciones"] == 2
    assert s["ev_total_por_dia"] == pytest.approx((0.85 - 2) / 2)  # días con operaciones, como study13._stats
    assert s["ev_total_por_dia_periodo"] == pytest.approx((0.85 - 2) / 84)
    assert s["operaciones_por_dia"] == pytest.approx(2.0)


@pytest.mark.parametrize("k,pasa", [(572, True), (571, False)])
def test_c1_wilson_borde_calculado_a_mano(k, pasa):
    # n = 1 000: Wilson(572) = 0,54111 > 0,540541 > Wilson(571) = 0,54011
    assert (wilson(572, 1000)[0] > 1 / 1.85) and not (wilson(571, 1000)[0] > 1 / 1.85)
    dirs = np.r_[np.ones(k), -np.ones(1000 - k), np.zeros(5)]
    t = pd.date_range("2026-11-02", periods=len(dirs), freq="min", tz="UTC")
    s = s14.estadisticas(dirs, np.ones(len(dirs)), t, C85, 50, 84)
    assert s14._criterios_comunes(s, C85)["c1_wilson_mayor_equilibrio"] is pasa


def test_c1_y_c2_con_solo_empates_o_sin_operaciones_no_se_cumplen():
    t = pd.date_range("2026-11-02", periods=3, freq="min", tz="UTC")
    s = s14.estadisticas(np.zeros(3), np.ones(3), t, C85, 50, 84)
    c = s14._criterios_comunes(s, C85)
    assert s["operaciones"] == 3 and not any(c.values())
    s = s14.estadisticas(np.zeros(0), np.zeros(0), t[:0], C85, 50, 84)
    assert s["operaciones"] == 0 and not any(s14._criterios_comunes(s, C85).values())
    assert s["ev_total_por_dia"] == 0.0 and s["ev_total_por_dia_periodo"] == 0.0


class _Espia:
    def __init__(self, lo):
        self.lo, self.llamadas = lo, []

    def __call__(self, values, blocks, n_boot=1000, seed=12345, level=0.95):
        self.llamadas.append({"values": np.asarray(values), "blocks": np.asarray(blocks), "n_boot": n_boot,
                              "seed": seed, "level": level})
        return {"mean": float(np.mean(values)), "lo": self.lo, "hi": 1.0, "p_le_0": 0.5}


@pytest.mark.parametrize("lo,c2", [(1e-12, True), (0.0, False), (-1e-12, False)])
def test_c2_estricto_y_parametros_del_remuestreo_semanal(monkeypatch, lo, c2):
    esp = _Espia(lo)
    monkeypatch.setattr(s14, "block_bootstrap_mean", esp)
    t = pd.DatetimeIndex(["2026-11-01 23:59", "2026-11-02 00:00", "2027-01-03 12:00", "2027-01-04 00:00"], tz="UTC")
    s = s14.estadisticas(np.array([1, 0, -1, 1]), np.array([1, 1, 1, 1]), t, C85, s14.N_BOOT, 84)
    a = esp.llamadas[0]
    assert (a["n_boot"], a["seed"], a["level"]) == (10_000, 14, 0.95)
    assert list(a["blocks"]) == ["2026-44", "2026-45", "2026-53", "2027-01"]  # semana ISO; domingo → lunes cambia
    np.testing.assert_allclose(a["values"], [0.85, 0.0, -1.0, 0.85])  # el empate entra como 0
    assert s14._criterios_comunes(s, C85)["c2_cuantil_2_5_ev_mayor_0"] is c2


def test_nivel_095_es_el_cuantil_2_5_por_ciento():
    from tradingbot.research.metrics import block_bootstrap_mean

    rng = np.random.default_rng(0)
    v = rng.normal(0.0001, 0.01, 1200)
    b = np.repeat(np.arange(12), 100)
    r = block_bootstrap_mean(v, b, n_boot=4000, seed=14, level=0.95)
    sums = np.bincount(b, weights=v)
    idx = np.random.default_rng(14).integers(0, 12, size=(4000, 12))
    bs = sums[idx].sum(axis=1) / 1200
    assert r["lo"] == pytest.approx(np.quantile(bs, 0.025))


def _fuerte(n=1000, k=700, inicio="2026-11-02", p=0.7):
    dirs = np.r_[np.ones(k), -np.ones(n - k)]
    return _dec(dirs, p, inicio=inicio)


def test_c3_igual_pasa_y_dias_con_operaciones():
    # BTC y XRP en los mismos minutos y resultados: el selector toma BTC (empate → primera): EV por día idéntico.
    r = s14.evaluar(_per(BTC=_fuerte(), XRP=_fuerte()), C85, 0.02, n_boot=50)
    a = r["H14a"]
    assert a["selector"]["ev_total_por_dia"] == pytest.approx(a["btc_sola"]["ev_total_por_dia"])
    assert a["criterios"]["c3_ev_total_por_dia_no_menor_que_btc"]
    assert r["informativo"]["elecciones_por_moneda"] == {"BTCUSDT": 1000}


def test_c3_un_dia_extra_con_ganancia_menor_que_la_media_falla():
    # BTC: 1 día, +0,85·3 − 1 = 1,55. Selector: ese día igual + otro día de XRP con +0,85 → total 2,40 en 2 días =
    # 1,20 < 1,55: falla con la definición del Estudio 13 aunque con 84 días pasaría (2,40/84 > 1,55/84).
    btc = _dec([1, 1, 1, -1], 0.7, inicio="2026-11-02 10:00")
    xrp = _dec([1], 0.7, inicio="2026-11-03 10:00")
    r = s14.evaluar(_per(BTC=btc, XRP=xrp), C85, 0.02, n_boot=50)
    a = r["H14a"]
    assert a["btc_sola"]["ev_total_por_dia"] == pytest.approx(1.55)
    assert a["selector"]["ev_total_por_dia"] == pytest.approx(1.20)
    assert not a["criterios"]["c3_ev_total_por_dia_no_menor_que_btc"] and not a["pasa"]
    i = r["informativo"]["ev_total_por_dia_periodo"]
    assert i["selector"] > i["btc_sola"] and i["dias_periodo"] == 84


def test_c3_btc_sin_operaciones_cuenta_como_cero():
    r = s14.evaluar(_per(XRP=_dec([1, -1, -1], 0.7)), C85, 0.02, n_boot=50)
    a = r["H14a"]
    assert a["btc_sola"]["operaciones"] == 0 and a["btc_sola"]["ev_total_por_dia"] == 0.0
    assert not a["criterios"]["c3_ev_total_por_dia_no_menor_que_btc"]  # selector −1,15 < 0
    r = s14.evaluar(_per(XRP=_dec([1, 1, -1], 0.7)), C85, 0.02, n_boot=50)
    assert r["H14a"]["criterios"]["c3_ev_total_por_dia_no_menor_que_btc"]


def _con_lo(monkeypatch, lo):
    monkeypatch.setattr(s14, "block_bootstrap_mean", _Espia(lo))


@pytest.mark.parametrize("falla", [None, "c1", "c2", "c3"])
def test_h14a_exige_los_tres_criterios(monkeypatch, falla):
    _con_lo(monkeypatch, -1.0 if falla == "c2" else 1.0)
    k = 560 if falla == "c1" else 700  # 56 % de 1 000: Wilson < 54,05 %
    btc = _fuerte(k=k)
    xrp = _fuerte(k=k, inicio="2026-11-09")
    if falla == "c3":  # BTC gana mucho en sus días; el selector añade días de XRP casi en equilibrio
        btc = _fuerte(k=900)
        xrp = _fuerte(k=560, inicio="2026-11-09", n=1000)
    r = s14.evaluar(_per(BTC=btc, XRP=xrp), C85, 0.02, n_boot=50)
    a = r["H14a"]
    assert [n for n, v in a["criterios"].items() if not v] == ([] if falla is None else
                                                               [{"c1": "c1_wilson_mayor_equilibrio",
                                                                 "c2": "c2_cuantil_2_5_ev_mayor_0",
                                                                 "c3": "c3_ev_total_por_dia_no_menor_que_btc"}[falla]])
    assert a["pasa"] is (falla is None) and s14.veredicto(a) == ("APRUEBA" if falla is None else "NO APRUEBA")


@pytest.mark.parametrize("falla", [None, "c1", "c2"])
def test_h14b_xrp_exige_los_dos_y_no_mira_btc(monkeypatch, falla):
    _con_lo(monkeypatch, -1.0 if falla == "c2" else 1.0)
    xrp = _fuerte(k=560 if falla == "c1" else 700)
    r = s14.evaluar(_per(BTC=_fuerte(k=900, inicio="2026-11-20"), XRP=xrp), C85, 0.02, n_boot=50)
    b = r["H14b"]
    assert b["xrp_sola"]["operaciones"] == 1000 and set(b["criterios"]) == {"c1_wilson_mayor_equilibrio",
                                                                             "c2_cuantil_2_5_ev_mayor_0"}
    assert b["pasa"] is (falla is None) and s14.veredicto(b) == ("APRUEBA" if falla is None else "NO APRUEBA")


def test_xrp_sola_solo_con_ev_estimado_sobre_el_margen():
    xrp = _dec([1, 1, -1], [0.7, P_BORDE - 1e-9, 0.2])
    r = s14.evaluar(_per(XRP=xrp), C85, 0.02, n_boot=50)
    s = r["H14b"]["xrp_sola"]
    assert (s["operaciones"], s["aciertos"]) == (2, 2)
    assert s14.evaluar(_per(XRP=xrp), C85, 0.5, n_boot=50)["H14b"]["xrp_sola"]["operaciones"] == 0


def test_tasa_de_empates_q_entra_en_el_ev_estimado():
    # p = 0,6 da EV 0,11 con q = 0; con q = 0,85 da 0,15·0,11 = 0,0165 < 0,02: no opera
    r = s14.evaluar(_per(XRP=_dec([1, 1], 0.6, q=0.85)), C85, 0.02, n_boot=50)
    assert r["H14b"]["xrp_sola"]["operaciones"] == 0


def test_informativo_tipo_de_dia_clic_10s_y_monedas_sin_1s():
    t = pd.DatetimeIndex(["2026-11-06 10:00", "2026-11-07 10:00", "2026-11-08 10:00", "2026-11-09 10:00"], tz="UTC")
    xrp = pd.DataFrame({"dir": [1.0, 1, -1, -1], "q_hat": 0.0, "p": 0.7, "dir10": [1.0, np.nan, -1, 1]}, index=t)
    r = s14.evaluar(_per(XRP=xrp), C85, 0.02, n_boot=50)
    i = r["informativo"]
    assert i["por_tipo_de_dia"]["xrp_sola"]["entre_semana"]["operaciones"] == 2
    assert i["por_tipo_de_dia"]["xrp_sola"]["fin_de_semana"]["aciertos"] == 1
    assert i["por_tipo_de_dia"]["selector"]["fin_de_semana"]["operaciones"] == 2
    c = i["clic_10s"]["xrp_sola"]
    assert c["decisiones_con_precio"] == 3 and c["aciertos"] == 2 and c["operaciones"] == 3
    assert i["clic_10s"]["selector"]["aciertos"] == 2
    r = s14.evaluar(_per(XRP=xrp), C85, 0.02, n_boot=50, sin_1s=("XRPUSDT",))
    assert "no disponible" in r["informativo"]["clic_10s"]["xrp_sola"]
    assert "XRPUSDT" in r["informativo"]["clic_10s"]["selector"]
    r = s14.evaluar(_per(XRP=xrp), C85, 0.02, n_boot=50, sin_1s=("SOLUSDT",))  # no elegida: el selector se informa
    assert isinstance(r["informativo"]["clic_10s"]["selector"], dict)


# ------------------------------------------------------------------ descargas ----------------------------------------

def _falla_en(periodo, exc, simbolo=None):
    def f(_s, s, intervalo, p, cache):
        if p == periodo and (simbolo is None or s == simbolo):
            raise exc
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([t]))
    return f


def test_1m_pide_las_7_monedas_en_todos_los_periodos(monkeypatch):
    pedidos = []

    def f(_s, simbolo, intervalo, p, cache):
        pedidos.append((simbolo, intervalo, p))
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([t]))

    monkeypatch.setattr(s14, "_archivo", f)
    out = s14.cargar_1m(DESPUES, session=object())
    assert tuple(out) == UNI and len(pedidos) == 7 * (16 + 18) and all(i == "1m" for _, i, _ in pedidos)


def test_1m_sin_publicar_espera_14_dias_y_luego_error(monkeypatch):
    monkeypatch.setattr(s14, "_archivo", _falla_en("2027-01-18", NotFound("x"), "ADAUSDT"))
    with pytest.raises(SinEvaluar):
        s14.cargar_1m(pd.Timestamp("2027-02-01 23:59", tz="UTC"), session=object())
    with pytest.raises(SystemExit) as e:
        s14.cargar_1m(pd.Timestamp("2027-02-02", tz="UTC"), session=object())
    assert not isinstance(e.value, SinEvaluar)


@pytest.mark.parametrize("exc", [RuntimeError("HTTP 503"), ConnectionError("x"), OSError("x")])
def test_fallo_de_red_espera_con_3(monkeypatch, exc):
    for e_ in (exc, zipfile.BadZipFile("x")):
        monkeypatch.setattr(s14, "_archivo", _falla_en("2026-03", e_))
        with pytest.raises(SinEvaluar) as e:
            s14.cargar_1m(DESPUES, session=object())
        assert e.value.code == 3
        monkeypatch.setattr(s14, "_archivo", _falla_en("2026-12", e_))
        with pytest.raises(SinEvaluar):
            s14.cargar_1s("XRPUSDT", session=object())


def test_1s_sin_publicar_es_no_disponible(monkeypatch):
    monkeypatch.setattr(s14, "_archivo", _falla_en("2027-01-05", NotFound("x")))
    assert s14.cargar_1s("SOLUSDT", session=object()) is None


# ------------------------------------------------------------------ tabla, entrenamiento y corrida completa -----------

def _klines(inicio, fin, seed, ar=0.0):
    """Velas de 1 min con el formato de `_read_klines`; `ar` > 0 da inercia (el modelo puede aprenderla)."""
    idx = pd.date_range(inicio, fin, freq="min", tz="UTC", inclusive="left")
    rng = np.random.default_rng(seed)
    e = rng.normal(0, 5e-4, len(idx))
    r = np.empty_like(e)
    r[0] = e[0]
    for i in range(1, len(e)):
        r[i] = ar * r[i - 1] + e[i]
    r[rng.random(len(r)) < 0.1] = 0.0  # ~10 % de minutos planos: empates en la etiqueta
    o = 50_000 * np.exp(np.cumsum(r))
    c = np.r_[o[1:], o[-1]]
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) + 1, "l": np.minimum(o, c) - 1, "c": c, "volume": 10.0,
                         "trades": 5.0, "taker_buy_base": 5.0}, index=idx)


@pytest.fixture()
def corta(monkeypatch):
    """Ventanas pequeñas: 5 días de entrenamiento y 2 de decisiones; XRP con inercia, el resto al azar."""
    monkeypatch.setattr(s14, "ENT_INICIO", pd.Timestamp("2026-10-21", tz="UTC"))
    monkeypatch.setattr(s14, "INICIO", pd.Timestamp("2026-10-26", tz="UTC"))
    monkeypatch.setattr(s14, "FIN", pd.Timestamp("2026-10-28", tz="UTC"))
    return {s: _klines("2026-10-20", "2026-10-28 00:05", 20 + i, ar=0.5 if s == "XRPUSDT" else 0.0)
            for i, s in enumerate(UNI)}


def _seg(raw):
    """Velas de 1 s planas dentro de cada minuto (precio = cierre del minuto), para lo informativo."""
    b = raw[raw.index >= pd.Timestamp("2026-10-25 23:00", tz="UTC")]
    g = pd.date_range(b.index[0], b.index[-1] + pd.Timedelta(seconds=59), freq="s", tz="UTC")
    return pd.DataFrame({"c": b["c"].reindex(g.floor("min")).to_numpy()}, index=g)


def test_tabla_tic_de_cada_moneda_y_q_hat_causal(corta):
    from tradingbot.research.labels import make_labels
    from tradingbot.research.study3 import spot_bars

    for s, tick in (("XRPUSDT", 0.0001), ("BTCUSDT", 0.01), ("DOGEUSDT", 1e-5)):
        t = s14.tabla(corta[s], s)
        lab = make_labels(spot_bars(corta[s]), 1, 1, tick)
        np.testing.assert_array_equal(t["dir"].to_numpy(), lab["dir"].to_numpy())
        assert t["label_end"].equals(lab["label_end"])
    raw = corta["BTCUSDT"].copy()
    raw.loc[raw.index[1000], "o"] = raw["c"].iloc[1000] - 0.002  # 0,002 < medio tic 0,005: empate; con 0,0001, no
    assert s14.tabla(raw, "BTCUSDT")["dir"].iloc[999] == 0 and s14.tabla(raw, "XRPUSDT")["dir"].iloc[999] != 0
    t = s14.tabla(corta["BTCUSDT"], "BTCUSDT")
    tie = (t["dir"] == 0).astype(float).where(t["dir"].notna())
    for i in (3000, 5000, 7001):
        assert t["q_hat"].iloc[i] == pytest.approx(tie.iloc[i - 2 - 1439:i - 1].mean())
    assert np.isnan(t["q_hat"].iloc[200]) and not np.isnan(t["q_hat"].iloc[202])
    assert list(t.columns[:len(FEATURES)]) == FEATURES


def test_entrenar_purga_columnas_y_ventana(monkeypatch, corta):
    vistos = []
    real = s14.fit_predict_proba

    def espia(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        vistos.append({"fit": X_fit.index, "cal": X_list[0].index, "ev": X_list[1].index, "cols": list(features),
                       "seed": seed, "max_rows": max_rows, "name": name})
        return real(name, X_fit, y_fit, X_list, seed=seed, max_rows=max_rows, features=features)

    monkeypatch.setattr(s14, "fit_predict_proba", espia)
    cfg = s14.load_config("config/research.toml")
    ent = pd.Timestamp("2026-10-21 06:00", tz="UTC")  # 06:00 + 0,8·(5 días − 6 h) = 25 01:12 → al día: 25 00:00
    tab = s14.tabla(corta["XRPUSDT"], "XRPUSDT")
    d = s14.entrenar(tab, cfg, ent, s14.INICIO, s14.FIN, "XRPUSDT", log=lambda *_: None)
    (v,) = vistos
    assert v["cols"] == FEATURES and (v["name"], v["seed"], v["max_rows"]) == (
        "gbm", cfg["execution"]["seed"], cfg["study"]["max_fit_rows"])
    cal_ini = pd.Timestamp("2026-10-25", tz="UTC")
    assert d.attrs["filas"]["calibracion_desde"] == str(cal_ini)
    assert (tab.loc[v["fit"], "dir"] != 0).all() and (tab.loc[v["cal"], "dir"] != 0).all()
    assert (tab.loc[v["ev"], "dir"] == 0).any()  # las decisiones sí incluyen empates
    assert v["fit"].min() == ent and v["fit"].max() + pd.Timedelta(minutes=2) <= cal_ini
    assert v["cal"].min() >= cal_ini and v["cal"].max() + pd.Timedelta(minutes=2) <= s14.INICIO
    assert v["ev"].min() == s14.INICIO and v["ev"].max() == s14.FIN - pd.Timedelta(minutes=1)
    assert d.index.equals(v["ev"]) and {"p", "dir", "q_hat"} <= set(d.columns) and d["q_hat"].notna().all()


def test_minuto_sin_vela_siguiente_no_es_decision_y_se_cuenta(corta):
    raw = corta["SOLUSDT"].drop(pd.Timestamp("2026-10-26 12:01", tz="UTC"))
    t = s14.tabla(raw, "SOLUSDT")
    m = s14.mascara_decisiones(t, s14.INICIO, s14.FIN)
    assert not m[t.index.get_loc(pd.Timestamp("2026-10-26 12:00", tz="UTC"))]
    assert s14.sin_etiqueta(t, s14.INICIO, s14.FIN) >= 1


def test_corrida_completa_xrp_con_inercia_aprueba_y_al_azar_no(tmp_path, corta):
    pedidas = []

    def seg(s):
        pedidas.append(s)
        return _seg(corta[s])

    rep = s14.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=seg, n_boot=300,
                  log=lambda *_: None)
    assert pedidas == list(UNI) and (tmp_path / "c.json").exists()
    assert rep["veredicto"]["H14b"] == "APRUEBA", rep["H14b"]
    assert rep["informativo"]["elecciones_por_moneda"].get("XRPUSDT", 0) > 0
    assert rep["informativo"]["clic_10s"]["xrp_sola"]["decisiones_con_precio"] > 0
    assert rep["entrenamiento"]["filas"]["XRPUSDT"]["decisiones"] == 2 * 1440
    azar = {s: _klines("2026-10-20", "2026-10-28 00:05", 40 + i) for i, s in enumerate(UNI)}
    rep = s14.run(tmp_path / "d.json", hoy=DESPUES, cargar=lambda hoy: azar, cargar_seg=lambda s: None, n_boot=300,
                  log=lambda *_: None)
    assert rep["veredicto"] == {"H14a": "NO APRUEBA", "H14b": "NO APRUEBA"}
    assert rep["informativo"]["clic_10s"]["monedas_sin_1s"] == list(UNI)


def test_run_usa_pago_empate_y_margen_de_la_configuracion(tmp_path, monkeypatch, corta):
    vistos = {}
    real = s14.evaluar

    def espia(per, contract, margen, n_boot=s14.N_BOOT, dias_periodo=None, sin_1s=()):
        vistos.update(contract=contract, margen=margen, n_boot=n_boot, monedas=tuple(per), sin_1s=sin_1s)
        return real(per, contract, margen, n_boot=50, sin_1s=sin_1s)

    monkeypatch.setattr(s14, "evaluar", espia)
    s14.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta,
            cargar_seg=lambda s: None if s == "ADAUSDT" else _seg(corta[s]), log=lambda *_: None)
    assert vistos["contract"] == BinaryContract(0.85, "refund") and vistos["margen"] == 0.02
    assert vistos["n_boot"] == 10_000 and vistos["monedas"] == UNI and vistos["sin_1s"] == ("ADAUSDT",)


def test_red_en_1s_espera_antes_de_entrenar(tmp_path, monkeypatch, corta):
    monkeypatch.setattr(s14, "entrenar", _prohibido)

    def red(s):
        if s == "DOGEUSDT":
            raise SinEvaluar("red")
        return None

    with pytest.raises(SinEvaluar):
        s14.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=red)
    assert not (tmp_path / "c.json").exists()


def test_cli_codigos_de_salida_y_run_sin_argumentos(tmp_path, monkeypatch, corta):
    monkeypatch.setattr(s14, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s14, "ahora", lambda: DESPUES)  # la cola llama a run() sin argumentos

    def espera(hoy):
        raise SinEvaluar("Binance aún no publica")

    monkeypatch.setattr(s14, "cargar_1m", espera)
    monkeypatch.setattr(s14, "cargar_1s", lambda s: None)
    monkeypatch.setattr(s14, "N_BOOT", 50)
    monkeypatch.setattr(s14.run, "__defaults__", (None, None, None, None, 50, print))
    assert cli.main(["research", "study14"]) == 3
    monkeypatch.setattr(s14, "cargar_1m", lambda hoy: corta)
    assert cli.main(["research", "study14"]) == 0 and (tmp_path / "c.json").exists()
    monkeypatch.setattr(s14, "cargar_1m", _prohibido)
    assert cli.main(["research", "study14"]) == 0  # ya evaluado: no descarga
    monkeypatch.setattr(s14, "ahora", lambda: pd.Timestamp("2027-01-18 12:00", tz="UTC"))
    (tmp_path / "c.json").unlink()
    with pytest.raises(SystemExit) as e:  # puerta de fecha: error (mensaje → el proceso sale con 1)
        cli.main(["research", "study14"])
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)


def test_moneda_sola_con_ev_estimado_exacto_en_el_margen_opera(monkeypatch):
    real = s14.politica

    def borde(d, contract):
        out = real(d, contract)
        out["ev_est"] = 0.02
        return out

    monkeypatch.setattr(s14, "politica", borde)
    r = s14.evaluar(_per(XRP=_dec([1, -1], 0.6)), C85, 0.02, n_boot=50)
    assert r["H14b"]["xrp_sola"]["operaciones"] == 2 and r["H14a"]["btc_sola"]["operaciones"] == 1


@pytest.mark.parametrize("xrp_dirs,pasa", [([1, 1, 1, -1], True), ([1] * 10 + [-1] * 7, False)])
def test_c3_justo_en_el_borde(xrp_dirs, pasa):
    # BTC: 1 día con +1,55. Selector: ese día + otro de XRP con +1,55 (media 1,55: igual, pasa) o +1,50 (1,525: no).
    btc = _dec([1, 1, 1, -1], 0.7, inicio="2026-11-02 10:00")
    xrp = _dec(xrp_dirs, 0.7, inicio="2026-11-03 10:00")
    a = s14.evaluar(_per(BTC=btc, XRP=xrp), C85, 0.02, n_boot=50)["H14a"]
    assert a["criterios"]["c3_ev_total_por_dia_no_menor_que_btc"] is pasa


def test_dias_utc_alrededor_de_medianoche():
    t = pd.DatetimeIndex(["2026-11-02 23:59", "2026-11-03 00:00"], tz="UTC")
    s = s14.estadisticas(np.array([1, 1]), np.array([1, 1]), t, C85, 50, 84)
    assert s["dias_con_operaciones"] == 2 and s["ev_total_por_dia"] == pytest.approx(0.85)


def test_wilson_con_z_196_valor_a_mano():
    dirs = np.r_[np.ones(572), -np.ones(428)]
    t = pd.date_range("2026-11-02", periods=1000, freq="min", tz="UTC")
    s = s14.estadisticas(dirs, np.ones(1000), t, C85, 50, 84)
    p, n, z = 0.572, 1000, 1.96
    lo = (p + z**2 / (2 * n) - z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))) / (1 + z**2 / n)
    assert s["lo95"] == pytest.approx(lo, abs=1e-12) and s["lo95"] == pytest.approx(0.541114629509388, abs=1e-12)


# --- verificación independiente del 2026-12-25 (sesión local): pruebas que faltaban.
# Cubren: puerta exacta y antes de «ya evaluado»; plazo de 14 días dentro de run(); CLI sin argumentos; calibración
# isotónica; fechas de entrenamiento que pasa run(); filas completas; q̂ sin minutos sin etiqueta; orden del
# selector; e informativos (+10 s, tic de cada moneda, 1 s hasta el 18, acierto con p = 0,5 y datos del informe).


def test_puerta_abre_justo_a_las_00_00_utc_del_19(tmp_path):
    """A las 00:00:00 UTC del 2027-01-19 ya pasa la puerta y pide las velas con esa misma fecha (aquí la descarga
    responde «todavía no»: código 3, sin escribir nada). Un segundo antes es error (prueba de la puerta de arriba)."""
    pedidas = []

    def espera(hoy):
        pedidas.append(hoy)
        raise SinEvaluar("Binance aún no publica")

    with pytest.raises(SystemExit) as e:
        s14.run(tmp_path / "c.json", hoy=pd.Timestamp("2027-01-19 00:00:00", tz="UTC"), cargar=espera,
                cargar_seg=_prohibido, log=_prohibido)
    assert isinstance(e.value, SinEvaluar) and e.value.code == 3
    assert pedidas == [pd.Timestamp("2027-01-19", tz="UTC")] and not (tmp_path / "c.json").exists()


def test_puerta_va_antes_de_ya_evaluado(tmp_path):
    """Orden: la puerta de fecha va ANTES de «ya se evaluó». Un resultado que exista antes del 2027-01-19 (p. ej.,
    escrito por error) no da el código 0: la orden falla a la vista (código 1) y el archivo no se toca."""
    out = tmp_path / "c.json"
    out.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        s14.run(out, hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), cargar=_prohibido, cargar_seg=_prohibido,
                log=_prohibido)
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar) and "2027-01-19" in e.value.code
    assert out.read_text(encoding="utf-8") == "{}"


def test_run_usa_su_fecha_para_el_plazo_de_14_dias(tmp_path, monkeypatch):
    """El plazo de 14 días vale en la corrida entera, no solo en `cargar_1m`: con un archivo de 1 min que nunca
    aparece, espera (3) hasta el 2027-02-01 23:59 y desde el 2027-02-02 00:00 sale con error (1). Si `run` pasara
    otra fecha fija a la descarga, la espera no terminaría nunca."""
    monkeypatch.setattr(s14, "_archivo", _falla_en("2027-01-18", NotFound("x"), "ADAUSDT"))
    for hoy, espera in ((pd.Timestamp("2027-02-01 23:59", tz="UTC"), True),
                        (pd.Timestamp("2027-02-02 00:00", tz="UTC"), False)):
        with pytest.raises(SystemExit) as e:
            s14.run(tmp_path / "c.json", hoy=hoy, cargar_seg=_prohibido, log=_prohibido)
        assert isinstance(e.value, SinEvaluar) is espera and (e.value.code == 3) is espera
    assert not (tmp_path / "c.json").exists()


def test_cli_llama_a_run_sin_argumentos_y_mira_su_salida(tmp_path, monkeypatch):
    """La cola corre «tbot research study14»: la CLI llama a `run()` SIN argumentos (reloj UTC, 10 000 remuestreos y
    rutas por defecto) y da 0 solo si existe `SALIDA`; si `run` volviera sin escribirla, 3."""
    llamadas = []
    monkeypatch.setattr(s14, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s14, "run", lambda *a, **k: llamadas.append((a, k)))
    assert cli.main(["research", "study14"]) == 3
    (tmp_path / "c.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study14"]) == 0 and llamadas == [((), {}), ((), {})]


def test_entrenar_calibra_con_la_isotonica_del_tramo_de_calibracion(monkeypatch, corta):
    """`p` es la probabilidad del GBM pasada por la calibración isotónica (`Calibrator`) ajustada SOLO con las filas
    del tramo de calibración (pre-registro: «el 20 % final se usa para la calibración isotónica»), como
    `study13.coin_probabilities`; nunca la del GBM sin calibrar."""
    from tradingbot.research.calibration import Calibrator

    visto = {}
    real = s14.fit_predict_proba

    def espia(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        modelo, (pc, pt) = real(name, X_fit, y_fit, X_list, seed=seed, max_rows=max_rows, features=features)
        visto.update(pc=pc, pt=pt, cal=X_list[0].index)
        return modelo, [pc, pt]

    monkeypatch.setattr(s14, "fit_predict_proba", espia)
    tab = s14.tabla(corta["XRPUSDT"], "XRPUSDT")
    d = s14.entrenar(tab, s14.load_config("config/research.toml"), s14.ENT_INICIO, s14.INICIO, s14.FIN, "XRPUSDT",
                     log=lambda *_: None)
    y_cal = (tab.loc[visto["cal"], "dir"].to_numpy() == 1).astype(int)
    np.testing.assert_array_equal(d["p"].to_numpy(), Calibrator().fit(visto["pc"], y_cal).transform(visto["pt"]))
    assert np.abs(d["p"].to_numpy() - visto["pt"]).max() > 1e-3  # la calibración sí mueve las probabilidades


def test_entrenar_solo_con_filas_que_tienen_todas_las_features(monkeypatch, corta):
    """Ajuste y calibración solo con filas que tienen TODAS las `FEATURES` (punto 2 de la nota): tras un hueco de
    datos, las filas con alguna variable vacía no entran (el GBM las aceptaría sin avisar)."""
    vistos = []
    real = s14.fit_predict_proba

    def espia(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        vistos.append((X_fit, X_list[0]))
        return real(name, X_fit, y_fit, X_list, seed=seed, max_rows=max_rows, features=features)

    monkeypatch.setattr(s14, "fit_predict_proba", espia)
    # un minuto sin vela en el tramo de ajuste (23 de octubre) y otro en el de calibración (25 de octubre)
    raw = corta["XRPUSDT"].drop(pd.DatetimeIndex(["2026-10-23 12:01", "2026-10-25 12:01"], tz="UTC"))
    tab = s14.tabla(raw, "XRPUSDT")
    hueco = tab.loc["2026-10-23 12:02":"2026-10-23 12:10"]
    assert (hueco[FEATURES].isna().any(axis=1) & hueco["dir"].isin([-1.0, 1.0])).any()  # la prueba sirve
    s14.entrenar(tab, s14.load_config("config/research.toml"), s14.ENT_INICIO, s14.INICIO, s14.FIN, "XRPUSDT",
                 log=lambda *_: None)
    ((ajuste, calibracion),) = vistos
    assert ajuste[FEATURES].notna().all().all() and calibracion[FEATURES].notna().all().all()


def test_q_hat_sin_minutos_sin_etiqueta_y_decision_solo_con_todo(corta):
    """q̂ (punto 3 de la nota, como el Estudio 13) promedia solo minutos CON etiqueta: un minuto sin vela siguiente no
    cuenta como «no empate». Y un minuto es decisión solo con TODAS las `FEATURES`, etiqueta y q̂."""
    raw = corta["SOLUSDT"].drop(pd.Timestamp("2026-10-26 12:01", tz="UTC"))
    t = s14.tabla(raw, "SOLUSDT")
    tie = (t["dir"] == 0).astype(float).where(t["dir"].notna())
    i = t.index.get_loc(pd.Timestamp("2026-10-26 13:00", tz="UTC"))
    ventana = tie.iloc[i - 2 - 1439:i - 1]
    assert ventana.isna().any() and ventana.sum() > 0
    assert t["q_hat"].iloc[i] == pytest.approx(ventana.sum() / ventana.notna().sum(), rel=1e-12)
    m = s14.mascara_decisiones(t, s14.INICIO, s14.FIN)
    incompleta = (t[FEATURES].isna().any(axis=1) & t["dir"].notna() & t["q_hat"].notna()).to_numpy()
    assert (incompleta & (t.index >= s14.INICIO)).any() and not (m & incompleta).any()
    t0 = s14.INICIO + pd.Timedelta(minutes=5)
    assert m[t.index.get_loc(t0)]
    t.loc[t0, "q_hat"] = np.nan
    assert not s14.mascara_decisiones(t, s14.INICIO, s14.FIN)[t.index.get_loc(t0)]


def test_run_entrena_con_las_fechas_del_pre_registro_y_las_anota(tmp_path, monkeypatch, corta):
    """En la corrida, cada moneda se entrena con ENT_INICIO, INICIO y FIN del módulo, el +10 s usa el tic de SU
    moneda, y el informe (en memoria y en el archivo) dice α = 0,025 por hipótesis, pago, empate, margen, universo,
    ventanas y remuestreo."""
    from tradingbot.instruments import get_instrument

    fechas, tics = {}, []
    real_ent, real_10 = s14.entrenar, s14.etiqueta_10s

    def ent(t, cfg, ent_inicio, inicio, fin, simbolo="", log=print):
        fechas[simbolo] = (ent_inicio, inicio, fin)
        return real_ent(t, cfg, ent_inicio, inicio, fin, simbolo=simbolo, log=log)

    def diez(sec, minutos, tick):
        tics.append(tick)
        return real_10(sec, minutos, tick)

    monkeypatch.setattr(s14, "entrenar", ent)
    monkeypatch.setattr(s14, "etiqueta_10s", diez)
    rep = s14.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=lambda s: _seg(corta[s]),
                  n_boot=50, log=lambda *_: None)
    assert fechas == {s: (s14.ENT_INICIO, s14.INICIO, s14.FIN) for s in UNI}
    assert tics == [get_instrument(s).point for s in UNI] and tics[4] == 1e-4 and tics[0] == 0.01
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    for r in (rep, guardado):
        assert (r["alfa_por_hipotesis"], r["pago"], r["empate"], r["margen_ev"]) == (0.025, 0.85, "refund", 0.02)
        assert r["universo"] == list(UNI) and r["decisiones_periodo"] == [str(s14.INICIO), str(s14.FIN)]
        assert r["entrenamiento"]["velas"] == [str(s14.ENT_INICIO), str(s14.INICIO)]
        assert r["remuestreo"] == {"n": 50, "semilla": 14, "bloque": "semana ISO (%G-%V) de t", "level": 0.95}
    assert guardado["veredicto"] == rep["veredicto"]


def test_selector_en_orden_cronologico_y_semanas_del_remuestreo_en_orden(monkeypatch):
    """Las filas del selector van en orden de tiempo aunque cada moneda tenga minutos distintos: el remuestreo numera
    las semanas en el orden en que aparecen, así que con otro orden la misma semilla daría otros números."""
    esp = _Espia(1.0)
    monkeypatch.setattr(s14, "block_bootstrap_mean", esp)
    per = _per(BTC=_dec([1, -1], 0.7, inicio="2026-11-09 10:00"), ETH=_dec([1, 1], 0.7, inicio="2026-11-02 10:00"))
    sel = s14.seleccionar({s: s14.politica(d, C85) for s, d in per.items()}, 0.02)
    assert sel.index.is_monotonic_increasing and list(sel["moneda"]) == ["ETHUSDT"] * 2 + ["BTCUSDT"] * 2
    s14.evaluar(per, C85, 0.02, n_boot=50)
    assert list(esp.llamadas[0]["blocks"]) == ["2026-45", "2026-45", "2026-46", "2026-46"]  # el selector va primero
    np.testing.assert_allclose(esp.llamadas[0]["values"], [0.85, 0.85, 0.85, -1.0])


def test_acierto_con_todos_los_minutos_cuenta_p_050_como_sube():
    """Informativo (d): con todos los minutos sin empate, p = 0,5 cuenta como «sube» (igual que el lado de la
    política); los empates no cuentan."""
    r = s14.evaluar(_per(XRP=_dec([1, 1, 0, -1], [0.5, 0.5, 0.5, 0.7])), C85, 0.02, n_boot=50)
    assert r["informativo"]["acierto_todas_sin_empate"]["XRPUSDT"] == pytest.approx(2 / 3)


def test_clic_10s_entrada_a_70_s_salida_a_130_s_medio_tic_y_hueco_de_5_s():
    """+10 s (informativo, punto 9 de la nota): entrada = último precio de 1 s antes de t + 70 s; salida = el de antes
    de t + 130 s; medio tic; sin precio en los 5 s previos, sin etiqueta. Precios hechos a mano para que otro segundo
    (sin retraso, otro retraso o entrada y salida cruzadas) dé otra dirección."""
    t0 = pd.Timestamp("2026-11-02 10:00", tz="UTC")
    k = np.arange(400)
    c = np.select([k < 69, k == 69, k < 129, k == 129], [100.00, 100.50, 100.20, 100.40], 100.90)
    sec = pd.DataFrame({"c": c}, index=t0 + pd.to_timedelta(k, unit="s"))
    sec = sec.drop(sec.index[244:250])  # 10:03: el último precio antes de t + 70 s queda 6 s antes
    minutos = pd.DatetimeIndex([t0, t0 + pd.Timedelta(minutes=1), t0 + pd.Timedelta(minutes=3)])
    # 10:00 → de 100,50 (s 69) a 100,40 (s 129): baja. 10:01 → de 100,40 (s 129) a 100,90 (s 189): sube. 10:03 → nada.
    np.testing.assert_array_equal(s14.etiqueta_10s(sec, minutos, 0.01), [-1.0, 1.0, np.nan])
    np.testing.assert_array_equal(s14.etiqueta_10s(sec, minutos, 0.5), [0.0, 1.0, np.nan])  # 0,10 < medio tic 0,25


def test_1s_pide_los_26_archivos_hasta_el_18_de_enero(monkeypatch):
    """Lo informativo de +10 s pide 2 mensuales (2026-11 y 2026-12) y 24 diarios (2026-10-26 → 31 y 2027-01-01 → 18;
    punto 9 de la nota): el del 18 hace falta para la salida de las decisiones de las 23:58 y 23:59 del 17."""
    pedidos = []

    def f(_s, simbolo, intervalo, p, cache):
        pedidos.append((simbolo, intervalo, p))
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([t]))

    monkeypatch.setattr(s14, "_archivo", f)
    assert s14.cargar_1s("XRPUSDT", session=object()) is not None
    dias = [f"2026-10-{d}" for d in range(26, 32)] + [f"2027-01-{d:02d}" for d in range(1, 19)]
    assert pedidos == [("XRPUSDT", "1s", p) for p in ["2026-11", "2026-12"] + dias]


# ------------------------------------------------------------------ revisión del 2026-12-25 (registro de errores 74) -
# Lo mismo que en el 12, a través de los cargadores del 14 (usan `study12._archivo` y `study12.ERRORES_DESCARGA`):
# un zip o un CSV dañado o cortado espera (3), esa espera lleva «::error::» y el tipo de error (la de «Binance aún
# no publica», no), y el informe guarda las versiones (docs/01, notas comunes, 9).

CABECERA = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_q,ignore\n"


def _zip(csv: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", csv)
    return b.getvalue()


def _zip_deflate_danado() -> bytes:
    """Zip bien formado con el primer byte comprimido en 0xFF (bloque deflate de tipo 3, reservado): zlib responde
    siempre «invalid block type» (zlib.error, que no es BadZipFile)."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("x.csv", "1,2,3\n" * 200)
    raw = bytearray(b.getvalue())
    cab = zipfile.ZipFile(io.BytesIO(bytes(raw))).infolist()[0].header_offset
    n, m = struct.unpack("<HH", raw[cab + 26:cab + 30])  # largo del nombre y del campo extra (cabecera local)
    raw[cab + 30 + n + m] = 0xFF
    return bytes(raw)


def _zip_sin_archivos() -> bytes:
    b = io.BytesIO()
    zipfile.ZipFile(b, "w").close()
    return b.getvalue()


def test_usa_los_errores_de_descarga_del_12():
    assert s14.ERRORES_DESCARGA is s12.ERRORES_DESCARGA
    assert {zlib.error, pd.errors.ParserError, pd.errors.EmptyDataError} <= set(s14.ERRORES_DESCARGA)


def test_zip_con_flujo_deflate_danado_espera_con_error_visible(tmp_path, monkeypatch):
    malo = _zip_deflate_danado()
    with zipfile.ZipFile(io.BytesIO(malo)) as z:  # la prueba sirve: zlib.error, no BadZipFile
        with pytest.raises(zlib.error):
            z.read("x.csv")
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: malo)  # `_archivo` es el del 12
    with pytest.raises(SinEvaluar) as e:
        s14.cargar_1m(DESPUES, cache=tmp_path, session=object())
    causa = e.value.__cause__  # el zip dañado, con su dirección; debajo, el error de zlib
    assert e.value.code == 3 and isinstance(causa, zipfile.BadZipFile) and isinstance(causa.__cause__, zlib.error)
    assert str(e.value).startswith(f"::error::Estudio 14: falló la descarga de BTCUSDT 1m 2025-09 (BadZipFile: "
                                   f"{causa}); ")
    with pytest.raises(SinEvaluar) as e:
        s14.cargar_1s("XRPUSDT", cache=tmp_path, session=object())
    causa = e.value.__cause__  # el zip dañado, con su dirección; debajo, el error de zlib
    assert e.value.code == 3 and isinstance(causa, zipfile.BadZipFile) and isinstance(causa.__cause__, zlib.error)
    assert str(e.value).startswith(f"::error::Estudio 14: falló la descarga de XRPUSDT 1s 2026-11 (BadZipFile: "
                                   f"{causa}); ")
    assert not list(tmp_path.rglob("*.parquet"))  # nada queda en la caché


@pytest.mark.parametrize("raw", [_zip(""), _zip("\n"), _zip(CABECERA), _zip_sin_archivos(), _zip('1,"2\n3')],
                         ids=["vacio", "salto_de_linea", "solo_cabecera", "zip_sin_archivos", "basura"])
def test_csv_vacio_o_basura_espera_con_error_visible(tmp_path, monkeypatch, raw):
    """Antes, el CSV vacío (y el zip sin archivos) daba IndexError: un error (1) en vez de la espera (3)."""
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: raw)
    for cargar, que in ((lambda: s14.cargar_1m(DESPUES, cache=tmp_path, session=object()), "BTCUSDT 1m 2025-09"),
                        (lambda: s14.cargar_1s("DOGEUSDT", cache=tmp_path, session=object()), "DOGEUSDT 1s 2026-11")):
        with pytest.raises(SinEvaluar) as e:
            cargar()
        causa = e.value.__cause__
        assert e.value.code == 3 and isinstance(causa, (pd.errors.EmptyDataError, pd.errors.ParserError,
                                                        zipfile.BadZipFile))
        assert str(e.value) == (f"::error::Estudio 14: falló la descarga de {que} ({type(causa).__name__}: {causa}); "
                                "no se evaluó nada, la cola lo repite.")
    assert not list(tmp_path.rglob("*.parquet"))


@pytest.mark.parametrize("exc", [RuntimeError("HTTP 503"), ConnectionError("caída"), OSError("disco"),
                                 zipfile.BadZipFile("corto"), zlib.error("flujo"), pd.errors.ParserError("basura"),
                                 pd.errors.EmptyDataError("vacío")])
def test_espera_por_fallo_de_descarga_lleva_error_visible_y_el_tipo(monkeypatch, exc):
    monkeypatch.setattr(s14, "_archivo", _falla_en("2026-03", exc, "SOLUSDT"))
    with pytest.raises(SinEvaluar) as e:
        s14.cargar_1m(DESPUES, session=object())
    assert e.value.code == 3 and str(e.value) == (f"::error::Estudio 14: falló la descarga de SOLUSDT 1m 2026-03 "
                                                  f"({type(exc).__name__}: {exc}); no se evaluó nada, la cola lo "
                                                  "repite.")
    monkeypatch.setattr(s14, "_archivo", _falla_en("2027-01-18", exc))
    with pytest.raises(SinEvaluar) as e:
        s14.cargar_1s("ADAUSDT", session=object())
    assert e.value.code == 3 and str(e.value) == (f"::error::Estudio 14: falló la descarga de ADAUSDT 1s 2027-01-18 "
                                                  f"({type(exc).__name__}: {exc}); no se evaluó nada, la cola lo "
                                                  "repite.")


def test_espera_de_aun_no_publica_sin_error_visible(monkeypatch):
    """La espera normal (Binance aún no publica el archivo: 404) no es un fallo: va sin «::error::»."""
    monkeypatch.setattr(s14, "_archivo", _falla_en("2027-01-18", NotFound("404"), "ADAUSDT"))
    with pytest.raises(SinEvaluar) as e:
        s14.cargar_1m(pd.Timestamp("2027-02-01 23:59", tz="UTC"), session=object())
    assert e.value.code == 3 and str(e.value).startswith("Estudio 14: Binance aún no publica ADAUSDT 1m 2027-01-18")


def test_un_fallo_del_codigo_no_se_vuelve_espera(monkeypatch):
    """Solo «aún no publicado», la red y el zip o CSV dañado esperan (3); un error de programación sale a la vista."""
    monkeypatch.setattr(s14, "_archivo", _falla_en("2026-03", KeyError("o")))
    with pytest.raises(KeyError):
        s14.cargar_1m(DESPUES, session=object())
    monkeypatch.setattr(s14, "_archivo", _falla_en("2026-12", KeyError("c")))
    with pytest.raises(KeyError):
        s14.cargar_1s("BNBUSDT", session=object())


def test_cli_con_zip_danado_sale_con_3_y_anota_el_error_al_inicio_de_la_linea(tmp_path, monkeypatch, capsys):
    """Como la cola: `tbot research study14` sale con 3 (se repite) y la línea empieza con «::error::» (GitHub la
    muestra como anotación de error)."""
    monkeypatch.setattr(s14, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s14, "ahora", lambda: DESPUES)
    monkeypatch.setattr(s14.cargar_1m, "__defaults__", (tmp_path / "cache", None))
    malo = _zip_deflate_danado()
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: malo)
    assert cli.main(["research", "study14"]) == 3 and not (tmp_path / "c.json").exists()
    assert capsys.readouterr().out.startswith(
        "::error::Estudio 14: falló la descarga de BTCUSDT 1m 2025-09 (BadZipFile: https://data.binance.vision/data/"
        "spot/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-2025-09.zip: el zip está dañado (error: ")


def test_informe_guarda_las_versiones_de_python_y_de_las_librerias(tmp_path, monkeypatch):
    """14 entrena sus modelos al evaluar: sin las versiones, la cifra no se podría repetir (registro de errores 74)."""
    from tradingbot.research.experiment import versiones

    t = pd.date_range("2026-11-02", periods=3, freq="min", tz="UTC")
    tab = pd.DataFrame(0.0, index=t, columns=FEATURES).assign(dir=1.0, q_hat=0.0,
                                                               label_end=t + pd.Timedelta(minutes=2))
    monkeypatch.setattr(s14, "tabla", lambda raw, s: tab.copy())
    monkeypatch.setattr(s14, "entrenar", lambda t_, cfg, *a, simbolo="", log=print: _dec([1, -1, 1], 0.7))
    rep = s14.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: {s: None for s in UNI},
                  cargar_seg=lambda s: None, n_boot=50, log=lambda *_: None)
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert rep["versiones"] == guardado["versiones"] == versiones()
    assert list(guardado["versiones"]) == ["python", "numpy", "pandas", "scipy", "scikit-learn", "pyarrow"]
