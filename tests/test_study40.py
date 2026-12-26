"""Evaluador de la confirmación del Estudio 40 con datos sintéticos (nunca llama a Deriv de verdad)."""

import functools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.live.nocturna import PAIRS
from tradingbot.research import study39, study40 as s40
from tradingbot.research.sin_evaluar import SinEvaluar
from tradingbot.research.study22 import BE
from tradingbot.research.study36 import summarize

DESPUES = pd.Timestamp("2027-01-20 15:00", tz="UTC")
_DORMIR_REAL = s40.dormir  # la de verdad, guardada antes de que el fixture `pausas` la cambie


@pytest.fixture(autouse=True)
def pausas(monkeypatch):
    """Ninguna prueba duerme de verdad: las pausas entre los pedidos de un día vacío solo se anotan aquí."""
    vistas = []
    monkeypatch.setattr(s40, "dormir", vistas.append)
    return vistas


class FeedFalso:
    """`_call` como el de DerivFeed: velas cuyo epoch está entre start y end (ambos incluidos)."""

    def __init__(self, series: dict, vacias: dict | None = None, fallo=None, hoy_fuera=False):
        self.series, self.vacias, self.fallo, self.hoy_fuera = series, vacias or {}, fallo, hoy_fuera
        self.llamadas = 0

    def _call(self, req):
        self.llamadas += 1
        if self.fallo is not None and self.llamadas > self.fallo[1]:
            raise self.fallo[0]("fallo sembrado")
        assert req["style"] == "candles" and req["granularity"] == 60
        par = req["ticks_history"][3:]
        a, b = req["start"], req["end"]
        if self.hoy_fuera:  # Deriv fuera de su historial: devuelve las velas de «hoy»
            a, b = int(DESPUES.timestamp()), int(DESPUES.timestamp()) + 3600
            return {"candles": [{"epoch": e, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0}
                                for e in range(a, b, 60)]}
        dia = pd.Timestamp(a, unit="s", tz="UTC").floor("D")
        if dia.strftime("%Y-%m-%d") in self.vacias.get(par, ()):
            return {"candles": []}
        x = self.series[par]
        ep = x.index.as_unit("s").asi8
        m = (ep >= a) & (ep <= b)
        return {"candles": [{"epoch": int(e), "open": o, "high": max(o, c), "low": min(o, c), "close": c}
                            for e, o, c in zip(ep[m], x["o"].to_numpy()[m], x["c"].to_numpy()[m])]}


def _no_llamar(*_a, **_k):
    raise AssertionError("no debía llamar a Deriv")


class FeedProhibido:
    _call = staticmethod(_no_llamar)


def _minutos():
    t = pd.date_range("2026-10-26 19:30", "2027-01-19 00:10", freq="min", tz="UTC")
    return t[(t.hour >= 19) & ~((t.hour == 19) & (t.minute < 30)) | ((t.hour == 0) & (t.minute <= 10))]


@functools.lru_cache(maxsize=None)
def _serie(seed: int, revierte: bool) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t = _minutos()
    x = np.zeros(len(t))
    for i in range(1, len(t)):  # con «revierte», el cierre vuelve con fuerza hacia 0
        x[i] = x[i - 1] * (0.3 if revierte else 1.0) + rng.normal(0, 1e-4)
    c = 1.1 + x
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"o": o, "c": c}, index=t)


# ------------------------------------------------------------------ puerta y segunda corrida

def test_puerta_antes_de_la_fecha_sin_llamar_a_deriv(tmp_path):
    with pytest.raises(SystemExit) as e:
        s40.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"), feed=FeedProhibido(),
                work=tmp_path / "w")
    assert e.value.code not in (0, 3, None) and not isinstance(e.value, SinEvaluar)
    assert not (tmp_path / "c.json").exists() and not (tmp_path / "w").exists()


def test_desde_el_19_de_enero_ya_no_es_puerta(tmp_path):
    feed = FeedFalso({p: _serie(i, False) for i, p in enumerate(PAIRS)}, fallo=(ConnectionError, 0))
    with pytest.raises(SinEvaluar):  # pasó la puerta: llegó a pedir velas
        s40.run(salida=tmp_path / "c.json", hoy=pd.Timestamp("2027-01-19 00:00", tz="UTC"), feed=feed,
                work=tmp_path / "w")


def test_segunda_corrida_no_carga_ni_muestra(tmp_path):
    f = tmp_path / "c.json"
    f.write_text("{}")
    vistos = []
    assert s40.run(salida=f, hoy=DESPUES, feed=FeedProhibido(), work=tmp_path / "w", log=vistos.append) is None
    assert f.read_text() == "{}" and len(vistos) == 1 and "ya se evaluó" in vistos[0]


# ------------------------------------------------------------------ criterios con bordes calculados a mano

def _ops(n, gana, empates=0):
    t = pd.date_range("2026-10-26 22:00", periods=n + empates, freq="15min", tz="UTC")
    d = np.where(np.arange(n + empates) % 2, 1.0, -1.0)
    res = np.r_[d[:gana], -d[gana:n], np.zeros(empates)]
    return pd.DataFrame({"dir": d, "res": res, "par": "EURGBP"}, index=t)


def test_constantes_del_pre_registro_y_de_la_nota():
    assert (s40.N, s40.K, s40.HORA, s40.ALFA, s40.MIN_OPS) == (20, 2.0, 22, 0.05, 300)
    assert s40.INICIO == pd.Timestamp("2026-10-26", tz="UTC") and s40.FIN == pd.Timestamp("2027-01-19", tz="UTC")
    assert s40.COBERTURA_MIN == 0.80 and s40.VELAS_MIN_22H == 30 and BE == pytest.approx(0.540540, abs=1e-6)
    assert study39.DUR == 15 and len(PAIRS) == 19


def test_wilson_en_el_borde_300():
    # A mano: Wilson(180, 300) = 0,5436 > 0,5405; Wilson(179, 300) = 0,5403 < 0,5405 (p = 0,034 sí pasa).
    assert s40.evaluar(_ops(300, 180))["pasa"]
    x = s40.evaluar(_ops(300, 179))
    assert not x["pasa"] and x["criterios"] == {"min_300": True, "p": True, "wilson": False}


def test_alfa_en_el_borde():
    # A mano: binomial(177 de 300 > 54,05 %) p = 0,0480 < 0,05; 176 → p = 0,0608.
    assert s40.evaluar(_ops(300, 177))["criterios"]["p"]
    assert not s40.evaluar(_ops(300, 176))["criterios"]["p"]
    # 1000: 567 → p = 0,0496 (pasa); 566 → p = 0,0565 (no; también protege de un α algo mayor).
    assert s40.evaluar(_ops(1000, 567))["criterios"]["p"]
    assert not s40.evaluar(_ops(1000, 566))["criterios"]["p"]


def test_minimo_de_operaciones_solo_criterio_en_contra():
    x = s40.evaluar(_ops(299, 210))
    assert not x["pasa"] and x["criterios"] == {"min_300": False, "p": True, "wilson": True}
    assert s40.evaluar(_ops(300, 210))["pasa"]


def test_empates_cuentan_como_operacion_pero_no_en_el_acierto():
    # 299 decididas + 1 empate = 300 operaciones; Wilson(179, 299) = 0,5422 > 0,5405.
    x = s40.evaluar(_ops(299, 179, empates=1))
    assert x["operaciones"] == 300 and x["acierto"] == pytest.approx(179 / 299) and x["pasa"]
    assert x["acierto_empate_pierde"] == pytest.approx(179 / 300)


def test_filas_sin_resultado_no_cuentan():
    t = _ops(300, 200)
    t.iloc[0, t.columns.get_loc("res")] = np.nan
    x = s40.evaluar(t)
    assert x["operaciones"] == 299 and not x["criterios"]["min_300"]


def test_veredicto_exige_los_tres_criterios():
    assert s40.veredicto(s40.evaluar(_ops(300, 180))) == "CONFIRMA"
    assert s40.veredicto(s40.evaluar(_ops(300, 179))) == "NO CONFIRMA"  # solo Wilson en contra
    assert s40.veredicto(s40.evaluar(_ops(299, 210))) == "NO CONFIRMA"  # solo el mínimo en contra


def test_moneda_al_aire_no_pasa():
    assert not s40.evaluar(_ops(2000, 1000))["pasa"]


# ------------------------------------------------------------------ regla (hecha a mano)

def _plano(dias=("2026-10-26",)):
    t = pd.DatetimeIndex([])
    for d in dias:
        t = t.append(pd.date_range(f"{d} 19:30", pd.Timestamp(d) + pd.Timedelta(hours=24, minutes=10), freq="min",
                                   tz="UTC"))
    return pd.DataFrame({"o": 1.0, "h": 1.0, "l": 1.0, "c": 1.0}, index=t)


def test_regla_a_mano_entrada_salida_una_a_la_vez_y_solo_22h():
    b = _plano()
    d = "2026-10-26"
    b.loc[pd.Timestamp(f"{d} 21:58", tz="UTC"), "c"] = 1.01  # señal para 21:59: hora 21, fuera
    b.loc[pd.Timestamp(f"{d} 21:59", tz="UTC"), "c"] = 0.98  # señal para 22:00: precio bajo → CALL
    b.loc[pd.Timestamp(f"{d} 22:14", tz="UTC"), "c"] = 1.002  # cierre de t + 14: sube → gana
    b.loc[pd.Timestamp(f"{d} 22:05", tz="UTC"), "c"] = 1.03  # señal para 22:06: bloqueada (ocupado hasta 22:15)
    b.loc[pd.Timestamp(f"{d} 22:39", tz="UTC"), "c"] = 1.03  # señal para 22:40: PUT; salida 22:54 igual → empate
    b.loc[pd.Timestamp(f"{d} 22:59", tz="UTC"), "c"] = 1.03  # señal para 23:00: fuera de la hora
    t = s40.operaciones(b, "EURGBP")
    assert list(t.index) == [pd.Timestamp(f"{d} 22:00", tz="UTC"), pd.Timestamp(f"{d} 22:40", tz="UTC")]
    assert list(t["dir"]) == [1.0, -1.0] and list(t["res"]) == [1.0, 0.0]


def test_salida_es_el_cierre_de_t_mas_14_no_otro():
    b = _plano()
    d = "2026-10-26"
    b.loc[pd.Timestamp(f"{d} 21:59", tz="UTC"), "c"] = 0.98
    b.loc[pd.Timestamp(f"{d} 22:13", tz="UTC"), "c"] = 0.99  # t + 13 baja: no se usa
    b.loc[pd.Timestamp(f"{d} 22:15", tz="UTC"), "c"] = 0.99  # t + 15 baja: no se usa
    b.loc[pd.Timestamp(f"{d} 22:14", tz="UTC"), "c"] = 1.001
    b.loc[pd.Timestamp(f"{d} 22:00", tz="UTC"), "o"] = 1.0005  # entrada = apertura de t
    t = s40.operaciones(b, "EURGBP")
    assert t["res"].iloc[0] == 1.0
    b.loc[pd.Timestamp(f"{d} 22:00", tz="UTC"), "o"] = 1.0015  # apertura por encima del cierre de t + 14 → pierde
    assert s40.operaciones(b, "EURGBP")["res"].iloc[0] == -1.0


def test_fechas_fuera_de_la_muestra_no_entran():
    b = _plano(("2026-10-25", "2026-10-26", "2027-01-18", "2027-01-19"))
    for d in ("2026-10-25", "2026-10-26", "2027-01-18", "2027-01-19"):
        b.loc[pd.Timestamp(f"{d} 21:59", tz="UTC"), "c"] = 0.98
    t = s40.operaciones(b, "EURGBP")
    assert [f"{x:%Y-%m-%d}" for x in t.index] == ["2026-10-26", "2027-01-18"]


def test_es_el_subconjunto_22h_de_h39a():
    b = _serie(7, True).assign(h=np.nan, l=np.nan)[["o", "h", "l", "c"]]
    t39 = study39.trades(b, 20, 2.0, "EURGBP")
    esperado = t39[(t39.index.hour == 22)]
    pd.testing.assert_frame_equal(s40.operaciones(b, "EURGBP"), esperado)
    assert len(esperado) > 100


# ------------------------------------------------------------------ descarga, integridad y fallos

def test_descarga_por_dia_con_cache_y_tramo_1930_0010(tmp_path):
    feed = FeedFalso({"EURGBP": _serie(1, False)})
    v = s40.velas("EURGBP", feed, tmp_path)
    assert feed.llamadas == 85 and len(list((tmp_path / "EURGBP").glob("*.parquet"))) == 85
    assert v.index.min() == pd.Timestamp("2026-10-26 19:30", tz="UTC")
    assert v.index.max() == pd.Timestamp("2027-01-19 00:10", tz="UTC")
    x = _serie(1, False)
    assert np.array_equal(v["o"].to_numpy(), x["o"].to_numpy()) and np.array_equal(v["c"].to_numpy(), x["c"].to_numpy())
    s40.velas("EURGBP", feed, tmp_path)
    assert feed.llamadas == 85  # segunda vez, de la caché


def test_fuera_del_historial_las_velas_de_hoy_se_descartan(tmp_path):
    feed = FeedFalso({}, hoy_fuera=True)
    assert s40.velas("EURGBP", feed, tmp_path).empty


def _corrida(tmp_path, feed, hoy=DESPUES):
    return s40.run(salida=tmp_path / "c.json", hoy=hoy, feed=feed, work=tmp_path / "w", log=lambda *_: None)


def _noches(k):
    return [f"{d:%Y-%m-%d}" for d in s40.noches_habiles()[:k]]


def test_integridad_borde_80_por_ciento(tmp_path):
    series = {p: _serie(i, True) for i, p in enumerate(PAIRS)}
    assert len(s40.noches_habiles()) == 49  # 40 de 49 = 81,6 % basta; 39 = 79,6 % no
    rep = _corrida(tmp_path / "a", FeedFalso(series, vacias={"AUDCAD": _noches(9)}))
    assert rep is not None and len(rep["informativo"]["noches_lunes_a_jueves_sin_velas_22h"]["AUDCAD"]) == 9
    with pytest.raises(SystemExit) as e:
        _corrida(tmp_path / "b", FeedFalso(series, vacias={"USDCAD": _noches(10)}))
    assert e.value.code not in (0, 3, None) and not isinstance(e.value, SinEvaluar)
    assert not (tmp_path / "b" / "c.json").exists() and _noches(10)[-1] in str(e.value)  # lista las fechas


def test_solo_cuentan_las_noches_de_lunes_a_jueves():
    vacio = s40.noches_sin_velas(_plano().iloc[:0])
    assert "2026-10-26" in vacio and "2026-10-29" in vacio  # lunes y jueves
    assert not {"2026-10-30", "2026-10-31", "2026-11-01"} & set(vacio)  # viernes, sábado y domingo no


def test_una_noche_necesita_30_velas_a_las_22h_no_antes():
    b = _plano()  # 2026-10-26: 60 velas a las 22 h
    assert "2026-10-26" not in s40.noches_sin_velas(b)
    h22 = b.index[b.index.hour == 22]
    assert "2026-10-26" not in s40.noches_sin_velas(b.drop(h22[:30]))  # quedan 30
    assert "2026-10-26" in s40.noches_sin_velas(b.drop(h22[:31]))  # quedan 29
    assert "2026-10-26" in s40.noches_sin_velas(b.drop(h22))  # velas de 19:30 a 21:59 y de 23 h: no basta


def test_dia_guarda_los_valores_del_feed_y_no_guarda_dias_vacios(tmp_path):
    d = pd.Timestamp("2026-10-26", tz="UTC")
    e0 = int((d + pd.Timedelta(hours=22)).timestamp())

    class Uno:
        def _call(self, req):
            return {"candles": [{"epoch": e0, "open": 1.1, "high": 1.4, "low": 1.0, "close": 1.2}]}

    v = s40.dia("EURGBP", d, Uno(), tmp_path)
    assert v.loc[pd.Timestamp(e0, unit="s", tz="UTC")].to_dict() == {"o": 1.1, "h": 1.4, "l": 1.0, "c": 1.2}
    w = s40.dia("EURGBP", d, FeedProhibido(), tmp_path)  # de la caché
    assert len(w) == 1 and w.iloc[0].to_dict() == {"o": 1.1, "h": 1.4, "l": 1.0, "c": 1.2}

    class Vacio:
        llamadas = 0

        def _call(self, req):
            Vacio.llamadas += 1
            return {"candles": []}

    d2 = d + pd.Timedelta(days=1)  # martes: cada corrida lo pide 3 veces (precisión del 2026-12-25) y no lo guarda
    assert s40.dia("EURGBP", d2, Vacio(), tmp_path).empty and s40.dia("EURGBP", d2, Vacio(), tmp_path).empty
    assert Vacio.llamadas == 6 and not (tmp_path / "EURGBP" / "2026-10-27.parquet").exists()


def test_fallo_de_red_espera_con_3_y_conserva_lo_descargado(tmp_path):
    feed = FeedFalso({p: _serie(i, True) for i, p in enumerate(PAIRS)}, fallo=(ConnectionError, 100))
    with pytest.raises(SinEvaluar) as e:
        _corrida(tmp_path, feed)
    assert e.value.code == 3 and not (tmp_path / "c.json").exists()
    assert len(list((tmp_path / "w").rglob("*.parquet"))) == 100  # (localmente) lo descargado queda


def test_error_de_deriv_no_es_espera(tmp_path):
    feed = FeedFalso({p: _serie(i, True) for i, p in enumerate(PAIRS)}, fallo=(RuntimeError, 5))
    with pytest.raises(RuntimeError):
        _corrida(tmp_path, feed)
    assert not (tmp_path / "c.json").exists()


# ------------------------------------------------------------------ corrida completa y CLI

def test_corrida_completa_reversion_confirma_y_paseo_al_azar_no(tmp_path):
    rep = _corrida(tmp_path / "r", FeedFalso({p: _serie(i, True) for i, p in enumerate(PAIRS)}))
    assert rep["veredicto"] == "CONFIRMA" and rep["H40"]["operaciones"] >= 300
    guardado = json.loads((tmp_path / "r" / "c.json").read_text())
    assert guardado["veredicto"] == "CONFIRMA" and guardado["periodo_t"] == ["2026-10-26", "2027-01-18"]
    assert set(guardado["informativo"]["por_par"]) == set(PAIRS)
    rep = _corrida(tmp_path / "z", FeedFalso({p: _serie(100 + i, False) for i, p in enumerate(PAIRS)}))
    assert rep["veredicto"] == "NO CONFIRMA"


def test_ahora_es_el_reloj_real_en_utc():
    assert s40.ahora().tz is not None and abs(s40.ahora() - pd.Timestamp.now(tz="UTC")) < pd.Timedelta(minutes=1)


def test_cli_codigos_de_salida_y_run_sin_argumentos(tmp_path, monkeypatch):
    series = {p: _serie(i, True) for i, p in enumerate(PAIRS)}
    monkeypatch.setattr(s40, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s40, "WORK", tmp_path / "w")
    monkeypatch.setattr(s40, "DerivFeed", lambda: FeedFalso(series, fallo=(ConnectionError, 3)))
    monkeypatch.setattr(s40, "ahora", lambda: DESPUES)  # la cola llama a run() sin argumentos
    assert cli.main(["research", "study40"]) == 3  # Deriv no responde: espera
    monkeypatch.setattr(s40, "DerivFeed", lambda: FeedFalso(series))
    assert cli.main(["research", "study40"]) == 0 and (tmp_path / "c.json").exists()
    monkeypatch.setattr(s40, "DerivFeed", lambda: FeedProhibido())
    assert cli.main(["research", "study40"]) == 0  # ya evaluado: no llama a Deriv


# --- verificación independiente del 2026-12-25 (sesión local): pruebas que matan errores sembrados que sobrevivían.
# Cubre: rutas por defecto y reloj (como la cola), informe igual a la regla par por par, puerta con el resultado ya
# escrito, petición del día entera, pares exactos, Bollinger (ddof = 0, K = 2, velas reales con huecos), una a la
# vez en el borde de 15 min, empates (< 1e-9), Wilson en el borde con muestra grande, EV al 85 % y CALL/PUT.

_PARES_PRE_REGISTRO = ("AUDCAD", "AUDCHF", "AUDJPY", "AUDNZD", "AUDUSD", "EURAUD", "EURCAD", "EURCHF", "EURGBP",
                       "EURJPY", "EURNZD", "GBPAUD", "GBPCAD", "GBPCHF", "GBPJPY", "GBPNZD", "NZDJPY", "NZDUSD",
                       "USDCAD")


def _t(hm, d="2026-10-26"):
    return pd.Timestamp(f"{d} {hm}", tz="UTC")


def test_rutas_pares_y_reloj_fijados():
    """Archivo de salida y caché de la nota (punto 1 y 2), los 19 pares exactos del Estudio 39 y el reloj en UTC."""
    assert s40.SALIDA == Path("results/estudio40/confirmacion.json")
    assert s40.WORK == Path("data/raw/deriv_velas_conf")  # separadas de las de desarrollo (data/raw/deriv_velas)
    assert s40.REF_DESARROLLO == 0.567
    assert PAIRS == _PARES_PRE_REGISTRO  # un cambio en live/nocturna.py no puede cambiar la muestra en silencio
    assert str(s40.ahora().tz) == "UTC"  # solo la zona horaria; no depende de la fecha de hoy


def test_corrida_como_la_cola_rutas_por_defecto_e_informe_par_por_par(tmp_path, monkeypatch):
    """run() sin argumentos (como la cola): rutas relativas por defecto y reloj fijado. El informe es exactamente la
    regla aplicada par por par a las velas de cada par (sin mezclar pares), con filas sin resultado fuera."""
    hueco = pd.date_range("2026-11-03 22:16", "2026-11-03 22:35", freq="min", tz="UTC")  # quedan 40 velas a las 22 h
    series = {p: _serie(i, True).drop(hueco) for i, p in enumerate(PAIRS)}
    series["EURGBP"] = series["EURGBP"].round(4)  # precios con 4 decimales: aparecen empates
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(s40, "ahora", lambda: DESPUES)
    monkeypatch.setattr(s40, "DerivFeed", lambda: FeedFalso(series))
    rep = s40.run(log=lambda *_: None)
    assert Path("results/estudio40/confirmacion.json").exists()
    assert len(list(Path("data/raw/deriv_velas_conf").glob("*/*.parquet"))) == 19 * 85
    t = pd.concat([s40.operaciones(series[p], p) for p in PAIRS])
    m = t["res"].notna()
    assert not m.all() and (t["res"] == 0).any()  # hay filas sin resultado y empates: la prueba los ejercita
    esperado = summarize(t)
    assert rep["H40"]["operaciones"] == int(m.sum())
    for k in ("acierto", "lo95", "p", "ev", "call", "put", "acierto_empate_pierde"):
        assert rep["H40"][k] == pytest.approx(esperado[k], rel=1e-12), k
    inf = rep["informativo"]
    assert inf["por_par"] == pytest.approx({p: summarize(g)["acierto"] for p, g in t.groupby("par")}, rel=1e-12)
    noches = len(set(t.index[m].strftime("%Y-%m-%d")))
    assert inf["operaciones_por_noche_con_operaciones"] == pytest.approx(m.sum() / noches)
    assert inf["referencia_desarrollo_H39a_22h"] == 0.567 and inf["noches_lunes_a_jueves"] == 49
    assert rep["pares"] == list(PAIRS) and rep["equilibrio"] == BE and rep["alfa"] == 0.05
    assert rep["minimo_operaciones"] == 300 and rep["evaluado"] == str(DESPUES)
    assert rep["regla"] == {"N": 20, "K": 2.0, "hora_utc": 22, "vencimiento_min": 15, "una_a_la_vez": True}
    guardado = json.loads(Path("results/estudio40/confirmacion.json").read_text(encoding="utf-8"))
    assert guardado["veredicto"] == rep["veredicto"] and guardado["H40"]["operaciones"] == int(m.sum())
    monkeypatch.setattr(s40, "DerivFeed", lambda: FeedProhibido())
    assert cli.main(["research", "study40"]) == 0  # la CLI mira el mismo archivo por defecto y no descarga nada


def test_puerta_antes_de_ya_evaluado(tmp_path):
    """Antes del 2027-01-19 es error (código 1) aunque el archivo de resultado ya exista (nota, punto 1)."""
    f = tmp_path / "c.json"
    f.write_text("{}")
    with pytest.raises(SystemExit) as e:
        s40.run(salida=f, hoy=pd.Timestamp("2027-01-18 23:59", tz="UTC"), feed=FeedProhibido(), work=tmp_path / "w",
                log=lambda *_: None)
    assert e.value.code not in (0, 3, None) and not isinstance(e.value, SinEvaluar) and f.read_text() == "{}"


def test_cada_peticion_pide_el_tramo_entero_del_dia(tmp_path):
    """Una petición por día: velas de 1 min de 19:30 a 00:10 UTC y un tope que deja entrar las 281 velas."""
    vistas = []

    class Registra(FeedFalso):
        def _call(self, req):
            vistas.append(dict(req))
            return super()._call(req)

    s40.velas("EURGBP", Registra({"EURGBP": _serie(1, False)}), tmp_path)
    assert len(vistas) == 85
    for d, req in zip(pd.date_range("2026-10-26", periods=85, freq="D", tz="UTC"), vistas):
        a = int((d + pd.Timedelta(hours=19, minutes=30)).timestamp())
        b = int((d + pd.Timedelta(hours=24, minutes=10)).timestamp())
        assert req["ticks_history"] == "frxEURGBP" and req["style"] == "candles" and req["granularity"] == 60
        assert (req["start"], req["end"]) == (a, b) and req["count"] >= 281


def _alterna(x2159, espejo=False):
    """Noche con cierres que alternan 0,999 / 1,001 y el cierre de las 21:59 en x2159 (señal para las 22:00).
    Con `espejo`, la noche reflejada alrededor de 1 (cierres 2 − c): la misma distancia, pero por arriba."""
    b = _plano()
    k = np.asarray((b.index - _t("21:40")) // pd.Timedelta(minutes=1))
    b["c"] = np.where(k % 2, 1.001, 0.999)
    b.loc[_t("21:59"), "c"] = x2159
    if espejo:
        b["c"] = 2.0 - b["c"]
    return b


def test_bollinger_desviacion_poblacional_y_k_2_en_el_borde():
    # A mano: ventana de 20 cierres (19 alternos y x). x = 0,99763 queda a 2,0076 desviaciones (ddof = 0) bajo la
    # media: CALL (reflejada, por encima: PUT). Con ddof = 1 serían 1,957 (sin señal); con K = 2,01, tampoco.
    # x = 0,99765 queda a 1,994: sin señal con K = 2 (con K = 1,99 la habría), por debajo y por encima.
    for espejo, lado in ((False, 1.0), (True, -1.0)):
        t = s40.operaciones(_alterna(0.99763, espejo), "EURGBP")
        assert list(t.index) == [_t("22:00")] and list(t["dir"]) == [lado], espejo
        assert s40.operaciones(_alterna(0.99765, espejo), "EURGBP").empty, espejo


def test_bollinger_ventana_de_20_cierres_para_media_y_desviacion():
    # Un cierre de 0,95 a las 21:39 queda FUERA de la ventana de 20 cierres que termina a las 21:59: 19 cierres
    # planos y 0,996 dan CALL para las 22:00. A las 21:40 queda DENTRO: la desviación crece y no hay señal.
    for lejos, esperado in (("21:39", [_t("22:00")]), ("21:40", [])):
        b = _plano()
        b.loc[_t(lejos), "c"] = 0.95
        b.loc[_t("21:59"), "c"] = 0.996
        assert list(s40.operaciones(b, "EURGBP").index) == esperado, lejos


def test_bollinger_usa_las_ultimas_20_velas_reales_aunque_haya_hueco():
    # Sin velas de 21:45 a 22:09 (como una pausa de Deriv o la reapertura del domingo): la banda del cierre de las
    # 22:10 usa las 19 velas reales anteriores al hueco y esa vela (no minutos vacíos), y da CALL para las 22:11.
    b = _plano().drop(pd.date_range(_t("21:45"), _t("22:09"), freq="min"))
    b.loc[_t("22:10"), "c"] = 0.98
    t = s40.operaciones(b, "EURGBP")
    assert list(t.index) == [_t("22:11")] and list(t["dir"]) == [1.0] and list(t["res"]) == [0.0]


def test_una_a_la_vez_borde_exacto_de_15_min():
    # Operación a las 22:00 (ocupado hasta las 22:15): la señal para las 22:15 sí entra; la de las 22:14, no.
    b = _plano()
    b.loc[_t("21:59"), "c"] = 0.98
    b.loc[_t("22:14"), "c"] = 1.03
    t = s40.operaciones(b, "EURGBP")
    assert list(t.index) == [_t("22:00"), _t("22:15")] and list(t["dir"]) == [1.0, -1.0]
    b = _plano()
    b.loc[_t("21:59"), "c"] = 0.98
    b.loc[_t("22:13"), "c"] = 1.03
    assert list(s40.operaciones(b, "EURGBP").index) == [_t("22:00")]


def test_empate_solo_con_diferencia_menor_que_1e9():
    # Nota, punto 4: |cierre de t + 14 − apertura de t| < 1e-9 es empate. Un punto (1e-5) ya decide.
    for dx, res in ((1e-5, 1.0), (-1e-5, -1.0), (5e-10, 0.0)):
        b = _plano()
        b.loc[_t("21:59"), "c"] = 0.98
        b.loc[_t("22:14"), "c"] = 1.0 + dx
        t = s40.operaciones(b, "EURGBP")
        assert list(t.index) == [_t("22:00")] and list(t["res"]) == [res], dx


def test_wilson_en_el_borde_con_muestra_grande():
    # A mano: Wilson(785, 1385) = 0,54054065 > 0,54054054 (equilibrio) por 1,1e-7; con z = 1,9605 ya no pasaría.
    # Wilson(784, 1385) = 0,53982 < equilibrio y p = 0,030 < 0,05: falla solo Wilson.
    assert s40.evaluar(_ops(1385, 785))["pasa"]
    x = s40.evaluar(_ops(1385, 784))
    assert not x["pasa"] and x["criterios"] == {"min_300": True, "p": True, "wilson": False}


def test_informativos_ev_al_85_y_call_put():
    # Nota, punto 7. EV: (179 · 0,85 − 120) / 300 con el empate como 0. CALL 8 de 10; PUT 3 de 10.
    assert s40.evaluar(_ops(299, 179, empates=1))["ev"] == pytest.approx((179 * 0.85 - 120) / 300)
    t = pd.DataFrame({"dir": [1.0] * 10 + [-1.0] * 10, "res": [1.0] * 8 + [-1.0] * 2 + [-1.0] * 3 + [1.0] * 7,
                      "par": "EURGBP"}, index=pd.date_range("2026-10-26 22:00", periods=20, freq="15min", tz="UTC"))
    x = s40.evaluar(t)
    assert x["call"] == pytest.approx(0.8) and x["put"] == pytest.approx(0.3)


# ------------------------------------------------------------------ precisión del 2026-12-25: días vacíos y domingos

class FeedVacio:
    """Deriv responde sin ninguna vela: anota el día de cada pedido."""

    def __init__(self):
        self.dias = []

    def _call(self, req):
        self.dias.append(f"{pd.Timestamp(req['start'], unit='s', tz='UTC'):%Y-%m-%d}")
        return {"candles": []}


class FeedPasajero(FeedFalso):
    """Como FeedFalso, pero las primeras `veces` respuestas de cada día de `dias` llegan vacías (vacío pasajero)."""

    def __init__(self, series, dias, veces):
        super().__init__(series)
        self.faltan = dict.fromkeys(dias, veces)

    def _call(self, req):
        r = super()._call(req)
        d = f"{pd.Timestamp(req['start'], unit='s', tz='UTC'):%Y-%m-%d}"
        if self.faltan.get(d, 0) > 0:
            self.faltan[d] -= 1
            return {"candles": []}
        return r


def test_dia_vacio_se_pide_3_veces_salvo_el_sabado(tmp_path, pausas):
    # Semana del lunes 2026-11-02 al domingo 2026-11-08: 3 pedidos por día vacío (con 2 pausas); el sábado 7, uno.
    for d in pd.date_range("2026-11-02", periods=7, freq="D", tz="UTC"):
        feed, sabado = FeedVacio(), d.day_name() == "Saturday"
        pausas.clear()
        assert s40.dia("EURGBP", d, feed, tmp_path).empty
        assert feed.dias == [f"{d:%Y-%m-%d}"] * (1 if sabado else 3), d
        assert pausas == ([] if sabado else [2.0, 5.0]), d
    assert not list(tmp_path.rglob("*.parquet"))  # un día vacío nunca se guarda: la corrida siguiente lo vuelve a pedir


def test_vacio_pasajero_y_luego_velas_se_usan_y_se_guardan(tmp_path, pausas):
    serie = _serie(1, False)
    d = pd.Timestamp("2026-11-02", tz="UTC")  # lunes
    tramo = serie[(serie.index >= _t("19:30", "2026-11-02")) & (serie.index <= _t("00:10", "2026-11-03"))]
    assert len(tramo) == 281
    for veces in (1, 2):  # 1 o 2 respuestas vacías y luego las velas: las trae el 2.º o el 3.er pedido
        w = tmp_path / f"v{veces}"
        feed = FeedPasajero({"EURGBP": serie}, ["2026-11-02"], veces)
        pausas.clear()
        v = s40.dia("EURGBP", d, feed, w)
        assert feed.llamadas == veces + 1 and pausas == [2.0, 5.0][:veces]
        assert list(v.index) == list(tramo.index) and np.array_equal(v["c"].to_numpy(), tramo["c"].to_numpy())
        c = s40.dia("EURGBP", d, FeedProhibido(), w)  # quedó en la caché (el parquet guarda el índice en ms)
        assert list(c.index) == list(v.index) and list(c.columns) == list(v.columns)
        assert np.array_equal(c.to_numpy(), v.to_numpy())
    # 3 respuestas vacías: no hay un 4.º pedido; el día queda vacío y sin caché.
    feed = FeedPasajero({"EURGBP": serie}, ["2026-11-02"], 3)
    assert s40.dia("EURGBP", d, feed, tmp_path / "v3").empty and feed.llamadas == 3
    assert not list((tmp_path / "v3").rglob("*.parquet"))
    # El sábado no se vuelve a pedir (mercado cerrado): un vacío ese día queda vacío.
    feed = FeedPasajero({"EURGBP": serie}, ["2026-11-07"], 1)
    assert s40.dia("EURGBP", pd.Timestamp("2026-11-07", tz="UTC"), feed, tmp_path / "s").empty
    assert feed.llamadas == 1


def test_vacios_pasajeros_no_quitan_noches_de_la_muestra(tmp_path, pausas):
    # Cada día de la muestra salvo los 12 sábados llega vacío 2 veces y luego bien: las velas son las de siempre.
    serie = _serie(3, True)
    dias = pd.date_range("2026-10-26", "2027-01-18", freq="D", tz="UTC")
    feed = FeedPasajero({"EURGBP": serie}, [f"{d:%Y-%m-%d}" for d in dias if d.day_name() != "Saturday"], 2)
    v = s40.velas("EURGBP", feed, tmp_path)
    assert len(dias) == 85 and feed.llamadas == 73 * 3 + 12 and len(pausas) == 73 * 2
    assert list(v.index) == list(serie.index) and np.array_equal(v["c"].to_numpy(), serie["c"].to_numpy())
    assert s40.noches_sin_velas(v) == [] and s40.noches_sin_velas(v, s40.domingos()) == []


def test_un_domingo_se_lista_con_menos_de_30_velas_a_las_22h():
    dom = s40.domingos()  # los 12 domingos: del 2026-11-01 al 2027-01-17, cada 7 días
    esperado = pd.date_range("2026-11-01", periods=12, freq="7D", tz="UTC")
    assert list(dom) == list(esperado) and esperado[-1] == pd.Timestamp("2027-01-17", tz="UTC")
    b = _plano(("2026-11-01",))  # domingo: 60 velas a las 22 h
    h22 = b.index[b.index.hour == 22]
    assert "2026-11-01" not in s40.noches_sin_velas(b, dom)
    assert "2026-11-01" not in s40.noches_sin_velas(b.drop(h22[:30]), dom)  # quedan 30
    assert "2026-11-01" in s40.noches_sin_velas(b.drop(h22[:31]), dom)  # quedan 29
    vacio = s40.noches_sin_velas(b.iloc[:0], dom)
    assert vacio == [f"{d:%Y-%m-%d}" for d in dom]  # solo domingos...
    assert not set(vacio) & set(s40.noches_sin_velas(b.iloc[:0]))  # ...y ninguno entre las de lunes a jueves


def test_informe_lista_los_domingos_sin_velas_y_la_integridad_no_cambia(tmp_path, pausas):
    dom = [f"{d:%Y-%m-%d}" for d in s40.domingos()]
    series = {p: _serie(i, True) for i, p in enumerate(PAIRS)}
    # AUDCAD: los 12 domingos vacíos y 9 noches de lunes a jueves (lo máximo que deja la integridad);
    # EURGBP: 2 domingos vacíos. Los domingos solo se listan: no cuentan en la integridad.
    rep = _corrida(tmp_path, FeedFalso(series, vacias={"AUDCAD": dom + _noches(9), "EURGBP": dom[:2]}))
    inf = rep["informativo"]
    assert inf["noches_domingo_sin_velas_22h"] == {"AUDCAD": dom, "EURGBP": dom[:2]}
    assert inf["noches_lunes_a_jueves_sin_velas_22h"] == {"AUDCAD": _noches(9)}
    assert inf["noches_domingo"] == 12 and inf["noches_lunes_a_jueves"] == 49
    guardado = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert guardado["informativo"]["noches_domingo_sin_velas_22h"] == {"AUDCAD": dom, "EURGBP": dom[:2]}
    assert len(pausas) == 2 * (12 + 9 + 2)  # cada día vacío se pidió 3 veces (2 pausas)


def test_fallo_de_red_avisa_con_error_y_el_tipo_de_error(tmp_path, capsys, monkeypatch):
    series = {p: _serie(i, True) for i, p in enumerate(PAIRS)}
    with pytest.raises(SinEvaluar) as e:
        _corrida(tmp_path / "a", FeedFalso(series, fallo=(ConnectionResetError, 3)))
    msg = str(e.value)
    assert e.value.code == 3
    assert msg.startswith("::error::Estudio 40: Deriv no responde (AUDCAD: ConnectionResetError: fallo sembrado).")
    # Por la CLI, como la cola: imprime la línea con «::error::» y sale con 3.
    monkeypatch.setattr(s40, "SALIDA", tmp_path / "c.json")
    monkeypatch.setattr(s40, "WORK", tmp_path / "w")
    monkeypatch.setattr(s40, "DerivFeed", lambda: FeedFalso(series, fallo=(ConnectionError, 0)))
    monkeypatch.setattr(s40, "ahora", lambda: DESPUES)
    capsys.readouterr()
    assert cli.main(["research", "study40"]) == 3
    assert capsys.readouterr().out.startswith("::error::Estudio 40: Deriv no responde (AUDCAD: ConnectionError: ")


def test_las_pausas_salen_de_la_constante_y_dormir_duerme_de_verdad(tmp_path, pausas, monkeypatch):
    assert s40.PAUSAS_VACIO == (2.0, 5.0) and (s40.SABADO, s40.DOMINGO) == (5, 6)
    monkeypatch.setattr(s40, "PAUSAS_VACIO", (0.25, 0.75))
    feed = FeedVacio()
    assert s40.dia("EURGBP", pd.Timestamp("2026-11-03", tz="UTC"), feed, tmp_path).empty
    assert pausas == [0.25, 0.75] and len(feed.dias) == 3
    dormidas = []
    monkeypatch.setattr(s40.time, "sleep", dormidas.append)
    _DORMIR_REAL(1.5)
    assert dormidas == [1.5]


# --- revisión de los parches (2026-12-25): orden pausa → pedido, y un día PARCIAL no se vuelve a pedir ----------------
def test_la_pausa_va_antes_de_cada_nuevo_pedido(tmp_path, monkeypatch):
    """Precisión: se vuelve a pedir «tras» la pausa. En UNA sola lista: pedido, pausa 2, pedido, pausa 5, pedido."""
    eventos = []

    class FeedAnota(FeedVacio):
        def _call(self, req):
            eventos.append("pedido")
            return super()._call(req)

    monkeypatch.setattr(s40, "dormir", lambda seg: eventos.append(("pausa", seg)))
    assert s40.dia("EURGBP", pd.Timestamp("2026-11-03", tz="UTC"), FeedAnota(), tmp_path).empty  # martes
    assert eventos == ["pedido", ("pausa", 2.0), "pedido", ("pausa", 5.0), "pedido"]


def test_un_dia_parcial_no_se_vuelve_a_pedir(tmp_path, pausas):
    """Solo se repite un día SIN NINGUNA vela. Un domingo de reapertura con 10 velas (o cualquier día con huecos) se
    pide una sola vez, sin pausas, y se guarda tal cual."""
    domingo = pd.Timestamp("2026-11-08", tz="UTC")
    idx = pd.date_range(domingo + pd.Timedelta(hours=22), periods=10, freq="min", tz="UTC")
    serie = pd.DataFrame({"o": np.linspace(1.0, 1.1, 10), "c": np.linspace(1.01, 1.11, 10)}, index=idx)
    feed = FeedFalso({"EURGBP": serie})
    v = s40.dia("EURGBP", domingo, feed, tmp_path)
    assert len(v) == 10 and feed.llamadas == 1 and pausas == []
    assert list(tmp_path.rglob("*.parquet"))  # un día parcial sí se guarda


@pytest.mark.parametrize("dia", ["2026-11-03", "2026-11-05"])  # martes y jueves
def test_un_dia_parcial_entre_semana_tampoco_se_vuelve_a_pedir(tmp_path, pausas, dia):
    """Revisión final del 2026-12-25: la regla de los reintentos mira si el día trae ALGUNA vela, no qué día es ni
    cuántas trae a las 22 h. Un día entre semana con huecos (10 velas) se pide una vez, sin pausas, y se guarda."""
    d = pd.Timestamp(dia, tz="UTC")
    idx = pd.date_range(d + pd.Timedelta(hours=22), periods=10, freq="min", tz="UTC")
    serie = pd.DataFrame({"o": np.linspace(1.0, 1.1, 10), "c": np.linspace(1.01, 1.11, 10)}, index=idx)
    feed = FeedFalso({"EURGBP": serie})
    v = s40.dia("EURGBP", d, feed, tmp_path)
    assert len(v) == 10 and feed.llamadas == 1 and pausas == []
    assert list(tmp_path.rglob("*.parquet"))
