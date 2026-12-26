"""Evaluador de la confirmación de H16a (Estudio 16; nota de procedimiento del 2026-12-23) con datos sintéticos.

Nunca descarga ni lee el registro real. Lo esencial: `ajustar` da EXACTAMENTE lo mismo que `train_frozen` (la receta del
modelo congelado de H16b) con los mismos datos, no ve nada posterior al fin del entrenamiento, solo pide archivos de
Binance hasta el 2026-10-25, y las decisiones salen del mismo `registro.btc_day` con k = 55 y L = 5. Precisión del
2026-12-25: pasado el 2027-02-02, un día que Binance no publica cuenta como día sin decisiones (`dias_sin_publicar`);
segunda precisión del mismo día: antes, 2 reintentos con pausas de 10 y 30 s, y con más de 3 días, error (código 1).
"""

import json
import pickle

import numpy as np
import pandas as pd
import pytest

from tradingbot.data.http import NotFound
from tradingbot.live import anticipada, registro
from tradingbot.research import confirmacion_btc
from tradingbot.research import study16aconf as s16a
from tradingbot.research.sin_evaluar import SinEvaluar

HOY = pd.Timestamp("2027-01-20", tz="UTC")
_DORMIR_REAL = s16a._dormir  # antes de que el autouse `_sin_pausas` lo cambie
E0, E1 = pd.Timestamp("2025-10-26", tz="UTC"), pd.Timestamp("2025-10-28", tz="UTC")  # entrenamiento corto


def _nada(*_a, **_k):
    return None


@pytest.fixture(autouse=True)
def _sin_pausas(monkeypatch):
    """Las pausas de los reintentos (10 y 30 s, segunda precisión del 2026-12-25) no se duermen en las pruebas; las que
    las miran pasan su propio `dormir`."""
    monkeypatch.setattr(s16a, "_dormir", lambda _s: None)


def _prohibido(*_a, **_k):
    raise AssertionError("no debía llamarse")


def _m1(inicio, fin, seed=1):
    idx = pd.date_range(inicio, fin, freq="min", tz="UTC", inclusive="left", name="time")
    r = np.random.default_rng(seed)
    c = 100_000 + np.cumsum(r.normal(0, 20, len(idx)))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) + 5, "l": np.minimum(o, c) - 5, "c": c,
                         "volume": r.uniform(5, 15, len(idx)), "trades": r.integers(50, 150, len(idx)).astype(float),
                         "taker_buy_base": r.uniform(2, 8, len(idx))}, index=idx)


def _s1(inicio, fin, seed=2):
    idx = pd.date_range(inicio, fin, freq="s", tz="UTC", inclusive="left", name="time")
    r = np.random.default_rng(seed)
    c = np.round(100_000 + np.cumsum(r.normal(0, 1.5, len(idx))), 0)  # redondeo → algunos empates
    keep = r.random(len(idx)) > 0.03  # segundos sin operaciones
    df = pd.DataFrame({"h": c + 0.5, "l": c - 0.5, "c": c, "v": r.uniform(0, 2, len(idx)).astype(np.float32),
                       "tb": r.uniform(0, 1, len(idx)).astype(np.float32),
                       "n": r.integers(1, 9, len(idx)).astype(np.float32)}, index=idx)
    return df[keep]


@pytest.fixture(scope="module")
def datos(tmp_path_factory):
    """1 min desde 3 días antes; 1 s: un «mes» (el 26) en carpeta y un «día» (el 27) aparte."""
    d = tmp_path_factory.mktemp("d16a")
    spot = _m1("2025-10-23", "2025-10-28")
    sec = _s1("2025-10-26", "2025-10-28")
    mensual = d / "mensual"
    mensual.mkdir()
    sec[sec.index < pd.Timestamp("2025-10-27", tz="UTC")].to_parquet(mensual / "2025-10.parquet")
    return spot, mensual, sec[sec.index >= pd.Timestamp("2025-10-27", tz="UTC")]


def _frozen(monkeypatch, tmp_path, datos, k, lat):
    """`train_frozen` con sus descargas reemplazadas por los mismos datos sintéticos."""
    spot, mensual, sec_dia = datos
    monkeypatch.setattr(anticipada, "TRAIN_START", E0)
    monkeypatch.setattr(anticipada, "TRAIN_END", E1)
    monkeypatch.setattr(anticipada, "K", k)
    monkeypatch.setattr(anticipada, "LAT", lat)
    monkeypatch.setattr(anticipada, "load", lambda *a, **kw: spot.iloc[: len(spot) // 2])
    monkeypatch.setattr(anticipada, "download_daily",
                        lambda i, *a, **kw: sec_dia if i == "1s" else spot.iloc[len(spot) // 2 - 10:])
    out = tmp_path / "m.pkl"
    anticipada.train_frozen(sec_monthly=mensual, out=out, reg=tmp_path / "r.json", log=lambda *_: None)
    with open(out, "rb") as fh:
        return pickle.load(fh)


def _probs(b, X):
    return b["calibrator"].transform(b["model"].predict_proba(X.to_numpy())[:, 1])


@pytest.mark.parametrize("k,lat", [(50, 10), (55, 5)])
def test_ajustar_es_la_receta_de_train_frozen(monkeypatch, tmp_path, datos, k, lat):
    ref = _frozen(monkeypatch, tmp_path, datos, k, lat)
    spot, mensual, sec_dia = datos
    b = s16a.ajustar(spot, mensual, sec_dia, k=k, lat=lat, ent_inicio=E0, ent_fin=E1, log=lambda *_: None)
    for c in ("features", "k", "latencia", "q", "calib_desde", "n_ajuste", "n_calibracion", "train_start",
              "train_end", "ev_margin", "payout"):
        assert b[c] == ref[c], c
    assert b["n_ajuste"] > 500 and b["n_calibracion"] > 100
    X = pd.DataFrame(np.random.default_rng(3).normal(0, 1, (300, len(b["features"]))), columns=b["features"])
    np.testing.assert_array_equal(_probs(b, X), _probs(ref, X))


def test_ajustar_igual_a_train_frozen_tambien_con_segundos_posteriores(monkeypatch, tmp_path, datos):
    """Con velas de 1 s más allá del fin (que `run` nunca deja pasar), las dos funciones siguen dando lo mismo: protege
    también la regla «vela + 3 min ≤ fin» (con datos solo hasta el fin, las últimas velas ni siquiera tienen etiqueta)."""
    spot, mensual, sec_dia = datos
    con_futuro = (spot, mensual, pd.concat([sec_dia, _s1("2025-10-28", "2025-10-28 00:10", seed=11)]))
    ref = _frozen(monkeypatch, tmp_path, con_futuro, 55, 5)
    b = s16a.ajustar(*con_futuro, ent_inicio=E0, ent_fin=E1, log=lambda *_: None)
    assert (b["q"], b["n_ajuste"], b["n_calibracion"]) == (ref["q"], ref["n_ajuste"], ref["n_calibracion"])
    b2 = s16a.ajustar(*datos, ent_inicio=E0, ent_fin=E1, log=lambda *_: None)
    assert b["n_calibracion"] == b2["n_calibracion"] + 1  # entra la vela de las 23:57 (resultado a las 23:59)
    X = pd.DataFrame(np.random.default_rng(5).normal(0, 1, (300, len(b["features"]))), columns=b["features"])
    np.testing.assert_array_equal(_probs(b, X), _probs(ref, X))


def test_ajustar_no_ve_nada_posterior_al_fin(datos):
    """Dos futuros distintos después de `ent_fin` dan el mismo modelo (sin datos futuros, como en producción, la receta
    deja fuera además las 2 últimas velas, cuyo resultado sí se conocía: igual que `train_frozen`; `run` rechaza
    cualquier dato posterior al 2026-10-25, así que en enero se entrena como H16b)."""
    spot, mensual, sec_dia = datos
    bs = []
    for seed in (9, 10):
        futuro_m = _m1("2025-10-28", "2025-10-29", seed=seed)
        futuro_s = _s1("2025-10-28", "2025-10-29", seed=seed)
        bs.append(s16a.ajustar(pd.concat([spot, futuro_m]), mensual, pd.concat([sec_dia, futuro_s]), ent_inicio=E0,
                               ent_fin=E1, log=lambda *_: None))
    b0, b1 = bs
    assert (b0["q"], b0["n_ajuste"], b0["n_calibracion"], b0["calib_desde"]) == \
           (b1["q"], b1["n_ajuste"], b1["n_calibracion"], b1["calib_desde"])
    X = pd.DataFrame(np.random.default_rng(4).normal(0, 1, (200, len(b0["features"]))), columns=b0["features"])
    np.testing.assert_array_equal(_probs(b0, X), _probs(b1, X))
    assert b0["k"] == 55 and b0["latencia"] == 5 and b0["model_id"] == s16a.MODELO_ID


def test_constantes_de_la_nota():
    assert (s16a.K, s16a.LAT) == (55, 5)
    assert s16a.ENT_INICIO == pd.Timestamp("2025-10-26", tz="UTC")
    assert s16a.ENT_FIN == s16a.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s16a.FIN == s16a.PUERTA == pd.Timestamp("2027-01-19", tz="UTC") == confirmacion_btc.FIN
    assert s16a.INICIO == confirmacion_btc.INICIO
    assert s16a.MESES_ENT[0] == "2025-10" and s16a.MESES_ENT[-1] == "2026-09" and len(s16a.MESES_ENT) == 12
    assert s16a.DIAS_ENT[0] == "2026-10-01" and s16a.DIAS_ENT[-1] == "2026-10-25" and len(s16a.DIAS_ENT) == 25
    assert (s16a.CALIB_FRAC, s16a.SEMILLA_GBM, s16a.MARGEN_EV, s16a.PAGO, s16a.PLAZO_DIAS) == (0.2, 2024, 0.02, 0.85, 14)
    assert anticipada.CALIB_FRAC == s16a.CALIB_FRAC and anticipada.TRAIN_START == s16a.ENT_INICIO
    assert anticipada.TRAIN_END == s16a.ENT_FIN
    d = s16a.dias()
    assert d[0] == "2026-10-26" and d[-1] == "2027-01-18" and len(d) == 85
    assert str(s16a.SALIDA) == "results/estudio16/confirmacion_h16a.json"
    assert s16a.SALIDA != confirmacion_btc.ESTUDIOS["16"]["salida"]
    cfg = confirmacion_btc.ESTUDIOS["16"]  # criterios de H16b
    assert (cfg["alfa"], cfg["nivel_ev"], cfg["semilla"], cfg["min_ops"], cfg["umbral_p"]) == (0.025, 0.95, 16, 0, None)


# ------------------------------------------------------------------------------------------------- descargas ----------
def test_entrenamiento_solo_pide_archivos_hasta_el_25_de_octubre(monkeypatch, tmp_path):
    pedidos = []

    def f(_s, simbolo, intervalo, p, cache):
        pedidos.append((simbolo, intervalo, p, cache.name))
        if intervalo == "1m":
            return _m1(p[:7] + "-01" if len(p) == 7 else p, pd.Timestamp(p if len(p) == 10 else p + "-01") +
                       pd.Timedelta(hours=1))
        return _s1(p[:7] + "-01" if len(p) == 7 else p, pd.Timestamp(p if len(p) == 10 else p + "-01") +
                   pd.Timedelta(minutes=1))

    def f_guarda(_s, simbolo, intervalo, p, cache):
        df = f(_s, simbolo, intervalo, p, cache)
        destino = cache / simbolo / intervalo / f"{p}.parquet"  # como `_archivo`
        destino.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(destino)
        return df

    monkeypatch.setattr(s16a, "_archivo", f_guarda)
    spot, carpeta, sec = s16a.cargar_entrenamiento(HOY, cache=tmp_path, session=object())
    periodos = sorted({p for _, _, p, _ in pedidos})
    assert periodos == sorted(s16a.MESES_ENT + s16a.DIAS_ENT)
    assert all(pd.Timestamp(p if len(p) == 10 else p + "-01", tz="UTC") < s16a.ENT_FIN for p in periodos)
    assert {(i, c) for _, i, p, c in pedidos if len(p) == 7} == {("1m", "mensual"), ("1s", "mensual")}
    assert {(i, c) for _, i, p, c in pedidos if len(p) == 10} == {("1m", "diario"), ("1s", "diario")}
    assert {s for s, *_ in pedidos} == {"BTCUSDT"}
    assert carpeta == tmp_path / "mensual" / "BTCUSDT" / "1s"
    assert sec.index.min() >= pd.Timestamp("2026-10-01", tz="UTC") and sec.index.max() < s16a.ENT_FIN
    assert spot.index.min() < pd.Timestamp("2025-10-02", tz="UTC")


def _falla(exc):
    def f(*_a, **_k):
        raise exc
    return f


def test_sin_publicar_espera_14_dias_y_luego_error(monkeypatch, tmp_path):
    monkeypatch.setattr(s16a, "_archivo", _falla(NotFound("404")))
    with pytest.raises(SinEvaluar):
        s16a.cargar_entrenamiento(pd.Timestamp("2027-02-01 23:59", tz="UTC"), cache=tmp_path, session=object())
    with pytest.raises(SystemExit) as e:
        s16a.cargar_entrenamiento(pd.Timestamp("2027-02-02", tz="UTC"), cache=tmp_path, session=object())
    assert not isinstance(e.value, SinEvaluar)


@pytest.mark.parametrize("exc", [ConnectionError("x"), OSError("x"), RuntimeError("x")])
def test_fallo_de_red_en_entrenamiento_espera(monkeypatch, tmp_path, exc):
    monkeypatch.setattr(s16a, "_archivo", _falla(exc))
    with pytest.raises(SinEvaluar):
        s16a.cargar_entrenamiento(HOY, cache=tmp_path, session=object())


# ------------------------------------------------------------------------------------------------- run ----------------
def test_puerta_y_ya_evaluado_sin_cargar(tmp_path):
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"), cargar=_prohibido)
    assert not isinstance(e.value, SinEvaluar)
    (tmp_path / "c.json").write_text("{}", encoding="utf-8")
    assert s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_prohibido, log=lambda *_: None) is None


def _bundle_falso(*_a, **_k):
    return {"model": None, "calibrator": None, "features": [], "k": 55, "latencia": 5, "q": 0.05,
            "model_id": s16a.MODELO_ID}


def _carga_ok(_hoy):
    idx = pd.date_range("2026-10-25 23:00", periods=60, freq="min", tz="UTC")
    return pd.DataFrame({"c": 1.0}, index=idx), None, pd.DataFrame({"c": 1.0}, index=idx)


def test_rechaza_datos_de_entrenamiento_posteriores(tmp_path):
    def carga(_h):
        s, c, d = _carga_ok(_h)
        return pd.concat([s, pd.DataFrame({"c": 1.0}, index=[s16a.ENT_FIN])]), c, d

    with pytest.raises(SystemExit, match="pasan del"):
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=carga, entrenar=_prohibido, log=lambda *_: None)
    assert not (tmp_path / "c.json").exists()


def test_rechaza_un_modelo_que_no_es_k55_l5(tmp_path):
    def malo(*a, **k):
        return {**_bundle_falso(), "k": 50, "latencia": 10}

    with pytest.raises(SystemExit, match="k = 55"):
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=malo, decidir=_prohibido,
                 log=lambda *_: None)


def _filas(dia, modelo=s16a.MODELO_ID):
    out = []
    for i, t in enumerate(pd.date_range(dia, periods=40, freq="35min", tz="UTC")):  # dentro del día
        res = ["gana", "gana", "pierde", "empate", None][i % 5]
        out.append({"vela": t.isoformat(), "lado": "CALL", "p": 0.58, "ev85": 0.03 if i % 7 else 0.019,
                    "ev87": 0.05, "umbral_060": i % 3 == 0, "cuarto_hora": t.minute % 15 == 14,
                    "resultado": res, "modelo": modelo})
    return out


def test_run_pide_los_85_dias_y_usa_los_criterios_de_h16b(tmp_path, monkeypatch):
    pedidos = []

    def decidir(dia, bundle):
        assert bundle["k"] == 55 and bundle["latencia"] == 5
        pedidos.append(dia)
        return _filas(dia)

    llamadas = []
    original = confirmacion_btc.evaluar

    def evaluar(df, estudio, n_boot):
        llamadas.append(estudio)
        return original(df, estudio, n_boot)

    monkeypatch.setattr(s16a, "evaluar", evaluar)
    rep = s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso, decidir=decidir,
                   n_boot=200, log=lambda *_: None)
    assert pedidos == s16a.dias() and llamadas == ["16"]
    assert (tmp_path / "c.json").exists() and rep["veredicto"] in ("CONFIRMA", "NO CONFIRMA")
    assert rep["sin_resultado"] > 0 and rep["alfa"] == 0.025
    assert set(rep["criterios"]) == {"binomial", "wilson95_mayor_equilibrio", "ev_limite_inferior_mayor_0"}
    assert rep["modelo"]["model_id"] == s16a.MODELO_ID and "model" not in rep["modelo"]
    assert rep["velas_periodo"] == ["2026-10-26", "2027-01-18"]


@pytest.mark.parametrize("hoy,espera", [(pd.Timestamp("2027-02-01", tz="UTC"), True),
                                        (pd.Timestamp("2027-02-02", tz="UTC"), False)])
def test_dia_sin_publicar_al_decidir(tmp_path, hoy, espera):
    """Antes del plazo espera (3) sin escribir nada. Desde el 2027-02-02 (precisión del 2026-12-25; antes era error)
    el día cuenta como día sin decisiones, la evaluación sigue y el informe lo lista."""
    def decidir(dia, bundle):
        if dia == "2027-01-18":
            raise FileNotFoundError("Binance aún no publica 1s del 2027-01-18")
        return []

    kw = dict(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
              decidir=decidir, n_boot=50, log=lambda *_: None)
    if espera:
        with pytest.raises(SinEvaluar):
            s16a.run(**kw)
        assert not (tmp_path / "c.json").exists()
    else:
        assert s16a.run(**kw)["dias_sin_publicar"] == ["2027-01-18"] and (tmp_path / "c.json").exists()


def test_fallo_de_red_al_decidir_espera(tmp_path):
    with pytest.raises(SinEvaluar):
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=_falla(ConnectionError("x")), log=lambda *_: None)


def test_tabla_filtra_ventana_modelo_margen_y_repetidas():
    filas = (_filas("2026-10-25") + _filas("2026-10-26") + _filas("2026-10-26") + _filas("2027-01-19")
             + _filas("2026-11-01", modelo="otro"))
    t = s16a.tabla(filas)
    assert t["vela"].min() >= s16a.INICIO and t["vela"].max() < s16a.FIN
    assert (t["modelo"] == s16a.MODELO_ID).all() and (t["ev85"].astype(float) >= 0.02).all()
    assert t["vela"].is_unique and len(t) == sum(1 for i in range(40) if i % 7)
    assert s16a.tabla([]).empty


def test_decisiones_del_dia_es_btc_day_con_el_modelo(monkeypatch, tmp_path):
    vistos = []
    monkeypatch.setattr(registro, "btc_day", lambda dia, cache, bundle: vistos.append((dia, cache, bundle)) or [])
    b = _bundle_falso()
    assert s16a.decisiones_del_dia("2026-11-03", b, cache=tmp_path) == []
    assert vistos == [("2026-11-03", tmp_path, b)]


def test_btc_day_con_k55_l5_usa_la_etiqueta_de_h16a(monkeypatch, tmp_path, datos):
    """De punta a punta con un modelo entrenado por `ajustar`: la etiqueta del registro es la de k = 55, L = 5."""
    from tradingbot.research.study16 import label, minute_table

    spot, mensual, sec_dia = datos
    b = s16a.ajustar(spot, mensual, sec_dia, ent_inicio=E0, ent_fin=E1, log=lambda *_: None)
    m1 = _m1("2025-10-25", "2025-10-29", seed=5)
    sec = _s1("2025-10-28", "2025-10-29", seed=6)

    def dl(intervalo, ini, fin, cache, symbol="BTCUSDT"):
        df = m1 if intervalo == "1m" else sec
        out = df[(df.index >= pd.Timestamp(ini, tz="UTC")) & (df.index < pd.Timestamp(fin, tz="UTC"))]
        if out.empty:
            raise FileNotFoundError("sin publicar")
        return out

    monkeypatch.setattr(registro, "download_daily", dl)
    ks = []
    original_pf = registro.partial_features
    monkeypatch.setattr(registro, "partial_features", lambda *a: ks.append(a[3]) or original_pf(*a))
    b = {**b, "q": 0.0, "ev_margin": -10.0}  # todas las velas, para comparar la etiqueta de cada una
    filas = registro.btc_day("2025-10-28", cache=tmp_path, bundle=b)
    assert len(filas) > 1000 and all(f["modelo"] == s16a.MODELO_ID for f in filas)
    assert ks == [55]  # bloque parcial hasta el segundo 55
    tab = minute_table(sec, pd.date_range("2025-10-28", periods=1440, freq="min", tz="UTC"))
    y = pd.Series(label(tab, 55, 5), index=tab.index)
    # entrada a t + 55 + 5 = t + 60 s y vencimiento 60 s después: la MISMA etiqueta que H16b (50 + 10); cambia la decisión
    o, c = tab["Q60"], tab["Q120"]
    np.testing.assert_array_equal(y.to_numpy(), np.where(o.isna() | c.isna(), np.nan,
                                                          np.sign(np.round((c - o) / 0.005))))
    for f in filas:
        t = pd.Timestamp(f["vela"])
        lado = 1 if f["lado"] == "CALL" else -1
        esp = None if np.isnan(y[t]) else ("empate" if y[t] == 0 else ("gana" if y[t] == lado else "pierde"))
        assert f["resultado"] == esp
    assert any(f["resultado"] is None for f in filas)  # últimas velas sin el día siguiente


def test_cli_y_cola(monkeypatch, tmp_path):
    import importlib.util
    from pathlib import Path

    from tradingbot import cli

    monkeypatch.setattr(s16a, "SALIDA", tmp_path / "c.json")

    def espera(*_a, **_k):
        raise SinEvaluar("aún no")

    monkeypatch.setattr(s16a, "run", espera)
    assert cli.main(["research", "study16aconf"]) == 3
    monkeypatch.setattr(s16a, "run", lambda *a, **k: (tmp_path / "c.json").write_text("{}"))
    assert cli.main(["research", "study16aconf"]) == 0
    spec = importlib.util.spec_from_file_location("cola", Path(__file__).parents[1] / "scripts" / "cola_estudios.py")
    cola = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cola)
    assert cola.ORDEN.match("tbot research study16aconf")


def test_carpeta_mensual_con_un_archivo_de_mas_es_error(monkeypatch, tmp_path):
    def f(_s, simbolo, intervalo, p, cache):
        destino = cache / simbolo / intervalo / f"{p}.parquet"
        destino.parent.mkdir(parents=True, exist_ok=True)
        df = _m1("2025-10-01", "2025-10-01 00:05") if intervalo == "1m" else _s1("2025-10-01", "2025-10-01 00:00:10")
        df.to_parquet(destino)
        return df

    monkeypatch.setattr(s16a, "_archivo", f)
    extra = tmp_path / "mensual" / "BTCUSDT" / "1s" / "2026-10.parquet"
    extra.parent.mkdir(parents=True)
    _s1("2026-10-01", "2026-10-01 00:00:10").to_parquet(extra)
    with pytest.raises(SystemExit, match="no exactamente") as e:
        s16a.cargar_entrenamiento(HOY, cache=tmp_path, session=object())
    assert not isinstance(e.value, SinEvaluar)


@pytest.mark.parametrize("hoy,espera", [(pd.Timestamp("2027-02-01", tz="UTC"), True),
                                        (pd.Timestamp("2027-02-02", tz="UTC"), False)])
def test_red_con_plazo_en_entrenamiento_y_decisiones(monkeypatch, tmp_path, hoy, espera):
    monkeypatch.setattr(s16a, "_archivo", _falla(OSError("disco")))
    with pytest.raises(SystemExit) as e:
        s16a.cargar_entrenamiento(hoy, cache=tmp_path, session=object())
    assert isinstance(e.value, SinEvaluar) is espera
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=_falla(RuntimeError("x")), log=lambda *_: None)
    assert isinstance(e.value, SinEvaluar) is espera


class _Cargo(Exception):
    """Marca que `run` llegó a cargar el año de entrenamiento."""


def _cargar_marca(_hoy):
    raise _Cargo


@pytest.mark.parametrize("hoy,espera", [(pd.Timestamp("2027-01-20", tz="UTC"), True),
                                        (pd.Timestamp("2027-02-02", tz="UTC"), False)])
def test_ultimo_dia_sin_publicar_espera_sin_descargar_el_año(monkeypatch, tmp_path, hoy, espera):
    """Antes del plazo espera (3) sin descargar el año. Desde el 2027-02-02 (precisión del 2026-12-25; antes era error)
    ya no detiene la corrida: sigue a cargar el año y ese día se trata al decidir."""
    from tradingbot.live import anticipada as ant

    pedidos = []

    def dl(intervalo, ini, fin, cache, symbol="BTCUSDT"):
        pedidos.append((intervalo, ini, fin, symbol))
        raise FileNotFoundError("sin publicar")

    monkeypatch.setattr(ant, "download_daily", dl)
    with pytest.raises(SinEvaluar if espera else _Cargo):
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, cargar=_prohibido if espera else _cargar_marca,
                 log=lambda *_: None)
    assert pedidos == [("1m", "2027-01-18", "2027-01-19", "BTCUSDT")]


# --- verificación independiente del 2026-12-25 (sesión local): pruebas para añadir al final de este archivo ----------
# Cubren lo que seguía en verde al sembrar errores: semilla del GBM y corte de calibración con varios días, el 1 s y la
# red al comprobar el último día, archivo cortado, puerta exacta y su orden, run() y la CLI sin argumentos (archivo,
# 10 000 réplicas, reloj en UTC), el texto del veredicto, los bordes de la tabla y el informativo p ≥ 0,60.


def test_ajustar_usa_la_semilla_2024_del_gbm(monkeypatch, datos):
    """La semilla solo cambia el modelo con más de 200 000 filas de ajuste (el GBM toma una submuestra para sus
    intervalos): con datos chicos, otra semilla da el mismo modelo y la comparación con `train_frozen` no la ve. En
    enero serán ~406 000 (H16b: 406 093); al pasar del tope de 400 000 queda 1 de cada 2 (~203 000), más de 200 000:
    ahí la semilla sí cambia el modelo. Por eso se mira lo que recibe el GBM."""
    vistos = []
    real = s16a.fit_predict_proba

    def espia(nombre, X_fit, y_fit, X_list, **kw):
        vistos.append((nombre, kw))
        return real(nombre, X_fit, y_fit, X_list, **kw)

    monkeypatch.setattr(s16a, "fit_predict_proba", espia)
    spot, mensual, sec_dia = datos
    b = s16a.ajustar(spot, mensual, sec_dia, ent_inicio=E0, ent_fin=E1, log=lambda *_: None)
    assert len(vistos) == 1 and vistos[0][0] == "gbm"
    assert vistos[0][1] == {"seed": 2024, "features": b["features"]}  # sin `max_rows`: el tope de siempre, como H16b


@pytest.fixture(scope="module")
def datos_largos(tmp_path_factory):
    """Seis días de entrenamiento (2025-10-26 → 10-31). Con dos días, el corte de calibración (fila del 80 % redondeada
    al día) cae el mismo día con 80 % que con 90 %."""
    d = tmp_path_factory.mktemp("d16a_largo")
    spot = _m1("2025-10-23", "2025-11-01", seed=21)
    sec = _s1("2025-10-26", "2025-11-01", seed=22)
    mensual = d / "mensual"
    mensual.mkdir()
    corte = pd.Timestamp("2025-10-31", tz="UTC")
    sec[sec.index < corte].to_parquet(mensual / "2025-10.parquet")
    return spot, mensual, sec[sec.index >= corte]


def test_ajustar_corta_la_calibracion_en_el_80_por_ciento_con_varios_dias(monkeypatch, tmp_path, datos_largos):
    """Con seis días: ~8 637 filas; la del 80 % (≈ 6 909) cae el 2025-10-30 y la del 90 % (≈ 7 773), el 10-31.
    `ajustar` debe cortar donde corta `train_frozen` (la receta de H16b), con k = 55 y L = 5."""
    spot, mensual, sec_dia = datos_largos
    fin = pd.Timestamp("2025-11-01", tz="UTC")
    monkeypatch.setattr(anticipada, "TRAIN_START", E0)
    monkeypatch.setattr(anticipada, "TRAIN_END", fin)
    monkeypatch.setattr(anticipada, "K", 55)
    monkeypatch.setattr(anticipada, "LAT", 5)
    monkeypatch.setattr(anticipada, "load", lambda *a, **kw: spot.iloc[: len(spot) // 2])
    monkeypatch.setattr(anticipada, "download_daily",
                        lambda i, *a, **kw: sec_dia if i == "1s" else spot.iloc[len(spot) // 2 - 10:])
    anticipada.train_frozen(sec_monthly=mensual, out=tmp_path / "m.pkl", reg=tmp_path / "r.json", log=lambda *_: None)
    with open(tmp_path / "m.pkl", "rb") as fh:
        ref = pickle.load(fh)
    b = s16a.ajustar(spot, mensual, sec_dia, ent_inicio=E0, ent_fin=fin, log=lambda *_: None)
    assert b["calib_desde"] == ref["calib_desde"] == "2025-10-30 00:00:00+00:00"
    assert (b["n_ajuste"], b["n_calibracion"], b["q"]) == (ref["n_ajuste"], ref["n_calibracion"], ref["q"])
    X = pd.DataFrame(np.random.default_rng(7).normal(0, 1, (300, len(b["features"]))), columns=b["features"])
    np.testing.assert_array_equal(_probs(b, X), _probs(ref, X))


@pytest.mark.parametrize("hoy,espera", [(pd.Timestamp("2027-02-01 23:59", tz="UTC"), True),
                                        (pd.Timestamp("2027-02-02", tz="UTC"), False)])
def test_ultimo_dia_pide_el_1m_y_el_1s_y_la_red_espera_hasta_el_plazo(monkeypatch, tmp_path, hoy, espera):
    """Precisión (a): antes de descargar el año se comprueban el 1 min Y el 1 s del 2027-01-18; si solo falta el 1 s
    también espera (3) sin cargar nada. Desde el 2027-02-02 (precisión del 2026-12-25) que falte ya no detiene la
    corrida: sigue a cargar el año. Un fallo de red al comprobarlo espera hasta el 2027-02-02; después, error."""
    pedidos = []

    def solo_falta_el_1s(intervalo, ini, fin, cache, symbol="BTCUSDT"):
        pedidos.append((intervalo, ini, fin, symbol))
        if intervalo == "1s":
            raise FileNotFoundError("Binance aún no publica 1s del 2027-01-18")
        return pd.DataFrame()

    monkeypatch.setattr(anticipada, "download_daily", solo_falta_el_1s)
    with pytest.raises(SinEvaluar if espera else _Cargo):
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, cargar=_prohibido if espera else _cargar_marca,
                 log=lambda *_: None)
    assert pedidos == [("1m", "2027-01-18", "2027-01-19", "BTCUSDT"), ("1s", "2027-01-18", "2027-01-19", "BTCUSDT")]
    monkeypatch.setattr(anticipada, "download_daily", _falla(RuntimeError("red caída")))
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, cargar=_prohibido, log=lambda *_: None)
    assert isinstance(e.value, SinEvaluar) is espera
    assert not (tmp_path / "c.json").exists()


@pytest.mark.parametrize("nombre", ["flujo cortado", "csv ilegible", "csv vacío", "zip dañado"])
def test_archivo_cortado_o_ilegible_espera_en_todas_las_descargas(monkeypatch, tmp_path, nombre):
    """Nota del 2026-12-23, punto 5: un archivo cortado espera (3), como un fallo de red, al descargar el año, al
    comprobar el último día y al decidir cada día; no se escribe nada."""
    import zipfile
    import zlib

    exc = {"flujo cortado": zlib.error(nombre), "csv ilegible": pd.errors.ParserError(nombre),
           "csv vacío": pd.errors.EmptyDataError(nombre), "zip dañado": zipfile.BadZipFile(nombre)}[nombre]
    monkeypatch.setattr(s16a, "_archivo", _falla(exc))
    with pytest.raises(SinEvaluar):
        s16a.cargar_entrenamiento(HOY, cache=tmp_path, session=object())
    monkeypatch.setattr(anticipada, "download_daily", _falla(exc))
    with pytest.raises(SinEvaluar):
        s16a.comprobar_ultimo_dia(HOY, cache=tmp_path)
    with pytest.raises(SinEvaluar):
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=_falla(exc), log=lambda *_: None)
    assert not (tmp_path / "c.json").exists()


def test_la_puerta_abre_a_las_00_00_utc_y_va_antes_que_ya_evaluado(tmp_path):
    """La puerta abre justo el 2027-01-19 00:00 UTC (lo siguiente es comprobar el último día) y va ANTES de «ya se
    evaluó»: un resultado que existiera un microsegundo antes no da el código 0, no se muestra ni se toca."""
    def aun_no(_hoy):
        raise SinEvaluar("aún no")

    with pytest.raises(SinEvaluar):
        s16a.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-19", tz="UTC"), comprobar=aun_no,
                 cargar=_prohibido, log=_prohibido)
    out = tmp_path / "c.json"
    out.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=out, hoy=pd.Timestamp("2027-01-18 23:59:59.999999", tz="UTC"), comprobar=_prohibido,
                 cargar=_prohibido, log=_prohibido)
    assert not isinstance(e.value, SinEvaluar) and "reservadas" in str(e.value.code)
    assert out.read_text(encoding="utf-8") == "{}"


def test_valores_por_defecto_de_run_como_la_llama_la_cola():
    """La CLI llama a `run()` sin argumentos: estos son los valores con que se evalúa de verdad."""
    import inspect

    firma = inspect.signature(s16a.run).parameters
    assert firma["salida"].default is None and firma["hoy"].default is None and firma["n_boot"].default == 10_000
    assert firma["cargar"].default is s16a.cargar_entrenamiento and firma["entrenar"].default is s16a.ajustar
    assert firma["decidir"].default is s16a.decisiones_del_dia
    assert firma["comprobar"].default is s16a.comprobar_ultimo_dia


def test_run_sin_argumentos_guarda_en_su_archivo_con_10000_replicas_y_sin_el_modelo(monkeypatch, tmp_path):
    """Sin `salida` ni `n_boot` (como la cola): guarda SOLO results/estudio16/confirmacion_h16a.json (el que mira la
    CLI; nunca el de H16b), el criterio del EV recibe 10 000 réplicas y el informe no lleva el modelo ni el calibrador.
    La segunda corrida no carga nada."""
    import json

    monkeypatch.chdir(tmp_path)
    replicas = []
    original = confirmacion_btc.evaluar

    def evaluar(df, estudio, n_boot):
        replicas.append(n_boot)
        return original(df, estudio, 200)  # 200 réplicas para que la prueba sea rápida

    monkeypatch.setattr(s16a, "evaluar", evaluar)
    rep = s16a.run(hoy=HOY, comprobar=_nada, cargar=_carga_ok, decidir=lambda d, b: _filas(d), log=lambda *_: None,
                   entrenar=lambda *a, **k: {**_bundle_falso(), "model": object(), "calibrator": object()})
    assert replicas == [10_000] and rep["veredicto"] in ("CONFIRMA", "NO CONFIRMA")
    carpeta = tmp_path / "results" / "estudio16"
    assert sorted(p.name for p in carpeta.iterdir()) == ["confirmacion_h16a.json"] == [s16a.SALIDA.name]
    guardado = json.loads((tmp_path / s16a.SALIDA).read_text(encoding="utf-8"))
    assert guardado["veredicto"] == rep["veredicto"] and {"model", "calibrator"}.isdisjoint(guardado["modelo"])
    assert s16a.run(hoy=HOY, comprobar=_prohibido, cargar=_prohibido, log=lambda *_: None) is None


def test_el_veredicto_sale_de_pasa_en_el_informe_y_en_el_archivo(tmp_path):
    """Todo «gana» → CONFIRMA; todo «pierde» → NO CONFIRMA; igual en el archivo guardado."""
    import json

    for res, veredicto in (("gana", "CONFIRMA"), ("pierde", "NO CONFIRMA")):
        def decidir(dia, bundle, res=res):
            return [dict(f, resultado=res) for f in _filas(dia)]

        out = tmp_path / f"{res}.json"
        rep = s16a.run(salida=out, hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso, decidir=decidir,
                       n_boot=200, log=lambda *_: None)
        assert rep["pasa"] is (res == "gana") and rep["veredicto"] == veredicto
        assert json.loads(out.read_text(encoding="utf-8"))["veredicto"] == veredicto


@pytest.mark.parametrize("en_contra", ["binomial", "wilson95_mayor_equilibrio", "ev_limite_inferior_mayor_0"])
def test_no_confirma_con_un_solo_criterio_en_contra(monkeypatch, tmp_path, en_contra):
    """Los tres criterios → CONFIRMA; con uno solo en contra (y los otros dos a favor), NO CONFIRMA."""
    criterios = {c: c != en_contra for c in ("binomial", "wilson95_mayor_equilibrio", "ev_limite_inferior_mayor_0")}
    monkeypatch.setattr(s16a, "evaluar", lambda df, estudio, n_boot: {"criterios": dict(criterios), "pasa": False})
    rep = s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                   decidir=lambda d, b: [], n_boot=50, log=lambda *_: None)
    assert rep["veredicto"] == "NO CONFIRMA"


class _RelojUTC:
    """Sustituye a `pd` en el módulo con el instante fijo `hora` (UTC): `pd.Timestamp.now(tz)` da ese instante en la
    zona pedida y, sin zona, la hora de reloj de un servidor en UTC (como en GitHub), sin zona."""

    def __init__(self, hora):
        instante = pd.Timestamp(hora, tz="UTC")

        class Timestamp:
            @staticmethod
            def now(tz=None):
                return instante.tz_convert(tz) if tz else instante.tz_localize(None)

        self.Timestamp = Timestamp

    def __getattr__(self, nombre):
        return getattr(pd, nombre)


def test_run_sin_hoy_usa_el_reloj_en_utc(monkeypatch, tmp_path):
    """Sin `hoy` (así corre en la cola): un segundo antes del 2027-01-19 00:00 UTC, error a la vista; a las 00:00 UTC
    pasa la puerta y `comprobar` recibe esa hora con zona UTC. Una hora sin zona no se puede comparar con la puerta."""
    vistos = []

    def comprobar(hoy):
        vistos.append(hoy)
        raise SinEvaluar("aún no")

    monkeypatch.setattr(s16a, "pd", _RelojUTC("2027-01-18 23:59:59"))
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", comprobar=_prohibido, cargar=_prohibido, log=_prohibido)
    assert not isinstance(e.value, SinEvaluar) and "reservadas" in str(e.value.code)
    monkeypatch.setattr(s16a, "pd", _RelojUTC("2027-01-19 00:00:00"))
    with pytest.raises(SinEvaluar):
        s16a.run(salida=tmp_path / "c.json", comprobar=comprobar, cargar=_prohibido, log=_prohibido)
    assert vistos == [pd.Timestamp("2027-01-19", tz="UTC")] and str(vistos[0].tz) == "UTC"


def test_rechaza_segundos_diarios_posteriores_al_25_de_octubre(tmp_path):
    """La guarda contra datos futuros mira también las velas de 1 s diarias, no solo las de 1 min."""
    def carga(_hoy):
        s, c, d = _carga_ok(_hoy)
        return s, c, pd.concat([d, pd.DataFrame({"c": 1.0}, index=[s16a.ENT_FIN])])

    with pytest.raises(SystemExit, match="pasan del") as e:
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=carga, entrenar=_prohibido,
                 log=lambda *_: None)
    assert not isinstance(e.value, SinEvaluar) and not (tmp_path / "c.json").exists()


@pytest.mark.parametrize("k,lat", [(55, 10), (50, 5)])
def test_rechaza_un_modelo_con_solo_k_o_solo_l_de_h16a(tmp_path, k, lat):
    """Basta que uno de los dos no sea el de H16a (k = 55, L = 5) para no evaluar."""
    with pytest.raises(SystemExit, match="k = 55"):
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, decidir=_prohibido,
                 entrenar=lambda *a, **kw: {**_bundle_falso(), "k": k, "latencia": lat}, log=lambda *_: None)


def test_tabla_bordes_de_la_ventana_y_del_margen_de_ev():
    """Bordes exactos: entran las velas del 2026-10-26 00:00 y del 2027-01-18 23:59; no entran la del 2026-10-25 23:59
    ni la del 2027-01-19 00:00. Margen EV ≥ 0,02 con el valor guardado (4 decimales): 0,0200 entra y 0,0199 no."""
    def fila(vela, ev85):
        return {"vela": pd.Timestamp(vela, tz="UTC").isoformat(), "lado": "CALL", "p": 0.56, "umbral_060": False,
                "ev85": ev85, "ev87": 0.05, "cuarto_hora": False, "resultado": "gana", "modelo": s16a.MODELO_ID}

    filas = [fila("2026-10-25 23:59", 0.03), fila("2026-10-26 00:00", 0.02), fila("2026-11-01 12:00", 0.0199),
             fila("2026-11-01 12:01", 0.0200), fila("2027-01-18 23:59", 0.02), fila("2027-01-19 00:00", 0.03)]
    t = s16a.tabla(filas)
    assert [str(v) for v in t["vela"]] == ["2026-10-26 00:00:00+00:00", "2026-11-01 12:01:00+00:00",
                                            "2027-01-18 23:59:00+00:00"]


def test_informativo_p060_con_la_marca_exacta_del_registro(tmp_path):
    """Informativo «p ≥ 0,60» (nota del 2026-12-23, punto 4): cuenta la marca exacta `umbral_060`; una señal guardada
    con p = 0,6 (redondeada) pero sin la marca no entra."""
    def decidir(dia, bundle):
        filas = _filas(dia)
        for i, f in enumerate(filas):
            f["p"], f["umbral_060"] = (0.61, True) if i % 2 == 0 else (0.6, False)
        return filas

    rep = s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                   decidir=decidir, n_boot=50, log=lambda *_: None)
    esperadas = sum(1 for d in s16a.dias() for i, f in enumerate(_filas(d))
                    if i % 2 == 0 and f["ev85"] >= 0.02 and f["resultado"] is not None)
    assert rep["informativo"]["p_ge_060"]["operaciones"] == esperadas > 0


def test_cli_llama_a_run_sin_argumentos(monkeypatch, tmp_path):
    """La CLI no cambia nada de la evaluación: llama a `run()` sin argumentos y mira el archivo de salida."""
    from tradingbot import cli

    llamadas = []
    salida = tmp_path / "c.json"
    monkeypatch.setattr(s16a, "SALIDA", salida)
    monkeypatch.setattr(s16a, "run", lambda *a, **k: llamadas.append((a, k)) or salida.write_text("{}"))
    assert cli.main(["research", "study16aconf"]) == 0 and llamadas == [((), {})]


# --- precisión de H16a del 2026-12-25 (docs/01): días sin publicar pasado el plazo, «::error::» y versiones ----------
# Desde el 2027-02-02 00:00 UTC un día de decisión sin publicar (404) cuenta como día sin decisiones y se lista en
# `dias_sin_publicar`; antes del plazo se espera (3). Un fallo de red o de E/S, o un archivo del entrenamiento que
# falte, sigue siendo error pasado el plazo.
PLAZO = pd.Timestamp("2027-02-02", tz="UTC")
JUSTO_ANTES = pd.Timestamp("2027-02-01 23:59:59.999999", tz="UTC")
_SIN_PUBLICAR = {"2026-11-05": FileNotFoundError("Binance aún no publica 1m del 2026-11-05"),
                 "2026-11-20": NotFound("https://data.binance.vision/x/BTCUSDT-1s-2026-11-20.zip"),
                 "2026-12-24": FileNotFoundError("Binance aún no publica 1s del 2026-12-24")}


def _decidir_sin_publicar(pedidos):
    def decidir(dia, bundle):
        pedidos.append(dia)
        if dia in _SIN_PUBLICAR:
            raise _SIN_PUBLICAR[dia]
        return _filas(dia)
    return decidir


@pytest.mark.parametrize("hoy", [PLAZO, pd.Timestamp("2027-03-15 10:00", tz="UTC")])
def test_dia_sin_publicar_pasado_el_plazo_cuenta_sin_decisiones(monkeypatch, tmp_path, hoy):
    """Desde el 2027-02-02 00:00 UTC exacto: un día cuyo archivo Binance no publica (FileNotFoundError de
    `download_daily` o NotFound) no aporta filas y queda listado, ordenado; la evaluación sigue con TODOS los demás
    días, enteros, y se escribe."""
    import json

    vistas, pedidos, avisos = [], [], []
    original = confirmacion_btc.evaluar

    def evaluar(df, estudio, n_boot):
        vistas.append(df.copy())
        return original(df, estudio, n_boot)

    monkeypatch.setattr(s16a, "evaluar", evaluar)
    rep = s16a.run(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                   decidir=_decidir_sin_publicar(pedidos), n_boot=50, log=avisos.append)
    assert list(dict.fromkeys(pedidos)) == s16a.dias()  # no se detiene en un día sin publicar (3 = el tope)
    assert all(pedidos.count(d) == (3 if d in _SIN_PUBLICAR else 1) for d in s16a.dias())  # 2 reintentos
    assert rep["dias_sin_publicar"] == ["2026-11-05", "2026-11-20", "2026-12-24"] == sorted(_SIN_PUBLICAR)
    (df,) = vistas
    assert not df["vela"].dt.strftime("%Y-%m-%d").isin(list(_SIN_PUBLICAR)).any()  # sin filas de esos días
    otros = [d for d in s16a.dias() if d not in _SIN_PUBLICAR]
    pd.testing.assert_frame_equal(df, s16a.tabla([f for d in otros for f in _filas(d)]))  # los demás, enteros
    assert rep["operaciones"] > 0 and rep["veredicto"] in ("CONFIRMA", "NO CONFIRMA")
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert guardado["dias_sin_publicar"] == rep["dias_sin_publicar"]
    assert [a for a in avisos if "sin decisiones" in a and "2026-11-20" in a]  # se avisa de cada día
    assert len([a for a in avisos if "sin decisiones" in a]) == 3
    assert avisos[-1].endswith("días sin publicar: 2026-11-05, 2026-11-20, 2026-12-24")


@pytest.mark.parametrize("exc", [FileNotFoundError("Binance aún no publica 1s del 2026-11-05"), NotFound("404")])
@pytest.mark.parametrize("hoy", [HOY, JUSTO_ANTES])
def test_dia_sin_publicar_antes_del_plazo_espera(tmp_path, exc, hoy):
    """El mismo caso antes del 2027-02-02 00:00 UTC: espera (3) en el primer día sin publicar, sin pedir más días, sin
    avisos de «día sin decisiones» y sin escribir nada (como antes de la precisión)."""
    pedidos = []

    def decidir(dia, bundle):
        pedidos.append(dia)
        if dia == "2026-11-05":
            raise exc
        return _filas(dia)

    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=decidir, n_boot=50, log=_prohibido)
    assert isinstance(e.value, SinEvaluar) and "2026-11-05" in str(e.value) and "2027-02-02" in str(e.value)
    assert pedidos == s16a.dias()[: s16a.dias().index("2026-11-05") + 1]
    assert not (tmp_path / "c.json").exists()


@pytest.mark.parametrize("exc", [FileNotFoundError("Binance aún no publica 1m del 2027-01-18"), NotFound("404")])
def test_comprobar_ultimo_dia_pasado_el_plazo_no_detiene(monkeypatch, tmp_path, exc):
    """La comprobación previa (a): un 404 del 2027-01-18 espera (3) hasta el plazo; desde el 2027-02-02 00:00 UTC solo
    avisa y deja seguir (ese día se trata al decidir)."""
    monkeypatch.setattr(anticipada, "download_daily", _falla(exc))
    avisos = []
    assert s16a.comprobar_ultimo_dia(PLAZO, cache=tmp_path, log=avisos.append) is None
    assert len(avisos) == 1 and "2027-01-18" in avisos[0] and "2027-02-02" in avisos[0]
    with pytest.raises(SinEvaluar):
        s16a.comprobar_ultimo_dia(JUSTO_ANTES, cache=tmp_path, log=_prohibido)


def test_404_del_ultimo_dia_pasado_el_plazo_sigue_y_lo_lista(monkeypatch, tmp_path):
    """De punta a punta con la comprobación real: el 2027-02-02 el 2027-01-18 sigue sin publicar; la corrida no se
    detiene, entrena, decide los otros 84 días y lista ese día en el informe."""
    import json

    pedidos, decididos = [], []

    def dl(intervalo, ini, fin, cache, symbol="BTCUSDT"):
        pedidos.append((intervalo, ini, fin, symbol))
        raise FileNotFoundError(f"Binance aún no publica {intervalo} del {ini}")

    def decidir(dia, bundle):
        decididos.append(dia)
        if dia == "2027-01-18":
            raise FileNotFoundError("Binance aún no publica 1m del 2027-01-18")
        return _filas(dia)

    monkeypatch.setattr(anticipada, "download_daily", dl)
    rep = s16a.run(salida=tmp_path / "c.json", hoy=PLAZO, cargar=_carga_ok, entrenar=_bundle_falso, decidir=decidir,
                   n_boot=50, log=lambda *_: None)
    assert pedidos == [("1m", "2027-01-18", "2027-01-19", "BTCUSDT")]
    assert decididos == s16a.dias() + ["2027-01-18", "2027-01-18"]  # el último día, con sus 2 reintentos
    assert rep["dias_sin_publicar"] == ["2027-01-18"] and rep["operaciones"] > 0
    assert json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))["dias_sin_publicar"] == ["2027-01-18"]


@pytest.mark.parametrize("exc", [ConnectionError("sin red"), OSError("disco lleno"), RuntimeError("HTTP 503"),
                                 NotImplementedError("error del código"), pd.errors.ParserError("csv ilegible")])
def test_red_pasado_el_plazo_es_error_con_codigo_1(monkeypatch, tmp_path, exc):
    """Sin cambio: un fallo de red o de E/S pasado el plazo NO cuenta como día sin publicar. Es error, no espera:
    SystemExit con texto (el programa sale con código 1), en la comprobación previa, en el entrenamiento, al decidir y
    por la CLI; no se escribe nada."""
    from tradingbot import cli

    monkeypatch.setattr(anticipada, "download_daily", _falla(exc))
    monkeypatch.setattr(s16a, "_archivo", _falla(exc))
    fallos = []
    for llamar in (lambda: s16a.comprobar_ultimo_dia(PLAZO, cache=tmp_path, log=_prohibido),
                   lambda: s16a.cargar_entrenamiento(PLAZO, cache=tmp_path, session=object()),
                   lambda: s16a.run(salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok,
                                    entrenar=_bundle_falso, decidir=_falla(exc), log=lambda *_: None)):
        with pytest.raises(SystemExit) as e:
            llamar()
        fallos.append(e.value)
    original = s16a.run
    monkeypatch.setattr(s16a, "run", lambda: original(salida=tmp_path / "c.json", hoy=PLAZO, cargar=_prohibido,
                                                      log=lambda *_: None))
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study16aconf"])  # la CLI no la convierte en 3
    fallos.append(e.value)
    for f in fallos:
        assert not isinstance(f, SinEvaluar) and isinstance(f.code, str)  # código de salida 1
        assert f.code.startswith("::error::Estudio 16 (H16a): sigue fallando") and type(exc).__name__ in f.code
    assert not (tmp_path / "c.json").exists()


@pytest.mark.parametrize("hoy,espera", [(JUSTO_ANTES, True), (PLAZO, False)])
def test_mensajes_de_red_empiezan_con_error_y_dicen_el_tipo(hoy, espera):
    """Revisión del 2026-12-25 (hallazgo 10): los mensajes de `_red` empiezan con «::error::» (se ven en GitHub) y dicen
    el tipo de error, para que un error del propio código no pase por un corte de red."""
    e = s16a._red(hoy, "la descarga del 2026-11-05", NotImplementedError("falta programar"))
    assert isinstance(e, SinEvaluar) is espera and isinstance(e, SystemExit)
    assert str(e).startswith("::error::Estudio 16 (H16a): ")
    assert "NotImplementedError: falta programar" in str(e) and "2026-11-05" in str(e)
    if not espera:
        assert e.code == str(e) and "2027-02-02" in str(e)


def test_un_error_del_codigo_al_decidir_se_ve_con_su_tipo(tmp_path):
    """El caso del hallazgo 10: un NotImplementedError (un RuntimeError) dentro del cálculo de un día espera (3), como
    antes, pero el mensaje lo dice con «::error::» y su tipo."""
    with pytest.raises(SinEvaluar) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=_falla(NotImplementedError("falta programar")), log=lambda *_: None)
    assert str(e.value).startswith("::error::") and "NotImplementedError: falta programar" in str(e.value)
    assert "la descarga del 2026-10-26" in str(e.value)


def test_el_informe_guarda_las_versiones_y_siempre_dias_sin_publicar(monkeypatch, tmp_path):
    """El informe guarda `experiment.versiones()` (Python y librerías: el modelo se entrena el día de la evaluación) y
    siempre `dias_sin_publicar` (vacía si no hay), también en el archivo."""
    import json

    from tradingbot.research.experiment import versiones

    kw = dict(hoy=HOY, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso, decidir=lambda d, b: _filas(d),
              n_boot=50, log=lambda *_: None)
    rep = s16a.run(salida=tmp_path / "c.json", **kw)
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert rep["versiones"] == guardado["versiones"] == versiones()
    assert list(guardado["versiones"]) == ["python", "numpy", "pandas", "scipy", "scikit-learn", "pyarrow"]
    assert rep["dias_sin_publicar"] == guardado["dias_sin_publicar"] == []
    monkeypatch.setattr(s16a, "versiones", lambda: {"python": "9.9.9"})  # se piden al escribir el informe
    assert s16a.run(salida=tmp_path / "d.json", **kw)["versiones"] == {"python": "9.9.9"}


# --- segunda precisión de H16a del 2026-12-25 (docs/01): 2 reintentos de un 404 y tope de 3 días sin publicar -------
def test_constantes_de_la_segunda_precision():
    assert s16a.PAUSAS_REINTENTO == (10.0, 30.0) and s16a.MAX_SIN_PUBLICAR == 3


def _decidir_con_eventos(eventos, fallos):
    """`fallos[dia]` = cuántas veces seguidas da 404 ese día antes de responder (None: siempre)."""
    vistos = {}

    def decidir(dia, bundle):
        eventos.append(("pide", dia))
        vistos[dia] = vistos.get(dia, 0) + 1
        n = fallos.get(dia, 0)
        if n is None or vistos[dia] <= n:
            raise FileNotFoundError(f"Binance aún no publica 1s del {dia}")
        return _filas(dia)
    return decidir


@pytest.mark.parametrize("hoy", [PLAZO, pd.Timestamp("2027-03-15 10:00", tz="UTC")])
def test_404_pasado_el_plazo_se_reintenta_2_veces_con_pausas_de_10_y_30_s_y_se_recupera(monkeypatch, tmp_path, hoy):
    """Pasado el plazo, un 404 pasajero NO saca el día: se pide otra vez tras 10 s y otra tras 30 s, EN ESE ORDEN
    (pedido, pausa, pedido, pausa, pedido); si responde, sus filas cuentan y el día no se lista."""
    eventos, vistas = [], []
    original = confirmacion_btc.evaluar
    monkeypatch.setattr(s16a, "evaluar", lambda df, e, n: vistas.append(df.copy()) or original(df, e, n))
    rep = s16a.run(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                   decidir=_decidir_con_eventos(eventos, {"2026-11-05": 2}), n_boot=50, log=lambda *_: None,
                   dormir=lambda seg: eventos.append(("pausa", seg)))
    i = eventos.index(("pide", "2026-11-05"))
    assert eventos[i:i + 6] == [("pide", "2026-11-05"), ("pausa", 10.0), ("pide", "2026-11-05"), ("pausa", 30.0),
                                ("pide", "2026-11-05"), ("pide", "2026-11-06")]
    assert [e for e in eventos if e[0] == "pausa"] == [("pausa", 10.0), ("pausa", 30.0)]
    assert rep["dias_sin_publicar"] == [] and (tmp_path / "c.json").exists()
    pd.testing.assert_frame_equal(vistas[0], s16a.tabla([f for d in s16a.dias() for f in _filas(d)]))  # día entero


def test_404_persistente_pasado_el_plazo_tres_pedidos_y_luego_dia_sin_decisiones(tmp_path):
    eventos = []
    rep = s16a.run(salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                   decidir=_decidir_con_eventos(eventos, {"2026-12-01": None}), n_boot=50, log=lambda *_: None,
                   dormir=lambda seg: eventos.append(("pausa", seg)))
    i = eventos.index(("pide", "2026-12-01"))
    assert eventos[i:i + 6] == [("pide", "2026-12-01"), ("pausa", 10.0), ("pide", "2026-12-01"), ("pausa", 30.0),
                                ("pide", "2026-12-01"), ("pide", "2026-12-02")]
    assert rep["dias_sin_publicar"] == ["2026-12-01"]


@pytest.mark.parametrize("exc", [FileNotFoundError("Binance aún no publica 1s del 2026-11-05"), NotFound("404")])
def test_antes_del_plazo_un_404_no_se_reintenta(tmp_path, exc):
    """Antes del 2027-02-02 nada cambia: un 404 espera (3) a la primera, sin pausas ni reintentos."""
    pedidos = []

    def decidir(dia, bundle):
        pedidos.append(dia)
        if dia == "2026-11-05":
            raise exc
        return _filas(dia)

    with pytest.raises(SinEvaluar):
        s16a.run(salida=tmp_path / "c.json", hoy=JUSTO_ANTES, comprobar=_nada, cargar=_carga_ok,
                 entrenar=_bundle_falso, decidir=decidir, n_boot=50, log=_prohibido, dormir=_prohibido)
    assert pedidos.count("2026-11-05") == 1 and not (tmp_path / "c.json").exists()


@pytest.mark.parametrize("exc", [ConnectionError("sin red"), OSError("disco lleno"), pd.errors.ParserError("x")])
def test_un_fallo_de_red_o_de_e_s_no_se_reintenta_como_un_404(tmp_path, exc):
    """Solo el 404 se reintenta; un fallo de red o de E/S pasado el plazo sigue siendo error a la primera."""
    pedidos = []

    def decidir(dia, bundle):
        pedidos.append(dia)
        raise exc

    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=decidir, n_boot=50, log=lambda *_: None, dormir=_prohibido)
    assert not isinstance(e.value, SinEvaluar) and pedidos == ["2026-10-26"]


_CUATRO = ["2026-11-05", "2026-11-20", "2026-12-24", "2027-01-05"]


@pytest.mark.parametrize("hoy", [PLAZO, pd.Timestamp("2027-03-15 10:00", tz="UTC")])
def test_mas_de_3_dias_sin_publicar_es_error_al_cuarto_y_no_escribe_nada(monkeypatch, tmp_path, hoy):
    """Con un CUARTO día sin publicar (tras sus reintentos): error con código 1 (SystemExit con texto, no SinEvaluar),
    «::error::» al inicio y los 4 días; se detiene ahí, sin pedir más días, sin evaluar y sin escribir nada."""
    eventos = []
    monkeypatch.setattr(s16a, "evaluar", _prohibido)
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=_decidir_con_eventos(eventos, {d: None for d in _CUATRO}), n_boot=50, log=lambda *_: None,
                 dormir=lambda seg: eventos.append(("pausa", seg)))
    assert not isinstance(e.value, SinEvaluar) and isinstance(e.value.code, str)
    assert e.value.code.startswith("::error::Estudio 16 (H16a): pasado el 2027-02-02")
    assert ", ".join(_CUATRO) in e.value.code and "más de 3 días" in e.value.code
    assert eventos[-5:] == [("pide", "2027-01-05"), ("pausa", 10.0), ("pide", "2027-01-05"), ("pausa", 30.0),
                            ("pide", "2027-01-05")]  # el cuarto, con sus reintentos, y nada más
    assert not (tmp_path / "c.json").exists()


def test_un_solo_archivo_de_1m_sin_publicar_deja_4_dias_y_basta_para_el_error(tmp_path):
    """Cada día usa el 1 min de los 3 anteriores: si falta el del 2026-12-10, no se puede decidir del 10 al 13."""
    def decidir(dia, bundle):
        if "2026-12-10" <= dia <= "2026-12-13":
            raise FileNotFoundError("Binance aún no publica 1m del 2026-12-10")
        return _filas(dia)

    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                 decidir=decidir, n_boot=50, log=lambda *_: None)
    assert "2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13" in e.value.code and not (tmp_path / "c.json").exists()


def test_las_pausas_por_defecto_duermen_de_verdad(monkeypatch, tmp_path):
    """Sin `dormir`, `run` usa `_dormir`, que llama a `time.sleep` (en GitHub, 10 y 30 s de verdad)."""
    dormidos = []
    monkeypatch.setattr(s16a.time, "sleep", dormidos.append)
    monkeypatch.setattr(s16a, "_dormir", _DORMIR_REAL)  # el autouse `_sin_pausas` lo había cambiado
    s16a._dormir(10.0)
    assert dormidos == [10.0]
    dormidos.clear()
    rep = s16a.run(salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
                   decidir=_decidir_con_eventos([], {"2026-12-01": None}), n_boot=50, log=lambda *_: None)
    assert dormidos == [10.0, 30.0] and rep["dias_sin_publicar"] == ["2026-12-01"]


def test_la_cli_con_mas_de_3_dias_sin_publicar_sale_con_error(monkeypatch, tmp_path):
    from tradingbot import cli

    original = s16a.run
    monkeypatch.setattr(s16a, "run", lambda: original(
        salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso,
        decidir=_decidir_con_eventos([], {d: None for d in _CUATRO}), n_boot=50, log=lambda *_: None))
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study16aconf"])  # la CLI no la convierte en 3
    assert not isinstance(e.value, SinEvaluar) and e.value.code.startswith("::error::")
    assert not (tmp_path / "c.json").exists()


# --- Revisión final del 2026-12-25 (revisor independiente): casos de la segunda precisión que ninguna prueba fijaba --
_UN_MODELO = _bundle_falso()


def _kw_plazo(tmp_path, decidir, **extra):
    return dict(salida=tmp_path / "c.json", hoy=PLAZO, comprobar=_nada, cargar=_carga_ok,
                entrenar=lambda *_a, **_k: _UN_MODELO, decidir=decidir, n_boot=50, log=lambda *_: None,
                dormir=lambda _s: None, **extra)


def test_los_reintentos_piden_con_el_mismo_modelo_de_h16a(tmp_path):
    """`btc_day` con `bundle=None` cargaría el modelo de H16b y `tabla` tiraría sus filas: el día desaparecería sin
    quedar listado. Cada pedido, también los reintentos, recibe el MISMO modelo entrenado (`is`)."""
    vistos = {}

    def decidir(dia, bundle):
        vistos.setdefault(dia, []).append(bundle)
        b = bundle or {"model_id": "BTCUSDT-anticipada-k50-L10-35b764"}  # como `registro.btc_day`
        if dia == "2026-11-05" and len(vistos[dia]) <= 2:
            raise FileNotFoundError("Binance aún no publica 1s del 2026-11-05")
        return _filas(dia, modelo=b["model_id"])

    rep = s16a.run(**_kw_plazo(tmp_path, decidir))
    assert len(vistos["2026-11-05"]) == 3 and all(b is _UN_MODELO for v in vistos.values() for b in v)
    assert rep["dias_sin_publicar"] == []
    assert rep["operaciones"] + rep["sin_resultado"] == len(s16a.tabla([f for d in s16a.dias() for f in _filas(d)]))


@pytest.mark.parametrize("n404", [1, 2])
@pytest.mark.parametrize("exc", [ConnectionError("sin red"), OSError("disco"), RuntimeError("HTTP 503")])
def test_404_y_luego_fallo_de_red_en_un_reintento_es_error(tmp_path, n404, exc):
    """Primera precisión: un fallo de red o de E/S pasado el plazo es error (1), también si llega en un REINTENTO tras
    un 404; nunca un día sin publicar."""
    pedidos = []

    def decidir(dia, bundle):
        if dia != "2026-11-05":
            return _filas(dia)
        pedidos.append(dia)
        if len(pedidos) <= n404:
            raise FileNotFoundError("Binance aún no publica 1s del 2026-11-05")
        raise exc

    with pytest.raises(SystemExit) as e:
        s16a.run(**_kw_plazo(tmp_path, decidir))
    assert not isinstance(e.value, SinEvaluar) and isinstance(e.value.code, str)
    assert e.value.code.startswith("::error::Estudio 16 (H16a): sigue fallando") and type(exc).__name__ in e.value.code
    assert len(pedidos) == n404 + 1 and not (tmp_path / "c.json").exists()


def test_el_cuarto_dia_sin_publicar_puede_ser_el_ultimo_2027_01_18(monkeypatch, tmp_path):
    """Lo más probable si Binance deja de publicar: falta el 1 min del 2027-01-15 y no se decide del 15 al 18. El tope
    se mira en cuanto se lista el cuarto día, aunque sea el último: error, sin evaluar ni escribir."""
    def decidir(dia, bundle):
        if dia >= "2027-01-15":
            raise FileNotFoundError("Binance aún no publica 1m del 2027-01-15")
        return _filas(dia)

    monkeypatch.setattr(s16a, "evaluar", _prohibido)
    with pytest.raises(SystemExit) as e:
        s16a.run(**_kw_plazo(tmp_path, decidir))
    assert not isinstance(e.value, SinEvaluar) and e.value.code.startswith("::error::")
    assert "2027-01-15, 2027-01-16, 2027-01-17, 2027-01-18" in e.value.code
    assert not (tmp_path / "c.json").exists()


def test_el_tope_cuenta_tambien_un_notfound(monkeypatch, tmp_path):
    def decidir(dia, bundle):
        if dia in ("2026-11-05", "2026-11-20", "2026-12-24"):
            raise FileNotFoundError(f"Binance aún no publica 1s del {dia}")
        if dia == "2027-01-05":
            raise NotFound("https://data.binance.vision/x/BTCUSDT-1s-2027-01-05.zip")
        return _filas(dia)

    monkeypatch.setattr(s16a, "evaluar", _prohibido)
    with pytest.raises(SystemExit) as e:
        s16a.run(**_kw_plazo(tmp_path, decidir))
    assert not isinstance(e.value, SinEvaluar) and "2027-01-05" in e.value.code
    assert not (tmp_path / "c.json").exists()


def test_tres_dias_sin_publicar_con_el_ultimo_sigue_y_los_lista(tmp_path):
    def decidir(dia, bundle):
        if dia >= "2027-01-16":
            raise FileNotFoundError("Binance aún no publica 1m del 2027-01-16")
        return _filas(dia)

    rep = s16a.run(**_kw_plazo(tmp_path, decidir))
    assert rep["dias_sin_publicar"] == ["2027-01-16", "2027-01-17", "2027-01-18"]
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert guardado["dias_sin_publicar"] == rep["dias_sin_publicar"]


def test_cuatro_dias_con_un_404_pasajero_no_activan_el_tope(tmp_path):
    """«Si QUEDAN más de 3 días sin publicar»: un día que responde en un reintento no cuenta."""
    vistos = {}

    def decidir(dia, bundle):
        vistos[dia] = vistos.get(dia, 0) + 1
        if dia in _CUATRO and vistos[dia] == 1:
            raise FileNotFoundError(f"Binance aún no publica 1s del {dia}")
        return _filas(dia)

    rep = s16a.run(**_kw_plazo(tmp_path, decidir))
    assert rep["dias_sin_publicar"] == [] and (tmp_path / "c.json").exists()


def test_los_404_pasajeros_no_suman_al_tope(tmp_path):
    vistos = {}

    def decidir(dia, bundle):
        vistos[dia] = vistos.get(dia, 0) + 1
        if dia in _CUATRO[:3] and vistos[dia] == 1:
            raise FileNotFoundError(f"Binance aún no publica 1s del {dia}")
        if dia == _CUATRO[3]:
            raise FileNotFoundError(f"Binance aún no publica 1s del {dia}")
        return _filas(dia)

    rep = s16a.run(**_kw_plazo(tmp_path, decidir))
    assert rep["dias_sin_publicar"] == [_CUATRO[3]] and (tmp_path / "c.json").exists()
