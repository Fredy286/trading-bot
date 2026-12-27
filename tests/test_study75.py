"""Estudio 75: relojes, etiquetas, política y criterios con números hechos a mano; y que el modelo no mire el futuro."""

import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.research import study63 as s63
from tradingbot.research import study67, study75

T0 = pd.Timestamp("2025-09-01", tz="UTC")


def minutos(a, n):
    return pd.date_range(a, periods=n, freq="min")


# ---------------------------------------------------------------------------------------------------------- relojes
def test_a_cada_minuto_le_toca_el_vencimiento_mas_cercano_que_aun_se_puede_comprar():
    idx = minutos(T0, 60)
    r = study75.minutos_que_faltan(idx)
    # vela 0 → compra al minuto 1, vence al 15; vela 8 → compra al 9, faltan 6; vela 9 → faltan 5 (fuera de RS)
    assert (r[0], r[8], r[9], r[10], r[14]) == (14, 6, 5, 19, 15)
    vence = idx + pd.to_timedelta(r + 1, unit="min")
    assert set(vence.minute) == {0, 15, 30, 45} and r.min() == 5 and r.max() == 19
    assert study75.RS == tuple(range(6, 20))


def test_etiqueta_signo_empate_y_falta_de_precio():
    idx = minutos(T0, 5)
    precio = pd.Series([100.0, 101.0, 100.004, 99.0, np.nan], index=idx)
    assert study75.etiqueta(precio, idx[:3], 1).tolist() == [1, -1, -1]
    assert study75.etiqueta(precio, idx[:1], 2).tolist() == [0]  # 0,004 de diferencia: empate
    y = study75.etiqueta(precio, idx[:4], np.array([3, 1, 1, 1]))
    assert y[:3].tolist() == [-1, -1, -1] and np.isnan(y[3])
    assert np.isnan(study75.etiqueta(precio.iloc[:2], idx[1:2], 6)).all()  # el vencimiento cae fuera de los datos


def test_dias_de_prueba():
    assert study75.dias() == 359 and study75.dias("finde") == 104  # del 2025-11-01 (sábado) al 2026-10-25 (domingo)


# --------------------------------------------------------------------------------------------------------- política
def test_solo_cuenta_la_primera_senal_de_cada_vencimiento_y_el_margen_es_inclusive():
    idx = minutos(T0 + pd.Timedelta(minutes=10), 6)  # velas 10–15: las cinco primeras vencen al 30, la última al 30
    justo = 1.04 / 1.87
    pred = pd.DataFrame({"p": [0.55, justo, 0.70, 0.30, 0.5, 0.9], "r": study75.minutos_que_faltan(idx)}, index=idx)
    s = study75.senales(pred)
    assert len(s) == 1 and s.index[0] == idx[1] and s["lado"].iloc[0] == 1
    assert s["vence"].iloc[0] == T0 + pd.Timedelta(minutes=30)
    assert study75.senales(pred.assign(p=[0.5, 0.5, 0.5, 0.4, 0.5, 0.5]))["lado"].tolist() == [-1]
    assert len(study75.senales(pred, umbral=0.8)) == 1 and study75.senales(pred, umbral=0.8).index[0] == idx[5]
    assert study75.senales(pred.assign(p=0.5)).empty
    assert study75.ganancia_estimada(np.array([0.6, 0.4])) == pytest.approx([0.122, 0.122])


def test_juzgar_y_comprar_tarde():
    idx = minutos(T0, 40)
    precio = pd.Series(100.0, index=idx)
    precio.iloc[1], precio.iloc[14] = 103.0, 102.0  # sube de la vela 0 a la 14, pero baja de la 1 a la 14
    s = study75.senales(pd.DataFrame({"p": [0.7], "r": [14]}, index=idx[:1]))
    assert study75.juzgar(s, precio)["res"].tolist() == [1]
    assert study75.juzgar(s, precio, 1)["res"].tolist() == [-1]
    assert study75.juzgar(s.assign(lado=-1), precio)["res"].tolist() == [-1]
    assert len(study75.juzgar(s, precio, 8)) == 1 and study75.juzgar(s, precio, 9).empty  # con 5 min ya no se vende
    assert np.isnan(study75.juzgar(s, precio.iloc[:10])["res"]).all()


def test_medir_a_mano():
    idx = pd.DatetimeIndex(["2025-11-01 00:00", "2025-11-08 00:00", "2025-12-01 00:00", "2025-12-02 00:00",
                            "2025-12-03 00:00"], tz="UTC")
    s = pd.DataFrame({"res": [1.0, -1.0, 1.0, 0.0, np.nan]}, index=idx)
    r = study75.medir(s, 10, n_boot=200)
    assert (r["operaciones"], r["sin_resultado"], r["empates"]) == (4, 1, 1)
    assert r["acierto"] == pytest.approx(2 / 3) and r["ganancia_total"] == pytest.approx(0.87 * 2 - 1)
    assert r["ev"] == pytest.approx(0.74 / 4) and r["por_dia"] == pytest.approx(0.4)
    assert r["mensual"] == {"2025-11": [pytest.approx(-0.065), 2], "2025-12": [pytest.approx(0.435), 2]}
    assert r["meses_ev_positivo"] == 0.5
    assert study75.medir(s, 10, 0.80)["ganancia_total"] == pytest.approx(0.6)
    assert study75.medir(s.iloc[:0], 10)["operaciones"] == 0


# --------------------------------------------------------------------------------------------------------- criterios
BIEN = {"operaciones": 300, "p": study75.ALPHA - 1e-9, "wilson95": study75.EQUILIBRIO + 1e-9, "ev_ic": [1e-9, 1],
        "meses_ev_positivo": 0.6}


@pytest.mark.parametrize("cambio, cual", [
    ({"operaciones": 299}, "min_300"), ({"p": study75.ALPHA}, "binomial"),
    ({"wilson95": study75.EQUILIBRIO}, "wilson"), ({"ev_ic": [0.0, 1]}, "ev_ic"),
    ({"meses_ev_positivo": 0.59}, "meses_60")])
def test_un_solo_criterio_en_contra_basta(cambio, cual):
    assert all(study75.criterios(BIEN, 1e-9).values())
    c = study75.criterios({**BIEN, **cambio}, 1e-9)
    assert [k for k, v in c.items() if not v] == [cual]


def test_criterio_de_las_cuatro_bolsas_y_constantes_del_pre_registro():
    for ev in (0.0, -0.1, None):
        assert [k for k, v in study75.criterios(BIEN, ev).items() if not v] == ["cuatro_bolsas"]
    assert study75.EQUILIBRIO == pytest.approx(0.534759, abs=1e-6) and study75.ALPHA == pytest.approx(1 / 60)
    assert (study75.PAGO, study75.MARGEN, study75.N_BOOT, study75.SEMILLA) == (0.87, 0.04, 10_000, 75)
    assert study75.PURGA == pd.Timedelta(minutes=25) and study75.OPINIONES == study67.OPINIONES
    assert study75.HIPOTESIS == {"H75a": ("ETHUSDT", "todos"), "H75b": ("ETHUSDT", "finde"),
                                 "H75c": ("BTCUSDT", "todos")}


def test_filtros():
    i = pd.DatetimeIndex(["2026-01-02 21:59", "2026-01-02 22:00", "2026-01-03 03:00", "2026-01-04 23:59",
                          "2026-01-05 02:59", "2026-01-05 03:00"], tz="UTC")  # viernes, sábado, domingo y lunes
    assert study75.filtro(i, "finde").tolist() == [False, False, True, True, False, False]
    assert study75.filtro(i, "blitz_abierto").tolist() == [True, False, False, False, False, True]
    assert study75.filtro(i, "horario_fredy").tolist() == [False, False, True, False, True, True]
    assert (study75.filtro(i, "lun_vie") == ~study75.filtro(i, "finde")).all() and study75.filtro(i, "todos").all()
    with pytest.raises(ValueError):
        study75.filtro(i, "otro")


# ------------------------------------------------------------------------------------------------------------ modelo
def datos(n=4000, semilla=1):
    rng = np.random.default_rng(semilla)
    idx = minutos(pd.Timestamp("2025-10-30", tz="UTC"), n)  # el mes de prueba 2025-11 empieza en la fila 2 880
    df = pd.DataFrame(rng.uniform(0.4, 0.6, (n, len(study75.OPINIONES))), index=idx, columns=study75.OPINIONES)
    df["z60"] = rng.normal(0, 3, n)
    precio = pd.Series(2000 + np.cumsum(rng.normal(0, 1, n)), index=idx)
    return df, precio


def test_el_modelo_no_mira_el_futuro_ni_la_purga():
    df, precio = datos()
    pred, coefs = study75.predecir(df, precio, rs=(6, 14, 19), meses=("2025-11",))
    assert len(pred) and set(pred["r"]) == {6, 14, 19} and pred.index.min() >= pd.Timestamp("2025-11-01", tz="UTC")
    assert set(coefs["6"]["2025-11"]) == {"constante", *study75.OPINIONES, "z60"}
    corte = pd.Timestamp("2025-11-01", tz="UTC") - study75.PURGA
    otro = precio.copy()
    otro[otro.index >= corte + pd.Timedelta(minutes=19)] += 500  # todo lo que ninguna etiqueta de ajuste puede usar
    df2 = df.copy()
    df2.loc[(df2.index >= corte) & (df2.index < pd.Timestamp("2025-11-01", tz="UTC"))] = 0.5
    pred2, _ = study75.predecir(df2, otro, rs=(6, 14, 19), meses=("2025-11",))
    pd.testing.assert_frame_equal(pred, pred2)
    previo = precio.copy()
    previo.iloc[100:200] += 50  # en cambio, el pasado sí cuenta
    assert not np.allclose(study75.predecir(df, previo, rs=(6,), meses=("2025-11",))[0]["p"],
                           pred.loc[pred["r"] == 6, "p"])


def test_cada_prediccion_usa_la_regresion_de_su_r():
    df, precio = datos()
    pred, coefs = study75.predecir(df, precio, rs=study75.RS, meses=("2025-11",))
    t = pred.index[pred["r"] == 11][0]
    b = np.array(list(coefs["11"]["2025-11"].values()))
    x = np.append(s63.logit(df.loc[t, list(study75.OPINIONES)].to_numpy(float)), df.loc[t, "z60"])
    assert pred.loc[t, "p"] == pytest.approx(1 / (1 + np.exp(-(b[0] + x @ b[1:]))))
    assert 5 not in set(pred["r"])


def test_z60_usa_la_vela_anterior_y_se_recorta(monkeypatch):
    idx = minutos(T0, 4)
    medida = pd.DataFrame({"d_sma60": [1.0, 20.0, -30.0, 2.0]}, index=idx)
    monkeypatch.setattr(study75, "compute_features", lambda b: medida)
    z = study75.z60(pd.DataFrame(index=idx))
    assert np.isnan(z.iloc[0]) and z.iloc[1:].tolist() == [1.0, 8.0, -8.0]


def test_tabla_cruza_las_dos_monedas():
    idx = minutos(T0, 3)
    p54 = pd.concat([pd.DataFrame({"simbolo": m, "dur": d, "p": v}, index=idx)
                     for m, d, v in (("ETHUSDT", 5, .1), ("ETHUSDT", 15, .2), ("BTCUSDT", 5, .3), ("BTCUSDT", 15, .4))])
    otras = {k: pd.Series(.5, index=idx) for k in ("p20", "p42", "p51", "p53")}
    f = study75.tabla("ETHUSDT", p54, otras, pd.Series([np.nan, 1., 2.], index=idx))
    assert f.index.tolist() == idx[1:].tolist()  # sin z60 no hay fila
    assert f.iloc[0][["propia15", "otra15", "propia5", "otra5", "z60"]].tolist() == [.2, .4, .1, .3, 1.]
    assert study75.tabla("BTCUSDT", p54, otras, pd.Series(1., index=idx)).iloc[0]["propia15"] == .4


def test_opiniones_distintas_paran_el_estudio():
    idx = minutos(T0, 3)
    a = pd.DataFrame({"simbolo": "ETHUSDT", "dur": 5, "p": [.1, .2, .3]}, index=idx)
    study75.comprobar_iguales(a, a.iloc[1:2])
    for mala in (a.assign(p=[.1, .2, .4]), a.iloc[:2], pd.concat([a, a])):
        with pytest.raises(SystemExit):
            study75.comprobar_iguales(mala, a)


def test_coinciden():
    v = pd.date_range(T0, periods=3, freq="15min")
    a = pd.DataFrame({"vence": v, "lado": [1, 1, -1]})
    assert study75.coinciden({"ETHUSDT": a, "BTCUSDT": a.iloc[:2].assign(lado=[1, -1])}) == {
        "vencimientos_con_las_dos": 2, "mismo_lado": 0.5}


def test_corrida_completa_con_datos_falsos(tmp_path, monkeypatch):
    """`run` de punta a punta: una ventaja plantada en ETH debe pasar y una moneda al aire no."""
    rng = np.random.default_rng(7)
    idx = minutos(pd.Timestamp("2025-09-01", tz="UTC"), 24 * 60 * 110)  # hasta mediados de diciembre
    fin = idx[-1] + pd.Timedelta(minutes=1)
    monkeypatch.setattr(s63, "FIN", fin)
    monkeypatch.setattr(s63, "PRUEBA", ["2025-11", "2025-12"])
    rs = (7, 10, 14, 19)  # menos R: la corrida de prueba tarda menos
    monkeypatch.setattr(study75.predecir, "__defaults__", ((*study75.OPINIONES, "z60"), rs, ("2025-11", "2025-12")))
    precios, opin = {}, []
    for m in study75.MONEDAS:
        pasos = rng.normal(0, 1, len(idx))
        c = pd.Series(np.exp(np.cumsum(pasos) * 1e-4) * 3000, index=idx)
        precios[m] = {"3": c, "4": c}
        sube = (c.shift(-10) > c).to_numpy()
        sabe = rng.random(len(idx)) < (0.6 if m == "ETHUSDT" else 0.0)
        p = np.where(sabe, np.where(sube, 0.62, 0.38), rng.choice([0.38, 0.62], len(idx)))
        opin += [pd.DataFrame({"simbolo": m, "dur": d, "p": p}, index=idx) for d in (5, 15)]
    p54 = pd.concat(opin)
    f = pd.DataFrame({"p": rng.uniform(.45, .55, len(idx))}, index=idx)
    f.to_parquet(tmp_path / "otra.parquet")
    monkeypatch.setattr(s63, "FUENTES", {k: tmp_path / "otra.parquet" for k in ("p20", "p42", "p51", "p53")})
    monkeypatch.setattr(study75, "opiniones_54", lambda log=print: p54)
    monkeypatch.setattr(study75, "precios", lambda: precios)
    monkeypatch.setattr(study75.study54, "inputs", lambda m: (pd.DataFrame(index=idx), None, None))
    monkeypatch.setattr(study75, "z60", lambda b: pd.Series(rng.normal(0, 2, len(idx)), index=idx))
    monkeypatch.setattr(study75, "z60_en_los_gran_bots", lambda *a: {})
    p54.to_parquet(tmp_path / "p54.parquet")
    monkeypatch.setattr(s63, "P54", tmp_path / "p54.parquet")
    rep = study75.run(tmp_path / "sale", n_boot=300, log=lambda *a: None)
    assert rep["hipotesis"]["H75a"]["pasa"] and not rep["hipotesis"]["H75c"]["pasa"]
    h = rep["hipotesis"]["H75b"]
    assert h["operaciones"] < rep["hipotesis"]["H75a"]["operaciones"] and h["cuando"] == "finde"
    j = json.loads((tmp_path / "sale" / "resultado.json").read_text(encoding="utf-8"))
    eth = j["informativo"]["ETHUSDT"]
    assert set(eth["por_r"]) <= {str(r) for r in rs} and set(eth["otras_entradas"]) == {
        "sin_z60", "solo_z60", "propia15_y_z60"}
    assert eth["cuando"]["todos"]["operaciones"] == rep["hipotesis"]["H75a"]["operaciones"]
    assert eth["cuando"]["finde"]["operaciones"] + eth["cuando"]["lun_vie"]["operaciones"] == \
        eth["cuando"]["todos"]["operaciones"]
    assert not list((tmp_path / "sale").glob("*.tmp"))
