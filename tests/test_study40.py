"""Evaluador de la confirmación del Estudio 40 con datos sintéticos (nunca llama a Deriv de verdad)."""

import functools
import json

import numpy as np
import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.live.nocturna import PAIRS
from tradingbot.research import study39, study40 as s40
from tradingbot.research.sin_evaluar import SinEvaluar
from tradingbot.research.study22 import BE

DESPUES = pd.Timestamp("2027-01-20 15:00", tz="UTC")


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

    d2 = d + pd.Timedelta(days=1)
    assert s40.dia("EURGBP", d2, Vacio(), tmp_path).empty and s40.dia("EURGBP", d2, Vacio(), tmp_path).empty
    assert Vacio.llamadas == 2 and not (tmp_path / "EURGBP" / "2026-10-27.parquet").exists()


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
