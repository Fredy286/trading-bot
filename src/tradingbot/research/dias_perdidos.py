"""Días del registro diario que faltan y días declarados «perdidos» (nunca llegarán).

Regla (nota de procedimiento del 2026-12-08 en docs/01, escrita antes de abrir el registro): si el archivo de un día
del registro (`results/registro/<carpeta>/AAAA-MM-DD.jsonl`) sigue sin existir 14 días después de terminado ese día, el
registro diario lo declara PERDIDO con una línea «AAAA-MM-DD  # …; declarado el AAAA-MM-DD por el registro diario» en
el archivo `perdidos.txt` de esa misma carpeta (`declarar`, `tbot registro faltantes --declarar`). Es MECÁNICO: no
mira la causa ni ningún resultado, solo si el archivo existe, y nadie escribe ese archivo a mano (así, después del
2027-01-19, cuando los aciertos ya se pueden mirar, ninguna decisión humana puede mover el final de una muestra). Un día
perdido cuenta como registrado y sin señales: ya no bloquea la evaluación única ni la ampliación de la muestra, el
informe del evaluador lo lista, el registro diario ya no lo registra aunque sus datos aparezcan después
(`live/registro.run_day`) y, si aun así aparece su archivo (p. ej., escrito por una copia vieja del repositorio que no
veía la línea de perdidos.txt), los evaluadores no lo leen (`archivos`; revisión final del 2026-12-08).

Solo se leen NOMBRES de archivo (y `perdidos.txt`): nada de aquí abre señales ni resultados del registro sellado.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ARCHIVO = "perdidos.txt"
PLAZO_DIAS = 14  # antes de esto no se declara perdido
ATRASO_AVISO = 3  # con más días de atraso, el aviso lleva «::error::» (se ve en GitHub)
INICIO_REGISTRO = "2026-10-26"
_DIA = re.compile(r"^(\d{4}-\d{2}-\d{2})(\s|$)")


def perdidos(registro: Path) -> list[str]:
    """Días declarados perdidos en `registro/perdidos.txt` (ordenados; vacío si no existe el archivo)."""
    f = Path(registro) / ARCHIVO
    if not f.exists():
        return []
    dias = set()
    for ln in f.read_text(encoding="utf-8").splitlines():
        m = _DIA.match(ln.strip())
        if m:
            pd.Timestamp(m.group(1))  # fecha válida o error a la vista
            dias.add(m.group(1))
    return sorted(dias)


def _leer_perdidos(carpeta: Path) -> tuple[list[str], str | None]:
    """(días perdidos, None), o ([], motivo) si `perdidos.txt` tiene una fecha imposible: esa carpeta queda a la vista
    y las demás siguen (revisión final del 2026-12-08)."""
    try:
        return perdidos(carpeta), None
    except ValueError as exc:
        return [], f"{Path(carpeta) / ARCHIVO} tiene una línea inválida ({' '.join(str(exc).split())})"


def archivos(registro: Path) -> list[Path]:
    """Archivos AAAA-MM-DD.jsonl de `registro`, ordenados, SIN los de los días declarados perdidos. Todos los
    evaluadores leen el registro con esta función: un día perdido cuenta como registrado y sin señales aunque su archivo
    aparezca después, así la muestra no depende de si llegó (revisión final del 2026-12-08)."""
    fuera = set(perdidos(registro))
    return [f for f in sorted(Path(registro).glob("*.jsonl")) if f.stem not in fuera]


def perdidos_en(registro: Path, desde: pd.Timestamp, hasta: pd.Timestamp) -> list[str]:
    """Días perdidos de `registro` dentro de [desde, hasta): el informe de cada evaluador lista solo los de su muestra
    (revisión del 2026-12-08)."""
    a, b = f"{pd.Timestamp(desde):%Y-%m-%d}", f"{pd.Timestamp(hasta):%Y-%m-%d}"
    return [d for d in perdidos(registro) if a <= d < b]


def presentes(registro: Path) -> set[str]:
    """Días que cuentan como registrados: con archivo AAAA-MM-DD.jsonl o declarados perdidos."""
    return {f.stem for f in Path(registro).glob("*.jsonl")} | set(perdidos(registro))


def atraso(dia: str, hoy: pd.Timestamp) -> int:
    """Días enteros desde que terminó `dia` (0 si terminó hoy a las 00:00 UTC o aún no termina)."""
    fin = pd.Timestamp(dia, tz="UTC") + pd.Timedelta(days=1)
    return max(0, int((pd.Timestamp(hoy).tz_convert("UTC").normalize() - fin).days))


def aviso_faltantes(estudio: str, falta: list[str], hoy: pd.Timestamp) -> str:
    """Mensaje para días sin registrar: nombra el más viejo y su atraso. Con más de ATRASO_AVISO días lleva
    «::error::» (en GitHub sale como error, no se pierde entre el texto) y recuerda la regla de días perdidos."""
    viejo = min(falta)
    a = atraso(viejo, hoy)
    lista = ", ".join(sorted(falta)[:6]) + ("…" if len(falta) > 6 else "")
    msg = (f"{estudio}: faltan {len(falta)} días en el registro ({lista}); el más viejo, {viejo}, lleva {a} días de "
           "atraso. No se evaluó: se repite cuando el registro diario los complete.")
    if a > ATRASO_AVISO:
        msg = ("::error::" + msg + f" Si la fuente nunca lo publica, a los {PLAZO_DIAS} días se declara perdido en "
               f"{ARCHIVO} de esa carpeta (docs/10, «días perdidos»).")
    return msg


CABECERA = ("# Días del registro que nunca llegaron: sin archivo 14 días después de terminar (regla mecánica, docs/10,\n"
            "# «días perdidos»). Los anota solo el registro diario (`tbot registro faltantes --declarar`); no editar a mano.\n")


def declarar(raiz: Path = Path("results/registro"), hoy: pd.Timestamp | None = None, log=print) -> list[str]:
    """Aplica la regla sin juicio humano: en cada carpeta del registro, cada día sin archivo (desde su primer archivo y
    no antes del INICIO_REGISTRO) que terminó hace PLAZO_DIAS días o más se anota en su `perdidos.txt`. Solo mira
    nombres de archivo. Devuelve los «carpeta/día» declarados en esta llamada (vacío si no había ninguno). Una carpeta
    cuyo `perdidos.txt` tiene una fecha imposible no declara nada (sale un «::error::» y `faltantes` da el código 2),
    pero las demás siguen (antes se detenía todo en esa carpeta; revisión final del 2026-12-08)."""
    hoy = pd.Timestamp(hoy or pd.Timestamp.now(tz="UTC")).tz_convert("UTC")
    raiz = Path(raiz)
    if not raiz.is_dir():
        return []
    nuevos = []
    for carpeta in sorted(p for p in raiz.iterdir() if p.is_dir()):
        tiene = {f.stem for f in carpeta.glob("*.jsonl")}
        if not tiene:
            continue
        anotados, err = _leer_perdidos(carpeta)
        if err:
            log(f"::error::{err}: en {carpeta.name} no se declara nada hasta repararlo (las demás carpetas siguen).")
            continue
        ya = set(anotados)
        desde = pd.Timestamp(max(min(tiene), INICIO_REGISTRO), tz="UTC")
        vencidos = [f"{d:%Y-%m-%d}" for d in pd.date_range(desde, hoy.normalize(), freq="D", inclusive="left")
                    if f"{d:%Y-%m-%d}" not in tiene and f"{d:%Y-%m-%d}" not in ya
                    and atraso(f"{d:%Y-%m-%d}", hoy) >= PLAZO_DIAS]
        if not vencidos:
            continue
        f = carpeta / ARCHIVO
        previo = f.read_text(encoding="utf-8") if f.exists() else CABECERA
        if previo and not previo.endswith("\n"):
            previo += "\n"
        lineas = [f"{d}  # sin archivo {PLAZO_DIAS} días después de terminar; declarado el {hoy:%Y-%m-%d} por el "
                  "registro diario (regla mecánica)" for d in vencidos]
        f.write_text(previo + "\n".join(lineas) + "\n", encoding="utf-8")
        nuevos += [f"{carpeta.name}/{d}" for d in vencidos]
    return nuevos


def faltantes(raiz: Path = Path("results/registro"), hoy: pd.Timestamp | None = None) -> tuple[str, int]:
    """Informe de días sin archivo en cada carpeta del registro, del 2026-10-26 a anteayer (ayer puede seguir en
    camino). Código 0 = normal; 1 = algún día con más de ATRASO_AVISO días de atraso (aviso); 2 = error: no existe la
    carpeta o algún `perdidos.txt` tiene una fecha imposible (esa carpeta no declara nada). El 2 manda sobre el 1."""
    hoy = hoy or pd.Timestamp.now(tz="UTC")
    raiz = Path(raiz)
    if not raiz.is_dir():
        return f"No existe {raiz} (¿se corrió fuera de la carpeta del proyecto?).", 2
    hasta = pd.Timestamp(hoy).tz_convert("UTC").normalize() - pd.Timedelta(days=1)  # exclusivo: hasta anteayer
    dias = [f"{d:%Y-%m-%d}" for d in pd.date_range(pd.Timestamp(INICIO_REGISTRO, tz="UTC"), hasta, freq="D",
                                                    inclusive="left")]
    lineas, codigo = [f"Registro diario: días sin archivo del {INICIO_REGISTRO} al {dias[-1] if dias else '—'} "
                      "(solo nombres de archivo; nunca resultados)."], 0
    for carpeta in sorted(p for p in raiz.iterdir() if p.is_dir()):
        tiene = {f.stem for f in carpeta.glob("*.jsonl")}
        if not tiene:
            continue
        primero = min(tiene)
        perd, err = _leer_perdidos(carpeta)
        falta = [d for d in dias if d >= primero and d not in tiene and d not in perd]
        texto = f"  {carpeta.name}: {len(tiene)} días con archivo"
        if perd:
            texto += f", {len(perd)} declarados perdidos ({', '.join(perd)})"
        if falta:
            viejo = min(falta)
            a = atraso(viejo, hoy)
            texto += f"; FALTAN {len(falta)} ({', '.join(falta[:6])}{'…' if len(falta) > 6 else ''}), el más viejo con {a} días de atraso"
            if a > ATRASO_AVISO:
                codigo = max(codigo, 1)
                texto += " — ALERTA"
                if a >= PLAZO_DIAS:
                    texto += f" (ya pasó el plazo de {PLAZO_DIAS} días: ver «días perdidos» en docs/10)"
        if err:
            codigo = 2
            texto += f" — ERROR: {err}; esta carpeta no declara días perdidos hasta repararlo"
        lineas.append(texto)
    return "\n".join(lineas), codigo
