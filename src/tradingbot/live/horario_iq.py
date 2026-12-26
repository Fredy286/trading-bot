"""Horario del blitz de BTC con precio real en IQ Option (enmienda a los Estudios 44, 46 y 68, docs/01, 2026-11-15).

El fin de semana IQ Option solo ofrece versiones OTC (precio propio de la plataforma), que nunca se estudian ni se
recomiendan. Una vela de decisión t está «en horario abierto» si el contrato entero cae dentro del horario: la compra
al cierre de t (t + 1 min) y el vencimiento 3 min después (t + 4 min).

El horario vive en `config/horario_iq_blitz.json`, en UTC (Bogotá = UTC−5 todo el año). Mientras el usuario no lo
confirme en la plataforma, vale el horario prudente: lunes 03:00 UTC (domingo 22:00 de Bogotá) → viernes 22:00 UTC
(17:00 de Bogotá), sin pausas.

Revisión independiente del 2026-12-25 (docs/01, notas comunes, 9): todo uso valida el horario (`validar`) y los
evaluadores (44, 46, 68 y 72) lo leen con `cargar_congelado`, que exige la huella SHA-256 fijada aquí
(`HUELLA_CONGELADA`). El panel de práctica sigue con `cargar`.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

CONFIG = Path("config/horario_iq_blitz.json")
# SHA-256 de los bytes de config/horario_iq_blitz.json congelado (horario prudente, commit 1c12186). Si Fredy confirma
# el horario antes del 2027-01-12 (Paso 0 de la Enmienda 2), el mismo commit fechado cambia el archivo y esta huella;
# después no se toca (si el panel necesitara otro horario, irá en otro archivo).
HUELLA_CONGELADA = "06198abfb3b37fce5cfe1f9e4b274c25b5bf9ce370c1dfef6828ef737db20e9e"
PRUDENTE = {"zona": "UTC", "abre": {"dia": 0, "hora": "03:00"}, "cierra": {"dia": 4, "hora": "22:00"},
            "pausas": [], "confirmado_por_usuario": False}
COMPRA = pd.Timedelta(minutes=1)    # la compra es al cierre de la vela de decisión
VENCE = pd.Timedelta(minutes=4)     # el blitz dura 3 min desde la compra
MOTIVO = "IQ cerrado: no operar OTC (el blitz de Bitcoin con precio real abre el domingo 22:00 de Bogotá)"
_HHMM = re.compile(r"([0-9]{2}):([0-9]{2})")


def cargar(path: Path = CONFIG) -> dict:
    """Horario del panel de práctica; si el archivo no existe, el prudente. Los evaluadores usan `cargar_congelado`."""
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else dict(PRUDENTE)


def huella(path: Path = CONFIG) -> str:
    """SHA-256 (hex) de los bytes del archivo."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cargar_congelado(path: Path = CONFIG) -> dict:
    """Horario CONGELADO de los evaluadores (44, 46, 68 y 72; docs/01, notas comunes, 9). Si falta el archivo o su
    SHA-256 no es `HUELLA_CONGELADA`: SystemExit con mensaje (código 1: la cola lo anota como FALLÓ) antes de escribir
    nada. Después lo valida y lo devuelve."""
    path = Path(path)
    if not path.is_file():
        raise SystemExit(f"Horario de IQ: falta {path}, el horario congelado de los Estudios 44, 46, 68 y 72 (docs/01, "
                         "notas comunes, 9). No se evaluó nada.")
    encontrada = huella(path)
    if encontrada != HUELLA_CONGELADA:
        raise SystemExit(f"Horario de IQ: {path} no es el congelado (huella SHA-256 esperada {HUELLA_CONGELADA}, "
                         f"encontrada {encontrada}). No se evaluó nada. Si Fredy confirmó el horario antes del "
                         "2027-01-12, cambiar archivo y huella (horario_iq.HUELLA_CONGELADA) en el mismo commit "
                         "fechado; si no, devolver el archivo a su versión congelada (docs/01, notas comunes, 9).")
    return validar(json.loads(path.read_text(encoding="utf-8")))


def _hora(hhmm, donde: str) -> int:
    """Minutos desde las 00:00 de una hora «HH:MM» válida (00–23 y 00–59); si no lo es, ValueError."""
    m = _HHMM.fullmatch(hhmm) if isinstance(hhmm, str) else None
    if m is None or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError(f"Horario de IQ: {donde} debe ser una hora «HH:MM» válida (00–23 y 00–59); se encontró "
                         f"{hhmm!r}.")
    return int(m.group(1)) * 60 + int(m.group(2))


def _momento(h: dict, clave: str) -> int:
    """Minutos desde el lunes 00:00 UTC de la apertura o el cierre («dia» entero 0–6, 0 = lunes; «hora» «HH:MM»)."""
    x = h.get(clave)
    d = x.get("dia") if isinstance(x, dict) else None
    if not isinstance(d, int) or isinstance(d, bool) or not 0 <= d <= 6:
        raise ValueError(f"Horario de IQ: «{clave}» debe tener «dia» entero de 0 (lunes) a 6 (domingo) y «hora» "
                         f"«HH:MM»; se encontró {x!r}.")
    return d * 1440 + _hora(x.get("hora"), f"la hora de «{clave}»")


def validar(h: dict) -> dict:
    """Comprueba el horario antes de usarlo (revisión del 2026-12-25; docs/01, notas comunes, 9) y lo devuelve.
    ValueError con mensaje claro si: la zona no es UTC; la apertura o el cierre no tienen «dia» entero 0–6 y «hora»
    «HH:MM» válida; la apertura no va ANTES del cierre en la semana que empieza el lunes 00:00 UTC (no da la vuelta);
    una pausa tiene horas no válidas o empieza y termina a la misma hora (antes se leía como una pausa de 24 h)."""
    if not isinstance(h, dict) or h.get("zona") != "UTC":
        raise ValueError("Horario de IQ: «zona» debe ser «UTC»; el horario se guarda en UTC (Bogotá = UTC−5).")
    abre, cierra = _momento(h, "abre"), _momento(h, "cierra")
    if abre >= cierra:
        raise ValueError(f"Horario de IQ: la apertura ({h['abre']}) debe ir ANTES del cierre ({h['cierra']}) en la "
                         "semana que empieza el lunes 00:00 UTC, que no da la vuelta. Una apertura en domingo UTC "
                         "(antes de las 19:00 del domingo en Bogotá) no se admite: dejaría cero velas abiertas.")
    pausas = h.get("pausas", [])
    if not isinstance(pausas, list):
        raise ValueError(f"Horario de IQ: «pausas» debe ser una lista; se encontró {pausas!r}.")
    for p in pausas:
        if not isinstance(p, dict):
            raise ValueError(f"Horario de IQ: cada pausa es {{«desde»: «HH:MM», «hasta»: «HH:MM»}}; se encontró {p!r}.")
        if _hora(p.get("desde"), "el «desde» de una pausa") == _hora(p.get("hasta"), "el «hasta» de una pausa"):
            raise ValueError(f"Horario de IQ: la pausa {p} empieza y termina a la misma hora (no se sabe si dura 0 o "
                             "24 h); escribir su fin real.")
    return h


def _min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _minutos_semana(t: pd.DatetimeIndex) -> np.ndarray:
    """Minutos desde el lunes 00:00 UTC (con fracción de segundos)."""
    t = pd.DatetimeIndex(t).tz_convert("UTC")
    return (t.dayofweek * 1440 + t.hour * 60 + t.minute + t.second / 60).to_numpy(float)


def abierto_vec(velas, horario: dict | None = None) -> np.ndarray:
    """Para cada vela de decisión, True si el contrato entero (compra → vencimiento) cae en el horario (validado)."""
    h = validar(horario or PRUDENTE)
    velas = pd.DatetimeIndex(velas)
    a = _minutos_semana(velas + COMPRA)
    b = a + (VENCE - COMPRA) / pd.Timedelta(minutes=1)
    abre = h["abre"]["dia"] * 1440 + _min(h["abre"]["hora"])
    cierra = h["cierra"]["dia"] * 1440 + _min(h["cierra"]["hora"])
    ok = (a >= abre) & (b <= cierra)
    for p in h.get("pausas", []):  # pausas diarias en UTC [desde, hasta)
        d0, d1 = _min(p["desde"]), _min(p["hasta"])
        if d1 < d0:  # cruza la medianoche UTC (p. ej. 23:30 → 00:15): termina al día siguiente (2026-12-14)
            d1 += 1440  # desde = hasta ya no llega aquí: `validar` lo rechaza (2026-12-25)
        for dia in range(-1, 8):  # también la del domingo que sigue en el lunes 00:00 y la semana siguiente
            p0, p1 = dia * 1440 + d0, dia * 1440 + d1
            ok &= ~((a < p1) & (b > p0))
    return ok


def abierto(vela, horario: dict | None = None) -> bool:
    return bool(abierto_vec(pd.DatetimeIndex([pd.Timestamp(vela)]), horario)[0])
