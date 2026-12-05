"""Estudio 55: confirmación de los event contracts de OKX a 5 min (pre-registro 1067c6f). Datos sintéticos."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import study55 as s55


def _registro(tmp_path, acierto=0.62, por_dia=6, dias=120, seed=0, saltar=None, carpetas=("okx_eth", "okx_btc")):
    rng = np.random.default_rng(seed)
    for carpeta in carpetas:
        reg = tmp_path / carpeta
        reg.mkdir(parents=True, exist_ok=True)
        for d in pd.date_range(s55.INICIO, s55.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
            if saltar is not None and d == saltar:
                continue
            filas = []
            for j in range(por_dia):
                v = d + pd.Timedelta(minutes=5 * (j + 1))
                filas.append({"ventana": v.isoformat(), "instrumento": f"{carpeta}-{v:%Y%m%d%H%M}", "lado": "Up",
                              "p": 0.56, "ev_accion": 0.03, "horario_usuario": j == 0, "fuente": "oficial",
                              "resultado": "gana" if rng.uniform() < acierto else "pierde"})
            (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return tmp_path


def test_cost_and_wilson():
    assert s55.COSTO == pytest.approx(0.531232)
    lo, hi = s55.wilson(60, 100)
    assert lo == pytest.approx(0.502, abs=1e-3) and hi == pytest.approx(0.691, abs=1e-3)


def test_guards_verdict_and_single_evaluation(tmp_path):
    reg = _registro(tmp_path / "r")
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="no antes"):
        s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-10", tz="UTC"), n_boot=300)
    res = s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-20", tz="UTC"), n_boot=300, log=lambda *_: None)
    assert set(res) == {"H55a", "H55b"}
    a = res["H55a"]
    assert a["veredicto"] == "CONFIRMA" and a["muestra"] == "base" and a["ventanas_periodo"][1] == "2027-01-18"
    assert a["operaciones"] == 85 * 6 and a["informativo"]["horario_usuario"]["operaciones"] == 85
    assert (out / "H55a.json").exists()
    again = s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-21", tz="UTC"), n_boot=300, log=lambda *_: None)
    assert again == {}  # cada hipótesis se evalúa una sola vez


def test_no_edge_does_not_confirm(tmp_path):
    reg = _registro(tmp_path / "r", acierto=0.5, seed=3, carpetas=("okx_eth",))
    res = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-20", tz="UTC"), n_boot=300,
                  log=lambda *_: None)
    assert not res["H55a"]["pasa"] and res["H55a"]["veredicto"] == "NO CONFIRMA"


def test_missing_day_blocks_evaluation(tmp_path):
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp("2026-12-01", tz="UTC"), carpetas=("okx_eth",))
    msgs = []
    res = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-20", tz="UTC"), n_boot=300, log=msgs.append)
    assert res == {} and "faltan 1 días" in msgs[0]


def test_extension_counts_only_and_waits_for_days(tmp_path):
    # 3 por día: 85 días → 255 < 300; con días seguidos llega a 300 el día 100 (2027-02-02)
    reg = _registro(tmp_path / "r", por_dia=3, dias=95, carpetas=("okx_eth",))
    msgs = []
    res = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=300, log=msgs.append)
    assert res == {} and "aún no está registrado" in msgs[0]
    reg = _registro(tmp_path / "r2", por_dia=3, dias=110, carpetas=("okx_eth",))
    msgs = []
    res = s55.run("H55a", reg, tmp_path / "out2", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=300,
                  log=msgs.append)
    assert res == {} and "no antes" in msgs[0]
    res = s55.run("H55a", reg, tmp_path / "out2", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=300,
                  log=lambda *_: None)
    a = res["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300 and a["ventanas_periodo"][1] == "2027-02-02"


def test_cap_at_april(tmp_path):
    reg = _registro(tmp_path / "r", por_dia=1, dias=200, carpetas=("okx_eth",))
    res = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-01", tz="UTC"), n_boot=300,
                  log=lambda *_: None)
    a = res["H55a"]
    assert a["muestra"] == "tope" and a["operaciones"] == 183 and not a["criterios"]["min_300"]
    assert a["veredicto"].startswith("NO CONFIRMA (menos de 300")
