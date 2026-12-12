"""Estudio 58: sello, definición de M5 y prueba con datos sintéticos (nunca con el registro real).

Las pruebas «corrección 2026-12-06» fijan el camino de la cola: si faltan días, {} y se repite; la ampliación en una
rejilla FIJA (cortes END + 7·k días, el último en END_MAX); el tope; el sello antes de tocar el registro; el mensaje de
solo conteo y el código de salida de la CLI.

Las de la «revisión 2026-12-08» fijan los días perdidos (`perdidos.txt` cuenta como registrado y sin señales) y el
mensaje que nombra el día que falta y su atraso; las de «constantes y bordes» (hallazgo B-2) fijan el estadístico del
pre-registro (docs/01, 2026-11-10): bootstrap de días UTC, semilla 12345, 10 000 remuestreos, p = (nº D* ≤ 0 + 1)/(B + 1),
IC por percentiles 2,5/97,5, p < 0,05 estricto y EV de «solo O» > EV de todas estricto.
"""

import inspect
import json
import re

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.research import dias_perdidos, study49, study58

# Mensaje de muestra incompleta: solo un entero (nunca tasas ni criterios), el último día contado y el siguiente corte.
_INICIO = (r"Estudio 58: aún no hay 500 señales M5 sin empate hasta el (\d{4}-\d{2}-\d{2}) \((\d+)\)\. "
           r"No se evaluó: el siguiente corte de la ampliación \(de 7 en 7 días\) es el (\d{4}-\d{2}-\d{2})")
CONTEO = re.compile(_INICIO + r" y aún no está registrado\.")
# Revisión del 2026-12-08: si el corte no llega porque FALTA el archivo de un día ya terminado, el mensaje nombra ese día
# y su atraso; con más de 3 días de atraso lleva «::error::» delante y, al final, la regla de los días perdidos.
PISTA = (" Si la fuente nunca lo publica, a los 14 días se declara perdido en perdidos.txt de esa carpeta "
         "(docs/10, «días perdidos»).")
CONTEO_FALTA = re.compile(r"(::error::)?" + _INICIO + r", pero falta el archivo del registro del (\d{4}-\d{2}-\d{2}) "
                          r"\((\d+) días de atraso\)\.(" + re.escape(PISTA) + r")?")


def _falta(msg):
    """(último día contado, conteo M5, corte, día que falta, atraso) del mensaje «falta el archivo». Exige «::error::» y
    la regla de los días perdidos justo cuando el atraso pasa de 3 días, y ninguna de las dos si no."""
    m = CONTEO_FALTA.fullmatch(msg)
    assert m, msg
    a = int(m.group(6))
    assert (m.group(1) is not None) == (m.group(7) is not None) == (a > 3), msg
    return m.group(2), m.group(3), m.group(4), m.group(5), a


def _write(tmp_path, n=6000, gap=0.06, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-10-26", periods=n, freq="7min", tz="UTC")
    m5 = study58.entry_m5(t)
    win = rng.random(n) < np.where(m5, 0.56 - gap, 0.56)
    res = np.where(rng.random(n) < 0.05, "empate", np.where(win, "gana", "pierde"))
    d = tmp_path / "btc"
    d.mkdir()
    with open(d / "x.jsonl", "w", encoding="utf-8") as f:
        for ti, r in zip(t, res):
            f.write(json.dumps({"vela": ti.isoformat(), "resultado": str(r), "p": 0.61, "umbral_060": True,
                                "modelo": study49.MODELO}) + "\n")
    return d


def test_entrada_m5_es_el_minuto_siguiente():
    t = pd.DatetimeIndex(["2026-11-01 10:04", "2026-11-01 10:05", "2026-11-01 10:59", "2026-11-01 10:14"], tz="UTC")
    assert study58.entry_m5(t).tolist() == [True, False, True, True]
    assert study58.entry_quarter(t).tolist() == [False, False, True, True]


def test_sellado_no_evalua(tmp_path):
    """Sello del registro (SELLO = 2027-01-19 00:00 UTC): antes, SystemExit; desde ese instante justo ya se puede (aquí,
    con el registro vacío, solo el aviso de los 85 días que faltan)."""
    with pytest.raises(SystemExit, match="sellado"):
        study58.run(tmp_path, tmp_path / "o", hoy=pd.Timestamp("2027-01-18", tz="UTC"))
    msgs = []
    assert study58.run(tmp_path, tmp_path / "o", hoy=pd.Timestamp("2027-01-19", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and "faltan 85 días" in msgs[0] and not (tmp_path / "o").exists()


def _nada(*a, **k):
    raise AssertionError("no debía llegar aquí")


def test_faltan_dias_no_evalua(tmp_path, monkeypatch):
    """Corrección 2026-12-06: sin un día del registro no se evalúa ni se lee nada; {} → la cola repite (código 3)."""
    d = tmp_path / "btc"
    d.mkdir()
    for day in pd.date_range(study58.START, study58.END, freq="D", inclusive="left"):
        if day != pd.Timestamp("2026-12-25", tz="UTC"):
            (d / f"{day:%Y-%m-%d}.jsonl").write_text("", encoding="utf-8")
    for fn in ("load_signals", "evaluate", "_last_contiguous_end"):
        monkeypatch.setattr(study58, fn, _nada)
    msgs = []
    assert study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-01-20", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and "faltan 1 días" in msgs[0] and "No se evaluó" in msgs[0]
    # revisión 2026-12-08: el aviso es el de research/dias_perdidos.py, con el atraso contado desde HOY (el 2026-12-25
    # terminó el 2026-12-26: 25 días el 2027-01-20 → «::error::» y la regla de los días perdidos)
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 58", ["2026-12-25"], pd.Timestamp("2027-01-20", tz="UTC"))]
    assert msgs[0].startswith("::error::Estudio 58: faltan 1 días en el registro (2026-12-25); el más viejo, 2026-12-25, "
                              "lleva 25 días de atraso. No se evaluó")
    assert msgs[0].endswith(PISTA)
    assert not (tmp_path / "o").exists()


def test_detecta_brecha_sintetica(tmp_path):
    d = _write(tmp_path, gap=0.08)
    rep = study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=300,
                      log=lambda *_: None, exigir_completo=False)
    h = rep["H58"]
    assert h["D"] > 0 and h["criterios"]["p"] and h["criterios"]["min_500"]
    assert (tmp_path / "o" / "resultado.json").exists()
    assert rep["ventana"] == ["2026-10-26", "2027-01-18"] and "veredicto" not in h  # completa en la base
    assert rep["dias_perdidos"] == []  # revisión 2026-12-08: el informe los lista
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == []


def test_sin_brecha_no_pasa_normalmente(tmp_path):
    d = _write(tmp_path, gap=-0.04, seed=1)
    rep = study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=300,
                      log=lambda *_: None, exigir_completo=False)
    assert not rep["H58"]["pasa"]


def test_una_sola_evaluacion_sin_segunda_mirada(tmp_path, monkeypatch):
    """Revisión del 2026-12-06: si ya existe resultado.json, ni se recalcula ni se muestra nada."""
    d = _write(tmp_path)
    out = tmp_path / "o"
    study58.run(d, out, hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=300, log=lambda *_: None,
                exigir_completo=False)
    antes = (out / "resultado.json").read_text(encoding="utf-8")

    def nada(*a, **k):
        raise AssertionError("segunda mirada")

    monkeypatch.setattr(study58, "evaluate", nada)
    monkeypatch.setattr(study58, "load_signals", nada)
    msgs = []
    assert study58.run(d, out, hoy=pd.Timestamp("2027-02-02", tz="UTC"), log=msgs.append, exigir_completo=False) == {}
    assert len(msgs) == 1 and "ya se evaluó" in msgs[0]
    assert (out / "resultado.json").read_text(encoding="utf-8") == antes


def test_muestra_incompleta_solo_informa_el_conteo(tmp_path):
    """Pre-registro: si no hay 500 M5, se amplía; mientras tanto solo el conteo, sin criterios ni archivo."""
    d = _write(tmp_path, n=600)
    msgs = []
    rep = study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=300, log=msgs.append,
                      exigir_completo=False)
    assert rep == {} and not (tmp_path / "o").exists()
    assert len(msgs) == 1 and "No se evaluó" in msgs[0] and "M5" in msgs[0]
    assert "pasa" not in msgs[0] and "D=" not in msgs[0] and "p=" not in msgs[0]
    m = CONTEO.fullmatch(msgs[0])  # sin exigir el registro completo no hay «día que falta»: el corte aún no termina
    assert m and (m.group(1), m.group(3)) == ("2027-01-25", "2027-02-01")


# --- corrección 2026-12-06 ------------------------------------------------------------------------------------------

def _diario(tmp_path, hasta, m5_por_dia=2, o_por_dia=4, saltar=(), seed=0):
    """Registro diario sintético como el real: un archivo por día de START a `hasta` (incluido), salvo `saltar`. Por
    día, `m5_por_dia` señales que entran en una marca de 5 min (vela :04 → entrada :05) y `o_por_dia` que no; sin
    empates."""
    rng = np.random.default_rng(seed)
    d = tmp_path / "btc"
    d.mkdir(parents=True)
    for dia in pd.date_range(study58.START, pd.Timestamp(hasta, tz="UTC"), freq="D"):
        if f"{dia:%Y-%m-%d}" in saltar:
            continue
        velas = sorted([dia + pd.Timedelta(minutes=60 * j + 4) for j in range(m5_por_dia)]
                       + [dia + pd.Timedelta(minutes=60 * j + 31) for j in range(o_por_dia)])
        filas = [{"vela": v.isoformat(), "resultado": "gana" if rng.random() < 0.55 else "pierde", "p": 0.58,
                  "umbral_060": False, "modelo": study49.MODELO} for v in velas]
        (d / f"{dia:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
    return d


@pytest.mark.parametrize("hoy,hasta", [("2027-01-19 15:00", "2027-01-18"), ("2027-01-20 10:00", "2027-01-19")])
def test_camino_de_la_cola_muestra_corta_solo_conteo(tmp_path, hoy, hasta):
    """Como en la cola (exigir_completo=True, registro completo hasta ayer) con muestra corta: {} y nada escrito."""
    d = _diario(tmp_path, hasta)
    msgs = []
    assert study58.run(d, tmp_path / "o", hoy=pd.Timestamp(hoy, tz="UTC"), n_boot=50, log=msgs.append) == {}
    assert not (tmp_path / "o").exists()
    assert len(msgs) == 1 and "No se evaluó" in msgs[0]
    m = CONTEO.fullmatch(msgs[0])  # solo un entero: ni aciertos ni criterios
    assert m and m.groups() == ("2027-01-18", str(2 * 85), "2027-01-25")


def test_rejilla_fija_no_depende_del_dia_de_la_corrida(tmp_path):
    """Con 5 M5 por día: 425 en la base, 460 hasta el 2027-01-25, 495 hasta el 2027-02-01 y 530 hasta el 2027-02-08; las
    500 se alcanzan con la ventana hasta el 2027-02-02, entre dos cortes. Se evalúa siempre en el corte 2027-02-08, sea
    cual sea el día de la corrida; antes, solo el conteo (la versión anterior evaluaba hasta «ayer»)."""
    d = _diario(tmp_path, "2027-03-01", m5_por_dia=5)
    for i, hoy in enumerate(("2027-02-09 10:00", "2027-02-10 10:00", "2027-03-01 10:00")):
        rep = study58.run(d, tmp_path / f"o{i}", hoy=pd.Timestamp(hoy, tz="UTC"), n_boot=50, log=lambda *_: None)
        assert rep, f"{hoy}: no evaluó en el corte ya registrado"
        assert rep["ventana"] == ["2026-10-26", "2027-02-08"] and rep["H58"]["m5_sin_empate"] == 530, hoy
    for hoy in ("2027-02-03 10:00", "2027-02-05 10:00", "2027-02-08 23:59"):
        msgs = []
        assert study58.run(d, tmp_path / "x", hoy=pd.Timestamp(hoy, tz="UTC"), n_boot=50, log=msgs.append) == {}, hoy
        m = CONTEO.fullmatch(msgs[0])
        assert len(msgs) == 1 and m and m.groups() == ("2027-02-01", "495", "2027-02-08"), msgs
    assert not (tmp_path / "x").exists()


def test_un_dia_sin_registrar_tras_la_base_detiene_la_ampliacion(tmp_path):
    """La ampliación solo usa días seguidos ya registrados: si falta el 2027-01-30, no se llega al corte 2027-02-01. El
    mensaje nombra el día que falta y su atraso (terminó el 2027-01-31: 20 días el 2027-02-20 → «::error::»)."""
    d = _diario(tmp_path, "2027-03-01", m5_por_dia=5, saltar=("2027-01-30",))
    msgs = []
    assert study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-20", tz="UTC"), n_boot=50, log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith("::error::Estudio 58: aún no hay 500 señales M5")
    assert _falta(msgs[0]) == ("2027-01-25", "460", "2027-02-01", "2027-01-30", 20)
    assert not (tmp_path / "o").exists()
    (d / "2027-01-30.jsonl").write_text("", encoding="utf-8")  # el registro diario lo completa: ahora sí
    rep = study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-20", tz="UTC"), n_boot=50, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-02-08"] and (tmp_path / "o" / "resultado.json").exists()


def test_tope_sin_datos_suficientes(tmp_path):
    """En el tope (END_MAX, exclusivo) se evalúa con lo que haya: ventana hasta el 2027-04-25; un día antes, conteo."""
    d = _diario(tmp_path, "2027-04-25")
    msgs = []
    assert study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-04-25 10:00", tz="UTC"), n_boot=50,
                       log=msgs.append) == {}
    m = CONTEO.fullmatch(msgs[0])
    assert len(msgs) == 1 and m and m.groups() == ("2027-04-19", str(2 * 176), "2027-04-25")
    assert not (tmp_path / "o").exists()
    rep = study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-04-26 10:00", tz="UTC"), n_boot=50,
                      log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-04-25"] and rep["H58"]["m5_sin_empate"] == 2 * 182
    assert rep["H58"]["veredicto"] == "sin datos suficientes"
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["ventana"][1] == "2027-04-25"


def test_sello_antes_de_tocar_el_registro(tmp_path, monkeypatch):
    for fn in ("missing_days", "load_signals", "evaluate", "_last_contiguous_end"):
        monkeypatch.setattr(study58, fn, _nada)
    out = tmp_path / "o"
    with pytest.raises(SystemExit, match="sellado"):
        study58.run(tmp_path / "btc", out, hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"))
    assert not out.exists()
    out.mkdir()
    (out / "resultado.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="sellado"):  # el sello va antes que «ya se evaluó»
        study58.run(tmp_path / "btc", out, hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), log=_nada)


def test_cli_codigo_3_hasta_que_exista_el_resultado(tmp_path, monkeypatch):
    """La cola deja la orden pendiente (código 3) hasta que exista resultado.json; entonces 0."""
    llamadas = []
    monkeypatch.setattr(study58, "SALIDA", tmp_path)
    monkeypatch.setattr(study58, "run", lambda *a, **k: llamadas.append(1) or {})
    assert cli.main(["research", "study58"]) == 3
    (tmp_path / "resultado.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study58"]) == 0
    assert llamadas == [1, 1]


# --- revisión 2026-12-08: días perdidos y atraso del día que falta ----------------------------------------------------

def _declarar_perdidos(d, *dias, declarado="2027-02-14"):
    """`perdidos.txt` con el formato del registro diario (research/dias_perdidos.py): comentarios y una línea por día."""
    lineas = ["# Días del registro que nunca llegaron (regla mecánica, docs/10, «días perdidos»)."]
    lineas += [f"{x}  # sin archivo 14 días después de terminar; declarado el {declarado} por el registro diario"
               for x in dias]
    (d / "perdidos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def test_atraso_corto_sin_error(tmp_path):
    """Con 3 días o menos de atraso el mensaje nombra el día que falta, pero sin «::error::» ni la regla de los días
    perdidos (el 2027-01-30 terminó el 2027-01-31: 1 día de atraso el 2027-02-01)."""
    d = _diario(tmp_path, "2027-01-31", m5_por_dia=5, saltar=("2027-01-30",))
    msgs = []
    assert study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-02-01 10:00", tz="UTC"), n_boot=50,
                       log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith("Estudio 58: aún no hay 500 señales M5")
    assert _falta(msgs[0]) == ("2027-01-25", "460", "2027-02-01", "2027-01-30", 1)
    assert not (tmp_path / "o").exists()


def test_dia_perdido_desbloquea_la_ampliacion(tmp_path):
    """Un día declarado perdido (perdidos.txt) cuenta como registrado y SIN señales: la ampliación sigue más allá de él
    (sin declararlo se esperaría para siempre) y el informe y resultado.json lo listan. Con 5 M5 por día: 490 hasta el
    corte 2027-02-01 (el perdido no aporta) y 525 hasta el 2027-02-08."""
    d = _diario(tmp_path, "2027-02-19", m5_por_dia=5, saltar=("2027-01-30",))
    hoy = pd.Timestamp("2027-02-20 10:00", tz="UTC")
    assert study58.run(d, tmp_path / "o", hoy=hoy, n_boot=50, log=lambda *_: None) == {}  # sin declararlo: espera
    _declarar_perdidos(d, "2027-01-30")
    rep = study58.run(d, tmp_path / "o", hoy=hoy, n_boot=50, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-02-08"] and rep["H58"]["m5_sin_empate"] == 525
    assert rep["dias_perdidos"] == ["2027-01-30"]
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == ["2027-01-30"]


def test_dia_perdido_en_la_ventana_base_no_bloquea(tmp_path):
    """Un día de la ventana base sin archivo bloquea la evaluación única hasta que se declara perdido."""
    d = _diario(tmp_path, "2027-01-18", m5_por_dia=7, saltar=("2026-12-25",))
    hoy = pd.Timestamp("2027-01-19 10:00", tz="UTC")
    msgs = []
    assert study58.run(d, tmp_path / "o", hoy=hoy, n_boot=50, log=msgs.append) == {}
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 58", ["2026-12-25"], hoy)]
    _declarar_perdidos(d, "2026-12-25")
    rep = study58.run(d, tmp_path / "o", hoy=hoy, n_boot=50, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-01-18"] and rep["H58"]["m5_sin_empate"] == 7 * 84
    assert rep["dias_perdidos"] == ["2026-12-25"]


# --- constantes y bordes del pre-registro (revisión del 2026-12-08, hallazgo B-2) ------------------------------------

def test_constantes_del_pre_registro():
    """Pre-registro del Estudio 58 (docs/01, 2026-11-10): pago 85 %, α = 0,05 unilateral, ≥ 500 M5 sin empate, 10 000
    remuestreos con semilla 12345; ventana y tope tomados del Estudio 49. Los valores por defecto de `run`, `evaluate` y
    `diff_test` (la cola los llama sin argumentos) son esos."""
    assert study58.PAYOUT == 0.85 and study58.ALPHA == 0.05 and study58.MIN_M5 == 500
    assert study58.N_BOOT == 10_000 and study58.SEED == 12345
    firma = inspect.signature(study58.diff_test).parameters
    assert firma["n_boot"].default == 10_000 and firma["seed"].default == 12345
    assert inspect.signature(study58.evaluate).parameters["n_boot"].default == 10_000
    assert inspect.signature(study58.run).parameters["n_boot"].default == 10_000
    assert (study58.START, study58.END, study58.END_MAX) == (
        pd.Timestamp("2026-10-26", tz="UTC"), pd.Timestamp("2027-01-19", tz="UTC"), pd.Timestamp("2027-04-26", tz="UTC"))
    assert study58._stats(np.array([1.0, -1.0, 0.0, 1.0]))["ev"] == pytest.approx((2 * 0.85 - 1) / 4)  # empate = 0


def test_la_cola_usa_10000_remuestreos(tmp_path, monkeypatch):
    """`tbot research study58` llama a `run()` sin n_boot: la evaluación usa los 10 000 remuestreos del pre-registro."""
    vistos = []

    def espia(df, n_boot=None):
        vistos.append(n_boot)
        return {"senales": len(df), "H58": {"criterios": {"min_500": True}, "pasa": False, "D": 0.0,
                                            "p_unilateral": 1.0, "m5_sin_empate": 500}, "informativo": {}}

    monkeypatch.setattr(study58, "evaluate", espia)
    d = _diario(tmp_path, "2027-01-18")
    assert study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-01-19 10:00", tz="UTC"), log=lambda *_: None)
    assert vistos == [10_000]


def _df(velas, res, p=0.58):
    velas = pd.DatetimeIndex(velas)
    return pd.DataFrame({"vela": velas, "res": np.asarray(res, float), "p": p})


def test_evaluate_pasa_los_remuestreos_a_la_prueba(monkeypatch):
    """La prueba principal usa n_boot remuestreos (10 000 por defecto) y lo informativo con p ≥ 0,60 (0,60 justo
    entra) usa min(n_boot, 2000)."""
    llamadas = []

    def espia(res, m5, days, n_boot):
        llamadas.append((len(res), n_boot))
        return {"D": 0.0, "ic95": [0.0, 0.0], "p_unilateral": 1.0, "dias": 1, "m5_sin_empate": 0, "o_sin_empate": 0}

    monkeypatch.setattr(study58, "diff_test", espia)
    velas = pd.DatetimeIndex(["2026-11-02 10:04", "2026-11-02 10:31", "2026-11-02 11:04", "2026-11-02 11:31"], tz="UTC")
    df = _df(velas, [1, -1, 1, 1], p=[0.59, 0.60, 0.61, 0.5999])
    study58.evaluate(df)
    assert llamadas == [(4, 10_000), (2, 2000)]
    llamadas.clear()
    assert "p060" in study58.evaluate(df, n_boot=150)["informativo"]
    assert llamadas == [(4, 150), (2, 150)]


def _bootstrap_dias(velas, res, n_boot=10_000, seed=12345):
    """El estadístico del pre-registro escrito aparte, con enteros: D = acierto(O) − acierto(M5) sin empates, y D* al
    remuestrear DÍAS UTC completos con reemplazo (np.random.default_rng(semilla), k índices por remuestreo, días en orden
    de calendario). M5 = la entrada (vela + 1 min) cae en un minuto múltiplo de 5."""
    dias = sorted({v.date() for v in velas})
    c = np.zeros((len(dias), 4), dtype=np.int64)  # por día: ganadas O, O, ganadas M5, M5 (sin empate)
    for v, r in zip(velas, res):
        if r != 0:
            m5 = (v + pd.Timedelta(minutes=1)).minute % 5 == 0
            c[dias.index(v.date())] += [r > 0 and not m5, not m5, r > 0 and m5, m5]

    def d(s):
        return s[..., 0] / s[..., 1] - s[..., 2] / s[..., 3]

    idx = np.random.default_rng(seed).integers(0, len(dias), size=(n_boot, len(dias)))
    return float(d(c.sum(axis=0))), d(c[idx].sum(axis=1))


def _por_dia(spec, inicio="2026-11-02"):
    """Señales a partir de (resultados O, resultados M5) por día: O en :31 (entrada :32), M5 en :04 (entrada :05)."""
    velas, res = [], []
    for i, (o, m) in enumerate(spec):
        dia = pd.Timestamp(inicio, tz="UTC") + pd.Timedelta(days=i)
        velas += [dia + pd.Timedelta(minutes=60 * j + 31) for j in range(len(o))]
        velas += [dia + pd.Timedelta(minutes=60 * j + 4) for j in range(len(m))]
        res += list(o) + list(m)
    orden = np.argsort(velas, kind="stable")
    return pd.DatetimeIndex(velas)[orden], np.asarray(res, float)[orden]


def test_p_cuenta_los_d_iguales_a_cero():
    """p = (nº de D* ≤ 0 + 1) / (B + 1): los D* EXACTAMENTE 0 cuentan en contra (no es «< 0»). Con 2 O y 2 M5 sin empate
    por día (más un empate de cada uno, que no cuenta), muchos remuestreos dan D* = 0 justo."""
    spec = [([1, 1, 0], [1, -1, 0]), ([1, -1, 0], [1, -1, 0]), ([-1, -1, 0], [1, -1, 0]), ([1, 1, 0], [-1, -1, 0]),
            ([1, -1, 0], [1, 1, 0]), ([1, -1, 0], [-1, -1, 0]), ([1, 1, 0], [1, 1, 0])]
    velas, res = _por_dia(spec)
    d, boots = _bootstrap_dias(velas, res)
    assert 0.05 < (boots == 0).mean() < 0.5  # la prueba distingue «≤ 0» de «< 0»
    out = study58.diff_test(res, study58.entry_m5(velas), velas.strftime("%Y-%m-%d").to_numpy())  # por defecto
    assert out["D"] == pytest.approx(d, abs=1e-12) and out["D"] == pytest.approx(2 / 14)
    assert out["p_unilateral"] == (int((boots <= 0).sum()) + 1) / (10_000 + 1)
    assert (out["dias"], out["m5_sin_empate"], out["o_sin_empate"]) == (7, 14, 14)


def test_bootstrap_de_dias_semilla_remuestreos_y_percentiles():
    """El estadístico completo del pre-registro con sus valores por defecto: 10 000 remuestreos de días UTC con semilla
    12345, p = (nº D* ≤ 0 + 1)/10 001 e IC 95 % por percentiles 2,5 y 97,5 (con conteos distintos por día, para que el
    bootstrap sea casi continuo y otros percentiles u otra semilla den otro resultado)."""
    rng = np.random.default_rng(5)
    spec = [(rng.choice([1, 1, -1, 0], rng.integers(3, 9)).tolist() + [1], rng.choice([1, -1, -1, 0],
             rng.integers(1, 5)).tolist() + [-1]) for _ in range(20)]
    velas, res = _por_dia(spec)
    d, boots = _bootstrap_dias(velas, res)
    out = study58.diff_test(res, study58.entry_m5(velas), velas.strftime("%Y-%m-%d").to_numpy())  # por defecto
    assert out["D"] == pytest.approx(d, abs=1e-12)
    assert out["p_unilateral"] == (int((boots <= 0).sum()) + 1) / (10_000 + 1)
    assert out["ic95"] == pytest.approx(list(np.percentile(boots, [2.5, 97.5])), abs=1e-12)
    assert out["ic95"][0] != pytest.approx(float(np.percentile(boots, 5)), abs=1e-6)  # la prueba distingue
    otro = _bootstrap_dias(velas, res, seed=1)[1]
    assert out["ic95"][0] != pytest.approx(float(np.percentile(otro, 2.5)), abs=1e-9)


def test_p_igual_a_alfa_no_pasa():
    """Criterio 1: p < 0,05 ESTRICTO. Si O gana siempre y M5 pierde siempre, ningún D* es ≤ 0 y p = 1/(B + 1): con
    B = 19, p = 0,05 justo → no pasa; con B = 20, p = 1/21 → pasa."""
    velas, res = _por_dia([([1, 1, 1], [-1])] * 10)
    df = _df(velas, res)
    h = study58.evaluate(df, n_boot=19)["H58"]
    assert h["p_unilateral"] == 0.05 and not h["criterios"]["p"]
    h = study58.evaluate(df, n_boot=20)["H58"]
    assert h["p_unilateral"] == 1 / 21 and h["criterios"]["p"]


def test_ev_de_solo_o_igual_al_de_todas_no_pasa():
    """Criterio 2: EV por operación de «solo O» > EV de todas, ESTRICTO. Con O y M5 = (pierde, empate) los dos EV son
    −0,5 exactos → no pasa; con un empate más en O, −1/3 > −0,4 → pasa. El EV es con pago 85 % y empate reembolsado
    (gana +0,85, pierde −1, empata 0)."""
    velas, res = _por_dia([([-1, 0], [-1, 0])] * 3)
    h = study58.evaluate(_df(velas, res), n_boot=20)["H58"]
    assert h["solo_o"]["ev"] == h["todas"]["ev"] == -0.5 and not h["criterios"]["ev"]
    velas, res = _por_dia([([-1, 0, 0], [-1, 0])] * 3)
    h = study58.evaluate(_df(velas, res), n_boot=20)["H58"]
    assert h["solo_o"]["ev"] > h["todas"]["ev"] and h["criterios"]["ev"]
    velas, res = _por_dia([([1, 1, 1, 0], [-1])] * 10)
    h = study58.evaluate(_df(velas, res), n_boot=20)["H58"]
    assert h["solo_o"]["ev"] == pytest.approx(3 * 0.85 / 4) and h["solo_m5"]["ev"] == -1.0
    assert h["todas"]["ganancia_total"] == pytest.approx(30 * 0.85 - 10) and h["todas"]["operaciones"] == 50


def test_bloques_por_dia_utc():
    """El bootstrap remuestrea DÍAS UTC completos (pre-registro), no semanas ISO ni días de Bogotá: del lunes
    2026-11-02 al miércoles 2026-11-11 (dos semanas ISO), con señales a las 00:04 y a las 23:31 UTC, son 10 bloques."""
    rng = np.random.default_rng(3)
    velas = []
    for i in range(10):
        dia = pd.Timestamp("2026-11-02", tz="UTC") + pd.Timedelta(days=i)
        velas += [dia + pd.Timedelta(minutes=x) for x in (4, 31, 12 * 60 + 31, 23 * 60 + 31, 23 * 60 + 34)]
    velas = pd.DatetimeIndex(velas)
    res = rng.choice([1.0, -1.0], len(velas))
    h = study58.evaluate(_df(velas, res), n_boot=300)["H58"]
    assert h["dias"] == 10
    dias = np.array([str(v.date()) for v in velas])
    t = study58.diff_test(res, study58.entry_m5(velas), dias, 300)
    assert (h["D"], h["p_unilateral"], h["ic95"]) == (t["D"], t["p_unilateral"], t["ic95"])


def test_minimo_500_m5_sin_empate_justas_valen():
    """Criterio 3: ≥ 500 señales M5 SIN empate: 500 justas valen (los 4 empates M5 no cuentan); con 499, no."""
    spec = [([1, -1, 1] * 4, [1, -1] * 5)] * 50
    spec[-1] = (spec[-1][0], spec[-1][1] + [0, 0, 0, 0])
    velas, res = _por_dia(spec)
    h = study58.evaluate(_df(velas, res), n_boot=20)["H58"]
    assert h["m5_sin_empate"] == 500 and h["criterios"]["min_500"]
    sin_una = np.flatnonzero(study58.entry_m5(velas) & (res != 0))[0]
    h = study58.evaluate(_df(velas.delete(sin_una), np.delete(res, sin_una)), n_boot=20)["H58"]
    assert h["m5_sin_empate"] == 499 and not h["criterios"]["min_500"]


def test_remuestreos_sin_o_o_sin_m5_se_descartan():
    """El pre-registro no dice qué hacer si un remuestreo no trae ninguna O o ninguna M5 (D* indefinido); el código los
    descarta: p = (nº D* ≤ 0 + 1)/(nº de remuestreos válidos + 1) y el IC con los válidos, así que nunca sale NaN. Con
    el registro real (todos los días con O y M5) no pasa; aquí sí: el día 2 solo tiene O y el día 3 solo M5, y ~7 % de
    los remuestreos de 3 días caen solo en uno de los dos. D = 3/6 − 3/5 = −0,1."""
    velas, res = _por_dia([([1, -1, 1], [1, -1]), ([1, -1, -1], []), ([], [1, 1, -1])])
    with np.errstate(divide="ignore", invalid="ignore"):
        d, boots = _bootstrap_dias(velas, res, n_boot=2000)
    validos = boots[~np.isnan(boots)]
    assert 60 < len(boots) - len(validos) < 250 and 0 < (validos <= 0).sum() < len(validos)  # la prueba distingue
    out = study58.diff_test(res, study58.entry_m5(velas), velas.strftime("%Y-%m-%d").to_numpy(), 2000)
    assert out["D"] == pytest.approx(-0.1, abs=1e-12) and out["D"] == pytest.approx(d, abs=1e-12) and out["dias"] == 3
    assert out["p_unilateral"] == (int((validos <= 0).sum()) + 1) / (len(validos) + 1)
    assert out["ic95"] == pytest.approx(list(np.percentile(validos, [2.5, 97.5])), abs=1e-12)


def test_stats_acierto_sin_empates_y_ev_con_empates():
    """Resumen de cada grupo: el acierto es sin empates (ganadas / decididas); el EV y la ganancia cuentan todas las
    operaciones (empate = 0, pago 85 %); sin operaciones, acierto y EV quedan vacíos."""
    s = study58._stats(np.array([1.0, -1.0, 0.0, 1.0]))
    assert (s["operaciones"], s["sin_empate"], s["aciertos"]) == (4, 3, 2) and s["acierto"] == pytest.approx(2 / 3)
    assert s["ev"] == pytest.approx((2 * 0.85 - 1) / 4) and s["ganancia_total"] == pytest.approx(2 * 0.85 - 1)
    vacio = study58._stats(np.array([]))
    assert (vacio["operaciones"], vacio["acierto"], vacio["ev"], vacio["ganancia_total"]) == (0, None, None, 0.0)


def test_informativo_cuartos_p060_y_serie_semanal():
    """Lo informativo del pre-registro: (1) cuartos de hora (entrada en :00/:15/:30/:45) frente a las DEMÁS M5; (2) lo
    mismo con p ≥ 0,60 (0,60 justo entra): todas, «solo O» y «solo M5» de esas señales; (3) la serie semanal de
    D = acierto(O) − acierto(M5) por semana ISO (%G-%V: del lunes 2026-12-28 al domingo 2027-01-03 es la 2026-53, a
    caballo entre dos años). Cada día: M5 a las 10:04 (entrada :05, p 0,60), cuarto a las 10:14 (entrada :15, p 0,59)
    y O a las 10:31 (p 0,65) y a las 11:31 (p 0,55). Semana 2026-53: O gana todo y M5 pierde todo (D = 1); semana
    2027-01: O gana la mitad y M5 todo (D = −0,5)."""
    velas, res, p = [], [], []
    for i in range(14):
        dia = pd.Timestamp("2026-12-28", tz="UTC") + pd.Timedelta(days=i)
        for minuto, r53, r01, pi in ((10 * 60 + 4, -1, 1, 0.60), (10 * 60 + 14, -1, 1, 0.59),
                                     (10 * 60 + 31, 1, 1, 0.65), (11 * 60 + 31, 1, -1, 0.55)):
            velas.append(dia + pd.Timedelta(minutes=minuto))
            res.append(r53 if i < 7 else r01)
            p.append(pi)
    info = study58.evaluate(_df(pd.DatetimeIndex(velas), res, p=p), n_boot=20)["informativo"]
    cuartos = info["cuartos_frente_a_otras_m5"]
    assert (cuartos["cuartos"]["operaciones"], cuartos["otras_m5"]["operaciones"]) == (14, 14)
    assert (cuartos["cuartos"]["acierto"], cuartos["otras_m5"]["acierto"]) == (0.5, 0.5)
    p060 = info["p060"]
    assert (p060["todas"]["operaciones"], p060["solo_o"]["operaciones"], p060["solo_m5"]["operaciones"]) == (28, 14, 14)
    assert info["D_semanal"] == pytest.approx({"2026-53": 1.0, "2027-01": -0.5})


# --- auditoría de mutaciones (2026-12-08): bordes que las pruebas anteriores dejaban pasar ----------------------------

def _evaluate_completo(df, n_boot=0):
    """`evaluate` falso con la muestra ya completa (≥ 500 M5): basta para recorrer el camino de `run`."""
    return {"senales": len(df), "H58": {"criterios": {"min_500": True}, "pasa": False, "D": 0.0, "p_unilateral": 1.0,
                                        "m5_sin_empate": 500}, "informativo": {}}


def test_la_evaluacion_unica_mira_resultado_json_no_la_carpeta(tmp_path, monkeypatch):
    """«Ya se evaluó» solo si existe resultado.json (es lo que mira la CLI para el código 0): una carpeta de salida sin
    ese archivo (creada por git, por la cola o por una corrida que no llegó a escribir) no cuenta y no la bloquea."""
    d = _diario(tmp_path, "2027-01-18")
    monkeypatch.setattr(study58, "evaluate", _evaluate_completo)
    out = tmp_path / "o"
    out.mkdir()
    (out / ".gitkeep").write_text("", encoding="utf-8")
    rep = study58.run(d, out, hoy=pd.Timestamp("2027-01-19 10:00", tz="UTC"), log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", "2027-01-18"] and (out / "resultado.json").exists()


def test_ya_evaluado_es_lo_primero_aunque_falten_dias(tmp_path, monkeypatch):
    """Con resultado.json ya escrito, el único mensaje es «ya se evaluó», aunque falte un día del registro (camino de la
    cola: exigir_completo=True), y no se carga ni se evalúa nada."""
    d = _diario(tmp_path, "2027-01-18", saltar=("2026-12-25",))
    out = tmp_path / "o"
    out.mkdir()
    (out / "resultado.json").write_text("{}", encoding="utf-8")
    for fn in ("load_signals", "evaluate"):
        monkeypatch.setattr(study58, fn, _nada)
    msgs = []
    assert study58.run(d, out, hoy=pd.Timestamp("2027-01-25", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith("Estudio 58: ya se evaluó")
    assert (out / "resultado.json").read_text(encoding="utf-8") == "{}"


def test_rejilla_completa_hasta_el_tope(tmp_path, monkeypatch):
    """La rejilla de la nota del 2026-12-06, entera: cortes (exclusivos) END + 7·k días para k = 0…13 y, al final,
    END_MAX = 2027-04-26 (el último tramo es de 6 días); si las 500 M5 nunca llegan, se evalúa en el tope con
    «sin datos suficientes». El espía corta a los 16 cortes, para que una ampliación que deja de avanzar falle aquí en
    vez de colgar la cola."""
    d = _diario(tmp_path, "2027-04-25", m5_por_dia=1, o_por_dia=1)
    real, cortes = study58.load_signals, []

    def espia(reg_dir, end=study58.END):
        cortes.append(end)
        assert len(cortes) <= 16, "la ampliación no avanza"
        return real(reg_dir, end)

    def corto(df, n_boot=0):
        return {"senales": len(df), "H58": {"criterios": {"min_500": False}, "pasa": False, "D": 0.0,
                                            "p_unilateral": 1.0, "m5_sin_empate": 0}, "informativo": {}}

    monkeypatch.setattr(study58, "load_signals", espia)
    monkeypatch.setattr(study58, "evaluate", corto)
    rep = study58.run(d, tmp_path / "o", hoy=pd.Timestamp("2027-05-02", tz="UTC"), log=lambda *_: None)
    assert cortes == [study58.END + pd.Timedelta(days=7 * k) for k in range(14)] + [study58.END_MAX]
    assert rep["ventana"] == ["2026-10-26", "2027-04-25"] and rep["senales"] == 2 * 182
    assert rep["H58"]["veredicto"] == "sin datos suficientes"


def test_informativo_p060_usa_la_marca_exacta():
    """Nota 4 del 2026-12-08 (docs/01), extendida al 58: «p ≥ 0,60» es la marca `umbral_060` (p sin redondear). Con la
    p guardada en 0,6 y la marca en False no hay informativo p ≥ 0,60; sin marca se usa la p guardada."""
    velas = [pd.Timestamp("2026-11-02 10:04", tz="UTC") + pd.Timedelta(hours=i) for i in range(6)]
    df = _df(velas, [1, -1, 1, 1, -1, 1], p=0.6)
    df["umbral_060"] = False
    assert "p060" not in study58.evaluate(df, n_boot=20)["informativo"]
    df["umbral_060"] = None
    assert study58.evaluate(df, n_boot=20)["informativo"]["p060"]["todas"]["operaciones"] == 6


# --- revisión independiente del 2026-12-09: días perdidos de FUERA de la muestra ------------------------------------
# Ninguna prueba ponía en perdidos.txt un día posterior al final de la muestra: llevar el final de la ventana de
# `perdidos_en` a END_MAX, al fin de abril o a 2099 pasaba toda la batería (nota común 6 de docs/01 y regla 2 de
# docs/10: el informe lista solo los días perdidos «de su muestra», que acaba donde acabe la ampliación).

@pytest.mark.parametrize("caso,hoy,m5_por_dia,dentro,fuera,ventana,m5", [
    # base: 7 M5 por día ya llegan a 500 en la base, que cierra el 2027-01-18 (perdido: entra); fuera, el día
    # siguiente, uno de febrero y uno posterior al último día del tope (2027-04-25)
    ("base", "2027-05-20 10:00", 7, ["2026-12-25", "2027-01-18"], ["2026-10-25", "2027-01-19", "2027-02-01",
                                                                    "2027-05-03"], "2027-01-18", 7 * 83),
    # ampliada: 5 M5 por día y el 2027-01-30 perdido (entra): 490 hasta el corte 2027-02-01 y 525 hasta el
    # 2027-02-08; fuera, el día siguiente a ese corte y uno de febrero
    ("ampliada", "2027-03-10 10:00", 5, ["2027-01-30"], ["2026-10-25", "2027-02-09", "2027-02-20"], "2027-02-08", 525),
])
def test_el_informe_solo_lista_los_dias_perdidos_de_su_muestra(tmp_path, caso, hoy, m5_por_dia, dentro, fuera,
                                                                 ventana, m5):
    """La evaluación se retrasa y mientras tanto el registro diario (hasta ayer, sin archivo los días perdidos) declara
    perdidos días POSTERIORES al final de la muestra, el primero justo al día siguiente; también hay uno ANTERIOR al
    inicio (2026-10-25). El informe y resultado.json nombran exactamente los de dentro."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    d = _diario(tmp_path, f"{hoy - pd.Timedelta(days=1):%Y-%m-%d}", m5_por_dia=m5_por_dia, saltar=tuple(dentro + fuera))
    _declarar_perdidos(d, *fuera, *dentro)
    rep = study58.run(d, tmp_path / "o", hoy=hoy, n_boot=50, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", ventana] and rep["H58"]["m5_sin_empate"] == m5, caso
    assert rep["dias_perdidos"] == dentro, caso
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == dentro


# --- verificación independiente del 2026-12-12 (verif-dp): los extremos de cada tipo de muestra y el orden ------------

@pytest.mark.parametrize("caso,hoy,m5_por_dia,dentro,fuera,ventana,m5", [
    # base: 7 M5 por día; perdidos el PRIMER día (2026-10-26) y el último (2027-01-18)
    ("base", "2027-05-20 10:00", 7, ["2026-10-26", "2027-01-18"], ["2026-10-25", "2027-01-19"], "2027-01-18", 7 * 83),
    # ampliada: 5 M5 por día (495 hasta el corte 2027-02-01); el corte 2027-02-08 llega a 525 con su ÚLTIMO día perdido
    ("ampliada", "2027-03-10 10:00", 5, ["2027-02-08"], ["2027-02-09"], "2027-02-08", 525),
    # tope: 2 M5 por día nunca llegan a 500; perdido el último día del tope (2027-04-25) y también el siguiente
    ("tope", "2027-05-20 10:00", 2, ["2027-04-25"], ["2027-04-26"], "2027-04-25", 2 * 181),
])
def test_el_informe_incluye_los_extremos_de_su_muestra_en_orden(tmp_path, caso, hoy, m5_por_dia, dentro, fuera,
                                                                  ventana, m5):
    """El primer día de la muestra y el ÚLTIMO de cada tipo de muestra (base, ampliada en la rejilla y tope) cuentan si
    están perdidos; el día siguiente al final, no. perdidos.txt en orden inverso: el informe los da ordenados."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    d = _diario(tmp_path, f"{hoy - pd.Timedelta(days=1):%Y-%m-%d}", m5_por_dia=m5_por_dia, saltar=tuple(dentro + fuera))
    _declarar_perdidos(d, *sorted(dentro + fuera, reverse=True))
    rep = study58.run(d, tmp_path / "o", hoy=hoy, n_boot=50, log=lambda *_: None)
    assert rep["ventana"] == ["2026-10-26", ventana] and rep["H58"]["m5_sin_empate"] == m5, caso
    assert rep["dias_perdidos"] == dentro, caso
    assert json.loads((tmp_path / "o" / "resultado.json").read_text(encoding="utf-8"))["dias_perdidos"] == dentro
