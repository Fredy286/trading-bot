"""Confirmación del Estudio 35 (ETH) con datos SINTÉTICOS (nunca con el registro real, sellado).

Las pruebas de la sección «revisión 2026-12-08» fijan, con valores calculados aquí a mano, lo que dicen el pre-registro
(27f7935) y las notas de procedimiento del 2026-12-07 y del 2026-12-08 (docs/01, Estudio 35): ≥ 100 operaciones (con
empates, sin las filas sin resultado), binomial exacta unilateral con α = 0,05 frente a 54,05 %, la marca exacta
`umbral_060`, el filtro de modelo y la regla EV ≥ 0,02, Wilson 95 % y ganancia solo informativos, los días perdidos,
los dos extremos de la ventana de días exigidos, el informe sin señales y que nada abra el registro antes de la fecha ni
después de evaluado (como en las confirmaciones de BTC, hallazgo C-1).
"""

import inspect
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from tradingbot.research import confirmacion_eth as ce
from tradingbot.research import dias_perdidos, metrics

HOY = pd.Timestamp("2027-01-20", tz="UTC")


def _registro(tmp_path, acierto=0.62, por_dia=6, frac_060=0.5, dias=None, seed=0):
    rng = np.random.default_rng(seed)
    d = tmp_path / "eth"
    d.mkdir(parents=True)
    for dia in pd.date_range(ce.INICIO, ce.FIN, freq="D", inclusive="left"):
        if dias is not None and f"{dia:%Y-%m-%d}" not in dias:
            continue
        rows = []
        for t in dia + pd.to_timedelta(np.sort(rng.choice(1440, por_dia, replace=False)), unit="min"):
            p = 0.62 if rng.random() < frac_060 else 0.57
            r = "empate" if rng.random() < 0.05 else ("gana" if rng.random() < acierto else "pierde")
            rows.append({"vela": t.isoformat(), "lado": "PUT", "p": p, "ev85": 0.05, "ev87": 0.07,
                         "umbral_060": p >= 0.6, "cuarto_hora": False, "resultado": r, "modelo": ce.MODELO})
        rows.append({**rows[0], "ev85": 0.01, "p": 0.65, "vela": (dia + pd.Timedelta(seconds=30)).isoformat()})
        # el modelo de BTC en SU propia vela: compartiendo la de rows[0], drop_duplicates lo quitaría y el filtro de
        # modelo no se pondría a prueba (hallazgo C-1)
        rows.append({**rows[0], "modelo": "BTCUSDT-anticipada-k50-L10-35b764",
                     "vela": (dia + pd.Timedelta(seconds=45)).isoformat()})
        (d / f"{dia:%Y-%m-%d}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return d


def test_sellado(tmp_path):
    with pytest.raises(SystemExit):
        ce.run(tmp_path, tmp_path / "o.json", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"))


def test_carga_filtra_modelo_y_ev(tmp_path):
    df = ce.cargar(_registro(tmp_path, por_dia=4))
    assert len(df) == 4 * 85 and (df["modelo"] == ce.MODELO).all() and (df["ev85"] >= 0.02).all()


def test_confirma_solo_con_umbral_y_ventaja(tmp_path):
    rep = ce.evaluar(ce.cargar(_registro(tmp_path / "a", 0.64)))
    assert rep["pasa"] and rep["criterios"]["min_ops"]
    assert rep["operaciones"] < rep["informativo_todas_sin_umbral"]["operaciones"]
    assert ce.veredicto(rep) == "CONFIRMA"
    rep = ce.evaluar(ce.cargar(_registro(tmp_path / "b", 0.50)))
    assert not rep["pasa"] and ce.veredicto(rep) == "NO CONFIRMA"


def test_pocas_operaciones_sin_muestra(tmp_path):
    rep = ce.evaluar(ce.cargar(_registro(tmp_path, 0.70, por_dia=2, frac_060=0.2)))
    assert rep["operaciones"] < ce.MIN_OPS and not rep["pasa"]
    assert ce.veredicto(rep) == "SIN MUESTRA SUFICIENTE"


def test_sin_senales_no_falla(tmp_path):
    rep = ce.evaluar(ce.cargar(_registro(tmp_path, por_dia=3, frac_060=0.0)))
    assert rep["operaciones"] == 0 and ce.veredicto(rep) == "SIN MUESTRA SUFICIENTE"


def test_falta_un_dia_y_una_sola_vez(tmp_path):
    todos = {f"{d:%Y-%m-%d}" for d in pd.date_range(ce.INICIO, ce.FIN, freq="D", inclusive="left")}
    d = _registro(tmp_path / "x", dias=todos - {"2027-01-01"})
    assert ce.run(d, tmp_path / "o.json", hoy=HOY, log=lambda *_: None) is None
    assert not (tmp_path / "o.json").exists()
    d = _registro(tmp_path / "y")
    assert ce.run(d, tmp_path / "o.json", hoy=HOY, log=lambda *_: None) is not None
    assert ce.run(d, tmp_path / "o.json", hoy=HOY, log=lambda *_: None) is None


# --- revisión 2026-12-08 ---------------------------------------------------------------------------------------------

APERTURA = pd.Timestamp("2027-01-19 00:00", tz="UTC")  # sello del registro: se evalúa desde aquí, no antes
EQ_85 = 1 / 1.85  # equilibrio con pago 85 % y empate reembolsado (54,05 %), escrito aquí a mano
RES = ("gana", "pierde", "empate")
COLUMNAS = ["vela", "lado", "p", "umbral_060", "ev85", "resultado", "modelo"]
DIAS = [f"{d:%Y-%m-%d}" for d in pd.date_range("2026-10-26", "2027-01-18", freq="D")]  # 85 días
PERDIDO = "2026-11-30"


def _fila(vela, resultado="gana", p=0.62, umbral="auto", ev85=0.05, modelo=ce.MODELO):
    """Una línea del registro de ETH (live/registro.py): `p` redondeada a 4 decimales y `umbral_060` calculada sin
    redondear (p real 0,59996 → p = 0.6 y umbral_060 = false). `umbral=None` escribe la marca como null."""
    t = pd.Timestamp(vela)
    t = t.tz_localize("UTC") if t.tzinfo is None else t
    return {"vela": t.isoformat(), "lado": "PUT", "p": p, "ev85": ev85, "ev87": ev85 + 0.02,
            "umbral_060": (p >= 0.60) if umbral == "auto" else umbral, "cuarto_hora": False,
            "resultado": resultado, "modelo": modelo}


def _sel060(f):
    """La regla escrita aquí: la marca exacta del registro; solo si es null, la p guardada ≥ 0,60."""
    return f["umbral_060"] if f["umbral_060"] is not None else f["p"] >= 0.60


def _escribir(reg, filas, perdidos=()):
    """Registro sintético: un archivo por día del periodo (vacío si no tiene filas; sin archivo los días perdidos,
    declarados en perdidos.txt como lo hace el registro diario) y los de fuera del periodo que traigan las filas."""
    reg.mkdir(parents=True)
    por_dia = {d: [] for d in DIAS if d not in perdidos}
    for f in filas:
        por_dia.setdefault(f["vela"][:10], []).append(f)
    for dia, fs in por_dia.items():
        (reg / f"{dia}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in fs), encoding="utf-8")
    if perdidos:
        (reg / dias_perdidos.ARCHIVO).write_text(
            "# Días del registro que nunca llegaron (prueba sintética)\n"
            + "".join(f"{d}  # sin archivo 14 días después de terminar; declarado el 2026-12-15 (regla mecánica)\n"
                      for d in perdidos), encoding="utf-8")
    return reg


def _como_cargar(filas):
    """DataFrame con la forma que devuelve `cargar` (velas en UTC, ordenadas), para probar `evaluar` directamente."""
    df = pd.DataFrame(filas, columns=COLUMNAS)
    df["vela"] = pd.to_datetime(df["vela"], utc=True)
    return df.sort_values("vela").reset_index(drop=True)


def _velas(n, desde="2026-10-26 00:30"):
    """`n` velas distintas repartidas en las 12 semanas siguientes a `desde`."""
    t0 = pd.Timestamp(desde, tz="UTC")
    return [(t0 + pd.Timedelta(days=84) * (i + 0.5) / n).floor("min") for i in range(n)]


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


def _k_tal_que(n, cond):
    return next(k for k in range(n, -1, -1) if cond(k))


def _prohibido(*_a, **_k):
    raise AssertionError("se abrió (o se evaluó) el registro sellado cuando no tocaba")


def _registro_ilegible(tmp_path):
    """Todos los días con archivo, pero ninguna línea es JSON: si algo abre las señales, falla a la vista."""
    reg = tmp_path / "eth"
    reg.mkdir(parents=True)
    for d in DIAS:
        (reg / f"{d}.jsonl").write_text("{sellado: abrir esto es un error\n", encoding="utf-8")
    return reg


def _senales_periodo(seed=2035):
    """Señales del modelo congelado de ETH en todo el periodo (menos el día perdido): ganadas, perdidas, empates, filas
    sin resultado, marca `umbral_060` distinta de la p redondeada y filas sin marca."""
    rng = np.random.default_rng(seed)
    casos = [(0.55, False), (0.57, False), (0.5999, False), (0.6, False), (0.6, True), (0.6123, True), (0.64, True),
             (0.62, None), (0.6, None), (0.5999, None), (0.59, None)]
    filas = []
    for i, dia in enumerate(pd.date_range("2026-10-26", "2027-01-18", freq="D", tz="UTC")):
        if f"{dia:%Y-%m-%d}" == PERDIDO:
            continue
        for m in np.sort(rng.choice(np.arange(0, 1438, 2), 5, replace=False)):  # minutos pares, siempre distintos
            p, marca = casos[int(rng.integers(len(casos)))]
            r = "empate" if rng.random() < 0.06 else ("gana" if rng.random() < 0.66 else "pierde")
            filas.append(_fila(dia + pd.Timedelta(minutes=int(m)), r, p=p, umbral=marca))
        if i % 3 == 0:  # la vela de las 23:59, sin resultado
            filas.append(_fila(dia + pd.Timedelta(minutes=1439), None, p=0.63))
    return filas


def test_constantes_preregistradas():
    """Pre-registro del Estudio 35 (27f7935) y nota del 2026-12-07: ≥ 100 operaciones, α = 0,05, p ≥ 0,60, modelo
    congelado de ETH, velas del 2026-10-26 al 2027-01-18, pago 85 % (equilibrio 54,05 %) y una sola salida."""
    assert (ce.MIN_OPS, ce.ALFA, ce.UMBRAL_P) == (100, 0.05, 0.60)
    assert ce.MODELO == "ETHUSDT-anticipada-k50-L10-02b1e4"
    assert ce.REGISTRO == Path("results/registro/eth") and ce.SALIDA == Path("results/estudio35/confirmacion.json")
    assert ce.PAGO == 0.85 and ce.EQ == pytest.approx(EQ_85, abs=1e-15)
    assert ce.INICIO == pd.Timestamp("2026-10-26", tz="UTC") and ce.FIN == APERTURA


def test_modelo_filtrado_es_el_congelado_de_la_configuracion():
    """El filtro de modelo de `cargar` usa el id del modelo congelado de ETH que guarda la configuración
    (config/senal_anticipada_eth.json, junto con su SHA-256), que es el que el registro diario escribe en cada señal
    (`modelo`). Si no coincidieran, `cargar` descartaría todas las señales y el estudio saldría «SIN MUESTRA
    SUFICIENTE» sin avisar. Solo se lee la configuración, nunca el registro."""
    meta = json.loads((Path(__file__).resolve().parents[1] / "config" / "senal_anticipada_eth.json")
                      .read_text(encoding="utf-8"))
    assert ce.MODELO == meta["model_id"]


def test_carga_ventana_modelo_regla_y_una_fila_por_vela(tmp_path):
    """`cargar`: velas del 2026-10-26 00:00 al 2027-01-18 23:59 UTC; solo el modelo congelado de ETH, filtrado ANTES de
    quitar duplicados; EV85 ≥ 0,02 (0,02 exacto entra); una fila por vela (si una vela se repitiera con otro contenido,
    cuenta la primera línea, nunca la elegida por su resultado); sin aplicar aún el umbral de p."""
    btc = "BTCUSDT-anticipada-k50-L10-35b764"
    filas = [
        _fila("2026-10-25 23:59"),  # antes del periodo
        _fila("2026-10-26 00:00", p=0.57),  # primera vela (p < 0,60: se carga igual, el umbral va en `evaluar`)
        _fila("2026-10-26 00:05", modelo=btc),  # otro modelo en su propia vela
        _fila("2026-10-26 00:07", "gana", modelo=btc),  # otro modelo ANTES que el congelado, en la misma vela
        _fila("2026-10-26 00:07", "pierde"),
        _fila("2026-10-26 00:09", ev85=0.02),  # 0,02 exacto: entra
        _fila("2026-10-26 00:11", ev85=0.0199),  # fuera de la regla
        _fila("2026-12-01 12:00", "empate"),
        _fila("2026-12-01 12:00", "empate"),  # línea repetida
        _fila("2026-12-01 13:00", "pierde"),
        _fila("2026-12-01 13:00", "gana"),  # la misma vela con otro resultado: cuenta la primera línea
        _fila("2027-01-18 23:59", None),  # última vela del periodo
        _fila("2027-01-19 00:00"),  # después del periodo
    ]
    reg = _escribir(tmp_path / "eth", filas)
    f = reg / "2026-12-01.jsonl"
    f.write_text("\n" + f.read_text(encoding="utf-8") + "   \n", encoding="utf-8")  # líneas en blanco: se saltan
    df = ce.cargar(reg)
    assert [f"{v:%Y-%m-%d %H:%M}" for v in df["vela"]] == [
        "2026-10-26 00:00", "2026-10-26 00:07", "2026-10-26 00:09", "2026-12-01 12:00", "2026-12-01 13:00",
        "2027-01-18 23:59"]
    assert (df["modelo"] == ce.MODELO).all() and df["resultado"].tolist()[1] == "pierde"
    assert df["resultado"].tolist()[4] == "pierde"  # la primera línea de la vela repetida


def test_carga_ordena_por_vela(tmp_path):
    """`cargar` devuelve una fila por vela ORDENADA por vela aunque las líneas del archivo no lo estén (como la de BTC,
    donde el orden fija qué semana recibe cada código del remuestreo)."""
    filas = [_fila("2026-12-01 13:00", "gana"), _fila("2026-12-01 11:00", "pierde"),
             _fila("2026-12-01 12:00", "empate")]
    df = ce.cargar(_escribir(tmp_path / "eth", filas))
    assert [f"{v:%H:%M}" for v in df["vela"]] == ["11:00", "12:00", "13:00"]
    assert df["resultado"].tolist() == ["pierde", "empate", "gana"] and list(df.index) == [0, 1, 2]


def test_valores_a_mano_y_dia_perdido(tmp_path, monkeypatch, capsys):
    """Estudio 35 de punta a punta, todo calculado aquí:
    - selección p ≥ 0,60 con la marca exacta (una p guardada como 0.6 con marca false no entra; sin marca, p ≥ 0,60);
    - las filas sin resultado se cuentan aparte y no entran en operaciones, acierto, EV ni ganancia;
    - criterios: ≥ 100 operaciones (con empates) y binomial unilateral p < 0,05 frente a 1/1,85;
    - informativos: Wilson 95 %, ganancia (empate = 0) y todas las señales sin umbral;
    - un día declarado en perdidos.txt cuenta como registrado y sin señales, y el informe lo lista;
    - se evalúa justo al abrir el sello (2027-01-19 00:00 UTC);
    - el informe guarda el commit del código que evaluó (`git_sha`);
    - una segunda corrida no abre el registro, no reescribe el informe y no muestra ningún resultado."""
    filas = _senales_periodo()
    ruido = [_fila("2026-11-02 10:01", modelo="BTCUSDT-anticipada-k50-L10-35b764"),
             _fila("2026-11-02 10:03", ev85=0.0199), _fila("2027-01-19 00:00"), dict(filas[3])]
    reg = _escribir(tmp_path / "eth", filas + ruido, perdidos=(PERDIDO,))
    salida = tmp_path / "estudio35" / "confirmacion.json"
    monkeypatch.setattr(ce, "git_sha", lambda: "c0ffee1")
    msgs = []
    rep = ce.run(reg, salida, hoy=APERTURA, log=msgs.append)
    sel = [f for f in filas if _sel060(f)]
    assert any(f["p"] == 0.6 and f["umbral_060"] is False for f in filas)  # el caso que la p redondeada confundiría
    a = _medir_a_mano(sel)
    assert a["sin_resultado"] > 0 and a["empates"] > 0
    assert {k: rep[k] for k in a} == pytest.approx(a, rel=1e-12)
    w, n = a["aciertos"], a["sin_empate"]
    p = binomtest(w, n, EQ_85, alternative="greater").pvalue
    assert rep["p_binomial"] == pytest.approx(p, rel=1e-9)
    assert rep["wilson95_informativo"] == pytest.approx(list(_wilson95(w, n)), abs=1e-12)
    assert rep["ganancia_total"] == pytest.approx(0.85 * w - (n - w), abs=1e-9)
    assert rep["criterios"] == {"min_ops": a["operaciones"] >= 100, "binomial": p < 0.05}
    assert rep["pasa"] is True and rep["veredicto"] == "CONFIRMA"  # la ventaja sintética es clara
    assert rep["informativo_todas_sin_umbral"] == pytest.approx(_medir_a_mano(filas), rel=1e-12)
    assert rep["etiqueta_robusta"].startswith("no calculada")
    assert (rep["modelo"], rep["alfa"], rep["umbral_p"], rep["min_ops"]) == (ce.MODELO, 0.05, 0.60, 100)
    assert rep["equilibrio"] == pytest.approx(EQ_85) and rep["velas_periodo"] == ["2026-10-26", "2027-01-18"]
    assert rep["dias_perdidos"] == [PERDIDO] and rep["evaluado"] == str(APERTURA)
    assert rep["git_sha"] == "c0ffee1" and rep["estudio"].startswith("Estudio 35 ")
    guardado = json.loads(salida.read_text(encoding="utf-8"))
    assert guardado["veredicto"] == "CONFIRMA" and guardado["dias_perdidos"] == [PERDIDO]
    assert guardado["sin_resultado"] == a["sin_resultado"] and guardado["operaciones"] == a["operaciones"]
    assert guardado["git_sha"] == "c0ffee1"
    assert len(msgs) == 1 and msgs[0].startswith("Estudio 35: CONFIRMA")
    texto = salida.read_text(encoding="utf-8")
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    msgs.clear()
    assert ce.run(reg, salida, hoy=HOY, log=msgs.append) is None
    assert msgs == [f"Estudio 35: ya se evaluó ({salida}); no se repite."]
    assert salida.read_text(encoding="utf-8") == texto and capsys.readouterr().out == ""


def test_minimo_100_marca_exacta_y_filas_sin_resultado():
    """Criterio 1: ≥ 100 operaciones CON empates (nota del 2026-12-07) y SIN las filas sin resultado; la selección es la
    marca `umbral_060` (sin marca: p guardada ≥ 0,60, no 0,58 ni > 0,60). Con 99, «SIN MUESTRA SUFICIENTE»."""
    elegidas = ([("gana", 0.61, True)] * 50 + [("pierde", 0.61, True)] * 20 + [("empate", 0.61, True)] * 10
                + [("gana", 0.6, None)] * 10 + [("gana", 0.62, None)] * 10)
    fuera = ([("gana", 0.6, False)] * 20 + [("gana", 0.5999, None)] * 15 + [("gana", 0.59, None)] * 15
             + [("gana", 0.57, False)] * 30)
    nulas = [(None, 0.61, True)] * 5
    casos = elegidas + fuera + nulas
    filas = [_fila(t, r, p=p, umbral=m) for t, (r, p, m) in zip(_velas(len(casos)), casos)]
    rep = ce.evaluar(_como_cargar(filas))
    assert (rep["operaciones"], rep["sin_empate"], rep["empates"], rep["sin_resultado"]) == (100, 90, 10, 5)
    assert rep["criterios"]["min_ops"] is True
    assert rep["informativo_todas_sin_umbral"]["operaciones"] == 180
    rep = ce.evaluar(_como_cargar(filas[1:]))  # una ganada menos: 99 operaciones
    assert rep["operaciones"] == 99 and rep["criterios"]["min_ops"] is False
    assert ce.veredicto(rep) == "SIN MUESTRA SUFICIENTE"


def test_binomial_unilateral_con_alfa_005():
    """Criterio 2: binomial exacta UNILATERAL («mayor que») frente a 54,05 % con α = 0,05 (familia de 1)."""
    n = 400
    p1 = lambda k: binomtest(k, n, EQ_85, alternative="greater").pvalue  # noqa: E731
    for cond, pasa in ((lambda k: 0.025 < p1(k) < 0.05, True), (lambda k: 0.05 <= p1(k) < 0.10, False)):
        k = _k_tal_que(n, cond)
        rep = ce.evaluar(_como_cargar([_fila(t, "gana" if i < k else "pierde")
                                       for i, t in enumerate(_velas(n))]))
        assert rep["p_binomial"] == pytest.approx(p1(k), rel=1e-9)
        assert rep["wilson95_informativo"] == pytest.approx(list(_wilson95(k, n)), abs=1e-12)
        assert rep["criterios"] == {"min_ops": True, "binomial": pasa}
        assert ce.veredicto(rep) == ("CONFIRMA" if pasa else "NO CONFIRMA")


def test_umbral_distinto_de_060_no_se_evalua(monkeypatch):
    """Solo está programada la marca `umbral_060`; otro umbral sería un estudio distinto del pre-registrado."""
    df = _como_cargar([_fila(t) for t in _velas(5)])
    monkeypatch.setattr(ce, "UMBRAL_P", 0.58)
    with pytest.raises(ValueError, match="umbral_060"):
        ce.evaluar(df)


def test_puerta_de_fecha_antes_de_abrir_el_registro(tmp_path, monkeypatch):
    """Sello: hasta el 2027-01-19 00:00 UTC no se abre NINGUNA señal (un registro vacío no lo comprobaba)."""
    reg = _registro_ilegible(tmp_path)
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    with pytest.raises(SystemExit, match="sellado"):
        ce.run(reg, tmp_path / "o.json", hoy=APERTURA - pd.Timedelta(seconds=1), log=_prohibido)
    assert not (tmp_path / "o.json").exists()


def test_ya_evaluado_no_abre_ni_reescribe(tmp_path, monkeypatch):
    """Evaluación única: si la salida ya existe, no se abre el registro, no se evalúa, no se toca el archivo y solo se
    dice «ya se evaluó»."""
    reg = _registro_ilegible(tmp_path)
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    salida = tmp_path / "estudio35" / "confirmacion.json"
    salida.parent.mkdir()
    salida.write_text('{"veredicto": "SIN MUESTRA SUFICIENTE"}\n', encoding="utf-8")
    antes = salida.stat().st_mtime_ns
    msgs = []
    assert ce.run(reg, salida, hoy=HOY, log=msgs.append) is None
    assert len(msgs) == 1 and "ya se evaluó" in msgs[0]
    assert salida.read_text(encoding="utf-8") == '{"veredicto": "SIN MUESTRA SUFICIENTE"}\n'
    assert salida.stat().st_mtime_ns == antes


def test_dia_faltante_usa_aviso_faltantes_y_no_abre_nada(tmp_path, monkeypatch):
    """Un día sin archivo y NO declarado perdido bloquea la evaluación con el mensaje de
    `dias_perdidos.aviso_faltantes` (el día perdido no figura como faltante) y sin abrir ninguna señal."""
    reg = _escribir(tmp_path / "eth", [], perdidos=(PERDIDO,))
    (reg / "2027-01-02.jsonl").unlink()
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    msgs = []
    assert ce.run(reg, tmp_path / "o.json", hoy=HOY, log=msgs.append) is None
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 35", ["2027-01-02"], HOY)]
    assert "2027-01-02" in msgs[0] and PERDIDO not in msgs[0]
    assert not (tmp_path / "o.json").exists()


@pytest.mark.parametrize("dia", ["2026-10-26", "2027-01-18"])
def test_dia_faltante_en_los_bordes_de_la_ventana(tmp_path, monkeypatch, dia):
    """Se exigen TODOS los días del 2026-10-26 al 2027-01-18, los dos extremos incluidos: si falta el primero o el
    último (su archivo lo escribe el registro diario del 2027-01-19, que puede correr después de la cola), no se evalúa
    ni se abre ninguna señal, aunque ya se haya abierto el sello."""
    reg = _escribir(tmp_path / "eth", [_fila("2027-01-19 00:00")])  # el día siguiente ya está: no cuenta
    (reg / f"{dia}.jsonl").unlink()
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    msgs = []
    assert ce.run(reg, tmp_path / "o.json", hoy=APERTURA, log=msgs.append) is None
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 35", [dia], APERTURA)]
    assert not (tmp_path / "o.json").exists()


def test_registro_completo_sin_ninguna_senal(tmp_path, monkeypatch):
    """Un caso realista para ETH (nota del 2026-10-29: en sus primeros días el modelo no dio ninguna señal): todos los
    días registrados y ningún archivo con señales. Se evalúa igual, sin fallar, y el veredicto es «SIN MUESTRA
    SUFICIENTE» (no refuta la idea). Sin operaciones decididas no se informa ninguna estadística (ni p binomial, ni
    Wilson, ni ganancia), y acierto y EV quedan vacíos (None), no en 0."""
    reg = _escribir(tmp_path / "eth", [])
    monkeypatch.setattr(ce, "git_sha", lambda: "c0ffee1")
    salida = tmp_path / "estudio35" / "confirmacion.json"
    rep = ce.run(reg, salida, hoy=HOY, log=lambda *_: None)
    cero = {"operaciones": 0, "sin_empate": 0, "aciertos": 0, "empates": 0, "sin_resultado": 0, "acierto": None,
            "ev": None}
    assert {k: rep[k] for k in cero} == cero and rep["informativo_todas_sin_umbral"] == cero
    assert rep["criterios"] == {"min_ops": False, "binomial": False} and rep["pasa"] is False
    assert rep["veredicto"] == "SIN MUESTRA SUFICIENTE"
    assert not {"p_binomial", "wilson95_informativo", "ganancia_total"} & set(rep)
    assert rep["dias_perdidos"] == [] and rep["git_sha"] == "c0ffee1"
    guardado = json.loads(salida.read_text(encoding="utf-8"))
    assert guardado["veredicto"] == "SIN MUESTRA SUFICIENTE" and guardado["acierto"] is None


def test_cli_study35_codigo_3_hasta_que_exista_la_salida(tmp_path, monkeypatch):
    """`tbot research study35`: 0 solo si existe results/estudio35/confirmacion.json; 3 mientras no (la cola deja la
    orden pendiente y la repite); la puerta de fecha sale como error (SystemExit con mensaje = código 1), no como 3."""
    from tradingbot import cli

    llamadas = []
    monkeypatch.setattr(ce, "run", lambda *a, **k: llamadas.append((a, k)))
    monkeypatch.setattr(ce, "SALIDA", tmp_path / "estudio35" / "confirmacion.json")
    assert cli.main(["research", "study35"]) == 3
    ce.SALIDA.parent.mkdir()
    ce.SALIDA.write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study35"]) == 0
    assert llamadas == [((), {}), ((), {})]  # con los valores por defecto: el registro y la salida de verdad
    ce.SALIDA.unlink()

    def sellado(*_a, **_k):
        raise SystemExit("Estudio 35: el registro está sellado; se evalúa desde el 2027-01-19, no antes.")

    monkeypatch.setattr(ce, "run", sellado)
    with pytest.raises(SystemExit) as exc:
        cli.main(["research", "study35"])
    assert isinstance(exc.value.code, str) and "sellado" in exc.value.code


# --- auditoría independiente de mutaciones (2026-12-08) --------------------------------------------------------------
# Una segunda sonda de mutaciones, escrita por otro agente, halló cambios que las pruebas de arriba no notaban: «< 0,05»
# cambiado por «≤ 0,05», la binomial calculada con los empates como perdidas, una muestra de solo empates, el orden de
# las comprobaciones de `run` (fecha → ya evaluado → días faltantes), el reloj que usa la CLI, el código 0 dado por la
# carpeta del informe en vez del archivo y la carga sin ordenar. Cada prueba de abajo (y `test_carga_ordena_por_vela`)
# fija uno de ellos.


def test_binomial_estricta_y_con_lo_preregistrado(monkeypatch):
    """Criterio 2 (pre-registro: «p binomial unilateral < 0,05»): con p = 0,05 justo NO se cumple (una binomial falsa
    fuerza esa igualdad, que con datos reales casi nunca ocurre). La binomial, la del criterio y la informada, recibe
    ganadas, ganadas + perdidas (sin empates ni filas sin resultado) y el equilibrio 1/1,85; Wilson (informativo), los
    mismos conteos con z = 1,96."""
    llamadas = {"binomial": [], "wilson": []}

    def espia(nombre, real, resultado):
        def falsa(*a, **k):
            args = inspect.signature(real).bind(*a, **k)
            args.apply_defaults()
            llamadas[nombre].append(dict(args.arguments))
            return resultado
        return falsa

    monkeypatch.setattr(ce, "binom_pvalue_greater", espia("binomial", metrics.binom_pvalue_greater, 0.05))
    monkeypatch.setattr(ce, "wilson", espia("wilson", metrics.wilson, (0.70, 0.85)))
    casos = ["gana"] * 70 + ["pierde"] * 20 + ["empate"] * 10 + [None] * 3
    rep = ce.evaluar(_como_cargar([_fila(t, r) for t, r in zip(_velas(len(casos)), casos)]))
    assert (rep["operaciones"], rep["sin_empate"], rep["aciertos"], rep["sin_resultado"]) == (100, 90, 70, 3)
    assert rep["criterios"] == {"min_ops": True, "binomial": False} and rep["pasa"] is False
    assert rep["p_binomial"] == 0.05 and ce.veredicto(rep) == "NO CONFIRMA"
    assert llamadas["binomial"] and all(b == {"k": 70, "n": 90, "p0": EQ_85} for b in llamadas["binomial"])
    assert llamadas["wilson"] == [{"k": 70, "n": 90, "z": 1.96}]


def test_empates_no_cuentan_como_perdidas_en_la_binomial():
    """Con datos sin trucos: 236 ganadas de 400 decididas (p ≈ 0,026 < 0,05) más 10 empates confirman H35, porque la
    binomial es sobre ganadas + perdidas (nota del 2026-12-07). Si los empates contaran como perdidas (236 de 410),
    p ≈ 0,084 y no se cumpliría."""
    n, k = 400, 236
    p = binomtest(k, n, EQ_85, alternative="greater").pvalue
    assert p < 0.05 <= binomtest(k, n + 10, EQ_85, alternative="greater").pvalue
    casos = ["gana"] * k + ["pierde"] * (n - k) + ["empate"] * 10
    rep = ce.evaluar(_como_cargar([_fila(t, r) for t, r in zip(_velas(len(casos)), casos)]))
    assert (rep["operaciones"], rep["sin_empate"]) == (410, 400)
    assert rep["p_binomial"] == pytest.approx(p, rel=1e-9)
    assert rep["criterios"] == {"min_ops": True, "binomial": True} and ce.veredicto(rep) == "CONFIRMA"


def test_solo_empates_no_hay_operaciones_decididas():
    """Si todas las operaciones con resultado son empates, no hay ninguna decidida: la binomial no se cumple, acierto
    vacío, EV 0 y no se informa ninguna estadística (ni p binomial, ni Wilson, ni ganancia). Con 100 empates el mínimo
    de operaciones sí se cumple (cuentan los empates), así que el veredicto es «NO CONFIRMA», no «SIN MUESTRA
    SUFICIENTE». Las filas sin resultado se cuentan aparte."""
    casos = ["empate"] * 100 + [None] * 3
    rep = ce.evaluar(_como_cargar([_fila(t, r) for t, r in zip(_velas(len(casos)), casos)]))
    assert (rep["operaciones"], rep["sin_empate"], rep["empates"], rep["sin_resultado"]) == (100, 0, 100, 3)
    assert rep["acierto"] is None and rep["ev"] == 0.0
    assert rep["criterios"] == {"min_ops": True, "binomial": False} and rep["pasa"] is False
    assert ce.veredicto(rep) == "NO CONFIRMA"
    assert not {"p_binomial", "wilson95_informativo", "ganancia_total"} & set(rep)


def test_puerta_de_fecha_va_antes_que_ya_evaluado(tmp_path, monkeypatch):
    """La fecha se mira PRIMERO. Antes del 2027-01-19 no puede existir un informe legítimo (solo una copia a mano): si
    existiera, la orden falla a la vista (SystemExit con mensaje = código 1, «FALLÓ» en la cola) en vez de darse por
    cumplida con «ya se evaluó» (código 0). No se abre ninguna señal y el informe queda intacto."""
    reg = _registro_ilegible(tmp_path)
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    salida = tmp_path / "estudio35" / "confirmacion.json"
    salida.parent.mkdir()
    salida.write_text('{"veredicto": "CONFIRMA"}\n', encoding="utf-8")
    with pytest.raises(SystemExit, match="sellado"):
        ce.run(reg, salida, hoy=APERTURA - pd.Timedelta(seconds=1), log=_prohibido)
    assert salida.read_text(encoding="utf-8") == '{"veredicto": "CONFIRMA"}\n'


def test_ya_evaluado_responde_antes_que_los_dias_faltantes(tmp_path, monkeypatch):
    """Una vez evaluado, la respuesta es siempre «ya se evaluó», aunque después falte un archivo del registro: el aviso
    de días faltantes («No se evaluó: se repite cuando el registro diario los complete») sería falso. No se abre ni se
    evalúa nada."""
    reg = _escribir(tmp_path / "eth", [])
    (reg / "2027-01-02.jsonl").unlink()
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    salida = tmp_path / "estudio35" / "confirmacion.json"
    salida.parent.mkdir()
    salida.write_text('{"veredicto": "SIN MUESTRA SUFICIENTE"}\n', encoding="utf-8")
    msgs = []
    assert ce.run(reg, salida, hoy=HOY, log=msgs.append) is None
    assert msgs == [f"Estudio 35: ya se evaluó ({salida}); no se repite."]
    assert salida.read_text(encoding="utf-8") == '{"veredicto": "SIN MUESTRA SUFICIENTE"}\n'


def test_sin_hoy_la_puerta_usa_el_reloj_en_utc(tmp_path, monkeypatch):
    """`tbot research study35` llama `run` SIN `hoy` (así corre la cola de GitHub). La puerta usa entonces la hora
    actual en UTC: un segundo antes del 2027-01-19 00:00 UTC se niega sin abrir nada; justo a esa hora evalúa y anota
    esa hora, en UTC, en «evaluado». (Reloj falso y rutas temporales, nunca el registro real.)"""
    reg = _escribir(tmp_path / "eth", [_fila("2026-11-03 09:00", "gana")])
    momento = {"t": APERTURA - pd.Timedelta(seconds=1)}

    def ahora(cls, tz=None):  # sin zona devuelve la hora sin zona, como el de verdad
        return momento["t"].tz_convert(tz) if tz is not None else momento["t"].tz_convert(None)

    monkeypatch.setattr(pd.Timestamp, "now", classmethod(ahora))
    monkeypatch.setattr(ce, "git_sha", lambda: "c0ffee1")
    with pytest.raises(SystemExit, match="sellado"):
        ce.run(reg, tmp_path / "o.json", log=_prohibido)
    assert not (tmp_path / "o.json").exists()
    momento["t"] = APERTURA
    rep = ce.run(reg, tmp_path / "o.json", log=lambda *_: None)
    assert rep["evaluado"] == str(APERTURA) == "2027-01-19 00:00:00+00:00" and rep["operaciones"] == 1


def test_aviso_nombra_todos_los_dias_faltantes(tmp_path, monkeypatch):
    """Con varios días sin archivo (los dos extremos de la ventana y uno del medio), el aviso de
    `dias_perdidos.aviso_faltantes` recibe TODOS, en orden, para contarlos y nombrar el más viejo; no se abre nada."""
    reg = _escribir(tmp_path / "eth", [], perdidos=(PERDIDO,))
    faltan = ["2026-10-26", "2026-12-26", "2027-01-18"]
    for d in faltan:
        (reg / f"{d}.jsonl").unlink()
    monkeypatch.setattr(ce, "cargar", _prohibido)
    monkeypatch.setattr(ce, "evaluar", _prohibido)
    msgs = []
    assert ce.run(reg, tmp_path / "o.json", hoy=HOY, log=msgs.append) is None
    assert msgs == [dias_perdidos.aviso_faltantes("Estudio 35", faltan, HOY)]
    assert "faltan 3 días" in msgs[0] and PERDIDO not in msgs[0]
    assert not (tmp_path / "o.json").exists()


def test_cli_carpeta_con_otros_archivos_no_cuenta_como_evaluado(tmp_path, monkeypatch):
    """El código 0 exige el ARCHIVO results/estudio35/confirmacion.json, no su carpeta: con la carpeta creada (por
    ejemplo, con otro archivo dentro) y sin el informe, la orden sale con 3 y la cola la repite."""
    from tradingbot import cli

    monkeypatch.setattr(ce, "run", lambda *a, **k: None)
    monkeypatch.setattr(ce, "SALIDA", tmp_path / "estudio35" / "confirmacion.json")
    ce.SALIDA.parent.mkdir()
    (ce.SALIDA.parent / "dev.json").write_text("{}", encoding="utf-8")
    assert cli.main(["research", "study35"]) == 3


# --- revisión independiente del 2026-12-09: días perdidos de FUERA del periodo ---------------------------------------
# Ninguna prueba ponía en perdidos.txt un día posterior al periodo: llevar el final de la ventana de `perdidos_en` al
# fin de abril o a 2099, o listar todo perdidos.txt, pasaba toda la batería (nota común 6 de docs/01 y regla 2 de
# docs/10: el informe lista solo los días perdidos «de su muestra»). Modelo: la misma prueba de
# tests/test_confirmacion_btc.py.


def test_el_informe_solo_lista_los_dias_perdidos_del_periodo(tmp_path, monkeypatch):
    """La evaluación se retrasa (hoy, 2027-05-20) y mientras tanto el registro diario declara perdidos días POSTERIORES
    al periodo: el 2027-01-19 (el primero después del final), uno de febrero y uno de mayo (después de abril, el tope de
    otros estudios). También hay uno ANTERIOR al inicio (2026-10-25, justo antes). El informe y el archivo guardado
    nombran solo los del periodo 2026-10-26 → 2027-01-18, con el último día incluido. Los de fuera no cambian nada más:
    el informe es idéntico, byte a byte, al de un registro cuyo perdidos.txt solo trae los del periodo."""
    dentro = [PERDIDO, "2027-01-18"]
    fuera = ["2026-10-25", "2027-01-19", "2027-02-01", "2027-05-03"]
    filas = [f for f in _senales_periodo() if f["vela"][:10] not in dentro]  # un día perdido no tiene archivo
    monkeypatch.setattr(ce, "git_sha", lambda: "c0ffee1")
    hoy = pd.Timestamp("2027-05-20", tz="UTC")
    textos = []
    for nombre, perdidos in (("con_fuera", tuple(fuera + dentro)), ("solo_dentro", tuple(dentro))):
        reg = _escribir(tmp_path / nombre / "eth", filas, perdidos=perdidos)
        salida = tmp_path / nombre / "estudio35" / "confirmacion.json"
        rep = ce.run(reg, salida, hoy=hoy, log=lambda *_: None)
        assert rep["dias_perdidos"] == dentro, nombre
        assert json.loads(salida.read_text(encoding="utf-8"))["dias_perdidos"] == dentro, nombre
        textos.append(salida.read_text(encoding="utf-8"))
    assert textos[0] == textos[1]


# --- verificación independiente del 2026-12-12 (verif-dp): los extremos del periodo y el orden ------------------------

def test_el_informe_lista_los_dos_extremos_del_periodo_en_orden(tmp_path, monkeypatch):
    """Días perdidos en los DOS extremos del periodo (el primer día, 2026-10-26, y el último, 2027-01-18) y en medio,
    anotados en perdidos.txt en orden inverso (pasa si un día se declara después que otro más reciente), con uno
    anterior y uno posterior al periodo: el informe y el archivo nombran los tres de dentro, ordenados por fecha."""
    dentro = ["2026-10-26", PERDIDO, "2027-01-18"]
    filas = [f for f in _senales_periodo() if f["vela"][:10] not in dentro]  # un día perdido no tiene archivo
    monkeypatch.setattr(ce, "git_sha", lambda: "c0ffee1")
    reg = _escribir(tmp_path / "eth", filas, perdidos=("2027-01-19", "2027-01-18", PERDIDO, "2026-10-26", "2026-10-25"))
    salida = tmp_path / "estudio35" / "confirmacion.json"
    rep = ce.run(reg, salida, hoy=pd.Timestamp("2027-05-20", tz="UTC"), log=lambda *_: None)
    assert rep["dias_perdidos"] == dentro
    assert json.loads(salida.read_text(encoding="utf-8"))["dias_perdidos"] == dentro
