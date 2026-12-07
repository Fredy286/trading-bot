"""Confirmación del Estudio 35 (ETH) con datos SINTÉTICOS (nunca con el registro real, sellado)."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import confirmacion_eth as ce

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _registro(tmp_path, acierto=0.62, por_dia=6, frac_060=0.5, dias=None, seed=0):
    rng = np.random.default_rng(seed)
    d = tmp_path / "eth"
    d.mkdir(parents=True)
    for dia in pd.date_range(ce.INICIO, ce.FIN, freq="D", inclusive="left"):
        if dias is not None and f"{dia:%Y-%m-%d}" not in dias:
            continue
        rows = []
        for t in dia + pd.to_timedelta(np.sort(rng.choice(1440, por_dia, replace=False)), unit="min"):
            p = 0.62 if rng.random() < frac_060 else 0.57
            r = "empate" if rng.random() < 0.05 else ("gana" if rng.random() < acierto else "pierde")
            rows.append({"vela": t.isoformat(), "lado": "PUT", "p": p, "ev85": 0.05, "ev87": 0.07,
                         "umbral_060": p >= 0.6, "cuarto_hora": False, "resultado": r, "modelo": ce.MODELO})
        rows.append({**rows[0], "ev85": 0.01, "p": 0.65, "vela": (dia + pd.Timedelta(seconds=30)).isoformat()})
        rows.append({**rows[0], "modelo": "BTCUSDT-anticipada-k50-L10-35b764"})
        (d / f"{dia:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return d


def test_sellado(tmp_path):
    with pytest.raises(SystemExit):
        ce.run(tmp_path, tmp_path / "o.json", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"))


def test_carga_filtra_modelo_y_ev(tmp_path):
    df = ce.cargar(_registro(tmp_path, por_dia=4))
    assert len(df) == 4 * 85 and (df["modelo"] == ce.MODELO).all() and (df["ev85"] >= 0.02).all()


def test_confirma_solo_con_umbral_y_ventaja(tmp_path):
    rep = ce.evaluar(ce.cargar(_registro(tmp_path / "a", 0.64)))
    assert rep["pasa"] and rep["criterios"]["min_ops"]
    assert rep["operaciones"] < rep["informativo_todas_sin_umbral"]["operaciones"]
    assert ce.veredicto(rep) == "CONFIRMA"
    rep = ce.evaluar(ce.cargar(_registro(tmp_path / "b", 0.50)))
    assert not rep["pasa"] and ce.veredicto(rep) == "NO CONFIRMA"


def test_pocas_operaciones_sin_muestra(tmp_path):
    rep = ce.evaluar(ce.cargar(_registro(tmp_path, 0.70, por_dia=2, frac_060=0.2)))
    assert rep["operaciones"] < ce.MIN_OPS and not rep["pasa"]
    assert ce.veredicto(rep) == "SIN MUESTRA SUFICIENTE"


def test_sin_senales_no_falla(tmp_path):
    rep = ce.evaluar(ce.cargar(_registro(tmp_path, por_dia=3, frac_060=0.0)))
    assert rep["operaciones"] == 0 and ce.veredicto(rep) == "SIN MUESTRA SUFICIENTE"


def test_falta_un_dia_y_una_sola_vez(tmp_path):
    todos = {f"{d:%Y-%m-%d}" for d in pd.date_range(ce.INICIO, ce.FIN, freq="D", inclusive="left")}
    d = _registro(tmp_path / "x", dias=todos - {"2027-01-01"})
    assert ce.run(d, tmp_path / "o.json", hoy=HOY, log=lambda *_: None) is None
    assert not (tmp_path / "o.json").exists()
    d = _registro(tmp_path / "y")
    assert ce.run(d, tmp_path / "o.json", hoy=HOY, log=lambda *_: None) is not None
    assert ce.run(d, tmp_path / "o.json", hoy=HOY, log=lambda *_: None) is None
