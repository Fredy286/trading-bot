"""Huella de los archivos de configuración congelados que leen el registro diario y los evaluadores.

Revisión independiente del 2026-12-25 (docs/04, ítem 74; hallazgo 25 del juez): nada impedía editar a mano los
metamodelos del gran bot (`config/gran_bot_*.json`, coeficientes en JSON) ni los datos de los modelos congelados
(`config/senal_*.json`). El registro diario los vuelve a leer cada día, así que un cambio cambiaría en silencio las
señales de los días siguientes. La huella de `tests/test_huella_modelos_congelados.py` solo cubre los `.pkl`.

Cada archivo tiene un solo commit, el de su congelación (comprobado el 2026-12-25 con `git log`), y las huellas de los
tres del gran bot coinciden con las que cita docs/01. Si esta prueba falla, NO actualizar la huella: averiguar quién
cambió el archivo y devolverlo a su versión congelada. El horario de IQ Option tiene su propia huella en
`live/horario_iq.HUELLA_CONGELADA` (notas comunes de docs/01, 9).

Revisión final del mismo día: también `config/research.toml` (semilla 2024 del GBM, tope de filas, pago, empate y margen
de EV), que leen al evaluar 12, 14, 15 y 19, entre otros; un solo commit (4f9c567, 2026-09-30) y la regla de CLAUDE.md
«no cambiar config/research.toml». Las huellas son del contenido con finales de línea LF, como lo guarda git: en el PC
de Fredy ese archivo quedó con CRLF de la época de Windows y es el mismo contenido.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
CONGELADOS = {
    "gran_bot_blitz.json": "43723c2b5f6a19862cf9793358b8c238be19f8b2f74911992d19d723e39b427b",
    "gran_bot_okx15.json": "ee93275b43dd6786d3058427a1a8f449e567510fa4043161f6a448e19efe6f12",
    "gran_bot_okx5.json": "6a8035d247bbb592046d04d48d0eddbde96bb34a8a9105b0e871d0b42629bcd0",
    "senal_anticipada.json": "4e32906ae8399553f1a0b8ab23f044dea44d23add4934c7fda4849013b32345d",
    "senal_anticipada_doge.json": "e6b865aee0496e02cb1d8321400552f99472cfd7aaf46ef539f24da57e8029cc",
    "senal_anticipada_eth.json": "fa13a8e46abbff9bcd8ee5d3b1d8619e07aa78f2bb783c70431e63c0b6636e57",
    "senal_anticipada_sol.json": "59240abb6a849b3b9dbabb758e66fdc89d64846683bfc0f088c87b0f54797e81",
    "senal_anticipada_xrp.json": "413d999c965aa6377d910c688305c05ad38673dfb6b0e39f042e469784f84a5f",
    "senal_blitz.json": "596340c0921fb1380ebbbe7c1342ce0a0a09715a56bc8f23d77920624eb4c06b",
    "senal_blitz_eth.json": "5b9068208eb7381a1f5cc07b731227dc87af3c073580c3acda5faad31c89a67a",
    "senal_blitz_sol.json": "0fd3071d2f2b8600ead49e8c468963216e296d2d19068b55620ef3ba0ca94039",
    "senal_okx15_btc.json": "f0b272c8de248b3bdc84ed4d757a9eef56986e7663c1818b9a34138ddb1dfc34",
    "senal_okx15_eth.json": "c0661436076c8ede510ea573e4764f7854ab5309dadef7ad2f6b06dc20dbee11",
    "senal_okx5_btc.json": "b03f1b39006bf95b466e4cd214aa6eea0b47f303acdb936a6e27f524535c3555",
    "senal_okx5_eth.json": "584478cd8635b35714ad41c94d7a1f26359c7c615d6784e0658d937fb9f5bcaf",
}


OTROS_CONGELADOS = {"research.toml": "e478e7722804742c2133b103334923ca4f96e4e11e14a90c66621b07caf47511"}


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _sha_texto(ruta: Path) -> str:
    """Huella de un archivo de TEXTO con finales de línea LF, como lo guarda git (ver arriba). Nunca para un .pkl."""
    return hashlib.sha256(ruta.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


@pytest.mark.parametrize("nombre", sorted(CONGELADOS) + sorted(OTROS_CONGELADOS))
def test_archivo_congelado_conserva_su_huella(nombre):
    ruta = RAIZ / "config" / nombre
    assert ruta.exists(), f"falta {ruta}"
    assert _sha_texto(ruta) == {**CONGELADOS, **OTROS_CONGELADOS}[nombre], (
        f"{nombre} cambió después de congelarse: devolverlo a su versión congelada (no actualizar esta huella)")


def test_no_hay_archivos_congelados_sin_huella():
    """Un `gran_bot_*.json` o `senal_*.json` nuevo debe entrar en la lista el mismo día en que se congela."""
    hay = {p.name for pat in ("gran_bot_*.json", "senal_*.json") for p in (RAIZ / "config").glob(pat)}
    assert hay == set(CONGELADOS)


def test_cada_senal_apunta_a_un_modelo_pkl_existente():
    """El `model_sha256` de cada `senal_*.json` es el SHA-256 de exactamente un `.pkl` de config/modelos/."""
    pkl = {}
    for p in (RAIZ / "config" / "modelos").glob("*.pkl"):
        pkl.setdefault(_sha(p), []).append(p.name)
    for nombre in sorted(n for n in CONGELADOS if n.startswith("senal_")):
        sha = json.loads((RAIZ / "config" / nombre).read_text(encoding="utf-8"))["model_sha256"]
        assert len(pkl.get(sha, [])) == 1, f"{nombre}: su model_sha256 no corresponde a un único .pkl"
