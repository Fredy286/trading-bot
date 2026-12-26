"""Estudio 74 con precios inventados: saldo con multiplicador, cobro por mantener, cierre en 0, reglas y lecturas."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.data import diarios
from tradingbot.research import study74 as e

GRATIS = {"comprar": 0.0, "vender": 0.0, "abrir_y_cerrar": 0.0}


def _serie(cierres, minimos=None, maximos=None, inicio="2000-01-03", freq="B"):
    c = np.asarray(cierres, float)
    return pd.DataFrame({"c": c, "l": c if minimos is None else np.asarray(minimos, float),
                         "h": c if maximos is None else np.asarray(maximos, float)},
                        index=pd.date_range(inicio, periods=len(c), freq=freq))


def _una(df, lado, mult, costos=GRATIS, i=0, j=None):
    """En qué quedan los 100 de una sola operación."""
    j = len(df) - 1 if j is None else j
    return float(e.por_multiplicador(df, np.array([i]), np.array([j]), lado, costos)[mult][0])


# ------------------------------------------------------------------------------------------------- una operación
def test_el_saldo_se_mueve_l_veces_lo_que_el_precio():
    df = _serie([200, 210, 220])  # +10 %
    assert [_una(df, "comprar", m) for m in e.MULTIPLICADORES] == pytest.approx([110, 120, 150, 200, 300])
    baja = _serie([200, 199, 190])  # −5 %
    assert [_una(baja, "comprar", m) for m in e.MULTIPLICADORES] == pytest.approx([95, 90, 75, 50, 0])
    assert [_una(baja, "vender", m) for m in e.MULTIPLICADORES] == pytest.approx([105, 110, 125, 150, 200])


def test_si_toca_0_se_cierra_aunque_despues_suba():
    df = _serie([100, 100, 100, 150], minimos=[100, 90, 100, 150])
    assert _una(df, "comprar", 10) == 0 and _una(df, "comprar", 5) == pytest.approx(350)
    casi = _serie([100, 100, 100, 150], minimos=[100, 90.01, 100, 150])
    assert _una(casi, "comprar", 10) == pytest.approx(600)
    sube = _serie([100, 100, 50], maximos=[100, 110, 50])
    assert _una(sube, "vender", 10) == 0 and _una(sube, "vender", 5) == pytest.approx(350)
    # el máximo no le hace nada a quien compra, ni el mínimo a quien vende
    assert _una(sube, "comprar", 2) == pytest.approx(0) and _una(casi, "vender", 1) == pytest.approx(50)


def test_cuentan_los_dias_despues_de_entrar_hasta_el_de_cerrar():
    df = _serie([100, 100, 100, 100, 100], minimos=[100, 50, 100, 80, 40])
    assert _una(df, "comprar", 2, i=1, j=3) == pytest.approx(100)  # ni el 50 del día 1 ni el 40 del día 4
    assert _una(df, "comprar", 5, i=1, j=3) == 0  # el 80 del último día sí
    assert _una(df, "comprar", 2, i=0, j=3) == 0  # el 50 del día siguiente también


def test_mantenerla_cobra_por_dia_de_calendario_y_sobre_el_total():
    costos = {"comprar": 0.03, "vender": 0.01, "abrir_y_cerrar": 0.001}
    df = _serie([100, 100], inicio="2000-01-07", freq="3D")  # de viernes a lunes: 3 noches
    noche = 3 / 365.25
    assert _una(df, "comprar", 10, costos) == pytest.approx(100 - 1000 * (0.03 * noche + 0.001))
    assert _una(df, "vender", 10, costos) == pytest.approx(100 - 1000 * (0.01 * noche + 0.001))
    assert _una(df, "comprar", 1, costos) == pytest.approx(99.9)  # al contado no cobran por noche
    assert _una(df, "vender", 1, costos) == pytest.approx(100 - 100 * (0.01 * noche + 0.001))
    cobra = {"comprar": 0.1, "vender": -0.1, "abrir_y_cerrar": 0.0}  # en cripto le pagan a quien vende
    assert _una(df, "vender", 2, cobra) == pytest.approx(100 + 200 * 0.1 * noche)


def test_el_cobro_solo_tambien_deja_en_0():
    costos = {"comprar": 0.10, "vender": 0.10, "abrir_y_cerrar": 0.0}
    un_ano = _serie([100.0] * 367, freq="D")
    assert _una(un_ano, "comprar", 10, costos, j=365) == pytest.approx(100 - 1000 * 0.1 * 365 / 365.25)
    assert _una(un_ano, "comprar", 10, costos, j=366) == 0
    # el precio baja 9 %: con ×10 quedan 10, menos lo cobrado; al día 37 el cobro se los come
    baja = _serie([100.0] + [91.0] * 60, freq="D")
    assert _una(baja, "comprar", 10, costos, j=36) == pytest.approx(10 - 1000 * 0.1 * 36 / 365.25)
    assert _una(baja, "comprar", 10, costos, j=37) == 0
    assert _una(baja, "comprar", 10, {**costos, "abrir_y_cerrar": 0.01}, j=1) == 0


def _a_mano(df, i, j, lado, mult, costos):
    """La misma operación, día por día y sin atajos."""
    cierre, malo = df["c"].tolist(), df["l" if lado == "comprar" else "h"].tolist()
    dia, signo = [x.toordinal() for x in df.index], 1 if lado == "comprar" else -1
    ano = 0 if (mult == 1 and lado == "comprar") else costos[lado]
    for t in range(i + 1, j + 1):
        cobrado = 100 * mult * (costos["abrir_y_cerrar"] + ano * (dia[t] - dia[i]) / 365.25)
        if 100 + 100 * mult * signo * (malo[t] / cierre[i] - 1) - cobrado <= 1e-9:
            return 0.0
        saldo = 100 + 100 * mult * signo * (cierre[t] / cierre[i] - 1) - cobrado
    return saldo


def _azar(n, semilla, freq="B"):
    rng = np.random.default_rng(semilla)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, n)))
    return _serie(c, c * (1 - rng.uniform(0, 0.02, n)), c * (1 + rng.uniform(0, 0.02, n)), freq=freq)


@pytest.mark.parametrize("lado", ["comprar", "vender"])
def test_todas_las_operaciones_sueltas_como_a_mano(lado, monkeypatch):
    monkeypatch.setattr(e, "REPETICIONES", 5)
    df, costos = _azar(420, 3), {"comprar": 0.11, "vender": 0.07, "abrir_y_cerrar": 0.001}
    r = e.sueltas(df, costos)[lado]
    assert set(r) == {"1s", "1m", "3m", "1a"}
    dias = list(df.index)
    for plazo, salto in (("1s", pd.DateOffset(weeks=1)), ("1m", pd.DateOffset(months=1)),
                         ("3m", pd.DateOffset(months=3)), ("1a", pd.DateOffset(years=1))):
        fechas = [dia + salto for dia in dias]
        ventas = [(i, sum(d <= f for d in dias) - 1) for i, f in enumerate(fechas) if f <= dias[-1]]
        for mult in e.MULTIPLICADORES:
            q = [_a_mano(df, i, j, lado, mult, costos) for i, j in ventas]
            x = r[plazo][mult]
            assert x["operaciones"] == len(q) and x["ganancia_media"] == pytest.approx(np.mean(q) - 100)
            assert x["mediana"] == pytest.approx(np.median(q))
            assert x["ganan"] == pytest.approx(np.mean([v > 100 for v in q]))
            assert x["en_cero"] == pytest.approx(np.mean([v == 0 for v in q]))
            mejores = int(np.ceil(0.05 * len(q)))
            assert x["ganancia_media_sin_el_5_mejor"] == pytest.approx(np.mean(sorted(q)[:-mejores]) - 100)


# ------------------------------------------------------------------------------------------- una operación al mes
def test_una_operacion_al_mes_como_a_mano(monkeypatch):
    monkeypatch.setattr(e, "REPETICIONES", 5)
    df, costos = _azar(1100, 5, freq="D"), {"comprar": 0.11, "vender": -0.11, "abrir_y_cerrar": 0.001}
    r = e.mensuales(df, costos)
    ultimo = [max(t for t in range(len(df)) if (df.index[t].year, df.index[t].month) == ym)
              for ym in sorted({(d.year, d.month) for d in df.index})]
    # el último mes de la serie está a medias, pero es de antes de HASTA: su último cierre cuenta como fin de mes
    v = [df["c"].iloc[t] for t in ultimo]
    assert r["meses"] == len(v) - 13
    for regla, compra in (("siempre_comprar", lambda k: True), ("12_meses_atras", lambda k: v[k] > v[k - 12]),
                          ("media_10_meses", lambda k: v[k] > np.mean(v[k - 9:k + 1]))):
        lados = ["comprar" if compra(k) else "vender" for k in range(12, len(v) - 1)]
        for mult in (1, 10):
            q = [_a_mano(df, ultimo[k], ultimo[k + 1], lado, mult, costos) for k, lado in enumerate(lados, 12)]
            x = r[regla][mult]
            anos = [sum(q[n:n + 12]) - 1200 for n in range(len(q) - 11)]
            assert x["ganancia_media"] == pytest.approx(np.mean(q) - 100) and x["operaciones"] == len(q)
            assert x["anos_con_ganancia"] == pytest.approx(np.mean([a > 0 for a in anos]))
            assert x["ano_de_en_medio"] == pytest.approx(np.median(anos))
        assert regla == "siempre_comprar" or len(set(lados)) == 2  # la prueba usa los dos lados


def test_el_mes_sin_terminar_queda_fuera():
    idx = pd.DatetimeIndex(["2026-08-28", "2026-08-31", "2026-09-29", "2026-10-01", "2026-10-23"])
    assert list(e.fines_de_mes(idx)) == [1, 2]
    assert list(e.fines_de_mes(pd.DatetimeIndex(["2026-08-31", "2026-09-01", "2026-09-30"]))) == [0, 2]


# --------------------------------------------------------------------------------------------- intervalo y veredicto
def test_el_intervalo_es_el_de_bloques_seguidos_hecho_a_mano(monkeypatch):
    monkeypatch.setattr(e, "REPETICIONES", 400)
    x = np.random.default_rng(2).normal(1, 5, 53)
    rng, medias = np.random.default_rng(74), []
    for fila in rng.integers(0, 53, (400, 6)):  # 53 días en bloques de 10: 6 bloques
        medias.append(np.mean([x[(ini + k) % 53] for ini in fila for k in range(10)]))
    assert e.intervalo(x, 10) == pytest.approx([np.quantile(medias, 0.025), np.quantile(medias, 0.975)])
    assert e.intervalo(np.full(9, 3.0), 100) == pytest.approx([3, 3])  # un bloque más largo que la serie


def test_los_bloques_son_de_un_ano_y_de_dos_en_las_operaciones_de_un_ano(monkeypatch):
    vistos = []
    monkeypatch.setattr(e, "resumen", lambda q, bloque: vistos.append(bloque) or {})
    e.sueltas(_azar(1000, 1, freq="D"), GRATIS)
    assert vistos == ([366] * 15 + [731] * 5) * 2  # 365,6 días de mercado por año; por lado: 1s, 1m, 3m y 1a


@pytest.mark.parametrize("ganan, ic, esperado", [
    (0.7, [0.1, 5], "rentable"), (0.5, [0.1, 5], "solo en promedio"), (0.9, [0.0, 5], "sin demostrar"),
    (0.2, [-3, 0.0], "sin demostrar"), (0.2, [-3, -0.1], "pierde")])
def test_veredicto(ganan, ic, esperado):
    assert e.veredicto(ganan, ic) == esperado


def test_la_ganancia_sin_el_5_mejor_quita_las_mejores():
    q = np.r_[np.zeros(95), np.full(5, 5000.0)]
    r = e.resumen(q, 10)
    assert r["ganancia_media"] == pytest.approx(150) and r["ganancia_media_sin_el_5_mejor"] == -100
    assert r["ganan"] == 0.05 and r["en_cero"] == 0.95 and r["mediana"] == 0


# ------------------------------------------------------------------------------------------------- lecturas y corrida
def _act(cambios=()):
    """Todas las casillas con ganancia demostrada y mayoría ganadora, salvo los cambios (símbolo, ruta, valores)."""
    act = {}
    for s in e.ACTIVOS:
        def celda():
            return {"ganan": 0.6, "ic95": [1.0, 2.0]}
        act[s] = {"costo_bajo": {
            "sueltas": {lado: {"1a": {m: celda() for m in e.MULTIPLICADORES}} for lado in e.LADOS},
            "mensuales": {r: {10: celda()} for r in e.REGLAS}}}
    for s, ruta, v in cambios:
        x = act[s]["costo_bajo"]
        for paso in ruta:
            x = x[paso]
        x.update(v)
    return act


def test_lecturas_mecanicas():
    acciones = ["^GSPC", "^IXIC", "^N225", "^FTSE", "^GDAXI"]
    divisas = ["EURUSD=X", "GBPUSD=X", "JPY=X"]
    no = {"ic95": [0.0, 2.0]}
    contado, x10 = ("sueltas", "comprar", "1a", 1), ("sueltas", "comprar", "1a", 10)
    baja = ("sueltas", "vender", "1a", 10)
    r = e.lecturas(_act())
    assert [r[k]["se_cumple"] for k in ("R1", "R2", "R3", "R4", "R5")] == [False] * 5
    sin_divisas = [(s, contado, no) for s in divisas]
    assert e.lecturas(_act(sin_divisas))["R1"]["se_cumple"]
    assert e.lecturas(_act(sin_divisas + [("^N225", contado, no)]))["R1"]["se_cumple"]  # 4 de 5
    assert not e.lecturas(_act(sin_divisas + [(s, contado, no) for s in acciones[:2]]))["R1"]["se_cumple"]
    assert not e.lecturas(_act(sin_divisas[:2]))["R1"]["se_cumple"]
    todos = list(e.ACTIVOS)
    assert len(todos) == 11
    for lectura, ruta, v, minimo in (("R2", x10, {"ganan": 0.49}, 9), ("R3", x10, no, 8)):
        assert e.lecturas(_act([(s, ruta, v) for s in todos[:minimo]]))[lectura]["se_cumple"]
        assert not e.lecturas(_act([(s, ruta, v) for s in todos[:minimo - 1]]))[lectura]["se_cumple"]
    assert not e.lecturas(_act([(s, x10, {"ganan": 0.5}) for s in todos]))["R2"]["se_cumple"]
    assert e.lecturas(_act([(s, baja, no) for s in todos]))["R4"]["se_cumple"]
    assert not e.lecturas(_act([(s, baja, no) for s in todos[1:]]))["R4"]["se_cumple"]
    r1, r2 = ("mensuales", "media_10_meses", 10), ("mensuales", "12_meses_atras", 10)
    dos = [(s, r, no) for s in todos[:8] for r in (r1, r2)]
    assert e.lecturas(_act(dos))["R5"]["se_cumple"] and not e.lecturas(_act(dos[:-1]))["R5"]["se_cumple"]


# ------------------------------------------------------------------------------------------------- informativo
def test_cerrar_al_perder_la_mitad():
    peor, final = np.array([-0.05, -0.0499, -0.2, -0.01]), np.array([0.3, 0.3, 0.1, -0.02])
    assert list(e.quedan(peor, final, 10, 0.0, cierre=0.5)) == pytest.approx([50, 400, 50, 80])
    assert list(e.quedan(peor, final, 10, 0.0)) == pytest.approx([400, 400, 0, 80])


def test_la_tarifa_corregida_solo_cambia_los_indices():
    x = e.iq_corregido("^FTSE")
    assert (100 * x["comprar"], 100 * x["vender"]) == pytest.approx((10.585, 7.4095)) and x["abrir_y_cerrar"] == 0.0002
    assert all(e.iq_corregido(s) == e.costos(s)["iq_option"] for s in e.ACTIVOS if e.ACTIVOS[s][1] != "acciones")


def test_el_cobro_maximo_es_lo_que_sube_el_precio():
    sube = _serie(100 * np.exp(0.10 * np.arange(1500) / 365.25), freq="D")
    assert all(e.costo_maximo(sube, m) == pytest.approx(np.exp(0.10) - 1, abs=0.002) for m in (2, 5))
    assert e.costo_maximo(_serie(np.linspace(100, 50, 800), freq="D"), 2) == 0


def test_por_ano_de_compra():
    df = _serie(np.r_[np.full(366, 100.0), np.full(366, 200.0), np.full(400, 50.0)], inicio="2020-01-01", freq="D")
    r = e.por_ano_de_compra(df, GRATIS)
    assert r[2020][2] == {"ganancia_media": pytest.approx(200), "en_cero": 0}  # de 100 a 200 con ×2
    assert r[2021][1]["ganancia_media"] < 0 and r[2021][5]["en_cero"] > 0.9
    assert set(r) == {2020, 2021, 2022}


def test_cinco_anos_con_todo_multiplica_los_saldos():
    sube = _serie(100 * np.exp(0.10 * np.arange(366 * 5 + 40) / 365.25), inicio="2001-01-01", freq="D")
    r = e.cinco_anos_con_todo(sube, GRATIS)
    ultima = pd.Timestamp("2001-01-01") + pd.Timedelta(days=366 * 5 + 39) - pd.DateOffset(years=5)
    assert r[1]["casos"] == (ultima - pd.Timestamp("2001-01-01")).days + 1  # solo si caben los cinco años
    assert r[1]["mediana"] == pytest.approx(100 * np.exp(0.5), rel=1e-3)
    assert r[2]["mediana"] == pytest.approx(100 * (2 * np.exp(0.1) - 1) ** 5, rel=2e-3)
    v = np.r_[np.full(1000, 100.0), np.full(1200, 85.0)]  # una sola caída del 15 % en los cinco años
    r = e.cinco_anos_con_todo(_serie(v, inicio="2001-01-01", freq="D"), GRATIS)
    assert r[10]["en_cero"] == 1 and r[5]["en_cero"] == 0 and r[5]["mediana"] == pytest.approx(25)
    assert r[1]["ganan"] == 0 and r[1]["mediana"] == pytest.approx(85)


def test_informativo_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(e, "REPETICIONES", 5)

    def carga(s, hasta, maximo):
        df = _azar(2200, len(s), freq="D")
        df.index = pd.date_range(end="2026-10-25", periods=len(df))
        return df

    monkeypatch.setattr(e, "MINIMOS_DESDE", {"^GSPC": "2024-06-01"})
    e.informativo(cargar=carga, salida=tmp_path / "i.json")
    d = json.loads((tmp_path / "i.json").read_text(encoding="utf-8"))["activos"]
    assert set(d) == set(e.ACTIVOS) and "por_ano_de_compra" in d["ETH-USD"] and "costo_de_hoy" in d["^IXIC"]
    todas, pocas = (d["^GSPC"][x]["2"]["operaciones"] for x in ("costo_de_hoy", "minimos_de_verdad"))
    assert todas == 2200 - 365 and pocas == (pd.Timestamp("2025-10-25") - pd.Timestamp("2024-06-01")).days + 1
    x = d["^FTSE"]
    assert x["si_cierra_al_perder_la_mitad"]["20"]["cerradas"] > 0.5
    assert set(x["costo_anual_maximo"]) == {"2", "5", "10"} and x["cinco_anos_con_todo"]["iq_option"]["1"]["casos"] > 0


def test_el_maximo_se_limpia_y_en_divisas_no_se_usa():
    df = _serie([100, 100, 100], minimos=[90, 90, 90], maximos=[110, np.nan, 95])
    assert list(e.limpiar(df, divisa=False)["h"]) == [110, 100, 100]
    x = e.limpiar(df, divisa=True)
    assert list(x["h"]) == [100, 100, 100] and list(x["l"]) == [100, 100, 100]


def test_los_costos_son_los_del_pre_registro():
    def tres(s, caso):
        return tuple(round(100 * x, 4) for x in e.costos(s)[caso].values())

    assert tuple(e.costos("^FTSE")["costo_bajo"]) == ("comprar", "vender", "abrir_y_cerrar")
    assert [tres(s, "costo_bajo") for s in ("^N225", "GC=F", "JPY=X", "BTC-USD", "ETH-USD")] == [
        (2.5, 2.5, 0.02), (2.5, 2.5, 0.02), (0.3, 0.3, 0.02), (6, -6, 0.04), (6, -6, 0.04)]
    assert [tres(s, "iq_option") for s in ("^N225", "GC=F", "JPY=X", "BTC-USD", "ETH-USD")] == [
        (16, 11, 0.02), (12.1, 3.2, 0.02), (0.9, 1, 0.02), (9, 7, 0.04), (14, 11, 0.04)]
    assert all(tres(s, "sin_costos") == (0, 0, 0) for s in e.ACTIVOS)


def test_leer_con_maximo_y_sin_el():
    vela = {"close": [2], "low": [1], "high": [3]}
    raw = json.dumps({"chart": {"result": [{"meta": {"exchangeTimezoneName": "UTC"}, "timestamp": [86400 * 9000],
                                            "indicators": {"quote": [vela]}}]}}).encode()
    assert list(diarios.leer(raw).columns) == ["c", "l"]
    assert diarios.leer(raw, maximo=True).iloc[0].to_dict() == {"c": 2.0, "l": 1.0, "h": 3.0}


def test_run_completo_con_datos_inventados(tmp_path, monkeypatch):
    monkeypatch.setattr(e, "REPETICIONES", 20)
    pedidos = []

    def carga(s, hasta, maximo):
        pedidos.append((s, hasta, maximo))
        df = _azar(1300, len(pedidos), freq="D")
        df.index = pd.date_range(end="2026-10-30", periods=len(df))  # 5 días de más: no se usan
        return df

    r = e.run(cargar=carga, salida=tmp_path / "x" / "r.json", log=lambda *_: None)
    assert [p[0] for p in pedidos] == list(e.ACTIVOS) and all(p[1:] == (e.HASTA, True) for p in pedidos)
    assert "^SP500TR" not in e.ACTIVOS and all(x["hasta"] == "2026-10-25" for x in r["activos"].values())
    d = json.loads((tmp_path / "x" / "r.json").read_text(encoding="utf-8"))
    btc = d["activos"]["BTC-USD"]
    assert btc["costo_bajo"]["sueltas"]["comprar"]["1a"]["10"]["operaciones"] == 1295 - 365
    assert set(d["lecturas"]) == {"R1", "R2", "R3", "R4", "R5"} and btc["costos"]["iq_option"]["comprar"] == 0.09
    bajo, iq, sin = (btc[x]["sueltas"]["comprar"]["1a"] for x in ("costo_bajo", "iq_option", "sin_costos"))
    assert iq["2"]["ganancia_media"] < bajo["2"]["ganancia_media"] < sin["2"]["ganancia_media"]  # cada uno, sus costos
    assert sin["1"]["ganancia_media"] - bajo["1"]["ganancia_media"] == pytest.approx(0.04)
    contado = [btc[x]["mensuales"]["siempre_comprar"]["1"] for x in ("costo_bajo", "iq_option")]
    assert contado[0] == contado[1]
