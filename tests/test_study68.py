"""Estudio 68: confirmación del gran bot del blitz de BTC (registro `granblitz`), H68 y H68-ab. Todo con registros
sintéticos en tmp_path (nunca el registro sellado)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.live import horario_iq
from tradingbot.research import dias_perdidos as dp
from tradingbot.research import study64 as s64, study68 as s68
from tradingbot.research.sin_evaluar import SinEvaluar
from tradingbot.research.study63 import _boot_semanas

ENERO = pd.Timestamp("2027-01-20", tz="UTC")
ABRIL = pd.Timestamp("2027-04-28", tz="UTC")
Q = lambda *_: None  # noqa: E731
H = dict(horario_iq.PRUDENTE)
REAL_HORARIO = Path(__file__).resolve().parents[1] / "config" / "horario_iq_blitz.json"


def _fila(v, p_gran, p_base, res, sg=None, sb=None, q=0.001):
    sg = (max(p_gran, 1 - p_gran) >= 0.6) if sg is None else sg
    sb = (max(p_base, 1 - p_base) >= 0.6) if sb is None else sb
    return {"vela": pd.Timestamp(v).isoformat(), "opiniones": {}, "p_gran": p_gran, "p_base": p_base, "q": q,
            "senal_gran": sg, "senal_base": sb, "horario_usuario": 2 <= pd.Timestamp(v).hour < 6, "resultado": res}


def _reg(tmp_path, gana_gran=0.6, dias=85, seed=0, saltar=(), hasta=None):
    """Registro con el formato de `gran_bot.filas_blitz`: 24 velas por día (una por hora, minuto 10)."""
    rng = np.random.default_rng(seed)
    reg = tmp_path / "granblitz"
    reg.mkdir(parents=True)
    fin = pd.Timestamp(hasta, tz="UTC") if hasta else s68.INICIO + pd.Timedelta(days=dias)
    for d in pd.date_range(s68.INICIO, fin, freq="D", inclusive="left"):
        if f"{d:%Y-%m-%d}" in saltar:
            continue
        filas = []
        for h in range(24):
            v = d + pd.Timedelta(hours=h, minutes=10)
            sube = rng.uniform() < 0.5
            ok = rng.uniform() < gana_gran
            pg = (0.65 if sube else 0.35) if ok else (0.35 if sube else 0.65)
            pb = 0.65 if h % 2 else 0.5  # la base opera la mitad, CALL, al azar
            filas.append(_fila(v, pg, pb, 1 if sube else -1))
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return reg


def _fijo(tmp_path, n_ops, gana=True, base=False, hasta="2027-01-19", hora=10):
    """Exactamente `n_ops` velas del gran bot (CALL), repartidas por días, de lunes a viernes a las `hora` UTC."""
    reg = tmp_path / "granblitz"
    reg.mkdir(parents=True)
    dias = pd.date_range(s68.INICIO, pd.Timestamp(hasta, tz="UTC"), freq="D", inclusive="left")
    lab = [d for d in dias if d.dayofweek < 5]
    por = {d: [] for d in dias}
    for k in range(n_ops):
        d = lab[k % len(lab)]
        v = d + pd.Timedelta(hours=hora, minutes=k // len(lab))
        por[d].append(_fila(v, 0.7, 0.7 if base else 0.5, 1 if gana else -1))
    for d, filas in por.items():
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return reg


def test_constantes_del_pre_registro():
    assert s68.REGISTRO.as_posix() == "results/registro/granblitz"
    assert s68.SALIDA.as_posix() == "results/estudio68"
    assert s68.run.__defaults__[:2] == (s68.REGISTRO, s68.SALIDA)
    assert s68.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s68.MIRADAS == {"enero": (pd.Timestamp("2027-01-19", tz="UTC"), 0.01),
                           "abril": (pd.Timestamp("2027-04-27", tz="UTC"), 0.04)}
    assert s68.MIN_OPS == 300 and s68.N_BOOT == 10_000 and s68.SEMILLA == 68
    assert (s68.PAGO, s68.MARGEN) == (0.86, 0.02) and s68.HIPOTESIS == ("H68", "H68-ab")


def test_puerta_de_fecha_antes_de_leer_el_registro(tmp_path, monkeypatch):
    def no(*a, **k):
        raise AssertionError("leyó el registro antes de la puerta")

    monkeypatch.setattr(s68, "cargar", no)
    monkeypatch.setattr(s64, "dias_faltantes", no)
    for mirada, hoy, texto in (("enero", "2027-01-18 23:59", "2027-01-19"), ("abril", "2027-04-26", "2027-04-27")):
        with pytest.raises(SystemExit, match=f"desde el {texto}; no antes") as e:
            s68.run(mirada, tmp_path / "r", tmp_path / "o", hoy=pd.Timestamp(hoy, tz="UTC"))
        assert not isinstance(e.value, SinEvaluar)
    with pytest.raises(SystemExit, match="desconocida"):
        s68.run("julio", tmp_path / "r", tmp_path / "o", hoy=ABRIL)


def test_segunda_corrida_no_carga_ni_muestra_nada(tmp_path, monkeypatch):
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text("{}")

    def no(*a, **k):
        raise AssertionError("cargó")

    monkeypatch.setattr(s68, "cargar", no)
    monkeypatch.setattr(s64, "dias_faltantes", no)
    dicho = []
    with pytest.raises(SystemExit, match="ya se evaluó") as e:
        s68.run("enero", tmp_path / "r", o, hoy=ENERO, log=dicho.append)
    assert not isinstance(e.value, SinEvaluar) and not dicho


def test_ganancias_limites_y_filtros_calculados_a_mano(tmp_path):
    """Por día (lunes a domingo): CALL gana (+0,86), PUT pierde (−1), empate (0), sin resultado (fuera y contada), marca
    del registro False aunque la p redondeada daría True (no opera), duplicado (fuera). Más filas fuera del periodo."""
    reg = tmp_path / "granblitz"
    reg.mkdir()
    esperado_g, esperado_b, idx = [], [], []
    rng = np.random.default_rng(5)
    for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left"):
        v = [d + pd.Timedelta(hours=10, minutes=k) for k in range(6)]
        y0 = 1 if rng.uniform() < 0.5 else -1
        filas = [_fila(v[0], 0.7, 0.5, y0),  # gran CALL gana o pierde al azar; base no opera
                 _fila(v[1], 0.3, 0.7, 1),  # gran PUT pierde; base CALL gana
                 _fila(v[2], 0.7, 0.7, 0),  # empate: 0 para los dos
                 _fila(v[3], 0.7, 0.5, None),  # sin resultado: fuera
                 _fila(v[4], 0.7, 0.5, 1, sg=False),  # el registro dice que no opera: no opera
                 _fila(v[0], 0.3, 0.5, -1)]  # duplicado de v[0]: se queda la primera
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
        esperado_g += [0.86 if y0 > 0 else -1.0, -1.0, 0.0, 0.0]
        esperado_b += [0.0, 0.86, 0.0, 0.0]
        idx += v[:3] + [v[4]]
    with open(reg / "2027-01-18.jsonl", "a") as f:
        f.write(json.dumps(_fila("2027-01-19T00:00:00+00:00", 0.9, 0.5, 1)) + "\n")
        f.write(json.dumps(_fila("2026-10-25T23:59:00+00:00", 0.9, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=300, horario=H, log=Q)
    gg, gb = np.array(esperado_g), np.array(esperado_b)
    t = pd.DatetimeIndex(idx)
    iso = t.isocalendar()
    sem = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    r = rep["hipotesis"]["H68"]
    ndias = 85
    assert r["gran_bot"]["operaciones"] == 3 * ndias and r["base"]["operaciones"] == 2 * ndias
    dec = gg[gg != 0]
    assert r["gran_bot"]["empates"] == ndias and r["gran_bot"]["acierto_sin_empates"] == pytest.approx((dec > 0).mean())
    assert r["principal"]["ganancia_gran"] == pytest.approx(gg.sum())
    assert r["principal"]["delta_ganancia"] == pytest.approx(gg.sum() - gb.sum())
    assert r["principal"]["limite_gran"] == pytest.approx(np.quantile(_boot_semanas(gg, sem, 300, 68), 0.01))
    assert r["principal"]["limite_gran"] != pytest.approx(np.quantile(_boot_semanas(gg, sem, 300, 64), 0.01))
    assert r["principal"]["limite_gran"] != pytest.approx(np.quantile(_boot_semanas(gg, sem, 300, 68), 0.025))
    assert r["principal"]["limite_delta"] == pytest.approx(np.quantile(_boot_semanas(gg - gb, sem, 300, 69), 0.01))
    assert rep["sin_resultado"] == {"gran_bot": ndias, "base": 0}
    assert rep["informativo"]["marcas_que_cambiarian_con_p_redondeada"] == {"gran_bot": ndias, "base": 0}
    assert rep["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    # H68-ab: solo velas de lunes a viernes (la de las 10:00 UTC está dentro del horario prudente)
    lab = np.asarray(t.dayofweek < 5)
    rab = rep["hipotesis"]["H68-ab"]
    assert rab["principal"]["ganancia_gran"] == pytest.approx(gg[lab].sum())
    assert rab["principal"]["limite_gran"] == pytest.approx(
        np.quantile(_boot_semanas(gg[lab], sem[lab], 300, 68), 0.01))
    assert rep["informativo"]["horas_cerradas"]["gran_bot"]["operaciones"] == 3 * int((~lab).sum() / 4)


def test_bordes_del_horario_abierto(tmp_path):
    """Viernes 21:55 (vence 21:59) y 21:56 (vence 22:00) cuentan; 21:57 (vence 22:01) no. Lunes 02:59 (compra 03:00)
    cuenta; 02:58 no. Domingo nunca."""
    v = pd.DatetimeIndex(["2026-10-30 21:55", "2026-10-30 21:56", "2026-10-30 21:57", "2026-11-02 02:59",
                          "2026-11-02 02:58", "2026-11-01 12:00"], tz="UTC")
    assert list(horario_iq.abierto_vec(v, H)) == [True, True, False, True, False, False]
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-10-30.jsonl", "a") as f:
        for t in v[:3]:
            f.write(json.dumps(_fila(t, 0.7, 0.5, 1)) + "\n")
    with open(reg / "2026-11-02.jsonl", "a") as f:
        for t in v[3:5]:
            f.write(json.dumps(_fila(t, 0.7, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["gran_bot"]["operaciones"] == 5
    assert rep["hipotesis"]["H68-ab"]["gran_bot"]["operaciones"] == 3
    inf = rep["informativo"]
    assert inf["primera_hora_tras_apertura"]["gran_bot"]["operaciones"] == 1  # lunes 02:59 → compra 03:00
    assert inf["viernes_17_22_bogota"]["gran_bot"]["operaciones"] == 0  # 21:55–21:57 es antes de las 22:00 UTC


def test_viernes_17_22_bogota(tmp_path):
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-10-30.jsonl", "a") as f:
        for t in ("2026-10-30 21:59", "2026-10-30 22:00", "2026-10-30 23:30"):
            f.write(json.dumps(_fila(pd.Timestamp(t, tz="UTC"), 0.7, 0.5, 1)) + "\n")
    with open(reg / "2026-10-31.jsonl", "a") as f:
        for t in ("2026-10-31 02:59", "2026-10-31 03:00"):
            f.write(json.dumps(_fila(pd.Timestamp(t, tz="UTC"), 0.7, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["informativo"]["viernes_17_22_bogota"]["gran_bot"]["operaciones"] == 3


def test_pasa_solo_si_gana_y_mejora_y_300(tmp_path):
    rep = s68.run("enero", _fijo(tmp_path / "a", 300), tmp_path / "oa", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert all(r["veredicto"] == "PASA" for r in rep["hipotesis"].values()) and rep["consecuencia_cumplida"]
    rep = s68.run("enero", _fijo(tmp_path / "b", 299), tmp_path / "ob", hoy=ENERO, n_boot=50, horario=H, log=Q)
    c = rep["hipotesis"]["H68"]["principal"]["criterios"]
    assert c == {"gran_bot_gana": True, "mejora_a_la_base": True, "min_300": False}
    assert rep["hipotesis"]["H68"]["veredicto"] == "sigue hasta abril" and not rep["consecuencia_cumplida"]
    # gana pero la base es idéntica: ΔG = 0 → límite 0, no > 0
    rep = s68.run("enero", _fijo(tmp_path / "c", 400, base=True), tmp_path / "oc", hoy=ENERO, n_boot=50, horario=H,
                  log=Q)
    r = rep["hipotesis"]["H68"]
    assert r["principal"]["limite_delta"] == 0 and r["principal"]["criterios"]["mejora_a_la_base"] is False
    assert r["principal"]["criterios"]["gran_bot_gana"] is True and not r["pasa"]
    rep = s68.run("enero", _fijo(tmp_path / "d", 400, gana=False), tmp_path / "od", hoy=ENERO, n_boot=50, horario=H,
                  log=Q)
    assert rep["hipotesis"]["H68"]["principal"]["criterios"]["gran_bot_gana"] is False


def test_solo_pasa_h68_por_el_fin_de_semana(tmp_path):
    """300 velas ganadoras entre semana + 200 el fin de semana con hora cerrada: H68 tiene 500; H68-ab 300."""
    reg = _fijo(tmp_path, 300)
    fines = [d for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left")
             if d.dayofweek == 6]
    for k in range(200):
        d = fines[k % len(fines)]
        with open(reg / f"{d:%Y-%m-%d}.jsonl", "a") as f:
            f.write(json.dumps(_fila(d + pd.Timedelta(hours=12, minutes=k // len(fines)), 0.7, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["gran_bot"]["operaciones"] == 500
    assert rep["hipotesis"]["H68-ab"]["gran_bot"]["operaciones"] == 300


def test_abril_solo_evalua_las_que_no_pasaron(tmp_path):
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": True}, "H68-ab": {"pasa": False}}}))
    rep = s68.run("abril", _fijo(tmp_path / "a", 300, hasta="2027-04-27"), o, hoy=ABRIL, n_boot=50, horario=H, log=Q)
    assert rep["pendientes"] == ["H68-ab"] and list(rep["hipotesis"]) == ["H68-ab"]
    assert rep["ya_pasaron"] == ["H68"] and rep["consecuencia_cumplida"] and rep["alfa"] == 0.04
    o2 = tmp_path / "o2"
    o2.mkdir()
    (o2 / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": True}, "H68-ab": {"pasa": True}}}))
    with pytest.raises(SystemExit, match="no hay más miradas") as e:
        s68.run("abril", tmp_path / "r", o2, hoy=ABRIL)
    assert not isinstance(e.value, SinEvaluar)


def test_abril_veredictos(tmp_path):
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": False}, "H68-ab": {"pasa": False}}}))
    rep = s68.run("abril", _fijo(tmp_path / "a", 299, hasta="2027-04-27"), o, hoy=ABRIL, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["veredicto"] == "SIN CONCLUSIÓN (menos de 300 operaciones)"
    o2 = tmp_path / "o2"
    o2.mkdir()
    (o2 / "enero.json").write_text((o / "enero.json").read_text())
    rep = s68.run("abril", _fijo(tmp_path / "b", 300, gana=False, hasta="2027-04-27"), o2, hoy=ABRIL, n_boot=50,
                  horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["veredicto"] == "NO PASA"


def test_alfa_semilla_remuestreos_y_fin_por_mirada(tmp_path, monkeypatch):
    reg = _reg(tmp_path, gana_gran=0.5, seed=3, dias=183)
    vistos = []
    real = s68.evaluar

    def espia(df, alfa, n_boot, seed=s68.SEMILLA):
        vistos.append((alfa, n_boot, seed, df.index.min(), df.index.max()))
        return real(df, alfa, 50, seed)

    monkeypatch.setattr(s68, "evaluar", espia)
    s68.run("enero", reg, tmp_path / "o", hoy=ENERO, horario=H, log=Q)
    assert [x[:3] for x in vistos] == [(0.01, 10_000, 68)] * 2
    assert pd.Timestamp("2027-01-18", tz="UTC") <= vistos[0][4] < pd.Timestamp("2027-01-19", tz="UTC")
    assert vistos[0][3] < pd.Timestamp("2026-10-27", tz="UTC")
    s68.run("abril", reg, tmp_path / "o", hoy=ABRIL, horario=H, log=Q)
    assert [x[:3] for x in vistos[2:]] == [(0.04, 10_000, 68)] * 2
    assert pd.Timestamp("2027-04-26", tz="UTC") <= vistos[2][4] < pd.Timestamp("2027-04-27", tz="UTC")
    assert vistos[2][3] == vistos[0][3]  # abril acumula desde el 2026-10-26


def test_dias_faltantes_y_mirada_previa_esperan_con_codigo_3(tmp_path):
    for dia in ("2026-10-26", "2026-12-01", "2027-01-18"):
        reg = _reg(tmp_path / dia, saltar=(dia,))
        with pytest.raises(SinEvaluar, match=rf"Estudio 68: faltan 1 días en el registro \({dia}\)") as e:
            s68.run("enero", reg, tmp_path / dia / "o", hoy=ENERO, n_boot=50, horario=H)
        assert e.value.code == 3 and not (tmp_path / dia / "o").exists()
    with pytest.raises(SinEvaluar, match="primero va la mirada de enero") as e:
        s68.run("abril", tmp_path / "x", tmp_path / "o", hoy=ABRIL, n_boot=50)
    assert e.value.code == 3


def test_dias_perdidos_cuentan_no_se_leen_y_se_listan(tmp_path):
    reg = _reg(tmp_path, gana_gran=0.5, seed=3, dias=200, saltar=("2026-10-26", "2026-12-01", "2027-02-01"))
    (reg / dp.ARCHIVO).write_text("2027-05-03\n2026-12-01\n2026-10-20\n2027-02-01\n2026-10-26\n", encoding="utf-8")
    (reg / "2026-12-01.jsonl").write_text(json.dumps(_fila("2026-12-01T10:00:00+00:00", 0.9, 0.5, 1)) + "\n")
    df, _ = s68.cargar(reg, s68.MIRADAS["enero"][0])
    assert pd.Timestamp("2026-12-01 10:00", tz="UTC") not in df.index
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["dias_perdidos"] == ["2026-10-26", "2026-12-01"]
    rep = s68.run("abril", reg, tmp_path / "o", hoy=ABRIL, n_boot=50, horario=H, log=Q)
    assert rep["dias_perdidos"] == ["2026-10-26", "2026-12-01", "2027-02-01"]


def test_usa_el_horario_congelado_por_defecto(tmp_path, monkeypatch):
    """Sin `horario`, run usa `cargar_congelado` (con huella; revisión del 2026-12-25), nunca `cargar` (del panel)."""
    usado = []
    monkeypatch.setattr(horario_iq, "cargar_congelado", lambda *a, **k: usado.append(1) or dict(H))
    monkeypatch.setattr(horario_iq, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sin huella")))
    rep = s68.run("enero", _fijo(tmp_path, 10), tmp_path / "o", hoy=ENERO, n_boot=50, log=Q)
    assert usado and rep["horario_iq"]["abre"] == {"dia": 0, "hora": "03:00"}


def test_cli_codigos_de_salida(tmp_path, monkeypatch):
    reg = _reg(tmp_path, saltar=("2027-01-18",))
    monkeypatch.setattr(s68.pd.Timestamp, "now", classmethod(lambda cls, tz=None: ENERO))
    monkeypatch.setattr(s68.run, "__defaults__", (reg, tmp_path / "o", None, 50, H, Q))
    assert cli.main(["research", "study68", "--mirada", "enero"]) == 3
    (reg / "2027-01-18.jsonl").write_text("")
    assert cli.main(["research", "study68", "--mirada", "enero"]) == 0
    assert (tmp_path / "o" / "enero.json").exists()
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study68", "--mirada", "enero"])
    assert not isinstance(e.value, SinEvaluar) and "ya se evaluó" in str(e.value.code)


# --- huecos que dejaron vivas las mutaciones sembradas (2026-12-14) ---------------------------------------------------

def test_sin_operaciones_del_gran_bot_el_limite_es_0_y_no_gana(tmp_path):
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-11-03.jsonl", "a") as f:
        f.write(json.dumps(_fila("2026-11-03T10:00:00+00:00", 0.5, 0.7, 1)) + "\n")  # solo opera la base
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    r = rep["hipotesis"]["H68"]["principal"]
    assert r["limite_gran"] == 0 and r["criterios"]["gran_bot_gana"] is False


def test_p_exactamente_0_5_es_call_y_sin_resultado_por_marca(tmp_path):
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-11-03.jsonl", "a") as f:
        f.write(json.dumps(_fila("2026-11-03T10:00:00+00:00", 0.5, 0.5, 1, sg=True)) + "\n")  # CALL gana
        f.write(json.dumps(_fila("2026-11-03T10:01:00+00:00", 0.5, 0.7, None)) + "\n")  # sin resultado, solo base
        f.write(json.dumps(_fila("2026-11-03T10:02:00+00:00", 0.7, 0.5, None)) + "\n")  # sin resultado, solo gran
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["principal"]["ganancia_gran"] == pytest.approx(0.86)
    assert rep["sin_resultado"] == {"gran_bot": 1, "base": 1}


def test_primera_hora_tras_apertura_excluye_la_compra_de_las_04_00(tmp_path):
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-11-02.jsonl", "a") as f:
        for t in ("2026-11-02T02:59:00+00:00", "2026-11-02T03:58:00+00:00", "2026-11-02T03:59:00+00:00"):
            f.write(json.dumps(_fila(t, 0.7, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["informativo"]["primera_hora_tras_apertura"]["gran_bot"]["operaciones"] == 2


def test_consecuencia_exige_las_dos(tmp_path):
    """299 ganadoras entre semana + 200 en domingo: H68 pasa (499), H68-ab no (299) → sin consecuencia práctica."""
    reg = _fijo(tmp_path, 299)
    fines = [d for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left")
             if d.dayofweek == 6]
    for k in range(200):
        d = fines[k % len(fines)]
        with open(reg / f"{d:%Y-%m-%d}.jsonl", "a") as f:
            f.write(json.dumps(_fila(d + pd.Timedelta(hours=12, minutes=k // len(fines)), 0.7, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["pasa"] and not rep["hipotesis"]["H68-ab"]["pasa"]
    assert rep["consecuencia_cumplida"] is False


# --- revisión independiente del 2026-12-14: huecos señalados ------------------------------------------------------------

def test_semilla_de_delta_es_69_con_base_variable(tmp_path):
    rng = np.random.default_rng(11)
    reg = tmp_path / "granblitz"
    reg.mkdir()
    gg, gb, idx = [], [], []
    for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left"):
        filas = []
        for k in range(3):
            v = d + pd.Timedelta(hours=10, minutes=k)
            y = 1 if rng.uniform() < 0.5 else -1
            pb = 0.7 if rng.uniform() < 0.5 else 0.5
            filas.append(_fila(v, 0.7, pb, y))
            gg.append(0.86 if y > 0 else -1.0)
            gb.append((0.86 if y > 0 else -1.0) if pb == 0.7 else 0.0)
            idx.append(v)
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=300, horario=H, log=Q)
    t = pd.DatetimeIndex(idx)
    iso = t.isocalendar()
    sem = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    d = np.array(gg) - np.array(gb)
    r = rep["hipotesis"]["H68"]["principal"]
    assert r["limite_delta"] == pytest.approx(np.quantile(_boot_semanas(d, sem, 300, 69), 0.01))
    assert r["limite_delta"] != pytest.approx(np.quantile(_boot_semanas(d, sem, 300, 68), 0.01))
    assert r["semillas"] == [68, 69]


def test_registro_sin_filas_no_es_error(tmp_path):
    reg = _fijo(tmp_path, 0)
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    r = rep["hipotesis"]["H68"]
    assert r["gran_bot"] == {"operaciones": 0} and r["veredicto"] == "sigue hasta abril"
    o = tmp_path / "o2"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": False}, "H68-ab": {"pasa": False}}}))
    rep = s68.run("abril", _fijo(tmp_path / "b", 0, hasta="2027-04-27"), o, hoy=ABRIL, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["veredicto"] == "SIN CONCLUSIÓN (menos de 300 operaciones)"


def test_bordes_de_inicio_de_fecha_y_horario_usuario(tmp_path):
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-10-26.jsonl", "a") as f:
        for t in ("2026-10-26T00:00:00+00:00", "2026-10-26T05:59:00+00:00", "2026-10-26T06:00:00+00:00"):
            f.write(json.dumps(_fila(t, 0.7, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=pd.Timestamp("2027-01-19", tz="UTC"), n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["gran_bot"]["operaciones"] == 3  # la de las 00:00 del primer día cuenta
    u = rep["informativo"]["horario_usuario_2_6_utc"]["gran_bot"]
    assert u["operaciones"] == 1 and u["ganancia_total"] == pytest.approx(0.86)


def test_marca_ausente_no_opera_y_marcas_recalculadas_con_empate_reembolsado(tmp_path):
    """Una marca ausente cuenta como «no opera»; el informativo recalcula con empate reembolsado (con «pierde» la fila
    de q = 0,5 cambiaría de marca: EV 0,151 frente a −0,349)."""
    reg = _fijo(tmp_path, 0)
    with open(reg / "2026-11-03.jsonl", "a") as f:
        x = _fila("2026-11-03T10:00:00+00:00", 0.7, 0.5, 1)
        x["senal_gran"] = None
        f.write(json.dumps(x) + "\n")
        f.write(json.dumps(_fila("2026-11-03T10:02:00+00:00", 0.7, 0.5, 1, sg=True, q=0.5)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68"]["gran_bot"]["operaciones"] == 1
    assert rep["informativo"]["marcas_que_cambiarian_con_p_redondeada"]["gran_bot"] == 1  # solo la de marca ausente


# --- verificación independiente del 2026-12-25 (sesión local): -------------------------------------------------------
# Cubre lo que seguía en verde al sembrar errores: α de abril DENTRO de los dos cuantiles (réplica aparte del
# remuestreo), «pasa» con solo la ganancia en contra, el empate en el mínimo de 300, la consecuencia sin H68, el reloj
# en UTC con que la cola llama a `run`, días perdidos en el primer y el último día de cada mirada (perdidos.txt
# desordenado), la CLI con abril, dos informativos y bordes del horario de IQ (pausas, zona, archivo por defecto).


def _replica_cuantil(g, velas, alfa, n_boot, semilla):
    """Cuantil α de la suma remuestreando semanas ISO enteras con reemplazo, escrito aparte de `_boot_semanas`:
    etiqueta año ISO·100 + semana ISO de la vela de decisión, sumas por semana en orden y numpy con la semilla dada."""
    etiquetas = [int(f"{t:%G%V}") for t in velas]
    semanas = sorted(set(etiquetas))
    sumas = np.array([sum(x for x, e in zip(g, etiquetas) if e == w) for w in semanas])
    idx = np.random.default_rng(semilla).integers(0, len(semanas), size=(n_boot, len(semanas)))
    return float(np.quantile(sumas[idx].sum(axis=1), alfa))


def _escribir_por_dia(reg, filas):
    """Escribe las filas en el archivo de su día (vela en UTC); crea los días vacíos de la muestra de enero."""
    reg.mkdir(parents=True, exist_ok=True)
    por = {}
    for x in filas:
        por.setdefault(f"{pd.Timestamp(x['vela']):%Y-%m-%d}", []).append(x)
    for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left"):
        por.setdefault(f"{d:%Y-%m-%d}", [])
    for dia, xs in por.items():
        (reg / f"{dia}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in xs))
    return reg


def test_abril_usa_alfa_0_04_en_los_dos_cuantiles_con_replica_aparte(tmp_path):
    """Abril: el límite de la ganancia (semilla 68) y el de ΔG (semilla 69) son el cuantil 4 %, no el 1 % de enero,
    en H68 y en H68-ab. Se comprueba con una réplica del remuestreo escrita aparte."""
    rng = np.random.default_rng(21)
    filas, velas, gg, gb = [], [], [], []
    for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-04-27", tz="UTC"), freq="D", inclusive="left"):
        for k in range(3):
            v = d + pd.Timedelta(hours=10, minutes=k)
            y = 1 if rng.uniform() < 0.5 else -1
            pb = 0.7 if rng.uniform() < 0.5 else 0.5  # la base opera (CALL) en la mitad
            filas.append(_fila(v, 0.7, pb, y))
            velas.append(v)
            gg.append(0.86 if y > 0 else -1.0)
            gb.append((0.86 if y > 0 else -1.0) if pb == 0.7 else 0.0)
    reg = _escribir_por_dia(tmp_path / "granblitz", filas)
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": False}, "H68-ab": {"pasa": False}}}))
    rep = s68.run("abril", reg, o, hoy=ABRIL, n_boot=400, horario=H, log=Q)
    d = [a - b for a, b in zip(gg, gb)]
    lab = [i for i, v in enumerate(velas) if v.dayofweek < 5]  # las 10:00 UTC de lunes a viernes: horario abierto
    for h, idx in (("H68", range(len(velas))), ("H68-ab", lab)):
        r = rep["hipotesis"][h]["principal"]
        vs, g, dd = [velas[i] for i in idx], [gg[i] for i in idx], [d[i] for i in idx]
        assert r["limite_gran"] == pytest.approx(_replica_cuantil(g, vs, 0.04, 400, 68))
        assert r["limite_delta"] == pytest.approx(_replica_cuantil(dd, vs, 0.04, 400, 69))
        assert r["limite_gran"] != pytest.approx(_replica_cuantil(g, vs, 0.01, 400, 68))
        assert r["limite_delta"] != pytest.approx(_replica_cuantil(dd, vs, 0.01, 400, 69))


def test_no_pasa_si_solo_falla_la_ganancia_del_gran_bot(tmp_path):
    """ΔG > 0 y ≥ 300 operaciones, pero el gran bot pierde: 400 velas donde operan los dos y pierden (ΔG 0) y 100
    donde solo opera la base y pierde (ΔG +1), en todas las semanas. «pasa» exige los tres criterios."""
    dias = pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left")
    lab = [d for d in dias if d.dayofweek < 5]
    vela = lambda k, hora: lab[k % len(lab)] + pd.Timedelta(hours=hora, minutes=k // len(lab))  # noqa: E731
    filas = [_fila(vela(k, 10), 0.7, 0.7, -1) for k in range(400)]  # operan los dos y pierden: ΔG 0
    filas += [_fila(vela(k, 12), 0.5, 0.7, -1) for k in range(100)]  # solo la base, pierde: ΔG +1
    rep = s68.run("enero", _escribir_por_dia(tmp_path / "granblitz", filas), tmp_path / "o", hoy=ENERO, n_boot=50,
                  horario=H, log=Q)
    for h in ("H68", "H68-ab"):
        r = rep["hipotesis"][h]
        assert r["principal"]["criterios"] == {"gran_bot_gana": False, "mejora_a_la_base": True, "min_300": True}
        assert r["pasa"] is False and r["veredicto"] == "sigue hasta abril"
    assert rep["consecuencia_cumplida"] is False


def test_el_empate_cuenta_como_operacion_para_el_minimo_de_300(tmp_path):
    """299 ganadoras + 1 empate = 300 operaciones del gran bot (como `study66._resumen` y la nota del 44): pasa. Sin
    contar el empate serían 299 y no pasaría."""
    reg = _fijo(tmp_path, 299)
    with open(reg / "2026-11-04.jsonl", "a") as f:
        f.write(json.dumps(_fila("2026-11-04T15:00:00+00:00", 0.7, 0.5, 0)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    for h in ("H68", "H68-ab"):
        r = rep["hipotesis"][h]
        assert r["gran_bot"]["operaciones"] == 300 and r["gran_bot"]["empates"] == 1
        assert r["principal"]["criterios"]["min_300"] is True and r["veredicto"] == "PASA"


def test_consecuencia_exige_tambien_h68(tmp_path):
    """Al revés que `test_consecuencia_exige_las_dos`: H68-ab pasa (300 ganadoras entre semana) y H68 no (los domingos,
    con IQ cerrado, el gran bot pierde 1 200 veces) → sin consecuencia práctica."""
    domingos = [d for d in pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left")
                if d.dayofweek == 6]
    reg = _fijo(tmp_path, 300)
    for d in domingos:
        with open(reg / f"{d:%Y-%m-%d}.jsonl", "a") as f:
            for k in range(100):
                f.write(json.dumps(_fila(d + pd.Timedelta(hours=12, minutes=k), 0.7, 0.5, -1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["hipotesis"]["H68-ab"]["pasa"] and not rep["hipotesis"]["H68"]["pasa"]
    assert rep["hipotesis"]["H68"]["principal"]["criterios"]["gran_bot_gana"] is False
    assert rep["consecuencia_cumplida"] is False


def test_run_sin_hoy_pide_el_reloj_en_utc(tmp_path, monkeypatch):
    """Como la cola: `run` sin `hoy` lee el reloj CON zona (UTC); un reloj sin zona daría TypeError al compararlo con
    la fecha de la puerta. Reloj fijo: un segundo antes del 2027-01-19 UTC → puerta (error, no espera); a las 15:00
    UTC del 19 (10:00 de Bogotá, una corrida de la cola) → evalúa."""
    reg = _fijo(tmp_path, 10)

    def reloj(instante):  # devuelve el instante en la zona pedida; sin zona, la hora UTC sin zona
        return classmethod(lambda cls, tz=None: instante.tz_convert(tz) if tz is not None else
                           instante.tz_convert(None))

    monkeypatch.setattr(s68.pd.Timestamp, "now", reloj(pd.Timestamp("2027-01-18 23:59:59", tz="UTC")))
    with pytest.raises(SystemExit, match="no antes") as e:
        s68.run("enero", reg, tmp_path / "o", n_boot=50, horario=H, log=Q)
    assert not isinstance(e.value, SinEvaluar) and not (tmp_path / "o").exists()
    monkeypatch.setattr(s68.pd.Timestamp, "now", reloj(pd.Timestamp("2027-01-19 15:00", tz="UTC")))
    rep = s68.run("enero", reg, tmp_path / "o", n_boot=50, horario=H, log=Q)
    assert rep["mirada"] == "enero" and (tmp_path / "o" / "enero.json").exists()


def test_dias_perdidos_en_los_extremos_de_cada_mirada(tmp_path):
    """perdidos.txt desordenado con el primer día (2026-10-26), el último de enero (2027-01-18) y el siguiente
    (2027-01-19), el último de abril (2027-04-26) y el siguiente (2027-04-27), y uno anterior (2026-10-25). Cada informe
    lista solo los de SU muestra, en orden; el archivo del 2027-01-18, aunque exista, no se lee."""
    reg = _reg(tmp_path, gana_gran=0.5, seed=4, dias=183, saltar=("2026-10-26", "2027-01-19", "2027-04-26"))
    (reg / dp.ARCHIVO).write_text("2027-04-27\n2027-01-19\n2026-10-25\n2027-04-26\n2027-01-18\n2026-10-26\n",
                                  encoding="utf-8")
    (reg / "2027-01-18.jsonl").write_text(json.dumps(_fila("2027-01-18T10:00:00+00:00", 0.9, 0.5, 1)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    assert rep["dias_perdidos"] == ["2026-10-26", "2027-01-18"]
    df, _ = s68.cargar(reg, s68.MIRADAS["enero"][0])
    assert not (df.index >= pd.Timestamp("2027-01-18", tz="UTC")).any()
    rep = s68.run("abril", reg, tmp_path / "o", hoy=ABRIL, n_boot=50, horario=H, log=Q)
    assert rep["dias_perdidos"] == ["2026-10-26", "2027-01-18", "2027-01-19", "2027-04-26"]


def test_cli_pasa_la_mirada_de_abril(tmp_path, monkeypatch):
    """`tbot research study68 --mirada abril` evalúa ABRIL: sin el informe de enero espera (3) y no escribe nada;
    con él, sale con 0 y escribe abril.json."""
    reg = _reg(tmp_path, gana_gran=0.5, seed=6, dias=183)
    o = tmp_path / "o"
    monkeypatch.setattr(s68.pd.Timestamp, "now", classmethod(lambda cls, tz=None: ABRIL))
    monkeypatch.setattr(s68.run, "__defaults__", (reg, o, None, 50, H, Q))
    assert cli.main(["research", "study68", "--mirada", "abril"]) == 3
    assert not (o / "enero.json").exists() and not (o / "abril.json").exists()
    o.mkdir(exist_ok=True)
    (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": False}, "H68-ab": {"pasa": False}}}))
    assert cli.main(["research", "study68", "--mirada", "abril"]) == 0
    assert json.loads((o / "abril.json").read_text(encoding="utf-8"))["mirada"] == "abril"


def test_informativo_horario_usuario_y_dia_de_la_semana(tmp_path):
    """Horario del usuario (02–06 UTC): 02:00 entra y 01:59 no. Por día de la semana (UTC): «0» = lunes …
    «6» = domingo."""
    reg = _fijo(tmp_path, 0)
    for dia, horas in (("2026-11-02", ("01:59", "02:00")), ("2026-11-04", ("12:00",)),
                       ("2026-11-08", ("12:00", "12:01", "12:02"))):
        with open(reg / f"{dia}.jsonl", "a") as f:
            for hh in horas:
                f.write(json.dumps(_fila(f"{dia}T{hh}:00+00:00", 0.7, 0.5, 1)) + "\n")
    inf = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)["informativo"]
    assert inf["horario_usuario_2_6_utc"]["gran_bot"]["operaciones"] == 1
    por = {d: x["gran_bot"].get("operaciones", 0) for d, x in inf["por_dia_semana_utc"].items()}
    assert por == {"0": 2, "1": 0, "2": 1, "3": 0, "4": 0, "5": 0, "6": 3}


def test_horario_en_otra_zona_es_error_a_la_vista(tmp_path):
    """Un horario guardado con otra zona no se lee como UTC en silencio: ValueError (la orden de la cola falla, código
    1) y no se escribe ningún informe."""
    h = {**H, "zona": "America/Bogota"}
    with pytest.raises(ValueError, match="UTC"):
        horario_iq.abierto_vec(pd.DatetimeIndex(["2026-11-04 12:00"], tz="UTC"), h)
    with pytest.raises(ValueError, match="UTC"):
        s68.run("enero", _fijo(tmp_path, 10), tmp_path / "o", hoy=ENERO, n_boot=50, horario=h, log=Q)
    assert not (tmp_path / "o" / "enero.json").exists()


def test_sin_horario_run_lee_config_horario_iq_blitz_json(tmp_path, monkeypatch):
    """Sin `horario`, `run` usa config/horario_iq_blitz.json desde la carpeta de trabajo (como la cola) y solo si su
    SHA-256 es la huella congelada (AJUSTADA a la precisión del 2026-12-25; antes aceptaba cualquier contenido). Con el
    real, H68-ab cuenta las velas de lunes a viernes; con un horario de prueba que cierra el miércoles 00:00 UTC, error
    (código 1) sin escribir nada, salvo que la huella fijada en el código sea la suya: entonces solo cuentan lunes y
    martes (lee de verdad el archivo, no el prudente)."""
    assert horario_iq.CONFIG.as_posix() == "config/horario_iq_blitz.json"
    assert horario_iq.cargar.__defaults__ == (horario_iq.CONFIG,)
    assert horario_iq.cargar_congelado.__defaults__ == (horario_iq.CONFIG,)
    reg = _fijo(tmp_path, 300)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    real = REAL_HORARIO.read_bytes()
    (tmp_path / "config" / "horario_iq_blitz.json").write_bytes(real)
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, log=Q)
    assert rep["horario_iq"] == json.loads(real)
    assert rep["hipotesis"]["H68-ab"]["gran_bot"]["operaciones"] == 300  # `_fijo` reparte de lunes a viernes
    prueba = {**H, "cierra": {"dia": 2, "hora": "00:00"}, "nota": "horario de prueba"}
    (tmp_path / "config" / "horario_iq_blitz.json").write_text(json.dumps(prueba), encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        s68.run("enero", reg, tmp_path / "o2", hoy=ENERO, n_boot=50, log=Q)
    assert not isinstance(e.value, SinEvaluar) and "no es el congelado" in str(e.value.code)
    assert not (tmp_path / "o2").exists()
    monkeypatch.setattr(horario_iq, "HUELLA_CONGELADA", horario_iq.huella(tmp_path / "config/horario_iq_blitz.json"))
    rep = s68.run("enero", reg, tmp_path / "o3", hoy=ENERO, n_boot=50, log=Q)
    assert rep["horario_iq"] == prueba
    dias = pd.date_range(s68.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left")
    lab = [d for d in dias if d.dayofweek < 5]
    lun_mar = sum(1 for k in range(300) if lab[k % len(lab)].dayofweek < 2)  # reparto de `_fijo`
    assert rep["hipotesis"]["H68-ab"]["gran_bot"]["operaciones"] == lun_mar
    assert rep["hipotesis"]["H68"]["gran_bot"]["operaciones"] == 300


def test_h68_ab_usa_la_vela_de_decision_sin_correrla(tmp_path):
    """H68-ab mira el contrato de la vela tal cual (compra t + 1, vence t + 4): la del viernes 21:56 (vence 22:00) entra
    y gana; la del lunes 02:58 (compra 02:59) queda fuera y pierde. Correr la vela un minuto cambiaría cuál entra."""
    reg = _fijo(tmp_path, 0)
    for dia, vela, res in (("2026-10-30", "21:56", 1), ("2026-11-02", "02:58", -1)):
        with open(reg / f"{dia}.jsonl", "a") as f:
            f.write(json.dumps(_fila(f"{dia}T{vela}:00+00:00", 0.7, 0.5, res)) + "\n")
    rep = s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=H, log=Q)
    ab = rep["hipotesis"]["H68-ab"]
    assert ab["gran_bot"]["operaciones"] == 1 and ab["principal"]["ganancia_gran"] == pytest.approx(0.86)
    cerradas = rep["informativo"]["horas_cerradas"]["gran_bot"]
    assert cerradas["operaciones"] == 1 and cerradas["ganancia_total"] == pytest.approx(-1.0)


def test_sin_conclusion_cuenta_operaciones_del_gran_bot_no_filas(tmp_path):
    """Abril: 299 operaciones del gran bot y 200 filas más donde solo opera la base (499 filas) → «SIN CONCLUSIÓN
    (menos de 300 operaciones)»: el mínimo es de operaciones del gran bot, no de filas del registro."""
    reg = _fijo(tmp_path, 299, gana=False, hasta="2027-04-27")
    t0 = pd.Timestamp("2026-11-04 15:00", tz="UTC")
    with open(reg / "2026-11-04.jsonl", "a") as f:
        for k in range(200):  # solo opera la base (y gana): filas sin operación del gran bot
            f.write(json.dumps(_fila(t0 + pd.Timedelta(minutes=k), 0.5, 0.7, 1)) + "\n")
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": False}, "H68-ab": {"pasa": False}}}))
    rep = s68.run("abril", reg, o, hoy=ABRIL, n_boot=50, horario=H, log=Q)
    r = rep["hipotesis"]["H68"]
    assert r["filas"] == 499 and r["gran_bot"]["operaciones"] == 299
    assert r["veredicto"] == "SIN CONCLUSIÓN (menos de 300 operaciones)"


# --- revisión del 2026-12-25 (docs/01, notas comunes, 9): el horario congelado se comprueba (huella) al leerlo --------

@pytest.mark.parametrize("caso", ["ausente", "alterado", "otra_hora"])
def test_horario_alterado_o_ausente_es_error_antes_de_leer_y_sin_escribir(tmp_path, monkeypatch, caso):
    """Hallazgos 21 y 23 del juez: sin `horario`, si config/horario_iq_blitz.json falta o su SHA-256 no es la huella
    congelada, error (SystemExit con mensaje: código 1, FALLÓ en la cola), sin leer el registro ni escribir el informe,
    en las dos miradas."""
    reg = _fijo(tmp_path, 10, hasta="2027-04-27")
    monkeypatch.chdir(tmp_path)
    if caso != "ausente":
        (tmp_path / "config").mkdir()
        real = REAL_HORARIO.read_bytes()
        (tmp_path / "config" / "horario_iq_blitz.json").write_bytes(
            real + b" " if caso == "alterado" else real.replace(b'"hora": "22:00"', b'"hora": "23:00"'))
    monkeypatch.setattr(s68, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("leyó el registro")))
    o = tmp_path / "o"
    for mirada, hoy in (("enero", ENERO), ("abril", ABRIL)):
        if mirada == "abril":
            o.mkdir()
            (o / "enero.json").write_text(json.dumps({"hipotesis": {"H68": {"pasa": False},
                                                                     "H68-ab": {"pasa": False}}}))
        with pytest.raises(SystemExit) as e:
            s68.run(mirada, reg, o, hoy=hoy, n_boot=50, log=Q)
        assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)
        assert ("falta" if caso == "ausente" else f"esperada {horario_iq.HUELLA_CONGELADA}") in e.value.code
        assert not (o / f"{mirada}.json").exists()


@pytest.mark.parametrize("n", [0, 10])
def test_un_horario_explicito_no_valido_es_error_antes_de_escribir(tmp_path, n):
    """Un horario recibido como argumento también se valida antes de leer el registro: apertura en domingo UTC o una
    pausa de duración cero son error y no se escribe el informe, también sin ninguna fila (sin velas que mirar)."""
    reg = _fijo(tmp_path, n)
    for malo in ({**H, "abre": {"dia": 6, "hora": "22:00"}}, {**H, "pausas": [{"desde": "12:00", "hasta": "12:00"}]}):
        with pytest.raises(ValueError, match="Horario de IQ"):
            s68.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, horario=malo, log=Q)
    assert not (tmp_path / "o").exists()
