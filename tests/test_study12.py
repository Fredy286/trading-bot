"""Evaluador de la confirmación del Estudio 12 con datos sintéticos (nunca descarga de Binance de verdad)."""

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


# --- verificación independiente del 2026-12-25 (sesión local): pruebas para errores sembrados que seguían en verde.
# Cubre: puerta exacta y orden puerta → «ya se evaluó»; la CLI como la cola (10 000 remuestreos, hoy a la carga);
# carpeta de salida nueva y fechas del entrenamiento en run(); velas de 1 s de BTC y lector de cada intervalo;
# vol60 de ETH con mínimo 50; q̂ escrita aparte (desplazada 2, con huecos); filas completas, bordes del ajuste y
# de la calibración e isotónica recalculada; criterio 2 con EV (no acierto) y margen y q̂ también en la prueba;
# informativos de cada modelo; tic del +10 s; un error del código no se vuelve espera.


class _Paso(Exception):
    """La corrida pasó la puerta y llegó a cargar datos."""


def test_puerta_exacta_ya_deja_cargar(tmp_path):
    """El 2027-01-19 00:00 UTC exacto ya no es «antes del 2027-01-19» (nota, punto 8): pasa a cargar datos."""
    def carga(hoy):
        raise _Paso(str(hoy))

    with pytest.raises(_Paso):
        s12.run(tmp_path / "c.json", hoy=pd.Timestamp("2027-01-19 00:00", tz="UTC"), cargar=carga,
                cargar_seg=_prohibido, log=lambda *_: None)
    assert not (tmp_path / "c.json").exists()


def test_puerta_antes_que_ya_evaluado(tmp_path):
    """Antes de la puerta es error (1) aunque el archivo ya exista: primero la puerta, después «ya se evaluó»."""
    (tmp_path / "c.json").write_text('{"veredicto": "X"}')
    with pytest.raises(SystemExit) as e:
        s12.run(tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 12:00", tz="UTC"), cargar=_prohibido,
                cargar_seg=_prohibido, log=lambda *_: None)
    assert not isinstance(e.value, SinEvaluar) and isinstance(e.value.code, str)


def test_cli_como_la_cola_10000_remuestreos_y_hoy_a_la_carga(tmp_path, monkeypatch, corta):
    """`tbot research study12` sin argumentos (como la cola): remuestreo con 10 000, semilla 12 y nivel 0,90, y la
    carga de 1 min recibe el reloj de la corrida (de él depende el plazo de 14 días)."""
    monkeypatch.setattr(s12, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s12, "ahora", lambda: DESPUES)
    vistos = {}

    def carga(hoy):
        vistos["hoy"] = hoy
        return corta

    real = s12.block_bootstrap_mean

    def espia(values, blocks, n_boot=1000, seed=12345, level=0.95):
        vistos.update(n_boot=n_boot, seed=seed, level=level)
        return real(values, blocks, n_boot=n_boot, seed=seed, level=level)

    monkeypatch.setattr(s12, "cargar_1m", carga)
    monkeypatch.setattr(s12, "cargar_1s", lambda: None)
    monkeypatch.setattr(s12, "block_bootstrap_mean", espia)
    assert cli.main(["research", "study12"]) == 0 and (tmp_path / "c.json").exists()
    assert (vistos["n_boot"], vistos["seed"], vistos["level"]) == (10_000, 12, 0.90) and vistos["hoy"] == DESPUES


def test_run_crea_la_carpeta_y_entrena_con_las_fechas_del_pre_registro(tmp_path, monkeypatch, corta):
    """results/estudio12/ no existe en el repositorio: la corrida la crea. Y entrena con ENT_INICIO, INICIO y FIN."""
    vistos = []
    real = s12.entrenar

    def espia(t, cfg, ent_inicio, inicio, fin, log=print):
        vistos.append((ent_inicio, inicio, fin))
        return real(t, cfg, ent_inicio, inicio, fin, log=log)

    monkeypatch.setattr(s12, "entrenar", espia)
    salida = tmp_path / "results" / "estudio12" / "confirmacion.json"
    rep = s12.run(salida, hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=lambda: None, n_boot=50,
                  log=lambda *_: None)
    assert salida.exists() and vistos == [(s12.ENT_INICIO, s12.INICIO, s12.FIN)]
    assert rep["entrenamiento"]["calibracion_desde"] == str(pd.Timestamp("2026-10-25", tz="UTC"))


def test_1s_pide_btc_de_1_s_en_todos_los_periodos(monkeypatch):
    """Lo informativo (+10 s) usa velas de 1 s de BTC: mensuales 2026-11 y 2026-12 y los 24 días de la nota."""
    pedidos = []

    def f(_s, simbolo, intervalo, p, cache):
        pedidos.append((simbolo, intervalo, p))
        t = pd.Timestamp(p + ("-01" if len(p) == 7 else ""), tz="UTC")
        return pd.DataFrame({"c": [1.0]}, index=pd.DatetimeIndex([t]))

    monkeypatch.setattr(s12, "_archivo", f)
    sec = s12.cargar_1s(session=object())
    assert pedidos == [("BTCUSDT", "1s", p) for p in s12.MESES_1S + s12.DIAS_1S] and len(pedidos) == 26
    assert sec.index.is_monotonic_increasing and len(sec) == 26


def test_archivo_usa_el_lector_de_cada_intervalo(tmp_path, monkeypatch):
    """1 min con `_read_klines` (trae la apertura «o», que piden las velas canónicas) y 1 s con `_read_sec`."""
    us = int(pd.Timestamp("2026-11-01", tz="UTC").timestamp() * 1_000_000)  # microsegundos, como Binance desde 2025
    fila = f"{us},1,2,0.5,1.5,10,{us + 59_999_999},0,7,4,0,0\n"
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: _zip(fila))
    m = s12._archivo(None, "BTCUSDT", "1m", "2026-11", tmp_path)
    s = s12._archivo(None, "BTCUSDT", "1s", "2026-11", tmp_path)
    assert list(m.columns) == ["o", "h", "l", "c", "volume", "trades", "taker_buy_base"] and m["o"].iloc[0] == 1.0
    assert "o" not in s.columns and s["c"].iloc[0] == 1.5
    assert m.index[0] == s.index[0] == pd.Timestamp("2026-11-01", tz="UTC")


def test_eth_vars_minimo_50_rendimientos_en_la_vol60():
    """Con 4 minutos de ETH perdidos en la ventana quedan 52 rendimientos (≥ 50): la variable existe (nota, punto 1)."""
    rng = np.random.default_rng(3)
    idx = pd.date_range("2026-01-01", periods=300, freq="min", tz="UTC")
    c = 2000 * np.exp(np.cumsum(rng.normal(0, 1e-3, 300)))
    huecos = [200, 210, 220, 230]
    v = s12.eth_vars(idx, pd.DataFrame({"c": c}, index=idx).drop(idx[huecos]))
    lc = np.log(pd.Series(c, index=idx)).where(~idx.isin(idx[huecos]))
    assert lc.diff().iloc[191:251].notna().sum() == 52
    sd = lc.diff().rolling(60, min_periods=50).std()
    assert v["eth_r1"].iloc[250] == pytest.approx((lc.iloc[250] - lc.iloc[249]) / sd.iloc[250])
    assert v["eth_r5"].iloc[250] == pytest.approx((lc.iloc[250] - lc.iloc[245]) / (sd.iloc[250] * np.sqrt(5)))


def _q_hat_a_mano(dirs):
    """q̂ escrita aparte: media del indicador de empate de las velas i−1441 … i−2 con etiqueta (mínimo 200)."""
    empate = np.where(np.isnan(dirs), np.nan, (dirs == 0).astype(float))
    out = np.full(len(dirs), np.nan)
    for i in range(len(dirs)):
        w = empate[max(0, i - 1441):max(0, i - 1)]
        w = w[~np.isnan(w)]
        if len(w) >= 200:
            out[i] = w.mean()
    return out


def test_q_hat_escrita_aparte_con_huecos(corta):
    """q̂ = indicador de empate desplazado 2 velas, media de 1 440 con mínimo 200; las velas sin etiqueta no cuentan."""
    btc = corta["BTCUSDT"].drop(corta["BTCUSDT"].index[[3000, 3001, 3500, 4200, 6000, 6001, 6002]])
    t = s12.tabla({"BTCUSDT": btc, "ETHUSDT": corta["ETHUSDT"]})
    assert t["dir"].iloc[:-1].isna().sum() == 7  # etiquetas sin calcular dentro de las ventanas
    esperado = _q_hat_a_mano(t["dir"].to_numpy())
    assert np.flatnonzero(~np.isnan(esperado))[0] == 201 and np.isnan(t["q_hat"].iloc[200])
    np.testing.assert_allclose(t["q_hat"].to_numpy(), esperado, rtol=0, atol=1e-12)


def test_entrenar_filas_completas_q_hat_y_calibracion_a_mano(monkeypatch, corta):
    """Ajuste, calibración y decisiones solo con filas que tienen TODAS las variables (también eth_r1 y eth_r5),
    etiqueta y q̂; bordes exactos del ajuste y la calibración; p = isotónica (`Calibrator`) recalculada aquí."""
    from tradingbot.research.calibration import Calibrator

    btc = corta["BTCUSDT"].drop(pd.DatetimeIndex(["2026-10-26 09:00", "2026-10-27 15:30"], tz="UTC"))
    eth = corta["ETHUSDT"].drop(pd.DatetimeIndex(["2026-10-22 10:00", "2026-10-25 12:00", "2026-10-26 08:00",
                                                  "2026-10-27 14:30"], tz="UTC"))
    tab = s12.tabla({"BTCUSDT": btc, "ETHUSDT": eth})
    cols = FEATURES + ["eth_r1", "eth_r5"]
    completas = tab[cols].notna().all(axis=1) & tab["dir"].notna()
    sin_q = pd.DatetimeIndex(["2026-10-26 18:00", "2026-10-27 03:17"], tz="UTC")
    assert completas[sin_q].all()
    tab.loc[sin_q, "q_hat"] = np.nan  # dos decisiones sin q̂
    vistos = []
    real = s12.fit_predict_proba

    def espia(name, X_fit, y_fit, X_list, seed=0, max_rows=0, features=None):
        modelo, (pc, pt) = real(name, X_fit, y_fit, X_list, seed=seed, max_rows=max_rows, features=features)
        vistos.append({"fit": X_fit.index, "cal": X_list[0].index, "pc": pc, "pt": pt})
        return modelo, [pc, pt]

    monkeypatch.setattr(s12, "fit_predict_proba", espia)
    d = s12.entrenar(tab, s12.load_config("config/research.toml"), s12.ENT_INICIO, s12.INICIO, s12.FIN,
                     log=lambda *_: None)
    esperadas = tab.index[(tab.index >= s12.INICIO) & (tab.index < s12.FIN) & completas & tab["q_hat"].notna()]
    assert d.index.equals(esperadas) and len(esperadas) < 2 * 1440 and d["dir"].notna().all()
    assert not d.index.isin(sin_q).any() and tab.loc[d.index, cols].notna().all().all()
    np.testing.assert_array_equal(d["q_hat"].to_numpy(), tab.loc[d.index, "q_hat"].to_numpy())
    sin_empate = completas & (tab["dir"] != 0)
    cal_ini = pd.Timestamp("2026-10-25", tz="UTC")
    dos = pd.Timedelta(minutes=2)  # la etiqueta de t se resuelve en t + 2 min
    for v in vistos:
        assert sin_empate[v["fit"]].all() and sin_empate[v["cal"]].all()
        assert v["fit"].min() == tab.index[(tab.index >= s12.ENT_INICIO) & sin_empate].min()
        assert v["fit"].max() == tab.index[(tab.index <= cal_ini - dos) & sin_empate].max()
        assert v["cal"].min() == tab.index[(tab.index >= cal_ini) & sin_empate].min()
        assert v["cal"].max() == tab.index[(tab.index <= s12.INICIO - dos) & sin_empate].max()
        assert v["cal"].max() >= s12.INICIO - pd.Timedelta(minutes=10)
    for v, col in zip(vistos, ("p_ref", "p_eth")):
        y_cal = (tab.loc[v["cal"], "dir"].to_numpy() == 1).astype(int)
        np.testing.assert_allclose(d[col].to_numpy(), Calibrator().fit(v["pc"], y_cal).transform(v["pt"]))


def test_c2_compara_ev_y_no_acierto():
    """Mismo acierto (6 de 10), pero la prueba opera además 2 empates: EV 1,1/12 < 1,1/10 → c2 no se cumple."""
    dirs = [1] * 6 + [-1] * 4 + [0] * 2
    r = s12.evaluar(_dec(dirs, np.r_[np.full(10, 0.6), [0.5, 0.5]], 0.6), C85, 0.02, n_boot=50)
    pol = r["politica_b"]
    assert pol["referencia"]["acierto"] == pytest.approx(0.6) and pol["eth"]["acierto"] == pytest.approx(0.6)
    assert pol["eth"]["ev"] == pytest.approx(1.1 / 12) and pol["referencia"]["ev"] == pytest.approx(1.1 / 10)
    assert not r["criterios"]["c2_ev_eth_no_menor"] and not r["pasa"]


def test_politica_de_la_prueba_con_margen_02_y_su_q_hat():
    """La política B del modelo con ETH usa el mismo margen (0,02, en el borde) y la misma q̂ que la referencia."""
    d = _dec([1, -1, -1], 0.5, [P_BORDE + 1e-9, P_BORDE - 1e-9, 1 - (P_BORDE + 1e-9)])
    pol = s12.evaluar(d, C85, 0.02, n_boot=50)["politica_b"]["eth"]
    assert (pol["operaciones"], pol["aciertos"]) == (2, 2)
    # p = 0,6 con q̂ = 0,85: EV estimado 0,15·0,11 = 0,0165 < 0,02 → no opera
    assert s12.evaluar(_dec([1, 1], 0.5, 0.6, q=0.85), C85, 0.02, n_boot=50)["politica_b"]["eth"]["operaciones"] == 0


def _oa(pol):
    return pol["operaciones"], pol["aciertos"]


def test_informativos_de_cada_modelo_a_mano():
    """Cada cifra informativa (nota, punto 7) sale del modelo y del tipo de día que nombra; datos distintos para los
    dos modelos y para los dos tipos de día, calculados a mano."""
    t = pd.DatetimeIndex(["2026-11-06 10:00", "2026-11-07 10:00", "2026-11-08 10:00", "2026-11-09 10:00",
                          "2026-11-10 10:00"], tz="UTC")  # viernes, sábado, domingo, lunes, martes
    d = pd.DataFrame({"dir": [1.0, 1, -1, -1, 1], "q_hat": 0.0, "p_ref": [0.7, 0.7, 0.3, 0.5, 0.3],
                      "p_eth": [0.3, 0.5, 0.3, 0.3, 0.8], "dir10": [1.0, np.nan, 1, -1, -1]}, index=t)
    info = s12.evaluar(d, C85, 0.02, n_boot=50)["informativo"]
    tipo, c = info["por_tipo_de_dia"], info["clic_10s"]
    assert _oa(tipo["entre_semana"]["referencia"]) == (2, 1) and _oa(tipo["fin_de_semana"]["referencia"]) == (2, 2)
    assert _oa(tipo["entre_semana"]["eth"]) == (3, 2) and _oa(tipo["fin_de_semana"]["eth"]) == (1, 1)
    assert c["decisiones_con_precio"] == 4 and _oa(c["referencia"]) == (3, 2) and _oa(c["eth"]) == (4, 1)
    # p = 0,5 cuenta como «sube» (nota, punto 7c): referencia 3 de 5, ETH 4 de 5
    assert info["acierto_todas_sin_empate"] == pytest.approx({"referencia": 0.6, "eth": 0.8})
    ll_r = -(3 * np.log(0.7) + np.log(0.5) + np.log(0.3)) / 5
    ll_e = -(np.log(0.3) + np.log(0.5) + 2 * np.log(0.7) + np.log(0.8)) / 5
    assert info["logloss"] == pytest.approx({"referencia": ll_r, "eth": ll_e})


def _seg_sube(desde, hasta, paso=0.004):
    """Velas de 1 s: el precio sube `paso` en la vela que abre en el segundo 9 de cada minuto (precio del segundo
    10). Así la salida del clic a +10 s (t + 130 s) queda exactamente `paso` por encima de su entrada (t + 70 s)."""
    g = pd.date_range(desde, hasta, freq="s", tz="UTC", inclusive="left")
    k = ((g - g[0]) // pd.Timedelta(seconds=1)).to_numpy()
    return pd.DataFrame({"c": 50_000 + paso * ((k - 9) // 60)}, index=g)


def test_clic_10s_con_el_tic_de_btc(tmp_path, corta):
    """+10 s con medio tic de BTC (0,005): una subida de 0,004 cuenta como «sube», nunca como empate."""
    sec = _seg_sube(s12.INICIO, s12.FIN + pd.Timedelta(minutes=5))
    rep = s12.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: corta, cargar_seg=lambda: sec, n_boot=50,
                  log=lambda *_: None)
    c = rep["H12"]["informativo"]["clic_10s"]
    assert c["decisiones_con_precio"] == rep["H12"]["decisiones"] == 2 * 1440
    for k in ("referencia", "eth"):
        assert c[k]["operaciones"] > 0 and c[k]["sin_empate"] == c[k]["operaciones"]


def test_un_fallo_del_codigo_no_se_vuelve_espera(monkeypatch):
    """Solo «aún no publicado», la red y el zip corrupto esperan (3); un error de programación sale a la vista."""
    monkeypatch.setattr(s12, "_archivo", _falla_en("2026-03", KeyError("o")))
    with pytest.raises(KeyError):
        s12.cargar_1m(DESPUES, session=object())
    monkeypatch.setattr(s12, "_archivo", _falla_en("2026-12", KeyError("c")))
    with pytest.raises(KeyError):
        s12.cargar_1s(session=object())


# ------------------------------------------------------------------ revisión del 2026-12-25 (registro de errores 74) -
# Un zip o un CSV dañado o cortado espera (3) como un fallo de red; esa espera lleva «::error::» y el tipo de error (la
# de «Binance aún no publica», no); el informe guarda las versiones (docs/01, notas comunes, 9).

CABECERA = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_q,ignore\n"


def _zip_deflate_danado() -> bytes:
    """Zip bien formado cuyo flujo deflate está dañado: el primer byte comprimido pasa a 0xFF, que declara un bloque de
    tipo 3 (reservado en el formato deflate). zlib responde siempre «invalid block type» (zlib.error, que no es
    BadZipFile): no depende del azar ni de la versión de zlib."""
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


def test_errores_de_descarga_son_los_de_red_mas_zip_y_csv_danados():
    assert s12.ERRORES_DESCARGA == s12.ERRORES_RED + (zlib.error, pd.errors.ParserError, pd.errors.EmptyDataError)
    assert zipfile.BadZipFile in s12.ERRORES_RED and zlib.error not in s12.ERRORES_RED  # 15conf y H16a lo importan


def test_zip_con_flujo_deflate_danado_espera_con_error_visible(tmp_path, monkeypatch):
    malo = _zip_deflate_danado()
    with zipfile.ZipFile(io.BytesIO(malo)) as z:  # la prueba sirve: zlib.error, no BadZipFile
        with pytest.raises(zlib.error):
            z.read("x.csv")
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: malo)
    with pytest.raises(SinEvaluar) as e:
        s12.cargar_1m(DESPUES, cache=tmp_path, session=object())
    causa = e.value.__cause__  # el zip dañado, con su dirección; debajo, el error de zlib
    assert e.value.code == 3 and isinstance(causa, zipfile.BadZipFile) and isinstance(causa.__cause__, zlib.error)
    assert str(e.value).startswith(f"::error::Estudio 12: falló la descarga de BTCUSDT 1m 2025-09 (BadZipFile: "
                                   f"{causa}); ")
    with pytest.raises(SinEvaluar) as e:
        s12.cargar_1s(cache=tmp_path, session=object())
    causa = e.value.__cause__  # el zip dañado, con su dirección; debajo, el error de zlib
    assert e.value.code == 3 and isinstance(causa, zipfile.BadZipFile) and isinstance(causa.__cause__, zlib.error)
    assert str(e.value).startswith(f"::error::Estudio 12: falló la descarga de BTCUSDT 1s 2026-11 (BadZipFile: "
                                   f"{causa}); ")
    assert not list(tmp_path.rglob("*.parquet"))  # nada queda en la caché


@pytest.mark.parametrize("intervalo", ["1m", "1s"])
@pytest.mark.parametrize("raw,tipo,texto", [
    (_zip(""), pd.errors.EmptyDataError, "está vacío"),
    (_zip("\n\n"), pd.errors.EmptyDataError, "está vacío"),
    (_zip(CABECERA), pd.errors.EmptyDataError, "no trae ninguna vela"),  # solo la cabecera
    (_zip_sin_archivos(), zipfile.BadZipFile, "no trae ningún archivo"),
    # «ilegible»: sin fijar el error de pandas, que cambia con su versión (GitHub usa otra que el PC)
    (_zip('1,"2\n3'), pd.errors.ParserError, "el CSV dentro del zip es ilegible ("),  # comillas sin cerrar
    # revisión final del 2026-12-25: un CSV ilegible o con una fila incompleta tampoco pasa como datos
    (_zip(b"\x80\x81\xff\xfe" * 10), pd.errors.ParserError, "el CSV dentro del zip es ilegible ("),
    (_zip("1793491200000000,1,2,0.5,100,3,1793491200999999,0,2,1,0,0\nabc,1,2,0.5,101,3,1,0,2,1,0,0\n"),
     pd.errors.ParserError, "el CSV dentro del zip es ilegible ("),
    (_zip("1793491200000000,1,2,0.5,100,3,1793491200999999,0,2,1,0,0\n1793491201000000,1,2"),
     pd.errors.ParserError, "tiene filas incompletas"),
])
def test_archivo_vacio_o_basura_es_archivo_cortado_y_no_se_guarda(tmp_path, monkeypatch, intervalo, raw, tipo, texto):
    """Antes, el CSV vacío daba IndexError y el zip sin archivos también: un error (1) en vez de la espera (3); un CSV
    ilegible daba ValueError (1) y una fila incompleta se guardaba con huecos (`data.binance.velas_del_zip`)."""
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: raw)
    with pytest.raises(tipo) as e:
        s12._archivo(None, "BTCUSDT", intervalo, "2026-11", tmp_path)
    assert isinstance(e.value, s12.ERRORES_DESCARGA) and texto in str(e.value)
    # todos dicen qué archivo y por qué
    assert str(e.value).startswith(f"https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/{intervalo}/")
    assert str(e.value).endswith("(archivo cortado)")
    assert not list(tmp_path.rglob("*.parquet"))


@pytest.mark.parametrize("raw", [_zip(""), _zip(CABECERA), _zip_sin_archivos(), _zip('1,"2\n3')],
                         ids=["vacio", "solo_cabecera", "zip_sin_archivos", "basura"])
def test_csv_vacio_o_basura_espera_con_error_visible(tmp_path, monkeypatch, raw):
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: raw)
    for cargar, que in ((lambda: s12.cargar_1m(DESPUES, cache=tmp_path, session=object()), "BTCUSDT 1m 2025-09"),
                        (lambda: s12.cargar_1s(cache=tmp_path, session=object()), "BTCUSDT 1s 2026-11")):
        with pytest.raises(SinEvaluar) as e:
            cargar()
        causa = e.value.__cause__
        assert e.value.code == 3 and isinstance(causa, (pd.errors.EmptyDataError, pd.errors.ParserError,
                                                        zipfile.BadZipFile))
        assert str(e.value) == (f"::error::Estudio 12: falló la descarga de {que} ({type(causa).__name__}: {causa}); "
                                "no se evaluó nada, la cola lo repite.")


@pytest.mark.parametrize("exc", [RuntimeError("HTTP 503"), ConnectionError("caída"), OSError("disco"),
                                 zipfile.BadZipFile("corto"), zlib.error("flujo"), pd.errors.ParserError("basura"),
                                 pd.errors.EmptyDataError("vacío")])
def test_espera_por_fallo_de_descarga_lleva_error_visible_y_el_tipo(monkeypatch, exc):
    monkeypatch.setattr(s12, "_archivo", _falla_en("2026-03", exc))
    with pytest.raises(SinEvaluar) as e:
        s12.cargar_1m(DESPUES, session=object())
    assert e.value.code == 3 and str(e.value) == (f"::error::Estudio 12: falló la descarga de BTCUSDT 1m 2026-03 "
                                                  f"({type(exc).__name__}: {exc}); no se evaluó nada, la cola lo "
                                                  "repite.")
    monkeypatch.setattr(s12, "_archivo", _falla_en("2026-12", exc))
    with pytest.raises(SinEvaluar) as e:
        s12.cargar_1s(session=object())
    assert e.value.code == 3 and str(e.value) == (f"::error::Estudio 12: falló la descarga de BTCUSDT 1s 2026-12 "
                                                  f"({type(exc).__name__}: {exc}); no se evaluó nada, la cola lo "
                                                  "repite.")


def test_espera_de_aun_no_publica_sin_error_visible(monkeypatch):
    """La espera normal (Binance aún no publica el archivo: 404) no es un fallo: va sin «::error::»."""
    monkeypatch.setattr(s12, "_archivo", _falla_en("2027-01-18", NotFound("404")))
    with pytest.raises(SinEvaluar) as e:
        s12.cargar_1m(pd.Timestamp("2027-02-01 23:59", tz="UTC"), session=object())
    assert e.value.code == 3 and str(e.value).startswith("Estudio 12: Binance aún no publica BTCUSDT 1m 2027-01-18")


def test_cli_con_zip_danado_sale_con_3_y_anota_el_error_al_inicio_de_la_linea(tmp_path, monkeypatch, capsys):
    """Como la cola: `tbot research study12` sale con 3 (se repite) y la línea empieza con «::error::» (GitHub la
    muestra como anotación de error)."""
    monkeypatch.setattr(s12, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s12, "ahora", lambda: DESPUES)
    monkeypatch.setattr(s12.cargar_1m, "__defaults__", (tmp_path / "cache", None))
    malo = _zip_deflate_danado()
    monkeypatch.setattr(s12, "get_bytes", lambda _s, url, timeout=30: malo)
    assert cli.main(["research", "study12"]) == 3 and not (tmp_path / "c.json").exists()
    assert capsys.readouterr().out.startswith(
        "::error::Estudio 12: falló la descarga de BTCUSDT 1m 2025-09 (BadZipFile: https://data.binance.vision/data/"
        "spot/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-2025-09.zip: el zip está dañado (error: ")


def test_informe_guarda_las_versiones_de_python_y_de_las_librerias(tmp_path, monkeypatch):
    """12 entrena su modelo al evaluar: sin las versiones, la cifra no se podría repetir (registro de errores 74)."""
    from tradingbot.research.experiment import versiones

    monkeypatch.setattr(s12, "tabla", lambda m1: m1)
    monkeypatch.setattr(s12, "entrenar", lambda t, cfg, *a, **k: _dec([1, -1, 1], 0.7, 0.7))
    rep = s12.run(tmp_path / "c.json", hoy=DESPUES, cargar=lambda hoy: {}, cargar_seg=lambda: None, n_boot=50,
                  log=lambda *_: None)
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert rep["versiones"] == guardado["versiones"] == versiones()
    assert list(guardado["versiones"]) == ["python", "numpy", "pandas", "scipy", "scikit-learn", "pyarrow"]
