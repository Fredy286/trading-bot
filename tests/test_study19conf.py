"""Evaluador de la confirmación del Estudio 19 con datos sintéticos (nunca lee el registro real)."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import study19conf as s19


def _filas(dia: str, gana_cada: int = 2, rng=None) -> list[dict]:
    """Una señal por cada vela de cuarto de hora (t.minute ≡ 13 mód 15) y otra fuera; ev85 bajo en la mitad."""
    out = []
    for i, t in enumerate(pd.date_range(dia, periods=1440, freq="min", tz="UTC")):
        if t.minute % 15 not in (13, 3):
            continue
        cuarto = t.minute % 15 == 13
        res = "gana" if (i // 15) % gana_cada else ("empate" if i % 7 == 0 else "pierde")
        ev85 = 0.05 if (i // 15) % 2 else 0.01
        out.append({"vela": t.isoformat(), "lado": "CALL", "p": 0.61 if ev85 > 0.02 else 0.56, "ev85": ev85,
                    "ev87": ev85 + 0.01, "umbral_060": ev85 > 0.02, "cuarto_hora": cuarto, "resultado": res,
                    "modelo": s19.MODELO})
    return out


def test_refuses_before_the_seal(tmp_path):
    with pytest.raises(SystemExit):
        s19.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:00", tz="UTC"),
                calcular=lambda d: [])


def test_selection_uses_quarter_and_ev87_not_ev85():
    df = pd.DataFrame(_filas("2026-11-02"))
    sel = s19.seleccionar(df)
    assert len(sel) == 96 and sel["cuarto_hora"].all()  # 96 cuartos de hora, también los de ev85 < 0,02
    df.loc[0, "modelo"] = "otro"
    assert len(s19.seleccionar(df)) <= 96


def test_evaluate_passes_a_strong_edge_and_fails_a_coin():
    rng = np.random.default_rng(0)
    filas = []
    for d in s19.dias():
        for r in _filas(d):
            if r["cuarto_hora"]:
                r["resultado"] = "gana" if rng.random() < 0.62 else "pierde"
            filas.append(r)
    rep = s19.evaluar(pd.DataFrame(filas), n_boot=300)
    assert rep["operaciones"] == 96 * len(s19.dias()) and rep["pasa"], rep["criterios"]
    for r in filas:
        if r["cuarto_hora"]:
            r["resultado"] = "gana" if rng.random() < 0.50 else "pierde"
    rep = s19.evaluar(pd.DataFrame(filas), n_boot=300)
    assert not rep["pasa"] and not rep["criterios"]["binomial"]


def test_run_checks_parity_with_the_registry_and_runs_once(tmp_path):
    reg = tmp_path / "reg"
    reg.mkdir()
    for d in s19.dias():
        vel = [r for r in _filas(d) if r["ev85"] >= 0.02]
        (reg / f"{d}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in vel), encoding="utf-8")
    hoy = pd.Timestamp("2027-01-20", tz="UTC")
    out = tmp_path / "c.json"
    rep = s19.run(salida=out, registro_dir=reg, hoy=hoy, n_boot=100, calcular=_filas, log=lambda *_: None)
    assert out.exists() and rep["veredicto"] in ("CONFIRMA", "NO CONFIRMA")
    assert rep["paridad_con_registro"]["dias"] == len(s19.dias())
    assert s19.run(salida=out, registro_dir=reg, hoy=hoy, calcular=_filas, log=lambda *_: None) is None
    # si el recálculo no coincide con el registro, no se evalúa
    (reg / "2026-11-02.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit):
        s19.run(salida=tmp_path / "d.json", registro_dir=reg, hoy=hoy, calcular=_filas, log=lambda *_: None)


def test_missing_binance_day_stops_everything(tmp_path):
    def falta(d):
        raise FileNotFoundError("Binance aún no publica 1s")

    with pytest.raises(SystemExit):
        s19.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-20", tz="UTC"), calcular=falta)
    assert not (tmp_path / "c.json").exists()


def test_queue_accepts_conf_orders():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("cola", Path(__file__).parents[1] / "scripts" / "cola_estudios.py")
    cola = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cola)
    assert cola.ORDEN.match("tbot research study19conf") and cola.ORDEN.match("tbot research study62")
    assert not cola.ORDEN.match("tbot research study19conf; rm -rf /")
