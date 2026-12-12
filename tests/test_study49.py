"""Estudio 49: sello del registro, carga de señales y filtro con datos sintéticos (nunca con el registro real).

Las pruebas «corrección 2026-12-06» fijan el camino de la cola: si faltan días, {} y se repite; la ampliación en una
rejilla FIJA (cortes END + 7·k días, el último en END_MAX); el tope; el sello antes de tocar el registro; el mensaje de
solo conteo y el código de salida de la CLI.

Las de la «revisión 2026-12-08» fijan los días perdidos (`perdidos.txt` cuenta como registrado y sin señales) y el
mensaje que nombra el día que falta y su atraso; las de «constantes y bordes» (hallazgo B-2) fijan los valores del
pre-registro (docs/01, 2026-11-05) y los bordes de cada criterio.
"""

import inspect
import json
import re

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.research import dias_perdidos, study49

# Mensaje de muestra incompleta: solo enteros (nunca tasas ni criterios), el último día contado y el siguiente corte.
_INICIO = (r"Estudio 49: aún no hay 300 tomadas y 300 saltadas hasta el (\d{4}-\d{2}-\d{2}) "
           r"\(\{'H49a': \{'tomadas': (\d+), 'saltadas': (\d+)\}, 'H49b': \{'tomadas': (\d+), 'saltadas': (\d+)\}\}\)\. "
           r"No se evaluó: el siguiente corte de la ampliación \(de 7 en 7 días\) es el (\d{4}-\d{2}-\d{2})")
CONTEO = re.compile(_INICIO + r" y aún no está registrado\.")
# Revisión del 2026-12-08: si el corte no llega porque FALTA el archivo de un día ya terminado, el mensaje nombra ese día
# y su atraso; con más de 3 días de atraso lleva «::error::» delante y, al final, la regla de los días perdidos.
PISTA = (" Si la fuente nunca lo publica, a los 14 días se declara perdido en perdidos.txt de esa carpeta "
         "(docs/10, «días perdidos»).")
CONTEO_FALTA = re.compile(r"(::error::)?" + _INICIO + r", pero falta el archivo del registro del (\d{4}-\d{2}-\d{2}) "
                          r"\((\d+) días de atraso\)\.(" + re.escape(PISTA) + r")?")


def _falta(msg):
    """(último día contado, corte, día que falta, atraso) del mensaje «falta el archivo». Exige «::error::» y la regla
    de los días perdidos justo cuando el atraso pasa de 3 días, y ninguna de las dos si no."""
    m = CONTEO_FALTA.fullmatch(msg)
    assert m, msg
    a = int(m.group(9))
    assert (m.group(1) is not None) == (m.group(10) is not None) == (a > 3), msg
    return m.group(2), m.group(7), m.group(8), a


def _write(tmp_path, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-10-26", periods=n, freq="25min", tz="UTC")
    # régimen bueno / malo por semanas, para que la racha tenga información
    good = (t.isocalendar().week.to_numpy() % 2) == 0
    win = rng.random(n) < np.where(good, 0.60, 0.50)
    res = np.where(rng.random(n) < 0.05, "empate", np.where(win, "gana", "pierde"))
    d = tmp_path / "btc"
    d.mkdir()
    with open(d / "x.jsonl", "w", encoding="utf-8") as f:
        for ti, r in zip(t, res):
            f.write(json.dumps({"vela": ti.isoformat(), "resultado": str(r), "p": 0.58, "umbral_060": False,
                                "modelo": study49.MODELO}) + "\n")
        f.write(json.dumps({"vela": t[0].isoformat(), "resultado": None, "p": 0.5}) + "\n")
    return d


def test_sellado_no_evalua(tmp_path):
    """Sello del registro (SELLO = 2027-01-19 00:00 UTC): antes, SystemExit; desde ese instante justo ya se puede (aquí,
    con el registro vacío, solo el aviso de los 85 días que faltan)."""
    with pytest.raises(SystemExit, match="sellado"):
        study49.run(tmp_path, tmp_path / "o", hoy=pd.Timestamp("2027-01-18", tz="UTC"))
    msgs = []
    assert study49.run(tmp_path, tmp_path / "o", hoy=pd.Timestamp("2027-01-19", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and "faltan 85 días" in msgs[0] and not (tmp_path / "o").exists()


def test_carga_filtra_ventana_y_sin_resultado(tmp_path):
    d = _write(tmp_path, n=100)
    df = study49.load_signals(d)
    assert len(df) == 100 and df["vela"].is_monotonic_increasing
    assert set(df["res"].unique()) <= {-1.0, 0.0, 1.0}
    assert df["vela"].min() >= study49.START


def test_resueltas_tres_minutos_antes():
    t = pd.date_range("2026-10-26", periods=3, freq="min", tz="UTC")
    from tradingbot.research.study48 import streak_rates
    import tradingbot.research.study48 as s48
    old = s48.MIN_DAYS_N
    s48.MIN_DAYS_N = 1
    try:
        _, b = streak_rates(t, t + study49.RESOLVED_AFTER, np.array([1.0, 1.0, 1.0]))
    finally:
        s48.MIN_DAYS_N = old
    assert np.isnan(b).all()  # a 1–2 min ninguna está resuelta todavía


def test_run_sintetico(tmp_path):
    d = _write(tmp_path)
    rep = study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=200, log=lambda *_: None,
                     exigir_completo=False)
    assert set(rep["hipotesis"]) == {"H49a", "H49b"}
    assert (tmp_path / "o" / "resultado.json").exists()
    assert rep["ventana"] == ["2026-10-26", "2027-01-18"]  # muestra completa en la base: sin ampliar
    for h in rep["hipotesis"].values():
        assert set(h["criterios"]) == {"diferencia_ic", "ev", "min_300"}
        assert "veredicto" not in h  # «sin datos suficientes» solo en el tope
    assert rep["equilibrio"] == 1 / 1.85 and rep["dias_perdidos"] == []  # revisión 2026-12-08: el informe los lista
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == []


def _nada(*a, **k):
    raise AssertionError("no debía llegar aquí")


def test_no_evalua_si_faltan_dias(tmp_path, monkeypatch):
    """Corrección 2026-12-06: sin un día del registro no se evalúa ni se lee nada; {} → la cola repite (código 3)."""
    d = tmp_path / "btc"
    d.mkdir()
    for day in pd.date_range(study49.START, study49.END, freq="D", inclusive="left"):
        if day != pd.Timestamp("2027-01-18", tz="UTC"):  # falta justo el último día
            (d / f"{day:%Y-%m-%d}.jsonl").write_text("", encoding="utf-8")
    assert study49.missing_days(d) == ["2027-01-18"]
    with monkeypatch.context() as m:
        for fn in ("load_signals", "evaluate", "_last_contiguous_end"):
            m.setattr(study49, fn, _nada)
        msgs = []
        assert study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-01-19", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and "faltan 1 días" in msgs[0] and "No se evaluó" in msgs[0]
    # revisión 2026-12-08: el aviso es el de research/dias_perdidos.py; el día terminó hoy a las 00:00 → 0 días de
    # atraso, sin «::error::»
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 49", ["2027-01-18"], pd.Timestamp("2027-01-19", tz="UTC"))]
    assert msgs[0].startswith("Estudio 49: faltan 1 días en el registro (2027-01-18); el más viejo, 2027-01-18, lleva 0 "
                              "días de atraso. No se evaluó")
    assert not (tmp_path / "o").exists()
    (d / "2027-01-18.jsonl").write_text("", encoding="utf-8")
    assert study49.missing_days(d) == []
    assert study49._last_contiguous_end(d) == study49.END


def test_una_sola_evaluacion_sin_segunda_mirada(tmp_path, monkeypatch):
    """Revisión del 2026-12-06: si ya existe resultado.json, ni se recalcula ni se muestra nada."""
    d = _write(tmp_path)
    out = tmp_path / "o"
    study49.run(d, out, hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=200, log=lambda *_: None,
                exigir_completo=False)
    antes = (out / "resultado.json").read_text(encoding="utf-8")

    def nada(*a, **k):
        raise AssertionError("segunda mirada")

    monkeypatch.setattr(study49, "evaluate", nada)
    monkeypatch.setattr(study49, "load_signals", nada)
    msgs = []
    assert study49.run(d, out, hoy=pd.Timestamp("2027-02-02", tz="UTC"), log=msgs.append, exigir_completo=False) == {}
    assert len(msgs) == 1 and "ya se evaluó" in msgs[0]
    assert (out / "resultado.json").read_text(encoding="utf-8") == antes


def test_muestra_incompleta_solo_informa_el_conteo(tmp_path):
    """Pre-registro: «si no llega, se informa el conteo y se amplía»: sin criterios ni archivo hasta completarla."""
    d = _write(tmp_path, n=400)
    msgs = []
    rep = study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=200, log=msgs.append,
                      exigir_completo=False)
    assert rep == {} and not (tmp_path / "o").exists()
    assert len(msgs) == 1 and "No se evaluó" in msgs[0] and "tomadas" in msgs[0]
    assert "pasa" not in msgs[0] and "criterios" not in msgs[0] and "diferencia" not in msgs[0]
    m = CONTEO.fullmatch(msgs[0])  # sin exigir el registro completo no hay «día que falta»: el corte aún no termina
    assert m and (m.group(1), m.group(6)) == ("2027-01-25", "2027-02-01")


# --- corrección 2026-12-06 ------------------------------------------------------------------------------------------

def _diario(tmp_path, hasta, por_dia=10, acierto=0.9, saltar=(), seed=0):
    """Registro diario sintético como el real: un archivo `AAAA-MM-DD.jsonl` por día, de START a `hasta` (incluido),
    salvo los días de `saltar`; `por_dia` señales por día. Con acierto alto casi no hay saltadas: muestra corta."""
    rng = np.random.default_rng(seed)
    d = tmp_path / "btc"
    d.mkdir(parents=True)
    for dia in pd.date_range(study49.START, pd.Timestamp(hasta, tz="UTC"), freq="D"):
        if f"{dia:%Y-%m-%d}" in saltar:
            continue
        filas = [{"vela": (dia + pd.Timedelta(minutes=7 + 61 * j)).isoformat(),
                  "resultado": "gana" if rng.random() < acierto else "pierde", "p": 0.58, "umbral_060": False,
                  "modelo": study49.MODELO} for j in range(por_dia)]
        (d / f"{dia:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
    return d


def _evaluate_por_conteo(minimo_a, minimo_b=None):
    """`evaluate` falso que solo CUENTA señales: cada hipótesis llega al mínimo con `minimo_*` señales cargadas."""
    def falso(df, n_boot=0):
        n = len(df)
        return {"senales": n, "hipotesis": {
            h: {"tomadas": {"operaciones": n}, "saltadas": {"operaciones": n}, "criterios": {"min_300": n >= m},
                "pasa": False}
            for h, m in (("H49a", minimo_a), ("H49b", minimo_a if minimo_b is None else minimo_b))}}
    return falso


@pytest.mark.parametrize("hoy,hasta", [("2027-01-19 15:00", "2027-01-18"), ("2027-01-20 10:00", "2027-01-19")])
def test_camino_de_la_cola_muestra_corta_solo_conteo(tmp_path, hoy, hasta):
    """Como en la cola (exigir_completo=True, registro completo hasta ayer) con muestra corta: {} y nada escrito."""
    d = _diario(tmp_path, hasta)
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=pd.Timestamp(hoy, tz="UTC"), n_boot=100, log=msgs.append) == {}
    assert not (tmp_path / "o").exists()
    assert len(msgs) == 1 and "No se evaluó" in msgs[0]
    m = CONTEO.fullmatch(msgs[0])  # solo enteros: ni aciertos ni criterios
    assert m and (m.group(1), m.group(6)) == ("2027-01-18", "2027-01-25")
    assert int(m.group(2)) > 0 and int(m.group(3)) < 300  # muchas tomadas, pocas saltadas


def test_rejilla_fija_no_depende_del_dia_de_la_corrida(tmp_path, monkeypatch):
    """Con 1 señal por día, el mínimo (87) se alcanza con la ventana hasta el 2027-01-20, entre los cortes del
    2027-01-18 (85 señales) y del 2027-01-25 (92). Se evalúa siempre en el corte 2027-01-25, sea cual sea el día de la
    corrida; antes de ese corte, solo el conteo (la versión anterior evaluaba hasta «ayer»)."""
    d = _diario(tmp_path, "2027-03-01", por_dia=1)
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(87))
    for i, hoy in enumerate(("2027-01-26 10:00", "2027-01-27 10:00", "2027-02-03 10:00", "2027-03-01 10:00")):
        rep = study49.run(d, tmp_path / f"o{i}", hoy=pd.Timestamp(hoy, tz="UTC"), log=lambda *_: None)
        assert rep, f"{hoy}: no evaluó en el corte ya registrado"
        assert rep["ventana"] == ["2026-10-26", "2027-01-25"] and rep["senales"] == 92, hoy
    for hoy in ("2027-01-21 10:00", "2027-01-23 10:00", "2027-01-25 23:59"):
        msgs = []
        assert study49.run(d, tmp_path / "x", hoy=pd.Timestamp(hoy, tz="UTC"), log=msgs.append) == {}, hoy
        m = CONTEO.fullmatch(msgs[0])
        assert len(msgs) == 1 and m and (m.group(1), m.group(6)) == ("2027-01-18", "2027-01-25"), msgs
    assert not (tmp_path / "x").exists()


def test_un_dia_sin_registrar_tras_la_base_detiene_la_ampliacion(tmp_path, monkeypatch):
    """La ampliación solo usa días seguidos ya registrados: si falta el 2027-01-24, no se llega al corte 2027-01-25. El
    mensaje nombra el día que falta y su atraso (terminó el 2027-01-25: 26 días el 2027-02-20 → «::error::»)."""
    d = _diario(tmp_path, "2027-03-01", por_dia=1, saltar=("2027-01-24",))
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(87))
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-20", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith("::error::Estudio 49: aún no hay 300 tomadas")
    assert _falta(msgs[0]) == ("2027-01-18", "2027-01-25", "2027-01-24", 26)
    assert not (tmp_path / "o").exists()
    (d / "2027-01-24.jsonl").write_text("", encoding="utf-8")  # el registro diario lo completa: ahora sí
    rep = study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-20", tz="UTC"), log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-01-25"] and (tmp_path / "o" / "resultado.json").exists()


def test_tope_sin_datos_suficientes(tmp_path):
    """En el tope (END_MAX, exclusivo) se evalúa con lo que haya: ventana hasta el 2027-04-25; un día antes, conteo."""
    d = _diario(tmp_path, "2027-04-25", por_dia=2)
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-04-25 10:00", tz="UTC"), n_boot=100,
                       log=msgs.append) == {}
    m = CONTEO.fullmatch(msgs[0])
    assert len(msgs) == 1 and m and (m.group(1), m.group(6)) == ("2027-04-19", "2027-04-25")
    assert not (tmp_path / "o").exists()
    rep = study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-04-26 10:00", tz="UTC"), n_boot=100,
                      log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-04-25"] and rep["senales"] == 182 * 2
    assert all(h["veredicto"] == "sin datos suficientes" for h in rep["hipotesis"].values())
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["ventana"][1] == "2027-04-25"


def test_tope_solo_marca_la_hipotesis_corta(tmp_path, monkeypatch):
    """En el tope, «sin datos suficientes» solo para la hipótesis sin el mínimo; la otra conserva su veredicto."""
    d = _diario(tmp_path, "2027-04-25", por_dia=1)
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(0, 10**6))  # H49a llega; H49b nunca
    rep = study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-05-02", tz="UTC"), log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-04-25"]
    assert rep["hipotesis"]["H49b"]["veredicto"] == "sin datos suficientes"
    assert "veredicto" not in rep["hipotesis"]["H49a"]


def test_sello_antes_de_tocar_el_registro(tmp_path, monkeypatch):
    for fn in ("missing_days", "load_signals", "evaluate", "_last_contiguous_end"):
        monkeypatch.setattr(study49, fn, _nada)
    out = tmp_path / "o"
    with pytest.raises(SystemExit, match="sellado"):
        study49.run(tmp_path / "btc", out, hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"))
    assert not out.exists()
    out.mkdir()
    (out / "resultado.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="sellado"):  # el sello va antes que «ya se evaluó»
        study49.run(tmp_path / "btc", out, hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), log=_nada)


def test_cli_codigo_3_hasta_que_exista_el_resultado(tmp_path, monkeypatch):
    """La cola deja la orden pendiente (código 3) hasta que exista resultado.json; entonces 0."""
    llamadas = []
    monkeypatch.setattr(study49, "SALIDA", tmp_path)
    monkeypatch.setattr(study49, "run", lambda *a, **k: llamadas.append(1) or {})
    assert cli.main(["research", "study49"]) == 3
    (tmp_path / "resultado.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study49"]) == 0
    assert llamadas == [1, 1]


# --- revisión 2026-12-08: días perdidos y atraso del día que falta ----------------------------------------------------

def _declarar_perdidos(d, *dias, declarado="2027-02-08"):
    """`perdidos.txt` con el formato del registro diario (research/dias_perdidos.py): comentarios y una línea por día."""
    lineas = ["# Días del registro que nunca llegaron (regla mecánica, docs/10, «días perdidos»)."]
    lineas += [f"{x}  # sin archivo 14 días después de terminar; declarado el {declarado} por el registro diario"
               for x in dias]
    (d / "perdidos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def test_faltan_dias_en_la_base_aviso_con_el_mas_viejo_y_su_atraso(tmp_path, monkeypatch):
    """El aviso de días sin registrar en la ventana base es el de research/dias_perdidos.py: cuántos faltan (todos),
    el más viejo y su atraso contado desde HOY (2026-11-03 terminó el 2026-11-04: 82 días el 2027-01-25); con más de 3
    días lleva «::error::» y la regla de los días perdidos. Sin leer señales ni evaluar."""
    d = _diario(tmp_path, "2027-01-18", por_dia=0, saltar=("2026-11-03", "2027-01-18"))
    for fn in ("load_signals", "evaluate"):
        monkeypatch.setattr(study49, fn, _nada)
    hoy = pd.Timestamp("2027-01-25 10:00", tz="UTC")
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=hoy, log=msgs.append) == {}
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 49", ["2026-11-03", "2027-01-18"], hoy)]
    assert msgs[0].startswith("::error::Estudio 49: faltan 2 días en el registro (2026-11-03, 2027-01-18); el más "
                              "viejo, 2026-11-03, lleva 82 días de atraso. No se evaluó")
    assert msgs[0].endswith(PISTA) and not (tmp_path / "o").exists()


@pytest.mark.parametrize("hoy,atraso", [("2027-01-24 23:59", None), ("2027-01-25 00:00", 0), ("2027-01-26 10:00", 1),
                                        ("2027-01-28 23:59", 3), ("2027-01-29 00:00", 4)])
def test_atraso_del_dia_que_falta_en_la_ampliacion(tmp_path, monkeypatch, hoy, atraso):
    """Falta el 2027-01-24 y el corte siguiente es el 2027-01-25. Mientras ese día no termina, «aún no está
    registrado»; desde que termina (2027-01-25 00:00 UTC) el mensaje lo nombra con su atraso, y solo con MÁS de 3 días
    (desde el 2027-01-29) lleva «::error::» y la regla de los días perdidos. Registro realista: hasta ayer."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    d = _diario(tmp_path, f"{hoy - pd.Timedelta(days=1):%Y-%m-%d}", por_dia=1, saltar=("2027-01-24",))
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(87))
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=hoy, log=msgs.append) == {}
    assert len(msgs) == 1 and not (tmp_path / "o").exists()
    if atraso is None:
        m = CONTEO.fullmatch(msgs[0])
        assert m and (m.group(1), m.group(6)) == ("2027-01-18", "2027-01-25"), msgs
    else:
        assert _falta(msgs[0]) == ("2027-01-18", "2027-01-25", "2027-01-24", atraso)


def test_dia_perdido_desbloquea_la_ampliacion(tmp_path, monkeypatch):
    """Un día declarado perdido (perdidos.txt) cuenta como registrado y SIN señales: la ampliación sigue más allá de él
    (sin declararlo se esperaría para siempre) y el informe y resultado.json lo listan."""
    d = _diario(tmp_path, "2027-02-19", por_dia=1, saltar=("2027-01-24",))
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(87))
    hoy = pd.Timestamp("2027-02-20 10:00", tz="UTC")
    assert study49.run(d, tmp_path / "o", hoy=hoy, log=lambda *_: None) == {}  # sin declararlo: espera
    _declarar_perdidos(d, "2027-01-24")
    assert study49.missing_days(d, study49.END_MAX) == [f"{x:%Y-%m-%d}" for x in pd.date_range(
        "2027-02-20", "2027-04-25", freq="D")]  # el perdido ya no falta; sí los días que aún no llegan
    assert study49._last_contiguous_end(d) == pd.Timestamp("2027-02-20", tz="UTC")
    rep = study49.run(d, tmp_path / "o", hoy=hoy, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-01-25"]
    assert rep["senales"] == 91  # 92 días hasta el corte; el perdido, sin señales
    assert rep["dias_perdidos"] == ["2027-01-24"]
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == ["2027-01-24"]


def test_dia_perdido_en_la_ventana_base_no_bloquea(tmp_path, monkeypatch):
    """Un día de la ventana base sin archivo bloquea la evaluación única hasta que se declara perdido; entonces se evalúa
    sin él (no se inventan señales) y el informe lo lista."""
    d = _diario(tmp_path, "2027-01-18", por_dia=1, saltar=("2026-12-25",))
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(0))
    hoy = pd.Timestamp("2027-01-19 10:00", tz="UTC")
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=hoy, log=msgs.append) == {}
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 49", ["2026-12-25"], hoy)]
    _declarar_perdidos(d, "2026-12-25")
    assert study49.missing_days(d) == []
    rep = study49.run(d, tmp_path / "o", hoy=hoy, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-01-18"] and rep["senales"] == 84
    assert rep["dias_perdidos"] == ["2026-12-25"]


# --- constantes y bordes del pre-registro (revisión del 2026-12-08, hallazgo B-2) ------------------------------------

def test_constantes_del_pre_registro():
    """Pre-registro del Estudio 49 (docs/01, 2026-11-05): pago 85 %, equilibrio 1/1,85 = 54,05 %, 10 000 remuestreos,
    mínimo 300 tomadas y 300 saltadas, resueltas a 3 min, ventana 2026-10-26 → 2027-01-18 y tope 2027-04-26 (exclusivo).
    Los valores por defecto de `run` y `evaluate` (la cola los llama sin argumentos) son esos."""
    assert study49.PAYOUT == 0.85 and study49.BE == 1 / 1.85
    assert study49.N_BOOT == 10_000 and study49.MIN_OPS == 300
    assert study49.RESOLVED_AFTER == pd.Timedelta(minutes=3)
    assert (study49.START, study49.END, study49.END_MAX) == (
        pd.Timestamp("2026-10-26", tz="UTC"), pd.Timestamp("2027-01-19", tz="UTC"), pd.Timestamp("2027-04-26", tz="UTC"))
    assert inspect.signature(study49.run).parameters["n_boot"].default == 10_000
    assert inspect.signature(study49.evaluate).parameters["n_boot"].default == 10_000


def test_la_cola_usa_10000_remuestreos(tmp_path, monkeypatch):
    """`tbot research study49` llama a `run()` sin n_boot: la evaluación usa los 10 000 remuestreos del pre-registro."""
    vistos = []

    def espia(df, n_boot=None):
        vistos.append(n_boot)
        return _evaluate_por_conteo(0)(df)

    monkeypatch.setattr(study49, "evaluate", espia)
    d = _diario(tmp_path, "2027-01-18", por_dia=1)
    assert study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-01-19 10:00", tz="UTC"), log=lambda *_: None)
    assert vistos == [10_000]


def _df(p, res=None, inicio="2026-11-02"):
    """Señales ya cargadas (como las devuelve load_signals), una por hora."""
    p = np.asarray(p, float)
    res = np.ones(len(p)) if res is None else np.asarray(res, float)
    return pd.DataFrame({"vela": pd.date_range(inicio, periods=len(p), freq="h", tz="UTC"), "res": res, "p": p})


def test_evaluate_pasa_equilibrio_pago_y_remuestreos(monkeypatch):
    """Cada hipótesis se juzga con equilibrio 1/1,85, pago 0,85 y n_boot remuestreos (10 000 por defecto); lo
    informativo con p ≥ 0,60 (0,60 justo entra) usa min(n_boot, 2000)."""
    llamadas = []

    def espia(res, times, rate, be, payout, n_boot):
        llamadas.append((len(res), be, payout, n_boot))
        return {"base": {"operaciones": 0}, "tomadas": {"operaciones": 0}, "saltadas": {"operaciones": 0},
                "diferencia_acierto": {"diferencia": 0.0, "lo": 0.0, "hi": 0.0}}

    monkeypatch.setattr(study49, "evaluate_filter", espia)
    df = _df([0.59, 0.60, 0.61, 0.5999])
    study49.evaluate(df)
    assert llamadas == [(4, 1 / 1.85, 0.85, 10_000), (2, 1 / 1.85, 0.85, 2000)] * 2  # H49a y H49b
    llamadas.clear()
    rep = study49.evaluate(df, n_boot=150)
    assert [c[3] for c in llamadas] == [150, 150, 150, 150]
    assert all(h["informativo_p060"] is not None for h in rep["hipotesis"].values())


@pytest.mark.parametrize("lo,dif,ev_t,nt,ns,esperado", [
    (1e-9, 0.020, 0.031, 300, 300, (True, True, True)),  # 300 justas valen
    (0.0, 0.020, 0.031, 300, 300, (False, True, True)),  # límite inferior 0: no pasa (> 0 estricto)
    (-0.004, 0.020, 0.031, 300, 300, (False, True, True)),  # diferencia positiva con límite negativo: no basta
    (1e-9, 0.020, 0.030, 300, 300, (True, False, True)),  # EV de las tomadas igual al de la base: no pasa
    (1e-9, 0.020, 0.031, 0, 300, (True, False, False)),  # sin tomadas no hay EV que comparar
    (1e-9, 0.020, 0.031, 299, 300, (True, True, False)),
    (1e-9, 0.020, 0.031, 300, 299, (True, True, False)),
])
def test_criterios_estrictos(monkeypatch, lo, dif, ev_t, nt, ns, esperado):
    """Criterios del pre-registro: (1) el LÍMITE INFERIOR del intervalo de la diferencia > 0 (no la diferencia puntual,
    y 0 no basta); (2) EV de las tomadas > EV de la base (estricto); (3) ≥ 300 tomadas y ≥ 300 saltadas. Informativo:
    la ganancia total de la base y de las tomadas es EV × operaciones."""
    def falso(res, times, rate, be, payout, n_boot):
        return {"base": {"operaciones": 900, "ev": 0.030}, "tomadas": {"operaciones": nt, "ev": ev_t},
                "saltadas": {"operaciones": ns, "ev": -0.010},
                "diferencia_acierto": {"diferencia": dif, "lo": lo, "hi": 0.05}}

    monkeypatch.setattr(study49, "evaluate_filter", falso)
    rep = study49.evaluate(_df([0.58] * 6))
    for h in rep["hipotesis"].values():
        assert tuple(h["criterios"][k] for k in ("diferencia_ic", "ev", "min_300")) == esperado
        assert h["pasa"] == all(esperado)
        assert h["ganancia_total"] == pytest.approx({"base": 0.030 * 900, "tomadas": ev_t * nt})


def test_racha_exactamente_en_el_equilibrio_se_toma(monkeypatch):
    """«≥ 54,05 %» incluye la igualdad: una racha igual al equilibrio (1/1,85) se toma; un pelo por debajo, 0,535 o
    0,53 se saltan; sin racha (NaN) queda fuera de la muestra común. (La racha real es un cociente de enteros: 20/37
    queda, en coma flotante, un pelo POR ENCIMA de 1/1,85, así que también se toma.)"""
    be = 1 / 1.85
    assert 20 / 37 >= be
    rate = np.array([np.nan, be, np.nextafter(be, 0), 0.535, 0.53, 20 / 37, 1.0])
    df = _df([0.58] * 7, res=[1, -1, 1, 1, 1, -1, 1])
    monkeypatch.setattr(study49, "streak_rates", lambda *a: (rate, rate))
    rep = study49.evaluate(df, n_boot=50)
    for h in rep["hipotesis"].values():
        assert h["muestra_comun"] == 6
        assert (h["tomadas"]["operaciones"], h["tomadas"]["aciertos"]) == (3, 1)  # be, 20/37 y 1,0
        assert (h["saltadas"]["operaciones"], h["saltadas"]["aciertos"]) == (3, 3)


def test_racha_h49a_de_540_se_salta_y_de_542_se_toma():
    """Con la racha real (sin trucos): señales cada 3 min, así que en cada una ya están resueltas todas las anteriores.
    En la señal 500 la racha H49a es 270/500 = 54,0 % < 54,05 % → se salta; en la 501, 271/500 = 54,2 % → se toma.
    Antes de 500 resueltas no hay racha H49a."""
    n = 502
    res = np.full(n, -1.0)
    res[1:271] = 1.0  # 270 ganadas entre las 500 primeras (la 0 pierde)
    res[500] = 1.0
    df = pd.DataFrame({"vela": pd.date_range("2026-10-26", periods=n, freq="3min", tz="UTC"), "res": res, "p": 0.58})
    h = study49.evaluate(df, n_boot=50)["hipotesis"]["H49a"]
    assert h["muestra_comun"] == 2
    assert (h["tomadas"]["operaciones"], h["tomadas"]["aciertos"]) == (1, 0)  # la 501 (pierde)
    assert (h["saltadas"]["operaciones"], h["saltadas"]["aciertos"]) == (1, 1)  # la 500 (gana)


def test_carga_bordes_de_la_ventana(tmp_path):
    """Pre-registro: velas de 2026-10-26 00:00 a 2027-01-18 23:59 UTC. START entra; END (2027-01-19 00:00) ya no; con la
    ventana ampliada, el corte `end` tampoco entra. Sin resultado válido («gana», «pierde» o «empate»), fuera; una vela
    repetida cuenta una sola vez. Las filas pueden llegar desordenadas (aquí, el archivo que se lee primero trae las
    velas más nuevas y cada archivo va al revés): salen en orden de vela, que es el orden con el que se numeran las
    semanas del bootstrap (con la semilla fija, otro orden daría otro intervalo)."""
    filas = [("2026-10-25T23:59:00+00:00", "gana"), ("2026-10-26T00:00:00+00:00", "pierde"),
             ("2026-10-26T00:00:00+00:00", "pierde"), ("2026-11-01T10:00:00+00:00", None),
             ("2026-11-01T11:00:00+00:00", "anulada"), ("2027-01-18T23:59:00+00:00", "empate"),
             ("2027-01-19T00:00:00+00:00", "gana"), ("2027-01-25T23:59:00+00:00", "gana"),
             ("2027-01-26T00:00:00+00:00", "gana")]
    d = tmp_path / "btc"
    d.mkdir()
    for nombre, parte in (("a.jsonl", filas[5:]), ("b.jsonl", filas[:5])):
        (d / nombre).write_text("".join(json.dumps({"vela": v, "resultado": r, "p": 0.58, "umbral_060": False,
                                                    "modelo": study49.MODELO}) + "\n" for v, r in parte[::-1]), encoding="utf-8")

    def velas(df):
        return [f"{v:%Y-%m-%d %H:%M}" for v in df["vela"]]

    base = study49.load_signals(d)
    assert velas(base) == ["2026-10-26 00:00", "2027-01-18 23:59"] and base["res"].tolist() == [-1.0, 0.0]
    ampliada = study49.load_signals(d, study49.END + pd.Timedelta(days=7))
    assert velas(ampliada) == ["2026-10-26 00:00", "2027-01-18 23:59", "2027-01-19 00:00", "2027-01-25 23:59"]


def test_tramo_seguido_empieza_en_start_y_no_pasa_del_tope(tmp_path):
    """`_last_contiguous_end` (también lo usa el Estudio 58) mide los días seguidos desde START y nunca más allá del
    tope: con el registro completo hasta mayo, el fin es END_MAX (2027-04-26, el primer día que ya no entra en la
    ventana), no un día después; si falta un día antes, ese día; si falta START, el tramo está vacío (fin = START)."""
    d = _diario(tmp_path, "2027-05-02", por_dia=0)
    assert study49._last_contiguous_end(d) == study49.END_MAX == pd.Timestamp("2027-04-26", tz="UTC")
    (d / "2027-04-25.jsonl").unlink()
    assert study49._last_contiguous_end(d) == pd.Timestamp("2027-04-25", tz="UTC")
    (d / "2026-10-26.jsonl").unlink()
    assert study49._last_contiguous_end(d) == study49.START


# --- lo informativo del pre-registro (revisión del 2026-12-08) -------------------------------------------------------

def test_informativo_p060_usa_la_racha_de_cada_senal(monkeypatch):
    """Pre-registro: «lo mismo con p ≥ 0,60» (informativo). Es el mismo filtro sobre esas señales, cada una con SU racha
    (la calculada con todas las señales base). Aquí 5 de 8 señales tienen p ≥ 0,60 (0,60 justo entra): una sin racha
    (fuera de la muestra común), tres con racha ≥ equilibrio (se toman: ganan 1) y una por debajo (se salta: gana)."""
    be = 1 / 1.85
    rate = np.array([be, 0.50, np.nan, 0.60, 0.70, 0.50, 0.55, np.nan])
    monkeypatch.setattr(study49, "streak_rates", lambda *a: (rate, rate))
    df = _df([0.61, 0.59, 0.60, 0.70, 0.40, 0.65, 0.60, 0.10], res=[1, -1, 1, -1, 1, 1, -1, 1])
    rep = study49.evaluate(df, n_boot=50)
    for h in rep["hipotesis"].values():
        assert h["muestra_comun"] == 6
        info = h["informativo_p060"]
        assert info["muestra_comun"] == 4
        assert (info["tomadas"]["operaciones"], info["tomadas"]["aciertos"]) == (3, 1)
        assert (info["saltadas"]["operaciones"], info["saltadas"]["aciertos"]) == (1, 1)


def test_persistencia_semanal_de_todas_las_senales_base():
    """Informativo del pre-registro («persistencia semanal»): con TODAS las señales base (también las que el filtro
    salta), el acierto de cada semana ISO con al menos 100 señales sin empate, su mínimo y máximo y la correlación de
    cada semana con la siguiente. Aquí 5 semanas de 100 decididas (más 3 empates cada una) y una sexta con 99 (todas
    ganadas), que no cuenta."""
    semanas = [(50, 100), (60, 100), (55, 100), (70, 100), (45, 100), (99, 99)]
    velas, res = [], []
    for i, (ganadas, decididas) in enumerate(semanas):
        lunes = pd.Timestamp("2026-11-02", tz="UTC") + pd.Timedelta(days=7 * i)
        velas += [lunes + pd.Timedelta(minutes=90 * j) for j in range(decididas + 3)]
        res += [1.0] * ganadas + [-1.0] * (decididas - ganadas) + [0.0] * 3
    df = pd.DataFrame({"vela": pd.DatetimeIndex(velas), "res": res, "p": 0.58})
    pers = study49.evaluate(df, n_boot=20)["persistencia"]
    x = [0.50, 0.60, 0.55, 0.70, 0.45]
    assert pers["semanas"] == 5
    assert pers["acierto_semanal_min_max"] == pytest.approx([0.45, 0.70])
    assert pers["correlacion_semana_siguiente"] == pytest.approx(float(np.corrcoef(x[:-1], x[1:])[0, 1]))


# --- auditoría de mutaciones (2026-12-08): bordes que las pruebas anteriores dejaban pasar ----------------------------

@pytest.mark.parametrize("nt,ns", [(450, 200), (200, 450), (600, 0), (299, 301)])
def test_minimo_300_en_cada_grupo_no_en_la_suma(monkeypatch, nt, ns):
    """Criterio 3 del pre-registro: ≥ 300 tomadas Y ≥ 300 saltadas, cada grupo por su cuenta. Que entre los dos sumen
    600 o más no basta (450 + 200, 600 + 0, 299 + 301): sin el mínimo no pasa aunque los otros dos criterios se cumplan."""
    def falso(res, times, rate, be, payout, n_boot):
        return {"base": {"operaciones": nt + ns, "ev": 0.030}, "tomadas": {"operaciones": nt, "ev": 0.031},
                "saltadas": {"operaciones": ns, "ev": -0.010},
                "diferencia_acierto": {"diferencia": 0.020, "lo": 0.001, "hi": 0.05}}

    monkeypatch.setattr(study49, "evaluate_filter", falso)
    for h in study49.evaluate(_df([0.58] * 6))["hipotesis"].values():
        assert h["criterios"] == {"diferencia_ic": True, "ev": True, "min_300": False} and h["pasa"] is False


def test_la_racha_solo_cuenta_las_velas_de_hasta_t_menos_3_min():
    """Pre-registro: para la señal de la vela t solo cuentan las señales base con vela ≤ t − 3 min (el contrato vence a
    más tardar a los 2 min). Con una señal por minuto, en la señal i están resueltas las de índice ≤ i − 3 (i − 2 en
    total): H49a (500 resueltas) se define recién en la 502 y H49b (≥ 50) en la 52; con «≤ t − 2 min» serían la 501 y
    la 51. (Las pruebas con señales cada 3 min o más no distinguen 2 de 3 min.)"""
    n = 503
    res = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    df = pd.DataFrame({"vela": pd.date_range("2026-11-02", periods=n, freq="min", tz="UTC"), "res": res, "p": 0.58})
    hip = study49.evaluate(df, n_boot=20)["hipotesis"]
    assert hip["H49a"]["muestra_comun"] == 1
    assert hip["H49b"]["muestra_comun"] == n - 52


def test_ev_de_tomadas_y_base_con_pago_85_y_empate_reembolsado(monkeypatch):
    """Criterio 2 del pre-registro: EV por operación con pago 85 % y empate reembolsado (gana +0,85, pierde −1, empate
    0), de las tomadas y de la base (la muestra común: la señal sin racha no cuenta); ganancia total = EV × operaciones."""
    rate = np.array([0.60, 0.60, 0.60, 0.60, 0.50, 0.50, 0.50, 0.50, np.nan])
    monkeypatch.setattr(study49, "streak_rates", lambda *a: (rate, rate))
    rep = study49.evaluate(_df([0.58] * 9, res=[1, 1, -1, 0, 1, -1, -1, 0, 1]), n_boot=50)
    for h in rep["hipotesis"].values():
        assert h["tomadas"]["ev"] == pytest.approx((2 * 0.85 - 1) / 4)
        assert h["saltadas"]["ev"] == pytest.approx((0.85 - 2) / 4)
        assert h["base"]["ev"] == pytest.approx((3 * 0.85 - 3) / 8) and h["base"]["operaciones"] == 8
        assert h["criterios"]["ev"]
        assert h["ganancia_total"] == pytest.approx({"base": 3 * 0.85 - 3, "tomadas": 2 * 0.85 - 1})


def test_el_conteo_del_mensaje_son_operaciones_nunca_aciertos(tmp_path, monkeypatch):
    """Muestra incompleta: el mensaje solo dice CUÁNTAS tomadas y saltadas hay en cada hipótesis, nunca cuántas acertaron
    (el registro sigue sellado para quien lea la salida de la cola)."""
    d = _diario(tmp_path, "2027-01-18", por_dia=1)

    def falso(df, n_boot=0):
        def hip(nt, wt, ns, ws):
            return {"tomadas": {"operaciones": nt, "aciertos": wt}, "saltadas": {"operaciones": ns, "aciertos": ws},
                    "criterios": {"min_300": False}, "pasa": False}
        return {"senales": len(df), "hipotesis": {"H49a": hip(123, 71, 45, 19), "H49b": hip(150, 88, 30, 13)}}

    monkeypatch.setattr(study49, "evaluate", falso)
    msgs = []
    assert study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-01-19 10:00", tz="UTC"), log=msgs.append) == {}
    m = CONTEO.fullmatch(msgs[0])
    assert len(msgs) == 1 and m and m.groups()[1:5] == ("123", "45", "150", "30")
    assert not re.search(r"\b(71|19|88|13)\b", msgs[0])


def test_la_evaluacion_unica_mira_resultado_json_no_la_carpeta(tmp_path, monkeypatch):
    """«Ya se evaluó» solo si existe resultado.json (es lo que mira la CLI para el código 0): una carpeta de salida sin
    ese archivo (creada por git, por la cola o por una corrida que no llegó a escribir) no cuenta y no la bloquea."""
    d = _diario(tmp_path, "2027-01-18", por_dia=1)
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(0))
    out = tmp_path / "o"
    out.mkdir()
    (out / ".gitkeep").write_text("", encoding="utf-8")
    rep = study49.run(d, out, hoy=pd.Timestamp("2027-01-19 10:00", tz="UTC"), log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-01-18"] and (out / "resultado.json").exists()


def test_ya_evaluado_es_lo_primero_aunque_falten_dias(tmp_path, monkeypatch):
    """Con resultado.json ya escrito, el único mensaje es «ya se evaluó», aunque falte un día del registro (camino de la
    cola: exigir_completo=True), y no se carga ni se evalúa nada."""
    d = _diario(tmp_path, "2027-01-18", por_dia=1, saltar=("2026-12-25",))
    out = tmp_path / "o"
    out.mkdir()
    (out / "resultado.json").write_text("{}", encoding="utf-8")
    for fn in ("load_signals", "evaluate"):
        monkeypatch.setattr(study49, fn, _nada)
    msgs = []
    assert study49.run(d, out, hoy=pd.Timestamp("2027-01-25", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith("Estudio 49: ya se evaluó")
    assert (out / "resultado.json").read_text(encoding="utf-8") == "{}"


def test_rejilla_completa_hasta_el_tope(tmp_path, monkeypatch):
    """La rejilla de la nota del 2026-12-06, entera: cortes (exclusivos) END + 7·k días para k = 0…13 y, al final,
    END_MAX = 2027-04-26 (el último tramo es de 6 días); si el mínimo nunca llega, se evalúa en el tope. El espía
    corta a los 16 cortes, para que una ampliación que deja de avanzar falle aquí en vez de colgar la cola."""
    d = _diario(tmp_path, "2027-04-25", por_dia=1)
    real, cortes = study49.load_signals, []

    def espia(reg_dir, end=study49.END):
        cortes.append(end)
        assert len(cortes) <= 16, "la ampliación no avanza"
        return real(reg_dir, end)

    monkeypatch.setattr(study49, "load_signals", espia)
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(10**6))
    rep = study49.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-05-02", tz="UTC"), log=lambda *_: None)
    assert cortes == [study49.END + pd.Timedelta(days=7 * k) for k in range(14)] + [study49.END_MAX]
    assert rep["ventana"] == ["2026-10-26", "2027-04-25"] and rep["senales"] == 182


# --- revisión del 2026-12-08: hallazgos de la auditoría de pruebas ---------------------------------------------------

@pytest.mark.parametrize("modulo", ["study49", "study58"])
def test_registro_sin_ninguna_senal_da_el_conteo_y_no_falla(tmp_path, modulo):
    """Con todos los días registrados pero sin ninguna señal, la carga devuelve una tabla vacía CON la columna «res» y
    el evaluador informa el conteo 0 (muestra incompleta) en vez de fallar con KeyError (antes: código 1, FALLÓ)."""
    from tradingbot.research import study58

    m = {"study49": study49, "study58": study58}[modulo]
    d = _diario(tmp_path, "2027-01-18", por_dia=0)
    assert list(study49.load_signals(d).columns)[-1] == "res" and study49.load_signals(d).empty
    msgs = []
    assert m.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-01-19 10:00", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and "aún no hay" in msgs[0] and not (tmp_path / "o").exists()


def test_solo_cuentan_las_senales_del_modelo_congelado(tmp_path):
    """Como en los Estudios 16 y 21: una fila de otro modelo en la carpeta del registro no entra en 49 ni en 58."""
    d = tmp_path / "btc"
    d.mkdir()
    filas = [{"vela": "2026-11-02T10:07:00+00:00", "resultado": "gana", "p": 0.58, "umbral_060": False,
              "modelo": study49.MODELO},
             {"vela": "2026-11-02T11:07:00+00:00", "resultado": "pierde", "p": 0.58, "umbral_060": False,
              "modelo": "otro"}]
    (d / "2026-11-02.jsonl").write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
    df = study49.load_signals(d)
    assert list(df["modelo"]) == [study49.MODELO] and list(df["res"]) == [1.0]
    assert study49.MODELO == "BTCUSDT-anticipada-k50-L10-35b764"


def test_informativo_p060_usa_la_marca_exacta(monkeypatch):
    """Nota 4 del 2026-12-08 (docs/01), extendida a 49 y 58: «p ≥ 0,60» es la marca `umbral_060` del registro
    (probabilidad sin redondear); una p guardada como 0,6 con la marca en False (p real 0,59996) no entra."""
    rate = np.full(4, 0.70)
    monkeypatch.setattr(study49, "streak_rates", lambda *a: (rate, rate))
    df = _df([0.6, 0.6, 0.6, 0.6])
    df["umbral_060"] = [False, False, False, False]
    assert all(h["informativo_p060"] is None for h in study49.evaluate(df, n_boot=20)["hipotesis"].values())
    df["umbral_060"] = [True, False, True, None]  # sin marca: se usa la p guardada (0,6 → entra)
    info = study49.evaluate(df, n_boot=20)["hipotesis"]["H49a"]["informativo_p060"]
    assert info["tomadas"]["operaciones"] == 3


# --- revisión independiente del 2026-12-09: días perdidos de FUERA de la muestra ------------------------------------
# Ninguna prueba ponía en perdidos.txt un día posterior al final de la muestra: llevar el final de la ventana de
# `perdidos_en` a END_MAX, al fin de abril o a 2099 pasaba toda la batería (nota común 6 de docs/01 y regla 2 de
# docs/10: el informe lista solo los días perdidos «de su muestra», que acaba donde acabe la ampliación).

@pytest.mark.parametrize("caso,hoy,minimo,dentro,fuera,ventana,senales", [
    # base: la muestra cierra el 2027-01-18 (perdido: entra); fuera, el día siguiente, uno de febrero y uno posterior
    # al último día del tope (2027-04-25)
    ("base", "2027-05-20 10:00", 0, ["2026-12-25", "2027-01-18"], ["2026-10-25", "2027-01-19", "2027-02-01",
                                                                    "2027-05-03"], "2027-01-18", 83),
    # ampliada: 1 señal por día y mínimo 87 → corte 2027-01-25 (el perdido 2027-01-24 entra); fuera, el día siguiente
    # al corte y uno de febrero
    ("ampliada", "2027-03-01 10:00", 87, ["2027-01-24"], ["2026-10-25", "2027-01-26", "2027-02-10"], "2027-01-25", 91),
])
def test_el_informe_solo_lista_los_dias_perdidos_de_su_muestra(tmp_path, monkeypatch, caso, hoy, minimo, dentro,
                                                                 fuera, ventana, senales):
    """La evaluación se retrasa y mientras tanto el registro diario (hasta ayer, sin archivo los días perdidos) declara
    perdidos días POSTERIORES al final de la muestra, el primero justo al día siguiente; también hay uno ANTERIOR al
    inicio (2026-10-25). El informe y resultado.json nombran exactamente los de dentro."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    d = _diario(tmp_path, f"{hoy - pd.Timedelta(days=1):%Y-%m-%d}", por_dia=1, saltar=tuple(dentro + fuera))
    _declarar_perdidos(d, *fuera, *dentro)
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(minimo))
    rep = study49.run(d, tmp_path / "o", hoy=hoy, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", ventana] and rep["senales"] == senales, caso
    assert rep["dias_perdidos"] == dentro, caso
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == dentro


# --- verificación independiente del 2026-12-12 (verif-dp): los extremos de cada tipo de muestra y el orden ------------

@pytest.mark.parametrize("caso,hoy,minimo,dentro,fuera,ventana,senales", [
    # base: perdidos el PRIMER día (2026-10-26) y el último (2027-01-18)
    ("base", "2027-05-20 10:00", 0, ["2026-10-26", "2027-01-18"], ["2026-10-25", "2027-01-19"], "2027-01-18", 83),
    # ampliada: 1 señal por día y mínimo 87; el corte 2027-01-25 llega con 91 y su ÚLTIMO día está perdido
    ("ampliada", "2027-03-01 10:00", 87, ["2027-01-25"], ["2027-01-26"], "2027-01-25", 91),
    # tope: nunca llega al mínimo; perdido el último día del tope (2027-04-25) y también el siguiente (2027-04-26)
    ("tope", "2027-05-20 10:00", 10**6, ["2027-04-25"], ["2027-04-26"], "2027-04-25", 181),
])
def test_el_informe_incluye_los_extremos_de_su_muestra_en_orden(tmp_path, monkeypatch, caso, hoy, minimo, dentro,
                                                                  fuera, ventana, senales):
    """El primer día de la muestra y el ÚLTIMO de cada tipo de muestra (base, ampliada en la rejilla y tope) cuentan si
    están perdidos; el día siguiente al final, no. perdidos.txt en orden inverso: el informe los da ordenados."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    d = _diario(tmp_path, f"{hoy - pd.Timedelta(days=1):%Y-%m-%d}", por_dia=1, saltar=tuple(dentro + fuera))
    _declarar_perdidos(d, *sorted(dentro + fuera, reverse=True))
    monkeypatch.setattr(study49, "evaluate", _evaluate_por_conteo(minimo))
    rep = study49.run(d, tmp_path / "o", hoy=hoy, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", ventana] and rep["senales"] == senales, caso
    assert rep["dias_perdidos"] == dentro, caso
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == dentro
