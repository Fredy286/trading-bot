"""Estudios 44 y 46: confirmación del blitz de BTC (nota de procedimiento del 2026-12-15, docs/01). Datos sintéticos.

Bordes calculados a mano con `metrics`: con 300 operaciones decididas hacen falta 179 aciertos (p = 0,0228 y Wilson
0,5403; con 178, p = 0,0299 y Wilson 0,5369). Con 400: 235 aciertos dan Wilson 0,5386 > 53,76 % pero p = 0,0253
(«pasa» con un solo criterio en contra → no pasa); 236 dan p = 0,0199.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.live import horario_iq
from tradingbot.research import dias_perdidos
from tradingbot.research import study44 as s44
from tradingbot.research.metrics import binom_pvalue_greater, wilson
from tradingbot.research.sin_evaluar import SinEvaluar

HOY = pd.Timestamp("2027-01-20", tz="UTC")
REAL_HORARIO = Path(__file__).resolve().parents[1] / "config" / "horario_iq_blitz.json"
TOPE = pd.Timestamp("2027-04-28", tz="UTC")
NADA = lambda *_: None  # noqa: E731


def _res(rng, acierto):
    return "gana" if rng.uniform() < acierto else "pierde"


def _registro(tmp, dias=183, acierto=0.62, por_dia=8, usuario=2, p057=1, seed=0, saltar=(), sin_iq=None,
              sin_resultado=0):
    """`por_dia` señales: las `usuario` primeras a las 03:00+ UTC (horario del usuario), el resto a las 12:00+; las
    `p057` primeras con p ≥ 0,57. Además, filas de otro modelo y con EV < 0,02, que no cuentan."""
    rng = np.random.default_rng(seed)
    tmp.mkdir(parents=True, exist_ok=True)
    for d in pd.date_range(s44.INICIO, s44.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
        if any(d == pd.Timestamp(x, tz="UTC") for x in saltar):
            continue
        filas = []
        for j in range(por_dia + sin_resultado):
            v = d + (pd.Timedelta(hours=3, minutes=7 * j) if j < usuario else pd.Timedelta(hours=12, minutes=7 * j))
            r = None if j >= por_dia else _res(rng, acierto)
            filas.append({"vela": v.isoformat(), "lado": "CALL" if j % 2 else "PUT", "p": 0.58 if j < p057 else 0.55,
                          "ev86": 0.03, "p057": j < p057, "horario_usuario": j < usuario, "resultado": r,
                          "resultado_iq": None if (sin_iq is not None and d == pd.Timestamp(sin_iq, tz="UTC")) else r,
                          "modelo": s44.MODELO})
        filas.append({**filas[-1], "vela": (d + pd.Timedelta(hours=20)).isoformat(), "modelo": "otro"})
        filas.append({**filas[-1], "vela": (d + pd.Timedelta(hours=21)).isoformat(), "modelo": s44.MODELO,
                      "ev86": 0.0199})
        (tmp / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return tmp


def _out(tmp):
    return {"44": tmp / "e44", "46": tmp / "e46"}


def _df(resultados, iq=None, vela0="2026-11-03 12:00"):
    n = len(resultados)
    v = pd.date_range(pd.Timestamp(vela0, tz="UTC"), periods=n, freq="7min")
    return pd.DataFrame({"vela": v, "lado": ["CALL"] * n, "resultado": resultados,
                         "resultado_iq": iq if iq is not None else resultados, "horario_usuario": [False] * n})


def test_constantes():
    assert s44.EQ == pytest.approx(0.537634, abs=1e-6) and s44.ALFA == 0.025 and s44.MIN_OPS == 300
    assert s44.FIN_BASE == pd.Timestamp("2027-01-19", tz="UTC") and s44.FIN_MAX == pd.Timestamp("2027-04-27", tz="UTC")
    assert s44.MODELO == "BTCUSDT-blitz3-compuesto-0f8694" and s44.MARGEN == 0.02 and s44.PAGO == 0.86
    assert s44.grupo("44") == ["H44a", "H44b", "H44c", "H44a-ab", "H44b-ab", "H44c-ab"]
    assert s44.grupo("46") == ["H46", "H46-ab"]
    esperan = {h for h, v in s44.HIPOTESIS.items() if v[4]}
    assert esperan == {"H44b", "H44b-ab", "H46", "H46-ab"}  # solo esas esperan hasta 300 (pre-registros)
    assert {h for h, v in s44.HIPOTESIS.items() if v[2] == "resultado_iq"} == {"H44c", "H44c-ab"}
    assert {h for h, v in s44.HIPOTESIS.items() if v[3]} == {h for h in s44.HIPOTESIS if h.endswith("-ab")}


@pytest.mark.parametrize("w,n,empates,pasa,crit", [
    (179, 300, 0, True, (True, True, True)),
    (178, 300, 0, False, (True, False, False)),
    (179, 299, 1, True, (True, True, True)),     # 300 operaciones contando el empate (reembolsado)
    (179, 299, 0, False, (False, True, True)),   # 299: un solo criterio en contra
    (235, 400, 0, False, (True, False, True)),   # Wilson sí, binomial no
    (236, 400, 0, True, (True, True, True)),
    (234, 400, 0, False, (True, False, False)),
])
def test_bordes_de_los_criterios(w, n, empates, pasa, crit):
    res = ["gana"] * w + ["pierde"] * (n - w) + ["empate"] * empates
    r = s44.evaluar(_df(res), "resultado")
    assert (r["criterios"]["min_300"], r["criterios"]["binomial_p_menor_0025"],
            r["criterios"]["wilson_mayor_equilibrio"]) == crit
    assert r["pasa"] is pasa and r["operaciones"] == n + empates and r["sin_empate"] == n
    assert r["p_binomial"] == pytest.approx(binom_pvalue_greater(w, n, s44.EQ))
    assert r["wilson95"][0] == pytest.approx(wilson(w, n)[0])
    assert r["ganancia_total"] == pytest.approx(0.86 * w - (n - w))


def test_evaluar_columna_y_filas_sin_resultado():
    res = ["gana"] * 200 + ["pierde"] * 100 + [None] * 5
    iq = ["pierde"] * 200 + ["gana"] * 100 + [None] * 5
    r = s44.evaluar(_df(res, iq), "resultado_iq")
    assert r["aciertos"] == 100 and r["sin_resultado"] == 5 and r["columna_resultado"] == "resultado_iq"
    r = s44.evaluar(_df(["empate"] * 310), "resultado")
    assert r["pasa"] is False and r["criterios"] == {"min_300": True, "binomial_p_menor_0025": False,
                                                     "wilson_mayor_equilibrio": False}
    r = s44.evaluar(_df([]), "resultado")
    assert r["operaciones"] == 0 and r["pasa"] is False


def test_puerta_de_fecha_antes_de_leer(tmp_path, monkeypatch):
    def nada(*a, **k):
        raise AssertionError("leyó el registro")
    monkeypatch.setattr(s44, "cargar", nada)
    monkeypatch.setattr(dias_perdidos, "presentes", nada)
    for e in ("44", "46"):
        with pytest.raises(SystemExit, match="no antes"):
            s44.run(e, tmp_path / "r", _out(tmp_path), hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"))
    if pd.Timestamp.now(tz="UTC") < s44.FIN_BASE:  # como la cola: sin argumentos y con el reloj real (solo antes de
        with pytest.raises(SystemExit, match="no antes"):  # la fecha; después sería una corrida de verdad)
            s44.run("44")
    with pytest.raises(SystemExit, match="desconocido"):
        s44.run("45", hoy=HOY)


def test_corrida_completa_y_evaluacion_unica(tmp_path, monkeypatch):
    reg = _registro(tmp_path / "r", sin_iq="2026-11-06", sin_resultado=1)
    out = _out(tmp_path)
    msgs = []
    r44 = s44.run("44", reg, out, hoy=HOY, horario=horario_iq.PRUDENTE, log=msgs.append)
    # H44b espera (2 por día: 170 < 300 el 2027-01-18) y la ampliación aún no está registrada... sí lo está (183 días),
    # pero HOY es anterior a su final: no se evalúa todavía.
    assert set(r44) == {"H44a", "H44c", "H44a-ab", "H44c-ab"}
    a, c, aab = r44["H44a"], r44["H44c"], r44["H44a-ab"]
    assert a["operaciones"] == 85 * 8 and a["sin_resultado"] == 85 and a["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    assert c["operaciones"] == 84 * 8 and c["informativo"]["dias_sin_gate"] == ["2026-11-06"]
    assert a["veredicto"] == "CONFIRMA" and a["muestra"] == "base"
    # horario prudente: lunes 03:00 → viernes 22:00 UTC; las de las 03:00+ del lunes entran (compra 03:01+)
    dias_ab = sum(1 for d in pd.date_range(s44.INICIO, s44.FIN_BASE, freq="D", inclusive="left") if d.dayofweek < 5)
    assert aab["operaciones"] == dias_ab * 8 and aab["horario_iq"] == horario_iq.PRUDENTE
    assert aab["informativo"]["horas_cerradas"]["operaciones"] == (85 - dias_ab) * 8
    assert a["horario_iq"] is None
    assert any("H44b: la muestra termina el" in m for m in msgs)
    assert not (out["44"] / "H44b.json").exists()
    # segunda corrida el mismo día: no relee lo evaluado y no muestra resultados
    r = s44.run("44", reg, out, hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r == {}
    # cuando llega la ampliación: H44b (170 + 2 por día → 300 el día 65 de ampliación)
    r = s44.run("44", reg, out, hoy=TOPE, horario=horario_iq.PRUDENTE, log=NADA)
    assert set(r) == {"H44b", "H44b-ab"}
    b = r["H44b"]
    assert b["operaciones"] == 300 and b["muestra"] == "ampliada"
    assert b["velas_periodo"][1] == f"{s44.FIN_BASE + pd.Timedelta(days=64):%Y-%m-%d}"
    # con todo evaluado no lee nada
    monkeypatch.setattr(s44, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("leyó")))
    assert s44.run("44", reg, out, hoy=TOPE, log=NADA) == {}
    j = json.loads((out["44"] / "H44a.json").read_text())
    assert j["hipotesis"] == "H44a" and j["veredicto"] == "CONFIRMA" and j["dias_perdidos"] == []


def test_estudio46_espera_hasta_300_y_tope(tmp_path):
    reg = _registro(tmp_path / "r", p057=1)
    out = _out(tmp_path)
    assert s44.run("46", reg, out, hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA) == {}
    r = s44.run("46", reg, out, hoy=TOPE, horario=horario_iq.PRUDENTE, log=NADA)
    h46, hab = r["H46"], r["H46-ab"]
    assert h46["muestra"] == "tope" and h46["operaciones"] == 183 and h46["veredicto"] == "SIN DATOS SUFICIENTES"
    assert hab["muestra"] == "tope" and hab["velas_periodo"][1] == "2027-04-26"
    assert not (out["44"]).exists()  # el 46 no escribe resultados del 44


def test_sin_espera_con_menos_de_300(tmp_path):
    """H44a no prevé esperar: con menos de 300 operaciones el 2027-01-18 se evalúa igual y no pasa."""
    reg = _registro(tmp_path / "r", dias=85, por_dia=3, usuario=0)
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r["H44a"]["operaciones"] == 255 and r["H44a"]["veredicto"] == "SIN DATOS SUFICIENTES"
    assert r["H44a"]["criterios"]["min_300"] is False


def test_ampliacion_bloqueada_por_dia_sin_registrar(tmp_path):
    reg = _registro(tmp_path / "r", dias=90, por_dia=3, usuario=1)
    msgs = []
    r = s44.run("44", reg, _out(tmp_path), hoy=pd.Timestamp("2027-02-10", tz="UTC"), horario=horario_iq.PRUDENTE,
                log=msgs.append)
    assert "H44b" not in r and any("H44b: muestra incompleta" in m and "2027-01-24" in m for m in msgs)
    assert any("::error::" in m for m in msgs if "H44b:" in m)  # más de 3 días de atraso


def test_dia_faltante_y_dia_perdido(tmp_path):
    reg = _registro(tmp_path / "r", dias=85, saltar=("2026-12-01",))
    msgs = []
    assert s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=msgs.append) == {}
    assert dias_perdidos.aviso_faltantes("Estudio 44 H44a", ["2026-12-01"], HOY) in msgs
    # perdidos fuera de orden: uno anterior a la muestra, el primero y el último día, y uno posterior
    (reg / "2026-10-26.jsonl").unlink()
    (reg / "2027-01-18.jsonl").unlink()
    (reg / "perdidos.txt").write_text("2027-03-01  # x\n2026-12-01  # x\n2027-01-18  # x\n2026-10-26  # x\n"
                                      "2026-10-20  # x\n")
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r["H44a"]["dias_perdidos"] == ["2026-10-26", "2026-12-01", "2027-01-18"]
    assert r["H44a"]["operaciones"] == 82 * 8


def test_dia_perdido_con_archivo_no_se_lee(tmp_path):
    reg = _registro(tmp_path / "r", dias=85)
    (reg / "perdidos.txt").write_text("2026-11-10  # x\n")
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r["H44a"]["operaciones"] == 84 * 8


def test_horario_de_la_config_el_dia_de_la_evaluacion(tmp_path, monkeypatch):
    """Sin `horario`, run usa el horario CONGELADO (`cargar_congelado`, con huella; revisión del 2026-12-25), nunca
    `cargar` (la del panel, que no la comprueba)."""
    reg = _registro(tmp_path / "r", dias=85)
    solo_lunes = {"zona": "UTC", "abre": {"dia": 0, "hora": "00:00"}, "cierra": {"dia": 1, "hora": "00:00"},
                  "pausas": []}
    monkeypatch.setattr(horario_iq, "cargar_congelado", lambda *a, **k: solo_lunes)
    monkeypatch.setattr(horario_iq, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sin huella")))
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, log=NADA)
    lunes = sum(1 for d in pd.date_range(s44.INICIO, s44.FIN_BASE, freq="D", inclusive="left") if d.dayofweek == 0)
    assert r["H44a-ab"]["operaciones"] == lunes * 8 and r["H44a-ab"]["horario_iq"] == solo_lunes


def test_consecuencias(tmp_path):
    out = _out(tmp_path)
    for p in out.values():
        p.mkdir()

    def poner(h, pasa):
        s44.destino(h, out).write_text(json.dumps({"pasa": pasa}))
    assert set(s44.consecuencias(out).values()) == {"pendiente"}
    for h in ("H44a", "H44c", "H44a-ab"):
        poner(h, True)
    assert s44.consecuencias(out)["practicar el blitz en la demo"] == "pendiente"
    poner("H44c-ab", False)
    c = s44.consecuencias(out)
    assert c["practicar el blitz en la demo"] == "no se cumple" and c["avisos en el horario del usuario"] == "no se cumple"
    poner("H44c-ab", True)
    poner("H44b", True)
    c = s44.consecuencias(out)
    assert c["practicar el blitz en la demo"] == "se cumple" and c["avisos en el horario del usuario"] == "pendiente"
    poner("H44b-ab", True)
    poner("H46", True)
    poner("H46-ab", False)
    c = s44.consecuencias(out)
    assert c["avisos en el horario del usuario"] == "se cumple" and c["filtro p ≥ 0,57"] == "no se cumple"
    poner("H44a", False)
    assert s44.consecuencias(out)["avisos en el horario del usuario"] == "no se cumple"  # exige también H44a


def test_cli_codigo_3_hasta_que_existan_todos(tmp_path, monkeypatch):
    out = _out(tmp_path)
    monkeypatch.setattr(s44, "SALIDAS", out)
    llamadas = []
    monkeypatch.setattr(s44, "run", lambda e: llamadas.append(e) or {})
    assert cli.main(["research", "study44"]) == cli.NADA_EVALUADO == 3
    assert cli.main(["research", "study46"]) == 3
    for p in out.values():
        p.mkdir()
    for h in s44.grupo("44")[:-1]:
        s44.destino(h, out).write_text("{}")
    assert cli.main(["research", "study44"]) == 3
    s44.destino("H44c-ab", out).write_text("{}")
    assert cli.main(["research", "study44"]) == 0
    assert cli.main(["research", "study46"]) == 3
    for h in s44.grupo("46"):
        s44.destino(h, out).write_text("{}")
    assert cli.main(["research", "study46"]) == 0
    assert llamadas == ["44", "46", "44", "44", "46", "46"]


def test_cli_puerta_es_error_para_la_cola(tmp_path, monkeypatch):
    """Con `hoy` fijo (nunca el reloj real: desde el 2027-01-19 leería el registro de verdad; revisión 2026-12-15)."""
    real = s44.run
    monkeypatch.setattr(s44, "SALIDAS", _out(tmp_path))
    monkeypatch.setattr(s44, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("leyó")))
    for e in ("44", "46"):
        monkeypatch.setattr(s44, "run", lambda est: real(est, tmp_path / "r", _out(tmp_path),
                                                         hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC")))
        with pytest.raises(SystemExit) as ex:
            cli.main(["research", f"study{e}"])
        assert isinstance(ex.value.code, str) and "no antes" in ex.value.code  # mensaje: sale con 1, no con 3
    assert not tmp_path.joinpath("e44").exists() and not tmp_path.joinpath("e46").exists()


def test_dias_faltantes_primero_y_ultimo(tmp_path):
    """Un día sin registrar en el PRIMER o el ÚLTIMO día de la muestra bloquea la evaluación única."""
    for dia in ("2026-10-26", "2027-01-18"):
        reg = _registro(tmp_path / dia, dias=85)
        (reg / f"{dia}.jsonl").unlink()
        msgs = []
        assert s44.run("44", reg, _out(tmp_path / dia), hoy=HOY, horario=horario_iq.PRUDENTE, log=msgs.append) == {}
        assert dias_perdidos.aviso_faltantes("Estudio 44 H44a", [dia], HOY) in msgs


def _fila(v, r="gana", **k):
    return {"vela": pd.Timestamp(v, tz="UTC").isoformat(), "lado": "CALL", "p": 0.55, "ev86": 0.03, "p057": False,
            "horario_usuario": False, "resultado": r, "resultado_iq": r, "modelo": s44.MODELO, **k}


def test_bordes_de_vela_duplicados_y_ev(tmp_path):
    """Vela de las 00:00 del 2026-10-26 (entra) y del 2027-01-19 (no entra en H44a); duplicados: la primera fila;
    ev86 = 0,0200 redondeado entra; 0,0199 no."""
    reg = _registro(tmp_path / "r", dias=85, por_dia=4, usuario=0)
    extra = {"2026-10-26": [_fila("2026-10-26 00:00"), _fila("2026-10-26 12:00", "pierde"),  # duplicada de la 12:00
                            _fila("2026-10-26 01:00", ev86=0.02), _fila("2026-10-26 02:00", ev86=0.0199)]}
    with open(reg / "2026-10-26.jsonl", "a") as f:
        f.write("".join(json.dumps(x) + "\n" for x in extra["2026-10-26"]))
    (reg / "2027-01-19.jsonl").write_text(json.dumps(_fila("2027-01-19 00:00")) + "\n")
    df = s44.cargar(reg)
    assert df["vela"].min() == pd.Timestamp("2026-10-26 00:00", tz="UTC")
    primera = df[df["vela"] == pd.Timestamp("2026-10-26 12:00", tz="UTC")]
    assert len(primera) == 1
    crudo = [json.loads(x) for x in (reg / "2026-10-26.jsonl").read_text().splitlines()]
    assert primera["resultado"].iloc[0] == next(x["resultado"] for x in crudo if x["vela"].startswith("2026-10-26T12:00"))
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r["H44a"]["operaciones"] == 85 * 4 + 2  # + 00:00 y ev86 = 0,02; sin la duplicada, la de 0,0199 ni la del 19


def test_fin_de_muestra_cuenta_empates_y_corte_de_la_ampliada(tmp_path):
    reg = {f"{d:%Y-%m-%d}" for d in pd.date_range(s44.INICIO, s44.FIN_MAX, freq="D", inclusive="left")}
    base = pd.date_range(s44.INICIO, periods=299, freq="5h")
    df = pd.DataFrame({"vela": list(base) + [s44.FIN_BASE + pd.Timedelta(hours=1)],
                       "resultado": ["gana"] * 299 + ["empate"]})
    assert s44.fin_de_muestra(df, reg, True) == (s44.FIN_BASE + pd.Timedelta(days=1), "ampliada")
    # en la corrida, la vela de las 00:00 del día siguiente al final ampliado no entra
    r = tmp_path / "r"
    r.mkdir()
    filas = {}
    for i, v in enumerate(list(base) + [s44.FIN_BASE + pd.Timedelta(hours=1), s44.FIN_BASE + pd.Timedelta(days=1)]):
        filas.setdefault(f"{v:%Y-%m-%d}", []).append(_fila(v.tz_localize(None), horario_usuario=True))
    for d in sorted(reg):
        (r / f"{d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas.get(d, [])))
    res = s44.run("44", r, _out(tmp_path), hoy=TOPE, horario=horario_iq.PRUDENTE, log=NADA)
    assert res["H44b"]["operaciones"] == 300 and res["H44b"]["velas_periodo"][1] == "2027-01-19"


def test_h44c_sin_resultado_cuenta_dias_sin_gate(tmp_path):
    reg = _registro(tmp_path / "r", dias=85, sin_iq="2026-11-06")
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r["H44c"]["sin_resultado"] == 8 and r["H44a"]["sin_resultado"] == 0


def test_informativo_ab_valores():
    """Viernes 22:00 → sábado 02:59 UTC; primera hora tras la apertura (compra en [lunes 03:00, 04:00)); CALL/PUT."""
    v = ["2026-11-06 21:59", "2026-11-06 22:00", "2026-11-07 02:59", "2026-11-07 03:00",
         "2026-11-09 02:59", "2026-11-09 03:58", "2026-11-09 03:59"]
    n = len(v)
    df = pd.DataFrame({"vela": pd.to_datetime(v, utc=True), "lado": ["CALL", "PUT"] * 3 + ["CALL"],
                       "resultado": ["gana"] * n, "resultado_iq": ["gana"] * n, "horario_usuario": [False] * n})
    inf = s44.informativo(df, "resultado", True, horario_iq.PRUDENTE)
    assert inf["viernes_17_22_bogota"]["operaciones"] == 2
    assert inf["primera_hora_tras_apertura"]["operaciones"] == 2  # compras 03:00 y 03:59
    assert inf["call"]["operaciones"] == 4 and inf["put"]["operaciones"] == 3
    assert inf["horas_cerradas"]["operaciones"] == 4  # vie 21:59 (vence 22:03), vie 22:00, sáb 02:59 y 03:00


def test_fin_de_muestra_bordes():
    """Exactamente 300 el 2027-01-18 → base; velas de las 00:00 en el borde; las filas sin resultado no cuentan."""
    reg = {f"{d:%Y-%m-%d}" for d in pd.date_range(s44.INICIO, s44.FIN_MAX, freq="D", inclusive="left")}
    base = pd.date_range(s44.INICIO, periods=300, freq="5h")
    assert base[-1] < s44.FIN_BASE
    df = pd.DataFrame({"vela": base, "resultado": ["gana"] * 300})
    assert s44.fin_de_muestra(df, reg, True) == (s44.FIN_BASE, "base")
    assert s44.fin_de_muestra(df.iloc[:299], reg, True) == (s44.FIN_MAX, "tope")
    # la 300.ª a las 00:00 del 2027-01-19: no entra en la base; la muestra termina el 2027-01-19 (fin exclusivo 01-20)
    v = list(base[:299]) + [s44.FIN_BASE]
    df = pd.DataFrame({"vela": v, "resultado": ["pierde"] * 300})
    assert s44.fin_de_muestra(df, reg, True) == (s44.FIN_BASE + pd.Timedelta(days=1), "ampliada")
    # la 300.ª a las 00:00 del 2027-01-20 → fin exclusivo 2027-01-21
    v = list(base[:299]) + [s44.FIN_BASE + pd.Timedelta(days=1)]
    df = pd.DataFrame({"vela": v, "resultado": ["gana"] * 300})
    assert s44.fin_de_muestra(df, reg, True) == (s44.FIN_BASE + pd.Timedelta(days=2), "ampliada")
    # una fila sin resultado no cuenta para llegar a 300
    df = pd.DataFrame({"vela": base, "resultado": ["gana"] * 299 + [None]})
    assert s44.fin_de_muestra(df, reg, True) == (s44.FIN_MAX, "tope")
    # sin espera: siempre la base, cuente lo que cuente
    assert s44.fin_de_muestra(df.iloc[:5], set(), False) == (s44.FIN_BASE, "base")


# --- verificación independiente del 2026-12-25 (sesión local): errores sembrados que seguían en verde.
# Cubre: rutas y reloj por defecto (como la cola), marcas y bordes del horario abierto, consecuencias hipótesis por
# hipótesis, texto del veredicto con 300 justas, ampliación y tope con días perdidos, EV de H44c y aviso de atraso.


class _PdConReloj44:
    """`pandas` del módulo con el reloj parado en `ahora` (solo cambia `Timestamp.now`), como en test_study72."""

    def __init__(self, ahora):
        ahora = pd.Timestamp(ahora)

        class _Timestamp:
            def __new__(cls, *a, **k):
                return pd.Timestamp(*a, **k)

            @staticmethod
            def now(tz=None):
                return ahora.tz_convert(tz) if tz is not None else ahora.tz_convert("UTC").tz_localize(None)

        self.Timestamp = _Timestamp

    def __getattr__(self, nombre):
        return getattr(pd, nombre)


def test_como_la_cola_rutas_por_defecto_y_reloj_utc(tmp_path, monkeypatch):
    """La cola llama run("44") y run("46") sin argumentos: lee results/registro/blitz (no otra carpeta) y el horario
    congelado config/horario_iq_blitz.json (con su huella: se copia el real; ajuste del 2026-12-25), escribe en
    results/estudio44 y results/estudio46 y usa el reloj en UTC. Un segundo antes del 2027-01-19 se niega; a las
    00:00:00 UTC en punto ya evalúa. La CLI mira esos mismos archivos: 3 mientras H44b y H44b-ab esperan, 0 en el 46.
    Del 2026-10-26 (lunes) al 2027-01-18 (lunes) hay 12 semanas y un lunes: 61 días de lunes a viernes."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()  # la cola corre en la raíz del repo: el horario congelado, con su huella
    (tmp_path / "config" / "horario_iq_blitz.json").write_bytes(REAL_HORARIO.read_bytes())
    _registro(tmp_path / "results/registro/blitz", dias=85, p057=5)
    _registro(tmp_path / "results/registro/blitz_eth", dias=85, por_dia=3, p057=3, seed=1)  # otra carpeta: no se lee
    monkeypatch.setattr(s44, "pd", _PdConReloj44(pd.Timestamp("2027-01-18 23:59:59", tz="UTC")))
    for e in ("44", "46"):
        with pytest.raises(SystemExit, match="no antes"):
            s44.run(e, log=NADA)
    assert not (tmp_path / "results/estudio44").exists() and not (tmp_path / "results/estudio46").exists()
    monkeypatch.setattr(s44, "pd", _PdConReloj44(pd.Timestamp("2027-01-19 00:00:00", tz="UTC")))
    r44 = s44.run("44", log=NADA)
    assert set(r44) == {"H44a", "H44c", "H44a-ab", "H44c-ab"}  # H44b (170) y H44b-ab (122) esperan hasta 300
    assert r44["H44a"]["operaciones"] == 85 * 8 and r44["H44a-ab"]["operaciones"] == 61 * 8
    assert r44["H44a"]["evaluado"] == "2027-01-19 00:00:00+00:00"
    assert r44["H44a-ab"]["horario_iq"] == json.loads(REAL_HORARIO.read_text(encoding="utf-8"))
    r46 = s44.run("46", log=NADA)
    assert set(r46) == {"H46", "H46-ab"}
    assert r46["H46"]["operaciones"] == 85 * 5 and r46["H46-ab"]["operaciones"] == 61 * 5
    assert {p.name for p in (tmp_path / "results/estudio44").iterdir()} == {f"{h}.json" for h in r44}
    assert {p.name for p in (tmp_path / "results/estudio46").iterdir()} == {"H46.json", "H46-ab.json"}
    assert cli.main(["research", "study44"]) == 3 and cli.main(["research", "study46"]) == 0


def test_filtros_de_cada_hipotesis_y_bordes_del_horario_abierto():
    """Cada hipótesis con su marca exacta, y el horario prudente en sus bordes (compra en t + 1 min, vencimiento en
    t + 4 min): lunes 02:58 cerrada y 02:59 abierta; viernes 21:56 abierta y 21:57 cerrada; sábado cerrada."""
    filas = [("2026-11-02 02:58", True, True), ("2026-11-02 02:59", True, True), ("2026-11-04 03:00", True, False),
             ("2026-11-04 12:00", False, False), ("2026-11-06 21:56", False, True), ("2026-11-06 21:57", False, True),
             ("2026-11-07 03:00", True, True)]  # (vela UTC, horario_usuario, p057)
    df = pd.DataFrame({"vela": pd.to_datetime([f[0] for f in filas], utc=True),
                       "horario_usuario": [f[1] for f in filas], "p057": [f[2] for f in filas]})
    esperado = {"H44a": [0, 1, 2, 3, 4, 5, 6], "H44b": [0, 1, 2, 6], "H44c": [0, 1, 2, 3, 4, 5, 6],
                "H44a-ab": [1, 2, 3, 4], "H44b-ab": [1, 2], "H44c-ab": [1, 2, 3, 4], "H46": [0, 1, 4, 5, 6],
                "H46-ab": [1, 4]}
    for h, cuales in esperado.items():
        assert list(s44.filtrar(df, h, horario_iq.PRUDENTE)["vela"]) == list(df["vela"].iloc[cuales]), h


def test_consecuencias_hipotesis_por_hipotesis(tmp_path):
    """Regla de decisión de la Enmienda 2 (intersección-unión), una hipótesis cada vez: si solo ella no pasa, la
    consecuencia «no se cumple»; si solo falta su archivo, «pendiente»; las hipótesis de fuera no la cambian."""
    regla = {"practicar el blitz en la demo": {"H44a", "H44c", "H44a-ab", "H44c-ab"},
             "avisos en el horario del usuario": {"H44a", "H44c", "H44a-ab", "H44c-ab", "H44b", "H44b-ab"},
             "filtro p ≥ 0,57": {"H46", "H46-ab"}}
    todas = ["H44a", "H44b", "H44c", "H44a-ab", "H44b-ab", "H44c-ab", "H46", "H46-ab"]
    out = _out(tmp_path)
    for p in out.values():
        p.mkdir()
    for h in todas:
        for caso in ("no pasa", "falta"):
            for x in todas:
                f = s44.destino(x, out)
                f.unlink(missing_ok=True)
                if x != h or caso == "no pasa":
                    f.write_text(json.dumps({"pasa": x != h}))
            c = s44.consecuencias(out)
            assert set(c) == set(regla)
            for nombre, hs in regla.items():
                esperado = ("no se cumple" if caso == "no pasa" else "pendiente") if h in hs else "se cumple"
                assert c[nombre] == esperado, (h, caso, nombre)


def _registro_lista(reg, resultados, por_dia=4):
    """Registro completo del 2026-10-26 al 2027-01-18 con `resultados` en orden, `por_dia` por día (12:00, 12:07…);
    los días que sobran quedan registrados y sin señales (archivo vacío)."""
    reg.mkdir(parents=True, exist_ok=True)
    for k, d in enumerate(pd.date_range(s44.INICIO, s44.FIN_BASE, freq="D", inclusive="left")):
        trozo = resultados[k * por_dia:(k + 1) * por_dia]
        filas = [_fila(d.tz_localize(None) + pd.Timedelta(hours=12, minutes=7 * j), r) for j, r in enumerate(trozo)]
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return reg


@pytest.mark.parametrize("ganadas,perdidas,empates,veredicto", [
    (160, 140, 0, "NO CONFIRMA"),            # 300 justas que no pasan: no es «sin datos»
    (160, 139, 1, "NO CONFIRMA"),            # 300 operaciones con un empate (reembolsado, cuenta como operación)
    (160, 139, 0, "SIN DATOS SUFICIENTES"),  # 299
    (179, 121, 0, "CONFIRMA"),               # 300 justas que pasan (p = 0,0228; Wilson 0,5403)
])
def test_texto_del_veredicto_con_300_justas(tmp_path, ganadas, perdidas, empates, veredicto):
    res = ["gana"] * ganadas + ["pierde"] * perdidas + ["empate"] * empates
    reg = _registro_lista(tmp_path / "r", res)
    r = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)
    assert r["H44a"]["operaciones"] == len(res) and r["H44a"]["veredicto"] == veredicto


def test_ampliacion_pasa_por_dias_perdidos_y_el_informe_los_lista(tmp_path):
    """H44b amplía su muestra pasando por días declarados perdidos (cuentan como registrados y sin señales): el primero
    de la muestra (2026-10-26), el primero de la ampliación (2027-01-19) y otro en medio (2027-01-25). Con 2 por día:
    168 en la base + 132 en 66 días con señales → último día 2027-01-19 + 67 = 2027-03-27. `perdidos.txt` va fuera de
    orden, con un día anterior a la muestra y otro posterior a su final, que no salen en el informe."""
    reg = _registro(tmp_path / "r")
    for d in ("2026-10-26", "2027-01-19", "2027-01-25"):
        (reg / f"{d}.jsonl").unlink()
    (reg / "perdidos.txt").write_text("2027-04-20  # x\n2027-01-25  # x\n2026-10-26  # x\n2027-01-19  # x\n"
                                      "2026-10-20  # x\n")
    r = s44.run("44", reg, _out(tmp_path), hoy=TOPE, horario=horario_iq.PRUDENTE, log=NADA)
    b = r["H44b"]
    assert b["muestra"] == "ampliada" and b["operaciones"] == 300
    assert b["velas_periodo"] == ["2026-10-26", "2027-03-27"]
    assert b["dias_perdidos"] == ["2026-10-26", "2027-01-19", "2027-01-25"]
    assert r["H44a"]["dias_perdidos"] == ["2026-10-26"]  # el 2027-01-19 ya no es de la muestra base


def test_tope_con_el_ultimo_dia_perdido(tmp_path):
    """H46 (1 por día) llega al tope: la muestra va del 2026-10-26 al 2027-04-26 aunque ese último día esté perdido;
    el informe lo lista, pero no el 2027-04-27 (fuera de la muestra)."""
    reg = _registro(tmp_path / "r", p057=1)
    (reg / "2027-04-26.jsonl").unlink()
    (reg / "perdidos.txt").write_text("2027-04-27  # x\n2027-04-26  # x\n")
    h = s44.run("46", reg, _out(tmp_path), hoy=TOPE, horario=horario_iq.PRUDENTE, log=NADA)["H46"]
    assert h["muestra"] == "tope" and h["velas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert h["operaciones"] == 182 and h["dias_perdidos"] == ["2027-04-26"]


def test_ev_de_h44c_solo_con_las_filas_que_tienen_precio_iq(tmp_path):
    """H44c: el EV por operación sale solo de las filas con `resultado_iq` (un día sin Gate queda fuera), igual que el
    acierto: EV = (0,86 · aciertos − fallos) / operaciones."""
    reg = _registro(tmp_path / "r", dias=85, sin_iq="2026-11-06")
    c = s44.run("44", reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=NADA)["H44c"]
    w, n = c["aciertos"], c["sin_empate"]
    assert c["operaciones"] == 84 * 8 and c["ganancia_total"] == pytest.approx(0.86 * w - (n - w))
    assert c["ev_por_operacion"] == pytest.approx(c["ganancia_total"] / c["operaciones"])


def test_aviso_de_muestra_incompleta_error_solo_con_mas_de_3_dias():
    """Nota común 1: el aviso nombra el día que falta y su atraso; «::error::» solo con MÁS de 3 días de atraso."""
    motivo = "menos de 300 operaciones y el 2027-01-19 aún no está registrado"
    tres = s44._aviso_incompleta("Estudio 44 H44b", motivo, set(), pd.Timestamp("2027-01-23 15:00", tz="UTC"))
    cuatro = s44._aviso_incompleta("Estudio 44 H44b", motivo, set(), pd.Timestamp("2027-01-24 15:00", tz="UTC"))
    assert "El 2027-01-19 ya terminó y lleva 3 días de atraso." in tres and "::error::" not in tres
    assert cuatro.startswith("::error::") and "lleva 4 días de atraso" in cuatro


# --- revisión del 2026-12-25 (docs/01, notas comunes, 9): horario congelado con huella y conteo mientras espera -------

def _horario_en(tmp_path, caso):
    """Carpeta de trabajo con config/horario_iq_blitz.json: el real («real»), sin archivo («ausente»), con un byte de
    más («alterado») o con otra hora de apertura («otra_hora»)."""
    if caso == "ausente":
        return
    original = REAL_HORARIO.read_bytes()
    contenido = {"real": original, "alterado": original + b"\n",
                 "otra_hora": original.replace(b'"hora": "03:00"', b'"hora": "02:00"')}[caso]
    assert caso == "real" or contenido != original
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "horario_iq_blitz.json").write_bytes(contenido)


@pytest.mark.parametrize("estudio", ["44", "46"])
@pytest.mark.parametrize("caso", ["ausente", "alterado", "otra_hora"])
def test_horario_alterado_o_ausente_es_error_antes_de_leer_y_sin_escribir(tmp_path, monkeypatch, estudio, caso):
    """Hallazgo 21 del juez: sin `horario`, run lee el horario congelado con su huella; si falta o no coincide, error
    (SystemExit con mensaje: código 1, la cola lo anota como FALLÓ), sin leer el registro ni escribir ningún informe."""
    reg = _registro(tmp_path / "r", dias=85)
    monkeypatch.chdir(tmp_path)
    _horario_en(tmp_path, caso)
    monkeypatch.setattr(s44, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("leyó el registro")))
    with pytest.raises(SystemExit) as e:
        s44.run(estudio, reg, _out(tmp_path), hoy=HOY, log=NADA)
    assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)
    assert ("falta" if caso == "ausente" else f"esperada {horario_iq.HUELLA_CONGELADA}") in e.value.code
    assert not (tmp_path / "e44").exists() and not (tmp_path / "e46").exists()


@pytest.mark.parametrize("caso", ["ausente", "alterado"])
def test_como_la_cola_con_el_horario_alterado_la_orden_falla(tmp_path, monkeypatch, caso):
    """Por la CLI, como la cola (reloj del 2027-01-19 00:00 UTC, rutas por defecto): la orden sale con error (código 1)
    y no escribe nada; con el archivo real evalúa."""
    monkeypatch.chdir(tmp_path)
    _registro(tmp_path / "results/registro/blitz", dias=85)
    monkeypatch.setattr(s44, "pd", _PdConReloj44(pd.Timestamp("2027-01-19 00:00:00", tz="UTC")))
    _horario_en(tmp_path, caso)
    for orden in ("study44", "study46"):
        with pytest.raises(SystemExit) as e:
            cli.main(["research", orden])
        assert isinstance(e.value.code, str) and not isinstance(e.value, SinEvaluar)
    assert not (tmp_path / "results/estudio44").exists() and not (tmp_path / "results/estudio46").exists()
    _horario_en(tmp_path, "real")
    assert cli.main(["research", "study44"]) == 3 and (tmp_path / "results/estudio44/H44a-ab.json").exists()


def test_un_horario_explicito_no_valido_es_error_antes_de_escribir(tmp_path):
    """Un horario recibido como argumento también se valida ANTES de evaluar: con apertura en domingo UTC no se escribe
    ni siquiera H44a (que no usa el horario)."""
    reg = _registro(tmp_path / "r", dias=85)
    domingo = {**horario_iq.PRUDENTE, "abre": {"dia": 6, "hora": "22:00"}}
    for e in ("44", "46"):
        with pytest.raises(ValueError, match="domingo UTC"):
            s44.run(e, reg, _out(tmp_path), hoy=HOY, horario=domingo, log=NADA)
    assert not (tmp_path / "e44").exists() and not (tmp_path / "e46").exists()


def test_avisos_de_espera_dicen_cuantas_operaciones_lleva():
    """Pre-registro del 44 y del 46: mientras espera «se informa el conteo» (nunca los aciertos). El motivo de muestra
    incompleta cuenta las operaciones con resultado (también empates) con vela anterior al día que falta."""
    reg = {f"{d:%Y-%m-%d}" for d in pd.date_range(s44.INICIO, s44.FIN_BASE, freq="D", inclusive="left")}
    v = list(pd.date_range(s44.INICIO, periods=250, freq="5h")) + [s44.FIN_BASE - pd.Timedelta(minutes=1), s44.FIN_BASE]
    df = pd.DataFrame({"vela": v, "resultado": ["gana"] * 249 + ["empate", None, "pierde"]})
    fin, motivo = s44.fin_de_muestra(df, reg, True)
    assert fin is None and motivo == ("menos de 300 operaciones y el 2027-01-19 aún no está registrado; lleva 250 "
                                      "operaciones con resultado")
    assert s44.fin_de_muestra(df.iloc[:0], set(), True) == (
        None, "menos de 300 operaciones y el 2027-01-19 aún no está registrado; lleva 0 operaciones con resultado")
    assert s44.con_resultado(df, s44.FIN_BASE + pd.Timedelta(days=1)) == 251
    assert s44.con_resultado(df.iloc[:0], s44.FIN_BASE) == 0


@pytest.mark.parametrize("estudio,esperado", [
    ("44", {"H44b": 90, "H44b-ab": 65}),   # 1 por día del 2026-10-26 al 2027-01-23; -ab: 65 días de lunes a viernes
    ("46", {"H46": 90, "H46-ab": 65}),
])
def test_aviso_de_muestra_incompleta_con_el_conteo(tmp_path, estudio, esperado):
    reg = _registro(tmp_path / "r", dias=90, por_dia=3, usuario=1, p057=1)
    msgs = []
    r = s44.run(estudio, reg, _out(tmp_path), hoy=pd.Timestamp("2027-02-10", tz="UTC"), horario=horario_iq.PRUDENTE,
                log=msgs.append)
    assert not set(esperado) & set(r)  # las que esperan no se evalúan (el 44 sí evalúa H44a, H44c y sus -ab)
    for h, n in esperado.items():
        m = [x for x in msgs if f" {h}: muestra incompleta" in x]
        assert len(m) == 1 and (f"(menos de 300 operaciones y el 2027-01-24 aún no está registrado; lleva {n} "
                                "operaciones con resultado). No se evaluó.") in m[0]
        assert "aciert" not in m[0] and "gana" not in m[0] and "%" not in m[0]


@pytest.mark.parametrize("estudio,esperado", [
    ("44", {"H44b": ("2027-03-24", 300), "H44b-ab": ("2027-04-26", 262)}),  # ampliada; -ab llega al tope
    ("46", {"H46": ("2027-04-26", 183), "H46-ab": ("2027-04-26", 131)}),
])
def test_aviso_la_muestra_termina_con_el_conteo(tmp_path, estudio, esperado):
    """183 días registrados y HOY antes del final de la muestra: el aviso dice el último día y cuántas operaciones con
    resultado tiene la muestra (H44b: 170 + 2 × 65 = 300; H44b-ab: 2 × 131 días de lunes a viernes = 262, tope)."""
    reg = _registro(tmp_path / "r")
    msgs = []
    r = s44.run(estudio, reg, _out(tmp_path), hoy=HOY, horario=horario_iq.PRUDENTE, log=msgs.append)
    assert not set(esperado) & set(r)
    for h, (dia, n) in esperado.items():
        assert (f"Estudio {estudio} {h}: la muestra termina el {dia}; no antes (lleva {n} operaciones con resultado). "
                "No se evaluó.") in msgs


# --- revisión de los parches (2026-12-25): «ya se evaluó» va ANTES de la comprobación del horario congelado -----------
@pytest.mark.parametrize("caso", ["ausente", "alterado"])
def test_ya_evaluado_sale_con_0_aunque_el_horario_falte_o_este_alterado(tmp_path, monkeypatch, caso):
    """Con todas las hipótesis ya escritas, run no lee el horario ni el registro y la orden de la cola sale con 0. Si la
    comprobación del horario se adelantara al principio de run, una orden ya cumplida pasaría a error (código 1)."""
    monkeypatch.chdir(tmp_path)
    _horario_en(tmp_path, caso)
    monkeypatch.setattr(s44, "pd", _PdConReloj44(pd.Timestamp("2027-04-30 12:00", tz="UTC")))
    monkeypatch.setattr(s44, "cargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("leyó el registro")))
    for estudio in ("44", "46"):
        for h in s44.grupo(estudio):
            d = s44.destino(h)
            d.parent.mkdir(parents=True, exist_ok=True)
            d.write_text("{}", encoding="utf-8")
        avisos = []
        assert s44.run(estudio, log=avisos.append) == {}
        assert len(avisos) == len(s44.grupo(estudio)) and all("ya se evaluó" in a for a in avisos)
        assert cli.main(["research", f"study{estudio}"]) == 0
    with pytest.raises(SystemExit):  # control: el horario de esta prueba sí falla cuando se comprueba
        horario_iq.cargar_congelado()
