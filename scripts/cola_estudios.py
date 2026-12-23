"""Ejecuta las órdenes pendientes de config/cola_estudios.txt (solo «tbot research studyNN», «studyNNconf» o
«studyNN --mirada enero|abril|julio») y las marca como hechas.

Uso en GitHub (.github/workflows/cola_estudios.yml):
- `python scripts/cola_estudios.py --anotar ARCHIVO`: ejecuta la cola y además apunta en ARCHIVO, orden por orden y en
  cuanto termina cada una, la línea que pasa a [hechas];
- `python scripts/cola_estudios.py --marcar ARCHIVO`: no ejecuta nada; aplica esas líneas a la cola tal como esté (quita
  de [pendientes] la orden de cada línea y añade la línea a [hechas], sin repetir las que ya estén). Lo usa
  scripts/guardar_cola.py para rehacer el commit sobre la última versión de la rama si otro commit tocó la cola
  mientras tanto (revisión del 2026-12-06, docs/04 ítems 64 y 65);
- `python3 scripts/cola_estudios.py --contar`: no ejecuta nada; escribe cuántas órdenes hay en [pendientes], contadas
  igual que al ejecutarlas (antes el flujo las contaba con grep y se saltaba las que empiezan por «[», que así
  esperaban para siempre sin quedar IGNORADAS; revisión final del 2026-12-08).

En GitHub el paso lo lanza con `exec`: así, si GitHub corta el paso (cancelación o tiempo agotado), la señal le llega a
este programa y no solo al bash del paso, y la orden en curso se detiene (`_detener`) en vez de seguir sola mientras
«Guardar» sube (revisión final del 2026-12-08).

Órdenes admitidas: «tbot research studyNN», «tbot research studyNNconf» y «tbot research studyNN --mirada enero|abril|
julio» (evaluadores con varias miradas: 56, 60, 64, 70, 71 y 72). Cualquier otra línea se anota IGNORADA.

Códigos de salida de las órdenes:
- 0 = cumplida: pasa a [hechas] como «ok»;
- 3 = todavía sin evaluar (muestra incompleta, días sin registrar o, en las miradas, la mirada previa que falta): la
  orden SIGUE en [pendientes] y se repite en la próxima corrida; no se anota nada en [hechas];
- otro, o más de `--max-min` minutos = FALLÓ: pasa a [hechas] con el motivo (la última línea que escribió la orden).

Una orden IGNORADA o FALLÓ hace que este programa termine con 1 (paso en rojo en GitHub) y escribe un «::error::»: antes
salía en verde y la orden desaparecía de [pendientes] sin que nadie lo viera (revisión del 2026-12-08, docs/04 ítem 66).
"""

import argparse
import os
import re
import signal
import subprocess
import sys
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

COLA = Path("config/cola_estudios.txt")
# «studyNNconf»: confirmación cuyo «studyNN» ya existía; una «a» tras el número es una sola hipótesis (study16aconf = H16a,
# nota del 2026-12-23 en docs/01); «--mirada …»: evaluadores con varias miradas, que salen con 0
# (hecha), 3 (días que faltan o mirada previa: se repite) o 1 (fecha o «ya se evaluó»: FALLÓ con el motivo).
ORDEN = re.compile(r"^tbot research study\d{1,3}a?(conf)?( --mirada (enero|abril|julio))?$")
NADA_EVALUADO = 3
SEP = "  # "  # separa la orden de su estado en [hechas]
MAX_MIN = 240  # tiempo máximo de UNA orden; el paso de GitHub tiene 320 min (una orden colgada no frena a las demás)


def leer(cola: Path) -> tuple[list[str], list[str], list[str]]:
    """(cabecera hasta [pendientes] incluido, órdenes pendientes, líneas de [hechas])."""
    text = cola.read_text(encoding="utf-8").splitlines()
    i_pend, i_done = text.index("[pendientes]"), text.index("[hechas]")
    pending = [ln.strip() for ln in text[i_pend + 1:i_done] if ln.strip() and not ln.startswith("#")]
    return text[:i_pend + 1], pending, text[i_done + 1:]


def escribir(cola: Path, cabecera: list[str], pending: list[str], done_lines: list[str]) -> None:
    cola.write_text("\n".join(cabecera + pending + ["[hechas]"] + done_lines) + "\n", encoding="utf-8")


def orden_de(linea: str, pending: list[str]) -> str | None:
    """La entrada de [pendientes] de la que salió una línea de [hechas] («entrada  # estado …»): la que es EXACTAMENTE
    lo que va antes del último separador (ningún estado contiene el separador). Así sale también una orden escrita con
    nota («tbot research study62  # desde el 13»), que se anota IGNORADA, sin llevarse por delante una «tbot research
    study62» corregida que haya llegado mientras tanto (revisión del 2026-12-08)."""
    orden = linea.rsplit(SEP, 1)[0]
    return orden if orden in pending else None


def marcar(hechas: Path, cola: Path | None = None) -> int:
    """Aplica a la cola las líneas de `hechas`: cada línea quita UNA copia de su orden de [pendientes] y se añade a
    [hechas]. Idempotente: las líneas que ya están en [hechas] (tantas veces como en `hechas`; p. ej., un intento
    anterior sí llegó a la rama) no se repiten ni quitan otra copia. Si no cambia nada, no reescribe el archivo."""
    cola = cola or COLA
    lineas = [ln for ln in hechas.read_text(encoding="utf-8").splitlines() if ln.strip()] if hechas.exists() else []
    cabecera, pending, done_lines = leer(cola)
    ya = Counter(done_lines)
    cambio = False
    for ln in lineas:
        if ya[ln] > 0:
            ya[ln] -= 1
            continue
        p = orden_de(ln, pending)
        if p is not None:
            pending.remove(p)  # la primera copia
        done_lines.append(ln)
        cambio = True
    if cambio:
        escribir(cola, cabecera, pending, done_lines)
    return 0


def _detener(p: subprocess.Popen) -> None:
    """Detiene la orden y todo lo que haya lanzado (su grupo de procesos): primero con SIGTERM y luego con SIGKILL."""
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(p.pid, signal.SIGKILL)  # lo que quede del grupo
    except ProcessLookupError:
        pass
    p.wait()


def ejecutar(cmd: str, max_s: float) -> tuple[int | None, str]:
    """Corre una orden mostrando su salida. Devuelve (código, o None si pasó de `max_s` segundos; última línea no vacía
    que escribió). Corre en su propio grupo de procesos para poder detenerla entera si se cuelga o si cortan la cola."""
    p = subprocess.Popen(cmd.split(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", start_new_session=True, env={**os.environ, "PYTHONUNBUFFERED": "1"})
    ultima = [""]

    def leer_salida() -> None:
        for ln in p.stdout:
            sys.stdout.write(ln)
            sys.stdout.flush()
            if ln.strip():
                ultima[0] = ln.strip()

    hilo = threading.Thread(target=leer_salida, daemon=True)
    hilo.start()
    try:
        code = p.wait(timeout=max_s)
    except subprocess.TimeoutExpired:
        _detener(p)
        code = None
    except BaseException:  # p. ej., GitHub corta el paso (SIGINT o SIGTERM, ver `_cortar`): no dejar la orden sola
        _detener(p)
        raise
    hilo.join(timeout=10)
    return code, ultima[0]


def _cortar(signum: int, frame) -> None:
    """SIGTERM hace lo mismo que SIGINT: detener la orden en curso y todo lo que lanzó antes de salir. GitHub corta un
    paso con SIGINT y, 7,5 s después, SIGTERM; si el SIGINT no llegara, el SIGTERM mataba a Python sin limpiar y la
    orden seguía sola (revisión del 2026-12-09)."""
    raise KeyboardInterrupt(f"señal {signal.Signals(signum).name}")


def _motivo(texto: str) -> str:
    """La última línea de una orden, apta para [hechas]: una sola línea, sin el separador y como mucho 200 caracteres."""
    t = " ".join(texto.split()).replace(" #", " ").strip()
    return t[:200]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--anotar", type=Path, default=None, help="apuntar aquí cada línea que pasa a [hechas]")
    ap.add_argument("--marcar", type=Path, default=None, help="solo aplicar estas líneas a la cola (no ejecuta nada)")
    ap.add_argument("--max-min", type=float, default=MAX_MIN, help="tiempo máximo de cada orden, en minutos")
    ap.add_argument("--contar", action="store_true", help="solo escribir cuántas órdenes hay en [pendientes]")
    a = ap.parse_args(argv)
    if a.contar:
        print(len(leer(COLA)[1]))
        return 0
    if a.marcar is not None:
        return marcar(a.marcar)
    anterior = signal.signal(signal.SIGTERM, _cortar)  # solo al ejecutar órdenes (no con --contar ni --marcar)
    try:
        return _correr(a)
    finally:
        signal.signal(signal.SIGTERM, anterior)


def _correr(a: argparse.Namespace) -> int:
    """Ejecuta las órdenes de [pendientes] una a una y reescribe la cola (lo llama `main`)."""
    cabecera, pending, done_lines = leer(COLA)
    fallos = 0
    siguen: list[str] = []
    for cmd in pending:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        if not ORDEN.match(cmd):
            linea = (f"{cmd}{SEP}IGNORADA {stamp}: no tiene la forma «tbot research studyNN», «studyNNconf» o "
                     "«studyNN --mirada enero|abril|julio»")
            print(f"::error::Cola de estudios: orden IGNORADA por estar mal escrita: «{cmd}». Pasa a [hechas]; "
                  "corregirla y volver a ponerla en [pendientes].", flush=True)
            fallos += 1
        else:
            print(f"== {cmd}", flush=True)
            code, ultima = ejecutar(cmd, a.max_min * 60)
            if code == NADA_EVALUADO:
                print(f"== {cmd}: todavía sin evaluar (código 3: muestra incompleta o días sin registrar). Sigue en "
                      "[pendientes] y se repite en la próxima corrida.", flush=True)
                siguen.append(cmd)
                continue
            if code == 0:
                estado = f"ok {stamp}"
            else:
                causa = f"tiempo agotado, {a.max_min:g} min" if code is None else f"código {code}"
                motivo = _motivo(ultima)
                estado = f"FALLÓ ({causa}) {stamp}" + (f": {motivo}" if motivo else "")
                print(f"::error::Cola de estudios: «{cmd}» FALLÓ ({causa}): {motivo or 'sin mensaje'}. Pasa a "
                      "[hechas]; revisar el motivo y, si hace falta, volver a ponerla en [pendientes].", flush=True)
                fallos += 1
            linea = f"{cmd}{SEP}{estado}"
        done_lines.append(linea)
        if a.anotar is not None:  # en cuanto termina cada orden: si algo falla después, lo hecho queda apuntado
            with a.anotar.open("a", encoding="utf-8") as f:
                f.write(linea + "\n")
    escribir(COLA, cabecera, siguen, done_lines)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
