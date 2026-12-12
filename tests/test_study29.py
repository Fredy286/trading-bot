"""Evaluador de la confirmación del Estudio 29 con datos sintéticos (nunca descarga ticks reales)."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.research import study28, study29 as s29
from tradingbot.research.sin_evaluar import SinEvaluar
from tradingbot.research.study22 import BE


def _no_cargar(*_a, **_k):
    raise AssertionError("no debía cargar datos")


def _fake_seconds(precios: dict, hasta: pd.Timestamp | None = None, falta: set = frozenset()):
    """`seconds(pair, ym)` sintético: segundos cada 10 s entre las 20:00 y las 00:15 UTC, y velas de 1 min."""

    def seconds(pair, ym):
        if (pair, ym) in falta:
            raise ValueError("HistData sin el mes")
        sec = precios[pair]
        ini = pd.Timestamp(ym + "-01", tz="UTC")
        fin = ini + pd.offsets.MonthBegin(1)
        s = sec[(sec.index >= ini) & (sec.index < fin)]
        if hasta is not None:
            s = s[s.index < hasta]
        g = s.resample("min")
        bars = pd.DataFrame({"o": g.first(), "h": g.max(), "l": g.min(), "c": g.last()}).dropna()
        return pd.DataFrame({"mid": s}), bars

    return seconds


def _serie(seed: int, revierte: bool) -> pd.Series:
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-10-01", "2027-02-01", freq="10s", tz="UTC")
    t = t[(t.hour >= 20) | ((t.hour == 0) & (t.minute < 15))]
    x = np.zeros(len(t))
    for i in range(1, len(t)):  # con «revierte», el precio vuelve con fuerza hacia 0 (reversión)
        x[i] = x[i - 1] * (0.6 if revierte else 1.0) + rng.normal(0, 1e-4)
    return pd.Series(1.1 + x, index=t)


def test_refuses_before_the_date_without_loading(tmp_path, monkeypatch):
    monkeypatch.setattr(study28, "seconds", _no_cargar)
    with pytest.raises(SystemExit) as e:
        s29.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"))
    assert e.value.code not in (0, 3)


def test_second_run_does_not_load_or_show(tmp_path, monkeypatch):
    f = tmp_path / "c.json"
    f.write_text("{}")
    monkeypatch.setattr(study28, "seconds", _no_cargar)
    vistos = []
    assert s29.run(salida=f, hoy=pd.Timestamp("2027-02-05", tz="UTC"), log=vistos.append) is None
    assert f.read_text() == "{}" and len(vistos) == 1 and "ya se evaluó" in vistos[0]


def _filas(n_a, gana_a, n_b, gana_b, n_c, gana_c, call_put_igual=True):
    """Filas hechas a mano: n_b de las de H29a a las 22 UTC; el resto a las 21 UTC."""
    out = []
    dias = pd.date_range("2026-10-26", "2027-01-18", freq="D", tz="UTC")

    def add(h, n, gana, hora):
        for i in range(n):
            t = dias[i % len(dias)] + pd.Timedelta(hours=hora, minutes=(i // len(dias)) * 3 % 60)
            d = 1.0 if (i % 2 or not call_put_igual) else -1.0
            out.append({"t": t, "h": h, "dir": d, "res": d if i < gana else -d, "par": "EURGBP"})

    add("H29a", n_b, gana_b, 22)
    add("H29a", n_a - n_b, gana_a - gana_b, 21)
    add("H29c", n_c, gana_c, 23)
    return pd.DataFrame(out).set_index("t")


def test_h29b_is_the_22_utc_subset_and_holm_over_three():
    filas = _filas(1000, 600, 300, 200, 300, 180)
    rep = s29.evaluar(filas)
    h = rep["hipotesis"]
    assert h["H29a"]["operaciones"] == 1000 and h["H29b"]["operaciones"] == 300 and h["H29c"]["operaciones"] == 300
    from tradingbot.research.metrics import binom_pvalue_greater, holm
    ps = [binom_pvalue_greater(600, 1000, BE), binom_pvalue_greater(200, 300, BE), binom_pvalue_greater(180, 300, BE)]
    assert [h[k]["p_holm"] for k in ("H29a", "H29b", "H29c")] == pytest.approx(holm(ps))
    assert h["H29a"]["pasa"] and h["H29b"]["pasa"]


def test_minimum_operations_at_the_border():
    rep = s29.evaluar(_filas(1000, 650, 199, 150, 200, 150))
    assert not rep["hipotesis"]["H29b"]["criterios"]["min_200"]
    assert rep["hipotesis"]["H29c"]["criterios"]["min_200"] and rep["hipotesis"]["H29c"]["pasa"]
    rep = s29.evaluar(_filas(499, 400, 200, 150, 200, 150))
    assert not rep["hipotesis"]["H29a"]["criterios"]["min_500"] and not rep["hipotesis"]["H29a"]["pasa"]


def test_holm_can_fail_one_that_passes_alone():
    # p de H29c sin ajustar entre 0,05/3 y 0,05: pasaría sola, no con Holm (las otras dos no son mejores).
    from tradingbot.research.metrics import binom_pvalue_greater
    k = next(k for k in range(110, 160) if 0.025 < binom_pvalue_greater(k, 200, BE) < 0.05)
    rep = s29.evaluar(_filas(1000, 545, 200, 110, 200, k))
    c = rep["hipotesis"]["H29c"]
    assert c["p"] < 0.05 and c["p_holm"] >= 0.05 and not c["criterios"]["holm"] and not c["pasa"]


def test_coin_flip_and_asymmetry_fail():
    rep = s29.evaluar(_filas(1000, 500, 300, 150, 300, 150))
    assert not any(x["pasa"] for x in rep["hipotesis"].values())
    rep = s29.evaluar(_filas(1000, 700, 300, 210, 300, 210, call_put_igual=False))  # solo CALL: PUT = 0 %
    assert not rep["hipotesis"]["H29a"]["criterios"]["simetria_call_put"]


def test_ties_count_as_operations_but_not_in_hit_rate():
    filas = _filas(600, 400, 200, 150, 200, 150)
    filas.iloc[:50, filas.columns.get_loc("res")] = 0.0
    filas.iloc[50:60, filas.columns.get_loc("res")] = np.nan  # sin precio: no cuenta
    a = s29.evaluar(filas)["hipotesis"]["H29a"]
    assert a["operaciones"] == 590 and a["sin_empate"] == 540


def test_missing_january_waits_then_errors(tmp_path, monkeypatch):
    precios = {p: _serie(0, False).iloc[:10] for p in ("AUDCAD", "EURGBP")}
    monkeypatch.setattr(s29, "PAIRS", ("AUDCAD", "EURGBP"))
    monkeypatch.setattr(study28, "seconds", _fake_seconds(precios, falta={("EURGBP", "2027-01")}))
    monkeypatch.setattr(s29, "_cargar", lambda p: (pd.Series([1.0], index=[pd.Timestamp("2027-02-01", tz="UTC")]), None))
    with pytest.raises(SinEvaluar) as e:
        s29.comprobar_datos(pd.Timestamp("2027-02-02", tz="UTC"), work=tmp_path)
    assert e.value.code == 3 and "EURGBP" in str(e.value)
    with pytest.raises(SystemExit) as e:
        s29.comprobar_datos(pd.Timestamp("2027-03-01", tz="UTC"), work=tmp_path)
    assert e.value.code not in (0, 3)
    monkeypatch.setattr(study28, "seconds", _fake_seconds(precios, falta={("EURGBP", "2026-11")}))
    with pytest.raises(SystemExit) as e:
        s29.comprobar_datos(pd.Timestamp("2027-02-02", tz="UTC"), work=tmp_path)
    assert not isinstance(e.value, SinEvaluar) and e.value.code not in (0, 3)


def test_short_january_waits_and_deletes_the_partial_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(s29, "PAIRS", ("EURGBP",))
    monkeypatch.setattr(study28, "seconds", lambda p, ym: None)
    corto = pd.Series([1.0], index=[pd.Timestamp("2027-01-19 00:50", tz="UTC")])
    monkeypatch.setattr(s29, "_cargar", lambda p: (corto, None))
    for n in ("2027-01_seg.parquet", "2027-01_min.parquet", "2026-12_seg.parquet"):
        (tmp_path / "EURGBP").mkdir(exist_ok=True)
        (tmp_path / "EURGBP" / n).write_text("x")
    with pytest.raises(SinEvaluar):
        s29.comprobar_datos(pd.Timestamp("2027-02-02", tz="UTC"), work=tmp_path)
    assert sorted(f.name for f in (tmp_path / "EURGBP").iterdir()) == ["2026-12_seg.parquet"]
    completo = pd.Series([1.0], index=[s29.COBERTURA])
    monkeypatch.setattr(s29, "_cargar", lambda p: (completo, None))
    assert "EURGBP" in s29.comprobar_datos(pd.Timestamp("2027-02-02", tz="UTC"), work=tmp_path)


def test_rows_use_study28_unchanged_and_stay_inside_the_sample(monkeypatch):
    precios = {"EURGBP": _serie(1, True)}
    monkeypatch.setattr(study28, "seconds", _fake_seconds(precios))
    filas = s29.filas_par("EURGBP", log=lambda *_: None)
    assert filas.index.min() >= s29.INICIO and filas.index.max() < s29.FIN
    assert (filas.index.hour >= 21).all()
    ref = study28.pair_rows("EURGBP", s29.MESES, lambda *_: None)
    ref = ref[(ref["h"] == "H28a") & (ref.index >= s29.INICIO) & (ref.index < s29.FIN)]
    a = filas[filas["h"] == "H29a"]
    assert a.index.equals(ref.index) and np.array_equal(a["dir"], ref["dir"]) and np.allclose(a["res"], ref["res"],
                                                                                             equal_nan=True)
    c = filas[filas["h"] == "H29c"].index
    assert len(c) and (np.diff(c.as_unit("ns").asi8) >= 5 * 60 * 10**9).all()  # una a la vez con 5 min
    rep = s29.evaluar(filas)
    assert rep["hipotesis"]["H29a"]["acierto"] > 0.6  # el precio sintético revierte con fuerza


def test_cli_exit_codes(tmp_path, monkeypatch):
    monkeypatch.setattr(s29, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s29, "FIN", pd.Timestamp("2020-01-01", tz="UTC"))

    def falta(*_a, **_k):
        raise SinEvaluar("Estudio 29: datos incompletos de 1 pares (EURGBP)")

    monkeypatch.setattr(s29, "comprobar_datos", falta)
    assert cli.main(["research", "study29"]) == cli.NADA_EVALUADO == 3
    (tmp_path / "c.json").write_text(json.dumps({}))
    assert cli.main(["research", "study29"]) == 0


def test_h29c_matches_the_study31_recipe_by_hand(monkeypatch):
    """N = 30, K = 2,5 (desviación poblacional), una a la vez con 5 min, entrada a +10 s y salida a +310 s."""
    from tradingbot.research.study27 import price_at
    from tradingbot.research.study22 import _sma
    precios = {"EURGBP": _serie(2, True)}
    monkeypatch.setattr(study28, "seconds", _fake_seconds(precios))
    c = s29.filas_par("EURGBP", log=lambda *_: None)
    c = c[c["h"] == "H29c"]
    sec, bars = s29._cargar("EURGBP")
    bars = bars.reindex(pd.date_range(bars.index[0], bars.index[-1], freq="min", tz="UTC")).dropna()
    x = bars["c"].to_numpy()
    mid, sd = _sma(x, 30), pd.Series(x).rolling(30).std(ddof=0).to_numpy()
    d = np.where(x > mid + 2.5 * sd, -1.0, np.where(x < mid - 2.5 * sd, 1.0, np.nan))
    s = pd.Series(d, index=bars.index + pd.Timedelta(minutes=1)).dropna()
    s = s[(s.index.hour >= 21)]
    keep, busy = [], None
    for t in s.index:
        if busy is None or t >= busy:
            keep.append(t)
            busy = t + pd.Timedelta(minutes=5)
    s = s[keep]
    s = s[(s.index >= s29.INICIO) & (s.index < s29.FIN)]
    dif = price_at(sec, s.index + pd.Timedelta(seconds=310)) - price_at(sec, s.index + pd.Timedelta(seconds=10))
    res = np.where(np.isnan(dif), np.nan, np.sign(np.where(np.abs(dif) < 1e-9, 0.0, dif)))
    assert len(s) > 50 and c.index.equals(s.index)
    assert np.array_equal(c["dir"].to_numpy(), s.to_numpy()) and np.allclose(c["res"], res, equal_nan=True)


def _filas_lados(call_n, call_w, put_n, put_w, hora=21, h="H29a"):
    dias = pd.date_range("2026-10-26", "2027-01-18", freq="D", tz="UTC")
    out = []
    for lado, n, w in ((1.0, call_n, call_w), (-1.0, put_n, put_w)):
        for i in range(n):
            t = dias[i % len(dias)] + pd.Timedelta(hours=hora, minutes=(i // len(dias)) * 3 % 60 + (1 if lado < 0 else 0))
            out.append({"t": t, "h": h, "dir": lado, "res": lado if i < w else -lado, "par": "EURGBP"})
    return pd.DataFrame(out).set_index("t")


def test_symmetry_border():
    a = s29.evaluar(_filas_lados(1000, 600, 1000, 551))["hipotesis"]["H29a"]  # 60,0 % frente a 55,1 %: 4,9 pts
    assert a["criterios"]["simetria_call_put"]
    a = s29.evaluar(_filas_lados(1000, 600, 1000, 549))["hipotesis"]["H29a"]  # 5,1 pts
    assert not a["criterios"]["simetria_call_put"]


def test_wilson_border_not_just_hit_rate():
    from tradingbot.research.metrics import wilson
    n = 2000
    k_lo = next(k for k in range(1081, 1400) if wilson(k, n)[0] > BE)  # primera k con límite inferior > 54,05 %
    a = s29.evaluar(_filas_lados(n // 2, (k_lo - 1) // 2, n // 2, k_lo - 1 - (k_lo - 1) // 2))["hipotesis"]["H29a"]
    assert a["acierto"] > BE and not a["criterios"]["wilson95_mayor_equilibrio"]
    a = s29.evaluar(_filas_lados(n // 2, k_lo // 2, n // 2, k_lo - k_lo // 2))["hipotesis"]["H29a"]
    assert a["criterios"]["wilson95_mayor_equilibrio"]


def test_alpha_is_005_after_holm():
    from tradingbot.research.metrics import binom_pvalue_greater
    k = next(k for k in range(1000, 1300) if 0.012 < 3 * binom_pvalue_greater(k, 2000, BE) < 0.045)
    filas = pd.concat([_filas_lados(1000, k // 2, 1000, k - k // 2),
                       _filas_lados(150, 75, 150, 75, hora=23, h="H29c")])
    a = s29.evaluar(filas)["hipotesis"]["H29a"]
    assert 0.01 < a["p_holm"] < 0.05 and a["criterios"]["holm"]


def test_h29b_excludes_23_utc():
    filas = pd.concat([_filas_lados(150, 100, 150, 100, hora=22), _filas_lados(150, 0, 150, 0, hora=23)])
    b = s29.evaluar(filas)["hipotesis"]["H29b"]
    assert b["operaciones"] == 300 and b["acierto"] == pytest.approx(200 / 300)


# --- verificación independiente del 2026-12-12 (sesión local; registro de errores 68): huecos de estas pruebas -------
# Sin errores en el código: una corrida sintética completa da CONFIRMA y los códigos 0 y 0. Pero estas pruebas no
# fallaban si se quitaba la puerta (el «except» amplio de comprobar_datos se tragaba el AssertionError de _no_cargar),
# si cambiaban las constantes de la muestra, la cobertura o la salida, si la cobertura miraba el mínimo y no el máximo,
# si desaparecía el error tras el plazo con enero corto, o si fallaba el camino completo (veredicto, archivo, pares).

def test_constantes_del_pre_registro_y_de_la_nota():
    """Valores de la nota del 2026-12-10, escritos a mano (no tomados del módulo)."""
    assert s29.INICIO == pd.Timestamp("2026-10-26", tz="UTC") and s29.FIN == pd.Timestamp("2027-01-19", tz="UTC")
    assert s29.MESES == ("2026-10", "2026-11", "2026-12", "2027-01")
    assert s29.COBERTURA == pd.Timestamp("2027-01-19 01:00", tz="UTC")
    assert s29.PLAZO_ENERO == pd.Timestamp("2027-03-01", tz="UTC")
    assert s29.L == 10 and s29.ALFA == 0.05 and s29.MIN_OPS == {"H29a": 500, "H29b": 200, "H29c": 200}
    assert s29.SALIDA.as_posix() == "results/estudio29/confirmacion.json" and len(s29.PAIRS) == 24


def test_la_puerta_va_antes_de_descargar_o_comprobar_nada(tmp_path, monkeypatch):
    """Antes del 2027-01-19 sale con ERROR (no «todavía no») sin llamar a la descarga ni a comprobar_datos."""
    llamadas = []
    monkeypatch.setattr(study28, "seconds", lambda *a, **k: llamadas.append(("seconds", a)))
    monkeypatch.setattr(s29, "comprobar_datos", lambda *a, **k: llamadas.append(("comprobar", a)))
    with pytest.raises(SystemExit) as e:
        s29.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"))
    assert not isinstance(e.value, SinEvaluar) and "se evalúa desde el 2027-01-19" in str(e.value.code)
    assert llamadas == [] and not (tmp_path / "c.json").exists()


def test_la_cobertura_mira_el_ultimo_tick_de_una_serie_de_varios_meses(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(s29, "PAIRS", ("EURGBP",))
    monkeypatch.setattr(study28, "seconds", lambda p, ym: None)
    t = pd.date_range(pd.Timestamp("2026-10-01 05:00", tz="UTC"), s29.COBERTURA, freq="h")
    monkeypatch.setattr(s29, "_cargar", lambda p: (pd.Series(1.0, index=t), None))
    assert s29.comprobar_datos(pd.Timestamp("2027-02-02", tz="UTC"), work=tmp_path, log=lambda *_: None) is not None
    corto = t[t <= pd.Timestamp("2027-01-19 00:50", tz="UTC")]
    monkeypatch.setattr(s29, "_cargar", lambda p: (pd.Series(1.0, index=corto), None))
    with pytest.raises(SinEvaluar):
        s29.comprobar_datos(pd.Timestamp("2027-02-02", tz="UTC"), work=tmp_path, log=lambda *_: None)


def test_enero_corto_despues_del_plazo_es_error_no_espera(tmp_path, monkeypatch):
    """Punto 4 de la nota: desde el 2027-03-01, enero sin llegar a la cobertura es error, para no esperar siempre."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(s29, "PAIRS", ("EURGBP",))
    monkeypatch.setattr(study28, "seconds", lambda p, ym: None)
    monkeypatch.setattr(s29, "_cargar",
                        lambda p: (pd.Series([1.0], index=[pd.Timestamp("2027-01-19 00:50", tz="UTC")]), None))
    with pytest.raises(SystemExit) as e:
        s29.comprobar_datos(pd.Timestamp("2027-03-01", tz="UTC"), work=tmp_path, log=lambda *_: None)
    assert not isinstance(e.value, SinEvaluar) and e.value.code not in (0, 3)


def test_corrida_completa_por_la_cli_y_segunda_sin_cargar(tmp_path, monkeypatch):
    """Camino completo como en la cola: `tbot research study29` sin argumentos el 2027-02-05 → evalúa, escribe SALIDA
    y sale con 0; la segunda vez sale con 0 sin cargar nada. Muestra: t del 2026-10-26 al 2027-01-18 (H29c usa también
    enero); veredicto según «pasa»; los pares evaluados son los de PAIRS."""
    monkeypatch.chdir(tmp_path)  # si la cobertura fallara, comprobar_datos borraría copias de enero: nunca las reales
    precios = {"EURGBP": _serie(1, True), "AUDCAD": _serie(2, False)}
    monkeypatch.setattr(study28, "seconds", _fake_seconds(precios))
    monkeypatch.setattr(s29, "PAIRS", ("EURGBP", "AUDCAD"))
    monkeypatch.setattr(s29, "SALIDA", tmp_path / "res" / "c.json")
    monkeypatch.setattr(s29.pd.Timestamp, "now", classmethod(lambda cls, tz=None: pd.Timestamp("2027-02-05", tz="UTC")))
    assert cli.main(["research", "study29"]) == 0
    rep = json.loads((tmp_path / "res" / "c.json").read_text(encoding="utf-8"))
    assert rep["pares"] == ["EURGBP", "AUDCAD"] and rep["periodo_t"] == ["2026-10-26", "2027-01-18"]
    assert set(rep["informativo"]["por_par_H29a"]) == {"EURGBP", "AUDCAD"}
    for h, x in rep["hipotesis"].items():
        assert rep["veredicto"][h] == ("CONFIRMA" if x["pasa"] else "NO CONFIRMA")
    filas = pd.concat([s29.filas_par(p, lambda *_: None) for p in ("EURGBP", "AUDCAD")])
    assert filas.index.min().strftime("%Y-%m-%d") == "2026-10-26"
    assert filas.index.max().strftime("%Y-%m-%d") == "2027-01-18"
    c = filas[filas["h"] == "H29c"]
    assert (c.index >= pd.Timestamp("2027-01-01", tz="UTC")).sum() > 0
    assert rep["hipotesis"]["H29a"]["operaciones"] == int((filas["h"] == "H29a").sum()) > 1000
    monkeypatch.setattr(study28, "seconds", _no_cargar)
    assert cli.main(["research", "study29"]) == 0
