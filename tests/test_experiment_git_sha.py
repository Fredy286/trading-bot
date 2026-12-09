"""git_sha() (research/experiment.py): el commit que se guarda con los resultados de cada estudio.

Hallazgo A-7 (revisión del 2026-12-08, docs/04 ítem 66): en GitHub, GITHUB_SHA es el commit que DISPARÓ el flujo, y
la cola de estudios ejecuta la punta de la rama, que puede ser más nueva. Por eso manda `git rev-parse HEAD`;
GITHUB_SHA solo si git no responde con un commit, y «desconocido» si tampoco está. Todo pasa en carpetas temporales con
repositorios de prueba: nunca se mira el repositorio del proyecto.
"""

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from tradingbot.research.experiment import git_sha

DISPARO = "1111111111111111111111111111111111111111"  # un GITHUB_SHA inventado
con_git = pytest.mark.skipif(shutil.which("git") is None, reason="git no está instalado")
solo_posix = pytest.mark.skipif(os.name != "posix", reason="el «git» falso es un guion de sh")


@pytest.fixture
def entorno(monkeypatch):
    """Sin variables GIT_* heredadas (p. ej., GIT_DIR si pytest corre desde un gancho de git) ni GITHUB_SHA (GitHub la
    pone al correr las pruebas), y sin la configuración de git del PC: los commits de prueba salen igual en todas
    partes. Devuelve el monkeypatch, que al final deja todo como estaba (también la carpeta de trabajo)."""
    for k in list(os.environ):
        if k.startswith("GIT_"):
            monkeypatch.delenv(k)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return monkeypatch


def _git(carpeta: Path, *args: str) -> str:
    base = ["git", "-c", "user.name=Prueba", "-c", "user.email=prueba@example.invalid", "-c", "commit.gpgsign=false",
            "-c", "init.defaultBranch=main"]
    return subprocess.run(base + list(args), cwd=carpeta, check=True, capture_output=True, text=True).stdout.strip()


def _repo(carpeta: Path, commits: int) -> list[str]:
    """Repositorio nuevo con `commits` commits vacíos; sus SHA en orden, leídos con `git log` (no con rev-parse)."""
    carpeta.mkdir()
    _git(carpeta, "init", "-q")
    for i in range(commits):
        _git(carpeta, "commit", "-q", "--allow-empty", "--no-verify", "-m", f"commit {i}")
    return _git(carpeta, "log", "--reverse", "--format=%H").split() if commits else []


@con_git
def test_head_wins_over_github_sha_inside_a_repo(tmp_path, entorno):
    """En el PC (sin GITHUB_SHA) y en GitHub (GITHUB_SHA = el commit que disparó el flujo, más viejo que la punta que
    se ejecuta) se guarda HEAD: el commit del código que de verdad corrió."""
    disparo, punta = _repo(tmp_path / "repo", commits=2)
    assert re.fullmatch("[0-9a-f]{40}([0-9a-f]{24})?", punta) and punta != disparo  # SHA-1 o SHA-256
    entorno.chdir(tmp_path / "repo")
    assert git_sha() == punta
    entorno.setenv("GITHUB_SHA", disparo)
    assert git_sha() == punta


def _sin_repositorio(tmp_path: Path, entorno) -> None:
    """Carpeta fuera de todo repositorio: GIT_CEILING_DIRECTORIES no deja que git suba a buscar uno más arriba."""
    (tmp_path / "fuera").mkdir()
    entorno.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    entorno.chdir(tmp_path / "fuera")


def _repositorio_sin_commits(tmp_path: Path, entorno) -> None:
    """`git rev-parse HEAD` falla (código 128) aunque escribe «HEAD» en la salida."""
    _repo(tmp_path / "repo", commits=0)
    entorno.chdir(tmp_path / "repo")


def _git_no_instalado(tmp_path: Path, entorno) -> None:
    """Ningún «git» en el PATH: el subproceso ni arranca (FileNotFoundError)."""
    (tmp_path / "bin").mkdir()
    entorno.setenv("PATH", str(tmp_path / "bin"))
    entorno.chdir(tmp_path)


def _git_responde_vacio(tmp_path: Path, entorno) -> None:
    """Un «git» que termina bien (código 0) sin escribir nada: un SHA vacío no sirve."""
    falso = tmp_path / "bin" / "git"
    falso.parent.mkdir()
    falso.write_text("#!/bin/sh\nexit 0\n")
    falso.chmod(falso.stat().st_mode | stat.S_IXUSR)
    try:
        subprocess.run([str(falso)], check=True)
    except PermissionError:  # pragma: no cover - carpeta temporal montada sin permiso de ejecución
        pytest.skip("la carpeta temporal no deja ejecutar el «git» falso")
    entorno.setenv("PATH", str(falso.parent))
    entorno.chdir(tmp_path)


@pytest.mark.parametrize("situacion", [_sin_repositorio, pytest.param(_repositorio_sin_commits, marks=con_git),
                                       _git_no_instalado, pytest.param(_git_responde_vacio, marks=solo_posix)])
@pytest.mark.parametrize("github_sha, esperado", [(DISPARO, DISPARO), (None, "desconocido"), ("", "desconocido")],
                         ids=["con_GITHUB_SHA", "sin_GITHUB_SHA", "GITHUB_SHA_vacia"])
def test_without_a_commit_from_git_falls_back_to_github_sha_then_desconocido(tmp_path, entorno, capfd, situacion,
                                                                             github_sha, esperado):
    """Si git no da un commit, GITHUB_SHA; si tampoco está (o está vacía), «desconocido». Los «fatal: …» de git no
    ensucian la salida de la cola de estudios."""
    situacion(tmp_path, entorno)
    if github_sha is not None:
        entorno.setenv("GITHUB_SHA", github_sha)
    capfd.readouterr()
    assert git_sha() == esperado
    assert capfd.readouterr().err == ""
