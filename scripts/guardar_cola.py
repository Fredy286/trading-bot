"""Guarda en la rama lo que produjo la cola de estudios: los archivos nuevos, cambiados o borrados de results/ (sin
*.parquet) y la cola (config/cola_estudios.txt). Uso en GitHub (.github/workflows/cola_estudios.yml):

    python3 scripts/guardar_cola.py RAMA ARCHIVO_HECHAS --paquete "$RUNNER_TEMP/cola_resultados.tgz"

Por qué existe (revisiones del 2026-12-05/06, docs/04 ítems 64 y 65): antes se hacía «git pull --rebase && git push» y el
paso terminaba en verde aunque no subiera nada; un choque de rebase podía perder sin aviso la marca de «evaluación única»
(p. ej. results/estudio62/resultado.json), la orden seguía pendiente y la siguiente corrida evaluaba otra vez.

Qué hace:
1. Guarda en memoria (y en el paquete, si se pide) lo que esta corrida cambió en results/. Los nombres pueden tener
   cualquier carácter (se leen separados por NUL) y no se detectan renombres (un archivo borrado y otro nuevo).
2. En cada intento toma la última versión de la rama (fetch + reset --hard) y comprueba que nadie haya cambiado los
   MISMOS archivos desde que empezó esta corrida (el HEAD de la copia al empezar). Si alguien lo hizo con otro
   contenido, esta sería una SEGUNDA evaluación: no la pisa y falla (código 1).
3. Pone encima lo de esta corrida, vuelve a aplicar las órdenes hechas a la cola tal como esté en la rama
   (`cola_estudios.marcar`) y sube. No hay rebase, así que no hay choques, y no se pisa lo que otros subieron.
4. Si tras N intentos no pudo subir, FALLA (código 1) con «::error::». Lo evaluado queda en el paquete; el flujo lo
   guarda como artefacto y desactiva la cola hasta que alguien revise.

Se carga entero al empezar (también `cola_estudios`): los «git reset» de abajo no lo afectan.
"""

from __future__ import annotations

import argparse
import io
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cola_estudios  # noqa: E402  (se importa ahora, antes de cualquier «git reset»)

RESULTADOS = "results"
EXCLUIR = ":(exclude,glob)**/*.parquet"  # los parquet no se versionan (pesados). Con «glob»: sin él, git (2.53)
# se salta ENTERA una carpeta nueva que tenga un parquet, y sus .json no se guardaban (revisión del 2026-12-06)
AVISO = ("Lo evaluado está en el paquete (artefacto) y en el registro de esta ejecución. NO volver a lanzar la orden "
         "sin revisar: es una evaluación única.")


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, check=check)


def error(msg: str) -> None:
    print(f"::error::{msg}", file=sys.stderr, flush=True)


def _rutas(salida: bytes) -> list[str]:
    return [os.fsdecode(x) for x in salida.split(b"\0") if x]


def _pathspec_resultados() -> list[str]:
    return [f"{RESULTADOS}/", EXCLUIR] if Path(RESULTADOS).is_dir() else []


def inventario() -> dict[str, bytes | None]:
    """Lo que esta corrida cambió en results/ (sin *.parquet): ruta → contenido, o None si lo borró."""
    spec = _pathspec_resultados()
    if not spec:
        return {}
    git("add", "-A", "--", *spec)
    partes = git("diff", "--cached", "-z", "--no-renames", "--name-status", "--", f"{RESULTADOS}/").stdout.split(b"\0")
    cambios: dict[str, bytes | None] = {}
    for estado, ruta in zip(partes[0::2], partes[1::2]):
        if ruta:
            r = os.fsdecode(ruta)
            cambios[r] = None if estado.startswith(b"D") else Path(r).read_bytes()
    return cambios


def escribir_paquete(cambios: dict[str, bytes | None], destino: Path, hechas: Path) -> None:
    """Copia de lo evaluado (para el artefacto): archivos de results/, lista de borrados y órdenes hechas."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destino, "w:gz") as tar:
        def poner(nombre: str, datos: bytes) -> None:
            info = tarfile.TarInfo(nombre)
            info.size, info.mtime = len(datos), int(time.time())
            tar.addfile(info, io.BytesIO(datos))

        for ruta, datos in cambios.items():
            if datos is not None:
                poner(ruta, datos)
        borrados = [r for r, d in cambios.items() if d is None]
        if borrados:
            poner("BORRADOS.txt", os.fsencode("\n".join(borrados) + "\n"))
        if hechas.exists():
            poner("cola_hechas.txt", hechas.read_bytes())


def conflictos(cambios: dict[str, bytes | None], base: str) -> list[str]:
    """Archivos de esta corrida que otro commit cambió en la rama desde `base` y que no quedaron iguales a los nuestros
    (si quedaron iguales, p. ej. porque un intento anterior sí llegó a subir, no es conflicto)."""
    if not cambios:
        return []
    tocados = set(_rutas(git("diff", "-z", "--no-renames", "--name-only", base, "FETCH_HEAD", "--",
                             f"{RESULTADOS}/").stdout))
    malos = []
    for ruta, nuestro in cambios.items():
        if ruta in tocados:
            r = git("cat-file", "blob", f"FETCH_HEAD:{ruta}", check=False)
            if (r.stdout if r.returncode == 0 else None) != nuestro:
                malos.append(ruta)
    return malos


def aplicar(cambios: dict[str, bytes | None]) -> None:
    for ruta, datos in cambios.items():
        p = Path(ruta)
        if datos is None:
            if p.is_file() or p.is_symlink():
                p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(datos)


def guardar(rama: str, hechas: Path, paquete: Path | None = None, intentos: int = 6, espera: float = 5.0,
            log=print) -> int:
    hechas = Path(hechas)
    lineas = [ln for ln in hechas.read_text(encoding="utf-8").splitlines() if ln.strip()] if hechas.exists() else []
    base = git("rev-parse", "HEAD").stdout.decode().strip()
    cambios = inventario()
    if not cambios and not lineas:
        log("Nada que guardar.")
        return 0
    if paquete is not None:
        escribir_paquete(cambios, Path(paquete), hechas)
    nuevos = sum(d is not None for d in cambios.values())
    log(f"Resultados: {nuevos} archivos nuevos o cambiados y {len(cambios) - nuevos} borrados; órdenes hechas: "
        f"{len(lineas)}.")
    for i in range(1, intentos + 1):
        try:
            if git("fetch", "--quiet", "origin", rama, check=False).returncode == 0:
                git("reset", "--quiet", "--hard", "FETCH_HEAD")
                malos = conflictos(cambios, base)
                if malos:
                    error(f"Otro proceso ya cambió en {rama} {len(malos)} archivo(s) de esta corrida "
                          f"({', '.join(malos[:5])}): sería una SEGUNDA evaluación y no se pisa. {AVISO}")
                    return 1
                aplicar(cambios)
                cola_estudios.marcar(hechas, cola_estudios.COLA)
                git("add", "-A", "--", *_pathspec_resultados(), str(cola_estudios.COLA))
                if git("diff", "--cached", "--quiet", check=False).returncode == 0:
                    log("La rama ya tiene todo (nada nuevo que subir).")
                    return 0
                git("commit", "--quiet", "-m", f"Cola de estudios: resultados {time.strftime('%Y-%m-%d', time.gmtime())}"
                                               " [skip ci]")
                if git("push", "--quiet", "origin", f"HEAD:{rama}", check=False).returncode == 0:
                    log(f"Guardado en {rama} (intento {i}).")
                    return 0
        except (subprocess.CalledProcessError, OSError, ValueError) as e:
            detalle = (e.stderr.decode(errors="replace").strip() if isinstance(e, subprocess.CalledProcessError)
                       and e.stderr else str(e))
            error(f"El guardado falló: {' '.join(detalle.split())}. {AVISO}")
            return 1
        if i < intentos:
            log(f"Intento {i} sin éxito; se reintenta sobre la última versión de la rama.")
            time.sleep(i * espera)
    error(f"No se pudo guardar el resultado de la cola en {rama} tras {intentos} intentos. {AVISO}")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Guarda en la rama lo que produjo la cola de estudios.")
    ap.add_argument("rama")
    ap.add_argument("hechas", type=Path, help="archivo con las líneas que pasan a [hechas] (cola_estudios.py --anotar)")
    ap.add_argument("--paquete", type=Path, default=None, help="copia .tgz de lo evaluado (para el artefacto)")
    ap.add_argument("--intentos", type=int, default=6)
    ap.add_argument("--espera", type=float, default=5.0, help="segundos × número de intento entre intentos")
    a = ap.parse_args(argv)
    try:
        return guardar(a.rama, a.hechas, a.paquete, max(1, a.intentos), a.espera)
    except Exception as e:  # cualquier otro fallo (p. ej., al leer la copia o escribir el paquete) también a la vista
        error(f"El guardado falló antes de subir ({type(e).__name__}: {' '.join(str(e).split())}). {AVISO}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
