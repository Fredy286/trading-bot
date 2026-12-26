"""Estudio 73 con precios inventados: plazos de calendario, multiplicadores, reglas de fin de mes y lecturas."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.data import diarios
from tradingbot.research import study73 as e


def _serie(valores, inicio="2000-01-03", freq="B", minimos=None):
    idx = pd.date_range(inicio, periods=len(valores), freq=freq)
    v = np.asarray(valores, float)
    return pd.DataFrame({"c": v, "l": v if minimos is None else np.asarray(minimos, float)}, index=idx)


# ------------------------------------------------------------------------------------------------- descarga
def _respuesta(horas, cierres, minimos, zona):
    return json.dumps({"chart": {"result": [{"meta": {"exchangeTimezoneName": zona}, "timestamp": horas,
                                             "indicators": {"quote": [{"close": cierres, "low": minimos}]}}]}}).encode()


def test_la_fecha_es_la_del_dia_de_mercado_de_su_bolsa():
    t = [int(pd.Timestamp(x, tz="UTC").timestamp()) for x in ("2024-01-04 00:00", "2024-07-02 00:00")]
    df = diarios.leer(_respuesta(t, [1.0, None], [0.5, None], "Asia/Tokyo"))
    assert list(df.index) == [pd.Timestamp("2024-01-04"), pd.Timestamp("2024-07-02")]
    assert list(df.iloc[0]) == [1.0, 0.5] and np.isnan(df["c"].iloc[1])
    verano = int(pd.Timestamp("2024-07-01 23:00", tz="UTC").timestamp())  # medianoche del 2 de julio en Londres
    df = diarios.leer(_respuesta([verano], [1.0], [1.0], "Europe/London"))
    assert list(df.index) == [pd.Timestamp("2024-07-02")]


def test_un_dia_repetido_se_queda_con_lo_ultimo_y_en_orden():
    t = [int(pd.Timestamp(x, tz="UTC").timestamp()) for x in ("2024-01-05 14:30", "2024-01-04 14:30", "2024-01-05 21:00")]
    df = diarios.leer(_respuesta(t, [1.0, 2.0, 3.0], [1.0, 2.0, 3.0], "America/New_York"))
    assert list(df["c"]) == [2.0, 3.0] and df.index.is_monotonic_increasing


def test_una_respuesta_rara_no_se_guarda(tmp_path, monkeypatch):
    monkeypatch.setattr(diarios, "get_bytes", lambda *_: b'{"chart": {"result": null, "error": "Too Many Requests"}}')
    with pytest.raises(TypeError):
        diarios.descargar("^GSPC", e.HASTA, tmp_path)
    assert not list(tmp_path.iterdir())


def test_descarga_una_vez_y_no_pasa_de_la_fecha(tmp_path, monkeypatch):
    t = [int(pd.Timestamp(x, tz="UTC").timestamp()) for x in ("2026-10-23 14:30", "2026-10-26 14:30")]
    pedidos = []

    def baja(sesion, url):
        pedidos.append((sesion.headers["User-Agent"], url))
        return _respuesta(t, [1.0, 2.0], [1.0, 2.0], "America/New_York")

    monkeypatch.setattr(diarios, "get_bytes", baja)
    for _ in range(2):
        df = diarios.descargar("^GSPC", e.HASTA, tmp_path)
        assert list(df["c"]) == [1.0]  # la vela del 26 está reservada, aunque la fuente la mandara
    assert len(pedidos) == 1 and "%5EGSPC?" in pedidos[0][1] and "period2=1792972800&" in pedidos[0][1]
    assert "tradingbot" not in pedidos[0][0] and "github" not in pedidos[0][0].lower()


# -------------------------------------------------------------------------------------------------- limpieza
def test_en_divisas_se_quita_un_precio_falso_pero_no_una_caida_de_verdad():
    v = [100, 100, 130, 100, 100, 85, 84, 70, 84, np.nan, 84]
    df, n = e.limpiar(_serie(v, minimos=[1] * 11), divisa=True)
    assert list(df["c"]) == [100, 100, 100, 100, 85, 84, 84, 84]  # 130 y 70 vuelven; 85 se queda
    assert n == {"filas": 11, "sin_cierre": 1, "cierres_erroneos": 2, "minimos_cambiados": 0}
    assert list(df["l"]) == list(df["c"])  # el mínimo de esa fuente no se usa


def test_fuera_de_divisas_solo_se_cambia_un_minimo_imposible():
    df, n = e.limpiar(_serie([100, 100, 130, 100], minimos=[90, 0, np.nan, 101]), divisa=False)
    assert list(df["c"]) == [100, 100, 130, 100] and list(df["l"]) == [90, 100, 130, 100]
    assert n["minimos_cambiados"] == 2


# ----------------------------------------------------------------------------------------------- plazos
def test_se_vende_al_ultimo_cierre_hasta_la_fecha():
    idx = pd.DatetimeIndex(["2000-01-28", "2000-01-31", "2000-02-04", "2000-02-07", "2000-02-28", "2000-03-01"])
    assert list(e.ventas(idx, "1d")) == [1, 2, 3, 4, 5, -1]
    # viernes 28-01 + 7 días = viernes 04-02; lunes 31 + 7 = 07-02; 28-02 + 7 no cabe entero
    assert list(e.ventas(idx, "1s")) == [2, 3, 3, 3, -1, -1]
    assert list(e.ventas(idx, "1m")) == [4, 4, -1, -1, -1, -1]  # 31-01 + 1 mes = 29-02: el último cierre es el 28-02


def test_un_precio_que_solo_sube_termina_siempre_arriba_y_uno_plano_nunca():
    sube = _serie(np.exp(np.arange(2700) * 1e-4))
    r = e.por_plazo(sube)
    assert set(r) == {"1d", "1s", "1m", "3m", "1a", "3a"}  # 10,3 años: 5 años solo cabe 2 veces
    assert all(x["arriba"] == 1 for x in r.values()) and r["1a"]["ic95"] == [1.0, 1.0] and r["3m"]["ic95"] is None
    assert r["1a"]["caben"] == 10 and r["3a"]["caben"] == 3 and r["1d"]["caben"] == 2699
    assert r["1a"]["mediana"] == pytest.approx(100 * np.exp(261 * 1e-4), rel=2e-4)
    assert all(x["arriba"] == 0 for x in e.por_plazo(_serie([5.0] * 2700)).values())


def test_los_100_y_el_peor_dia_de_compra():
    v = np.r_[np.full(300, 100.0), np.full(300, 50.0), np.full(300, 75.0), np.full(300, 100.0)]
    r = e.por_plazo(_serie(v))["1a"]
    assert (r["peor"], r["p10"], r["p90"]) == (50, 50, pytest.approx(150)) and r["caben"] == 4
    # el precio pasa a 50 el lunes 2001-02-26: la primera compra que vende a 50, un año después, es la del 2000-02-28
    assert r["fecha_peor"] == "2000-02-28"
    assert r["compras"] == int((_serie(v).index <= _serie(v).index[-1] - pd.DateOffset(years=1)).sum())


def test_el_intervalo_se_abre_con_el_plazo_y_contiene_lo_medido():
    rng = np.random.default_rng(1)
    c = np.exp(np.cumsum(rng.normal(0.0003, 0.01, 7000)))
    r = e.por_plazo(_serie(c))
    ancho = {p: r[p]["ic95"][1] - r[p]["ic95"][0] for p in ("1m", "1a", "5a")}
    assert ancho["1m"] < ancho["1a"] < ancho["5a"]
    assert all(r[p]["ic95"][0] <= r[p]["arriba"] <= r[p]["ic95"][1] for p in ("1m", "1a"))
    assert e.por_plazo(_serie(c)) == r  # misma semilla, mismo resultado


def test_el_intervalo_es_el_de_bloques_de_un_ano_hecho_a_mano(monkeypatch):
    """Bloques seguidos de un año que dan la vuelta al final, cortados a la longitud real; 2,5 % y 97,5 %."""
    monkeypatch.setattr(e, "REPETICIONES", 300)
    por_ano, anos = 5, 2
    c = 100 * np.exp(np.r_[0, np.cumsum(np.random.default_rng(8).normal(0.003, 0.05, 123))])
    r = np.log(c[1:] / c[:-1])
    rng, pct = np.random.default_rng(73), []
    for _ in range(300):
        dias = [r[(ini + k) % 123] for ini in rng.integers(0, 123, 25) for k in range(por_ano)][:123]
        precio = np.r_[1.0, np.cumprod(np.exp(dias))]
        compras = range(len(precio) - por_ano * anos)
        pct.append(np.mean([precio[i + por_ano * anos] > precio[i] for i in compras]))
    esperado = [np.quantile(pct, 0.025), np.quantile(pct, 0.975)]
    assert e.intervalo(c, por_ano, anos, np.random.default_rng(73)) == pytest.approx(esperado)
    assert 0 < esperado[0] < np.quantile(pct, 0.05) < np.quantile(pct, 0.95) < esperado[1] < 1
    assert e.intervalo(np.full(24, 5.0), por_ano, anos, np.random.default_rng(73)) == [0.0, 0.0]  # igual no es arriba


def test_los_percentiles_del_dia_siguiente():
    c = 100 * np.exp(np.cumsum(np.random.default_rng(4).normal(0, 0.02, 1500)))
    r = np.sort(100 * c[1:] / c[:-1])
    x = e.por_plazo(_serie(c))["1d"]
    for nombre, q in (("p10", 0.10), ("mediana", 0.50), ("p90", 0.90)):
        assert abs(np.searchsorted(r, x[nombre]) / len(r) - q) < 0.002
    assert x["peor"] == pytest.approx(r[0]) and x["compras"] == 1499


def test_mayor_caida_y_tiempo_hasta_recuperarla():
    c = _serie([100, 120, 60, 90, 120, 130, 100], "2000-01-01", "YS")["c"]
    r = e.caida(c)
    assert r["mayor_caida"] == -0.5 and r["fecha_fondo"] == "2002-01-01"
    assert (r["desde"], r["hasta"], r["recuperado"]) == ("2001-01-01", "2004-01-01", True)
    r = e.caida(_serie([100, 90, 95, 80], "2000-01-01", "YS")["c"])  # nunca volvió
    assert (r["desde"], r["hasta"], r["recuperado"]) == ("2000-01-01", "2003-01-01", False)


# -------------------------------------------------------------------------------------------- multiplicador
def test_los_100_llegan_a_cero_si_el_minimo_toca_la_barrera_aunque_despues_se_recupere():
    n = 1100  # 4,2 años: 1 año cabe 4 veces
    c, l = np.full(n, 100.0), np.full(n, 100.0)
    l[500] = 90.0  # un solo día toca −10 % y cierra igual
    r = e.quedan_en_cero(_serie(c, minimos=l))
    idx = _serie(c).index
    for plazo, salto in (("1s", pd.DateOffset(weeks=1)), ("1m", pd.DateOffset(months=1)), ("1a", pd.DateOffset(years=1))):
        compras = idx[idx + salto <= idx[-1]]
        tocan = ((compras < idx[500]) & (compras + salto >= idx[500])).sum()
        assert r[10][plazo] == r[20][plazo] == r[100][plazo] == pytest.approx(tocan / len(compras))
        assert r[1][plazo] == r[2][plazo] == r[5][plazo] == 0  # −10 % no llega a −20 %
    corta = e.quedan_en_cero(_serie(np.full(500, 100.0)))  # menos de 2 años: 1 año no cabe 3 veces
    assert all(set(x) == {"1s", "1m"} for x in corta.values())


def test_el_dia_de_la_compra_no_cuenta():
    l = np.full(1100, 100.0)
    l[0] = 1.0  # el mínimo fue antes de comprar al cierre
    assert e.quedan_en_cero(_serie(np.full(1100, 100.0), minimos=l))[2]["1a"] == 0


def test_una_semana_sin_mercado_no_deja_nada_en_cero():
    """Quien compra justo antes de un cierre largo (la Semana Dorada de Japón) vende, a la semana, al mismo precio."""
    idx = pd.date_range("2000-01-03", periods=60, freq="B")
    idx = idx[(idx <= "2000-01-28") | (idx > "2000-02-10")]
    df = pd.DataFrame({"c": 100.0, "l": 100.0}, index=idx)
    j = e.ventas(idx, "1s")
    i = idx.get_loc("2000-01-28")
    assert j[i] == i and e.minimo_despues(df["l"].to_numpy(), j)[i] == np.inf
    assert e.quedan_en_cero(df)[100]["1s"] == 0


def test_minimo_despues_es_el_minimo_de_cada_ventana():
    rng = np.random.default_rng(3)
    df = _serie(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 900))))
    l = df["l"].to_numpy()
    for plazo in ("1s", "1m", "1a"):
        j = e.ventas(df.index, plazo)
        m = e.minimo_despues(l, j)
        a_mano = [l[i + 1:j[i] + 1].min() if j[i] > i else np.nan for i in range(len(l))]
        np.testing.assert_array_equal(m, a_mano)


def test_acertar_y_perder_solo_mira_las_compras_que_terminaron_arriba():
    n = 1100
    c = np.full(n, 100.0)
    c[600:] = 120.0  # quien compra a 100 y vende un año después a 120 «acertó»
    l = c.copy()
    l[599] = 85.0  # …pero el día antes de subir tocó −15 %
    df = _serie(c, minimos=l)
    idx = df.index
    suben = (idx + pd.DateOffset(years=1) >= idx[600]) & (idx < idx[600]) & (idx + pd.DateOffset(years=1) <= idx[-1])
    r = e.acertar_y_perder(df)
    # la compra del propio día 599 ya no ve ese mínimo
    assert r[10] == pytest.approx((suben.sum() - 1) / suben.sum()) and 0.99 < r[10] < 1
    assert r[1] == r[2] == r[5] == 0


def test_el_ultimo_ano_entero():
    idx = pd.date_range("2024-01-01", "2026-10-25", freq="D")
    c = pd.Series(100.0, index=idx)
    c["2026-10-25"], c["2026-03-01"] = 130.0, 94.0
    df = pd.DataFrame({"c": c, "l": c})
    r = e.ultimo_ano(df)
    assert (r["compra"], r["venta"]) == ("2025-10-25", "2026-10-25")
    assert r[1] == {"quedan": pytest.approx(130), "llega_a_0": None}
    assert r[10] == {"quedan": pytest.approx(400), "llega_a_0": None}  # −6 % no llega a −10 %
    assert r[20] == r[100] == {"quedan": 0.0, "llega_a_0": "2026-03-01"}
    l = c.copy()
    l["2025-10-25"], l["2026-04-01"] = 1.0, 94.0  # el mínimo del día de la compra fue antes; y el 0 es el primer día
    r = e.ultimo_ano(pd.DataFrame({"c": c, "l": l}))
    assert r[2]["llega_a_0"] is None and r[20]["llega_a_0"] == "2026-03-01"
    c["2026-10-25"] = 50.0  # sin multiplicador, la mitad; con x2, justo cero
    df = pd.DataFrame({"c": c, "l": c})
    assert e.ultimo_ano(df)[1]["quedan"] == pytest.approx(50) and e.ultimo_ano(df)[2]["quedan"] == 0


# --------------------------------------------------------------------------------------------- reglas de mes
def test_solo_meses_completos():
    c = pd.Series(np.arange(500.0), index=pd.date_range("2025-06-15", periods=500, freq="D"))
    m = e.cierres_de_mes(c[c.index <= e.HASTA])
    assert str(m.index[0]) == "2025-06" and str(m.index[-1]) == "2026-09"
    assert m.iloc[0] == c["2025-06-30"] and m.iloc[-1] == c["2026-09-30"]


def test_las_reglas_a_mano_y_sin_mirar_el_futuro():
    v = np.array([10.0] * 12 + [11, 12, 9, 8, 13, 13])
    m = pd.Series(v, index=pd.period_range("2000-01", periods=len(v), freq="M"))
    r = e.reglas(m)
    # decisiones en los meses 12 a 16 (11, 12, 9, 8, 13) y juicio en el siguiente (sube, baja, baja, sube, igual)
    assert r["meses"] == 5 and (r["desde"], r["hasta"]) == ("2001-01", "2001-06")
    assert r["siempre_sube"]["acierto"] == pytest.approx(2 / 5)
    # media de 10: 11 > 10,1 sí; 12 > 10,3 sí; 9 > 10,2 no; 8 > 10 no; 13 > 10,3 sí → acierta 1.º y 3.º
    assert r["media_10_meses"]["acierto"] == pytest.approx(2 / 5) and r["media_10_meses"]["meses_dentro"] == 0.6
    assert r["media_10_meses"]["cambios"] == 3
    esperado = (12 / 11) * (9 / 12) * 1 * 1 * (13 / 13) * 0.999 ** 3
    assert r["media_10_meses"]["cien_se_vuelven"] == pytest.approx(100 * esperado)
    assert r["siempre_sube"]["cien_se_vuelven"] == pytest.approx(100 * 13 / 11 * 0.999)
    assert r["siempre_sube"]["mayor_caida"] == pytest.approx(8 / 12 - 1)
    # 12 meses atrás: 11 > 10, 12 > 10, 9 > 10 no, 8 > 10 no, 13 > 10
    assert r["12_meses_atras"]["acierto"] == pytest.approx(2 / 5)
    otro = m.copy()
    otro.iloc[-1] = 99.0  # el último mes solo se juzga: no cambia ninguna decisión
    assert e.reglas(otro)["media_10_meses"]["meses_dentro"] == 0.6


def test_las_reglas_con_datos_al_azar_contra_pandas():
    v = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(6).normal(0.004, 0.05, 240))),
                  index=pd.period_range("2000-01", periods=240, freq="M"))
    r = e.reglas(v)
    assert r["meses"] == 227
    sube, rend = (v.shift(-1) > v).iloc[12:-1], (v.shift(-1) / v - 1).iloc[12:-1]
    for nombre, dentro in (("siempre_sube", v > 0), ("media_10_meses", v > v.rolling(10).mean()),
                           ("12_meses_atras", v > v.shift(12))):
        d = dentro.iloc[12:-1]
        cambio = d.astype(int).diff().abs()
        cambio.iloc[0] = int(d.iloc[0])  # entrar el primer mes también cuesta
        capital = ((1 + rend.where(d, 0)) * (1 - 0.001 * cambio)).cumprod()
        curva = pd.Series(np.r_[1.0, capital])
        x = r[nombre]
        assert x["acierto"] == pytest.approx((d == sube).mean()) and x["meses_dentro"] == pytest.approx(d.mean())
        assert x["cien_se_vuelven"] == pytest.approx(100 * capital.iloc[-1]) and x["cambios"] == cambio.sum()
        assert x["anual"] == pytest.approx(capital.iloc[-1] ** (12 / 227) - 1)
        assert x["mayor_caida"] == pytest.approx((curva / curva.cummax() - 1).min())
    assert len({r[k]["acierto"] for k in ("siempre_sube", "media_10_meses", "12_meses_atras")}) == 3


def test_apuestas_necesarias():
    # fórmula de una proporción: ((1,6449·√0,25 + 0,8416·√0,24) / 0,1)² = 152,5…
    assert e.apuestas_necesarias(0.5, 0.6) == 153
    assert e.apuestas_necesarias(0.5405, 0.576) < e.apuestas_necesarias(0.5405, 0.56)


# ----------------------------------------------------------------------------------------------- lecturas
def _activos(**cambios):
    """Todas las lecturas se cumplen, salvo lo que se cambie: {símbolo: (1d, 1m, 1a, 10a, x10, x20, siempre, mejor regla)}."""
    base = {"^GSPC": (.52, .6, .7, .9, .3, .51, .6, .6), "BTC-USD": (.52, .6, .7, .9, .51, .3, .6, .6)}
    out = {}
    for s in e.ACTIVOS:
        a, b, c, d, x10, x20, siempre, regla = cambios.get(s, base.get(s, (.52, .55, .6, .8, .3, .3, .6, .5)))
        out[s] = {"plazos": {"1d": {"arriba": a}, "1m": {"arriba": b}, "1a": {"arriba": c}, "10a": {"arriba": d}},
                  "en_cero": {10: {"1a": x10}, 20: {"1a": x20}},
                  "reglas": {"siempre_sube": {"acierto": siempre}, "media_10_meses": {"acierto": regla},
                             "12_meses_atras": {"acierto": 0.1}}}
    return out


def _cumple(**cambios):
    return {k: v["se_cumple"] for k, v in e.lecturas(_activos(**cambios)).items()}


def test_lecturas_mecanicas():
    todo = {"L1": True, "L2": True, "L3": True, "L4": True}
    assert _cumple() == todo
    cae = (.52, .55, .6, .59, .3, .3, .6, .5)  # el porcentaje a 10 años no supera al de 1 año
    assert _cumple(**{"^N225": cae}) == todo  # 4 de 5 bastan
    assert _cumple(**{"^N225": cae, "^FTSE": cae}) == {**todo, "L1": False}
    baja_al_mes = (.52, .51, .6, .8, .3, .3, .6, .5)
    assert _cumple(**{"^N225": baja_al_mes, "^FTSE": baja_al_mes}) == {**todo, "L1": False}
    assert _cumple(**{"JPY=X": (.5, .5, .66, .5, .1, .1, .5, .5)}) == {**todo, "L2": False}
    assert _cumple(**{"JPY=X": (.5, .5, .65, .5, .1, .1, .5, .5)}) == todo
    assert _cumple(**{"EURUSD=X": (.5, .5, .34, .5, .1, .1, .5, .5)}) == {**todo, "L2": False}
    assert _cumple(**{"EURUSD=X": (.5, .5, .35, .5, .1, .1, .5, .5)}) == todo
    assert _cumple(**{"BTC-USD": (.52, .6, .7, .9, .5, .3, .6, .6)}) == {**todo, "L3": False}
    assert _cumple(**{"^GSPC": (.52, .6, .7, .9, .3, .5, .6, .6)}) == {**todo, "L3": False}
    mejora = (.52, .55, .6, .8, .3, .3, .6, .61)
    assert _cumple(**{"GC=F": mejora, "ETH-USD": mejora}) == todo  # 6 de 8 bastan
    assert _cumple(**{"^N225": mejora, "ETH-USD": mejora}) == todo and e.lecturas(_activos())["L4"]["de"] == 8
    assert _cumple(**{"GC=F": mejora, "ETH-USD": mejora, "^N225": mejora}) == {**todo, "L4": False}
    assert _cumple(**{"EURUSD=X": mejora, "GBPUSD=X": mejora, "JPY=X": mejora}) == todo  # las divisas no cuentan


def test_corre_entero_y_no_usa_nada_posterior_al_25_de_octubre(tmp_path):
    rng = np.random.default_rng(5)
    idx = pd.date_range("1985-01-01", "2026-12-31", freq="B")

    def cargar(simbolo, hasta):
        assert hasta == e.HASTA
        c = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.01, len(idx))))
        c[idx > e.HASTA] = 1e9  # si algo reservado se colara, se vería
        return pd.DataFrame({"c": c, "l": 1.0 if simbolo.endswith("=X") else c * 0.99}, index=idx)

    f = tmp_path / "r.json"
    rep = e.run(cargar, f, log=lambda *_: None)
    assert all(a["hasta"] == "2026-10-23" and a["plazos"]["1d"]["p90"] < 110 for a in rep["activos"].values())
    j = json.loads(f.read_text(encoding="utf-8"))
    assert set(j["lecturas"]) == {"L1", "L2", "L3", "L4"} and set(j["activos"]) == set(e.ACTIVOS)
    assert j["activos"]["^GSPC"]["en_cero"]["1"]["1a"] == 0
    assert j["activos"]["EURUSD=X"]["en_cero"]["2"]["1a"] < 0.2  # los mínimos de esa fuente no se usan en divisas
    assert j["comprobar_un_predictor"]["largo"]["p0"] == j["activos"]["^GSPC"]["plazos"]["1a"]["arriba"]
    corto = j["comprobar_un_predictor"]["corto"]
    assert corto["dias"] == pytest.approx(corto["apuestas"] * 420 / 22129)
