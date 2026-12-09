"""«Todavía no se puede evaluar»: la salida con código 3 de los evaluadores de evaluación única.

Revisión del 2026-12-08 (nota de procedimiento en docs/01; docs/04, ítem 66). Los evaluadores de miradas (56, 60, 64,
70, 71 y 72) salían con código 1 (error) cuando faltaban días del registro o la mirada previa todavía no existía. La
cola de GitHub anotaba entonces la orden como FALLÓ y la sacaba de [pendientes], aunque bastaba esperar: el registro
diario suele correr DESPUÉS de la cola (el 2027-01-19 las miradas de enero habrían fallado todas). Ahora esas esperas
lanzan `SinEvaluar`, un SystemExit con código 3 (`cli.NADA_EVALUADO`): la cola deja la orden en [pendientes] y la
repite en cada corrida. No cambia ningún criterio de evaluación, solo el código de salida.
"""

from __future__ import annotations

NADA_EVALUADO = 3


class SinEvaluar(SystemExit):
    """Faltan datos para evaluar (días del registro o una mirada previa): no se evaluó ni se escribió nada.

    `str(e)` es el mensaje y `e.code` es 3, también si se lanza fuera de la CLI (el programa sale con 3). La CLI
    imprime el mensaje y devuelve 3."""

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.code = NADA_EVALUADO
