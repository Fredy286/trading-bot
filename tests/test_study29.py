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
