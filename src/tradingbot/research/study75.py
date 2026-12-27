"""Estudio 75 (pre-registro a6ac5bd, docs/01): la opción de 15 min de IQ Option en ETH y BTC, comprada entre 6 y 19 min
antes de vencer.

- Contrato: vence en :00, :15, :30 y :45; la compra se cierra 5 min antes; paga 87 %; el empate se devuelve.
- Decisión en el segundo 50 de la vela t, compra en su cierre; faltan entonces R minutos para el vencimiento. A cada
  minuto le toca un solo R (el vencimiento más cercano que aún se puede comprar); R = 5 queda fuera.
- Modelo: una regresión logística por moneda y R con las 8 opiniones del Estudio 67 (en logit) y `z60`, ajustada mes a
  mes con todos los minutos anteriores.
- Política: ganancia estimada ≥ 0,04; solo la primera señal de cada vencimiento.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import apilado, study42, study47, study51, study54, study66, study67
from . import study63 as s63
from .experiment import git_sha, jsonable, load_config
from .features import compute_features
from .metrics import binom_pvalue_greater, block_bootstrap_mean, wilson
from .study41 import composite

MONEDAS = s63.MONEDAS
OPINIONES = study67.OPINIONES
RS = tuple(range(6, 20))
CIERRE_COMPRA = 5  # min antes del vencimiento
PAGO, MARGEN = 0.87, 0.04
EQUILIBRIO = 1 / (1 + PAGO)
ALPHA = 0.05 / 3
PURGA = pd.Timedelta(minutes=25)
TOPE_Z = 8.0
EMPATE = 0.005
N_BOOT, SEMILLA = 10_000, 75
CACHE = Path("data/processed/estudio75")
HIPOTESIS = {"H75a": ("ETHUSDT", "todos"), "H75b": ("ETHUSDT", "finde"), "H75c": ("BTCUSDT", "todos")}
MIN = pd.Timedelta(minutes=1)


# ------------------------------------------------------------------------------------------------- reloj y etiquetas
def minutos_que_faltan(idx: pd.DatetimeIndex) -> np.ndarray:
    """R de cada vela de decisión t: minutos entre la compra (t + 1 min) y el vencimiento más cercano que aún se puede
    comprar (al menos `CIERRE_COMPRA`). De 5 a 19."""
    r = (14 - np.asarray(idx.minute)) % 15
    return np.where(r < CIERRE_COMPRA, r + 15, r)


def etiqueta(precio: pd.Series, idx: pd.DatetimeIndex, r) -> np.ndarray:
    """Signo(cierre de t + r − cierre de t): +1 sube, −1 baja, 0 empate (< 0,005), NaN si falta un precio.
    `r`: un número o uno por fila."""
    fin = idx + pd.to_timedelta(np.broadcast_to(np.asarray(r), len(idx)), unit="min")
    d = precio.reindex(fin).to_numpy() - precio.reindex(idx).to_numpy()
    return np.where(np.isnan(d), np.nan, np.sign(np.where(np.abs(d) < EMPATE, 0.0, d)))


# --------------------------------------------------------------------------------------------------------- entradas
def z60(bars: pd.DataFrame) -> pd.Series:
    """Distancia del cierre a su media de 60 min en unidades de volatilidad de 1 min, de la vela t − 1 (ya cerrada en el
    segundo 50 de t), recortada a ±8."""
    return compute_features(bars)["d_sma60"].shift(1).clip(-TOPE_Z, TOPE_Z)


def opiniones_54(log=print, cache: Path = CACHE, p54_path: Path = s63.P54) -> pd.DataFrame:
    """Predicciones del Estudio 54 (5 y 15 min) en TODOS los minutos. Donde ya existían deben salir idénticas."""
    f = Path(cache) / "opiniones_54.parquet"
    if f.exists():
        nuevas = pd.read_parquet(f)
    else:
        cfg = load_config("config/research.toml")  # solo se lee
        partes = []
        for m in MONEDAS:
            for d, x in study54.run_symbol(m, cfg, log, todos=True).items():
                partes.append(pd.DataFrame({"simbolo": m, "dur": d, "p": x["p"], "y": x["y"]}, index=x["t"]))
        nuevas = pd.concat(partes)
        f.parent.mkdir(parents=True, exist_ok=True)
        nuevas.to_parquet(f)
    comprobar_iguales(nuevas, pd.read_parquet(p54_path))
    return nuevas


def comprobar_iguales(nuevas: pd.DataFrame, viejas: pd.DataFrame, tol: float = 1e-9) -> None:
    """Cada predicción ya publicada del Estudio 54 debe aparecer igual entre las nuevas; si no, no se sigue."""
    clave = ["simbolo", "dur"]
    a = nuevas.rename_axis("t").reset_index().set_index([*clave, "t"])["p"]
    b = viejas.rename_axis("t").reset_index().set_index([*clave, "t"])["p"]
    if not a.index.has_duplicates:
        c = a.reindex(b.index)
        if not c.isna().any() and float((c - b).abs().max()) <= tol:
            return
    raise SystemExit("Estudio 75: las opiniones del Estudio 54 no se reproducen; no se evaluó nada.")


def tabla(moneda: str, p54: pd.DataFrame, otras: dict[str, pd.Series], z: pd.Series) -> pd.DataFrame:
    """Una fila por minuto con las 8 opiniones (probabilidades de subida) y `z60` de la moneda."""
    otra = [m for m in MONEDAS if m != moneda][0]

    def serie(sym, dur):
        return p54.loc[(p54["simbolo"] == sym) & (p54["dur"] == dur), "p"]

    propia = serie(moneda, 15)
    df = pd.DataFrame({"propia15": propia}, index=propia.index)
    df["otra15"] = serie(otra, 15).reindex(df.index)
    df["propia5"] = serie(moneda, 5).reindex(df.index)
    df["otra5"] = serie(otra, 5).reindex(df.index)
    for k, s in otras.items():
        df[k] = s.reindex(df.index)
    df["z60"] = z.reindex(df.index)
    return df[(df.index >= s63.INICIO) & (df.index < s63.FIN)].dropna(subset=[*OPINIONES, "z60"]).sort_index()


def matriz(df: pd.DataFrame, columnas) -> np.ndarray:
    """Opiniones en logit (recortadas como en el Estudio 63); `z60` tal cual."""
    return np.column_stack([df[c].to_numpy(float) if c == "z60" else s63.logit(df[c].to_numpy()) for c in columnas])


# ----------------------------------------------------------------------------------------------------------- modelo
def predecir(df: pd.DataFrame, precio: pd.Series, columnas=(*OPINIONES, "z60"), rs=RS,
             meses=tuple(s63.PRUEBA)) -> tuple[pd.DataFrame, dict]:
    """Probabilidad de subida de cada minuto de los meses de prueba para el R que le toca, con una regresión por R
    ajustada solo con minutos anteriores al mes (menos la purga) y sin empates."""
    idx = df.index
    X = matriz(df, columnas)
    mes = np.asarray(idx.tz_convert(None).to_period("M").astype(str))
    r_de = minutos_que_faltan(idx)
    p = np.full(len(idx), np.nan)
    coefs: dict = {}
    for r in rs:
        y = etiqueta(precio, idx, r)
        sirve = ~np.isnan(y) & (y != 0)
        for m in meses:
            entrena = sirve & np.asarray(idx < pd.Timestamp(m + "-01", tz="UTC") - PURGA)
            prueba = (mes == m) & (r_de == r)
            if entrena.sum() < 1000 or not prueba.any():
                continue
            b = s63.logistica(X[entrena], (y[entrena] > 0).astype(float))
            p[prueba] = s63.predecir(b, X[prueba])
            coefs.setdefault(str(r), {})[m] = dict(zip(("constante", *columnas), (float(v) for v in b)))
    k = ~np.isnan(p)
    return pd.DataFrame({"p": p[k], "r": r_de[k]}, index=idx[k]), coefs


# --------------------------------------------------------------------------------------------------------- política
def ganancia_estimada(p: np.ndarray, pago: float = PAGO) -> np.ndarray:
    pdir = np.maximum(p, 1 - p)
    return pago * pdir - (1 - pdir)


def senales(pred: pd.DataFrame, margen: float = MARGEN, umbral: float | None = None) -> pd.DataFrame:
    """La primera señal de cada vencimiento. No mira si el resultado existe."""
    p = pred["p"].to_numpy()
    toma = ganancia_estimada(p) >= margen - 1e-12
    if umbral is not None:
        toma &= np.maximum(p, 1 - p) >= umbral
    s = pred[toma].sort_index()
    s = s.assign(vence=s.index + pd.to_timedelta(s["r"] + 1, unit="min"), lado=np.where(s["p"] >= 0.5, 1, -1))
    return s[~s["vence"].duplicated(keep="first")]


def juzgar(s: pd.DataFrame, precio: pd.Series, tarde: int = 0) -> pd.DataFrame:
    """Añade `res` (+1 acierta, −1 falla, 0 empate, NaN sin precio). `tarde`: minutos de retraso de la compra; se
    descartan las que ya no se podrían comprar (5 min o menos para vencer)."""
    s = s[s["r"].to_numpy() - tarde > CIERRE_COMPRA]
    y = etiqueta(precio, s.index + tarde * MIN, s["r"].to_numpy() - tarde)
    return s.assign(res=s["lado"].to_numpy() * y)


# -------------------------------------------------------------------------------------------------------- medición
def dias(cuales: str = "todos") -> int:
    d = pd.date_range(pd.Timestamp(s63.PRUEBA[0] + "-01", tz="UTC"), s63.FIN - MIN, freq="D")
    return int((d.dayofweek >= 5).sum()) if cuales == "finde" else len(d)


def medir(s: pd.DataFrame, n_dias: int, pago: float = PAGO, n_boot: int = 0) -> dict:
    """Resumen de señales ya juzgadas; las que no tienen resultado se cuentan aparte."""
    ok = s[s["res"].notna()]
    n, gana, pierde = len(ok), int((ok["res"] > 0).sum()), int((ok["res"] < 0).sum())
    out = {"operaciones": n, "sin_resultado": int(len(s) - n), "por_dia": n / n_dias if n_dias else None,
           "empates": n - gana - pierde, "acierto": gana / (gana + pierde) if gana + pierde else None}
    if not n:
        return out
    g = np.where(ok["res"] > 0, pago, np.where(ok["res"] < 0, -1.0, 0.0))
    out.update({"ev": float(g.mean()), "ganancia_total": float(g.sum())})
    if n_boot:
        sem = ok.index.strftime("%G-%V")
        b = block_bootstrap_mean(g, sem, n_boot=n_boot, seed=SEMILLA, level=1 - ALPHA)
        mensual = pd.Series(g).groupby(np.asarray(ok.index.strftime("%Y-%m"))).agg(["mean", "size"])
        out.update({"ev_ic": [b["lo"], b["hi"]], "p": binom_pvalue_greater(gana, gana + pierde, EQUILIBRIO),
                    "wilson95": float(wilson(gana, gana + pierde)[0]),
                    "meses_ev_positivo": float((mensual["mean"] > 0).mean()),
                    "mensual": {m: [float(v["mean"]), int(v["size"])] for m, v in mensual.iterrows()}})
    return out


def criterios(r: dict, ev_4_bolsas: float | None) -> dict:
    return {"min_300": r["operaciones"] >= 300, "binomial": r.get("p", 1.0) < ALPHA,
            "wilson": r.get("wilson95", 0.0) > EQUILIBRIO, "ev_ic": r.get("ev_ic", [-1.0])[0] > 0,
            "meses_60": r.get("meses_ev_positivo", 0.0) >= 0.6, "cuatro_bolsas": (ev_4_bolsas or -1.0) > 0}


def filtro(idx: pd.DatetimeIndex, cual: str) -> np.ndarray:
    if cual == "todos":
        return np.ones(len(idx), bool)
    if cual == "finde":
        return np.asarray(idx.dayofweek >= 5)
    if cual == "lun_vie":
        return np.asarray(idx.dayofweek < 5)
    if cual == "horario_fredy":  # 21:00–00:59 de Bogotá
        return np.asarray((idx.hour >= 2) & (idx.hour < 6))
    if cual == "blitz_abierto":  # horario prudente del blitz de BTC: dom 22:00 → vie 17:00 de Bogotá
        m = np.asarray(idx.dayofweek * 1440 + idx.hour * 60 + idx.minute)
        return (m >= 3 * 60) & (m < 4 * 1440 + 22 * 60)
    raise ValueError(cual)


def cierres(moneda: str) -> dict[str, pd.Series]:
    """Cierres de 1 min de Binance, Bybit, OKX y Gate (los de BTC viven en la carpeta de los Estudios 41 y 47)."""
    a, b = study47.MONTHS[0], study47.MONTHS[-1]
    if moneda != "BTCUSDT":
        return study51.closes(a, b, a, symbol=moneda)
    g = pd.concat([study47.gate_month(m) for m in study47.MONTHS]).sort_index()
    return {**study42.closes(a, b), "gate": g[~g.index.duplicated(keep="last")]}


def precios() -> dict[str, dict[str, pd.Series]]:
    """Compuesto de 3 bolsas y precio de 4 bolsas con los pesos del Estudio 47, por moneda, hasta el 2026-10-25."""
    out = {}
    for m in MONEDAS:
        cl = cierres(m)
        x = {"3": composite({v: cl[v] for v in ("binance", "bybit", "okx")}), "4": study47.iq_price(cl)}
        out[m] = {k: s[s.index < s63.FIN] for k, s in x.items()}
    return out


# ------------------------------------------------------------------------------------------------------ informativo
def informativo(moneda: str, df: pd.DataFrame, pred: pd.DataFrame, precio: dict[str, pd.Series]) -> dict:
    s = juzgar(senales(pred), precio["3"])
    por = {c: medir(s[filtro(s.index, c)], dias("finde") if c == "finde" else dias())
           for c in ("todos", "finde", "lun_vie", "horario_fredy", "blitz_abierto")}
    out = {"cuando": por,
           "finde_horario_fredy": medir(s[filtro(s.index, "finde") & filtro(s.index, "horario_fredy")], dias("finde")),
           "por_r": {str(r): medir(x, dias()) for r, x in s.groupby("r")},
           "sin_r_14_ni_15": medir(s[~s["r"].isin((14, 15))], dias()),
           "al_alza": medir(s[s["lado"] > 0], dias()), "a_la_baja": medir(s[s["lado"] < 0], dias()),
           "compra_tarde": {str(k): medir(juzgar(senales(pred), precio["3"], k), dias()) for k in (0, 1, 2, 3, 5)},
           "margen": {str(m): medir(juzgar(senales(pred, m), precio["3"]), dias()) for m in (0.02, 0.04, 0.06)},
           "p_minima": {str(u): medir(juzgar(senales(pred, umbral=u), precio["3"]), dias()) for u in (0.58, 0.60)},
           "otro_pago": {str(g): medir(s, dias(), g) for g in (0.85, 0.82, 0.80)}}
    out["otras_entradas"] = {}
    for nombre, cols in {"sin_z60": OPINIONES, "solo_z60": ("z60",), "propia15_y_z60": ("propia15", "z60")}.items():
        q, _ = predecir(df, precio["3"], cols)
        x = juzgar(senales(q), precio["3"])
        out["otras_entradas"][nombre] = {**medir(x, dias()), "finde": medir(x[filtro(x.index, "finde")], dias("finde"))}
    return out


def coinciden(sen: dict[str, pd.DataFrame]) -> dict:
    """Vencimientos con señal en las dos monedas y cuántas veces apuntan al mismo lado."""
    a, b = (sen[m].set_index("vence")["lado"] for m in MONEDAS)
    j = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    return {"vencimientos_con_las_dos": int(len(j)), "mismo_lado": float((j["a"] == j["b"]).mean()) if len(j) else None}


def con_z60(df: pd.DataFrame, opiniones, z: pd.Series, politica, ajustar=None) -> dict:
    """Un gran bot actual frente a él mismo con `z60` como entrada extra (mismo ajuste mensual del Estudio 63)."""
    df = df.assign(z60=z.reindex(df.index)).dropna(subset=["z60"])
    ajustar = np.ones(len(df), bool) if ajustar is None else ajustar(df)
    mes = np.asarray(df.index.tz_convert(None).to_period("M").astype(str))
    y = (df["y"].to_numpy() > 0).astype(float)
    ps = {}
    for nombre, cols in {"actual": opiniones, "con_z60": (*opiniones, "z60")}.items():
        X, p = matriz(df, cols), np.full(len(df), np.nan)
        for m in s63.PRUEBA:
            entrena = np.asarray(df.index < pd.Timestamp(m + "-01", tz="UTC") - s63.PURGA) & ajustar
            if entrena.sum() >= 1000 and (mes == m).any():
                p[mes == m] = s63.predecir(s63.logistica(X[entrena], y[entrena]), X[mes == m])
        ps[nombre] = p
    k = ~np.isnan(ps["actual"])
    df, g = df[k], {}
    for nombre in ps:
        toma, g[nombre] = politica(ps[nombre][k], df)
        ps[nombre] = {"operaciones": int(toma.sum()), "acierto": float((g[nombre][toma & (g[nombre] != 0)] > 0).mean()),
                      "ganancia_total": float(g[nombre].sum())}
    return {"indice": df.index, "g": g, "resumen": ps}


def z60_en_los_gran_bots(p54: pd.DataFrame, otras: dict[str, pd.Series], zs: dict[str, pd.Series]) -> dict:
    def okx(p, df):
        return s63.politica(p, df["y"].to_numpy())

    def blitz(p, df):
        return study66.politica(p, df["q"].to_numpy(), df["y"].to_numpy())

    casos = {"okx5": [con_z60(s63.tabla(m, p54, otras), s63.OPINIONES, zs[m], okx) for m in MONEDAS],
             "okx15": [con_z60(study67.tabla(m, p54, otras), OPINIONES, zs[m], okx) for m in MONEDAS],
             "blitz": [con_z60(study66.tabla(), study66.OPINIONES, zs["BTCUSDT"], blitz,
                               lambda d: d["y"].to_numpy() != 0)]}
    out = {}
    for nombre, xs in casos.items():
        i = pd.DatetimeIndex(np.concatenate([x["indice"].as_unit("ns").asi8 for x in xs])).tz_localize("UTC")
        c = apilado.comparar(np.concatenate([x["g"]["con_z60"] for x in xs]),
                             np.concatenate([x["g"]["actual"] for x in xs]), i, N_BOOT, SEMILLA)
        out[nombre] = {**c, "por_moneda": [x["resumen"] for x in xs]}
    return out


# ----------------------------------------------------------------------------------------------------------- corrida
def run(out_dir: Path = Path("results/estudio75"), n_boot: int = N_BOOT, log=print) -> dict:
    p54 = opiniones_54(log)
    otras = {k: pd.read_parquet(f)["p"] for k, f in s63.FUENTES.items()}
    pr = precios()
    rep = {"estudio": "Estudio 75 — opción de 15 min de IQ Option en ETH y BTC, 6–19 min antes de vencer (pre-registro "
                      "a6ac5bd)", "git_sha": git_sha(), "equilibrio": EQUILIBRIO, "alfa": ALPHA, "hipotesis": {},
           "informativo": {}, "coeficientes": {}}
    sen, zs, guardar = {}, {}, []
    for m in MONEDAS:
        bars = study54.inputs(m)[0]
        zs[m] = z60(bars[(bars.index >= s63.INICIO - pd.Timedelta(days=7)) & (bars.index < s63.FIN)])
        df = tabla(m, p54, otras, zs[m])
        pred, rep["coeficientes"][m] = predecir(df, pr[m]["3"])
        sen[m] = senales(pred)
        s3, s4 = juzgar(sen[m], pr[m]["3"]), juzgar(sen[m], pr[m]["4"])
        for h, (moneda, cual) in HIPOTESIS.items():
            if moneda != m:
                continue
            r = medir(s3[filtro(s3.index, cual)], dias(cual), n_boot=n_boot)
            c4 = medir(s4[filtro(s4.index, cual)], dias(cual))
            crit = criterios(r, c4.get("ev"))
            rep["hipotesis"][h] = {"moneda": m, "cuando": cual, **r, "con_4_bolsas": c4, "criterios": crit,
                                   "pasa": all(crit.values())}
            log(f"{h} {m} {cual}: pasa={all(crit.values())} | {r['operaciones']} operaciones ({r['por_dia']:.1f}/día), "
                f"acierto {r['acierto']}, ganancia media {r.get('ev')} {r.get('ev_ic')} | {crit}")
        rep["informativo"][m] = informativo(m, df, pred, pr[m])
        guardar.append(pred.assign(moneda=m))
    rep["informativo"]["coinciden_eth_y_btc"] = coinciden(sen)
    rep["informativo"]["z60_en_los_gran_bots"] = z60_en_los_gran_bots(pd.read_parquet(s63.P54), otras, zs)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.concat(guardar).to_parquet(out_dir / "predicciones.parquet")
    (out_dir / "resultado.json").write_text(json.dumps(jsonable(rep), indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8")
    return rep
