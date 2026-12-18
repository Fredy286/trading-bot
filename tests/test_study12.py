"""Evaluador de la confirmación del Estudio 12 con datos sintéticos (nunca descarga de Binance de verdad)."""

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.data.http import NotFound
from tradingbot.research import study12 as s12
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
    assert s12.ENT_INICIO == pd.Timestamp("2025-10-26", tz="UTC")
    assert s12.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s12.FIN == pd.Timestamp("2027-01-18", tz="UTC")
    assert s12.PUERTA == pd.Timestamp("2027-01-19", tz="UTC")
    assert (s12.CALIB_FRAC, s12.N_BOOT, s12.SEMILLA, s12.NIVEL) == (0.2, 10_000, 12, 0.90)
    assert (s12.HORIZON, s12.ENTRY_DELAY, s12.LAT_S, s12.PLAZO_DIAS) == (1, 1, 10, 14)
    assert s12.ETH_VARS == ["eth_r1", "eth_r5"]
    assert s12.MESES_1M[0] == "2025-09" and s12.MESES_1M[-1] == "2026-12" and len(s12.MESES_1M) == 16
    assert s12.DIAS_1M[0] == "2027-01-01" and s12.DIAS_1M[-1] == "2027-01-18" and len(s12.DIAS_1M) == 18
    assert s12.MESES_1S == ["2026-11", "2026-12"]
    assert s12.DIAS_1S[:6] == [f"2026-10-{d}" for d in range(26, 32)] and s12.DIAS_1S[-1] == "2027-01-18"
    assert s12.SALIDA.as_posix() == "results/estudio12/confirmacion.json"


def test_puerta_antes_de_la_fecha_sin_cargar(tmp_path):
    with pytest.raises(SystemExit) as e:
        s12.run(tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), cargar=_prohibido,
                cargar_seg=_prohibido)
    assert not isinstance(e.value, SinEvaluar) and e.value.code != 3
    assert not (tmp_path / "c.json").exists()


def test_segunda_corrida_no_carga_ni_muestra_resultados(tmp_path):
    (tmp_path / "c.json").write_text('{"veredicto": "X"}')
    msgs = []
    assert s12.run(tmp_path / "c.json", hoy=DESPUES, cargar=_prohibido, cargar_seg=_prohibido,
                   log=msgs.append) is None
    assert len(msgs) == 1 and "X" not in msgs[0]


def test_ahora_es_el_reloj_real_en_utc():
    a = s12.ahora()
    assert str(a.tz) == "UTC" and abs(a - pd.Timestamp.now(tz="UTC")) < pd.Timedelta(minutes=1)


# ------------------------------------------------------------------ criterios ----------------------------------------

def _dec(dirs, p_ref, p_eth, q=0.0, inicio="2026-11-02"):
    t = pd.date_range(inicio, periods=len(dirs), freq="min", tz="UTC")
    return pd.DataFrame({"dir": np.asarray(dirs, float), "q_hat": q, "p_ref": p_ref, "p_eth": p_eth}, index=t)


def test_c2_ev_igual_pasa_y_saltar_una_ganadora_no():
    dirs = [1] * 6 + [-1] * 4
    d = _dec(dirs, 0.6, 0.6)
    r = s12.evaluar(d, C85, 0.02, n_boot=200)
    assert r["politica_b"]["referencia"]["ev"] == pytest.approx((6 * 0.85 - 4) / 10)
    assert r["criterios"]["c2_ev_eth_no_menor"]  # «≥»: igual pasa
    pe = np.full(10, 0.6)
    pe[9] = 0.5  # salta una perdedora: EV (5,1 − 3)/9
    r = s12.evaluar(_dec(dirs, 0.6, pe), C85, 0.02, n_boot=200)
    assert r["politica_b"]["eth"]["ev"] == pytest.approx((6 * 0.85 - 3) / 9) and r["criterios"]["c2_ev_eth_no_menor"]
    pe = np.full(10, 0.6)
    pe[0] = 0.5  # salta una ganadora: EV (5·0,85 − 4)/9 < 0,11
    r = s12.evaluar(_dec(dirs, 0.6, pe), C85, 0.02, n_boot=200)
    assert r["politica_b"]["eth"]["ev"] == pytest.approx((5 * 0.85 - 4) / 9)
    assert not r["criterios"]["c2_ev_eth_no_menor"] and not r["pasa"]


def test_margen_02_en_el_borde_y_lado_bajista():
    d = _dec([1, -1, -1], [P_BORDE + 1e-9, P_BORDE - 1e-9, 1 - (P_BORDE + 1e-9)], 0.5)
    pol = s12.evaluar(d, C85, 0.02, n_boot=50)["politica_b"]["referencia"]
    assert pol["operaciones"] == 2 and pol["aciertos"] == 2  # la del borde inferior no opera; la bajista sí y acierta
    assert s12.evaluar(d, C85, 0.03, n_boot=50)["politica_b"]["referencia"]["operaciones"] == 0


def test_empate_cuenta_como_operacion_con_ev_cero():
    pol = s12.evaluar(_dec([1, 0, -1, 1], 0.7, 0.7), C85, 0.02, n_boot=50)["politica_b"]["referencia"]
    assert (pol["operaciones"], pol["sin_empate"], pol["aciertos"]) == (4, 3, 2)
    assert pol["ev"] == pytest.approx((2 * 0.85 - 1) / 4)


def test_tasa_de_empates_q_entra_en_el_ev():
    # p = 0,6 da EV 0,11 con q = 0; con q = 0,85 da 0,15·0,11 = 0,0165 < 0,02: no opera
    d = _dec([1, 1], 0.6, 0.6, q=0.85)
    assert s12.evaluar(d, C85, 0.02, n_boot=50)["politica_b"]["referencia"]["operaciones"] == 0


def test_referencia_sin_operaciones_c2_no_se_cumple_como_en_el_estudio_7():
    r = s12.evaluar(_dec([1, -1], 0.5, 0.8), C85, 0.02, n_boot=50)  # nota de procedimiento, punto 5
    assert r["politica_b"]["eth"]["ev"] is not None and r["politica_b"]["referencia"]["ev"] is None
    assert not r["criterios"]["c2_ev_eth_no_menor"]


def test_sin_operaciones_c2_no_se_cumple():
    r = s12.evaluar(_dec([1, -1], 0.5, 0.5), C85, 0.02, n_boot=50)
    assert r["politica_b"]["eth"]["ev"] is None and not r["criterios"]["c2_ev_eth_no_menor"]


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
    monkeypatch.setattr(s12, "block_bootstrap_mean", esp)
    t0 = "2026-11-02 23:58"
    d = _dec([1, 0, -1, 1], [0.6, 0.6, 0.4, 0.7], [0.65, 0.5, 0.3, 0.7], inicio=t0)  # cruza al día siguiente
    r = s12.evaluar(d, C85, 0.02)
    a = esp.llamadas[0]
    assert (a["n_boot"], a["seed"], a["level"]) == (10_000, 12, 0.90)
    assert list(a["blocks"]) == ["2026-11-02", "2026-11-03", "2026-11-03"]  # día UTC; sin el empate
    y = np.array([1, 0, 1])
    pr, pe = np.array([0.6, 0.4, 0.7]), np.array([0.65, 0.3, 0.7])
    ll = lambda p: -(y * np.log(p) + (1 - y) * np.log(1 - p))  # noqa: E731
    np.testing.assert_allclose(a["values"], ll(pr) - ll(pe))  # referencia − prueba (> 0: ETH mejor)
    assert r["criterios"]["c1_mejora_logloss_lim_inf_95_unilateral_mayor_0"] is c1


def test_nivel_090_es_el_cuantil_5_por_ciento():
    rng = np.random.default_rng(0)
    v = rng.normal(0.0001, 0.01, 6000)
    b = np.repeat(np.arange(60), 100)
    from tradingbot.research.metrics import block_bootstrap_mean

    r = block_bootstrap_mean(v, b, n_boot=4000, seed=12, level=0.90)
    sums = np.bincount(b, weights=v)
    idx = np.random.default_rng(12).integers(0, 60, size=(4000, 60))
    bs = sums[idx].sum(axis=1) / 6000
    assert r["lo"] == pytest.approx(np.quantile(bs, 0.05))


@pytest.mark.parametrize("c1,c2", [(True, False), (False, True), (False, False), (True, True)])
def test_veredicto_exige_los_dos_criterios(monkeypatch, c1, c2):
    monkeypatch.setattr(s12, "block_bootstrap_mean", _Espia(1.0 if c1 else -1.0))
    pe = np.full(10, 0.6)
    pe[9 if c2 else 0] = 0.5
    r = s12.evaluar(_dec([1] * 6 + [-1] * 4, 0.6, pe), C85, 0.02)
    assert r["pasa"] is (c1 and c2) and s12.veredicto(r) == ("CONFIRMA" if c1 and c2 else "NO CONFIRMA")


def test_informativo_por_tipo_de_dia_y_clic_10s():
    t = pd.DatetimeIndex(["2026-11-06 10:00", "2026-11-07 10:00", "2026-11-08 10:00", "2026-11-09 10:00"], tz="UTC")
    d = pd.DataFrame({"dir": [1.0, 1, -1, -1], "q_hat": 0.0, "p_ref": 0.7, "p_eth": 0.7,
                      "dir10": [1.0, np.nan, -1, 1]}, index=t)  # viernes, sábado, domingo, lunes
    info = s12.evaluar(d, C85, 0.02, n_boot=50)["informativo"]
    assert info["por_tipo_de_dia"]["entre_semana"]["referencia"]["operaciones"] == 2
    assert info["por_tipo_de_dia"]["fin_de_semana"]["referencia"]["aciertos"] == 1
    c = info["clic_10s"]
    assert c["decisiones_con_precio"] == 3 and c["referencia"]["aciertos"] == 2 and c["referencia"]["operaciones"] == 3
    assert "no disponible" in s12.evaluar(d.drop(columns="dir10"), C85, 0.02, n_boot=50)["informativo"]["clic_10s"]


# ------------------------------------------------------------------ variables y etiquetas ----------------------------

def test_eth_vars_formula_del_estudio_7():
    rng = np.random.default_rng(1)
    idx = pd.date_range("2026-01-01", periods=300, freq="min", tz="UTC")
    c = 2000 * np.exp(np.cumsum(rng.normal(0, 1e-3, 300)))
    eth = pd.DataFrame({"c": c}, index=idx).drop(idx[100])  # un minuto sin vela de ETH
    v = s12.eth_vars(idx, eth)
    lc = np.log(pd.Series(c, index=idx)).where(idx != idx[100])
    sd = lc.diff().rolling(60, min_periods=50).std()
    i = 250
    assert v["eth_r1"].iloc[i] == pytest.approx((lc.iloc[i] - lc.iloc[i - 1]) / sd.iloc[i])
    assert v["eth_r5"].iloc[i] == pytest.approx((lc.iloc[i] - lc.iloc[i - 5]) / (sd.iloc[i] * np.sqrt(5)))
    assert np.isnan(v["eth_r1"].iloc[101]) and np.isnan(v["eth_r1"].iloc[40])


def test_etiqueta_10s_a_mano():
    m = pd.DatetimeIndex(["2026-11-02 10:00", "2026-11-02 10:05", "2026-11-02 10:10"], tz="UTC")
    secs = []
    for k, (px_in, px_out) in enumerate([(100.0, 100.02), (100.0, 99.996), (100.0, 100.002)]):
        t0 = m[k]
        g = pd.date_range(t0, t0 + pd.Timedelta(seconds=140), freq="s", tz="UTC")
        c = np.full(len(g), 50.0)
        c[69] = px_in  # vela de 1 s que abre en t+69 → precio en t+70 s
        c[70:129] = 77.0
        c[129] = px_out  # precio en t+130 s
        c[130:] = 1.0
        secs.append(pd.DataFrame({"c": c}, index=g))
    sec = pd.concat(secs)
    y = s12.etiqueta_10s(sec, m, 0.01)
    assert list(y) == [1, -1, 0]  # 0,004 ya es un medio tic (redondeo); 0,002 no: empate


def test_etiqueta_10s_hueco_de_mas_de_5_s_es_nan():
    t0 = pd.Timestamp("2026-11-02 10:00", tz="UTC")
    g = pd.date_range(t0, t0 + pd.Timedelta(seconds=140), freq="s", tz="UTC")
    sec = pd.DataFrame({"c": 100.0}, index=g)
    sec = sec.drop(g[60:70])  # nada de t+60 a t+69: el último precio es el de t+60 s (vela de t+59), hueco > 5 s
    assert np.isnan(s12.etiqueta_10s(sec, pd.DatetimeIndex([t0]), 0.01)[0])


# ------------------------------------------------------------------ descargas ----------------------------------------

def _zip(csv: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", csv)
    return b.getvalue()


def test_archivo_url_mensual_y_diaria_y_cache(tmp_path, monkeypatch):
    urls = []
    ms = int(pd.Timestamp("2026-11-01", tz="UTC").timestamp() * 1000)
    fila = f"{ms},1,2,0.5,1.5,10,{ms + 59999},0,7,4,0,0\n"

    def get(_s, url, timeout=30):
        urls.append(url)
        return _zip(fila)

    monkeypatch.setattr(s12, "get_bytes", get)
    a = s12._archivo(None, "BTCUSDT", "1m", "2026-11", tmp_path)
    s12._archivo(None, "BTCUSDT", "1m", "2026-11", tmp_path)  # caché
    s12._archivo(None, "ETHUSDT", "1m", "2027-01-03", tmp_path)
    assert urls == ["https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-2026-11.zip",
                    "https://data.binance.vision/data/spot/daily/klines/ETHUSDT/1m/ETHUSDT-1m-2027-01-03.zip"]
    assert a["c"].iloc[0] == 1.5 and a.index[0] == pd.Timestamp("2026-11-01", tz="UTC")


def _falla_en(periodo, exc):
    def f(_s, simbolo, intervalo, p, cache):
        if p == periodo:
            raise exc
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([t]))
    return f


def test_1m_sin_publicar_espera_14_dias_y_luego_error(monkeypatch):
    monkeypatch.setattr(s12, "_archivo", _falla_en("2027-01-18", NotFound("x")))
    with pytest.raises(SinEvaluar):
        s12.cargar_1m(pd.Timestamp("2027-02-01 23:59", tz="UTC"), session=object())
    with pytest.raises(SystemExit) as e:
        s12.cargar_1m(pd.Timestamp("2027-02-02", tz="UTC"), session=object())
    assert not isinstance(e.value, SinEvaluar)


@pytest.mark.parametrize("exc", [RuntimeError("HTTP 503"), ConnectionError("x"), OSError("x"),
                                 zipfile.BadZipFile("x")])
def test_fallo_de_red_espera_con_3(monkeypatch, exc):
    monkeypatch.setattr(s12, "_archivo", _falla_en("2026-03", exc))
    with pytest.raises(SinEvaluar) as e:
        s12.cargar_1m(DESPUES, session=object())
    assert e.value.code == 3
    monkeypatch.setattr(s12, "_archivo", _falla_en("2026-12", exc))
    with pytest.raises(SinEvaluar):
        s12.cargar_1s(session=object())


def test_1s_sin_publicar_es_no_disponible(monkeypatch):
    monkeypatch.setattr(s12, "_archivo", _falla_en("2027-01-05", NotFound("x")))
    assert s12.cargar_1s(session=object()) is None


def test_1m_pide_btc_y_eth_en_todos_los_periodos(monkeypatch):
    pedidos = []

    def f(_s, simbolo, intervalo, p, cache):
        pedidos.append((simbolo, intervalo, p))
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([t]))

    monkeypatch.setattr(s12, "_archivo", f)
    out = s12.cargar_1m(DESPUES, session=object())
    assert set(out) == {"BTCUSDT", "ETHUSDT"} and len(pedidos) == 2 * (16 + 18)
    assert all(i == "1m" for _, i, _ in pedidos)


# ------------------------------------------------------------------ entrenamiento y corrida completa ------------------

def _klines(inicio, fin, seed, lider=None):
    """Velas de 1 min con el formato de `_read_klines`. Si `lider` existe, BTC sigue con 1 min de retraso a ETH."""
    idx = pd.date_range(inicio, fin, freq="min", tz="UTC", inclusive="left")
    rng = np.random.default_rng(seed)
    r = rng.normal(0, 5e-4, len(idx))
    if lider is None:
        r[rng.random(len(r)) < 0.1] = 0.0
    if lider is not None:  # BTC: algo de inercia propia (la referencia también opera) y 1 min de retraso frente a ETH
        e = 0.6 * np.r_[0.0, lider[:-1]] + 0.5 * r
        r = np.empty_like(e)
        r[0] = e[0]
        for i in range(1, len(e)):
            r[i] = 0.35 * r[i - 1] + e[i]
    r[rng.random(len(r)) < 0.1] = 0.0  # ~10 % de minutos planos: empates en la etiqueta
    o = 50_000 * np.exp(np.cumsum(r))
    c = np.r_[o[1:], o[-1]]
    df = pd.DataFrame({"o": o, "h": np.maximum(o, c) + 1, "l": np.minimum(o, c) - 1, "c": c, "volume": 10.0,
                       "trades": 5.0, "taker_buy_base": 5.0}, index=idx)
    return df, r


@pytest.fixture()
def corta(monkeypatch):
    """Ventanas pequeñas: 5 días de entrenamiento y 2 de decisiones."""
    monkeypatch.setattr(s12, "ENT_INICIO", pd.Timestamp("2026-10-21", tz="UTC"))
    monkeypatch.setattr(s12, "INICIO", pd.Timestamp("2026-10-26", tz="UTC"))
    monkeypatch.setattr(s12, "FIN", pd.Timestamp("2026-10-28", tz="UTC"))
    eth, r = _klines("2026-10-20", "2026-10-28 00:05", 7)
    btc, _ = _klines("2026-10-20", "2026-10-28 00:05", 8, lider=r)
    return {"BTCUSDT": btc, "ETHUSDT": eth}


def test_entrenar_purga_mismas_filas_y_columnas(monkeypatch, corta):
    vistos = []
    real = s12.fit_predict_proba

    def espia(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        vistos.append({"fit": X_fit.index, "cal": X_list[0].index, "ev": X_list[1].index, "cols": list(features),
                       "seed": seed, "max_rows": max_rows, "name": name})
        return real(name, X_fit, y_fit, X_list, seed=seed, max_rows=max_rows, features=features)

    monkeypatch.setattr(s12, "fit_predict_proba", espia)
    cfg = s12.load_config("config/research.toml")
    ent = pd.Timestamp("2026-10-21 06:00", tz="UTC")  # 06:00 + 0,8·(5 días − 6 h) = 25 01:12 → redondeo al día: 25 00:00
    tab = s12.tabla(corta)
    d = s12.entrenar(tab, cfg, ent, s12.INICIO, s12.FIN, log=lambda *_: None)
    ref, eth = vistos
    assert ref["cols"] == FEATURES and eth["cols"] == FEATURES + ["eth_r1", "eth_r5"]
    assert (ref["name"], ref["seed"], ref["max_rows"]) == ("gbm", cfg["execution"]["seed"], cfg["study"]["max_fit_rows"])
    for k in ("fit", "cal", "ev"):
        assert ref[k].equals(eth[k])  # mismas filas
    cal_ini = pd.Timestamp("2026-10-25", tz="UTC")  # 21 + 0,8·5 días = 25 00:00
    assert d.attrs["filas"]["calibracion_desde"] == str(cal_ini)
    assert (tab.loc[ref["fit"], "dir"] != 0).all() and (tab.loc[ref["cal"], "dir"] != 0).all()  # sin empates
    assert (tab.loc[ref["ev"], "dir"] == 0).any()  # las decisiones sí incluyen empates
    assert ref["fit"].min() == ent and ref["fit"].max() + pd.Timedelta(minutes=2) <= cal_ini
    assert ref["cal"].min() >= cal_ini and ref["cal"].max() + pd.Timedelta(minutes=2) <= s12.INICIO
    assert ref["ev"].min() == s12.INICIO and ref["ev"].max() == s12.FIN - pd.Timedelta(minutes=1)
    assert d.index.equals(ref["ev"]) and {"p_ref", "p_eth", "dir", "q_hat"} <= set(d.columns)
    assert (d["dir"] != 0).any() and d["q_hat"].notna().all()


def test_q_hat_causal_desplazada_2_velas(corta):
    t = s12.tabla(corta)
    tie = (t["dir"] == 0).astype(float).where(t["dir"].notna())
    assert 0.05 < tie.mean() < 0.4
    for i in (3000, 5000, 7001):
        assert t["q_hat"].iloc[i] == pytest.approx(tie.iloc[i - 2 - 1439:i - 1].mean())
    assert np.isnan(t["q_hat"].iloc[200]) and not np.isnan(t["q_hat"].iloc[202])  # mínimo 200 empieza en la 202


def _seg(m1):
    """Velas de 1 s planas dentro de cada minuto (precio = cierre del minuto), para lo informativo."""
    b = m1["BTCUSDT"]
    b = b[b.index >= pd.Timestamp("2026-10-25 23:00", tz="UTC")]
    g = pd.date_range(b.index[0], b.index[-1] + pd.Timedelta(seconds=59), freq="s", tz="UTC")
    return pd.DataFrame({"c": b["c"].reindex(g.floor("min")).to_numpy()}, index=g)


def test_corrida_completa_eth_lider_confirma_y_sin_relacion_no(tmp_path, corta):
    rep = s12.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=lambda: _seg(corta),
                  n_boot=300, log=lambda *_: None)
    assert rep["veredicto"] == "CONFIRMA" and (tmp_path / "c.json").exists()
    assert rep["H12"]["decisiones"] == 2 * 1440 and rep["H12"]["informativo"]["clic_10s"]["decisiones_con_precio"] > 0
    eth, _ = _klines("2026-10-20", "2026-10-28 00:05", 7)
    btc, _ = _klines("2026-10-20", "2026-10-28 00:05", 9)
    rep = s12.run(tmp_path / "d.json", hoy=DESPUES, cargar=lambda hoy: {"BTCUSDT": btc, "ETHUSDT": eth},
                  cargar_seg=lambda: None, n_boot=300, log=lambda *_: None)
    assert rep["veredicto"] == "NO CONFIRMA" and "no disponible" in rep["H12"]["informativo"]["clic_10s"]


def test_run_usa_pago_empate_y_margen_de_la_configuracion(tmp_path, monkeypatch, corta):
    vistos = {}
    real = s12.evaluar

    def espia(d, contract, margen, n_boot=s12.N_BOOT):
        vistos.update(contract=contract, margen=margen, n_boot=n_boot)
        return real(d, contract, margen, n_boot=50)

    monkeypatch.setattr(s12, "evaluar", espia)
    s12.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=lambda: None, log=lambda *_: None)
    assert vistos["contract"] == BinaryContract(0.85, "refund") and vistos["margen"] == 0.02
    assert vistos["n_boot"] == 10_000


def test_red_en_1s_espera_antes_de_entrenar(tmp_path, monkeypatch, corta):
    monkeypatch.setattr(s12, "entrenar", _prohibido)

    def red():
        raise SinEvaluar("red")

    with pytest.raises(SinEvaluar):
        s12.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=red)
    assert not (tmp_path / "c.json").exists()


def test_cli_codigos_de_salida_y_run_sin_argumentos(tmp_path, monkeypatch, corta):
    monkeypatch.setattr(s12, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s12, "ahora", lambda: DESPUES)  # la cola llama a run() sin argumentos

    def espera(hoy):
        raise SinEvaluar("Binance aún no publica")

    monkeypatch.setattr(s12, "cargar_1m", espera)
    monkeypatch.setattr(s12, "cargar_1s", lambda: None)
    assert cli.main(["research", "study12"]) == 3
    monkeypatch.setattr(s12, "cargar_1m", lambda hoy: corta)
    assert cli.main(["research", "study12"]) == 0 and (tmp_path / "c.json").exists()
    monkeypatch.setattr(s12, "cargar_1m", _prohibido)
    assert cli.main(["research", "study12"]) == 0  # ya evaluado: no descarga
    monkeypatch.setattr(s12, "ahora", lambda: pd.Timestamp("2027-01-18 12:00", tz="UTC"))
    (tmp_path / "c.json").unlink()
    with pytest.raises(SystemExit) as e:  # puerta de fecha: error (mensaje → el proceso sale con 1)
        cli.main(["research", "study12"])
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)


def test_tabla_etiqueta_de_make_labels_y_eth_del_marco_de_eth(corta):
    from tradingbot.research.labels import make_labels
    from tradingbot.research.study3 import spot_bars

    t = s12.tabla(corta)
    lab = make_labels(spot_bars(corta["BTCUSDT"]), 1, 1, 0.01)
    np.testing.assert_array_equal(t["dir"].to_numpy(), lab["dir"].to_numpy())
    assert t["label_end"].equals(lab["label_end"])
    e = s12.eth_vars(t.index, spot_bars(corta["ETHUSDT"]))
    np.testing.assert_allclose(t["eth_r1"].to_numpy(), e["eth_r1"].to_numpy(), equal_nan=True)
    b = s12.eth_vars(t.index, spot_bars(corta["BTCUSDT"]))
    assert not np.allclose(t["eth_r1"].dropna(), b["eth_r1"].reindex(t["eth_r1"].dropna().index))
