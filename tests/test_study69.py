"""Estudio 69: confirmación del gran bot de OKX 15 min (registro `gran15`). Todo con registros sintéticos en tmp_path
(nunca el registro sellado)."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.research import dias_perdidos as dp
from tradingbot.research import study64 as s64, study69 as s69
from tradingbot.research.sin_evaluar import SinEvaluar
from tradingbot.research.study63 import COSTO, _boot_semanas

ENERO = pd.Timestamp("2027-01-20", tz="UTC")
ABRIL = pd.Timestamp("2027-04-28", tz="UTC")
Q = lambda *_: None  # noqa: E731


def _gran15(tmp_path, gana_gran=0.6, dias=85, seed=0, saltar=(), extra=None):
    """Registro sintético con el formato de `gran_bot.filas_15` (ventanas de 15 min de ETH y BTC)."""
    rng = np.random.default_rng(seed)
    reg = tmp_path / "gran15"
    reg.mkdir(parents=True)
    for d in pd.date_range(s69.INICIO, s69.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
        if f"{d:%Y-%m-%d}" in saltar:
            continue
        filas = []
        for j in range(40):
            v = d + pd.Timedelta(minutes=15 * (j // 2 + 1))
            m = "ETHUSDT" if j % 2 else "BTCUSDT"
            sube = rng.uniform() < 0.5
            ok = rng.uniform() < gana_gran
            p_gran = (0.6 if sube else 0.4) if ok else (0.4 if sube else 0.6)
            p_base = 0.6 if j % 4 < 2 else 0.5  # la base opera la mitad y acierta al azar
            filas.append({"ventana": v.isoformat(), "moneda": m, "instrumento": f"{m}-{v:%m%d%H%M}",
                          "p_gran": p_gran, "p_base": p_base, "resultado": 1 if sube else -1,
                          "fuente": "oficial" if j % 3 else "reconstruido", "horario_usuario": 2 <= v.hour < 6})
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    if extra:
        for dia, filas in extra.items():
            with open(reg / f"{dia}.jsonl", "a") as f:
                f.write("".join(json.dumps(x) + "\n" for x in filas))
    return reg


def test_constantes_del_pre_registro():
    assert s69.REGISTRO.as_posix() == "results/registro/gran15"
    assert s69.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s69.MIRADAS == {"enero": (pd.Timestamp("2027-01-19", tz="UTC"), 0.01),
                           "abril": (pd.Timestamp("2027-04-27", tz="UTC"), 0.04)}
    assert s69.MIN_OPS == 300 and s69.N_BOOT == 10_000 and s69.SEMILLA == 69
    assert abs(COSTO - 0.5312) < 1e-4


def test_puerta_de_fecha_antes_de_leer_el_registro(tmp_path, monkeypatch):
    def no(*a, **k):
        raise AssertionError("leyó el registro antes de la puerta")

    monkeypatch.setattr(s64, "cargar", no)
    monkeypatch.setattr(s64, "dias_faltantes", no)
    with pytest.raises(SystemExit, match="desde el 2027-01-19; no antes"):
        s69.run("enero", tmp_path / "r", tmp_path / "o", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"))
    with pytest.raises(SystemExit, match="desde el 2027-04-27; no antes"):
        s69.run("abril", tmp_path / "r", tmp_path / "o", hoy=pd.Timestamp("2027-04-26", tz="UTC"))
    with pytest.raises(SystemExit, match="desconocida"):
        s69.run("julio", tmp_path / "r", tmp_path / "o", hoy=ABRIL)


def test_segunda_corrida_no_carga_ni_muestra_nada(tmp_path, monkeypatch):
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text("{}")

    def no(*a, **k):
        raise AssertionError("cargó")

    monkeypatch.setattr(s64, "cargar", no)
    monkeypatch.setattr(s64, "dias_faltantes", no)
    dicho = []
    with pytest.raises(SystemExit, match="ya se evaluó") as e:
        s69.run("enero", tmp_path / "r", o, hoy=ENERO, log=dicho.append)
    assert not isinstance(e.value, SinEvaluar) and not dicho


def test_alfa_semilla_remuestreos_y_fin_por_mirada(tmp_path, monkeypatch):
    reg = _gran15(tmp_path, gana_gran=0.5, seed=3, dias=183)
    vistos = []
    real = s64.evaluar

    def espia(df, alfa, n_boot, seed):
        vistos.append((alfa, n_boot, seed, df.index.max(), df.index.min()))
        return real(df, alfa, 50, seed)

    monkeypatch.setattr(s64, "evaluar", espia)
    s69.run("enero", reg, tmp_path / "o", hoy=ENERO, log=Q)
    alfa, n_boot, seed, ultima, _ = vistos[0]
    assert (alfa, n_boot, seed) == (0.01, 10_000, 69) and ultima < pd.Timestamp("2027-01-19", tz="UTC")
    assert ultima >= pd.Timestamp("2027-01-18", tz="UTC")
    s69.run("abril", reg, tmp_path / "o", hoy=ABRIL, log=Q)  # el registro sintético no pasa en enero
    assert vistos[1][:3] == (0.04, 10_000, 69)
    assert pd.Timestamp("2027-04-26", tz="UTC") <= vistos[1][3] < pd.Timestamp("2027-04-27", tz="UTC")
    assert vistos[0][4] < pd.Timestamp("2026-10-27", tz="UTC") and vistos[1][4] == vistos[0][4]  # abril acumula


def test_ganancia_y_limite_calculados_a_mano(tmp_path):
    """Ventanas con p 0,56 (opera), COSTO + 0,02 en PUT (borde: opera), COSTO + 0,0199 (no opera); filas sin resultado o empate fuera; una
    fila después del fin de la mirada fuera; duplicados por instrumento fuera."""
    reg = tmp_path / "gran15"
    reg.mkdir()
    rng = np.random.default_rng(1)
    esperado = []
    for d in pd.date_range(s69.INICIO, pd.Timestamp("2027-01-19", tz="UTC"), freq="D", inclusive="left"):
        filas = []
        for j, p in enumerate((0.56, 1 - (COSTO + 0.02), COSTO + 0.0199, 0.56, 0.56, COSTO + 0.02 - 1e-13)):
            v = d + pd.Timedelta(minutes=15 * j)  # la primera a las 00:00, como escribe filas_15
            y = 1 if rng.uniform() < 0.5 else -1
            res = None if j == 3 else (0 if j == 4 else y)
            filas.append({"ventana": v.isoformat(), "moneda": "BTCUSDT", "instrumento": f"B-{v:%m%d%H%M}",
                          "p_gran": p, "p_base": 0.5, "resultado": res, "fuente": "oficial",
                          "horario_usuario": False})
            if j in (0, 1, 5):
                lado = 1 if p >= 0.5 else -1
                esperado.append((v, (1 - COSTO) if lado == y else -COSTO))
        filas.append(dict(filas[0]))  # duplicado
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    with open(reg / "2027-01-18.jsonl", "a") as f:  # ventana del 19 (fuera de enero) escrita en el último día
        for v, i in (("2027-01-19T00:00:00+00:00", "fuera"), ("2026-10-25T23:45:00+00:00", "antes")):
            f.write(json.dumps({"ventana": v, "moneda": "BTCUSDT", "instrumento": i, "p_gran": 0.9, "p_base": 0.5,
                                "resultado": 1, "fuente": "oficial", "horario_usuario": False}) + "\n")
    rep = s69.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=300, log=Q)
    g = np.array([x[1] for x in esperado])
    t = pd.DatetimeIndex([x[0] for x in esperado])
    assert rep["gran_bot"]["operaciones"] == len(g) and rep["base"]["operaciones"] == 0
    assert rep["principal"]["ganancia_gran"] == pytest.approx(g.sum())
    assert rep["principal"]["delta_ganancia"] == pytest.approx(g.sum())
    iso = t.isocalendar()
    sem = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    lim = np.quantile(_boot_semanas(g, sem, 300, 69), 0.01)
    assert rep["principal"]["limite_gran"] == pytest.approx(lim)  # cuantil α (no 2,5 %), semanas ISO, semilla 69
    assert rep["principal"]["limite_gran"] != pytest.approx(np.quantile(_boot_semanas(g, sem, 300, 64), 0.01))
    lim_d = np.quantile(_boot_semanas(g, sem, 300, 70), 0.01)  # ΔG con semilla + 1, como el 64
    assert rep["principal"]["limite_delta"] == pytest.approx(lim_d)
    assert rep["principal"]["criterios"]["min_300"] == (len(g) >= 300)
    assert rep["ventanas_periodo"] == ["2026-10-26", "2027-01-18"] and rep["semilla"] == 69


def test_pasa_solo_si_gana_y_mejora_a_la_base(tmp_path):
    rep = s69.run("enero", _gran15(tmp_path / "a", gana_gran=0.62), tmp_path / "o1", hoy=ENERO, n_boot=400, log=Q)
    assert rep["veredicto"] == "PASA" and all(rep["principal"]["criterios"].values())
    assert json.loads((tmp_path / "o1" / "enero.json").read_text())["pasa"] is True
    rep = s69.run("enero", _gran15(tmp_path / "b", gana_gran=0.5, seed=3), tmp_path / "o2", hoy=ENERO, n_boot=400,
                  log=Q)
    assert not rep["pasa"] and rep["veredicto"] == "sigue hasta abril"
    rep = s69.run("abril", _gran15(tmp_path / "b2", gana_gran=0.5, seed=3, dias=183), tmp_path / "o2", hoy=ABRIL,
                  n_boot=400, log=Q)
    assert rep["veredicto"] == "NO PASA"
    with pytest.raises(SystemExit, match="ya pasó en enero"):
        s69.run("abril", _gran15(tmp_path / "c", dias=183), tmp_path / "o1", hoy=ABRIL, n_boot=50)


def test_con_todo_gana_todo_pierde_o_mezclado(tmp_path):
    for nombre, p, esperado in (("gana", 1.0, True), ("pierde", 0.0, False)):
        rep = s69.run("enero", _gran15(tmp_path / nombre, gana_gran=p), tmp_path / f"o{nombre}", hoy=ENERO,
                      n_boot=100, log=Q)
        assert rep["principal"]["criterios"]["gran_bot_gana"] is esperado
        assert rep["ventanas_periodo"] == ["2026-10-26", "2027-01-18"]


def test_dias_faltantes_y_mirada_previa_esperan_con_codigo_3(tmp_path):
    reg = _gran15(tmp_path, saltar=("2026-12-01",))
    with pytest.raises(SinEvaluar, match=r"Estudio 69: faltan 1 días en el registro \(2026-12-01\)") as e:
        s69.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50)
    assert e.value.code == 3 and not (tmp_path / "o").exists()
    with pytest.raises(SinEvaluar, match="primero va la mirada de enero") as e:
        s69.run("abril", reg, tmp_path / "o", hoy=ABRIL, n_boot=50)
    assert e.value.code == 3
    assert dp.declarar(tmp_path, pd.Timestamp("2026-12-16", tz="UTC"), log=Q) == ["gran15/2026-12-01"]
    rep = s69.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, log=Q)
    assert rep["dias_perdidos"] == ["2026-12-01"]


def test_un_dia_perdido_no_se_lee_aunque_aparezca(tmp_path):
    reg = _gran15(tmp_path, saltar=("2026-12-01",))
    dp.declarar(tmp_path, pd.Timestamp("2026-12-16", tz="UTC"), log=Q)
    (reg / "2026-12-01.jsonl").write_text(json.dumps({
        "ventana": "2026-12-01T00:15:00+00:00", "moneda": "BTCUSDT", "instrumento": "tarde", "p_gran": 0.9,
        "p_base": 0.5, "resultado": 1, "fuente": "oficial", "horario_usuario": False}) + "\n")
    df = s64.cargar(reg, s69.MIRADAS["enero"][0])
    assert "tarde" not in set(df["instrumento"])


def test_cli_codigos_de_salida(tmp_path, monkeypatch):
    reg = _gran15(tmp_path, saltar=("2027-01-18",))
    monkeypatch.setattr(s69, "REGISTRO", reg)
    monkeypatch.setattr(s69, "SALIDA", tmp_path / "o")
    monkeypatch.setattr(s69.pd.Timestamp, "now", classmethod(lambda cls, tz=None: ENERO))
    monkeypatch.setattr(s69.run, "__defaults__", (reg, tmp_path / "o", None, 50, Q))
    assert cli.main(["research", "study69", "--mirada", "enero"]) == 3
    (reg / "2027-01-18.jsonl").write_text("")
    assert cli.main(["research", "study69", "--mirada", "enero"]) == 0
    assert (tmp_path / "o" / "enero.json").exists()
    with pytest.raises(SystemExit) as e:  # «ya se evaluó» es error, no espera
        cli.main(["research", "study69", "--mirada", "enero"])
    assert not isinstance(e.value, SinEvaluar) and "ya se evaluó" in str(e.value.code)


def _fijo(tmp_path, n_ops, p_gran=0.6, p_base=0.5, gana=True, hasta="2027-01-19"):
    """Registro completo (todos los días) con exactamente `n_ops` ventanas que opera el gran bot."""
    reg = tmp_path / "gran15"
    reg.mkdir(parents=True)
    dias = pd.date_range(s69.INICIO, pd.Timestamp(hasta, tz="UTC"), freq="D", inclusive="left")
    por_dia = {d: [] for d in dias}
    for k in range(n_ops):
        d = dias[k % len(dias)]
        v = d + pd.Timedelta(minutes=15 * (k // len(dias) + 1))
        por_dia[d].append({"ventana": v.isoformat(), "moneda": "BTCUSDT", "instrumento": f"B-{v:%m%d%H%M}",
                           "p_gran": p_gran, "p_base": p_base, "resultado": 1 if gana else -1, "fuente": "oficial",
                           "horario_usuario": False})
    for d, filas in por_dia.items():
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return reg


def test_minimo_de_300_operaciones_exacto(tmp_path):
    rep = s69.run("enero", _fijo(tmp_path / "a", 300), tmp_path / "oa", hoy=ENERO, n_boot=50, log=Q)
    assert rep["gran_bot"]["operaciones"] == 300 and rep["principal"]["criterios"]["min_300"] is True
    assert rep["veredicto"] == "PASA"
    rep = s69.run("enero", _fijo(tmp_path / "b", 299), tmp_path / "ob", hoy=ENERO, n_boot=50, log=Q)
    assert rep["principal"]["criterios"]["min_300"] is False and not rep["pasa"]
    o = tmp_path / "ob"
    rep = s69.run("abril", _fijo(tmp_path / "c", 299, hasta="2027-04-27"), o, hoy=ABRIL, n_boot=50, log=Q)
    assert rep["veredicto"] == "SIN CONCLUSIÓN (menos de 300 operaciones)"


def test_gana_pero_no_mejora_a_la_base_no_pasa(tmp_path):
    """El gran bot gana siempre, pero la base es idéntica: ΔG = 0 en todos los remuestreos → límite 0, no > 0."""
    rep = s69.run("enero", _fijo(tmp_path, 400, p_base=0.6), tmp_path / "o", hoy=ENERO, n_boot=50, log=Q)
    c = rep["principal"]["criterios"]
    assert c["gran_bot_gana"] is True and c["min_300"] is True
    assert rep["principal"]["limite_delta"] == 0 and c["mejora_a_la_base"] is False and not rep["pasa"]


def test_sin_operaciones_el_limite_es_0_y_no_gana(tmp_path):
    rep = s69.run("enero", _fijo(tmp_path, 400, p_gran=0.5), tmp_path / "o", hoy=ENERO, n_boot=50, log=Q)
    assert rep["principal"]["limite_gran"] == 0 and rep["principal"]["criterios"]["gran_bot_gana"] is False


def test_falta_el_primer_dia(tmp_path):
    reg = _gran15(tmp_path, saltar=("2026-10-26",))
    with pytest.raises(SinEvaluar, match=r"faltan 1 días en el registro \(2026-10-26\)"):
        s69.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50)


def test_abril_con_300_operaciones_exactas_es_no_pasa_no_sin_conclusion(tmp_path):
    o = tmp_path / "o"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"pasa": False}))
    rep = s69.run("abril", _fijo(tmp_path, 300, gana=False, hasta="2027-04-27"), o, hoy=ABRIL, n_boot=50, log=Q)
    assert rep["gran_bot"]["operaciones"] == 300 and rep["veredicto"] == "NO PASA"


# --- verificación independiente del 2026-12-12 (sesión local; registro de errores 68): huecos de estas pruebas -------

def test_la_puerta_y_ya_paso_en_enero_son_error_no_espera(tmp_path):
    """`pytest.raises(SystemExit)` también acepta SinEvaluar (código 3, la orden se repetiría): aquí se exige error."""
    with pytest.raises(SystemExit) as e:
        s69.run("enero", tmp_path / "r", tmp_path / "o", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"))
    assert not isinstance(e.value, SinEvaluar)
    o = tmp_path / "o1"
    o.mkdir()
    (o / "enero.json").write_text(json.dumps({"pasa": True}))
    with pytest.raises(SystemExit) as e:
        s69.run("abril", tmp_path / "r", o, hoy=ABRIL)
    assert not isinstance(e.value, SinEvaluar) and "ya pasó en enero" in str(e.value.code)


def test_la_salida_por_defecto_es_la_del_69():
    """Con la carpeta del 64, el 69 tomaría su enero.json por «ya se evaluó» o le quitaría su evaluación única."""
    assert s69.SALIDA.as_posix() == "results/estudio69"
    assert s69.run.__defaults__[:2] == (s69.REGISTRO, s69.SALIDA)


def test_solo_lista_los_dias_perdidos_de_su_muestra(tmp_path):
    """Nota común 6: en enero solo el perdido de su muestra; en abril (enero no pasó), también el de febrero; nunca el
    anterior al 2026-10-26 ni el posterior al fin de la mirada."""
    reg = _gran15(tmp_path, dias=200, gana_gran=0.5, seed=3, saltar=("2026-12-01", "2027-02-01"))
    (reg / dp.ARCHIVO).write_text("2026-10-20\n2026-12-01\n2027-02-01\n2027-05-03\n", encoding="utf-8")
    rep = s69.run("enero", reg, tmp_path / "o", hoy=ENERO, n_boot=50, log=Q)
    assert rep["dias_perdidos"] == ["2026-12-01"] and not rep["pasa"]
    rep = s69.run("abril", reg, tmp_path / "o", hoy=ABRIL, n_boot=50, log=Q)
    assert rep["dias_perdidos"] == ["2026-12-01", "2027-02-01"]
