"""versiones() (research/experiment.py): lo que guardan los informes de los evaluadores que entrenan al evaluar."""

import platform
from importlib.metadata import version

from tradingbot.research.experiment import LIBRERIAS, versiones


def test_versiones_da_python_y_las_cinco_librerias_instaladas():
    v = versiones()
    assert list(v) == ["python", "numpy", "pandas", "scipy", "scikit-learn", "pyarrow"]
    assert LIBRERIAS == ("numpy", "pandas", "scipy", "scikit-learn", "pyarrow")
    assert v["python"] == platform.python_version()
    for paquete in LIBRERIAS:
        assert v[paquete] == version(paquete)
