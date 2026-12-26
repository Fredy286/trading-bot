"""Estudio 43: señales de BTC 1 min con p ≥ 0,60 juzgadas con el promedio de Binance, Bybit y OKX (nota de
procedimiento del 2026-12-16, docs/01, y su precisión del 2026-12-25: tope en la vela del 2027-04-26, fin de la muestra
contado con operaciones con precio compuesto, reintentos de días viejos sin datos y espera con ::error:: si a una bolsa
le faltan más de 3 días). Datos SINTÉTICOS (nunca el registro real, sellado, ni descargas) y sin pausas de verdad.

Bordes calculados a mano con `metrics` (equilibrio 1/1,85 = 0,540541):
- 300 operaciones decididas: 180 aciertos pasan (p = 0,0219, Wilson 0,54364); 179 → p = 0,0288 < 0,05 pero Wilson
  0,54027 < equilibrio («pasa» con un solo criterio en contra → no pasa); 177 → p = 0,04799; 176 → p = 0,06081.
- 299 decididas + 1 empate = 300 operaciones (el empate cuenta para el mínimo); 299 sin empate → solo falla el mínimo.
"""

import json
import zipfile
import zlib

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


@pytest.fixture(autouse=True)
def pausas(monkeypatch):
    """Ninguna prueba duerme de verdad: las pausas entre reintentos se anotan aquí (segundos)."""
    hechas = []
    monkeypatch.setattr(s43, "_dormir", hechas.append)
    return hechas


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


def _cargador(movs: dict, base=None, faltan=None, error=None, fallan=None):
    """Cargador sintético. `movs`: {vela: {bolsa: cambio de t a t + 1}}; el resto de los minutos a precio fijo.
    `faltan`: {(bolsa, 'AAAA-MM-DD')} sin publicar (FileNotFoundError); `error`: bolsa que falla con RuntimeError;
    `fallan`: {(bolsa, 'AAAA-MM-DD'): n} que responden «sin publicar» las primeras n veces y después sí."""
    base = base or {"binance": 100.0, "bybit": 100.5, "okx": 99.5}
    llamadas = []
    fallan = dict(fallan or {})
    por_dia = {}  # 'AAAA-MM-DD' del minuto t + 1 → [(t + 1, cambios)]: cada día solo recorre sus señales
    for t, m in movs.items():
        t1 = pd.Timestamp(t) + pd.Timedelta(minutes=1)
        por_dia.setdefault(f"{t1:%Y-%m-%d}", []).append((t1, m))

    def cargar(v, d):
        llamadas.append((v, f"{d:%Y-%m-%d}"))
        if error == v:
            raise RuntimeError("red caída")
        if faltan and (v, f"{d:%Y-%m-%d}") in faltan:
            raise FileNotFoundError(f"{v} sin {d:%Y-%m-%d}")
        if fallan.get((v, f"{d:%Y-%m-%d}"), 0) > 0:
            fallan[(v, f"{d:%Y-%m-%d}")] -= 1
            raise FileNotFoundError(f"{v} sin {d:%Y-%m-%d} (pasajero)")
        idx = pd.date_range(d, d + DIA, freq="min", inclusive="left")
        s = pd.Series(base[v], index=idx, dtype=float)
        for t1, m in por_dia.get(f"{d:%Y-%m-%d}", []):
            if v in m:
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
    assert s43.FIN_MAX == pd.Timestamp("2027-04-27", tz="UTC")  # última vela posible: 2027-04-26 (precisión 12-25)
    assert s43.DIA == pd.Timedelta(days=1)
    assert s43.PAUSAS_REINTENTO == (10.0, 30.0) and s43.MAX_DIAS_SIN_DATOS == 3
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
    assert s43.fin_de_muestra(_sen(300), set(), len) == (s43.FIN_BASE, "base", 300)


def test_fin_ampliado_el_dia_exacto():
    df = _sen(298, ["2027-01-19 08:00", "2027-01-21 23:59", "2027-01-22 00:00"])
    assert s43.fin_de_muestra(df, _registrados("2027-02-01"), len) == (pd.Timestamp("2027-01-22", tz="UTC"),
                                                                       "ampliada", 300)


def test_fin_incompleto_si_falta_un_dia():
    df = _sen(298, ["2027-01-19 08:00", "2027-01-21 23:59"])
    fin, motivo, n = s43.fin_de_muestra(df, _registrados("2027-01-20"), len)
    assert fin is None and "2027-01-21" in motivo and n == 299


def test_fin_cuenta_solo_con_resultado_nunca_si_ganan():
    df = _sen(300)
    df.loc[0, "resultado"] = None
    fin, _, n = s43.fin_de_muestra(df, _registrados("2027-01-18"), len)
    assert fin is None and n == 299  # 299 con resultado
    df.loc[0, "resultado"] = "empate"
    assert s43.fin_de_muestra(df, set(), len)[0] == s43.FIN_BASE


def test_fin_tope_a_los_6_meses_desde_el_inicio():
    """Precisión del 2026-12-25: la última vela posible es la del 2027-04-26 (antes, la del 2027-07-18)."""
    reg = _registrados("2027-07-30")
    assert s43.fin_de_muestra(_sen(10), reg, len) == (s43.FIN_MAX, "tope", 10)
    assert s43.fin_de_muestra(_sen(299, ["2027-04-26 23:59"]), reg, len) == (s43.FIN_MAX, "ampliada", 300)
    assert s43.fin_de_muestra(_sen(299, ["2027-04-27 00:00"]), reg, len) == (s43.FIN_MAX, "tope", 299)
    # hasta el 2027-04-25 registrado: todavía se espera al 2027-04-26
    fin, motivo, n = s43.fin_de_muestra(_sen(10), _registrados("2027-04-25"), len)
    assert fin is None and "2027-04-26" in motivo and n == 10


def test_fin_cuenta_con_el_contador_de_operaciones():
    """El fin se fija con lo que diga `contar` (en `run`: velas con precio compuesto), al que solo llegan señales con
    resultado: con 300 señales y una sin compuesto, la base no basta y se amplía hasta llegar a 300 operaciones."""
    df = _sen(300, ["2027-01-19 00:00", "2027-01-19 10:00", "2027-01-20 00:00"])
    df.loc[300, "resultado"] = None  # 2027-01-19 00:00: sin resultado, no se cuenta
    sin_compuesto = {df.loc[5, "vela"]}
    vistas = []

    def contar(v):
        vistas.extend(v)
        return int((~v.isin(sin_compuesto)).sum())

    fin, motivo, n = s43.fin_de_muestra(df, _registrados("2027-02-01"), contar)
    assert (fin, motivo, n) == (pd.Timestamp("2027-01-20", tz="UTC"), "ampliada", 300)
    assert pd.Timestamp("2027-01-19 00:00", tz="UTC") not in vistas  # sin resultado: nunca llega a `contar`
    assert pd.Timestamp("2027-01-20 00:00", tz="UTC") not in vistas  # ya no hacía falta
    assert len(vistas) == 301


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
    assert "como mucho 255 operaciones" in msgs[-1]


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
    """Un día de la base sin registrar: se espera, y sin bajar ningún precio (la comprobación va antes)."""
    reg = _registro(tmp_path / "btc", por_dia=5)
    (reg / f"{dia}.jsonl").unlink()
    msgs = []
    car = _cargador({})
    assert s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car, log=msgs.append) is None
    assert dia in msgs[-1] and not (tmp_path / "o.json").exists() and car.llamadas == []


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


@pytest.mark.parametrize("exc", [zipfile.BadZipFile("x: el zip no trae ningún archivo (archivo cortado)"),
                                 zlib.error("Error -3 while decompressing data"),
                                 pd.errors.EmptyDataError("x: el CSV dentro del zip está vacío (archivo cortado)"),
                                 pd.errors.ParserError("x: el CSV dentro del zip es ilegible (archivo cortado)"),
                                 EOFError("Compressed file ended before the end-of-stream marker was reached")])
def test_una_descarga_a_medias_espera_como_un_fallo_de_red(tmp_path, exc):
    """Revisión final del 2026-12-25: un zip de Binance cortado o dañado (`data.binance.ARCHIVO_CORTADO`) o un gzip de
    Bybit cortado (EOFError) es «una respuesta que no sea 404» de la enmienda del punto 5: se espera (3) con
    «::error::» y el tipo, sin escribir nada. Antes daba error (1)."""
    reg = _registro(tmp_path / "btc")

    def car(v, d):
        raise exc

    with pytest.raises(SinEvaluar) as ex:
        s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car, log=_sin_log)
    assert ex.value.code == 3 and str(ex.value).startswith("::error::Estudio 43: falló la descarga de ")
    assert type(exc).__name__ in str(ex.value) and not (tmp_path / "o.json").exists()


def test_errores_de_red_del_43_incluyen_los_archivos_cortados():
    from tradingbot.data.binance import ARCHIVO_CORTADO

    assert set(ARCHIVO_CORTADO) <= set(s43.ERRORES_RED) and EOFError in s43.ERRORES_RED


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


@pytest.mark.parametrize("bolsa,dice", [
    ("bybit cabecera", "EmptyDataError: Bybit BTCUSDT 2026-11-01: el archivo no trae ninguna operación"),
    ("bybit cortado", "EOFError: "), ("bybit pagina", "BadGzipFile: "),
    ("okx error", "RuntimeError: OKX no respondió bien: 50001 Service unavailable")])
@pytest.mark.parametrize("hoy", ["2026-11-05", "2027-01-20"])  # con el día reciente y con el día viejo (más de 14 días)
def test_con_los_lectores_reales_una_respuesta_mala_espera(tmp_path, monkeypatch, pausas, bolsa, dice, hoy):
    """Aclaración del 2026-12-26: un archivo de Bybit sin operaciones pasaba como un día con datos, y un error de la API
    de OKX (HTTP 200, código ≠ «0», sin velas), como un día sin velas. Los dos esperan (3), como un fallo de red."""
    import gzip

    from tradingbot.research import bolsas

    gz = gzip.compress(b"id,timestamp,price,volume,side,rpi\n")
    raw = {"cabecera": gz, "cortado": gz[:-12], "pagina": b"<html>"}.get(bolsa.split()[1])
    monkeypatch.setattr("tradingbot.data.http.get_bytes", lambda *_a, **_k: raw)
    monkeypatch.setattr(bolsas, "_get", lambda *_a: {"code": "50001", "msg": "Service unavailable", "data": []})
    monkeypatch.setattr(bolsas.time, "sleep", lambda _s: None)
    monkeypatch.setattr(s43, "CACHE", tmp_path)
    with pytest.raises(SinEvaluar) as ex:
        s43._dia(bolsa.split()[0], pd.Timestamp("2026-11-01", tz="UTC"), pd.Timestamp(hoy, tz="UTC"), s43.cargador_real)
    assert ex.value.code == 3 and pausas == [] and not list(tmp_path.rglob("*.parquet"))
    assert str(ex.value).startswith(f"::error::Estudio 43: falló la descarga de {bolsa.split()[0]} del 2026-11-01 ("
                                    + dice)


def test_velas_sin_compuesto_amplian_la_muestra(tmp_path):
    """Precisión del 2026-12-25: el fin se cuenta con OPERACIONES (con precio compuesto). 340 señales con 41 sin
    compuesto son 299 operaciones: ya no se escribe «SIN DATOS SUFICIENTES» con la base, se espera al 2027-01-19 y,
    cuando está registrado, la muestra se amplía con él."""
    reg = _registro(tmp_path / "btc", dias=85, por_dia=4)  # 340 señales
    movs = _movs_de_registro(reg)
    for t in list(movs)[:41]:
        movs[t]["okx"] = None  # 41 sin compuesto → 299 operaciones
    msgs = []
    assert s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(movs), log=msgs.append) is None
    assert "299 operaciones" in msgs[-1] and "2027-01-19" in msgs[-1] and not (tmp_path / "o.json").exists()
    _registro(tmp_path / "btc", dias=1, por_dia=1, inicio=pd.Timestamp("2027-01-19", tz="UTC"))
    movs = {**_movs_de_registro(reg), **{t: movs[t] for t in list(movs)[:41]}}
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(movs))
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"] == ["2026-10-26", "2027-01-19"]
    assert rep["operaciones"] == 300 and rep["sin_compuesto"] == 41 and rep["criterios"]["min_300"] is True
    assert rep["veredicto"] != "SIN DATOS SUFICIENTES"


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


# ------------------------------------------------------------------------------------------------ precisión 2026-12-25
# Revisión independiente del 2026-12-25 (hallazgos 16, 17 y 19 del juez; precisión fechada en docs/01, 9f152b0):
# fin contado con operaciones con precio compuesto, tope en la vela del 2027-04-26, reintentos de días viejos sin datos
# y espera con ::error:: si a una bolsa le faltan más de 3 días.
def _una_vela_sin_bybit(reg, vela="2026-11-03 10:00"):
    """Movimientos del registro con UN minuto de Bybit quitado: la señal de `vela` queda sin precio compuesto."""
    movs = _movs_de_registro(reg)
    movs[pd.Timestamp(vela, tz="UTC")]["bybit"] = None
    return movs


def test_caso_del_verificador_ampliada_justo_en_300_ya_no_queda_sin_datos(tmp_path):
    """Registro de 3 señales por día: con el compuesto completo, 300 operaciones al cerrar el 2027-02-02. Quitando un
    minuto de Bybit quedan 299: antes se escribía «SIN DATOS SUFICIENTES» como veredicto final; ahora la muestra se
    amplía un día más (el 2027-02-03, ya registrado) y llega a 302."""
    reg = _registro(tmp_path / "btc", dias=101, por_dia=3)  # registrado del 2026-10-26 al 2027-02-03
    completo = s43.run(reg, tmp_path / "a.json", hoy=pd.Timestamp("2027-02-05", tz="UTC"),
                       cargador=_cargador(_movs_de_registro(reg)), log=lambda *a: None)
    assert completo["muestra"] == "ampliada" and completo["velas_periodo"] == ["2026-10-26", "2027-02-02"]
    assert completo["operaciones"] == 300
    car = _cargador(_una_vela_sin_bybit(reg))
    rep = s43.run(reg, tmp_path / "b.json", hoy=pd.Timestamp("2027-02-05", tz="UTC"), cargador=car,
                  log=lambda *a: None)
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"] == ["2026-10-26", "2027-02-03"]
    assert (rep["senales"], rep["operaciones"], rep["sin_compuesto"]) == (303, 302, 1)
    assert rep["criterios"]["min_300"] is True and rep["veredicto"] != "SIN DATOS SUFICIENTES"
    w = rep["aciertos"]
    assert w == 183  # 3 de cada 5 ganan (183 de 303); la que no tiene compuesto (la n.º 25) perdía
    assert rep["pasa"] == (binom_pvalue_greater(w, 302, 1 / 1.85) < 0.05 and wilson(w, 302)[0] > 1 / 1.85)
    assert rep["veredicto"] == ("CONFIRMA" if rep["pasa"] else "NO CONFIRMA")
    assert ("bybit", "2027-02-03") in car.llamadas and ("bybit", "2027-02-04") not in car.llamadas


def test_caso_del_verificador_sin_el_dia_siguiente_espera_con_el_conteo(tmp_path, monkeypatch):
    """Lo mismo, pero el 2027-02-03 aún no está registrado: no se evalúa (código 3) y el aviso da el conteo de
    operaciones con precio compuesto (299), no el de señales."""
    reg = _registro(tmp_path / "btc", dias=100, por_dia=3)  # hasta el 2027-02-02: 300 señales
    out = tmp_path / "o.json"
    car = _cargador(_una_vela_sin_bybit(reg))
    msgs = []
    assert s43.run(reg, out, hoy=pd.Timestamp("2027-02-05", tz="UTC"), cargador=car, log=msgs.append) is None
    assert "299 operaciones con precio compuesto" in msgs[-1] and "2027-02-03 aún no está registrado" in msgs[-1]
    assert not out.exists() and ("okx", "2027-02-02") in car.llamadas
    # por la CLI, como la cola: código 3
    monkeypatch.setattr(s43, "REGISTRO", reg)
    monkeypatch.setattr(s43, "SALIDA", out)
    monkeypatch.setattr(s43, "_ahora", lambda: pd.Timestamp("2027-02-05", tz="UTC"))
    monkeypatch.setattr(s43, "cargador_real", _cargador(_una_vela_sin_bybit(reg)))
    assert cli.main(["research", "study43"]) == 3 and not out.exists()


def test_el_conteo_para_ampliar_no_depende_de_si_ganan(tmp_path):
    """Mismas señales y mismos minutos con precio: con todas ganando, todas perdiendo o todas en empate (en el
    compuesto y en el registro), el fin de la muestra y el número de operaciones son los mismos."""
    reg = _registro(tmp_path / "btc", dias=101, por_dia=3)
    df = s43.cargar(reg)
    hoy = pd.Timestamp("2027-02-05", tz="UTC")
    vistos = set()
    # (cambio del compuesto a favor de la señal, resultado escrito en el registro)
    for i, (cambio, resultado) in enumerate(((5.0, "pierde"), (-5.0, "gana"), (0.0, "empate"), (5.0, "empate"))):
        movs = {t: {b: cambio * (1.0 if lado == "CALL" else -1.0) for b in s43.VENUES}
                for t, lado in zip(df["vela"], df["lado"])}
        movs[pd.Timestamp("2026-11-03 10:00", tz="UTC")]["bybit"] = None
        for f in reg.glob("*.jsonl"):
            filas = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
            for x in filas:
                x["resultado"] = x["resultado"] and resultado
            f.write_text("".join(json.dumps(x) + "\n" for x in filas), encoding="utf-8")
        rep = s43.run(reg, tmp_path / f"o{i}.json", hoy=hoy, cargador=_cargador(movs), log=lambda *a: None)
        vistos.add((rep["muestra"], tuple(rep["velas_periodo"]), rep["operaciones"]))
        assert rep["aciertos"] == (302 if cambio > 0 else 0) and rep["empates"] == (302 if cambio == 0 else 0)
    assert vistos == {("ampliada", ("2026-10-26", "2027-02-03"), 302)}


def test_cada_bolsa_y_dia_se_baja_una_sola_vez(tmp_path):
    """Ampliando de día en día, la vela de las 23:59 pide el día siguiente; cuando ese día entra en la muestra (y al
    evaluar) no se vuelve a bajar."""
    reg = _registro(tmp_path / "btc", dias=101, por_dia=3)
    for d in ("2027-01-19", "2027-01-20"):
        f = reg / f"{d}.jsonl"
        f.write_text(f.read_text() + json.dumps(_fila(pd.Timestamp(f"{d} 23:59", tz="UTC"), "PUT")) + "\n",
                     encoding="utf-8")
    car = _cargador(_movs_de_registro(reg))
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-05", tz="UTC"), cargador=car,
                  log=lambda *a: None)
    # 255 en la base; 01-19 y 01-20 con 4 cada uno (263); 3 por día hasta el 2027-02-02 (302)
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"] == ["2026-10-26", "2027-02-02"]
    assert rep["operaciones"] == 302 and rep["sin_compuesto"] == 0
    assert len(car.llamadas) == len(set(car.llamadas)) and car.llamadas.count(("okx", "2027-01-20")) == 1
    assert ("binance", "2027-02-03") not in car.llamadas  # registrado, pero fuera de la muestra: no se baja


def test_tope_en_la_vela_del_2027_04_26(tmp_path):
    """Sin llegar a 300 con todo registrado hasta después del tope: se evalúa con lo que haya, del 2026-10-26 al
    2027-04-26 (183 días). La señal del 2027-04-27 no entra ni se bajan precios de ese día."""
    reg = _registro(tmp_path / "btc", dias=185, por_dia=1)  # hasta el 2027-04-28
    car = _cargador(_movs_de_registro(reg))
    msgs = []
    assert s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-04-26 23:59", tz="UTC"), cargador=car,
                   log=msgs.append) is None
    assert "termina el 2027-04-26" in msgs[-1] and not (tmp_path / "o.json").exists()
    car = _cargador(_movs_de_registro(reg))
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-04-27", tz="UTC"), cargador=car, log=msgs.append)
    assert rep["muestra"] == "tope" and rep["velas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert rep["senales"] == 183 and rep["operaciones"] == 183 and rep["criterios"]["min_300"] is False
    assert rep["veredicto"] == "SIN DATOS SUFICIENTES"
    assert not [x for x in car.llamadas if x[1] >= "2027-04-27"]


def test_antes_del_tope_sin_registrar_se_espera(tmp_path):
    """Registrado solo hasta el 2027-04-25 y sin 300: falta el último día posible, así que todavía se espera."""
    reg = _registro(tmp_path / "btc", dias=182, por_dia=1)  # hasta el 2027-04-25
    msgs = []
    assert s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-06-01", tz="UTC"),
                   cargador=lambda *a: (_ for _ in ()).throw(AssertionError("bajó")), log=msgs.append) is None
    assert "2027-04-26 aún no está registrado" in msgs[-1] and "182 señales" in msgs[-1]
    assert not (tmp_path / "o.json").exists()


def test_reintento_un_404_y_luego_datos_se_usan(tmp_path, pausas):
    """Un día viejo que una vez da «sin publicar» y a la segunda sí: se usa (no queda sin datos), tras una pausa."""
    reg = _registro(tmp_path / "btc")
    car = _cargador(_movs_de_registro(reg), fallan={("bybit", "2026-11-05"): 1})
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"), cargador=car,
                  log=lambda *a: None)
    assert car.llamadas.count(("bybit", "2026-11-05")) == 2 and pausas == [10.0]
    assert rep["dias_sin_datos_por_bolsa"] == {b: [] for b in s43.VENUES}
    assert rep["operaciones"] == 340 and rep["sin_compuesto"] == 0


def test_reintento_dos_404_y_luego_datos_se_usan(tmp_path, pausas):
    reg = _registro(tmp_path / "btc")
    car = _cargador(_movs_de_registro(reg), fallan={("okx", "2026-12-24"): 2})
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"), cargador=car,
                  log=lambda *a: None)
    assert car.llamadas.count(("okx", "2026-12-24")) == 3 and pausas == [10.0, 30.0]
    assert rep["dias_sin_datos_por_bolsa"] == {b: [] for b in s43.VENUES} and rep["sin_compuesto"] == 0


def test_reintento_tres_fallos_el_dia_queda_listado(tmp_path, pausas):
    """Tres pedidos sin datos (el primero y 2 más, con pausas de 10 y 30 s): el día queda sin datos y se lista."""
    reg = _registro(tmp_path / "btc")
    car = _cargador(_movs_de_registro(reg), faltan={("okx", "2026-11-05")})
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"), cargador=car,
                  log=lambda *a: None)
    assert car.llamadas.count(("okx", "2026-11-05")) == 3 and pausas == [10.0, 30.0]
    assert rep["dias_sin_datos_por_bolsa"] == {"binance": [], "bybit": [], "okx": ["2026-11-05"]}
    assert rep["sin_compuesto"] == 4 and rep["operaciones"] == 336 and rep["muestra"] == "base"


def test_dia_reciente_sin_datos_espera_sin_reintentar(tmp_path, pausas):
    """Un día que terminó hace menos de 14 días no se reintenta: se espera (3) y la cola lo repite."""
    reg = _registro(tmp_path / "btc")
    car = _cargador(_movs_de_registro(reg), faltan={("bybit", "2027-01-18")})
    with pytest.raises(SinEvaluar) as ex:
        s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car)
    assert ex.value.code == 3 and "se espera" in str(ex.value) and not str(ex.value).startswith("::error::")
    assert car.llamadas.count(("bybit", "2027-01-18")) == 1 and pausas == []
    assert not (tmp_path / "o.json").exists()


def test_reintento_con_fallo_de_red_espera(tmp_path, pausas):
    """Si al volver a pedir un día viejo falla la red, se espera (3, con ::error::), como cualquier fallo de red."""
    reg = _registro(tmp_path / "btc")
    car = _cargador(_movs_de_registro(reg))

    def cargar(v, d):
        if (v, f"{d:%Y-%m-%d}") == ("bybit", "2026-11-05"):
            car.llamadas.append((v, "2026-11-05"))
            if car.llamadas.count((v, "2026-11-05")) == 1:
                raise FileNotFoundError("sin publicar")
            raise requests.ConnectionError("caída")
        return car(v, d)

    with pytest.raises(SinEvaluar) as ex:
        s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"), cargador=cargar)
    assert ex.value.code == 3 and str(ex.value).startswith("::error::") and "ConnectionError" in str(ex.value)
    assert pausas == [10.0] and not (tmp_path / "o.json").exists()


def test_mas_de_3_dias_sin_datos_en_una_bolsa_corta_con_error(tmp_path, pausas, monkeypatch):
    """Al cuarto día sin datos de OKX (cada uno pedido 3 veces), la fuente probablemente cambió: se corta en ese
    momento, sin pedir nada más, con ::error:: y código 3, y no se escribe nada."""
    reg = _registro(tmp_path / "btc")
    faltan = {("okx", d) for d in ("2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04")}
    car = _cargador(_movs_de_registro(reg), faltan=faltan)
    with pytest.raises(SinEvaluar) as ex:
        s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"), cargador=car,
                log=lambda *a: None)
    msg = str(ex.value)
    assert ex.value.code == 3 and msg.startswith("::error::") and "okx" in msg and "4 días" in msg
    assert "2026-11-01, 2026-11-02, 2026-11-03, 2026-11-04" in msg
    assert car.llamadas[-1] == ("okx", "2026-11-04") and all(car.llamadas.count(k) == 3 for k in faltan)
    assert ("okx", "2026-11-05") not in car.llamadas and pausas == [10.0, 30.0] * 4
    assert not (tmp_path / "o.json").exists()
    # por la CLI, como la cola: código 3 (espera; el aviso sale impreso)
    monkeypatch.setattr(s43, "REGISTRO", reg)
    monkeypatch.setattr(s43, "SALIDA", tmp_path / "o.json")
    monkeypatch.setattr(s43, "_ahora", lambda: pd.Timestamp("2027-02-10", tz="UTC"))
    monkeypatch.setattr(s43, "cargador_real", _cargador(_movs_de_registro(reg), faltan=faltan))
    assert cli.main(["research", "study43"]) == 3 and not (tmp_path / "o.json").exists()


def test_exactamente_3_dias_sin_datos_evalua_y_los_lista(tmp_path, pausas):
    reg = _registro(tmp_path / "btc")
    faltan = {("okx", d) for d in ("2026-12-01", "2026-11-01", "2027-01-05")}
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"),
                  cargador=_cargador(_movs_de_registro(reg), faltan=faltan), log=lambda *a: None)
    assert rep["dias_sin_datos_por_bolsa"] == {"binance": [], "bybit": [],
                                               "okx": ["2026-11-01", "2026-12-01", "2027-01-05"]}
    assert rep["sin_compuesto"] == 12 and rep["operaciones"] == 328 and len(pausas) == 6
    assert (tmp_path / "o.json").exists()


def test_los_dias_sin_datos_se_cuentan_por_bolsa(tmp_path):
    """2 días sin Bybit y 2 sin OKX son 4 en total, pero ninguna bolsa pasa de 3: se evalúa y se listan."""
    reg = _registro(tmp_path / "btc")
    faltan = {("bybit", "2026-11-01"), ("bybit", "2026-11-02"), ("okx", "2026-11-03"), ("okx", "2026-11-04")}
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"),
                  cargador=_cargador(_movs_de_registro(reg), faltan=faltan), log=lambda *a: None)
    assert rep["dias_sin_datos_por_bolsa"] == {"binance": [], "bybit": ["2026-11-01", "2026-11-02"],
                                               "okx": ["2026-11-03", "2026-11-04"]}
    assert rep["sin_compuesto"] == 16 and rep["operaciones"] == 324


def test_dias_sin_datos_de_la_ampliacion_tambien_cuentan(tmp_path):
    """Los días sin datos de la ampliación se suman a los de la base: 3 en la base y 1 al ampliar son 4 → se corta."""
    reg = _registro(tmp_path / "btc", dias=101, por_dia=3)
    faltan = {("okx", d) for d in ("2026-11-01", "2026-11-02", "2026-11-03", "2027-01-25")}
    car = _cargador(_movs_de_registro(reg), faltan=faltan)
    with pytest.raises(SinEvaluar) as ex:
        s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-03-01", tz="UTC"), cargador=car,
                log=lambda *a: None)
    assert str(ex.value).startswith("::error::") and car.llamadas[-1] == ("okx", "2027-01-25")
    assert not (tmp_path / "o.json").exists()


# ------------------------------------------------------------------------------------------------ verificador 12-25
# --- verificación independiente del 2026-12-25 (sesión local): cambios sembrados que seguían en verde.
# (Integradas tal cual, salvo la del tope, que ahora usa la vela del 2027-04-26: precisión del 2026-12-25.)
# Cubre: velas de las 00:00 (inicio, 2027-01-19 y recorte de cada día), días perdidos en la muestra ampliada y en el
# tope (primer y último día, fuera de orden), 300 operaciones que no pasan, reloj de la cola en UTC y puerta exacta,
# archivo de Bybit de BTC, modelo exacto, día con solo un empate del registro, fila sin resultado de las 23:59,
# «tiempo agotado» y dos informativos. Datos sintéticos; nunca el registro real ni el reloj real.
def _sin_log(*a, **k):
    return None


def _t_vi(texto):
    """Hora en UTC (el registro escribe las velas con «+00:00»; no mezclar con horas sin zona)."""
    return pd.Timestamp(texto, tz="UTC")


def _dia_vi(reg, dia, filas):
    """Escribe (o reemplaza) el archivo del registro de `dia` con `filas` (lista vacía = registrado sin señales)."""
    reg.mkdir(parents=True, exist_ok=True)
    (reg / f"{dia}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas), encoding="utf-8")


def _anadir_vi(reg, dia, fila):
    """Añade una fila al final del archivo del registro de `dia`."""
    f = reg / f"{dia}.jsonl"
    f.write_text(f.read_text(encoding="utf-8") + json.dumps(fila) + "\n", encoding="utf-8")


def test_vi_primera_vela_del_inicio_y_la_de_las_2359_usan_sus_cierres(tmp_path):
    """La vela de las 00:00 del 2026-10-26 (la primera posible) entra en la muestra, y una de las 23:59 con resultado se
    juzga con el cierre de las 00:00 del día siguiente: el recorte de cada día conserva su minuto 00:00."""
    reg = _registro(tmp_path / "btc")  # 85 días × 4 = 340 señales
    _anadir_vi(reg, "2026-10-26", _fila(_t_vi("2026-10-26 00:00"), "CALL"))
    _anadir_vi(reg, "2026-11-01", _fila(_t_vi("2026-11-01 23:59"), "PUT"))
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(_movs_de_registro(reg)), log=_sin_log)
    assert rep["senales"] == 342 and rep["operaciones"] == 342 and rep["sin_compuesto"] == 0


def test_vi_la_vela_de_las_0000_del_19_de_enero_es_de_la_ampliacion(tmp_path):
    """299 señales con vela ≤ 2027-01-18 y una a las 00:00 del 2027-01-19: la base NO llega a 300 (esa vela no es de
    la base), la muestra se amplía un día y se evalúan las 300."""
    reg = _registro(tmp_path / "btc", dias=75, por_dia=4)  # 2026-10-26 → 2027-01-08: 300 señales
    _dia_vi(reg, "2027-01-08", [_fila(_t_vi(f"2027-01-08 10:{m:02d}"), "CALL") for m in (0, 7, 14)])  # quedan 299
    for d in pd.date_range("2027-01-09", "2027-01-18", freq="D"):
        _dia_vi(reg, f"{d:%Y-%m-%d}", [])  # registrados, sin señales
    _dia_vi(reg, "2027-01-19", [_fila(_t_vi("2027-01-19 00:00"), "PUT")])
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(_movs_de_registro(reg)), log=_sin_log)
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"] == ["2026-10-26", "2027-01-19"]
    assert rep["senales"] == 300 and rep["operaciones"] == 300 and rep["criterios"]["min_300"] is True


def test_vi_la_base_no_incluye_la_vela_de_las_0000_del_19_de_enero(tmp_path):
    """Con 340 señales hasta el 2027-01-18, una señal a las 00:00 del 2027-01-19 queda FUERA de la muestra base (fin
    exclusivo) y ni siquiera se descargan precios de ese día."""
    reg = _registro(tmp_path / "btc")
    _dia_vi(reg, "2027-01-19", [_fila(_t_vi("2027-01-19 00:00"), "CALL")])
    car = _cargador(_movs_de_registro(reg))
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car, log=_sin_log)
    assert rep["muestra"] == "base" and rep["senales"] == 340 and rep["operaciones"] == 340
    assert not [x for x in car.llamadas if x[1] == "2027-01-19"]


def test_vi_dias_perdidos_en_la_muestra_ampliada(tmp_path):
    """Muestra ampliada con días perdidos en su PRIMER día, dentro de la ampliación y justo antes del último, y
    perdidos.txt fuera de orden: la ampliación no se frena en un día perdido (cuenta como registrado y sin señales) y
    el informe lista solo los de [2026-10-26, fin)."""
    reg = _registro(tmp_path / "btc", dias=115, por_dia=3)  # hasta el 2027-02-17
    for d in ("2026-10-26", "2027-01-25", "2027-02-04", "2027-02-06"):
        (reg / f"{d}.jsonl").unlink()
    (reg / "perdidos.txt").write_text("2027-02-06\n2027-01-25\n2026-10-26\n2027-03-01\n2027-02-04\n2026-10-25\n",
                                      encoding="utf-8")
    # base: 84 días × 3 = 252; 01-19 → 01-24: 270; 01-25 perdido; 01-26 → 02-03: 297; 02-04 perdido; 02-05: 300
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"),
                  cargador=_cargador(_movs_de_registro(reg)), log=_sin_log)
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"] == ["2026-10-26", "2027-02-05"]
    assert rep["operaciones"] == 300 and rep["dias_perdidos"] == ["2026-10-26", "2027-01-25", "2027-02-04"]


def test_vi_dias_perdidos_en_el_tope(tmp_path):
    """Tope (la última vela posible es la del 2027-04-26 desde la precisión del 2026-12-25; antes, la del 2027-07-18):
    perdidos el primer día y el último de la muestra, más dos de fuera, en desorden. Sin llegar a 300 se evalúa con lo
    que haya: «SIN DATOS SUFICIENTES»."""
    reg = _registro(tmp_path / "btc", dias=185, por_dia=1)  # hasta el 2027-04-28: menos de 300 señales
    for d in ("2026-10-26", "2027-04-26", "2027-04-27"):
        (reg / f"{d}.jsonl").unlink()
    (reg / "perdidos.txt").write_text("2027-04-27\n2027-04-26\n2026-10-25\n2026-10-26\n", encoding="utf-8")
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-04-28", tz="UTC"),
                  cargador=_cargador(_movs_de_registro(reg)), log=_sin_log)
    assert rep["muestra"] == "tope" and rep["velas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert rep["dias_perdidos"] == ["2026-10-26", "2027-04-26"] and rep["operaciones"] == 181
    assert rep["criterios"]["min_300"] is False and rep["veredicto"] == "SIN DATOS SUFICIENTES"


def test_vi_300_operaciones_que_no_pasan_dicen_no_confirma(tmp_path):
    """Exactamente 300 operaciones con 177 aciertos (p = 0,048 < 0,05, pero Wilson < 54,05 %): no pasa por un solo
    criterio y el veredicto es «NO CONFIRMA» (hay datos suficientes), no «SIN DATOS SUFICIENTES»."""
    reg = _registro(tmp_path / "btc", dias=75, por_dia=4)  # 300 señales hasta el 2027-01-08
    for d in pd.date_range("2027-01-09", "2027-01-18", freq="D"):
        _dia_vi(reg, f"{d:%Y-%m-%d}", [])
    df = s43.cargar(reg)
    movs = {t: {b: (1.0 if lado == "CALL" else -1.0) * (1 if i < 177 else -1) for b in s43.VENUES}
            for i, (t, lado) in enumerate(zip(df["vela"], df["lado"]))}
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=_cargador(movs), log=_sin_log)
    assert (rep["muestra"], rep["operaciones"], rep["aciertos"]) == ("base", 300, 177)
    assert rep["criterios"] == {"min_300": True, "binomial_p_menor_005": True, "wilson_mayor_equilibrio": False}
    assert rep["pasa"] is False and rep["veredicto"] == "NO CONFIRMA"
    assert rep["cobertura"] == {b: 75 * 1440 for b in s43.VENUES}


class _PdConRelojVI:
    """`pandas` del módulo con el reloj parado en `ahora` (solo cambia `Timestamp.now`), como en las pruebas del 19 y
    del 72: prueba el `hoy` por defecto con que la cola llama a `run`."""

    def __init__(self, ahora):
        class _Timestamp:
            def __new__(cls, *a, **k):
                return pd.Timestamp(*a, **k)

            @staticmethod
            def now(tz=None):
                return ahora.tz_convert(tz) if tz is not None else ahora.tz_convert("UTC").tz_localize(None)

        self.Timestamp = _Timestamp

    def __getattr__(self, nombre):
        return getattr(pd, nombre)


def test_vi_la_cola_usa_el_reloj_en_utc_y_la_puerta_exacta(tmp_path, monkeypatch):
    """Por la CLI, sin argumentos: un segundo antes del 2027-01-19 (UTC) es error sin leer nada; a las 00:00:00 en
    punto y a las 04:59 UTC (aún 18 de enero en Bogotá) la puerta ya está abierta (registro vacío → espera, 3)."""
    def nada(*a, **k):
        raise AssertionError("leyó o descargó")

    cargar_original = s43.cargar
    monkeypatch.setattr(s43, "REGISTRO", tmp_path / "vacio")
    monkeypatch.setattr(s43, "SALIDA", tmp_path / "o.json")
    monkeypatch.setattr(s43, "cargador_real", nada)
    monkeypatch.setattr(s43, "cargar", nada)
    monkeypatch.setattr(s43, "pd", _PdConRelojVI(pd.Timestamp("2027-01-18 23:59:59", tz="UTC")))
    with pytest.raises(SystemExit) as ex:
        cli.main(["research", "study43"])
    assert not isinstance(ex.value, SinEvaluar) and "no antes" in str(ex.value.code)
    monkeypatch.setattr(s43, "cargar", cargar_original)
    for ahora in ("2027-01-19 00:00:00", "2027-01-19 04:59"):
        monkeypatch.setattr(s43, "pd", _PdConRelojVI(pd.Timestamp(ahora, tz="UTC")))
        assert cli.main(["research", "study43"]) == 3
    assert not (tmp_path / "o.json").exists()


def test_vi_bybit_pide_el_archivo_de_btc_de_ese_dia(tmp_path, monkeypatch):
    """El cargador real de Bybit baja el archivo diario de BTCUSDT del día pedido (no el de otra moneda)."""
    import gzip

    pedidas = []
    csv = "id,timestamp,price,volume,side,rpi\n1,1793491200292,100.0,0.1,buy,0\n"

    def bajar(session, url, timeout=30):
        pedidas.append(url)
        return gzip.compress(csv.encode())

    monkeypatch.setattr("tradingbot.data.http.get_bytes", bajar)
    monkeypatch.setattr(s43, "CACHE", tmp_path)
    s = s43.cargador_real("bybit", pd.Timestamp("2026-11-01", tz="UTC"))
    assert pedidas == ["https://public.bybit.com/spot/BTCUSDT/BTCUSDT_2026-11-01.csv.gz"] and list(s) == [100.0]


def test_vi_otro_modelo_con_el_mismo_prefijo_no_cuenta(tmp_path):
    """Solo el modelo congelado EXACTO (como en el 21): otro de la misma familia no entra."""
    reg = tmp_path / "btc"
    _dia_vi(reg, "2026-11-01", [_fila(_t_vi("2026-11-01 10:00")),
                                _fila(_t_vi("2026-11-01 10:07"), modelo="BTCUSDT-anticipada-k50-L10-000000")])
    assert [f"{t:%H:%M}" for t in s43.cargar(reg)["vela"]] == ["10:00"]


def test_vi_un_dia_con_solo_un_empate_del_registro_tambien_se_juzga(tmp_path):
    """Un empate del registro es una señal CON resultado: se baja su día y se juzga con el compuesto, aunque sea la
    única señal del día."""
    reg = _registro(tmp_path / "btc")
    _dia_vi(reg, "2026-11-20", [_fila(_t_vi("2026-11-20 10:00"), "CALL", r="empate")])  # 84 × 4 + 1 = 337
    car = _cargador(_movs_de_registro(reg))
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car, log=_sin_log)
    assert rep["senales"] == 337 and rep["operaciones"] == 337 and rep["sin_compuesto"] == 0
    assert ("bybit", "2026-11-20") in car.llamadas


def test_vi_una_fila_sin_resultado_no_pide_el_dia_siguiente(tmp_path):
    """La vela de las 23:59 del último día suele quedar sin resultado en el registro: no se juzga, así que no se espera
    a que las bolsas publiquen el día siguiente."""
    reg = _registro(tmp_path / "btc")
    _anadir_vi(reg, "2027-01-18", _fila(_t_vi("2027-01-18 23:59"), r=None))
    car = _cargador(_movs_de_registro(reg), faltan={(b, "2027-01-19") for b in s43.VENUES})
    rep = s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car, log=_sin_log)
    assert rep["sin_resultado"] == 1 and rep["senales"] == 340 and rep["operaciones"] == 340
    assert rep["dias_sin_datos_por_bolsa"] == {b: [] for b in s43.VENUES}
    assert not [x for x in car.llamadas if x[1] == "2027-01-19"]


def test_vi_tiempo_agotado_tambien_espera(tmp_path):
    """Enmienda del punto 5: «tiempo agotado» (TimeoutError, que no es ConnectionError) también espera con código 3."""
    reg = _registro(tmp_path / "btc")

    def car(v, d):
        raise TimeoutError("lento")

    with pytest.raises(SinEvaluar) as ex:
        s43.run(reg, tmp_path / "o.json", hoy=HOY, cargador=car, log=_sin_log)
    assert ex.value.code == 3 and "::error::" in str(ex.value) and not (tmp_path / "o.json").exists()


def test_vi_informativos_horario_desde_las_0200_y_registro_con_put():
    """Horario del usuario 02:00–05:59 UTC (las 02:00 entran, las 01:53 no). Un PUT que gana en el registro significa
    que el precio BAJÓ: coincide con Binance si Binance también bajó."""
    df, movs = _df(["gana", "gana"], ["PUT", "PUT"], vela0="2026-11-03 01:53")
    inf = s43.evaluar(df, _closes(movs))["informativo"]
    assert inf["horario_usuario_02_06_utc"]["operaciones"] == 1
    assert inf["registro_igual_binance_1m"] == 1.0


def test_vi_cada_dia_se_recorta_a_sus_1440_minutos():
    """Si un cargador trae minutos de otro día (p. ej., operaciones de Bybit en el borde de su archivo), `cierres` se
    queda solo con los 1 440 minutos del día pedido, incluido su 00:00."""
    d = pd.Timestamp("2026-11-03", tz="UTC")

    def car(v, dia):
        return pd.Series(1.0, index=pd.date_range(dia - pd.Timedelta(minutes=1), dia + DIA, freq="min"))

    closes, sin = s43.cierres([d], HOY, car)
    for b in s43.VENUES:
        c = closes[b]
        assert len(c) == 1440 and c.index.min() == d and c.index.max() == d + DIA - pd.Timedelta(minutes=1)
    assert sin == {b: [] for b in s43.VENUES}


# --- revisión de los parches (2026-12-25): la operación n.º 300 es la vela de las 23:59 del último día ampliado -------
def test_la_operacion_300_a_las_2359_cierra_la_muestra_ese_dia(tmp_path):
    """Su precio en t + 1 está en el día SIGUIENTE. Al contar con operaciones (precio compuesto en t y en t + 1), esa
    vela cuenta: la muestra termina ese día con 300 justas. Si al contar solo se cargaran los días de t, no contaría y
    la muestra se alargaría un día (303 operaciones): el caso que encontró el revisor."""
    reg = _registro(tmp_path / "btc", dias=101, por_dia=3)  # 2026-10-26 → 2027-02-03, 3 por día: 255 en la base
    d = "2027-02-02"
    filas = [_fila(pd.Timestamp(f"{d} 10:00", tz="UTC"), "CALL"), _fila(pd.Timestamp(f"{d} 10:07", tz="UTC"), "PUT"),
             _fila(pd.Timestamp(f"{d} 23:59", tz="UTC"), "CALL")]
    (reg / f"{d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas), encoding="utf-8")
    car = _cargador(_movs_de_registro(reg))
    rep = s43.run(reg, tmp_path / "o.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"), cargador=car,
                  log=lambda *_: None)
    assert rep["muestra"] == "ampliada" and rep["velas_periodo"][1] == d
    assert rep["operaciones"] == 300
