"""Interfaz de línea de comandos: `tbot <comando>`.

Ejemplos:
  tbot data download --symbols EURUSD,BTCUSDT --start 2021-01-01 --end 2026-09-01
  tbot research run --symbol EURUSD --stage dev
  tbot research report --stage dev
  tbot alerts example
  tbot alerts demo
  tbot serve
"""

from __future__ import annotations

import argparse
import os
import json
import sys
from datetime import date
from pathlib import Path

from . import __version__


def _d(s: str) -> date:
    return date.fromisoformat(s)


# ---------------------------------------------------------------- datos
def cmd_data_download(a) -> int:
    from .data import store
    from .instruments import get_instrument

    for sym in a.symbols.split(","):
        inst = get_instrument(sym.strip())
        store.ensure_downloaded(inst, _d(a.start), _d(a.end), Path(a.root), workers=a.workers, source=a.source)
    return 0


def cmd_data_synth(a) -> int:
    from .data import store, synthetic
    from .instruments import get_instrument

    inst = get_instrument("SYNTH")
    df = synthetic.generate(start=a.start, days=a.days, phi=a.phi, seed=a.seed)
    for year, g in df.groupby(df.index.year):
        p = store.write_year(g, Path(a.root), inst, int(year), g.index.min().date(), g.index.max().date())
        print(f"SINTÉTICO {year}: {len(g):,} velas → {p}")
    return 0


def cmd_data_import_histdata(a) -> int:
    from .data import histdata, store
    from .instruments import get_instrument

    inst = get_instrument(a.symbol)
    df = histdata.load_path(a.path, inst, assumed_spread=a.spread_pips * inst.pip)
    for year, g in df.groupby(df.index.year):
        p = store.write_year(g, Path(a.root), inst, int(year), g.index.min().date(), g.index.max().date())
        print(f"{inst.symbol} {year}: {len(g):,} velas (HistData, spread supuesto {a.spread_pips} pips) → {p}")
    return 0


def cmd_data_probe(a) -> int:
    from .data import probe

    probe.run(pause_s=a.pause)
    return 0


def cmd_data_quality(a) -> int:
    from .data import store
    from .data.clean import to_canonical
    from .instruments import get_instrument

    inst = get_instrument(a.symbol)
    _, rep = to_canonical(store.load(Path(a.root), inst, source=a.source), fill_gaps=(a.source == "histdata"))
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------- investigación
def cmd_research_run(a) -> int:
    from .data import store
    from .instruments import get_instrument
    from .research.experiment import config_hash, git_sha, load_config, run_symbol
    from .timeutil import utcnow

    cfg = load_config(a.config)
    if a.stage == "holdout":
        frozen = Path(a.frozen)
        if not frozen.exists():
            print("ERROR: el periodo bloqueado exige config/frozen.json generado por la etapa dev.", file=sys.stderr)
            return 2
        fz = json.loads(frozen.read_text())
        if fz.get("config_hash") != config_hash(cfg):
            print("ERROR: la configuración cambió respecto a la congelada; no se evalúa el periodo bloqueado.",
                  file=sys.stderr)
            return 2
    inst = get_instrument(a.symbol)
    raw = store.load(Path(a.root), inst, source=a.source)
    res = run_symbol(inst.symbol, raw, a.stage, cfg, n_boot=a.n_boot, source=a.source)
    out_dir = Path(a.out) / a.stage
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{inst.symbol}.json").write_text(json.dumps(res, ensure_ascii=False))
    reg = Path(a.out) / "registry.jsonl"
    n_eval = sum(len(h.get("evaluations", [])) for h in res["horizons"].values())
    with open(reg, "a") as fh:
        fh.write(json.dumps({"time_utc": utcnow().isoformat(), "stage": a.stage, "symbol": inst.symbol,
                             "config_hash": config_hash(cfg), "git_sha": git_sha(), "n_evaluations": n_eval,
                             "runtime_s": res.get("runtime_s")}) + "\n")
    print(f"Resultados: {out_dir / (inst.symbol + '.json')} ({n_eval} evaluaciones)")
    return 0


def cmd_research_report(a) -> int:
    from .research import report
    from .research.experiment import config_hash, git_sha, load_config

    cfg = load_config(a.config)
    rdir = Path(a.out) / a.stage
    results = report.load_results(rdir)
    if not results:
        print(f"No hay resultados en {rdir}", file=sys.stderr)
        return 2
    df = report.evaluations_frame(results)
    cands = report.select_candidates(df, cfg["acceptance"])
    acc = report.accuracy_target_table(results, cfg["acceptance"]["target_accuracy"],
                                       cfg["acceptance"]["min_n_for_accuracy_claim"])
    md = report.render_markdown(results, cands, acc, a.stage, cfg)
    if a.stage == "holdout" and Path(a.frozen).exists():
        frozen = json.loads(Path(a.frozen).read_text())
        dev_csv = Path(a.out) / "dev" / "all_evaluations.csv"
        import pandas as pd
        dev_df = pd.read_csv(dev_csv) if dev_csv.exists() else None
        v = report.holdout_verdict(frozen, df, dev_df, cfg["acceptance"]["alpha"])
        (rdir / "verdict.json").write_text(json.dumps(v, indent=2, ensure_ascii=False, default=str))
        md = report.render_holdout_verdict(v) + "\n" + md
        print(f"Veredicto del periodo bloqueado: {v['verdict']}")
    (rdir / "summary.md").write_text(md)
    cands.to_csv(rdir / "all_evaluations.csv", index=False)
    if a.stage == "dev":
        fz = report.frozen_selection(cands, cfg, {"config_hash": config_hash(cfg), "git_sha": git_sha()})
        Path(a.frozen).parent.mkdir(parents=True, exist_ok=True)
        Path(a.frozen).write_text(json.dumps(fz, indent=2, ensure_ascii=False, default=str))
        print(f"Selección congelada: {a.frozen} — veredicto: {fz['verdict']}")
    print(md if a.print else f"Informe: {rdir / 'summary.md'}")
    return 0


# ---------------------------------------------------------------- alertas / app
def cmd_alerts_example(a) -> int:
    from .signals.alert import fictitious_example

    print(fictitious_example())
    return 0


def cmd_alerts_demo(a) -> int:
    from .live.demo import run_demo

    return run_demo(minutes=a.minutes, runtime_dir=Path(a.runtime), show_experimental=a.experimental,
                    planted_edge=a.planted_edge, verbose=not a.quiet)


def cmd_train(a) -> int:
    from .signals.registry import train_bundle

    p = train_bundle(a.symbol, a.horizon, a.model, Path(a.root), Path(a.models), Path(a.frozen), a.months,
                     source=a.source)
    print(f"Modelo guardado: {p}")
    return 0


def cmd_live(a) -> int:
    from .live.runner import run_live

    return run_live(symbol=a.symbol, horizon=a.horizon, feed_name=a.feed, models_dir=Path(a.models),
                    runtime_dir=Path(a.runtime), iterations=a.iterations, model=a.model)


def cmd_research_study3(a) -> int:
    from .research import study3

    root = Path(a.root)
    if getattr(a, "study4", False):
        rep = study3.run_study4(root, n_boot=a.n_boot)
        r = rep["resultado"]
        print(f"Estudio 4 (ETH 15 min): confirma={rep['confirma']} | criterios {rep['criterios']} | "
              f"operaciones {r['n_trades']} | acierto {r['hit']} [{r['hit_lo95']}] | EV {r['ev']} [{r['ev_lo95']}]")
        return 0
    if a.download:
        study3.download(root)
    rep = study3.run(root, Path(a.out), n_boot=a.n_boot)
    for s, v in rep["veredicto"].items():
        m = rep["resultados"][s]["modelos"]
        print(f"{s}: pasa={v['pasa']} | criterios {v} | referencia {m['referencia_precio']['hit']} "
              f"vs prueba {m['precio_mas_bloque_nuevo']['hit']}")
    return 0


def cmd_research_study6(a) -> int:
    from .research import study6

    rep = study6.run(Path(a.root3), Path(a.root), Path(a.out), n_boot=a.n_boot)
    for s, v in rep["veredicto"].items():
        m = rep["resultados"][s]["modelos"]
        ll = rep["resultados"][s]["logloss"]
        print(f"{s}: pasa={v['pasa']} | criterios {v} | referencia {m['referencia_precio']['hit']} "
              f"vs zonas {m['precio_mas_bloque_nuevo']['hit']} | mejora log-loss [{ll['mejora_lo95']:.6f}; "
              f"{ll['mejora_hi95']:.6f}]")
    return 0


def cmd_research_study7(a) -> int:
    from .research import study7

    if a.step == "prepare":
        study7.prepare(Path(a.root3))
        print("Siguiente: ~/proyectos/kronos-externo/.venv/bin/python -I scripts/estudio7_kronos.py "
              "--kronos ~/proyectos/kronos-externo")
        return 0
    rep = study7.evaluate(n_boot=a.n_boot)
    b = rep["base"]
    print(f"Base (solo GBM): log-loss {b['logloss']:.5f} | política B {b['politica_b']}")
    ic_key = f"ic{rep['nivel_ic']:.4f}"
    for k, r in rep["herramientas"].items():
        print(f"{k}: pasa={r['pasa']} | mejora log-loss {r['mejora_logloss']:+.6f} {r[ic_key]} | "
              f"EV {r['politica_b']['ev']} vs base {b['politica_b']['ev']} | sola {r['sola_acierto_signo']:.4f}")
    return 0


def cmd_research_study8(a) -> int:
    from .research import study8

    rep = study8.run(Path(a.root), Path(a.out), n_boot=a.n_boot)
    for phase, f in rep["fases"].items():
        for h, r in (f.get("resultados") or {}).items():
            print(f"Fase {phase} {h}: pasa={r['pasa']} | " + ", ".join(
                f"{k}={r.get(k)}" for k in ("operaciones", "winrate_tp", "neto_medio_usd_oz", "ic98_75", "acierto",
                                            "lo95", "ev") if k in r))
    return 0


def cmd_research_study9(a) -> int:
    from .research import study9

    rep = study9.run(Path(a.root3), Path(a.root), Path(a.out), n_boot=a.n_boot)
    for h, r in rep["resultados"].items():
        g = r["regla"]
        print(f"{h}: pasa={g['pasa']} | operaciones {g['operaciones']} | acierto {g.get('acierto')} "
              f"[{g.get('lo95')}] | EV {g.get('ev')} {g.get('ev_ic98_75')} | semanas {g.get('semanas_con_operaciones')}")
    return 0


def cmd_research_study10(a) -> int:
    from .research import study10

    rep = study10.run(Path(a.root), Path(a.out), n_boot=a.n_boot)
    for h, r in rep["resultados"].items():
        z = rep["informativo"][h]
        print(f"{h} ({r['vencimiento_min']} min): {r['estado']} | operaciones {r['operaciones']} | acierto {r.get('acierto')} "
              f"[{r.get('lo95')}] | EV {r.get('ev')} | zonas solas {z['regla_de_zonas_sola'].get('acierto')} | "
              f"filtro {z['efecto_del_filtro']}")
    return 0


def cmd_research_study11(a) -> int:
    from .research import study11

    rep = study11.run(Path(a.root), Path(a.out), n_boot=a.n_boot)
    for phase, f in rep["fases"].items():
        for h, r in f["resultados"].items():
            print(f"Fase {phase} {h}: pasa={r.get('pasa')} | operaciones {r.get('operaciones')} | TP {r.get('winrate_tp')} "
                  f"| R neto {r.get('R_neto_medio')} {r.get('ic98_33')} | ORB simple {r.get('orb_simple_informativo')}")
    return 0


def cmd_research_study13(a) -> int:
    from .research import study13

    rep = study13.run(Path(a.root3), Path(a.out), n_boot=a.n_boot)
    s, b = rep["selector"], rep["cada_moneda_sola"]["BTCUSDT"]
    print(f"Selector: pasa={rep['pasa']} | {rep['criterios']}")
    print(f"  operaciones {s['operaciones']} ({s['operaciones_por_dia']:.1f}/día) | acierto {s['acierto']} [{s['lo95']}] "
          f"| EV {s['ev']} {s['ev_ic95']} | elecciones {s['elecciones_por_moneda']}")
    print(f"  BTC sola: operaciones {b['operaciones']} | acierto {b['acierto']} | EV {b['ev']}")
    return 0


def cmd_research_study15(a) -> int:
    from .research import study15

    if a.step == "download":
        study15.download()
        return 0
    rep = study15.run(n_boot=a.n_boot)
    pol, m = rep["politica_b"], rep["mejora_logloss"]
    print(f"Estudio 15: pasa={rep['pasa']} | {rep['criterios']}")
    print(f"  mejora de log-loss {m['media']:+.6f} {m['ic95']} | acierto todas {rep['acierto_todas_las_decisiones']}")
    for k, v in pol.items():
        print(f"  {k}: operaciones {v['operaciones']} | acierto {v['acierto']} [{v['lo95']}] | EV {v['ev']}")
    return 0


def cmd_research_study16(a) -> int:
    from .research import study16

    if a.step == "download":
        study16.download()
        return 0
    rep = study16.run(n_boot=a.n_boot)
    for h, r in rep["hipotesis"].items():
        print(f"{h} (k={r['k']}, clic +{r['latencia']} s): pasa={r['pasa']} | {r['criterios']}")
        print(f"  operaciones {r['operaciones']} | acierto {r['acierto']} [{r['lo95']}] | EV {r['ev']} {r['ev_ic97_5']}")
        print("  latencia: " + ", ".join(f"{L}: {v['acierto'] and round(v['acierto'], 4)} / EV {v['ev'] and round(v['ev'], 4)}"
                                       for L, v in r["sensibilidad_latencia"].items()))
    return 0


def cmd_research_study17(a) -> int:
    from .research import study17

    rep = study17.run()
    for s, r in rep["parte_a_fibonacci"].items():
        z = r["zonas"]
        print(f"Fibonacci {s}: pasa={r['pasa']} | " + " | ".join(
            f"{k}: {v['eventos']} ev, cont. {v['continuacion']:.3f} vs azar {v['referencia_azar']:.3f}" for k, v in z.items())
            + f" | dorada − vecinas {r['dorada_menos_vecinas']:+.4f} {r['dorada_menos_vecinas_ic']}")
    b = rep["parte_b_ict"]
    print(f"ICT (BTC 1 min): pasa={b['pasa']} | {b['criterios']} | log-loss {b['mejora_logloss']}")
    for k, v in b["politica_b"].items():
        print(f"  {k}: {v}")
    return 0


def cmd_research_study18(a) -> int:
    from .research import study18

    rep = study18.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h} ({r['duracion_s']} s): pasa={r['pasa']} | {r['criterios']}")
        print(f"  {r['operaciones']} ops ({r['por_dia']:.0f}/día) | acierto {r['acierto']} [{r['lo95']}] | EV {r['ev']} {r['ev_ic']}")
        u = r["una_a_la_vez"]
        print(f"  una a la vez: {u['operaciones']} ops ({u['por_dia']:.0f}/día) | acierto {u['acierto']} | EV {u['ev']}")
        print("  latencia: " + ", ".join(f"{k}: {v['acierto'] and round(v['acierto'], 4)}" for k, v in r["sensibilidad_latencia"].items()))
    return 0


def cmd_research_study47(a) -> int:
    from .research import study47

    if a.latencia:
        study47.latency()
        return 0
    r = study47.run()["H47a"]
    print(f"H47a: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study73(a) -> int:
    from .research import study73

    if a.informativo:
        for r in study73.informativo()["activos"].values():
            print(r["nombre"], r["arriba_al_ano_pero_antes_en_0"], r["ultimo_ano_completo"])
        return 0
    rep = study73.run()
    for s, r in rep["activos"].items():
        arriba = ", ".join(f"{k} {100 * v['arriba']:.0f} %" for k, v in r["plazos"].items())
        print(f"{r['nombre']}: termina arriba {arriba}")
    print("Lecturas: " + ", ".join(f"{k} {'se cumple' if v['se_cumple'] else 'NO se cumple'}"
                                   for k, v in rep["lecturas"].items()))
    return 0


def cmd_research_study74(a) -> int:
    from .research import study74

    if a.informativo:
        for r in study74.informativo()["activos"].values():
            print(f"{r['nombre']}, comprar 1 año con la tarifa de IQ Option: " + "; ".join(
                f"×{m} gana {100 * x['ganan']:.0f} %, en 0 {100 * x['en_cero']:.0f} %, media {x['ganancia_media']:+.0f} "
                f"({x['veredicto']})" for m, x in r["iq_option"]["sueltas"]["comprar"]["1a"].items()),
                "| cobro anual máximo:", {m: f"{100 * c:.1f} %" for m, c in r["costo_anual_maximo"].items()})
        return 0
    rep = study74.run()
    for r in rep["activos"].values():
        ano = r["costo_bajo"]["sueltas"]["comprar"]["1a"]
        print(f"{r['nombre']}, comprar y mantener 1 año: " + "; ".join(
            f"×{m} gana {100 * x['ganan']:.0f} %, en 0 {100 * x['en_cero']:.0f} %, media {x['ganancia_media']:+.0f} "
            f"[{x['ic95'][0]:+.0f}, {x['ic95'][1]:+.0f}] ({x['veredicto']})" for m, x in ano.items()))
    print("Lecturas: " + ", ".join(f"{k} {'se cumple' if v['se_cumple'] else 'NO se cumple'}"
                                   for k, v in rep["lecturas"].items()))
    return 0


def cmd_research_study75(a) -> int:
    from .research import study75

    rep = study75.run()
    for m, r in rep["informativo"].items():
        if m in study75.MONEDAS:
            print(f"{m}, según cuándo: " + "; ".join(
                f"{k} {x['por_dia']:.1f}/día, {100 * x['acierto']:.1f} %, media {x['ev']:+.3f}"
                for k, x in r["cuando"].items() if x["operaciones"]))
    print("Pasan: " + (", ".join(h for h, r in rep["hipotesis"].items() if r["pasa"]) or "ninguna"))
    return 0


def cmd_research_study45(a) -> int:
    from .research import study45

    rep = study45.run()
    for rule, r in rep["temporalidades"].items():
        print(f"{rule}: H45 pasa={r['H45']['pasa']} ({r['H45']['ganan_al_promedio']}/{r['H45']['pares']}, "
              f"p = {r['H45']['p']:.3f})")
    return 0


def cmd_research_study54(a) -> int:
    from .research import study54

    rep = study54.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h} ({r['simbolo']}): pasa={r['pasa']} | {r['operaciones']} ops ({r['por_dia']:.1f}/día), acierto "
              f"{r['acierto']} | {r['criterios']}")
    return 0


def cmd_research_study53(a) -> int:
    from .research import study53

    rep = study53.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['operaciones']} ops ({r['por_dia_calendario']:.1f}/día), acierto "
              f"{r['acierto']} | {r['criterios']}")
    return 0


def cmd_research_study51(a) -> int:
    from .research import study51

    rep = study51.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['operaciones']} ops ({r['por_dia_calendario']:.1f}/día), acierto "
              f"{r['acierto']} | {r['criterios']}")
    return 0


def cmd_research_study50(a) -> int:
    from .research import study50

    rep = study50.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['operaciones']} ops ({r['por_dia']:.1f}/día), acierto {r['acierto']} | "
              f"{r['criterios']}")
    return 0


def cmd_research_study42(a) -> int:
    from .research import study42

    rep = study42.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study41(a) -> int:
    from .research import study41

    rep = study41.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study39(a) -> int:
    from .research import study39

    rep = study39.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study38(a) -> int:
    from .research import study38

    rep = study38.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study37(a) -> int:
    from .research import study37

    rep = study37.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study36(a) -> int:
    from .research import study36

    rep = study36.run()
    print(f"H36: pasa={rep['H36']['pasa']} | {rep['H36']['criterios']}")
    return 0


def cmd_research_study34(a) -> int:
    from .research import study34

    rep = study34.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: pasa={r['pasa']} | {r['operaciones']} ops, acierto {r['acierto']} | {r['criterios']}")
    return 0


def cmd_research_study26(a) -> int:
    from .research import study26

    rep = study26.run()
    for sym, r in rep["monedas"].items():
        print(f"{sym}: pasa={r['pasa']} | {r['criterios']}")
    return 0


# Código de salida de los evaluadores de evaluación única: dice si la orden de la cola ya está cumplida.
# - 0: existen todos sus resultados (evaluados en esta corrida o antes).
# - 3 (NADA_EVALUADO): todavía no se puede evaluar; la cola de GitHub deja la orden en [pendientes] y la repite en cada
#   corrida. En los de registro (16, 19, 21, 35, 49, 52, 55, 58), si falta algún resultado (muestra incompleta o días
#   sin registrar); en los de miradas (56, 60, 64, 69, 70, 71, 72), si faltan días del registro o la mirada previa; en
#   el 29, si HistData aún no publica enero hasta la cobertura (antes del 2027-03-01) (excepción `SinEvaluar`, que
#   `main` convierte en 3).
# - 1: puerta de fecha o error: la orden pasa a [hechas] como FALLÓ, con el motivo, y la corrida queda en rojo. En las
#   miradas y en el 62, también «ya se evaluó» y «ya pasó; no hay más miradas».
# Revisiones del 2026-12-06 y 2026-12-08 (docs/04, ítems 64–66).
NADA_EVALUADO = 3


def _cumplida(*resultados: Path) -> int:
    return 0 if all(Path(r).exists() for r in resultados) else NADA_EVALUADO


def cmd_research_confirmacion_btc(a) -> int:
    from .research import confirmacion_btc

    confirmacion_btc.run(a.estudio)
    return _cumplida(confirmacion_btc.ESTUDIOS[a.estudio]["salida"])


def cmd_research_study35(a) -> int:
    from .research import confirmacion_eth

    confirmacion_eth.run()
    return _cumplida(confirmacion_eth.SALIDA)


def cmd_research_study49(a) -> int:
    from .research import study49

    study49.run()
    return _cumplida(study49.SALIDA / "resultado.json")


def cmd_research_study58(a) -> int:
    from .research import study58

    study58.run()
    return _cumplida(study58.SALIDA / "resultado.json")


def cmd_research_study60(a) -> int:
    from .research import study60

    study60.run(a.mirada)
    return 0


def cmd_research_study61(a) -> int:
    from .research import study61

    study61.run()
    return 0


def cmd_gran(a) -> int:
    """El gran bot (Estudios 63 y 64): congelar el metamodelo una vez o calcular un día de opiniones."""
    from .live import gran_bot

    if a.accion == "congelar":
        try:
            gran_bot.congelar()
        except FileExistsError as exc:
            print(exc)
            return 2
        return 0
    filas = gran_bot.gran5_day(a.dia)
    n = sum(f["senal_gran"] for f in filas)
    print(f"{a.dia}: {len(filas)} ventanas con las seis opiniones; señales del gran bot: {n}; de la base: "
          f"{sum(f['senal_base'] for f in filas)} (resultados sellados: no se muestran)")
    return 0


def cmd_research_study66(a) -> int:
    from .research import study66

    study66.run()
    return 0


def cmd_research_study67(a) -> int:
    from .research import study67

    study67.run()
    return 0


def cmd_research_study65(a) -> int:
    from .research import study65

    study65.run()
    return 0


def cmd_research_study52(a) -> int:
    from .research import study52

    study52.run(a.hipotesis)
    hs = list(study52.HIPOTESIS) if a.hipotesis == "ambas" else [a.hipotesis]
    return _cumplida(*(study52.SALIDA / f"{h}.json" for h in hs))  # con «ambas», 3 mientras falte una


def cmd_research_study44(a) -> int:
    from .research import study44

    study44.run("44")
    return _cumplida(*(study44.destino(h) for h in study44.grupo("44")))  # 3 mientras falte alguna


def cmd_research_study43(a) -> int:
    from .research import study43

    study43.run()  # un día sin datos de una bolsa (aún en plazo) sale con SinEvaluar → 3
    return _cumplida(study43.SALIDA)


def cmd_research_study46(a) -> int:
    from .research import study44

    study44.run("46")
    return _cumplida(*(study44.destino(h) for h in study44.grupo("46")))


def cmd_research_study55(a) -> int:
    from .research import study55

    study55.run(a.hipotesis)
    hs = list(study55.HIPOTESIS) if a.hipotesis == "ambas" else [a.hipotesis]
    return _cumplida(*(study55.SALIDA / f"{h}.json" for h in hs))  # con «ambas», 3 mientras falte una (ítem 65)


def cmd_research_study64(a) -> int:
    from .research import study64

    study64.run(a.mirada)
    return 0


def cmd_research_study68(a) -> int:
    from .research import study68

    study68.run(a.mirada)
    return 0


def cmd_research_study69(a) -> int:
    from .research import study69

    study69.run(a.mirada)
    return 0


def cmd_research_study70(a) -> int:
    from .research import study70

    if a.desarrollo:
        rep = study70.desarrollo()
        print(json.dumps({k: rep[k] for k in ("extra", "principal", "regla_actual", "regla_nueva")}, indent=2,
                         ensure_ascii=False, default=float))
        return 0
    study70.run(a.mirada)
    return 0


def cmd_research_study72(a) -> int:
    from .research import study72

    if a.desarrollo:
        rep = study72.desarrollo()
        print(json.dumps({h: {k: r[k] for k in ("senales", "vetadas", "resto", "suma_vetadas", "p")}
                          for h, r in rep.items()}, indent=2, ensure_ascii=False, default=float))
        return 0
    study72.run(a.mirada)
    return 0


def cmd_research_study71(a) -> int:
    from .research import study71

    if a.desarrollo:
        rep = study71.desarrollo()
        print(json.dumps({k: rep[k] for k in ("operaciones", "principal")}, indent=2, ensure_ascii=False, default=float))
        return 0
    study71.run(a.mirada)
    return 0


def cmd_research_study63(a) -> int:
    from .research import study63

    study63.run()
    return 0


def cmd_research_study62(a) -> int:
    from .research import study62

    study62.run()
    return 0


def cmd_research_study59(a) -> int:
    from .research import study59

    study59.run()
    return 0


def cmd_research_study56(a) -> int:
    from .research import study56

    study56.run(a.mirada)
    return 0


def cmd_research_study57(a) -> int:
    from .research import study57

    rep = study57.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h}: D = {r['D']:+.5f}  p = {r['p_unilateral']:.4f}  p Holm = {r['p_holm']:.4f}  "
              f"{'PASA' if r['pasa'] else 'no pasa'}")
    return 0


def cmd_research_study48(a) -> int:
    from .research import study48

    rep = study48.run()
    for h, r in rep["hipotesis"].items():
        for per in ("desarrollo", "verificacion"):
            e = r[per]
            print(f"{h} {per}: base {e['base'].get('acierto')} | tomadas {e['tomadas'].get('acierto')} | "
                  f"saltadas {e['saltadas'].get('acierto')} | Δ {e['diferencia_acierto']}")
        print(f"{h}: pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study33(a) -> int:
    from .research import study33

    rep = study33.run()
    for per in ("desarrollo", "verificacion"):
        r = rep[per]
        print(f"{per}: Δlog-loss {r['mejora_logloss']:+.5f} {r['ic95_logloss']} | acierto {r['base']['acierto']} → "
              f"{r['reloj']['acierto']} | EV {r['base']['ev']:+.4f} → {r['reloj']['ev']:+.4f}")
    print(f"H33: pasa={rep['pasa']} | {rep['criterios']}")
    return 0


def cmd_research_study24(a) -> int:
    from .research import study24

    rep = study24.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h} ({r['mercado']}): pasa={r['pasa']} | {r['criterios']}")
    return 0


def cmd_research_study23(a) -> int:
    from .research import study23

    rep = study23.run()
    for k, x in rep["canales"].items():
        extra = f" | H23 azar={x.get('H23_azar')} rentable={x.get('H23_rentable')}" if k in rep["canales_evaluados"] else ""
        print(f"{k}: {x['sin_empate']} verificables de {x['no_otc']} no OTC (después de la entrada: "
              f"{x['publicadas_despues']}) | acierto G0 {x['acierto'] and round(x['acierto'], 4)}{extra}")
    return 0


def cmd_research_study22(a) -> int:
    from .research import study22

    rep = study22.run()
    for sym, rules in rep["reglas"].items():
        for r, x in rules.items():
            print(f"{sym} {r}: {x['operaciones']} ops | acierto {x['acierto'] and round(x['acierto'], 4)} "
                  f"[{x['lo95']:.4f}] | EV {x['ev'] and round(x['ev'], 4)} | p_holm {x['p_holm']:.3g} | pasa={x['pasa']}")
    print(f"Pasan {len(rep['pasan'])} de {rep['n_hipotesis']}: {rep['pasan']}")
    return 0


def cmd_research_study20(a) -> int:
    from .research import study20

    rep = study20.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h} (pago {r['pago']:.0%}, cuarto de hora={r['cuarto_de_hora']}): pasa={r['pasa']} | {r['criterios']}")
        print(f"  {r['operaciones']} ops ({r['por_dia']:.1f}/día) | acierto {r['acierto']} [{r['lo95']}] | EV {r['ev']} {r['ev_ic']}")
        for m, v in r["mensual"].items():
            print(f"    {m}: {v['operaciones']} ops, acierto {v['acierto']:.4f}, EV {v['ev']:+.4f}")
    return 0


def cmd_research_study19conf(a) -> int:
    from .research import study19conf

    study19conf.run()
    return _cumplida(study19conf.SALIDA)  # 3 mientras falten días del registro (sesión local del 2026-12-09)


def cmd_research_study29(a) -> int:
    from .research import study29

    study29.run()  # «todavía no» (datos de HistData incompletos) sale con SinEvaluar → 3
    return _cumplida(study29.SALIDA)


def cmd_research_study12(a) -> int:
    from .research import study12

    study12.run()  # «todavía no» (Binance sin publicar o red) sale con SinEvaluar → 3
    return _cumplida(study12.SALIDA)


def cmd_research_study15conf(a) -> int:
    from .research import study15conf

    study15conf.run()  # «todavía no» (Binance sin publicar o red) sale con SinEvaluar → 3
    return _cumplida(study15conf.SALIDA)


def cmd_research_study16aconf(a) -> int:
    from .research import study16aconf

    study16aconf.run()  # «todavía no» (Binance sin publicar o red) sale con SinEvaluar → 3
    return _cumplida(study16aconf.SALIDA)


def cmd_research_study14(a) -> int:
    from .research import study14

    study14.run()  # «todavía no» (Binance sin publicar o red) sale con SinEvaluar → 3
    return _cumplida(study14.SALIDA)


def cmd_research_study40(a) -> int:
    from .research import study40

    study40.run()  # «todavía no» (Deriv no responde) sale con SinEvaluar → 3
    return _cumplida(study40.SALIDA)


def cmd_research_study19(a) -> int:
    from .research import study19

    rep = study19.run()
    for h, r in rep["hipotesis"].items():
        print(f"{h} (entrar {r['R_min']} min antes del vencimiento): pasa={r['pasa']} | {r['criterios']}")
        print(f"  {r['operaciones']} ops ({r['por_dia']:.1f}/día) | acierto {r['acierto']} [{r['lo95']}] | EV {r['ev']} {r['ev_ic']}")
        print("  latencia: " + ", ".join(f"{k}: {v['acierto'] and round(v['acierto'], 4)}" for k, v in r["sensibilidad_latencia"].items()))
    return 0


def cmd_replay_sensitivity(a) -> int:
    """Sensibilidad informativa de la Enmienda 2 sobre la muestra fija de la reproducción."""
    from datetime import timedelta

    from . import jsonutil
    from .data.binance import download_days
    from .execution.paper import read_rows
    from .instruments import get_instrument
    from .live.replay import delay_sensitivity
    from .live.runner import LIVE_METHOD
    from .signals.monitor import fixed_sample
    from .signals.registry import load_observation

    obs = load_observation()
    rows, _ = read_rows(Path(a.runtime) / "paper_ledger.jsonl")
    sel = [r for r in rows if r.get("model_id") == obs["model_id"] and r.get("method") == LIVE_METHOD
           and r.get("policy") == obs["policy"]]
    sample = fixed_sample(sel, obs["sample_n"])
    inst = get_instrument(obs["symbol"])
    closes = download_days(inst, _d(a.start), _d(a.end) + timedelta(days=1), "1s",
                           cache_dir=Path(a.root) / "binance_daily", progress=False)
    res = {"muestra": len(sample), "nota": "informativo; no decide (Enmienda 2)",
           "resultados": delay_sensitivity(sample, closes, point=inst.point)}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(jsonutil.dumps(res, indent=2), encoding="utf-8")
    print(jsonutil.dumps(res, indent=2))
    return 0


def cmd_replay(a) -> int:
    from .live.replay import run_replay

    return run_replay(a.symbol, a.horizon, a.model, _d(a.start), _d(a.end), Path(a.runtime),
                      models_dir=Path(a.models), data_root=Path(a.root), entry_delay_s=a.entry_delay_s)


def cmd_study5_verdict(a) -> int:
    """Estudio 5: veredicto H5a/H5b (Bonferroni) sobre el libro de una reproducción con entrada a +10 s."""
    from datetime import timedelta

    import pandas as pd

    from . import jsonutil
    from .data.binance import download_days
    from .execution.paper import read_rows
    from .instruments import get_instrument
    from .live import study5
    from .live.replay import delay_sensitivity
    from .signals.registry import load_observation

    obs = load_observation(Path(a.observation))
    path = Path(a.runtime) / "paper_ledger.jsonl"
    if not obs or not path.exists():
        print(f"Falta {a.observation} o {path}.")
        return 2
    rows, _ = read_rows(path)
    inst = get_instrument(obs["symbol"])

    def sensitivity(sample: list[dict]) -> list[dict]:  # informativa: no decide (pre-registro del Estudio 5)
        closes = download_days(inst, study5.START.date(), _d(a.end) + timedelta(days=1), "1s",
                               cache_dir=Path(a.root) / "binance_daily", progress=False)
        return delay_sensitivity(sample, closes, delays=(2, 5, 10, 20), payouts=(0.85, 0.80), point=inst.point)

    v = study5.evaluate(rows, obs, pd.Timestamp(a.end, tz="UTC"), sensitivity=sensitivity)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(jsonutil.dumps(v, indent=2), encoding="utf-8")
    print(jsonutil.dumps({k: v[k] for k in v if k != "hipotesis"}, indent=2))
    for h, r in v["hipotesis"].items():
        if r["estado"] == "pendiente":
            print(f"{h}: pendiente ({r['sin_empate']} de {r['objetivo']} alertas sin empate)")
        else:
            print(f"{h}: {r['estado']} | {r['aciertos']}/{r['n']} = {r['acierto']} [lím. inf. {r['lo95']:.4f}] | "
                  f"EV {r['ev']} | p {r['p']:.4g} (aprueba si < {v['alfa']})")
    return 0


def _quantiles(values: list) -> dict | None:
    import numpy as np

    v = np.array([x for x in values if x is not None], float)
    if not len(v):
        return None
    return {"n": int(len(v)), "min": float(v.min()), "p5": float(np.percentile(v, 5)),
            "mediana": float(np.median(v)), "p95": float(np.percentile(v, 95)), "max": float(v.max())}


def cmd_live_verdict(a) -> int:
    import pandas as pd

    from . import jsonutil
    from .execution.paper import read_rows
    from .live.runner import LIVE_METHOD, EventLog
    from .research.metrics import wilson
    from .signals.monitor import fixed_sample, live_verdict
    from .signals.registry import load_observation

    # Aclaración 2: el entrenamiento, la política, la muestra y el plazo salen del REGISTRO, no del .env ni
    # de opciones elegidas después de ver datos.
    obs = load_observation(Path(a.observation))
    if not obs:
        print(f"No existe {a.observation}: la observación en vivo debe registrarse antes de iniciarla.")
        return 2
    if (a.symbol.upper(), a.horizon, a.model) != (obs["symbol"], obs["horizon"], obs["model"]):
        print(f"La observación registrada es {obs['symbol']} h={obs['horizon']} {obs['model']}, no "
              f"{a.symbol.upper()} h={a.horizon} {a.model}.")
        return 2
    mid, pol, n_target, max_days = obs["model_id"], obs["policy"], obs["sample_n"], obs["max_days"]
    path = Path(a.runtime) / "paper_ledger.jsonl"
    if not path.exists():
        print(f"No hay alertas evaluadas en {path}. ¿Está corriendo «tbot live --runtime {a.runtime}»?")
        return 2
    rows, bad = read_rows(path)
    of_model = [r for r in rows if r.get("model_id") == mid]
    live = [r for r in of_model if r.get("method") == LIVE_METHOD]
    sel = sorted((r for r in live if r.get("policy") == pol), key=lambda r: str(r.get("time", "")))
    # Una vela de decisión cuenta una sola vez (la primera alerta que la usó).
    seen, dedup, dups = set(), [], 0
    for r in sel:
        key = r.get("decision_time")
        if key is not None and key in seen:
            dups += 1
            continue
        seen.add(key)
        dedup.append(r)
    sample = fixed_sample(dedup, n_target)
    be = 1 / (1 + pol["payout"])  # p* del contrato registrado (binaria, empate reembolsado)
    v = live_verdict(sample, be, obs["symbol"], obs["model"], n_target)
    # Plazo máximo: la muestra debe completarse en `max_days` desde la primera alerta evaluada.
    times = [r["time"] for r in sample if r.get("time")]
    if times:
        t0, t_last = pd.Timestamp(times[0]), pd.Timestamp(times[-1])
        limit = t0 + pd.Timedelta(days=max_days)
        complete = v["n"] >= n_target
        if complete and t_last > limit:
            v["passed"] = False
            v["reasons"].append(f"no concluyente: la muestra se completó después de {max_days} días")
        elif not complete and pd.Timestamp.now(tz="UTC") > limit:
            v["reasons"].append(f"no concluyente: pasaron {max_days} días sin completar la muestra")
        v.update({"inicio": t0.isoformat(), "plazo_max": limit.isoformat()})
    # Secundario (no decide): solo las alertas que además pasaban el filtro de acierto histórico del grupo.
    sub = [r for r in sample if r.get("ic_filter_ok") and not r.get("tie")]
    sub_wins = sum(1 for r in sub if r.get("win"))
    sub_lo, _ = wilson(sub_wins, len(sub)) if sub else (None, None)
    by_hour: dict = {}
    for r in sample:
        if r.get("tie") or r.get("hora_bogota") is None:
            continue
        h = by_hour.setdefault(int(r["hora_bogota"]), {"n": 0, "aciertos": 0})
        h["n"] += 1
        h["aciertos"] += 1 if r.get("win") else 0
    q_ties = sum(1 for r in sample if r.get("tie")) / len(sample) if sample else 0.0
    v.update({"horizon": obs["horizon"], "model_id": mid, "policy": pol, "payout": pol["payout"],
              "tie_rule": pol["tie_rule"], "muestra_fija": True, "n_objetivo": n_target,
              "alertas_registradas": len(sel), "empates_observados": q_ties,
              "secundario_filtro_ic": {"n": len(sub), "aciertos": sub_wins,
                                       "acierto": sub_wins / len(sub) if sub else None, "hit_lo95": sub_lo},
              # Lo que la Aclaración 2 (punto 7) exige reportar siempre.
              "medicion": {"duracion_real_s": _quantiles([r.get("duracion_real_s") for r in sample]),
                           "retraso_vencimiento_s": _quantiles([r.get("retraso_s") for r in sample]),
                           "entrada_tras_cierre_s": _quantiles([r.get("entrada_tras_cierre_s") for r in sample]),
                           "desfase_reloj_s": _quantiles([r.get("desfase_reloj_s") for r in sample]),
                           "por_hora_bogota": dict(sorted(by_hour.items()))},
              "excluidas": {"de_otro_modelo_o_sin_modelo": len(rows) - len(of_model),
                            "evaluadas_con_velas": len(of_model) - len(live),
                            "politica_distinta_a_la_registrada": len(live) - len(sel),
                            "vela_de_decision_repetida": dups, "lineas_danadas": bad},
              # Alertas generadas que nunca llegaron al libro (sin precio, duración fuera de rango, reinicio…).
              "no_evaluables": EventLog(Path(a.runtime)).no_evaluable_summary(mid)})
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(jsonutil.dumps(v, indent=2), encoding="utf-8")
    print(jsonutil.dumps(v, indent=2))
    return 0


def cmd_serve(a) -> int:
    from .app.server import serve

    return serve(host=a.host, port=a.port, runtime_dir=Path(a.runtime), results_dir=Path(a.results),
                 senal_dir=Path(a.senal_runtime), nocturna_dir=Path(a.nocturna_runtime),
                 blitz_dir=Path(a.blitz_runtime), okx_dir=Path(a.okx_runtime))


def cmd_canales(a) -> int:
    """Vigilancia de canales públicos de Telegram y su auditoría prospectiva (Estudio 32)."""
    import json as _json

    if a.accion == "capturar":
        from .data.telegram_publico import capture_all

        capture_all()
    elif a.accion == "auditar":
        from .research.study32 import audit_pending

        audit_pending()
    else:
        from .research.study32 import table

        print(_json.dumps(table(), indent=2, ensure_ascii=False))
    return 0


def cmd_registro(a) -> int:
    """Registro diario automático de las señales de las estrategias congeladas (prueba hacia adelante)."""
    import json as _json

    from .live import registro

    if a.accion == "faltantes":  # solo nombres de archivo; nunca resultados (revisión del 2026-12-08)
        from .research import dias_perdidos

        try:
            if a.declarar:  # regla mecánica: solo el registro diario lo usa (docs/10, «días perdidos»)
                for d in dias_perdidos.declarar():
                    print(f"Declarado perdido (sin archivo {dias_perdidos.PLAZO_DIAS} días después de terminar): {d}")
            texto, codigo = dias_perdidos.faltantes()
        except Exception as exc:  # 2 = error, distinto del 1 (atraso): el flujo no lo confunde con un aviso (2026-12-08)
            import traceback

            traceback.print_exc()
            print(f"::error::Días perdidos: la revisión falló ({type(exc).__name__}: {' '.join(str(exc).split())}).")
            return 2
        print(texto)
        return codigo
    if a.accion == "cruce":
        try:
            texto, codigo = registro.cruce()
        except Exception as exc:  # 2 = la revisión falló, distinto del 1 (alguna señal no coincide)
            import traceback

            traceback.print_exc()
            print(f"::error::Cruce del registro: la revisión falló ({type(exc).__name__}: {' '.join(str(exc).split())}).")
            return 2
        print(texto)
        return codigo
    if a.accion in ("pendientes", "dia"):
        estados = registro.run_pending(a.desde) if a.accion == "pendientes" else {a.fecha: registro.run_day(a.fecha)}
        fallos = registro.inesperados(estados)
        if fallos:  # lo demás ya quedó registrado; 1 = GitHub guarda igual y termina en rojo (2026-12-26)
            print(f"::error::Registro diario: {registro.INESPERADO} en {', '.join(fallos)} (ver arriba); lo demás "
                  "siguió su curso. Repararlo: a los 14 días la regla mecánica declara perdido un día sin archivo.")
            return 1
    else:
        print(_json.dumps(registro.resumen(abrir=a.abrir), indent=2, ensure_ascii=False))
    return 0


def cmd_nocturna(a) -> int:
    """Reversión nocturna en divisas (Estudios 25, 27 y 28) para cuenta DEMO."""
    from .live import nocturna

    print("Reversión nocturna en divisas. Panel: http://127.0.0.1:8765/nocturna — Ctrl+C para detener. "
          "SOLO CUENTA DEMO.")
    try:
        nocturna.NightLoop(Path(a.runtime), ventana=a.ventana, sound=not a.sin_sonido,
                           variante=a.variante).run(a.iteraciones)
    except KeyboardInterrupt:
        pass
    return 0


def cmd_senal(a) -> int:
    """Modo de señales anticipadas (Estudio 16, H16b) para cuenta DEMO."""
    from .live import anticipada

    if a.accion == "entrenar":
        try:
            if a.moneda and a.moneda != "BTCUSDT":  # opiniones de 1 min del gran bot del blitz (Estudio 68)
                from .research import study35

                meta = study35.train_frozen_1min(a.moneda)
            else:
                meta = anticipada.train_frozen()
        except (FileExistsError, FileNotFoundError) as exc:
            print(exc)
            return 2
        print(json.dumps(meta, indent=2, ensure_ascii=False))
        return 0
    try:
        bundle = anticipada.load_bundle()
    except FileNotFoundError:
        print("Falta el modelo. Ejecute primero: tbot senal entrenar")
        return 2
    print(f"Señales anticipadas con {bundle['model_id']}: aviso en el segundo {bundle['k']} de cada vela. "
          f"Panel: http://127.0.0.1:8765/senales — Ctrl+C para detener. SOLO CUENTA DEMO.")
    try:
        if a.cuarto and a.cuarto != 1:  # el modelo congelado (H16b) entra 1 min antes del vencimiento
            print(f"Aviso: el modelo congelado se validó para entrar 1 min antes del vencimiento; --cuarto {a.cuarto} "
                  "requiere su propio modelo (Estudio 19). Se usa igualmente, solo como práctica.")
        anticipada.SignalLoop(bundle, Path(a.runtime), sound=not a.sin_sonido, cuarto_r=a.cuarto,
                              pago=a.pago / 100 if a.pago else None, umbral=a.umbral,
                              telegram=_telegram_sender() if a.telegram else None).run(a.iteraciones)
    except KeyboardInterrupt:
        pass
    return 0


def _telegram_sender():
    """Función que manda un texto al chat de Telegram del .env (TB_TELEGRAM_BOT_TOKEN y TB_TELEGRAM_CHAT_ID), o None."""
    from .config import load_dotenv
    from .notify import send_telegram_text

    load_dotenv()
    token, chat = os.environ.get("TB_TELEGRAM_BOT_TOKEN"), os.environ.get("TB_TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("Falta TB_TELEGRAM_BOT_TOKEN o TB_TELEGRAM_CHAT_ID en el archivo .env: los avisos solo sonarán en el PC.")
        return None
    return lambda text: send_telegram_text(token, chat, text)


def cmd_telegram(a) -> int:
    """Manda UN mensaje de prueba al chat de Telegram configurado en .env (solo cuando el usuario lo pide)."""
    send = _telegram_sender()
    if not send:
        return 2
    try:
        send("Prueba del bot de trading: si ves este mensaje, los avisos del blitz pueden llegar aquí. Solo cuenta demo.")
    except Exception as exc:  # noqa: BLE001
        print(f"Telegram no aceptó el mensaje ({type(exc).__name__}). Revise el token y el chat en .env.")
        return 2
    print("Mensaje de prueba enviado. Revise su Telegram.")
    return 0


def cmd_blitz(a) -> int:
    """Modo de práctica del blitz de BTC de IQ Option (3 min, Estudios 42 y 44) para cuenta DEMO."""
    from .live import anticipada, blitz

    if a.accion == "entrenar":
        try:
            meta = blitz.train_frozen_blitz(symbol="SOLUSDT" if a.sol else "ETHUSDT" if a.eth else "BTCUSDT")
        except (FileExistsError, FileNotFoundError) as exc:
            print(exc)
            return 2
        print(json.dumps(meta, indent=2, ensure_ascii=False))
        return 0
    if a.accion == "comparar":
        r = blitz.comparar(Path(a.runtime))
        print(f"Operaciones con precio de entrada anotado y precios grabados: {r['operaciones']}")
        for name, x in sorted(r["candidatos"].items(), key=lambda kv: kv[1]["error_cuadratico"] or 1e9):
            if x["n"]:
                print(f"  {name:32s} error medio {x['error_medio']:+8.2f} USD · error cuadrático {x['error_cuadratico']:7.2f}"
                      f" · {x['n']} operaciones")
        print("El promedio con menor error es el que más se parece al precio de IQ Option.")
        return 0
    if a.gran:
        return _gran_blitz(a)
    try:
        bundle = anticipada.load_bundle(blitz.MODEL_PATH, blitz.REG_PATH)
    except FileNotFoundError:
        print("Falta el modelo. Ejecute primero: tbot blitz entrenar")
        return 2
    extra = []
    if a.eth:
        try:
            extra = [{"symbol": "ETHUSDT", "bundle": anticipada.load_bundle(*blitz.MODELOS["ETHUSDT"])}]
        except FileNotFoundError:
            print("Falta el modelo de ETH. Ejecute primero: tbot blitz entrenar --eth")
            return 2
    if extra:
        print("AVISO: en IQ Option el blitz de ETH es «ETH/USD (OTC)», con un precio que fabrica la plataforma "
              "(comprobado el 2026-11-07). Este aviso de ETH no sirve para ese activo.")
    monedas = "BTC y ETH" if extra else "BTC"
    print(f"Blitz de {monedas} (3 min): aviso en el segundo {bundle['k']} de cada vela "
          f"({', '.join([bundle['model_id']] + [x['bundle']['model_id'] for x in extra])}). "
          f"Panel: http://127.0.0.1:8765/blitz — Ctrl+C para detener. SOLO CUENTA DEMO.")
    try:
        from .live import horario_iq

        horario = horario_iq.cargar()
        if not horario.get("confirmado_por_usuario"):
            print("Horario de IQ Option: prudente (domingo 22:00 → viernes 17:00 de Bogotá). Fuera de él el panel dice "
                  "«IQ cerrado: no operar OTC». Si lo compruebas en la plataforma, se actualiza "
                  "config/horario_iq_blitz.json.")
        blitz.BlitzLoop(bundle, Path(a.runtime), sound=not a.sin_sonido, pago=a.pago / 100 if a.pago else None,
                        umbral=a.umbral, telegram=_telegram_sender() if a.telegram else None,
                        extra=extra, horario=horario).run(a.iteraciones)
    except KeyboardInterrupt:
        pass
    return 0


def _gran_blitz(a) -> int:
    """El gran bot del blitz de BTC (8 modelos congelados; Estudios 66 y 68) para practicar en cuenta DEMO."""
    from .live import gran_vivo, horario_iq

    if a.eth:
        print("El gran bot del blitz es solo de BTC (el blitz de ETH de IQ Option es OTC); ETH ya es una de sus opiniones.")
        return 2
    runtime = Path("runtime/gran_blitz" if a.runtime == "runtime/blitz" else a.runtime)
    horario = horario_iq.cargar()
    print("Gran bot del blitz de BTC (8 modelos congelados, Estudios 66 y 68): aviso en el segundo 50 de cada vela, solo "
          "con IQ Option abierto (domingo 22:00 → viernes 17:00 de Bogotá). Panel: http://127.0.0.1:8765/gran-blitz — "
          "Ctrl+C para detener. SOLO CUENTA DEMO.")
    try:
        gran_vivo.GranBlitzLoop(runtime, sound=not a.sin_sonido, pago=a.pago / 100 if a.pago else None, umbral=a.umbral,
                                telegram=_telegram_sender() if a.telegram else None, horario=horario).run(a.iteraciones)
    except KeyboardInterrupt:
        pass
    return 0


def _gran_okx(a) -> int:
    """El gran bot de los contratos de OKX de 5 o 15 min (Estudios 63/64 y 67/69), ETH y BTC, SIN dinero."""
    from .live import gran_vivo

    monedas = [s for s, f in (("ETHUSDT", a.eth), ("BTCUSDT", a.btc)) if f] or ["ETHUSDT", "BTCUSDT"]
    runtime = Path(f"runtime/gran_okx{a.dur}" if a.runtime == "runtime/okx" else a.runtime)
    n = len(gran_vivo.PRODUCTOS[f"okx{a.dur}"]["claves"])
    print(f"Gran bot de OKX {a.dur} min de {' y '.join(s[:3] for s in monedas)} ({n} modelos congelados, "
          f"{gran_vivo.PRODUCTOS[f'okx{a.dur}']['estudios']}): aviso en el segundo 50 antes de cada ventana; compra solo "
          f"si cuesta ≤ {a.precio_max}. Panel: http://127.0.0.1:8765/gran-okx{a.dur} — Ctrl+C para detener. "
          "SIN DINERO REAL: solo anotar.")
    try:
        gran_vivo.GranOkxLoop(runtime, dur=a.dur, monedas=tuple(monedas), sound=not a.sin_sonido, umbral=a.umbral,
                              telegram=_telegram_sender() if a.telegram else None,
                              precio_max=a.precio_max).run(a.iteraciones)
    except KeyboardInterrupt:
        pass
    return 0


def cmd_okx(a) -> int:
    """Event contracts de OKX «Up or Down 5min» (Estudios 54 y 55): avisos para practicar SIN dinero."""
    if a.accion == "cobertura":  # solo fotos guardadas por GitHub; nunca resultados (registro de errores 62)
        from .live import okx_cobertura

        texto, codigo = okx_cobertura.informe(dias=a.dias)  # 0 normal, 1 ALERTA, 2 carpeta que falta o --dias inválido
        print(texto)
        return codigo
    from .live import anticipada, okx_eventos

    if a.accion == "libro":  # copia local; el Estudio 56 usa solo lo que graba GitHub en results/okx_libro
        from .live import okx_libro

        okx_libro.grabar(a.horas, Path(a.runtime) / "libro", fuente="local")
        return 0
    simbolos = [s for s, f in (("ETHUSDT", a.eth), ("BTCUSDT", a.btc)) if f] or ["ETHUSDT"]
    if a.accion == "entrenar":
        for s in simbolos:
            try:
                meta = okx_eventos.train_frozen_okx(s, dur=a.dur)
            except FileExistsError as exc:
                print(exc)
                continue
            print(json.dumps({k: meta[k] for k in ("model_id", "model_sha256", "n_ajuste", "n_calibracion")},
                             ensure_ascii=False))
        return 0
    if a.gran:
        return _gran_okx(a)
    if a.dur != 5:
        print("El modo de práctica con un solo modelo solo existe para los contratos de 5 min (los de 15 min están en "
              "confirmación, Estudio 60). Para 15 min está el gran bot: tbot okx vivo --gran --dur 15")
        return 2
    bundles = []
    for s in simbolos:
        try:
            bundles.append((s, anticipada.load_bundle(*okx_eventos.MODELOS[s])))
        except FileNotFoundError:
            print(f"Falta el modelo de {s}. Ejecute primero: tbot okx entrenar --{s[:3].lower()}")
            return 2
    (s0, b0), extra = bundles[0], [{"symbol": s, "bundle": b} for s, b in bundles[1:]]
    print(f"OKX «Up or Down 5min» de {' y '.join(s[:3] for s, _ in bundles)}: aviso en el segundo 50 antes de cada "
          f"ventana; compra solo si cuesta ≤ {a.precio_max}. Panel: http://127.0.0.1:8765/okx — Ctrl+C para detener. "
          "SIN DINERO REAL: solo anotar.")
    try:
        okx_eventos.OkxLoop(b0, Path(a.runtime), sound=not a.sin_sonido, umbral=a.umbral,
                            telegram=_telegram_sender() if a.telegram else None, extra=extra,
                            precio_max=a.precio_max).run(a.iteraciones)
    except KeyboardInterrupt:
        pass
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tbot", description="Investigación y alertas con validación honesta.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("data", help="adquisición y calidad de datos").add_subparsers(dest="sub", required=True)
    x = d.add_parser("download", help="descarga Dukascopy/Binance al almacén local")
    x.add_argument("--symbols", required=True)
    x.add_argument("--start", default="2021-01-01")
    x.add_argument("--end", default="2026-09-01")
    x.add_argument("--root", default="data/raw")
    x.add_argument("--workers", type=int, default=8)
    x.add_argument("--source", choices=["dukascopy", "binance", "histdata"], default=None,
                   help="por defecto, la fuente del instrumento (Dukascopy para FX/oro, Binance para BTC)")
    x.set_defaults(func=cmd_data_download)
    x = d.add_parser("synth", help="genera datos SINTÉTICOS (solo pruebas/demostración)")
    x.add_argument("--start", default="2023-01-02")
    x.add_argument("--days", type=int, default=120)
    x.add_argument("--phi", type=float, default=0.0)
    x.add_argument("--seed", type=int, default=7)
    x.add_argument("--root", default="data/raw")
    x.set_defaults(func=cmd_data_synth)
    x = d.add_parser("import-histdata", help="importa un ZIP/CSV de HistData (BID, EST fija)")
    x.add_argument("--symbol", required=True)
    x.add_argument("--path", required=True)
    x.add_argument("--spread-pips", type=float, required=True)
    x.add_argument("--root", default="data/raw")
    x.set_defaults(func=cmd_data_import_histdata)
    x = d.add_parser("probe", help="diagnostica el acceso a las fuentes de datos desde esta máquina")
    x.add_argument("--pause", type=float, default=1.5)
    x.set_defaults(func=cmd_data_probe)
    x = d.add_parser("quality", help="informe de calidad de datos")
    x.add_argument("--symbol", required=True)
    x.add_argument("--root", default="data/raw")
    x.add_argument("--source", choices=["dukascopy", "binance", "histdata"], default=None)
    x.set_defaults(func=cmd_data_quality)

    r = sub.add_parser("research", help="estudio walk-forward").add_subparsers(dest="sub", required=True)
    x = r.add_parser("run")
    x.add_argument("--symbol", required=True)
    x.add_argument("--stage", choices=["dev", "holdout"], default="dev")
    x.add_argument("--config", default="config/research.toml")
    x.add_argument("--frozen", default="config/frozen.json")
    x.add_argument("--root", default="data/raw")
    x.add_argument("--out", default="results")
    x.add_argument("--n-boot", type=int, default=1000)
    x.add_argument("--source", choices=["dukascopy", "binance", "histdata"], default=None)
    x.set_defaults(func=cmd_research_run)
    x = r.add_parser("study3", help="Estudio 3, fase de desarrollo (pre-registro en docs/01)")
    x.add_argument("--root", default="data/raw/estudio3")
    x.add_argument("--out", default="results/estudio3")
    x.add_argument("--download", action="store_true", help="descarga antes los archivos de Binance")
    x.add_argument("--study4", action="store_true", help="Estudio 4: confirmación de ETH 15 min (solo precio)")
    x.add_argument("--n-boot", type=int, default=1000)
    x.set_defaults(func=cmd_research_study3)
    x = r.add_parser("study54", help="Estudio 54: event contracts de OKX (ETH y BTC, sube o baja en 5 min)")
    x.set_defaults(func=cmd_research_study54)
    x = r.add_parser("study53", help="Estudio 53: blitz de Solana de IQ Option (3 min) con la receta del Estudio 42")
    x.set_defaults(func=cmd_research_study53)
    x = r.add_parser("study51", help="Estudio 51: blitz de ETH de IQ Option (3 min) con la receta del Estudio 42")
    x.set_defaults(func=cmd_research_study51)
    x = r.add_parser("study50", help="Estudio 50: blitz continuo de BTC (decisión cada 10 s, no solo en el segundo 50)")
    x.set_defaults(func=cmd_research_study50)
    x = r.add_parser("study47", help="Estudio 47: el blitz juzgado con el precio reconstruido de IQ Option (pesos)")
    x.add_argument("--latencia", action="store_true", help="nota del blitz: acierto según la demora del clic")
    x.set_defaults(func=cmd_research_study47)
    x = r.add_parser("study73", help="Estudio 73: ¿es más predecible el largo plazo? (descriptivo, precios diarios)")
    x.add_argument("--informativo", action="store_true", help="cifras añadidas después; no decide nada")
    x.set_defaults(func=cmd_research_study73)
    x = r.add_parser("study74", help="Estudio 74: ¿deja ganancia una operación de trading a largo plazo? (descriptivo)")
    x.add_argument("--informativo", action="store_true", help="tarifa corregida y comprobaciones añadidas después")
    x.set_defaults(func=cmd_research_study74)
    x = r.add_parser("study75", help="Estudio 75: opción de 15 min de IQ Option en ETH y BTC, 6-19 min antes de vencer")
    x.set_defaults(func=cmd_research_study75)
    x = r.add_parser("study45", help="Estudio 45: las 5 estrategias típicas de ChatGPT para BTC; elegir 2 y medir después")
    x.set_defaults(func=cmd_research_study45)
    x = r.add_parser("study42", help="Estudio 42: blitz de BTC de IQ Option (3 min) con un modelo del precio compuesto")
    x.set_defaults(func=cmd_research_study42)
    x = r.add_parser("study41", help="Estudio 41: señales de BTC 1 min juzgadas con el promedio de Binance, Bybit y OKX")
    x.set_defaults(func=cmd_research_study41)
    x = r.add_parser("study39", help="Estudio 39: reversión nocturna operable en Deriv (22–24 UTC, 15 min)")
    x.set_defaults(func=cmd_research_study39)
    x = r.add_parser("study38", help="Estudio 38: señales de BTC 1 min juzgadas con el precio de Deriv")
    x.set_defaults(func=cmd_research_study38)
    x = r.add_parser("study37", help="Estudio 37: señales de BTC 1 min juzgadas con el precio de Coinbase")
    x.set_defaults(func=cmd_research_study37)
    x = r.add_parser("study36", help="Estudio 36: reversión nocturna con el precio de Deriv (feed de bróker)")
    x.set_defaults(func=cmd_research_study36)
    x = r.add_parser("study34", help="Estudio 34: réplica de la reversión nocturna 2024-09 → 2025-08 con filtro de diferencial")
    x.set_defaults(func=cmd_research_study34)
    x = r.add_parser("study26", help="Estudio 26: aviso anticipado + umbral p ≥ 0,60 en XRP, SOL, ETH y DOGE")
    x.set_defaults(func=cmd_research_study26)
    x = r.add_parser("study16conf", help="Estudio 16: confirmación de H16b con el registro (solo después del 2027-01-19)")
    x.set_defaults(func=cmd_research_confirmacion_btc, estudio="16")
    x = r.add_parser("study16aconf", help="Estudio 16: confirmación de H16a (s 55, clic +5 s) con la receta del modelo "
                                           "H16b y velas 2026-10-26 → 2027-01-18; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study16aconf)
    x = r.add_parser("study19conf", help="Estudio 19: confirmación de R = 1 (cuarto de hora, pago 87 %%); recalcula con "
                                         "Binance; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study19conf)
    x = r.add_parser("study29", help="Estudio 29: confirmación de la reversión nocturna con ticks de HistData "
                                      "2026-10-26 → 2027-01-18; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study29)
    x = r.add_parser("study12", help="Estudio 12: confirmación de ETH (eth_r1, eth_r5) en el GBM de BTC 1 min con "
                                      "decisiones 2026-10-26 → 2027-01-17; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study12)
    x = r.add_parser("study14", help="Estudio 14: confirmación del selector de 7 monedas (H14a) y de XRP sola (H14b) "
                                      "con decisiones 2026-10-26 → 2027-01-17; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study14)
    x = r.add_parser("study15conf", help="Estudio 15: confirmación del bloque de velas de 1 s en el GBM de BTC 1 min "
                                          "con decisiones 2026-10-26 → 2027-01-17; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study15conf)
    x = r.add_parser("study40", help="Estudio 40: confirmación de la reversión en Deriv a las 22 UTC (15 min) con "
                                      "velas 2026-10-26 → 2027-01-18; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study40)
    x = r.add_parser("study21", help="Estudio 21: umbral p ≥ 0,60 con el registro (solo después del 2027-01-19)")
    x.set_defaults(func=cmd_research_confirmacion_btc, estudio="21")
    x = r.add_parser("study35", help="Estudio 35: confirmación de ETH con p ≥ 0,60 (solo después del 2027-01-19)")
    x.set_defaults(func=cmd_research_study35)
    x = r.add_parser("study49", help="Estudio 49: confirmación del filtro de racha (solo después del 2027-01-19)")
    x.set_defaults(func=cmd_research_study49)
    x = r.add_parser("study58", help="Estudio 58: entradas M5 de las señales de BTC (solo después del 2027-01-19)")
    x.set_defaults(func=cmd_research_study58)
    x = r.add_parser("study60", help="Estudio 60: confirmación de OKX 15 min (enero: desde el 2027-01-19; abril: "
                                     "desde el 2027-04-27)")
    x.add_argument("--mirada", choices=["enero", "abril"], required=True)
    x.set_defaults(func=cmd_research_study60)
    x = r.add_parser("study61", help="Estudio 61: Solana en los contratos de OKX, 5 y 15 min (desarrollo)")
    x.set_defaults(func=cmd_research_study61)
    x = r.add_parser("study66", help="Estudio 66: gran bot del blitz de BTC de IQ Option (desarrollo)")
    x.set_defaults(func=cmd_research_study66)
    x = r.add_parser("study67", help="Estudio 67: gran bot de OKX 15 min (desarrollo)")
    x.set_defaults(func=cmd_research_study67)
    x = r.add_parser("study65", help="Estudio 65: gran bot ampliado a 10 opiniones (desarrollo)")
    x.set_defaults(func=cmd_research_study65)
    x = r.add_parser("study52", help="Estudio 52: confirmación del blitz de ETH, todas (H52a) y p ≥ 0,57 (H52b); una "
                                     "sola vez cada una, desde el 2027-01-19")
    x.add_argument("--hipotesis", choices=["ambas", "H52a", "H52b"], default="ambas")
    x.set_defaults(func=cmd_research_study52)
    x = r.add_parser("study44", help="Estudio 44: confirmación del blitz de BTC (H44a, H44b, H44c y sus «-ab» en "
                                     "horario abierto de IQ Option); una sola vez cada una, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study44)
    x = r.add_parser("study43", help="Estudio 43: señales de BTC 1 min con p ≥ 0,60 juzgadas con el promedio de "
                                     "Binance, Bybit y OKX; una sola vez, desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study43)
    x = r.add_parser("study46", help="Estudio 46: blitz de BTC con p ≥ 0,57 (H46 y H46-ab); una sola vez cada una, "
                                     "desde el 2027-01-19")
    x.set_defaults(func=cmd_research_study46)
    x = r.add_parser("study55", help="Estudio 55: confirmación de OKX 5 min, ETH (H55a) y BTC (H55b); una sola vez "
                                     "cada una, desde el 2027-01-19")
    x.add_argument("--hipotesis", choices=["ambas", "H55a", "H55b"], default="ambas")
    x.set_defaults(func=cmd_research_study55)
    x = r.add_parser("study64", help="Estudio 64: confirmación del gran bot (enero: desde el 2027-01-19; abril: "
                                     "desde el 2027-04-27)")
    x.add_argument("--mirada", choices=["enero", "abril"], required=True)
    x.set_defaults(func=cmd_research_study64)
    x = r.add_parser("study68", help="Estudio 68: confirmación del gran bot del blitz de BTC, H68 y H68-ab (enero: "
                                     "desde el 2027-01-19; abril: desde el 2027-04-27)")
    x.add_argument("--mirada", choices=["enero", "abril"], required=True)
    x.set_defaults(func=cmd_research_study68)
    x = r.add_parser("study69", help="Estudio 69: confirmación del gran bot de OKX 15 min (enero: desde el "
                                     "2027-01-19; abril: desde el 2027-04-27)")
    x.add_argument("--mirada", choices=["enero", "abril"], required=True)
    x.set_defaults(func=cmd_research_study69)
    for num, ayuda, fn in (("70", "margen 0 el fin de semana en el gran bot de OKX 5 min", cmd_research_study70),
                           ("71", "apoyo del gran bot de 15 min al contrato de 5 min, entre semana", cmd_research_study71)):
        x = r.add_parser(f"study{num}", help=f"Estudio {num}: {ayuda} (enero: desde el 2027-01-19; abril: desde el "
                                              "2027-04-27; --desarrollo reproduce las cifras del pre-registro)")
        g = x.add_mutually_exclusive_group(required=True)
        g.add_argument("--mirada", choices=["enero", "abril"])
        g.add_argument("--desarrollo", action="store_true")
        x.set_defaults(func=fn)
    x = r.add_parser("study72", help="Estudio 72: capa de vetos (tendencia de 60 min y apertura de Nueva York); "
                                     "miradas enero/abril/julio de 2027; --desarrollo reproduce el pre-registro")
    g = x.add_mutually_exclusive_group(required=True)
    g.add_argument("--mirada", choices=["enero", "abril", "julio"])
    g.add_argument("--desarrollo", action="store_true")
    x.set_defaults(func=cmd_research_study72)
    x = r.add_parser("study63", help="Estudio 63: el «gran bot» (metamodelo de seis modelos propios, OKX 5 min)")
    x.set_defaults(func=cmd_research_study63)
    x = r.add_parser("study62", help="Estudio 62: el favorito dentro de la ventana en OKX (BTC 5 min; desde el "
                                     "2026-12-13)")
    x.set_defaults(func=cmd_research_study62)
    x = r.add_parser("study59", help="Estudio 59: ¿Polymarket ya cobraba la información del modelo? (5 min, BTC y ETH)")
    x.set_defaults(func=cmd_research_study59)
    x = r.add_parser("study56", help="Estudio 56: señales de OKX al precio real del libro (enero: desde el "
                                     "2027-01-19; abril: desde el 2027-04-27)")
    x.add_argument("--mirada", choices=["enero", "abril"], required=True)
    x.set_defaults(func=cmd_research_study56)
    x = r.add_parser("study57", help="Estudio 57: huella de la manipulación del cierre de 5 min de Polymarket "
                                     "en Binance y en el GBM de BTC 1 min")
    x.set_defaults(func=cmd_research_study57)
    x = r.add_parser("study48", help="Estudio 48: filtro de racha reciente del propio GBM de BTC 1 min")
    x.set_defaults(func=cmd_research_study48)
    x = r.add_parser("study33", help="Estudio 33: variables de reloj (cuarto de hora, financiación) en el GBM de BTC 1 min")
    x.set_defaults(func=cmd_research_study33)
    x = r.add_parser("study24", help="Estudio 24: ETH y BTC/USDC en los segundos 0–49 como mejora de H16b")
    x.set_defaults(func=cmd_research_study24)
    x = r.add_parser("study23", help="Estudio 23: auditoría de canales de señales de Telegram con precios reales")
    x.set_defaults(func=cmd_research_study23)
    x = r.add_parser("study22", help="Estudio 22: estrategias de comunidades de binarias (MHI, Torres, catalogación…)")
    x.set_defaults(func=cmd_research_study22)
    x = r.add_parser("study20", help="Estudio 20: repetición mes a mes 2025-09 → 2026-10 del modelo H16b")
    x.set_defaults(func=cmd_research_study20)
    x = r.add_parser("study19", help="Estudio 19: vencimiento fijo cada 15 min, entrar R min antes (pago 87 %%)")
    x.set_defaults(func=cmd_research_study19)
    x = r.add_parser("study18", help="Estudio 18: aviso anticipado con BTC a 3, 5 y 15 min")
    x.set_defaults(func=cmd_research_study18)
    x = r.add_parser("study17", help="Estudio 17: Fibonacci (zona dorada) e ICT, desarmados")
    x.set_defaults(func=cmd_research_study17)
    x = r.add_parser("study16", help="Estudio 16: señal anticipada en el segundo 50/55 (P8)")
    x.add_argument("step", choices=["download", "run"])
    x.add_argument("--n-boot", type=int, default=1000)
    x.set_defaults(func=cmd_research_study16)
    x = r.add_parser("study15", help="Estudio 15: presión dentro del minuto con velas de 1 s (P1)")
    x.add_argument("step", choices=["download", "run"])
    x.add_argument("--n-boot", type=int, default=1000)
    x.set_defaults(func=cmd_research_study15)
    x = r.add_parser("study13", help="Estudio 13: selector multimoneda (fase de desarrollo)")
    x.add_argument("--root3", default="data/raw/estudio3")
    x.add_argument("--out", default="results/estudio13")
    x.add_argument("--n-boot", type=int, default=2000)
    x.set_defaults(func=cmd_research_study13)
    x = r.add_parser("study11", help="Estudio 11: regla de la primera vela (ORB 9:30 NY + FVG + envolvente)")
    x.add_argument("--root", default="data/raw")
    x.add_argument("--out", default="results/estudio11")
    x.add_argument("--n-boot", type=int, default=2000)
    x.set_defaults(func=cmd_research_study11)
    x = r.add_parser("study10", help="Estudio 10: oro con correlación y zonas del índice del dólar")
    x.add_argument("--root", default="data/raw")
    x.add_argument("--out", default="results/estudio10")
    x.add_argument("--n-boot", type=int, default=2000)
    x.set_defaults(func=cmd_research_study10)
    x = r.add_parser("study9", help="Estudio 9: regla de redes RSI diario/semanal + 4H + 15M")
    x.add_argument("--root3", default="data/raw/estudio3")
    x.add_argument("--root", default="data/raw")
    x.add_argument("--out", default="results/estudio9")
    x.add_argument("--n-boot", type=int, default=2000)
    x.set_defaults(func=cmd_research_study9)
    x = r.add_parser("study8", help="Estudio 8: «Golden BIAS 200» reconstruido en XAU/USD")
    x.add_argument("--root", default="data/raw")
    x.add_argument("--out", default="results/estudio8")
    x.add_argument("--n-boot", type=int, default=2000)
    x.set_defaults(func=cmd_research_study8)
    x = r.add_parser("study7", help="Estudio 7 (Kronos, análogos, Kalman, ETH), fase de desarrollo")
    x.add_argument("step", choices=["prepare", "evaluate"])
    x.add_argument("--root3", default="data/raw/estudio3")
    x.add_argument("--n-boot", type=int, default=2000)
    x.set_defaults(func=cmd_research_study7)
    x = r.add_parser("study6", help="Estudio 6 (zonas), fase de desarrollo (pre-registro en docs/01)")
    x.add_argument("--root3", default="data/raw/estudio3", help="velas de contado de Binance (BTC)")
    x.add_argument("--root", default="data/raw", help="almacén con EUR/USD de HistData")
    x.add_argument("--out", default="results/estudio6")
    x.add_argument("--n-boot", type=int, default=1000)
    x.set_defaults(func=cmd_research_study6)
    x = r.add_parser("report")
    x.add_argument("--stage", choices=["dev", "holdout"], default="dev")
    x.add_argument("--config", default="config/research.toml")
    x.add_argument("--frozen", default="config/frozen.json")
    x.add_argument("--out", default="results")
    x.add_argument("--print", action="store_true")
    x.set_defaults(func=cmd_research_report)

    al = sub.add_parser("alerts", help="alertas").add_subparsers(dest="sub", required=True)
    x = al.add_parser("example", help="muestra el formato con un EJEMPLO FICTICIO")
    x.set_defaults(func=cmd_alerts_example)
    x = al.add_parser("demo", help="demostración reproducible con datos sintéticos")
    x.add_argument("--minutes", type=int, default=240)
    x.add_argument("--runtime", default="runtime/demo")
    x.add_argument("--experimental", action="store_true", help="mostrar señales experimentales (NO OPERAR)")
    x.add_argument("--planted-edge", action="store_true",
                   help="serie sintética con ventaja SEMBRADA (solo para ver el formato de una alerta)")
    x.add_argument("--quiet", action="store_true", help="alertas en una sola línea")
    x.set_defaults(func=cmd_alerts_demo)

    x = sub.add_parser("train", help="entrena un modelo para alertas en vivo")
    x.add_argument("--symbol", required=True)
    x.add_argument("--horizon", type=int, default=1)
    x.add_argument("--model", choices=["logit", "gbm"], default="logit")
    x.add_argument("--months", type=int, default=12)
    x.add_argument("--root", default="data/raw")
    x.add_argument("--models", default="models")
    x.add_argument("--frozen", default="config/frozen.json")
    x.add_argument("--source", choices=["dukascopy", "binance", "histdata", "synthetic"], default=None)
    x.set_defaults(func=cmd_train)

    x = sub.add_parser("live", help="alertas en vivo SIMULADAS (sin dinero real)")
    x.add_argument("--symbol", required=True)
    x.add_argument("--horizon", type=int, default=1)
    x.add_argument("--feed", choices=["binance"], default="binance")
    x.add_argument("--model", choices=["logit", "gbm"], default=None,
                   help="modelo a usar (obligatorio si hay varios entrenados para el símbolo y horizonte)")
    x.add_argument("--models", default="models")
    x.add_argument("--runtime", default="runtime/live")
    x.add_argument("--iterations", type=int, default=0, help="0 = sin límite")
    x.set_defaults(func=cmd_live)

    x = sub.add_parser("replay", help="reproduce el bucle en vivo con datos históricos de 1 s (Enmienda 2)")
    x.add_argument("--symbol", required=True)
    x.add_argument("--horizon", type=int, default=1)
    x.add_argument("--model", choices=["logit", "gbm"], required=True)
    x.add_argument("--start", required=True, help="primer día (UTC), p. ej. 2026-09-01")
    x.add_argument("--end", required=True, help="día final, excluido")
    x.add_argument("--runtime", required=True, help="carpeta vacía para el libro y los eventos")
    x.add_argument("--entry-delay-s", type=float, default=2.0,
                   help="segundos tras el cierre de la vela hasta el precio de entrada (registrado: 2)")
    x.add_argument("--models", default="models")
    x.add_argument("--root", default="data/raw")
    x.set_defaults(func=cmd_replay)

    x = sub.add_parser("replay-sensitivity", help="sensibilidad al retraso de entrada (informativa, Enmienda 2)")
    x.add_argument("--runtime", required=True)
    x.add_argument("--start", required=True)
    x.add_argument("--end", required=True)
    x.add_argument("--root", default="data/raw")
    x.add_argument("--out", default="results/live/sensibilidad.json")
    x.set_defaults(func=cmd_replay_sensitivity)

    x = sub.add_parser("study5-verdict", help="Estudio 5: veredicto H5a/H5b sobre una reproducción a +10 s")
    x.add_argument("--runtime", required=True, help="carpeta de la reproducción (tbot replay --entry-delay-s 10)")
    x.add_argument("--end", required=True, help="día final de la reproducción, excluido")
    x.add_argument("--observation", default="config/observacion_en_vivo.json")
    x.add_argument("--root", default="data/raw")
    # Sin opciones para la muestra, el plazo ni el umbral: son los del pre-registro.
    x.add_argument("--out", default="results/estudio5/verdict.json")
    x.set_defaults(func=cmd_study5_verdict)

    x = sub.add_parser("live-verdict", help="veredicto de la observación en vivo sin dinero (criterios fijos)")
    x.add_argument("--symbol", required=True)
    x.add_argument("--horizon", type=int, default=1)
    x.add_argument("--model", choices=["logit", "gbm"], required=True)
    x.add_argument("--observation", default="config/observacion_en_vivo.json",
                   help="registro de la observación (entrenamiento, política, muestra y plazo)")
    # Sin opciones para cambiar el entrenamiento, la muestra ni el umbral: son fijos (Aclaración 2).
    x.add_argument("--runtime", default="runtime/live")
    x.add_argument("--out", default="results/live/verdict.json")
    x.set_defaults(func=cmd_live_verdict)

    x = sub.add_parser("senal", help="señales anticipadas en el segundo 50 para cuenta DEMO (Estudio 16)")
    x.add_argument("accion", choices=["entrenar", "vivo"])
    x.add_argument("--moneda", default=None, choices=["SOLUSDT", "XRPUSDT", "DOGEUSDT"],
                   help="solo con «entrenar»: modelo congelado de 1 min de otra moneda (opinión del gran bot, Estudio 68)")
    x.add_argument("--runtime", default="runtime/senales")
    x.add_argument("--iteraciones", type=int, default=0, help="0 = sin límite")
    x.add_argument("--sin-sonido", action="store_true")
    x.add_argument("--cuarto", type=int, default=None,
                   help="vencimiento fijo cada 15 min: avisar solo en las velas que dejan R min hasta el vencimiento")
    x.add_argument("--pago", type=float, default=None, help="pago real de la plataforma, en porcentaje (p. ej. 87)")
    x.add_argument("--umbral", type=float, default=None,
                   help="avisar solo si la probabilidad de la dirección es ≥ este valor (p. ej. 0.60; Estudio 21)")
    x.add_argument("--telegram", action="store_true", help="mandar también cada aviso al Telegram del .env")
    x.set_defaults(func=cmd_senal)

    x = sub.add_parser("blitz", help="avisos para el blitz de BTC de IQ Option (3 min) en cuenta DEMO (Estudio 42)")
    x.add_argument("accion", choices=["entrenar", "vivo", "comparar"],
                   help="comparar: qué promedio de bolsas se parece más al precio de entrada anotado de IQ Option")
    x.add_argument("--runtime", default="runtime/blitz")
    x.add_argument("--iteraciones", type=int, default=0, help="0 = sin límite")
    x.add_argument("--sin-sonido", action="store_true")
    x.add_argument("--pago", type=float, default=None, help="pago real del blitz en porcentaje (por defecto 86)")
    x.add_argument("--umbral", type=float, default=None,
                   help="avisar solo si la probabilidad de la dirección es ≥ este valor (solo práctica)")
    x.add_argument("--telegram", action="store_true", help="mandar también cada aviso al Telegram del .env")
    x.add_argument("--eth", action="store_true",
                   help="vigilar también ETH (Estudio 51). NO sirve en IQ Option: su blitz de ETH es «ETH/USD (OTC)», "
                        "con precio propio (2026-11-07). Con «entrenar», entrena el modelo de ETH")
    x.add_argument("--sol", action="store_true",
                   help="solo con «entrenar»: el modelo congelado de SOL (opinión del gran bot, Estudio 64)")
    x.add_argument("--gran", action="store_true",
                   help="con «vivo»: el gran bot (8 modelos congelados, Estudios 66 y 68); panel /gran-blitz")
    x.set_defaults(func=cmd_blitz)

    x = sub.add_parser("okx", help="avisos para los event contracts de OKX de 5 min, SIN dinero (Estudios 54 y 55)")
    x.add_argument("accion", choices=["entrenar", "vivo", "libro", "cobertura"],
                   help="libro: graba el libro de órdenes antes de cada ventana (Estudio 56; en GitHub lo hace "
                        ".github/workflows/libro_okx.yml); cobertura: huecos de esas grabaciones (solo fotos)")
    x.add_argument("--horas", type=float, default=1.0, help="con «libro»: cuántas horas grabar")
    x.add_argument("--dias", type=int, default=7,
                   help="con «cobertura»: cuántos días mirar hacia atrás desde la última ventana guardada (1 a 3650)")
    x.add_argument("--dur", type=int, choices=[5, 15], default=5,
                   help="duración del contrato en minutos (15: modelos del Estudio 60; en vivo, solo con --gran)")
    x.add_argument("--gran", action="store_true",
                   help="con «vivo»: el gran bot (6 u 8 modelos congelados, Estudios 63/64 y 67/69), ETH y BTC; "
                        "panel /gran-okx5 o /gran-okx15")
    x.add_argument("--eth", action="store_true", help="ETH (por defecto si no se elige ninguna)")
    x.add_argument("--btc", action="store_true", help="BTC")
    x.add_argument("--runtime", default="runtime/okx")
    x.add_argument("--iteraciones", type=int, default=0, help="0 = sin límite")
    x.add_argument("--sin-sonido", action="store_true")
    x.add_argument("--umbral", type=float, default=None, help="avisar solo si la probabilidad es ≥ este valor")
    x.add_argument("--precio-max", type=float, default=0.53, help="no avisar si comprar cuesta más (USDT por acción)")
    x.add_argument("--telegram", action="store_true", help="mandar también cada aviso al Telegram del .env")
    x.set_defaults(func=cmd_okx)

    x = sub.add_parser("gran", help="el gran bot (Estudios 63 y 64): congelar el metamodelo o calcular un día")
    x.add_argument("accion", choices=["congelar", "dia"])
    x.add_argument("--dia", default=None, help="con «dia»: AAAA-MM-DD (UTC)")
    x.set_defaults(func=cmd_gran)

    x = sub.add_parser("telegram", help="Telegram de los avisos de práctica")
    x.add_argument("accion", choices=["probar"], help="probar: manda UN mensaje de prueba al chat del .env")
    x.set_defaults(func=cmd_telegram)

    x = sub.add_parser("serve", help="panel web local")
    x.add_argument("--host", default="127.0.0.1")
    x.add_argument("--port", type=int, default=8765)
    x.add_argument("--runtime", default="runtime/demo")
    x.add_argument("--results", default="results")
    x.add_argument("--senal-runtime", default="runtime/senales")
    x.add_argument("--nocturna-runtime", default="runtime/nocturna")
    x.add_argument("--blitz-runtime", default="runtime/blitz")
    x.add_argument("--okx-runtime", default="runtime/okx")
    x.set_defaults(func=cmd_serve)

    x = sub.add_parser("canales", help="vigilar canales públicos de señales y auditarlos con precios reales (Estudio 32)")
    x.add_argument("accion", choices=["capturar", "auditar", "tabla"])
    x.set_defaults(func=cmd_canales)

    x = sub.add_parser("registro", help="registro diario automático de señales y resultados (sin intervención)")
    x.add_argument("accion", choices=["pendientes", "dia", "resumen", "faltantes", "cruce"],
                   help="faltantes: días sin archivo en cada carpeta (solo nombres; código 1 si alguno lleva más de 3 "
                        "días de atraso; 2 si la revisión falló). cruce: ¿las señales de cada carpeta coinciden con "
                        "las que recalculó el gran bot? (nunca mira resultados; código 1 si alguna falta, sobra o "
                        "cambia)")
    x.add_argument("--desde", default="2026-10-26", help="pendientes: primer día a registrar")
    x.add_argument("--fecha", help="dia: AAAA-MM-DD (UTC)")
    x.add_argument("--abrir", action="store_true",
                   help="resumen: mostrar los aciertos (rompe el sello, sea cual sea la fecha; queda anotado)")
    x.add_argument("--declarar", action="store_true",
                   help="faltantes: anotar en perdidos.txt los días que siguen sin archivo 14 días después de terminar "
                        "(regla mecánica; solo lo usa el registro diario)")
    x.set_defaults(func=cmd_registro)

    x = sub.add_parser("nocturna", help="señales de reversión nocturna en divisas para cuenta DEMO (Estudio 27)")
    x.add_argument("--runtime", default="runtime/nocturna")
    x.add_argument("--ventana", choices=["auto", "utc", "nueva_york"], default="auto",
                   help="auto = la elegida por la regla pre-registrada del Estudio 28")
    x.add_argument("--iteraciones", type=int, default=0, help="0 = sin límite")
    x.add_argument("--sin-sonido", action="store_true")
    x.add_argument("--variante", choices=["actual", "fuerte"], default="actual",
                   help="actual = banda 20/2, 3 min (Estudios 27/28); fuerte = banda 30/2,5, 5 min (Estudio 31, sin confirmar)")
    x.set_defaults(func=cmd_nocturna)
    return p


def main(argv: list[str] | None = None) -> int:
    from .research.sin_evaluar import SinEvaluar

    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except SinEvaluar as e:  # faltan días o la mirada previa: la cola repite la orden (revisión del 2026-12-08)
        print(e)
        return NADA_EVALUADO


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
