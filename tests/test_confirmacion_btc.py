"""Confirmaciones de los Estudios 16 (H16b) y 21 con datos SINTÉTICOS (nunca con el registro real, sellado).

Las pruebas de la sección «revisión 2026-12-08» responden al hallazgo C-1 de la revisión final: una sonda de mutaciones
mostró que 16 de 20 cambios del evaluador pasaban las pruebas. Ahora fijan, con valores calculados aquí a mano, lo que
dicen el pre-registro y las notas de procedimiento (docs/01, Estudios 16 y 21; notas del 2026-12-06 y notas comunes del
2026-12-08): el filtro de modelo, la ventana de velas, la regla EV ≥ 0,02, α, el equilibrio de 54,05 %, la binomial
unilateral, Wilson 95 %, el remuestreo por semanas ISO (10 000 veces, semillas 16 y 21, cuantil 2,5 %), el mínimo de
200 del 21 (y ninguno en el 16), las filas sin resultado (se cuentan aparte y no entran en nada), la marca exacta
`umbral_060`, los días perdidos, los dos extremos de la ventana de días exigidos, el informe sin señales y que nada abra
el registro antes de la fecha ni después de evaluado.
"""

import inspect
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from tradingbot.research import confirmacion_btc as cb
from tradingbot.research import dias_perdidos

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _registro(tmp_path, acierto=0.60, por_dia=40, dias=None, seed=0):
    rng = np.random.default_rng(seed)
    d = tmp_path / "btc"
    d.mkdir(parents=True)
    for dia in pd.date_range(cb.INICIO, cb.FIN, freq="D", inclusive="left"):
        if dias is not None and f"{dia:%Y-%m-%d}" not in dias:
            continue
        rows = []
        for t in dia + pd.to_timedelta(np.sort(rng.choice(1440, por_dia, replace=False)), unit="min"):
            p = float(rng.choice([0.57, 0.62]))
            r = "empate" if rng.random() < 0.05 else ("gana" if rng.random() < acierto else "pierde")
            rows.append({"vela": t.isoformat(), "lado": "CALL", "p": p, "ev85": 0.05, "ev87": 0.07,
                         "umbral_060": p >= 0.6, "cuarto_hora": bool(t.minute % 15 == 14), "resultado": r,
                         "modelo": cb.MODELO})
        rows.append({**rows[0], "ev85": 0.01, "vela": (dia + pd.Timedelta(seconds=30)).isoformat()})  # fuera de la regla
        # otro modelo en SU propia vela: si compartiera la de rows[0], drop_duplicates la quitaría y el filtro de
        # modelo no se pondría a prueba (hallazgo C-1)
        rows.append({**rows[0], "modelo": "otro", "vela": (dia + pd.Timedelta(seconds=45)).isoformat()})
        (d / f"{dia:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return d


def test_sellado(tmp_path):
    with pytest.raises(SystemExit):
        cb.run("16", tmp_path, tmp_path / "o.json", hoy=pd.Timestamp("2027-01-18 23:00", tz="UTC"))


def test_carga_aplica_regla_y_modelo(tmp_path):
    d = _registro(tmp_path, por_dia=10)
    df = cb.cargar(d)
    assert len(df) == 10 * 85
    assert (df["modelo"] == cb.MODELO).all() and (df["ev85"] >= 0.02).all()


def test_confirma_con_ventaja_y_no_sin_ella(tmp_path):
    rep = cb.evaluar(cb.cargar(_registro(tmp_path / "a", 0.62)), "16", n_boot=500)
    assert rep["pasa"] and rep["acierto"] > 0.58
    rep = cb.evaluar(cb.cargar(_registro(tmp_path / "b", 0.50)), "16", n_boot=500)
    assert not rep["pasa"]


def test_estudio21_solo_p060_y_minimo(tmp_path):
    df = cb.cargar(_registro(tmp_path, 0.62, por_dia=2))
    rep = cb.evaluar(df, "21", n_boot=300)
    assert rep["operaciones"] == int((df["p"] >= 0.6).sum())
    assert rep["criterios"]["min_ops"] == (rep["operaciones"] >= 200)
    assert "meta_usuario_informativa" in rep


def test_falta_un_dia_no_evalua_y_una_sola_vez(tmp_path):
    todos = {f"{d:%Y-%m-%d}" for d in pd.date_range(cb.INICIO, cb.FIN, freq="D", inclusive="left")}
    d = _registro(tmp_path / "x", dias=todos - {"2026-12-25"}, por_dia=5)
    assert cb.run("16", d, tmp_path / "o.json", hoy=HOY, n_boot=100, log=lambda *_: None) is None
    assert not (tmp_path / "o.json").exists()
    d = _registro(tmp_path / "y", por_dia=5)
    assert cb.run("16", d, tmp_path / "o.json", hoy=HOY, n_boot=100, log=lambda *_: None) is not None
    assert cb.run("16", d, tmp_path / "o.json", hoy=HOY, n_boot=100, log=lambda *_: None) is None


def test_cli_codigo_3_hasta_que_exista_la_salida(tmp_path, monkeypatch):
    """study16conf / study21: 0 solo si existe la salida de SU estudio; 3 mientras no (la cola repite la orden)."""
    from tradingbot import cli

    llamadas = []
    monkeypatch.setattr(cb, "run", lambda estudio: llamadas.append(estudio))
    for e in ("16", "21"):
        monkeypatch.setitem(cb.ESTUDIOS[e], "salida", tmp_path / f"estudio{e}" / "confirmacion.json")
    assert cli.main(["research", "study16conf"]) == 3
    assert cli.main(["research", "study21"]) == 3
    for e, orden in (("16", "study16conf"), ("21", "study21")):
        salida = cb.ESTUDIOS[e]["salida"]
        salida.parent.mkdir()
        salida.write_text("{}", encoding="utf-8")
        assert cli.main(["research", orden]) == 0
        if e == "16":
            assert cli.main(["research", "study21"]) == 3  # la salida del 16 no cumple la orden del 21
    assert llamadas == ["16", "21", "16", "21", "21"]


# --- revisión 2026-12-08 (hallazgo C-1) ------------------------------------------------------------------------------

APERTURA = pd.Timestamp("2027-01-19 00:00", tz="UTC")  # sello del registro: se evalúa desde aquí, no antes
EQ_85 = 1 / 1.85  # equilibrio con pago 85 % y empate reembolsado (54,05 %), escrito aquí a mano
RES = ("gana", "pierde", "empate")
COLUMNAS = ["vela", "lado", "p", "umbral_060", "ev85", "ev87", "cuarto_hora", "resultado", "modelo"]
DIAS = [f"{d:%Y-%m-%d}" for d in pd.date_range("2026-10-26", "2027-01-18", freq="D")]  # 85 días
PERDIDO = "2026-12-25"


def _fila(vela, resultado="gana", p=0.57, umbral="auto", ev85=0.05, ev87=0.07, cuarto=False, modelo=cb.MODELO):
    """Una línea del registro como la escribe live/registro.py: `p` redondeada a 4 decimales y `umbral_060` calculada
    con la probabilidad SIN redondear (por eso pueden discrepar: p real 0,59996 → p = 0.6 y umbral_060 = false).
    `umbral=None` escribe la marca como null (fila sin marca)."""
    t = pd.Timestamp(vela)
    t = t.tz_localize("UTC") if t.tzinfo is None else t
    return {"vela": t.isoformat(), "lado": "CALL", "p": p, "ev85": ev85, "ev87": ev87,
            "umbral_060": (p >= 0.60) if umbral == "auto" else umbral, "cuarto_hora": cuarto,
            "resultado": resultado, "modelo": modelo}


def _sel060(f):
    """La regla C-4 escrita aquí: la marca exacta del registro; solo si es null, la p guardada ≥ 0,60."""
    return f["umbral_060"] if f["umbral_060"] is not None else f["p"] >= 0.60


def _escribir(reg, filas, perdidos=()):
    """Registro sintético: un archivo por día del periodo (vacío si no tiene filas; sin archivo los días perdidos, que
    se declaran en perdidos.txt como lo hace el registro diario) y los de fuera del periodo que traigan las filas."""
    reg.mkdir(parents=True)
    por_dia = {d: [] for d in DIAS if d not in perdidos}
    for f in filas:
        por_dia.setdefault(f["vela"][:10], []).append(f)
    for dia, fs in por_dia.items():
        (reg / f"{dia}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in fs), encoding="utf-8")
    if perdidos:
        (reg / dias_perdidos.ARCHIVO).write_text(
            "# Días del registro que nunca llegaron (prueba sintética)\n"
            + "".join(f"{d}  # sin archivo 14 días después de terminar; declarado el 2027-01-10 (regla mecánica)\n"
                      for d in perdidos), encoding="utf-8")
    return reg


def _como_cargar(filas):
    """DataFrame con la forma que devuelve `cargar` (velas en UTC, ordenadas), para probar `evaluar` directamente."""
    df = pd.DataFrame(filas, columns=COLUMNAS)
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    return df.sort_values("vela").reset_index(drop=True)


def _df(resultados, p=0.62, umbral="auto", semanas=13, seed=0):
    """Una señal por resultado (barajados con `seed`), en velas distintas repartidas por igual en `semanas` semanas
    desde el 2026-10-26."""
    res = np.array(resultados, dtype=object)
    np.random.default_rng(seed).shuffle(res)
    paso = pd.Timedelta(days=7 * semanas) / len(res)
    t0 = pd.Timestamp("2026-10-26", tz="UTC")
    return _como_cargar([_fila((t0 + paso * (i + 0.5)).floor("min"), r, p=p, umbral=umbral) for i, r in enumerate(res)])


def _medir_a_mano(filas, pago=0.85):
    """Conteos, acierto = ganadas / (ganadas + perdidas) y EV medio con empate = 0; las filas sin resultado se cuentan
    aparte y no entran en nada."""
    w = sum(f["resultado"] == "gana" for f in filas)
    perd = sum(f["resultado"] == "pierde" for f in filas)
    e = sum(f["resultado"] == "empate" for f in filas)
    ops = w + perd + e
    return {"operaciones": ops, "sin_empate": w + perd, "aciertos": w, "empates": e, "sin_resultado": len(filas) - ops,
            "acierto": w / (w + perd) if w + perd else None, "ev": (pago * w - perd) / ops if ops else None}


def _wilson95(w, n, z=1.96):
    """Wilson bilateral 95 % con la fórmula escrita aquí."""
    p = w / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    medio = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centro - medio, centro + medio


def _ic_semanas_iso(filas, semilla, n_boot=10_000, cuantiles=(0.025, 0.975)):
    """Réplica independiente del intervalo del EV: semanas ISO completas remuestreadas con reemplazo `n_boot` veces con
    la semilla del estudio; límite inferior = cuantil 2,5 % («IC unilateral 97,5 %» del 16 = «IC 95 %» del 21)."""
    validas = sorted((f for f in filas if f["resultado"] in RES), key=lambda f: f["vela"])
    pnl = np.array([0.85 if f["resultado"] == "gana" else (-1.0 if f["resultado"] == "pierde" else 0.0)
                    for f in validas])
    codes, uniq = pd.factorize(pd.DatetimeIndex([pd.Timestamp(f["vela"]) for f in validas]).strftime("%G-%V"))
    sums = np.bincount(codes, weights=pnl, minlength=len(uniq))
    cnts = np.bincount(codes, minlength=len(uniq)).astype(float)
    idx = np.random.default_rng(semilla).integers(0, len(uniq), size=(n_boot, len(uniq)))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return [float(x) for x in np.quantile(bs, cuantiles)], len(uniq)


def _senales_periodo(seed=2016):
    """Señales del modelo congelado en todo el periodo (menos el día perdido) con todos los casos de la regla:
    ganadas, perdidas, empates, la vela de las 23:59 sin resultado (el registro corre antes de que Binance publique el
    1 s del día siguiente), marca `umbral_060` distinta de la p redondeada, filas sin marca, cuarto de hora con EV87 en
    el borde de 0,02 y un acierto distinto en cada semana ISO (para que el remuestreo por semanas importe)."""
    rng = np.random.default_rng(seed)
    casos = [(0.55, False), (0.57, False), (0.5999, False), (0.6, False), (0.6, True), (0.6123, True), (0.64, True),
             (0.62, None), (0.6, None), (0.5999, None), (0.59, None)]
    filas = []
    for dia in pd.date_range("2026-10-26", "2027-01-18", freq="D", tz="UTC"):
        if f"{dia:%Y-%m-%d}" == PERDIDO:
            continue
        acierto = 0.56 + 0.03 * (int(dia.strftime("%V")) % 5)  # 56–68 % según la semana ISO
        for m in np.sort(rng.choice(np.arange(0, 1438, 2), 8, replace=False)):  # minutos pares, siempre distintos
            p, marca = casos[int(rng.integers(len(casos)))]
            r = "empate" if rng.random() < 0.06 else ("gana" if rng.random() < acierto else "pierde")
            ev87 = float(rng.choice([0.0199, 0.02, 0.05]))
            cuarto = [False, True, None][int(rng.integers(3))]
            filas.append(_fila(dia + pd.Timedelta(minutes=int(m)), r, p=p, umbral=marca, ev87=ev87, cuarto=cuarto))
        filas.append(_fila(dia + pd.Timedelta(minutes=1439), None, p=0.62, umbral=True, cuarto=True))
    return filas


def _ruido(filas):
    """Líneas que la regla deja fuera: otro modelo (en velas propias), EV85 < 0,02, velas fuera del periodo y una línea
    repetida (una fila por vela)."""
    extra = []
    for dia in DIAS[::9]:
        if dia == PERDIDO:
            continue
        extra.append(_fila(f"{dia} 10:01", "gana", p=0.64, modelo="BTCUSDT-anticipada-k50-L10-otro"))
        extra.append(_fila(f"{dia} 10:03", "gana", p=0.64, ev85=0.0199))
    extra += [_fila("2026-10-25 23:59", "gana", p=0.64), _fila("2027-01-19 00:00", "gana", p=0.64), dict(filas[5])]
    return extra


def _prohibido(*_a, **_k):
    raise AssertionError("se abrió (o se evaluó) el registro sellado cuando no tocaba")


def _registro_ilegible(tmp_path):
    """Todos los días con archivo, pero ninguna línea es JSON: si algo abre las señales, falla a la vista."""
    reg = tmp_path / "btc"
    reg.mkdir(parents=True)
    for d in DIAS:
        (reg / f"{d}.jsonl").write_text("{sellado: abrir esto es un error\n", encoding="utf-8")
    return reg


def _k_tal_que(n, cond):
    return next(k for k in range(n, -1, -1) if cond(k))


def test_constantes_preregistradas():
    """Docs/01 (Estudio 16, nota del 2026-12-06; Estudio 21, ídem): 10 000 remuestreos (también por defecto), semillas
    16 y 21, cuantil 2,5 % (nivel bilateral 0,95), α 0,025 y 0,05, mínimo 200 solo en el 21, umbral 0,60 solo en el 21,
    pago 85 % y velas del 2026-10-26 al 2027-01-18. Las pruebas de abajo usan n_boot chico; esto fija la constante."""
    assert cb.N_BOOT == 10_000
    assert inspect.signature(cb.evaluar).parameters["n_boot"].default == 10_000
    assert inspect.signature(cb.run).parameters["n_boot"].default == 10_000
    assert cb.PAGO == 0.85 and cb.EQ == pytest.approx(EQ_85, abs=1e-15)
    assert cb.INICIO == pd.Timestamp("2026-10-26", tz="UTC") and cb.FIN == APERTURA
    assert cb.MODELO == "BTCUSDT-anticipada-k50-L10-35b764"
    e16, e21 = cb.ESTUDIOS["16"], cb.ESTUDIOS["21"]
    claves = ("alfa", "nivel_ev", "min_ops", "umbral_p", "semilla")
    assert tuple(e16[k] for k in claves) == (0.025, 0.95, 0, None, 16)
    assert tuple(e21[k] for k in claves) == (0.05, 0.95, 200, 0.60, 21)
    assert e16["salida"] == Path("results/estudio16/confirmacion.json")
    assert e21["salida"] == Path("results/estudio21/confirmacion.json")


def test_modelo_filtrado_es_el_congelado_de_la_configuracion():
    """El filtro de modelo de `cargar` usa el id del modelo congelado de H16b que guarda la configuración
    (config/senal_anticipada.json, junto con su SHA-256), que es el que el registro diario escribe en cada señal
    (`modelo`). Si no coincidieran, `cargar` descartaría todas las señales y el estudio saldría sin señales, sin avisar.
    Solo se lee la configuración, nunca el registro."""
    meta = json.loads((Path(__file__).resolve().parents[1] / "config" / "senal_anticipada.json")
                      .read_text(encoding="utf-8"))
    assert cb.MODELO == meta["model_id"]


def test_carga_ventana_modelo_regla_y_una_fila_por_vela(tmp_path):
    """`cargar`: velas del 2026-10-26 00:00 al 2027-01-18 23:59 UTC; solo el modelo congelado, filtrado ANTES de quitar
    duplicados (una fila de otro modelo en la misma vela no tapa la del congelado); EV85 ≥ 0,02 (0,02 exacto entra);
    una fila por vela (si una vela se repitiera con otro contenido, cosa que el registro no escribe, cuenta la primera
    línea, nunca la elegida por su resultado); ordenadas por vela aunque el archivo no lo esté."""
    otro = "BTCUSDT-anticipada-k50-L10-otro"
    filas = [
        _fila("2026-10-25 23:59", "gana"),  # antes del periodo
        _fila("2026-10-26 00:00", "gana"),  # primera vela del periodo
        _fila("2026-10-26 00:05", "pierde", modelo=otro),  # otro modelo en su propia vela
        _fila("2026-10-26 00:07", "gana", modelo=otro),  # otro modelo ANTES que el congelado, en la misma vela
        _fila("2026-10-26 00:07", "pierde"),
        _fila("2026-10-26 00:09", "gana", ev85=0.02),  # 0,02 exacto (EV85 redondeado a 4 decimales): entra
        _fila("2026-10-26 00:10", "gana", ev85=0.025),
        _fila("2026-10-26 00:11", "gana", ev85=0.0199),  # fuera de la regla
        _fila("2026-11-30 12:00", "empate"),
        _fila("2026-11-30 12:00", "empate"),  # línea repetida
        _fila("2026-11-30 11:00", "pierde"),  # desordenada dentro del archivo
        _fila("2026-11-30 13:00", "pierde"),
        _fila("2026-11-30 13:00", "gana"),  # la misma vela con otro resultado: cuenta la primera línea
        _fila("2027-01-18 23:59", None),  # última vela del periodo (sin resultado: se carga y se cuenta aparte)
        _fila("2027-01-19 00:00", "gana"),  # después del periodo
    ]
    reg = _escribir(tmp_path / "btc", filas)
    f = reg / "2026-11-30.jsonl"
    f.write_text("\n" + f.read_text(encoding="utf-8") + "   \n", encoding="utf-8")  # líneas en blanco: se saltan
    df = cb.cargar(reg)
    assert [f"{v:%Y-%m-%d %H:%M}" for v in df["vela"]] == [
        "2026-10-26 00:00", "2026-10-26 00:07", "2026-10-26 00:09", "2026-10-26 00:10", "2026-11-30 11:00",
        "2026-11-30 12:00", "2026-11-30 13:00", "2027-01-18 23:59"]
    assert (df["modelo"] == cb.MODELO).all()
    assert df["resultado"].tolist()[1] == "pierde"  # la fila del congelado, no la del otro modelo
    assert df["resultado"].tolist()[6] == "pierde"  # la primera línea de la vela repetida


def test_estudio16_valores_a_mano_y_dia_perdido(tmp_path, monkeypatch, capsys):
    """Estudio 16 de punta a punta, con 10 000 remuestreos (los de verdad) y todo calculado aquí:
    - acierto sin empates; EV y ganancia con empate = 0; las filas sin resultado solo se cuentan (C-3);
    - binomial unilateral frente a 1/1,85 con α = 0,025; Wilson 95 %; cuantil 2,5 % del EV remuestreando las 13
      semanas ISO con semilla 16; sin mínimo de operaciones (el criterio 1 no está entre los «criterios 2–4»);
    - informativos: p ≥ 0,60 con la marca exacta (C-4) y cuarto de hora con pago 87 % y EV87 ≥ 0,02;
    - un día declarado en perdidos.txt cuenta como registrado y sin señales, y el informe lo lista;
    - se evalúa justo al abrir el sello (2027-01-19 00:00 UTC);
    - el informe guarda el commit del código que evaluó (`git_sha`) y el nombre de SU estudio;
    - una segunda corrida no abre el registro, no reescribe el informe y no muestra ningún resultado."""
    filas = _senales_periodo()
    reg = _escribir(tmp_path / "btc", filas + _ruido(filas), perdidos=(PERDIDO,))
    salida = tmp_path / "estudio16" / "confirmacion.json"
    monkeypatch.setattr(cb, "git_sha", lambda: "c0ffee1")
    msgs = []
    rep = cb.run("16", reg, salida, hoy=APERTURA, log=msgs.append)
    a = _medir_a_mano(filas)
    assert a["sin_resultado"] == 84 and a["empates"] > 0
    assert {k: rep[k] for k in a} == pytest.approx(a, rel=1e-12)
    w, n = a["aciertos"], a["sin_empate"]
    lo, hi = _wilson95(w, n)
    assert rep["wilson95"] == pytest.approx([lo, hi], abs=1e-12)
    p = binomtest(w, n, EQ_85, alternative="greater").pvalue
    assert rep["p_binomial"] == pytest.approx(p, rel=1e-9)
    ic, semanas = _ic_semanas_iso(filas, semilla=16)
    assert rep["ev_ic"] == pytest.approx(ic, abs=1e-12) and rep["semanas"] == semanas == 13
    assert rep["ganancia_total"] == pytest.approx(0.85 * w - (n - w), abs=1e-9)
    assert rep["criterios"] == {"binomial": p < 0.025, "wilson95_mayor_equilibrio": lo > EQ_85,
                                "ev_limite_inferior_mayor_0": ic[0] > 0}
    assert rep["pasa"] is True and rep["veredicto"] == "CONFIRMA"  # la ventaja sintética es clara en los tres
    assert rep["informativo"]["p_ge_060"] == pytest.approx(_medir_a_mano([f for f in filas if _sel060(f)]), rel=1e-12)
    cuarto = [f for f in filas if f["cuarto_hora"] and f["ev87"] >= 0.02]
    assert rep["informativo"]["cuarto_hora_pago_87"] == pytest.approx(_medir_a_mano(cuarto, 0.87), rel=1e-12)
    assert rep["alfa"] == 0.025 and rep["equilibrio"] == pytest.approx(EQ_85) and rep["modelo"] == cb.MODELO
    assert rep["velas_periodo"] == ["2026-10-26", "2027-01-18"] and rep["dias_perdidos"] == [PERDIDO]
    assert rep["evaluado"] == str(APERTURA)
    assert rep["git_sha"] == "c0ffee1" and rep["estudio"] == cb.ESTUDIOS["16"]["nombre"]
    guardado = json.loads(salida.read_text(encoding="utf-8"))
    assert guardado["veredicto"] == "CONFIRMA" and guardado["dias_perdidos"] == [PERDIDO]
    assert guardado["ev_ic"] == pytest.approx(ic, abs=1e-12) and guardado["sin_resultado"] == 84
    assert guardado["git_sha"] == "c0ffee1"
    assert len(msgs) == 1 and msgs[0].startswith("Estudio 16: CONFIRMA")
    texto = salida.read_text(encoding="utf-8")
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    msgs.clear()
    assert cb.run("16", reg, salida, hoy=HOY, log=msgs.append) is None
    assert msgs == [f"Estudio 16: ya se evaluó ({salida}); no se repite."]
    assert salida.read_text(encoding="utf-8") == texto and capsys.readouterr().out == ""


def test_estudio21_valores_a_mano(tmp_path):
    """Estudio 21 de punta a punta: solo señales con p ≥ 0,60 según la marca EXACTA `umbral_060` (una p guardada como
    0.6 con marca false no entra; sin marca, p guardada ≥ 0,60); mínimo 200 operaciones; α = 0,05; Wilson 95 %; cuantil
    2,5 % del EV con semilla 21; meta del usuario y cuarto de hora (dentro de p ≥ 0,60, pago 87 %) solo informativos."""
    filas = _senales_periodo()
    reg = _escribir(tmp_path / "btc", filas + _ruido(filas), perdidos=(PERDIDO,))
    rep = cb.run("21", reg, tmp_path / "o21.json", hoy=HOY, log=lambda *_: None)
    sel = [f for f in filas if _sel060(f)]
    assert any(f["p"] == 0.6 and f["umbral_060"] is False for f in filas)  # el caso que la p redondeada confundiría
    a = _medir_a_mano(sel)
    assert {k: rep[k] for k in a} == pytest.approx(a, rel=1e-12)
    w, n = a["aciertos"], a["sin_empate"]
    lo, hi = _wilson95(w, n)
    p = binomtest(w, n, EQ_85, alternative="greater").pvalue
    ic, semanas = _ic_semanas_iso(sel, semilla=21)
    assert rep["wilson95"] == pytest.approx([lo, hi], abs=1e-12) and rep["p_binomial"] == pytest.approx(p, rel=1e-9)
    assert rep["ev_ic"] == pytest.approx(ic, abs=1e-12) and rep["semanas"] == semanas
    assert rep["ganancia_total"] == pytest.approx(0.85 * w - (n - w), abs=1e-9)
    assert rep["estudio"] == cb.ESTUDIOS["21"]["nombre"]
    assert rep["criterios"] == {"min_ops": a["operaciones"] >= 200, "binomial": p < 0.05,
                                "wilson95_mayor_equilibrio": lo > EQ_85, "ev_limite_inferior_mayor_0": ic[0] > 0}
    assert rep["pasa"] == all(rep["criterios"].values())
    assert rep["veredicto"] == ("CONFIRMA" if rep["pasa"] else "NO CONFIRMA")
    assert rep["meta_usuario_informativa"] == {"acierto_ge_060": a["acierto"] >= 0.60, "wilson_lo_ge_058": lo >= 0.58}
    cuarto = [f for f in sel if f["cuarto_hora"] and f["ev87"] >= 0.02]
    assert rep["informativo_cuarto_hora_pago_87"] == pytest.approx(_medir_a_mano(cuarto, 0.87), rel=1e-12)
    assert rep["alfa"] == 0.05 and rep["dias_perdidos"] == [PERDIDO]


def test_sin_senales_no_falla_y_no_confirma(tmp_path):
    """Registro completo con una sola señal y sin resultado (y ninguna con p ≥ 0,60, como le pasa al modelo de ETH):
    se evalúa igual, sin fallar; no hay con qué confirmar. Sin operaciones, acierto y EV quedan vacíos (None), no 0."""
    reg = _escribir(tmp_path / "btc", [_fila("2026-11-03 09:00", None, p=0.57)])
    for e, sin_resultado in (("16", 1), ("21", 0)):
        rep = cb.run(e, reg, tmp_path / f"o{e}.json", hoy=HOY, log=lambda *_: None)
        assert (rep["operaciones"], rep["sin_resultado"], rep["pasa"]) == (0, sin_resultado, False)
        assert rep["acierto"] is None and rep["ev"] is None
        assert rep["veredicto"] == "NO CONFIRMA"
        assert json.loads((tmp_path / f"o{e}.json").read_text(encoding="utf-8"))["veredicto"] == "NO CONFIRMA"


def test_registro_completo_sin_ninguna_senal(tmp_path, monkeypatch):
    """Caso extremo: todos los días registrados y ningún archivo con señales. Se evalúa igual, sin fallar, y no
    confirma. Sin operaciones decididas no se calcula ninguna estadística (ni binomial, ni Wilson, ni intervalo del EV,
    ni ganancia): el informe solo dice que no hay muestra (`criterios` = {"min_ops": False})."""
    reg = _escribir(tmp_path / "btc", [])
    monkeypatch.setattr(cb, "git_sha", lambda: "c0ffee1")
    cero = {"operaciones": 0, "sin_empate": 0, "aciertos": 0, "empates": 0, "sin_resultado": 0, "acierto": None,
            "ev": None}
    for e in ("16", "21"):
        salida = tmp_path / f"estudio{e}" / "confirmacion.json"
        rep = cb.run(e, reg, salida, hoy=HOY, log=lambda *_: None)
        assert {k: rep[k] for k in cero} == cero
        assert rep["criterios"] == {"min_ops": False} and rep["pasa"] is False and rep["veredicto"] == "NO CONFIRMA"
        assert not {"p_binomial", "wilson95", "ev_ic", "semanas", "ganancia_total"} & set(rep)
        assert rep["dias_perdidos"] == [] and rep["git_sha"] == "c0ffee1"
        guardado = json.loads(salida.read_text(encoding="utf-8"))
        assert guardado["veredicto"] == "NO CONFIRMA" and guardado["acierto"] is None and guardado["ev"] is None


@pytest.mark.parametrize("dia", ["2026-10-26", "2027-01-18"])
def test_dia_faltante_en_los_bordes_de_la_ventana(tmp_path, monkeypatch, dia):
    """Se exigen TODOS los días del 2026-10-26 al 2027-01-18, los dos extremos incluidos. Si falta el primero, o el
    último (su archivo lo escribe el registro diario del 2027-01-19, que puede correr después de la cola), no se evalúa
    ni se abre ninguna señal, aunque ya se haya abierto el sello; el aviso es el de `dias_perdidos.aviso_faltantes`."""
    reg = _escribir(tmp_path / "btc", [_fila("2027-01-19 00:00", "gana")])  # el día siguiente ya está: no cuenta
    (reg / f"{dia}.jsonl").unlink()
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    for e in ("16", "21"):
        msgs = []
        assert cb.run(e, reg, tmp_path / f"o{e}.json", hoy=APERTURA, log=msgs.append) is None
        assert msgs == [dias_perdidos.aviso_faltantes(f"Estudio {e}", [dia], APERTURA)]
    assert not list(tmp_path.glob("o*.json"))


def test_binomial_unilateral_alfa_y_equilibrio_de_cada_estudio():
    """Criterio 2: binomial exacta UNILATERAL («mayor que») frente a 54,05 % (pago 85 %, no 87 %); α = 0,025 en el 16
    (familia de 2 del desarrollo) y 0,05 en el 21 (familia de 1). Criterio 3: Wilson bilateral 95 % (z = 1,96)."""
    n = 400
    p1 = lambda k: binomtest(k, n, EQ_85, alternative="greater").pvalue  # noqa: E731
    k = _k_tal_que(n, lambda k: 0.025 < p1(k) < 0.05)  # entre los dos α: el 16 no pasa, el 21 sí
    for estudio, esperado in (("16", False), ("21", True)):
        rep = cb.evaluar(_df(["gana"] * k + ["pierde"] * (n - k)), estudio, n_boot=200)
        assert rep["p_binomial"] == pytest.approx(p1(k), rel=1e-9)
        assert rep["criterios"]["binomial"] is esperado
        assert rep["wilson95"] == pytest.approx(list(_wilson95(k, n)), abs=1e-12)
    k = _k_tal_que(n, lambda k: 0.0125 <= p1(k) < 0.025)  # unilateral < 0,025, pero el doble ya no
    rep = cb.evaluar(_df(["gana"] * k + ["pierde"] * (n - k)), "16", n_boot=200)
    assert rep["criterios"]["binomial"] is True


def test_estudio21_minimo_200_cuenta_empates_y_no_filas_sin_resultado():
    """Criterio 1 del 21: ≥ 200 operaciones (con empates, como en el desarrollo; sin las filas sin resultado)."""
    base = ["gana"] * 120 + ["pierde"] * 70 + ["empate"] * 10 + [None] * 5
    rep = cb.evaluar(_df(base), "21", n_boot=200)
    assert (rep["operaciones"], rep["sin_empate"], rep["sin_resultado"]) == (200, 190, 5)
    assert rep["criterios"]["min_ops"] is True
    rep = cb.evaluar(_df(base[1:]), "21", n_boot=200)
    assert rep["operaciones"] == 199 and rep["criterios"]["min_ops"] is False and not rep["pasa"]


def test_estudio16_sin_minimo_de_operaciones():
    """El 16 no exige ≥ 300 operaciones (nota del 2026-12-06): con 150 y ventaja clara, confirma."""
    rep = cb.evaluar(_df(["gana"] * 110 + ["pierde"] * 35 + ["empate"] * 5, p=0.57), "16")
    assert rep["operaciones"] == 150 and "min_ops" not in rep["criterios"] and rep["pasa"] is True


def test_ev_por_semanas_iso_ve_una_semana_mala():
    """Criterio 4: el remuestreo es por semanas ISO completas. Con una semana de 400 operaciones al 30 % y doce de 60
    al 85 %, la binomial y Wilson pasan, pero el cuantil 2,5 % del EV queda bajo 0: NO confirma. (Con bloques por día
    el límite inferior saldría positivo; con el límite superior, también.)"""
    filas, t0 = [], pd.Timestamp("2026-10-26", tz="UTC")
    for s in range(13):
        n, w = (400, 120) if s == 0 else (60, 51)
        res = ["gana"] * w + ["pierde"] * (n - w)
        np.random.default_rng(s).shuffle(res)
        filas += [_fila((t0 + pd.Timedelta(days=7 * s) + pd.Timedelta(days=7) * (i + 0.5) / n).floor("min"), r)
                  for i, r in enumerate(res)]
    rep = cb.evaluar(_como_cargar(filas), "16")
    ic, semanas = _ic_semanas_iso(filas, semilla=16)
    assert semanas == 13 and rep["ev_ic"] == pytest.approx(ic, abs=1e-12) and ic[0] < 0 < ic[1]
    assert rep["criterios"] == {"binomial": True, "wilson95_mayor_equilibrio": True,
                                "ev_limite_inferior_mayor_0": False}
    assert rep["pasa"] is False


def test_estudio21_meta_del_usuario_solo_informativa():
    """Meta del usuario (Estudio 21, declarada de antemano): ¿acierto puntual ≥ 60 %? ¿límite inferior ≥ 58 %? Se
    informa aparte y NO decide. Fronteras: 60 % exacto sí cuenta; 59 % con límite inferior de ~56,8 % no."""
    rep = cb.evaluar(_df(["gana"] * 300 + ["pierde"] * 200), "21", n_boot=200)
    assert rep["acierto"] == 0.6
    assert rep["meta_usuario_informativa"] == {"acierto_ge_060": True, "wilson_lo_ge_058": False}
    rep = cb.evaluar(_df(["gana"] * 1180 + ["pierde"] * 820), "21", n_boot=200)
    assert 0.56 < _wilson95(1180, 2000)[0] < 0.58
    assert rep["meta_usuario_informativa"] == {"acierto_ge_060": False, "wilson_lo_ge_058": False}
    assert rep["pasa"] is True  # H21 pasa aunque la meta del usuario no se cumpla


def test_p060_marca_exacta_y_respaldo_solo_sin_marca():
    """C-4: «p ≥ 0,60» es la marca `umbral_060` del registro (calculada sin redondear); solo si una fila no la trae se
    usa la p guardada, con ≥ 0,60 (no 0,58 ni > 0,60)."""
    t0 = pd.Timestamp("2026-11-02 08:00", tz="UTC")
    casos = [(0.6, False, False),  # p real 0,59996: se guardó 0.6, la marca dice que no
             (0.6, True, True), (0.6123, True, True), (0.57, False, False),
             (0.6, None, True), (0.62, None, True), (0.5999, None, False), (0.59, None, False)]
    filas = [_fila(t0 + pd.Timedelta(minutes=i), "gana", p=p, umbral=m) for i, (p, m, _) in enumerate(casos)]
    df = _como_cargar(filas)
    assert cb.p060(df).tolist() == [esperado for *_, esperado in casos]
    assert cb.p060(df.iloc[:0]).tolist() == []
    rep = cb.evaluar(df, "21", n_boot=100)
    assert rep["operaciones"] == 4


def test_umbral_distinto_de_060_no_se_evalua(monkeypatch):
    """C-4: solo está programada la marca `umbral_060`; otro umbral daría un estudio distinto del pre-registrado."""
    df = _df(["gana"] * 10 + ["pierde"] * 10)
    monkeypatch.setitem(cb.ESTUDIOS["21"], "umbral_p", 0.58)
    with pytest.raises(ValueError, match="umbral_060"):
        cb.evaluar(df, "21", n_boot=100)


def test_puerta_de_fecha_antes_de_abrir_el_registro(tmp_path, monkeypatch):
    """Sello: hasta el 2027-01-19 00:00 UTC no se abre NINGUNA señal (la prueba vieja usaba un registro vacío y no
    notaba que se cargara antes de mirar la fecha). Un estudio desconocido tampoco abre nada."""
    reg = _registro_ilegible(tmp_path)
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    for e in ("16", "21"):
        with pytest.raises(SystemExit, match="sellado"):
            cb.run(e, reg, tmp_path / f"o{e}.json", hoy=APERTURA - pd.Timedelta(seconds=1), log=_prohibido)
    with pytest.raises(SystemExit, match="desconocido"):
        cb.run("17", reg, tmp_path / "o.json", hoy=HOY, log=_prohibido)
    assert not list(tmp_path.glob("o*.json"))


def test_ya_evaluado_no_abre_ni_reescribe(tmp_path, monkeypatch):
    """Evaluación única: si la salida ya existe, la segunda corrida no abre el registro, no evalúa, no toca el archivo
    y solo dice «ya se evaluó» (nada de resultados)."""
    reg = _registro_ilegible(tmp_path)
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    salida = tmp_path / "estudio" / "confirmacion.json"
    salida.parent.mkdir()
    salida.write_text('{"veredicto": "NO CONFIRMA"}\n', encoding="utf-8")
    antes = salida.stat().st_mtime_ns
    msgs = []
    for e in ("16", "21"):
        assert cb.run(e, reg, salida, hoy=HOY, log=msgs.append) is None
    assert len(msgs) == 2 and all("ya se evaluó" in m for m in msgs)
    assert salida.read_text(encoding="utf-8") == '{"veredicto": "NO CONFIRMA"}\n' and salida.stat().st_mtime_ns == antes


def test_dia_faltante_usa_aviso_faltantes_y_no_abre_nada(tmp_path, monkeypatch):
    """Un día sin archivo y NO declarado perdido bloquea la evaluación: el mensaje es el de
    `dias_perdidos.aviso_faltantes` (el día declarado perdido no figura como faltante) y no se abre ninguna señal."""
    reg = _escribir(tmp_path / "btc", [], perdidos=(PERDIDO,))
    (reg / "2026-12-26.jsonl").unlink()
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    msgs = []
    assert cb.run("16", reg, tmp_path / "o.json", hoy=HOY, log=msgs.append) is None
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 16", ["2026-12-26"], HOY)]
    assert "2026-12-26" in msgs[0] and PERDIDO not in msgs[0]
    assert not (tmp_path / "o.json").exists()


def test_cli_puerta_de_fecha_falla_a_la_vista(tmp_path, monkeypatch):
    """Antes del 2027-01-19 la orden falla (SystemExit con mensaje = código 1, «FALLÓ» en la cola); no es un 3
    («pendiente»), que la cola repetiría sin avisar."""
    from tradingbot import cli

    def sellado(estudio):
        raise SystemExit(f"Estudio {estudio}: el registro está sellado; se evalúa desde el 2027-01-19, no antes.")

    monkeypatch.setattr(cb, "run", sellado)
    for e, orden in (("16", "study16conf"), ("21", "study21")):
        monkeypatch.setitem(cb.ESTUDIOS[e], "salida", tmp_path / f"estudio{e}" / "confirmacion.json")
        with pytest.raises(SystemExit) as exc:
            cli.main(["research", orden])
        assert isinstance(exc.value.code, str) and f"Estudio {e}" in exc.value.code


# --- auditoría independiente de mutaciones (2026-12-08) --------------------------------------------------------------
# Una segunda sonda de mutaciones, escrita por otro agente, halló cambios que las pruebas de arriba no notaban: los
# criterios justo en su frontera (≥ en vez de >), Wilson juzgado con el límite superior, una muestra de solo empates,
# el orden de las comprobaciones de `run` (fecha → ya evaluado → días faltantes), el reloj que usa la CLI y el código
# 0 dado por la carpeta del informe en vez del archivo. Cada prueba de abajo fija uno de ellos.


def _espia(monkeypatch, p=0.001, wilson95=(0.60, 0.70), ev=(0.01, 0.05)):
    """Cambia las tres métricas que usa `evaluar` por versiones falsas con resultado fijo (p binomial, Wilson y el
    intervalo del EV) y anota con qué argumentos se llamó a cada una (por nombre, con sus valores por defecto)."""
    from tradingbot.research import metrics

    llamadas = {"binomial": [], "wilson": [], "remuestreo": []}

    def anotar(nombre, real, a, k):
        args = inspect.signature(real).bind(*a, **k)
        args.apply_defaults()
        llamadas[nombre].append(dict(args.arguments))

    def binomial(*a, **k):
        anotar("binomial", metrics.binom_pvalue_greater, a, k)
        return p

    def wilson(*a, **k):
        anotar("wilson", metrics.wilson, a, k)
        return wilson95

    def remuestreo(*a, **k):
        anotar("remuestreo", metrics.block_bootstrap_mean, a, k)
        return {"mean": (ev[0] + ev[1]) / 2, "lo": ev[0], "hi": ev[1], "p_le_0": 0.5}

    monkeypatch.setattr(cb, "binom_pvalue_greater", binomial)
    monkeypatch.setattr(cb, "wilson", wilson)
    monkeypatch.setattr(cb, "block_bootstrap_mean", remuestreo)
    return llamadas


def test_criterios_estrictos_en_su_frontera_exacta(monkeypatch):
    """Pre-registro (Estudios 16 y 21): «p binomial < α», «Wilson 95 % > 54,05 %» y «límite inferior del EV > 0» son
    desigualdades ESTRICTAS: un valor justo en la frontera NO cumple. La meta del usuario del 21 es «acierto ≥ 60 %» y
    «límite inferior ≥ 58 %»: justo en la frontera, sí. Con datos reales esas igualdades casi nunca ocurren; aquí unas
    métricas falsas las fuerzan para fijar el sentido de cada desigualdad (y que Wilson se juzga con su límite
    inferior, no con el superior)."""
    df = _df(["gana"] * 300 + ["pierde"] * 200)  # acierto 60 % exacto
    frontera = {"binomial": False, "wilson95_mayor_equilibrio": False, "ev_limite_inferior_mayor_0": False}
    for e, alfa in (("16", 0.025), ("21", 0.05)):
        _espia(monkeypatch, p=alfa, wilson95=(cb.EQ, 0.70), ev=(0.0, 0.05))
        rep = cb.evaluar(df, e, n_boot=100)
        assert rep["criterios"] == ({"min_ops": True, **frontera} if e == "21" else frontera)
        assert rep["pasa"] is False
    _espia(monkeypatch, p=0.001, wilson95=(0.58, 0.62), ev=(0.01, 0.05))
    rep = cb.evaluar(df, "21", n_boot=100)
    assert rep["meta_usuario_informativa"] == {"acierto_ge_060": True, "wilson_lo_ge_058": True}
    assert rep["pasa"] is True


def test_metricas_reciben_lo_preregistrado(monkeypatch):
    """Lo que `evaluar` entrega a cada métrica (docs/01, notas del 2026-12-06 y comunes del 2026-12-08):
    - binomial: ganadas, ganadas + perdidas (sin empates ni filas sin resultado) y el equilibrio 1/1,85 (pago 85 %);
    - Wilson: los mismos conteos con z por defecto (1,96: bilateral 95 %);
    - remuestreo: la ganancia de cada operación con resultado (+0,85, −1, empate 0; las filas sin resultado no entran)
      agrupada por semana ISO («%G-%V»: del lunes 2026-12-28 al domingo 2027-01-03 es la semana 2026-53; un domingo
      va con el lunes ANTERIOR), 10 000 veces por defecto, con la semilla del estudio (16 o 21) y nivel 0,95
      (cuantiles 2,5 % y 97,5 %)."""
    filas = [_fila("2026-11-01 23:58", "gana", p=0.62),  # domingo: semana 2026-44
             _fila("2026-11-02 00:00", "pierde", p=0.62),  # lunes: semana 2026-45
             _fila("2026-11-02 00:02", None, p=0.62),  # sin resultado: no entra en nada
             _fila("2026-12-28 00:00", "empate", p=0.62),  # lunes: semana 2026-53
             _fila("2026-12-31 12:00", "gana", p=0.62),
             _fila("2027-01-03 23:59", "gana", p=0.62),  # domingo: todavía la semana 2026-53
             _fila("2027-01-04 00:00", "pierde", p=0.62)]  # lunes: semana 2027-01
    df = _como_cargar(filas)
    for e, semilla in (("16", 16), ("21", 21)):
        llamadas = _espia(monkeypatch)
        cb.evaluar(df, e)
        (b,), (w,), (r,) = llamadas["binomial"], llamadas["wilson"], llamadas["remuestreo"]
        assert (b["k"], b["n"]) == (3, 5) and b["p0"] == EQ_85
        assert (w["k"], w["n"], w["z"]) == (3, 5, 1.96)
        assert [float(x) for x in r["values"]] == [0.85, -1.0, 0.0, 0.85, 0.85, -1.0]
        assert list(r["blocks"]) == ["2026-44", "2026-45", "2026-53", "2026-53", "2026-53", "2027-01"]
        assert (r["n_boot"], r["seed"], r["level"]) == (10_000, semilla, 0.95)


def test_wilson_decide_con_el_limite_inferior():
    """Criterio 3 con datos sin trucos: el límite INFERIOR de Wilson 95 % debe superar 54,05 %. Con 235 ganadas de 400
    (58,75 %), la binomial unilateral da p ≈ 0,033, que cumple el α = 0,05 del 21, pero el intervalo de Wilson
    contiene el equilibrio: el 21 NO confirma."""
    n = 400
    p1 = lambda k: binomtest(k, n, EQ_85, alternative="greater").pvalue  # noqa: E731
    k = _k_tal_que(n, lambda k: 0.025 < p1(k) < 0.05 and _wilson95(k, n)[0] < EQ_85)
    lo, hi = _wilson95(k, n)
    assert k == 235 and lo < EQ_85 < hi
    rep = cb.evaluar(_df(["gana"] * k + ["pierde"] * (n - k)), "21", n_boot=200)
    assert rep["wilson95"] == pytest.approx([lo, hi], abs=1e-12)
    assert rep["criterios"]["binomial"] is True and rep["criterios"]["wilson95_mayor_equilibrio"] is False
    assert rep["pasa"] is False


def test_solo_empates_no_hay_operaciones_decididas():
    """Si todas las operaciones con resultado son empates (reembolsados), no hay ninguna decidida: acierto vacío, EV 0
    y ninguna estadística (ni binomial, ni Wilson, ni intervalo del EV, ni ganancia, ni informativos); el informe solo
    dice que no hay muestra (`criterios` = {"min_ops": False}) y no confirma. El corte es «sin operaciones decididas»,
    no «sin operaciones». Las filas sin resultado se siguen contando aparte."""
    df = _df(["empate"] * 5 + [None] * 2)
    for e in ("16", "21"):
        rep = cb.evaluar(df, e, n_boot=100)
        assert (rep["operaciones"], rep["sin_empate"], rep["empates"], rep["sin_resultado"]) == (5, 0, 5, 2)
        assert rep["acierto"] is None and rep["ev"] == 0.0
        assert rep["criterios"] == {"min_ops": False} and rep["pasa"] is False
        assert not {"p_binomial", "wilson95", "ev_ic", "semanas", "ganancia_total", "informativo",
                    "meta_usuario_informativa", "informativo_cuarto_hora_pago_87"} & set(rep)


def test_puerta_de_fecha_va_antes_que_ya_evaluado(tmp_path, monkeypatch):
    """La fecha se mira PRIMERO. Antes del 2027-01-19 no puede existir un informe legítimo (solo una copia a mano): si
    existiera, la orden falla a la vista (SystemExit con mensaje = código 1, «FALLÓ» en la cola) en vez de darse por
    cumplida con «ya se evaluó» (código 0). No se abre ninguna señal, no se muestra ningún mensaje y el informe
    queda intacto."""
    reg = _registro_ilegible(tmp_path)
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    for e in ("16", "21"):
        salida = tmp_path / f"estudio{e}" / "confirmacion.json"
        salida.parent.mkdir()
        salida.write_text('{"veredicto": "CONFIRMA"}\n', encoding="utf-8")
        with pytest.raises(SystemExit, match="sellado"):
            cb.run(e, reg, salida, hoy=APERTURA - pd.Timedelta(seconds=1), log=_prohibido)
        assert salida.read_text(encoding="utf-8") == '{"veredicto": "CONFIRMA"}\n'


def test_ya_evaluado_responde_antes_que_los_dias_faltantes(tmp_path, monkeypatch):
    """Una vez evaluado, la respuesta es siempre «ya se evaluó», aunque después falte un archivo del registro. El aviso
    de días faltantes diría «No se evaluó: se repite cuando el registro diario los complete» (con «::error::» en GitHub
    por el atraso), y eso sería falso. No se abre ni se evalúa nada."""
    reg = _escribir(tmp_path / "btc", [])
    (reg / "2026-12-26.jsonl").unlink()
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    salida = tmp_path / "estudio" / "confirmacion.json"
    salida.parent.mkdir()
    salida.write_text('{"veredicto": "NO CONFIRMA"}\n', encoding="utf-8")
    for e in ("16", "21"):
        msgs = []
        assert cb.run(e, reg, salida, hoy=HOY, log=msgs.append) is None
        assert msgs == [f"Estudio {e}: ya se evaluó ({salida}); no se repite."]
    assert salida.read_text(encoding="utf-8") == '{"veredicto": "NO CONFIRMA"}\n'


def _reloj(monkeypatch, momento):
    """Reloj falso para `pd.Timestamp.now` (la CLI llama `run` sin `hoy`, así que la puerta usa la hora actual).
    Sin zona horaria devuelve la hora sin zona, como el de verdad, y compararla con el sello en UTC falla a la vista."""
    def ahora(cls, tz=None):
        return momento["t"].tz_convert(tz) if tz is not None else momento["t"].tz_convert(None)

    monkeypatch.setattr(pd.Timestamp, "now", classmethod(ahora))


def test_sin_hoy_la_puerta_usa_el_reloj_en_utc(tmp_path, monkeypatch):
    """`tbot research study16conf` / `study21` llaman `run` SIN `hoy` (así corre la cola de GitHub). La puerta usa
    entonces la hora actual en UTC: un segundo antes del 2027-01-19 00:00 UTC se niega sin abrir nada; justo a esa hora
    evalúa y anota esa hora, en UTC, en «evaluado». (Las demás pruebas pasan `hoy`; esta fija el camino de la CLI con un
    reloj falso y rutas temporales, nunca el registro real.)"""
    reg = _escribir(tmp_path / "btc", [_fila("2026-11-03 09:00", "gana", p=0.62)])
    momento = {"t": APERTURA - pd.Timedelta(seconds=1)}
    _reloj(monkeypatch, momento)
    monkeypatch.setattr(cb, "git_sha", lambda: "c0ffee1")
    for e in ("16", "21"):
        momento["t"] = APERTURA - pd.Timedelta(seconds=1)
        with pytest.raises(SystemExit, match="sellado"):
            cb.run(e, reg, tmp_path / f"o{e}.json", n_boot=100, log=_prohibido)
        assert not (tmp_path / f"o{e}.json").exists()
        momento["t"] = APERTURA
        rep = cb.run(e, reg, tmp_path / f"o{e}.json", n_boot=100, log=lambda *_: None)
        assert rep["evaluado"] == str(APERTURA) == "2027-01-19 00:00:00+00:00" and rep["operaciones"] == 1


def test_aviso_nombra_todos_los_dias_faltantes(tmp_path, monkeypatch):
    """Con varios días sin archivo (los dos extremos de la ventana y uno del medio), el aviso de
    `dias_perdidos.aviso_faltantes` recibe TODOS, en orden, para contarlos y nombrar el más viejo; no se abre nada."""
    reg = _escribir(tmp_path / "btc", [], perdidos=(PERDIDO,))
    faltan = ["2026-10-26", "2026-12-26", "2027-01-18"]
    for d in faltan:
        (reg / f"{d}.jsonl").unlink()
    monkeypatch.setattr(cb, "cargar", _prohibido)
    monkeypatch.setattr(cb, "evaluar", _prohibido)
    for e in ("16", "21"):
        msgs = []
        assert cb.run(e, reg, tmp_path / f"o{e}.json", hoy=HOY, log=msgs.append) is None
        assert msgs == [dias_perdidos.aviso_faltantes(f"Estudio {e}", faltan, HOY)]
        assert "faltan 3 días" in msgs[0] and PERDIDO not in msgs[0]
    assert not list(tmp_path.glob("o*.json"))


def test_toda_senal_seleccionada_se_cuenta_en_el_informe():
    """Cada señal seleccionada se cuenta una sola vez: o es una operación (gana, pierde o empate) o va a
    `sin_resultado`; ninguna desaparece de los conteos. El registro solo escribe esos tres valores o null; si algún día
    apareciera otro (aquí «anulada»), la fila se contaría aparte, como las null, sin entrar en el acierto, el EV ni los
    bloques."""
    df = _df(["gana", "pierde", "empate", None, "anulada"] * 4)
    for e in ("16", "21"):
        rep = cb.evaluar(df, e, n_boot=100)
        assert (rep["operaciones"], rep["sin_empate"], rep["empates"], rep["sin_resultado"]) == (12, 8, 4, 8)
        assert rep["operaciones"] + rep["sin_resultado"] == len(df)


def test_cli_carpeta_con_otros_archivos_no_cuenta_como_evaluado(tmp_path, monkeypatch):
    """La carpeta results/estudio16/ ya existe (guarda dev.json, del desarrollo). El código 0 exige el ARCHIVO del
    informe de confirmación, no su carpeta: mientras no exista, la orden sale con 3 y la cola la repite (si bastara la
    carpeta, `study16conf` saldría con 0 desde ya y la cola la daría por hecha sin evaluar)."""
    from tradingbot import cli

    monkeypatch.setattr(cb, "run", lambda estudio: None)
    for e, orden in (("16", "study16conf"), ("21", "study21")):
        salida = tmp_path / f"estudio{e}" / "confirmacion.json"
        monkeypatch.setitem(cb.ESTUDIOS[e], "salida", salida)
        salida.parent.mkdir()
        (salida.parent / "dev.json").write_text("{}", encoding="utf-8")
        assert cli.main(["research", orden]) == 3


def test_el_informe_solo_lista_los_dias_perdidos_del_periodo(tmp_path, monkeypatch):
    """Revisión del 2026-12-08: si la evaluación se retrasa y mientras tanto se declara perdido un día POSTERIOR al
    periodo (o hay uno anterior), el informe solo nombra los del periodo 2026-10-26 → 2027-01-18."""
    reg = _escribir(tmp_path / "btc", _senales_periodo(), perdidos=(PERDIDO, "2026-10-20", "2027-01-25"))
    monkeypatch.setattr(cb, "git_sha", lambda: "c0ffee1")
    for e in ("16", "21"):
        rep = cb.run(e, reg, tmp_path / f"e{e}" / "confirmacion.json", hoy=pd.Timestamp("2027-02-10", tz="UTC"),
                     n_boot=200, log=lambda *_: None)
        assert rep["dias_perdidos"] == [PERDIDO]
