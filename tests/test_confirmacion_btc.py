"""Confirmaciones de los Estudios 16 (H16b) y 21 con datos SINTÉTICOS (nunca con el registro real, sellado)."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import confirmacion_btc as cb

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _registro(tmp_path, acierto=0.60, por_dia=40, dias=None, seed=0):
    rng = np.random.default_rng(seed)
    d = tmp_path / "btc"
    d.mkdir(parents=True)
    for dia in pd.date_range(cb.INICIO, cb.FIN, freq="D", inclusive="left"):
        if dias is not None and f"{dia:%Y-%m-%d}" not in dias:
            continue
        rows = []
        for t in dia + pd.to_timedelta(np.sort(rng.choice(1440, por_dia, replace=False)), unit="min"):
            p = float(rng.choice([0.57, 0.62]))
            r = "empate" if rng.random() < 0.05 else ("gana" if rng.random() < acierto else "pierde")
            rows.append({"vela": t.isoformat(), "lado": "CALL", "p": p, "ev85": 0.05, "ev87": 0.07,
                         "umbral_060": p >= 0.6, "cuarto_hora": bool(t.minute % 15 == 14), "resultado": r,
                         "modelo": cb.MODELO})
        rows.append({**rows[0], "ev85": 0.01, "vela": (dia + pd.Timedelta(seconds=30)).isoformat()})  # fuera de la regla
        rows.append({**rows[0], "modelo": "otro"})
        (d / f"{dia:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return d


def test_sellado(tmp_path):
    with pytest.raises(SystemExit):
        cb.run("16", tmp_path, tmp_path / "o.json", hoy=pd.Timestamp("2027-01-18 23:00", tz="UTC"))


def test_carga_aplica_regla_y_modelo(tmp_path):
    d = _registro(tmp_path, por_dia=10)
    df = cb.cargar(d)
    assert len(df) == 10 * 85
    assert (df["modelo"] == cb.MODELO).all() and (df["ev85"] >= 0.02).all()


def test_confirma_con_ventaja_y_no_sin_ella(tmp_path):
    rep = cb.evaluar(cb.cargar(_registro(tmp_path / "a", 0.62)), "16", n_boot=500)
    assert rep["pasa"] and rep["acierto"] > 0.58
    rep = cb.evaluar(cb.cargar(_registro(tmp_path / "b", 0.50)), "16", n_boot=500)
    assert not rep["pasa"]


def test_estudio21_solo_p060_y_minimo(tmp_path):
    df = cb.cargar(_registro(tmp_path, 0.62, por_dia=2))
    rep = cb.evaluar(df, "21", n_boot=300)
    assert rep["operaciones"] == int((df["p"] >= 0.6).sum())
    assert rep["criterios"]["min_ops"] == (rep["operaciones"] >= 200)
    assert "meta_usuario_informativa" in rep


def test_falta_un_dia_no_evalua_y_una_sola_vez(tmp_path):
    todos = {f"{d:%Y-%m-%d}" for d in pd.date_range(cb.INICIO, cb.FIN, freq="D", inclusive="left")}
    d = _registro(tmp_path / "x", dias=todos - {"2026-12-25"}, por_dia=5)
    assert cb.run("16", d, tmp_path / "o.json", hoy=HOY, n_boot=100, log=lambda *_: None) is None
    assert not (tmp_path / "o.json").exists()
    d = _registro(tmp_path / "y", por_dia=5)
    assert cb.run("16", d, tmp_path / "o.json", hoy=HOY, n_boot=100, log=lambda *_: None) is not None
    assert cb.run("16", d, tmp_path / "o.json", hoy=HOY, n_boot=100, log=lambda *_: None) is None
