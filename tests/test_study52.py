"""Estudio 52: confirmación del blitz de ETH (pre-registro 706b6ab, nota del 2026-12-08). Datos sintéticos."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import study52 as s52


def _registro(tmp, acierto=0.62, por_dia=6, dias=90, seed=0, saltar=None, sin_iq=None, empates=0):
    rng = np.random.default_rng(seed)
    tmp.mkdir(parents=True, exist_ok=True)
    for d in pd.date_range(s52.INICIO, s52.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
        if saltar is not None and d == saltar:
            continue
        filas = []
        for j in range(por_dia):
            v = d + pd.Timedelta(minutes=7 * (j + 1))
            r = "empate" if j >= por_dia - empates else ("gana" if rng.uniform() < acierto else "pierde")
            filas.append({"vela": v.isoformat(), "lado": "CALL" if j % 2 else "PUT", "p": 0.58 if j % 9 == 0 else 0.55,
                          "ev86": 0.03, "p057": j % 9 == 0, "horario_usuario": j == 0, "resultado": r,
                          "resultado_iq": None if (sin_iq is not None and d == sin_iq) else r, "modelo": s52.MODELO})
        filas.append({**filas[-1], "vela": (d + pd.Timedelta(hours=20)).isoformat(), "modelo": "otro"})
        (tmp / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return tmp


def test_equilibrio():
    assert s52.EQ == pytest.approx(0.537634, abs=1e-6)


def test_guards_verdict_and_single_evaluation(tmp_path):
    reg = _registro(tmp_path / "r", por_dia=9, dias=183, sin_iq=pd.Timestamp("2026-11-06", tz="UTC"), empates=1)
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="no antes"):
        s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-10", tz="UTC"), n_boot=200)
    res = s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-04-28", tz="UTC"), n_boot=200, log=lambda *_: None)
    a, b = res["H52a"], res["H52b"]
    assert a["operaciones"] == 85 * 9 and a["sin_empate"] == 85 * 8  # el empate cuenta como operación
    assert a["veredicto"] == "CONFIRMA" and a["velas_periodo"][1] == "2027-01-18"
    assert a["sin_resultado_iq"] == 9 and a["informativo"]["dias_sin_gate"] == ["2026-11-06"]
    assert b["operaciones"] == 183 and b["muestra"] == "tope"  # H52b (1 por día) no llega a 300 ni en el tope
    assert b["veredicto"] == "SIN DATOS SUFICIENTES"
    assert (out / "H52a.json").exists() and (out / "H52b.json").exists()
    assert s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-05-01", tz="UTC"), log=lambda *_: None) == {}


def test_no_edge_does_not_confirm(tmp_path):
    reg = _registro(tmp_path / "r", acierto=0.5, seed=3)
    res = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-20", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    assert not res["H52a"]["pasa"] and res["H52a"]["veredicto"] == "NO CONFIRMA"


def test_missing_day_blocks_evaluation(tmp_path):
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp("2026-12-01", tz="UTC"))
    msgs = []
    res = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-20", tz="UTC"), n_boot=200, log=msgs.append)
    assert res == {} and "faltan 1 días" in msgs[0]


def test_extension_counts_only_and_waits_for_days(tmp_path):
    # 3 por día: 85 días → 255 < 300; llega a 300 el día 100 (2027-02-02)
    reg = _registro(tmp_path / "r", por_dia=3, dias=95)
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "o", hoy=pd.Timestamp("2027-02-10", tz="UTC"), log=msgs.append) == {}
    assert "aún no está registrado" in msgs[0]
    reg = _registro(tmp_path / "r2", por_dia=3, dias=110)
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "o2", hoy=pd.Timestamp("2027-02-01", tz="UTC"), log=msgs.append) == {}
    assert "no antes" in msgs[0]
    res = s52.run("H52a", reg, tmp_path / "o2", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    a = res["H52a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300 and a["velas_periodo"][1] == "2027-02-02"
