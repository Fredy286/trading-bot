"""Estudio 48: racha reciente sin mirar el futuro, bootstrap de la diferencia y ejecución con datos sintéticos.

Las pruebas de «constantes y bordes» (revisión del 2026-12-08, hallazgo B-2) fijan los valores del pre-registro (docs/01,
commit 10677d7) que también usa el Estudio 49: α = 0,025 unilateral, semilla 12345, últimas 500, 7 días con ≥ 50,
bloques por semana ISO y «se opera si la racha ≥ equilibrio» (la igualdad cuenta).
"""

import inspect
import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import study48
from tradingbot.research.contracts import BinaryContract


def _trades(n, start="2024-01-01"):
    t = pd.date_range(start, periods=n, freq="min", tz="UTC")
    return t, t + pd.Timedelta(minutes=2)


def test_streak_uses_only_resolved_trades(monkeypatch):
    monkeypatch.setattr(study48, "N_LAST", 3)
    monkeypatch.setattr(study48, "MIN_DAYS_N", 2)
    t, le = _trades(8)
    res = np.array([1, 1, -1, 0, 1, -1, -1, 1], float)
    a, b = study48.streak_rates(t, le, res)
    # En t[i] están resueltas las operaciones con label_end ≤ t[i], es decir, las de índice ≤ i − 2 (sin empates).
    # En t[i] están resueltas las de índice ≤ i − 2. En t[3] solo hay 2 → sin definir.
    assert np.isnan(a[:4]).all()
    assert np.isclose(a[4], 2 / 3)  # resueltas 0, 1, 2 → [1, 1, −1]
    # t[7]: resueltas 0..5 sin el empate (índice 3) → últimas 3 decididas = [−1, 1, −1] → 1/3
    assert np.isclose(a[7], 1 / 3)
    # 7 días: todas las resueltas. t[7]: 0..5 sin empate → [1,1,−1,1,−1] → 3/5
    assert np.isclose(b[7], 3 / 5)


def test_streak_ignores_future_outcomes():
    t, le = _trades(700)
    rng = np.random.default_rng(0)
    res = rng.choice([-1.0, 1.0], len(t))
    a1, b1 = study48.streak_rates(t, le, res)
    res2 = res.copy()
    res2[600:] = 1.0  # cambiar el futuro no puede cambiar la racha del pasado
    a2, b2 = study48.streak_rates(t, le, res2)
    assert np.allclose(a1[:602], a2[:602], equal_nan=True)
    assert np.allclose(b1[:602], b2[:602], equal_nan=True)
    assert not np.allclose(a1[603:], a2[603:], equal_nan=True)


def test_diff_bootstrap_detects_and_rejects():
    rng = np.random.default_rng(3)
    n = 20000
    weeks = np.repeat(np.arange(40), n // 40)
    taken = rng.random(n) < 0.5
    res = np.where(rng.random(n) < np.where(taken, 0.6, 0.5), 1.0, -1.0)
    d = study48.diff_bootstrap(res, taken, weeks, 300)
    assert d["lo"] > 0.05 and abs(d["diferencia"] - 0.1) < 0.03
    res0 = np.where(rng.random(n) < 0.55, 1.0, -1.0)
    d0 = study48.diff_bootstrap(res0, taken, weeks, 300)
    assert d0["lo"] < 0 < d0["hi"]


def test_run_end_to_end_on_synthetic_bars(tmp_path, monkeypatch):
    rng = np.random.default_rng(1)
    idx = pd.date_range("2024-01-01", "2024-04-01", freq="min", tz="UTC", inclusive="left")
    c = 40000 * np.exp(np.cumsum(rng.normal(0, 4e-4, len(idx))))
    o = np.r_[c[0], c[:-1]]
    df = pd.DataFrame({"o": o, "h": np.maximum(o, c) * 1.0002, "l": np.minimum(o, c) * 0.9998, "c": c,
                       "volume": rng.uniform(1, 5, len(idx)), "trades": 100.0, "taker_buy_base": 1.0},
                      index=pd.DatetimeIndex(idx, name="time"))
    root = tmp_path / "raw"
    (root / "BTCUSDT" / "spot").mkdir(parents=True)
    df.to_parquet(root / "BTCUSDT" / "spot" / "2024.parquet")
    real = study48.load_config

    def small(path):
        cfg = real(path)
        cfg["study"] = {**cfg["study"], "train_months": 1, "step_months": 1, "max_fit_rows": 20000}
        cfg["contracts"] = {**cfg["contracts"], "binary_ev_margin": -1.0}  # que opere siempre (datos al azar)
        return cfg

    monkeypatch.setattr(study48, "load_config", small)
    monkeypatch.setattr(study48, "DATA_START", "2024-01-01")
    monkeypatch.setattr(study48, "DATA_END", "2024-04-01")
    monkeypatch.setattr(study48, "PERIODS", {"desarrollo": ("2024-02-01", "2024-03-01"),
                                             "verificacion": ("2024-03-01", "2024-04-01")})
    rep = study48.run(root, tmp_path / "out", n_boot=20, log=lambda *a: None, download=False)
    for h in ("H48a", "H48b"):
        assert set(rep["hipotesis"][h]["criterios"]) == {"dev_diferencia_ic", "dev_ev", "verif_acierto", "verif_ev",
                                                         "min_300"}
        dev = rep["hipotesis"][h]["desarrollo"]
        assert dev["muestra_comun"] == dev["tomadas"]["operaciones"] + dev["saltadas"]["operaciones"]
        assert dev["muestra_comun"] > 20000
    saved = json.loads((tmp_path / "out" / "resultado.json").read_text(encoding="utf-8"))
    assert saved["equilibrio"] == 1 / 1.85


# --- constantes y bordes del pre-registro (revisión del 2026-12-08, hallazgo B-2) ------------------------------------

def test_constantes_del_pre_registro():
    """Pre-registro del Estudio 48 (docs/01, 10677d7): Bonferroni α = 0,025 por hipótesis (límite inferior unilateral al
    97,5 %), H48a = últimas 500 resueltas, H48b = 7 días con al menos 50, mínimo 300 tomadas y 300 saltadas, y la
    semilla 12345 del bootstrap por semanas (la misma que fija el pre-registro del Estudio 49, que usa estas funciones)."""
    assert study48.ALPHA == 0.025
    assert (study48.N_LAST, study48.DAYS, study48.MIN_DAYS_N, study48.MIN_OPS) == (500, 7, 50, 300)
    assert inspect.signature(study48.diff_bootstrap).parameters["seed"].default == 12345


def _resueltas_al_minuto(n, start="2026-11-02"):
    """n operaciones, una por minuto; cada una se resuelve justo en la apertura de la siguiente (fin de etiqueta =
    t + 1 min), así que en la operación i están resueltas exactamente las i anteriores."""
    t = pd.date_range(start, periods=n, freq="min", tz="UTC")
    return t, t + pd.Timedelta(minutes=1)


def test_h48a_y_h48b_se_definen_justo_en_500_y_en_50_resueltas():
    """Con las constantes reales (sin tocarlas): H48a necesita 500 resueltas SIN empate (con 499 no hay racha) y es el
    acierto de esas 500 exactas; H48b necesita al menos 50 en los 7 días (con 49, NaN). Los empates no cuentan."""
    n = 503
    t, le = _resueltas_al_minuto(n)
    res = np.ones(n)
    res[:100] = -1.0  # las 100 primeras pierden
    res[200] = 0.0  # un empate: no suma a las 500
    a, b = study48.streak_rates(t, le, res)
    # H48a: en la 500 hay 500 resueltas, pero una es empate → 499 decididas → sin racha
    assert np.isnan(a[:501]).all()
    assert a[501] == 400 / 500  # 0..500 sin el empate: 100 pierden, 400 ganan
    assert a[502] == 401 / 500  # la ventana avanza una: 1..501 sin el empate
    # H48b (todo cae dentro de los 7 días): 49 resueltas → NaN; 50 → definida (las 50 primeras pierden)
    assert np.isnan(b[:50]).all() and b[50] == 0.0
    assert b[501] == 400 / 500 and b[502] == 401 / 501


def test_h48b_ventana_de_7_dias_exactos_y_resuelta_en_t():
    """H48b cuenta las resueltas con fin de etiqueta en (t − 7 días, t]: la que termina JUSTO en t − 7 días ya no
    cuenta; las que terminan entre 6 y 7 días antes sí; la que termina justo en t ya está resuelta («fin de etiqueta ≤
    apertura de t»). Aquí son 10 + 40 = 50 justas: cualquier corrimiento del borde cambia el conteo o el acierto."""
    T = pd.Timestamp("2026-11-20 12:00", tz="UTC")
    borde = T - pd.Timedelta(days=7)
    le = pd.DatetimeIndex([borde]  # gana, pero no cuenta
                          + [borde + pd.Timedelta(hours=1 + j) for j in range(10)]  # entre 6 y 7 días antes: pierden
                          + [T - pd.Timedelta(minutes=39 - j) for j in range(40)]  # la última termina justo en T
                          + [T + pd.Timedelta(minutes=2)])  # la operación que se decide en T
    times = le - pd.Timedelta(minutes=2)
    res = np.r_[1.0, -np.ones(10), np.ones(40), 1.0]
    _, b = study48.streak_rates(times, le, res)
    assert times[-1] == T and b[-1] == 40 / 50
    _, b_sin_borde = study48.streak_rates(times[1:], le[1:], res[1:])  # sin la del borde da lo mismo: no contaba
    assert b_sin_borde[-1] == 40 / 50
    _, b_menos = study48.streak_rates(times.delete(11), le.delete(11), np.delete(res, 11))  # 49 en la ventana
    assert np.isnan(b_menos[-1])


def _diferencia_independiente(res, taken, semanas, n_boot, seed=12345):
    """El bootstrap del pre-registro escrito aparte: (D, D*) con D = acierto(tomadas) − acierto(saltadas) sin empates y
    D* al remuestrear semanas COMPLETAS con reemplazo (np.random.default_rng(semilla), k índices por remuestreo, las
    semanas numeradas por orden de aparición), contando enteros por semana."""
    orden = list(dict.fromkeys(semanas))
    pos = {w: i for i, w in enumerate(orden)}
    c = np.zeros((len(orden), 4), dtype=np.int64)  # por semana: ganadas tomadas, tomadas, ganadas saltadas, saltadas
    for r, tk, w in zip(res, taken, semanas):
        if r != 0:
            c[pos[w]] += [r > 0 and tk, tk, r > 0 and not tk, not tk]
    def dif(s):
        return s[..., 0] / np.maximum(s[..., 1], 1) - s[..., 2] / np.maximum(s[..., 3], 1)
    idx = np.random.default_rng(seed).integers(0, len(orden), size=(n_boot, len(orden)))
    return float(dif(c.sum(axis=0))), dif(c[idx].sum(axis=1))


def _datos_semanas(seed=7, por_dia=24):
    """Operaciones sintéticas del 2026-09-07 al 2027-01-17 (19 semanas ISO, con la 2026-W53 a caballo entre dos años;
    con pocas semanas el bootstrap es tan discreto que dos semillas pueden dar el mismo cuantil), ~5 % de empates y
    tomadas un poco mejores que las saltadas."""
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-09-07", "2027-01-18", freq=f"{24 * 60 // por_dia}min", tz="UTC", inclusive="left")
    taken = rng.random(len(t)) < 0.7
    res = np.where(rng.random(len(t)) < np.where(taken, 0.57, 0.53), 1.0, -1.0)
    res[rng.random(len(t)) < 0.05] = 0.0
    return t, taken, res


def test_diff_bootstrap_es_el_del_pre_registro():
    """diff_bootstrap = la cuenta del pre-registro: semanas completas, semilla 12345, sin empates (ni en aciertos ni en
    conteos) y límites en los cuantiles α = 0,025 y 1 − α (unilateral al 97,5 %)."""
    t, taken, res = _datos_semanas()
    semanas = np.asarray(t.strftime("%G-%V"))
    d, boots = _diferencia_independiente(res, taken, semanas, 2000)
    out = study48.diff_bootstrap(res, taken, semanas, 2000)  # semilla por defecto
    assert out["diferencia"] == pytest.approx(d, abs=1e-12)
    assert out["lo"] == pytest.approx(float(np.quantile(boots, 0.025)), abs=1e-12)
    assert out["hi"] == pytest.approx(float(np.quantile(boots, 0.975)), abs=1e-12)
    # la prueba distingue: el cuantil 5 % y otra semilla dan otro límite inferior
    assert abs(float(np.quantile(boots, 0.05)) - out["lo"]) > 1e-4
    otra = _diferencia_independiente(res, taken, semanas, 2000, seed=1)[1]
    assert abs(float(np.quantile(otra, 0.025)) - out["lo"]) > 1e-6


def test_evaluate_filter_umbral_igual_al_equilibrio_y_semanas_iso():
    """evaluate_filter: se opera si la racha es ≥ equilibrio (la IGUALDAD se toma; un pelo por debajo, no), las de racha
    indefinida (NaN) quedan fuera de la muestra común, y el bootstrap de la diferencia remuestrea semanas ISO
    (%G-%V): la semana 2026-W53 va del lunes 2026-12-28 al domingo 2027-01-03, a caballo entre dos años, y es UN bloque
    (ni días UTC ni semanas partidas por el cambio de año)."""
    t, _, res = _datos_semanas(seed=11)
    be = 1 / 1.85
    i = np.arange(len(t))
    rate = np.select([i % 5 == 0, i % 5 == 1, i % 5 == 2, i % 5 == 3],
                     [be, np.nextafter(be, 0), np.nan, 0.60], default=0.50)
    e = study48.evaluate_filter(res, t, rate, be, 0.85, 300)
    comun = i % 5 != 2
    tomar = (i % 5 == 0) | (i % 5 == 3)
    assert e["muestra_comun"] == comun.sum()
    assert e["tomadas"]["operaciones"] == tomar.sum() and e["saltadas"]["operaciones"] == (comun & ~tomar).sum()
    iso = t.isocalendar()
    semanas = np.asarray([f"{y}-{w:02d}" for y, w in zip(iso["year"], iso["week"])])
    assert set(semanas[(t >= "2026-12-28") & (t < "2027-01-04")]) == {"2026-53"}
    d, boots = _diferencia_independiente(res[comun], tomar[comun], semanas[comun], 300)
    dif = e["diferencia_acierto"]
    assert dif["diferencia"] == pytest.approx(d, abs=1e-12)
    assert (dif["lo"], dif["hi"]) == pytest.approx((float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))),
                                                   abs=1e-12)
    # informativo del pre-registro: acierto por trimestre (sin empates) de las tomadas y de las saltadas
    trimestre = np.asarray([f"{y}Q{q}" for y, q in zip(t.year, t.quarter)])
    for clave, grupo in (("trimestres_tomadas", comun & tomar), ("trimestres_saltadas", comun & ~tomar)):
        assert set(e[clave]) == {"2026Q3", "2026Q4", "2027Q1"}
        for q, v in e[clave].items():
            sel = grupo & (res != 0) & (trimestre == q)
            assert v["operaciones"] == sel.sum() and v["acierto"] == pytest.approx((res[sel] > 0).mean())


def _semanas(ganadas_y_decididas, empates=3, inicio="2026-11-02"):
    """Operaciones por semana ISO (lunes `inicio` + 7·i días), cada 90 min: `ganadas` ganan, el resto de las
    `decididas` pierde y además hay `empates` empates (que no cuentan)."""
    times, res = [], []
    for i, (ganadas, decididas) in enumerate(ganadas_y_decididas):
        lunes = pd.Timestamp(inicio, tz="UTC") + pd.Timedelta(days=7 * i)
        times += [lunes + pd.Timedelta(minutes=90 * j) for j in range(decididas + empates)]
        res += [1.0] * ganadas + [-1.0] * (decididas - ganadas) + [0.0] * empates
    return pd.DatetimeIndex(times), np.asarray(res)


def test_persistencia_semanas_de_100_decididas_y_correlacion_con_la_siguiente():
    """Informativo del pre-registro (persistencia): acierto por semana ISO solo en semanas con al menos 100 operaciones
    SIN empate (100 justas valen, 99 no; los empates no cuentan), su mínimo y su máximo, y la correlación de cada
    semana con la siguiente, que solo se da con más de 3 semanas."""
    x = [0.50, 0.60, 0.55, 0.70, 0.45]
    t, res = _semanas([(50, 100), (60, 100), (55, 100), (70, 100), (45, 100), (99, 99)])
    p = study48.persistence(res, t)
    assert p["semanas"] == 5
    assert p["acierto_semanal_min_max"] == pytest.approx([0.45, 0.70])
    assert p["correlacion_semana_siguiente"] == pytest.approx(float(np.corrcoef(x[:-1], x[1:])[0, 1]))
    t3, res3 = _semanas([(50, 100), (60, 100), (55, 100)])
    p3 = study48.persistence(res3, t3)
    assert p3["semanas"] == 3 and p3["correlacion_semana_siguiente"] is None


def test_criterios_estrictos_y_minimo_300():
    """Criterios del pre-registro, todos estrictos: límite inferior > 0 (0 no basta), EV filtrado > EV base, acierto de
    tomadas > saltadas en verificación; y ≥ 300 tomadas y ≥ 300 saltadas en cada periodo (300 justas valen)."""
    def per(lo=1e-9, ev_t=0.05, ev_b=0.04, acc_t=0.57, acc_s=0.53, nt=300, ns=300):
        return {"diferencia_acierto": {"diferencia": 0.03, "lo": lo, "hi": 0.06},
                "base": {"operaciones": nt + ns, "ev": ev_b},
                "tomadas": {"operaciones": nt, "acierto": acc_t, "ev": ev_t},
                "saltadas": {"operaciones": ns, "acierto": acc_s, "ev": -0.01}}
    assert all(study48._criteria(per(), per()).values())
    assert study48._criteria(per(lo=0.0), per())["dev_diferencia_ic"] is False
    assert study48._criteria(per(ev_t=0.04), per())["dev_ev"] is False
    assert study48._criteria(per(), per(acc_t=0.53))["verif_acierto"] is False
    assert study48._criteria(per(), per(ev_t=0.04))["verif_ev"] is False
    assert study48._criteria(per(nt=299), per())["min_300"] is False
    assert study48._criteria(per(), per(ns=299))["min_300"] is False


# --- auditoría de mutaciones (2026-12-08): bordes que las pruebas anteriores dejaban pasar ----------------------------

def test_persistencia_por_semana_iso_a_caballo_entre_dos_anos():
    """La ventana del Estudio 49 cruza el cambio de año, y la persistencia (informativo de los pre-registros 48 y 49) va
    por semana ISO: la 2026-W53 va del lunes 2026-12-28 al domingo 2027-01-03 y es UNA semana. Con el año de calendario
    («%Y») se partiría en «2026-53» (64 decididas) y «2027-53» (46), las dos quedarían fuera por tener menos de 100 y
    el orden de las semanas saldría mal. Aquí, 5 semanas seguidas de 110 decididas desde el lunes 2026-12-14."""
    semanas = [(55, 110), (66, 110), (60, 110), (77, 110), (50, 110)]
    t, res = _semanas(semanas, empates=0, inicio="2026-12-14")
    w53 = (t >= pd.Timestamp("2026-12-28", tz="UTC")) & (t < pd.Timestamp("2027-01-04", tz="UTC"))
    assert w53.sum() == 110 and (t[w53] < pd.Timestamp("2027-01-01", tz="UTC")).sum() == 64  # la semana cruza el año
    p = study48.persistence(res, t)
    x = [g / n for g, n in semanas]
    assert p["semanas"] == 5
    assert p["acierto_semanal_min_max"] == pytest.approx([min(x), max(x)])
    assert p["correlacion_semana_siguiente"] == pytest.approx(float(np.corrcoef(x[:-1], x[1:])[0, 1]))


def test_h48b_cuenta_los_7_dias_antes_de_la_decision_no_desde_su_fin_de_etiqueta():
    """H48b/H49b: las resueltas con fin de etiqueta en (t − 7 d, t], contadas desde la DECISIÓN t. En el Estudio 49 el
    fin de etiqueta de cada señal es su vela + 3 min; medir los 7 días desde ahí dejaría fuera las que terminan entre
    t − 7 d y t − 7 d + 3 min. Aquí la más vieja termina 1 min después de t − 7 d y es la que completa las 50."""
    T = pd.Timestamp("2026-11-20 12:00", tz="UTC")
    previas = [T - pd.Timedelta(days=7) + pd.Timedelta(minutes=1)] + [T - pd.Timedelta(hours=49 - j) for j in range(49)]
    le = pd.DatetimeIndex(previas + [T + pd.Timedelta(minutes=3)])
    times = le - pd.Timedelta(minutes=3)
    res = np.r_[-1.0, -np.ones(9), np.ones(40), 1.0]  # en la ventana: 10 pierden y 40 ganan
    _, b = study48.streak_rates(times, le, res)
    assert times[-1] == T and b[-1] == 40 / 50
    _, b_sin = study48.streak_rates(times[1:], le[1:], res[1:])  # sin la más vieja quedan 49: sin racha
    assert np.isnan(b_sin[-1])


def test_run_de_desarrollo_racha_por_fin_de_etiqueta_equilibrio_y_margen(tmp_path, monkeypatch):
    """La ejecución de desarrollo (pre-registro 10677d7) sin entrenar el GBM: `_predict` se sustituye por probabilidades
    fijas (0,60 / 0,70 / 0,55 en ciclo). Fija tres reglas del pre-registro que la prueba de extremo a extremo no mira:
    - la racha cuenta como resueltas las operaciones con fin de etiqueta (apertura + 2 min) ≤ apertura de t; pasarle la
      apertura en vez del fin de etiqueta usaría resultados que aún no se conocen;
    - política base «EV estimado ≥ margen»: con el margen igual al EV de p = 0,60 (sin empates), las de 0,60 entran;
    - el filtro usa el equilibrio 1/1,85 y el pago 0,85 de config/research.toml."""
    rng = np.random.default_rng(2)
    idx = pd.date_range("2024-01-01", "2024-01-05", freq="min", tz="UTC", inclusive="left")
    c = 40000 + np.cumsum(rng.choice([-1.0, 1.0], len(idx)) * rng.uniform(5, 20, len(idx)))  # nunca un empate
    o = np.r_[c[0], c[:-1]]
    df = pd.DataFrame({"o": o, "h": np.maximum(o, c) + 1, "l": np.minimum(o, c) - 1, "c": c,
                       "volume": rng.uniform(1, 5, len(idx)), "trades": 100.0, "taker_buy_base": 1.0},
                      index=pd.DatetimeIndex(idx, name="time"))
    root = tmp_path / "raw"
    (root / "BTCUSDT" / "spot").mkdir(parents=True)
    df.to_parquet(root / "BTCUSDT" / "spot" / "2024.parquet")
    margen = float(BinaryContract(0.85, "refund").ev(np.array([0.60]), np.array([0.0]))[0])
    real_cfg, real_racha, real_filtro = study48.load_config, study48.streak_rates, study48.evaluate_filter
    rachas, filtros = [], []

    def cfg(path):
        x = real_cfg(path)
        x["contracts"] = {**x["contracts"], "binary_ev_margin": margen}
        return x

    def predict(X, y, ok, idx, label_end, a, b, *_):
        p = np.full(len(idx), np.nan)
        m = (idx >= pd.Timestamp(a, tz="UTC")) & (idx < pd.Timestamp(b, tz="UTC"))
        p[m] = np.resize([0.60, 0.70, 0.55], m.sum())
        return p

    def espia_racha(times, label_end, res):
        rachas.append(set(label_end - times))
        return real_racha(times, label_end, res)

    def espia_filtro(res, times, rate, be, payout, n_boot):
        filtros.append((len(res), be, payout))
        return real_filtro(res, times, rate, be, payout, n_boot)

    monkeypatch.setattr(study48, "load_config", cfg)
    monkeypatch.setattr(study48, "_predict", predict)
    monkeypatch.setattr(study48, "streak_rates", espia_racha)
    monkeypatch.setattr(study48, "evaluate_filter", espia_filtro)
    monkeypatch.setattr(study48, "DATA_START", "2024-01-01")
    monkeypatch.setattr(study48, "DATA_END", "2024-01-05")
    monkeypatch.setattr(study48, "PERIODS", {"desarrollo": ("2024-01-02", "2024-01-03"),
                                             "verificacion": ("2024-01-03", "2024-01-04")})
    rep = study48.run(root, tmp_path / "out", n_boot=20, log=lambda *a: None, download=False)
    assert rachas == [{pd.Timedelta(minutes=2)}] * 2  # una llamada por periodo: fin de etiqueta = apertura + 2 min
    assert filtros == [(960, 1 / 1.85, 0.85)] * 4  # 1 440 velas por periodo: entran las de 0,60 y 0,70 (2 de cada 3)
    assert rep["equilibrio"] == 1 / 1.85
