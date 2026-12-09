"""Cobertura de las grabaciones del libro de OKX que hace GitHub (Estudios 56 y 62), SOLO con los archivos de fotos.

`tbot okx cobertura [--dias 7]` cuenta, en los últimos días guardados, las ventanas de 5 min con foto de cada serie y
lista los huecos (ventanas seguidas sin foto):
- `results/okx_libro/` (Estudio 56): ETH y BTC, con foto sin error 10 s antes de la ventana;
- `results/okx_dentro/` (Estudio 62): BTC a 5 min, con foto sin error en el segundo 60.

Cada serie se cuenta desde su primera grabación si esta llegó después del inicio del periodo (si no, el tiempo de antes
saldría como un hueco enorme). Una línea dañada no detiene el informe: se cuenta y se cita (archivo:línea).
Código de salida: 0 normal; 1 ALERTA (la última ventana guardada tiene más de 6,5 h: la cadena podría estar cortada; o
una serie no tiene ninguna foto); 2 si falta una carpeta de fotos o `--dias` no está entre 1 y 3650.

Nunca abre `results/okx_dentro/*_resultados.jsonl` ni el registro sellado: no hay ningún precio unido a un resultado.
Existe porque el hueco del 2026-11-30 (8 h; GitHub perdió la máquina) pasó 5 días sin verse: la revisión diaria solo
miraba el último archivo guardado (registro de errores 62).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

LIBRO = Path("results/okx_libro")
DENTRO = Path("results/okx_dentro")
PASO = pd.Timedelta(minutes=5)
FOTO_LIBRO_S = -10  # la foto del aviso, la que usa el Estudio 56
GRABACION_H = 5.8  # cada grabación dura ~5,8 h y GitHub la guarda al terminar (libro_okx.yml)
ALERTA_H = 6.5  # en las cadenas sanas la edad llegó a 5,81 h; en los 3 cortes reales, a 13–14 h
DIAS_MAX = 3650
CITAS_MAX = 5  # líneas ilegibles que se citan
BOGOTA = "America/Bogota"
# Errores de una línea dañada (JSON cortado, UTF-8 inválido, «[]», «"seg": null», hora ilegible…): solo se anota.
# JSONDecodeError, UnicodeDecodeError y los errores de fecha de pandas son ValueError.
_DANADA = (ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError)


def _filas(carpeta: Path, malas: list[str]) -> Iterator[tuple[str, bytes]]:
    """(«carpeta/archivo:línea», línea) de los archivos de fotos de `carpeta`; nunca abre «*_resultados.jsonl»."""
    for f in sorted(Path(carpeta).glob("*.jsonl")):
        if f.name.endswith("_resultados.jsonl"):
            continue
        ref = f"{f.parent.name}/{f.name}"
        try:
            datos = f.read_bytes()  # en bytes: cada línea se decodifica aparte y una línea mala no tumba el archivo
        except OSError as exc:
            malas.append(f"{ref} (no se pudo abrir: {type(exc).__name__})")
            continue
        # se corta solo en «\n»: el grabador escribe con ensure_ascii=False y un texto puede traer «\x85» o «U+2028»,
        # que splitlines() tomaría como fin de línea
        for i, linea in enumerate(datos.split(b"\n"), 1):
            if linea.strip():
                yield f"{ref}:{i}", linea


def _inicio(valor, menos_s: int = 0) -> pd.Timestamp:
    """Inicio de ventana en UTC; ValueError si la hora no tiene zona horaria o no cae en la rejilla de 5 min."""
    t = pd.Timestamp(valor)
    if t.tzinfo is None:  # también NaT (null o texto vacío)
        raise ValueError("hora sin zona horaria")
    t = t.tz_convert("UTC") - pd.Timedelta(seconds=menos_s)
    if t != t.floor(PASO):
        raise ValueError("fuera de la rejilla de 5 min")
    return t


def ventanas_libro(carpeta: Path = LIBRO, malas: list[str] | None = None) -> dict[str, set[pd.Timestamp]]:
    """Ventanas (inicio, UTC) grabadas por GitHub con foto de −10 s sin error, por moneda (la exclusión del Estudio 56
    es «sin foto válida»). Las líneas dañadas se anotan en `malas` y no cuentan."""
    out: dict[str, set[pd.Timestamp]] = {"ETHUSDT": set(), "BTCUSDT": set()}
    malas = [] if malas is None else malas
    for ref, linea in _filas(carpeta, malas):
        try:
            x = json.loads(linea.decode("utf-8"))
            if x.get("fuente") != "github":
                continue
            v = _inicio(x["ventana"])
            validas = []
            for sym in out:
                fotos = {int(ft["seg"]): ft for ft in (x.get(sym) or {}).get("fotos") or []}  # igual que el Estudio 56
                if FOTO_LIBRO_S in fotos and "error" not in fotos[FOTO_LIBRO_S]:
                    validas.append(sym)
        except _DANADA:
            malas.append(ref)
            continue
        for sym in validas:
            out[sym].add(v)
    return out


def ventanas_dentro(carpeta: Path = DENTRO, dur: int = 5, moneda: str = "BTCUSDT", seg: int = 60,
                    malas: list[str] | None = None) -> set[pd.Timestamp]:
    """Inicios de ventana (UTC) con foto de GitHub sin error dentro de la ventana; por defecto, la serie del Estudio 62
    (BTC, 5 min, segundo 60). Solo archivos de fotos: los «*_resultados.jsonl» no se abren."""
    out: set[pd.Timestamp] = set()
    malas = [] if malas is None else malas
    for ref, linea in _filas(carpeta, malas):
        try:
            x = json.loads(linea.decode("utf-8"))
            if (x.get("fuente") != "github" or x.get("dur") != dur or x.get("moneda") != moneda
                    or x.get("seg") != seg or "error" in x):
                continue
            out.add(_inicio(x["objetivo"], menos_s=seg))
        except _DANADA:
            malas.append(ref)
    return out


def huecos(presentes: set[pd.Timestamp], desde: pd.Timestamp, hasta: pd.Timestamp,
           paso: pd.Timedelta = PASO) -> list[tuple[pd.Timestamp, pd.Timestamp, int]]:
    """Tramos de ventanas seguidas que faltan en [desde, hasta): (primera, última, cuántas)."""
    out: list[list] = []
    for t in pd.date_range(desde, hasta, freq=paso, inclusive="left"):
        if t in presentes:
            continue
        if out and t - out[-1][1] == paso:
            out[-1][1] = t
            out[-1][2] += 1
        else:
            out.append([t, t, 1])
    return [tuple(x) for x in out]


def _hora(t: pd.Timestamp) -> str:
    return f"{t:%Y-%m-%d %H:%M} UTC ({t.tz_convert(BOGOTA):%m-%d %H:%M} Bogotá)"


def _num(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _aviso_ilegibles(malas: list[str]) -> list[str]:
    if not malas:
        return []
    citas = ", ".join(malas[:CITAS_MAX]) + (", …" if len(malas) > CITAS_MAX else "")
    return [f"  AVISO: líneas ilegibles: {len(malas)} ({citas}); no se contaron: revise esos archivos."]


def informe(dias: int = 7, libro: Path = LIBRO, dentro: Path = DENTRO, ahora: pd.Timestamp | None = None,
            minimo: int = 3) -> tuple[str, int]:
    """(texto, código de salida) de la cobertura de los últimos `dias` días guardados; lista los huecos de ≥ `minimo`
    ventanas (15 min). Código: 0 normal, 1 ALERTA, 2 si falta una carpeta de fotos o `dias` no está entre 1 y 3650."""
    titulo = "Cobertura del libro de OKX"
    if not 1 <= dias <= DIAS_MAX:
        return f"{titulo}: --dias debe ser un número entero de 1 a {DIAS_MAX} (se pidió {dias}).", 2
    faltan = [Path(c) for c in (libro, dentro) if not Path(c).is_dir()]
    if faltan:
        cuales = "la carpeta de fotos" if len(faltan) == 1 else "las carpetas de fotos"
        donde = "; ".join(f"{c} (se buscó en {c.resolve()})" for c in faltan)
        return (f"{titulo}: no encuentro {cuales} {donde}.\n  Ejecute el comando desde la carpeta del proyecto "
                "(cd ~/proyectos/trading-bot); si aun así falta, traiga lo último de GitHub con «git pull».", 2)
    ahora = pd.Timestamp.now(tz="UTC") if ahora is None else ahora
    malas: list[str] = []
    series = {f"libro {s[:3]} (−10 s, Estudio 56)": v for s, v in ventanas_libro(libro, malas).items()}
    series["dentro BTC 5 min (s 60, Estudio 62)"] = ventanas_dentro(dentro, malas=malas)
    if not any(series.values()):
        return "\n".join([f"{titulo}: ALERTA, no hay fotos de GitHub guardadas en {libro} ni en {dentro}.",
                          *_aviso_ilegibles(malas)]), 1
    ultimo = max(max(v) for v in series.values() if v)
    hasta = ultimo + PASO
    desde = (hasta - pd.Timedelta(days=dias)).floor(PASO)
    edad_h = max(0.0, (ahora - hasta).total_seconds() / 3600)  # con relojes desfasados podría salir negativa
    periodo = "último día" if dias == 1 else f"últimos {dias} días"
    lineas = [f"{titulo} (solo fotos; nunca resultados), {periodo}: del {_hora(desde)} al {_hora(ultimo)}."]
    # «alerta» en minúsculas: la palabra ALERTA solo sale cuando hay una (la rutina diaria la busca, docs/10)
    normal = f"normal: hasta ~{_num(GRABACION_H)} h, lo que dura cada grabación; alerta si pasa de {_num(ALERTA_H)} h"
    codigo = 0
    if edad_h > ALERTA_H:
        codigo = 1
        lineas.append(f"  ALERTA: la última ventana guardada es de hace {_num(edad_h)} h ({normal}). La cadena de "
                      "grabaciones podría estar cortada: revise las ejecuciones de libro_okx.yml en GitHub. Si lo "
                      "corre en su PC, haga antes «git pull»: la edad se mide con los archivos de su copia.")
    else:
        lineas.append(f"  Última ventana guardada hace {_num(edad_h)} h ({normal}).")
    for nombre, v in series.items():
        if not v:
            codigo = 1
            lineas.append(f"  {nombre}: ALERTA, ninguna foto guardada.")
            continue
        primera, ultima = min(v), max(v)
        # Una serie que deja de grabar mientras las otras siguen (p. ej., muere «dentro», cuyo fallo el flujo se traga a
        # propósito): ALERTA por su propia edad, no solo por la de todas (revisión del 2026-12-08, docs/04 ítem 66).
        atraso_h = max(0.0, (hasta - (ultima + PASO)).total_seconds() / 3600)
        if atraso_h > ALERTA_H:
            codigo = 1
            lineas.append(f"  {nombre}: ALERTA, sin fotos desde {_hora(ultima)} ({_num(atraso_h)} h antes de la "
                          "última ventana de las otras series): revise esa grabación en libro_okx.yml.")
        inicio = max(desde, primera)  # antes de su primera grabación no hay hueco: la serie aún no existía
        esperadas = len(pd.date_range(inicio, hasta, freq=PASO, inclusive="left"))
        hs = huecos(v, inicio, hasta)
        con_foto = esperadas - sum(n for *_, n in hs)
        largos = [h for h in hs if h[2] >= minimo]
        sueltas = esperadas - con_foto - sum(n for *_, n in largos)
        lineas.append(f"  {nombre}: {con_foto} de {esperadas} ventanas ({_num(100 * con_foto / esperadas)} %); huecos "
                      f"de {minimo}+ ventanas: {len(largos)}; ventanas sueltas sin foto: {sueltas}")
        if primera > desde:
            lineas.append(f"    sin grabaciones antes del {_hora(primera)}: se cuenta desde ahí")
        for a, b, n in largos:
            lineas.append(f"    hueco: {_hora(a)} → {_hora(b)} ({n} ventanas)")
    lineas += _aviso_ilegibles(malas)
    return "\n".join(lineas), codigo
