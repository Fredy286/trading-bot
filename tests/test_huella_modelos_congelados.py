"""Huella de los modelos congelados: mismas probabilidades con cualquier versión de las librerías.

Los modelos de `config/modelos/*.pkl` se guardaron con scikit-learn 1.9.1. GitHub (Python 3.11) instala 1.9.1, pero
`pyproject.toml` no fija la versión: en la nube de la rutina (Python 3.13) se instala 1.10.0 (en el PC de Fredy,
Python 3.14, 1.9.1: comprobado el 2026-12-25), y una versión futura podría cambiar en silencio las probabilidades. Si
eso pasara, el registro diario, los modos de práctica y los evaluadores de las confirmaciones dejarían de medir el
modelo congelado (el SHA-256 solo protege el archivo, no la librería que lo lee). Revisión del sábado 2026-12-19: con
1.10.0 las probabilidades de los 13 modelos salen idénticas bit a bit a las de 1.9.1 (docs/04, ítem 73).

Entradas deterministas, sin generador aleatorio: valores EXACTOS en los umbrales de los cortes del propio modelo,
puntos medios entre umbrales, valores fuera de rango por abajo y por arriba, y una fila vacía (NaN). La huella se
generó UNA vez con scikit-learn 1.9.1 (`python tests/test_huella_modelos_congelados.py --generar`, solo con esa
versión); si esta prueba falla, NO regenerarla: averiguar qué librería cambió las predicciones y fijar su versión.
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[1]
HUELLA = RAIZ / "tests" / "data" / "huella_modelos_congelados.json"
FILAS = 64


def _modelos() -> list[Path]:
    return sorted((RAIZ / "config" / "modelos").glob("*.pkl"))


def _cargar(ruta: Path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # InconsistentVersionWarning: justo lo que esta prueba comprueba
        with open(ruta, "rb") as fh:
            o = pickle.load(fh)
    if isinstance(o, dict):
        return o["model"], o["calibrator"]
    return o.model, o.calibrator


def entradas(modelo) -> np.ndarray:
    """Matriz fija (FILAS + 1) × variables construida con los umbrales de los cortes del modelo."""
    cols = []
    for j, t in enumerate(modelo._bin_mapper.bin_thresholds_):
        t = np.sort(np.asarray(t, dtype=float))
        if t.size == 0:
            t = np.array([0.0])
        lo, hi = float(t[0]), float(t[-1])
        span = (hi - lo) or 1.0
        col = []
        for i in range(FILAS):
            k = (i * 7 + j * 13) % t.size
            caso = i % 4
            if caso == 0:
                col.append(t[k])  # exactamente en un umbral (borde «≤»)
            elif caso == 1:
                col.append((t[k] + t[min(k + 1, t.size - 1)]) / 2)
            elif caso == 2:
                col.append(lo - span * 0.05 * (1 + i % 3))
            else:
                col.append(hi + span * 0.05 * (1 + i % 3))
        col.append(np.nan)
        cols.append(col)
    return np.column_stack(cols)


def probabilidades(ruta: Path) -> tuple[list[float], list[float]]:
    modelo, cal = _cargar(ruta)
    p = modelo.predict_proba(entradas(modelo))[:, 1]
    pc = cal.predict(p) if cal is not None and hasattr(cal, "predict") else p
    return [float(x) for x in p], [float(x) for x in np.asarray(pc, dtype=float)]


def test_hay_huella_de_cada_modelo_congelado():
    huella = json.loads(HUELLA.read_text(encoding="utf-8"))
    assert huella["sklearn"] == "1.9.1"
    assert sorted(huella["modelos"]) == [p.name for p in _modelos()] and len(huella["modelos"]) == 13


@pytest.mark.parametrize("ruta", _modelos(), ids=lambda p: p.stem)
def test_probabilidades_iguales_a_las_de_la_version_con_que_se_congelo(ruta):
    huella = json.loads(HUELLA.read_text(encoding="utf-8"))["modelos"][ruta.name]
    bruta, calibrada = probabilidades(ruta)
    assert len(bruta) == FILAS + 1
    assert np.allclose(bruta, huella["bruta"], rtol=0, atol=1e-9), "la librería cambió las probabilidades BRUTAS"
    assert np.allclose(calibrada, huella["calibrada"], rtol=0, atol=1e-9), "cambió la calibración"
    assert len(set(np.round(calibrada, 6))) > 3  # la huella no es trivial (no todo igual)


if __name__ == "__main__" and "--generar" in sys.argv:
    import sklearn

    if sklearn.__version__ != "1.9.1":
        sys.exit(f"Solo se genera con scikit-learn 1.9.1 (la de los modelos congelados), no {sklearn.__version__}")
    datos = {"sklearn": sklearn.__version__, "filas": FILAS + 1, "modelos": {}}
    for ruta in _modelos():
        b, c = probabilidades(ruta)
        datos["modelos"][ruta.name] = {"bruta": b, "calibrada": c}
    HUELLA.parent.mkdir(parents=True, exist_ok=True)
    HUELLA.write_text(json.dumps(datos, indent=0) + "\n", encoding="utf-8")
    print("huella escrita:", HUELLA)
