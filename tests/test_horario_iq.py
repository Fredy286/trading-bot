"""Horario del blitz con precio real en IQ Option (enmienda 2026-11-15 a los Estudios 44, 46 y 68)."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot.live import horario_iq as hi


def _t(s):
    return pd.Timestamp(s, tz="UTC")


def test_prudent_schedule_edges():
    # Domingo 21:59 de Bogotá = lunes 02:59 UTC. La vela t compra a t + 1 min y vence a t + 4 min.
    assert not hi.abierto(_t("2026-11-16 02:58"))   # compra 02:59 UTC (domingo 21:59 Bogotá): cerrado
    assert hi.abierto(_t("2026-11-16 02:59"))       # compra 03:00 UTC (domingo 22:00 Bogotá): abierto
    assert hi.abierto(_t("2026-11-18 12:00"))       # miércoles
    assert hi.abierto(_t("2026-11-20 21:56"))       # viernes: vence justo a las 22:00 UTC
    assert not hi.abierto(_t("2026-11-20 21:57"))   # su vencimiento pasa el cierre del viernes
    assert not hi.abierto(_t("2026-11-21 12:00"))   # sábado
    assert not hi.abierto(_t("2026-11-22 23:00"))   # domingo
    v = pd.date_range("2026-11-16", "2026-11-23", freq="min", tz="UTC", inclusive="left")
    ab = hi.abierto_vec(v)
    # velas abiertas: de lunes 02:59 (compra 03:00) a viernes 21:56 (vence 22:00), ambas incluidas
    assert ab.sum() == (4 * 1440 + 21 * 60 + 56) - (2 * 60 + 59) + 1


def test_pauses_and_config(tmp_path):
    h = {**hi.PRUDENTE, "pausas": [{"desde": "12:00", "hasta": "12:30"}]}
    assert not hi.abierto(_t("2026-11-18 11:57"), h)  # el contrato 11:58–12:01 cruza la pausa
    assert hi.abierto(_t("2026-11-18 11:55"), h)      # 11:56–11:59
    assert hi.abierto(_t("2026-11-18 12:29"), h)      # compra 12:30
    f = tmp_path / "h.json"
    f.write_text(json.dumps({**hi.PRUDENTE, "confirmado_por_usuario": True}))
    assert hi.cargar(f)["confirmado_por_usuario"] and hi.cargar(tmp_path / "no.json") == hi.PRUDENTE
    assert hi.cargar()["zona"] == "UTC"  # el del repo


def test_pausa_que_cruza_la_medianoche_utc():
    """Revisión del 2026-12-14: una pausa 23:30 → 00:15 se ignoraba sin aviso (desde > hasta)."""
    h = {**hi.PRUDENTE, "pausas": [{"desde": "23:30", "hasta": "00:15"}]}
    v = pd.DatetimeIndex(["2026-11-03 23:20", "2026-11-03 23:25", "2026-11-03 23:50", "2026-11-04 00:10",
                          "2026-11-04 00:14", "2026-11-04 00:20"], tz="UTC")
    # contrato = [t+1, t+4]: 23:21–23:24 libre; 23:26–23:29 libre; 23:51 en pausa; 00:11 en pausa; 00:15–00:18 libre
    assert list(hi.abierto_vec(v, h)) == [True, True, False, False, True, True]


# --- revisión independiente del 2026-12-25 (docs/01, notas comunes, 9): validación al leer, huella SHA-256 del horario
# congelado y lectura de los evaluadores (44, 46, 68 y 72). Con el horario prudente quedan abiertas las mismas velas.

RAIZ = Path(__file__).resolve().parents[1]
REAL = RAIZ / "config" / "horario_iq_blitz.json"
PRUDENTE_ANTES = {"zona": "UTC", "abre": {"dia": 0, "hora": "03:00"}, "cierra": {"dia": 4, "hora": "22:00"},
                  "pausas": [], "confirmado_por_usuario": False}  # copia literal del prudente antes de la revisión
TRES_SEMANAS = pd.date_range("2026-11-01", periods=3 * 7 * 1440, freq="min", tz="UTC")  # desde un domingo


def _abierto_vec_anterior(velas, h):
    """Copia de `abierto_vec` (con sus ayudas y constantes) tal como estaba antes de la revisión del 2026-12-25
    (commit 1949128), escrita aparte para comparar máscaras sin depender del código nuevo."""
    def _min(hhmm):
        hh, mm = hhmm.split(":")
        return int(hh) * 60 + int(mm)

    def _minutos_semana(t):
        t = pd.DatetimeIndex(t).tz_convert("UTC")
        return (t.dayofweek * 1440 + t.hour * 60 + t.minute + t.second / 60).to_numpy(float)

    compra, vence = pd.Timedelta(minutes=1), pd.Timedelta(minutes=4)
    if h.get("zona", "UTC") != "UTC":
        raise ValueError("El horario de IQ se guarda en UTC (Bogotá = UTC−5).")
    velas = pd.DatetimeIndex(velas)
    a = _minutos_semana(velas + compra)
    b = a + (vence - compra) / pd.Timedelta(minutes=1)
    abre = h["abre"]["dia"] * 1440 + _min(h["abre"]["hora"])
    cierra = h["cierra"]["dia"] * 1440 + _min(h["cierra"]["hora"])
    ok = (a >= abre) & (b <= cierra)
    for p in h.get("pausas", []):
        d0, d1 = _min(p["desde"]), _min(p["hasta"])
        if d1 <= d0:
            d1 += 1440
        for dia in range(-1, 8):
            p0, p1 = dia * 1440 + d0, dia * 1440 + d1
            ok &= ~((a < p1) & (b > p0))
    return ok


def _h(**k):
    return {**PRUDENTE_ANTES, **k}


def test_mascara_identica_a_la_anterior_con_el_prudente_y_el_archivo_real():
    """3 semanas de minutos: con el horario prudente (por defecto y explícito) y con config/horario_iq_blitz.json leído
    con su huella, la máscara nueva es IDÉNTICA a la de antes de la revisión (20 694 velas abiertas: 6 898 por semana).
    También con horarios válidos con pausas (una que cruza la medianoche) y con la apertura del lunes 00:00 UTC."""
    real = json.loads(REAL.read_text(encoding="utf-8"))
    antes = _abierto_vec_anterior(TRES_SEMANAS, PRUDENTE_ANTES)
    assert antes.sum() == 20_694
    assert np.array_equal(hi.abierto_vec(TRES_SEMANAS), antes)
    assert np.array_equal(hi.abierto_vec(TRES_SEMANAS, hi.PRUDENTE), antes)
    congelado = hi.cargar_congelado(REAL)
    assert np.array_equal(hi.abierto_vec(TRES_SEMANAS, congelado), _abierto_vec_anterior(TRES_SEMANAS, real))
    assert np.array_equal(hi.abierto_vec(TRES_SEMANAS, congelado), antes)
    for h in (_h(pausas=[{"desde": "12:00", "hasta": "12:30"}, {"desde": "23:30", "hasta": "00:15"}]),
              _h(abre={"dia": 0, "hora": "00:00"}, cierra={"dia": 6, "hora": "23:59"},
                 pausas=[{"desde": "21:00", "hasta": "21:01"}])):
        nueva, vieja = hi.abierto_vec(TRES_SEMANAS, h), _abierto_vec_anterior(TRES_SEMANAS, h)
        assert np.array_equal(nueva, vieja) and nueva.sum() > 0


def test_validar_acepta_los_horarios_validos_y_devuelve_el_mismo():
    for h in (hi.PRUDENTE, json.loads(REAL.read_text(encoding="utf-8")),
              _h(abre={"dia": 0, "hora": "00:00"}, cierra={"dia": 6, "hora": "23:59"}),
              _h(abre={"dia": 4, "hora": "21:59"}),  # abre un minuto antes del cierre: válido (aunque no cabe nada)
              _h(pausas=[{"desde": "00:00", "hasta": "23:59"}, {"desde": "23:59", "hasta": "00:00"}]),
              {k: v for k, v in PRUDENTE_ANTES.items() if k != "pausas"}):  # sin «pausas»: ninguna
        assert hi.validar(h) is h


@pytest.mark.parametrize("abre", [{"dia": 6, "hora": "22:00"},   # domingo 17:00 de Bogotá
                                  {"dia": 6, "hora": "23:00"}, {"dia": 6, "hora": "00:00"},
                                  {"dia": 5, "hora": "12:00"}])  # sábado: tampoco da la vuelta
def test_validar_rechaza_una_apertura_en_domingo_utc(abre):
    """Hallazgos 22 y 23 del juez: con apertura en domingo UTC (después del cierre del viernes en minutos desde el lunes
    00:00) no quedaba ninguna vela abierta y nada avisaba. Ahora es un error, también al usarlo (`abierto_vec`,
    `abierto`)."""
    h = _h(abre=abre)
    with pytest.raises(ValueError, match="domingo UTC") as e:
        hi.validar(h)
    assert "ANTES del cierre" in str(e.value) and "lunes 00:00 UTC" in str(e.value)
    with pytest.raises(ValueError, match="domingo UTC"):
        hi.abierto_vec(TRES_SEMANAS[:5], h)
    with pytest.raises(ValueError, match="domingo UTC"):
        hi.abierto(pd.Timestamp("2026-11-18 12:00", tz="UTC"), h)
    assert _abierto_vec_anterior(TRES_SEMANAS, h).sum() == 0  # lo que pasaba antes, sin aviso


@pytest.mark.parametrize("abre,cierra", [
    ({"dia": 4, "hora": "22:00"}, {"dia": 4, "hora": "22:00"}),   # igual
    ({"dia": 4, "hora": "22:01"}, {"dia": 4, "hora": "22:00"}),   # un minuto después
    ({"dia": 0, "hora": "03:00"}, {"dia": 0, "hora": "02:59"}),
    ({"dia": 6, "hora": "23:59"}, {"dia": 6, "hora": "23:59"}),
])
def test_validar_rechaza_abre_igual_o_posterior_al_cierre(abre, cierra):
    with pytest.raises(ValueError, match="debe ir ANTES del cierre"):
        hi.validar(_h(abre=abre, cierra=cierra))


@pytest.mark.parametrize("cambio", [
    {"abre": {"dia": 0, "hora": "24:00"}}, {"abre": {"dia": 0, "hora": "03:60"}}, {"abre": {"dia": 0, "hora": "3:00"}},
    {"abre": {"dia": 0, "hora": "0300"}}, {"abre": {"dia": 0, "hora": "aa:bb"}}, {"abre": {"dia": 0, "hora": " 03:00"}},
    {"abre": {"dia": 0, "hora": "03:00:00"}}, {"abre": {"dia": 0, "hora": None}}, {"abre": {"dia": 0, "hora": 300}},
    {"abre": {"dia": 0}}, {"cierra": {"dia": 4, "hora": "22:00 "}}, {"cierra": {"dia": 4, "hora": "99:99"}},
    {"abre": {"dia": 7, "hora": "03:00"}}, {"abre": {"dia": -1, "hora": "03:00"}},
    {"abre": {"dia": "0", "hora": "03:00"}},
    {"abre": {"dia": True, "hora": "03:00"}}, {"abre": {"dia": 0.0, "hora": "03:00"}}, {"abre": {"hora": "03:00"}},
    {"abre": None}, {"abre": "lunes 03:00"}, {"cierra": {"dia": 7, "hora": "00:00"}}, {"cierra": None},
    {"pausas": [{"desde": "24:00", "hasta": "01:00"}]}, {"pausas": [{"desde": "12:00", "hasta": "12:60"}]},
    {"pausas": [{"desde": "12:00"}]}, {"pausas": [{"hasta": "12:00"}]}, {"pausas": ["12:00-12:30"]},
    {"pausas": {"desde": "12:00", "hasta": "12:30"}}, {"pausas": None},
])
def test_validar_rechaza_horas_y_dias_imposibles(cambio):
    with pytest.raises(ValueError, match="Horario de IQ"):
        hi.validar(_h(**cambio))
    with pytest.raises(ValueError, match="Horario de IQ"):
        hi.abierto_vec(TRES_SEMANAS[:3], _h(**cambio))


def test_validar_mensajes_de_horas_imposibles():
    with pytest.raises(ValueError, match=r"«abre».*«dia» entero de 0 \(lunes\) a 6 \(domingo\)"):
        hi.validar(_h(abre={"dia": 7, "hora": "03:00"}))
    with pytest.raises(ValueError, match=r"la hora de «cierra» debe ser una hora «HH:MM» válida \(00–23 y 00–59\)"):
        hi.validar(_h(cierra={"dia": 4, "hora": "24:00"}))
    with pytest.raises(ValueError, match=r"el «hasta» de una pausa debe ser una hora «HH:MM» válida"):
        hi.validar(_h(pausas=[{"desde": "12:00", "hasta": "12:60"}]))


def test_validar_zona_utc_obligatoria():
    """La zona se escribe y es UTC: otra zona (o ninguna) no se lee como UTC en silencio."""
    for h in (_h(zona="America/Bogota"), _h(zona="utc"), {k: v for k, v in PRUDENTE_ANTES.items() if k != "zona"},
              None, []):
        with pytest.raises(ValueError, match="«zona» debe ser «UTC»"):
            hi.validar(h)
    with pytest.raises(ValueError, match="UTC"):
        hi.abierto_vec(TRES_SEMANAS[:3], _h(zona="America/Bogota"))


def test_horario_pausa_del_domingo_sigue_el_lunes_y_vencer_al_empezar_la_pausa_cuenta():
    """(Propuesta del verificador del 68, 2026-12-25.) Con un horario que abre el lunes 00:00 UTC, la pausa 23:30 →
    00:15 del domingo sigue el lunes: vela 00:05 cerrada, 00:20 abierta. Con la pausa 12:00 → 12:30, el contrato que
    vence justo a las 12:00 (vela 11:56) cuenta, como el que vence a las 22:00 del viernes; el de la vela 11:57 no."""
    h = {**hi.PRUDENTE, "abre": {"dia": 0, "hora": "00:00"}, "pausas": [{"desde": "23:30", "hasta": "00:15"}]}
    v = pd.DatetimeIndex(["2026-11-02 00:05", "2026-11-02 00:20"], tz="UTC")
    assert list(hi.abierto_vec(v, h)) == [False, True]
    h = {**hi.PRUDENTE, "pausas": [{"desde": "12:00", "hasta": "12:30"}]}
    v = pd.DatetimeIndex(["2026-11-04 11:56", "2026-11-04 11:57"], tz="UTC")
    assert list(hi.abierto_vec(v, h)) == [True, False]


def test_horario_pausa_de_duracion_cero_se_rechaza():
    """(Propuesta del verificador del 68, AJUSTADA a la precisión del 2026-12-25, hallazgo 24 del juez.) Antes, una
    pausa con desde = hasta se leía como una pausa de 24 h y cerraba todas las velas sin aviso; ahora es un error al
    validar y al usar el horario. Una pausa de 1 min (12:00 → 12:01) sigue siendo válida: solo cierra lo que la
    cruza."""
    h = {**hi.PRUDENTE, "pausas": [{"desde": "12:00", "hasta": "12:00"}]}
    v = pd.DatetimeIndex(["2026-11-04 06:00", "2026-11-04 18:00"], tz="UTC")
    assert list(_abierto_vec_anterior(v, h)) == [False, False]  # la lectura vieja
    with pytest.raises(ValueError, match="empieza y termina a la misma hora"):
        hi.validar(h)
    with pytest.raises(ValueError, match="empieza y termina a la misma hora"):
        hi.abierto_vec(v, h)
    corta = {**hi.PRUDENTE, "pausas": [{"desde": "12:00", "hasta": "12:01"}]}
    v = pd.DatetimeIndex(["2026-11-04 06:00", "2026-11-04 11:56", "2026-11-04 11:57", "2026-11-04 12:00",
                          "2026-11-04 18:00"], tz="UTC")
    assert list(hi.abierto_vec(v, corta)) == [True, True, False, True, True]


def test_huella_del_archivo_real_es_la_congelada():
    """Notas comunes, 9: el SHA-256 de config/horario_iq_blitz.json es el fijado en el código. Si Fredy confirma el
    horario antes del 2027-01-12, el mismo commit fechado cambia el archivo y `HUELLA_CONGELADA`."""
    assert hashlib.sha256(REAL.read_bytes()).hexdigest() == hi.HUELLA_CONGELADA == hi.huella(REAL)
    assert len(hi.HUELLA_CONGELADA) == 64 and int(hi.HUELLA_CONGELADA, 16) >= 0


def test_cargar_congelado_lee_el_real_desde_la_carpeta_de_trabajo(monkeypatch):
    """Como la cola (en la raíz del repo): sin argumentos lee config/horario_iq_blitz.json, comprueba su huella, lo
    valida y lo devuelve tal cual."""
    assert hi.CONFIG.as_posix() == "config/horario_iq_blitz.json"
    assert hi.cargar_congelado.__defaults__ == (hi.CONFIG,) and hi.cargar.__defaults__ == (hi.CONFIG,)
    monkeypatch.chdir(RAIZ)
    assert hi.cargar_congelado() == json.loads(REAL.read_text(encoding="utf-8")) == hi.cargar_congelado(REAL)


def test_cargar_congelado_archivo_ausente_o_alterado_es_error_con_codigo_1(tmp_path):
    """Falta el archivo, o cualquier byte cambia (un espacio, otra hora): SystemExit con mensaje (código 1, la cola lo
    anota como FALLÓ), nunca la espera (código 3) ni el horario prudente por defecto."""
    from tradingbot.research.sin_evaluar import SinEvaluar

    with pytest.raises(SystemExit) as e:
        hi.cargar_congelado(tmp_path / "config" / "horario_iq_blitz.json")
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)
    assert "falta" in e.value.code and "horario_iq_blitz.json" in e.value.code
    (tmp_path / "carpeta.json").mkdir()
    with pytest.raises(SystemExit, match="falta"):
        hi.cargar_congelado(tmp_path / "carpeta.json")
    original = REAL.read_bytes()
    otra_hora = original.replace(b'"hora": "22:00"', b'"hora": "21:00"')
    assert otra_hora != original
    for i, contenido in enumerate((original + b" ", otra_hora, original.replace(b"\n", b"\r\n"))):
        f = tmp_path / f"h{i}.json"
        f.write_bytes(contenido)
        with pytest.raises(SystemExit) as e:
            hi.cargar_congelado(f)
        m = e.value.code
        assert isinstance(m, str) and not isinstance(e.value, SinEvaluar)
        assert f"esperada {hi.HUELLA_CONGELADA}" in m and f"encontrada {hashlib.sha256(contenido).hexdigest()}" in m
        assert "antes del 2027-01-12" in m and "en el mismo commit fechado" in m


def test_cargar_congelado_valida_despues_de_la_huella(tmp_path, monkeypatch):
    """Con la huella al día (el commit del Paso 0), un horario no válido sigue siendo un error al leerlo."""
    f = tmp_path / "h.json"
    f.write_text(json.dumps(_h(abre={"dia": 6, "hora": "22:00"})), encoding="utf-8")
    monkeypatch.setattr(hi, "HUELLA_CONGELADA", hashlib.sha256(f.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="domingo UTC"):
        hi.cargar_congelado(f)
    bueno = _h(pausas=[{"desde": "12:00", "hasta": "12:30"}], confirmado_por_usuario=True)
    f.write_text(json.dumps(bueno), encoding="utf-8")
    monkeypatch.setattr(hi, "HUELLA_CONGELADA", hashlib.sha256(f.read_bytes()).hexdigest())
    assert hi.cargar_congelado(f) == bueno


def test_el_panel_sigue_con_cargar_sin_huella(tmp_path):
    """El panel de práctica (cli.py, live/blitz.py) sigue leyendo con `cargar`: sin el archivo, el prudente; con otro
    contenido, ese contenido (la huella solo la exigen los evaluadores)."""
    assert hi.cargar(tmp_path / "no.json") == hi.PRUDENTE
    f = tmp_path / "h.json"
    f.write_text(json.dumps(_h(cierra={"dia": 4, "hora": "21:00"})), encoding="utf-8")
    assert hi.cargar(f)["cierra"] == {"dia": 4, "hora": "21:00"}


@pytest.mark.parametrize("hora", ["00:00", "12:00", "23:59"])
def test_pausa_de_duracion_cero_se_rechaza_a_cualquier_hora(hora):
    """También a medianoche (00:00 → 00:00, minuto 0 del día): ninguna hora queda exenta (revisión de los parches,
    2026-12-25)."""
    h = {**hi.PRUDENTE, "pausas": [{"desde": hora, "hasta": hora}]}
    with pytest.raises(ValueError, match="empieza y termina a la misma hora"):
        hi.validar(h)
