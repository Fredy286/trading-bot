"""Días del registro diario que faltan y días declarados «perdidos» (research/dias_perdidos.py y `tbot registro
faltantes [--declarar]`).

Regla (nota de procedimiento del 2026-12-08 en docs/01; docs/10, «días perdidos»): un día sin archivo 14 días después de
terminar se declara perdido en el `perdidos.txt` de su carpeta, de forma mecánica y mirando SOLO nombres de archivo; un
día perdido cuenta como registrado. Todo es sintético (tmp_path): cada archivo de día lleva una fila de mentira que el
módulo nunca debe abrir. Las fechas son fijas (`hoy=`); solo una prueba usa la hora real, y su resultado no depende del
día en que corra.
"""

import builtins
import functools
import io
import os
from pathlib import Path

import pandas as pd
import pytest

from tradingbot import cli
from tradingbot.research import dias_perdidos as dp

HOY = pd.Timestamp("2026-11-20 10:00", tz="UTC")  # ayer = 11-19 (puede seguir en camino); anteayer = 11-18
TITULO = ("Registro diario: días sin archivo del 2026-10-26 al 2026-11-18 (solo nombres de archivo; nunca "
          "resultados).")
FILA = '{"lado": "CALL", "resultado": "gana"}\n'  # contenido de mentira: el módulo nunca debe leerlo
DECLARADO = ("  # sin archivo 14 días después de terminar; declarado el {} por el registro diario (regla "
             "mecánica)")
PLAZO = " (ya pasó el plazo de 14 días: ver «días perdidos» en docs/10)"


def _dias(desde: str, hasta: str) -> list[str]:
    """Días AAAA-MM-DD de `desde` a `hasta`, los dos incluidos."""
    return [f"{d:%Y-%m-%d}" for d in pd.date_range(desde, hasta, freq="D")]


def _sin(*fuera: str) -> list[str]:
    """Del 2026-10-26 a anteayer (2026-11-18, con HOY), salvo los días `fuera`."""
    return [d for d in _dias("2026-10-26", "2026-11-18") if d not in fuera]


def _carpeta(raiz: Path, nombre: str, dias, perdidos=None) -> Path:
    """Carpeta del registro con un archivo por día (con una fila de mentira) y, si se pide, su perdidos.txt."""
    c = raiz / nombre
    c.mkdir(parents=True, exist_ok=True)
    for d in dias:
        (c / f"{d}.jsonl").write_text(FILA, encoding="utf-8")
    if perdidos is not None:
        (c / dp.ARCHIVO).write_text(perdidos, encoding="utf-8")
    return c


@pytest.fixture
def vigia(monkeypatch):
    """Al llamarlo (después de escribir los datos) vigila toda apertura de archivos: devuelve la lista de nombres
    abiertos y falla si se abre cualquier .jsonl del registro (sellado hasta el 2027-01-19)."""
    vistos: list[str] = []

    def vigilar(original):
        def envoltura(archivo, *a, **k):
            if not isinstance(archivo, int):
                nombre = os.fsdecode(archivo)
                assert not nombre.endswith(".jsonl"), f"abrió un archivo del registro: {nombre}"
                vistos.append(Path(nombre).name)
            return original(archivo, *a, **k)
        return envoltura

    def activar() -> list[str]:
        for modulo in (builtins, io, os):
            monkeypatch.setattr(modulo, "open", vigilar(modulo.open))
        for metodo in ("open", "read_text", "read_bytes"):
            monkeypatch.setattr(Path, metodo, vigilar(getattr(Path, metodo)))
        return vistos

    return activar


def test_constantes_de_la_regla():
    """La regla fija el archivo (perdidos.txt), el plazo para declarar (14 días), la alerta (más de 3 días de atraso) y
    el inicio del registro (2026-10-26). Cambiar una es cambiar la regla, no un detalle."""
    assert dp.ARCHIVO == "perdidos.txt"
    assert dp.PLAZO_DIAS == 14
    assert dp.ATRASO_AVISO == 3
    assert dp.INICIO_REGISTRO == "2026-10-26"
    assert all(ln.startswith("# ") for ln in dp.CABECERA.splitlines())  # la cabecera nunca cuenta como día


def test_perdidos_solo_cuenta_lineas_que_empiezan_con_una_fecha(tmp_path):
    """Una línea vale si empieza con AAAA-MM-DD seguido de un espacio o del fin de la línea. No cuentan las vacías, los
    comentarios (tampoco una fecha comentada), otro formato, la fecha con hora o con más dígitos ni el texto suelto.
    Sale ordenada y sin repetidos; sin archivo, vacía."""
    assert dp.perdidos(tmp_path) == []
    (tmp_path / dp.ARCHIVO).write_text("\n".join([
        *dp.CABECERA.splitlines(),
        "",
        "2026-11-09" + DECLARADO.format("2026-11-24"),
        "   2026-11-03\t# con espacios delante y un tabulador después",
        "2026-11-01",  # sola, sin motivo
        "2026-11-12  # repetida más abajo",
        "# 2026-11-02  (comentada: no cuenta)",
        "x 2026-11-04  # no empieza con la fecha",
        "2026/11/05  # otro formato",
        "2026-11-6  # incompleta",
        "2026-11-08T00:00  # con hora",
        "2026-11-100  # más dígitos",
        "<<<<<<< HEAD",
        "basura",
        "2026-11-12",
        "2026-10-30  # fin de línea de Windows\r",
        "2026-10-28  # x",
        "2026-11-15  # x",
    ]) + "\n", encoding="utf-8")
    assert dp.perdidos(tmp_path) == ["2026-10-28", "2026-10-30", "2026-11-01", "2026-11-03", "2026-11-09",
                                     "2026-11-12", "2026-11-15"]


def test_una_fecha_imposible_nunca_cuenta_como_dia_perdido(tmp_path):
    """«2026-02-30» no es un día y nunca puede quedar declarado perdido. El código de hoy la rechaza con un error a la
    vista (ValueError) y la especificación de la revisión del 2026-12-08 dice ignorar la línea (diferencia informada);
    esta prueba admite las dos cosas y solo prohíbe aceptarla como día."""
    (tmp_path / dp.ARCHIVO).write_text("2026-11-06  # bien\n2026-02-30  # no existe\n", encoding="utf-8")
    try:
        dias = dp.perdidos(tmp_path)
    except ValueError:  # error a la vista (código actual)
        return
    assert dias == ["2026-11-06"]  # o se ignora la línea (especificación)


def test_presentes_son_los_archivos_mas_los_dias_perdidos(tmp_path):
    """Un día cuenta como registrado si tiene su AAAA-MM-DD.jsonl o si está declarado perdido; perdidos.txt y otros
    archivos que no son .jsonl no son días."""
    c = _carpeta(tmp_path, "btc", ["2026-11-01", "2026-11-02", "2026-11-04"],
                 perdidos="2026-11-03  # x\n2026-11-04  # también tiene archivo\n")
    (c / "notas.log").write_text("2026-11-05\n", encoding="utf-8")
    assert dp.presentes(c) == {"2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04"}


@pytest.mark.parametrize("dia, hoy, esperado", [
    ("2026-11-16", HOY, 3),
    ("2026-11-15", HOY, 4),
    ("2026-11-06", HOY, 13),
    ("2026-11-05", HOY, 14),
    ("2026-11-15", pd.Timestamp("2026-11-20 00:00", tz="UTC"), 4),  # medianoche exacta: ya cuenta el día nuevo
    ("2026-11-15", pd.Timestamp("2026-11-19 23:59:59", tz="UTC"), 3),  # un segundo antes
    ("2026-11-19", HOY, 0),  # ayer: terminó hoy a las 00:00 UTC
    ("2026-11-20", HOY, 0),  # hoy: aún no termina
    ("2026-11-25", HOY, 0),  # futuro: nunca negativo
    ("2026-11-15", pd.Timestamp("2026-11-19 22:00", tz="America/Bogota"), 4),  # = 11-20 03:00 UTC: manda el día UTC
])
def test_atraso_dias_enteros_desde_el_fin_del_dia_en_utc(dia, hoy, esperado):
    """Atraso = días enteros desde que terminó el día (00:00 UTC del siguiente), nunca negativo; todo en UTC."""
    assert dp.atraso(dia, hoy) == esperado


def test_aviso_con_3_dias_de_atraso_no_es_error():
    """Con 3 días de atraso (no MÁS de 3) el aviso es texto normal, sin «::error::» ni la regla de días perdidos."""
    assert dp.aviso_faltantes("Estudio 49", ["2026-11-16"], HOY) == (
        "Estudio 49: faltan 1 días en el registro (2026-11-16); el más viejo, 2026-11-16, lleva 3 días de atraso. No "
        "se evaluó: se repite cuando el registro diario los complete.")


def test_aviso_con_4_dias_de_atraso_es_error_visible_y_recuerda_el_plazo():
    """Con más de 3 días de atraso el aviso EMPIEZA con «::error::» (GitHub solo lo marca como error al principio de la
    línea), mide el día más viejo aunque venga desordenado y recuerda el plazo de 14 días y perdidos.txt."""
    assert dp.aviso_faltantes("Estudio 55 H55a", ["2026-11-18", "2026-11-15"], HOY) == (
        "::error::Estudio 55 H55a: faltan 2 días en el registro (2026-11-15, 2026-11-18); el más viejo, 2026-11-15, "
        "lleva 4 días de atraso. No se evaluó: se repite cuando el registro diario los complete. Si la fuente nunca lo "
        "publica, a los 14 días se declara perdido en perdidos.txt de esa carpeta (docs/10, «días perdidos»).")


def test_aviso_nombra_seis_dias_ordenados_y_marca_el_resto():
    """El aviso nombra como mucho los 6 días más viejos, en orden; si hay más, termina la lista con «…»."""
    siete = ["2026-11-18", "2026-11-12", "2026-11-17", "2026-11-13", "2026-11-16", "2026-11-14", "2026-11-15"]
    assert ("::error::Estudio 52 H52a: faltan 7 días en el registro (2026-11-12, 2026-11-13, 2026-11-14, 2026-11-15, "
            "2026-11-16, 2026-11-17…); el más viejo, 2026-11-12, lleva 7 días de atraso.") in \
        dp.aviso_faltantes("Estudio 52 H52a", siete, HOY)
    seis = [d for d in siete if d != "2026-11-18"]
    assert ("faltan 6 días en el registro (2026-11-12, 2026-11-13, 2026-11-14, 2026-11-15, 2026-11-16, 2026-11-17); "
            "el más viejo") in dp.aviso_faltantes("Estudio 52 H52a", seis, HOY)


def test_faltantes_alerta_solo_con_mas_de_3_dias_de_atraso(tmp_path):
    """Código 1 («ALERTA») solo si el día faltante más viejo lleva MÁS de 3 días de atraso; con 3 es normal (0). Una
    carpeta normal procesada después no borra la alerta de otra."""
    _carpeta(tmp_path, "b_tres", _sin("2026-11-16"))
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 0
    assert txt.splitlines() == [
        TITULO, "  b_tres: 23 días con archivo; FALTAN 1 (2026-11-16), el más viejo con 3 días de atraso"]
    _carpeta(tmp_path, "a_cuatro", _sin("2026-11-15"))
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 1
    assert txt.splitlines() == [
        TITULO, "  a_cuatro: 23 días con archivo; FALTAN 1 (2026-11-15), el más viejo con 4 días de atraso — ALERTA",
        "  b_tres: 23 días con archivo; FALTAN 1 (2026-11-16), el más viejo con 3 días de atraso"]


def test_faltantes_revisa_hasta_anteayer_y_no_ayer(tmp_path):
    """Se revisa del 2026-10-26 a anteayer, ambos incluidos; ayer puede seguir en camino (el registro diario corre a
    las 06:40 UTC). El día es el de UTC: a las 22:00 de Bogotá ya es el día siguiente."""
    _carpeta(tmp_path, "btc", _dias("2026-10-26", "2026-11-17"))  # faltan anteayer (11-18) y ayer (11-19)
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 0
    assert txt.splitlines() == [
        TITULO, "  btc: 23 días con archivo; FALTAN 1 (2026-11-18), el más viejo con 1 días de atraso"]
    assert dp.faltantes(tmp_path, hoy=pd.Timestamp("2026-11-19 22:00", tz="America/Bogota")) == (txt, 0)
    _carpeta(tmp_path, "btc", ["2026-11-18"])
    assert dp.faltantes(tmp_path, hoy=HOY) == (TITULO + "\n  btc: 24 días con archivo", 0)


def test_faltantes_primeros_dias_del_registro(tmp_path):
    """El 2026-10-26 todavía no hay ningún día que revisar («—»); el 2026-10-28 se revisa el 26 (anteayer). El 27 no se
    prueba: pandas devuelve el 26 con inicio = fin aunque sea «left» (diferencia informada; ya no puede ocurrir)."""
    _carpeta(tmp_path, "btc", ["2026-10-27"])
    txt, codigo = dp.faltantes(tmp_path, hoy=pd.Timestamp("2026-10-26 23:59", tz="UTC"))
    assert (txt, codigo) == ("Registro diario: días sin archivo del 2026-10-26 al — (solo nombres de archivo; nunca "
                             "resultados).\n  btc: 1 días con archivo", 0)
    _carpeta(tmp_path, "nocturna", ["2026-10-25"])  # empezó antes del inicio: el 26 sí se le exige
    txt, codigo = dp.faltantes(tmp_path, hoy=pd.Timestamp("2026-10-28 00:00", tz="UTC"))
    assert codigo == 0
    assert txt.splitlines() == [
        "Registro diario: días sin archivo del 2026-10-26 al 2026-10-26 (solo nombres de archivo; nunca resultados).",
        "  btc: 1 días con archivo",
        "  nocturna: 1 días con archivo; FALTAN 1 (2026-10-26), el más viejo con 1 días de atraso"]


def test_faltantes_cada_carpeta_desde_su_primer_archivo_y_nunca_antes_del_inicio(tmp_path):
    """Una carpeta que empezó después (primer archivo el 2026-11-10) no debe días anteriores; un archivo anterior al
    2026-10-26 no hace exigir días de antes del inicio del registro, pero el 26 sí."""
    _carpeta(tmp_path, "nueva", _dias("2026-11-10", "2026-11-18"))
    _carpeta(tmp_path, "vieja", ["2026-10-23", *_dias("2026-10-27", "2026-11-18")])  # sin 10-24, 10-25 ni 10-26
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 1
    assert txt.splitlines() == [
        TITULO, "  nueva: 9 días con archivo",
        "  vieja: 24 días con archivo; FALTAN 1 (2026-10-26), el más viejo con 24 días de atraso — ALERTA" + PLAZO]


def test_faltantes_avisa_cuando_pasa_el_plazo_de_14_dias(tmp_path):
    """Con 13 días de atraso hay ALERTA pero el plazo aún no pasa; con 14 el informe ya remite a «días perdidos»."""
    _carpeta(tmp_path, "a", _sin("2026-11-06"))
    _carpeta(tmp_path, "b", _sin("2026-11-05"))
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 1
    assert txt.splitlines() == [
        TITULO, "  a: 23 días con archivo; FALTAN 1 (2026-11-06), el más viejo con 13 días de atraso — ALERTA",
        "  b: 23 días con archivo; FALTAN 1 (2026-11-05), el más viejo con 14 días de atraso — ALERTA" + PLAZO]


def test_faltantes_un_dia_perdido_llena_su_hueco(tmp_path):
    """Un día declarado perdido cuenta como registrado: deja de faltar y el informe lo lista; los demás huecos siguen
    contando. Una declaración comentada no llena nada."""
    linea = "2026-11-05" + DECLARADO.format("2026-11-20") + "\n"
    _carpeta(tmp_path, "blitz", _sin("2026-11-05"), perdidos=dp.CABECERA + linea)
    assert dp.faltantes(tmp_path, hoy=HOY) == (TITULO + "\n  blitz: 23 días con archivo, 1 declarados perdidos "
                                                         "(2026-11-05)", 0)
    (tmp_path / "blitz" / "2026-11-16.jsonl").unlink()
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 0
    assert txt.splitlines()[1] == ("  blitz: 22 días con archivo, 1 declarados perdidos (2026-11-05); FALTAN 1 "
                                   "(2026-11-16), el más viejo con 3 días de atraso")
    (tmp_path / "blitz" / dp.ARCHIVO).write_text("# " + linea, encoding="utf-8")
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 1 and "declarados perdidos" not in txt
    assert "FALTAN 2 (2026-11-05, 2026-11-16), el más viejo con 14 días de atraso — ALERTA" + PLAZO in txt


def test_faltantes_nombra_seis_dias_y_marca_el_resto(tmp_path):
    """El informe nombra como mucho los 6 días más viejos que faltan y marca el resto con «…»."""
    _carpeta(tmp_path, "eth", _dias("2026-10-26", "2026-11-11"))  # faltan 7: del 11-12 al 11-18
    _carpeta(tmp_path, "gran5", _dias("2026-10-26", "2026-11-12"))  # faltan 6: del 11-13 al 11-18
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 1
    assert txt.splitlines()[1:] == [
        "  eth: 17 días con archivo; FALTAN 7 (2026-11-12, 2026-11-13, 2026-11-14, 2026-11-15, 2026-11-16, "
        "2026-11-17…), el más viejo con 7 días de atraso — ALERTA",
        "  gran5: 18 días con archivo; FALTAN 6 (2026-11-13, 2026-11-14, 2026-11-15, 2026-11-16, 2026-11-17, "
        "2026-11-18), el más viejo con 6 días de atraso — ALERTA"]


def test_faltantes_sin_la_carpeta_del_registro_da_codigo_2(tmp_path):
    """Sin la carpeta (p. ej., corrida fuera del proyecto) no hay informe sino el código 2, también si es un archivo."""
    raiz = tmp_path / "results" / "registro"
    assert dp.faltantes(raiz, hoy=HOY) == (f"No existe {raiz} (¿se corrió fuera de la carpeta del proyecto?).", 2)
    raiz.parent.mkdir()
    raiz.write_text("no soy una carpeta", encoding="utf-8")
    assert dp.faltantes(raiz, hoy=HOY) == (f"No existe {raiz} (¿se corrió fuera de la carpeta del proyecto?).", 2)
    assert dp.declarar(raiz, hoy=HOY) == [] and raiz.read_text(encoding="utf-8") == "no soy una carpeta"


def test_faltantes_salta_carpetas_sin_dias_y_archivos_sueltos(tmp_path):
    """Una carpeta sin ningún .jsonl (vacía o solo con perdidos.txt) no tiene primer día y se salta; los archivos sueltos
    de la raíz (p. ej., aperturas_del_sello.log) no son carpetas del registro."""
    (tmp_path / "vacia").mkdir()
    _carpeta(tmp_path, "solo_perdidos", [], perdidos="2026-11-05  # x\n")
    (tmp_path / "aperturas_del_sello.log").write_text("2026-11-01\n", encoding="utf-8")
    _carpeta(tmp_path, "btc", _sin())
    assert dp.faltantes(tmp_path, hoy=HOY) == (TITULO + "\n  btc: 24 días con archivo", 0)
    assert dp.declarar(tmp_path, hoy=HOY) == []
    assert sorted(p.name for p in tmp_path.rglob(dp.ARCHIVO)) == [dp.ARCHIVO]  # solo el que ya existía


def test_declarar_anota_solo_los_dias_con_14_dias_o_mas_de_atraso(tmp_path):
    """La regla mecánica anota un día sin archivo cuando lleva 14 días o más de terminado (13 aún no; tampoco ayer ni
    hoy), con la cabecera al crear el archivo y la fecha UTC de la declaración. Al día siguiente anota el que cumple."""
    c = _carpeta(tmp_path, "btc", _sin("2026-11-05", "2026-11-06", "2026-11-16"))
    assert dp.declarar(tmp_path, hoy=HOY) == ["btc/2026-11-05"]
    primera = "2026-11-05" + DECLARADO.format("2026-11-20") + "\n"
    assert (c / dp.ARCHIVO).read_text(encoding="utf-8") == dp.CABECERA + primera
    assert dp.perdidos(c) == ["2026-11-05"]
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)  # el de 13 días sigue en alerta, sin el plazo cumplido
    assert codigo == 1
    assert txt.splitlines()[1] == ("  btc: 21 días con archivo, 1 declarados perdidos (2026-11-05); FALTAN 2 "
                                   "(2026-11-06, 2026-11-16), el más viejo con 13 días de atraso — ALERTA")
    # 22:00 de Bogotá del 20 = 21 a las 03:00 UTC: se declara con la fecha UTC
    assert dp.declarar(tmp_path, hoy=pd.Timestamp("2026-11-20 22:00", tz="America/Bogota")) == ["btc/2026-11-06"]
    assert (c / dp.ARCHIVO).read_text(encoding="utf-8") == (dp.CABECERA + primera + "2026-11-06"
                                                             + DECLARADO.format("2026-11-21") + "\n")


def test_declarar_desde_el_primer_archivo_y_nunca_antes_del_inicio(tmp_path):
    """Como el informe: cada carpeta desde su primer archivo, nunca antes del 2026-10-26 (pero el 26 sí)."""
    _carpeta(tmp_path, "nueva", _dias("2026-11-10", "2026-11-18"))
    _carpeta(tmp_path, "vieja", ["2026-10-20", *_dias("2026-10-27", "2026-11-18")])  # sin 10-21 … 10-26
    assert dp.declarar(tmp_path, hoy=HOY) == ["vieja/2026-10-26"]
    assert not (tmp_path / "nueva" / dp.ARCHIVO).exists()
    assert dp.perdidos(tmp_path / "vieja") == ["2026-10-26"]


def test_declarar_no_repite_y_conserva_lo_anterior(tmp_path):
    """Un día ya declarado no se vuelve a anotar; lo que ya había en perdidos.txt se conserva (sin cabecera nueva) y se
    le añade un salto de línea si le faltaba. Una segunda llamada el mismo día no cambia nada."""
    previo = "2026-11-01" + DECLARADO.format("2026-11-16")  # sin salto de línea al final
    c = _carpeta(tmp_path, "eth", _sin("2026-11-01", "2026-11-05"), perdidos=previo)
    assert dp.declarar(tmp_path, hoy=HOY) == ["eth/2026-11-05"]
    esperado = previo + "\n2026-11-05" + DECLARADO.format("2026-11-20") + "\n"
    assert (c / dp.ARCHIVO).read_text(encoding="utf-8") == esperado
    assert dp.declarar(tmp_path, hoy=HOY) == []
    assert (c / dp.ARCHIVO).read_text(encoding="utf-8") == esperado
    assert dp.perdidos(c) == ["2026-11-01", "2026-11-05"]


def test_sin_hoy_usan_la_hora_actual_en_utc(tmp_path):
    """Sin `hoy` (así los llama la CLI) se usa la hora actual en UTC. El resultado no depende de la fecha: la carpeta
    empieza en 2099 y se acepta el día de antes o el de después de la llamada, por si cambia justo entonces."""
    _carpeta(tmp_path, "futura", ["2099-12-31"])
    antes = pd.Timestamp.now(tz="UTC")
    txt, codigo = dp.faltantes(tmp_path)
    nuevos = dp.declarar(tmp_path)
    despues = pd.Timestamp.now(tz="UTC")
    titulos = set()
    for t in (antes, despues):
        anteayer = t.normalize() - pd.Timedelta(days=2)
        titulos.add(f"Registro diario: días sin archivo del 2026-10-26 al {anteayer:%Y-%m-%d} (solo nombres de "
                    "archivo; nunca resultados).")
    assert codigo == 0 and nuevos == []
    assert txt.splitlines()[0] in titulos and txt.splitlines()[1:] == ["  futura: 1 días con archivo"]


def test_nunca_abre_los_archivos_del_registro(tmp_path, vigia):
    """El registro está sellado hasta el 2027-01-19: el módulo solo mira NOMBRES de archivo y perdidos.txt. Ningún
    .jsonl se abre (si se abriera, la vigilancia falla); la vigilancia sí ve abrir perdidos.txt."""
    c = _carpeta(tmp_path, "btc", _sin("2026-11-04", "2026-11-05", "2026-11-16"), perdidos="2026-11-04  # x\n")
    abiertos = vigia()
    assert dp.declarar(tmp_path, hoy=HOY) == ["btc/2026-11-05"]
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 0 and "FALTAN 1 (2026-11-16)" in txt
    assert {"2026-11-04", "2026-11-05", "2026-10-26"} <= dp.presentes(c)
    assert dp.aviso_faltantes("Estudio 49", ["2026-11-16"], HOY).startswith("Estudio 49: faltan 1 días")
    assert dp.ARCHIVO in abiertos and not any(n.endswith(".jsonl") for n in abiertos)


def test_cli_registro_faltantes_imprime_el_informe_y_sale_con_su_codigo(tmp_path, monkeypatch, capsys):
    """`tbot registro faltantes` mira results/registro de la carpeta actual, imprime el informe tal cual y sale con su
    código: 2 sin la carpeta, 0 normal y 1 con ALERTA. Sin --declarar nunca escribe perdidos.txt."""
    monkeypatch.chdir(tmp_path)
    no_existe = "No existe results/registro (¿se corrió fuera de la carpeta del proyecto?).\n"
    assert cli.main(["registro", "faltantes"]) == 2
    assert capsys.readouterr().out == no_existe
    assert cli.main(["registro", "faltantes", "--declarar"]) == 2
    assert capsys.readouterr().out == no_existe and not (tmp_path / "results").exists()
    for nombre in ("declarar", "faltantes"):  # las mismas funciones con el reloj fijo en HOY
        monkeypatch.setattr(dp, nombre, functools.partial(getattr(dp, nombre), hoy=HOY))
    raiz = tmp_path / "results" / "registro"
    _carpeta(raiz, "btc", _sin("2026-11-16"))
    assert cli.main(["registro", "faltantes"]) == 0
    assert capsys.readouterr().out == (TITULO + "\n  btc: 23 días con archivo; FALTAN 1 (2026-11-16), el más viejo "
                                                "con 3 días de atraso\n")
    (raiz / "btc" / "2026-11-05.jsonl").unlink()
    assert cli.main(["registro", "faltantes"]) == 1
    assert capsys.readouterr().out == (TITULO + "\n  btc: 22 días con archivo; FALTAN 2 (2026-11-05, 2026-11-16), el "
                                                "más viejo con 14 días de atraso — ALERTA" + PLAZO + "\n")
    assert not (raiz / "btc" / dp.ARCHIVO).exists()


def test_cli_declarar_anota_y_despues_informa(tmp_path, monkeypatch, capsys):
    """Con --declarar primero aplica la regla mecánica (y dice qué anotó) y después informa: el día con 14 días de
    atraso deja de faltar y el código vuelve a 0."""
    monkeypatch.chdir(tmp_path)
    for nombre in ("declarar", "faltantes"):
        monkeypatch.setattr(dp, nombre, functools.partial(getattr(dp, nombre), hoy=HOY))
    raiz = tmp_path / "results" / "registro"
    _carpeta(raiz, "btc", _sin("2026-11-05"))
    assert cli.main(["registro", "faltantes", "--declarar"]) == 0
    assert capsys.readouterr().out == (
        "Declarado perdido (sin archivo 14 días después de terminar): btc/2026-11-05\n"
        + TITULO + "\n  btc: 23 días con archivo, 1 declarados perdidos (2026-11-05)\n")
    assert dp.perdidos(raiz / "btc") == ["2026-11-05"]
    assert cli.main(["registro", "faltantes", "--declarar"]) == 0  # nada nuevo que anotar
    assert capsys.readouterr().out == TITULO + "\n  btc: 23 días con archivo, 1 declarados perdidos (2026-11-05)\n"


def test_perdidos_en_solo_lista_los_dias_de_la_muestra(tmp_path):
    """Revisión del 2026-12-08: el informe de cada evaluador lista solo SUS días perdidos (los de [desde, hasta)), no
    todos los de perdidos.txt (un día posterior a la muestra puede declararse mientras se espera otro)."""
    (tmp_path / dp.ARCHIVO).write_text("2026-10-20  # x\n2026-10-26  # x\n2026-12-25  # x\n2027-01-18  # x\n"
                                       "2027-01-19  # x\n2027-01-25  # x\n", encoding="utf-8")
    desde, hasta = pd.Timestamp("2026-10-26", tz="UTC"), pd.Timestamp("2027-01-19", tz="UTC")
    assert dp.perdidos_en(tmp_path, desde, hasta) == ["2026-10-26", "2026-12-25", "2027-01-18"]
    assert dp.perdidos_en(tmp_path, desde, pd.Timestamp("2027-01-26", tz="UTC"))[-1] == "2027-01-25"
    assert dp.perdidos_en(tmp_path / "no_existe", desde, hasta) == []


def test_cada_evaluador_lista_solo_los_dias_perdidos_de_su_muestra():
    """Los informes de 16/21, 35, 49, 52, 55 y 58 usan `perdidos_en` con su propia ventana (no `perdidos`)."""
    import inspect

    from tradingbot.research import confirmacion_btc, confirmacion_eth, study49, study52, study55, study58

    for m in (confirmacion_btc, confirmacion_eth, study49, study52, study55, study58):
        src = inspect.getsource(m)
        assert '"dias_perdidos": perdidos_en(' in src and "perdidos(" not in src.replace("perdidos_en(", ""), m.__name__


# --- revisión final del 2026-12-08 ------------------------------------------------------------------------------------

def test_archivos_salta_los_dias_perdidos(tmp_path):
    """Un día perdido cuenta como registrado y sin señales AUNQUE su archivo aparezca después (p. ej., lo escribió una
    copia vieja del repositorio que no veía la línea de perdidos.txt): `archivos` no lo devuelve."""
    c = _carpeta(tmp_path, "btc", ["2026-11-02", "2026-11-01", "2026-11-03"])
    assert [f.name for f in dp.archivos(c)] == ["2026-11-01.jsonl", "2026-11-02.jsonl", "2026-11-03.jsonl"]
    (c / dp.ARCHIVO).write_text("2026-11-02  # x\n2026-11-09  # x\n", encoding="utf-8")
    assert [f.name for f in dp.archivos(c)] == ["2026-11-01.jsonl", "2026-11-03.jsonl"]
    assert dp.archivos(tmp_path / "no_existe") == []
    (c / dp.ARCHIVO).write_text("2026-11-31  # fecha imposible\n", encoding="utf-8")
    with pytest.raises(ValueError):  # a la vista: el evaluador falla (código 1), no lee de más
        dp.archivos(c)


def _cargadores():
    """(carpeta, cargar(raíz), fila(día)) de cada evaluador que lee el registro."""
    from tradingbot.research import confirmacion_btc as cb, confirmacion_eth as ce, study49 as s49, study52 as s52
    from tradingbot.research import study55 as s55, study56 as s56, study60 as s60, study64 as s64, study71 as s71
    from tradingbot.research import study72 as s72

    fin = pd.Timestamp("2027-01-19", tz="UTC")
    t = "{}T10:00:00+00:00".format
    return {
        "16/21": ("btc", lambda r: cb.cargar(r / "btc"),
                  lambda d: {"vela": t(d), "lado": "CALL", "p": 0.56, "umbral_060": False, "ev85": 0.05, "ev87": 0.05,
                             "cuarto_hora": False, "resultado": "gana", "modelo": cb.MODELO}),
        "35": ("eth", lambda r: ce.cargar(r / "eth"),
               lambda d: {"vela": t(d), "lado": "PUT", "p": 0.61, "umbral_060": True, "ev85": 0.1, "resultado": "pierde",
                          "modelo": ce.MODELO}),
        "49/58": ("btc", lambda r: s49.load_signals(r / "btc"),
                  lambda d: {"vela": t(d), "resultado": "gana", "p": 0.56, "umbral_060": False, "modelo": s49.MODELO}),
        "52": ("blitz_eth", lambda r: s52.cargar(r / "blitz_eth"),
               lambda d: {"vela": t(d), "lado": "CALL", "p": 0.58, "ev86": 0.05, "p057": True,
                          "horario_usuario": False, "resultado": "gana", "resultado_iq": None, "modelo": s52.MODELO}),
        "55": ("okx_eth", lambda r: s55.cargar("okx_eth", r),
               lambda d: {"ventana": t(d), "instrumento": f"ETH-{d}", "lado": "Up", "p": 0.56, "ev_accion": 0.05,
                          "resultado": "gana", "fuente": "oficial", "horario_usuario": False}),
        "56": ("okx_btc", lambda r: s56.cargar_senales(r, fin),
               lambda d: {"ventana": t(d), "instrumento": f"BTC-{d}", "lado": "Down", "p": 0.56, "ev_accion": 0.05,
                          "resultado": "gana", "horario_usuario": False}),
        "60": ("okx15_eth", lambda r: s60.cargar(r, fin),
               lambda d: {"ventana": t(d), "instrumento": f"ETH15-{d}", "p": 0.57, "ev_accion": 0.05,
                          "resultado": "gana", "fuente": "oficial", "horario_usuario": False}),
        "64/70/71": ("gran5", lambda r: s64.cargar(r / "gran5", fin),
                     lambda d: {"ventana": t(d), "moneda": "ETHUSDT", "instrumento": f"E5-{d}", "p_gran": 0.6,
                                "p_base": 0.5, "resultado": 1, "fuente": "oficial", "horario_usuario": False}),
        "71 (15 min)": ("gran15", lambda r: s71.cargar15(r / "gran15", fin),
                        lambda d: {"ventana": t(d), "moneda": "ETHUSDT", "instrumento": f"E15-{d}", "p_gran": 0.6,
                                   "senal_gran": True}),
        "72a": ("blitz", lambda r: s72.cargar_blitz(r / "blitz", fin),
                lambda d: {"vela": t(d), "lado": "CALL", "p": 0.56, "resultado": "gana"}),
        "72b": ("gran15", lambda r: s72.cargar_gran15(r / "gran15", fin),
                lambda d: {"ventana": t(d), "moneda": "BTCUSDT", "instrumento": f"B15-{d}", "p_gran": 0.6,
                           "senal_gran": True, "resultado": -1}),
    }


@pytest.mark.parametrize("estudio", ["16/21", "35", "49/58", "52", "55", "56", "60", "64/70/71", "71 (15 min)", "72a",
                                     "72b"])
def test_cada_cargador_ignora_el_archivo_de_un_dia_perdido(tmp_path, estudio):
    """Todos los evaluadores leen el registro con `archivos`: si el archivo de un día declarado perdido aparece igual,
    sus señales no cuentan (la nota 1 de docs/01 dice «sin señales»; antes las contaban y el informe lo listaba como
    perdido)."""
    import json

    carpeta, cargar, fila = _cargadores()[estudio]
    c = tmp_path / carpeta
    c.mkdir()
    for d in ("2026-12-01", "2026-12-02"):
        (c / f"{d}.jsonl").write_text(json.dumps(fila(d)) + "\n", encoding="utf-8")
    assert len(cargar(tmp_path)) == 2
    (c / dp.ARCHIVO).write_text("2026-12-02  # declarado perdido; su archivo llegó tarde\n", encoding="utf-8")
    df = cargar(tmp_path)
    assert len(df) == 1
    t = df.index if isinstance(df.index, pd.DatetimeIndex) else df[[x for x in ("vela", "ventana") if x in df][0]]
    assert [f"{x:%Y-%m-%d}" for x in t] == ["2026-12-01"]


def test_declarar_sigue_con_las_demas_carpetas_si_una_tiene_un_perdidos_invalido(tmp_path):
    """Una fecha imposible en un perdidos.txt detiene SOLO esa carpeta (con «::error::»): las demás declaran igual
    (antes se detenía todo y el flujo lo mostraba como un simple aviso de atraso)."""
    _carpeta(tmp_path, "blitz", _sin("2026-11-04"), perdidos="2026-11-31  # escrito a mano\n")
    _carpeta(tmp_path, "btc", _sin("2026-11-05"))
    _carpeta(tmp_path, "okx_eth", _sin("2026-11-01"))
    avisos: list[str] = []
    assert dp.declarar(tmp_path, hoy=HOY, log=avisos.append) == ["btc/2026-11-05", "okx_eth/2026-11-01"]
    assert len(avisos) == 1 and avisos[0].startswith("::error::") and "blitz" in avisos[0]
    assert (tmp_path / "blitz" / dp.ARCHIVO).read_text(encoding="utf-8") == "2026-11-31  # escrito a mano\n"


def test_faltantes_da_codigo_2_con_un_perdidos_invalido_y_manda_sobre_el_1(tmp_path):
    _carpeta(tmp_path, "a_blitz", _sin(), perdidos="2026-11-31  # escrito a mano\n")
    _carpeta(tmp_path, "b_btc", _sin("2026-11-10"))  # 9 días de atraso: alerta (código 1)
    txt, codigo = dp.faltantes(tmp_path, hoy=HOY)
    assert codigo == 2
    assert "a_blitz: 24 días con archivo — ERROR: " in txt and "tiene una línea inválida" in txt
    assert "b_btc: 23 días con archivo; FALTAN 1 (2026-11-10)" in txt and "ALERTA" in txt
    (tmp_path / "a_blitz" / dp.ARCHIVO).write_text("2026-11-03  # x\n", encoding="utf-8")
    assert dp.faltantes(tmp_path, hoy=HOY)[1] == 1  # reparado: queda solo la alerta


def test_cli_faltantes_distingue_el_error_del_atraso(tmp_path, monkeypatch, capsys):
    """Código 1 = atraso (aviso); 2 = la revisión falló (archivo inválido o cualquier excepción): el flujo los trata
    distinto (antes una excepción salía con 1, igual que el atraso)."""
    monkeypatch.chdir(tmp_path)
    for nombre in ("declarar", "faltantes"):
        monkeypatch.setattr(dp, nombre, functools.partial(getattr(dp, nombre), hoy=HOY))
    raiz = tmp_path / "results" / "registro"
    _carpeta(raiz, "blitz", _sin(), perdidos="2026-11-31  # escrito a mano\n")
    _carpeta(raiz, "btc", _sin("2026-11-05"))
    assert cli.main(["registro", "faltantes", "--declarar"]) == 2
    out = capsys.readouterr().out
    assert "::error::" in out and "Declarado perdido (sin archivo 14 días después de terminar): btc/2026-11-05" in out

    def roto(*a, **k):
        raise RuntimeError("disco lleno")

    monkeypatch.setattr(dp, "declarar", roto)
    assert cli.main(["registro", "faltantes", "--declarar"]) == 2
    assert "::error::Días perdidos: la revisión falló (RuntimeError: disco lleno)." in capsys.readouterr().out
