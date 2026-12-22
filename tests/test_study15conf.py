"""Evaluador de la confirmación del Estudio 15 con datos sintéticos (nunca descarga de Binance de verdad)."""

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.data.http import NotFound
from tradingbot.research import study15 as s15dev
from tradingbot.research import study15conf as s15
from tradingbot.research.contracts import BinaryContract
from tradingbot.research.features import FEATURES
from tradingbot.research.sin_evaluar import SinEvaluar

DESPUES = pd.Timestamp("2027-01-20 15:00", tz="UTC")
C85 = BinaryContract(0.85, "refund")
P_BORDE = 1.02 / 1.85  # EV = 0,02 exacto con q = 0


def _prohibido(*_a, **_k):
    raise AssertionError("no debía cargar datos")


# ------------------------------------------------------------------ constantes y puerta ------------------------------

def test_constantes_del_pre_registro_y_de_la_nota():
    assert s15.ENT_INICIO == pd.Timestamp("2025-10-26", tz="UTC")
    assert s15.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s15.FIN == pd.Timestamp("2027-01-18", tz="UTC")
    assert s15.PUERTA == pd.Timestamp("2027-01-19", tz="UTC")
    assert (s15.CALIB_FRAC, s15.N_BOOT, s15.SEMILLA, s15.NIVEL) == (0.2, 10_000, 15, 0.90)
    assert (s15.HORIZON, s15.ENTRY_DELAY, s15.PLAZO_DIAS) == (1, 1, 14)
    assert s15.SEC_FEATURES == ["s_r5", "s_r10", "s_r20", "s_tib10", "s_vol10", "s_n10"]
    assert s15dev.MAX_MISSING == 10
    assert s15.MESES_1M[0] == "2025-09" and s15.MESES_1M[-1] == "2026-12" and len(s15.MESES_1M) == 16
    assert s15.MESES_1S[0] == "2025-10" and s15.MESES_1S[-1] == "2026-12" and len(s15.MESES_1S) == 15
    assert s15.DIAS_ENERO[0] == "2027-01-01" and s15.DIAS_ENERO[-1] == "2027-01-18" and len(s15.DIAS_ENERO) == 18
    assert s15.SALIDA.as_posix() == "results/estudio15/confirmacion.json"


def test_puerta_antes_de_la_fecha_sin_cargar(tmp_path):
    with pytest.raises(SystemExit) as e:
        s15.run(tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), cargar=_prohibido,
                cargar_seg=_prohibido)
    assert not isinstance(e.value, SinEvaluar) and e.value.code != 3
    assert not (tmp_path / "c.json").exists()


def test_segunda_corrida_no_carga_ni_muestra_resultados(tmp_path):
    (tmp_path / "c.json").write_text('{"veredicto": "X"}')
    msgs = []
    assert s15.run(tmp_path / "c.json", hoy=DESPUES, cargar=_prohibido, cargar_seg=_prohibido,
                   log=msgs.append) is None
    assert len(msgs) == 1 and "X" not in msgs[0]


def test_ahora_es_el_reloj_real_en_utc():
    a = s15.ahora()
    assert str(a.tz) == "UTC" and abs(a - pd.Timestamp.now(tz="UTC")) < pd.Timedelta(minutes=1)


# ------------------------------------------------------------------ criterios ----------------------------------------

def _dec(dirs, p_ref, p_prueba, q=0.0, inicio="2026-11-02"):
    t = pd.date_range(inicio, periods=len(dirs), freq="min", tz="UTC")
    return pd.DataFrame({"dir": np.asarray(dirs, float), "q_hat": q, "p_ref": p_ref, "p_prueba": p_prueba}, index=t)


def test_c2_ev_igual_pasa_y_saltar_una_ganadora_no():
    dirs = [1] * 6 + [-1] * 4
    r = s15.evaluar(_dec(dirs, 0.6, 0.6), C85, 0.02, n_boot=200)
    assert r["politica_b"]["referencia"]["ev"] == pytest.approx((6 * 0.85 - 4) / 10)
    assert r["criterios"]["c2_ev_prueba_no_menor"]  # «≥»: igual pasa
    pp = np.full(10, 0.6)
    pp[9] = 0.5  # salta una perdedora
    r = s15.evaluar(_dec(dirs, 0.6, pp), C85, 0.02, n_boot=200)
    assert r["politica_b"]["prueba"]["ev"] == pytest.approx((6 * 0.85 - 3) / 9) and r["criterios"]["c2_ev_prueba_no_menor"]
    pp = np.full(10, 0.6)
    pp[0] = 0.5  # salta una ganadora
    r = s15.evaluar(_dec(dirs, 0.6, pp), C85, 0.02, n_boot=200)
    assert r["politica_b"]["prueba"]["ev"] == pytest.approx((5 * 0.85 - 4) / 9)
    assert not r["criterios"]["c2_ev_prueba_no_menor"] and not r["pasa"]


def test_margen_02_en_el_borde_y_lado_bajista():
    d = _dec([1, -1, -1], [P_BORDE + 1e-9, P_BORDE - 1e-9, 1 - (P_BORDE + 1e-9)], 0.5)
    pol = s15.evaluar(d, C85, 0.02, n_boot=50)["politica_b"]["referencia"]
    assert pol["operaciones"] == 2 and pol["aciertos"] == 2
    assert s15.evaluar(d, C85, 0.03, n_boot=50)["politica_b"]["referencia"]["operaciones"] == 0


def test_empate_cuenta_como_operacion_con_ev_cero_y_q_entra_en_el_ev():
    pol = s15.evaluar(_dec([1, 0, -1, 1], 0.7, 0.7), C85, 0.02, n_boot=50)["politica_b"]["referencia"]
    assert (pol["operaciones"], pol["sin_empate"], pol["aciertos"]) == (4, 3, 2)
    assert pol["ev"] == pytest.approx((2 * 0.85 - 1) / 4)
    d = _dec([1, 1], 0.6, 0.6, q=0.85)  # EV 0,15·0,11 = 0,0165 < 0,02
    assert s15.evaluar(d, C85, 0.02, n_boot=50)["politica_b"]["referencia"]["operaciones"] == 0


@pytest.mark.parametrize("pr,pp", [(0.5, 0.8), (0.8, 0.5), (0.5, 0.5)])
def test_un_modelo_sin_operaciones_c2_no_se_cumple(pr, pp):
    r = s15.evaluar(_dec([1, -1], pr, pp), C85, 0.02, n_boot=50)
    assert not r["criterios"]["c2_ev_prueba_no_menor"] and not r["pasa"]


class _Espia:
    def __init__(self, lo):
        self.lo, self.llamadas = lo, []

    def __call__(self, values, blocks, n_boot=1000, seed=12345, level=0.95):
        self.llamadas.append({"values": np.asarray(values), "blocks": np.asarray(blocks), "n_boot": n_boot,
                              "seed": seed, "level": level})
        return {"mean": float(np.mean(values)), "lo": self.lo, "hi": 1.0, "p_le_0": 0.5}


@pytest.mark.parametrize("lo,c1", [(1e-12, True), (0.0, False), (-1e-12, False)])
def test_c1_estricto_mayor_que_cero_y_parametros_del_remuestreo(monkeypatch, lo, c1):
    esp = _Espia(lo)
    monkeypatch.setattr(s15, "block_bootstrap_mean", esp)
    d = _dec([1, 0, -1, 1], [0.6, 0.6, 0.4, 0.7], [0.65, 0.5, 0.3, 0.7], inicio="2026-11-02 23:58")
    r = s15.evaluar(d, C85, 0.02)
    a = esp.llamadas[0]
    assert (a["n_boot"], a["seed"], a["level"]) == (10_000, 15, 0.90)
    assert list(a["blocks"]) == ["2026-11-02", "2026-11-03", "2026-11-03"]  # día UTC; sin el empate
    y = np.array([1, 0, 1])
    pr, pp = np.array([0.6, 0.4, 0.7]), np.array([0.65, 0.3, 0.7])
    ll = lambda p: -(y * np.log(p) + (1 - y) * np.log(1 - p))  # noqa: E731
    np.testing.assert_allclose(a["values"], ll(pr) - ll(pp))  # referencia − prueba (> 0: el bloque mejora)
    assert r["criterios"]["c1_mejora_logloss_cuantil_5_mayor_0"] is c1


def test_nivel_090_es_el_cuantil_5_por_ciento():
    from tradingbot.research.metrics import block_bootstrap_mean

    rng = np.random.default_rng(0)
    v = rng.normal(0.0001, 0.01, 6000)
    b = np.repeat(np.arange(60), 100)
    r = block_bootstrap_mean(v, b, n_boot=4000, seed=15, level=0.90)
    idx = np.random.default_rng(15).integers(0, 60, size=(4000, 60))
    bs = np.bincount(b, weights=v)[idx].sum(axis=1) / 6000
    assert r["lo"] == pytest.approx(np.quantile(bs, 0.05))


@pytest.mark.parametrize("c1,c2", [(True, False), (False, True), (False, False), (True, True)])
def test_veredicto_exige_los_dos_criterios(monkeypatch, c1, c2):
    monkeypatch.setattr(s15, "block_bootstrap_mean", _Espia(1.0 if c1 else -1.0))
    pp = np.full(10, 0.6)
    pp[9 if c2 else 0] = 0.5
    r = s15.evaluar(_dec([1] * 6 + [-1] * 4, 0.6, pp), C85, 0.02)
    assert r["pasa"] is (c1 and c2) and s15.veredicto(r) == ("CONFIRMA" if c1 and c2 else "NO CONFIRMA")


def test_informativo_por_tipo_de_dia_y_clic_10s():
    t = pd.DatetimeIndex(["2026-11-06 10:00", "2026-11-07 10:00", "2026-11-08 10:00", "2026-11-09 10:00"], tz="UTC")
    d = pd.DataFrame({"dir": [1.0, 1, -1, -1], "q_hat": 0.0, "p_ref": 0.7, "p_prueba": 0.7,
                      "dir10": [1.0, np.nan, -1, 1]}, index=t)  # viernes, sábado, domingo, lunes
    info = s15.evaluar(d, C85, 0.02, n_boot=50)["informativo"]
    assert info["por_tipo_de_dia"]["entre_semana"]["referencia"]["operaciones"] == 2
    assert info["por_tipo_de_dia"]["fin_de_semana"]["prueba"]["aciertos"] == 1
    c = info["clic_10s"]
    assert c["decisiones_con_precio"] == 3 and c["referencia"]["aciertos"] == 2 and c["prueba"]["operaciones"] == 3


# ------------------------------------------------------------------ descargas ----------------------------------------

def _zip(csv: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", csv)
    return b.getvalue()


def _csv_1s(inicio: str, n: int, us: bool = False) -> str:
    t0 = int(pd.Timestamp(inicio, tz="UTC").timestamp() * (10**6 if us else 1000))
    paso = 10**6 if us else 1000
    return "".join(f"{t0 + i * paso},1,2,0.5,{100 + i},3,{t0 + i * paso + paso - 1},0,2,1,0,0\n" for i in range(n))


def test_archivo_1s_url_resumen_crudo_y_cache(tmp_path, monkeypatch):
    urls = []
    archivos = {"2026-09": _csv_1s("2026-09-30 23:58", 120),
                "2026-10": _csv_1s("2026-10-25 23:58", 240, us=True),  # microsegundos (Binance desde 2025)
                "2027-01-03": _csv_1s("2027-01-03 00:00", 120)}

    def get(_s, url, timeout=30):
        urls.append(url)
        return _zip(archivos[url.rsplit("-1s-", 1)[1][:-4]])

    monkeypatch.setattr(s15, "get_bytes", get)
    r9, c9 = s15._archivo_1s(None, "2026-09", tmp_path)
    r10, c10 = s15._archivo_1s(None, "2026-10", tmp_path)
    s15._archivo_1s(None, "2026-10", tmp_path)  # caché
    r1, c1 = s15._archivo_1s(None, "2027-01-03", tmp_path)
    assert urls == ["https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1s/BTCUSDT-1s-2026-09.zip",
                    "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1s/BTCUSDT-1s-2026-10.zip",
                    "https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1s/BTCUSDT-1s-2027-01-03.zip"]
    assert c9 is None and len(r9) == 2  # antes del 2026-10-26: solo resumen
    assert c10.index.min() == pd.Timestamp("2026-10-26", tz="UTC") and len(c10) == 120  # crudo solo desde el 26
    assert len(r10) == 4 and r10.index[0] == pd.Timestamp("2026-10-25 23:58", tz="UTC")
    assert c1 is not None and len(c1) == 120
    # el resumen es EXACTAMENTE el del desarrollo (mismo lector, misma función)
    from tradingbot.research.study3 import _read_klines

    esperado = s15dev.minute_summary(_read_klines(archivos["2026-10"].encode()))
    pd.testing.assert_frame_equal(r10, esperado, check_freq=False)
    assert (r10["faltan"] == 0).all() and r10["s_tib10"].iloc[0] == pytest.approx(2 * 1 / 3 - 1)


def _falla_en(periodo, exc):
    def f(_s, *args):
        p = args[-2]
        if p == periodo:
            raise exc
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        df = pd.DataFrame({"c": [1.0], "faltan": [0]}, index=pd.DatetimeIndex([t]))
        return df if len(args) == 4 else (df, df[["c"]])
    return f


def test_1m_y_1s_sin_publicar_esperan_14_dias_y_luego_error(monkeypatch):
    for nombre, fn, sig in (("_archivo", s15.cargar_1m, "1m"), ("_archivo_1s", s15.cargar_1s, "1s")):
        monkeypatch.setattr(s15, nombre, _falla_en("2027-01-18", NotFound("x")))
        with pytest.raises(SinEvaluar):
            fn(pd.Timestamp("2027-02-01 23:59", tz="UTC"), session=object())
        with pytest.raises(SystemExit) as e:
            fn(pd.Timestamp("2027-02-02", tz="UTC"), session=object())
        assert not isinstance(e.value, SinEvaluar) and sig in str(e.value.code)


@pytest.mark.parametrize("exc", [RuntimeError("HTTP 503"), ConnectionError("x"), OSError("x"),
                                 zipfile.BadZipFile("x"), __import__("zlib").error("x"),
                                 pd.errors.ParserError("x"), pd.errors.EmptyDataError("x")])
def test_fallo_de_red_espera_con_3(monkeypatch, exc):
    monkeypatch.setattr(s15, "_archivo", _falla_en("2026-03", exc))
    with pytest.raises(SinEvaluar) as e:
        s15.cargar_1m(DESPUES, session=object())
    assert e.value.code == 3
    monkeypatch.setattr(s15, "_archivo_1s", _falla_en("2026-12", exc))
    with pytest.raises(SinEvaluar):
        s15.cargar_1s(DESPUES, session=object())


def test_pide_todos_los_periodos(monkeypatch):
    pedidos = []

    def f1(_s, simbolo, intervalo, p, cache):
        pedidos.append((simbolo, intervalo, p))
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([pd.Timestamp(p[:7] + "-01", tz="UTC")]))

    def fs(_s, p, cache):
        pedidos.append(("BTCUSDT", "1s", p))
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        df = pd.DataFrame({"c": [1.0], "faltan": [0]}, index=pd.DatetimeIndex([t]))
        return df, (df[["c"]] if t >= pd.Timestamp("2026-10-01", tz="UTC") else None)

    monkeypatch.setattr(s15, "_archivo", f1)
    monkeypatch.setattr(s15, "_archivo_1s", fs)
    s15.cargar_1m(DESPUES, session=object())
    res, cr = s15.cargar_1s(DESPUES, session=object())
    assert sum(i == "1m" for _, i, _ in pedidos) == 16 + 18 and sum(i == "1s" for _, i, _ in pedidos) == 15 + 18
    assert all(s == "BTCUSDT" for s, _, _ in pedidos)
    assert len(res) == 33 and len(cr) == 3 + 18


# ------------------------------------------------------------------ entrenamiento y corrida completa ------------------

def _datos(inicio, fin, seed, con_presion=True):
    """Velas de 1 min y resumen de 1 s sintéticos. Con `con_presion`, el tramo final del minuto (s_r10) empuja la vela
    siguiente; el resto es ruido. El resumen tiene la forma de `study15.minute_summary`."""
    idx = pd.date_range(inicio, fin, freq="min", tz="UTC", inclusive="left")
    rng = np.random.default_rng(seed)
    n = len(idx)
    presion = rng.normal(0, 4e-4, n)  # log-rendimiento de los últimos 10 s de cada minuto
    r = rng.normal(0, 4e-4, n)
    if con_presion:
        r[1:] += 0.9 * presion[:-1]
    r += presion  # la presión es parte del rendimiento del propio minuto
    r[rng.random(n) < 0.1] = 0.0  # empates
    o = 50_000 * np.exp(np.cumsum(r))
    c = np.r_[o[1:], o[-1]]
    m1 = pd.DataFrame({"o": o, "h": np.maximum(o, c) + 1, "l": np.minimum(o, c) - 1, "c": c, "volume": 10.0,
                       "trades": 5.0, "taker_buy_base": 5.0}, index=idx)
    res = pd.DataFrame({"lr5": presion / 2, "lr10": presion, "lr20": presion + rng.normal(0, 1e-4, n),
                        "s_tib10": rng.uniform(-1, 1, n), "s_vol10": rng.uniform(0, 0.5, n),
                        "s_n10": rng.uniform(0, 0.5, n), "faltan": 0}, index=idx)
    return m1, res


@pytest.fixture()
def corta(monkeypatch):
    """Ventanas pequeñas: 5 días de entrenamiento y 2 de decisiones."""
    monkeypatch.setattr(s15, "ENT_INICIO", pd.Timestamp("2026-10-21", tz="UTC"))
    monkeypatch.setattr(s15, "INICIO", pd.Timestamp("2026-10-26", tz="UTC"))
    monkeypatch.setattr(s15, "FIN", pd.Timestamp("2026-10-28", tz="UTC"))
    return _datos("2026-10-20", "2026-10-28 00:05", 8)


def _seg(m1):
    """Velas de 1 s planas dentro de cada minuto (precio = cierre del minuto), para el clic a +10 s."""
    b = m1[m1.index >= pd.Timestamp("2026-10-25 23:00", tz="UTC")]
    g = pd.date_range(b.index[0], b.index[-1] + pd.Timedelta(seconds=59), freq="s", tz="UTC")
    return pd.DataFrame({"c": b["c"].reindex(g.floor("min")).to_numpy()}, index=g)


def test_tabla_usa_sec_features_del_desarrollo_y_make_labels(corta):
    from tradingbot.research.features import compute_features
    from tradingbot.research.labels import make_labels
    from tradingbot.research.study3 import spot_bars

    m1, res = corta
    res = res.copy()
    res.iloc[3000, res.columns.get_loc("faltan")] = 11  # > 10 segundos sin vela → sin bloque
    res.iloc[3001, res.columns.get_loc("faltan")] = 10  # 10 exactos → sí
    res = res.drop(res.index[3002])  # minuto sin resumen → sin bloque
    t = s15.tabla(m1, res)
    bars = spot_bars(m1)
    sf = s15dev.sec_features(bars.index, res, np.exp(compute_features(bars)["lvol60"]))
    pd.testing.assert_frame_equal(t[s15.SEC_FEATURES], sf, check_freq=False)
    assert t[s15.SEC_FEATURES].iloc[3000].isna().all() and t[s15.SEC_FEATURES].iloc[3001].notna().all()
    assert t[s15.SEC_FEATURES].iloc[3002].isna().all()
    lab = make_labels(bars, 1, 1, 0.01)
    np.testing.assert_array_equal(t["dir"].to_numpy(), lab["dir"].to_numpy())
    tie = (t["dir"] == 0).astype(float).where(t["dir"].notna())
    esperado = np.array([tie.iloc[i - 2 - 1439:i - 1].mean() for i in range(1500, 7000)])
    np.testing.assert_allclose(t["q_hat"].iloc[1500:7000].to_numpy(), esperado, rtol=0, atol=1e-12)
    assert np.isnan(t["q_hat"].iloc[200]) and not np.isnan(t["q_hat"].iloc[202])  # mínimo 200 empieza en la 202


def test_entrenar_purga_mismas_filas_y_columnas(monkeypatch, corta):
    vistos = []
    real = s15.fit_predict_proba

    def espia(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        vistos.append({"fit": X_fit.index, "cal": X_list[0].index, "ev": X_list[1].index, "cols": list(features),
                       "seed": seed, "max_rows": max_rows, "name": name})
        return real(name, X_fit, y_fit, X_list, seed=seed, max_rows=max_rows, features=features)

    monkeypatch.setattr(s15, "fit_predict_proba", espia)
    cfg = s15.load_config("config/research.toml")
    m1, res = corta
    res = res.copy()
    hueco = pd.Timestamp("2026-10-26 12:00", tz="UTC")
    res.loc[hueco, "faltan"] = 30  # una decisión sin bloque: fuera de los DOS modelos
    ent = pd.Timestamp("2026-10-21 06:00", tz="UTC")
    tab = s15.tabla(m1, res)
    d = s15.entrenar(tab, cfg, ent, s15.INICIO, s15.FIN, log=lambda *_: None)
    ref, pru = vistos
    assert ref["cols"] == FEATURES and pru["cols"] == FEATURES + s15.SEC_FEATURES
    assert (ref["name"], ref["seed"], ref["max_rows"]) == ("gbm", cfg["execution"]["seed"], cfg["study"]["max_fit_rows"])
    for k in ("fit", "cal", "ev"):
        assert ref[k].equals(pru[k])  # mismas filas
    cal_ini = pd.Timestamp("2026-10-25", tz="UTC")
    assert d.attrs["filas"]["calibracion_desde"] == str(cal_ini)
    assert (tab.loc[ref["fit"], "dir"] != 0).all() and (tab.loc[ref["cal"], "dir"] != 0).all()
    assert (tab.loc[ref["ev"], "dir"] == 0).any()
    assert ent <= ref["fit"].min() < ent + pd.Timedelta(minutes=5) and ref["fit"].max() + pd.Timedelta(minutes=2) <= cal_ini
    assert tab.loc[ent:ref["fit"].min(), "dir"].iloc[:-1].eq(0).all()  # lo que falta al inicio son empates
    assert ref["cal"].min() >= cal_ini and ref["cal"].max() + pd.Timedelta(minutes=2) <= s15.INICIO
    assert ref["ev"].min() == s15.INICIO and ref["ev"].max() == s15.FIN - pd.Timedelta(minutes=1)
    assert hueco not in d.index and len(d) == 2 * 1440 - 1
    f = d.attrs["filas"]
    assert f["minutos_sin_bloque_mas_de_10_s"] == 1 and f["minutos_del_periodo"] == 2880
    assert f["minutos_sin_resumen_de_1_s"] == 0 and f["minutos_sin_variables_otra_causa"] == 0


def test_control_item_39_modelos_iguales_es_error(monkeypatch, corta):
    def igual(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        return None, [np.full(len(x), 0.5) + np.linspace(0, 0.1, len(x)) for x in X_list]

    monkeypatch.setattr(s15, "fit_predict_proba", igual)
    m1, res = corta
    with pytest.raises(RuntimeError, match="ítem 39"):
        s15.entrenar(s15.tabla(m1, res), s15.load_config("config/research.toml"), s15.ENT_INICIO, s15.INICIO, s15.FIN,
                     log=lambda *_: None)


def test_corrida_completa_con_presion_confirma_y_sin_relacion_no(tmp_path, corta):
    m1, res = corta
    rep = s15.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: m1, cargar_seg=lambda hoy: (res, _seg(m1)),
                  n_boot=300, log=lambda *_: None)
    assert rep["veredicto"] == "CONFIRMA" and (tmp_path / "c.json").exists()
    assert rep["H15"]["decisiones"] == 2 * 1440 and rep["H15"]["informativo"]["clic_10s"]["decisiones_con_precio"] > 0
    m1, res = _datos("2026-10-20", "2026-10-28 00:05", 9, con_presion=False)
    rep = s15.run(tmp_path / "d.json", hoy=DESPUES, cargar=lambda hoy: m1, cargar_seg=lambda hoy: (res, _seg(m1)),
                  n_boot=300, log=lambda *_: None)
    assert rep["veredicto"] == "NO CONFIRMA"


def test_run_usa_pago_empate_y_margen_de_la_configuracion(tmp_path, monkeypatch, corta):
    vistos = {}
    real = s15.evaluar

    def espia(d, contract, margen, n_boot=s15.N_BOOT):
        vistos.update(contract=contract, margen=margen, n_boot=n_boot)
        return real(d, contract, margen, n_boot=50)

    monkeypatch.setattr(s15, "evaluar", espia)
    m1, res = corta
    s15.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: m1, cargar_seg=lambda hoy: (res, _seg(m1)),
            log=lambda *_: None)
    assert vistos["contract"] == BinaryContract(0.85, "refund") and vistos["margen"] == 0.02
    assert vistos["n_boot"] == 10_000


def test_red_en_1s_espera_antes_de_entrenar(tmp_path, monkeypatch, corta):
    monkeypatch.setattr(s15, "entrenar", _prohibido)

    def red(hoy):
        raise SinEvaluar("red")

    with pytest.raises(SinEvaluar):
        s15.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta[0], cargar_seg=red)
    assert not (tmp_path / "c.json").exists()


def test_cli_codigos_de_salida_y_run_sin_argumentos(tmp_path, monkeypatch, corta):
    m1, res = corta
    monkeypatch.setattr(s15, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s15, "ahora", lambda: DESPUES)  # la cola llama a run() sin argumentos

    def espera(hoy):
        raise SinEvaluar("Binance aún no publica")

    monkeypatch.setattr(s15, "cargar_1m", espera)
    monkeypatch.setattr(s15, "cargar_1s", lambda hoy: (res, _seg(m1)))
    assert cli.main(["research", "study15conf"]) == 3
    monkeypatch.setattr(s15, "cargar_1m", lambda hoy: m1)
    assert cli.main(["research", "study15conf"]) == 0 and (tmp_path / "c.json").exists()
    monkeypatch.setattr(s15, "cargar_1m", _prohibido)
    assert cli.main(["research", "study15conf"]) == 0  # ya evaluado: no descarga
    monkeypatch.setattr(s15, "ahora", lambda: pd.Timestamp("2027-01-18 12:00", tz="UTC"))
    (tmp_path / "c.json").unlink()
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study15conf"])
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)


def test_la_cola_acepta_la_orden():
    import importlib.util

    spec = importlib.util.spec_from_file_location("cola", "scripts/cola_estudios.py")
    cola = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cola)
    assert cola.ORDEN.match("tbot research study15conf")


def test_cache_incompleta_sin_crudo_vuelve_a_descargar_y_borde_del_recorte(tmp_path, monkeypatch):
    urls = []
    csv = _csv_1s("2026-10-25 23:59", 120, us=True)

    def get(_s, url, timeout=30):
        urls.append(url)
        return _zip(csv)

    monkeypatch.setattr(s15, "get_bytes", get)
    r, c = s15._archivo_1s(None, "2026-10", tmp_path)
    assert c.index.min() == pd.Timestamp("2026-10-26", tz="UTC") and len(c) == 60  # 23:59:59 queda fuera
    (tmp_path / "BTCUSDT" / "1s" / "2026-10.parquet").unlink()
    s15._archivo_1s(None, "2026-10", tmp_path)
    assert len(urls) == 2


def test_de_punta_a_punta_zip_en_microsegundos_cierre_del_segundo_59_es_el_de_la_vela(tmp_path, monkeypatch):
    """Archivo mensual + diario contiguos: el resumen de 1 s alinea con la vela t de 1 min (verificación «100 %»)."""
    rng = np.random.default_rng(3)
    t0 = pd.Timestamp("2026-12-31 22:00", tz="UTC")
    n = 4 * 3600
    precios = 90_000 + np.cumsum(rng.normal(0, 1, n))
    seg = pd.date_range(t0, periods=n, freq="s", tz="UTC")
    falta = rng.random(n) < 0.05
    falta[:3] = True  # el primer minuto del archivo empieza sin sus primeros segundos

    def csv(desde, hasta):
        m = (seg >= desde) & (seg < hasta) & ~falta
        us = (seg[m].as_unit("us").asi8).astype(np.int64)
        return "".join(f"{u},{p},{p + 1},{p - 1},{p},2,{u + 999_999},0,3,1,0,0\n" for u, p in zip(us, precios[m]))

    corte = pd.Timestamp("2027-01-01", tz="UTC")
    archivos = {"2026-12": csv(t0, corte), "2027-01-01": csv(corte, t0 + pd.Timedelta(seconds=n))}
    monkeypatch.setattr(s15, "get_bytes", lambda _s, url, timeout=30: _zip(archivos[url.rsplit("-1s-", 1)[1][:-4]]))
    monkeypatch.setattr(s15, "MESES_1S", ["2026-12"])
    monkeypatch.setattr(s15, "DIAS_ENERO", ["2027-01-01"])
    res, cr = s15.cargar_1s(DESPUES, cache=tmp_path, session=object())
    # el mismo resumen que con un solo archivo continuo
    from tradingbot.research.study3 import _read_klines

    junto = s15dev.minute_summary(_read_klines((archivos["2026-12"] + archivos["2027-01-01"]).encode()))
    pd.testing.assert_frame_equal(res, junto, check_freq=False)
    assert res["faltan"].iloc[0] >= 3
    # cierre del segundo 59 = cierre de la vela de 1 min construida con los mismos segundos
    s = pd.Series(precios, index=seg)[~falta]
    cierre_min = s.groupby(s.index.floor("min")).last()
    lr10 = np.log(cierre_min) - np.log(s.reindex(pd.date_range(t0, periods=n, freq="s", tz="UTC")).ffill()
                                         .groupby(lambda x: x.floor("min")).nth(49).to_numpy())
    np.testing.assert_allclose(res["lr10"].iloc[1:].to_numpy(), lr10.iloc[1:].to_numpy(), rtol=0, atol=1e-12)
    assert cr.index.min() >= s15.CRUDO_DESDE and len(cr) == (~falta).sum()
