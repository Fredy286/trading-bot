"""La cola solo ejecuta órdenes «tbot research studyNN», «studyNNconf» o «studyNN --mirada enero|abril|julio»; las de
código 3 (todavía sin evaluar) siguen en [pendientes]."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("cola", Path(__file__).parents[1] / "scripts" / "cola_estudios.py")
cola = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cola)


def test_only_research_commands_are_allowed():
    assert cola.ORDEN.match("tbot research study32")
    assert cola.ORDEN.match("tbot research study16conf")  # confirmación cuyo «study16» ya existía
    assert cola.ORDEN.match("tbot research study16aconf")  # solo H16a (nota del 2026-12-23)
    for m in ("enero", "abril", "julio"):  # evaluadores con miradas (56, 60, 64, 70, 71 y 72; revisión del 2026-12-08)
        assert cola.ORDEN.match(f"tbot research study70 --mirada {m}")
    for bad in ("tbot research study32; rm -rf /", "bash x.sh", "tbot registro resumen --abrir",
                "tbot research study32 && x", "tbot research study16confx", "tbot research study16 conf",
                "tbot research study62  # desde el 13", "tbot research study1234", "tbot research study70 --mirada",
                "tbot research study70 --mirada marzo", "tbot research study70 --desarrollo",
                "tbot research study70 --mirada enero --desarrollo", "tbot research study70 --mirada enero; x",
                "tbot research study70  --mirada enero", "tbot research study70 --mirada=enero",
                "tbot research study16bconf", "tbot research study16aaconf", "tbot research study16Aconf",
                "tbot research studyaconf"):
        assert not cola.ORDEN.match(bad)


def test_queue_moves_ignored_and_done(tmp_path, monkeypatch, capsys):
    f = tmp_path / "cola.txt"
    f.write_text("# x\n[pendientes]\nbash malo.sh\n[hechas]\n", encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    assert cola.main([]) == 1  # una orden IGNORADA pone el paso en rojo (antes salía en verde sin que nadie lo viera)
    text = f.read_text(encoding="utf-8")
    assert "[pendientes]\n[hechas]\nbash malo.sh  # IGNORADA" in text
    assert "::error::" in capsys.readouterr().out


# --- revisiones del 2026-12-06 (docs/04, ítems 64 y 65) ----------------------------------------------------------

import os  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tarfile  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402

RAIZ = Path(__file__).parents[1]


def _codigos(monkeypatch, codigos, ultima="última línea de la orden"):
    """Sustituye la ejecución de las órdenes: devuelve el código indicado (o lanza la excepción indicada)."""
    llamadas = []

    def ejecutar(cmd, max_s):
        llamadas.append(cmd)
        c = codigos[cmd]
        if isinstance(c, BaseException):
            raise c
        return c, ultima

    monkeypatch.setattr(cola, "ejecutar", ejecutar)
    return llamadas


def test_exit_code_3_keeps_the_order_pending_and_notes_nothing(tmp_path, monkeypatch):
    f = tmp_path / "cola.txt"
    f.write_text("[pendientes]\ntbot research study55\ntbot research study62\n[hechas]\n", encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    codigos = {"tbot research study55": 3, "tbot research study62": 0}
    _codigos(monkeypatch, codigos)
    anotar = tmp_path / "hechas.txt"
    assert cola.main(["--anotar", str(anotar)]) == 0  # «todavía sin evaluar» no es un fallo
    lineas = anotar.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 1 and lineas[0].startswith("tbot research study62  # ok ")
    texto = f.read_text(encoding="utf-8").splitlines()
    assert texto[:3] == ["[pendientes]", "tbot research study55", "[hechas]"]  # se repite en la próxima corrida
    assert texto[3].startswith("tbot research study62  # ok ") and len(texto) == 4
    codigos["tbot research study55"] = 1
    assert cola.main([]) == 1 and "tbot research study55  # FALLÓ (código 1)" in f.read_text(encoding="utf-8")
    assert "[pendientes]\n[hechas]\n" in f.read_text(encoding="utf-8")


def test_marcar_reapplies_on_a_changed_queue_and_is_idempotent(tmp_path, monkeypatch):
    f = tmp_path / "cola.txt"
    # la rama remota ya tiene otra orden nueva (añadida por la rutina mientras corría la cola)
    f.write_text("# cabecera\n[pendientes]\ntbot research study62\ntbot research study99\n[hechas]\nviejo  # ok\n",
                 encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    hechas = tmp_path / "hechas.txt"
    hechas.write_text("tbot research study62  # ok 2026-12-13 15:02 UTC\n", encoding="utf-8")
    assert cola.main(["--marcar", str(hechas)]) == 0
    esperado = ("# cabecera\n[pendientes]\ntbot research study99\n[hechas]\nviejo  # ok\n"
                "tbot research study62  # ok 2026-12-13 15:02 UTC\n")
    assert f.read_text(encoding="utf-8") == esperado
    assert cola.main(["--marcar", str(hechas)]) == 0  # un intento anterior ya llegó a la rama: no repite nada
    assert f.read_text(encoding="utf-8") == esperado
    assert cola.main(["--marcar", str(tmp_path / "no_existe.txt")]) == 0
    assert f.read_text(encoding="utf-8") == esperado


def test_marcar_removes_one_copy_per_line_and_handles_repeats(tmp_path):
    f = tmp_path / "cola.txt"
    f.write_text("[pendientes]\ntbot research study49\ntbot research study49\n[hechas]\n"
                 "tbot research study49  # ok 2027-01-19 15:00 UTC\n", encoding="utf-8")
    hechas = tmp_path / "hechas.txt"
    # la misma orden, otro día (la rutina la volvió a poner): quita UNA copia; la línea del 19 ya estaba
    hechas.write_text("tbot research study49  # ok 2027-01-19 15:00 UTC\ntbot research study49  # ok 2027-01-26 15:00 UTC\n",
                      encoding="utf-8")
    cola.marcar(hechas, f)
    esperado = ("[pendientes]\ntbot research study49\n[hechas]\ntbot research study49  # ok 2027-01-19 15:00 UTC\n"
                "tbot research study49  # ok 2027-01-26 15:00 UTC\n")
    assert f.read_text(encoding="utf-8") == esperado
    cola.marcar(hechas, f)
    assert f.read_text(encoding="utf-8") == esperado
    # dos líneas idénticas (dos copias ejecutadas en el mismo minuto) quitan las dos copias, y repetir no cambia nada
    f.write_text("[pendientes]\ntbot research study62\ntbot research study62\n[hechas]\n", encoding="utf-8")
    hechas.write_text("tbot research study62  # ok 2026-12-13 15:02 UTC\n" * 2, encoding="utf-8")
    cola.marcar(hechas, f)
    cola.marcar(hechas, f)
    assert f.read_text(encoding="utf-8") == ("[pendientes]\n[hechas]\n" + "tbot research study62  # ok 2026-12-13 15:02 UTC\n" * 2)


def test_order_with_an_inline_note_is_ignored_and_leaves_the_queue(tmp_path, monkeypatch):
    f = tmp_path / "cola.txt"
    original = ("[pendientes]\ntbot research study62  # desde el 13\ntbot research study62\nbash malo.sh\n[hechas]\n")
    f.write_text(original, encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    llamadas = _codigos(monkeypatch, {"tbot research study62": 0})
    anotar = tmp_path / "hechas.txt"
    assert cola.main(["--anotar", str(anotar)]) == 1  # hubo IGNORADAS: paso en rojo
    assert llamadas == ["tbot research study62"]  # solo se ejecuta la orden bien escrita
    lineas = anotar.read_text(encoding="utf-8").splitlines()
    assert [ln.split("  # ")[-1].split()[0] for ln in lineas] == ["IGNORADA", "ok", "IGNORADA"]
    assert lineas[0].startswith("tbot research study62  # desde el 13  # IGNORADA")
    # lo mismo aplicado sobre la cola tal como está en la rama (lo que hace el guardado): no queda nada pendiente
    f.write_text(original, encoding="utf-8")
    cola.marcar(anotar, f)
    assert f.read_text(encoding="utf-8").startswith("[pendientes]\n[hechas]\n")


def test_done_lines_are_noted_before_a_later_order_breaks(tmp_path, monkeypatch):
    f = tmp_path / "cola.txt"
    f.write_text("[pendientes]\ntbot research study62\ntbot research study55\n[hechas]\n", encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    _codigos(monkeypatch, {"tbot research study62": 0, "tbot research study55": KeyboardInterrupt()})
    anotar = tmp_path / "hechas.txt"
    with pytest.raises(KeyboardInterrupt):  # p. ej., GitHub corta el paso por tiempo
        cola.main(["--anotar", str(anotar)])
    assert anotar.read_text(encoding="utf-8").startswith("tbot research study62  # ok ")


# --- revisión del 2026-12-08 (docs/04, ítem 66) -------------------------------------------------------------------


def test_failed_order_keeps_its_reason_and_warns(tmp_path, monkeypatch, capsys):
    f = tmp_path / "cola.txt"
    f.write_text("[pendientes]\ntbot research study16conf\n[hechas]\n", encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    _codigos(monkeypatch, {"tbot research study16conf": 1},
             ultima="Estudio 16: el registro está sellado  # raro\n se evalúa desde el 2027-01-19 " + "x" * 300)
    assert cola.main([]) == 1
    linea = f.read_text(encoding="utf-8").splitlines()[-1]
    orden, estado = linea.split(cola.SEP)  # el motivo no trae el separador: la línea se divide en dos, no en tres
    assert orden == "tbot research study16conf"
    assert estado.startswith("FALLÓ (código 1) ") and ": Estudio 16: el registro está sellado" in estado
    assert len(estado.split(": ", 1)[1]) == 200  # recortado
    assert "::error::" in capsys.readouterr().out


def test_exact_match_does_not_remove_a_corrected_order(tmp_path):
    """La línea IGNORADA de «X  # nota» no se lleva la «X» corregida que llegó a la rama mientras corría la cola."""
    f = tmp_path / "cola.txt"
    f.write_text("[pendientes]\ntbot research study62\n[hechas]\n", encoding="utf-8")
    hechas = tmp_path / "hechas.txt"
    ignorada = "tbot research study62  # desde el 13  # IGNORADA 2026-12-13 15:02 UTC: no tiene la forma"
    hechas.write_text(ignorada + "\n", encoding="utf-8")
    cola.marcar(hechas, f)
    assert f.read_text(encoding="utf-8") == f"[pendientes]\ntbot research study62\n[hechas]\n{ignorada}\n"
    assert cola.orden_de(ignorada, ["tbot research study62  # desde el 13", "tbot research study62"]) == \
        "tbot research study62  # desde el 13"


def test_timeout_moves_the_order_to_done_and_the_rest_still_run(tmp_path, monkeypatch):
    f = tmp_path / "cola.txt"
    f.write_text("[pendientes]\ntbot research study12\ntbot research study62\n[hechas]\n", encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    llamadas = []

    def ejecutar(cmd, max_s):
        llamadas.append((cmd, max_s))
        return (None, "descargando 3 de 90") if cmd.endswith("study12") else (0, "")

    monkeypatch.setattr(cola, "ejecutar", ejecutar)
    assert cola.main(["--max-min", "1.5"]) == 1
    assert llamadas == [("tbot research study12", 90.0), ("tbot research study62", 90.0)]
    texto = f.read_text(encoding="utf-8")
    assert texto.startswith("[pendientes]\n[hechas]\n")  # la colgada ya no frena a las de detrás
    assert "tbot research study12  # FALLÓ (tiempo agotado, 1.5 min) " in texto and ": descargando 3 de 90" in texto
    assert "tbot research study62  # ok " in texto
    assert cola.MAX_MIN == 240  # por defecto: deja tiempo dentro de los 320 min del paso de GitHub


def test_ejecutar_returns_the_code_and_the_last_line(tmp_path):
    guion = tmp_path / "sale.py"
    guion.write_text("import sys\nprint('uno')\nprint('dos', file=sys.stderr)\nprint()\nsys.exit(3)\n",
                     encoding="utf-8")
    assert cola.ejecutar(f"{sys.executable} {guion}", 60) == (3, "dos")


def _muerto(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:  # ya terminó y espera a que lo recojan (zombi)
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z"
    except OSError:
        return True


@pytest.mark.skipif(not hasattr(os, "killpg"), reason="solo en sistemas con grupos de procesos")
def test_a_hung_order_is_stopped_with_everything_it_launched(tmp_path):
    nieto = tmp_path / "nieto.pid"
    guion = tmp_path / "colgada.py"
    guion.write_text("import subprocess, sys, time\n"
                     "h = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
                     f"open({str(nieto)!r}, 'w').write(str(h.pid))\n"
                     "print('empezó', flush=True)\n"
                     "time.sleep(120)\n", encoding="utf-8")
    t0 = time.monotonic()
    code, ultima = cola.ejecutar(f"{sys.executable} {guion}", 2)
    assert code is None and ultima == "empezó" and time.monotonic() - t0 < 30
    pid = int(nieto.read_text())
    for _ in range(100):
        if _muerto(pid):
            break
        time.sleep(0.1)
    assert _muerto(pid)  # también el proceso que lanzó la orden colgada


def _git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout


@pytest.fixture
def remoto(tmp_path, monkeypatch):
    if not shutil.which("git"):
        pytest.skip("hace falta git")
    for k in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(k, "prueba")
    for k in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(k, "prueba@example.invalid")
    remote = tmp_path / "remoto.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    semilla = tmp_path / "semilla"
    _git(tmp_path, "clone", "-q", str(remote), str(semilla))
    (semilla / "config").mkdir()
    (semilla / "config" / "cola_estudios.txt").write_text("[pendientes]\ntbot research study62\n[hechas]\n",
                                                          encoding="utf-8")
    (semilla / "scripts").mkdir()
    for nombre in ("cola_estudios.py", "guardar_cola.py"):
        shutil.copy(RAIZ / "scripts" / nombre, semilla / "scripts")
    (semilla / "results").mkdir()
    (semilla / "results" / "viejo.json").write_text("{}\n", encoding="utf-8")
    (semilla / "results" / "renombrar.json").write_text('{"a": 1}\n', encoding="utf-8")
    _git(semilla, "add", "-A")
    _git(semilla, "commit", "-q", "-m", "inicio")
    _git(semilla, "push", "-q", "origin", "HEAD:main")
    return remote


def _corrida_de_la_cola(tmp_path, remote, nombre="accion", veredicto="X", minuto="02"):
    """Como en GitHub: copia superficial, la orden se ejecuta (marca de evaluación única + línea en [hechas])."""
    a = tmp_path / nombre
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{remote}", str(a))
    (a / "results" / "estudio62").mkdir(parents=True)
    (a / "results" / "estudio62" / "resultado.json").write_text(f'{{"veredicto": "{veredicto}"}}\n', encoding="utf-8")
    (a / "results" / "estudio62" / "pesado.parquet").write_bytes(b"no se sube")
    hechas = tmp_path / f"runner_{nombre}" / "cola_hechas.txt"
    hechas.parent.mkdir()
    hechas.write_text(f"tbot research study62  # ok 2026-12-13 15:{minuto} UTC\n", encoding="utf-8")
    subprocess.run([sys.executable, "scripts/cola_estudios.py", "--marcar", str(hechas)], cwd=a, check=True)
    return a, hechas


def _guardar(a, hechas, *extra):
    """Como el paso «Guardar en la rama» del flujo (sin espera entre intentos)."""
    return subprocess.run([sys.executable, "scripts/guardar_cola.py", "main", str(hechas),
                           "--paquete", str(hechas.parent / "cola_resultados.tgz"), "--espera", "0", *extra],
                          cwd=a, capture_output=True, text=True)


def _clonar(tmp_path, remote, nombre="comprobar"):
    c = tmp_path / nombre
    _git(tmp_path, "clone", "-q", str(remote), str(c))
    return c


def test_save_survives_a_concurrent_queue_edit(tmp_path, remoto):
    a, hechas = _corrida_de_la_cola(tmp_path, remoto)
    # mientras tanto, la rutina añade otra orden a la cola y lo sube (antes esto hacía chocar el rebase)
    b = _clonar(tmp_path, remoto, "rutina")
    (b / "config" / "cola_estudios.txt").write_text(
        "[pendientes]\ntbot research study62\ntbot research study99\n[hechas]\n", encoding="utf-8")
    _git(b, "commit", "-q", "-am", "rutina: otra orden")
    _git(b, "push", "-q", "origin", "HEAD:main")
    r = _guardar(a, hechas)
    assert r.returncode == 0, r.stdout + r.stderr
    c = _clonar(tmp_path, remoto)
    linea = hechas.read_text(encoding="utf-8")
    assert (c / "config" / "cola_estudios.txt").read_text(encoding="utf-8") == (
        "[pendientes]\ntbot research study99\n[hechas]\n" + linea)
    assert (c / "results" / "estudio62" / "resultado.json").read_text(encoding="utf-8") == '{"veredicto": "X"}\n'
    assert not (c / "results" / "estudio62" / "pesado.parquet").exists()
    assert "rutina: otra orden" in _git(c, "log", "--format=%s")  # no se pisó lo que subió la rutina
    with tarfile.open(hechas.parent / "cola_resultados.tgz") as tar:  # la copia para el artefacto
        assert sorted(tar.getnames()) == ["cola_hechas.txt", "results/estudio62/resultado.json"]
    r = _guardar(a, hechas)  # repetir no duplica nada
    assert r.returncode == 0 and "ya tiene todo" in r.stdout, r.stdout + r.stderr


def test_save_fails_loudly_when_it_cannot_push(tmp_path, remoto):
    a, hechas = _corrida_de_la_cola(tmp_path, remoto)
    hook = remoto / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho rechazado >&2\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    r = _guardar(a, hechas, "--intentos", "3")
    assert r.returncode == 1 and "::error::" in r.stderr and "evaluación única" in r.stderr, r.stdout + r.stderr
    assert r.stdout.count("sin éxito") == 2  # reintenta, y no espera tras el último intento
    with tarfile.open(hechas.parent / "cola_resultados.tgz") as tar:  # lo evaluado queda para el artefacto
        assert tar.extractfile("results/estudio62/resultado.json").read() == b'{"veredicto": "X"}\n'


def test_second_run_from_the_same_base_does_not_overwrite_the_first(tmp_path, remoto):
    a, hechas_a = _corrida_de_la_cola(tmp_path, remoto, "primera", veredicto="X", minuto="02")
    b, hechas_b = _corrida_de_la_cola(tmp_path, remoto, "segunda", veredicto="Y", minuto="03")
    igual, hechas_igual = _corrida_de_la_cola(tmp_path, remoto, "igual", veredicto="X", minuto="04")
    assert _guardar(a, hechas_a).returncode == 0
    r = _guardar(b, hechas_b)
    assert r.returncode == 1 and "SEGUNDA evaluación" in r.stderr and "results/estudio62/resultado.json" in r.stderr
    c = _clonar(tmp_path, remoto)
    assert (c / "results" / "estudio62" / "resultado.json").read_text(encoding="utf-8") == '{"veredicto": "X"}\n'
    linea_a = hechas_a.read_text(encoding="utf-8")
    assert (c / "config" / "cola_estudios.txt").read_text(encoding="utf-8") == "[pendientes]\n[hechas]\n" + linea_a
    # con exactamente el mismo contenido (p. ej., un intento anterior que sí llegó a la rama) no es conflicto
    r = _guardar(igual, hechas_igual)
    assert r.returncode == 0, r.stdout + r.stderr
    c = _clonar(tmp_path, remoto, "comprobar2")
    assert (c / "results" / "estudio62" / "resultado.json").read_text(encoding="utf-8") == '{"veredicto": "X"}\n'
    assert (c / "config" / "cola_estudios.txt").read_text(encoding="utf-8") == (
        "[pendientes]\n[hechas]\n" + linea_a + hechas_igual.read_text(encoding="utf-8"))


def test_save_handles_odd_names_renames_deletions_and_parquet(tmp_path, remoto):
    a = tmp_path / "accion"
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{remoto}", str(a))
    raro = a / "results" / "estudio62" / "ñandú café\tx.json"
    raro.parent.mkdir(parents=True)
    raro.write_text("{}\n", encoding="utf-8")
    (a / "results" / "renombrar.json").rename(a / "results" / "renombrado.json")
    (a / "results" / "viejo.json").unlink()
    (a / "results" / "x.parquet").write_bytes(b"no se sube")
    hechas = tmp_path / "runner" / "cola_hechas.txt"
    hechas.parent.mkdir()
    r = _guardar(a, hechas)  # sin órdenes hechas: solo archivos
    assert r.returncode == 0, r.stdout + r.stderr
    c = _clonar(tmp_path, remoto)
    assert (c / "results" / "estudio62" / "ñandú café\tx.json").exists()
    assert (c / "results" / "renombrado.json").read_text(encoding="utf-8") == '{"a": 1}\n'
    assert not (c / "results" / "renombrar.json").exists() and not (c / "results" / "viejo.json").exists()
    assert not (c / "results" / "x.parquet").exists()
    with tarfile.open(hechas.parent / "cola_resultados.tgz") as tar:
        borrados = tar.extractfile("BORRADOS.txt").read().decode("utf-8").splitlines()
        assert sorted(borrados) == ["results/renombrar.json", "results/viejo.json"]
        assert "results/estudio62/ñandú café\tx.json" in tar.getnames()


def test_nothing_to_save_makes_no_commit(tmp_path, remoto):
    a = tmp_path / "accion"
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{remoto}", str(a))
    (a / "results" / "x.parquet").write_bytes(b"no se sube")
    hechas = tmp_path / "runner" / "cola_hechas.txt"
    hechas.parent.mkdir()
    antes = _git(a, "ls-remote", "origin", "main")
    r = _guardar(a, hechas)
    assert r.returncode == 0 and "Nada que guardar" in r.stdout, r.stdout + r.stderr
    assert _git(a, "ls-remote", "origin", "main") == antes
    assert not (hechas.parent / "cola_resultados.tgz").exists()


# --- revisión final del 2026-12-08 ------------------------------------------------------------------------------------

def test_contar_cuenta_las_mismas_ordenes_que_ejecuta(tmp_path, monkeypatch, capsys):
    """`--contar` (lo usa el flujo para decidir si corre) cuenta con `leer`, igual que al ejecutar: una línea que
    empieza por «[» también cuenta y queda IGNORADA (antes un grep la saltaba y esperaba para siempre en verde)."""
    f = tmp_path / "cola.txt"
    texto = ("# cabecera\n[pendientes]\n# nota\n\n   \n[tbot research study62]\n[2026-12-13] tbot research study62\n"
             "tbot research study55\n[hechas]\nviejo  # ok\n")
    f.write_text(texto, encoding="utf-8")
    monkeypatch.setattr(cola, "COLA", f)
    assert cola.main(["--contar"]) == 0 and capsys.readouterr().out == "3\n"
    assert f.read_text(encoding="utf-8") == texto  # contar no cambia nada
    _codigos(monkeypatch, {"tbot research study55": 0})
    assert cola.main([]) == 1  # las dos con corchete: IGNORADAS y corrida en rojo
    assert capsys.readouterr().out.count("::error::") == 2
    nuevo = f.read_text(encoding="utf-8")
    assert "[pendientes]\n[hechas]\n" in nuevo and nuevo.count("IGNORADA") == 2
    f.write_text("[pendientes]\n# solo notas\n[hechas]\n", encoding="utf-8")
    assert cola.main(["--contar"]) == 0 and capsys.readouterr().out == "0\n"
