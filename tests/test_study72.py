"""Estudio 72: capa de vetos D1 (tendencia de 60 min) y D2 (apertura de Nueva York) (pre-registro defc48c)."""

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import dias_perdidos as dp
from tradingbot.research import study72 as s72
from tradingbot.research.sin_evaluar import SinEvaluar

T = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
SIEMPRE = {"zona": "UTC", "abre": {"dia": 0, "hora": "00:00"}, "cierra": {"dia": 6, "hora": "23:59"}, "pausas": []}


def _cierres():
    idx = pd.date_range(s72.INICIO - pd.Timedelta(days=2), T("2027-07-28"), freq="min", inclusive="left")
    k = np.arange(len(idx))
    return pd.Series(100 * np.exp(0.002 * np.sin(2 * np.pi * k / 240)), index=idx)


C = _cierres()


def test_trend_uses_only_closed_candles():
    t = pd.DatetimeIndex([T("2026-11-18 12:00")])
    base = s72.tendencia60(C, t)[0]
    a = C.copy()
    a.loc[T("2026-11-18 12:00")] = 1e9  # la vela en curso no cuenta
    assert s72.tendencia60(a, t)[0] == base
    b = C.copy()
    b.loc[T("2026-11-18 11:59")] = 1e9  # la vela t−1 sí
    assert s72.tendencia60(b, t)[0] == 1
    assert np.isnan(s72.tendencia60(C.drop(T("2026-11-18 10:59")), t)[0])


def test_new_york_open_with_daylight_saving():
    v = pd.DatetimeIndex([T("2026-10-30 13:28"), T("2026-10-30 13:29"), T("2026-10-30 14:58"), T("2026-10-30 14:59"),
                          T("2026-11-02 14:29"), T("2026-11-02 13:29"), T("2026-11-07 14:29")])
    # 30-oct (viernes, horario de verano): 9:30 ET = 13:30 UTC; 2-nov (lunes, sin verano): 9:30 ET = 14:30 UTC
    assert s72.apertura_ny(v + pd.Timedelta(minutes=1)).tolist() == [False, True, True, False, True, False, False]


def test_vetoes_and_holm():
    v = pd.DatetimeIndex([T("2026-11-21 03:00")] * 4)  # sábado: D2 nunca
    out = s72.vetos(v, np.array([1, -1, 1, 1]), np.array([1.0, 1.0, 0.0, np.nan]))
    assert out["D1"].tolist() == [True, False, False, False] and out["veto"].tolist() == out["D1"].tolist()
    assert s72.holm({"H72a": 0.004, "H72b": 0.03}, 0.01, 2) == {"H72a": True, "H72b": False}
    assert s72.holm({"H72a": 0.004, "H72b": 0.009}, 0.01, 2) == {"H72a": True, "H72b": True}
    assert s72.holm({"H72a": None, "H72b": 0.006}, 0.01, 2) == {"H72a": False, "H72b": False}


def _registros(tmp_path, fin=T("2027-01-19"), n=30, malo=0.30, saltar=None, seed=0):
    rng = np.random.default_rng(seed)
    rb, r15 = tmp_path / "blitz", tmp_path / "gran15"
    rb.mkdir(parents=True)
    r15.mkdir(parents=True)
    for d in pd.date_range(s72.INICIO, fin, freq="D", inclusive="left"):
        if saltar is not None and d == saltar:
            continue
        velas = d + pd.to_timedelta(np.sort(rng.choice(1440, n, replace=False)), unit="min")
        tend = s72.tendencia60(C, velas)
        fb = []
        for t, tr in zip(velas, tend):
            lado = 1 if rng.uniform() < 0.5 else -1
            gana = rng.uniform() < (malo if lado == tr else 0.6)
            fb.append({"vela": t.isoformat(), "lado": "CALL" if lado > 0 else "PUT", "p": 0.56,
                       "resultado": "gana" if gana else "pierde"})
        (rb / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in fb))
        ven = d + pd.to_timedelta(15 * np.arange(1, 96, 3), unit="min")
        f15 = []
        for j, v in enumerate(ven):
            tr = s72.tendencia60(C, pd.DatetimeIndex([v - pd.Timedelta(minutes=1)]))[0]
            lado = 1 if rng.uniform() < 0.5 else -1
            sube = (lado == 1) == (rng.uniform() < (malo if lado == tr else 0.6))
            f15.append({"ventana": v.isoformat(), "moneda": "ETHUSDT" if j % 2 else "BTCUSDT",
                        "instrumento": f"I-{v:%m%d%H%M}-{j}", "p_gran": 0.6 if lado > 0 else 0.4, "senal_gran": True,
                        "resultado": 1 if sube else -1})
        (r15 / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in f15))
    return rb, r15


def test_looks_guards_and_verdicts(tmp_path):
    rb, r15 = _registros(tmp_path / "a")
    out = tmp_path / "out"
    kw = dict(n_boot=500, cierres=lambda s: C, horario=SIEMPRE, log=lambda *_: None)
    with pytest.raises(SystemExit, match="no antes"):
        s72.run("enero", rb, r15, out, hoy=T("2027-01-10"), **kw)
    with pytest.raises(SystemExit, match="primero va la mirada de enero"):
        s72.run("abril", rb, r15, out, hoy=T("2027-04-28"), **kw)
    rep = s72.run("enero", rb, r15, out, hoy=T("2027-01-20"), **kw)
    assert rep["hipotesis"]["H72a"]["veredicto"] == "PASA" and rep["hipotesis"]["H72b"]["veredicto"] == "PASA"
    assert rep["hipotesis"]["H72a"]["n_vetadas"] >= 100
    with pytest.raises(SystemExit, match="ya se evaluó"):
        s72.run("enero", rb, r15, out, hoy=T("2027-01-21"), **kw)
    with pytest.raises(SystemExit, match="ya pasaron"):
        s72.run("abril", rb, r15, out, hoy=T("2027-04-28"), **kw)
    rb2, r152 = _registros(tmp_path / "b", malo=0.6, seed=3)  # sin efecto
    rep2 = s72.run("enero", rb2, r152, tmp_path / "out2", hoy=T("2027-01-20"), **kw)
    assert not rep2["hipotesis"]["H72a"]["pasa"] and rep2["hipotesis"]["H72a"]["veredicto"] == "sigue en la próxima mirada"
    rb3, r153 = _registros(tmp_path / "c", n=2, seed=5)  # pocas señales del blitz
    rep3 = s72.run("enero", rb3, r153, tmp_path / "out3", hoy=T("2027-01-20"), **kw)
    assert rep3["hipotesis"]["H72a"]["veredicto"].startswith("SIN CONCLUSIÓN")
    rb4, r154 = _registros(tmp_path / "d", saltar=T("2026-12-01"))
    with pytest.raises(SystemExit, match="faltan 1 días"):
        s72.run("enero", rb4, r154, tmp_path / "out4", hoy=T("2027-01-20"), **kw)


def test_blitz_counts_only_iq_open_hours(tmp_path):
    rb, r15 = _registros(tmp_path / "a")
    rep = s72.run("enero", rb, r15, tmp_path / "o", hoy=T("2027-01-20"), n_boot=200, cierres=lambda s: C,
                  log=lambda *_: None)  # horario del repo (prudente): fuera el fin de semana
    total = s72.cargar_blitz(rb, T("2027-01-19"))
    assert rep["hipotesis"]["H72a"]["senales"]["operaciones"] < len(total)
    assert rep["hipotesis"]["H72a"]["horario_iq"]["cierra"]["dia"] == 4


@pytest.mark.skipif(not (Path("results/estudio42/predicciones.parquet").exists()
                         and Path("results/estudio54/predicciones.parquet").exists()
                         and Path("data/raw/estudio3/BTCUSDT/spot").exists()),
                    reason="predicciones o velas de desarrollo no versionadas")
def test_development_figures_match_the_preregistration():
    rep = s72.desarrollo(n_boot=10_000)
    a, b = rep["H72a"], rep["H72b"]
    assert a["senales"]["operaciones"] == 7_979 and a["n_vetadas"] == 1_722
    assert a["suma_vetadas"] == pytest.approx(-133.56, abs=0.01) and a["p"] < 0.01
    assert a["resto"]["acierto_sin_empates"] == pytest.approx(0.5589, abs=1e-4)
    assert b["n_vetadas"] == 3_273 and b["suma_vetadas"] == pytest.approx(-58.72, abs=0.01)


# --- revisión final del 2026-12-08 ------------------------------------------------------------------------------------

def test_el_informe_lista_sus_dias_perdidos(tmp_path):
    from tradingbot.research import dias_perdidos as dp

    rb, r15 = _registros(tmp_path / "a", saltar=T("2026-12-01"))
    for c in (rb, r15):
        (c / dp.ARCHIVO).write_text("2026-12-01  # prueba\n2027-03-01  # fuera de la muestra\n", encoding="utf-8")
    rep = s72.run("enero", rb, r15, tmp_path / "o", hoy=T("2027-01-20"), n_boot=50, cierres=lambda s: C,
                  horario=SIEMPRE, log=lambda *_: None)
    assert rep["dias_perdidos"] == {"blitz": ["2026-12-01"], "gran15": ["2026-12-01"]}


def test_julio_con_las_dos_aprobadas_no_espera_para_siempre(tmp_path):
    """Si las dos pasaron en enero no habrá mirada de abril: julio sale con «no hay más miradas» (error, código 1),
    no con la espera «primero va la mirada de abril» (código 3), que la cola repetía para siempre."""
    from tradingbot.research.sin_evaluar import SinEvaluar

    out = tmp_path / "out"
    out.mkdir()
    (out / "enero.json").write_text(json.dumps({"hipotesis": {"H72a": {"pasa": True}, "H72b": {"pasa": True}}}),
                                    encoding="utf-8")
    kw = dict(n_boot=50, cierres=lambda s: C, horario=SIEMPRE, log=lambda *_: None)
    for mirada, hoy in (("abril", T("2027-04-28")), ("julio", T("2027-07-28")), ("julio", T("2028-01-01"))):
        with pytest.raises(SystemExit, match="ya pasaron; no hay más miradas") as e:
            s72.run(mirada, tmp_path / "nada", tmp_path / "nada15", out, hoy=hoy, **kw)
        assert not isinstance(e.value, SinEvaluar)
    assert sorted(p.name for p in out.iterdir()) == ["enero.json"]
    (out / "enero.json").write_text(json.dumps({"hipotesis": {"H72a": {"pasa": True}, "H72b": {"pasa": False}}}),
                                    encoding="utf-8")
    with pytest.raises(SinEvaluar, match="primero va la mirada de abril"):  # con una pendiente, sí espera
        s72.run("julio", tmp_path / "nada", tmp_path / "nada15", out, hoy=T("2027-07-28"), **kw)


# --- corrección del 2026-12-10: solo se revisan «los registros usados» (los de las hipótesis pendientes) ------------

ABRIL, HOY_ABRIL = T("2027-04-27"), T("2027-04-28")  # final (exclusivo) de la muestra de abril y un día después
CARPETA = {"H72a": "blitz", "H72b": "gran15"}
OTRA = {"H72a": "H72b", "H72b": "H72a"}
KW = dict(n_boot=50, cierres=lambda s: C, horario=SIEMPRE, log=lambda *_: None)


@pytest.fixture(scope="module")
def base_abril(tmp_path_factory):
    """Registros sintéticos completos hasta el final de la mirada de abril: se generan una vez (~1,5 s) y cada prueba
    trabaja sobre su propia copia."""
    return _registros(tmp_path_factory.mktemp("abril") / "r", fin=ABRIL)


def _abril_con(tmp_path, base, aprobada):
    """Copia de los registros de abril y una mirada de enero (sintética) en la que solo pasó `aprobada`."""
    reg = {c.name: Path(shutil.copytree(c, tmp_path / c.name)) for c in base}
    out = tmp_path / "out"
    out.mkdir()
    (out / "enero.json").write_text(json.dumps({"hipotesis": {h: {"pasa": h == aprobada} for h in s72.HIPOTESIS}}),
                                    encoding="utf-8")
    return reg, out


def _vacios(raiz, fin, saltar=None):
    """Carpetas blitz y gran15 con un archivo VACÍO por día de [INICIO, fin), salvo `saltar` = (carpeta, día): para
    las pruebas que deben detenerse antes de leer ninguna señal."""
    reg = {}
    for c in ("blitz", "gran15"):
        reg[c] = raiz / c
        reg[c].mkdir(parents=True)
        for d in pd.date_range(s72.INICIO, fin, freq="D", inclusive="left"):
            if saltar != (c, f"{d:%Y-%m-%d}"):
                (reg[c] / f"{d:%Y-%m-%d}.jsonl").write_text("")
    return reg


@pytest.mark.parametrize("aprobada", ["H72a", "H72b"])
def test_abril_no_espera_por_el_registro_de_la_hipotesis_ya_aprobada(tmp_path, base_abril, aprobada):
    """(a) H72a pasó en enero y al blitz le falta un día: la mirada de abril evalúa H72b igual. (b) Lo mismo al revés
    (H72b pasó y le falta un día a gran15: abril evalúa H72a). El registro de la hipótesis aprobada no se usa: ni se
    revisa ni se lista. El de la pendiente sí: con un día sin registrar espera (código 3) y, cuando ese día se declara
    perdido, se evalúa y el informe lo lista (solo esa carpeta)."""
    pendiente = OTRA[aprobada]
    usada, no_usada = CARPETA[pendiente], CARPETA[aprobada]
    reg, out = _abril_con(tmp_path, base_abril, aprobada)
    (reg[no_usada] / "2027-02-10.jsonl").unlink()  # falta en el registro que ya no se usa (no declarado)
    (reg[usada] / "2027-03-15.jsonl").unlink()  # y en el que sí se usa
    args = ("abril", reg["blitz"], reg["gran15"], out)
    with pytest.raises(SinEvaluar, match=rf"Estudio 72 \({usada}\): faltan 1 días en el registro \(2027-03-15\)") as e:
        s72.run(*args, hoy=HOY_ABRIL, **KW)
    assert e.value.code == 3 and not (out / "abril.json").exists()
    (reg[usada] / dp.ARCHIVO).write_text("2027-03-15  # prueba\n", encoding="utf-8")
    rep = s72.run(*args, hoy=HOY_ABRIL, **KW)
    assert rep["pendientes"] == [pendiente] and rep["ya_pasaron"] == [aprobada]
    assert list(rep["hipotesis"]) == [pendiente] and rep["hipotesis"][pendiente]["senales"]["operaciones"] > 0
    assert rep["dias_perdidos"] == {usada: ["2027-03-15"]}
    assert json.loads((out / "abril.json").read_text(encoding="utf-8"))["dias_perdidos"] == {usada: ["2027-03-15"]}


@pytest.mark.parametrize("aprobada", ["H72a", "H72b"])
def test_fecha_imposible_en_perdidos_de_la_hipotesis_aprobada_no_impide_la_otra(tmp_path, base_abril, aprobada):
    """(c) Un perdidos.txt con una fecha imposible en la carpeta de la hipótesis ya aprobada no impide la mirada de la
    otra: ese archivo ya no se lee. En la carpeta que sí se usa sigue siendo un error a la vista (no una espera) y no
    se escribe nada."""
    pendiente = OTRA[aprobada]
    usada, no_usada = CARPETA[pendiente], CARPETA[aprobada]
    reg, out = _abril_con(tmp_path, base_abril, aprobada)
    roto = "2027-02-30  # fecha imposible\n"
    (reg[usada] / dp.ARCHIVO).write_text(roto, encoding="utf-8")
    with pytest.raises(ValueError):
        s72.run("abril", reg["blitz"], reg["gran15"], out, hoy=HOY_ABRIL, **KW)
    assert not (out / "abril.json").exists()
    (reg[usada] / dp.ARCHIVO).unlink()
    (reg[no_usada] / dp.ARCHIVO).write_text(roto, encoding="utf-8")
    rep = s72.run("abril", reg["blitz"], reg["gran15"], out, hoy=HOY_ABRIL, **KW)
    assert rep["pendientes"] == [pendiente] and rep["dias_perdidos"] == {usada: []}
    assert (out / "abril.json").exists()


@pytest.mark.parametrize("carpeta", ["blitz", "gran15"])
@pytest.mark.parametrize("mirada,hoy,ultimo", [("enero", T("2027-01-20"), "2027-01-18"),
                                               ("abril", HOY_ABRIL, "2027-04-26"),
                                               # el primer día permitido a las 15:00 UTC: el último día de la muestra
                                               # falta con 0 días de atraso (pruebas de mutación del 2026-12-12)
                                               ("enero", T("2027-01-19 15:00"), "2027-01-18"),
                                               ("abril", T("2027-04-27 15:00"), "2027-04-26")])
def test_con_las_dos_pendientes_un_dia_de_cualquiera_hace_esperar(tmp_path, monkeypatch, carpeta, mirada, hoy, ultimo):
    """(d) Con las dos hipótesis pendientes (enero, o abril si ninguna pasó en enero) se usan los dos registros: si le
    falta un día a CUALQUIERA de ellos (aquí el último de la muestra, el caso de todos los días: el registro diario
    corre después de la cola), sale SinEvaluar (código 3) antes de cargar nada y sin escribir el informe. También el
    primer día permitido, cuando a ese día le faltan aún 0 días de atraso: un día que falta nunca se salta."""
    reg = _vacios(tmp_path / "r", s72.MIRADAS[mirada][0], saltar=(carpeta, ultimo))
    out = tmp_path / "out"
    if mirada == "abril":
        out.mkdir()
        (out / "enero.json").write_text(json.dumps({"hipotesis": {h: {"pasa": False} for h in s72.HIPOTESIS}}),
                                        encoding="utf-8")

    def no_cargar(*a, **k):
        raise AssertionError("cargó el registro antes de comprobar los días")

    monkeypatch.setattr(s72, "cargar_blitz", no_cargar)
    monkeypatch.setattr(s72, "cargar_gran15", no_cargar)
    with pytest.raises(SinEvaluar, match=rf"Estudio 72 \({carpeta}\): faltan 1 días en el registro \({ultimo}\)") as e:
        s72.run(mirada, reg["blitz"], reg["gran15"], out, hoy=hoy, **KW)
    assert e.value.code == 3 and not (out / f"{mirada}.json").exists()


def test_el_informe_no_lista_dias_perdidos_fuera_de_su_muestra(tmp_path, base_abril):
    """(e) El informe lista solo los días perdidos de su muestra [2026-10-26, final): en abril, ni el día anterior al
    inicio ni el día del final (exclusivo) ni uno posterior; sí el primero y el último de la muestra."""
    reg, out = _abril_con(tmp_path, base_abril, "H72a")  # se usa solo gran15
    for d in ("2026-10-26", "2027-04-26"):
        (reg["gran15"] / f"{d}.jsonl").unlink()
    (reg["gran15"] / dp.ARCHIVO).write_text("2026-10-25  # antes de la muestra\n2026-10-26  # primer día\n"
                                            "2027-04-26  # último día\n2027-04-27  # el final (exclusivo)\n"
                                            "2027-05-03  # después de la muestra\n", encoding="utf-8")
    # rutas como texto: también se aceptan, como antes de la corrección (`Path(reg).name`)
    rep = s72.run("abril", str(reg["blitz"]), str(reg["gran15"]), out, hoy=HOY_ABRIL, **KW)
    assert rep["dias_perdidos"] == {"gran15": ["2026-10-26", "2027-04-26"]}


# --- pruebas de mutación del 2026-12-12: huecos que halló un verificador independiente (el código no cambia) ---------

def _no_cargar(*a, **k):
    raise AssertionError("cargó el registro antes de revisar la fecha, las miradas previas y los días")


def _miradas_previas(out, previas):
    """Escribe en `out` informes sintéticos de miradas previas: {mirada: {hipótesis: pasa}}."""
    out.mkdir(parents=True, exist_ok=True)
    for m, pasa in previas.items():
        (out / f"{m}.json").write_text(json.dumps({"hipotesis": {h: {"pasa": v} for h, v in pasa.items()}}),
                                       encoding="utf-8")


def _fijar_evaluacion(monkeypatch, valores):
    """Cambia `evaluar_una` por una que da, para cada hipótesis, el p y las vetadas de `valores` = {hipótesis: (p,
    vetadas)}. La hipótesis se reconoce por las columnas de su registro (el de gran15 trae `p_gran`). Si se evalúa
    una hipótesis que no está en `valores`, falla (KeyError)."""
    def evaluar(df, tend, n_boot=s72.N_BOOT, seed=s72.SEMILLA):
        p, n = valores["H72b" if "p_gran" in df.columns else "H72a"]
        return {"p": p, "n_vetadas": n, "suma_vetadas": -1.0}

    monkeypatch.setattr(s72, "evaluar_una", evaluar)


NINGUNA = {h: False for h in s72.HIPOTESIS}


@pytest.mark.parametrize("mirada,previas", [("enero", {}), ("abril", {}), ("abril", {"enero": NINGUNA}),
                                            ("julio", {"enero": NINGUNA}),
                                            ("julio", {"enero": NINGUNA, "abril": NINGUNA})])
def test_antes_de_su_fecha_es_error_aunque_falten_dias_o_la_mirada_previa(tmp_path, monkeypatch, mirada, previas):
    """Una orden puesta antes de su fecha (aquí el día anterior a las 23:00 UTC, con ese día todavía sin archivo y otro
    más que falta en las dos carpetas) es un error a la vista: SystemExit «no antes» que NO es SinEvaluar, así que por
    la CLI sale con 1 (FALLÓ) y no con 3. La puerta de fecha va antes de leer las miradas previas y de revisar los días
    (regla 2 de docs/10): si fuera después, la mirada previa que falta o los días sin registrar la volverían una espera
    que la cola repetiría. No carga nada ni escribe nada. Justo en su fecha (00:00 UTC) ya no es «antes»: espera."""
    fin = s72.MIRADAS[mirada][0]
    reg = _vacios(tmp_path / "r", fin)
    for c in reg.values():
        for d in (fin - pd.Timedelta(days=1), s72.INICIO + pd.Timedelta(days=30)):
            (c / f"{d:%Y-%m-%d}.jsonl").unlink()
    out = tmp_path / "out"
    _miradas_previas(out, previas)
    monkeypatch.setattr(s72, "cargar_blitz", _no_cargar)
    monkeypatch.setattr(s72, "cargar_gran15", _no_cargar)
    with pytest.raises(SystemExit, match=rf"la mirada de {mirada} se evalúa desde el {fin:%Y-%m-%d}; no antes") as e:
        s72.run(mirada, reg["blitz"], reg["gran15"], out, hoy=fin - pd.Timedelta(hours=1), **KW)
    assert not isinstance(e.value, SinEvaluar) and isinstance(e.value.code, str)  # código 1, no 3
    with pytest.raises(SinEvaluar) as e:  # en su fecha: espera la mirada previa o los días (código 3)
        s72.run(mirada, reg["blitz"], reg["gran15"], out, hoy=fin, **KW)
    assert e.value.code == 3 and "no antes" not in str(e.value)
    assert sorted(p.name for p in out.iterdir()) == sorted(f"{m}.json" for m in previas)


@pytest.mark.parametrize("aprobada", ["H72a", "H72b"])
@pytest.mark.parametrize("cuando", ["enero", "abril"])
def test_julio_descuenta_lo_aprobado_en_cualquier_mirada_previa(tmp_path, cuando, aprobada):
    """Julio evalúa solo la hipótesis que no pasó en NINGUNA mirada previa: junta lo aprobado en enero y en abril, no
    solo lo de la última. Aquí `aprobada` pasó en `cuando` y la otra no pasó nunca (si la aprobada pasó en enero, el
    informe de abril ya no la trae). Al registro de la aprobada le falta un día: julio no lo revisa, evalúa la otra con
    sus señales y lista solo los días perdidos de la carpeta usada."""
    pendiente = OTRA[aprobada]
    usada, no_usada = CARPETA[pendiente], CARPETA[aprobada]
    reg = _vacios(tmp_path / "r", s72.MIRADAS["julio"][0], saltar=(no_usada, "2027-06-10"))
    filas = dict(zip(("blitz", "gran15"), _registros(tmp_path / "filas", fin=s72.INICIO + pd.Timedelta(days=2), n=5)))
    for f in filas[usada].glob("*.jsonl"):  # señales sintéticas en los dos primeros días de la carpeta usada
        shutil.copy(f, reg[usada] / f.name)
    n = sum(len(f.read_text(encoding="utf-8").splitlines()) for f in filas[usada].glob("*.jsonl"))
    for c in reg.values():  # el 2027-05-20 nunca llegó y quedó declarado perdido en las dos carpetas
        (c / "2027-05-20.jsonl").unlink()
        (c / dp.ARCHIVO).write_text("2027-05-20  # prueba\n", encoding="utf-8")
    enero = {h: cuando == "enero" and h == aprobada for h in s72.HIPOTESIS}
    abril = {h: cuando == "abril" and h == aprobada for h in s72.HIPOTESIS if not enero[h]}
    out = tmp_path / "out"
    _miradas_previas(out, {"enero": enero, "abril": abril})
    rep = s72.run("julio", reg["blitz"], reg["gran15"], out, hoy=T("2027-07-28"), **KW)
    assert rep["pendientes"] == [pendiente] and rep["ya_pasaron"] == [aprobada]
    assert list(rep["hipotesis"]) == [pendiente] and rep["hipotesis"][pendiente]["senales"]["operaciones"] == n > 0
    assert rep["dias_perdidos"] == {usada: ["2027-05-20"]}
    assert json.loads((out / "julio.json").read_text(encoding="utf-8"))["pendientes"] == [pendiente]


SIGUE = "sigue en la próxima mirada"
SIN = "SIN CONCLUSIÓN (menos de 100 vetadas)"
SOLO_A = {"enero": {"H72a": True, "H72b": False}}  # H72a pasó en enero
SOLO_B = {"enero": {"H72a": False, "H72b": True}}  # H72b pasó en enero
JULIO_B = {**SOLO_A, "abril": {"H72b": False}}  # H72a pasó en enero y H72b no pasó en abril
JULIO_2 = {"enero": NINGUNA, "abril": NINGUNA}  # ninguna pasó


@pytest.mark.parametrize("mirada,previas,valores,esperado", [
    # una sola pendiente: Holm con m = 1, contra el α entero de la mirada (0,02 en abril y julio), no contra α/2
    ("abril", SOLO_A, {"H72b": (0.015, 150)}, {"H72b": "PASA"}),
    ("abril", SOLO_B, {"H72a": (0.015, 150)}, {"H72a": "PASA"}),
    ("abril", SOLO_A, {"H72b": (0.0199, 150)}, {"H72b": "PASA"}),
    ("abril", SOLO_A, {"H72b": (0.02, 150)}, {"H72b": SIGUE}),  # p = α no pasa (desigualdad estricta)
    ("julio", JULIO_B, {"H72b": (0.015, 150)}, {"H72b": "PASA"}),
    ("julio", JULIO_B, {"H72b": (0.0201, 150)}, {"H72b": "NO PASA"}),
    # las dos pendientes: la de menor p contra α/2 y, si pasa, la otra contra α
    ("abril", {"enero": NINGUNA}, {"H72a": (0.015, 150), "H72b": (0.016, 150)}, {"H72a": SIGUE, "H72b": SIGUE}),
    ("abril", {"enero": NINGUNA}, {"H72a": (0.0099, 150), "H72b": (0.0199, 150)}, {"H72a": "PASA", "H72b": "PASA"}),
    ("abril", {"enero": NINGUNA}, {"H72a": (0.0201, 150), "H72b": (0.0099, 150)}, {"H72a": SIGUE, "H72b": "PASA"}),
    ("abril", {"enero": NINGUNA}, {"H72a": (0.0101, 150), "H72b": (0.0199, 150)}, {"H72a": SIGUE, "H72b": SIGUE}),
    ("julio", JULIO_2, {"H72a": (0.0099, 150), "H72b": (0.0199, 150)}, {"H72a": "PASA", "H72b": "PASA"}),
    ("julio", JULIO_2, {"H72a": (0.0101, 150), "H72b": (0.0199, 150)}, {"H72a": "NO PASA", "H72b": "NO PASA"}),
    ("enero", {}, {"H72a": (0.0049, 150), "H72b": (0.0099, 150)}, {"H72a": "PASA", "H72b": "PASA"}),
    ("enero", {}, {"H72a": (0.0051, 150), "H72b": (0.0099, 150)}, {"H72a": SIGUE, "H72b": SIGUE}),
    # la que no llega a 100 vetadas queda sin conclusión, pero sigue contando en m: la otra va contra α/2
    ("abril", {"enero": NINGUNA}, {"H72a": (0.0001, 99), "H72b": (0.015, 150)}, {"H72a": SIN, "H72b": SIGUE}),
    # el mínimo de vetadas: 100 sí, 99 no
    ("abril", SOLO_A, {"H72b": (0.0001, 100)}, {"H72b": "PASA"}),
    ("abril", SOLO_A, {"H72b": (0.0001, 99)}, {"H72b": SIN}),
])
def test_holm_entre_las_pendientes_con_el_alfa_de_cada_mirada(tmp_path, monkeypatch, mirada, previas, valores,
                                                              esperado):
    """Holm con m = número de hipótesis PENDIENTES (no las dos del estudio), con el α de cada mirada (enero 0,01;
    abril y julio 0,02), al borde de cada umbral: con una sola pendiente, p = 0,015 pasa en abril y en julio (contra
    α/2 no pasaría). `evaluar_una` se sustituye por valores fijos de p y de vetadas."""
    fin = s72.MIRADAS[mirada][0]
    reg = _vacios(tmp_path / "r", fin)
    out = tmp_path / "out"
    _miradas_previas(out, previas)
    _fijar_evaluacion(monkeypatch, valores)
    rep = s72.run(mirada, reg["blitz"], reg["gran15"], out, hoy=fin + pd.Timedelta(days=1), **KW)
    assert rep["pendientes"] == list(valores) and rep["alfa"] == {"enero": 0.01, "abril": 0.02, "julio": 0.02}[mirada]
    assert {h: r["veredicto"] for h, r in rep["hipotesis"].items()} == esperado
    assert {h: r["pasa"] for h, r in rep["hipotesis"].items()} == {h: v == "PASA" for h, v in esperado.items()}


@pytest.mark.parametrize("carpeta", ["blitz", "gran15"])
def test_el_aviso_nombra_los_dias_que_faltan_y_cuenta_el_atraso_desde_hoy(tmp_path, monkeypatch, carpeta):
    """Hoy 2027-01-25 y sin los archivos del 2027-01-17 y del 2027-01-18: el aviso dice «faltan 2 días», nombra los dos
    y cuenta el atraso del más viejo desde HOY (7 días; desde el final de la muestra serían 1). Con más de 3 días de
    atraso empieza por «::error::» (en GitHub sale como error). Es el texto de `dias_perdidos.aviso_faltantes`."""
    hoy = T("2027-01-25")
    reg = _vacios(tmp_path / "r", s72.MIRADAS["enero"][0])
    for d in ("2027-01-17", "2027-01-18"):
        (reg[carpeta] / f"{d}.jsonl").unlink()
    monkeypatch.setattr(s72, "cargar_blitz", _no_cargar)
    monkeypatch.setattr(s72, "cargar_gran15", _no_cargar)
    with pytest.raises(SinEvaluar) as e:
        s72.run("enero", reg["blitz"], reg["gran15"], tmp_path / "out", hoy=hoy, **KW)
    msg = str(e.value)
    assert msg.startswith(f"::error::Estudio 72 ({carpeta}): faltan 2 días en el registro (2027-01-17, 2027-01-18); "
                          "el más viejo, 2027-01-17, lleva 7 días de atraso.")
    assert msg == dp.aviso_faltantes(f"Estudio 72 ({carpeta})", ["2027-01-17", "2027-01-18"], hoy)
    assert e.value.code == 3 and not (tmp_path / "out").exists()


def test_orden_fijo_blitz_y_luego_gran15_en_el_aviso_y_en_el_informe(tmp_path, monkeypatch):
    """Con las dos pendientes y un día sin registrar en cada carpeta, el aviso habla del blitz (se revisa primero,
    aunque el día que falta en gran15 sea más viejo). Declarados los dos perdidos, el informe los lista con las claves
    en orden fijo: blitz y luego gran15 (también en el JSON guardado)."""
    hoy = T("2027-01-20")
    reg = _vacios(tmp_path / "r", s72.MIRADAS["enero"][0])
    faltan = {"blitz": "2026-12-01", "gran15": "2026-11-15"}
    for c, d in faltan.items():
        (reg[c] / f"{d}.jsonl").unlink()
    _fijar_evaluacion(monkeypatch, {"H72a": (0.5, 150), "H72b": (0.5, 150)})
    out = tmp_path / "out"
    with pytest.raises(SinEvaluar) as e:
        s72.run("enero", reg["blitz"], reg["gran15"], out, hoy=hoy, **KW)
    assert str(e.value) == dp.aviso_faltantes("Estudio 72 (blitz)", ["2026-12-01"], hoy)
    for c, d in faltan.items():
        (reg[c] / dp.ARCHIVO).write_text(f"{d}  # prueba\n", encoding="utf-8")
    rep = s72.run("enero", reg["blitz"], reg["gran15"], out, hoy=hoy, **KW)
    assert list(rep["dias_perdidos"]) == ["blitz", "gran15"] and list(rep["hipotesis"]) == ["H72a", "H72b"]
    assert rep["dias_perdidos"] == {"blitz": ["2026-12-01"], "gran15": ["2026-11-15"]}
    assert list(json.loads((out / "enero.json").read_text(encoding="utf-8"))["dias_perdidos"]) == ["blitz", "gran15"]


def test_codigos_de_salida_por_la_cli(tmp_path, monkeypatch, capsys):
    """Por la CLI, como la corre la cola (regla 3 de docs/10): el primer día permitido, con el último día sin archivo
    (0 días de atraso), sale con 3 y la orden se repite; antes de su fecha, error (SystemExit que no es SinEvaluar:
    código 1); con el registro completo se evalúa y sale con 0. `run` se envuelve para usar registros sintéticos."""
    from tradingbot import cli

    reg = _vacios(tmp_path / "r", s72.MIRADAS["enero"][0], saltar=("gran15", "2027-01-18"))
    out = tmp_path / "out"
    real, hoy = s72.run, {"t": T("2027-01-19 15:00")}
    monkeypatch.setattr(s72, "run", lambda mirada: real(mirada, reg["blitz"], reg["gran15"], out, hoy=hoy["t"], **KW))
    _fijar_evaluacion(monkeypatch, {"H72a": (0.5, 150), "H72b": (0.5, 150)})
    assert cli.main(["research", "study72", "--mirada", "enero"]) == 3
    assert "Estudio 72 (gran15): faltan 1 días en el registro (2027-01-18)" in capsys.readouterr().out
    hoy["t"] = T("2027-01-18 23:00")
    with pytest.raises(SystemExit, match="no antes") as e:
        cli.main(["research", "study72", "--mirada", "enero"])
    assert not isinstance(e.value, SinEvaluar) and isinstance(e.value.code, str)
    assert not out.exists()
    (reg["gran15"] / "2027-01-18.jsonl").write_text("")
    hoy["t"] = T("2027-01-19 15:00")
    assert cli.main(["research", "study72", "--mirada", "enero"]) == 0 and (out / "enero.json").exists()


# --- verificación independiente del 2026-12-12 (verif-72): 29 errores sembrados que seguían en verde ----------------
# Ventanas de la muestra, cierres por defecto, lectura del registro, día perdido con archivo, horario de IQ, D2 + 1 min,
# moneda de los cierres, semilla/remuestreos/bloque (regla 4 de docs/10), suma de lo vetado, «≥», reloj por defecto y
# orden de «ya se evaluó». El código no cambia. (Las ayudas T, SIEMPRE y _no_cargar son las de arriba.)


NADA = lambda *_: None  # noqa: E731
ENERO = T("2027-01-19")  # final (exclusivo) de la muestra de enero, escrito a mano (no se toma de s72.MIRADAS)
PAGO, COSTO = 0.86, 0.52 + 0.045 * 0.52 * 0.48  # ganancias del pre-registro: +0,86/−1 (blitz), +0,4688/−0,5312 (OKX)
PLANO = pd.Series(100.0, index=pd.date_range(T("2026-10-24"), T("2027-02-01"), freq="min", inclusive="left"))
M1 = pd.Timedelta(minutes=1)


def _fila_blitz(vela, lado, resultado):
    return {"vela": vela.isoformat(), "lado": lado, "p": 0.56, "resultado": resultado}


def _fila15(ventana, moneda, p_gran, resultado, senal=True):
    return {"ventana": ventana.isoformat(), "moneda": moneda, "instrumento": f"{moneda[:3]}-{ventana:%Y%m%d%H%M}",
            "p_gran": p_gran, "senal_gran": senal, "resultado": resultado}


def _escribir(carpeta, filas=None, hasta=ENERO):
    """Un archivo VACÍO por día de [2026-10-26, hasta) y las filas {día: [filas]} (también de días posteriores)."""
    carpeta.mkdir(parents=True)
    for d in pd.date_range(T("2026-10-26"), hasta, freq="D", inclusive="left"):
        (carpeta / f"{d:%Y-%m-%d}.jsonl").write_text("")
    for dia, fs in (filas or {}).items():
        (carpeta / f"{dia}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in fs))
    return carpeta


def _correr(rb, r15, tmp_path, **kw):
    kw = {"hoy": T("2027-01-20"), "n_boot": 20, "cierres": lambda s: PLANO, "horario": SIEMPRE, "log": NADA, **kw}
    return s72.run("enero", rb, r15, tmp_path / "out", **kw)


# --- ventanas de la muestra ------------------------------------------------------------------------------------------

def test_la_muestra_de_enero_no_incluye_senales_del_dia_final_ni_posteriores(tmp_path):
    """Señales de [2026-10-26, 2027-01-19): la evaluación puede correr días después, con el registro ya más largo, y
    las señales con vela (blitz) o ventana (OKX 15 min) del 2027-01-19 en adelante no cuentan. El informe dice el
    periodo (último día: el 18)."""
    rb = _escribir(tmp_path / "blitz", {
        "2026-11-03": [_fila_blitz(T("2026-11-03 12:00"), "CALL", "gana")],
        "2027-01-18": [_fila_blitz(T("2027-01-18 23:50"), "PUT", "pierde")],
        "2027-01-19": [_fila_blitz(T("2027-01-19 00:00"), "CALL", "gana"),
                       _fila_blitz(T("2027-01-19 12:00"), "PUT", "gana")],
        "2027-01-22": [_fila_blitz(T("2027-01-22 12:00"), "CALL", "gana")]})
    r15 = _escribir(tmp_path / "gran15", {
        "2026-11-03": [_fila15(T("2026-11-03 12:00"), "BTCUSDT", 0.6, 1)],
        "2027-01-18": [_fila15(T("2027-01-18 23:45"), "ETHUSDT", 0.4, 1)],
        "2027-01-20": [_fila15(T("2027-01-20 12:00"), "BTCUSDT", 0.6, 1),
                       _fila15(T("2027-01-20 12:15"), "ETHUSDT", 0.6, -1)]})
    rep = _correr(rb, r15, tmp_path, hoy=T("2027-01-25"))
    assert rep["hipotesis"]["H72a"]["senales"]["operaciones"] == 2
    assert rep["hipotesis"]["H72b"]["senales"]["operaciones"] == 2
    assert rep["senales_periodo"] == ["2026-10-26", "2027-01-18"]


def test_sin_cierres_pide_a_binance_la_hora_previa_y_hasta_el_final(tmp_path, monkeypatch):
    """Sin `cierres`, `run` pide los cierres de Binance de cada moneda desde antes de la primera hora de la muestra (la
    tendencia de las señales del 2026-10-26 a las 00:xx necesita C[t−61]) hasta el final exclusivo (el último día
    también tiene tendencia)."""
    pedidos = []

    def falso(symbol, inicio, fin, cache=s72.CACHE):
        pedidos.append((symbol, inicio, fin))
        return PLANO

    monkeypatch.setattr(s72, "cierres_binance", falso)
    rb = _escribir(tmp_path / "blitz", {"2026-11-03": [_fila_blitz(T("2026-11-03 12:00"), "CALL", "gana")]})
    r15 = _escribir(tmp_path / "gran15", {"2026-11-03": [_fila15(T("2026-11-03 12:00"), "BTCUSDT", 0.6, 1),
                                                         _fila15(T("2026-11-03 12:15"), "ETHUSDT", 0.6, 1)]})
    s72.run("enero", rb, r15, tmp_path / "out", hoy=T("2027-01-20"), n_boot=20, horario=SIEMPRE, log=NADA)
    assert sorted({s for s, _, _ in pedidos}) == ["BTCUSDT", "ETHUSDT"]
    for _, inicio, fin in pedidos:
        assert inicio <= T("2026-10-26") - 61 * M1 and fin >= ENERO


# --- lectura del registro --------------------------------------------------------------------------------------------

def test_cargar_blitz_ganancias_del_pre_registro_empates_y_una_por_vela(tmp_path):
    v = T("2026-11-03 12:00")
    filas = [_fila_blitz(v, "CALL", "gana"), _fila_blitz(v + M1, "PUT", "pierde"),
             _fila_blitz(v + 2 * M1, "CALL", "empate"),
             _fila_blitz(v + 3 * M1, "PUT", None),  # sin resultado: fuera
             _fila_blitz(v, "CALL", "gana")]  # la misma vela registrada dos veces: una sola señal
    b = s72.cargar_blitz(_escribir(tmp_path / "blitz", {"2026-11-03": filas}), ENERO)
    assert list(b.index) == [v, v + M1, v + 2 * M1]
    assert b["g"].tolist() == [PAGO, -1.0, 0.0] and b["lado_n"].tolist() == [1, -1, 1]


def test_cargar_gran15_senales_del_gran_bot_vela_de_decision_y_ganancias(tmp_path):
    v, m15 = T("2026-11-03 12:00"), pd.Timedelta(minutes=15)
    filas = [_fila15(v, "BTCUSDT", 0.6, 1), _fila15(v + m15, "ETHUSDT", 0.4, 1),
             _fila15(v + 2 * m15, "BTCUSDT", 0.6, -1, senal=False),  # el gran bot no dio señal: fuera
             _fila15(v + 3 * m15, "ETHUSDT", 0.4, None),  # sin resultado: fuera
             _fila15(v, "BTCUSDT", 0.6, 1)]  # el mismo contrato dos veces: una sola señal
    f = s72.cargar_gran15(_escribir(tmp_path / "gran15", {"2026-11-03": filas}), ENERO)
    assert list(f.index) == [v - M1, v + m15 - M1]  # vela de decisión = inicio de la ventana − 1 min
    assert f["lado_n"].tolist() == [1, -1] and f["moneda"].tolist() == ["BTCUSDT", "ETHUSDT"]
    assert f["g"].tolist() == pytest.approx([1 - COSTO, -COSTO], abs=1e-12)


def test_un_dia_declarado_perdido_no_se_lee_aunque_su_archivo_aparezca(tmp_path):
    """Nota 7 de docs/01: el registro se lee con `dias_perdidos.archivos`; si el archivo de un día declarado perdido
    aparece después (p. ej., lo escribió una copia vieja del repositorio), sus señales NO cuentan."""
    rb = _escribir(tmp_path / "blitz", {"2026-11-03": [_fila_blitz(T("2026-11-03 12:00"), "CALL", "gana")],
                                         "2026-11-04": [_fila_blitz(T("2026-11-04 12:00"), "PUT", "gana"),
                                                        _fila_blitz(T("2026-11-04 13:00"), "CALL", "pierde")]})
    r15 = _escribir(tmp_path / "gran15", {"2026-11-03": [_fila15(T("2026-11-03 12:00"), "BTCUSDT", 0.6, 1)],
                                          "2026-11-04": [_fila15(T("2026-11-04 12:00"), "ETHUSDT", 0.6, 1)]})
    for c in (rb, r15):
        (c / dp.ARCHIVO).write_text("2026-11-04  # prueba\n", encoding="utf-8")
    rep = _correr(rb, r15, tmp_path)
    assert rep["hipotesis"]["H72a"]["senales"]["operaciones"] == 1
    assert rep["hipotesis"]["H72b"]["senales"]["operaciones"] == 1
    assert rep["dias_perdidos"] == {"blitz": ["2026-11-04"], "gran15": ["2026-11-04"]}


def test_el_blitz_usa_el_horario_de_iq_que_recibe(tmp_path):
    sabado = {"zona": "UTC", "abre": {"dia": 5, "hora": "00:00"}, "cierra": {"dia": 5, "hora": "23:59"}, "pausas": []}
    rb = _escribir(tmp_path / "blitz", {"2026-11-03": [_fila_blitz(T("2026-11-03 12:00"), "CALL", "gana")],
                                         "2026-11-07": [_fila_blitz(T("2026-11-07 12:00"), "CALL", "gana"),
                                                        _fila_blitz(T("2026-11-07 13:00"), "PUT", "pierde")]})
    r15 = _escribir(tmp_path / "gran15", {"2026-11-03": [_fila15(T("2026-11-03 12:00"), "BTCUSDT", 0.6, 1)]})
    rep = _correr(rb, r15, tmp_path, horario=sabado)
    assert rep["hipotesis"]["H72a"]["senales"]["operaciones"] == 2 and rep["hipotesis"]["H72a"]["horario_iq"] == sabado


# --- reglas D1 y D2 --------------------------------------------------------------------------------------------------

def test_d2_mira_el_inicio_del_contrato_t_mas_1_min():
    # viernes 30-oct con horario de verano (9:30 ET = 13:30 UTC) y lunes 2-nov sin él (9:30 ET = 14:30 UTC)
    v = pd.DatetimeIndex([T("2026-10-30 13:29"), T("2026-10-30 14:59"), T("2026-11-02 14:29"), T("2026-11-02 15:59")])
    out = s72.vetos(v, np.ones(4, int), np.zeros(4))
    assert out["D2"].tolist() == [True, False, True, False] and out["veto"].tolist() == [True, False, True, False]


def test_la_tendencia_de_cada_senal_usa_los_cierres_de_su_moneda(tmp_path):
    k = np.arange(len(PLANO))
    cierres = {"BTCUSDT": pd.Series(100 * np.exp(1e-6 * k), index=PLANO.index),  # BTC siempre sube: tendencia +1
               "ETHUSDT": pd.Series(100 * np.exp(-1e-6 * k), index=PLANO.index)}.__getitem__  # ETH siempre baja: −1
    rb = _escribir(tmp_path / "blitz", {"2026-11-03": [_fila_blitz(T("2026-11-03 04:00"), "CALL", "gana"),
                                                        _fila_blitz(T("2026-11-03 05:00"), "CALL", "pierde")]})
    r15 = _escribir(tmp_path / "gran15", {"2026-11-03": [_fila15(T("2026-11-03 04:00"), "BTCUSDT", 0.6, 1),
                                                         _fila15(T("2026-11-03 04:15"), "ETHUSDT", 0.6, 1),
                                                         _fila15(T("2026-11-03 04:30"), "ETHUSDT", 0.6, -1)]})
    rep = _correr(rb, r15, tmp_path, cierres=cierres)
    a, b = rep["hipotesis"]["H72a"], rep["hipotesis"]["H72b"]
    # todas al alza a las 4:00 UTC (fuera de la apertura de NY): D1 veta las que van con la tendencia de SU moneda
    assert a["n_vetadas"] == 2 and a["informativo"]["D1"]["operaciones"] == 2  # blitz de BTC (sube): las dos
    assert b["n_vetadas"] == 1 and b["informativo"]["D1"]["operaciones"] == 1  # OKX: solo la de BTC; ETH baja


# --- criterio 1: p, semanas, semilla y remuestreos -------------------------------------------------------------------

def _p_a_mano(ganancias, etiquetas, n_boot=10_000, semilla=72):
    """p del criterio 1 calculado aparte: suma de lo vetado por semana (en orden cronológico), 10 000 remuestreos de
    semanas con reemplazo (numpy con semilla 72, como `study63._boot_semanas`) y fracción con suma ≥ 0."""
    semanas = sorted(set(etiquetas))
    sumas = np.array([sum(g for g, e in zip(ganancias, etiquetas) if e == w) for w in semanas])
    idx = np.random.default_rng(semilla).integers(0, len(semanas), size=(n_boot, len(semanas)))
    return float((sumas[idx].sum(axis=1) >= 0).mean())


def test_p_con_semanas_iso_de_la_vela_semilla_72_y_10000_remuestreos(tmp_path, monkeypatch):
    """Con cierres planos D1 nunca veta: lo vetado es lo que empieza en la apertura de Nueva York (D2), y las sumas,
    las semanas ISO de la vela de decisión y p se calculan a mano. `run` va SIN n_boot (el del pre-registro). En OKX,
    la ventana del lunes 00:00 se decide el domingo 23:59: cuenta en la semana del domingo."""
    d2, libre = pd.Timedelta(hours=14, minutes=44), pd.Timedelta(hours=18)  # T0 14:45 UTC (apertura) y 18:01 (no)
    blitz, g15, va, vb = {}, {}, [], []  # va, vb: (vela de decisión, ganancia si se veta o 0), en orden
    for i, d in enumerate(pd.date_range(T("2026-10-27"), ENERO, freq="7D", inclusive="left")):  # martes
        gana, lunes = i % 3 != 0, d + pd.Timedelta(days=6)
        blitz[f"{d:%Y-%m-%d}"] = [_fila_blitz(d + d2, "CALL", "gana" if gana else "pierde"),
                                  _fila_blitz(d + libre, "PUT", "pierde")]
        va += [(d + d2, PAGO if gana else -1.0), (d + libre, 0.0)]
        g15[f"{d:%Y-%m-%d}"] = [_fila15(d + d2 + M1, "BTCUSDT", 0.6, 1 if gana else -1),
                                _fila15(d + libre, "ETHUSDT", 0.4, 1)]
        g15[f"{lunes - pd.Timedelta(days=1):%Y-%m-%d}"] = [_fila15(lunes, "ETHUSDT", 0.6, -1)]
        vb += [(d + d2, 1 - COSTO if gana else -COSTO), (d + libre - M1, 0.0), (lunes - M1, 0.0)]
    llamadas, real = [], s72._boot_semanas

    def espia(a, semanas, n_boot, seed):
        llamadas.append((np.array(a, float), np.array(semanas), n_boot, seed))
        return real(a, semanas, n_boot, seed)

    monkeypatch.setattr(s72, "_boot_semanas", espia)
    rep = s72.run("enero", _escribir(tmp_path / "blitz", blitz), _escribir(tmp_path / "gran15", g15), tmp_path / "out",
                  hoy=T("2027-01-20"), cierres=lambda s: PLANO, horario=SIEMPRE, log=NADA)
    for h, (a, sem, n_boot, seed), filas in (("H72a", llamadas[0], va), ("H72b", llamadas[1], vb)):
        etiquetas, g = [int(f"{t:%G%V}") for t, _ in filas], [x for _, x in filas]  # año·100 + semana ISO
        r = rep["hipotesis"][h]
        assert r["p"] == _p_a_mano(g, etiquetas) and 0 < r["p"] < 1
        assert r["suma_vetadas"] == pytest.approx(sum(g)) and r["n_vetadas"] == sum(x != 0 for x in g)
        assert (n_boot, seed) == (10_000, 72)
        assert sem.tolist() == etiquetas and a.tolist() == pytest.approx(g)


def test_si_todo_lo_vetado_empata_la_suma_es_0_y_p_es_1(tmp_path):
    """p cuenta los remuestreos con suma de lo vetado ≥ 0 («≥», no «>»): si las 122 vetadas del blitz empatan (0 cada
    una), todas las sumas son 0, p = 1 y H72a no pasa."""
    filas = {f"{d:%Y-%m-%d}": [_fila_blitz(d + pd.Timedelta(hours=14, minutes=m), "CALL", "empate") for m in (35, 45)]
             for d in pd.date_range(T("2026-10-26"), ENERO, freq="D", inclusive="left") if d.dayofweek < 5}
    rb = _escribir(tmp_path / "blitz", filas)
    r15 = _escribir(tmp_path / "gran15", {"2026-11-03": [_fila15(T("2026-11-03 12:00"), "BTCUSDT", 0.6, 1)]})
    a = _correr(rb, r15, tmp_path, n_boot=200)["hipotesis"]["H72a"]
    assert a["n_vetadas"] == 122 and a["suma_vetadas"] == 0 and a["p"] == 1.0
    assert not a["pasa"] and a["veredicto"] == "sigue en la próxima mirada"


# --- orden de las comprobaciones y reloj -----------------------------------------------------------------------------

class _PdConReloj:
    """`pandas` con el reloj parado en `ahora` (solo cambia `Timestamp.now`): prueba el `hoy` por defecto de `run`."""

    def __init__(self, ahora):
        class _Timestamp:
            def __new__(cls, *a, **k):
                return pd.Timestamp(*a, **k)

            @staticmethod
            def now(tz=None):
                return ahora.tz_convert(tz) if tz is not None else ahora.tz_convert("UTC").tz_localize(None)

        self.Timestamp = _Timestamp

    def __getattr__(self, nombre):
        return getattr(pd, nombre)


def test_sin_hoy_la_puerta_y_el_atraso_usan_el_reloj_en_utc(tmp_path, monkeypatch):
    """Por la CLI `run` se llama sin `hoy`: la puerta de fecha y el atraso del aviso usan el reloj (UTC)."""
    reg = {c: _escribir(tmp_path / c) for c in ("blitz", "gran15")}
    for d in ("2027-01-17", "2027-01-18"):
        (reg["blitz"] / f"{d}.jsonl").unlink()
    monkeypatch.setattr(s72, "cargar_blitz", _no_cargar)
    monkeypatch.setattr(s72, "cargar_gran15", _no_cargar)
    kw = dict(n_boot=20, cierres=lambda s: PLANO, horario=SIEMPRE, log=NADA)
    monkeypatch.setattr(s72, "pd", _PdConReloj(T("2027-01-18 23:00")))
    with pytest.raises(SystemExit, match="no antes") as e:
        s72.run("enero", reg["blitz"], reg["gran15"], tmp_path / "out", **kw)
    assert not isinstance(e.value, SinEvaluar)
    monkeypatch.setattr(s72, "pd", _PdConReloj(T("2027-01-25 10:00")))
    with pytest.raises(SinEvaluar, match=r"Estudio 72 \(blitz\): faltan 2 días .*lleva 7 días de atraso"):
        s72.run("enero", reg["blitz"], reg["gran15"], tmp_path / "out", **kw)
    assert not (tmp_path / "out").exists()


def test_ya_evaluada_es_error_sin_cargar_ni_esperar_dias_ni_miradas_previas(tmp_path, monkeypatch):
    """Regla 2 de docs/10: «ya se evaluó» sale con error (1) sin cargar el registro, aunque falte un día (no es una
    espera, código 3) y aunque falte el informe de una mirada previa (la orden no se repetiría para siempre)."""
    reg = {c: _escribir(tmp_path / c) for c in ("blitz", "gran15")}
    (reg["gran15"] / "2027-01-18.jsonl").unlink()
    monkeypatch.setattr(s72, "cargar_blitz", _no_cargar)
    monkeypatch.setattr(s72, "cargar_gran15", _no_cargar)
    out = tmp_path / "out"
    out.mkdir()
    (out / "enero.json").write_text("{}", encoding="utf-8")
    kw = dict(n_boot=20, cierres=lambda s: PLANO, horario=SIEMPRE, log=NADA)
    with pytest.raises(SystemExit, match="la mirada de enero ya se evaluó") as e:
        s72.run("enero", reg["blitz"], reg["gran15"], out, hoy=T("2027-01-25"), **kw)
    assert not isinstance(e.value, SinEvaluar)
    (out / "enero.json").unlink()  # p. ej., borrado a mano o una copia incompleta de results/
    (out / "abril.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="la mirada de abril ya se evaluó") as e:
        s72.run("abril", reg["blitz"], reg["gran15"], out, hoy=T("2027-04-28"), **kw)
    assert not isinstance(e.value, SinEvaluar)
    assert sorted(p.name for p in out.iterdir()) == ["abril.json"]


def test_la_primera_ventana_de_okx_de_la_muestra_cuenta(tmp_path):
    """Como en 55, 56, 60, 64, 69 y 71, la muestra de OKX se corta por el INICIO de la ventana (nota común 8 de docs/01): la
    de las 00:00 del 2026-10-26 cuenta aunque se decida el 25 a las 23:59 (en la práctica va en el archivo del 25, que
    no es del registro)."""
    reg = tmp_path / "gran15"
    reg.mkdir()
    fila = {"ventana": "2026-10-26T00:00:00+00:00", "moneda": "ETHUSDT", "instrumento": "ETH-202610260000",
            "p_gran": 0.4, "senal_gran": True, "resultado": -1}
    (reg / "2026-10-26.jsonl").write_text(json.dumps(fila) + "\n")
    assert list(s72.cargar_gran15(reg, T("2027-01-19")).index) == [T("2026-10-25 23:59")]


# --- revisión del 2026-12-25 (docs/01, notas comunes, 9): el horario de IQ congelado se lee con su huella -------------

REAL_HORARIO = Path(__file__).resolve().parents[1] / "config" / "horario_iq_blitz.json"


@pytest.mark.parametrize("caso", ["ausente", "alterado"])
def test_horario_alterado_o_ausente_es_error_antes_de_leer_y_sin_escribir(tmp_path, monkeypatch, caso):
    """Sin `horario`, run lee config/horario_iq_blitz.json con su huella; si falta o no coincide, error (SystemExit con
    mensaje: código 1, FALLÓ en la cola) sin leer los registros ni escribir el informe. Con el real, evalúa (la señal
    del sábado queda fuera del horario de IQ)."""
    rb = _escribir(tmp_path / "blitz", {"2026-11-03": [_fila_blitz(T("2026-11-03 12:00"), "CALL", "gana")],
                                         "2026-11-07": [_fila_blitz(T("2026-11-07 12:00"), "CALL", "gana")]})
    r15 = _escribir(tmp_path / "gran15", {"2026-11-03": [_fila15(T("2026-11-03 12:00"), "BTCUSDT", 0.6, 1)]})
    monkeypatch.chdir(tmp_path)
    real = REAL_HORARIO.read_bytes()
    if caso == "alterado":
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "horario_iq_blitz.json").write_bytes(real.replace(b'"dia": 4', b'"dia": 5'))
    kw = dict(hoy=T("2027-01-20"), n_boot=20, cierres=lambda s: PLANO, log=NADA)
    with monkeypatch.context() as m:
        m.setattr(s72, "cargar_blitz", _no_cargar)
        m.setattr(s72, "cargar_gran15", _no_cargar)
        with pytest.raises(SystemExit) as e:
            s72.run("enero", rb, r15, tmp_path / "out", **kw)
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)
    assert ("falta" if caso == "ausente" else "no es el congelado") in e.value.code
    assert not (tmp_path / "out").exists()
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "horario_iq_blitz.json").write_bytes(real)
    rep = s72.run("enero", rb, r15, tmp_path / "out", **kw)
    assert rep["hipotesis"]["H72a"]["horario_iq"] == json.loads(real) and (tmp_path / "out" / "enero.json").exists()
    assert rep["hipotesis"]["H72a"]["senales"]["operaciones"] == 1


def test_un_horario_explicito_no_valido_es_error_antes_de_escribir(tmp_path):
    """Un horario recibido como argumento también se valida: con apertura en domingo UTC, error y sin informe."""
    rb, r15 = _escribir(tmp_path / "blitz"), _escribir(tmp_path / "gran15")
    domingo = {**SIEMPRE, "abre": {"dia": 6, "hora": "22:00"}, "cierra": {"dia": 4, "hora": "22:00"}}
    with pytest.raises(ValueError, match="domingo UTC"):
        _correr(rb, r15, tmp_path, horario=domingo)
    assert not (tmp_path / "out").exists()
