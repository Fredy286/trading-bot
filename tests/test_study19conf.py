"""Evaluador de la confirmación del Estudio 19 con datos sintéticos (nunca lee el registro real).

Las pruebas de la sección «revisión del 2026-12-09 (regla 4 de docs/10)» fijan lo que una revisión independiente halló
sin proteger: las constantes del pre-registro y de su nota (α = 0,0125, equilibrio 1/1,87, ≥ 300 operaciones, meses con
≥ 50, margen 0,02, pago del 87 %, 10 000 remuestreos, semilla 19, modelo congelado y ventana); `evaluar` frente a una
réplica escrita aquí (acierto sin empates, binomial exacta con enteros, Wilson de libro con z = 1,96, EV +0,87 / −1 / 0
y el remuestreo de semanas ISO completas con cuantiles 0,625 % y 99,375 %); la frontera de cada criterio con valores
calculados a mano; las filas sin resultado; la selección; la puerta de fecha y la segunda corrida sin leer ni
recalcular nada; la marca `en_registro` que pone `run` y los días perdidos de fuera de la ventana (hallazgo E19-3).
"""

import inspect
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import dias_perdidos
from tradingbot.research import study19conf as s19

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _filas(dia: str, gana_cada: int = 2) -> list[dict]:
    """Una señal por cada vela de cuarto de hora (t.minute ≡ 13 mód 15) y otra fuera; ev85 bajo en la mitad."""
    out = []
    for i, t in enumerate(pd.date_range(dia, periods=1440, freq="min", tz="UTC")):
        if t.minute % 15 not in (13, 3):
            continue
        cuarto = t.minute % 15 == 13
        res = "gana" if (i // 15) % gana_cada else ("empate" if i % 7 == 0 else "pierde")
        ev85 = 0.05 if (i // 15) % 2 else 0.01
        out.append({"vela": t.isoformat(), "lado": "CALL", "p": 0.61 if ev85 > 0.02 else 0.56, "ev85": ev85,
                    "ev87": ev85 + 0.01, "umbral_060": ev85 > 0.02, "cuarto_hora": cuarto, "resultado": res,
                    "modelo": s19.MODELO})
    return out


def _calc(dia: str):
    """Como `recalcular`: (filas al 87 %, velas que elige el registro con su filtro del 85 %)."""
    filas = _filas(dia)
    return filas, {r["vela"] for r in filas if r["ev85"] >= 0.02}


def _registro(tmp_path, perdidos=(), sin_archivo=(), con_archivo_tardio=()):
    """Registro sintético: un archivo por día con las velas del 85 %; `perdidos` declarados en perdidos.txt (sin
    archivo, salvo los de `con_archivo_tardio`); `sin_archivo`: días que faltan sin declarar."""
    reg = tmp_path / "reg"
    reg.mkdir()
    for d in s19.dias():
        if d in sin_archivo or (d in perdidos and d not in con_archivo_tardio):
            continue
        vel = [r for r in _filas(d) if r["ev85"] >= 0.02]
        (reg / f"{d}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in vel), encoding="utf-8")
    if perdidos:
        (reg / dias_perdidos.ARCHIVO).write_text(dias_perdidos.CABECERA + "".join(f"{d}\n" for d in perdidos),
                                                 encoding="utf-8")
    return reg


def test_refuses_before_the_seal(tmp_path):
    with pytest.raises(SystemExit) as exc:  # carpeta del registro de prueba: nunca la real (results/registro/btc)
        s19.run(salida=tmp_path / "c.json", registro_dir=tmp_path / "reg",
                hoy=pd.Timestamp("2027-01-18 23:00", tz="UTC"), calcular=_falla, log=_falla)
    assert isinstance(exc.value.code, str) and "sellado" in exc.value.code


def test_selection_uses_quarter_and_ev87_not_ev85():
    df = pd.DataFrame(_filas("2026-11-02"))
    sel = s19.seleccionar(df)
    assert len(sel) == 96 and sel["cuarto_hora"].all()  # 96 cuartos de hora, también los de ev85 < 0,02
    df.loc[df.index[df["cuarto_hora"]][0], "modelo"] = "otro"  # una vela de cuarto de hora con otro modelo: fuera
    assert len(s19.seleccionar(df)) == 95


def test_evaluate_passes_a_strong_edge_and_fails_a_coin():
    rng = np.random.default_rng(0)
    filas = []
    for d in s19.dias():
        for r in _filas(d):
            if r["cuarto_hora"]:
                r["resultado"] = "gana" if rng.random() < 0.62 else "pierde"
            filas.append(r)
    rep = s19.evaluar(pd.DataFrame(filas), n_boot=300)
    assert rep["operaciones"] == 96 * len(s19.dias()) and rep["pasa"], rep["criterios"]
    for r in filas:
        if r["cuarto_hora"]:
            r["resultado"] = "gana" if rng.random() < 0.50 else "pierde"
    rep = s19.evaluar(pd.DataFrame(filas), n_boot=300)
    assert not rep["pasa"] and not rep["criterios"]["binomial"]


def test_run_checks_parity_with_the_registry_and_runs_once(tmp_path):
    reg = _registro(tmp_path)
    out = tmp_path / "c.json"
    rep = s19.run(salida=out, registro_dir=reg, hoy=HOY, n_boot=100, calcular=_calc, log=lambda *_: None)
    assert out.exists() and rep["veredicto"] in ("CONFIRMA", "NO CONFIRMA")
    assert rep["paridad_con_registro"]["dias"] == len(s19.dias()) and rep["dias_perdidos"] == []
    assert s19.run(salida=out, registro_dir=reg, hoy=HOY, calcular=_calc, log=lambda *_: None) is None
    # si el recálculo no coincide con el registro, no se evalúa (error: código 1)
    (reg / "2026-11-02.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        s19.run(salida=tmp_path / "d.json", registro_dir=reg, hoy=HOY, calcular=_calc, log=lambda *_: None)
    assert isinstance(exc.value.code, str) and "2026-11-02" in exc.value.code and "no coincide" in exc.value.code
    assert not (tmp_path / "d.json").exists()


def test_missing_binance_day_stops_everything(tmp_path):
    """Binance sin un día que el registro sí tiene: error a la vista (código 1), no una espera."""
    def falta(d):
        raise FileNotFoundError("Binance aún no publica 1s")

    reg = _registro(tmp_path)
    with pytest.raises(SystemExit) as exc:
        s19.run(salida=tmp_path / "c.json", registro_dir=reg, hoy=HOY, calcular=falta, log=lambda *_: None)
    assert isinstance(exc.value.code, str) and "Binance" in exc.value.code
    assert not (tmp_path / "c.json").exists()


def test_queue_accepts_conf_orders():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("cola", Path(__file__).parents[1] / "scripts" / "cola_estudios.py")
    cola = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cola)
    assert cola.ORDEN.match("tbot research study19conf") and cola.ORDEN.match("tbot research study62")
    assert not cola.ORDEN.match("tbot research study19conf; rm -rf /")


# --- sesión local del 2026-12-09 (precisión en docs/01, tras la nota de la rutina; docs/04, ítem 67) ------------------


def test_parity_uses_the_registry_choice_not_the_rounded_ev(tmp_path):
    """Una vela con EV al 85 % de 0,019996 se guarda como 0.02, pero el registro no la elige. La paridad compara con la
    elección del registro (recalculada con su mismo filtro), no con el EV redondeado: no es una diferencia."""
    frontera = {}

    def calc(dia):
        filas, del85 = _calc(dia)
        f = next(r for r in filas if r["ev85"] < 0.02)
        f["ev85"] = 0.02  # redondeado; sin redondear quedaba por debajo de 0,02 y el registro no la eligió
        frontera[dia] = f["vela"]
        return filas, del85

    reg = _registro(tmp_path)
    rep = s19.run(salida=tmp_path / "c.json", registro_dir=reg, hoy=HOY, n_boot=50, calcular=calc,
                  log=lambda *_: None)
    assert rep is not None and len(frontera) == len(s19.dias())
    # la regla de la rutina (EV guardado ≥ 0,02) la habría dado por distinta del registro en todos los días
    filas, del85 = calc("2026-11-02")
    redondeo = {r["vela"] for r in filas if float(r["ev85"]) >= s19.MARGEN - 1e-9}
    assert redondeo - del85 == {frontera["2026-11-02"]}
    assert s19.paridad(filas, del85, s19._leer_registro(reg / "2026-11-02.jsonl"))["coinciden"]


def test_parity_fails_if_the_registry_choice_differs_or_leaves_the_87_policy(tmp_path):
    reg = _registro(tmp_path)
    filas, del85 = _calc("2026-11-02")
    registrado = s19._leer_registro(reg / "2026-11-02.jsonl")
    assert s19.paridad(filas, del85, registrado)["coinciden"]
    otra = sorted(del85)[0]
    par = s19.paridad(filas, del85 - {otra}, registrado)
    assert not par["coinciden"] and par["solo_registro"] == 1
    par = s19.paridad([r for r in filas if r["vela"] != otra], del85, registrado)
    assert not par["coinciden"] and par["fuera_del_87"] == 1


def test_a_lost_day_is_neither_recalculated_nor_compared_and_is_listed(tmp_path):
    perdido = "2026-12-25"
    reg = _registro(tmp_path, perdidos=[perdido])
    llamadas = []

    def calc(dia):
        llamadas.append(dia)
        return _calc(dia)

    rep = s19.run(salida=tmp_path / "c.json", registro_dir=reg, hoy=HOY, n_boot=50, calcular=calc,
                  log=lambda *_: None)
    assert perdido not in llamadas and len(llamadas) == len(s19.dias()) - 1
    assert rep["dias_perdidos"] == [perdido] and rep["paridad_con_registro"]["dias"] == len(s19.dias()) - 1
    assert rep["operaciones"] == 96 * (len(s19.dias()) - 1)
    assert rep["por_dia"] == pytest.approx(96.0)  # sobre los días evaluados, no sobre los 85


def test_a_lost_day_whose_file_appears_later_is_still_skipped(tmp_path):
    perdido = "2026-12-25"
    reg = _registro(tmp_path, perdidos=[perdido], con_archivo_tardio=[perdido])
    (reg / f"{perdido}.jsonl").write_text("{\"vela\": \"no-se-lee\"}\n", encoding="utf-8")  # no coincidiría
    llamadas = []
    rep = s19.run(salida=tmp_path / "c.json", registro_dir=reg, hoy=HOY, n_boot=50,
                  calcular=lambda d: llamadas.append(d) or _calc(d), log=lambda *_: None)
    assert rep is not None and perdido not in llamadas and rep["dias_perdidos"] == [perdido]


def test_a_missing_registry_day_waits_without_downloading(tmp_path):
    reg = _registro(tmp_path, sin_archivo=["2027-01-18"])
    llamadas, avisos = [], []
    out = s19.run(salida=tmp_path / "c.json", registro_dir=reg, hoy=HOY, calcular=lambda d: llamadas.append(d),
                  log=avisos.append)
    assert out is None and llamadas == [] and not (tmp_path / "c.json").exists()
    assert len(avisos) == 1 and "2027-01-18" in avisos[0] and "faltan 1 días" in avisos[0]


def test_cli_exit_codes(tmp_path, monkeypatch):
    """3 mientras no exista la salida (la cola repite la orden); 0 cuando existe; un SystemExit con mensaje (fecha,
    paridad, Binance) sale tal cual: código 1, FALLÓ en la cola."""
    from tradingbot import cli

    salida = tmp_path / "estudio19" / "confirmacion.json"
    monkeypatch.setattr(s19, "SALIDA", salida)
    llamadas = []
    monkeypatch.setattr(s19, "run", lambda: llamadas.append(1))
    assert cli.main(["research", "study19conf"]) == 3
    salida.parent.mkdir()
    salida.write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study19conf"]) == 0 and len(llamadas) == 2

    def sellado():
        raise SystemExit("Estudio 19: el registro está sellado; la confirmación se evalúa desde el 2027-01-19.")

    monkeypatch.setattr(s19, "run", sellado)
    with pytest.raises(SystemExit) as exc:
        cli.main(["research", "study19conf"])
    assert isinstance(exc.value.code, str) and "Estudio 19" in exc.value.code


def test_recalcular_uses_the_same_btc_day_twice_with_the_frozen_model(monkeypatch):
    from tradingbot.live import registro

    modelo = {"model_id": s19.MODELO}
    monkeypatch.setattr(s19, "_modelo", lambda: modelo)
    llamadas = []

    def btc_day(dia, bundle=None, pago_filtro=0.85):
        llamadas.append((dia, bundle is modelo, pago_filtro))
        filas = _filas(dia)
        return filas if pago_filtro == 0.87 else [r for r in filas if r["ev85"] >= 0.02]

    monkeypatch.setattr(registro, "btc_day", btc_day)
    filas, del85 = s19.recalcular("2026-11-02")
    assert sorted(llamadas, key=lambda c: c[2]) == [("2026-11-02", True, 0.85), ("2026-11-02", True, 0.87)]
    assert len(filas) == len(_filas("2026-11-02")) and del85 == _calc("2026-11-02")[1]


def test_another_model_is_an_error(monkeypatch):
    from tradingbot.live import registro

    s19._modelo.cache_clear()
    monkeypatch.setattr(registro, "load_bundle", lambda: {"model_id": "otro"})
    try:
        with pytest.raises(SystemExit) as exc:
            s19._modelo()
        assert isinstance(exc.value.code, str) and "otro" in exc.value.code
    finally:
        s19._modelo.cache_clear()


def test_informative_subsets_use_the_exact_marks():
    """p ≥ 0,60 con `umbral_060` (no con la p redondeada) y «EV ≥ 0,02 al 85 %» con la elección del registro."""
    filas = []
    for d in s19.dias()[:7]:
        for r in _filas(d):
            r["p"] = 0.6  # redondeada: la marca exacta decide
            filas.append(r)
    df = pd.DataFrame(filas)
    df["en_registro"] = False
    rep = s19.evaluar(df, n_boot=50, n_dias=7)
    sel = s19.seleccionar(df)
    assert rep["informativo"]["p_ge_060"]["operaciones"] == int(sel["umbral_060"].sum()) > 0
    assert rep["informativo"]["subconjunto_ev85"]["operaciones"] == 0  # la marca manda sobre el EV guardado
    df["en_registro"] = True
    assert s19.evaluar(df, n_boot=50, n_dias=7)["informativo"]["subconjunto_ev85"]["operaciones"] == len(sel)


def test_all_ties_gives_no_verdict_but_counts_operations():
    filas = [dict(r, resultado="empate") for d in s19.dias()[:5] for r in _filas(d)]
    rep = s19.evaluar(pd.DataFrame(filas), n_boot=50)
    assert rep["operaciones"] == 96 * 5 and not rep["pasa"]
    assert rep["criterios"]["min_300"] and not any(v for k, v in rep["criterios"].items() if k != "min_300")


# --- revisión del 2026-12-09 (regla 4 de docs/10): constantes, réplica independiente y fronteras --------------------
#
# Todo con datos sintéticos. Los valores «a mano» salen de fórmulas escritas aquí, no del código del estudio:
# - binomial: cola exacta con enteros, P(X ≥ k) con X ~ Binomial(n, 100/187) (1/1,87 = 100/187);
# - Wilson: fórmula de libro con z = 1,96, el z por defecto de `metrics.wilson`, que es el que usó el desarrollo del
#   Estudio 19 (`study18._evaluate`; regla 1 de docs/10) y el que usa el evaluador (z = 1,959964 es solo del 55);
# - remuestreo: semanas ISO completas (año y semana ISO de cada vela), 10 000 réplicas con semilla 19 y cuantiles
#   0,625 % y 99,375 % (intervalo BILATERAL de 98,75 % = 1 − 0,0125).

EQ_MANO = 100 / 187  # 1/1,87 = 53,48 %


def _ts(x):
    """Marca de tiempo en UTC (una cadena sin zona se lee como UTC)."""
    t = pd.Timestamp(x)
    return t if t.tzinfo is not None else t.tz_localize("UTC")


def _velas_cuarto(n, desde=None, hasta=None):
    """`n` velas de cuarto de hora (minuto ≡ 13 mód 15: con R = 1 vencen en :00, :15, :30 o :45) repartidas de forma
    pareja entre `desde` y `hasta` (por defecto, la ventana entera: 85 días · 96 = 8 160 velas)."""
    desde = s19.INICIO if desde is None else _ts(desde)
    hasta = s19.FIN if hasta is None else _ts(hasta)
    todas = pd.date_range(desde + pd.Timedelta(minutes=13), hasta - pd.Timedelta(minutes=2), freq="15min")
    idx = np.linspace(0, len(todas) - 1, n).round().astype(int)
    assert len(set(idx)) == n
    return todas[idx]


def _res(gana, pierde, empate=0, seed=1):
    """Resultados en orden barajado (semilla fija)."""
    r = np.array(["gana"] * gana + ["pierde"] * pierde + ["empate"] * empate, dtype=object)
    np.random.default_rng(seed).shuffle(r)
    return r


def _df19(resultados, velas=None, **cols):
    """Señales de la muestra (modelo congelado, cuarto de hora, EV 0,04 al 87 %; `cols` cambia esos valores) con estos
    resultados, en estas velas o, si no se dan, repartidas en toda la ventana."""
    resultados = list(resultados)
    velas = _velas_cuarto(len(resultados)) if velas is None else velas
    base = {"lado": "CALL", "p": 0.58, "ev85": 0.03, "ev87": 0.04, "umbral_060": False, "cuarto_hora": True,
            "modelo": s19.MODELO, **cols}
    return pd.DataFrame({"vela": [_ts(v).isoformat() for v in velas], **base, "resultado": resultados})


def _pnl_mano(resultados, pago=0.87):
    """Ganancia de cada operación: +pago si gana, −1 si pierde y 0 si empata (se reembolsa)."""
    return np.array([pago if r == "gana" else (-1.0 if r == "pierde" else 0.0) for r in resultados], dtype=float)


def _p_binomial_mano(k, n):
    """P(X ≥ k) con X ~ Binomial(n, 100/187): cola unilateral («mayor que») exacta, con enteros."""
    return float(Fraction(sum(math.comb(n, i) * 100**i * 87**(n - i) for i in range(k, n + 1)), 187**n))


def _wilson_mano(k, n, z=1.96):
    """Intervalo de Wilson de libro: (p + z²/2n ± z·√(p(1 − p)/n + z²/4n²)) / (1 + z²/n), con p = k/n."""
    p = k / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    medio = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centro - medio, centro + medio


def _semana_iso(t):
    """«AAAA-SS»: año y semana ISO (de lunes a domingo) de la vela."""
    anio, semana, _ = _ts(t).isocalendar()
    return f"{anio}-{semana:02d}"


def _medias_mano(pnl, velas, n_boot=10_000, semilla=19):
    """Medias de `n_boot` remuestreos con reemplazo de semanas ISO completas. Las semanas se numeran en el orden en que
    aparecen (velas en orden de tiempo) y el sorteo es el del generador de numpy con `semilla`."""
    orden = {}
    cod = np.array([orden.setdefault(_semana_iso(t), len(orden)) for t in velas])
    k = len(orden)
    sumas = np.bincount(cod, weights=pnl, minlength=k)
    cuentas = np.bincount(cod, minlength=k)
    idx = np.random.default_rng(semilla).integers(0, k, size=(n_boot, k))
    return sumas[idx].sum(axis=1) / cuentas[idx].sum(axis=1)


def _ic_mano(pnl, velas):
    """Intervalo BILATERAL de 98,75 % de la media (cuantiles 0,625 % y 99,375 %; 10 000 remuestreos, semilla 19)."""
    return list(np.quantile(_medias_mano(pnl, velas), [0.00625, 0.99375]))


def _medir_mano(resultados, pago=0.87):
    """Conteos y medidas de un grupo de operaciones con resultado (los empates cuentan como operación)."""
    r = list(resultados)
    n = sum(x in ("gana", "pierde") for x in r)
    w = sum(x == "gana" for x in r)
    return {"operaciones": len(r), "sin_empate": n, "aciertos": w, "empates": len(r) - n, "sin_resultado": 0,
            "acierto": w / n, "ev": float(_pnl_mano(r, pago).mean())}


def _caso_replica():
    """640 señales de la muestra repartidas en la ventana (gana 53 %, pierde 40 %, empata 7 %, al azar con semilla 19;
    20 de ellas aún sin resultado; EV al 85 % y marca p ≥ 0,60 al azar) y, detrás, 21 filas que la selección debe
    dejar fuera, todas «gana» para que se noten si entran. Devuelve (tabla completa, las 640 de la muestra)."""
    rng = np.random.default_rng(19)
    velas = _velas_cuarto(640)
    u = rng.uniform(size=640)
    res = np.where(u < 0.53, "gana", np.where(u < 0.93, "pierde", "empate")).astype(object)
    res[rng.choice(640, 20, replace=False)] = None
    muestra = _df19(res, velas, ev85=np.where(rng.uniform(size=640) < 0.5, 0.03, 0.01),
                    umbral_060=rng.uniform(size=640) < 0.3)
    en_muestra = set(velas)
    libres = [v for v in _velas_cuarto(8160) if v not in en_muestra]
    gana = ["gana"] * 3
    fuera = pd.concat([
        _df19(gana, libres[0:3], modelo="otro"),
        _df19(gana, libres[3:6], ev87=0.0199),
        _df19(gana, [v + pd.Timedelta(minutes=1) for v in libres[6:9]], cuarto_hora=False),
        _df19(gana, libres[9:12], cuarto_hora=None),
        _df19(gana, ["2026-10-25 23:28", "2026-10-25 23:43", "2026-10-25 23:58"]),
        _df19(gana, ["2027-01-19 00:13", "2027-01-19 00:28", "2027-01-19 00:43"]),
        _df19(gana, velas[[5, 300, 600]]),  # repetidas, detrás de las originales: cuenta la primera
    ], ignore_index=True)
    return pd.concat([muestra, fuera], ignore_index=True), muestra


def _por_mes(meses):
    """Señales de la muestra mes a mes: {"AAAA-MM": (ganadas, perdidas, empates)}, repartidas en las velas de cuarto de
    hora de ese mes que caen dentro de la ventana."""
    partes = []
    for i, (mes, (g, p, e)) in enumerate(meses.items()):
        desde = max(_ts(mes + "-01"), s19.INICIO)
        hasta = min(_ts(mes + "-01") + pd.offsets.MonthBegin(1), s19.FIN)
        partes.append(_df19(_res(g, p, e, seed=i + 1), _velas_cuarto(g + p + e, desde, hasta)))
    return pd.concat(partes, ignore_index=True)


def _falla(*a, **k):
    raise AssertionError("no debía llamarse")


# Todo lo que lee el registro o recalcula: en la puerta de fecha y en la segunda corrida no debe usarse nada de esto.
_LECTURAS = ("dias_faltantes", "presentes", "perdidos", "archivos", "perdidos_en", "_leer_registro", "paridad",
             "seleccionar", "evaluar", "recalcular", "_modelo", "aviso_faltantes")


def test_pinned_constants_from_the_preregistration_and_the_note():
    """Valores del pre-registro (2026-10-27) y de la nota del 2026-12-09: cambiarlos rompe esta prueba aunque las demás
    usen otros `n_boot`."""
    assert s19.ALFA == 0.0125 and s19.MIN_OPS == 300 and s19.MIN_MES == 50 and s19.MARGEN == 0.02
    assert s19.PAGO == 0.87 and s19.EQ == pytest.approx(EQ_MANO, abs=1e-15)
    assert s19.N_BOOT == 10_000 and s19.SEMILLA == 19
    assert s19.MODELO == "BTCUSDT-anticipada-k50-L10-35b764"
    assert s19.INICIO == pd.Timestamp("2026-10-26", tz="UTC")
    assert s19.FIN == pd.Timestamp("2027-01-19", tz="UTC")  # exclusivo: velas hasta el 2027-01-18
    assert s19.RESULTADOS == ["gana", "pierde", "empate"]
    assert s19.REGISTRO == Path("results/registro/btc") and s19.SALIDA == Path("results/estudio19/confirmacion.json")
    dias = s19.dias()
    assert len(dias) == 85 and dias[0] == "2026-10-26" and dias[-1] == "2027-01-18"
    # los valores por defecto de `evaluar` y `run` son los del pre-registro (la cola llama a `run()` sin argumentos)
    assert inspect.signature(s19.evaluar).parameters["n_boot"].default == 10_000
    assert inspect.signature(s19.run).parameters["n_boot"].default == 10_000


def test_evaluate_matches_an_independent_replica_with_the_default_settings():
    """`evaluar` con sus valores por defecto frente a la réplica escrita aquí, sobre las 620 operaciones con resultado
    de la muestra (las 21 filas de fuera y las 20 sin resultado no cuentan). La réplica da criterios mezclados (min_300
    y meses sí; binomial, Wilson y EV no) y octubre con 44 operaciones (menos de 50: no cuenta como mes)."""
    df, muestra = _caso_replica()
    rep = s19.evaluar(df)
    ok = muestra[muestra["resultado"].notna()]
    velas = list(pd.to_datetime(ok["vela"], utc=True))
    res = list(ok["resultado"])
    n, w = sum(r != "empate" for r in res), res.count("gana")
    pnl = _pnl_mano(res)
    assert (rep["operaciones"], rep["sin_empate"], rep["aciertos"]) == (620, n, w)
    assert (rep["empates"], rep["sin_resultado"]) == (620 - n, 20) and 0 < 620 - n < 620  # hay empates
    assert rep["acierto"] == pytest.approx(w / n, abs=1e-15)
    assert rep["p_binomial"] == pytest.approx(_p_binomial_mano(w, n), rel=1e-9)
    assert rep["wilson95"] == pytest.approx(list(_wilson_mano(w, n)), abs=1e-12)
    assert rep["ev"] == pytest.approx(pnl.mean(), abs=1e-12)
    assert rep["ganancia_total"] == pytest.approx(pnl.sum(), abs=1e-9)
    ic = _ic_mano(pnl, velas)
    assert rep["ev_ic_9875"] == pytest.approx(ic, abs=1e-12)
    por_mes = {}
    for v, g in zip(velas, pnl):
        por_mes.setdefault(f"{v.year}-{v.month:02d}", []).append(g)
    assert list(por_mes) == ["2026-10", "2026-11", "2026-12", "2027-01"] and len(por_mes["2026-10"]) == 44
    assert rep["meses"] == {m: {"operaciones": len(g), "ev": pytest.approx(float(np.mean(g)), abs=1e-12)}
                            for m, g in por_mes.items()}
    validos = [float(np.mean(g)) for g in por_mes.values() if len(g) >= 50]
    frac = sum(e > 0 for e in validos) / len(validos)
    assert rep["fraccion_meses_ev_positivo"] == pytest.approx(frac, abs=1e-15)
    criterios = {"min_300": 620 >= 300, "binomial": _p_binomial_mano(w, n) < 0.0125,
                 "wilson95_mayor_equilibrio": _wilson_mano(w, n)[0] > EQ_MANO, "ev_limite_inferior_mayor_0": ic[0] > 0,
                 "meses_ev_positivo_60": frac >= 0.6}
    assert rep["criterios"] == criterios and rep["pasa"] is all(criterios.values())
    assert criterios == {"min_300": True, "binomial": False, "wilson95_mayor_equilibrio": False,  # mezclados
                         "ev_limite_inferior_mayor_0": False, "meses_ev_positivo_60": True}
    assert rep["por_dia"] == pytest.approx(620 / 85, abs=1e-12)
    info = rep["informativo"]
    assert info["pago_85"] == pytest.approx(_medir_mano(res, 0.85), abs=1e-12)
    assert info["subconjunto_ev85"] == pytest.approx(_medir_mano(ok.loc[ok["ev85"] >= 0.02, "resultado"]), abs=1e-12)
    assert info["p_ge_060"] == pytest.approx(_medir_mano(ok.loc[ok["umbral_060"], "resultado"]), abs=1e-12)


def test_ev_interval_calls_block_bootstrap_with_iso_weeks_10000_seed_19_and_level_0_9875(monkeypatch):
    """El criterio 4 llama a `block_bootstrap_mean` una vez, con la ganancia +0,87 / −1 / 0 de las operaciones con
    resultado, las semanas ISO («%G-%V») de sus velas, 10 000 remuestreos, semilla 19 y nivel 1 − 0,0125 (bilateral)."""
    llamadas = []
    real = s19.block_bootstrap_mean
    firma = inspect.signature(real)

    def espia(*a, **k):
        b = firma.bind(*a, **k)
        b.apply_defaults()
        llamadas.append(dict(b.arguments))
        return real(*a, **k)

    monkeypatch.setattr(s19, "block_bootstrap_mean", espia)
    df, muestra = _caso_replica()
    s19.evaluar(df)
    ok = muestra[muestra["resultado"].notna()]
    assert len(llamadas) == 1
    c = llamadas[0]
    assert c["n_boot"] == 10_000 and c["seed"] == 19 and c["level"] == pytest.approx(0.9875, abs=1e-15)
    assert list(c["blocks"]) == [_semana_iso(v) for v in ok["vela"]]
    assert "2026-53" in set(c["blocks"])  # la semana del 28-dic al 3-ene es la 2026-W53, una sola
    assert np.array_equal(np.asarray(c["values"], float), _pnl_mano(ok["resultado"]))


def test_binomial_frontier_349_vs_348_of_600_one_sided_without_ties():
    """Criterio 2 en el borde, calculado a mano: binomial exacta unilateral frente a 1/1,87 sobre las 600 que no empatan
    (los 30 empates no entran). 349 de 600 → p = 0,011668 (< 0,0125: pasa); 348 de 600 → p = 0,014425 (no pasa; sí
    pasaría con α = 0,025 o 0,05 o frente a 0,5, donde p = 0,00005). Con 349 la prueba bilateral daría 0,0219."""
    assert _p_binomial_mano(349, 600) == pytest.approx(0.011668, abs=1e-6)
    assert _p_binomial_mano(348, 600) == pytest.approx(0.014425, abs=1e-6)
    assert _p_binomial_mano(349, 600) < 0.0125 <= _p_binomial_mano(348, 600) < 0.025  # primero: la frontera existe
    for k, pasa in ((349, True), (348, False)):
        rep = s19.evaluar(_df19(_res(k, 600 - k, 30)), n_boot=200)
        assert (rep["operaciones"], rep["sin_empate"], rep["aciertos"]) == (630, 600, k)
        assert rep["p_binomial"] == pytest.approx(_p_binomial_mano(k, 600), rel=1e-9)
        assert rep["criterios"]["binomial"] is pasa


def test_wilson_frontier_345_vs_344_of_600_uses_the_lower_bound():
    """Criterio 3 (Wilson 95 % > 1/1,87) en el borde, calculado a mano sobre las 600 que no empatan: 345 de 600 →
    límite inferior 0,535090 (pasa); 344 de 600 → 0,533414 (no pasa). Con 344, el límite superior (0,612319) o z = 1,645
    (0,539862) pasarían."""
    assert _wilson_mano(345, 600)[0] == pytest.approx(0.535090, abs=1e-6)
    assert _wilson_mano(344, 600)[0] == pytest.approx(0.533414, abs=1e-6)
    assert _wilson_mano(344, 600)[0] <= EQ_MANO < _wilson_mano(345, 600)[0]  # primero: la frontera existe
    assert _wilson_mano(344, 600, z=1.645)[0] > EQ_MANO and _wilson_mano(344, 600)[1] > EQ_MANO
    for k, pasa in ((345, True), (344, False)):
        rep = s19.evaluar(_df19(_res(k, 600 - k, 25)), n_boot=200)
        assert (rep["operaciones"], rep["sin_empate"]) == (625, 600)
        assert rep["wilson95"] == pytest.approx(list(_wilson_mano(k, 600)), abs=1e-12)
        assert rep["criterios"]["wilson95_mayor_equilibrio"] is pasa


def test_wilson_uses_z_1_96_like_the_development_630_of_1117():
    """El evaluador usa `metrics.wilson` con su z por defecto (1,96), como el desarrollo del Estudio 19
    (`study18._evaluate`) y como el 52 (regla 1 de docs/10); z = 1,959964 es una precisión solo del Estudio 55. Única
    frontera entre 300 y 3 000 operaciones: con 630 de 1 117 el límite es 0,53475929 con z = 1,96 (no pasa) y
    0,53475983 con z = 1,959964 (pasaría). Cambiar el z exige antes una nota fechada en docs/01."""
    lo_196, lo_z = _wilson_mano(630, 1117)[0], _wilson_mano(630, 1117, z=1.959964)[0]
    assert lo_196 <= EQ_MANO < lo_z  # primero: la frontera existe
    rep = s19.evaluar(_df19(_res(630, 487)), n_boot=200)
    assert rep["wilson95"][0] == pytest.approx(lo_196, abs=1e-15)
    assert rep["criterios"]["wilson95_mayor_equilibrio"] is False


def test_min_300_counts_ties_299_vs_300():
    """Criterio 1 (≥ 300 operaciones, empates incluidos): 290 que no empatan + 9 empates = 299 → no; + 10 = 300 → sí."""
    rep = s19.evaluar(_df19(_res(170, 120, 9)), n_boot=200)
    assert (rep["operaciones"], rep["sin_empate"]) == (299, 290) and rep["criterios"]["min_300"] is False
    rep = s19.evaluar(_df19(_res(170, 120, 10)), n_boot=200)
    assert (rep["operaciones"], rep["sin_empate"]) == (300, 290) and rep["criterios"]["min_300"] is True


def test_months_need_50_operations_and_two_thirds_pass_while_one_half_does_not():
    """Criterio 5: EV > 0 en ≥ 60 % de los meses con ≥ 50 operaciones (empates incluidos). En la ventana caben como
    mucho 4 meses (2026-10, 11, 12 y 2027-01), así que 0,6 exacto es imposible: 2/3 pasa y 1/2 no.
    - noviembre +, diciembre −, enero + con 49 operaciones: enero no cuenta → 1 de 2 → no pasa;
    - enero con 50 (49 + un empate): cuenta → 2 de 3 → pasa;
    - ningún mes llega a 50 (4 meses con 49, todos +): no pasa (sin meses válidos)."""
    for enero, frac, pasa in (((40, 9, 0), 0.5, False), ((40, 9, 1), 2 / 3, True)):
        rep = s19.evaluar(_por_mes({"2026-11": (100, 50, 0), "2026-12": (50, 100, 0), "2027-01": enero}), n_boot=200)
        assert {m: x["operaciones"] for m, x in rep["meses"].items()} == {"2026-11": 150, "2026-12": 150,
                                                                          "2027-01": sum(enero)}
        assert rep["meses"]["2026-11"]["ev"] > 0 > rep["meses"]["2026-12"]["ev"] and rep["meses"]["2027-01"]["ev"] > 0
        assert rep["fraccion_meses_ev_positivo"] == pytest.approx(frac, abs=1e-15)
        assert rep["criterios"]["meses_ev_positivo_60"] is pasa
    rep = s19.evaluar(_por_mes({m: (40, 9, 0) for m in ("2026-10", "2026-11", "2026-12", "2027-01")}), n_boot=200)
    assert [x["operaciones"] for x in rep["meses"].values()] == [49] * 4
    assert rep["fraccion_meses_ev_positivo"] == 0.0 and rep["criterios"]["meses_ev_positivo_60"] is False


def test_a_month_with_ev_exactly_0_is_not_positive():
    """«EV > 0» es estricto: noviembre positivo y diciembre con 60 empates (EV 0 exacto) → 1 de 2 → no pasa; contando
    el 0 como positivo serían 2 de 2."""
    rep = s19.evaluar(_por_mes({"2026-11": (100, 50, 0), "2026-12": (0, 0, 60)}), n_boot=200)
    assert rep["meses"]["2026-12"] == {"operaciones": 60, "ev": 0.0}
    assert rep["fraccion_meses_ev_positivo"] == 0.5 and rep["criterios"]["meses_ev_positivo_60"] is False


def test_ev_interval_frontier_between_the_0_625_and_1_25_percent_quantiles():
    """341 ganadas y 259 perdidas (barajadas con semilla 1) en 600 velas de las 13 semanas ISO de la ventana. Con los
    valores por defecto (10 000 remuestreos, semilla 19) el cuantil 0,625 % es −0,0023 y el 1,25 %, +0,0038: el
    criterio 4 (límite inferior del IC BILATERAL de 98,75 %) NO pasa; con el 97,5 % o el 95 %, o con la media (+0,063),
    pasaría."""
    res, velas = _res(341, 259, seed=1), _velas_cuarto(600)
    pnl = _pnl_mano(res)
    q0625, q125, q25 = np.quantile(_medias_mano(pnl, velas), [0.00625, 0.0125, 0.025])
    assert len({_semana_iso(v) for v in velas}) == 13
    assert q0625 < 0 < q125 < q25 and pnl.mean() > 0  # primero: la frontera existe con estos datos
    rep = s19.evaluar(_df19(res, velas))
    assert rep["ev"] == pytest.approx(pnl.mean(), abs=1e-12) and rep["ev"] > 0
    assert rep["ev_ic_9875"][0] == pytest.approx(q0625, abs=1e-12)
    assert rep["criterios"]["ev_limite_inferior_mayor_0"] is False


def test_ev_interval_that_touches_zero_does_not_pass():
    """«Por encima de 0» es estricto: 12 semanas ISO solo con empates (ganancia 0) y una con 10 ganadas. En ~35 % de los
    remuestreos no sale la semana ganadora y la media es 0 exacta: el límite inferior es 0 y el criterio no pasa."""
    velas = [s19.INICIO + pd.Timedelta(days=7 * s, hours=h, minutes=13) for s in range(13) for h in range(10)]
    res = ["gana"] * 10 + ["empate"] * 120
    medias = _medias_mano(_pnl_mano(res), velas)
    assert len({_semana_iso(v) for v in velas}) == 13 and (medias == 0).mean() > 0.3  # primero: la frontera existe
    rep = s19.evaluar(_df19(res, velas))
    assert rep["ev"] > 0 and rep["ev_ic_9875"][0] == 0.0
    assert rep["criterios"]["ev_limite_inferior_mayor_0"] is False


def test_rows_without_result_stay_out_of_hits_ev_blocks_months_and_operations():
    """Filas aún sin resultado (nota común 3): fuera del acierto, del EV, de los bloques del remuestreo, de los meses y
    de «operaciones»; se cuentan en `sin_resultado`. Las 30 sin resultado van solas en la semana ISO 2027-W02: si
    entraran, habría un bloque más, enero tendría 30 operaciones más (69 ≥ 50) y el mínimo de 300 se cumpliría."""
    res = _res(170, 120, 9)  # 299 operaciones
    velas = _velas_cuarto(299, hasta="2027-01-11")
    sin = _velas_cuarto(30, desde="2027-01-11", hasta="2027-01-18")
    assert {_semana_iso(v) for v in sin} == {"2027-02"} and "2027-02" not in {_semana_iso(v) for v in velas}
    rep = s19.evaluar(pd.concat([_df19(res, velas), _df19([None] * 30, sin)], ignore_index=True))
    pnl = _pnl_mano(res)
    assert (rep["operaciones"], rep["sin_empate"], rep["aciertos"], rep["empates"], rep["sin_resultado"]) == (
        299, 290, 170, 9, 30)
    assert rep["criterios"]["min_300"] is False
    assert rep["acierto"] == pytest.approx(170 / 290, abs=1e-15)
    assert rep["ev"] == pytest.approx(pnl.mean(), abs=1e-12) and rep["ganancia_total"] == pytest.approx(pnl.sum())
    assert rep["ev_ic_9875"] == pytest.approx(_ic_mano(pnl, velas), abs=1e-12)
    meses = Counter(f"{v.year}-{v.month:02d}" for v in velas)
    assert {m: x["operaciones"] for m, x in rep["meses"].items()} == dict(meses) and meses["2027-01"] < 50


def test_selection_keeps_exactly_the_preregistered_sample():
    """`seleccionar` (punto 2 de la nota): velas de [2026-10-26, 2027-01-19), modelo congelado, marca de cuarto de hora
    exactamente verdadera y EV ≥ 0,02 al 87 % (al 85 % no importa; tolerancia de coma flotante en el 0,02); una fila
    por vela (la primera que aparece), en orden de tiempo. Las filas sin resultado siguen aquí: `evaluar` las cuenta
    aparte. Las velas de las 00:00 del 2026-10-26 y del 2027-01-19 no son de cuarto de hora en la realidad: aquí llevan
    la marca solo para fijar los bordes de la ventana."""
    def fila(vela, **kw):
        return {"vela": vela, "lado": "CALL", "p": 0.58, "ev85": 0.03, "ev87": 0.04, "umbral_060": False,
                "cuarto_hora": True, "resultado": "gana", "modelo": s19.MODELO, **kw}

    filas = [
        fila("2027-01-18T23:58:00+00:00"),  # la última vela de cuarto de hora de la ventana: entra
        fila("2026-11-02T11:43:00+00:00", resultado="empate"),  # entra (la primera de las dos de las 11:43)
        fila("2026-10-25T23:58:00+00:00"),  # antes de la ventana
        fila("2026-10-26T00:00:00+00:00", resultado="pierde"),  # borde de inicio («≥ 2026-10-26»): entra
        fila("2026-10-26T00:13:00+00:00"),  # entra
        fila("2026-10-31T23:58:00+00:00"),  # octubre: entra (la ventana no empieza el 2026-11-01)
        fila("2026-11-02T10:13:00+00:00", modelo="otro"),  # otro modelo
        fila("2026-11-02T10:28:00+00:00", ev87=0.0199),  # EV al 87 % por debajo de 0,02
        fila("2026-11-02T10:43:00+00:00", ev87=0.02),  # 0,02 justo: entra
        fila("2026-11-02T10:58:00+00:00", ev87=0.02 - 1e-12),  # 0,02 en coma flotante: entra
        fila("2026-11-02T11:13:00+00:00", ev85=0.0, ev87=0.025),  # EV bajo al 85 % pero ≥ 0,02 al 87 %: entra
        fila("2026-11-02T11:14:00+00:00", cuarto_hora=False),  # no es de cuarto de hora
        fila("2026-11-02T11:28:00+00:00", cuarto_hora=None),  # sin la marca: fuera
        fila("2026-11-02T11:43:00+00:00", resultado="gana"),  # repetida: cuenta la primera (empate)
        fila("2026-11-02T11:58:00+00:00", resultado=None),  # sin resultado: sigue en la selección
        fila("2027-01-19T00:00:00+00:00"),  # borde final (exclusivo): fuera
        fila("2027-01-19T00:13:00+00:00"),  # después de la ventana
    ]
    sel = s19.seleccionar(pd.DataFrame(filas))
    assert [f"{v:%Y-%m-%d %H:%M}" for v in sel["vela"]] == [
        "2026-10-26 00:00", "2026-10-26 00:13", "2026-10-31 23:58", "2026-11-02 10:43", "2026-11-02 10:58",
        "2026-11-02 11:13", "2026-11-02 11:43", "2026-11-02 11:58", "2027-01-18 23:58"]
    assert [None if pd.isna(r) else r for r in sel["resultado"]] == [  # pandas guarda el None de texto como NaN
        "pierde", "gana", "gana", "gana", "gana", "gana", "empate", None, "gana"]


def test_date_gate_comes_before_reading_or_recalculating_anything(tmp_path, monkeypatch):
    """Sellado hasta el 2027-01-19 00:00 UTC: un segundo antes, error (código 1) sin leer el registro ni recalcular."""
    for fn in _LECTURAS:
        monkeypatch.setattr(s19, fn, _falla)
    with pytest.raises(SystemExit) as exc:
        s19.run(salida=tmp_path / "c.json", registro_dir=tmp_path / "reg",
                hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"), calcular=_falla, log=_falla)
    assert isinstance(exc.value.code, str) and "sellado" in exc.value.code and "2027-01-19" in exc.value.code
    assert not (tmp_path / "c.json").exists()


def test_date_gate_opens_at_2027_01_19_00_00_utc(tmp_path):
    """A las 00:00 UTC del 2027-01-19 pasa la puerta: con el registro vacío, el aviso de días que faltan (85) y nada
    recalculado ni escrito."""
    msgs = []
    assert s19.run(salida=tmp_path / "c.json", registro_dir=tmp_path / "vacio",
                   hoy=pd.Timestamp("2027-01-19", tz="UTC"), calcular=_falla, log=msgs.append) is None
    assert len(msgs) == 1 and "faltan 85 días" in msgs[0] and not (tmp_path / "c.json").exists()


def test_second_run_neither_recalculates_nor_reads_the_registry(tmp_path, monkeypatch):
    """Evaluación única: con el resultado guardado, otra corrida sale con «ya se evaluó» sin recalcular, sin leer el
    registro, sin evaluar ni mostrar nada del resultado, y deja el archivo tal cual."""
    reg = _registro(tmp_path)
    out = tmp_path / "c.json"
    s19.run(salida=out, registro_dir=reg, hoy=HOY, n_boot=50, calcular=_calc, log=lambda *_: None)
    guardado = out.read_text(encoding="utf-8")
    for fn in _LECTURAS:
        monkeypatch.setattr(s19, fn, _falla)
    msgs = []
    assert s19.run(salida=out, registro_dir=reg, hoy=pd.Timestamp("2027-02-01", tz="UTC"), calcular=_falla,
                   log=msgs.append) is None
    assert msgs == [f"Estudio 19: ya se evaluó ({out}); no se repite."]
    assert out.read_text(encoding="utf-8") == guardado


def test_run_marks_the_registry_choice_and_the_ev85_subset_is_exactly_those_quarter_candles(tmp_path, monkeypatch):
    """Hallazgo E19-3 (a): `run` marca cada vela con `en_registro` = elegida por el filtro del registro (85 %, EV sin
    redondear). Cada día, una vela de cuarto de hora lleva el EV al 85 % guardado como 0,02 pero el registro NO la
    eligió (sin redondear quedaba por debajo): con la marca no entra en el informativo «EV ≥ 0,02 al 85 %»; con el EV
    guardado entrarían 85 más. Resultados variados (`gana_cada=3`) para que también cuenten los aciertos."""
    def calc(dia):
        filas = _filas(dia, gana_cada=3)
        del85 = {r["vela"] for r in filas if r["ev85"] >= 0.02}
        borde = next(r for r in filas if r["cuarto_hora"] and r["ev85"] < 0.02)
        borde["ev85"] = 0.02  # guardado redondeado; el registro no la eligió
        return filas, del85

    tablas = []
    evaluar = s19.evaluar
    monkeypatch.setattr(s19, "evaluar", lambda df, *a, **k: tablas.append(df.copy()) or evaluar(df, *a, **k))
    reg = _registro(tmp_path)
    rep = s19.run(salida=tmp_path / "c.json", registro_dir=reg, hoy=HOY, n_boot=50, calcular=calc,
                  log=lambda *_: None)
    elegidas = [r for d in s19.dias() for r in _filas(d, gana_cada=3) if r["ev85"] >= 0.02]
    marcadas = tablas[0].loc[tablas[0]["en_registro"].eq(True), "vela"]
    assert sorted(marcadas) == sorted(r["vela"] for r in elegidas)
    cuarto = [r["resultado"] for r in elegidas if r["cuarto_hora"]]
    assert len(cuarto) == 48 * 85 and 0 < cuarto.count("gana") < len(cuarto)
    sub = rep["informativo"]["subconjunto_ev85"]
    assert (sub["operaciones"], sub["sin_empate"], sub["aciertos"]) == (
        len(cuarto), sum(r != "empate" for r in cuarto), cuarto.count("gana"))
    assert sub["ev"] == pytest.approx(_pnl_mano(cuarto).mean(), abs=1e-12)


def test_report_lists_only_the_lost_days_inside_the_window(tmp_path):
    """Hallazgo E19-3 (b): el informe lista solo los días perdidos de SU muestra (nota común 6). `perdidos.txt` trae
    además uno anterior (2026-10-25), el primer día después (2027-01-19: FIN es exclusivo) y otro posterior
    (2027-01-25); solo sale el 2026-12-25, también en el JSON guardado."""
    reg = _registro(tmp_path, perdidos=["2026-10-25", "2026-12-25", "2027-01-19", "2027-01-25"])
    out = tmp_path / "c.json"
    rep = s19.run(salida=out, registro_dir=reg, hoy=pd.Timestamp("2027-02-10", tz="UTC"), n_boot=50, calcular=_calc,
                  log=lambda *_: None)
    assert dias_perdidos.perdidos(reg) == ["2026-10-25", "2026-12-25", "2027-01-19", "2027-01-25"]
    assert rep["dias_perdidos"] == ["2026-12-25"] and rep["paridad_con_registro"]["dias"] == 84
    guardado = json.loads(out.read_text(encoding="utf-8"))
    assert guardado["dias_perdidos"] == ["2026-12-25"]
    assert guardado["velas_periodo"] == ["2026-10-26", "2027-01-18"] and guardado["alfa"] == 0.0125
    assert guardado["equilibrio"] == pytest.approx(EQ_MANO, abs=1e-15) and guardado["modelo"] == s19.MODELO


def test_sample_does_not_depend_on_outcomes(tmp_path):
    """Regla 4 de docs/10: la muestra es la ventana fija (no se amplía): con todo «gana», todo «pierde», todo «empate» o
    mezclado, las mismas operaciones, los mismos días y el mismo periodo; solo cambian las medidas."""
    reg = _registro(tmp_path)
    muestras = set()
    for res in ("gana", "pierde", "empate", None):
        def calc(dia, res=res):
            filas, del85 = _calc(dia)
            return [dict(r, resultado=res or r["resultado"]) for r in filas], del85

        rep = s19.run(salida=tmp_path / f"{res}.json", registro_dir=reg, hoy=HOY, n_boot=50, calcular=calc,
                      log=lambda *_: None)
        muestras.add((rep["operaciones"], rep["sin_resultado"], rep["paridad_con_registro"]["dias"],
                      tuple(rep["velas_periodo"]), tuple(rep["dias_perdidos"])))
    assert muestras == {(96 * 85, 0, 85, ("2026-10-26", "2027-01-18"), ())}


def test_cli_exit_code_through_the_real_run(tmp_path, monkeypatch):
    """Regla 3 de docs/10 con el `run` real (registro sintético): `tbot research study19conf` sale con 3 mientras falte
    un día sin declarar perdido (no escribe nada) y con 0 en cuanto se evalúa; después sigue en 0 (ya existe)."""
    from tradingbot import cli

    salida = tmp_path / "estudio19" / "confirmacion.json"
    reg = _registro(tmp_path, sin_archivo=["2026-12-01"])
    real = s19.run
    monkeypatch.setattr(s19, "SALIDA", salida)
    monkeypatch.setattr(s19, "run", lambda: real(salida=salida, registro_dir=reg, hoy=HOY, n_boot=50, calcular=_calc,
                                                 log=lambda *_: None))
    assert cli.main(["research", "study19conf"]) == 3 and not salida.exists()
    (reg / "2026-12-01.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in _filas("2026-12-01") if r["ev85"] >= 0.02), encoding="utf-8")
    assert cli.main(["research", "study19conf"]) == 0 and salida.exists()
    assert cli.main(["research", "study19conf"]) == 0


# --- verificación independiente del 2026-12-12 (verif-19): 15 errores sembrados que seguían en verde ----------------
# El lado «justo por encima» de los criterios 3, 4 y 5, «pasa» con un solo criterio en contra, el texto del veredicto,
# las 10 000 réplicas de run, sus valores por defecto, que la CLI mire el archivo (results/estudio19/ ya existe), el
# orden puerta → «ya se evaluó», el reloj en UTC y el id EXACTO del modelo congelado. El código no cambia.


def test_wilson_just_above_the_equilibrium_419_of_734():
    """Criterio 3 justo POR ENCIMA de 1/1,87: 419 de 734 → límite inferior 0,53475974 (3,8e-7 sobre el equilibrio):
    pasa; 418 de 734 queda por debajo. Con el 53,48 % redondeado (0,5348) o con 53,5 % no pasaría."""
    lo = _wilson_mano(419, 734)[0]
    assert EQ_MANO < lo <= 0.5348 and _wilson_mano(418, 734)[0] <= EQ_MANO  # primero: la frontera existe
    rep = s19.evaluar(_df19(_res(419, 315)), n_boot=200)
    assert rep["wilson95"][0] == pytest.approx(lo, abs=1e-15)
    assert rep["criterios"]["wilson95_mayor_equilibrio"] is True


def test_a_month_with_a_small_positive_ev_counts_as_positive():
    """Criterio 5: «EV > 0» cuenta también un mes con EV pequeño (diciembre: 54 ganadas y 46 perdidas → +0,0098, por
    debajo del margen 0,02 de la política): 2 de 2 meses → pasa."""
    rep = s19.evaluar(_por_mes({"2026-11": (100, 50, 0), "2026-12": (54, 46, 0)}), n_boot=200)
    assert rep["meses"]["2026-12"]["ev"] == pytest.approx((54 * 0.87 - 46) / 100, abs=1e-12)
    assert 0 < rep["meses"]["2026-12"]["ev"] < s19.MARGEN
    assert rep["fraccion_meses_ev_positivo"] == 1.0 and rep["criterios"]["meses_ev_positivo_60"] is True


def _semanas_buenas_y_malas():
    """13 semanas ISO, un día por semana con 60 velas de cuarto de hora: «b» = las 60 ganan; «m» = 15 ganan y 45
    pierden. Octubre (una semana mala) es negativo y los otros 3 meses positivos; el EV total es +0,115, pero el
    remuestreo de semanas da un límite inferior muy negativo."""
    dias = {"2026-10-28": "m", "2026-11-04": "b", "2026-11-11": "m", "2026-11-18": "b", "2026-11-25": "m",
            "2026-12-02": "b", "2026-12-09": "m", "2026-12-16": "b", "2026-12-23": "m",
            "2027-01-01": "b", "2027-01-06": "m", "2027-01-13": "b", "2027-01-18": "m"}
    velas, res = [], []
    for i, (dia, tipo) in enumerate(dias.items()):
        velas += list(pd.date_range(_ts(dia) + pd.Timedelta(minutes=13), periods=60, freq="15min"))
        res += ["gana"] * 60 if tipo == "b" else list(_res(15, 45, seed=i + 1))
    return _df19(res, velas)


@pytest.mark.parametrize("caso, falla", [
    ("299 operaciones", "min_300"),
    ("348 de 600", "binomial"),
    ("semanas buenas y malas", "ev_limite_inferior_mayor_0"),
    ("1 de 3 meses", "meses_ev_positivo_60"),
])
def test_pasa_needs_every_criterion_one_fails_at_a_time(caso, falla):
    """«pasa» exige los cinco criterios: en cada caso falla UNO solo y el veredicto es no. (Wilson no tiene caso
    propio: con n ≤ 8 160, si la binomial exacta pasa, Wilson también.) El caso «348 de 600» deja además el límite
    inferior del EV en +0,017, entre 0 y el margen 0,02: el criterio 4 es «> 0», no «> 0,02»."""
    df = {"299 operaciones": lambda: _df19(_res(200, 99)),
          "348 de 600": lambda: _df19(_res(348, 252), _velas_cuarto(600)),
          "semanas buenas y malas": _semanas_buenas_y_malas,
          "1 de 3 meses": lambda: _por_mes({"2026-11": (300, 60, 0), "2026-12": (30, 30, 0),
                                            "2027-01": (30, 30, 0)})}[caso]()
    rep = s19.evaluar(df)
    esperado = {k: k != falla for k in ("min_300", "binomial", "wilson95_mayor_equilibrio",
                                        "ev_limite_inferior_mayor_0", "meses_ev_positivo_60")}
    assert rep["criterios"] == esperado and rep["pasa"] is False
    if caso == "348 de 600":
        assert 0 < rep["ev_ic_9875"][0] < s19.MARGEN


def test_verdict_text_follows_pasa_in_the_report_and_the_file(tmp_path):
    """El veredicto que se guarda sale de «pasa»: todo «gana» → CONFIRMA; todo «pierde» → NO CONFIRMA."""
    reg = _registro(tmp_path)
    for res, veredicto in (("gana", "CONFIRMA"), ("pierde", "NO CONFIRMA")):
        def calc(dia, res=res):
            filas, del85 = _calc(dia)
            return [dict(r, resultado=res) for r in filas], del85

        out = tmp_path / f"{res}.json"
        rep = s19.run(salida=out, registro_dir=reg, hoy=HOY, n_boot=50, calcular=calc, log=lambda *_: None)
        assert rep["pasa"] is (res == "gana") and rep["veredicto"] == veredicto
        assert json.loads(out.read_text(encoding="utf-8"))["veredicto"] == veredicto


def test_run_without_arguments_uses_10000_resamples(tmp_path, monkeypatch):
    """La cola llama a `run()` sin `n_boot`: el remuestreo del criterio 4 recibe las 10 000 réplicas (y un `n_boot`
    explícito llega tal cual)."""
    llamadas = []
    real = s19.block_bootstrap_mean
    monkeypatch.setattr(s19, "block_bootstrap_mean", lambda *a, **k: llamadas.append(k["n_boot"]) or real(*a, **k))
    reg = _registro(tmp_path)
    s19.run(salida=tmp_path / "a.json", registro_dir=reg, hoy=HOY, calcular=_calc, log=lambda *_: None)
    s19.run(salida=tmp_path / "b.json", registro_dir=reg, hoy=HOY, n_boot=50, calcular=_calc, log=lambda *_: None)
    assert llamadas == [10_000, 50]


def test_run_defaults_are_the_files_the_cli_checks():
    """`run()` sin argumentos (así lo llama la CLI) guarda en `SALIDA`, que es lo que mira `cli._cumplida`, y lee
    `REGISTRO`."""
    firma = inspect.signature(s19.run).parameters
    assert firma["salida"].default == s19.SALIDA and firma["registro_dir"].default == s19.REGISTRO
    assert firma["hoy"].default is None and firma["calcular"].default is s19.recalcular


def test_cli_looks_at_the_file_not_the_folder(tmp_path, monkeypatch):
    """`results/estudio19/` ya existe (tiene el dev.json del desarrollo): mientras falte confirmacion.json, 3."""
    from tradingbot import cli

    salida = tmp_path / "estudio19" / "confirmacion.json"
    salida.parent.mkdir()
    (salida.parent / "dev.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(s19, "SALIDA", salida)
    monkeypatch.setattr(s19, "run", lambda: None)
    assert cli.main(["research", "study19conf"]) == 3


def test_date_gate_comes_even_before_already_evaluated(tmp_path):
    """Orden: puerta de fecha ANTES de «ya se evaluó». Un resultado que exista antes del 2027-01-19 (p. ej., escrito por
    error) no debe dar el código 0: la orden falla a la vista y el archivo no se toca."""
    out = tmp_path / "c.json"
    out.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        s19.run(salida=out, registro_dir=tmp_path / "reg", hoy=pd.Timestamp("2027-01-18 23:59:59", tz="UTC"),
                calcular=_falla, log=_falla)
    assert isinstance(exc.value.code, str) and "sellado" in exc.value.code
    assert out.read_text(encoding="utf-8") == "{}"


class _PandasConReloj:
    """`pd` del módulo con un reloj fijo: `pd.Timestamp.now(tz=…)` devuelve `ahora` (sin zona si no se pide)."""

    def __init__(self, ahora):
        reloj = ahora

        class Timestamp:
            @staticmethod
            def now(tz=None):
                return pd.Timestamp(reloj, tz=tz)

        self.Timestamp = Timestamp

    def __getattr__(self, nombre):
        return getattr(pd, nombre)


def test_run_without_hoy_uses_the_utc_clock(tmp_path, monkeypatch):
    """Sin `hoy` (así corre en la cola) se usa la hora actual EN UTC: un segundo antes del 2027-01-19 se niega; a las
    00:00 pasa la puerta (registro vacío → aviso de los 85 días que faltan). Una hora sin zona no se puede comparar con
    la puerta y la orden fallaría siempre."""
    monkeypatch.setattr(s19, "pd", _PandasConReloj("2027-01-18 23:59:59"))
    with pytest.raises(SystemExit) as exc:
        s19.run(salida=tmp_path / "c.json", registro_dir=tmp_path / "vacio", calcular=_falla, log=_falla)
    assert isinstance(exc.value.code, str) and "sellado" in exc.value.code
    monkeypatch.setattr(s19, "pd", _PandasConReloj("2027-01-19 00:00:00"))
    msgs = []
    assert s19.run(salida=tmp_path / "c.json", registro_dir=tmp_path / "vacio", calcular=_falla,
                   log=msgs.append) is None
    assert len(msgs) == 1 and "faltan 85 días" in msgs[0]


def test_another_model_with_the_same_prefix_is_an_error(monkeypatch):
    """Solo vale el modelo congelado EXACTO: otro de la misma familia (mismo prefijo) también es un error."""
    from tradingbot.live import registro

    otro = "BTCUSDT-anticipada-k50-L10-000000"
    s19._modelo.cache_clear()
    monkeypatch.setattr(registro, "load_bundle", lambda: {"model_id": otro})
    try:
        with pytest.raises(SystemExit) as exc:
            s19._modelo()
        assert isinstance(exc.value.code, str) and otro in exc.value.code
    finally:
        s19._modelo.cache_clear()


def test_ev_interval_just_above_zero_passes_342_of_600():
    """Criterio 4 justo POR ENCIMA de 0: 342 ganadas y 258 perdidas (barajadas con semilla 1) en las mismas 600 velas
    del caso 341: el cuantil 0,625 % es +0,0023 (entre 0 y el margen 0,02) y el criterio pasa."""
    res, velas = _res(342, 258, seed=1), _velas_cuarto(600)
    q = float(np.quantile(_medias_mano(_pnl_mano(res), velas), 0.00625))
    assert 0 < q < s19.MARGEN  # primero: el límite queda entre 0 y 0,02
    rep = s19.evaluar(_df19(res, velas))
    assert rep["ev_ic_9875"][0] == pytest.approx(q, abs=1e-12)
    assert rep["criterios"]["ev_limite_inferior_mayor_0"] is True
