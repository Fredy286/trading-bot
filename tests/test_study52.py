"""Estudio 52: confirmación del blitz de ETH (pre-registro 706b6ab, nota del 2026-12-08). Datos sintéticos.

Las pruebas marcadas «revisión 2026-12-08» fijan lo que el sondeo de mutaciones encontró sin proteger: los detalles que
la nota del 2026-12-08 copió del Estudio 51 (`study20.evaluate`: 1 000 remuestreos, semilla 12345, intervalo BILATERAL
de 97,5 % por semana ISO de la vela, Wilson con z = 1,96, equilibrio 1/1,86, empate = operación reembolsada), el tope
2027-04-27, los filtros de la política, la puerta de fecha antes de leer el registro, la evaluación única, el código de
salida de `tbot research study52`, los días perdidos (`perdidos.txt`, research/dias_perdidos.py) y los avisos de atraso.
Las de la sección «auditoría de mutaciones del 2026-12-08» salen de un sondeo de mutaciones independiente: velas de las
00:00 en el borde de la base y de la ampliación, filas sin resultado fuera del EV, 300 operaciones con empates que no
pasan, H52b sin señales al tope, un aviso por hipótesis, la segunda corrida sin resultado a la vista, la puerta de fecha
como error (código 1) para la cola, lo que dice el informe guardado y filas sin la marca de horario.
"""

import json

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from tradingbot import cli
from tradingbot.research import dias_perdidos
from tradingbot.research import study52 as s52
from tradingbot.research.metrics import wilson as wilson_metrics
from tradingbot.research.sin_evaluar import SinEvaluar

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _registro(tmp, acierto=0.62, por_dia=6, dias=90, seed=0, saltar=None, sin_iq=None, empates=0, resultado=None,
              sin_resultado=0, desde_medianoche=False):
    """Registro sintético de `blitz_eth`: `por_dia` señales con resultado (las `empates` últimas empatan; `resultado`
    fija las demás, si no van al azar con `acierto`), `sin_resultado` señales aún sin resultado y una fila de otro
    modelo. Con `desde_medianoche` la primera vela de cada día es la de las 00:00."""
    rng = np.random.default_rng(seed)
    tmp.mkdir(parents=True, exist_ok=True)
    for d in pd.date_range(s52.INICIO, s52.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
        if saltar is not None and d == saltar:
            continue
        filas = []
        for j in range(por_dia + sin_resultado):
            v = d + pd.Timedelta(minutes=7 * (j + (0 if desde_medianoche else 1)))
            if j >= por_dia:
                r = None
            elif j >= por_dia - empates:
                r = "empate"
            elif resultado is not None:
                r = resultado
            else:
                r = "gana" if rng.uniform() < acierto else "pierde"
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
    assert a["dias_perdidos"] == [] and b["dias_perdidos"] == []  # sin `perdidos.txt` (revisión 2026-12-08)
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


# --- revisión 2026-12-08 (datos 100 % sintéticos) ---------------------------------------------------------------------

def _df52(w, l, e=0, semanas=13, seed=1):
    """`w` ganadas, `l` perdidas y `e` empates en orden barajado, repartidos en `semanas` semanas (para `evaluar`)."""
    n = w + l + e
    t0 = s52.INICIO + pd.Timedelta(minutes=7)
    paso = pd.Timedelta(days=7 * semanas) / n
    res = np.array(["gana"] * w + ["pierde"] * l + ["empate"] * e, dtype=object)
    np.random.default_rng(seed).shuffle(res)
    return pd.DataFrame({"vela": [t0 + i * paso for i in range(n)], "lado": "CALL", "p": 0.58, "ev86": 0.03,
                         "p057": True, "horario_usuario": False, "resultado": res, "resultado_iq": res.copy(),
                         "modelo": s52.MODELO})


def _pnl(resultados):
    """Ganancia por operación del pre-registro: +0,86 si gana, −1 si pierde y 0 si empata (se reembolsa)."""
    return np.array([0.86 if r == "gana" else (-1.0 if r == "pierde" else 0.0) for r in resultados])


def _semana_iso(t):
    iso = pd.DatetimeIndex(t).isocalendar()
    return (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()


def _medias_remuestreadas(pnl, semanas, n_boot=1000, seed=12345):
    """Réplica independiente: medias de `n_boot` remuestreos con reemplazo de semanas completas."""
    codes, uniq = pd.factorize(semanas)
    sums = np.bincount(codes, weights=pnl, minlength=len(uniq))
    cnts = np.bincount(codes, minlength=len(uniq)).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(uniq), size=(n_boot, len(uniq)))
    return sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)


def _perdidos(carpeta, *dias):
    """`perdidos.txt` como lo escribe el registro diario: cabecera de comentarios y una línea por día perdido."""
    lineas = ["# Días del registro que nunca llegaron (regla mecánica, docs/10, «días perdidos»).",
              "# Los anota solo el registro diario; no editar a mano."]
    lineas += [d + "  # sin archivo 14 días después de terminar; declarado por el registro diario" for d in dias]
    (carpeta / "perdidos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _k_tal_que(n, cond):
    return next(k for k in range(n, -1, -1) if cond(k))


def test_pinned_constants_from_the_preregistration_and_the_note():
    """Valores del pre-registro y de la nota del 2026-12-08 (copiados del Estudio 51): cambiarlos rompe esta prueba
    aunque las demás usen otros `n_boot`."""
    assert s52.N_BOOT == 1000 and s52.SEMILLA == 12345 and s52.ALFA == 0.025 and s52.MIN_OPS == 300
    assert s52.MARGEN == 0.02 and s52.PAGO == 0.86 and s52.EQ == pytest.approx(1 / 1.86, abs=1e-12)
    assert s52.MODELO == "ETHUSDT-blitz3-compuesto-5d7319" and s52.RESULTADOS == ("gana", "pierde", "empate")
    assert s52.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s52.FIN_BASE == pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: velas hasta el 2027-01-18
    assert s52.FIN_MAX == pd.Timestamp("2027-04-27", tz="UTC")  # exclusivo: ampliación como mucho hasta el 2027-04-26


def test_run_with_defaults_matches_independent_replica(tmp_path):
    """run() sin `n_boot` = réplica independiente del criterio 5, leyendo el registro sin `cargar`: ganancia +0,86 /
    −1 / 0 (empate), semanas ISO completas de la vela (la del lunes 00:00 es de la semana nueva; del 28-dic al 3-ene es
    la 2026-W53), 1 000 remuestreos, semilla 12345 y cuantiles 1,25 % y 98,75 %. La vela del 2026-10-26 00:00 entra."""
    reg = _registro(tmp_path / "r", acierto=0.56, por_dia=9, dias=85, seed=5, empates=1, desde_medianoche=True)
    a = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-19", tz="UTC"), log=lambda *_: None)["H52a"]
    filas = [json.loads(ln) for f in sorted(reg.glob("*.jsonl")) for ln in f.read_text().splitlines()]
    filas = sorted((pd.Timestamp(x["vela"]), x["resultado"]) for x in filas if x["modelo"] == s52.MODELO)
    tt = pd.DatetimeIndex([t for t, _ in filas])
    pnl = _pnl([r for _, r in filas])
    assert tt[0] == s52.INICIO and ((tt.dayofweek == 0) & (tt.hour == 0) & (tt.minute == 0)).sum() == 13
    bs = _medias_remuestreadas(pnl, _semana_iso(tt))
    lo, hi = np.quantile(bs, [0.0125, 0.9875])
    assert a["operaciones"] == len(pnl) == 85 * 9 and a["sin_empate"] == 85 * 8
    assert a["ev"] == pytest.approx(pnl.mean(), abs=1e-12)
    assert a["ev_ic97_5"][0] == pytest.approx(lo, abs=1e-12) and a["ev_ic97_5"][1] == pytest.approx(hi, abs=1e-12)
    assert a["semanas"] == len(set(_semana_iso(tt))) == 13
    # primero: con estos datos la semana de «vela − 1 min» daría otro intervalo (la vela del lunes 00:00 importa)
    otro = np.quantile(_medias_remuestreadas(pnl, _semana_iso(tt - pd.Timedelta(minutes=1))), 0.0125)
    assert abs(otro - lo) > 1e-6


def test_ev_frontier_between_quantiles_fails_with_defaults():
    """225 ganadas, 155 perdidas y 20 empates en 13 semanas ISO: con 1 000 remuestreos y semilla 12345, cuantil 1,25 %
    < 0 < cuantil 2,5 %. Con los valores por defecto el criterio 5 (bilateral 97,5 %, nota del 2026-12-06) NO pasa; con
    el cuantil 2,5 % pasaría (registro de errores 63)."""
    df = _df52(225, 155, 20, semanas=13, seed=1)
    tt = pd.DatetimeIndex(df["vela"])
    bs = _medias_remuestreadas(_pnl(df["resultado"]), _semana_iso(tt))
    q125, q25 = np.quantile(bs, [0.0125, 0.025])
    assert len(set(_semana_iso(tt))) == 13 and q125 < 0 < q25  # primero: la frontera existe con estos datos
    rep = s52.evaluar(df)
    assert rep["criterios"]["ev_ic_mayor_0"] is False
    assert rep["ev_ic97_5"][0] == pytest.approx(q125, abs=1e-12)


def test_ev_interval_that_touches_zero_does_not_pass():
    """«Por encima de 0» es estricto: 11 semanas solo con empates (ganancia 0) y una con 10 ganadas. En ~35 % de los
    remuestreos no sale la semana ganadora y la media es 0 exacta: el límite inferior es 0 y el criterio no pasa."""
    velas = [s52.INICIO + pd.Timedelta(days=7 * s, hours=h + 1) for s in range(12) for h in range(10)]
    res = np.array(["empate"] * 110 + ["gana"] * 10, dtype=object)
    df = pd.DataFrame({"vela": velas, "lado": "CALL", "p": 0.58, "ev86": 0.03, "p057": True, "horario_usuario": False,
                       "resultado": res, "resultado_iq": res, "modelo": s52.MODELO})
    rep = s52.evaluar(df)
    assert rep["ev"] > 0 and rep["ev_ic97_5"][0] == 0.0
    assert rep["criterios"]["ev_ic_mayor_0"] is False


def test_binomial_and_wilson_frontiers_use_exact_equilibrium_and_z_1_96():
    """Criterios 2–4 frente al equilibrio exacto 1/1,86 = 0,5376344 y Wilson con z = 1,96 (`metrics.wilson`, el del
    Estudio 51 que la nota del 2026-12-08 copia):
    - binomial: 199 de 336 dan p = 0,025059 (no pasa); frente a 0,5376 redondeado darían 0,024985 y pasarían;
    - Wilson 3 y 4 bolsas: 185 de 312 dan límite 0,537624, entre 0,5376 (pasaría) y 0,5376344 (no pasa);
    - z: 2 809 de 5 095 dan 0,5376343 con z = 1,96 (no pasa) y 0,5376346 con z = 1,959964 (pasaría)."""
    assert binomtest(199, 336, 0.5376, alternative="greater").pvalue < 0.025  # primero: la frontera existe
    rep = s52.evaluar(_df52(199, 137), n_boot=200)
    assert rep["p_binomial"] == pytest.approx(0.025059, abs=1e-6)
    assert rep["criterios"]["binomial_p_menor_0025"] is False
    assert 0.5376 < wilson_metrics(185, 312)[0] <= s52.EQ
    rep = s52.evaluar(_df52(185, 127), n_boot=200)
    assert rep["criterios"]["wilson_3_bolsas"] is False and rep["criterios"]["wilson_4_bolsas"] is False
    lo_196, lo_z = wilson_metrics(2809, 5095, z=1.96)[0], wilson_metrics(2809, 5095, z=1.959964)[0]
    assert lo_196 <= s52.EQ < lo_z
    rep = s52.evaluar(_df52(2809, 2286), n_boot=200)
    assert rep["wilson95"][0] == pytest.approx(lo_196, abs=1e-15)
    assert rep["criterios"]["wilson_3_bolsas"] is False and rep["criterios"]["wilson_4_bolsas"] is False


def test_alpha_one_sided_binomial_and_min_300_counting_ties():
    """α = 0,025 con binomial unilateral («mayor que») sobre las que no empatan; el mínimo de 300 cuenta los empates."""
    n = 300
    p1 = lambda k: binomtest(k, n, s52.EQ, alternative="greater").pvalue  # noqa: E731
    p2 = lambda k: binomtest(k, n, s52.EQ, alternative="two-sided").pvalue  # noqa: E731
    # p unilateral entre 0,025 y 0,05: NO pasa (α = 0,025, no 0,05)
    k = _k_tal_que(n, lambda k: 0.025 < p1(k) < 0.05)
    assert s52.evaluar(_df52(k, n - k), n_boot=200)["criterios"]["binomial_p_menor_0025"] is False
    # p unilateral < 0,025 pero bilateral (o el doble) ≥ 0,025: SÍ pasa
    k = _k_tal_que(n, lambda k: p1(k) < 0.025 <= min(p2(k), 2 * p1(k)))
    assert s52.evaluar(_df52(k, n - k), n_boot=200)["criterios"]["binomial_p_menor_0025"] is True
    # 290 que no empatan + 10 empates = 300 operaciones: cumple el mínimo; con 9 empates, 299: no
    rep = s52.evaluar(_df52(170, 120, 10), n_boot=200)
    assert rep["operaciones"] == 300 and rep["sin_empate"] == 290 and rep["criterios"]["min_300"] is True
    rep = s52.evaluar(_df52(170, 120, 9), n_boot=200)
    assert rep["operaciones"] == 299 and rep["criterios"]["min_300"] is False


def test_ties_are_refunded_operations_outside_the_hit_rate():
    """Empate reembolsado (nota del 2026-12-08, como el 51): cuenta como operación, queda fuera del acierto, de la
    binomial y de Wilson (que usan las que no empatan) y gana 0 en el EV."""
    rep = s52.evaluar(_df52(60, 30, 10), n_boot=200)
    assert rep["operaciones"] == 100 and rep["sin_empate"] == 90 and rep["aciertos"] == 60
    assert rep["acierto"] == pytest.approx(60 / 90)
    assert rep["wilson95"] == pytest.approx(list(wilson_metrics(60, 90)))
    assert rep["p_binomial"] == pytest.approx(binomtest(60, 90, 1 / 1.86, alternative="greater").pvalue)
    assert rep["ev"] == pytest.approx((60 * 0.86 - 30) / 100)
    assert rep["ganancia_total"] == pytest.approx(60 * 0.86 - 30)


def test_four_exchange_wilson_uses_resultado_iq_only_where_present():
    """Criterio 4: Wilson con `resultado_iq` (compuesto de 4 bolsas, pesos del Estudio 47) solo en las señales que lo
    tienen; las de días sin Gate quedan fuera y se informan (`sin_resultado_iq`, `dias_sin_gate`)."""
    df = _df52(400, 100)  # 80 % con 3 bolsas
    iq = np.where(np.arange(500) % 2 == 0, "gana", "pierde").astype(object)  # 50 % con 4 bolsas
    dia = df["vela"].iloc[10].normalize()
    sin_gate = (pd.DatetimeIndex(df["vela"]).normalize() == dia)
    iq[sin_gate] = None
    df["resultado_iq"] = iq
    rep = s52.evaluar(df, n_boot=200)
    m = int((~sin_gate).sum())
    assert rep["criterios"]["wilson_3_bolsas"] is True and rep["criterios"]["wilson_4_bolsas"] is False
    assert rep["cuatro_bolsas"]["operaciones"] == m and rep["sin_resultado_iq"] == 500 - m > 0
    assert rep["informativo"]["dias_sin_gate"] == [dia.strftime("%Y-%m-%d")]


def test_cargar_filters_start_model_margin_and_duplicates(tmp_path):
    """Política: vela ≥ 2026-10-26 00:00 (esa vela se decide a las 00:00:50, ya con datos nuevos), modelo congelado,
    `ev86` ≥ 0,02 y una sola señal por vela (la primera)."""
    base = {"lado": "CALL", "p": 0.58, "p057": True, "horario_usuario": False, "resultado": "gana",
            "resultado_iq": "gana", "modelo": s52.MODELO}
    filas = [
        {**base, "vela": "2026-10-25T23:59:00+00:00", "ev86": 0.05},  # antes del inicio
        {**base, "vela": "2026-10-26T00:00:00+00:00", "ev86": 0.03},  # la primera vela del estudio: entra
        {**base, "vela": "2026-10-26T00:01:00+00:00", "ev86": 0.0199},  # margen < 0,02
        {**base, "vela": "2026-10-26T00:02:00+00:00", "ev86": 0.02},  # margen justo: entra
        {**base, "vela": "2026-10-26T00:03:00+00:00", "ev86": 0.05, "modelo": "otro"},  # otro modelo
        {**base, "vela": "2026-10-26T00:04:00+00:00", "ev86": 0.03, "resultado": "pierde"},  # duplicada: cuenta esta
        {**base, "vela": "2026-10-26T00:04:00+00:00", "ev86": 0.03, "resultado": "gana"},
        {**base, "vela": "2026-10-26T00:05:00+00:00", "ev86": 0.02 - 1e-12},  # 0,02 en coma flotante: entra
    ]
    (tmp_path / "2026-10-26.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    df = s52.cargar(tmp_path)
    assert [v.strftime("%H:%M") for v in df["vela"]] == ["00:00", "00:02", "00:04", "00:05"]
    assert list(df["resultado"]) == ["gana", "gana", "pierde", "gana"]


def test_h52b_uses_the_p057_flag_not_the_rounded_p():
    """H52b = señales con `p057` (p de la dirección ≥ 0,57 SIN redondear, nota del 2026-12-08). El registro guarda `p`
    redondeado a 4 decimales: p = 0,57 con `p057` falso (p real 0,56996) no entra."""
    df = _df52(3, 0)
    df["p"] = [0.57, 0.57, 0.58]
    df["p057"] = [False, True, True]
    assert list(s52.filtrar(df, "H52b")["vela"]) == list(df["vela"].iloc[1:])
    assert len(s52.filtrar(df, "H52a")) == 3


def test_cap_excludes_april_27(tmp_path):
    """La ampliación llega como mucho al 2027-04-26 (FIN_MAX = 2027-04-27, exclusivo): la operación 300.ª del 2027-04-27
    ya no entra y queda «SIN DATOS SUFICIENTES»."""
    reg = tmp_path / "r"
    reg.mkdir()
    dias = pd.date_range(s52.INICIO, pd.Timestamp("2027-04-27", tz="UTC"), freq="D")
    for i, d in enumerate(dias):
        n = 1 if d == dias[-1] else (2 if i < 116 else 1)  # 116·2 + 67·1 = 299 hasta el 04-26; la 300.ª el 04-27
        filas = [{"vela": (d + pd.Timedelta(minutes=7 * (j + 1))).isoformat(), "lado": "CALL", "p": 0.58,
                  "ev86": 0.03, "p057": True, "horario_usuario": False, "resultado": "gana", "resultado_iq": "gana",
                  "modelo": s52.MODELO} for j in range(n)]
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    a = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-01", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["muestra"] == "tope" and a["operaciones"] == 299 and a["velas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert a["veredicto"] == "SIN DATOS SUFICIENTES"


def test_exactly_300_in_the_base_close_the_sample_on_2027_01_18():
    """Con 300 operaciones justas antes del 2027-01-19 la muestra es la base («≥ 300»); con 299 y todo registrado se
    amplía hasta el tope."""
    df = pd.DataFrame({"vela": [s52.INICIO + pd.Timedelta(hours=6 * (i + 1)) for i in range(300)],
                       "resultado": "empate"})
    todos = {f"{d:%Y-%m-%d}" for d in pd.date_range(s52.INICIO, s52.FIN_MAX, freq="D", inclusive="left")}
    assert s52.fin_de_muestra(df, todos) == (s52.FIN_BASE, "base")
    assert s52.fin_de_muestra(df.iloc[1:], todos) == (s52.FIN_MAX, "tope")


def test_unresolved_rows_are_reported_not_counted(tmp_path):
    """3 con resultado + 1 sin resultado por día: en la base hay 255 operaciones (< 300) aunque haya 340 filas. Las
    filas sin resultado no fijan el final de la muestra ni son operaciones; se informan en `sin_resultado`."""
    reg = _registro(tmp_path / "r", por_dia=3, sin_resultado=1, dias=110)
    df = s52.cargar(reg)
    fin, motivo = s52.fin_de_muestra(df, s52.dias_registrados(reg))
    assert motivo == "ampliada" and fin == pd.Timestamp("2027-02-03", tz="UTC")
    rep = s52.evaluar(df[df["vela"] < fin], n_boot=200)
    assert rep["operaciones"] == 300 and rep["sin_resultado"] == 100


@pytest.mark.parametrize("por_dia,dias", [(6, 120), (3, 110), (1, 200), (3, 95), (4, 80)])
def test_sample_end_does_not_depend_on_outcomes(tmp_path, por_dia, dias):
    """El final de la muestra solo CUENTA operaciones (gana, pierde o empate): es el mismo sea cual sea el resultado."""
    fines = {}
    for res in ("gana", "pierde", "empate", None):
        reg = _registro(tmp_path / str(res), por_dia=por_dia, dias=dias, resultado=res)
        fines[res] = s52.fin_de_muestra(s52.cargar(reg), s52.dias_registrados(reg))
    assert fines["gana"] == fines["pierde"] == fines["empate"] == fines[None], fines


def test_exactly_300_operations_that_fail_get_no_confirma(tmp_path):
    """300 operaciones justas (mínimo cumplido) que no pasan los demás criterios: «NO CONFIRMA», no «SIN DATOS
    SUFICIENTES»."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, resultado="pierde")
    a = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["operaciones"] == 300 and a["criterios"]["min_300"] is True and a["veredicto"] == "NO CONFIRMA"


def test_weeks_are_iso_weeks_of_the_candle():
    """Semanas ISO de la vela (%G-%V): del lunes 28-dic-2026 al domingo 3-ene-2027 es una sola semana (2026-W53); el
    lunes 4 empieza otra."""
    velas = pd.to_datetime(["2026-12-28 10:00", "2026-12-31 23:59", "2027-01-01 00:00", "2027-01-03 23:59",
                            "2027-01-04 00:00"], utc=True)
    df = _df52(3, 2)
    df["vela"] = velas
    assert s52.evaluar(df, n_boot=200)["semanas"] == 2


def test_informative_block_user_hours_call_put_and_days_without_gate():
    """Informativo de la nota del 2026-12-08: horario del usuario, CALL y PUT por separado (empate incluido como
    operación) y días sin Gate; no entra en los criterios."""
    df = _df52(4, 3, 1, seed=1)
    df["resultado"] = ["gana", "pierde", "gana", "empate", "pierde", "gana", "pierde", "gana"]
    df["lado"] = ["CALL"] * 5 + ["PUT"] * 3
    df["horario_usuario"] = [True, True, False, True, False, False, False, False]
    iq = df["resultado"].to_numpy(dtype=object).copy()
    iq[[2, 5]] = None
    df["resultado_iq"] = iq
    info = s52.evaluar(df, n_boot=200)["informativo"]
    assert (info["horario_usuario"]["operaciones"], info["horario_usuario"]["sin_empate"],
            info["horario_usuario"]["aciertos"]) == (3, 2, 1)
    assert (info["call"]["operaciones"], info["call"]["sin_empate"], info["call"]["aciertos"]) == (5, 4, 2)
    assert (info["put"]["operaciones"], info["put"]["sin_empate"], info["put"]["aciertos"]) == (3, 3, 2)
    assert info["dias_sin_gate"] == sorted(df["vela"].iloc[[2, 5]].dt.strftime("%Y-%m-%d"))


def test_date_gate_runs_before_any_registry_access(tmp_path, monkeypatch):
    """Sellado hasta el 2027-01-19: la puerta de fecha va antes de leer el registro (ni `cargar` ni días)."""
    def nada(*a, **k):
        raise AssertionError("se tocó el registro antes de la fecha")

    for fn in ("cargar", "filtrar", "dias_registrados", "dias_faltantes", "fin_de_muestra", "evaluar", "presentes",
               "perdidos_en"):
        monkeypatch.setattr(s52, fn, nada)
    with pytest.raises(SystemExit, match="no antes"):
        s52.run("ambas", tmp_path / "r", tmp_path / "out", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"))
    assert not (tmp_path / "out").exists()


def test_date_gate_opens_exactly_on_2027_01_19_utc(tmp_path):
    msgs = []
    assert s52.run("ambas", tmp_path / "vacio", tmp_path / "out", hoy=pd.Timestamp("2027-01-19", tz="UTC"),
                   log=msgs.append) == {}
    assert len(msgs) == 2 and all("No se evaluó" in m for m in msgs)  # pasó la puerta; sin días registrados


def test_second_run_neither_evaluates_nor_rewrites(tmp_path, monkeypatch):
    """Evaluación única: con los dos resultados guardados, otra corrida no calcula nada ni los reescribe; con uno solo,
    evalúa únicamente la otra hipótesis y deja el guardado tal cual."""
    reg = _registro(tmp_path / "r", por_dia=9, dias=183)
    out = tmp_path / "out"
    out.mkdir()
    (out / "H52a.json").write_text("{}", encoding="utf-8")  # H52a ya evaluada antes
    msgs = []
    res = s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-04-28", tz="UTC"), n_boot=200, log=msgs.append)
    assert set(res) == {"H52b"} and (out / "H52a.json").read_text(encoding="utf-8") == "{}"
    assert msgs[0].startswith("Estudio 52 H52a: ya se evaluó")
    antes = {f.name: f.read_text() for f in out.iterdir()}

    def nada(*a, **k):
        raise AssertionError("segunda mirada")

    for fn in ("evaluar", "fin_de_muestra", "dias_faltantes", "filtrar"):
        monkeypatch.setattr(s52, fn, nada)
    msgs = []
    assert s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-05-01", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 2 and all("ya se evaluó" in m for m in msgs)
    assert {f.name: f.read_text() for f in out.iterdir()} == antes


def test_cli_exit_code_3_until_every_requested_result_exists(tmp_path, monkeypatch):
    """`tbot research study52`: 0 solo cuando existen los resultados pedidos (evaluados ahora o antes); 3 mientras falte
    alguno («ambas» exige los dos), para que la cola de GitHub repita la orden."""
    llamadas = []
    monkeypatch.setattr(s52, "SALIDA", tmp_path)
    monkeypatch.setattr(s52, "run", lambda h: llamadas.append(h) or {})
    assert cli.main(["research", "study52"]) == cli.NADA_EVALUADO == 3
    for hecha, otra in (("H52a", "H52b"), ("H52b", "H52a")):
        for f in tmp_path.glob("*.json"):
            f.unlink()
        (tmp_path / f"{hecha}.json").write_text("{}", encoding="utf-8")
        assert cli.main(["research", "study52"]) == 3  # «ambas» con una sola hecha: parcial, sigue pendiente
        assert cli.main(["research", "study52", "--hipotesis", hecha]) == 0
        assert cli.main(["research", "study52", "--hipotesis", otra]) == 3
    (tmp_path / "H52a.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study52"]) == 0
    assert llamadas == ["ambas", "ambas", "H52a", "H52b", "ambas", "H52b", "H52a", "ambas"]


def test_lost_day_counts_as_registered_and_is_reported(tmp_path):
    """Un día sin archivo bloquea la evaluación única con el aviso común; declarado perdido en `perdidos.txt` (nota del
    2026-12-08) cuenta como registrado y sin señales, y el informe lo lista en «dias_perdidos»."""
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp("2026-12-01", tz="UTC"))
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=msgs.append) == {}
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 52 H52a", ["2026-12-01"], HOY)]
    _perdidos(reg, "2026-12-01")
    assert "2026-12-01" in s52.dias_registrados(reg)
    a = s52.run("H52a", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=lambda *_: None)["H52a"]
    assert a["muestra"] == "base" and a["operaciones"] == 84 * 6 and a["dias_perdidos"] == ["2026-12-01"]
    guardado = json.loads((tmp_path / "out" / "H52a.json").read_text(encoding="utf-8"))
    assert guardado["dias_perdidos"] == ["2026-12-01"]


def test_lost_day_in_the_extension_counts_as_a_day_without_signals(tmp_path):
    """Ampliación con 3 operaciones por día. Sin declarar el 2027-01-25, se detiene en ese día y el aviso dice su
    atraso; declarado perdido, la ampliación lo cruza sin señales y la 300.ª operación cae el 2027-02-03, no el
    2027-02-02."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, saltar=pd.Timestamp("2027-01-25", tz="UTC"))
    hoy = pd.Timestamp("2027-02-10", tz="UTC")
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "out", hoy=hoy, n_boot=200, log=msgs.append) == {}
    assert msgs == ["::error::Estudio 52 H52a: muestra incompleta (menos de 300 operaciones y el 2027-01-25 aún no "
                    "está registrado). No se evaluó. El 2027-01-25 ya terminó y lleva 15 días de atraso. Si la fuente "
                    "nunca lo publica, a los 14 días se declara perdido en perdidos.txt de esa carpeta (docs/10, "
                    "«días perdidos»)."]
    _perdidos(reg, "2027-01-25")
    a = s52.run("H52a", reg, tmp_path / "out", hoy=hoy, n_boot=200, log=lambda *_: None)["H52a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["velas_periodo"] == ["2026-10-26", "2027-02-03"] and a["dias_perdidos"] == ["2027-01-25"]


_INCOMPLETA = ("Estudio 52 H52a: muestra incompleta (menos de 300 operaciones y el 2027-01-29 aún no está "
               "registrado). No se evaluó.")
_PISTA = (" Si la fuente nunca lo publica, a los 14 días se declara perdido en perdidos.txt de esa carpeta (docs/10, "
          "«días perdidos»).")


@pytest.mark.parametrize("hoy,esperado", [
    ("2027-01-29 12:00", _INCOMPLETA),  # el 2027-01-29 aún no termina: el aviso no habla de atraso
    ("2027-01-30 00:00", _INCOMPLETA + " El 2027-01-29 ya terminó y lleva 0 días de atraso."),
    ("2027-02-02 23:59:59", _INCOMPLETA + " El 2027-01-29 ya terminó y lleva 3 días de atraso."),  # 3: sin «::error::»
    ("2027-02-03 00:00", "::error::" + _INCOMPLETA + " El 2027-01-29 ya terminó y lleva 4 días de atraso." + _PISTA),
])
def test_incomplete_sample_notice_reports_the_delay_of_the_missing_day(tmp_path, hoy, esperado):
    """3 operaciones por día hasta el 2027-01-28: 285 < 300 y el 2027-01-29, primer día sin archivo desde el 2027-01-19,
    detiene la ampliación. El aviso conserva «…: muestra incompleta (motivo). No se evaluó.» y, si ese día ya terminó,
    añade su atraso; con más de 3 días lleva «::error::» delante y la pista de `perdidos.txt`."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=95)
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp(hoy, tz="UTC"), n_boot=200, log=msgs.append) == {}
    assert msgs == [esperado]
    assert not (tmp_path / "out").exists()


def test_incomplete_notice_names_the_day_that_stops_the_extension(tmp_path):
    """El día del aviso es el que detiene la ampliación (el primero sin registrar desde el 2027-01-19), no un hueco
    anterior de la base ni un día ya declarado perdido: con el 2026-12-01 y el 2027-01-25 sin archivo y el 2027-01-20
    perdido, el aviso habla del 2027-01-25."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, saltar=pd.Timestamp("2027-01-25", tz="UTC"))
    (reg / "2026-12-01.jsonl").unlink()
    (reg / "2027-01-20.jsonl").unlink()
    _perdidos(reg, "2027-01-20")
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                   log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith(
        "::error::Estudio 52 H52a: muestra incompleta (menos de 300 operaciones y el 2027-01-25 aún no está "
        "registrado). No se evaluó. El 2027-01-25 ya terminó y lleva 15 días de atraso. Si la fuente"), msgs
    assert "2026-12-01" not in msgs[0]


@pytest.mark.parametrize("dia,atraso", [("2026-10-26", 85), ("2026-12-01", 49), ("2027-01-15", 4), ("2027-01-16", 3),
                                        ("2027-01-18", 1)])
def test_missing_first_middle_or_last_day_blocks_with_the_shared_notice(tmp_path, dia, atraso):
    """Falta el archivo del primer día, de uno intermedio o del último de la base: no se evalúa (ítem 54) y el mensaje
    es el aviso común de research/dias_perdidos.py, con el atraso del día más viejo; «::error::» solo con más de 3
    días (con 3 todavía no, con 4 sí)."""
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp(dia, tz="UTC"))
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=msgs.append) == {}
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 52 H52a", [dia], HOY)]
    assert ("faltan 1 días en el registro (" + dia + ")") in msgs[0]
    assert ("lleva " + str(atraso) + " días de atraso") in msgs[0]
    assert msgs[0].startswith("::error::") == (atraso > 3)
    assert not (tmp_path / "out").exists()


def test_registry_ending_on_2027_01_18_is_evaluated_on_2027_01_19(tmp_path):
    """La base termina el 2027-01-18: con archivos hasta ese día justo, H52a se evalúa el 2027-01-19 a las 00:00 UTC
    (no se exige el archivo del 2027-01-19). H52b (1 por día) necesita ampliar y ese día aún no termina: aviso sin
    atraso."""
    reg = _registro(tmp_path / "r", dias=85)
    msgs = []
    res = s52.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-19", tz="UTC"), n_boot=200,
                  log=msgs.append)
    assert set(res) == {"H52a"}
    a = res["H52a"]
    assert a["muestra"] == "base" and a["operaciones"] == 85 * 6 and a["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    assert msgs[1] == ("Estudio 52 H52b: muestra incompleta (menos de 300 operaciones y el 2027-01-19 aún no está "
                       "registrado). No se evaluó.")


def test_candle_at_00_00_after_the_sample_end_is_left_out(tmp_path):
    """La muestra es [2026-10-26 00:00, fin): la vela de las 00:00 del día siguiente al último de la muestra está en el
    archivo de ese día y NO entra, ni en la base (2027-01-19 00:00) ni en la ampliada (2027-02-03 00:00)."""
    reg = _registro(tmp_path / "r", dias=86, desde_medianoche=True)  # archivos del 2026-10-26 al 2027-01-19
    primera = json.loads((reg / "2027-01-19.jsonl").read_text().splitlines()[0])
    assert primera["vela"] == "2027-01-19T00:00:00+00:00" and primera["modelo"] == s52.MODELO  # primero: existe
    a = s52.run("H52a", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=lambda *_: None)["H52a"]
    assert a["muestra"] == "base" and a["operaciones"] == 85 * 6 and a["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    reg = _registro(tmp_path / "r2", por_dia=3, dias=101, desde_medianoche=True)  # archivos hasta el 2027-02-03
    primera = json.loads((reg / "2027-02-03.jsonl").read_text().splitlines()[0])
    assert primera["vela"] == "2027-02-03T00:00:00+00:00" and primera["resultado"] is not None
    a = s52.run("H52a", reg, tmp_path / "out2", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["velas_periodo"] == ["2026-10-26", "2027-02-02"]


def test_extended_sample_is_evaluated_from_00_00_of_the_next_day(tmp_path):
    """Muestra ampliada hasta el 2027-02-02: un segundo antes del 2027-02-03 00:00 UTC todavía «no antes»; a las 00:00
    se evalúa."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110)
    msgs = []
    assert s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-02 23:59:59", tz="UTC"), n_boot=200,
                   log=msgs.append) == {}
    assert msgs == ["Estudio 52 H52a: la muestra termina el 2027-02-02; no antes. No se evaluó."]
    a = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-03", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["muestra"] == "ampliada" and a["velas_periodo"][1] == "2027-02-02"


# --- auditoría de mutaciones del 2026-12-08 (sondeo independiente; datos 100 % sintéticos) ----------------------------

def _registro_velas(tmp, velas, hasta):
    """Registro como el real: el archivo del día D guarda las velas de D, también la de las 00:00 (se decide a las
    00:00:50 de D). Una operación «gana» por cada vela de `velas`; un archivo por día (vacío si no hay velas) del
    2026-10-26 a `hasta`, incluido."""
    tmp.mkdir(parents=True)
    por_dia = {}
    for v in velas:
        por_dia.setdefault(f"{v:%Y-%m-%d}", []).append(
            {"vela": v.isoformat(), "lado": "CALL", "p": 0.58, "ev86": 0.03, "p057": True, "horario_usuario": False,
             "resultado": "gana", "resultado_iq": "gana", "modelo": s52.MODELO})
    for d in pd.date_range(s52.INICIO, pd.Timestamp(hasta, tz="UTC"), freq="D"):
        filas = por_dia.get(f"{d:%Y-%m-%d}", [])
        (tmp / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return tmp


def test_candles_at_00_00_count_on_their_own_day_at_both_edges(tmp_path):
    """Para fijar el final de la muestra también se cuenta [2026-10-26 00:00, fin): velas «hasta el 2027-01-18» y
    ampliación por días enteros. (a) 299 velas en la base + la del 2027-01-19 00:00: la base NO llega a 300 y la
    ampliación termina el 2027-01-19. (b) 297 en la base + las de las 00:00 del 19, 20, 22 y 23 de enero: la 300.ª es la
    del 2027-01-22 00:00, así que la muestra llega hasta el 2027-01-22 entero y la vela del 23 queda fuera."""
    base = [s52.INICIO + pd.Timedelta(hours=6 * (i + 1)) for i in range(299)]  # la última, el 2027-01-08
    medianoche = [s52.FIN_BASE + pd.Timedelta(days=k) for k in range(5)]  # 00:00 del 19, 20, 21, 22 y 23 de enero
    reg = _registro_velas(tmp_path / "a", base + medianoche[:1], hasta="2027-01-19")
    assert s52.fin_de_muestra(s52.cargar(reg), s52.dias_registrados(reg)) == (
        pd.Timestamp("2027-01-20", tz="UTC"), "ampliada")
    a = s52.run("H52a", reg, tmp_path / "out_a", hoy=pd.Timestamp("2027-01-20 10:00", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300 and a["velas_periodo"] == ["2026-10-26", "2027-01-19"]
    reg = _registro_velas(tmp_path / "b", base[:297] + [medianoche[k] for k in (0, 1, 3, 4)], hasta="2027-01-23")
    a = s52.run("H52a", reg, tmp_path / "out_b", hoy=pd.Timestamp("2027-01-23 10:00", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300 and a["velas_periodo"] == ["2026-10-26", "2027-01-22"]


def test_rows_without_result_stay_out_of_the_ev_its_interval_and_the_gate_count():
    """Filas sin resultado de 3 bolsas (todavía sin calificar): no son operaciones y no entran en el EV, en su intervalo
    por semanas, en `sin_resultado_iq` ni en `dias_sin_gate`; solo se cuentan en `sin_resultado` (docstring de
    `evaluar`: «Solo cuentan filas con resultado de 3 bolsas»)."""
    con = _df52(60, 30, 10)
    sin = con.iloc[:20].copy()
    sin["vela"] = sin["vela"] + pd.Timedelta(minutes=1)
    sin["resultado"] = None
    sin["resultado_iq"] = None
    rep = s52.evaluar(pd.concat([con, sin], ignore_index=True), n_boot=200)
    assert rep["operaciones"] == 100 and rep["sin_resultado"] == 20
    assert rep["sin_resultado_iq"] == 0 and rep["informativo"]["dias_sin_gate"] == []
    pnl = _pnl(con["resultado"])
    assert rep["ev"] == pytest.approx(pnl.mean(), abs=1e-12)
    lo, hi = np.quantile(_medias_remuestreadas(pnl, _semana_iso(con["vela"]), n_boot=200), [0.0125, 0.9875])
    assert rep["ev_ic97_5"][0] == pytest.approx(lo, abs=1e-12) and rep["ev_ic97_5"][1] == pytest.approx(hi, abs=1e-12)


def test_300_operations_counting_ties_that_fail_get_no_confirma(tmp_path):
    """El empate cuenta como operación (nota del 2026-12-08): 300 operaciones con 100 empates y 200 perdidas cumplen el
    mínimo y, como no pasan lo demás, quedan «NO CONFIRMA», no «SIN DATOS SUFICIENTES» (solo 200 no empatan)."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, resultado="pierde", empates=1)
    a = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["operaciones"] == 300 and a["sin_empate"] == 200 and a["muestra"] == "ampliada"
    assert a["criterios"]["min_300"] is True and a["pasa"] is False and a["veredicto"] == "NO CONFIRMA"


def test_h52b_without_signals_until_the_cap_is_sin_datos_suficientes(tmp_path):
    """H52b puede quedarse sin señales (el Estudio 51 no tuvo ninguna con p ≥ 0,57 en 2025-12 ni en 2026-01). Con todos
    los días registrados hasta el 2027-04-26 y ninguna señal con `p057`, H52b se evalúa al tope sin romperse:
    0 operaciones y «SIN DATOS SUFICIENTES» (pre-registro); H52a, con 2 por día, se amplía hasta llegar a 300."""
    reg = tmp_path / "r"
    reg.mkdir()
    for d in pd.date_range(s52.INICIO, s52.FIN_MAX, freq="D", inclusive="left"):
        filas = [{"vela": (d + pd.Timedelta(minutes=7 * (j + 1))).isoformat(), "lado": "CALL", "p": 0.56,
                  "ev86": 0.03, "p057": False, "horario_usuario": False, "resultado": ("gana", "pierde")[j],
                  "resultado_iq": ("gana", "pierde")[j], "modelo": s52.MODELO} for j in range(2)]
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    res = s52.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-04-27", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    assert res["H52a"]["muestra"] == "ampliada" and res["H52a"]["operaciones"] == 300
    b = res["H52b"]
    assert b["operaciones"] == 0 and b["muestra"] == "tope" and b["velas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert b["criterios"]["min_300"] is False and b["pasa"] is False and b["veredicto"] == "SIN DATOS SUFICIENTES"
    assert (tmp_path / "out" / "H52b.json").exists()


@pytest.mark.parametrize("kw,hoy,aviso_a,aviso_b", [
    # H52a necesita ampliar hasta el 2027-02-02, que aún no termina; H52b (1 por día) se detiene en el 2027-02-13
    ({"por_dia": 3, "dias": 110}, "2027-02-01",
     "Estudio 52 H52a: la muestra termina el 2027-02-02; no antes. No se evaluó.",
     "Estudio 52 H52b: muestra incompleta (menos de 300 operaciones y el 2027-02-13 aún no está registrado). No se "
     "evaluó."),
    # falta el archivo del 2026-12-01: H52a da el aviso común; H52b (1 por día) se detiene antes, en el 2027-01-24
    ({"saltar": pd.Timestamp("2026-12-01", tz="UTC")}, "2027-01-20", "faltan",
     "Estudio 52 H52b: muestra incompleta (menos de 300 operaciones y el 2027-01-24 aún no está registrado). No se "
     "evaluó."),
])
def test_each_hypothesis_gives_its_own_notice(tmp_path, kw, hoy, aviso_a, aviso_b):
    """Cada hipótesis da su propio aviso en la misma corrida: que H52a todavía no se pueda evaluar (su muestra aún no
    termina o le falta un día) no calla el aviso de H52b (como H52b ⊂ H52a, si H52a espera, H52b también)."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    if aviso_a == "faltan":
        aviso_a = dias_perdidos.aviso_faltantes("Estudio 52 H52a", ["2026-12-01"], hoy)
    reg = _registro(tmp_path / "r", **kw)
    msgs = []
    assert s52.run("ambas", reg, tmp_path / "out", hoy=hoy, n_boot=200, log=msgs.append) == {}
    assert msgs == [aviso_a, aviso_b]
    assert not (tmp_path / "out").exists()


def test_second_run_says_only_already_evaluated(tmp_path):
    """Evaluación única: la segunda corrida no vuelve a mostrar nada del resultado guardado. Su único mensaje por
    hipótesis es «ya se evaluó (ruta); no se repite.», sin el veredicto ni los criterios."""
    reg = _registro(tmp_path / "r", por_dia=9, dias=183)
    out = tmp_path / "out"
    s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-04-28", tz="UTC"), n_boot=200, log=lambda *_: None)
    msgs = []
    assert s52.run("ambas", reg, out, hoy=pd.Timestamp("2027-05-01", tz="UTC"), log=msgs.append) == {}
    assert msgs == ["Estudio 52 " + h + ": ya se evaluó (" + str(out / (h + ".json")) + "); no se repite."
                    for h in ("H52a", "H52b")]


def test_saved_report_states_exact_equilibrium_alpha_and_model(tmp_path):
    """El informe guardado dice con qué se juzgó: equilibrio = 1/1,86 exacto (no 0,5376), α = 0,025 (Bonferroni), el
    modelo congelado y la descripción de cada hipótesis."""
    reg = _registro(tmp_path / "r", por_dia=9, dias=183)
    s52.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-04-28", tz="UTC"), n_boot=200, log=lambda *_: None)
    for h in ("H52a", "H52b"):
        g = json.loads((tmp_path / "out" / (h + ".json")).read_text(encoding="utf-8"))
        assert g["hipotesis"] == h and g["descripcion"] == s52.HIPOTESIS[h]
        assert g["equilibrio"] == s52.EQ == pytest.approx(1 / 1.86, abs=1e-12)
        assert g["alfa"] == 0.025 and g["modelo"] == "ETHUSDT-blitz3-compuesto-5d7319"


def test_date_gate_is_an_error_for_the_queue_not_a_pending_wait(tmp_path, monkeypatch):
    """Nota común del 2026-12-08 (punto 2): la puerta de fecha es un ERROR (una orden puesta antes de su fecha: el
    proceso sale con 1 y la cola la anota como FALLÓ), no «todavía no» (`SinEvaluar`, código 3, que la cola repetiría
    sin avisar). `run` lanza un SystemExit con el mensaje, que la CLI no convierte en 3."""
    real = s52.run
    monkeypatch.setattr(s52, "SALIDA", tmp_path / "out")
    monkeypatch.setattr(s52, "run", lambda h: real(h, tmp_path / "r", tmp_path / "out",
                                                     hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC")))
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study52"])
    assert not isinstance(e.value, SinEvaluar)
    assert isinstance(e.value.code, str) and "no antes" in e.value.code  # un mensaje, no un número: sale con 1
    assert not (tmp_path / "out").exists()


def test_informative_user_hours_count_only_rows_flagged_true():
    """Informativo «horario del usuario»: solo cuentan las filas con la marca en verdadero; una fila sin la marca (None)
    queda fuera de ese horario (`fillna(False)`), no dentro."""
    df = _df52(4, 3, 1, seed=1)
    df["horario_usuario"] = pd.Series([True, None, False, None, True, False, None, False], dtype=object)
    info = s52.evaluar(df, n_boot=200)["informativo"]["horario_usuario"]
    assert info["operaciones"] == 2
    assert info["aciertos"] == int((df["resultado"].iloc[[0, 4]] == "gana").sum())


def test_result_does_not_depend_on_row_order_in_the_files(tmp_path):
    """`cargar` ordena por vela, así que el informe no depende del orden de las filas en los archivos. Importa por el
    remuestreo: `block_bootstrap_mean` numera las semanas por orden de aparición, y con las filas al revés (aquí, todas
    en el primer archivo y en orden inverso; los demás días vacíos) la semilla 12345 caería en otras semanas."""
    r1 = _registro(tmp_path / "r1", acierto=0.56, dias=85, seed=2)
    filas = [ln for f in sorted(r1.glob("*.jsonl")) for ln in f.read_text().splitlines()]
    r2 = tmp_path / "r2"
    r2.mkdir()
    for f in sorted(r1.glob("*.jsonl")):
        (r2 / f.name).write_text("")
    (r2 / "2026-10-26.jsonl").write_text("".join(ln + "\n" for ln in reversed(filas)))
    propias = [json.loads(ln) for ln in filas if json.loads(ln)["modelo"] == s52.MODELO]
    pnl = _pnl([x["resultado"] for x in propias])
    sem = _semana_iso(pd.DatetimeIndex([pd.Timestamp(x["vela"]) for x in propias]))
    lo = np.quantile(_medias_remuestreadas(pnl, sem, n_boot=300), 0.0125)
    assert abs(lo - np.quantile(_medias_remuestreadas(pnl[::-1], sem[::-1], n_boot=300), 0.0125)) > 1e-6
    a1 = s52.run("H52a", r1, tmp_path / "o1", hoy=HOY, n_boot=300, log=lambda *_: None)["H52a"]
    a2 = s52.run("H52a", r2, tmp_path / "o2", hoy=HOY, n_boot=300, log=lambda *_: None)["H52a"]
    assert {k: v for k, v in a1.items() if k != "evaluado"} == {k: v for k, v in a2.items() if k != "evaluado"}


# --- revisión del 2026-12-08 (regla 5: el 52 frente a su pre-registro) ----------------------------------------------

def test_ya_evaluadas_no_leen_el_registro(tmp_path, monkeypatch):
    """Regla 2 de docs/10: si las dos evaluaciones ya existen, se sale sin leer el registro (antes `cargar` iba antes de
    la comprobación y una línea ilegible daba código 1 y FALLÓ en la cola aunque todo estaba evaluado)."""
    out = tmp_path / "out"
    out.mkdir()
    for h in ("H52a", "H52b"):
        (out / f"{h}.json").write_text("{}\n", encoding="utf-8")

    def nada(*a, **k):
        raise AssertionError("se leyó el registro con todo ya evaluado")

    monkeypatch.setattr(s52, "cargar", nada)
    msgs = []
    assert s52.run("ambas", tmp_path / "reg", out, hoy=HOY, log=msgs.append) == {}
    assert msgs == [f"Estudio 52 {h}: ya se evaluó ({out / (h + '.json')}); no se repite." for h in ("H52a", "H52b")]


def test_solo_empates_deja_los_criterios_coherentes():
    """Con 300 operaciones que son todas empates (reembolsadas), el mínimo se cumple (los empates cuentan) y los demás
    criterios constan como no cumplidos; antes el informe decía min_300 = False y omitía los demás."""
    rep = s52.evaluar(_df52(0, 0, 300), n_boot=200)
    assert rep["operaciones"] == 300 and rep["sin_empate"] == 0 and rep["pasa"] is False
    assert rep["criterios"] == {"min_300": True, "binomial_p_menor_0025": False, "wilson_3_bolsas": False,
                                "wilson_4_bolsas": False, "ev_ic_mayor_0": False}
    assert s52.evaluar(_df52(0, 0, 299), n_boot=200)["criterios"]["min_300"] is False


# --- revisión independiente del 2026-12-09: días perdidos de FUERA de la muestra ------------------------------------
# Ninguna prueba ponía en perdidos.txt un día posterior al final de la muestra: llevar el final de la ventana de
# `perdidos_en` a FIN_MAX (el fin de abril) o a 2099 pasaba toda la batería (nota común 6 de docs/01 y regla 2 de
# docs/10: el informe lista solo los días perdidos «de su muestra», que termina donde la deja la ampliación).

def _sin_archivo(reg, *dias):
    """Un día perdido no tiene archivo (así lo declara el registro diario): se borra el del registro sintético."""
    for d in dias:
        (reg / f"{d}.jsonl").unlink(missing_ok=True)


def test_each_report_lists_only_the_lost_days_of_its_own_sample(tmp_path):
    """Registro de 183 días (hasta el 2027-04-26) con 9 operaciones por día, 1 de ellas con `p057`: H52a cierra en la
    base (2027-01-18) y H52b llega al tope (2027-04-26). La evaluación se retrasa hasta el 2027-05-20 y el registro
    diario declaró perdidos el 2026-12-01 (dentro de las dos), el 2027-01-19 (el primer día después de la base: solo
    dentro de H52b), el 2027-04-27 (el primero después del tope) y el 2027-05-03; también hay uno ANTERIOR al inicio
    (2026-10-25). Cada informe, y su archivo, nombra exactamente los de su muestra."""
    reg = _registro(tmp_path / "r", por_dia=9, dias=183)
    perdidos = ("2026-10-25", "2026-12-01", "2027-01-19", "2027-04-27", "2027-05-03")
    _sin_archivo(reg, *perdidos)
    _perdidos(reg, *perdidos)
    res = s52.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-20", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    a, b = res["H52a"], res["H52b"]
    assert a["muestra"] == "base" and a["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    assert b["muestra"] == "tope" and b["velas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert b["operaciones"] == 183 - 2  # los dos perdidos de su muestra, sin señales
    esperado = {"H52a": ["2026-12-01"], "H52b": ["2026-12-01", "2027-01-19"]}
    for h, dias in esperado.items():
        assert res[h]["dias_perdidos"] == dias, h
        assert json.loads((tmp_path / "out" / f"{h}.json").read_text(encoding="utf-8"))["dias_perdidos"] == dias, h


def test_extended_report_leaves_out_the_lost_days_after_its_end(tmp_path):
    """Ampliación con 3 operaciones por día y el 2027-01-25 perdido: la 300.ª operación cae el 2027-02-03 (como en
    test_lost_day_in_the_extension_counts_as_a_day_without_signals). Con la evaluación retrasada al 2027-02-25, el
    registro diario declaró perdidos también el 2027-02-04 (el día siguiente al final) y el 2027-02-10, y hay uno
    ANTERIOR al inicio: el informe solo nombra el 2027-01-25."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=120)
    perdidos = ("2026-10-25", "2027-01-25", "2027-02-04", "2027-02-10")
    _sin_archivo(reg, *perdidos)
    _perdidos(reg, *perdidos)
    a = s52.run("H52a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-25", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H52a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["velas_periodo"] == ["2026-10-26", "2027-02-03"] and a["dias_perdidos"] == ["2027-01-25"]
    assert json.loads((tmp_path / "out" / "H52a.json").read_text(encoding="utf-8"))["dias_perdidos"] == ["2027-01-25"]


# --- verificación independiente del 2026-12-12 (verif-dp): los extremos de cada muestra y el orden --------------------

def test_reports_include_both_edges_of_their_own_sample_in_date_order(tmp_path):
    """Días perdidos en los extremos de cada muestra: el primer día (2026-10-26), el último de la base (2027-01-18) y el
    último del tope (2027-04-26); el 2027-01-19 (el primero después de la base) solo es de H52b y el 2027-04-27 no es
    de ninguna. perdidos.txt en orden inverso: cada informe, y su archivo, los da ordenados por fecha."""
    reg = _registro(tmp_path / "r", por_dia=9, dias=183)
    perdidos = ("2027-04-27", "2027-04-26", "2027-01-19", "2027-01-18", "2026-10-26", "2026-10-25")
    _sin_archivo(reg, *perdidos)
    _perdidos(reg, *perdidos)
    res = s52.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-20", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    a, b = res["H52a"], res["H52b"]
    assert a["muestra"] == "base" and b["muestra"] == "tope" and b["operaciones"] == 183 - 4
    esperado = {"H52a": ["2026-10-26", "2027-01-18"], "H52b": ["2026-10-26", "2027-01-18", "2027-01-19", "2027-04-26"]}
    for h, dias in esperado.items():
        assert res[h]["dias_perdidos"] == dias, h
        assert json.loads((tmp_path / "out" / f"{h}.json").read_text(encoding="utf-8"))["dias_perdidos"] == dias, h
