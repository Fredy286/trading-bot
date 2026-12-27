# Contexto del proyecto (léelo antes de trabajar)

Este archivo es el traspaso desde la sesión en la nube (2026-09-30) al trabajo local. El usuario
(Fredy, Colombia, zona America/Bogota) no es experto en trading ni en programación: explica en
español, sin jerga, y pide confirmación antes de acciones irreversibles.

## Objetivo del usuario

Investigar si se puede anticipar el movimiento de divisas y otros instrumentos (interés inicial:
opciones de 1 minuto con meta de 80 % de acierto), emitir alertas fundamentadas y, solo en una
Fase 2 y bajo condiciones estrictas, ejecutar automáticamente.

## Reglas innegociables (del usuario)

- No prometer tasas de acierto ni inventar probabilidades; si no hay evidencia, decir «sin señal».
- Distinguir acierto de rentabilidad neta (pago, spread, comisiones, deslizamiento, empates).
- Nada de información futura en entrenamiento, selección o simulación.
- No simular haber consultado noticias, operado ni probado integraciones que no se probaron.
- **Nunca operar con dinero real** sin autorización expresa y específica. Hoy: solo simulado/demo.
- Aprender de los errores: documentarlos en `docs/04_registro_de_errores.md`.
- Preferencias: analizar lo existente antes de crear archivos (evitar duplicados); en interfaces,
  paleta de colores coherente (el panel usa neutros pizarra + un acento azul + ámbar para experimental).

## Qué se hizo (todo está en este repositorio)

1. **Fase 1A** — `docs/01_informe_investigacion_fase1a.md`: literatura, fuentes, regulación (SFC),
   hipótesis H1–H7 y protocolo **pre-registrado** (congelado en git antes de ver datos), con la
   Enmienda 1 (HistData en vez de Dukascopy en GitHub) y la Aclaración 1 (criterio estricto del
   periodo bloqueado).
2. **Fase 1B** — estudio con datos reales 2021–2026 ejecutado en GitHub Actions
   (`.github/workflows/research.yml`): 6 instrumentos (EUR/USD, GBP/USD, USD/JPY, AUD/USD, XAU/USD,
   BTC/USDT), horizontes 1/5/15/60 min, 624 hipótesis con Holm, walk-forward trimestral y periodo
   bloqueado 2025-09 → 2026-08 evaluado **una sola vez**. Resultados: `results/dev/`,
   `results/holdout/`, `config/frozen.json`; interpretación en `docs/02_resultados_empiricos.md`.
3. **Fase 1C** — paquete `src/tradingbot/` con CLI `tbot`: datos, investigación, motor de alertas
   (estado «SIN SEÑAL»), monitor de deterioro, notificadores, cuenta simulada, panel web local.
4. **Fase 2** (solo documento) — `docs/03_fase2_intermediarios.md`. Dinero real bloqueado por
   `execution/guard.py`; **no existe** adaptador de órdenes reales (intencional).

## Resultados clave

- Divisas y oro: **SIN SEÑAL** (acierto 50,5–51,3 % a 1 min; se necesita 54,05 % con pago 85 %).
- 80 %: no alcanzable (máximo 59,3 % en subconjuntos pequeños).
- Contado/CFD: nada rentable ni con costos optimistas.
- BTC/USDT 1 min GBM (política B): pasó el periodo bloqueado (56,4 %, EV +0,039) pero solo con
  entrada instantánea y empate reembolsado; con 60 s de retraso EV −0,044. Estado
  `VALIDADO_HOLDOUT` → solo alertas «EXPERIMENTAL — NO OPERAR».
- USD/JPY 1 min: buen resultado en el bloqueado pero NO fue candidata en desarrollo; **no promover**
  (sería sesgo de selección). Solo hipótesis nueva para datos posteriores a 2026-09-01.

## Qué falta (próximos pasos)

1. ~~Instalar y verificar en local~~ **Hecho (2026-10-01/02)**: mismas versiones que la nube, pruebas
   en verde (79 tras las correcciones), demos idénticas. `tbot data probe` desde Colombia: Binance,
   HistData, Yahoo, Deriv y ForexFactory responden; **Dukascopy no** (503 «No server is available»
   y timeouts, del lado del servidor; igual el 2026-10-02). Una auditoría del bucle en vivo halló y
   corrigió 10 fallos que habrían dañado la observación (ítems 11–20) y una revisión final otros 8
   (ítems 22–29). El feed real de Binance se probó con `run_live` (5 ciclos, sin errores).
2. **BTC 1 min con entrada automática (+2 s): se evalúa con datos históricos de 1 s (Enmienda 2), no en
   vivo** — el usuario NO puede dejar el portátil encendido semanas. La observación en vivo se detuvo el
   2026-10-03 (datos en `runtime/live`, sin inspeccionar). La reproducción oficial corre en GitHub
   Actions (`.github/workflows/replay.yml`, se dispara con `[replay]` en el commit) con el modelo
   registrado `config/modelos/BTCUSDT_h1_gbm.pkl` (SHA-256 en `config/observacion_en_vivo.json`) y guarda
   `results/live/verdict.json` y `sensibilidad.json`. Muestra fija 3 500, criterios de la Aclaración 2.
   Solo sería útil para una automatización, que el usuario hoy NO quiere.
   **Resultado (2026-10-04): APRUEBA** — 57,63 % (lím. inf. 55,98 %), EV +0,060 con entrada a +2 s;
   se apaga con el retraso (+10 s ≈ 56,4 %, +30 s no supera). **Verificación adversaria (2026-10-04):
   sin fuga ni errores** (probabilidades y resultados recalculados coinciden al 100 %; placebo 50,3 %),
   pero la ventaja se debilita: después de la muestra fija 54,1 % (EV +0,001), todo el periodo 56,3 %,
   entre semana 54,1 %, fin de semana 58,4 % (*post hoc*). **Estudio 5 pre-registrado** (docs/01):
   datos desde 2026-10-04, entrada +10 s (manual realista); H5a todas las horas (3 500), H5b solo fin
   de semana UTC (2 500), Holm; plazo 2026-12-13. Evaluar con `replay.yml` (`--entry-delay-s 10`)
   cuando haya datos suficientes (~3 semanas). Señales manuales en demo solo si aprueba.
2b. **Decisión del usuario (2026-10-03): señales MANUALES**, con ≥ 1 min de anticipación, en el
   instrumento y la duración más predecibles; formato: hora de apertura en UTC−5, instrumento, duración,
   dirección. Resultados, todos pre-registrados y aplicados mecánicamente (docs/01):
   - Estudio 2 (B_lat60 de la Fase 1B): BTC 15 y 60 min no confirman → SIN SEÑAL.
   - Estudio 3 (flujo de órdenes, perpetuo, cruce BTC/ETH): no mejora → SIN SEÑAL.
   - Estudio 4 (ETH 15 min solo precio, periodo limpio para ETH): 52,87 % → SIN SEÑAL.
   Patrón: ventajas de ~55 % hasta 2025 que desaparecen en el último año. **No emitir señales manuales
   sin un estudio nuevo pre-registrado que confirme.** Martingala descartada (docs/02, 6.1). No hay
   intermediario con API oficial para BTC a 1 min (Deriv: solo multiplicadores; docs/03, 2.1).
   Evaluaciones largas: usar datos históricos o GitHub Actions, nunca el portátil encendido días.
3. **Repetir el estudio con Dukascopy (bid/ask reales)** en local (bloqueado mientras Dukascopy falle):
   `tbot data download --symbols EURUSD,... --source dukascopy` y `tbot research run --source dukascopy`.
   Es un estudio nuevo: registrar enmienda/nuevo pre-registro antes de mirar resultados.
4. Investigar la baja cobertura de HistData 2023 (registro de errores, ítem 10).
5. Feeds en vivo para divisas: requieren cuenta demo con API (Deriv, OANDA, MT5 en Windows o IBKR);
   pedir credenciales al usuario y guardarlas solo en `.env`.
6. Fase 2 solo si algo llega a `VALIDADO` y con autorización expresa del usuario.
7. **Análisis del PDF «El secreto del trading profesional» (2026-10-24)**: `docs/05_...`. El «90 %» de los
   grupos se explica con repeticiones tras perder (al azar: 87,4 % con 2, 93,7 % con 3; EV −0,08) y con
   selección de canales (`scripts/simulacion_grupos_senales.py` → `results/grupos_senales.json`).
   - **Estudio 5:** código listo (`tbot study5-verdict`, `.github/workflows/estudio5.yml`, manual).
     - Enmienda 2026-10-24: Bonferroni α = 0,025 por hipótesis. Cada una se evalúa en cuanto su muestra está
       completa; de las incompletas solo se informa el conteo.
     - **H5a APRUEBA (2026-10-25, run 40160162254):** 56,11 % [54,46 %], EV +0,034, p = 0,0075.
       Entre semana 53,2 %; fin de semana 58,4 % (descriptivo). Con pago 80 % a +10 s, EV +0,009.
       Consecuencia: señales manuales experimentales SOLO en demo (falta construir ese modo y verificar
       el precio, el empate y el pago del intermediario).
     - **H5b APRUEBA (2026-11-15, run 43763624113):** solo fin de semana, 58,16 % [56,22 %], EV +0,064, p = 0,00002
       (muestra de 2 500 hasta el 2026-10-25).
   - **Estudio 6 «zonas»:** pre-registrado (bc97dc0), código congelado (37fdd3f) y ejecutado: **SIN SEÑAL**.
     En BTC las zonas no mejoran el log-loss y bajan el EV (55,61 % → 55,19 %). En EUR/USD empeoran.
   - **Estudio 7 (Kronos, análogos, Kalman, ETH como mejoras del GBM de BTC 1 min):** SIN SEÑAL (2026-10-25).
     Kronos solo 50,03 %. ETH: mejora puntual (57,0 % vs 55,8 %, EV +0,050 vs +0,028), IC incluye 0 →
     hipótesis nueva solo con datos posteriores al 2026-10-26 y pre-registro propio. Kronos lo corre el
     USUARIO (el clasificador bloquea ejecutar código descargado): `~/proyectos/kronos-externo`.
   - **Estudio 8 («Golden BIAS 200» de oro, TradingView):** SIN SEÑAL. Pierde en las 4 versiones, en todas
     las sesiones y en todos los años (contado −0,34 USD/oz; binaria 49,1 %).
   - **Estudio 9 (regla de Facebook: RSI 1D+W sobrecomprado → ventas, 4H, 15M):** SIN SEÑAL, acierta 46–49 %
     en BTC/ETH/oro/EUR.
   - **Estudio 10 (oro + correlación con DXY aproximado + zonas):** SIN SEÑAL (48,2 % / 49,9 %); el filtro
     quita por igual perdedoras y ganadoras. Divisas de HistData descargadas: EUR, JPY, GBP hasta 2025-08.
   - **Estudio 11 (regla de la primera vela: ORB 9:30 NY + FVG + envolvente, 3:1):** SIN SEÑAL en Nasdaq 100,
     S&P 500 y oro (−0,18 / −0,09 / −0,34 R). Instrumentos NSXUSD y SPXUSD (HistData) añadidos; HistData no
     tiene NSXUSD desde 2026-05. HistData también tiene UDXUSD (índice del dólar real), aún sin usar.
   - **docs/07_tradingview.md:** cómo usar TradingView (ideas, paper trading, gráfico BINANCE:BTCUSDT) y
     trampas de su backtest; sus datos NO se pueden usar en procesos automáticos (términos de uso).
   - **Enfoque (2026-10-25, del usuario):** no probar herramientas para copiarlas; DESARMARLAS (datos, lógica)
     y extraer la pieza con información real, validarla fuera de muestra e integrarla. El bot debe vigilar
     TODAS las monedas y elegir la de mayor probabilidad (Estudio 13).
   - **docs/08_conocimiento_y_mejoras.md:** por qué funcionan o fallan las estrategias, disección de cada
     herramienta y propuestas P1–P7. Hallazgo: la ventaja del GBM de BTC 1 min sale sobre todo de `clpos`
     (continuación de la presión del final de la vela: 52,8 % si cierra arriba; 55,4 % con volatilidad baja),
     luego del nivel de volatilidad (`scripts/analisis_importancia_btc.py`). P1 (velas de 1 s dentro del
     minuto) es la propuesta más prometedora.
   - **Estudio 12 (ETH → BTC 1 min):** pre-registrado (b6f22fa); evaluar una sola vez después del 2027-01-18.
   - **Estudio 13 (selector multimoneda BTC/ETH/SOL/BNB/XRP/DOGE/ADA):** NO PASA (falla el criterio 5 por poco:
     EV por operación 0,0418 vs BTC 0,0437), pero el EV por día es 2,8 veces mayor; XRP sola 57,46 % (post hoc).
     Sin confirmación según el pre-registro; cualquier variante es hipótesis nueva solo con datos nuevos.
     Probabilidades por moneda en data/processed/estudio13/.
   - **Estudio 14 (selector por EV diario + XRP sola):** pre-registro 1868a92; SOLO datos 2026-10-26 → 2027-01-18.
   - **Estudio 15 (P1: presión dentro del minuto con velas de 1 s):** PASA el desarrollo (58,56 % vs 56,89 %,
     104 813 vs 51 386 operaciones, EV +0,079 vs +0,048; log-loss +0,0021). Verificación: sin fuga (alineación
     100 %), pero la ventaja extra vive en 1–2 s (+1 s 57,3 %, +5 s 55,3 %, +10 s ≈ 0). Confirmación pre-registrada
     con 2026-10-26 → 2027-01-18. Camino a 57–60 %: entrar en ≤ 2 s (automatización).
   - **Ejecución rápida (docs/03, 2.2, 2026-10-25):** no hay vía legal con API oficial desde Colombia para pago
     fijo de 1 min en BTC. Deriv: BTC/ETH solo multiplicadores (8,2 pb de comisión); Binance Futures 4–10 pb vs
     ventaja de +0,47 pb; Polymarket 5/15 min bloqueada por Coljuegos. Camino: P8 (anticipar la señal al
     segundo 50–55) y ejecución manual rápida en demo.
   - **Estudio 16 (P8: aviso anticipado en el segundo 50/55):** PASA el desarrollo. H16a (s 55, clic +5 s) 57,33 %,
     EV +0,056; H16b (s 50, clic +10 s) 57,00 %, EV +0,050; 5/5 trimestres; reloj de 1 s alineado al 100 %.
     H16b tolera 15 s de demora (55,6 %). Confirmación con 2026-10-26 → 2027-01-18. Es el camino para la
     operación MANUAL: el bot debe avisar en el segundo 50 de cada vela.
   - **Modo de señales anticipadas para DEMO (2026-10-25):** `live/anticipada.py`, panel `/senales`,
     `tbot senal entrenar|vivo`, `scripts/iniciar_senales.sh`. Aviso en el s 50 con sonido, botón «ya hice
     clic» (espacio), bloqueo a los 15 s («TARDE»), diario con referencia de Binance por clic. **Pendiente:**
     `tbot senal entrenar` en cuanto Binance publique el 1m/1s del 2026-10-25 (entrena una sola vez el modelo
     de la confirmación del Estudio 16; config/senal_anticipada.json guarda el SHA-256). El internet del PC
     falla a ratos (DNS): el bucle sigue y reintenta.
   - **Modelo de señales anticipadas CONGELADO (2026-10-26):** `BTCUSDT-anticipada-k50-L10-35b764`, SHA-256 5ebfa485…
     (config/senal_anticipada.json); la demo ya se puede usar con `scripts/iniciar_senales.sh`.
   - **Estudio 17 (Fibonacci «zona dorada» + ICT):** SIN SEÑAL. Zona dorada = azar (50,0/50,4/49,8 % vs 50 %) en
     BTC/oro/EUR; bloque ICT no mejora el GBM de BTC (EV 0,048 → 0,038).
   - **IQ Option (comprobado por el usuario, 2026-10-27):** NO hay BTC/USD a 1 minuto; solo binaria de 15 min y
     «blitz» de 3 min. Registro de errores 41 (se recomendó sin comprobar).
   - **Estudio 18 (aviso anticipado con BTC a 3/5/15 min):** SIN SEÑAL con pago 85 % (54,09 / 54,70 / 54,19 %).
     La ventaja vive en el contrato de 1 min. Con pago ≥ 90 % el equilibrio baja (post hoc): pedir al usuario
     el pago real de su plataforma antes de cualquier estudio nuevo.
   - **Estudio 19 (vencimiento fijo cada 15 min, pago 87 %, entrar R min antes):** ninguna pasa estrictamente;
     R=1 es la única con ventaja (55,42 %, EV +0,033, 7/día; con clic +5 s 58,1 %); R≥2 ≈ 53 %. Demo:
     `scripts/iniciar_senales.sh --cuarto 1 --pago 87` (solo si la plataforma deja comprar con ≥ 1 min).
   - **Estudio 20 (2026-10-27, repetición mes a mes «como si no hubiera pasado», 2025-09 → 2026-10-25):** H20a
     **PASA**: 57,60 % [56,91 %], EV +0,059, 22 129 operaciones, 10 de 14 meses con EV > 0. H20b (cuarto de hora,
     pago 87 %) no pasa (54,9 %, 2 174 ops). Informativo: con p ≥ 0,60, **62,5 %** (5 185 ops) y 59,7 % en
     2024-07 → 2025-08; las señales se concentran en algunos meses. Predicciones en results/estudio20/.
   - **Estudio 21 (pre-registrado):** umbral p ≥ 0,60 con el modelo congelado; confirmación con 2026-10-26 →
     2027-01-18. Demo: `--umbral 0.60` (solo práctica).
   - **Estudio 22 (estrategias de comunidades de binarias: MHI, Milhão, Torres Gêmeas, catalogación, bots de
     GitHub, Bollinger de smart-lab):** 0 de 115 pasan; cuadrantes 50,0 % (igual que el placebo); con 2 gales
     85–89 % de ciclos y EV −0,13 a −0,51. Solo Bollinger nocturno (21–24 UTC) en divisas 54–56 % → candidata P10.
     Catálogo local: data/raw/senales_terceros/CATALOGO_ESTRATEGIAS.md (no versionado).
   - **Estudio 23 (auditoría de 21 canales de Telegram, 55 887 señales extraídas sin cuenta):** ningún canal supera
     el azar; ~20 000 señales publicadas ANTES de la entrada aciertan 49–51 % en la primera entrada. CSV e informe
     en data/raw/senales_terceros/ (no versionado). Pares de HistData 2020–2026 en data/raw/histdata_pares/.
   - **Estudio 24 (ETH y BTC/USDC en los segundos 0–49):** H24a (ETH) no pasa (mejora el log-loss pero baja el
     acierto de la política en los dos periodos). H24b (BTC/USDC) tampoco pasa.
   - **Estudio 25/27 (reversión nocturna en divisas, regla de smart-lab desarmada):** en 24 pares nuevos pasa; con
     precio medio de ticks (bid+ask, HistData) y clic a +10 s, **57,17 %** [56,61 %] en 31 166 ops, CALL/PUT
     simétricos, 6/6 meses; a las 22 UTC, 62,3 %. Con precio bid había un artefacto (CALL 75 % justo tras el cierre
     de NY). Falta: confirmación con datos > 2026-10-25 y que el usuario verifique pares no OTC, vencimiento de
     3 min y pago entre 16:00 y 19:00 de Bogotá. Ticks en data/raw/histdata_ticks_seg/.
   - **Estudio 28 (invierno, 2025-11 → 2026-03):** pasa con ventana UTC fija (56,79 %, 26 832 ops) y con la anclada a NY
     (55,37 %); la regla eligió **UTC fija = 16:00–18:59 Bogotá todo el año**. Hora fuerte: 22 UTC (17:00 Bogotá),
     61,7 % invierno y 62,3 % verano. **Estudio 29 pre-registrado:** confirmación con ticks 2026-10-26 → 2027-01-18
     (H29a ventana entera, H29b solo 22 UTC), una vez, cuando HistData los publique.
   - **Modo en vivo de la reversión nocturna (2026-10-28):** `live/nocturna.py`, panel `/nocturna`, `tbot nocturna`,
     `scripts/iniciar_nocturna.sh`. Usa la API pública de Deriv (sin cuenta; 19 de los 24 pares; precio medio), avisa
     con sonido, registra el clic y mide el resultado de referencia con los ticks de Deriv. Probado en vivo
     (3 avisos, ventana forzada). Dependencia nueva: websocket-client.
   - **Estudio 30 (reversión en otras horas y mercados):** ninguna pasa. Divisas a otras horas 51–54 %; oro, S&P y BTC
     de noche no. La ventaja existe solo a las 21–24 UTC.
   - **Estudio 31 (solidez de parámetros, informativo):** sólida. Superficie suave y monótona (más ancho/largo → más
     acierto); 30/2,5/5 min = 61,3 % (21 302 ops). Enmienda al Estudio 29: H29c (esa casilla). Modo en vivo:
     `--variante fuerte` (5 min), solo práctica.
   - **Estudio 26 (aviso anticipado + umbral p ≥ 0,60 en otras monedas):** solo ETH pasa (653 ops, 58,8 %); XRP, SOL y
     DOGE nunca llegan a p 0,60 con clic a +10 s.
   - **Lección de los Estudios 20–24:** lo único que sube el acierto es **filtrar por confianza** del propio
     modelo (p ≥ 0,60 → ~60–62 %). Sumar variables de terceros, de otros mercados o de canales no lo mejora.
   - **AUTONOMÍA (2026-10-29, pedido del usuario: «no tengo tiempo para pruebas; que el bot mejore solo»; solo
     tiene libres las noches desde las 21:00 Bogotá):**
     - **Registro diario** (`.github/workflows/registro_diario.yml`, 06:40 UTC): `tbot registro pendientes` califica
       solo las señales del día anterior de BTC H16b (Binance) y de la reversión nocturna (Deriv, variantes actual y
       fuerte) → `results/registro/`. Aciertos SELLADOS (`tbot registro resumen` da solo conteos, también después del
       2027-01-19; `--abrir` rompe el sello y queda anotado). Deriv: máx. 1 000 ticks por petición y límite de
       velocidad (se reintenta).
     - **Investigación diaria en la nube:** rutina «Investigación diaria autónoma — bot de trading»
       (trig_01SHKUXWuUNMpszfj8qXRAJQ, 12:00 UTC = 7:00 Bogotá, Opus 5.5, sin conectores): investiga, pre-registra,
       programa, ejecuta (o deja en `config/cola_estudios.txt`), documenta en docs/09 y hace push a la rama.
     - **Cola de estudios** (`.github/workflows/cola_estudios.yml`, 10:00/16:00/22:00 Bogotá): ejecuta solo órdenes
       `tbot research studyNN`, `studyNNconf` o `studyNN --mirada enero|abril|julio` y guarda results/; si una aún no
       se puede evaluar (código 3), la deja en [pendientes] y la repite.
     - La tarea local `investigacion-diaria-trading-bot` quedó PAUSADA (la reemplaza la rutina en la nube).
     - **Vigilancia 24/7 de canales** (`.github/workflows/vigilancia_canales.yml`, cada hora): guarda los mensajes nuevos
       de `config/canales_vigilados.txt` en `results/canales/`; el registro diario los audita con Deriv
       (`tbot canales auditar`, Estudio 32 → `results/auditoria_canales/`; veredicto único el 2027-01-31). **Enmienda 2
       (2026-11-20, error 60):** se descartan señales publicadas después de su hora (antes se pasaban al día siguiente)
       y se leen formatos en varias líneas; reauditoría completa; la lectura original queda en
       `results/auditoria_canales_lectura_original/`.
     - **Integración:** la rutina sube a `claude/rutina-AAAA-MM-DD`; `.github/workflows/integrar_rutina.yml` la reaplica
       sobre la rama principal si pasan las pruebas. El 2026-10-29 la primera rutina recibió 403 al hacer push
       (falta permiso de escritura de la app de Claude en GitHub); en un reintento sí subió: su estudio de «reloj» quedó como **Estudio 33** (aea2c8b), en la cola.
     - **Memoria del bot:** `docs/10_memoria_del_bot.md` (lo aprendido + ideas pendientes con estado).
     - En el horario del usuario (21:00–01:00 Bogotá) funciona el modelo de BTC 1 min (57,6 %; 60,7 % con p ≥ 0,60,
       Estudio 20, descriptivo); la reversión de divisas no (52 % a esas horas, Estudio 30).
   - **Estudios del 2026-10-29 (tarde, sesión local):**
     - **Estudio 33** (variables de «reloj» en BTC, rutina): no pasa (mejora el log-loss, no la política).
     - **Estudio 34** (réplica nocturna 2024-09 → 2025-08): H34a 56,21 %, H34c (5 min) 59,59 %, 12/12 meses: **se replica**.
       Pero H34b (diferencial normal) 53,3 %: la ventaja vive en los minutos de diferencial 3–60× lo normal (60–66 %).
     - **Estudio 35:** modelo congelado de ETH (ETHUSDT-anticipada-k50-L10-02b1e4, SHA 71aaa021…); confirmación tras el
       2027-01-18; en sus primeros días no supera p 0,55 (casi sin señales). ETH ya está en el registro diario.
     - **Estudio 36** (reversión nocturna con precio de Deriv): pasa, 56,35 % (5 min 60,67 %), pero las señales de Deriv y
       de HistData casi no coinciden (dirección igual 46 %): la reversión vive en el precio de cada proveedor.
     - **Estudio 37** (señales de BTC juzgadas con Coinbase): **no pasa**, 52,2 % (p ≥ 0,60: 53,8 %) frente a 57,6 % con
       Binance. **ADVERTENCIA MAYOR:** la ventaja de BTC es en buena parte propia del último precio de Binance.
     - **Estudio 38** (las mismas señales con el precio de BTC del bróker Deriv): **no pasa**, 52,4 % (p ≥ 0,60: 53,2 %).
       Confirma el 37: el modelo de BTC predice el precio de Binance. NO recomendar sus señales para otra plataforma.
     - **Estudios 39–40** (reversión en Deriv a 15 min): el 39 no pasa (53,8 %); el 40 (22 UTC) está pre-registrado, pero
       Deriv **no permite contratos de divisas de menos de 5 h de 21:00 a 23:59 UTC** (consulta del 2026-10-29, ítem 49):
       la reversión nocturna no se puede operar en Deriv. El 40 sigue solo como medida científica.
     - **IQ Option desarmado (capturas del usuario, 2026-10-29 23:06 y 23:15 Bogotá):**
       - BTC se liquida con un **PROMEDIO de bolsas en USDT** (Binance, Bybit, OKX…; compra/venta con 4 decimales), no
         con Binance solo;
       - binaria de BTC: vence cada 15 min, la compra cierra 5 min antes, pago 87 %. **Sin ventaja** (R = 5 del
         Estudio 19: 53,2 %);
       - blitz de BTC: 3 min fijos desde la compra, pago 86 % (equilibrio 53,76 %);
       - **Estudio 41:** las señales de Binance juzgadas con ese promedio aciertan 55,5 %; con p ≥ 0,60, 58,6 % (pasa).
         En bolsas en USDT la ventaja sobrevive; en las de dólares no. Confirmación: Estudio 43.
       - **Estudio 42 (blitz 3 min, 86 %): PASA en desarrollo.** El modelo entrenado con el promedio acierta 55,3 %
         (EV +0,029, 12 de 13 meses); en el horario del usuario, 56,8 % (*post hoc*).
       - **Estudio 47:** 275 velas leídas de 6 capturas: IQ Option ≈ Binance 0,336 + Bybit 0,071 + OKX 0,223 + Gate 0,370
         (error 1,5 USD). Con ese precio el blitz acierta 55,32 % (pasa); octubre 56,3 %. Gate: archivos diarios de
         download.gatedata.org. Enmienda al Estudio 44: H44c (mismo juicio con ese precio). Si Gate no publica un
         día en 5 días, el registro lo graba sin `resultado_iq` (pasó el 2026-11-06; ítem 59).
       - Modelo congelado `BTCUSDT-blitz3-compuesto-0f8694` (config/senal_blitz.json). Confirmación: Estudio 44,
         después del 2027-01-18.
       - **Registro diario del blitz en la nube** (`registro.blitz_day`, desde el 2026-10-26; sellado): Binance y Bybit desde
         sus archivos públicos (sus API están bloqueadas desde EE. UU.), OKX por API y Gate por sus archivos diarios.
       - Demora del clic: 10 s → 55,3 %, 30 s → 54,6 %; el panel blitz dice «aún vale» de 15 a 30 s y «TARDE» después.
       - Modo de práctica: `scripts/iniciar_blitz.sh` → panel /blitz (el mismo `senales.html`, que elige el modo por
         la ruta). Datos en `data/raw/bolsas_usdt/`.
       - Deriv también desarmado (docs/10): cobra la reversión en el pago (tope 81,8 %). Descartado.
     - **Regla nueva:** una señal solo sirve si se calcula con el MISMO precio con el que liquida la plataforma. Antes de
       recomendar cualquier operación real o en demo, verificar la fuente de precio de la plataforma.
     - Horarios de GitHub poco fiables (ítem 46): la integración de la rutina dispara la cola y la vigilancia.
       Deriv entrega como mucho 1 000 velas/ticks por petición y, fuera de su historial, devuelve las de hoy (ítems 47–48).
   - **Estudio 48 (2026-11-04, rutina):** filtro de «racha reciente» del propio GBM de BTC 1 min (operar solo si sus
     últimas 500 operaciones resueltas o las de 7 días aciertan ≥ 54,05 %). Pre-registro 10677d7; en la cola de GitHub.
   - **Estudio 48 (2026-11-05): PASA** (H48a últimas 500, H48b 7 días): tomadas 57,2–57,5 % frente a saltadas 52,9–54,7 %,
     pero la ganancia total casi no cambia (−6 % / +5 %): operar menos con la misma ganancia. **Estudio 49** pre-registrado
     (confirmación con las señales registradas de H16b); `tbot research study49` se niega a correr antes del 2027-01-19.
   - **Estudio 50 (2026-11-07, pedido «más señales y mejor probabilidad»): blitz «continuo» (decidir cada 10 s): NO PASA.**
     8,0 señales/día con 54,7 % frente a 6,9 con 56,8 % del blitz actual; nunca llega a p ≥ 0,60. La ventaja vive en los
     segundos 40–50 de cada minuto (58 %); a mitad del minuto, 51 %. El código del modo continuo se retiró sin usarse.
   - **Estudio 51 (2026-11-07): blitz de ETH PASA** (receta del 42 con datos de ETH): p ≥ 0,57 → 31 señales/día con
     56,9 % (4 bolsas 56,7 %); todas 112/día con 54,9 %; casi no coinciden con BTC; horario del usuario ~4/noche (58,4 %,
     *post hoc*); en meses tranquilos muchas menos (octubre: ETH 10,5/día y 1,4/noche; BTC 0 con p ≥ 0,57). Modelo congelado `ETHUSDT-blitz3-compuesto-5d7319` (config/senal_blitz_eth.json); confirmación:
     **Estudio 52** (enero de 2027; registro diario `blitz_eth`, sellado). Modo: `scripts/iniciar_blitz.sh --eth
     [--telegram]` (decide BTC y ETH a la vez; avisa la de mayor p). **NO aplica a IQ Option (comprobado 2026-11-07 en la
     sesión del usuario): su blitz de ETH es «ETH/USD (OTC)», precio propio (+140 USD, otra dirección).** Blitz con precio
     real en IQ: solo Bitcoin y Solana (cerrados el fin de semana, abren dom 22:00). Activos OTC: nunca.
   - **Estudio 53 (2026-11-07): blitz de Solana NO PASA** (p ≥ 0,57: 55,2 % [52,1 %], 2,6/día; todas 53,7 %). En IQ Option solo
     queda el blitz de BTC (dom 22:00 → vie). `study51.run` admite otra moneda (con sus valores por defecto es el 51). Cierres de otras monedas: `research/bolsas.py`
     (`data/raw/bolsas_usdt/<SÍMBOLO>/`; SOL/XRP/DOGE en descarga, sin OKX aún).
   - **Estudio 54 (2026-11-07): event contracts de OKX «Up or Down 5min» PASAN (H54a ETH, H54b BTC).**
     - Plataforma encontrada tras pedir el usuario «ETH a precio real y vencimiento corto» (docs/03, 2.3).
     - Contrato: índice de OKX (OKX 25 %, Binance 25 %, Bybit 18,75 %, Coinbase 18,75 %, Bitget 12,5 %); partida al
       empezar la ventana; liquidación = media de los 30 cierres de 1 s antes del vencimiento.
     - Costo: se compra antes de la ventana a ~0,52 + comisión del tomador 0,045·P·(1−P) → equilibrio 53,1 %.
     - Aviso anticipado (s 50): ETH 55,9 % [54,9 %], 25,5/día; BTC 56,5 % [55,1 %], 11,5/día; 13/14 meses.
     - La etiqueta reconstruida coincidió 98–100 % con el resultado oficial de OKX. API pública sin cuenta: series,
       libro, resultados (OKX lista 35 días de contratos vencidos, pero a los pocos días les borra el nombre: se
       buscan por su hora de vencimiento, ítem 77).
     - **Estudio 55** (confirmación, 2026-10-26 → 2027-01-18) pre-registrado (1067c6f). Modelos congelados en
       config/senal_okx5_{eth,btc}.json.
     - Modo SIN dinero: `scripts/iniciar_okx.sh --eth --btc --telegram` (panel /okx). Registro diario `okx_eth`/`okx_btc`.
     - **Comprobado en la cuenta del usuario (Brave, 2026-11-07, solo lectura; docs/03, 2.3):**
       - los «Eventos» aparecen (Trade → Eventos y opciones; «Precio de ETH/BTC en 5 min»);
       - para operar exige «Modo de futuros» (no se cambió) y USDT;
       - la demo («Simulación de trading») tiene el libro vacío y otro índice: no sirve;
       - antes de la ventana se compra a 0,51–0,52, pero solo ~13 contratos a 0,52 (minutos antes hay cientos);
         BTC: un lado a 0,55 en 4 de 8 ventanas, ETH: 0,52/0,52 en 8 de 8;
       - OKX retira los precios 1–2 s antes del inicio → el aviso pide comprar antes del segundo 57;
       - la web dice «Al alza»/«A la baja», en hora de Bogotá; las pestañas llevan la hora de CIERRE de la ventana.
     - **Error 56 (corregido):** el modo OKX en vivo con ETH como moneda principal decidía con precios de BTC. El registro
       diario y los modelos congelados no estaban afectados.
     - **Estudio 56 (pre-registro 8c90ebf, 2026-11-08): las señales al precio REAL del libro.**
       - Mide si el libro se inclina en contra de las señales (selección adversa).
       - GitHub graba el libro de ETH y BTC 10/7/5/3 s antes de cada ventana: `.github/workflows/libro_okx.yml` →
         `results/okx_libro/`. Funciona EN CADENA (cada grabación de ~5,8 h lanza la siguiente; un vigía cada hora la
         relanza si se corta), porque el horario de GitHub falló el primer día (ítem 57).
       - Primer día grabado (2026-11-08): ETH sin precio (0,90) 1,5 h seguidas y luego solo 3 contratos a 0,52; BTC
         con un lado > 0,53 en 9 de 69 ventanas. A buen precio solo caben montos de pocos dólares.
       - Política: compra 1 contrato al precio de −10 s si cuesta ≤ 0,53.
       - Miradas: `tbot research study56 --mirada enero` desde el 2027-01-19 (α 0,01) y `--mirada abril` desde el
         2027-04-27 (α 0,04; la principal, potencia ~89 %).
       - OKX no está supervisada por la SFC; podría verse como juego (Coljuegos).
   - **Estudio 57 (2026-11-09, rutina):** ¿la manipulación del cierre de los contratos de 5 min de Polymarket (preprint de
     Stanford/SMU, arXiv 2606.31675) dejó huella en Binance (flujo y reversión en ±10 s de las marcas de 5 min) y empeoró el
     GBM de BTC al entrar en ellas? Pre-registro 8459934, código 01b8835; en la cola de GitHub.
   - **Estudio 57 (2026-11-10): H57a/H57b PASAN, H57c no.** Desde febrero de 2026, más volumen en Binance en los 10 s antes
     de cada marca de 5 min; nuestro GBM no empeoró por eso. *Post hoc*: acierta menos al entrar en :00/:05… (−1–2 pts).
     **Estudio 58** pre-registrado (confirmación con señales registradas de H16b, una vez tras el 2027-01-19; `tbot research study58`).
   - **Búsqueda del 2026-11-10/11 (pedido: «busca más estrategias»; pre-registros 4760414 y ac1cabf):**
     - **Estudio 59 (Polymarket como espejo): NO PASA.** Al abrir cada ventana de 5 min, Polymarket ya cobraba 0,555 por
       el lado de nuestras señales, que acertaban 56,8 % (ganancia +0,014, p 0,10; correlación 0,71). Aviso fuerte de
       selección adversa: la ventaja solo existe frente a quien cotiza sin mirar lo mismo (lo decide el Estudio 56).
       Conjunto kachoio (CC0) en data/raw/polymarket_5m/.
     - **Estudio 60 (OKX 15 min, ETH y BTC):** modelos congelados ETHUSDT-okx15-6a2d32 y BTCUSDT-okx15-765c4c;
       registro `okx15_eth`/`okx15_btc` desde el 2026-10-26 (ETH 7,8/día, BTC 11,4/día). Dos miradas: enero (α 0,01) y
       abril (α 0,04). `tbot okx entrenar --dur 15`; `tbot research study60 --mirada …`.
     - **Estudio 61 (Solana en OKX): NO PASA.** 5 min: 54,27 % [52,26 %], EV +0,011 (p 0,14); 15 min: 53,09 %. Cerrada.
     - **Libro DENTRO de la ventana** (`live/okx_libro_dentro.py`, en la misma cadena de GitHub, `results/okx_dentro/`,
       desde el 2026-11-11): casi nunca hay precios útiles, salvo **BTC 5 min al segundo 60** (diferencial ≤ 0,10 en
       77 % de las ventanas; favorito a 0,60–0,90 con ~10 contratos en 54 %).
     - **Estudio 62 (pre-registro ac1cabf): el favorito dentro de la ventana** (BTC 5 min, segundo 60; sesgo visto en
       Polymarket, *post hoc*). Ventanas del 2026-11-12 al 12-11; evaluación única desde el 2026-12-13
       (`tbot research study62`). Sería operable a mano: un minuto de margen.
   - **EL GRAN BOT (2026-11-11/12, pedido: «juntar todo en un gran bot y mejorar aunque sea poquito»):**
     - Metamodelo logístico mes a mes que combina las opiniones fuera de muestra de nuestros modelos (todas hasta el
       segundo 49). Código: research/study63.py, apilado.py, study66/67.py; live/gran_bot.py.
     - **Estudio 63 (OKX 5 min, 6 opiniones): PASA el desarrollo.** De 40 a 73 señales por día (ETH + BTC) con el mismo
       acierto (55,9 % frente a 56,1 %); ganancia total +71 %; log-loss mejor.
     - **Estudio 65 (10 opiniones): NO PASA** (+87, lím. −8). Se queda con 6.
     - **Estudio 66 (blitz de BTC de IQ Option, 8 opiniones): PASA.** De 36 a 77 por día, 55,3 % igual; ganancia ×2,1.
     - **Estudio 67 (OKX 15 min, 8 opiniones): PASA.** De 14 a 50 por día, 56,9 % → 55,8 %; ganancia ×2,6.
     - **Confirmaciones pre-registradas:** Estudios 64 (bda4760), 68 y 69 (238985c). Las piezas están congeladas
       (`config/gran_bot_okx5.json`, `gran_bot_blitz.json`, `gran_bot_okx15.json`, más los modelos SOL blitz y SOL, XRP
       y DOGE a 1 min). Registros diarios `gran5`, `gran15` y `granblitz` (sellados). Miradas en enero (α 0,01) y abril
       (α 0,04).
     - Error 58: la receta del 35 llevada a XRP y DOGE usaba el tic de BTC; se corrigió antes de usarlos.
     - **Modo de práctica del gran bot (2026-11-21):** `live/gran_vivo.py`, `scripts/iniciar_gran.sh blitz|okx5|okx15` → paneles
       `/gran-blitz`, `/gran-okx5`, `/gran-okx15` (`tbot blitz vivo --gran`, `tbot okx vivo --gran [--dur 15]`). Opiniones en vivo
       idénticas al registro con datos reales del 2026-11-19; prepara en el segundo 35 y decide en ~0,4 s. Error 61 corregido:
       los modos en vivo tomaban la apertura de la primera vela de 1 s aunque estuviera vacía (ahora `anticipada.apertura`).
     - `tbot registro resumen` cuenta también `gran5`, `gran15` y `granblitz` (solo conteos, nunca aciertos; 2026-11-15).
   - **Ronda de mejoras del 2026-11-15 (sesión local; pre-registro ebe2874, código 1c12186):**
     - **Estudio 70:** margen 0 los sábados y domingos UTC en el gran bot de OKX 5 min (desarrollo: las extra dan
       55,18 %, +227, 12/12 meses; réplica con BTC 1 min en 2024-07 → 2025-08). `tbot research study70 --mirada …`.
     - **Estudio 71:** de lunes a viernes, apoyo del gran bot de 15 min al de 5 min (55,06 %, +81). Solo se evalúa si
       pasa el 70.
     - **Enmienda a los Estudios 44, 46 y 68 (horario de IQ Option):** dos tercios de la ganancia de desarrollo del
       blitz salían de horas con IQ cerrado (fin de semana: solo OTC). Se juzgan también en horario abierto
       (`config/horario_iq_blitz.json`, prudente: dom 22:00 → vie 17:00 Bogotá; Fredy puede confirmarlo antes del
       2027-01-12). El panel /blitz ya no avisa fuera de horario.
     - **H5b del Estudio 5: APRUEBA** (58,16 %, EV +0,064; run 43763624113). El fin de semana es más fuerte.
     - Video «Conecta Claude a TradingView» (MCP): sin valor para predecir (docs/06 y docs/07).
   - **Datos alternativos (prompt del usuario, 2026-11-15 → 11-21; docs/11):** redes, posicionamiento de la multitud
     y noticias: **SIN SEÑAL** a 1–15 min (siguen al precio; ninguna fuente de texto sirve en vivo sin cuenta). De las
     creencias de las comunidades, «la tendencia es tu amiga» funciona al revés → **Estudio 72** (pre-registro
     defc48c, código 33e3833): vetos D1 (no seguir la tendencia de 60 min) y D2 (no operar en la apertura de NY). En el
     blitz en horas abiertas de IQ, 54,5 % → 55,9 % (desarrollo). Miradas enero/abril/julio de 2027.
   - **docs/06_ideas_de_otros_traders.md:** catálogo vivo de ideas de terceros probadas, errores típicos,
     estudios sobre traders de redes y lista de señales de estafa. El usuario NO quiere comprar nada: busca
     piezas para pulir el modelo propio. Añadir ahí cada idea nueva.
   - **Evaluadores de las confirmaciones (2026-12-09):** con comando listo 16 (H16b, `study16conf`), 19 (`study19conf`,
     R = 1), 21, 29 (`study29`, ticks de HistData; espera a que HistData publique enero), 35, 49, 52, 55, 56, 58, 60, 62,
     64, 68 (2026-12-14), 69 (2026-12-12), 70, 71, 72, 44 y 46 (2026-12-15), 43 (2026-12-16), 40 (2026-12-17), 12 (2026-12-18), 14 (2026-12-21), 15 (2026-12-22, `study15conf`)
     (todos escritos antes del 2027-01-18; inventario y REGLAS en docs/10). H16a (2026-12-23): SÍ se evalúa con
     `tbot research study16aconf` (receta del modelo H16b con k = 55, L = 5, velas ≤ 2026-10-25; criterios de H16b). El 19 recalcula con Binance y compara con el registro llamando al MISMO `btc_day` con su filtro,
     nunca con los valores redondeados que el registro guarda (docs/04, ítem 67; precisión en docs/01). Revisión
     independiente (2026-12-09 → 12-12; docs/04, ítem 68): sin errores de criterio; pruebas reforzadas en 19, 29, 69, 72
     y en los días perdidos de todos (bordes a mano, «pasa» con un solo criterio en contra, `run()` como la cola).
   - **Estudio 62 (2026-12-13, evaluación única): NO PASA.** 3 924 operaciones; el favorito gana 70,3 % pagando 0,723:
     −0,029 por contrato (OKX bien calibrado al minuto 1). Idea del favorito en OKX cerrada. Ya están todos los evaluadores (el 12 quedó el 2026-12-18: `tbot research study12`; el 14, el 2026-12-21: `tbot research study14`; el 15, el 2026-12-22: `tbot research study15conf`); H16a decidida el 2026-12-23 (`study16aconf`): ya no falta nada antes del 2027-01-18 (44 y 46: `tbot research
     study44` / `study46`, 2026-12-15; 43: `tbot research study43`, 2026-12-16; 40: `tbot research study40`, 2026-12-17).
   - **Revisiones adversarias del 2026-12-05 → 12-08 (docs/04, ítems 62–66; notas comunes al final de docs/01):**
     - el evaluador del 55 se corrigió antes de abrir el registro: intervalo BILATERAL de 97,5 %, como el 54;
     - 49 y 58 ya no evalúan dos veces; con la muestra incompleta solo dan el conteo, y amplían de 7 en 7 días;
     - códigos de salida de TODOS los evaluadores: 0 = ya existen sus resultados; 3 = todavía no (muestra incompleta,
       días sin registrar o, en las miradas, la mirada previa; excepción `SinEvaluar`): la cola deja la orden en
       [pendientes] y la repite; 1 = error (puerta de fecha, «ya se evaluó» en miradas y 62): FALLÓ, corrida en rojo;
     - la cola acepta `studyNN`, `studyNNconf` y `studyNN --mirada enero|abril|julio`; guarda con
       `scripts/guardar_cola.py` (no pisa una evaluación ya subida); si lo evaluado pudo no llegar a la rama, el trabajo
       «guardia» la desactiva; 240 min por orden; «Ejecutar» y «Guardar» van con `exec` (si GitHub corta el paso, la
       orden en curso se detiene) y las órdenes se cuentan con `cola_estudios.py --contar`;
     - **días perdidos (regla mecánica):** un día del registro sin archivo 14 días después lo anota el registro diario en
       `results/registro/<carpeta>/perdidos.txt` (`tbot registro faltantes --declarar`) y cuenta como registrado y sin
       señales (ya no se registra aunque sus datos aparezcan después, y si su archivo aparece igual, ningún evaluador lo
       lee: `dias_perdidos.archivos`). NADIE escribe ese archivo a mano. Todos los informes listan sus días perdidos.
       `tbot registro faltantes` lista los días que faltan (0 normal, 1 atraso, 2 error: el registro diario termina en
       rojo);
     - 16, 21 y 35: filas sin resultado contadas en `sin_resultado`; p ≥ 0,60 con la marca exacta `umbral_060`;
     - libro de OKX: trabajo `relevo` (según la salida `lanzada`; probado en GitHub el 2026-12-08) y
       `tbot okx cobertura` (códigos 0/1/2; alerta también si una serie se queda atrás). Hueco del 2026-12-07: 17 h
       (204 ventanas) por una máquina perdida que GitHub cerró como «cancelled» al vencer su tiempo.
   - **Revisión del 2026-12-19 (sábado):** con el reloj movido (`faketime`) a 2027-01-20/04-28/08-01, todas las pruebas
     pasan. Los modelos congelados son de scikit-learn 1.9.1 (GitHub la usa por Python 3.11; la nube instala 1.10.0, mismas
     probabilidades bit a bit); `tests/test_huella_modelos_congelados.py` avisa si una versión las cambia (docs/04, ítem 73).
   - **Revisión independiente del 2026-12-25 (sesión local; docs/04, ítem 74; nota común 9 de docs/01):** 8
     verificadores (707 errores sembrados) y un juez revisaron los evaluadores de la rutina (12, 14, 15, H16a, 40, 43,
     44/46 y 68): sin errores en hipótesis, α, umbrales ni pruebas; sí dos fallos en la muestra del 43 (tope y final)
     que podían cambiar su veredicto. Precisiones fechadas ANTES del código (9f152b0, c51d97b):
     - horario de IQ con huella SHA-256 (`horario_iq.HUELLA_CONGELADA`); si Fredy lo confirma antes del 2027-01-12, el
       mismo commit fechado cambia el archivo y la huella;
     - 43: tope en la vela del 2027-04-26 (antes, 2027-07-18) y final contado con operaciones con precio compuesto;
     - H16a: tras el 2027-02-02, un día sin publicar = día sin decisiones (2 reintentos; con más de 3 días, error);
     - 40: reintentos de los días vacíos de Deriv.
     `tests/test_huella_configs_congeladas.py` fija el SHA-256 de `config/gran_bot_*.json` y `config/senal_*.json`.
     Regla 6 de docs/10 y lección 23 (datos que faltan: reintentos y tope; entradas congeladas con huella).
     Revisión final: `data.binance.velas_del_zip` (zip o CSV de Binance cortado nunca pasa como datos: 12, 14, 15 y 43
     esperan; H16a, hasta el 2027-02-02) y huella de `config/research.toml`.
   - **Registro diario más firme (2026-12-26, sesión local; docs/04, ítem 76; aclaración del 43 en docs/01, fd422a4):**
     - cada carpeta falla por su cuenta: un archivo dañado (Binance, Bybit, Gate) o un fallo de red queda pendiente; un
       error inesperado también, con la traza: `tbot registro pendientes` da 1 y GitHub queda en rojo DESPUÉS de
       guardar;
     - una respuesta sin datos (error de OKX con HTTP 200, Bybit con solo la cabecera) ya no se escribe como un día sin
       señales; el 43 la espera (3);
     - **un día a medias espera** (menos de 1 397 de 1 440 minutos con todos los datos, o la lista de resultados de OKX
       con error) y a los 10 días se registra con lo que haya, con `::warning::`; también si falta un archivo de los
       días anteriores o está dañado uno del siguiente (ítem 80; nota común 12 de docs/01, 8af0e47). Pruebas:
       `tests/test_dia_a_medias.py`;
     - `tbot registro cruce` (0/1/2): las señales de cada carpeta frente a las que recalcula el gran bot, sin mirar
       resultados (no revisa `nocturna`). El 2026-12-26: 5 851 señales comparables de 8 628, todas iguales. Los
       sábados y el 2027-01-19 antes de la cola;
     - los resultados oficiales de OKX se buscan por la hora de vencimiento, no por el nombre, que OKX borra (ítem 77;
       nota común 10 de docs/01, c7f72cb); lo ya escrito no se toca;
     - **el sello ya no se abre solo el 2027-01-19** (ítem 78; nota común 11 de docs/01, 408517a): `tbot registro
       resumen` da solo conteos siempre; los aciertos, con `--abrir` (queda anotado). La rutina y GitHub nunca lo usan;
     - Gate dañado o sin responder 10 días: el blitz se registra sin `resultado_iq` (ítem 79);
     - el plan del 2027-01-19 (docs/10, 24 órdenes) está revisado: las pone la rutina ese día, sin esperar a Fredy.
   - **Estudio 73 (2026-12-26, pregunta de Fredy: «el largo plazo es más fácil de predecir»; descriptivo, pre-registro
     9d21f12, `tbot research study73`, docs/06 3ab):** cierto a medias. Una bolsa entera sin multiplicador termina arriba
     el 52 % de las compras a 1 día, el 70 % a 1 año y el 89 % a 10 (S&P 500); las divisas, 48–52 % a 1 año. Con
     multiplicador, esperar no salva (BTC ×10: 69 % llega a 0 antes de un año). Dos reglas conocidas no aciertan el mes
     siguiente más que «siempre sube» en 7 de 8 mercados (sin divisas). Ninguna señal.
   - **Estudio 74 (2026-12-26, pregunta de Fredy: ¿es rentable una operación de trading a largo plazo?; descriptivo,
     pre-registro 9badaaf, `tbot research study74`, docs/06 3ac):** depende del cobro por noche. Comprar 1 año sin
     multiplicador: S&P 500 +8 por cada 100 (gana 70 %); divisas, nada. Con multiplicador, ganancia media demostrada en
     4 de 5 índices y en el oro solo con cobro barato (S&P ×10: +46, pero 43 % en 0); con el de IQ Option (10,6 % al
     año en índices, 16 % en acciones y fondos), a 1 año solo en Bitcoin, por pocos años de compra. Apostar a que baja,
     nada. Tres de cinco suposiciones no se cumplieron. La tarifa de índices del pre-registro estaba mal (docs/04, ítem
     81): `--informativo` la corrige. Ninguna señal.
   - **Estudio 75 (2026-12-26, sesión local; pre-registro a6ac5bd, código 128e433):** opción de 15 min de IQ Option en ETH y
     BTC, comprada 6–19 min antes de vencer (H75a ETH, H75b ETH fin de semana, H75c BTC; equilibrio 53,48 %). **Aún sin
     correr:** usa `data/processed/` de la PC; una sola corrida en sesión local (`tbot research study75`), no en la cola.
   - **Cuándo se abre el registro sellado (decisión de Fredy, 2026-12-26): al terminar enero**, en una sesión local con
     Fredy y con TODAS las órdenes de enero terminadas (docs/10). Antes, nadie usa `--abrir`.
   - **Pendientes:** auditor de señales de terceros y gestión/diario para la demo.

## Cómo trabajar aquí

- Rama de trabajo: `claude/festive-cray-n1yfb3` (aún sin fusionar a `main`).
- Pruebas: `pytest -q`. Demo: `tbot alerts demo` y `tbot alerts demo --planted-edge --experimental`.
- No cambiar `config/research.toml` ni reinterpretar resultados ya vistos; cualquier estudio nuevo
  se pre-registra primero (commit con fecha) y se evalúa en datos no usados.
- Todo en UTC internamente; mostrar en America/Bogota.
- PC del usuario: Ubuntu 26.04 (desde 2026-10-12; Windows 11 queda en arranque dual). Proyecto en `~/proyectos/trading-bot`, entorno `.venv` (Python 3.14): `.venv/bin/tbot`, `.venv/bin/pytest -q`. Observación en vivo + panel: `scripts/iniciar_observacion.sh` (Ctrl+C detiene ambos; en Windows era `iniciar_observacion.bat`).
