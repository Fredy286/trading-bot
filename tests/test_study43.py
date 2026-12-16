"""Estudio 43: señales de BTC 1 min con p ≥ 0,60 juzgadas con el promedio de Binance, Bybit y OKX (nota de
procedimiento del 2026-12-16, docs/01). Datos SINTÉTICOS (nunca el registro real, sellado, ni descargas).

Bordes calculados a mano con `metrics` (equilibrio 1/1,85 = 0,540541):
- 300 operaciones decididas: 180 aciertos pasan (p = 0,0219, Wilson 0,54364); 179 → p = 0,0288 < 0,05 pero Wilson
  0,54027 < equilibrio («pasa» con un solo criterio en contra → no pasa); 177 → p = 0,04799; 176 → p = 0,06081.
- 299 decididas + 1 empate = 300 operaciones (el empate cuenta para el mínimo); 299 sin empate → solo falla el mínimo.
"""

import json

import numpy as np
import pandas as pd
import pytest
import requests

from tradingbot import cli
from tradingbot.research import dias_perdidos
from tradingbot.research import study43 as s43
from tradingbot.research.metrics import binom_pvalue_greater, wilson
from tradingbot.research.sin_evaluar import SinEvaluar

HOY = pd.Timestamp("2027-01-20", tz="UTC")
DIA = pd.Timedelta(days=1)


# ------------------------------------------------------------------------------------------------ ayudas
def _fila(v, lado="CALL", p=0.62, marca=True, r="gana", modelo=None, ev=0.05):
    return {"vela": pd.Timestamp(v).isoformat(), "lado": lado, "p": p, "umbral_060": marca, "ev85": ev, "ev87": ev,
            "cuarto_hora": False, "resultado": r, "modelo": modelo or s43.MODELO}


def _registro(tmp, dias=85, por_dia=4, saltar=(), sin_resultado=0, inicio=None):
    """`por_dia` señales p ≥ 0,60 (a las 10:00 + 7·j min, CALL/PUT alternos) y, además, filas que NO cuentan: p < 0,60,
    otro modelo y EV < 0,02 (cada una en su propia vela)."""
    tmp.mkdir(parents=True, exist_ok=True)
    ini = inicio or s43.INICIO
    for d in pd.date_range(ini, ini + pd.Timedelta(days=dias), freq="D", inclusive="left"):
        if f"{d:%Y-%m-%d}" in saltar:
            continue
        filas = [_fila(d + pd.Timedelta(hours=10, minutes=7 * j), "CALL" if j % 2 == 0 else "PUT")
                 for j in range(por_dia)]
        filas += [_fila(d + pd.Timedelta(hours=11, minutes=7 * j), r=None) for j in range(sin_resultado)]
        filas.append(_fila(d + pd.Timedelta(hours=14), p=0.58, marca=False))
        filas.append(_fila(d + pd.Timedelta(hours=15), modelo="otro"))
        filas.append(_fila(d + pd.Timedelta(hours=16), ev=0.0199))
        (tmp / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas), encoding="utf-8")
    return tmp


def _cargador(movs: dict, base=None, faltan=None, error=None):
    """Cargador sintético. `movs`: {vela: {bolsa: cambio de t a t + 1}}; el resto de los minutos a precio fijo.
    `faltan`: {(bolsa, 'AAAA-MM-DD')} sin publicar (FileNotFoundError); `error`: bolsa que falla con RuntimeError."""
    base = base or {"binance": 100.0, "bybit": 100.5, "okx": 99.5}
    llamadas = []

    def cargar(v, d):
        llamadas.append((v, f"{d:%Y-%m-%d}"))
        if error == v:
            raise RuntimeError("red caída")
        if faltan and (v, f"{d:%Y-%m-%d}") in faltan:
            raise FileNotFoundError(f"{v} sin {d:%Y-%m-%d}")
        idx = pd.date_range(d, d + DIA, freq="min", inclusive="left")
        s = pd.Series(base[v], index=idx, dtype=float)
        for t, m in movs.items():
            t1 = t + pd.Timedelta(minutes=1)
            if v in m and d <= t1 < d + DIA:
                if m[v] is None:
                    s = s.drop(t1)
                else:
                    s[t1] = base[v] + m[v]
        return s
    cargar.llamadas = llamadas
    return cargar


def _df(resultados_comp, lados=None, vela0="2026-11-03 10:00"):
    """Señales a 7 min entre sí y los cambios del compuesto que dan cada resultado ('gana'/'pierde'/'empate')."""
    n = len(resultados_comp)
    v = pd.date_range(pd.Timestamp(vela0, tz="UTC"), periods=n, freq="7min")
    lados = lados or ["CALL"] * n
    movs = {}
    for t, r, lado in zip(v, resultados_comp, lados):
        s = 1 if lado == "CALL" else -1
        d = {"gana": s, "pierde": -s, "empate": 0}[r]
        movs[t] = {b: float(d) for b in s43.VENUES}
    df = pd.DataFrame({"vela": v, "lado": lados, "resultado": ["gana"] * n, "p": 0.62, "umbral_060": True})
    return df, movs


def _closes(movs, dias=None, **kw):
    c = _cargador(movs, **kw)
    dias = dias or sorted({pd.Timestamp(t).normalize() for t in movs})
    out = {}
    for b in s43.VENUES:
        x = pd.concat([c(b, d) for d in dias])
        out[b] = x[~x.index.duplicated()]
    return out


# ------------------------------------------------------------------------------------------------ constantes
def test_constantes():
    assert s43.EQ == pytest.approx(0.5405405, abs=1e-6) and s43.ALFA == 0.05 and s43.MIN_OPS == 300
    assert s43.PAGO == 0.85 and s43.MARGEN == 0.02 and s43.MODELO == "BTCUSDT-anticipada-k50-L10-35b764"
    assert s43.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s43.FIN_BASE == pd.Timestamp("2027-01-19", tz="UTC")
    assert s43.FIN_MAX == pd.Timestamp("2027-07-19", tz="UTC")  # última vela posible: 2027-07-18
    assert s43.VENUES == ("binance", "bybit", "okx")
    assert s43.SALIDA == s43.Path("results/estudio43/confirmacion.json")
    assert s43.REGISTRO == s43.Path("results/registro/btc")


def test_bordes_a_mano():
    eq = 1 / 1.85
    assert binom_pvalue_greater(180, 300, eq) < 0.05 and wilson(180, 300)[0] > eq
    assert binom_pvalue_greater(179, 300, eq) < 0.05 and wilson(179, 300)[0] < eq
    assert binom_pvalue_greater(177, 300, eq) == pytest.approx(0.04799, abs=1e-4)
    assert binom_pvalue_greater(176, 300, eq) == pytest.approx(0.06081, abs=1e-4)


@pytest.mark.parametrize("w,n,empates,pasa,crit", [
    (180, 300, 0, True, (True, True, True)),
    (179, 300, 0, False, (True, True, False)),    # un solo criterio en contra
    (177, 300, 0, False, (True, True, False)),
    (176, 300, 0, False, (True, False, False)),
    (180, 299, 1, True, (True, True, True)),      # 300 operaciones contando el empate
    (180, 299, 0, False, (False, True, True)),    # 299: solo falla el mínimo
])
def test_criterios_en_el_borde(w, n, empates, pasa, crit):
    res = ["gana"] * w + ["pierde"] * (n - w) + ["empate"] * empates
    df, movs = _df(res, ["CALL" if i % 2 else "PUT" for i in range(len(res))])
    r = s43.evaluar(df, _closes(movs))
    assert (r["operaciones"], r["sin_empate"], r["aciertos"], r["empates"]) == (n + empates, n, w, empates)
    assert tuple(r["criterios"].values()) == crit and r["pasa"] is pasa
    assert list(r["criterios"]) == ["min_300", "binomial_p_menor_005", "wilson_mayor_equilibrio"]
    assert r["p_binomial"] == pytest.approx(binom_pvalue_greater(w, n, 1 / 1.85))
    assert r["wilson95"][0] == pytest.approx(wilson(w, n)[0])
    assert r["acierto"] == pytest.approx(w / n)
    assert r["ev_pago_85"] == pytest.approx((0.85 * w - (n - w)) / (n + empates))


def test_todo_empate_y_vacio():
    df, movs = _df(["empate"] * 5)
    r = s43.evaluar(df, _closes(movs))
    assert r["operaciones"] == 5 and r["sin_empate"] == 0 and r["pasa"] is False
    assert r["criterios"] == {"min_300": False, "binomial_p_menor_005": False, "wilson_mayor_equilibrio": False}
    r = s43.evaluar(df.iloc[:0], _closes(movs))
    assert r["operaciones"] == 0 and r["pasa"] is False and r["informativo"] == {}


# ------------------------------------------------------------------------------------------------ compuesto
def test_compuesto_es_el_promedio_y_no_binance():
    t = pd.Timestamp("2026-11-03 10:00", tz="UTC")
    # CALL; Binance sube 3, Bybit y OKX bajan 2 cada una: promedio −1/3 → pierde con el compuesto, gana con Binance
    movs = {t: {"binance": 3.0, "bybit": -2.0, "okx": -2.0}}
    df = pd.DataFrame({"vela": [t], "lado": ["CALL"], "resultado": ["gana"]})
    r = s43.evaluar(df, _closes(movs))
    assert (r["aciertos"], r["sin_empate"]) == (0, 1)
    inf = r["informativo"]
    assert inf["por_bolsa"]["binance"]["aciertos"] == 1 and inf["por_bolsa"]["okx"]["aciertos"] == 0
    assert inf["binance_igual_compuesto"] == 0.0 and inf["acierto_binance_cuando_no_coinciden"] == 1.0
    assert inf["acierto_compuesto_cuando_no_coinciden"] == 0.0
    assert inf["registro_igual_binance_1m"] == 1.0


@pytest.mark.parametrize("cambio,res", [(0.0149, "empate"), (0.0151, "gana"), (-0.0151, "pierde"), (-0.0149, "empate")])
def test_umbral_de_empate_0005_en_el_promedio(cambio, res):
    """Empate si |d| < 0,005 en el PROMEDIO: todas las bolsas suben `cambio`/3."""
    t = pd.Timestamp("2026-11-03 10:00", tz="UTC")
    movs = {t: {"binance": cambio, "bybit": 0.0, "okx": 0.0}}
    df = pd.DataFrame({"vela": [t], "lado": ["CALL"], "resultado": ["gana"]})
    r = s43.evaluar(df, _closes(movs))
    assert (r["aciertos"], r["sin_empate"], r["empates"]) == {"gana": (1, 1, 0), "pierde": (0, 1, 0),
                                                               "empate": (0, 0, 1)}[res]


def test_falta_una_bolsa_no_se_cuenta():
    t = pd.Timestamp("2026-11-03 10:00", tz="UTC")
    u = t + pd.Timedelta(minutes=7)
    movs = {t: {"binance": 1.0, "bybit": 1.0, "okx": None}, u: {b: 1.0 for b in s43.VENUES}}
    df = pd.DataFrame({"vela": [t, u], "lado": ["CALL", "CALL"], "resultado": ["gana", "gana"]})
    r = s43.evaluar(df, _closes(movs))
    assert r["operaciones"] == 1 and r["sin_compuesto"] == 1 and r["senales"] == 2


def test_cruce_de_medianoche_usa_el_dia_siguiente():
    t = pd.Timestamp("2026-11-03 23:59", tz="UTC")
    assert s43.dias_necesarios(pd.Series([t])) == [pd.Timestamp("2026-11-03", tz="UTC"),
                                                  pd.Timestamp("2026-11-04", tz="UTC")]
    movs = {t: {b: -1.0 for b in s43.VENUES}}
    df = pd.DataFrame({"vela": [t], "lado": ["PUT"], "resultado": ["gana"]})
    c = _closes(movs, dias=s43.dias_necesarios(df["vela"]))
    r = s43.evaluar(df, c)
    assert (r["operaciones"], r["aciertos"]) == (1, 1)


# ------------------------------------------------------------------------------------------------ señales
def test_cargar_es_la_seleccion_del_21(tmp_path):
    reg = tmp_path / "btc"
    reg.mkdir()
    filas = [
        _fila("2026-11-01 10:00"), _fila("2026-11-01 10:00", r="pierde"),        # duplicado: queda uno
        _fila("2026-11-01 10:07", p=0.6, marca=False),                          # p redondeada 0,6 sin la marca: fuera
        _fila("2026-11-01 10:14", p=0.5999, marca=True),                        # la marca manda: dentro
        _fila("2026-11-01 10:21", p=0.61, marca=None),                          # sin marca: p guardada
        _fila("2026-11-01 10:28", p=0.59, marca=None),
        _fila("2026-11-01 10:35", ev=0.02 - 1e-10),                              # EV en el borde: dentro
        _fila("2026-11-01 10:42", ev=0.0199),                                    # fuera
        _fila("2026-11-01 10:49", modelo="otro"),
        _fila("2026-10-25 23:59"),                                               # antes del inicio
        _fila("2027-02-03 10:00"),                                               # después del 2027-01-18: dentro
        _fila("2026-11-01 10:56", r=None),                                       # sin resultado: dentro, aparte
    ]
    (reg / "2026-11-01.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas), encoding="utf-8")
    df = s43.cargar(reg)
    got = [f"{t:%m-%d %H:%M}" for t in df["vela"]]
    assert got == ["11-01 10:00", "11-01 10:14", "11-01 10:21", "11-01 10:35", "11-01 10:56", "02-03 10:00"]


def test_cargar_sin_dias_perdidos(tmp_path):
    reg = _registro(tmp_path / "btc", dias=3)
    (reg / "perdidos.txt").write_text("2026-10-27  # declarado por el registro diario\n", encoding="utf-8")
    df = s43.cargar(reg)
    assert sorted({f"{t:%Y-%m-%d}" for t in df["vela"]}) == ["2026-10-26", "2026-10-28"]


# ------------------------------------------------------------------------------------------------ fin de muestra
def _sen(n_antes, despues=()):
    v = list(pd.date_range("2026-11-01", periods=n_antes, freq="7min", tz="UTC"))
    v += [pd.Timestamp(x, tz="UTC") for x in despues]
    return pd.DataFrame({"vela": v, "resultado": ["pierde"] * len(v)})


def _registrados(hasta):
    return {f"{d:%Y-%m-%d}" for d in pd.date_range(s43.INICIO, pd.Timestamp(hasta, tz="UTC"), freq="D")}


def test_fin_base_con_300():
    assert s43.fin_de_muestra(_sen(300), set()) == (s43.FIN_BASE, "base")


def test_fin_ampliado_el_dia_exacto():
    df = _sen(298, ["2027-01-19 08:00", "2027-01-21 23:59", "2027-01-22 00:00"])
    assert s43.fin_de_muestra(df, _registrados("2027-02-01")) == (pd.Timestamp("2027-01-22", tz="UTC"), "ampliada")


def test_fin_incompleto_si_falta_un_dia():
    df = _sen(298, ["2027-01-19 08:00", "2027-01-21 23:59"])
    fin, motivo = s43.fin_de_muestra(df, _registrados("2027-01-20"))
    assert fin is None and "2027-01-21" in motivo


def test_fin_cuenta_solo_con_resultado_nunca_si_ganan():
    df = _sen(300)
    df.loc[0, "resultado"] = None
    fin, _ = s43.fin_de_muestra(df, _registrados("2027-01-18"))
    assert fin is None  # 299 con resultado
    df.loc[0, "resultado"] = "empate"
    assert s43.fin_de_muestra(df, set())[0] == s43.FIN_BASE


def test_fin_tope_a_los_6_meses():
    assert s43.fin_de_muestra(_sen(10), _registrados("2027-07-30")) == (s43.FIN_MAX, "tope")
    assert s43.fin_de_muestra(_sen(299, ["2027-07-18 23:59"]), _registrados("2027-07-30")) == (s43.FIN_MAX, "ampliada")
    assert s43.fin_de_muestra(_sen(299, ["2027-07-19 00:00"]), _registrados("2027-07-30")) == (s43.FIN_MAX, "tope")


# ------------------------------------------------------------------------------------------------ corrida
def _movs_de_registro(reg, ganan_cada=5):
    """Compuesto: de cada 5 señales ganan 3 (60 %); Binance va siempre a favor."""
    df = s43.cargar(reg)
    movs = {}
    for i, (t, lado) in enumerate(zip(df["vela"], df["lado"])):
        s = 1.0 if lado == "CALL" else -1.0
        gana = i % ganan_cada < 3
        movs[t] = {"binance": 9 * s, "bybit": (-9 * s) if not gana else 0.0, "okx": (-9 * s) if not gana else 0.0}
    return movs


def test_puerta_de_fecha_antes_de_leer(tmp_path, monkeypatch):
    def nada(*a, **k):
        raise AssertionError("leyó")
    monkeypatch.setattr(s43, "cargar", nada)
    monkeypatch.setattr(s43, "presentes", nada)
    with pytest.raises(SystemExit, match="no antes"):
        s43.run(tmp_path / "r", tmp_path / "o.json", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), cargador=nada)
    if pd.Timestamp.now(tz="UTC") < s43.FIN_BASE:  # como la cola: sin argumentos y con el reloj real
        with pytest.raises(SystemExit, match="no antes"):
            s43.run()
    assert not (tmp_path / "o.json").exists()


def test_corrida_completa_y_evaluacion_unica(tmp_path, monkeypatch):
    reg = _registro(tmp_path / "btc", sin_resultado=1)  # 85 días × 4 = 340 con resultado
    (reg / "perdidos.txt").write_text("2026-10-20  # fuera\n2026-12-01  # dentro\n2027-03-01  # fuera\n",
                                      encoding="utf-8")
    (reg / "2026-12-01.jsonl").unlink()
    movs = _movs_de_registro(reg)
    car = _cargador(movs)
    out = tmp_path / "e43" / "confirmacion.json"
    msgs = []
    rep = s43.run(reg, out, hoy=HOY, cargador=car, log=msgs.append)
    assert rep["muestra"] == "base" and rep["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    assert rep["senales"] == 84 * 4 and rep["sin_resultado"] == 84 and rep["operaciones"] == 336
    w = 3 * 84  # de las 5 filas de cada día (4 con resultado y la de las 11:00 sin él) ganan las 3 primeras
    assert rep["aciertos"] == w and rep["acierto"] == pytest.approx(w / 336)
    assert rep["informativo"]["por_bolsa"]["binance"]["acierto"] == 1.0
    assert rep["veredicto"] == ("CONFIRMA" if rep["pasa"] else "NO CONFIRMA")
    assert rep["pasa"] == (binom_pvalue_greater(w, 336, 1 / 1.85) < 0.05 and wilson(w, 336)[0] > 1 / 1.85)
    assert rep["dias_perdidos"] == ["2026-12-01"] and rep["dias_sin_datos_por_bolsa"] == {b: [] for b in s43.VENUES}
    assert json.loads(out.read_text())["aciertos"] == w
    assert set(v for v, _ in car.llamadas) == set(s43.VENUES)
    # segunda corrida: ni lee el registro ni descarga
    monkeypatch.setattr(s43, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("leyó")))
    assert s43.run(reg, out, hoy=HOY, cargador=lambda *a: (_ for _ in ()).throw(AssertionError("bajó"))) is None


def test_muestra_incompleta_solo_informa_el_conteo(tmp_path):
    reg = _registro(tmp_path / "btc", por_dia=3)  # 255 < 300; el 2027-01-19 aún no está registrado
    out = tmp_path / "o.json"
    msgs = []
    assert s43.run(reg, out, hoy=HOY, cargador=lambda *a: (_ for _ in ()).throw(AssertionError("bajó")),
                   log=msgs.append) is None
    assert "255 señales" in msgs[-1] and "2027-01-19" in msgs[-1] and not out.exists()


def test_muestra_ampliada_espera_su_final(tmp_path):
    # 85·3 = 255 hasta el 2027-01-18; +15 días (01-19 → 02-02) = 300: la muestra termina con la vela del 02-02
    reg = _registro(tmp_path / "btc", dias=101, por_dia=3)  # registrado hasta el 2027-02-04
    car = _cargador(_movs_de_registro(reg))
    msgs = []
    assert s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-02 23:59", tz="UTC"), cargador=car,
                   log=msgs.append) is None
    assert "termina el 2027-02-02" in msgs[-1] and not (tmp_path / "o.json").exists()
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-03", tz="UTC"), cargador=car)
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"] == ["2026-10-26", "2027-02-02"]
    assert rep["operaciones"] == 300 and rep["senales"] == 300


@pytest.mark.parametrize("dia", ["2026-10-26", "2027-01-18"])
def test_dias_faltantes_primero_y_ultimo(tmp_path, dia):
    reg = _registro(tmp_path / "btc", por_dia=5)
    (reg / f"{dia}.jsonl").unlink()
    msgs = []
    assert s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador({}), log=msgs.append) is None
    assert dia in msgs[-1] and not (tmp_path / "o.json").exists()


def test_bolsa_sin_publicar_espera_y_luego_se_lista(tmp_path):
    reg = _registro(tmp_path / "btc")
    movs = _movs_de_registro(reg)
    falta = {("bybit", "2027-01-18")}
    with pytest.raises(SinEvaluar) as ex:  # el 2027-01-18 terminó hace menos de 14 días: se espera
        s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(movs, faltan=falta))
    assert ex.value.code == 3 and not (tmp_path / "o.json").exists()
    # justo antes de los 14 días, todavía espera
    with pytest.raises(SinEvaluar):
        s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-01 23:59", tz="UTC"),
                cargador=_cargador(movs, faltan=falta))
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-02", tz="UTC"),
                  cargador=_cargador(movs, faltan=falta))
    assert rep["dias_sin_datos_por_bolsa"]["bybit"] == ["2027-01-18"]
    assert rep["sin_compuesto"] == 4 and rep["operaciones"] == 336
    assert rep["veredicto"] != "SIN DATOS SUFICIENTES"


def test_fallo_de_red_espera_y_no_escribe(tmp_path):
    """Enmienda del 2026-12-16 (revisión independiente): un fallo de red pasajero no es FALLÓ; se espera (3)."""
    reg = _registro(tmp_path / "btc")
    for exc in (RuntimeError("sin respuesta"), ConnectionError("caída"), requests.Timeout("lento")):
        def car(v, d, exc=exc):
            raise exc
        with pytest.raises(SinEvaluar) as ex:
            s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-06-01", tz="UTC"), cargador=car)
        assert ex.value.code == 3 and "::error::" in str(ex.value)
    assert not (tmp_path / "o.json").exists()


def test_otro_error_de_codigo_no_se_disfraza(tmp_path):
    reg = _registro(tmp_path / "btc")
    with pytest.raises(KeyError):
        s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=lambda v, d: (_ for _ in ()).throw(KeyError("c")))
    assert not (tmp_path / "o.json").exists()


def test_puerta_gana_aunque_exista_el_resultado(tmp_path):
    out = tmp_path / "o.json"
    out.write_text("{}")
    with pytest.raises(SystemExit, match="no antes"):
        s43.run(tmp_path / "r", out, hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), cargador=_cargador({}))


def test_vela_2359_espera_el_dia_siguiente(tmp_path):
    """Una señal de las 23:59 del 2027-01-18 necesita el 2027-01-19 de cada bolsa: si falta (y no pasaron 14 días),
    se espera."""
    reg = _registro(tmp_path / "btc")
    f = reg / "2027-01-18.jsonl"
    f.write_text(f.read_text() + json.dumps(_fila(pd.Timestamp("2027-01-18 23:59", tz="UTC"))) + "\n", encoding="utf-8")
    car = _cargador(_movs_de_registro(reg), faltan={("okx", "2027-01-19")})
    with pytest.raises(SinEvaluar, match="2027-01-19"):
        s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car)
    assert ("okx", "2027-01-19") in car.llamadas and not (tmp_path / "o.json").exists()


def test_informativos_call_put_y_horario():
    df, movs = _df(["gana", "pierde", "gana"], ["CALL", "PUT", "PUT"], vela0="2026-11-03 05:46")
    inf = s43.evaluar(df, _closes(movs))["informativo"]
    assert (inf["call"]["aciertos"], inf["call"]["sin_empate"]) == (1, 1)
    assert (inf["put"]["aciertos"], inf["put"]["sin_empate"]) == (1, 2)
    # 05:46 y 05:53 dentro (02:00–05:59 UTC); 06:00 fuera
    assert inf["horario_usuario_02_06_utc"]["operaciones"] == 2


# ------------------------------------------------------------------------------------------------ cargador real
def test_cargador_real_binance_toma_el_cierre(monkeypatch):
    import tradingbot.live.anticipada as ant
    idx = pd.date_range("2026-11-01", periods=3, freq="min", tz="UTC")
    monkeypatch.setattr(ant, "download_daily", lambda i, a, b, cache, sym: pd.DataFrame(
        {"o": [1.0, 2.0, 3.0], "c": [10.0, 20.0, 30.0]}, index=idx) if (i, a, b, sym) == (
        "1m", "2026-11-01", "2026-11-02", "BTCUSDT") else None)
    s = s43.cargador_real("binance", pd.Timestamp("2026-11-01", tz="UTC"))
    assert list(s) == [10.0, 20.0, 30.0] and list(s.index) == list(idx)


def test_cargador_real_bybit_alinea_con_la_apertura(tmp_path, monkeypatch):
    """Último precio de cada minuto, con índice = apertura del minuto (00:00 y 00:01), como las velas de Binance."""
    import gzip
    csv = ("id,timestamp,price,volume,side,rpi\n"
           "1,1793491200292,100.0,0.1,buy,0\n2,1793491230000,101.5,0.1,sell,0\n3,1793491262000,99.0,0.1,buy,1\n")
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda session, url, timeout=30: gzip.compress(csv.encode()))
    monkeypatch.setattr(s43, "CACHE", tmp_path)
    s = s43.cargador_real("bybit", pd.Timestamp("2026-11-01", tz="UTC"))
    assert list(s) == [101.5, 99.0]
    assert list(s.index) == [pd.Timestamp("2026-11-01 00:00", tz="UTC"), pd.Timestamp("2026-11-01 00:01", tz="UTC")]


def test_cargador_real_okx_vacio_es_no_publicado(monkeypatch):
    import tradingbot.live.registro as reg
    pedidos = []
    monkeypatch.setattr(reg, "okx_closes", lambda a, b, sym: pedidos.append((a, b, sym)) or pd.Series(
        dtype=float, index=pd.DatetimeIndex([], tz="UTC")))
    d = pd.Timestamp("2026-11-01", tz="UTC")
    with pytest.raises(FileNotFoundError):
        s43.cargador_real("okx", d)
    assert pedidos == [(d, d + DIA, "BTCUSDT")]
    with pytest.raises(ValueError):
        s43.cargador_real("coinbase", d)


def test_menos_de_300_por_velas_faltantes_es_sin_datos(tmp_path):
    reg = _registro(tmp_path / "btc", dias=85, por_dia=4)  # 340 señales
    movs = _movs_de_registro(reg)
    for t in list(movs)[:41]:
        movs[t]["okx"] = None  # 41 sin compuesto → 299 operaciones
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(movs))
    assert rep["operaciones"] == 299 and rep["sin_compuesto"] == 41 and rep["criterios"]["min_300"] is False
    assert rep["veredicto"] == "SIN DATOS SUFICIENTES" and rep["muestra"] == "base"


# ------------------------------------------------------------------------------------------------ CLI (como la cola)
def test_cli_sin_argumentos_como_la_cola(tmp_path, monkeypatch):
    reg = _registro(tmp_path / "btc")
    out = tmp_path / "e43" / "confirmacion.json"
    monkeypatch.setattr(s43, "REGISTRO", reg)
    monkeypatch.setattr(s43, "SALIDA", out)
    monkeypatch.setattr(s43, "_ahora", lambda: HOY)
    monkeypatch.setattr(s43, "cargador_real", _cargador(_movs_de_registro(reg), faltan={("okx", "2027-01-18")}))
    assert cli.main(["research", "study43"]) == cli.NADA_EVALUADO == 3  # OKX aún sin el último día: espera
    assert not out.exists()
    monkeypatch.setattr(s43, "cargador_real", _cargador(_movs_de_registro(reg)))
    assert cli.main(["research", "study43"]) == 0 and out.exists()
    assert cli.main(["research", "study43"]) == 0  # ya evaluado


def test_cli_dia_sin_registrar_da_3_y_puerta_da_error(tmp_path, monkeypatch):
    reg = _registro(tmp_path / "btc")
    (reg / "2026-11-10.jsonl").unlink()
    monkeypatch.setattr(s43, "REGISTRO", reg)
    monkeypatch.setattr(s43, "SALIDA", tmp_path / "o.json")
    monkeypatch.setattr(s43, "cargador_real", _cargador({}))
    monkeypatch.setattr(s43, "_ahora", lambda: HOY)
    assert cli.main(["research", "study43"]) == 3
    monkeypatch.setattr(s43, "_ahora", lambda: pd.Timestamp("2027-01-18 23:59:59", tz="UTC"))
    with pytest.raises(SystemExit) as ex:
        cli.main(["research", "study43"])
    assert isinstance(ex.value.code, str) and "no antes" in ex.value.code


def test_informe_lista_solo_perdidos_de_su_muestra(tmp_path):
    reg = _registro(tmp_path / "btc", dias=90)
    for d in ("2026-10-26", "2027-01-18"):
        (reg / f"{d}.jsonl").unlink()
    (reg / "perdidos.txt").write_text("2027-01-18\n2026-10-25\n2026-10-26\n2027-01-19\n", encoding="utf-8")
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(_movs_de_registro(reg)))
    assert rep["dias_perdidos"] == ["2026-10-26", "2027-01-18"]
    assert dias_perdidos.perdidos(reg) == ["2026-10-25", "2026-10-26", "2027-01-18", "2027-01-19"]
