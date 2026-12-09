"""Revisión del 2026-12-08 (docs/04, ítem 66): «todavía no se puede evaluar» sale con código 3 y la regla de los días
perdidos es mecánica.

- Los evaluadores de miradas (56, 60, 64, 70, 71, 72) lanzan `SinEvaluar` (código 3) cuando faltan días del registro o
  la mirada previa: la cola de GitHub deja la orden en [pendientes] en vez de anotarla como FALLÓ (el registro diario
  suele correr después de la cola, y el 2027-01-19 las miradas de enero habrían fallado todas).
- `dias_perdidos.declarar` anota en perdidos.txt, sin juicio humano, los días que siguen sin archivo 14 días después de
  terminar; un día así deja de bloquear las miradas.
Todo con registros sintéticos en tmp_path (nunca el registro sellado).
"""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.research import dias_perdidos as dp
from tradingbot.research import study56 as s56, study60 as s60, study64 as s64, study70 as s70, study71 as s71
from tradingbot.research import study72 as s72
from tradingbot.research.sin_evaluar import NADA_EVALUADO, SinEvaluar
from tradingbot.research.study63 import COSTO

ENERO = pd.Timestamp("2027-01-20", tz="UTC")


def _gran5(tmp_path, saltar=(), dias=85, seed=0):
    """Registro sintético con el formato de `results/registro/gran5/` (el que leen 64, 70, 71 y 72)."""
    rng = np.random.default_rng(seed)
    reg = tmp_path / "gran5"
    reg.mkdir(parents=True)
    for d in pd.date_range(s64.INICIO, s64.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
        if f"{d:%Y-%m-%d}" in saltar:
            continue
        filas = []
        for j in range(40):
            v = d + pd.Timedelta(minutes=5 * (j + 1))
            sube = rng.uniform() < 0.5
            ok = rng.uniform() < (0.62 if v.dayofweek >= 5 else 0.5)
            pdir = COSTO + 0.01
            filas.append({"ventana": v.isoformat(), "moneda": "ETHUSDT" if j % 2 else "BTCUSDT",
                          "instrumento": f"X-{v:%m%d%H%M}-{j}", "p_gran": pdir if (sube == ok) else 1 - pdir,
                          "p_base": 0.5, "resultado": 1 if sube else -1, "fuente": "reconstruido",
                          "horario_usuario": False})
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return reg


def _vacio(carpeta, desde, hasta, saltar=()):
    """Carpeta de registro con un archivo vacío por día en [desde, hasta), salvo `saltar`."""
    carpeta.mkdir(parents=True, exist_ok=True)
    for d in pd.date_range(desde, hasta, freq="D", inclusive="left"):
        if f"{d:%Y-%m-%d}" not in saltar:
            (carpeta / f"{d:%Y-%m-%d}.jsonl").write_text("")
    return carpeta


# --- la excepción y la CLI -------------------------------------------------------------------------------------------

def test_sin_evaluar_es_un_systemexit_con_codigo_3_y_su_mensaje():
    with pytest.raises(SystemExit) as e:
        raise SinEvaluar("Estudio 70: faltan 1 días")
    assert e.value.code == 3 == NADA_EVALUADO == cli.NADA_EVALUADO
    assert str(e.value) == "Estudio 70: faltan 1 días"


def test_la_cli_convierte_sin_evaluar_en_3_y_muestra_el_motivo(monkeypatch, capsys):
    def espera(mirada, *a, **k):
        raise SinEvaluar(f"Estudio 70: faltan 1 días ({mirada})")

    monkeypatch.setattr(s70, "run", espera)
    assert cli.main(["research", "study70", "--mirada", "enero"]) == 3
    assert "Estudio 70: faltan 1 días (enero)" in capsys.readouterr().out


def test_la_puerta_de_fecha_sigue_siendo_un_error_en_la_cli(monkeypatch):
    """Una orden puesta antes de su fecha es un error (FALLÓ, código 1), no una espera: no se convierte en 3."""
    def antes(mirada, *a, **k):
        raise SystemExit(f"Estudio 70: la mirada de {mirada} se evalúa desde el 2027-01-19; no antes.")

    monkeypatch.setattr(s70, "run", antes)
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study70", "--mirada", "enero"])
    assert not isinstance(e.value, SinEvaluar) and "no antes" in str(e.value.code)


# --- días que faltan en las miradas ----------------------------------------------------------------------------------

def test_mirada_64_70_y_72_con_un_dia_sin_registrar_esperan_con_codigo_3(tmp_path):
    reg = _gran5(tmp_path, saltar=("2026-12-01",))
    with pytest.raises(SinEvaluar, match=r"Estudio 64: faltan 1 días en el registro \(2026-12-01\)") as e:
        s64.run("enero", reg, tmp_path / "o64", hoy=ENERO, n_boot=50)
    assert e.value.code == 3 and "lleva 49 días de atraso" in str(e.value) and str(e.value).startswith("::error::")
    with pytest.raises(SinEvaluar, match="Estudio 70: faltan 1 días") as e:
        s70.run("enero", reg, tmp_path / "o70", hoy=ENERO, n_boot=50)
    assert e.value.code == 3
    assert not (tmp_path / "o64").exists() and not (tmp_path / "o70").exists()  # no escribe nada


def test_un_dia_declarado_perdido_deja_evaluar_la_mirada(tmp_path):
    """El día perdido cuenta como registrado y sin señales: la mirada se evalúa con el resto."""
    reg = _gran5(tmp_path, saltar=("2026-12-01",))
    assert dp.declarar(tmp_path, pd.Timestamp("2026-12-16", tz="UTC")) == ["gran5/2026-12-01"]
    assert s64.dias_faltantes(reg, s64.MIRADAS["enero"][0]) == []
    rep = s70.run("enero", reg, tmp_path / "o70", hoy=ENERO, n_boot=50, log=lambda *_: None)
    assert (tmp_path / "o70" / "enero.json").exists() and rep["veredicto"]


def test_56_y_60_cuentan_los_dias_perdidos_de_cada_moneda(tmp_path):
    fin = pd.Timestamp("2027-01-19", tz="UTC")
    r56 = tmp_path / "r56"
    _vacio(r56 / "okx_eth", s56.INICIO, fin)
    _vacio(r56 / "okx_btc", s56.INICIO, fin, saltar=("2026-12-03",))
    assert s56.dias_faltantes(r56, fin) == ["okx_btc/2026-12-03"]
    (r56 / "okx_btc" / dp.ARCHIVO).write_text("2026-12-03  # prueba\n", encoding="utf-8")
    assert s56.dias_faltantes(r56, fin) == []
    r60 = tmp_path / "r60"
    _vacio(r60 / "okx15_eth", s60.INICIO, fin, saltar=("2026-11-02",))
    _vacio(r60 / "okx15_btc", s60.INICIO, fin)
    assert s60.dias_faltantes(r60, fin) == ["okx15_eth/2026-11-02"]
    (r60 / "okx15_eth" / dp.ARCHIVO).write_text("2026-11-02  # prueba\n", encoding="utf-8")
    assert s60.dias_faltantes(r60, fin) == []


def test_56_y_60_con_dias_sin_registrar_esperan_con_codigo_3(tmp_path):
    fin = pd.Timestamp("2027-01-19", tz="UTC")
    r56 = tmp_path / "r56"
    _vacio(r56 / "okx_eth", s56.INICIO, fin, saltar=("2027-01-18",))
    _vacio(r56 / "okx_btc", s56.INICIO, fin, saltar=("2027-01-18",))
    with pytest.raises(SinEvaluar, match=r"Estudio 56: faltan 1 días en el registro \(2027-01-18\)") as e:
        s56.run("enero", r56, tmp_path / "libro", tmp_path / "o56", hoy=ENERO)
    assert e.value.code == 3 and not str(e.value).startswith("::error::")  # 1 día de atraso: aviso normal
    r60 = tmp_path / "r60"
    _vacio(r60 / "okx15_eth", s60.INICIO, fin, saltar=("2027-01-17",))
    _vacio(r60 / "okx15_btc", s60.INICIO, fin)
    with pytest.raises(SinEvaluar, match=r"Estudio 60: faltan 1 días en el registro \(2027-01-17\)") as e:
        s60.run("enero", r60, tmp_path / "o60", hoy=ENERO)
    assert e.value.code == 3


# --- mirada previa ---------------------------------------------------------------------------------------------------

def test_mirada_previa_que_falta_es_una_espera(tmp_path):
    reg = _gran5(tmp_path)
    abril = pd.Timestamp("2027-04-28", tz="UTC")
    for fn in (lambda: s64.run("abril", reg, tmp_path / "o64", hoy=abril, n_boot=50),
               lambda: s70.run("abril", reg, tmp_path / "o70", hoy=abril, n_boot=50),
               lambda: s71.run("enero", reg, tmp_path / "gran15", tmp_path / "o71", tmp_path / "o70b", hoy=ENERO),
               lambda: s72._previas(tmp_path / "o72", "abril")):
        with pytest.raises(SinEvaluar, match="primero va la mirada de enero") as e:
            fn()
        assert e.value.code == 3


def test_ya_evaluada_y_ya_paso_siguen_siendo_error(tmp_path):
    """«Ya se evaluó» y «ya pasó en enero» no son esperas: no deben convertirse en 3 (la orden no se repite)."""
    reg = _gran5(tmp_path)
    s70.run("enero", reg, tmp_path / "o70", hoy=ENERO, n_boot=50, log=lambda *_: None)
    with pytest.raises(SystemExit, match="ya se evaluó") as e:
        s70.run("enero", reg, tmp_path / "o70", hoy=ENERO, n_boot=50)
    assert not isinstance(e.value, SinEvaluar)


# --- regla mecánica de los días perdidos ----------------------------------------------------------------------------

def test_declarar_a_los_14_dias_y_no_antes(tmp_path):
    c = _vacio(tmp_path / "reg" / "btc", "2026-10-26", "2026-12-01", saltar=("2026-11-05",))
    # el 2026-11-05 terminó el 11-06 a las 00:00 UTC: el 11-19 lleva 13 días; el 11-20, 14
    assert dp.declarar(tmp_path / "reg", pd.Timestamp("2026-11-19 23:59", tz="UTC")) == []
    assert not (c / dp.ARCHIVO).exists()
    assert dp.declarar(tmp_path / "reg", pd.Timestamp("2026-11-20 00:00", tz="UTC")) == ["btc/2026-11-05"]
    texto = (c / dp.ARCHIVO).read_text(encoding="utf-8")
    assert texto.startswith(dp.CABECERA)
    assert "2026-11-05  # sin archivo 14 días después de terminar; declarado el 2026-11-20 por el registro diario" in texto
    assert dp.perdidos(c) == ["2026-11-05"] and "2026-11-05" in dp.presentes(c)
    # idempotente: no repite ni duplica la cabecera
    assert dp.declarar(tmp_path / "reg", pd.Timestamp("2026-11-25", tz="UTC")) == []
    assert (c / dp.ARCHIVO).read_text(encoding="utf-8") == texto


def test_declarar_solo_desde_el_primer_archivo_de_cada_carpeta_y_por_carpeta(tmp_path):
    raiz = tmp_path / "reg"
    _vacio(raiz / "eth", "2026-11-10", "2026-12-01", saltar=("2026-11-12",))  # empezó el 11-10
    _vacio(raiz / "btc", "2026-10-26", "2026-12-01")
    (raiz / "vacia").mkdir()
    hoy = pd.Timestamp("2026-12-01", tz="UTC")
    assert dp.declarar(raiz, hoy) == ["eth/2026-11-12"]  # nada antes del 11-10, nada en btc ni en la vacía
    assert not (raiz / "btc" / dp.ARCHIVO).exists() and not (raiz / "vacia" / dp.ARCHIVO).exists()
    assert dp.declarar(tmp_path / "no_existe", hoy) == []


def test_declarar_respeta_lo_ya_anotado_y_agrega_al_final(tmp_path):
    c = _vacio(tmp_path / "reg" / "btc", "2026-10-26", "2026-12-01", saltar=("2026-11-01", "2026-11-03"))
    (c / dp.ARCHIVO).write_text("# cabecera vieja\n2026-11-01  # anotado antes", encoding="utf-8")  # sin salto final
    assert dp.declarar(tmp_path / "reg", pd.Timestamp("2026-11-30", tz="UTC")) == ["btc/2026-11-03"]
    lineas = (c / dp.ARCHIVO).read_text(encoding="utf-8").splitlines()
    assert lineas[:2] == ["# cabecera vieja", "2026-11-01  # anotado antes"] and lineas[2].startswith("2026-11-03  # ")
    assert dp.perdidos(c) == ["2026-11-01", "2026-11-03"]


def test_cli_registro_faltantes_declarar(tmp_path, monkeypatch, capsys):
    """`tbot registro faltantes --declarar` (lo corre el registro diario) declara y luego informa; sin la opción, no."""
    hoy = pd.Timestamp.now(tz="UTC").normalize()
    viejo = f"{hoy - pd.Timedelta(days=20):%Y-%m-%d}"
    c = _vacio(tmp_path / "results" / "registro" / "btc", "2026-10-26", f"{hoy:%Y-%m-%d}", saltar=(viejo,))
    monkeypatch.chdir(tmp_path)
    codigo = cli.main(["registro", "faltantes"])
    salida = capsys.readouterr().out
    assert codigo == 1 and "ALERTA" in salida and not (c / dp.ARCHIVO).exists()
    assert cli.main(["registro", "faltantes", "--declarar"]) == 0
    salida = capsys.readouterr().out
    assert f"Declarado perdido (sin archivo 14 días después de terminar): btc/{viejo}" in salida
    assert dp.perdidos(c) == [viejo] and "FALTAN" not in salida


# --- revisión final del 2026-12-08 ------------------------------------------------------------------------------------

def test_los_informes_de_las_miradas_listan_sus_dias_perdidos(tmp_path):
    """56, 60, 64, 70 y 71 escriben en su informe los días perdidos de SU muestra (por carpeta si leen varias); antes
    no lo hacían aunque la nota 1 de docs/01 lo prometía (el 72, en tests/test_study72.py)."""
    fin = pd.Timestamp("2027-01-19", tz="UTC")
    q = lambda *_: None  # noqa: E731
    r56 = tmp_path / "r56"
    _vacio(r56 / "okx_eth", s56.INICIO, fin, saltar=("2026-12-03",))
    _vacio(r56 / "okx_btc", s56.INICIO, fin)
    (r56 / "okx_eth" / dp.ARCHIVO).write_text("2026-12-03  # x\n2027-02-01  # fuera de la muestra\n", encoding="utf-8")
    rep = s56.run("enero", r56, tmp_path / "libro", tmp_path / "o56", hoy=ENERO, n_boot=20, log=q)
    assert rep["dias_perdidos"] == {"okx_eth": ["2026-12-03"], "okx_btc": []}
    r60 = tmp_path / "r60"
    _vacio(r60 / "okx15_eth", s60.INICIO, fin)
    _vacio(r60 / "okx15_btc", s60.INICIO, fin, saltar=("2026-11-02",))
    (r60 / "okx15_btc" / dp.ARCHIVO).write_text("2026-11-02  # x\n", encoding="utf-8")
    rep = s60.run("enero", r60, tmp_path / "o60", hoy=ENERO, n_boot=20, log=q)
    assert rep["dias_perdidos"] == {"okx15_eth": [], "okx15_btc": ["2026-11-02"]}
    reg = _gran5(tmp_path, saltar=("2026-12-01",))
    assert dp.declarar(tmp_path, pd.Timestamp("2026-12-16", tz="UTC"), log=q) == ["gran5/2026-12-01"]
    assert s64.run("enero", reg, tmp_path / "o64", hoy=ENERO, n_boot=20, log=q)["dias_perdidos"] == ["2026-12-01"]
    assert s70.run("enero", reg, tmp_path / "o70", hoy=ENERO, n_boot=20, log=q)["dias_perdidos"] == ["2026-12-01"]
    o70 = tmp_path / "o70_paso"
    o70.mkdir()
    (o70 / "enero.json").write_text(json.dumps({"pasa": True}), encoding="utf-8")
    g15 = _vacio(tmp_path / "gran15", s64.INICIO, fin, saltar=("2026-11-15",))
    (g15 / dp.ARCHIVO).write_text("2026-11-15  # x\n", encoding="utf-8")
    rep = s71.run("enero", reg, g15, tmp_path / "o71", o70, hoy=ENERO, n_boot=20, log=q)
    assert rep["evaluada"] and rep["dias_perdidos"] == {"gran5": ["2026-12-01"], "gran15": ["2026-11-15"]}
    for o in ("o56", "o60", "o64", "o70", "o71"):  # y queda escrito en el archivo de la evaluación única
        assert "dias_perdidos" in json.loads((tmp_path / o / "enero.json").read_text(encoding="utf-8"))


def test_71_abril_sin_su_propia_mirada_de_enero_espera(tmp_path):
    """Aunque el 70 haya pasado en enero, la mirada de abril del 71 espera a la de enero del propio 71 (código 3):
    antes la evaluaba fuera de orden y salía con 0."""
    reg = _gran5(tmp_path)
    o70 = tmp_path / "o70"
    o70.mkdir()
    (o70 / "enero.json").write_text(json.dumps({"pasa": True}), encoding="utf-8")
    abril = pd.Timestamp("2027-04-28", tz="UTC")
    with pytest.raises(SinEvaluar, match="primero va la mirada de enero del Estudio 71") as e:
        s71.run("abril", reg, tmp_path / "gran15", tmp_path / "o71", o70, hoy=abril, n_boot=20)
    assert e.value.code == 3 and not (tmp_path / "o71").exists()
