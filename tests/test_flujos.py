"""Pasos de los flujos de GitHub probados TAL CUAL, con bash y programas falsos (sin GitHub; revisión final del
2026-12-08, docs/04 ítem 66):

- cola_estudios.yml: el paso que cuenta las órdenes usa el mismo código que las ejecuta; «Ejecutar» y «Guardar» se
  lanzan con `exec`, así que, cuando GitHub corta el paso (manda SIGINT solo al proceso del paso, y SIGTERM 7,5 s
  después), la orden en curso se detiene en vez de seguir sola mientras «Guardar» sube; el artefacto se sube también
  si «Guardar» quedó cancelado.
- registro_diario.yml: el paso de los días perdidos distingue el atraso (código 1, aviso) del fallo (otro código,
  error y corrida en rojo al final), y el checkout toma la punta de la rama.
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).parents[1]
FLUJOS = RAIZ / ".github" / "workflows"


def _paso(flujo: str, id_: str) -> str:
    """El guion («run») del paso con ese «id», tal cual está en el flujo (sin yaml, que no es dependencia)."""
    lineas = (FLUJOS / flujo).read_text(encoding="utf-8").splitlines()
    i = lineas.index(f"        id: {id_}")
    j = next(k for k in range(i, len(lineas)) if lineas[k].lstrip().startswith("run:"))
    resto = lineas[j].split("run:", 1)[1].strip()
    if resto != "|":
        return resto + "\n"
    cuerpo = []
    for ln in lineas[j + 1:]:
        if ln.strip() and not ln.startswith(" " * 10):
            break
        cuerpo.append(ln[10:])
    return "\n".join(cuerpo).rstrip() + "\n"


def _bin(tmp_path: Path) -> Path:
    """Carpeta para programas falsos, con «python» y «python3» apuntando al intérprete de las pruebas."""
    b = tmp_path / "bin"
    b.mkdir(exist_ok=True)
    for n in ("python", "python3"):
        if not (b / n).exists():
            (b / n).symlink_to(sys.executable)
    return b


def _entorno(b: Path, **extra) -> dict:
    return {**os.environ, "PATH": f"{b}{os.pathsep}{os.environ['PATH']}", **extra}


def _copia_de_la_cola(tmp_path: Path, pendientes: str) -> Path:
    c = tmp_path / "copia"
    (c / "config").mkdir(parents=True)
    (c / "scripts").mkdir()
    shutil.copy(RAIZ / "scripts" / "cola_estudios.py", c / "scripts")
    (c / "config" / "cola_estudios.txt").write_text(f"# cabecera\n[pendientes]\n{pendientes}[hechas]\nvieja  # ok\n",
                                                   encoding="utf-8")
    return c


def _muerto(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:  # ya terminó y espera a que lo recojan (zombi)
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z"
    except OSError:
        return True


# --- cola_estudios.yml -----------------------------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("bash"), reason="hace falta bash")
@pytest.mark.parametrize("pendientes, n", [("", "0"), ("# nota\n\n", "0"), ("[tbot research study62]\n", "1"),
                                           ("tbot research study62\n[x] y\n", "2")])
def test_el_paso_que_cuenta_las_ordenes_cuenta_como_la_cola(tmp_path, pendientes, n):
    copia = _copia_de_la_cola(tmp_path, pendientes)
    salida = tmp_path / "github_output"
    salida.write_text("", encoding="utf-8")
    guion = tmp_path / "paso.sh"
    guion.write_text(_paso("cola_estudios.yml", "hay"), encoding="utf-8")
    r = subprocess.run(["bash", "-e", str(guion)], cwd=copia, capture_output=True, text=True,
                       env=_entorno(_bin(tmp_path), GITHUB_OUTPUT=str(salida)))
    assert r.returncode == 0, r.stderr
    assert salida.read_text(encoding="utf-8") == f"n={n}\n"


def test_ejecutar_y_guardar_se_lanzan_con_exec_y_el_artefacto_cubre_la_cancelacion():
    assert _paso("cola_estudios.yml", "ejecutar").startswith("exec python scripts/cola_estudios.py --anotar ")
    guardar = [ln for ln in _paso("cola_estudios.yml", "guardar").splitlines()
               if ln.strip() and not ln.lstrip().startswith("#")]
    ultima = next(k for k, ln in enumerate(guardar) if "guardar_cola.py" in ln)
    assert guardar[ultima].startswith("exec python3 scripts/guardar_cola.py ") and ultima >= len(guardar) - 2
    texto = (FLUJOS / "cola_estudios.yml").read_text(encoding="utf-8")
    assert ("if: always() && (steps.guardar.outcome == 'failure' || steps.guardar.outcome == 'cancelled')\n"
            "        name: Conservar lo evaluado (artefacto)") in texto


@pytest.mark.skipif(not shutil.which("bash") or not hasattr(os, "killpg"), reason="hace falta bash y grupos de procesos")
@pytest.mark.parametrize("senal", [signal.SIGINT, signal.SIGTERM], ids=["SIGINT", "SIGTERM"])
def test_cortar_el_paso_como_github_detiene_la_orden_en_curso(tmp_path, senal):
    """GitHub corta un paso mandando SIGINT SOLO al proceso del paso (y SIGTERM 7,5 s después). Sin `exec` ese proceso
    era bash, que lo ignoraba mientras esperaba a cola_estudios.py: la orden seguía sola mientras «Guardar» subía. Con
    `exec`, el proceso del paso es cola_estudios.py: detiene la orden y todo lo que lanzó, y no anota nada (la orden
    cortada sigue en [pendientes] y se repite). Con SIGTERM solo (por si el SIGINT no llegara) hace lo mismo; antes,
    SIGTERM mataba a Python sin limpiar (revisión del 2026-12-09)."""
    copia = _copia_de_la_cola(tmp_path, "tbot research study10\ntbot research study11\n")
    b = _bin(tmp_path)
    pid_orden, pid_nieto = tmp_path / "orden.pid", tmp_path / "nieto.pid"
    (b / "tbot").write_text(
        f"#!{sys.executable}\nimport os, subprocess, sys, time\n"
        "h = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        f"open({str(pid_nieto)!r}, 'w').write(str(h.pid))\n"
        f"open({str(pid_orden)!r}, 'w').write(str(os.getpid()))\n"
        "print('calculando', flush=True)\ntime.sleep(120)\n", encoding="utf-8")
    (b / "tbot").chmod(0o755)
    guion = tmp_path / "paso.sh"
    guion.write_text(_paso("cola_estudios.yml", "ejecutar"), encoding="utf-8")
    # Como el runner: el proceso del paso empieza con SIGINT por defecto (aunque pytest corra en segundo plano). En su
    # propia sesión, para poder limpiarlo entero si la prueba falla (sin exec, cola_estudios.py seguiría vivo).
    paso = subprocess.Popen(["bash", "-e", str(guion)], cwd=copia, env=_entorno(b, RUNNER_TEMP=str(tmp_path)),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    vivos = []
    try:
        for _ in range(300):
            if pid_orden.exists() and pid_orden.read_text():
                break
            time.sleep(0.05)
        vivos = [int(pid_orden.read_text()), int(pid_nieto.read_text())]
        os.kill(paso.pid, senal)
        salida, _ = paso.communicate(timeout=20)  # con exec, el paso termina en segundos (sin exec, no termina)
        for _ in range(100):
            if all(_muerto(p) for p in vivos):
                break
            time.sleep(0.1)
        assert all(_muerto(p) for p in vivos), salida  # la orden y lo que lanzó no siguen solas
        assert "KeyboardInterrupt" in salida and "study11" not in salida  # no sigue con la siguiente orden
        assert senal != signal.SIGTERM or "señal SIGTERM" in salida
        assert not (tmp_path / "cola_hechas.txt").exists()  # nada anotado: se repite en la próxima corrida
    finally:
        try:  # primero el paso y lo que lanzó en su grupo (así no empieza otra orden), luego la orden y su hijo
            os.killpg(paso.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if paso.poll() is None:
            paso.wait()
        for p in vivos:
            try:
                os.kill(p, signal.SIGKILL)
            except ProcessLookupError:
                pass


# --- registro_diario.yml ---------------------------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("bash"), reason="hace falta bash")
@pytest.mark.parametrize("codigo, aviso, fallo", [(0, None, False), (1, "::warning::", False), (2, "::error::", True),
                                                  (7, "::error::", True)])
def test_el_paso_de_dias_perdidos_distingue_el_atraso_del_fallo(tmp_path, codigo, aviso, fallo):
    """1 = algún día con más de 3 días de atraso: aviso. Otro código: error y `fallo=1` (el último paso pone la corrida
    en rojo después de guardar). En ningún caso corta el paso: «Guardar» sube el registro de hoy igual."""
    b = _bin(tmp_path)
    (b / "tbot").write_text(f"#!/bin/sh\necho 'salida de tbot'\nexit {codigo}\n", encoding="utf-8")
    (b / "tbot").chmod(0o755)
    salida = tmp_path / "github_output"
    salida.write_text("", encoding="utf-8")
    guion = tmp_path / "paso.sh"
    guion.write_text(_paso("registro_diario.yml", "perdidos"), encoding="utf-8")
    r = subprocess.run(["bash", "-e", str(guion)], cwd=tmp_path, capture_output=True, text=True,
                       env=_entorno(b, GITHUB_OUTPUT=str(salida)))
    assert r.returncode == 0, r.stderr
    assert "salida de tbot" in r.stdout
    if aviso is None:
        assert "::" not in r.stdout
    else:
        assert aviso in r.stdout and ("más de 3 días de atraso" in r.stdout) == (codigo == 1)
    assert salida.read_text(encoding="utf-8") == ("fallo=1\n" if fallo else "")


def _condiciones(flujo: str) -> dict[str, str | None]:
    """{paso con nombre: su «if», o None} en el orden del flujo (sin yaml, que no es dependencia)."""
    out, nombre = {}, None
    for linea in (FLUJOS / flujo).read_text(encoding="utf-8").splitlines():
        if linea.startswith("      - "):  # empieza un paso
            nombre, si = None, None
        clave, _, valor = linea.lstrip(" -").partition(": ")
        if linea.startswith(("      - ", "        ")) and not linea.startswith("         "):
            if clave == "if":
                si = valor.strip()
            elif clave == "name":
                nombre = valor.strip()
            if nombre:
                out[nombre] = si
    return out


def test_registro_diario_guarda_lo_registrado_aunque_falle_una_carpeta():
    """`tbot registro pendientes` termina con 1 si una carpeta tuvo un error inesperado: la corrida queda en rojo, pero
    los pasos siguientes corren igual y lo demás se guarda (docs/04, ítem 76). Sin «if», GitHub los saltaba todos."""
    si = _condiciones("registro_diario.yml")
    assert list(si) == ["Registrar los días completos que falten (desde el 2026-10-26)",
                        "Conteos (los aciertos siguen sellados)", "Auditoría prospectiva de canales (Estudio 32)",
                        "Días perdidos (regla mecánica; solo nombres de archivo)", "Guardar en la rama",
                        "¿Falló la revisión de días perdidos?"]
    assert list(si.values()) == [None, "${{ !cancelled() }}", "${{ !cancelled() }}", "${{ !cancelled() }}",
                                 "${{ always() }}", "steps.perdidos.outputs.fallo == '1'"]
    texto = (FLUJOS / "registro_diario.yml").read_text(encoding="utf-8")
    assert "continue-on-error" not in texto  # el error del registro sí pone la corrida en rojo
    assert "        run: tbot registro pendientes\n" in texto  # sin «|| true» ni «|| echo»
    assert "        run: tbot registro resumen\n" in texto and "--abrir" not in texto  # GitHub nunca abre el sello


def test_registro_diario_toma_la_punta_de_la_rama_y_termina_en_rojo_si_fallo():
    texto = (FLUJOS / "registro_diario.yml").read_text(encoding="utf-8")
    checkout = texto.index("- uses: actions/checkout@v4")
    assert "ref: ${{ github.ref_name }}" in texto[checkout:texto.index("- uses: actions/setup-python@v5")]
    guardar, final = texto.index("name: Guardar en la rama"), texto.index("name: ¿Falló la revisión de días perdidos?")
    assert guardar < final and "if: steps.perdidos.outputs.fallo == '1'" in texto[guardar:final]
    assert texto.rstrip().endswith("exit 1")
