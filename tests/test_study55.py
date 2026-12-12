"""Estudio 55: confirmación de los event contracts de OKX a 5 min (pre-registro 1067c6f). Datos sintéticos.

Las pruebas marcadas «revisión 2026-12-06» fijan lo que la revisión adversaria encontró sin proteger (docs/04, ítem 63):
el intervalo del criterio 4 (bilateral 97,5 %, como el Estudio 54), α, Wilson, el mínimo de 300, los filtros, las filas
sin resultado, que la puerta de fecha vaya antes de leer el registro y que el final de la muestra no dependa del
acierto. Las marcadas «revisión 2026-12-06» son sondas de la revisión adversaria: la frontera entre los cuantiles
1,25 % y 2,5 %, los valores por defecto (10 000 remuestreos, semilla 55), las ventanas de medianoche y que los
mensajes de muestra incompleta no dependan del acierto.
Las marcadas «revisión 2026-12-08» fijan los días perdidos (`perdidos.txt`, research/dias_perdidos.py: cuentan como
registrados y sin señales y el informe los lista), los avisos de atraso de la muestra incompleta y de los días que
faltan, y las fronteras que la revisión encontró sin proteger (hallazgos B-2 y B-3): la semana ISO del inicio de la
ventana (lunes 00:00), «ventana ≥ 2026-10-26», z = 1,959964 y el costo exacto 0,531232 en Wilson y en la binomial.
Las de la sección «auditoría de mutaciones del 2026-12-08» salen de un sondeo de mutaciones independiente: la segunda
corrida no muestra el resultado, una hipótesis que espera no detiene a la otra, una muestra sin señales al tope, la
puerta de fecha como error (código 1) para la cola, lo que dice el informe guardado y filas sin la marca de horario.
"""

import json

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from tradingbot import cli
from tradingbot.research import dias_perdidos
from tradingbot.research import study55 as s55
from tradingbot.research.metrics import block_bootstrap_mean
from tradingbot.research.metrics import wilson as wilson_metrics
from tradingbot.research.sin_evaluar import SinEvaluar

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _registro(tmp_path, acierto=0.62, por_dia=6, dias=120, seed=0, saltar=None, carpetas=("okx_eth", "okx_btc"),
              resultado=None, sin_resultado_por_dia=0, linea_rota_en=None):
    """Registro sintético: `resultado` fija todas las filas a «gana»/«pierde» (si no, al azar con `acierto`)."""
    rng = np.random.default_rng(seed)
    for carpeta in carpetas:
        reg = tmp_path / carpeta
        reg.mkdir(parents=True, exist_ok=True)
        for d in pd.date_range(s55.INICIO, s55.INICIO + pd.Timedelta(days=dias), freq="D", inclusive="left"):
            if saltar is not None and d == saltar:
                continue
            filas = []
            for j in range(por_dia + sin_resultado_por_dia):
                v = d + pd.Timedelta(minutes=5 * (j + 1))
                if j >= por_dia:
                    res = None
                elif resultado is not None:
                    res = resultado
                else:
                    res = "gana" if rng.uniform() < acierto else "pierde"
                filas.append({"ventana": v.isoformat(), "instrumento": f"{carpeta}-{v:%Y%m%d%H%M}", "lado": "Up",
                              "p": 0.56, "ev_accion": 0.03, "horario_usuario": j == 0, "fuente": "oficial",
                              "resultado": res})
            texto = "".join(json.dumps(x) + "\n" for x in filas)
            if linea_rota_en == carpeta and d == s55.INICIO:
                texto += "{no es json\n"
            (reg / f"{d:%Y-%m-%d}.jsonl").write_text(texto)
    return tmp_path


def _df(k, n, semanas=13, seed=1):
    """`n` señales repartidas en `semanas` semanas, `k` ganadoras en orden barajado (para probar `evaluar`)."""
    t0 = s55.INICIO + pd.Timedelta(minutes=5)
    paso = pd.Timedelta(days=7 * semanas) / n
    gana = np.zeros(n, bool)
    gana[:k] = True
    np.random.default_rng(seed).shuffle(gana)
    return pd.DataFrame({"ventana": [t0 + i * paso for i in range(n)], "instrumento": [f"i{i}" for i in range(n)],
                         "lado": "Up", "p": 0.56, "ev_accion": 0.03, "fuente": "oficial", "horario_usuario": False,
                         "resultado": np.where(gana, "gana", "pierde")})


def test_cost_and_wilson():
    assert s55.COSTO == pytest.approx(0.531232)
    lo, hi = s55.wilson(60, 100)
    assert lo == pytest.approx(0.502, abs=1e-3) and hi == pytest.approx(0.691, abs=1e-3)


def test_guards_verdict_and_single_evaluation(tmp_path):
    reg = _registro(tmp_path / "r")
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="no antes"):
        s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-10", tz="UTC"), n_boot=300)
    res = s55.run("ambas", reg, out, hoy=HOY, n_boot=300, log=lambda *_: None)
    assert set(res) == {"H55a", "H55b"}
    a = res["H55a"]
    assert a["veredicto"] == "CONFIRMA" and a["muestra"] == "base" and a["ventanas_periodo"][1] == "2027-01-18"
    assert a["operaciones"] == 85 * 6 and a["informativo"]["horario_usuario"]["operaciones"] == 85
    assert a["dias_perdidos"] == []  # sin `perdidos.txt`, la lista va vacía (revisión 2026-12-08)
    assert (out / "H55a.json").exists()
    again = s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-21", tz="UTC"), n_boot=300, log=lambda *_: None)
    assert again == {}  # cada hipótesis se evalúa una sola vez


def test_no_edge_does_not_confirm(tmp_path):
    reg = _registro(tmp_path / "r", acierto=0.5, seed=3, carpetas=("okx_eth",))
    res = s55.run("H55a", reg, tmp_path / "out", hoy=HOY, n_boot=300, log=lambda *_: None)
    assert not res["H55a"]["pasa"] and res["H55a"]["veredicto"] == "NO CONFIRMA"


def test_missing_day_blocks_evaluation(tmp_path):
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp("2026-12-01", tz="UTC"), carpetas=("okx_eth",))
    msgs = []
    res = s55.run("H55a", reg, tmp_path / "out", hoy=HOY, n_boot=300, log=msgs.append)
    assert res == {} and "faltan 1 días" in msgs[0]


def test_extension_counts_only_and_waits_for_days(tmp_path):
    # 3 por día: 85 días → 255 < 300; con días seguidos llega a 300 el día 100 (2027-02-02)
    reg = _registro(tmp_path / "r", por_dia=3, dias=95, carpetas=("okx_eth",))
    msgs = []
    res = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=300, log=msgs.append)
    assert res == {} and "aún no está registrado" in msgs[0]
    reg = _registro(tmp_path / "r2", por_dia=3, dias=110, carpetas=("okx_eth",))
    msgs = []
    res = s55.run("H55a", reg, tmp_path / "out2", hoy=pd.Timestamp("2027-02-01", tz="UTC"), n_boot=300,
                  log=msgs.append)
    assert res == {} and "no antes" in msgs[0]
    res = s55.run("H55a", reg, tmp_path / "out2", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=300,
                  log=lambda *_: None)
    a = res["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300 and a["ventanas_periodo"][1] == "2027-02-02"


def test_cap_at_april(tmp_path):
    reg = _registro(tmp_path / "r", por_dia=1, dias=200, carpetas=("okx_eth",))
    res = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-01", tz="UTC"), n_boot=300,
                  log=lambda *_: None)
    a = res["H55a"]
    assert a["muestra"] == "tope" and a["operaciones"] == 183 and not a["criterios"]["min_300"]
    assert a["veredicto"].startswith("NO CONFIRMA (menos de 300")


# --- revisión 2026-12-06 -------------------------------------------------------------------------------------------

def test_ev_interval_is_two_sided_97_5_like_study54():
    """Criterio 4 = límite inferior del intervalo BILATERAL de 97,5 % (cuantil 1,25 %), como el Estudio 54."""
    rng = np.random.default_rng(7)
    df = _df(220, 400)
    sem_acierto = {}  # acierto distinto por semana: el intervalo por semanas tiene que notarlo
    for i, v in enumerate(df["ventana"]):
        w = v.strftime("%G-%V")
        sem_acierto.setdefault(w, rng.uniform(0.40, 0.70))
        df.loc[i, "resultado"] = "gana" if rng.uniform() < sem_acierto[w] else "pierde"
    rep = s55.evaluar(df, n_boot=2000, seed=55)
    # Réplica independiente del remuestreo de semanas ISO completas (semilla 55, 2 000 remuestreos).
    g = np.where(df["resultado"] == "gana", 1 - s55.COSTO, -s55.COSTO)
    codes, uniq = pd.factorize(pd.DatetimeIndex(df["ventana"]).strftime("%G-%V"))
    sums = np.bincount(codes, weights=g, minlength=len(uniq))
    cnts = np.bincount(codes, minlength=len(uniq)).astype(float)
    idx = np.random.default_rng(55).integers(0, len(uniq), size=(2000, len(uniq)))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.quantile(bs, [0.0125, 0.9875])
    assert rep["ev_ic_97_5"][0] == pytest.approx(lo, abs=1e-12)
    assert rep["ev_ic_97_5"][1] == pytest.approx(hi, abs=1e-12)
    assert rep["ev_ic_97_5"][0] < np.quantile(bs, 0.025)  # más exigente que el cuantil 2,5 % de la primera versión
    assert rep["criterios"]["ev_limite_mayor_0"] == (lo > 0)
    assert rep["semanas"] == len(uniq) and "ev_limite_2_5" not in rep


def _k_tal_que(n, cond):
    return next(k for k in range(n, -1, -1) if cond(k))


def test_criteria_pinned_alpha_one_sided_binomial_wilson_and_min_300():
    n = 300
    p1 = lambda k: binomtest(k, n, s55.COSTO, alternative="greater").pvalue  # noqa: E731
    p2 = lambda k: binomtest(k, n, s55.COSTO, alternative="two-sided").pvalue  # noqa: E731
    # p unilateral entre 0,025 y 0,05: NO pasa (α = 0,025, no 0,05)
    k = _k_tal_que(n, lambda k: 0.025 < p1(k) < 0.05)
    assert s55.evaluar(_df(k, n), n_boot=200)["criterios"]["binomial_p_menor_0025"] is False
    # p unilateral < 0,025 pero bilateral ≥ 0,025: SÍ pasa (la binomial es unilateral, «mayor que»)
    k = _k_tal_que(n, lambda k: p1(k) < 0.025 <= p2(k))
    assert s55.evaluar(_df(k, n), n_boot=200)["criterios"]["binomial_p_menor_0025"] is True
    # Wilson por encima de 50 % pero no del equilibrio 53,12 %: NO pasa
    k = _k_tal_que(n, lambda k: 0.5 < s55.wilson(k, n)[0] <= s55.COSTO)
    assert s55.evaluar(_df(k, n), n_boot=200)["criterios"]["wilson_mayor_equilibrio"] is False
    # exactamente 300 operaciones cumplen el mínimo («≥ 300»)
    rep = s55.evaluar(_df(200, n), n_boot=200)
    assert rep["operaciones"] == 300 and rep["criterios"]["min_300"] is True


def test_cargar_filters_start_margin_and_duplicates(tmp_path):
    reg = tmp_path / "okx_eth"
    reg.mkdir()
    filas = [
        {"ventana": "2026-10-25T23:55:00+00:00", "instrumento": "antes", "ev_accion": 0.05, "resultado": "gana"},
        {"ventana": "2026-10-26T00:05:00+00:00", "instrumento": "margen_bajo", "ev_accion": 0.0199,
         "resultado": "gana"},
        {"ventana": "2026-10-26T00:10:00+00:00", "instrumento": "justo", "ev_accion": 0.02, "resultado": "pierde"},
        {"ventana": "2026-10-26T00:15:00+00:00", "instrumento": "justo", "ev_accion": 0.03, "resultado": "gana"},
        {"ventana": "2026-10-26T00:20:00+00:00", "instrumento": "otra", "ev_accion": 0.03, "resultado": "gana"},
        # p − 0,5312 = 0,02 calculado en coma flotante puede quedar en 0,0199999…: la regla «≥ 0,02» lo acepta
        {"ventana": "2026-10-26T00:25:00+00:00", "instrumento": "redondeo", "ev_accion": 0.02 - 1e-12,
         "resultado": "gana"},
    ]
    (reg / "2026-10-26.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    df = s55.cargar("okx_eth", tmp_path)
    # fuera: antes del 26-oct, margen < 0,02 y el duplicado
    assert list(df["instrumento"]) == ["justo", "otra", "redondeo"]
    assert list(df["resultado"]) == ["pierde", "gana", "gana"]  # del duplicado cuenta la primera fila


def test_unresolved_rows_are_reported_not_counted(tmp_path):
    # 3 resueltas + 1 sin resultado por día: en la base hay 255 resueltas (< 300) aunque haya 340 filas
    reg = _registro(tmp_path / "r", por_dia=3, sin_resultado_por_dia=1, dias=110, carpetas=("okx_eth",))
    df = s55.cargar("okx_eth", reg)
    fin, motivo = s55.fin_de_muestra(df, s55.dias_registrados("okx_eth", reg))
    assert motivo == "ampliada" and fin == pd.Timestamp("2027-02-03", tz="UTC")
    rep = s55.evaluar(df[df["ventana"] < fin], n_boot=200)
    assert rep["operaciones"] == 300 and rep["sin_resultado"] == 100


def test_cap_excludes_april_27(tmp_path):
    """La ampliación llega como mucho al 2027-04-26: la operación 300 del 2027-04-27 ya no entra."""
    reg = tmp_path / "okx_eth"
    reg.mkdir()
    dias = pd.date_range(s55.INICIO, pd.Timestamp("2027-04-27", tz="UTC"), freq="D")
    for i, d in enumerate(dias):
        n = 1 if d == dias[-1] else (2 if i < 116 else 1)  # 116·2 + 67·1 = 299 hasta el 04-26; la 300.ª el 04-27
        filas = [{"ventana": (d + pd.Timedelta(minutes=5 * (j + 1))).isoformat(), "instrumento": f"{d:%Y%m%d}-{j}",
                  "lado": "Up", "ev_accion": 0.03, "resultado": "gana"} for j in range(n)]
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    res = s55.run("H55a", tmp_path, tmp_path / "out", hoy=pd.Timestamp("2027-05-01", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    a = res["H55a"]
    assert a["muestra"] == "tope" and a["operaciones"] == 299 and a["ventanas_periodo"][1] == "2027-04-26"
    assert a["veredicto"].startswith("NO CONFIRMA (menos de 300")


def test_date_gate_runs_before_any_registry_access(tmp_path, monkeypatch):
    def nada(*a, **k):
        raise AssertionError("se tocó el registro antes de la fecha")

    for fn in ("cargar", "dias_registrados", "dias_faltantes", "fin_de_muestra", "evaluar", "presentes", "perdidos_en"):
        monkeypatch.setattr(s55, fn, nada)
    with pytest.raises(SystemExit, match="no antes"):
        s55.run("ambas", tmp_path / "r", tmp_path / "out", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"))
    assert not (tmp_path / "out").exists()


def test_date_gate_opens_exactly_on_2027_01_19_utc(tmp_path):
    msgs = []
    assert s55.run("ambas", tmp_path / "vacio", tmp_path / "out", hoy=pd.Timestamp("2027-01-19", tz="UTC"),
                   log=msgs.append) == {}
    assert len(msgs) == 2 and all("No se evaluó" in m for m in msgs)  # pasó la puerta; sin días registrados


@pytest.mark.parametrize("por_dia,dias", [(6, 120), (3, 110), (1, 200), (3, 95), (4, 80)])
def test_sample_end_does_not_depend_on_outcomes(tmp_path, por_dia, dias):
    fines = {}
    for res in ("gana", "pierde", None):
        reg = _registro(tmp_path / str(res), por_dia=por_dia, dias=dias, carpetas=("okx_eth",), resultado=res)
        fines[res] = s55.fin_de_muestra(s55.cargar("okx_eth", reg), s55.dias_registrados("okx_eth", reg))
    assert fines["gana"] == fines["pierde"] == fines[None], fines


def test_evaluated_sample_identical_whatever_the_outcomes(tmp_path):
    muestras = set()
    for res in ("gana", "pierde", None):
        reg = _registro(tmp_path / str(res), por_dia=3, dias=110, carpetas=("okx_eth",), resultado=res)
        r = s55.run("H55a", reg, tmp_path / f"out_{res}", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                    log=lambda *_: None)["H55a"]
        muestras.add((r["muestra"], r["operaciones"], tuple(r["ventanas_periodo"])))
    assert len(muestras) == 1, muestras


def test_second_run_neither_loads_nor_shows_anything(tmp_path, monkeypatch):
    reg = _registro(tmp_path / "r")
    out = tmp_path / "out"
    s55.run("ambas", reg, out, hoy=HOY, n_boot=200, log=lambda *_: None)
    antes = {f.name: f.read_text() for f in out.iterdir()}

    def nada(*a, **k):
        raise AssertionError("segunda mirada")

    monkeypatch.setattr(s55, "cargar", nada)
    monkeypatch.setattr(s55, "evaluar", nada)
    msgs = []
    assert s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-21", tz="UTC"), log=msgs.append) == {}
    assert len(msgs) == 2 and all("ya se evaluó" in m for m in msgs)
    assert {f.name: f.read_text() for f in out.iterdir()} == antes


def test_crash_halfway_keeps_first_evaluation_and_does_not_redo_it(tmp_path):
    reg = _registro(tmp_path / "r", linea_rota_en="okx_btc")
    out = tmp_path / "out"
    with pytest.raises(json.JSONDecodeError):
        s55.run("ambas", reg, out, hoy=HOY, n_boot=200, log=lambda *_: None)
    assert (out / "H55a.json").exists() and not (out / "H55b.json").exists()
    primera = (out / "H55a.json").read_text()
    f = reg / "okx_btc" / f"{s55.INICIO:%Y-%m-%d}.jsonl"
    f.write_text("".join(ln + "\n" for ln in f.read_text().splitlines() if not ln.startswith("{no")))
    res = s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-21", tz="UTC"), n_boot=200, log=lambda *_: None)
    assert set(res) == {"H55b"} and (out / "H55a.json").read_text() == primera


def test_cli_exit_code_3_until_every_requested_result_exists(tmp_path, monkeypatch):
    """0 solo cuando existen los resultados pedidos (evaluados ahora o antes); 3 mientras falte alguno (ítem 65)."""
    llamadas = []
    monkeypatch.setattr(s55, "SALIDA", tmp_path)
    monkeypatch.setattr(s55, "run", lambda h: llamadas.append(h) or {})
    assert cli.main(["research", "study55"]) == cli.NADA_EVALUADO == 3
    (tmp_path / "H55a.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study55"]) == 3  # «ambas» con solo H55a hecha: parcial, sigue pendiente
    assert cli.main(["research", "study55", "--hipotesis", "H55a"]) == 0
    (tmp_path / "H55b.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study55"]) == 0
    assert llamadas == ["ambas", "ambas", "H55a", "ambas"]


# --- revisión 2026-12-06: sondas de la revisión adversaria (datos 100 % sintéticos) ---------------------------------

def test_ev_frontier_between_quantiles_fails_with_defaults():
    """233 de 400 en 12 semanas ISO: con 10 000 remuestreos y semilla 55, cuantil 1,25 % < 0 < cuantil 2,5 %. Con los
    valores por defecto el criterio 4 (bilateral 97,5 %) NO pasa; con el cuantil 2,5 % de la primera versión pasaba."""
    df = _df(233, 400, semanas=12)
    g = np.where(df["resultado"] == "gana", 1 - s55.COSTO, -s55.COSTO)
    codes, uniq = pd.factorize(pd.DatetimeIndex(df["ventana"]).strftime("%G-%V"))
    sums = np.bincount(codes, weights=g, minlength=len(uniq))
    cnts = np.bincount(codes, minlength=len(uniq)).astype(float)
    idx = np.random.default_rng(55).integers(0, len(uniq), size=(10_000, len(uniq)))
    q125, q25 = np.quantile(sums[idx].sum(axis=1) / cnts[idx].sum(axis=1), [0.0125, 0.025])
    assert len(uniq) == 12 and q125 < 0 < q25  # primero: la frontera existe con estos datos
    rep = s55.evaluar(df)
    assert rep["criterios"]["ev_limite_mayor_0"] is False
    assert rep["ev_ic_97_5"][0] == pytest.approx(q125, abs=1e-12)


def test_run_with_defaults_matches_independent_replica(tmp_path):
    """run() sin n_boot ni semilla = réplica independiente (block_bootstrap_mean con 10 000 remuestreos, semilla 55 y
    nivel 0,975 sobre la semana ISO del inicio de cada ventana), leyendo el registro sin `cargar`."""
    reg = _registro(tmp_path / "r", acierto=0.56, seed=5, carpetas=("okx_eth",))
    a = s55.run("H55a", reg, tmp_path / "out", hoy=HOY, log=lambda *_: None)["H55a"]
    filas = [json.loads(ln) for f in sorted((reg / "okx_eth").glob("*.jsonl")) for ln in f.read_text().splitlines()]
    filas = sorted((pd.Timestamp(x["ventana"]), x["resultado"]) for x in filas
                   if pd.Timestamp(x["ventana"]) < pd.Timestamp("2027-01-19", tz="UTC")
                   and x["resultado"] in ("gana", "pierde"))
    g = np.array([1 - s55.COSTO if r == "gana" else -s55.COSTO for _, r in filas])
    iso = pd.DatetimeIndex([t for t, _ in filas]).isocalendar()
    semanas = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    b = block_bootstrap_mean(g, semanas, n_boot=10_000, seed=55, level=0.975)
    assert a["operaciones"] == len(g) == 85 * 6 and a["semanas"] == len(set(semanas))
    assert a["ev_ic_97_5"][0] == pytest.approx(b["lo"], abs=1e-12)
    assert a["ev_ic_97_5"][1] == pytest.approx(b["hi"], abs=1e-12)


def _registro_medianoche(tmp_path, ventanas, hasta):
    """Registro como el real: el archivo del día D guarda las ventanas de D 00:05 a D+1 00:00 (la de las 00:00 se decide
    a las 23:59:50 del día anterior). Una operación «gana» por cada instante de `ventanas`; un archivo por día (vacío si
    no hay operaciones) del 2026-10-26 a `hasta`, incluido."""
    reg = tmp_path / "okx_eth"
    reg.mkdir(parents=True)
    por_archivo = {}
    for v in ventanas:
        por_archivo.setdefault(f"{v - pd.Timedelta(seconds=10):%Y-%m-%d}", []).append(
            {"ventana": v.isoformat(), "instrumento": f"ETH-{v:%Y%m%d%H%M}", "lado": "Up", "p": 0.56,
             "ev_accion": 0.03, "fuente": "oficial", "horario_usuario": False, "resultado": "gana"})
    for d in pd.date_range(s55.INICIO, pd.Timestamp(hasta, tz="UTC"), freq="D"):
        filas = por_archivo.get(f"{d:%Y-%m-%d}", [])
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in filas))
    return tmp_path


def _en_la_base(n):
    """`n` ventanas de la base, cada 6 h desde el 2026-10-26 06:00 (la última, antes del 2027-01-19)."""
    return [s55.INICIO + pd.Timedelta(hours=6 * (i + 1)) for i in range(n)]


def test_midnight_windows_count_by_window_start_not_by_file(tmp_path):
    medianoche = [s55.FIN_BASE + pd.Timedelta(days=k) for k in range(5)]  # 00:00 del 19, 20, 21, 22 y 23 de enero
    # 299 en la base + la 300.ª a las 00:00 del 2027-01-19 (en el archivo del 2027-01-18) + otra el 2027-01-20 00:00
    ventanas = _en_la_base(299) + medianoche[:2]
    reg = _registro_medianoche(tmp_path / "a", ventanas, hasta="2027-01-18")
    # la ventana del 2027-01-19 00:00 no es de la base aunque esté en el archivo del 2027-01-18
    assert s55.fin_de_muestra(s55.cargar("okx_eth", reg), s55.dias_registrados("okx_eth", reg)) == (
        None, "menos de 300 operaciones y el 2027-01-19 aún no está registrado")
    reg = _registro_medianoche(tmp_path / "b", ventanas, hasta="2027-01-19")
    a = s55.run("H55a", reg, tmp_path / "out_b", hoy=pd.Timestamp("2027-01-20 10:00", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["ventanas_periodo"] == ["2026-10-26", "2027-01-19"]  # la del 2027-01-20 00:00 queda fuera
    # ampliación cuya 300.ª operación es la del 2027-01-22 00:00 (en el archivo del 21); la del 23 00:00 queda fuera
    ventanas = _en_la_base(297) + [medianoche[k] for k in (0, 1, 3, 4)]
    reg = _registro_medianoche(tmp_path / "c", ventanas, hasta="2027-01-22")
    a = s55.run("H55a", reg, tmp_path / "out_c", hoy=pd.Timestamp("2027-01-23 10:00", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["ventanas_periodo"] == ["2026-10-26", "2027-01-22"]


@pytest.mark.parametrize("kw,hoy,motivo", [
    ({"por_dia": 3, "dias": 95}, pd.Timestamp("2027-02-10", tz="UTC"), "aún no está registrado"),
    ({"por_dia": 3, "dias": 110}, pd.Timestamp("2027-02-01", tz="UTC"), "no antes"),
    ({"saltar": pd.Timestamp("2026-12-01", tz="UTC")}, HOY, "faltan 1 días"),
])
def test_incomplete_sample_messages_do_not_depend_on_outcomes(tmp_path, monkeypatch, kw, hoy, motivo):
    """Muestra incompleta (siguiente día sin registrar / aún no termina / falta un día): con todo «gana» o todo
    «pierde», el mismo mensaje, uno solo y sin evaluar."""
    def nada(*a, **k):
        raise AssertionError("se evaluó una muestra incompleta")

    monkeypatch.setattr(s55, "evaluar", nada)
    textos = {}
    for res in ("gana", "pierde"):
        reg = _registro(tmp_path / res, carpetas=("okx_eth",), resultado=res, **kw)
        msgs = []
        assert s55.run("H55a", reg, tmp_path / f"out_{res}", hoy=hoy, log=msgs.append) == {}
        assert len(msgs) == 1 and motivo in msgs[0] and "No se evaluó" in msgs[0], msgs
        assert not (tmp_path / f"out_{res}").exists()
        textos[res] = msgs[0]
    assert textos["gana"] == textos["pierde"]


# --- revisión 2026-12-08: días perdidos, avisos de atraso y fronteras B-2/B-3 (datos 100 % sintéticos) --------------

def _perdidos(carpeta, *dias):
    """`perdidos.txt` como lo escribe el registro diario: cabecera de comentarios y una línea por día perdido."""
    lineas = ["# Días del registro que nunca llegaron (regla mecánica, docs/10, «días perdidos»).",
              "# Los anota solo el registro diario; no editar a mano."]
    lineas += [d + "  # sin archivo 14 días después de terminar; declarado por el registro diario" for d in dias]
    (carpeta / "perdidos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def test_lost_day_counts_as_registered_and_each_hypothesis_reads_its_folder(tmp_path):
    """Un día declarado perdido en `perdidos.txt` cuenta como registrado y sin señales (nota del 2026-12-08): ya no
    bloquea la evaluación única y el informe lo lista en «dias_perdidos». Cada hipótesis lee SU carpeta: el mismo hueco
    sin declarar en okx_btc sigue deteniendo H55b, con el aviso común de días que faltan."""
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp("2026-12-01", tz="UTC"))
    _perdidos(reg / "okx_eth", "2026-12-01")
    assert "2026-12-01" in s55.dias_registrados("okx_eth", reg)
    assert "2026-12-01" not in s55.dias_registrados("okx_btc", reg)
    msgs = []
    res = s55.run("ambas", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=msgs.append)
    assert set(res) == {"H55a"}
    a = res["H55a"]
    assert a["muestra"] == "base" and a["operaciones"] == 84 * 6 and a["dias_perdidos"] == ["2026-12-01"]
    guardado = json.loads((tmp_path / "out" / "H55a.json").read_text(encoding="utf-8"))
    assert guardado["dias_perdidos"] == ["2026-12-01"]
    assert len(msgs) == 2 and msgs[1] == dias_perdidos.aviso_faltantes("Estudio 55 H55b", ["2026-12-01"], HOY)
    assert not (tmp_path / "out" / "H55b.json").exists()


def test_lost_day_in_the_extension_counts_as_a_day_without_signals(tmp_path):
    """Ampliación con 3 operaciones por día. Sin declarar el 2027-01-25, la ampliación se detiene en ese día y el aviso
    dice su atraso. Declarado perdido, la ampliación lo cruza como un día sin señales y necesita un día más: la 300.ª
    operación cae el 2027-02-03 y no el 2027-02-02 (compárese con test_extension_counts_only_and_waits_for_days)."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, carpetas=("okx_eth",),
                    saltar=pd.Timestamp("2027-01-25", tz="UTC"))
    hoy = pd.Timestamp("2027-02-10", tz="UTC")
    msgs = []
    assert s55.run("H55a", reg, tmp_path / "out", hoy=hoy, n_boot=200, log=msgs.append) == {}
    assert msgs == ["::error::Estudio 55 H55a: muestra incompleta (menos de 300 operaciones y el 2027-01-25 aún no "
                    "está registrado). No se evaluó. El 2027-01-25 ya terminó y lleva 15 días de atraso. Si la fuente "
                    "nunca lo publica, a los 14 días se declara perdido en perdidos.txt de esa carpeta (docs/10, "
                    "«días perdidos»)."]
    _perdidos(reg / "okx_eth", "2027-01-25")
    a = s55.run("H55a", reg, tmp_path / "out", hoy=hoy, n_boot=200, log=lambda *_: None)["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["ventanas_periodo"] == ["2026-10-26", "2027-02-03"] and a["dias_perdidos"] == ["2027-01-25"]


_INCOMPLETA = ("Estudio 55 H55a: muestra incompleta (menos de 300 operaciones y el 2027-01-29 aún no está "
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
    añade su atraso; con más de 3 días lleva «::error::» delante y la pista de `perdidos.txt` (revisión 2026-12-08)."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=95, carpetas=("okx_eth",))
    msgs = []
    assert s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp(hoy, tz="UTC"), n_boot=200, log=msgs.append) == {}
    assert msgs == [esperado]
    assert not (tmp_path / "out").exists()


def test_incomplete_notice_names_the_day_that_stops_the_extension(tmp_path):
    """El día del aviso es el que detiene la ampliación (el primero sin registrar desde el 2027-01-19), no un hueco
    anterior de la base ni un día ya declarado perdido: con el 2026-12-01 y el 2027-01-25 sin archivo y el 2027-01-20
    perdido, el aviso habla del 2027-01-25."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, carpetas=("okx_eth",),
                    saltar=pd.Timestamp("2027-01-25", tz="UTC"))
    (reg / "okx_eth" / "2026-12-01.jsonl").unlink()
    (reg / "okx_eth" / "2027-01-20.jsonl").unlink()
    _perdidos(reg / "okx_eth", "2027-01-20")
    msgs = []
    assert s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                   log=msgs.append) == {}
    assert len(msgs) == 1 and msgs[0].startswith(
        "::error::Estudio 55 H55a: muestra incompleta (menos de 300 operaciones y el 2027-01-25 aún no está "
        "registrado). No se evaluó. El 2027-01-25 ya terminó y lleva 15 días de atraso. Si la fuente"), msgs
    assert "2026-12-01" not in msgs[0]


@pytest.mark.parametrize("dia,atraso", [("2026-10-26", 85), ("2026-12-01", 49), ("2027-01-15", 4), ("2027-01-16", 3),
                                        ("2027-01-18", 1)])
def test_missing_first_middle_or_last_day_blocks_with_the_shared_notice(tmp_path, dia, atraso):
    """Falta el archivo del primer día, de uno intermedio o del último de la base: no se evalúa (ítem 54) y el mensaje
    es el aviso común de research/dias_perdidos.py, con el atraso del día más viejo; «::error::» solo con más de 3
    días (con 3 todavía no, con 4 sí)."""
    reg = _registro(tmp_path / "r", saltar=pd.Timestamp(dia, tz="UTC"), carpetas=("okx_eth",))
    msgs = []
    assert s55.run("H55a", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=msgs.append) == {}
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 55 H55a", [dia], HOY)]
    assert ("faltan 1 días en el registro (" + dia + ")") in msgs[0]
    assert ("lleva " + str(atraso) + " días de atraso") in msgs[0]
    assert msgs[0].startswith("::error::") == (atraso > 3)
    assert not (tmp_path / "out").exists()


def test_registry_ending_on_2027_01_18_is_evaluated_on_2027_01_19(tmp_path):
    """La base termina el 2027-01-18: con archivos hasta ese día justo, se evalúa el 2027-01-19 a las 00:00 UTC (no se
    exige el archivo del 2027-01-19 ni se espera más)."""
    reg = _registro(tmp_path / "r", dias=85, carpetas=("okx_eth",))
    a = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-01-19", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["muestra"] == "base" and a["operaciones"] == 85 * 6
    assert a["ventanas_periodo"] == ["2026-10-26", "2027-01-18"]


def test_extended_sample_is_evaluated_from_00_00_of_the_next_day(tmp_path):
    """Muestra ampliada hasta el 2027-02-02: un segundo antes del 2027-02-03 00:00 UTC todavía «no antes»; a las 00:00
    se evalúa."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, carpetas=("okx_eth",))
    msgs = []
    assert s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-02 23:59:59", tz="UTC"), n_boot=200,
                   log=msgs.append) == {}
    assert msgs == ["Estudio 55 H55a: la muestra termina el 2027-02-02; no antes. No se evaluó."]
    a = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-03", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["muestra"] == "ampliada" and a["ventanas_periodo"][1] == "2027-02-02"


def test_window_starting_exactly_at_2026_10_26_00_00_counts(tmp_path):
    """Filtro «ventana ≥ 2026-10-26 00:00» (docstring de `cargar`; pre-registro: «todas las ventanas de 5 min del
    2026-10-26 al 2027-01-18»). En el registro real esa ventana no aparece: se decide el 2026-10-25 a las 23:59:50 y va
    en el archivo de ese día, que no existe, así que la muestra empieza a las 00:05 (nota del 2026-12-06). Tampoco es un
    ejemplo del entrenamiento: el modelo congelado solo usó ventanas cuyo resultado se conocía antes del 2026-10-26
    (live/okx_eventos.py, `known`). Si apareciera en el registro, cuenta (hallazgo B-2)."""
    reg = tmp_path / "okx_eth"
    reg.mkdir()
    base = {"lado": "Up", "p": 0.56, "ev_accion": 0.03, "fuente": "oficial", "horario_usuario": False,
            "resultado": "gana"}
    (reg / "2026-10-25.jsonl").write_text(
        json.dumps({**base, "ventana": "2026-10-25T23:55:00+00:00", "instrumento": "antes"}) + "\n"
        + json.dumps({**base, "ventana": "2026-10-26T00:00:00+00:00", "instrumento": "medianoche"}) + "\n")
    (reg / "2026-10-26.jsonl").write_text(
        json.dumps({**base, "ventana": "2026-10-26T00:05:00+00:00", "instrumento": "primera"}) + "\n")
    assert list(s55.cargar("okx_eth", tmp_path)["instrumento"]) == ["medianoche", "primera"]
    # Registro como el real (empieza el 2026-10-26): la ventana de las 00:00 iría en el archivo del 25, que no existe.
    real = _registro_medianoche(tmp_path / "real", [s55.INICIO + pd.Timedelta(minutes=5 * i) for i in range(3)],
                                hasta="2026-10-26")
    assert s55.cargar("okx_eth", real)["ventana"].min() == s55.INICIO + pd.Timedelta(minutes=5)


def _intervalo_por_semana(g, semanas, n_boot, seed=55):
    """Réplica independiente del intervalo bilateral de 97,5 % remuestreando semanas completas."""
    codes, uniq = pd.factorize(semanas)
    sums = np.bincount(codes, weights=g, minlength=len(uniq))
    cnts = np.bincount(codes, minlength=len(uniq)).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(uniq), size=(n_boot, len(uniq)))
    return list(np.quantile(sums[idx].sum(axis=1) / cnts[idx].sum(axis=1), [0.0125, 0.9875]))


def _semana_iso(t):
    iso = pd.DatetimeIndex(t).isocalendar()
    return (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()


def test_monday_midnight_window_belongs_to_the_iso_week_it_starts():
    """La semana del remuestreo es la del INICIO de la ventana (nota del 2026-12-05/06): la ventana del lunes 00:00 es
    de la semana nueva, aunque se decidió el domingo a las 23:59:50. Hallazgo B-2: usar la semana de «ventana − 1 min»
    solo cambia esas ventanas, así que hay que construirlas."""
    filas = {"lado": "Up", "p": 0.56, "ev_accion": 0.03, "fuente": "oficial", "horario_usuario": False}
    # (a) 40 ventanas del lunes 2 al domingo 8 de noviembre (2026-W45) y una sola el lunes 9 a las 00:00 (2026-W46)
    v = [pd.Timestamp("2026-11-02 00:05", tz="UTC") + pd.Timedelta(hours=4 * i) for i in range(40)]
    v.append(pd.Timestamp("2026-11-09 00:00", tz="UTC"))
    df = pd.DataFrame({"ventana": v, "instrumento": [f"i{i}" for i in range(41)], **filas,
                       "resultado": ["gana" if i % 2 else "pierde" for i in range(41)]})
    assert s55.evaluar(df, n_boot=200)["semanas"] == 2
    # (b) 13 semanas con una ventana cada 6 h, incluida la de cada lunes 00:00 (todas «pierde»): el intervalo es el de
    # la réplica por semana ISO del inicio; con la semana de «ventana − 1 min» sería otro.
    v = pd.DatetimeIndex([s55.INICIO + pd.Timedelta(hours=6 * (i + 1)) for i in range(13 * 28)])
    lunes = (v.dayofweek == 0) & (v.hour == 0)
    assert lunes.sum() == 13  # del 2026-11-02 al 2027-01-25 (esta última, sola en su semana)
    gana = (np.random.default_rng(4).uniform(size=len(v)) < 0.58) & ~lunes
    df = pd.DataFrame({"ventana": v, "instrumento": [f"i{i}" for i in range(len(v))], **filas,
                       "resultado": np.where(gana, "gana", "pierde")})
    g = np.where(gana, 1 - s55.COSTO, -s55.COSTO)
    bien = _intervalo_por_semana(g, _semana_iso(v), 2000)
    mal = _intervalo_por_semana(g, _semana_iso(v - pd.Timedelta(minutes=1)), 2000)
    assert abs(bien[0] - mal[0]) > 1e-6  # primero: con estos datos la semana de «ventana − 1 min» cambia el intervalo
    rep = s55.evaluar(df, n_boot=2000, seed=55)
    assert rep["ev_ic_97_5"][0] == pytest.approx(bien[0], abs=1e-12)
    assert rep["ev_ic_97_5"][1] == pytest.approx(bien[1], abs=1e-12)


def test_binomial_frontier_179_of_304_uses_the_exact_cost():
    """Hallazgo B-3: con 179 de 304 la binomial unilateral da p = 0,025032 frente al costo exacto 0,531232
    (0,52 + 0,045 · 0,52 · 0,48) y NO pasa α = 0,025; frente al 0,5312 redondeado daría 0,024967 y pasaría. El código
    está bien y este caso tiene que seguir sin pasar."""
    assert binomtest(179, 304, 0.5312, alternative="greater").pvalue < 0.025  # primero: la frontera existe
    rep = s55.evaluar(_df(179, 304), n_boot=200)
    assert rep["p_binomial"] == pytest.approx(0.025032, abs=1e-6)
    assert rep["criterios"]["binomial_p_menor_0025"] is False and rep["pasa"] is False


def test_wilson_frontiers_pin_z_1_959964_and_the_exact_cost():
    """Criterio 3 (Wilson bilateral 95 % > 53,12 %) con z = 1,959964 (`Z95`, código del 2026-12-05) y el costo exacto
    0,531232. Hallazgo B-2: entre 300 y 5 000 operaciones hay 6 tamaños donde z = 1,96 cambia el veredicto; con 995 de
    1 795 el límite inferior es 0,5312322 con z = 1,959964 (pasa) y 0,5312317 con z = 1,96 (no pasaría). Con 267 de 463
    el límite es 0,531219: pasaría frente al 0,5312 redondeado, pero no frente a 0,531232."""
    assert s55.Z95 == 1.959964
    lo_z, lo_196 = wilson_metrics(995, 1795, z=1.959964)[0], wilson_metrics(995, 1795, z=1.96)[0]
    assert lo_196 <= s55.COSTO < lo_z  # primero: la frontera existe
    assert s55.wilson(995, 1795)[0] == pytest.approx(lo_z, abs=1e-15)
    assert s55.evaluar(_df(995, 1795), n_boot=200)["criterios"]["wilson_mayor_equilibrio"] is True
    assert 0.5312 < wilson_metrics(267, 463, z=1.959964)[0] <= s55.COSTO
    assert s55.evaluar(_df(267, 463), n_boot=200)["criterios"]["wilson_mayor_equilibrio"] is False


def test_exactly_300_operations_that_fail_get_the_plain_no_confirma(tmp_path):
    """Con 300 operaciones justas (mínimo cumplido) que no pasan los demás criterios, el veredicto es «NO CONFIRMA», sin
    la coletilla de «menos de 300 operaciones hasta el tope»."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=110, carpetas=("okx_eth",), resultado="pierde")
    a = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["operaciones"] == 300 and a["criterios"]["min_300"] is True and a["veredicto"] == "NO CONFIRMA"


def test_informative_block_official_user_hours_price_051_and_sides():
    """Lo informativo del pre-registro (solo resultado oficial, horario del usuario, comprando a 0,51) y de la nota del
    2026-12-05 (al alza y a la baja por separado), solo con filas «gana»/«pierde»; no entra en los criterios."""
    df = _df(4, 8)
    df["resultado"] = ["gana", "gana", "pierde", "gana", "pierde", "pierde", "gana", "pierde"]
    df["fuente"] = ["oficial"] * 5 + ["reconstruido"] * 3
    df["horario_usuario"] = [True, False, True, False, False, False, False, False]
    df["lado"] = ["Up", "Up", "Up", "Down", "Down", "Up", "Up", "Up"]
    sin = df.iloc[:1].assign(resultado=None, fuente=None, instrumento="sin")  # sin resultado: no entra
    rep = s55.evaluar(pd.concat([df, sin], ignore_index=True), n_boot=200)
    info = rep["informativo"]
    assert rep["operaciones"] == 8 and rep["sin_resultado"] == 1
    assert info["solo_oficial"]["operaciones"] == 5 and info["solo_oficial"]["acierto"] == pytest.approx(0.6)
    assert info["horario_usuario"]["operaciones"] == 2 and info["horario_usuario"]["acierto"] == pytest.approx(0.5)
    assert info["horario_usuario"]["ev_por_accion"] == pytest.approx(0.5 - s55.COSTO)
    c051 = 0.51 + 0.045 * 0.51 * 0.49
    assert info["comprando_a_051"]["costo"] == pytest.approx(c051)
    assert info["comprando_a_051"]["ev_por_accion"] == pytest.approx(0.5 - c051)
    assert info["al_alza"]["operaciones"] == 6 and info["al_alza"]["acierto"] == pytest.approx(0.5)
    assert info["a_la_baja"]["operaciones"] == 2 and info["a_la_baja"]["acierto"] == pytest.approx(0.5)


def test_exactly_300_in_the_base_close_the_sample_on_2027_01_18():
    """Con 300 operaciones justas antes del 2027-01-19 la muestra es la base («≥ 300»); con 299 y todo registrado se
    amplía hasta el tope sin llegar."""
    df = pd.DataFrame({"ventana": _en_la_base(300), "resultado": "pierde"})
    todos = {f"{d:%Y-%m-%d}" for d in pd.date_range(s55.INICIO, s55.FIN_MAX, freq="D", inclusive="left")}
    assert s55.fin_de_muestra(df, todos) == (s55.FIN_BASE, "base")
    assert s55.fin_de_muestra(df.iloc[1:], todos) == (s55.FIN_MAX, "tope")


def test_pinned_constants_from_the_preregistration_and_the_notes():
    """Valores del pre-registro 1067c6f y de las notas del 2026-12-05/06: cambiarlos rompe esta prueba aunque las demás
    usen otros `n_boot`."""
    assert s55.N_BOOT == 10_000 and s55.SEMILLA == 55 and s55.ALFA == 0.025 and s55.MIN_OPS == 300
    assert s55.MARGEN == 0.02 and s55.K_TOMADOR == 0.045 and s55.Z95 == 1.959964
    assert s55.COSTO == pytest.approx(0.531232, abs=1e-12)
    assert s55.HIPOTESIS == {"H55a": ("okx_eth", "ETHUSDT"), "H55b": ("okx_btc", "BTCUSDT")}
    assert s55.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s55.FIN_BASE == pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: ventanas hasta el 2027-01-18
    assert s55.FIN_MAX == pd.Timestamp("2027-04-27", tz="UTC")  # exclusivo: ampliación como mucho hasta el 2027-04-26


def test_report_numbers_match_an_independent_computation():
    """Acierto, Wilson (z = 1,959964), binomial unilateral, EV por acción y ganancia total con el costo 0,531232, sobre
    las filas «gana»/«pierde» (cálculo independiente del código del estudio)."""
    c = 0.52 + 0.045 * 0.52 * 0.48
    rep = s55.evaluar(_df(170, 300), n_boot=200)
    assert rep["operaciones"] == 300 and rep["acierto"] == pytest.approx(170 / 300)
    assert rep["wilson95"] == pytest.approx(list(wilson_metrics(170, 300, z=1.959964)), abs=1e-12)
    assert rep["p_binomial"] == pytest.approx(binomtest(170, 300, c, alternative="greater").pvalue, abs=1e-12)
    assert rep["ev_por_accion"] == pytest.approx(170 / 300 - c, abs=1e-12)
    assert rep["ganancia_total"] == pytest.approx(170 - 300 * c, abs=1e-9)


# --- auditoría de mutaciones del 2026-12-08 (sondeo independiente; datos 100 % sintéticos) ----------------------------

def test_second_run_says_only_already_evaluated(tmp_path):
    """Evaluación única: la segunda corrida no vuelve a mostrar nada del resultado guardado. Su único mensaje por
    hipótesis es «ya se evaluó (ruta); no se repite.», sin el veredicto ni los criterios."""
    reg = _registro(tmp_path / "r")
    out = tmp_path / "out"
    s55.run("ambas", reg, out, hoy=HOY, n_boot=200, log=lambda *_: None)
    msgs = []
    assert s55.run("ambas", reg, out, hoy=pd.Timestamp("2027-01-21", tz="UTC"), log=msgs.append) == {}
    assert msgs == ["Estudio 55 " + h + ": ya se evaluó (" + str(out / (h + ".json")) + "); no se repite."
                    for h in ("H55a", "H55b")]


@pytest.mark.parametrize("eth,hoy,aviso", [
    # H55a necesita ampliar hasta el 2027-02-02 y ese día aún no termina
    ({"por_dia": 3, "dias": 110}, "2027-02-01",
     "Estudio 55 H55a: la muestra termina el 2027-02-02; no antes. No se evaluó."),
    # a H55a le falta el archivo del 2026-12-01 (aviso común de research/dias_perdidos.py)
    ({"saltar": pd.Timestamp("2026-12-01", tz="UTC")}, "2027-01-20", "faltan"),
    # la ampliación de H55a se detiene en el 2027-01-29, su primer día sin archivo
    ({"por_dia": 3, "dias": 95}, "2027-01-31",
     "Estudio 55 H55a: muestra incompleta (menos de 300 operaciones y el 2027-01-29 aún no está registrado). No se "
     "evaluó. El 2027-01-29 ya terminó y lleva 1 días de atraso."),
])
def test_a_hypothesis_that_must_wait_does_not_stop_the_other(tmp_path, eth, hoy, aviso):
    """Cada hipótesis se evalúa por su cuenta, una sola vez, en cuanto SU muestra está completa (pre-registro y nota del
    2026-12-05): si H55a todavía no se puede evaluar (su muestra aún no termina, le falta un día o su ampliación se
    detuvo), sale su aviso y H55b, completa, se evalúa en la misma corrida con los datos de okx_btc."""
    hoy = pd.Timestamp(hoy, tz="UTC")
    reg = _registro(tmp_path / "r", carpetas=("okx_eth",), **eth)
    _registro(tmp_path / "r", dias=110, seed=9, carpetas=("okx_btc",))
    if aviso == "faltan":
        aviso = dias_perdidos.aviso_faltantes("Estudio 55 H55a", ["2026-12-01"], hoy)
    msgs = []
    res = s55.run("ambas", reg, tmp_path / "out", hoy=hoy, n_boot=200, log=msgs.append)
    assert set(res) == {"H55b"} and len(msgs) == 2 and msgs[0] == aviso, msgs
    assert msgs[1].startswith("Estudio 55 H55b (BTCUSDT): ")
    b = res["H55b"]
    assert b["muestra"] == "base" and b["operaciones"] == 85 * 6 and b["moneda"] == "BTCUSDT"
    assert (tmp_path / "out" / "H55b.json").exists() and not (tmp_path / "out" / "H55a.json").exists()


def test_saved_report_states_exact_cost_alpha_coin_and_period(tmp_path):
    """El informe guardado dice con qué se juzgó cada hipótesis: equilibrio = costo exacto 0,531232 (no el 0,5312
    redondeado; nota del 2026-12-08), α = 0,025 (Bonferroni), su moneda y el periodo de ventanas."""
    reg = _registro(tmp_path / "r")
    s55.run("ambas", reg, tmp_path / "out", hoy=HOY, n_boot=200, log=lambda *_: None)
    for h, sym in (("H55a", "ETHUSDT"), ("H55b", "BTCUSDT")):
        g = json.loads((tmp_path / "out" / (h + ".json")).read_text(encoding="utf-8"))
        assert g["hipotesis"] == h and g["moneda"] == sym
        assert g["equilibrio"] == s55.COSTO == pytest.approx(0.531232, abs=1e-12)
        assert g["alfa"] == 0.025 and g["ventanas_periodo"] == ["2026-10-26", "2027-01-18"]


def test_no_signals_until_the_cap_closes_with_no_confirma(tmp_path):
    """Un modelo puede pasar meses sin señales. Con todos los días registrados y vacíos hasta el 2027-04-26, la
    evaluación única se hace el 2027-04-27 sin romperse: 0 operaciones, muestra «tope» y «NO CONFIRMA (menos de 300
    operaciones hasta el tope)» (pre-registro: si al tope no llega a 300, no confirma)."""
    reg = tmp_path / "okx_eth"
    reg.mkdir()
    for d in pd.date_range(s55.INICIO, s55.FIN_MAX, freq="D", inclusive="left"):
        (reg / f"{d:%Y-%m-%d}.jsonl").write_text("")
    a = s55.run("H55a", tmp_path, tmp_path / "out", hoy=pd.Timestamp("2027-04-27", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["operaciones"] == 0 and a["muestra"] == "tope" and a["ventanas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert a["criterios"]["min_300"] is False and a["pasa"] is False
    assert a["veredicto"] == "NO CONFIRMA (menos de 300 operaciones hasta el tope)"
    assert (tmp_path / "out" / "H55a.json").exists()


def test_date_gate_is_an_error_for_the_queue_not_a_pending_wait(tmp_path, monkeypatch):
    """Nota común del 2026-12-08 (punto 2): la puerta de fecha es un ERROR (una orden puesta antes de su fecha: el
    proceso sale con 1 y la cola la anota como FALLÓ), no «todavía no» (`SinEvaluar`, código 3, que la cola repetiría
    sin avisar). `run` lanza un SystemExit con el mensaje, que la CLI no convierte en 3."""
    real = s55.run
    monkeypatch.setattr(s55, "SALIDA", tmp_path / "out")
    monkeypatch.setattr(s55, "run", lambda h: real(h, tmp_path / "r", tmp_path / "out",
                                                     hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC")))
    with pytest.raises(SystemExit) as e:
        cli.main(["research", "study55"])
    assert not isinstance(e.value, SinEvaluar)
    assert isinstance(e.value.code, str) and "no antes" in e.value.code  # un mensaje, no un número: sale con 1
    assert not (tmp_path / "out").exists()


def test_informative_user_hours_count_only_rows_flagged_true():
    """Informativo «horario del usuario»: solo cuentan las filas con la marca en verdadero; una fila sin la marca (None)
    queda fuera de ese horario (`fillna(False)`), no dentro."""
    df = _df(4, 8)
    df["horario_usuario"] = pd.Series([True, None, False, None, True, False, None, False], dtype=object)
    info = s55.evaluar(df, n_boot=200)["informativo"]["horario_usuario"]
    assert info["operaciones"] == 2
    assert info["acierto"] == pytest.approx(float((df["resultado"].iloc[[0, 4]] == "gana").mean()))


def test_result_does_not_depend_on_row_order_in_the_files(tmp_path):
    """`cargar` ordena por ventana, así que el informe no depende del orden de las filas en los archivos. Importa por el
    remuestreo: `block_bootstrap_mean` numera las semanas por orden de aparición, y con las filas al revés (aquí, todas
    en el primer archivo y en orden inverso; los demás días vacíos) la semilla 55 caería en otras semanas."""
    r1 = _registro(tmp_path / "r1", acierto=0.56, dias=85, seed=2, carpetas=("okx_eth",))
    filas = [ln for f in sorted((r1 / "okx_eth").glob("*.jsonl")) for ln in f.read_text().splitlines()]
    r2 = tmp_path / "r2" / "okx_eth"
    r2.mkdir(parents=True)
    for f in sorted((r1 / "okx_eth").glob("*.jsonl")):
        (r2 / f.name).write_text("")
    (r2 / "2026-10-26.jsonl").write_text("".join(ln + "\n" for ln in reversed(filas)))
    g = np.array([1 - s55.COSTO if json.loads(ln)["resultado"] == "gana" else -s55.COSTO for ln in filas])
    sem = _semana_iso(pd.DatetimeIndex([pd.Timestamp(json.loads(ln)["ventana"]) for ln in filas]))
    assert abs(_intervalo_por_semana(g, sem, 300)[0] - _intervalo_por_semana(g[::-1], sem[::-1], 300)[0]) > 1e-6
    a1 = s55.run("H55a", tmp_path / "r1", tmp_path / "o1", hoy=HOY, n_boot=300, log=lambda *_: None)["H55a"]
    a2 = s55.run("H55a", tmp_path / "r2", tmp_path / "o2", hoy=HOY, n_boot=300, log=lambda *_: None)["H55a"]
    assert {k: v for k, v in a1.items() if k != "evaluado"} == {k: v for k, v in a2.items() if k != "evaluado"}


def test_cli_exit_code_for_one_hypothesis_looks_at_that_hypothesis(tmp_path, monkeypatch):
    """`tbot research study55 --hipotesis H55x` sale con 0 solo si existe el resultado de ESA hipótesis: con una hecha y
    la otra pendiente, pedir la pendiente da 3 (la cola deja la orden en [pendientes] y la repite; ítem 65)."""
    llamadas = []
    monkeypatch.setattr(s55, "SALIDA", tmp_path)
    monkeypatch.setattr(s55, "run", lambda h: llamadas.append(h) or {})
    for hecha, otra in (("H55a", "H55b"), ("H55b", "H55a")):
        for f in tmp_path.glob("*.json"):
            f.unlink()
        (tmp_path / (hecha + ".json")).write_text("{}", encoding="utf-8")
        assert cli.main(["research", "study55", "--hipotesis", hecha]) == 0
        assert cli.main(["research", "study55", "--hipotesis", otra]) == cli.NADA_EVALUADO == 3
    assert llamadas == ["H55a", "H55b", "H55b", "H55a"]


# --- revisión independiente del 2026-12-09: días perdidos de FUERA de la muestra ------------------------------------
# Ninguna prueba ponía en perdidos.txt un día posterior al final de la muestra: llevar el final de la ventana de
# `perdidos_en` a FIN_MAX (el fin de abril) o a 2099 pasaba toda la batería (nota común 6 de docs/01 y regla 2 de
# docs/10: el informe lista solo los días perdidos «de su muestra», que termina donde la deja la ampliación).

def _declarar_sin_archivo(carpeta, *dias):
    """Un día perdido no tiene archivo (así lo declara el registro diario): se borra el del registro sintético y se
    anota en `perdidos.txt`."""
    for d in dias:
        (carpeta / f"{d}.jsonl").unlink(missing_ok=True)
    _perdidos(carpeta, *dias)


def test_each_report_lists_only_the_lost_days_of_its_own_sample(tmp_path):
    """Registro de 183 días (hasta el 2027-04-26): okx_eth con 6 operaciones por día (H55a cierra en la base, el
    2027-01-18) y okx_btc con 1 (H55b llega al tope, el 2027-04-26). La evaluación se retrasa hasta el 2027-05-20 y el
    registro diario declaró perdidos días distintos en cada carpeta: uno ANTERIOR al inicio, uno dentro de las dos
    muestras, uno entre la base y el tope (en okx_eth, el 2027-01-19, justo después de su final) y dos posteriores al
    tope (el 2027-04-27, justo después). Cada informe, y su archivo, nombra exactamente los de SU muestra y de SU
    carpeta."""
    reg = _registro(tmp_path / "r", por_dia=6, dias=183, carpetas=("okx_eth",))
    _registro(tmp_path / "r", por_dia=1, dias=183, carpetas=("okx_btc",), seed=1)
    _declarar_sin_archivo(reg / "okx_eth", "2026-10-25", "2026-12-01", "2027-01-19", "2027-04-27", "2027-05-03")
    _declarar_sin_archivo(reg / "okx_btc", "2026-10-20", "2026-11-15", "2027-02-01", "2027-04-27", "2027-05-05")
    res = s55.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-20", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    a, b = res["H55a"], res["H55b"]
    assert a["muestra"] == "base" and a["ventanas_periodo"] == ["2026-10-26", "2027-01-18"]
    assert b["muestra"] == "tope" and b["ventanas_periodo"] == ["2026-10-26", "2027-04-26"]
    assert b["operaciones"] == 183 - 2  # los dos perdidos de su muestra, sin señales
    esperado = {"H55a": ["2026-12-01"], "H55b": ["2026-11-15", "2027-02-01"]}
    for h, dias in esperado.items():
        assert res[h]["dias_perdidos"] == dias, h
        assert json.loads((tmp_path / "out" / f"{h}.json").read_text(encoding="utf-8"))["dias_perdidos"] == dias, h


def test_extended_report_leaves_out_the_lost_days_after_its_end(tmp_path):
    """Ampliación con 3 operaciones por día y el 2027-01-25 perdido: la 300.ª operación cae el 2027-02-03 (como en
    test_lost_day_in_the_extension_counts_as_a_day_without_signals). Con la evaluación retrasada al 2027-02-25, el
    registro diario declaró perdidos también el 2027-02-04 (el día siguiente al final) y el 2027-02-10, y hay uno
    ANTERIOR al inicio: el informe solo nombra el 2027-01-25."""
    reg = _registro(tmp_path / "r", por_dia=3, dias=120, carpetas=("okx_eth",))
    _declarar_sin_archivo(reg / "okx_eth", "2026-10-25", "2027-01-25", "2027-02-04", "2027-02-10")
    a = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-25", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["ventanas_periodo"] == ["2026-10-26", "2027-02-03"] and a["dias_perdidos"] == ["2027-01-25"]
    assert json.loads((tmp_path / "out" / "H55a.json").read_text(encoding="utf-8"))["dias_perdidos"] == ["2027-01-25"]


# --- verificación independiente del 2026-12-12 (verif-dp): los extremos de cada muestra y el orden --------------------

def test_reports_include_both_edges_of_their_own_sample_in_date_order(tmp_path):
    """Días perdidos en los extremos de cada muestra, distintos en cada carpeta y con perdidos.txt en orden inverso:
    okx_eth (H55a, base) el 2026-10-26 y el 2027-01-18; okx_btc (H55b, tope) el 2026-10-26 y el 2027-04-26. El día
    siguiente a cada final (2027-01-19 en okx_eth, 2027-04-27 en okx_btc) no se lista; los informes van ordenados."""
    reg = _registro(tmp_path / "r", por_dia=6, dias=183, carpetas=("okx_eth",))
    _registro(tmp_path / "r", por_dia=1, dias=183, carpetas=("okx_btc",), seed=1)
    _declarar_sin_archivo(reg / "okx_eth", "2027-01-19", "2027-01-18", "2026-12-01", "2026-10-26", "2026-10-25")
    _declarar_sin_archivo(reg / "okx_btc", "2027-04-27", "2027-04-26", "2027-02-01", "2026-10-26", "2026-10-20")
    res = s55.run("ambas", reg, tmp_path / "out", hoy=pd.Timestamp("2027-05-20", tz="UTC"), n_boot=200,
                  log=lambda *_: None)
    a, b = res["H55a"], res["H55b"]
    assert a["muestra"] == "base" and b["muestra"] == "tope" and b["operaciones"] == 183 - 3
    esperado = {"H55a": ["2026-10-26", "2026-12-01", "2027-01-18"], "H55b": ["2026-10-26", "2027-02-01", "2027-04-26"]}
    for h, dias in esperado.items():
        assert res[h]["dias_perdidos"] == dias, h
        assert json.loads((tmp_path / "out" / f"{h}.json").read_text(encoding="utf-8"))["dias_perdidos"] == dias, h


def test_extended_sample_whose_last_day_is_lost_lists_it(tmp_path):
    """La 300.ª operación es la ventana del 2027-01-22 00:00, que va en el archivo del 2027-01-21 (se decide a las
    23:59:50 del día anterior), y el 2027-01-22 está perdido: la muestra ampliada termina ese día, así que ese día
    perdido es de su muestra y el informe lo lista; el 2027-01-23 (perdido también), no."""
    ventanas = _en_la_base(299) + [s55.FIN_BASE + pd.Timedelta(days=3)]  # 2027-01-22 00:00, en el archivo del 21
    reg = _registro_medianoche(tmp_path / "r", ventanas, hasta="2027-02-10")
    _declarar_sin_archivo(reg / "okx_eth", "2027-01-23", "2027-01-22")
    a = s55.run("H55a", reg, tmp_path / "out", hoy=pd.Timestamp("2027-02-11", tz="UTC"), n_boot=200,
                log=lambda *_: None)["H55a"]
    assert a["muestra"] == "ampliada" and a["operaciones"] == 300
    assert a["ventanas_periodo"] == ["2026-10-26", "2027-01-22"] and a["dias_perdidos"] == ["2027-01-22"]
    assert json.loads((tmp_path / "out" / "H55a.json").read_text(encoding="utf-8"))["dias_perdidos"] == ["2027-01-22"]
