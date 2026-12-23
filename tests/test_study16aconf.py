"""Evaluador de la confirmación de H16a (Estudio 16; nota de procedimiento del 2026-12-23) con datos sintéticos.

Nunca descarga ni lee el registro real. Lo esencial: `ajustar` da EXACTAMENTE lo mismo que `train_frozen` (la receta del
modelo congelado de H16b) con los mismos datos, no ve nada posterior al fin del entrenamiento, solo pide archivos de
Binance hasta el 2026-10-25, y las decisiones salen del mismo `registro.btc_day` con k = 55 y L = 5.
"""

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
E0, E1 = pd.Timestamp("2025-10-26", tz="UTC"), pd.Timestamp("2025-10-28", tz="UTC")  # entrenamiento corto


def _nada(*_a, **_k):
    return None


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
    def decidir(dia, bundle):
        if dia == "2027-01-18":
            raise FileNotFoundError("Binance aún no publica 1s del 2027-01-18")
        return []

    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, comprobar=_nada, cargar=_carga_ok, entrenar=_bundle_falso, decidir=decidir,
                 log=lambda *_: None)
    assert isinstance(e.value, SinEvaluar) is espera
    assert not (tmp_path / "c.json").exists()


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


@pytest.mark.parametrize("hoy,espera", [(pd.Timestamp("2027-01-20", tz="UTC"), True),
                                        (pd.Timestamp("2027-02-02", tz="UTC"), False)])
def test_ultimo_dia_sin_publicar_espera_sin_descargar_el_año(monkeypatch, tmp_path, hoy, espera):
    from tradingbot.live import anticipada as ant

    pedidos = []

    def dl(intervalo, ini, fin, cache, symbol="BTCUSDT"):
        pedidos.append((intervalo, ini, fin, symbol))
        raise FileNotFoundError("sin publicar")

    monkeypatch.setattr(ant, "download_daily", dl)
    with pytest.raises(SystemExit) as e:
        s16a.run(salida=tmp_path / "c.json", hoy=hoy, cargar=_prohibido, log=lambda *_: None)
    assert isinstance(e.value, SinEvaluar) is espera
    assert pedidos == [("1m", "2027-01-18", "2027-01-19", "BTCUSDT")]
