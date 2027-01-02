# Bitácora de investigación diaria

Bitácora automática (tarea `investigacion-diaria-trading-bot`): cada día se anota qué se buscó, qué se halló
(con fuente) y qué evaluaciones se acercan. Solo se investiga y se propone; no se ejecutan estudios ni se miran
datos posteriores al 2026-10-25 (reservados para los Estudios 12, 14 y 15).

## 2026-10-26

**Temas buscados:** (1) flujo de órdenes y predictibilidad de BTC a segundos/minutos; (2) adelanto entre
mercados (spot/perpetuo/otras bolsas); (3) estacionalidad por hora y regímenes de volatilidad en BTC a 1 min.
Rotar mañana a: financiación / interés abierto / liquidaciones y deterioro de estrategias.

**Hallazgos**

1. *«The Quarter-Hour Effect»* (preprint arXiv, jul-2026). Datos: operaciones de 6 perpetuos de Binance.
   Mecanismo: ráfagas de volumen y volatilidad en los minutos «redondos» (1, 5, 15 min) por algoritmos
   (las operaciones se vuelven menos «redondas» en esos momentos). Dice que el retorno de apertura es
   predecible fuera de muestra y que el desbalance de órdenes en la apertura del cuarto de hora predice 4–12 h;
   los desbalances de 1 y 5 min casi no predicen. Tamaño del efecto: NO se pudo leer (solo el resumen);
   costos no mencionados. Fuente: https://arxiv.org/abs/2607.09426 (versión completa no leída:
   https://arxiv.org/html/2607.09426v2). Evidencia: preprint, sin revisión de pares.
   - ¿Se puede probar? Sí, con velas de 1 min/1 s de Binance (periodo ≤ 2026-10-25).
   - Hipótesis comprobable (para un futuro pre-registro): ¿la dirección de la vela que arranca en minuto
     :00/:15/:30/:45 (o la presión `clpos` de la vela anterior) se comporta distinto al resto de minutos?
     Es decir, añadir al GBM la variable «minuto del reloj (mod 5, mod 15)» y comparar log-loss fuera de
     muestra (walk-forward trimestral, periodo limpio). Cautela: el efecto ya reportado es a 4–12 h, no a 1 min.
2. *Polymarket–Binance (OpenMarket)* (preprint, 2026): los precios de Polymarket reaccionan a grandes
   movimientos de Binance tras ~347 ms de mediana; los autores no hallan ventaja operable fuera de muestra.
   Fuente: https://arxiv.org/pdf/2607.26245. Confirma lo que ya sabíamos: lo que se adelanta es del orden de
   milisegundos, fuera del alcance de una entrada manual; sin pieza nueva para el bot.
3. Estacionalidad horaria de BTC (Quantpedia, blog sobre datos horarios de Gemini 2015–2022):
   https://quantpedia.com/the-seasonality-of-bitcoin/ — rendimientos distintos por hora y mejores en días de
   alta volatilidad, pero es *backtest dentro de muestra* sin prueba fuera de muestra: tratar como pista, no
   como evidencia. Útil solo como idea de variable (hora UTC × régimen de volatilidad); el modelo ya usa
   volatilidad. Estudio de apoyo sobre momentum intradía de BTC (liquidez, no información):
   https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/
   (solo leído el resumen del buscador).

**Qué NO hay:** ningún estudio serio con resultados fuera de muestra a 1 min para BTC con costos. Las cifras de
la búsqueda (p. ej. R² de 0,094 a 1 s con desbalance de órdenes, arXiv 2308.14235) son de ajuste dentro de muestra
a 1–10 s y no se pueden operar con un clic manual.

**Propuesta del día (la única que merece atención):** variable de «minuto del reloj» (mod 5 / mod 15) para el
GBM de 1 min, solo como hipótesis nueva pre-registrada y evaluada con datos ≤ 2026-10-25 en desarrollo, y
confirmada después con los datos nuevos. Prioridad baja frente a P1/P8 (ya en marcha).

**Pendientes con fecha**
- H5b del Estudio 5: la muestra de fines de semana debería completarse con el fin de semana del 25-oct;
  lanzar «Estudio 5» en GitHub Actions con `end` = 2026-10-26 (lo hace la sesión principal con Fredy; no ejecutado aquí).
- Estudios 12, 14 y 15 (confirmación): evaluar una sola vez después del 2027-01-18.
- `tbot senal entrenar`: pendiente en cuanto Binance publique el 1m/1s del 2026-10-25.

## 2026-10-27

**Temas buscados:** (1) liquidaciones e interés abierto como predictores de corto plazo en BTC; (2) deterioro
de estrategias (*alpha decay*) en cripto de alta frecuencia; (3) efecto de la hora de pago de la financiación
(*funding*) de los perpetuos sobre el precio, el volumen y el spread. Rotar mañana a: validación fuera de muestra
(métodos) y regímenes de liquidez en divisas/oro.

**Hallazgos**

1. *Liquidaciones e interés abierto:* **nada nuevo que sirva.** Lo que aparece son noticias y blogs de
   vendedores que cuentan casos después de ocurridos (p. ej. el interés abierto subió de ~38 000 a ~47 000
   millones USD antes de la caída del 10-oct-2025), sin ninguna prueba fuera de muestra:
   https://whale-alert.io/stories/b18701fb9e3a7e/Weeks-of-rising-leverage-falling-exchange-supply-preceded-Oct-10-2025-19B-Bitcoin-long-liquidation-early-warning-signs-to-watch ;
   https://blog.amberdata.io/leverage-liquidations-the-31b-deleveraging (umbral del 5 % de
   liquidaciones/interés abierto, sin validar). Confirma lo de docs/08 (1.3): sirven para horas o días, no
   para 1 min, y no hay historial gratuito evento a evento.
2. *Deterioro de estrategias:* sin estudio serio nuevo para cripto a segundos/minutos. Lo más cercano:
   - T-KAN para libro de órdenes (preprint arXiv 2601.02310): mide cómo cae la capacidad de predicción al
     alargar el horizonte, pero con datos de libro tipo acciones, no cripto. https://arxiv.org/pdf/2601.02310
     (solo leído el resumen del buscador).
   - Un informe informal en un repositorio (26 monedas, datos horarios): las estrategias que mejor salían
     dentro de muestra fueron las que más empeoraron fuera de ella. Es un blog técnico, no evidencia:
     https://gitea.com/botdoggy42/exploring-backup/src/branch/master/sr_shitcoin/STRATEGY_COMPARISON.md
   Lección ya incorporada en el proyecto (McLean y Pontiff, docs/08 1.2): por eso se confirma con datos nuevos.
3. *Hora de pago de la financiación* — Ruan y Streltsov (Cornell), *Perpetual Futures Contracts and
   Cryptocurrency Market Quality/Microstructure* (documento de trabajo; resumen en blog de la universidad,
   feb-2025, sin revista indicada). Datos: Huobi (que suspendió perpetuos en 2021), Binance, OKEx, KuCoin,
   Bibox. Mecanismo: el volumen y el spread del **contado** forman una «U» dentro del ciclo de 8 h: más altos
   cerca de la hora del pago y más bajos en medio. No mide rendimientos ni dirección; **no da tamaños del
   efecto** en la página leída. Fuente: https://business.cornell.edu/centers/?p=5984 (el artículo completo no se leyó).
   - ¿Se puede probar? Sí: Binance 1 min/1 s trae volumen y número de operaciones; la hora del pago en
     BTCUSDT perpetuo es 00:00, 08:00 y 16:00 UTC (dato a verificar en la documentación de Binance para todo el
     periodo, porque algunos contratos cambiaron a ciclos de 4 h).
   - Por qué podría importar al bot: la ventaja vive en la continuación de la presión del final de la vela y
     es más fuerte con volatilidad baja (docs/08, sección 2). Si cerca del pago hay más volumen y más spread,
     la presión puede ser más «ruidosa» (rebote entre compra y venta) o más «informada»; no se sabe el signo.
   - Hipótesis comprobable (para un futuro pre-registro, no ejecutada): añadir al GBM de 1 min la variable
     «minutos hasta el próximo pago de financiación» (0–479) y su interacción con `clpos`, y probar si baja el
     log-loss fuera de muestra (walk-forward trimestral con datos ≤ 2026-10-25), más confirmación con datos
     nuevos. Conviene agruparla con la variable de «minuto del reloj» (mod 5/15) de ayer en **una sola familia
     de variables de reloj**, para no multiplicar pruebas. Expectativa honesta: SIN SEÑAL o efecto < 0,5 puntos.

**Propuesta del día:** familia «reloj» (minuto mod 5/15 + minutos hasta el pago de financiación) como una
sola hipótesis nueva, prioridad baja frente a la confirmación de P1/P8. No se propone nada de liquidaciones.

**Pendientes con fecha**
- **H5b del Estudio 5: sigue sin evaluarse** (solo existe `results/estudio5/verdict.json` del 2026-10-24).
  Con el fin de semana del 25-oct la muestra debería llegar a 2 500: lanzar «Estudio 5» en GitHub Actions con
  `end` = 2026-10-26 (lo hace la sesión principal con Fredy; no ejecutado aquí).
- Estudios 12, 14, 15 y 16 (confirmación): evaluación única después del 2027-01-18.
- El modelo de señales anticipadas ya quedó congelado el 2026-10-26 (pendiente de ayer, cerrado).

## 2026-10-28

**Temas buscados:** (1) liquidez y reversión en divisas después del cierre de Nueva York (base de P10);
(2) métodos de validación fuera de muestra (validación cruzada purgada, Sharpe deflactado, probabilidad de
sobreajuste); (3) predictibilidad de muy corto plazo y regímenes de liquidez en oro. Rotar mañana a:
cambios de régimen de volatilidad en cripto (fines de semana, noticias macro) y adelanto oro ↔ dólar.

**Hallazgos**

1. *Krohn, Mueller y Whelan, «Foreign Exchange Fixings and Returns Around the Clock»* (documento de trabajo
   del Banco de Canadá 2021-48; no es revista revisada por pares). PDF leído:
   https://www.bankofcanada.ca/wp-content/uploads/2021/10/swp2021-48.pdf . Ya estaba citado en docs/02 para
   los *fixings*; lo nuevo hoy es lo que dice **para P10 (reversión nocturna)**:
   - Datos: 9 divisas del G10 contra el dólar, 1999–2019, datos intradía (versiones previas a 5 min) y flujo
     de órdenes de una plataforma entre bancos.
   - Mecanismo: los bancos que dan liquidez acumulan inventario y lo cubren; cuando hay poca capacidad de
     riesgo, el precio se pasa y luego vuelve (reversión). Es el mismo mecanismo que proponemos para P10.
   - Tamaño: ~2,5 pb por día alrededor de los *fixings* (ventanas de horas), t de 4,5 a 11,7; sin costos
     rinde, con costos «la mayor parte de la ganancia desaparece» (según los autores).
   - Dato útil: **las reversiones son más fuertes cuando la volatilidad previa es alta** (lo contrario que
     en BTC 1 min, donde la continuación es más fuerte con volatilidad baja).
   - Además, entre el cierre de Nueva York y el *fixing* de Tokio (9:55 en Tokio = 00:55 UTC) el dólar tiende
     a subir; es una deriva lenta de horas, no sirve para 3 min.
   - Fuente complementaria (CME, 2026, «When FX futures pause»): describe que los bancos reducen riesgo al
     cierre de su libro y muchos proveedores de liquidez se retiran. **No se pudo leer** (tiempo de espera
     agotado): https://www.cmegroup.com/news/2026/when-fx-futures-pause.html

   **Aviso práctico importante para P10 (no es un resultado, es calendario):** el Estudio 27 usó abril →
   septiembre, todo con horario de verano de Nueva York, cuando el cierre de Nueva York es a las 21 UTC. Su
   mejor hora fue las 22 UTC (una hora después del cierre). **El 2026-11-01 Nueva York vuelve a su horario de
   invierno**: el cierre pasa a las 22 UTC (17:00 de Bogotá, que no cambia de hora). Si el efecto va ligado al
   cierre de Nueva York, la «mejor hora» se correría a las 23 UTC (18:00 de Bogotá) en todo el periodo de
   confirmación (2026-10-26 → 2027-01-18). La regla pre-registrada usa 21–24 UTC fijo y cubre ambas horas, así
   que **no hay que cambiarla**; pero:
   - en la demo no conviene concentrarse en las 17:00 de Bogotá por lo visto en verano;
   - el resultado de la confirmación puede salir algo distinto por esta causa, y conviene saberlo de antemano.

   **Hipótesis comprobable (para un futuro pre-registro, no ejecutada):** «la reversión nocturna se ancla al
   cierre de Nueva York, no a la hora UTC». Prueba: con HistData de los 24 pares de 2021 → 2026-03 (incluye
   varios inviernos y veranos; nada posterior al 2026-10-25), comparar el acierto por «horas desde el cierre de
   Nueva York» frente a «hora UTC». Segunda pieza, del documento: ¿la reversión es mayor con volatilidad del
   día anterior alta? Ambas como una sola familia, con Holm, y confirmación con datos nuevos.

2. *Validación fuera de muestra (validación cruzada purgada combinatoria, Sharpe deflactado, probabilidad de
   sobreajuste):* **nada nuevo.** Solo explicaciones de manual y páginas de herramientas, ningún método nuevo de
   2025–2026. El proyecto ya usa lo esencial (pre-registro, walk-forward, periodo bloqueado, Holm/Bonferroni,
   registro de pruebas; docs/01 y docs/08 1.2 ya citan a Bailey y López de Prado). Fuentes:
   https://en.wikipedia.org/wiki/Purged_cross-validation ; https://www.luxalgo.com/library/concept/probability-of-backtest-overfitting/
   (blog de vendedor). Una idea menor: llevar un conteo total de hipótesis probadas en los Estudios 1–27 para
   reportarlo junto a cada «pasa» (cuántas cosas se probaron antes de encontrar esta).

3. *Oro a muy corto plazo:* **nada que sirva.** Solo comentarios de TradingView del tipo «barrido de
   liquidez» (sin pruebas) y una tesis de pregrado con datos diarios
   (https://eprints.umm.ac.id/id/eprint/25133/). Coincide con los Estudios 8, 10 y 17: sin señal en oro.

**Propuesta del día:** solo una, de prioridad media porque toca P10, la pieza que pasó el desarrollo: estudio
nuevo «horas desde el cierre de Nueva York» + volatilidad previa, con datos de divisas hasta 2026-03. Antes de eso,
lo más útil es que Fredy anote en la demo la hora de Bogotá de cada señal nocturna desde el 1-nov.

**Pendientes con fecha**
- **H5b del Estudio 5: sigue sin evaluarse** (solo hay `results/estudio5/verdict.json` del 2026-10-24). Lanzar
  «Estudio 5» en GitHub Actions con `end` = 2026-10-26 (sesión principal con Fredy; no ejecutado aquí).
- **2026-11-01:** cambio de horario de Nueva York (ver hallazgo 1).
- Confirmación del Estudio 27 (P10): cuando HistData publique los ticks de nov-2026 → ene-2027 (sale cada mes),
  una sola vez con datos 2026-10-26 → 2027-01-18.
- Estudios 12, 14, 15, 16 y 21 (confirmación): evaluación única después del 2027-01-18.

## 2026-10-29 (autónoma)

**Preparación:** la cola de estudios (`config/cola_estudios.txt`) estaba vacía: no había resultados sin documentar.
Este entorno **no llega** a data.binance.vision, api.binance.com ni histdata.com (el proxy rechaza la conexión), y
no hay datos locales; tampoco se pudieron abrir arxiv.org ni cryptoslate.com. Por eso el estudio de hoy se deja
en la cola de GitHub Actions.

**Temas buscados:** (1) regímenes de volatilidad de BTC y fines de semana a alta frecuencia; (2) liquidez y
diferencial en divisas alrededor del cambio de día de las 17:00 de Nueva York (base de P10); (3) dependencia de
los retornos de 1 min según volatilidad, hora y desbalance de órdenes; (4) comportamiento del precio alrededor
de la financiación de los perpetuos (00/08/16 UTC). Rotar mañana a: noticias macro programadas en divisas y
adelanto oro ↔ dólar.

**Hallazgos**
1. *Volatilidad de BTC por día y hora:* nada nuevo y útil para 1–15 min. De Nicola (Ledger, 2021,
   https://ledger.pitt.edu/ojs/ledger/article/view/213) halla autocorrelación negativa a 1–4 h, no a 1 min;
   Karim y otros (IRFA 2024, https://ideas.repec.org/a/eee/finana/v96y2024ipas1057521924005490.html) estudian
   la relación retorno–volatilidad de 1 min a diario. Un informe de industria citado por Blockworks
   (https://blockworks.co/news/bitcoins-price-predictable-study) dice que el viernes es más volátil; sin método
   verificable. Leído solo el resumen del buscador.
2. *Cambio de día en divisas (17:00 NY):* solo páginas de brókeres y foros (p. ej.
   https://blackbull.com/en/education-hub/understanding-roll-over-and-widening-spreads-2,
   https://financefeeds.com/bidfx-research-finds-liquidity-gap-in-fx-markets-between-4-pm-and-6-pm-est/): el
   diferencial se abre varios pips unos minutos (de 5 min a 1 h según el relato) porque los bancos reinician
   sus motores de precios. **Ninguna fuente mide si el precio revierte después.** Para P10 confirma el riesgo
   práctico ya anotado: en la demo, mirar el diferencial real del bróker justo después de las 17:00 NY.
3. *Reloj de cuarto de hora en cripto:* Kim y Hansen (preprint, julio 2026, https://arxiv.org/abs/2607.09426,
   **no leído completo**; ya citado el 2026-10-26) y un resumen de prensa (https://cryptoslate.com/?p=559513,
   **no se pudo abrir**): el volumen y el movimiento se concentran en los minutos :00/:15/:30/:45, sobre todo en
   sus primeros 10 s, y el efecto sigue al quitar las horas de financiación. Las páginas de brókeres confirman
   la financiación de Binance a las 00, 08 y 16 UTC (p. ej. https://www.sharpe.ai/funding-rates/exchange/binance).

**Estudio del día — Estudio 33 (pre-registro aea2c8b, código a1598a3):** la «familia de reloj» propuesta el
26 y el 27 de octubre, en una sola hipótesis. Al GBM de BTC 1 min (el de los Estudios 7 y 13) se le añaden 8
variables de calendario del minuto que se opera: ¿es :00/:15/:30/:45?, ¿múltiplo de 5?, su fase dentro del
cuarto de hora, ¿es en punto?, minutos hasta la financiación, ¿es la hora de financiación o los 5 min siguientes?
Pasa solo si mejora el log-loss (IC 95 % > 0) y el EV de la política en el desarrollo (2022-01 → 2025-08) y,
además, en la verificación (2025-09 → 2026-09). Datos solo hasta 2026-09. **No ejecutado aquí** (sin acceso a
Binance): orden `tbot research study33` en la cola; GitHub Actions la corre a las 10:00, 16:00 o 22:00 de Bogotá.
Expectativa declarada: sin señal o < 0,5 puntos.

**Nota técnica:** los Estudios 25, 27, 28, 30 y 31 no tienen comando `tbot research studyNN` (se ejecutaron por
otra vía), así que la cola no puede repetirlos; el Estudio 33 sí lo tiene y descarga sus propios datos.

**Incidencia de subida:** el primer intento de push recibió 403 (sin permiso de escritura). En un reintento el permiso
ya funcionaba, pero mientras tanto la sesión principal había usado el número 32 (auditoría prospectiva de canales) y
pedía subir a `claude/rutina-AAAA-MM-DD`. Se rehízo todo sobre la rama actual como **Estudio 33** (antes de ejecutar
nada) y se subió a `claude/rutina-2026-10-29`; `integrar_rutina.yml` lo lleva a la rama principal si pasan las pruebas.

**Pendientes con fecha**
- **2026-10-30:** documentar el resultado del Estudio 33 en docs/01 (tabla + veredicto), docs/08 (P12) y
  CLAUDE.md. Si la orden falla en Actions, revisar el registro del flujo «Cola de estudios».
- **2026-11-01:** cambio de horario de Nueva York (sin cambios en la regla de P10: ventana UTC fija).
- H5b del Estudio 5: sigue sin evaluarse (sesión principal con Fredy).
- Estudios 12, 14, 15, 16, 19, 21 y 29 (confirmación): evaluación única después del 2027-01-18.

**Para Fredy**
- Hoy busqué si la hora exacta del reloj (los minutos :00, :15, :30, :45 y la hora en que se pagan las
  financiaciones) ayuda a adivinar el siguiente minuto de BTC. Un estudio reciente dice que en esos minutos
  hay ráfagas de movimiento.
- Dejé la prueba escrita y congelada (Estudio 33). La corre GitHub sola hoy; aquí no hay acceso a Binance.
- Espero honestamente que no cambie nada; si mejora, habría que confirmarlo con datos nuevos.
- Para las señales nocturnas: justo después de las 17:00 de Nueva York los brókeres abren el diferencial; en la
  demo fíjate si el precio salta en esos minutos.
- No cambió nada en el bot ni en las señales.

### 2026-10-29 (autónoma, segunda ejecución)

Tema del jueves: reversión nocturna en divisas. Una segunda ejecución de la rutina diseñó un estudio (réplica de la
reversión nocturna en 2024-09 → 2025-08, un año que nunca se miró con precio medio, y un filtro de «diferencial
normal»). Al ir a subirlo vio que la primera ejecución ya había integrado el Estudio 33 (reloj). Por la regla de
**un estudio nuevo al día**, no se subió: quedó como idea 5 en docs/10, con el diseño completo y sin ningún dato real
visto (solo una prueba con datos inventados, que dio ~50 %, como debe). Incidente anotado en docs/04 (ítem 45).

Fuentes del mecanismo (el diferencial se abre tras las 17:00 de Nueva York): CME, «When FX futures pause» (2026),
https://www.cmegroup.com/articles/2026/when-fx-futures-pause.html (no se leyó completo; resumen del buscador);
BidFX según https://financefeeds.com/bidfx-research-finds-liquidity-gap-in-fx-markets-between-4-pm-and-6-pm-est/
(prensa del sector: de 16:00 a 18:00 EST pasa menos del 0,6 % del volumen diario).

**Para Fredy:** nada cambia hoy. La próxima prueba de la reversión nocturna ya está diseñada: repetirla en otro año y
comprobar que no sea un efecto de los minutos en que el bróker abre el diferencial.


## 2026-10-30 (autónoma)

Tema del viernes: canales de señales.

**Estado de la vigilancia (Estudio 32):** el flujo de captura sí corre (última captura 2026-10-30 05:37 UTC, 12
canales). La auditoría con precios aún no ha juzgado ningún día: el registro diario del 29 corrió antes de que hubiera
un día completo, y el del 30 (06:40 UTC) todavía no aparece en la rama a las 12:15 UTC (horarios de GitHub poco
fiables, ítem 46). `tbot canales tabla` está vacía; no hay nada que leer, y de todos modos no habrá veredicto antes
del 2027-01-31.

**Lectura a mano de lo capturado (sin precios):** de 12 canales, solo **2** dan señales verificables con las reglas
del pre-registro: gotraderssinaisfree (63 señales con entrada entre el 29 y el 31 de octubre) y QuotexSignalfreee (14).
Los demás publican casi todo en OTC (PocketSignalsM15 100 %, PocketOptionSignalsM5 ~90 %), solo resultados después de
la hora (GavinVIPResults, PocketSignalsM1, pocket_option_signals6), pares que Deriv no tiene (quotexsignals2814:
USD/COP) o no publican desde antes del 29 (Unidos, QuotexSignalsM1). Además aparecieron dos fallos de lectura:
el texto se cortaba a 500 caracteres y las listas fechadas publicadas tarde se movían al día siguiente.
→ **Enmienda 1 del Estudio 32** (a35670a, antes de auditar ningún día) y su código con pruebas; registro de errores 50.

**Búsqueda de canales nuevos:** sin resultado útil. Desde este entorno no se abren t.me ni los directorios de canales
(tlmtr.io): «host no permitido». Las búsquedas web solo devolvieron copiadores de señales para MetaTrader y
denuncias de estafas con canales de binarias (p. ej. https://www.forexpeacearmy.com/community/threads/binary-options-investment-scam-on-telegram.62568/post-348346,
https://forums.babypips.com/t/scam-alert-usdjpy-master-telegram-channel/883700; solo resúmenes del buscador). No se
añadió ningún canal: no se pudo comprobar que publiquen antes de la entrada ni que no sean OTC.

**Estudio nuevo:** ninguno (no había material que lo justificara).

**Pendientes con fecha**
- 2026-10-31: comprobar que el registro diario auditó el 29 y el 30 (`results/auditoria_canales/dias_auditados.txt`).
- Sesión local con Fredy: buscar 3–5 canales nuevos con listas NO OTC fechadas (t.me sí abre desde su PC).
- 2026-11-01: cambio de horario de Nueva York (la ventana nocturna es UTC fija: sin cambios).
- Estudios 12, 14, 15, 16, 19, 21 y 29: evaluación única después del 2027-01-18; canales: 2027-01-31.

**Para Fredy**
- Hoy revisé los canales de señales que el bot vigila cada hora. De 12, solo 2 publican señales que se puedan
  comprobar (con hora antes de entrar y sin OTC). Los otros publican OTC o solo «ganamos» después.
- Arreglé dos fallos antes de que contaran: se cortaban las listas largas y algunas señales se juzgaban el día
  equivocado. Todavía no se ha juzgado ninguna señal, así que nada cambia en los resultados.
- No pude buscar canales nuevos: desde la nube no se abre Telegram. Si me pasas nombres de canales que publiquen
  listas de divisas normales (no OTC), los agrego.
- El bot y las señales no cambiaron.


## 2026-10-31 (autónoma)

Tema del sábado: robustez y calidad.

**Tarea previa (paso 0.4):** el Estudio 33 (variables de «reloj») estaba en [hechas] desde el 2026-10-29 con su
resultado en `results/estudio33/`, pero nunca se había documentado en docs/01. Quedó documentado mecánicamente:
**NO PASA** — el log-loss mejora en desarrollo y verificación, pero el EV de la política baja (0,0437 → 0,0435;
verificación 0,0408 → 0,0395). El cuarto de hora parecía fuerte en desarrollo (57,9 %), pero en el último año baja a
55,2 % con un IC del EV que incluye 0. Actualizados docs/08 (P12) y docs/10 (idea 1, cerrada).

**Flujos de GitHub (consultados con la API de Actions a las ~12:20 UTC):** todos los últimos en verde. Vigilancia de
canales: última captura 2026-10-31 09:32 UTC. Cola de estudios: corrió a las 09:16 UTC (sin pendientes). Pruebas:
verdes en los 5 últimos commits. Registro diario: el último es el del 2026-10-30 13:28 UTC (registró el 29 y auditó
los canales del 29); el de hoy todavía no había corrido (está programado a las 06:40 UTC y GitHub lo viene lanzando
unas 7 h tarde, ítem 46). No es una falla: `tbot registro pendientes` recupera los días que falten.

**Revisión de código (fugas de futuro, unidades de tiempo, zonas horarias), en Estudios 41, 42, 47, `live/blitz.py`,
`live/registro.py`, `live/nocturna.py` y Estudio 32:**
- Sin fugas de futuro: las variables del compuesto usan solo cierres hasta t − 1; la purga entre ajuste y calibración
  cubre los 5 min de la etiqueta; la probabilidad de empate se estima con 5 min de retraso.
- Horario del usuario bien convertido (21:00–01:00 Bogotá = 02:00–06:00 UTC). HistData (velas y ticks) usa EST fijo
  sin horario de verano: +5 h es correcto todo el año. La ventana nocturna en vivo es UTC fija (Estudio 28): el cambio
  de hora de Nueva York de mañana (2026-11-01) no la mueve.
- Corregido (ítem 51): la referencia en vivo del blitz juzgaba el empate con otra regla que el estudio. Impacto mínimo.
- Anotado (ítem 52): la vela de las 23:59 UTC queda sin resultado en el registro diario (1 de 1 440 minutos; hasta hoy
  ninguna señal cayó ahí). No se tocaron los archivos sellados.
- Riesgo menor: la vigilancia de canales usa desfases horarios fijos. GavinVIPResults está en −5; si su hora fuera la
  de Nueva York, hasta hoy era −4. Ese canal solo publica resultados después de la hora (no aporta señales
  verificables), así que no cambia nada; revisar si algún día publica señales.

**Estudio nuevo:** ninguno (el tema del día es revisar, no probar estrategias).

**Pendientes con fecha**
- 2026-11-01: confirmar que el registro diario registró el 30 y el 31 (`results/registro/btc/`) y auditó los canales.
- 2026-11-01 (domingo): resumen semanal para Fredy y repriorizar docs/10.
- Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44 y 46: evaluación única después del 2027-01-18; canales: 2027-01-31.

**Para Fredy**
- Hoy revisé que todo lo automático esté funcionando: sí funciona (captura de canales, cola de estudios y pruebas).
- La prueba del «reloj» (minutos :00/:15/:30/:45) no mejora el bot: parecía buena hasta 2025 y en el último año no.
- Arreglé un detalle pequeño en el modo blitz: cómo decide un empate. No cambia las señales.
- Mañana cambia la hora en Nueva York; la ventana de divisas usa hora fija, así que no se mueve.
- El bot y las señales no cambiaron.



## 2026-11-01 (autónoma)

Tema del domingo: resumen semanal y repriorizar docs/10.

**Comprobaciones:** sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado
(el Estudio 33 se documentó ayer). Registro diario (API de Actions): 4 ejecuciones, todas en verde; la última,
2026-10-31 13:00 UTC, registró hasta el 30 de octubre. El 31 entrará con la ejecución de hoy (GitHub la lanza ~6 h
tarde, ítem 46; `tbot registro pendientes` recupera los días que falten). Conteos (sin aciertos, sello hasta el
2027-01-19), 26 → 30 de octubre: BTC 170 señales (7 con p ≥ 0,60; 6 de cuarto de hora), **ETH 0**, nocturna 927
(fuerte 377; 22 UTC 314). Canales: 12 vigilados; auditados el 29 y el 30.

### Resumen de la semana (2026-10-26 → 2026-11-01)

**Qué se aprendió**
1. **El precio manda.** Las señales de BTC solo funcionan con el precio de Binance o de un promedio de bolsas en USDT.
   Con Coinbase (52,2 %) o con el BTC de Deriv (52,4 %) se pierden (Estudios 37–38).
2. **IQ Option desarmado:** liquida BTC con un promedio con pesos (Binance 0,34, Gate 0,37, OKX 0,22, Bybit 0,07;
   Estudio 47, leído de 275 velas de capturas). Su binaria de 15 min no tiene ventaja; su **blitz de 3 min (pago 86 %)
   sí la tiene en desarrollo: 55,3 %** frente al 53,8 % necesario (Estudios 42 y 47). Modelo congelado y modo de práctica.
3. **Reversión nocturna de divisas:** se replica en otro año (Estudio 34), pero vive en los minutos con diferencial
   muy abierto; Deriv no deja operar en esas horas y cobra la reversión en el pago → no operable allí.
4. **No funcionan:** variables de reloj (33), ETH/USDC como ayuda a BTC (24), estrategias de «ChatGPT» (45), los
   indicadores clásicos y los canales de Telegram auditados.

**Qué está en marcha (automático)**
- Registro diario de señales (BTC, ETH, nocturna), sellado hasta el 2027-01-19.
- Vigilancia de 12 canales cada hora y su auditoría (veredicto el 2027-01-31).
- Cola de estudios y esta rutina diaria.

**Próximas fechas**
- 2027-01-19: evaluación única de las confirmaciones (Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44 y 46) y
  apertura del registro.
- 2027-01-31: veredicto de los canales (Estudio 32).

**Repriorización de docs/10:** primero, el precio de la plataforma (blitz con el precio reconstruido); segundo,
verificar en la demo el precio, el empate y el pago del blitz (necesita a Fredy); luego traders verificados y canales.
ETH baja de prioridad (0 señales en 5 días). Las ideas cerradas quedan en su propia tabla para no repetirlas.

**Estudio nuevo:** ninguno (domingo de resumen).

**Pendientes con fecha**
- 2026-11-02: confirmar que el registro del 31 de octubre y del 1 de noviembre quedó guardado.
- Sesión local con Fredy: anotar precios de entrada del blitz en la demo (`tbot blitz comparar`) y buscar canales no OTC.

**Para Fredy**
- Esta semana el bot aprendió que lo más importante es usar el MISMO precio que tu plataforma.
- Descubrimos cómo calcula IQ Option el precio de BTC (un promedio de 4 bolsas).
- Con ese precio, el «blitz» de 3 minutos acierta 55 % en el pasado; hace falta 54 % para no perder. Es poco margen
  y falta confirmarlo con datos nuevos en enero.
- Si quieres ayudar: en la demo, anota el precio de entrada de algunas operaciones blitz; así comprobamos el precio.
- Las divisas de noche no se pueden operar en Deriv. El bot y las señales no cambiaron hoy. Solo demo.

## 2026-11-02 (autónoma)

Tema del lunes: literatura y microestructura. Pregunta concreta, ligada a la idea 0 de docs/10: ¿qué bolsa marca
primero el precio de BTC, y eso deja anticipar un promedio de bolsas como el de IQ Option?

**Comprobaciones:** sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y lo hecho ya está documentado.
Registro diario: hay archivos hasta el 2026-10-31 (BTC, ETH y nocturna; el 31 fue sábado, sin divisas). El del
1 de noviembre entrará con la ejecución de hoy (GitHub la lanza tarde, ítem 46). Conteos (sin aciertos, sellado):
nocturna 927 señales en 6 días registrados; ETH 2 señales, ninguna con p ≥ 0,60. Vigilancia de canales: última
captura 2026-11-02 10:54 UTC.

**Búsquedas** (solo vi los resúmenes del buscador; alphaxiv.org, research-api.cbs.dk y coinapi.io no abren desde este
entorno, así que las cifras no están comprobadas en el original):
- Artículo de SSRN (2024), Binance frente a Coinbase: Binance lidera la formación del precio, y la integración entre
  las dos se rompe a frecuencias muy altas (resumen del buscador).
- Resumen de arXiv 2506.08718 (alphaxiv.org/overview/2506.08718v1): la «participación informativa» de Binance se
  acercaría a 0,9996 entre 2023-09 y 2024-09. Sin verificar en el original.
- Tesis de la CBS, «High Frequency Lead Lag Relationships in The Bitcoin Market»
  (research-api.cbs.dk/ws/portalfiles/portal/59795067/…): con datos tick a tick, algunas bolsas siguen a otras con
  hasta 15 s de retraso.
- Tutorial de CoinAPI (coinapi.io/tutorials/analyzing-lead-lag-effects-between-exchanges-flat-files): entre Binance y
  OKX no hay líder claro a 1 s. Es un tutorial, no un estudio revisado.
- Tesis del MIT (dspace.mit.edu/handle/1721.1/121626): había oportunidades de arbitraje en el 0,03–40 % de los
  intervalos de 5 s, según la moneda y la pareja de bolsas.

**Lectura:**
- Encaja con los Estudios 37, 38 y 41. Las bolsas en USDT copian a Binance en segundos, y por eso la ventaja
  sobrevive en ellas; las bolsas en dólares tienen su propio ruido.
- Pero el retraso entre bolsas es de **segundos**. El modelo decide en el segundo 50 con cierres de 1 min hasta t − 1,
  así que ese retraso ya se agotó. El modelo del blitz ya tiene `c_disp` (Binance − compuesto).
- Un estudio con más variables de «qué bolsa va adelantada» en velas de 1 min sería relleno con expectativa casi nula.
  Con velas de 1 s de otras bolsas sería otro asunto, pero exige descargas grandes que la nube no alcanza.
- La pieza útil es otra: si **el precio de IQ Option va atrasado** unos segundos frente a Binance (el Estudio 47 lo
  sospechó), lo que Binance hizo en esos segundos anticiparía el precio del blitz. Eso solo se mide con la hora al
  segundo y el precio de IQ Option. Queda como idea 1b en docs/10 (sesión local, junto con `tbot blitz comparar`).

**Estudio nuevo:** ninguno. No lo forcé: la literatura no da una hipótesis que se pueda probar con datos de 1 min, y
la versión al segundo necesita datos de IQ Option que solo el usuario puede capturar.

**Pendientes con fecha**
- 2026-11-03: confirmar que el registro del 1 y del 2 de noviembre quedó guardado.
- Sesión local con Fredy: anotar, al segundo, la hora y el precio de entrada de algunas operaciones blitz en la demo
  (ideas 1 y 1b).
- Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44 y 46: evaluación única después del 2027-01-18; canales: 2027-01-31.

**Para Fredy**
- Hoy leí resúmenes de estudios sobre qué bolsa de bitcoin «marca» el precio: casi siempre es Binance, y las demás la
  siguen con unos segundos de atraso.
- Eso explica por qué nuestras señales funcionan con bolsas parecidas a Binance y no con otras.
- Idea para cuando tengas un rato en la demo: anota la hora exacta (con segundos) y el precio de entrada de algunas
  operaciones blitz. Si IQ Option va atrasado frente a Binance, eso podría ser una ventaja extra.
- Hoy no hice ninguna prueba nueva: no había ninguna que valiera la pena. El bot y las señales no cambiaron. Solo demo.

## 2026-11-03 (autónoma)

Tema del martes: estrategias de otras personas con historial verificado (idea 2 de docs/10). Meta: cuentas concretas
con historial largo y desarmar su estilo.

**Comprobaciones:** sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado.
Registro diario: archivos hasta el 2026-11-01 (BTC, ETH y nocturna); el del 2 de noviembre entrará con la ejecución de
hoy (GitHub la lanza tarde, ítem 46). Conteos (sin aciertos, sellado): nocturna 927 señales en 7 días registrados
(fuerte 377; 22 UTC 314). Vigilancia de canales: última captura 2026-11-03 10:45 UTC.

**Búsquedas** (solo resúmenes del buscador; darwinex.com, mql5.com, ideas.repec.org y thegodfunded.com no abren desde
este entorno, así que no pude leer ninguna cuenta concreta ni los textos completos):
- Apesteguia, Oechssler y Weidenholzer, *Copy Trading* (Management Science, 2020;
  https://bse.eu/research/publications/copy-trading): ver y poder copiar a los que ganan **aumenta la toma de riesgo**;
  quienes copian heredan el riesgo (o la suerte) del copiado.
- Estudio de 2018 sobre social trading (QREF 70, https://ideas.repec.org/a/eee/quaeco/v70y2018icp160-171.html): sin
  rentabilidad anormal tras costos para ninguna estrategia de copia.
- Asesores de futuros (J. Futures Markets 2010): persistencia a 3 meses que desaparece en el mejor y el peor cuartil.
- ZuluTrade (https://forexop.com/signals/zulutrade): avisos para proveedores con 100 % de ganadoras y tope de 700 pips de
  pérdida flotante: el acierto «perfecto» suele ser martingala u operar sin stop.
- Empresas de fondeo (https://www.tradeinformer.com/prop-weekly/what-ftmo-tells-us-about-prop-firm-finances): en más de
  100 000 cuentas de 10 empresas, ~7 % cobra algo. FTMO no publica qué parte de sus clientes cobra.

**Lectura:** nada nuevo que probar. Refuerza la sección 3b de docs/06 (añadida la 3c): los historiales «verificados» se
eligen por supervivencia y el acierto alto suele esconder riesgo. Para desarmar una cuenta real hace falta su CSV
completo de operaciones, que solo se puede bajar en una sesión local.

**Estudio nuevo:** ninguno. No lo forcé: sin datos de operaciones de una cuenta concreta no hay regla que pre-registrar.

**Pendientes con fecha**
- 2026-11-04: confirmar que el registro del 2 y del 3 de noviembre quedó guardado.
- Sesión local con Fredy: anotar precios de entrada del blitz en la demo (ideas 1 y 1b); si quiere, bajar el CSV de
  2–3 cuentas verificadas de Myfxbook/Darwinex con ≥ 3 años para desarmarlas (idea 2).
- Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44 y 46: evaluación única después del 2027-01-18; canales: 2027-01-31.

**Para Fredy**
- Hoy busqué traders con historial verificado que acierten mucho. Los estudios dicen lo mismo de siempre: son muy pocos.
- Copiar a quien va ganando hace que corras más riesgo, no que aciertes más; tras costos, nadie gana copiando en promedio.
- En las empresas de fondeo (FTMO y parecidas) solo ~7 de cada 100 cobran algo.
- No pude abrir cuentas concretas desde la nube. Si un día quieres, bajamos juntos el historial completo de alguna.
- Hoy no hice ninguna prueba nueva. El bot y las señales no cambiaron. Solo demo.

## 2026-11-04 (autónoma)

Tema del miércoles: mejorar el modelo de BTC 1 min (o el de ETH).

**Comprobaciones:** sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado.
Registro diario con archivos hasta el 2026-11-03 en BTC, ETH, nocturna y blitz (el del 2 y el 3 de noviembre quedaron
guardados). Conteos (sin aciertos, sellado): blitz 73 señales en 9 días (p ≥ 0,57: 47; horario del usuario: 8).
Vigilancia de canales: última captura 2026-11-04 06:06 UTC. Desde este entorno, Binance (data.binance.vision y la API)
sigue bloqueado (403 del proxy), así que el estudio se ejecuta en GitHub Actions.

**Idea del día:** las dos palancas que han movido el acierto son filtrar por confianza y usar el precio exacto de
liquidación (docs/10). Del precio ya hay mucho; de la confianza solo se ha probado la probabilidad del modelo
(p ≥ 0,60). Pero la ventaja va por épocas: se concentra en algunos meses (Estudios 20 y 41). Si el acierto del modelo
persiste de una semana a otra, su **acierto reciente ya conocido** sería otra forma de confianza. En la literatura es
el «meta-etiquetado» (López de Prado, *Advances in Financial Machine Learning*, 2018, cap. 3; no leí el texto, solo lo
cito como origen) o «operar la curva de capital», con resultados mixtos en foros. No estaba probado aquí (busqué en
docs/).

**Estudio 48** (pre-registro 10677d7, código en otro commit, en la cola de GitHub): con el GBM de BTC 1 min del Estudio
33, se opera solo si el acierto de las últimas 500 operaciones ya resueltas (H48a) o el de los últimos 7 días (H48b)
llega al equilibrio (54,05 %). Debe ganar en desarrollo (2022-01 → 2025-08, con intervalo por semanas) y repetirse en
verificación (2025-09 → 2026-09). Datos hasta 2026-09: nada reservado. Expectativa: dudosa.

**Pendientes con fecha**
- 2026-11-05: documentar el resultado del Estudio 48 (results/estudio48/) según su pre-registro.
- Sesión local con Fredy: anotar precios de entrada del blitz en la demo (ideas 1 y 1b de docs/10).
- Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44 y 46: evaluación única después del 2027-01-18; canales: 2027-01-31.

**Para Fredy**
- Hoy probé una idea nueva para el modelo de bitcoin: «si el bot viene acertando, seguir; si viene fallando, parar».
- Es lo que hace mucha gente con su racha. Lo dejé escrito antes de mirar datos, para no engañarnos.
- La prueba corre sola en GitHub; mañana sabremos si sirve o no.
- El bot y las señales no cambiaron. Solo demo.

## 2026-11-05 (autónoma)

Tema del jueves: mejorar la reversión nocturna en divisas. Antes, la tarea obligatoria: documentar el Estudio 48.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes.
- Cola: `study48` hecha el 2026-11-04 12:24 UTC, sin documentar → documentada hoy.
- Registro diario: archivos hasta el 2026-11-03. La corrida programada de hoy aún no había arrancado a las 12:15 UTC.
  En los días anteriores arrancó entre las 14:00 y las 16:30 UTC (horarios de GitHub poco fiables, ítem 46): normal.
- Conteos sellados (sin aciertos): BTC 583 señales en 9 días, nocturna 1 375, blitz 73, ETH 13.
- Vigilancia de canales: última captura 2026-11-05 10:45 UTC.

**Estudio 48 (resultado, aplicado mecánicamente): H48a y H48b PASAN.**
- Con el filtro, las operaciones tomadas aciertan 57,2–57,5 % y las saltadas 52,9–54,7 % (desarrollo y verificación).
- La diferencia es de +2,3 a +4,5 puntos, con el intervalo por semanas lejos de 0.
- El acierto de una semana se parece al de la siguiente (correlación 0,36–0,40).
- Sin fuga de futuro: la racha solo usa operaciones resueltas antes de la apertura de la vela.
- La trampa que encontré: la «ganancia por día» del informe compara días distintos (ítem 53 del registro de errores).
  Con totales, la ganancia casi no cambia (desarrollo −6 %, verificación +5 %). El filtro sirve para operar menos con
  la misma ganancia; no es una ventaja nueva.

**Estudio 49 (nuevo, el único del día):**
- Confirmación del filtro con las señales que la nube ya registra del modelo congelado H16b (2026-10-26 → 2027-01-18).
- Pasos: pre-registro (commit propio), código y pruebas en otro commit (`tbot research study49`).
- El código se niega a correr antes del 2027-01-19 (sello del registro). No va a la cola.
- Potencia declarada ~45 %. El blitz queda fuera: tiene muy pocas señales.

**Tema del jueves (búsqueda breve):**
- No encontré un estudio riguroso nuevo sobre la reversión a las 17:00 de Nueva York.
- Lo más cercano: Krohn, Mueller y Whelan, borrador de la conferencia AEA 2020
  (https://benny.aeaweb.org/conference/2020/preliminary/paper/2dedYfDH). Según el resumen del buscador:
  - a esa hora el diferencial es máximo y el volumen mínimo;
  - los vaivenes intradía son reales, pero cuesta ganar con ellos tras costos.
  - No leí el texto completo.
- Encaja con el Estudio 34: la reversión vive en los minutos de diferencial abierto. Nada nuevo que probar hoy.
- Las páginas de brókeres con cifras («4–12 veces el diferencial») no dicen su método; no las uso.

**Pendientes con fecha**
- Sesión local con Fredy: anotar precios de entrada del blitz en la demo (ideas 1 y 1b de docs/10).
- Después del 2027-01-18: evaluar una sola vez los Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46 y 49.
- Canales: veredicto el 2027-01-31.

**Para Fredy**
- La idea de ayer funcionó en los datos viejos: cuando el bot de bitcoin viene fallando, conviene parar un rato.
- Así se aciertan más operaciones (cerca de 57 de cada 100), pero se gana casi lo mismo en total: se opera menos.
- No es una ventaja nueva; sirve para cansarse menos y arriesgar menos en las malas semanas.
- Dejé escrita la prueba de verdad con datos nuevos; se hace en enero, una sola vez.
- El bot y las señales no cambiaron. Solo demo.

## 2026-11-06 (autónoma)

Tema del viernes: canales de señales.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado.
- Vigilancia de canales: corre (última captura 2026-11-06 06:34 UTC, 12 canales).
- Auditoría con precios (Estudio 32): días juzgados del 2026-10-29 al 2026-11-04.
- Registro diario: archivos hasta el 2026-11-04 (el del 5 aún no llega a las 12:15 UTC; horarios de GitHub, ítem 46).
  Conteos sellados (sin aciertos): BTC 632 señales en 10 días (p ≥ 0,60: 46), ETH 14, nocturna 1 575 (fuerte 600).

**Tabla descriptiva `tbot canales tabla` (sin veredicto antes del 2027-01-31):**

| Canal | Señales | Verificadas | Acierto 1.ª entrada | Límite inf. 95 % | p frente al azar |
|---|---|---|---|---|---|
| QuotexSignalfreee | 141 | 94 | 56,4 % | 46,3 % | 0,13 |
| gotraderssinaisfree | 63 | 58 | 48,3 % | 35,9 % | 0,65 |

Lectura: ninguno se distingue del azar todavía (los dos intervalos incluyen 50 %); con 94 señales eso es lo esperable
aunque hubiera ventaja. Lo nuevo: **gotraderssinaisfree no publica señales desde el 2026-10-31**; lo capturado del 3 y
el 5 de noviembre es solo publicidad (tarjetas y registro en Quotex). En la práctica queda un solo canal verificable,
así que el veredicto del 2027-01-31 tendrá poca potencia.

**Búsqueda de canales nuevos:** sin resultado útil. t.me sigue sin abrir desde este entorno (curl sin respuesta). Dos
búsquedas web: apareció el canal vfxAlert_binarysignals (https://t.me/s/vfxAlert_binarysignals/1029), pero según el
resumen del buscador sus estrategias son de «Pocket Option OTC» (no pude abrir la página): no sirve. El resto fueron
listas de advertencia de estafas (https://brokerlistings.com/scams/signals-telegram) y foros de denuncias
(https://www.forexpeacearmy.com/community/tags/telegram-scam/). No se añadió ningún canal.

**Estudio nuevo:** ninguno (no había material que lo justificara; no fuerzo uno).

**Pendientes con fecha**
- Sesión local con Fredy: buscar 3–5 canales con listas NO OTC fechadas (t.me sí abre desde su PC) y anotar precios de
  entrada del blitz en la demo.
- Después del 2027-01-18: evaluar una sola vez los Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46 y 49.
- Canales: veredicto único el 2027-01-31.

**Para Fredy**
- Revisé los canales de señales que el bot vigila. De los dos que se pueden comprobar, uno acierta 56 de cada 100 y el
  otro 48, pero con tan pocas señales eso todavía no se distingue de lanzar una moneda.
- Uno de los dos dejó de publicar señales el 31 de octubre: ahora solo pone publicidad.
- No encontré canales nuevos que sirvan (desde la nube no abre Telegram). Si ves canales con listas de divisas
  normales (no OTC) y con la hora antes de entrar, pásame el nombre.
- El bot y las señales no cambiaron. Solo demo.

## 2026-11-07 (autónoma)

Tema del sábado: robustez y calidad.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y lo hecho ya documentado.
- `git fetch` avisó de una «actualización forzada» de la rama principal: era solo el clon superficial de este
  entorno (la referencia vieja 14ff9e7, del 2026-10-31, sí está en la historia actual). Nada se reescribió.
- Registro diario: 11 días seguidos (2026-10-26 → 11-05), sin huecos. Conteos sellados (sin aciertos): BTC 651
  señales, nocturna 1 809 (fuerte 687), blitz 84 (p ≥ 0,57: 52).
- Vigilancia de canales: captura de hoy (07:02 UTC). Unidos no publica desde el 2026-11-01 y gotraderssinaisfree
  desde el 11-05 (solo publicidad, ver el 11-06). Auditoría con precios hasta el 2026-11-05.
- Pruebas: todas en verde.

**Revisión de código (Estudio 49, la confirmación del filtro de racha):** coincide con su pre-registro (racha solo con
señales resueltas 3 min antes, bootstrap por semanas ISO con semilla 12345, criterios y ampliación). Fallo hallado:
no comprobaba que el registro tuviera todos los días antes de su evaluación única. Si se lanzaba el 19 de enero antes
de que llegara el archivo del 18, se gastaba con datos incompletos. Arreglado: se niega a correr si falta algún día
(ítem 54 del registro de errores; nota de procedimiento en docs/01, sin tocar criterios). Prueba nueva.

**Estudio nuevo:** ninguno (sábado de revisión; no fuerzo uno).

**Pendientes con fecha**
- Sesión local con Fredy: precios de entrada del blitz en la demo (ideas 1 y 1b de docs/10) y canales no OTC.
- Después del 2027-01-18: evaluar una sola vez los Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46 y 49,
  comprobando antes que no falte ningún día de datos.
- Canales: veredicto único el 2027-01-31.
- Mañana (domingo): resumen semanal.

**Para Fredy**
- Hoy revisé que todo lo automático siga funcionando: el registro diario y la vigilancia de canales van bien.
- Encontré y arreglé un descuido: la prueba de enero del «filtro de racha» podía correr con un día de datos faltante.
  Ahora espera a tener todos los días.
- No hubo estudio nuevo. El bot y las señales no cambiaron. Solo demo.

## 2026-11-08 (autónoma)

Tema del domingo: resumen semanal y repriorizar docs/10.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado (33 y 48).
- GitHub Actions: las últimas 25 ejecuciones en verde (pruebas, registro diario, cola, vigilancia de canales y la
  primera grabación del libro de OKX, 2026-11-08 05:29 UTC → `results/okx_libro/2026-11-08_0529.jsonl`).
- Registro diario (conteos sellados, sin aciertos): BTC 672 señales en 12 días (p ≥ 0,60: 47), ETH 15 (p ≥ 0,60: 0),
  nocturna 1 809 en 13 días (fuerte 687), blitz BTC 84 (p ≥ 0,57: 52), blitz ETH 470 (p ≥ 0,57: 176),
  OKX ETH 98 y OKX BTC 218. El blitz llega hasta el 11-05 (Gate publica con retraso, normal).
- Nocturna con 0 señales el viernes 6 (y el 30 de octubre, el 31 y el 1 de noviembre): no es un fallo. Deriv no
  entrega velas de divisas tras el cierre del viernes ni en el fin de semana.
- **Conteos de OKX distintos al desarrollo:** ETH 8,2 señales por día (en el Estudio 54, 25,5) y BTC 18,2 (en el 54,
  11,5). Revisé el código del registro sin mirar aciertos: la regla de compra es la misma del Estudio 54 (comprar si
  p ≥ ~0,551) y cada moneda usa sus propios precios. Parece efecto del mercado de estas dos semanas (en el blitz ya se
  vio que los meses tranquilos dan muchas menos señales de ETH). Se anota para enero; no cambia nada ahora.
- Canales (tabla descriptiva, sin veredicto antes del 2027-01-31): QuotexSignalfreee 182 señales verificadas, 50,5 %
  en la primera entrada (límite inferior 43,3 %); gotraderssinaisfree 58, 48,3 %. Ninguno se distingue del azar.

### Resumen de la semana (2026-11-02 → 2026-11-08)

**Qué se aprendió**
1. **OKX es la mejor vía encontrada hasta ahora (Estudio 54).** Sus contratos «sube o baja en 5 min» de ETH y BTC se
   liquidan con un índice de precios reales y cuestan ~0,52 (equilibrio 53,1 %). Con el aviso anticipado, en el
   pasado: ETH 55,9 % y BTC 56,5 %, 13 de 14 meses con ganancia. Se vio en la cuenta de Fredy (sin operar).
2. **El riesgo nuevo es el precio de compra, no el acierto.** 10 s antes de la ventana solo hay ~13 contratos a 0,52
   y, en BTC, a veces el libro ya está inclinado hacia el lado del modelo (0,55). Si quien vende sabe lo mismo que el
   bot, las señales baratas serían las peores. GitHub graba el libro cada 6 h para medirlo (Estudio 56).
3. **Más monedas dan más señales; revisar más seguido no** (Estudios 50 y 51). El blitz de ETH funciona en el pasado,
   pero IQ Option solo tiene ETH «OTC» (precio propio): no aplica. Solana no pasa (53).
4. **Filtro de racha (48):** parar cuando el modelo viene fallando sube el acierto por operación (~57 %), pero no la
   ganancia total. Sirve para operar menos.
5. **Literatura y traders verificados:** Binance marca el precio de BTC y las demás bolsas lo siguen en segundos;
   copiar a quien va ganando sube el riesgo, no el acierto.
6. **Errores corregidos:** 54 (una evaluación única podía correr con un día faltante) y 56 (el modo OKX en vivo con ETH
   decidía con precios de BTC; el registro no estaba afectado).

**Qué está en marcha (automático)**
- Registro diario sellado: BTC, ETH, nocturna, blitz BTC y ETH, OKX ETH y BTC.
- Grabación del libro de OKX cada 6 h (Estudio 56); vigilancia de canales cada hora; cola de estudios y esta rutina.

**Próximas fechas**
- 2027-01-19: evaluación única de las confirmaciones (Estudios 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46, 49,
  52 y 55), primera mirada del Estudio 56 (α 0,01) y apertura del registro. Antes, comprobar que no falte ningún día.
- 2027-01-31: veredicto de los canales (Estudio 32).
- 2027-04-27: mirada principal del Estudio 56 (el libro real de OKX).

**Repriorización de docs/10:** OKX sube arriba (idea 1c: decidir antes de que el libro se vacíe, cuando el libro
grabado diga cuánto se inclina; con cuidado de no usar para elegir el momento el mismo libro del Estudio 56). Las ideas
de IQ Option (0, 1, 1b) siguen, pero dependen de anotaciones de Fredy. Traders verificados y canales, después.

**Estudio nuevo:** ninguno (domingo de resumen).

**Pendientes con fecha**
- 2026-11-09: comprobar que la grabación del libro de OKX corre sola cada 6 h (hoy solo hay la primera, lanzada a mano).
- Sesión local con Fredy: anotar precios de entrada del blitz en la demo de IQ (ideas 1 y 1b) y canales no OTC.

**Para Fredy**
- Esta semana encontramos la mejor opción hasta ahora: los contratos de 5 minutos de OKX (ETH y BTC), con precio real.
- En el pasado el bot habría acertado unas 56 de cada 100; hacen falta 53 para no perder.
- Lo que falta saber es si se puede comprar barato justo cuando el bot avisa. GitHub lo está midiendo solo.
- Nada se confirma hasta enero. No operes con dinero real: OKX no tiene demo útil, así que por ahora solo mirar.
- Todo lo automático funciona. El bot y las señales no cambiaron hoy.

## 2026-11-08, tarde (sesión local, no es la rutina)

- **El horario de GitHub falló con la grabación del libro (ítem 57).** La de las 06:03 no ocurrió, la de las 12:03
  empezó a las 13:05 y la de las 18:03 a las 21:53. Ahora funciona **en cadena**:
  - cada grabación de ~5 h 48 min lanza la siguiente al terminar;
  - un vigía cada hora la relanza si se corta;
  - probado: al cancelar una grabación, guardó lo grabado y lanzó la siguiente.
- **Pendiente del 2026-11-09, actualizado:**
  - comprobar que la cadena sigue viva: `gh run list --workflow libro_okx.yml` debe mostrar siempre una grabación
    «in_progress»;
  - comprobar que los archivos de `results/okx_libro/` se siguen sin huecos grandes. Mirar solo el libro, nunca
    unirlo con resultados (Estudio 56);
  - comprobar que el vigía (evento «schedule» de `libro_okx.yml`) corrió al menos una vez. El primero, de las 22:17
    UTC, no apareció en 40 min: GitHub está saltándose horarios en este repositorio. La vigilancia de canales, que
    debería correr cada hora, corrió a las 10:11, 17:00 y 21:05. La cadena no depende del vigía.
- **Primer día grabado (13:10–18:50 UTC).**
  - ETH estuvo sin precio (0,90) de 15:10 a 16:35 UTC y luego tuvo solo 3 contratos a 0,52.
  - BTC tuvo un lado > 0,53 en 9 de 69 ventanas. Detalle en docs/03, 2.3.
- **Modo OKX en vivo:** usa ya la regla del Estudio 56 (1 contrato completo a ≤ 0,53) y dice cuántos contratos hay.


## 2026-11-09 (autónoma)

Tema del lunes: literatura y microestructura.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola vacía y lo hecho ya documentado (33 y 48).
- **Libro de OKX en cadena: vivo.** Grabaciones continuas desde 2026-11-08 21:55 UTC (archivos `2026-11-08_2159` →
  `2026-11-09_0345` → la de las 09:30, en curso), sin huecos entre ellas. El vigía («schedule») sí corrió (01:45 y
  09:51 UTC) y no hizo nada porque la cadena seguía viva. Solo miré ventanas y horas, no el contenido del libro.
- **Registro diario:** el de hoy (programado 06:40 UTC) aún no había corrido a las 12:30 UTC; ayer corrió 7 h tarde
  (13:49). Es el retraso de horarios de GitHub ya conocido (ítems 46 y 57), no un fallo: el registro recupera los
  días pendientes. Último archivo de BTC: 2026-11-07.

**Búsquedas (arxiv.org y okx.com no abren desde la nube: solo resúmenes de buscador):**
1. **Manipulación del cierre en Polymarket** (Dai, Jia y Yu, Stanford/SMU, junio de 2026,
   https://arxiv.org/abs/2606.31675 ; prensa: https://cointelegraph.com/news/stanford-study-5-minute-bitcoin-prediction-markets-enable-settlement-manipulation ,
   https://bitcoinmagazine.com/news/traders-took-8-2-million-from-polymarkets). Según los resúmenes:
   - desde el contrato «BTC Up or Down 5 min» (2026-02-12), el flujo del contado en los últimos 10 s antes de cada
     cierre subió ~50 % y el precio se revirtió en los 10 s siguientes;
   - ~8,2 M USD en dos meses pasaron de minoristas a ~821 posibles manipuladores; a 15 min casi no pasa;
   - proponen liquidar con un promedio: es lo que ya hace OKX (media de 30 s de un índice de 5 bolsas). Pero la
     **partida** de OKX es un instante, justo en una marca de 5 min.
2. **Efecto del cuarto de hora** (Kim y Hansen, https://arxiv.org/abs/2607.09426): ya estaba en docs/06 y se probó en
   el Estudio 33 (no pasa). Dato nuevo de los resúmenes: dirección de los primeros 10 s acertada 56,6 %, pero solo
   ~0,51 pb por operación antes de comisiones (https://cryptoslate.com/the-invisible-opening-bell-inside-cryptos-endless-trading-day/).
   No sirve para nosotros.
3. **Contratos de eventos de Binance (10 min):** no encontré reglas oficiales (solo una publicación de Binance Square).
   Sigue «pendiente» en docs/03.

**Estudio nuevo: Estudio 57** (pre-registro 8459934, código 01b8835; en la cola de GitHub). ¿La manipulación de
Polymarket dejó huella en Binance y empeoró nuestro modelo de BTC justo en las marcas de 5 min? Diferencia en
diferencias (marcas de 5 min frente a otros minutos, antes y después del 2026-02-12), datos 2025-09 → 2026-09:
H57a flujo de los últimos 10 s, H57b reversión en ±10 s, H57c acierto del GBM al entrar en una marca de 5 min (Holm).
Expectativa: H57a probable, H57b dudosa, H57c casi sin potencia (solo vería un daño ≥ 2,5 puntos).

**Pendientes con fecha**
- 2026-11-10: documentar el Estudio 57 (si GitHub lo corrió) y comprobar que el registro diario de hoy llegó.
- Sesión local con Fredy: precios de entrada del blitz en la demo (ideas 1 y 1b) y canales no OTC.
- 2027-01-19: confirmaciones únicas y apertura del registro; 2027-01-31: canales; 2027-04-27: Estudio 56 (abril).

**Para Fredy**
- Leí un estudio de Stanford: en los contratos de 5 minutos de Polymarket hay gente que mueve el precio en los últimos
  segundos para ganar; los minoristas perdieron unos 8 millones de dólares en dos meses.
- OKX se protege mejor (liquida con un promedio de 30 segundos), pero su precio de partida es un solo instante.
- Lancé el Estudio 57 para medir si ese juego también afecta a nuestras señales de BTC en los minutos :00, :05, :10…
- La grabación del libro de OKX sigue funcionando sola. Nada cambió en el bot. Solo demo.

## 2026-11-10 (autónoma)

Tema del martes: estrategias de otras personas con historial verificado. Según docs/10 (idea 2), en la nube ya no se
puede avanzar ahí (las páginas de cuentas no abren y hace falta el CSV completo en sesión local), así que se tomó la
idea pendiente con trabajo listo: el resultado del Estudio 57 (idea 6).

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes. Cola: el Estudio 57 corrió en GitHub (2026-11-09 12:36 UTC), sin documentar.
- Registro diario: último archivo de BTC 2026-11-08 (el del 9 entrará cuando GitHub lance la ejecución atrasada, ítems
  46 y 57). Libro de OKX: grabaciones seguidas (última iniciada 2026-11-10 02:45 UTC). Canales: captura de las 09:41 UTC.

**Estudio 57 (documentado mecánicamente en docs/01):** H57a (más volumen en los 10 s antes de cada marca de 5 min desde
febrero) **PASA** (D +0,037, p Holm 0,0015; placebo 10 veces menor); H57b (reversión) **PASA** pero es débil: sale sobre
todo de que los demás minutos cambiaron; H57c (nuestro GBM empeora en M5 desde febrero) **NO PASA** (−0,9 pts, p 0,21).
*Post hoc*: el GBM acierta menos en entradas M5 en los dos periodos (55,0 % frente a 56,2 %; 55,5 % frente a 57,7 %).

**Estudio nuevo: Estudio 58** (pre-registro 6eb87ec; código y pruebas en el commit siguiente): confirmar esa brecha con
las señales registradas de H16b (2026-10-26 → 2027-01-18), una sola vez, tras el 2027-01-19. Potencia baja (~25–40 %).

**Pendientes con fecha**
- 2026-11-11: comprobar que el registro del 9 y 10 de noviembre llegó.
- Sesión local con Fredy: precios de entrada del blitz en la demo (ideas 1 y 1b); CSV de cuentas verificadas (idea 2).
- 2027-01-19: confirmaciones únicas (incluido el 58) y apertura del registro; 2027-01-31: canales; 2027-04-27: Estudio 56.

**Para Fredy**
- El estudio de ayer confirmó algo curioso: desde febrero, en Binance se mueve mucho más dinero en los 10 segundos antes
  de las horas :00, :05, :10… Encaja con el «juego» de los contratos de 5 minutos de Polymarket.
- Nuestras señales de BTC no se dañaron por eso. Pero parece que aciertan un poco menos cuando la entrada cae en esos
  minutos. Eso lo vi mirando los datos, así que no vale todavía: lo comprobaremos en enero con las señales nuevas.
- Nada cambió en el bot. Solo demo.

## 2026-11-11 (autónoma)

Tema del miércoles: mejorar el modelo de BTC 1 min (aviso en el segundo 50) o el de ETH.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes. Cola vacía; todo lo hecho ya está documentado (Estudio 57 incluido).
- Registro diario: llegaron el 9 y el 10 de noviembre en los 9 registros (conteos con `tbot registro resumen`, sin
  aciertos; p. ej. okx_btc 347 señales en 16 días, okx15_btc 182, okx15_eth 124).
- Libro de OKX: grabaciones seguidas (última iniciada 2026-11-11 01:45 UTC, guardada a las 07:29). La carpeta
  `results/okx_dentro/` aún no existe: es lo esperado, porque la grabación de las 01:45 empezó antes de que se añadiera
  el grabador «dentro de la ventana» (commit 095d635, 03:12 UTC). La grabación en curso (desde ~07:30 UTC) es la
  primera con ese grabador; se guarda hacia las 13:15 UTC.
- Estudio 61 (Solana en OKX): el código existe, pero falta el índice de SOL (se descarga en la sesión local). No se puso
  en la cola: el comando fallaría sin esos datos.

**Búsquedas (solo resúmenes del buscador; no abrí los textos completos):**
1. Bieganowski y Ślepaczuk, «Explainable Patterns in Cryptocurrency Microstructure» (https://arxiv.org/abs/2602.00776):
   libros y operaciones de perpetuos de Binance a 1 s (2022 → 2025-10); el desequilibrio del flujo de órdenes predice
   el retorno de muy corto plazo de forma casi monótona y estable entre monedas. **Nada nuevo para nosotros:** la
   presión de compra/venta dentro del minuto ya es la pieza del Estudio 15 (velas de 1 s) y del aviso anticipado; el
   flujo de órdenes de minutos anteriores ya falló (Estudio 3). Lo único distinto serían variables del libro, y
   Binance no publica el historial del libro del contado.
2. Informe de Delphic Alpha (https://delphicalpha.substack.com/p/crypto-orderflow-alpha-report-feb, no revisado por
   pares): las señales de flujo se apagan más lento que las del libro y los costos mandan. Coincide con lo nuestro.
3. Documento de trabajo con 8,7 M de operaciones agregadas de Binance a velas de 1 min
   (https://vankyle00.github.io/trading-models/docs/models/03-order-flow-imbalance-btc.html): parece un resultado
   negativo, no lo pude confirmar.
4. Análisis de los mercados de 5 y 15 min de BTC en Polymarket (https://viktoriatsybko.substack.com/p/polymarket-predicts-btc-direction):
   el acierto sigue al precio del mercado y, tras comisiones, es difícil ganar. Coincide con el Estudio 59.

**Estudio nuevo: ninguno.** No encontré una idea realmente distinta para el modelo de BTC/ETH 1 min. Lo aprendido
(docs/10) dice que las variables nuevas mejoran el log-loss pero no la política, y las palancas que funcionan
(confianza, precio de liquidación, más monedas) ya están en estudios abiertos (21, 48/49, 54–56, 60, 61). La idea
pendiente de mayor prioridad (1c, decidir antes en OKX) debe esperar al libro grabado, y las 0(a), 1 y 1b dependen de
anotaciones del usuario o ya están hechas (el modelo del blitz ya usa variables del precio compuesto: `c_r1`, `c_r3`,
`c_disp`). No forcé un estudio.

**Pendientes con fecha**
- 2026-11-12: comprobar que `results/okx_dentro/` llegó con la grabación de las ~07:30 UTC del 11; si no, revisar el
  registro del flujo (`dentro.log`).
- Sesión local con Fredy: índice de SOL de OKX y ejecución del Estudio 61; precios de entrada del blitz (ideas 1 y 1b).
- 2027-01-19: confirmaciones únicas y apertura del registro; 2027-01-31: canales; 2027-04-27: Estudio 56 (abril).

**Para Fredy**
- Hoy revisé artículos nuevos sobre cómo se mueve el precio de BTC segundo a segundo. Dicen lo mismo que ya
  encontramos: la presión de compra o venta de los últimos segundos ayuda un poco, y los costos se comen casi todo.
- No encontré una mejora nueva que valga la pena probar, así que hoy no lancé ningún estudio (mejor eso que inventar).
- Todo lo automático sigue funcionando: el registro diario llegó hasta el 10 de noviembre y el libro de OKX se graba.
- Nada cambió en el bot. Solo demo.

## 2026-11-12 (autónoma)

Tema del jueves: mejorar la reversión nocturna en divisas (21–24 UTC) o buscar mecanismos parecidos de liquidez.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes. Cola vacía; todo lo hecho está documentado.
- `results/okx_dentro/` sí llegó (grabaciones del 2026-11-11 13:18 y 19:06 y del 2026-11-12 00:54, con sus
  resultados). Pendiente del día anterior cerrado.
- Registro diario: llega hasta el 2026-11-10 (conteos, sin aciertos). La corrida de hoy aún no empieza: GitHub lanza
  este horario con 1–2 h de retraso (corridas del 9, 10 y 11 a las 16:48, 15:12 y 14:41 UTC; ítem 46). No es un fallo.

**Búsquedas (solo resúmenes del buscador; las páginas de CME y del Banco de Canadá no abren desde la nube):**
1. BidFX (https://financefeeds.com/bidfx-research-finds-liquidity-gap-in-fx-markets-between-4-pm-and-6-pm-est/):
   entre las 16:00 y las 18:00 de Nueva York se hace menos del 0,6 % del volumen diario de divisas.
2. CME, «When FX futures pause» (https://www.cmegroup.com/articles/2026/when-fx-futures-pause.html): en el cambio de
   día el diferencial pasa de fracciones de pip a varios pips; minutos después se normaliza y el precio parece
   «rebotar». Advierte que ese rebote puede ser efecto de la cotización y no un movimiento real.
3. Krohn, Mueller y Whelan, «Foreign Exchange Fixings and Returns Around the Clock»
   (https://topcat.aeaweb.org/conference/2020/preliminary/paper/2dedYfDH; versión del Banco de Canadá
   https://www.bankofcanada.ca/?p=223052): reversiones prolongadas alrededor de las fijaciones; las 17:00 de NY es la
   hora de diferencial máximo y volumen mínimo. Explotable solo si los costos lo permiten.
4. Baltussen, Da y Soebhag (https://www3.nd.edu/~zda/EOD.pdf): reversión de fin de día en acciones de EE. UU. por
   presión de precio. Es otro mercado.

**Lectura:** encaja con el Estudio 34 (la reversión vive en los minutos de diferencial 3–60 veces lo normal). Una parte
podría ser el diferencial que se abre y se cierra, aunque usemos precio medio. Eso ya se sabía en espíritu; la regla de
docs/10 sigue: no mejorar la reversión hasta encontrar una plataforma real que la pague a esas horas.

**Estudio nuevo: ninguno.** Medir ese efecto haría falta con ticks de HistData, que no llegan a la nube, y aunque saliera
bien no cambiaría nada mientras no haya dónde operarla. No forcé un estudio.

**Pendientes con fecha**
- 2026-11-13: comprobar que el registro del 11 de noviembre llegó.
- Sesión local con Fredy: precios de entrada del blitz (ideas 1 y 1b); índice de SOL ya no hace falta (Estudio 61 cerrado).
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones únicas y apertura del registro; 2027-01-31: canales; 2027-04-27:
  Estudio 56 (abril).

**Para Fredy**
- Hoy busqué por qué funciona la «reversión nocturna» de divisas. Los estudios dicen que a las 4–5 p. m. de Bogotá
  casi nadie opera divisas y la diferencia entre compra y venta se abre mucho.
- Parte de lo que vemos puede ser solo esa diferencia que se abre y se cierra, no un movimiento que un bróker te pague.
- Por eso no tiene sentido mejorarla hasta encontrar una plataforma seria que deje operar a esa hora. Hoy no lancé
  ningún estudio.
- Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo.

## 2026-11-13 (autónoma)

Tema del viernes: canales de señales.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado.
- Registro diario: llega hasta el 2026-11-11 (17 días desde el 2026-10-26; conteos, sin aciertos). Pendiente de ayer cerrado.
- Vigilancia de canales: corre (capturas del 2026-11-13). Unidos y gotraderssinaisfree siguen sin señales (solo
  publicidad). Auditoría con precios (Estudio 32) hasta el 2026-11-11. El horario «cada hora» de GitHub en realidad
  dispara cada 2–6 h (ítem 46); como se guardan todos los mensajes nuevos, no se pierde nada.

**Tabla descriptiva `tbot canales tabla` (sin veredicto antes del 2027-01-31):**

| Canal | Señales | Verificadas | Acierto 1.ª entrada | Límite inf. 95 % | p frente al azar |
|---|---|---|---|---|---|
| QuotexSignalfreee | 363 | 274 | 49,6 % | 43,8 % | 0,57 |
| gotraderssinaisfree | 63 | 58 | 48,3 % | 35,9 % | 0,65 |

Lectura: el 56,4 % de QuotexSignalfreee de hace una semana (94 señales) se diluyó hasta 49,6 % con 274: lo típico del
azar con muestras pequeñas.

**Los resultados que publica el propio canal GavinVIPResults** (docs/06, 3f): de sus listas horarias, 5 138
operaciones (todas OTC), 49,9 % ganan en la primera entrada; su 86,8 % sale de contar como acierto las victorias tras
1 o 2 «gales». Con una moneda al aire eso da 87,5 %. Es decir: con sus propias cifras no hay nada más que azar.

**Búsqueda de canales nuevos:** sin resultado útil. t.me sigue bloqueado desde la nube (el proxy rechaza la conexión).
Dos búsquedas web solo devolvieron el canal vfxAlert_binarysignals, ya descartado el 2026-11-06 por ser de Pocket
Option OTC (https://t.me/s/vfxAlert_binarysignals?before=845), y foros de denuncias de estafas
(https://www.forexpeacearmy.com/community/threads/iq-option-signals-investments-telegram-groups-scamms.55660/latest).
No se añadió ningún canal.

**Estudio nuevo:** ninguno (no había material que lo justificara).

**Pendientes con fecha**
- Sesión local con Fredy: canales con listas NO OTC fechadas (t.me abre desde su PC); precios de entrada del blitz.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones únicas y apertura del registro; 2027-01-31: canales;
  2027-04-27: Estudio 56 (abril).

**Para Fredy**
- El canal de señales que hace una semana parecía acertar 56 de cada 100, ahora con más señales acierta 49,6: azar.
- Conté los resultados que publica el propio canal «Gavin»: de 5 138 operaciones, la primera entrada gana 49,9 %.
  Su «87 % de acierto» es solo repetir la apuesta hasta 2 veces tras perder: lo mismo que lanzar una moneda.
- Además todas sus señales son OTC (precio inventado por el bróker). No sirven.
- No encontré canales nuevos (Telegram no abre desde la nube). Nada cambió en el bot. Solo demo.

## 2026-11-14 (autónoma)

Tema del sábado: robustez y calidad.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado.
- Flujos de GitHub (API de Actions, ~12:15 UTC): todos los últimos en verde (registro diario, cola, vigilancia de
  canales, libro de OKX, integración de la rutina de ayer y pruebas).
- Libro de OKX dentro de la ventana (Estudio 62): la cadena graba sin cortes cada ~5,8 h desde el 2026-11-11. En BTC
  5 min, segundo 60: 906 fotos (≈ 288 por día, lo esperado), tomadas 0,5–2,2 s después del segundo objetivo; solo
  las 2 ventanas más recientes sin resultado oficial (aún no vencían). No se calculó ningún acierto.
- Revisado `research/study62.py`: lado «A la baja» bien calculado (1 − precio de compra de «Al alza»), ventanas en
  UTC (el nombre del contrato va en hora de Hong Kong, coincide), evaluación única protegida. Sin fallos.

**Fallo hallado y corregido (ítem 59):** el registro del blitz (BTC y ETH) llevaba 8 días sin grabar el 2026-11-06
(17 días frente a 18 de los demás). Causa: Gate nunca publicó su archivo de ese día y el registro lo exigía, aunque
Gate solo sirve para el resultado con el precio IQ reconstruido (H44c). Ahora espera 5 días y, si Gate no aparece,
graba el día con ese resultado vacío; las señales y el resultado pre-registrado (3 bolsas) no cambian. En enero, las
confirmaciones que exigen todos los días se habrían negado a correr. Nota de procedimiento en docs/01 (Estudios 44
y 52), sin tocar criterios. La próxima corrida del registro diario grabará el 2026-11-06.

**Otro arreglo (pruebas):** `test_blitz_eth_is_in_the_daily_registry` no simulaba las tareas de OKX ni del gran bot y
descargaba de Binance de verdad; desde la nube se quedaba colgada varios minutos. Ahora está aislada de la red.

**Estudio nuevo:** ninguno (sábado de revisión).

**Pendientes con fecha**
- 2026-11-15: comprobar que `results/registro/blitz/2026-11-06.jsonl` y `blitz_eth/2026-11-06.jsonl` existen.
- 2026-11-15 (domingo): resumen semanal.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones únicas y apertura del registro (contar los días sin Gate);
  2027-01-31: canales; 2027-04-27: Estudio 56 (abril).

**Para Fredy**
- Hoy revisé que todo lo automático funcione: sí, todo en verde.
- Encontré un descuido: una de las 4 bolsas que usa IQ Option para su precio (Gate) no publicó sus datos del 6 de
  noviembre, y el bot se quedaba esperando ese día para siempre. Ya no: ahora espera 5 días y sigue.
- Las señales y la medida principal no cambian; solo falta, ese día, el resultado con el precio de IQ Option.
- No hubo estudio nuevo. El bot no cambió. Solo demo.

## 2026-11-15 (autónoma)

Tema del domingo: resumen semanal y repriorizar docs/10.

**Comprobaciones:**
- Sin ramas `claude/rutina-*` pendientes; cola de estudios vacía y todo lo hecho ya documentado (33, 48 y 57).
- **Pendiente de ayer cerrado:** `results/registro/blitz/2026-11-06.jsonl` y `blitz_eth/2026-11-06.jsonl` ya existen.
  Las 12 carpetas del registro tienen ahora los mismos 19 días (2026-10-26 → 11-13).
- GitHub Actions (API, ~12:30 UTC): las últimas 25 ejecuciones en verde (libro de OKX en cadena, cola, vigilancia de
  canales, registro diario del 14, integración de la rutina de ayer y pruebas). El registro diario de hoy aún no corre
  (retraso conocido de los horarios de GitHub, ítems 46 y 57).
- **Mejora pequeña:** `tbot registro resumen` no mostraba los registros del gran bot (`gran5`, `gran15`, `granblitz`).
  Ahora muestra sus conteos (señales del gran bot y de la base, y en el horario del usuario), **nunca** sus aciertos,
  ni siquiera después del sello: esos los calculan los Estudios 64, 68 y 69 con sus propias reglas. Prueba nueva en
  `tests/test_registro.py`. Comprobación cruzada: la «base» del gran bot coincide con los registros sueltos (OKX 5 min
  586 = 169 + 417; blitz 173 = 173).

**Conteos del registro (19 días, sellados, sin aciertos):**

| Registro | Señales | Por día | En desarrollo |
|---|---|---|---|
| BTC 1 min (H16b) | 1 294 (p ≥ 0,60: 152) | 68 | — |
| Nocturna, actual / fuerte | 2 685 / 990 | 141 / 52 | — |
| Blitz BTC (p ≥ 0,57) | 173 (102) | 9,1 | 36 (Estudio 66, base) |
| Blitz ETH (p ≥ 0,57) | 909 (338) | 48 | 112 |
| OKX 5 min ETH / BTC | 169 / 417 | 8,9 / 21,9 | 25,5 / 11,5 |
| OKX 15 min ETH / BTC | 134 / 209 | 7,1 / 11,0 | 7,8 / 11,4 |
| Gran bot OKX 5 min (base) | 906 (586) | 47,7 (30,8) | 73 (40) |
| Gran bot OKX 15 min (base) | 528 (343) | 27,8 (18,1) | 50 (14) |
| Gran bot blitz (base) | 811 (173) | 42,7 (9,1) | 77 (36) |

Lectura (solo cantidades): el gran bot sigue dando bastantes más señales que su base (×1,5 a ×4,7), como en
desarrollo, pero todos los registros dan menos señales que en desarrollo: estas semanas son tranquilas (ya se vio en
octubre con el blitz). Nada de esto dice si aciertan; eso se sabrá en enero.

### Resumen de la semana (2026-11-09 → 2026-11-15)

**Qué se aprendió**
1. **Juntar nuestros propios modelos sirve (Estudios 63–69, «el gran bot»).** Un combinador simple de las opiniones
   de BTC, ETH y SOL a varios plazos casi duplicó las señales con el mismo acierto en el pasado (OKX 5 min 40 → 73 por
   día; blitz 36 → 77; OKX 15 min 14 → 50). Con más monedas (XRP, DOGE) ya no mejora (Estudio 65). Lo que no lograron
   30 herramientas de terceros lo logró sumar opiniones propias.
2. **Un mercado lleno de bots ya cobra nuestra ventaja (Estudio 59).** En Polymarket, el lado de nuestras señales ya
   costaba 0,555 y acertaba 56,8 %: casi no queda ganancia. En OKX la pregunta es la misma y la responde el libro
   grabado (Estudio 56, abril).
3. **La manipulación de las marcas de 5 min existe en Binance (Estudio 57)**, pero no dañó nuestro modelo; la pequeña
   baja de acierto en :00/:05… se confirmará en enero (Estudio 58).
4. **Solana no sirve en ningún contrato** (Estudios 53 y 61). OKX 15 min (ETH y BTC) queda en confirmación (Estudio 60).
5. **Dentro de la ventana de OKX casi nunca hay precio**, salvo BTC 5 min al minuto 1 → Estudio 62 (el favorito).
6. **Literatura de la semana:** el flujo de órdenes a 1 s ya lo usamos; la reversión nocturna puede ser en parte el
   diferencial que se abre y se cierra (no algo que un bróker pague). **Canales:** QuotexSignalfreee bajó a 49,6 % con
   más señales; las listas de «Gavin» dan 49,9 % en la 1.ª entrada (azar con gales).
7. **Errores corregidos:** 58 (XRP y DOGE usaban el tic de BTC, antes de usarlos) y 59 (el registro del blitz se
   quedaba esperando a Gate para siempre). Hoy, conteos del gran bot en el resumen.

**Qué está en marcha (automático)**
- Registro diario sellado: 12 registros (BTC, ETH, nocturna, blitz BTC y ETH, OKX 5 y 15 min de ETH y BTC, gran bot ×3).
- Libro de OKX antes y dentro de la ventana (Estudios 56 y 62), en cadena; vigilancia de canales; cola y esta rutina.

**Próximas fechas**
- 2026-12-13: evaluación única del Estudio 62 (favorito de BTC 5 min al minuto 1).
- 2027-01-19: confirmaciones únicas (12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46, 49, 52, 55, 58, 60, 64, 68 y 69),
  primeras miradas de 56 y 60 (α 0,01) y apertura del registro. Antes, comprobar que no falte ningún día.
- 2027-01-31: veredicto de los canales (Estudio 32). 2027-04-27: miradas principales de 56, 60, 64, 68 y 69 (α 0,04).

**Repriorización de docs/10:** sube arriba la idea 7 (modo de práctica del gran bot: ya hay modelos y registro, falta
el bucle en vivo; es trabajo de sesión local, sin estudio nuevo). Sigue la 1c (OKX: decidir antes), marcada como
probablemente débil. Las ideas de IQ Option (0, 1, 1b) y de traders verificados (2) dependen de la sesión local.

**Estudio nuevo:** ninguno (domingo de resumen).

**Pendientes con fecha**
- 2026-11-16: comprobar que el registro diario del 14 de noviembre llegó a las 12 carpetas.
- Sesión local con Fredy: modo de práctica del gran bot; precios de entrada del blitz (ideas 1 y 1b); canales no OTC.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones. 2027-01-31: canales. 2027-04-27: miradas de abril.

**Para Fredy**
- Esta semana la mejor noticia fue el «gran bot»: juntar las opiniones de nuestros propios modelos casi duplicó las
  señales en el pasado sin bajar el acierto.
- La advertencia: en Polymarket, donde hay muchos bots, el precio ya se comía la ventaja. En OKX lo estamos midiendo.
- Todo lo automático funciona y no falta ningún día. Estas semanas el mercado está tranquilo: hay menos señales.
- Primera fecha importante: 13 de diciembre (Estudio 62). La grande: 19 de enero, cuando se abren los resultados.
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-15 — sesión local (con Fredy)

**Ronda de mejoras del gran bot (8 agentes, 16 ideas, 2 jueces).** Se eligieron tres. Sus cifras de desarrollo se
recalcularon de forma independiente y coinciden:
- **Estudio 70** (margen 0 el fin de semana en OKX 5 min) y **Estudio 71** (apoyo del gran bot de 15 min, entre
  semana), pre-registrados en ebe2874 antes de abrir los registros sellados. Evaluadores en `research/study70.py` y
  `study71.py` (1c12186).
- **Enmienda de horario de IQ Option a los Estudios 44, 46 y 68**, con `live/horario_iq.py`. El panel del blitz ya no
  avisa con IQ cerrado.
- Descartadas con motivo (docs/10): recalibrar el metamodelo, re-ajustarlo cada mes, variables del precio de
  liquidación, margen 0–0,01 antes del Estudio 56, y ETH o SOL en más contratos.

**H5b del Estudio 5:** por fin se lanzó su evaluación única (GitHub, run 43763624113, `end` = 2026-10-26).

**Video «Conecta Claude a TradingView»:** es un control remoto del gráfico (MCP por el puerto de depuración). No
predice nada y sus autores advierten un riesgo con los términos de TradingView (docs/06 y 07).

**Prompt de datos alternativos (pedido de Fredy):** se puso a investigar con agentes:
- texto social sin cuenta, posicionamiento de la multitud, noticias y calendario;
- literatura y lógicas de comunidades;
- exploración *post hoc* con predicciones de desarrollo, diseño y crítica en dos lentes.


## 2026-11-16 (autónoma)

**Tema del día (lunes):** literatura y microestructura.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. El registro
diario del 14 de noviembre llegó a las 12 carpetas (`tbot registro resumen`, solo conteos; 20 días cada una). La
corrida de hoy del registro aún no había empezado a las 12:15 UTC (GitHub la lanza tarde, como siempre, ítem 46).

**Búsquedas (solo resúmenes del buscador; concretumgroup.com, karlwhelan.com e ifo.de no abren desde la nube):**
- Fin de semana y horas en BTC: «Monday Asia Open Effect» (Zarattini, Pagani y Barbon, SSRN 2025) — tendencia de
  horas al abrir Asia el lunes; en contra, Kaiser (Finance Research Letters 2024): la estacionalidad de BTC no es
  robusta. Fuentes en docs/06, 3g.
- Sesgo del favorito en mercados de predicción: Kalshi (Bürgi, Deng y Whelan, CESifo WP 12122; > 300 000 contratos):
  los baratos ganan menos de lo que cuestan, los precios mejoran cerca del cierre y los *makers* ganan más que los
  *takers*. Sobre contratos de cripto de 5 min solo hay un blog sin método verificable.
- Combinar modelos (*stacking*) en cripto: nada nuevo frente al gran bot (Barnwal et al. 2019, arXiv 1902.07855, con
  validación *walk-forward* purgada, como la nuestra).

**Estudio nuevo:** ninguno. El efecto de Asia sería elegir una franja horaria mirando el pasado (ya falló con la
«catalogación») y el sesgo del favorito ya lo cubre el Estudio 62. Idea nueva 1d en docs/10 (OKX como *maker*), sin
estudio por falta de datos del libro completo.

**Pendientes con fecha**
- 2026-11-17: comprobar que el registro del 15 de noviembre llegó a las 12 carpetas.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy tocaba leer estudios de otros. Dos ideas interesantes, ninguna para probar hoy.
- Unos investigadores ven que BTC sigue tendencias al abrir Asia el lunes, pero otros dicen que esos «días mágicos» no
  se sostienen en el tiempo. No lo vamos a perseguir.
- En Kalshi (un mercado de apuestas de EE. UU.) el favorito gana más de lo que dice su precio: eso apoya la prueba del
  13 de diciembre (Estudio 62).
- Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-17 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y lo hecho ya documentado. El registro diario
del 15 de noviembre llegó a las 12 carpetas (`tbot registro resumen`, solo conteos; 21 días cada una). La vigilancia de
canales y la grabación del libro de OKX siguen corriendo (commits de las últimas horas).

**Búsquedas:** Hyperliquid, la única bolsa donde el historial de cada cuenta es público en la cadena. Sus páginas y su
API no abren desde la nube (api.hyperliquid.xyz, htx.com y hyprswarm.pages.dev rechazados); solo resúmenes del buscador:
- 166 de 1 000 cuentas con ganancia (https://www.thecoinrepublic.com/2025/06/16/hyperliquid-crypto-only-166-of-1000-traders-profitable-whats-going-on/); 14 % con datos de Hyperdash.
- Las carteras grandes aciertan < 40 % y ganan más que nadie; la de 64,75 % es de alta frecuencia
  (https://hyprswarm.pages.dev/blog/why-biggest-wallets-worst-win-rate/, https://www.htx.com/news/data-75-of-traders-on-hyperliquid-are-losing-money-what-are-R2h1lIXH/).
- Las tablas de clasificación se malinterpretan en redes (https://protos.com/hyperliquid-leaderboards-confuse-traders-as-hype-hits-all-time-high).
- Darwinex: no se encontró ninguna estadística publicada de supervivencia de sus estrategias.

**Estudio nuevo:** ninguno. Seguir a las ballenas es copiar (ya descartado) y no hay acceso a los datos. Queda la idea 2b
de baja prioridad en docs/10 y la sección 3h en docs/06.

**Pendientes con fecha**
- 2026-11-18: comprobar que el registro del 16 de noviembre llegó a las 12 carpetas.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy miré traders cuyo historial nadie puede falsear (Hyperliquid publica todo en la cadena).
- Resultado: solo 1 de cada 6 cuentas gana, y las que más ganan aciertan menos de 4 de cada 10 operaciones.
- Quien acierta 60 % o más de forma estable suele ser un bot que cobra la diferencia entre compra y venta, no alguien que
  adivina hacia dónde va el precio. Es lo mismo que vimos en Myfxbook, en el copy trading y en Telegram.
- No hay prueba nueva hoy. Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-18 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min (o el de ETH).

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y lo hecho ya documentado. El registro diario
del 16 de noviembre llegó a las 12 carpetas (`tbot registro resumen`, solo conteos; 22 días cada una). La vigilancia de
canales y la grabación del libro de OKX siguen corriendo (commits de las últimas horas).

**Búsquedas (solo resúmenes del buscador; arxiv.org, alphaxiv.org y cryptoslate.com no abren desde la nube):**
- «Efecto del cuarto de hora» en futuros cripto (Kim y Hansen, arXiv 2607.09426,
  https://ideas.repec.org/p/arx/papers/2607.09426.html): los bots programados concentran la actividad en los primeros
  10 s de cada cuarto de hora; esa dirección se predice algo (AUC ~0,60), pero la mejor regla gana ~0,51 pb por
  operación antes de comisiones. Detalle en docs/06, 3i.
- Futuros perpetuos frente al contado: los perpetuos llevan la mayor parte del volumen y de la formación del precio de
  BTC, pero el retraso publicado es de minutos, no de segundos (resumen de CCN sobre Easley, O'Hara, Yang y Zhang 2024,
  https://www.ccn.com/analysis/technology/perpetuals-account-majority-crypto-market-behavior/). Nada nuevo frente al
  Estudio 3 (el perpetuo a 1 min no mejoró el modelo).
- Variables de tamaño de operación en los últimos segundos: no se encontró ningún estudio concreto; con las velas de
  1 s ya usamos volumen, número de operaciones y presión compradora de los últimos 10 s (Estudio 15).

**Estudio nuevo:** ninguno. El efecto del cuarto de hora dura 10 s y ya pasó cuando llega un clic humano; las variables
de reloj fallaron (Estudio 33) y la brecha en las marcas de 5 min se confirma con el Estudio 58 en enero. Si se
confirma, la mejora natural sería «no avisar en las entradas de :00/:15/:30/:45», pre-registrada aparte con datos nuevos
(anotado en docs/10, idea 6).

**Pendientes con fecha**
- 2026-11-19: comprobar que el registro del 17 de noviembre llegó a las 12 carpetas.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy tocaba buscar mejoras para el modelo de BTC de 1 minuto. No encontré ninguna que valga una prueba nueva.
- Un estudio de julio dice que muchos bots compran o venden justo en los primeros 10 segundos de cada cuarto de hora
  (:00, :15, :30, :45). Eso explica por qué nuestro modelo acierta un poco menos cuando la entrada cae en esas marcas.
- Ese movimiento es demasiado corto para un clic humano y casi no deja ganancia. Si en enero se confirma, el bot
  dejará de avisar en esas marcas.
- Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-19 (autónoma)

**Tema del día (jueves):** reversión nocturna en divisas o mecanismos parecidos de liquidez.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y lo hecho ya documentado. El registro diario
del 17 de noviembre llegó a las 12 carpetas (`tbot registro resumen`, solo conteos; 23 días cada una). La vigilancia de
canales (2026-11-19 03:17 UTC) y la grabación del libro de OKX (09:06 UTC) siguen corriendo.

**Búsquedas (solo resúmenes del buscador; mdpi.com no abre desde la nube):** como la reversión de divisas no se mejora
hasta tener dónde operarla (docs/10), busqué su equivalente en cripto: las horas de financiación de los perpetuos.
- AFA (https://afajof.org/management/viewp.php?n=169764; resumen en https://business.cornell.edu/centers/?p=5984):
  volumen y diferencial en U dentro del ciclo de 8 h, más altos en las horas de financiación, por operadores informados.
- MDPI 2026 (https://www.mdpi.com/2227-7072/14/5/103): máximo del diferencial ~2 h después de la financiación.
- Quantpedia (https://quantpedia.com/strategies/intraday-seasonality-in-bitcoin): BTC sube más a las 22–23 UTC; deriva
  de horas, sin uso en una vela de 1 min.

**Estudio nuevo:** ninguno. El diferencial cripto se abre por información, no por falta de liquidez (no hay razón para
una reversión), y la distancia a la financiación ya falló como variable en el Estudio 33. Anotado en docs/06 (3j) y docs/10.

**Pendientes con fecha**
- 2026-11-20: comprobar que el registro del 18 de noviembre llegó a las 12 carpetas.
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy tocaba la estrategia nocturna de divisas. Sigue sin plataforma que la pague, así que busqué algo parecido en cripto.
- En cripto, cada 8 horas (7:00 p. m., 3:00 a. m. y 11:00 a. m. de Bogotá) se cobra la «financiación» de los futuros y el
  precio se vuelve más caro de operar. Pero eso pasa porque entra gente bien informada, no porque falte gente, así que no
  esperamos un rebote aprovechable. Ya lo habíamos probado en octubre (Estudio 33) sin mejora.
- No hay prueba nueva hoy. Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-20 (autónoma)

**Tema del día (viernes):** canales de señales.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y lo hecho ya documentado. El registro diario
del 18 de noviembre llegó a las 12 carpetas (`tbot registro resumen`, solo conteos; 24 días cada una). La vigilancia de
canales (2026-11-20 11:25 UTC) y la grabación del libro de OKX (08:19 UTC) siguen corriendo.

**Búsqueda de canales nuevos:** sin resultado. t.me sigue sin abrir desde la nube (curl sin respuesta). Dos búsquedas
web solo devolvieron listas de advertencias y reseñas de afiliados, sin canales con señales no OTC fechadas
(p. ej. https://brokerlistings.com/scams/signals-telegram, https://plisio.net/es/crypto/best-crypto-signals). No se
añadió ningún canal.

**Hallazgo (error 60), revisando a mano las capturas, sin precios:**
- Las 485 señales auditadas de QuotexSignalfreee se publicaron **después** de su hora (todas, entrada a más de 12 h de
  la publicación): la regla «primera vez que llega esa hora» las pasaba al día siguiente. La tabla de ese canal
  (49,6 % el 13 de noviembre; 46,5 % hoy con 376) no medía nada real.
- El canal publica dos clases de mensajes con la misma plantilla: 626 en una línea, todos tardíos, y 635 en varias
  líneas, todos 1–3 min **antes** de la entrada. Solo se leían los tardíos.
- Tampoco se leían los formatos en varias líneas de los canales «Gavin» (PocketSignalsM1, PocketOptionSignalsM5) ni el
  «5Minute Expiration» de quotexsignals2814.

**Corrección (sin estudio nuevo):** Enmienda 2 del Estudio 32 (fb9a625, antes de cruzar con precios las señales que
añade) y su código con pruebas (514a7b9):
- se descartan las señales tardías;
- se leen los mensajes en varias líneas y el vencimiento escrito;
- se reaudita todo desde el 2026-10-29.
Con las reglas nuevas, sin precios, quedan verificables: QuotexSignalfreee 576, PocketSignalsM1 414,
PocketOptionSignalsM5 111, quotexsignals2814 98, gotraderssinaisfree 59 y Unidos 5, casi todas publicadas 1–5 min antes
de la entrada. La lectura original queda en `results/auditoria_canales_lectura_original/`. Deriv no abre desde la
nube: la reauditoría la hace el registro diario de GitHub (2026-11-21, 06:40 UTC).

**Pendientes con fecha**
- 2026-11-21: comprobar que la reauditoría corrió (`results/auditoria_canales/dias_auditados_enmienda2.txt`, carpetas de
  los 6 canales) y que el registro del 19 de noviembre llegó a las 12 carpetas.
- 2026-11-27 (viernes): primera tabla descriptiva con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Encontré un error en la revisión de canales de señales: contaba señales que el canal publicó DESPUÉS de la hora de
  entrada, y las pasaba al día siguiente. Por eso esa tabla no servía.
- Además, el programa no entendía los mensajes escritos en varias líneas, que son justo las señales que sí llegan a tiempo.
- Ya está corregido: desde mañana se revisan unas 1 200 señales de 6 canales, publicadas 1 a 5 minutos antes de entrar.
- El veredicto sigue siendo el 31 de enero. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-21 (autónoma)

**Tema del día (sábado):** robustez y calidad.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y lo hecho ya documentado. El registro diario
del 19 de noviembre llegó a las 12 carpetas (`tbot registro resumen`, solo conteos; 25 días cada una).

**Revisiones (sin precios nuevos de nuestras estrategias ni aciertos sellados):**
- **Reauditoría de canales (enmienda 2):** corrió en el registro diario del 2026-11-20 (15:50 UTC):
  `dias_auditados_enmienda2.txt` con 22 días (10-29 → 11-19). Señales auditadas: QuotexSignalfreee 566,
  PocketSignalsM1 413, PocketOptionSignalsM5 111, quotexsignals2814 98, gotraderssinaisfree 59, Unidos 5.
  - En los 4 canales grandes, todas se publicaron 0–4 min antes de la entrada: la zona horaria configurada (−3) es
    coherente. GavinVIPResults escribe «UTC-5», pero es un canal de resultados, no se audita.
  - 22 señales sin resultado: casi todas de quotexsignals2814 (USDMXN y otras) en sábados, domingos o viernes después
    de las 21 UTC, con el mercado cerrado (no hay precio de Deriv). Correcto que queden fuera.
  - Lector: en los 4 canales grandes, ningún mensaje con par y hora queda sin dirección por ambigüedad. Quedan fuera,
    por la lista de pares pre-registrada, ~220 señales no OTC de CADJPY, CHFJPY y CADCHF (Deriv no los tiene). La
    exclusión no depende del resultado: no sesga, solo reduce la muestra. No se cambia nada.
- **Grabación del libro de OKX (Estudio 56 y 62):** un solo hueco desde el 2026-11-09: **2026-11-16 de 03:30 a
  11:30 UTC** (~8 h, ~96 ventanas por moneda). Causa (Actions, run 43798897486): GitHub perdió la máquina a mitad
  del paso «Grabar el libro» (el paso nunca terminó; los pasos `if: always()` no llegaron a correr), así que se
  perdieron las ~5 h grabadas, y el vigía relanzó la cadena unas 3 h tarde (11:27 UTC). No es un fallo del código ni
  depende del resultado de las ventanas (el flujo ya lo advierte). La cadena sigue sana (run 44880706428 en curso).
  Si se repite, la mejora sería guardar a mitad de la grabación; hoy no compensa tocar el flujo.
- Vigilancia de canales: 12 canales con capturas hasta hoy o ayer. Pruebas: pasan todas.

**Estudio nuevo:** ninguno (día de revisión).

**Pendientes con fecha**
- 2026-11-27 (viernes): primera tabla descriptiva de canales con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy tocaba revisar que todo lo automático funcione. Funciona.
- La revisión corregida de los canales ya corrió: unas 1 250 señales de 6 canales, publicadas 1 a 4 minutos antes de
  entrar. El veredicto sigue siendo el 31 de enero.
- El domingo 16 de noviembre GitHub perdió 8 horas de grabación de OKX por una falla de sus máquinas. No afecta a
  las conclusiones; solo hay un poco menos de datos.
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-21 — sesión local (con Fredy): cierre del prompt de datos alternativos

- La investigación con agentes se cortó dos veces al apagarse el PC; se perdió lo descargado en el scratchpad, pero
  no los resultados de 7 de 8 agentes. La exploración de Reddit no se terminó: no hay fuente de texto utilizable en
  vivo.
- Informe: **docs/11_datos_alternativos.md**. Redes, posicionamiento y noticias: SIN SEÑAL; P7 cerrada (docs/08).
- Las dos pistas defensivas se recalcularon con código propio (D1 no es «poca confianza»: z −4,1 dentro de la
  confianza) → **Estudio 72**, pre-registrado (defc48c) con su evaluador (33e3833).
- Repaso de la nube del 16 al 21 de noviembre: la rutina no abrió estudios nuevos. Hubo una enmienda 2 del Estudio
  32 (error 60) y un hueco de 8 h en el libro de OKX el 16-nov (máquina perdida de GitHub). El registro está completo.


## 2026-11-21 (noche) — sesión local (con Fredy): modo de práctica del gran bot (idea 7)

- **Hecho:** `live/gran_vivo.py` junta en vivo los modelos congelados con sus metamodelos congelados (no se ajusta
  nada): blitz de BTC de IQ Option (8 opiniones, Estudios 66/68), OKX 5 min (6, Estudios 63/64) y OKX 15 min (8,
  Estudios 67/69), ETH y BTC. Mismo panel, sonido, Telegram, clic y diario que los modos blitz y OKX:
  `scripts/iniciar_gran.sh blitz|okx5|okx15` → `/gran-blitz`, `/gran-okx5`, `/gran-okx15`. El modo OKX ya sirve para
  contratos de 15 min (instrumento, resultado oficial y texto del aviso según la duración).
- **Paridad con datos reales (2026-11-19):** con las mismas entradas, las 12 opiniones en vivo salen IDÉNTICAS a
  `gran_bot.opiniones_dia` en 408 minutos, y la probabilidad final coincide con lo que guardó la nube en `gran5`
  (576 filas) y `gran15` (192) con diferencia ≤ 0,000005 (redondeo). Solo se leyeron probabilidades; ningún resultado.
- **Error 61 (corregido):** los modos en vivo tomaban como apertura de la vela la primera vela de 1 s, aunque
  estuviera vacía (Binance publica los segundos sin operaciones con apertura = cierre anterior). Pasa en el 11 % de
  los minutos de BTC y hasta el 62 % de DOGE. Con las velas de 1 s de la API, antes de corregir las opiniones de ETH,
  SOL, XRP y DOGE se desviaban hasta 0,019; ningún aviso cambió en 200 minutos. Corregido con `anticipada.apertura`
  (primera vela de 1 s con operaciones). El registro sellado no estaba afectado.
- **Velocidad:** con 5 monedas, la decisión tardaba 2–4 s. Ahora un hilo prepara en el segundo 35 lo que solo depende
  de velas cerradas (`Opinador.preparar`) y en el segundo 50 solo se bajan los segundos del minuto: 0,4 s en vivo.
- Pruebas nuevas: `tests/test_gran_vivo.py` (reglas = registro, opiniones en vivo = camino del registro con datos
  sintéticos, preparación, bucles, panel).

**Para Fredy**
- Ya puedes practicar con el gran bot: `scripts/iniciar_gran.sh blitz` (IQ Option, cuenta demo, de domingo 22:00 a
  viernes 17:00) o `scripts/iniciar_gran.sh okx5` / `okx15` (solo anotar). Da más avisos que los modos de un solo
  modelo; en desarrollo, con casi el mismo acierto.
- Sigue sin confirmar con datos nuevos (enero y abril de 2027). Solo práctica; nunca dinero real.

## 2026-11-22 (autónoma)

**Tema del día (domingo):** resumen semanal (2026-11-16 → 11-22) y repriorización de docs/10.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro
diario: las 12 carpetas con 26 días (2026-10-26 → 11-20; `tbot registro resumen`, solo conteos; corrida del
2026-11-21 a las 14:57 UTC). La vigilancia de canales (11:10 UTC de hoy) y la cadena del libro de OKX (grabación
iniciada a las 00:56 UTC, guardada a las 06:44 UTC) siguen corriendo. Pruebas: pasan todas.

**Resumen de la semana**
- **Investigación:** cinco días de búsqueda sin estudio nuevo, porque nada era realmente distinto de lo ya probado:
  - efecto de la apertura de Asia en BTC (no robusto);
  - sesgo del favorito en Kalshi (apoya el Estudio 62);
  - Hyperliquid (14–17 % de cuentas ganan; las grandes aciertan < 40 %);
  - efecto del cuarto de hora (10 s, demasiado corto para un clic);
  - horas de financiación en cripto (ya probado en el Estudio 33).
- **Calidad:**
  - error 60: la auditoría de canales contaba señales tardías; corregido con la enmienda 2 del Estudio 32,
    reauditoría hecha el 20-nov con ~1 250 señales de 6 canales;
  - hueco de 8 h en el libro de OKX el 16-nov (máquina perdida de GitHub, sin efecto en las conclusiones);
  - error 61 (sesión local): apertura de vela vacía en los modos en vivo; el registro sellado no estaba afectado.
- **Sesión local con Fredy (21-nov):**
  - informe de datos alternativos (docs/11: redes, posicionamiento y noticias, sin señal);
  - Estudio 72 pre-registrado (vetos D1 y D2);
  - modo de práctica del gran bot (`scripts/iniciar_gran.sh blitz|okx5|okx15`), con opiniones idénticas al registro.
- **Registro (solo conteos, 26 días):** el gran bot da muchas más señales que su base: OKX 5 min 1 234 frente a 793,
  OKX 15 min 706 frente a 451, blitz 1 078 frente a 236. Sus aciertos siguen sellados.

**Repriorización (docs/10):** la idea 7 queda hecha y baja; suben la 1 y la 1b (anotar en la demo de IQ Option el
precio de entrada, el empate y la hora al segundo), que ahora se pueden hacer practicando con el gran bot.

**Próximas fechas**
- 2026-11-27 (viernes): primera tabla descriptiva de canales con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62 (favorito de BTC 5 min en OKX al segundo 60), evaluación única.
- 2027-01-12: plazo para que Fredy confirme el horario del blitz de Bitcoin en IQ Option (idea 7b).
- 2027-01-19: confirmaciones pre-registradas, una vez cada una, y apertura del registro.
- 2027-01-31: veredicto de los canales (Estudio 32).

**Para Fredy**
- Semana tranquila: busqué ideas nuevas cinco días y ninguna valía una prueba; casi todo ya lo habíamos probado.
- Corregí un error en la revisión de canales (contaba señales publicadas tarde). El veredicto sigue el 31 de enero.
- Lo nuevo: ya puedes practicar con el «gran bot» (`scripts/iniciar_gran.sh blitz`), que da más avisos.
- Si practicas en la demo de IQ Option, anota la hora exacta, el precio de entrada y si hubo empate: es lo que más
  ayuda ahora.
- Próximas fechas: 13 de diciembre (una prueba de OKX) y 19 de enero (todas las confirmaciones).
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-23 (autónoma)

**Tema del día (lunes):** literatura y microestructura.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro
diario: las 12 carpetas con 27 días (`tbot registro resumen`, solo conteos). Vigilancia de canales (08:57 UTC) y
cadena del libro de OKX (11:45 UTC) siguen corriendo. Pruebas: pasan todas.

**Búsquedas (solo resúmenes del buscador; mdpi.com, link.springer.com, ceur-ws.org y substack no abren desde la nube):**
- Desequilibrio del flujo de órdenes en BTC/ETH con fotos de 1 s (Delphi Digital, feb-2026, blog): pierde la mitad de
  su valor en 5 s. Igual que nuestro Estudio 15.
- Procesos de Hawkes con eventos del libro de BTC/USD (Raffaelli et al., Decisions in Economics and Finance 2026;
  https://arxiv.org/abs/2312.16190): necesita el libro evento a evento; no hay historia pública.
- Umbral de confianza posterior (Kuznetsov, Algorithms 18(12) 758, https://www.mdpi.com/1999-4893/18/12/758): misma
  lección que nuestros Estudios 20–21; lo mejor a 400–600 min. Un 82,68 % de otro artículo del autor, no verificado.
- Divisas a las 17:00 de NY (Krohn, Mueller y Whelan; Mueller, BIS): diferencial máximo; patrón de horas, compatible
  con el Estudio 34 (minutos).
Detalle en docs/06, 3k.

**Estudio nuevo:** ninguno. Nada era distinto de lo ya probado o hacía falta un libro de órdenes que no existe en
historia pública.

**Pendientes con fecha**
- 2026-11-27 (viernes): tabla descriptiva de canales con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62. 2027-01-19: confirmaciones y apertura del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy leí estudios recientes sobre cómo se mueve el precio segundo a segundo. Nada nuevo para probar.
- Confirman lo que ya vimos: la información de las compras y ventas dura muy pocos segundos, y lo que más sube el
  acierto es operar solo cuando el modelo está muy seguro.
- Un artículo dice 82 % de acierto, pero no se puede revisar cómo lo midió y es a varias horas: no le creemos.
- Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-24 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
las 12 carpetas con 28 días (`tbot registro resumen`, solo conteos). Vigilancia de canales y cadena del libro de OKX
siguen corriendo (últimos commits de hoy 05:57 y 10:58 UTC). Pruebas: pasan todas.

**Búsquedas (solo resúmenes del buscador; detalle y fuentes en docs/06, 3l):**
- Darwinex (resumen DarwinIA de enero de 2026): rentabilidades y caídas, sin aciertos, antes de comisiones.
- Señales de MQL5 ligadas a Darwinex: cuentas sueltas autodeclaradas (57 % en 962 operaciones; 12 % con 1:200).
- iSAM Securities (vía Finance Magnates): el 1 % de las cuentas ganadoras se lleva el 66,5 % de la ganancia.
- Reseña de «The Winning Trade» (2023): la mayoría acierta más de la mitad y aun así el 82 % pierde dinero.

**Estudio nuevo:** ninguno. Nada distinto de lo ya revisado (docs/06, 3b, 3c y 3h). Las ideas de mayor prioridad de
docs/10 dependen de Fredy (7b, 1, 1b) o esperan a enero (7c, 7d); la 1c sigue marcada como probablemente débil.

**Pendientes con fecha**
- 2026-11-27 (viernes): tabla descriptiva de canales con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62. 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura
  del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy busqué otra vez traders con historial verificado (Darwinex, MQL5). Nada nuevo para probar.
- Lo de siempre: muchos aciertan más de la mitad de sus operaciones y aun así pierden dinero, y casi toda la ganancia
  se la lleva el 1 % de las cuentas.
- Todo lo automático sigue funcionando (28 días registrados). Nada cambió en el bot.
- Si practicas en la demo de IQ Option, anota la hora exacta, el precio de entrada y si hubo empate.
- Solo demo; no operes con dinero real.

## 2026-11-25 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min (o el de ETH).

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
las 12 carpetas con 29 días (`tbot registro resumen`, solo conteos). Vigilancia de canales (02:20 UTC) y cadena del libro
de OKX (10:11 UTC) siguen corriendo. Pruebas: pasan todas.

**Búsquedas (solo resúmenes del buscador; researchsquare.com y mdpi.com no abren desde la nube; detalle en docs/06, 3m):**
- Perpetuo frente a contado al segundo: ningún estudio revisado de 2026; un preprint (Research Square) compara Binance con
  Hyperliquid (~0,48 s de demora de Hyperliquid), con casillas de 5 s. Lo demás son cifras de volumen.
- Variables de varios plazos (Forecasting 8(3) 40, 2026): AUC 0,60 no basta; lo útil es de 4 h o más.
- «Separation Index» (arXiv 2406.17083): otra forma de filtrar por confianza (ya en los Estudios 20–21).

**Estudio nuevo:** ninguno. La única pieza sin probar (perpetuo de Binance en los segundos 0–49) queda como idea 2c de
docs/10, de baja prioridad: el Estudio 24 y el Estudio 15 indican que esa información se pierde antes del clic a +10 s.

**Pendientes con fecha**
- 2026-11-27 (viernes): tabla descriptiva de canales con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62. 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura
  del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy busqué formas de mejorar el modelo de Bitcoin de 1 minuto. No encontré nada nuevo que valga una prueba.
- La única idea sin probar (usar el precio de los futuros de Binance segundo a segundo) probablemente no sirve para un
  clic humano: esa información se pierde en menos de 10 segundos. La dejo anotada.
- Todo lo automático sigue funcionando (29 días registrados). Nada cambió en el bot.
- Solo demo; no operes con dinero real.

## 2026-11-26 (autónoma)

**Tema del día (jueves):** reversión nocturna en divisas (21–24 UTC) y mecanismos parecidos.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
las carpetas con 30 días (`tbot registro resumen`, solo conteos). Vigilancia de canales (último archivo 2026-11-25) y
cadena del libro de OKX (09:25 UTC de hoy) siguen corriendo. Pruebas: pasan todas.

**Búsquedas (solo resúmenes del buscador; kalshi.com y datawallet.com no abren desde la nube; detalle en docs/06, 3n):**
- Nadex: binarias de divisas de 5 min liquidadas con la media de 10 precios medios, pero cerradas de 17:00 a 18:05 NY,
  justo nuestra hora fuerte.
- IG digital 100s de 5 min: precio medio de IG; producto británico, no disponible en Colombia.
- Kalshi: serie EUR/USD de 15 min (KXEURUSD15M), fuente probable Pyth; acceso desde Colombia sin confirmar.

**Estudio nuevo:** ninguno. Lo encontrado no se puede probar con datos públicos ni operar desde Colombia por ahora; queda
como idea 5b de docs/10 (baja prioridad, solo sesión local).

**Pendientes con fecha**
- 2026-11-27 (viernes): tabla descriptiva de canales con la lectura enmendada (sin veredicto).
- 2026-12-13: Estudio 62. 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura
  del registro. 2027-01-31: canales.

**Para Fredy**
- Hoy busqué dónde se podría operar la «reversión nocturna» de divisas con un precio justo. No encontré dónde.
- Dato curioso: la plataforma que paga con precio justo (Nadex, solo para EE. UU.) cierra justo a la hora en que la
  estrategia funciona mejor. Eso sugiere que parte de esa ventaja es un efecto del precio, no dinero que se pueda cobrar.
- Kalshi tiene contratos de euro/dólar de 15 minutos, pero no sé si abre a esas horas ni si es legal en Colombia. Lo
  dejo anotado, sin prisa.
- Todo lo automático sigue funcionando (30 días registrados). Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-27 (autónoma)

**Tema del día (viernes):** canales de señales.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
las 12 carpetas con 31 días (`tbot registro resumen`, solo conteos). Vigilancia de canales (archivos del 2026-11-27) y
cadena del libro de OKX (08:38 UTC de hoy) siguen corriendo; la reauditoría de canales llega hasta el 2026-11-25. Pruebas:
pasan todas.

**Búsqueda de canales nuevos:** sin resultado. t.me sigue sin abrir desde la nube (curl sin respuesta). Las búsquedas web
solo devolvieron otra vez vfxAlert_binarysignals (Pocket Option OTC, descartado el 2026-11-06;
https://t.me/s/vfxAlert_binarysignals/1345), reseñas de afiliados con aciertos sin método
(https://coinspot.io/en/trading/best-quotex-signals-telegram-channels/) y listas de advertencias
(https://brokerlistings.com/es/scams/signals-telegram). No se añadió ningún canal.

**Tabla descriptiva (`tbot canales tabla`, lectura enmendada del Estudio 32, SIN veredicto hasta el 2027-01-31):**

| Canal | Verificadas | Acierto 1.ª entrada | Lím. inf. 95 % |
|---|---|---|---|
| QuotexSignalfreee | 672 | 51,6 % | 47,9 % |
| PocketSignalsM1 | 494 | 47,0 % | 42,6 % |
| PocketOptionSignalsM5 | 113 | 51,3 % | 42,2 % |
| quotexsignals2814 | 98 | 42,9 % | 33,5 % |
| gotraderssinaisfree | 58 | 48,3 % | 35,9 % |
| Unidos | 5 | 20,0 % | 3,6 % |

Lo que se ve (descriptivo): todos alrededor del azar o por debajo; ninguno cerca del 54,05 % que haría falta con pago
85 %. Las señales publicadas a tiempo (1–4 min antes) no se comportan mejor que las tardías que se descartaron.

**Estudio nuevo:** ninguno (el tema del día no da para uno; las ideas de mayor prioridad de docs/10 dependen de Fredy o
esperan a enero).

**Pendientes con fecha**
- 2026-12-13: Estudio 62. 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura
  del registro. 2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy revisé los canales de Telegram que vigilamos, ya con la corrección de la semana pasada (solo señales publicadas
  antes de la hora de entrada).
- Con unas 1 400 señales revisadas, ningún canal acierta más que tirar una moneda; algunos aciertan menos.
- Para ganar con pago del 85 % hace falta acertar al menos 54 de cada 100. Ninguno se acerca.
- No encontré canales nuevos que valga la pena vigilar. El veredicto oficial sigue siendo el 31 de enero.
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-28 (autónoma)

**Tema del día (sábado):** robustez y calidad.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
las 12 carpetas con 32 días (2026-10-26 → 11-26; `tbot registro resumen`, solo conteos). Vigilancia de canales (10:16 UTC
de hoy) y cadena del libro de OKX (guardado a las 07:50 UTC; la grabación siguiente ya corre) funcionan.

**Revisiones (sin precios nuevos de nuestras estrategias ni aciertos sellados; nada se unió con su resultado):**
- **Datos del Estudio 62** (se evalúa una vez desde el 2026-12-13), revisados ANTES de la evaluación y sin cruzar el libro
  con el resultado:
  - BTC 5 min, foto del segundo 60: 4 801 fotos, 0 errores, 0 duplicadas; libros ordenados (mejor precio primero) en
    todas; la foto llega 0,45–2,2 s después del segundo 60 (mediana 0,68 s).
  - 4 800 de las 4 801 ventanas ya tienen resultado oficial (la que falta es la más reciente).
  - Único hueco: 2026-11-16 de 03:30 a 11:30 UTC (ya conocido; máquina perdida de GitHub).
  - Etiqueta: en los 60 333 resultados de OKX guardados, «1» = cierre > partida y «2» = cierre < partida, sin
    excepciones; los 16 empates (cierre = partida) cuentan como «Al alza». El código del Estudio 62 usa el resultado
    oficial (como dice su pre-registro) y el del Estudio 54 también trata el empate como «Al alza» (`settle >= strike`):
    coherente. No se cambia nada.
  - Pequeña diferencia de redacción: el pre-registro dice «si una ventana tiene dos fotos, cuenta la primera», y el
    código salta primero las fotos con error. Hoy no hay ni duplicadas ni errores, así que no cambia nada.
- **Libro de antes de la ventana (Estudio 56):** desde el 2026-11-20, 287–288 ventanas por día y moneda (de 288), sin
  errores. Únicos huecos desde el inicio: 2026-11-08 (arranque) y 2026-11-16. Los nombres de contrato del registro
  sellado coinciden con los del libro: ETH 104 de 104 señales desde el 2026-11-09, BTC 359 de 360 (la que falta cae en el
  hueco del 16-nov). Solo se leyeron nombres, no aciertos.
- Conteo del registro de OKX 5 min (sin aciertos): ETH sigue dando pocas señales (1–13 por día esta semana; en
  desarrollo 25,5) y BTC 5–49. Ya conocido (mercado tranquilo); el Estudio 55 amplía la muestra hasta abril si no llega a
  300.

**Estudio nuevo:** ninguno (día de revisión). No se halló ningún error nuevo.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy tocaba revisar que todo lo automático funcione. Funciona, sin huecos nuevos.
- Revisé con cuidado los datos de la prueba de OKX del 13 de diciembre (comprar al favorito al minuto 1): están
  completos y limpios. No miré si gana o pierde; eso se ve una sola vez ese día.
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-29 (autónoma)

**Tema del día (domingo):** resumen semanal (2026-11-23 → 11-29) y repriorización de docs/10.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
las 12 carpetas con 33 días (2026-10-26 → 11-27; corrida del 2026-11-28 a las 15:50 UTC; `tbot registro resumen`, solo
conteos). Vigilancia de canales (08:40 UTC de hoy) y cadena del libro de OKX (guardado a las 07:03 UTC de hoy) siguen
corriendo. Pruebas: pasan todas.

**Resumen de la semana**
- **Investigación (lunes a viernes), sin estudio nuevo:** nada era distinto de lo ya probado o se podía probar con datos
  públicos (detalle y fuentes en docs/06, 3k–3n):
  - literatura de microestructura: la información del flujo de órdenes dura segundos (igual que el Estudio 15);
  - historial verificado (Darwinex, MQL5, iSAM): acertar más de la mitad no impide perder; el 1 % se lleva casi todo;
  - BTC 1 min: única pieza sin probar, el perpetuo de Binance en los segundos 0–49 (idea 2c, baja prioridad);
  - reversión nocturna: Nadex (precio medio) cierra justo a la hora fuerte; Kalshi EUR/USD 15 min sin comprobar (idea 5b);
  - canales: primera tabla con la lectura enmendada; los 6 canales entre 42,9 % y 51,6 %, ninguno cerca del 54,05 %.
- **Calidad (sábado):** los datos del Estudio 62 y del libro de OKX están completos y limpios (único hueco, el ya conocido
  del 16-nov). Ningún error nuevo.
- **Registro (solo conteos, 33 días):** el gran bot sigue dando más señales que su base (OKX 5 min 1 478 frente a 958;
  OKX 15 min 852 frente a 548; blitz 1 320 frente a 313). ETH sigue con pocas señales (OKX 5 min 263 en 33 días, ~8 por
  día frente a 25,5 en desarrollo; ETH 1 min con p ≥ 0,60: 0). Aciertos sellados.

**Repriorización (docs/10):** sin cambios de orden. Se anota el procedimiento del Estudio 62: el domingo 2026-12-13 la
rutina añade `tbot research study62` a la cola y lo documenta al día siguiente.

**Próximas fechas**
- 2026-12-13: Estudio 62, evaluación única (por la cola de GitHub).
- 2027-01-12: plazo para que Fredy confirme el horario del blitz de Bitcoin en IQ Option (idea 7b).
- 2027-01-19: confirmaciones pre-registradas, una vez cada una, y apertura del registro.
- 2027-01-31: veredicto de los canales (Estudio 32).

**Para Fredy**
- Otra semana tranquila: busqué ideas nuevas cinco días y ninguna valía una prueba.
- Los canales de Telegram siguen sin acertar más que una moneda al aire.
- Todo lo automático funciona: 33 días de señales guardadas, sin mirar si ganan (eso se abre el 19 de enero).
- El 13 de diciembre se hace, una sola vez, la prueba de OKX (comprar al favorito al minuto 1).
- Si practicas en la demo de IQ Option, anota la hora exacta, el precio de entrada y si hubo empate.
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-11-30 (autónoma)

**Tema del día (lunes):** literatura y microestructura.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
34 días (`tbot registro resumen`, solo conteos; último commit del registro 2026-11-29 15:51 UTC). Vigilancia de canales
(08:02 UTC de hoy) y cadena del libro de OKX (12:04 UTC de hoy) siguen corriendo. Pruebas: pasan todas.

**Búsquedas (solo resúmenes del buscador; arxiv.org no resolvió desde la nube; detalle y fuentes en docs/06, 3o):**
- Volatilidad y tendencia previa (https://arxiv.org/abs/2611.04533): el rebote compra/venta infla la varianza a 2 s y casi
  no pesa a 1 min. Compatible con que nuestra ventaja de BTC viva en el último precio y en los primeros segundos.
- Encuesta de predicción de BTC (https://arxiv.org/abs/2606.00071): la autocorrelación corta se explica por rebote,
  descubrimiento lento y flujo de órdenes; no sobrevive a plazos largos.
- NYDIG (https://www.nydig.com/research/correct-coinbase-premium-implies-capital-flight): la prima de Coinbase mezcla
  BTC con USDT; es la frontera USD/USDT que ya vimos en los Estudios 37, 38 y 41.
- Lo demás ya estaba anotado (2602.00776, Delphi Digital, Binance frente a Hyperliquid, cuarto de hora).

**Estudio nuevo:** ninguno. Nada aporta una variable nueva que se pueda probar con datos públicos.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy leí estudios nuevos sobre cómo se forma el precio segundo a segundo. Nada nuevo para probar.
- Explican lo que ya sabíamos: la ventaja de Bitcoin está en el precio de Binance (y bolsas en USDT) y dura muy pocos
  segundos; con otras plataformas o con un clic lento se pierde.
- Todo lo automático sigue funcionando (34 días registrados). Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-12-01 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
35 días (`tbot registro resumen`, solo conteos). Vigilancia de canales y cadena del libro de OKX siguen corriendo
(último libro guardado: 2026-12-01 02:15 UTC; último commit de vigilancia: 10:47 UTC de hoy). Pruebas: pasan todas.

**Búsquedas (solo resúmenes del buscador; kucoin.com y cryptobriefing.com no resolvieron desde la nube; detalle y
fuentes en docs/06, 3p):**
- Kalshi, 72,1 M de operaciones (Becker, resumen de KuCoin): a 0,50, *makers* +2,66 % y *takers* −2,65 %. Apoya la
  idea 1d (OKX dejando la orden puesta), sin medir la selección adversa.
- OddsShopper: en Kalshi 15 min la ventaja se la queda el diferencial; sin ventaja repetible en dos semanas (una fuente).
- Roosevelt Institute: ~583,5 M USD perdidos por minoristas *takers* en Kalshi. Galaxy: 69 % de cuentas de Polymarket
  por debajo del equilibrio. Minoristas: 63,8 % de acierto con ganancia/pérdida 0,5.

**Estudio nuevo:** ninguno. Nada da una regla o variable nueva que se pueda probar con datos públicos.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy busqué datos de gente que gana de verdad en apuestas cortas tipo «sube/baja».
- Lo que se repite: en esos mercados gana sobre todo quien deja su orden puesta y espera, no quien compra al precio
  que hay. La mayoría de la gente pierde aunque acierte más de la mitad.
- No encontré nada nuevo para probar. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-12-02 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min o el de ETH.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
37 días (`tbot registro resumen`, solo conteos). Vigilancia de canales (08:54 UTC de hoy) y cadena del libro de OKX
(último guardado 2026-12-02 07:16 UTC) siguen corriendo.

**Búsquedas (solo resúmenes del buscador; detalle y fuentes en docs/06, 3q):**
- https://arxiv.org/abs/2602.00776 (ya conocido): añade el *micro-price* de Stoikov, que exige el libro al segundo.
- https://arxiv.org/abs/2607.09230: el flujo de órdenes predice la liquidez, no la dirección, y solo suma sobre el libro L2.
- https://link.springer.com/article/10.1007/s10203-026-00570-z: Hawkes, signo del siguiente cambio de precio (no 1 min).
- https://www.mdpi.com/2571-9394/8/3/40: AUC 0,60 no basta para ganar con BTC (≥ 15 min).

**Estudio nuevo:** ninguno. Nada aporta una variable nueva que se pueda probar con datos públicos hasta el 2026-10-25.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy busqué estudios nuevos para mejorar el modelo de Bitcoin y Ethereum a 1 minuto.
- Lo nuevo necesita ver todas las órdenes de compra y venta segundo a segundo, y esos datos no son públicos.
- Otro estudio confirma lo que ya vimos: que un modelo «acierte un poco mejor» en el papel no significa que gane dinero.
- Todo lo automático sigue funcionando (37 días registrados). Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-12-03 (autónoma)

**Tema del día (jueves):** mejorar la reversión nocturna en divisas (21–24 UTC) o mecanismos parecidos.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
38 días (`tbot registro resumen`, solo conteos). Vigilancia de canales (11:25 UTC de hoy) y cadena del libro de OKX
(último guardado 2026-12-03 00:41 UTC) siguen corriendo.

**Búsquedas (solo resúmenes del buscador; kalshi.com, help.kalshi.com, public.com, cftc.gov y docs.pyth.network no
resuelven desde la nube; la API de Kalshi y la de Pyth las rechaza el proxy; detalle y fuentes en docs/06, 3r):**
- Kalshi EUR/USD 15 min (idea 5b): liquida con **Pyth** (partida al abrir la ventana, cierre al final; según Public.com,
  fuente secundaria). Hay contratos el domingo por la noche; entre semana a las 17:00–18:00 NY no se vio ninguno.
- No se pudo saber si Pyth pausa sus divisas a las 17:00 NY (sí lo hace en metales, como CME).
- Acceso desde Colombia: fuentes contradictorias.

**Estudio nuevo:** ninguno. La ventana de Kalshi es fija de 15 min (la reversión a 15 min ya falló en Deriv, 53,8 %,
Estudio 39) y es un libro con bots (Estudio 59). Sin el historial de Pyth no hay nada que medir. Se deja en docs/10 un
paso concreto de 10 minutos para una sesión local (ver si Pyth tiene precios de 21 a 23 UTC).

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy busqué una plataforma que pague la «reversión de la noche» en divisas con un precio justo.
- La única candidata (Kalshi, EUR/USD a 15 min) tiene dos problemas: la ventana es de 15 min fijos (a 15 min la
  ventaja ya no aparecía) y no está claro que se pueda usar desde Colombia.
- No hay nada nuevo para probar. Todo lo automático sigue funcionando (38 días registrados).
- Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-12-04 (autónoma)

**Tema del día (viernes):** canales de señales.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
38 días, sin huecos hasta el 2026-12-02 (`tbot registro resumen`, solo conteos); la corrida de hoy aún no había empezado
a las 12:09 UTC (horario de GitHub poco fiable, ítem 46). Vigilancia de canales (archivos del 2026-12-04) y cadena del
libro de OKX (último guardado 2026-12-04 05:42 UTC) siguen corriendo. Pruebas: pasan todas.

**Búsqueda de canales nuevos:** sin resultado. t.me sigue bloqueado desde la nube (proxy 403). Las búsquedas web solo
devolvieron otra vez vfxAlert_binarysignals (OTC, descartado; https://t.me/s/vfxAlert_binarysignals/998), hilos
promocionales de una misma cuenta en EarnForex sin aciertos verificados
(https://www.earnforex.com/forum/threads/alpari-telegram-signals-channel-assessed-not-assumed.54967/), una reseña de
afiliados (https://coinspot.io/en/trading/best-quotex-signals-telegram-channels/) y una lista de advertencias
(https://brokerlistings.com/es/scams/signals-telegram). No se añadió ningún canal.

**Tabla descriptiva (`tbot canales tabla`, lectura enmendada del Estudio 32, SIN veredicto hasta el 2027-01-31):**

| Canal | Verificadas | Acierto 1.ª entrada | Lím. inf. 95 % |
|---|---|---|---|
| QuotexSignalfreee | 748 | 52,1 % | 48,6 % |
| PocketSignalsM1 | 616 | 47,7 % | 43,8 % |
| PocketOptionSignalsM5 | 137 | 54,0 % | 45,7 % |
| quotexsignals2814 | 100 | 43,0 % | 33,7 % |
| gotraderssinaisfree | 58 | 48,3 % | 35,9 % |
| Unidos | 5 | 20,0 % | 3,6 % |

Lo que se ve (descriptivo): igual que hace una semana. PocketOptionSignalsM5 subió a 54,0 %, pero con 137 señales su
límite inferior (45,7 %) está muy por debajo del 50 %; no se le da peso. Ningún canal tiene límite inferior sobre el azar.

**Estudio nuevo:** ninguno (el tema no da para uno; la siguiente fecha es el Estudio 62).

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy revisé otra vez los canales de Telegram que vigilamos (unas 1 660 señales comprobadas).
- Ninguno acierta claramente más que tirar una moneda; uno marca 54 %, pero con tan pocas señales puede ser suerte.
- No encontré canales nuevos que valga la pena vigilar. El veredicto oficial sigue siendo el 31 de enero.
- Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-12-05 (autónoma)

**Tema del día (sábado):** robustez y calidad.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
39 días (2026-10-26 → 12-03) en todas las carpetas (`tbot registro resumen`, solo conteos). Vigilancia de canales
(archivos de hoy) y cadena del libro de OKX (guardado a las 10:42 UTC de hoy) funcionan. Pruebas: pasan todas.

**Revisiones (sin precios nuevos de nuestras estrategias ni aciertos sellados):**
- **Código de los Estudios 64 y 70 frente a sus pre-registros:** coinciden (costo 0,5312, margen 0,02, franja
  [0; 0,02) del fin de semana por inicio de ventana UTC, remuestreo por semanas ISO con sus semillas, miradas enero
  α 0,01 / abril α 0,04, «abril solo si enero no pasó», bloqueo si falta un día). Sin cambios.
- **Completitud del registro del gran bot** (solo se contó si el campo de resultado está vacío, sin mirar su valor):
  `gran5` 22 464 filas (39 × 576, completo), 28 sin resultado; `gran15` 7 488 filas, 22 sin resultado; `granblitz`
  1 751 filas, 0 sin resultado. Ningún día con más de 2 % sin resultado.
- **Hallazgo:** de las confirmaciones que se evalúan desde el 2027-01-19, solo 9 tenían su comando de evaluación
  escrito (49, 56, 58, 60, 62, 64, 70, 71, 72). Faltaban 16: 12, 14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46, 52, 55,
  68 y 69. Escribir ese código en enero, con los datos ya a la vista, sería un riesgo (tentación de ajustarlo).
  - **Hecho hoy: evaluador del Estudio 55** (OKX 5 min, ETH y BTC; `tbot research study55`), al pie de la letra del
    pre-registro 1067c6f, con 6 pruebas sintéticas: bloqueo antes del 2027-01-19, una sola evaluación por hipótesis,
    bloqueo si falta un día, ampliación hasta 300 operaciones contando solo operaciones (nunca aciertos) y tope del
    2027-04-26. Lo que el pre-registro no decía con palabras quedó en una nota de procedimiento fechada en docs/01
    (cuantil unilateral 2,5 %, semilla 55, binomial exacta, Wilson bilateral).
  - Los otros 15 quedan anotados en docs/10 con plazo antes del 2027-01-18.

**Estudio nuevo:** ninguno (día de revisión).

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (`tbot research study62`, por la cola de GitHub).
- Antes del 2027-01-18: escribir los evaluadores que faltan (docs/10, inventario).
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy tocaba revisar que todo funcione: el registro diario, la vigilancia de canales y la grabación de OKX van bien.
- Encontré algo que arreglar a tiempo: muchas de las pruebas finales de enero aún no tenían su «programa de
  calificación» escrito. Conviene escribirlo ANTES de ver los datos, para no caer en la tentación de acomodarlo.
- Hoy dejé listo el de OKX 5 minutos (ETH y BTC). Los demás se irán escribiendo antes del 18 de enero.
- Nada cambió en las señales. Solo demo; no operes con dinero real.

## 2026-12-06 (autónoma)

**Tema del día (domingo):** resumen semanal (2026-11-30 → 12-06) y repriorización de docs/10.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
40 días en todas las carpetas (último commit «Registro diario 2026-12-05»; `tbot registro resumen`, solo conteos).
Vigilancia de canales (03:55 UTC de hoy) y cadena del libro de OKX (09:55 UTC de hoy) siguen corriendo.

**Resumen de la semana**
- **Investigación (lunes a jueves), sin estudio nuevo** (detalle y fuentes en docs/06, 3o–3r y entradas de cada día):
  - microestructura: la información de los segundos se pierde rápido; lo nuevo exige el libro completo al segundo, que
    no es público;
  - historial verificado: en los mercados «sube/baja» gana sobre todo quien deja la orden puesta (*maker*);
  - Kalshi EUR/USD 15 min: liquida con Pyth, ventana fija de 15 min y acceso dudoso desde Colombia; no se probó nada.
- **Canales (viernes):** tabla descriptiva hasta el 12-02; ninguno con límite inferior sobre el 50 %. Sin canales nuevos
  (t.me sigue bloqueado desde la nube).
- **Calidad (sábado):** registros del gran bot completos; hallazgo: 16 confirmaciones sin código de evaluación; se
  escribió el del Estudio 55.
- **Hoy:** evaluador de los **Estudios 16 (H16b) y 21** (`tbot research study16conf` y `study21`,
  `research/confirmacion_btc.py`, 5 pruebas sintéticas), al pie de los pre-registros, con nota de procedimiento fechada
  en docs/01. Se niegan a correr antes del 2027-01-19, exigen todos los días registrados y se ejecutan una sola vez.
  **Hallazgo:** H16a nunca tuvo modelo congelado (solo se congeló H16b); queda como decisión pendiente antes del
  2027-01-18 (congelar uno con datos ≤ 2026-10-25 o declararla no evaluada). No se calculó nada con datos nuevos.
- **Registro (solo conteos, 40 días):** OKX 15 min, gran bot 1 080 señales frente a 677 de la base; blitz, 1 644 frente
  a 408. Aciertos sellados.

**Repriorización (docs/10):** sube arriba escribir los evaluadores que faltan (quedan 13: 12, 14, 15, 19, 29, 35, 40, 43,
44, 46, 52, 68, 69) más la decisión sobre H16a. Lo demás, igual.

**Próximas fechas**
- 2026-12-13 (domingo): añadir `tbot research study62` a la cola (evaluación única) y documentarlo al día siguiente.
- Antes del 2027-01-18: evaluadores restantes y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de los canales (Estudio 32).

**Para Fredy**
- Semana tranquila: busqué ideas nuevas cuatro días y ninguna valía una prueba; los canales siguen sin ganarle al azar.
- Estoy dejando listos los «programas de calificación» de las pruebas finales de enero, antes de ver los datos, para
  que nadie (ni yo) pueda acomodarlos. Hoy quedó el de la señal de Bitcoin a 1 minuto (y su versión con p ≥ 0,60).
- Encontré un cabo suelto: una de las dos variantes de esa señal (avisar en el segundo 55) nunca se congeló; lo decido
  antes del 18 de enero. La que usa tu demo (segundo 50) sí está congelada.
- El 13 de diciembre se hace, una sola vez, la prueba de OKX (comprar al favorito al minuto 1).
- Todo lo automático sigue funcionando (40 días registrados). Solo demo; no operes con dinero real.

## 2026-12-07 (autónoma)

**Tema del día (lunes):** literatura y microestructura; además, el siguiente evaluador pendiente (docs/10, prioridad 1).

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
41 días en todas las carpetas (`tbot registro resumen`, solo conteos). Vigilancia de canales (03:23 UTC) y libro de OKX
(09:08 UTC) siguen corriendo.

**Búsquedas (solo resúmenes; arxiv.org no abrió por límite de la red):**
- reversión de 15 min en 183 pares de cripto, débil en acciones (https://arxiv.org/pdf/2608.21888): variante de lo ya
  probado (Estudio 18, sin señal con pago 85 %); sin estudio. Detalle en docs/06, 3s;
- lo demás ya estaba anotado: efecto del cuarto de hora (2607.09426), microestructura explicable (2602.00776), Krohn,
  Mueller y Whelan y la pausa de CME a las 17:00 NY (https://www.cmegroup.com/news/2026/when-fx-futures-pause.html),
  Hawkes sobre el libro (https://link.springer.com/article/10.1007/s10203-026-00570-z; necesita datos no públicos).

**Hecho hoy: evaluador del Estudio 35** (ETH con p ≥ 0,60; `tbot research study35`, `research/confirmacion_eth.py`, 6
pruebas sintéticas), al pie del pre-registro, con nota de procedimiento fechada en docs/01. No se leyó ninguna fila del
registro de ETH. Conteo permitido: 85 señales en 41 días y **ninguna con p ≥ 0,60**, así que casi seguro terminará
«sin muestra suficiente», como ya advertía su nota del 2026-10-29. No se cambia nada.

**Estudio nuevo:** ninguno.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (añadir `tbot research study62` a la cola).
- Antes del 2027-01-18: evaluadores que faltan (12, 14, 15, 19, 29, 40, 43, 44, 46, 52, 68, 69) y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy leí artículos nuevos: uno dice que en cripto el cuarto de hora siguiente tiende a ir al revés del anterior, pero
  eso ya lo habíamos probado a nuestro modo y no daba para ganar. Nada nuevo que probar.
- Dejé listo el «programa de calificación» de la señal de ETH para enero, antes de ver resultados.
- Aviso honesto: la señal de ETH con confianza alta (p ≥ 0,60) no ha salido ni una vez en 41 días; en enero
  probablemente dirá «no hubo suficientes operaciones para saber».
- Todo lo automático sigue funcionando. Solo demo; no operes con dinero real.

## 2026-12-08 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado; además, el siguiente evaluador
pendiente (docs/10, prioridad 1).

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado. Registro diario:
42 días en todas las carpetas (`tbot registro resumen`, solo conteos). Vigilancia de canales y libro de OKX (02:06 UTC de
hoy) siguen corriendo.

**Búsquedas (solo resúmenes; ideas.repec.org y kucoin.com no abren desde la nube; detalle en docs/06, 3t):**
- Polymarket, 1,72 millones de cuentas (LBS y Yale, según
  https://www.theblock.co/amp/post/398902/skilled-polymarket-traders-are-a-3-minority-and-everyone-else-funds-their-gains-study):
  3,14 % «ganadores con habilidad», separados de la suerte con un placebo de signos al azar;
- Motley Fool (https://www.fool.com/research/prediction-markets-vs-stock-market-returns/): > 82 % de ~313 000 billeteras
  perdió en 2025; el 1 % de arriba se llevó ~85 % de las ganancias;
- acierto alto con pérdidas: minoristas 63,8 % de acierto con relación ganancia/pérdida 0,5
  (https://briefglance.com/articles/retail-traders-win-64-of-trades-but-still-lose-money-report-finds).
- Lectura: nada que copiar; confirma que quien gana es una minoría rápida e informada (riesgo de selección adversa que
  mide el Estudio 56). Sin estudio.

**Hecho hoy: evaluador del Estudio 52** (blitz de ETH, H52a todas y H52b p ≥ 0,57; `tbot research study52`,
`research/study52.py`, 5 pruebas sintéticas), con nota de procedimiento fechada en docs/01 (commit 07e6878, antes del
código 464c66b): lo que el pre-registro no decía se tomó de la implementación del Estudio 51. Se niega a correr antes del
2027-01-19, exige todos los días registrados, amplía la muestra contando solo operaciones y evalúa cada hipótesis una
vez. **Transparencia:** al mirar la estructura del registro `blitz_eth` se vio por descuido una sola fila (la primera
del 2026-10-26, con su resultado). No cambia nada; queda anotado en la nota de docs/01.

**Estudio nuevo:** ninguno.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (añadir `tbot research study62` a la cola).
- Antes del 2027-01-18: evaluadores que faltan (12, 14, 15, 19, 29, 40, 43, 44, 46, 68, 69) y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy busqué gente con historial verificado que acierte mucho. Un estudio grande de Polymarket dice que solo 3 de cada
  100 cuentas ganan por habilidad, y parecen robots. Nada que copiar.
- Dejé listo el «programa de calificación» de la señal blitz de ETH para enero, antes de ver resultados.
- Recuerda: en IQ Option el blitz de ETH es OTC (precio propio), así que esa señal es solo una medida científica.
- Todo lo automático sigue funcionando (42 días registrados). Solo demo; no operes con dinero real.

## 2026-12-05 → 12-08 — sesión local (con Fredy): «cómo vamos», tres revisiones adversarias y correcciones

**Pedido:** «cómo vamos» (estado tras dos semanas de trabajo autónomo) y, después del informe, «sí, corrígelas».

**Estado (solo conteos; nada sellado abierto):**
- Registro diario: 40 de 40 días en las 12 carpetas (2026-10-26 → 12-04).
- Señales del gran bot frente a su base: OKX 5 min 1 863 / 1 182; OKX 15 min 1 080 / 677; blitz 1 644 / 408.
- GitHub sin fallos en la cola (43 ejecuciones), la vigilancia (53), la integración (15) y el registro (14 de 14).
- Libro de OKX: 97,4 % de ventanas con foto. Dos huecos por máquinas perdidas de GitHub: 2026-11-16, 95 ventanas, y
  2026-11-30/12-01, 101 ventanas. La rutina no había visto el segundo.
- Rutina: 14 días sin estudio nuevo; el 12-05 escribió el evaluador del Estudio 55.
- Práctica local de Fredy: ninguna desde el 2026-10-26.

**Revisión adversaria (workflow: 3 revisores independientes y un escéptico por hallazgo; sin abrir el registro ni unir
fotos con resultados):**
- Evaluador del 55:
  - usaba el cuantil 2,5 %, cuando el Estudio 54, con las mismas palabras, usó el intervalo bilateral de 97,5 %
    (registro de errores 63; confirmado, gravedad media);
  - sus pruebas no cubrían varias reglas: puerta antes de cargar, final de la muestra independiente del acierto,
    segunda corrida, filas sin resultado, α, Wilson y cuantil (32 versiones mutadas; varias sobrevivían).
- Cola: el guardado podía perder en silencio la marca de «evaluación única»; los Estudios 49 y 58 no tenían marca
  (registro de errores 64).
- Huecos del libro: no sesgan ni bloquean los Estudios 56 y 62 (los pre-registros los excluyen y los informan como
  cobertura). La tardanza en relanzar la cadena era evitable (registro de errores 62).

**Correcciones (antes del Estudio 62 del 2026-12-13 y de las confirmaciones de enero):**
- `research/study55.py`: criterio 4 con `block_bootstrap_mean(level = 1 − α)`, igual que el Estudio 54; guarda
  `ev_ic_97_5`. Nota fechada en docs/01, que también anota la ventana del 2026-10-26 00:00 (fuera del registro, como mucho
  1 operación).
- Estudio 52: el mismo intervalo bilateral queda fijado en docs/01 antes de escribir su evaluador.
- `research/study49.py` y `study58.py`: no corren si ya existe su resultado. Con la muestra incompleta solo informan el
  conteo y no escriben nada (el pre-registro dice «se informa el conteo»).
- `cli.py`: código de salida según los archivos de resultado (forma final tras la segunda revisión, abajo).
- `scripts/cola_estudios.py` (`--anotar`, `--marcar`) y un guardado nuevo que, en cada intento, rehace el commit sobre
  la última versión de la rama y, si no puede subirlo, falla a la vista.
- `.github/workflows/libro_okx.yml`: trabajo `relevo` (otra máquina relanza la cadena si se corta).
- `tbot okx cobertura` (live/okx_cobertura.py): huecos del libro contados solo con las fotos, nunca con resultados.
- docs/10: reglas obligatorias para los 15 evaluadores que faltan y la revisión diaria de cobertura del libro de OKX.

**Segunda revisión (2026-12-06/07, antes de subir nada; registro de errores 65).** Otro workflow de revisores que
recibieron el código y no las conclusiones encontró fallos en las propias correcciones. El más serio: con el código 3,
la cola archivaba la orden como «SIN EVALUAR» y en enero una confirmación con la muestra incompleta no se habría vuelto
a intentar. Arreglado:
- **Cola:** 0 = ya existen los resultados; 3 = aún no, y la orden sigue pendiente y se repite en cada corrida.
  `scripts/guardar_cola.py` (sustituye a guardar_cola.sh) no pisa una evaluación que otro ya subió; lleva borrados y
  nombres raros; si no puede subir, el flujo guarda lo evaluado como artefacto y desactiva la cola. El checkout toma la
  punta de la rama. Se acepta `studyNNconf` y una orden con nota se anota IGNORADA. Al probarlo apareció que
  `:(exclude)*.parquet` hace que git se salte carpetas nuevas enteras; se usa `:(exclude,glob)**/*.parquet`.
- **Evaluadores 49 y 58:** ampliación en rejilla fija de 7 días (no depende del día en que corra la cola), días
  faltantes = código 3, y en el 49 la etiqueta «sin datos suficientes» solo para la hipótesis corta.
- **Libro de OKX:** el relevo mira si «grabar» lanzó de verdad la siguiente grabación (salida `lanzada`); vigía y
  relevo reintentan la consulta a GitHub; «Guardar» falla a la vista y deja artefacto.
- **`tbot okx cobertura`:** cada serie desde su primera grabación, aviso de líneas ilegibles, `--dias` de 1 a 3650 y
  códigos 0/1/2. Con datos reales (30 días): libro 96,0–96,1 %, dentro 97,3 %; solo los huecos ya conocidos (más dos del
  primer día del libro, 2026-11-08, anteriores al Estudio 56).
- **Docs:** el pre-registro del Estudio 54 es e4bd5d9 (no 1067c6f); la frase del 52 viene de los Estudios 50 y 51; las
  notas del 52 y del 62 se movieron a su sección.
- Tres agentes trabajaron en paralelo en archivos separados, y cada uno probó con versiones mutadas a propósito
  (37, 40 y 7; todas detectadas).
- 63 pruebas nuevas en las dos revisiones (de 314 a 377).

**2026-12-08 («cómo vamos» otra vez; registro de errores 66).**
- Estado (solo conteos): registro diario completo, 42 de 42 días en las 12 carpetas (2026-10-26 → 12-06; `tbot registro
  faltantes`, código 0). Libro de OKX, últimos 27 días: 94,7 % (ETH), 94,8 % (BTC y la foto del segundo 60).
- **Hueco nuevo en el libro:** GitHub perdió la máquina de la grabación del 2026-12-07 a las 09:10 UTC, la dio por
  «cancelled» 6 h después (no por «failure») y el vigía no relanzó hasta el 12-08 a las 02:05 UTC: 17 h, 204 ventanas.
  La rutina del 12-08 no lo vio. Con el relevo ya en GitHub habría sido ~6 h. No sesga los Estudios 56 y 62 (notas
  fechadas en docs/01).
- **Tercera revisión** (workflow de 4 áreas con un escéptico por hallazgo y un crítico final; sin abrir el registro):
  18 hallazgos confirmados en lo que aún no se había subido, más 2 del crítico en los evaluadores nuevos de la rutina
  (35 y 52 salían con 0 sin evaluar) y en las miradas de enero (habrían fallado el 2027-01-19 porque el registro diario
  corre después de la cola). Arreglado todo (detalle en docs/04, ítem 66, y en las notas comunes al final de docs/01):
  cola en rojo con FALLÓ/IGNORADA, `--mirada` aceptado, 240 min por orden, coincidencia exacta, trabajo «guardia»;
  integración que ya no borra la rama de la rutina si falla; `git_sha` con HEAD; días perdidos con regla MECÁNICA
  (14 días, los declara el registro diario, nadie a mano); «todavía no» = código 3 en todos los evaluadores; filas sin
  resultado contadas y marca exacta `umbral_060` en 16, 21 y 35; alerta por serie en `tbot okx cobertura`; «Guardar»
  del registro diario falla a la vista.
- **Probado en GitHub** (flujo temporal `pruebas_temporales.yml`, que luego se borra): el relevo relanza una sola vez
  con «grabar» perdido («failure») o pasado de tiempo («cancelled»), no corre si «grabar» falló pero lanzó la
  siguiente, y no hay bucle. El guardia de la cola decide bien en cada caso; la prueba destapó que la API de GitHub
  tarda unos segundos en mostrar un trabajo saltado (habría desactivado la cola sin motivo): ahora pregunta hasta 4 veces.
- **Pruebas de mutación** (workflow de 5 agentes que escriben pruebas, cada uno en sus archivos, y 4 auditores que las
  atacan con cambios deliberados en COPIAS del código; nunca con el registro real):
  - días perdidos: 33 casos sondeados, 7 sobreviven y son equivalentes (no pueden cambiar ningún resultado);
  - 16, 21 y 35: el auditor probó 216 mutaciones; 24 sobrevivían a las pruebas del redactor y ahora mueren; quedan
    3 equivalentes;
  - 48, 49 y 58: 142 mutaciones; 15 no equivalentes sobrevivían y ahora mueren; quedan 9 equivalentes;
  - 52 y 55: 179 mutaciones; 24 no equivalentes sobrevivían y ahora mueren; quedan 6 bordes «<» frente a «≤» que
    ningún dato real puede tocar (búsqueda exhaustiva hasta 30 000 operaciones: el valor exacto nunca aparece);
  - cobertura del libro y `git_sha`: 31 mutaciones, 1 equivalente sobrevive.
- **Regla 5 (35 y 52 frente a su pre-registro; revisor que solo leyó código y pre-registros):** ningún cambio de
  criterio; diferencias anotadas en docs/10. 10 detalles de código hallados en la ronda; 8 arreglados el mismo día
  con una prueba que falla si se deshacen (comprobado deshaciendo cada uno en una copia) y 2 que se mantienen (nota
  común 6 al final de docs/01; docs/04, ítem 66 e).
- Pruebas: de 325 en el último commit subido a 670 (669 pasan y 1 se omite, como siempre); Python 3.11 revisado en
  los 31 archivos de código cambiados.
- **Revisión final antes de subir** (3 revisores por área, un escéptico por hallazgo y un crítico de lo que faltaba; sin
  abrir el registro): 11 hallazgos confirmados, todos de gravedad baja o media y ninguno de criterio; los 11 arreglados
  con su prueba (docs/04, ítem 66 (f); nota común 7 al final de docs/01). Lo principal: al cortar un paso, GitHub avisa
  solo a su proceso principal, así que la orden en curso de la cola seguía sola mientras «Guardar» subía (ahora se lanza
  con `exec`); los evaluadores contaban las señales de un día perdido si su archivo aparecía igual; la mirada de abril
  del 71 podía evaluarse antes que la de enero; la de julio del 72 podía esperar para siempre. Pruebas nuevas de los
  pasos de GitHub ejecutados tal cual con bash (tests/test_flujos.py). Cada corrección se comprobó sembrando el error
  en una copia: la prueba correspondiente lo detecta. Pruebas: 700 pasan y 1 se omite.

**Para Fredy**
- El programa que calificará la prueba de OKX en enero tenía una regla un poco más fácil de pasar que la del estudio
  original. Ya está corregido, antes de mirar ningún dato.
- Si GitHub no logra guardar una calificación, la cola se apaga sola y lo avisa, para revisarla a mano.
- Si GitHub pierde una máquina, la grabación del libro de OKX se relanza sola en cuanto GitHub da por terminada la
  grabación perdida (puede tardar unas horas), sin esperar al vigía.
- Si un día del registro nunca llega, a los 14 días se marca solo como «perdido» y las calificaciones de enero no se
  quedan esperando para siempre. Nadie lo decide a mano.
- Los programas que calificarán en enero se probaron con unos 1 000 errores sembrados a propósito: las pruebas
  detectan todos los que podrían cambiar una calificación.
- Si GitHub corta la cola a mitad de una calificación, ahora la detiene de verdad y la repite en la siguiente corrida.
- Nada cambió en las señales ni en los modelos. Solo demo; no operes con dinero real.

## 2026-12-09 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min o el de ETH; además, el siguiente evaluador pendiente
(docs/10, prioridad 1).

**Preparación:** sin ramas de rutina pendientes; cola vacía y todo lo hecho ya documentado. Registro diario de BTC con
43 días (solo conteo de archivos). Libro de OKX y vigilancia de canales siguen corriendo (últimos commits de hoy).

**Búsquedas (solo resúmenes):** artículos 2026 sobre predicción de dirección de BTC y ETH a muy corto plazo. Solo
salieron trabajos ya anotados: arXiv 2602.00776 (https://arxiv.org/abs/2602.00776, microestructura con árboles en
perpetuos de Binance), el estudio de Hawkes con libro de BTC/USD
(https://link.springer.com/article/10.1007/s10203-026-00570-z) y el informe de Delphi de febrero
(https://delphicalpha.substack.com/p/crypto-orderflow-alpha-report-feb). Nada nuevo que probar sin entrada
automática (≤ 2 s), que el usuario no tiene.

**Hecho hoy: evaluador del Estudio 19** (cuarto de hora, R = 1, pago 87 %), con nota de procedimiento fechada en docs/01
(commit a5c94a5) antes del código:
- R = 5 (la mínima real de IQ Option) queda **declarada no evaluada**: no pasó el desarrollo, no tiene modelo congelado y
  esa binaria se liquida con el promedio de bolsas, no con Binance;
- **hallazgo de método:** el registro de BTC solo guarda las velas con EV ≥ 0,02 al 85 %, un subconjunto de la política
  del 87 %. El evaluador (`tbot research study19conf`, `research/study19conf.py`) recalcula cada día con el mismo código
  del registro (`btc_day` con `pago_filtro=0.87`, por defecto igual que antes) y exige que lo recalculado coincida con lo
  registrado; si no, no evalúa. Se niega a correr antes del 2027-01-19. 6 pruebas sintéticas;
- la cola de GitHub acepta ahora también órdenes `tbot research studyNNconf` (antes `study16conf` no habría podido
  correr allí).

**Estudio nuevo:** ninguno.

**Pendientes con fecha**
- 2026-12-13: Estudio 62, evaluación única (añadir `tbot research study62` a la cola).
- Antes del 2027-01-18: evaluadores que faltan (12, 14, 15, 29, 40, 43, 44, 46, 68, 69) y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones (añadir `study19conf` a la cola) y
  apertura del registro. 2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy dejé listo el «programa de calificación» de la señal de cuarto de hora de BTC (entrar 1 min antes del vencimiento).
- En IQ Option la binaria de 15 min cierra la compra 5 min antes, y con 5 min no había ventaja; por eso esa variante no
  se califica: no sirve para tu plataforma.
- Encontré y arreglé un detalle: el registro diario guardaba solo parte de las señales que hacían falta para esta
  prueba; en enero se recalcularán todas y se comprobará que cuadran.
- Nada nuevo en los artículos de hoy. Todo lo automático sigue funcionando. Solo demo; no operes con dinero real.

## 2026-12-09 — sesión local por la noche (con Fredy: «sigue»): integración del evaluador del Estudio 19

**Qué pasó:** la rutina de hoy escribió el evaluador del Estudio 19 sobre la rama SIN las correcciones del 2026-12-05 →
12-08, que seguían sin subir. Al juntarlas (4 commits locales encima de la rama; choques solo de texto en
`scripts/cola_estudios.py`, CLAUDE.md y esta bitácora; la cola local ya aceptaba `studyNNconf`) se revisó su evaluador:
- **registro de errores 67:** su comprobación de paridad comparaba con el EV GUARDADO (4 decimales), pero el registro
  elige con el EV sin redondear. Medido con el modelo congelado en 24 días de DESARROLLO (2026-10-01 → 10-24): 2 velas
  en la frontera (una cada ~12 días), así que en los 85 días de enero la confirmación casi seguro no se habría
  evaluado. Ahora cada día se recalcula dos veces con el mismo `btc_day` y el mismo modelo (filtro del registro y del
  87 %): la paridad compara la elección del registro hecha con su misma regla, así que solo falla si cambiaron el código
  o los datos, que es lo que debe vigilar;
- el 19 sigue ahora las reglas comunes: días que faltan → código 3 sin descargar nada; días perdidos → ni se recalculan
  ni se comparan, y el informe los lista; Binance sin un día registrado, paridad fallida o modelo distinto → error (1);
  la CLI usa `_cumplida`; informativos con las marcas exactas;
- precisión fechada en docs/01 (a continuación de la nota de la rutina; también corrige el comando, que es
  `study19conf`), docs/04 (ítem 67 y lección 20), docs/10 y CLAUDE.md.
- Pruebas: 716 pasan y 1 se omite (las 6 de la rutina, adaptadas, y 10 nuevas del 19). Python 3.11 revisado en los 37
  archivos de código cambiados. 17 errores sembrados a propósito en las correcciones del ítem 67 (paridad, días
  perdidos, códigos de salida, modelo e informativos), uno a uno en una copia: las pruebas detectan los 17. Ninguno
  tocaba los criterios, y la revisión independiente de esa misma noche halló que las pruebas no los protegían
  (registro de errores 68; ver la entrada del 2026-12-12).
- `tbot registro faltantes` (solo nombres de archivo): las 12 carpetas tienen sus 44 días; la primera corrida de la
  regla de días perdidos no declarará ninguno.

**Para Fredy**
- La rutina de la nube escribió ayer el «programa de calificación» del Estudio 19 sin ver mis correcciones, que aún no
  estaban subidas. Lo revisé: un detalle de redondeo casi seguro habría impedido calificarlo en enero. Ya está corregido
  y probado.
- Nada cambió en las señales ni en los modelos. Solo demo; no operes con dinero real.

## 2026-12-10 (autónoma)

**Tema del día (jueves):** reversión nocturna en divisas. Se dedicó al evaluador pendiente que le corresponde: la
confirmación del **Estudio 29** (docs/10, prioridad 1: escribir los evaluadores antes del 2027-01-18).

**Preparación:** sin ramas de rutina pendientes; cola vacía y lo hecho ya documentado. `tbot okx cobertura`: código 0;
solo el hueco ya conocido del 2026-12-07 (204 ventanas). `tbot registro faltantes`: código 0, 44 días en cada carpeta
(solo conteo de archivos).

**Búsqueda:** liquidez y diferencial a las 17:00 de Nueva York. Solo salió lo ya anotado: BidFX (< 0,6 % del volumen
entre 16:00 y 18:00 de NY, https://www.globaltrading.net/?p=27059) y CME (2022). Nada nuevo sobre si el diferencial
«vuelve»; ninguna idea nueva que probar.

**Hecho hoy: evaluador del Estudio 29** (`tbot research study29`, `research/study29.py`):
- nota de procedimiento fechada en docs/01 ANTES del código (commit 4cf7000, justo antes del Estudio 32): muestra con
  t del 2026-10-26 al 2027-01-18 UTC; H29b = filas de H29a a las 22 UTC; H29c con el código del Estudio 31; Holm sobre
  las tres; datos completos = ticks de los 24 pares hasta el 2027-01-19 01:00 UTC;
- descarga los ticks de HistData de 2026-10 → 2027-01 por la cola de GitHub; si enero no está publicado o llega
  incompleto, sale con 3 («todavía no») y borra la copia parcial; desde el 2027-03-01, con error; un mes cerrado que no
  baja es error;
- revisión independiente (subagente): ninguna diferencia con el pre-registro, pero las pruebas no protegían 8
  parámetros (N/K, vencimiento, clic, Wilson, simetría, α, hora de H29b). Se añadieron 5 pruebas; 9 mutaciones sembradas
  mueren todas. La comparación con el diario de Deriv queda para después de abrir el registro.

**Estudio nuevo:** ninguno (cuarta semana sin ideas que no estén ya probadas).

**Pendientes con fecha**
- 2026-12-13: añadir `tbot research study62` a la cola.
- Primeros días de febrero de 2027 (cuando HistData publique enero): añadir `tbot research study29` a la cola.
- Antes del 2027-01-18: evaluadores 12, 14, 15, 40, 43, 44, 46, 68, 69 y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales.

**Para Fredy**
- Hoy dejé listo el programa que calificará la «reversión nocturna» de divisas (la de 16:00–18:59 en Bogotá).
- Usará los datos de noviembre a mediados de enero, que nadie ha mirado. Como la fuente publica cada mes completo,
  la calificación será a comienzos de febrero.
- Una revisión independiente no halló diferencias con las reglas fijadas en octubre. Sí vio que faltaban pruebas, y
  las añadí.
- Nada cambió en las señales ni en los modelos. Solo demo; no operes con dinero real.

## 2026-12-11 (autónoma)

**Tema del día (viernes):** canales de señales.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y todo lo hecho ya documentado.
`tbot registro faltantes`: código 0, 45 días en cada carpeta (solo conteo de archivos). `tbot okx cobertura`: solo el
hueco ya conocido del 2026-12-07 (204 ventanas). Vigilancia de canales con archivos del 2026-12-10.

**Búsqueda de canales nuevos:** sin resultado. t.me sigue bloqueado desde la nube (proxy 403). Las búsquedas web
devolvieron otra vez vfxAlert_binarysignals (OTC y publicidad de bróker; descartado; https://t.me/s/vfxAlert_binarysignals/1003),
las mismas reseñas promocionales de EarnForex
(https://www.earnforex.com/forum/threads/olymp-trade-telegram-signals-channel-everything-before-you-join.54786/latest)
y tonisignals (https://t.me/s/tonisignals), que da operaciones de contado con stop y objetivo, no binarias con hora de
entrada: no encaja en el lector ni en la auditoría. No se añadió ningún canal.

**Tabla descriptiva (`tbot canales tabla`, lectura enmendada del Estudio 32, SIN veredicto hasta el 2027-01-31):**

| Canal | Verificadas | Acierto 1.ª entrada | Lím. inf. 95 % |
|---|---|---|---|
| QuotexSignalfreee | 909 | 51,3 % | 48,0 % |
| PocketSignalsM1 | 755 | 47,0 % | 43,5 % |
| PocketOptionSignalsM5 | 151 | 53,6 % | 45,7 % |
| quotexsignals2814 | 110 | 42,7 % | 33,9 % |
| gotraderssinaisfree | 58 | 48,3 % | 35,9 % |
| Unidos | 5 | 20,0 % | 3,6 % |

Lo que se ve (descriptivo): casi igual que hace una semana; QuotexSignalfreee bajó de 52,1 % a 51,3 % con más señales.
Ningún canal tiene límite inferior sobre el 50 %, y ninguno se acerca al 54,05 % de equilibrio.

**Estudio nuevo:** ninguno (el tema no da para uno; no se fuerza).

**Pendientes con fecha**
- 2026-12-13: añadir `tbot research study62` a la cola (evaluación única).
- Antes del 2027-01-18: evaluadores 12, 14, 15, 40, 43, 44, 46, 68, 69 y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales. Febrero de 2027: `study29` cuando HistData publique enero.

**Para Fredy**
- Revisé otra vez los canales de Telegram que vigilamos (unas 2 000 señales comprobadas).
- Ninguno acierta claramente más que tirar una moneda; el mejor grande está en 51 %, y para ganar hace falta 54 %.
- No encontré canales nuevos que valga la pena vigilar. El veredicto oficial es el 31 de enero.
- Todo lo automático sigue funcionando. Nada cambió en el bot. Solo demo; no operes con dinero real.

## 2026-12-12 (autónoma)

**Tema del día (sábado):** robustez y calidad.

**Preparación:** sin ramas de rutina pendientes; cola de estudios vacía y lo hecho ya documentado.
`tbot registro faltantes`: código 0, 46 días en cada una de las 12 carpetas (solo conteo de archivos).
`tbot okx cobertura`: código 0; solo el hueco ya conocido del 2026-12-07 (204 ventanas). Vigilancia de canales con
archivos de hoy. GitHub: las últimas 60 corridas terminaron bien (una del libro en curso), todos los flujos activos,
sin artefactos «libro-sin-subir» ni «cola-resultados» (https://api.github.com/repos/fredy286/trading-bot/actions/runs).

**Hecho hoy: evaluador del Estudio 69** (gran bot de OKX 15 min; `tbot research study69 --mirada enero|abril`,
`research/study69.py`, sin abrir el registro sellado):
- nota de procedimiento en docs/01 (al final de «Estudios 68 y 69») en un commit ANTES del código: el pre-registro dice
  «criterios como el Estudio 64», así que usa el mismo código del 64 con el registro `gran15`; semilla 69 (ΔG 70);
  cuantil α unilateral; costo exacto 0,531232;
- revisión independiente (subagente que leyó código y pre-registros): ninguna diferencia que cambie un veredicto.
  Encontró unas 10 mutaciones que las pruebas no detectaban (p. ej., «mejora a la base» siempre verdadero, exactamente 300
  operaciones, ventanas a las 00:00, falta del primer día, abril acumulado). Se añadieron pruebas; ahora mueren todas,
  y de paso protegen también el evaluador del 64, que comparte el código;
- lección: el borde de la regla de OKX no es 0,5512 sino 0,551232 (el texto redondea el costo); anotado en docs/10.

**Estudio nuevo:** ninguno (sábado de calidad; no se fuerza).

**Pendientes con fecha**
- 2026-12-13 (mañana): añadir `tbot research study62` a la cola (evaluación única).
- Antes del 2027-01-18: evaluadores 12, 14, 15, 40, 43, 44, 46, 68 y decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de canales. Febrero de 2027: `study29` cuando HistData publique enero.

**Para Fredy**
- Revisé que todo lo automático funcione: registro diario, grabación de OKX y vigilancia de canales están al día.
- Dejé listo el programa que calificará en enero el «gran bot» de los contratos de 15 minutos de OKX.
- Una revisión independiente no halló errores de criterio, pero sí pruebas flojas; las reforcé.
- Nada cambió en las señales ni en los modelos. Solo demo; no operes con dinero real.

## 2026-12-12 — sesión local (con Fredy: «como vamos»): cierre de la revisión independiente

**Desde el miércoles:** GitHub en verde (cola, registro diario, libro de OKX, vigilancia de canales e integración de las
rutinas del 10, 11 y 12). Los tres commits del 2026-12-09 ya estaban en la rama; faltaba lo que quedó a medias al apagar
(integración del evaluador del Estudio 19 y las correcciones de la revisión independiente; registro de errores 68).

**Segunda verificación (4 agentes sobre copias, sin red y sin abrir el registro):**
- **Estudio 19:** de 77 errores sembrados, 15 que cambiaban un resultado seguían en verde: el lado «justo por encima» de
  los criterios 3, 4 y 5 (p. ej., Wilson 419 de 734 queda 3,8e-7 sobre el equilibrio), «pasa» con un solo criterio en
  contra, el texto del veredicto, las 10 000 réplicas y los valores por defecto con que la cola llama a `run`, que la
  CLI mire el archivo y no la carpeta (`results/estudio19/` ya existe), el orden puerta → «ya se evaluó», el reloj en
  UTC y el id exacto del modelo congelado. 11 pruebas más (14 casos) los detectan; quedan 7 equivalentes.
- **Estudio 72:** el revisor del 2026-12-09 había dejado 6 huecos (atraso 0 el primer día, orden de las comprobaciones,
  julio con lo aprobado antes, Holm con las pendientes, texto del aviso, orden de las carpetas): 7 pruebas (34 casos).
  Una segunda verificación sembró 74 errores y halló 29 más (ventanas de la muestra, cierres por defecto, lectura del
  registro, horario de IQ, D2 + 1 min, moneda de los cierres, semilla, remuestreos y bloque, «≥», reloj por defecto): 13
  pruebas más. Quedan vivos 7 equivalentes. Anotado sin cambio: si una carpeta no tuviera ni una fila, el 72 saldría con
  error.
- **Días perdidos:** de 90 errores sembrados, 32 seguían en verde, porque en las pruebas nunca estaba perdido el primer
  día de la muestra (2026-10-26) ni el último de cada tipo de muestra, y `perdidos.txt` venía siempre ordenado. 7
  pruebas más (12 casos); queda 1 equivalente. El riesgo de espera infinita si una carpeta no tuviera su primer día no
  aplica: las 12 carpetas empiezan el 2026-10-26 (solo nombres de archivo).
- **Evaluadores de la rutina, 29 y 69:** sin errores de criterio (una corrida sintética completa del 29 da CONFIRMA y
  los códigos 0 y 0). Sus pruebas no protegían la puerta del 29 (un `except` amplio se tragaba el fallo), sus
  constantes, la cobertura con series de varios meses, el error tras el plazo de enero ni la corrida completa; en el 69,
  la puerta y «ya pasó» como error (no espera), los días perdidos fuera de la muestra y la carpeta de salida. 8 pruebas
  nuevas.
- **Convención de OKX** (nota común 8 de docs/01, sin cambio de código): 55, 56, 60, 64, 69, 71 y 72 cortan la muestra
  por el INICIO de la ventana.
- Además: SIGTERM en la cola igual que SIGINT; cuatro pruebas del 70 leían el `results/estudio64/<mirada>.json` real
  (ahora corren en su carpeta temporal); la prueba de la puerta del 19 ya no pasa por la carpeta real del registro.

**Pruebas:** 869 pasan y 1 se omite, después de juntar con la rama (los 2 avisos son los viejos del
Estudio 59). Python 3.11 revisado en los archivos cambiados. Comprobación propia, en copias: 6 de
los errores que hallaron los verificadores del 19, el 72 y los días perdidos, y los 20 del 29 y el 69; las pruebas
integradas los detectan todos.

**En GitHub:** las pruebas de lo subido, en verde (corrida 49019004856). La prueba temporal confirmó que, al cortar un
paso lanzado con `exec`, la orden en curso de la cola se detiene sin anotarse (sin `exec` sigue viva; corrida
49019032343), y que `guardar_cola.py` conserva el commit de otro proceso y niega una segunda evaluación (corrida
49019332020). Hecho eso, se borró el flujo temporal `pruebas_temporales.yml`.

**Lección (docs/04, lección 21; docs/10, regla 4):** lo que más se escapa al probar un evaluador es «pasa» con un solo
criterio en contra, los valores por defecto y el reloj con que lo llama la cola, y el primer y el último día de cada
muestra.

**Para Fredy**
- Terminé lo que quedó a medias el miércoles. Una segunda revisión independiente buscó huecos en las pruebas de los
  programas que calificarán los estudios en enero y los tapé todos. No había errores en los criterios.
- Los dos programas nuevos de la rutina (Estudios 29 y 69) también están bien; solo les faltaban pruebas.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-13 (autónoma)

**Tema del día (domingo):** resumen semanal (2026-12-07 → 12-13) y repriorización de docs/10. Además, la tarea con fecha:
**Estudio 62 en la cola** (evaluación única desde hoy).

**Preparación:** sin ramas `claude/rutina-*` pendientes; cola vacía y todo lo hecho ya documentado. GitHub en verde
(últimas corridas de cola, vigilancia, integración, pruebas y registro diario: «success»; todos los flujos activos).
`tbot registro faltantes`: código 0, las 12 carpetas con sus 47 días (2026-10-26 → 12-11). `tbot okx cobertura`:
código 0, última ventana hace 2,3 h; en 7 días ~89,7 % con foto, solo el hueco ya anotado del 2026-12-07/08
(204 ventanas); sin huecos nuevos. Vigilancia de canales: último guardado 2026-12-12 23:59 UTC.

**Estudio 62:** se añadió `tbot research study62` a [pendientes] de `config/cola_estudios.txt` (su código se niega a
correr antes de hoy y una segunda vez). No se ejecutó aquí ni se unió ninguna foto con su resultado: lo evalúa la cola
de GitHub (la integración de esta rama la dispara) y se documenta mañana.

**Resumen de la semana**
- **Sin estudio nuevo de estrategia** (quinta semana). Lo leído (lunes y martes, detalle y fuentes en sus entradas):
  reversión de 15 min en cripto (https://arxiv.org/pdf/2608.21888), variante de lo ya probado; Polymarket y Kalshi:
  gana una minoría rápida (*maker*), nada que copiar.
- **Evaluadores de las confirmaciones escritos esta semana** (antes de ver datos, con pruebas sintéticas): 35 (lunes),
  52 (martes), 19 (miércoles, integrado esa noche con las reglas comunes), 29 (jueves) y 69 (sábado). Quedan 8: 12,
  14, 15, 40, 43, 44, 46 y 68, más la decisión sobre H16a.
- **Calidad:** dos revisiones independientes (sesiones locales del 12-05 → 08 y del 12-12; docs/04, ítems 62–68):
  sin errores de criterio, pero las pruebas no protegían bordes (un solo criterio en contra, el reloj y los valores por
  defecto con que llama la cola, el primer y el último día de cada muestra). Se taparon (869 pruebas). Probado en
  GitHub: cortar un paso de la cola detiene la orden y el guardado no pisa una evaluación ya subida.
- **Canales (viernes, tabla hasta el 12-09, sin veredicto):** ninguno con límite inferior sobre el 50 %.
- **Registro (solo conteos, 47 días):** gran bot frente a su base: OKX 5 min 2 105 / 1 368; OKX 15 min 1 262 / 771;
  blitz 1 817 / 431. Aciertos sellados hasta el 2027-01-19.

**Pruebas:** `python -m pytest -q` en verde antes de subir (código 0; algunas omitidas, como siempre).

**Próximas fechas**
- 2026-12-14 (lunes): documentar el resultado del Estudio 62.
- Antes del 2027-01-18: evaluadores 12, 14, 15, 40, 43, 44, 46 y 68; decisión sobre H16a.
- 2027-01-12: horario del blitz en IQ Option (Fredy). 2027-01-19: confirmaciones y apertura del registro.
  2027-01-31: veredicto de los canales. Febrero de 2027: `study29` cuando HistData publique enero.

**Para Fredy**
- Semana de orden: dejé listos 5 «programas de calificación» más para las pruebas finales de enero; faltan 8.
- Dos revisiones independientes no hallaron errores en los criterios; solo pruebas flojas, ya reforzadas.
- Hoy se lanza, una sola vez, la prueba de OKX «comprar al favorito al minuto 1»; mañana te cuento el resultado.
- Todo lo automático funciona: 47 de 47 días registrados. No abrí ningún resultado sellado.
- Sin ideas nuevas que valieran una prueba esta semana. Solo demo; no operes con dinero real.

## 2026-12-14 (autónoma)

**Tema del día (lunes):** literatura y microestructura. Tarea con fecha primero: **documentar el Estudio 62**.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola: `tbot research study62` en [hechas] («ok 2026-12-13 12:19
UTC»); nada en [pendientes]. GitHub en verde (cola, registro diario, integración y vigilancia: «success»; libro de OKX
grabando). `tbot registro faltantes`: código 0, 48 días en cada carpeta. `tbot okx cobertura`: código 0, última ventana
hace 3,1 h; solo el hueco ya anotado del 2026-12-07/08 (204 ventanas); sin huecos nuevos.

**Estudio 62 (evaluación única, aplicado mecánicamente): NO PASA** (tabla y lectura en docs/01). 3 924 compras del
favorito de BTC 5 min en OKX al segundo 60 (~131/día; cobertura 95,3 %): el favorito ganó 70,3 % pero costó 0,723 de
media → −0,029 por contrato (cuantil 5 % −0,041; p ≈ 1). Al precio medio, +0,006. OKX está bien calibrado al minuto 1.
Idea cerrada. *Post hoc* y sin peso: a 0,97 al final de la ventana el favorito ganó ~99 % (idea 1e, prioridad baja, solo
con datos posteriores al 2026-12-11 y midiendo el precio de compra real).

**Evaluador del Estudio 68** (gran bot del blitz, H68 y H68-ab), escrito ANTES de ver datos y sin abrir `granblitz`:
- nota de procedimiento en docs/01 (commit propio, antes del código);
- `tbot research study68 --mirada enero|abril`; mismas reglas que 64/69/72;
- 23 pruebas sintéticas; de los cambios sembrados (semillas, α, umbrales, empate, duplicados, filtro de horario, bordes
  del viernes y de la apertura, veredictos, consecuencia, marcas) ninguno queda en verde;
- revisión independiente (regla 5): **sin diferencias de criterio** con el pre-registro. Halló 2 fallos latentes
  (pausa del horario de IQ que cruza la medianoche; registro vacío) y 8 cambios sembrados que las pruebas no
  detectaban: todo corregido con su prueba (docs/04, ítem 69).
Quedan 7 evaluadores (12, 14, 15, 40, 43, 44, 46) y la decisión de H16a; plazo 2027-01-18. Mañana: el 44.

**Literatura (solo resúmenes del buscador; arXiv no resuelve desde la nube):** sesgo del favorito en Polymarket
(https://arxiv.org/pdf/2609.12878: en cripto, favoritos con ganancia pequeña), calibración según el plazo
(https://arxiv.org/html/2602.19520v1: el sesgo crece con el tiempo hasta el cierre, mínimo en 5 min) y clima
(https://arxiv.org/pdf/2610.13593). Explican el resultado del 62; **ningún estudio nuevo** (detalle en docs/06, 3u).
Microestructura a 1 min: solo trabajos ya anotados.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** antes del 2027-01-18, 7 evaluadores y H16a; 2027-01-12, horario del blitz en IQ Option (Fredy);
2027-01-19, confirmaciones y apertura del registro; 2027-01-31, veredicto de los canales.

**Para Fredy**
- La prueba de OKX «comprar al favorito al minuto 1» NO funciona: el favorito gana justo lo que cuesta, y al pagar
  el precio real se pierden unos 3 centavos por contrato. Idea cerrada.
- Dejé listo otro «programa de calificación» para enero (el del gran bot del blitz); una revisión independiente no
  halló errores de criterio y tapé los huecos que vio. Faltan 7.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-15 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado. Tarea con plazo primero: el
**evaluador de los Estudios 44 y 46** (blitz de BTC de IQ Option).

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas] por
documentar (el 62 ya se documentó ayer). GitHub en verde (cola, registro diario, integración y vigilancia «success»;
libro de OKX grabando; cola activa). `tbot registro faltantes`: código 0, 49 días en cada carpeta. `tbot okx cobertura`:
código 0, última ventana hace 3,9 h; ETH 99,7 %, BTC 99,9 %, dentro 100 %; sin huecos de 3+ ventanas.

**Evaluador de 44 y 46** (escrito ANTES de ver datos y sin abrir `results/registro/blitz/`):
- nota de procedimiento en docs/01 (commit propio, antes del código), al final de la Enmienda 2 al Estudio 44;
- un módulo (`research/study44.py`) y dos comandos: `tbot research study44` (H44a, H44b, H44c y sus «-ab» en horario
  abierto de IQ) y `tbot research study46` (H46 y H46-ab), porque el 46 «se evalúa junto con el 44»; criterios del
  pre-registro (≥ 300, binomial < 0,025, Wilson > 53,76 %), mismas reglas que el 52; solo H44b, H44b-ab, H46 y H46-ab
  esperan hasta 300 (tope 2027-04-26). El informe dice qué consecuencias prácticas se cumplen (intersección-unión);
- 32 pruebas sintéticas con bordes calculados a mano (300 → 179 aciertos; 400 → 235 pasa Wilson y no la binomial);
- revisión independiente (regla 5): **sin diferencias de criterio**. Halló dos pruebas con el reloj real que habrían
  fallado desde el 2027-01-19 (y una habría leído el registro real) y 8 cambios sembrados no detectados: todo corregido
  (docs/04, ítem 70). Sobrevive solo un cambio en un dato informativo y dos equivalentes.
Quedan 5 evaluadores (12, 14, 15, 40, 43) y la decisión de H16a; plazo 2027-01-18. Siguiente: el 43.

**Historial verificado (solo resúmenes del buscador; detalle en docs/06, 3v):** en copy trading las cuentas perdedoras
siguen visibles hasta perder el 90 % (https://brokerlistings.com/research-hub/copy-trading-blow-ups); cuentas de MQL5
con 95 % de acierto y 40 % de caída; la gente copia por popularidad, que casi no se relaciona con el rendimiento
(https://www.arxiv.org/pdf/2507.01817, https://www.andrew.cmu.edu/user/nicolasc/publications/Kawai-CHI24.pdf). Nada que
probar: **ningún estudio nuevo**.

**Registro (solo conteos, 49 días):** BTC 2 382 señales (206 con p ≥ 0,60). Aciertos sellados hasta el 2027-01-19.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** antes del 2027-01-18, 5 evaluadores y H16a; un sábado, buscar otras pruebas con reloj real
(docs/10); 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones y apertura del registro;
2027-01-31, veredicto de los canales.

**Para Fredy**
- Dejé listo el «programa de calificación» del blitz de BTC de IQ Option para enero (cubre también el filtro p ≥ 0,57).
- Una revisión independiente no halló errores de criterio; sí dos pruebas que habrían fallado en enero: ya corregidas.
- Faltan 5 programas de calificación, con 5 semanas de plazo.
- Busqué traders «verificados»: lo de siempre, mucho acierto con pérdidas grandes escondidas. Nada que copiar.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-16 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min o el de ETH. Tarea con plazo primero: el **evaluador del
Estudio 43** (las señales de BTC con p ≥ 0,60 juzgadas con el promedio de Binance, Bybit y OKX).

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas] por
documentar. GitHub en verde (cola, registro diario, vigilancia «success»; libro de OKX grabando). `tbot registro
faltantes`: código 0, 50 días en cada carpeta. `tbot okx cobertura`: código 0, última ventana hace 4,8 h; ETH 99,7 %,
BTC 99,9 %, dentro 99,9 %; sin huecos de 3+ ventanas.

**Evaluador del 43** (escrito ANTES de ver datos, sin abrir `results/registro/btc/` y sin descargar velas de Bybit u OKX):
- nota de procedimiento en docs/01 (commit propio, antes del código): mismas señales que el 21; precio compuesto y
  alineación del Estudio 41 (`study41.composite` y `outcome`); fuentes que funcionan desde GitHub (archivos diarios de
  Binance y Bybit, API de OKX); fin de la muestra solo contando señales, con ampliación de día en día hasta 300 y tope
  en la vela del 2027-07-18 («máximo 6 meses»); un día sin datos de una bolsa espera hasta 14 días;
- `tbot research study43` (códigos 0/3/1 como los demás); 42 pruebas sintéticas con bordes a mano (300 decididas: 180
  aciertos pasan; 179 fallan solo por Wilson); 18 de 18 errores sembrados detectados (α, equilibrio, mínimo, tope,
  compuesto cambiado por Binance, filtro p ≥ 0,60, margen de EV, plazo de 14 días, conteo del final, Wilson, binomial,
  modelo, día siguiente de la vela 23:59, veredicto, días faltantes, pago, días perdidos al leer y en el informe);
- revisión independiente (regla 5): **sin diferencias de criterio**. Halló que un fallo de red pasajero daba FALLÓ en la
  cola y que el cargador real no tenía pruebas: corregido (un fallo de red espera con código 3; enmienda fechada en la
  nota) y pruebas nuevas (docs/04, ítem 71).
Quedan 4 evaluadores (12, 14, 15, 40) y la decisión de H16a; plazo 2027-01-18.

**Registro (solo conteos, 50 días):** BTC 2 408 señales; con p ≥ 0,60, 206 (igual que hace un día: en días tranquilos
el modelo casi no llega a 0,60). El 43 pide 300: si en enero no llegan, amplía solo, contando, hasta julio.

**Literatura del miércoles (solo resúmenes del buscador):** microestructura de cripto a 1 s con árboles
(https://arxiv.org/abs/2602.00776), signo del retorno con procesos de Hawkes sobre el libro
(https://link.springer.com/article/10.1007/s10203-026-00570-z) y flujo entre bolsas (https://arxiv.org/pdf/2108.09750):
todos ya anotados en docs/06 y docs/10; necesitan el libro de órdenes, que no es público para el contado. **Ningún
estudio nuevo.**

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** antes del 2027-01-18, evaluadores 12, 14, 15 y 40 y H16a; un sábado, buscar pruebas con reloj real
(docs/10); 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones y apertura del registro;
2027-01-31, veredicto de los canales.

**Para Fredy**
- Dejé listo otro «programa de calificación» para enero: revisa si las señales fuertes de BTC (p ≥ 0,60) también
  aciertan con el precio promedio de varias bolsas, como el que usa IQ Option.
- Una revisión independiente no halló errores de criterio; mejoré que un corte de internet no lo haga fallar.
- Faltan 4 programas, con 5 semanas de plazo.
- Esta semana el modelo de BTC casi no da señales fuertes: es normal en días tranquilos.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-17 (autónoma)

**Tema del día (jueves):** reversión nocturna en divisas. Tarea con plazo que encaja con el tema: el **evaluador del
Estudio 40** (la reversión con el precio de Deriv a las 22 UTC, vencimiento de 15 min; solo medida científica, porque
Deriv no deja operar divisas de menos de 5 h a esas horas).

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas] por
documentar. `tbot registro faltantes`: código 0, 51 días en cada carpeta. `tbot okx cobertura`: código 0 (ETH 99,8 %,
BTC 100,0 %, dentro 99,9 %; sin huecos de 3+ ventanas). Vigilancia de canales y libro de OKX con archivos de hoy.

**Evaluador del 40** (escrito ANTES de descargar velas de Deriv posteriores al 2026-10-25; ningún registro abierto):
- nota de procedimiento en docs/01 (commit propio, antes del código): misma función del Estudio 39 (H39a) y solo t de
  22:00 a 22:59 UTC; velas de Deriv de 19:30 a 00:10 UTC pedidas por día; criterios del pre-registro (≥ 300, p < 0,05 y
  Wilson > 54,05 %); puerta desde el 2027-01-19; fallo de red → código 3; error de Deriv → error;
- revisión independiente (regla 5): **sin diferencias de criterio**, pero la comprobación de integridad de mi propia
  nota habría dado error en enero sin que los datos estuvieran mal (domingos de invierno = reapertura, festivos del 24 y
  31 de diciembre). Enmienda fechada antes del código: noches de lunes a jueves con ≥ 30 velas a las 22 h; los días
  vacíos no se guardan en caché (docs/04, ítem 72);
- `tbot research study40`; 26 pruebas sintéticas con bordes a mano (300 operaciones: 180 aciertos pasan, 179 fallan
  solo por Wilson; p: 177 sí, 176 no; 1 000: 567 sí, 566 no; 299 operaciones fallan solo por el mínimo). Errores
  sembrados detectados: α, mínimo (±1), equilibrio, hora (≥ 22), inicio y fin de la muestra, cobertura, días de la
  semana, puerta, filtro de epoch, tramo 19:30/00:10, K, «>» en el mínimo, caché, veredicto con un solo criterio,
  columnas o/c y cierre tomado del máximo, noche con velas solo antes de las 22 h, una vela basta. Sobreviven solo
  equivalentes («≤ FIN», `OSError` en vez de `ConnectionError`, «≤» en la cobertura).
Quedan 3 evaluadores (12, 14, 15) y la decisión de H16a; plazo 2027-01-18.

**Búsqueda del jueves (solo resúmenes del buscador; docs/06, 3w):** a las 17:00 de Nueva York (22 UTC en invierno) los
futuros de divisas de CME paran una hora y los bancos reinician sus precios: diferenciales anchos
(https://www.cmegroup.com/articles/2026/when-fx-futures-pause.html, https://www.globaltrading.net/?p=27059). Coincide con
el Estudio 34. **Ningún estudio nuevo.**

**Registro (solo conteos, 51 días):** BTC 2 433 señales; con p ≥ 0,60, 206 (igual desde hace días).

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** antes del 2027-01-18, evaluadores 12, 14 y 15 y H16a; un sábado, buscar pruebas con reloj real
(docs/10); 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones y apertura del registro;
2027-01-31, veredicto de los canales.

**Para Fredy**
- Dejé listo el «programa de calificación» de la reversión de divisas con el precio de Deriv (a las 5 de la tarde de
  Bogotá). Es solo para saber si la ventaja sigue; Deriv no deja operar esas horas.
- Una revisión independiente encontró que mi control de datos habría fallado en enero por los festivos y los domingos de
  invierno: lo corregí antes de ver ningún dato.
- Faltan 3 programas de calificación, con 4 semanas y media de plazo.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-18 (autónoma)

**Tema del día (viernes):** canales de señales. Tarea con plazo: el **evaluador del Estudio 12** (¿ETH ayuda a predecir
el minuto siguiente de BTC?), uno de los tres que faltaban antes del 2027-01-18.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: código 0, 52 días en cada carpeta. `tbot okx cobertura`: código 0 (ETH 99,9 %, BTC 100 %,
dentro 99,9 %; sin huecos de 3+ ventanas). Vigilancia de canales con archivo de hoy.

**Canales:** t.me sigue bloqueado desde la nube (proxy 403). La búsqueda web solo devolvió otra vez vfxAlert (OTC y
publicidad; https://t.me/s/vfxAlert_binarysignals/1003) y una lista de advertencia sobre grupos que llevan a brókers
dudosos (https://brokerlistings.com/es/scams/signals-telegram). No se añadió ningún canal.

Tabla descriptiva (`tbot canales tabla`, SIN veredicto hasta el 2027-01-31):

| Canal | Verificadas | Acierto 1.ª entrada | Lím. inf. 95 % |
|---|---|---|---|
| QuotexSignalfreee | 1 068 | 51,6 % | 48,6 % |
| PocketSignalsM1 | 861 | 48,0 % | 44,6 % |
| PocketOptionSignalsM5 | 185 | 51,4 % | 44,2 % |
| quotexsignals2814 | 128 | 46,1 % | 37,7 % |
| gotraderssinaisfree | 58 | 48,3 % | 35,9 % |
| Unidos | 5 | 20,0 % | 3,6 % |

Lo que se ve: igual que hace una semana. Ningún canal tiene el límite inferior por encima del 50 %, ni se acerca al
54,05 % de equilibrio.

**Evaluador del 12** (escrito ANTES de descargar velas posteriores al 2026-10-25):
- nota de procedimiento en docs/01 (commit propio, antes del código): datos (1 min de Binance de BTC y ETH), entrenamiento
  una vez con velas hasta el 2025-10-26 → 2026-10-25 y purga, decisiones del 2026-10-26 al 2027-01-17, criterio 1
  (cuantil 5 % por días de la mejora de log-loss > 0), criterio 2 (EV de la política B con ETH ≥ sin ETH),
  informativos (+10 s con velas de 1 s, entre semana / fin de semana), puerta del 2027-01-19 y códigos de salida;
- `tbot research study12`; 37 pruebas sintéticas; 31 errores sembrados, todos detectados (nivel 0,90, semilla, número de
  remuestreos, «> 0», «≥», fracción y redondeo de la calibración, desplazamiento, ventana y mínimo de q̂, borde del fin,
  signo de la mejora, «y» del veredicto, +10 s, plazo de 14 días, bloque por día, √5 de eth_r5, empates fuera del
  log-loss y del ajuste, ETH en el modelo de prueba, puerta, 1 s ausente, margen y empate de la configuración, fin de
  semana, inicio y fin del entrenamiento, 1 s cargado antes de entrenar);
- revisión independiente (regla 5): **sin diferencias de criterio** y sin fugas. Anotó que el 12 mete ETH dentro del GBM,
  mientras el 7 usó un combinador logístico (así lo dice el pre-registro; afecta solo a la potencia esperada). Ajustes
  aplicados: un zip corrupto ahora espera (3) en vez de fallar (precisión fechada en la nota, antes del código) y 2 pruebas
  más (etiqueta igual a `make_labels`; variables de ETH tomadas del marco de ETH).
Quedan 2 evaluadores (14 y 15) y la decisión de H16a; plazo 2027-01-18.

**Estudio nuevo:** ninguno.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** antes del 2027-01-18, evaluadores 14 y 15 y H16a; 2027-01-12, horario del blitz en IQ Option (Fredy);
2027-01-19, confirmaciones y apertura del registro; 2027-01-31, veredicto de los canales.

**Para Fredy**
- Dejé listo otro «programa de calificación» para enero: comprueba si mirar ETH ayuda a predecir el minuto de BTC.
- Una revisión independiente no encontró errores de criterio.
- Faltan 2 programas, con 4 semanas y media de plazo.
- Canales de Telegram: ninguno acierta más que tirar una moneda; no encontré canales nuevos.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-19 (autónoma)

**Tema del día (sábado):** robustez y calidad. Tarea pendiente de un sábado (docs/10, nota del 2026-12-15): buscar
pruebas que usen el reloj real con una puerta de fecha y que, desde el 2027-01-19, fallarían y frenarían la integración
de la rutina.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: código 0, 53 días en cada una de las 12 carpetas. `tbot okx cobertura`: código 0 (ETH 99,8 %,
BTC 100 %, dentro 100 %; sin huecos de 3+ ventanas). Vigilancia de canales con archivos de hoy; las corridas del registro diario
de GitHub del 2026-10-29 al 2026-12-19 terminaron todas en «success».

**1. Pruebas con el reloj movido.** En vez de leer el código, se movió el reloj de todo el proceso con `faketime` (paquete
de Ubuntu) y se corrieron los 83 archivos de pruebas, uno por uno, con la fecha 2026-12-19 (control), 2027-01-20,
2027-04-28 y 2027-08-01. **Ninguna prueba falla por la fecha.** Cinco archivos agotaron el tiempo al correr cuatro en
paralelo (exceso de hilos, también en la fecha de control); repetidos uno a uno, todos en verde (p. ej.
`test_study12.py`, con su puerta del 2027-01-19: 37 de 37 en las tres fechas).

**2. Riesgo de versión de scikit-learn (docs/04, ítem 73; lección 22).** Las pruebas avisaban `InconsistentVersionWarning`:
los 13 modelos congelados se guardaron con scikit-learn 1.9.1 y esta nube instala 1.10.0. Las bitácoras de GitHub
muestran que el registro diario usó siempre 1.9.1 (Python 3.11), pero nada la fija. Comprobación: con 1.10.0 las
probabilidades brutas y calibradas de los 13 modelos son **idénticas bit a bit** a las de 1.9.1 (22 000 entradas por
modelo). Prueba nueva `tests/test_huella_modelos_congelados.py`: huella fija de 65 entradas por modelo generada con
1.9.1; si una versión futura cambia una probabilidad, la prueba falla y la integración se detiene. Comprobado que una
diferencia de 1e-7 la hace fallar. Los metamodelos del gran bot son coeficientes en JSON (no usan scikit-learn).

**Estudio nuevo:** ninguno.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** antes del 2027-01-18, evaluadores 14 y 15 y H16a; 2027-01-12, horario del blitz en IQ Option (Fredy);
2027-01-19, confirmaciones y apertura del registro; 2027-01-31, veredicto de los canales.

**Para Fredy**
- Revisión de sábado: simulé que ya es enero, abril y agosto de 2027 y todas las pruebas siguen pasando; nada se
  trabará cuando llegue la fecha de abrir los resultados.
- Encontré un riesgo escondido: una librería (scikit-learn) puede cambiar de versión sola. Comprobé que la versión nueva da
  exactamente las mismas probabilidades y dejé una alarma automática por si algún día cambian.
- Si quieres, en tu PC: `.venv/bin/pytest -q tests/test_huella_modelos_congelados.py` (debe decir «14 passed»).
- Los registros diarios y la grabación de OKX funcionan sin huecos.
- Nada cambió en las señales ni en los modelos. No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-20 (autónoma)

**Tema del día (domingo):** resumen semanal (2026-12-14 → 12-20) y repriorización de docs/10.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; en [hechas] nada sin documentar (el
62 se documentó el 12-14). GitHub en verde (cola, pruebas, integración y registro diario: «success»; libro de OKX y
vigilancia de canales grabando hoy). `tbot registro faltantes`: código 0, 54 días en las 12 carpetas (2026-10-26 →
12-18). `tbot okx cobertura`: código 0, última ventana hace 2,0 h; ETH 99,8 %, BTC 99,9 %, dentro 100 %; sin huecos de 3+
ventanas.

**Resumen de la semana**
- **Estudio 62 (lunes, evaluación única): NO PASA.** Comprar el favorito de BTC 5 min en OKX al minuto 1 gana 70,3 %
  pero cuesta 0,723: −0,029 por contrato. Idea cerrada.
- **Evaluadores de las confirmaciones escritos** (antes de ver datos, con pruebas sintéticas y revisión independiente
  sin diferencias de criterio): 68 (lunes), 44 y 46 (martes), 43 (miércoles), 40 (jueves) y 12 (viernes). Las
  revisiones hallaron fallos latentes, todos corregidos antes de ver datos (docs/04, ítems 69–72): pruebas con el reloj
  real, un corte de red que daba FALLÓ, festivos y domingos de invierno en la comprobación del 40.
- **Sábado:** toda la batería de pruebas corrida con el reloj movido a enero, abril y agosto de 2027: ninguna falla.
  scikit-learn 1.10.0 da las mismas probabilidades que 1.9.1 en los 13 modelos congelados; alarma nueva por si cambia
  (docs/04, ítem 73).
- **Búsquedas** (lunes literatura, martes historial verificado, miércoles BTC 1 min, jueves cambio de día de Nueva
  York, viernes canales): solo confirmaron lo ya sabido (fuentes en sus entradas y en docs/06, 3u–3w). **Ningún estudio
  nuevo** (sexta semana).
- **Canales (tabla hasta el 12-18, sin veredicto):** ninguno con límite inferior sobre el 50 %; t.me sigue bloqueado
  desde la nube.
- **Registro (solo conteos, 54 días):** BTC 2 529 señales (212 con p ≥ 0,60; casi sin cambio en la semana: meses
  tranquilos); ETH 87 (0 con p ≥ 0,60); blitz 479 (277 con p ≥ 0,57); gran bot frente a su base: OKX 5 min 2 401 / 1 560,
  OKX 15 min 1 419 / 864, blitz 2 060 / 479. Aciertos sellados hasta el 2027-01-19.

**Repriorización (docs/10):** sin cambios de orden. Faltan el evaluador del 14 (lunes 12-21), el del 15 (martes 12-22) y
la decisión sobre H16a (miércoles 12-23). Nuevo: un **plan borrador para el 2027-01-19** con la lista exacta de órdenes
para la cola (enero sin `study29`) y una pregunta abierta para la sesión local: cuándo romper el sello del registro.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** 12-21 → 12-23: evaluadores 14 y 15 y H16a (plazo 2027-01-18); 2027-01-12: horario del blitz en IQ
Option (Fredy); 2027-01-19: confirmaciones por la cola y apertura del registro; 2027-01-31: veredicto de los canales;
febrero: `study29` cuando HistData publique enero.

**Para Fredy**
- Semana de preparación: dejé listos 6 «programas de calificación» más para las pruebas finales de enero; faltan 2.
- La prueba de OKX «comprar al favorito» no funciona (pierde unos 3 centavos por contrato). Cerrada.
- Simulé que ya es 2027 y todo sigue funcionando; dejé una alarma por si una librería cambia las probabilidades.
- Todo lo automático va bien: 54 de 54 días registrados. No abrí ningún resultado sellado.
- Dejé escrito el plan del 19 de enero. Una pregunta para tu próxima sesión: ¿abrimos los resultados apenas terminen
  las pruebas de enero, o esperamos? Mi propuesta está en docs/10.
- No hubo ideas nuevas que valieran una prueba. Solo demo; no operes con dinero real.

## 2026-12-21 (autónoma)

**Tema del día (lunes):** literatura y microestructura. Tarea con plazo: el **evaluador del Estudio 14** (selector de 7
monedas por ganancia diaria, H14a, y XRP sola, H14b), uno de los dos que faltaban antes del 2027-01-18.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: código 0, 55 días en cada carpeta. `tbot okx cobertura`: ETH 99,7 %, BTC 99,9 %, dentro 99,9 %;
sin huecos de 3+ ventanas; última ventana hace 3,0 h. Vigilancia de canales con archivos de hoy.

**Literatura (solo resúmenes del buscador; docs/06, 3x):** en microestructura solo salieron trabajos ya anotados
(https://arxiv.org/abs/2602.00776, https://arxiv.org/abs/2607.09426, https://arxiv.org/pdf/2607.26245). Lo nuevo es de
método: la «maldición del ganador» al elegir la mejor de muchas estrategias (preprint de 2026 sin revisión de pares:
la ganadora de 256 pasa de +432 pb a −84 pb fuera de muestra, https://www.preprints.org/manuscript/202610.1262; Hansen,
https://www.tse-fr.eu/sites/default/files/medias/stories/SEMIN_10_11/ECONOMETRIE/hansen.pdf;
https://arxiv.org/abs/2602.19481). Toca justo a H14b (XRP fue la mejor de 7): lo esperable es que rinda menos que en el
desarrollo. Ningún estudio nuevo.

**Evaluador del 14** (escrito ANTES de descargar velas posteriores al 2026-10-25):
- nota de procedimiento en docs/01 (commit propio, antes del código): 7 monedas de Binance a 1 min, entrenamiento una vez
  por moneda (2025-10-26 → 2026-10-25, 20 % de calibración, purga), decisiones del 2026-10-26 al 2027-01-17, política B
  y desempate del Estudio 13, Wilson > 54,05 %, cuantil 2,5 % por semanas ISO (10 000 remuestreos, semilla 14), EV total
  por día con la definición del 13 (días con operaciones), informativos (+10 s con velas de 1 s, reparto, entre semana /
  fin de semana, cada moneda sola), puerta del 2027-01-19 y códigos de salida;
- `tbot research study14`; 48 pruebas sintéticas; 34 errores sembrados: 33 detectados y 1 equivalente (Wilson con n = 0
  ya da «no pasa»). Entre ellos: semilla, n.º de remuestreos, nivel, bloque ISO, «>» frente a «≥» en los tres criterios y
  en el margen, desempate, q̂, tic de cada moneda, ventana, purga, redondeo de la calibración, puerta, «ya evaluado», 1 s;
- revisión independiente (regla 5): **sin diferencias de criterio** ni fugas. Corregí una frase de la nota (precisión
  fechada, antes de ver datos: «nunca más fácil» solo vale con ganancia de BTC ≥ 0; no cambia ningún veredicto) y añadí 3
  pruebas de borde (criterio 3 justo debajo, días alrededor de medianoche, Wilson con z = 1,96 calculado a mano).
Queda 1 evaluador (15) y la decisión de H16a; plazo 2027-01-18.

**Estudio nuevo:** ninguno.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** 12-22 evaluador del 15; 12-23 decisión sobre H16a; 2027-01-12, horario del blitz en IQ Option
(Fredy); 2027-01-19, confirmaciones y apertura del registro; 2027-01-31, veredicto de los canales.

**Para Fredy**
- Dejé listo otro «programa de calificación» para enero: comprobará si vigilar 7 monedas a la vez, o XRP sola, sirve de
  verdad con datos nuevos.
- Una revisión independiente no encontró errores de criterio.
- Falta 1 programa (el 15), con 4 semanas de plazo.
- Leí trabajos que advierten que la «mejor» de muchas estrategias casi siempre rinde menos después: por eso XRP no se
  usa hasta que lo confirme enero.
- Todo lo automático va bien (55 de 55 días registrados). No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-22 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado. Tarea con plazo: el **evaluador del
Estudio 15** (bloque de velas de 1 s en el GBM de BTC 1 min), el último que faltaba antes del 2027-01-18.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: código 0, 56 días en cada carpeta. Vigilancia de canales con archivos recientes.

**Historial verificado (solo resúmenes del buscador; docs/06, 3y):** los rankings mensuales de Darwinex ordenan por
ganancia y caída, sin acierto ni tipo de estrategia
(https://blog.darwinex.com/hubfs/DarwinIA_SILVER_GOLD_Darwinex/Recap%20Jan%2026.pdf?hsLang=en). Un blog de KuCoin (parte
interesada; el estudio original no apareció) dice que el 97 % de los líderes de copy trading gana en su cuenta pero solo el
43,6 % hace ganar a quien lo copia, por llegar tarde y con otro deslizamiento
(https://www.kucoin.com/blog/id-is-crypto-copytrading-profitable-in-2026). Es la misma lección del clic a +10 s. Nada
que desarmar; ningún estudio nuevo.

**Evaluador del 15** (escrito ANTES de descargar velas posteriores al 2026-10-25):
- nota de procedimiento en docs/01 (commit be437dd, antes del código): velas de 1 min y de 1 s de Binance, resumen por
  minuto con la MISMA función del desarrollo, entrenamiento una vez (2025-10-26 → 2026-10-25, 20 % de calibración,
  purga), decisiones del 2026-10-26 al 2027-01-17, control del ítem 39, criterio 1 = cuantil 5 % del remuestreo por días
  (10 000, semilla 15) de la mejora de log-loss > 0, criterio 2 = EV de la política B de la prueba ≥ referencia;
  informativos (+10 s, tipo de día); puerta del 2027-01-19 y códigos de salida;
- `tbot research study15conf`; 39 pruebas sintéticas; 30 errores sembrados en una copia, todos detectados (dos, sobre
  la tasa de empates, solo tras reforzar una prueba);
- revisión independiente: **sin diferencias de criterio** ni fugas. Mejoras aplicadas antes de ver datos (precisión
  fechada en la nota): un zip o CSV cortado espera (3) en vez de fallar; conteos separados de minutos sin bloque; pruebas
  de punta a punta con archivos en microsegundos y corte mensual/diario, caché incompleta y borde del recorte.
Con esto **ya están todos los evaluadores**. Queda la decisión sobre H16a (miércoles 12-23).

**Estudio nuevo:** ninguno.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** 12-23 decisión sobre H16a; 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19,
confirmaciones por la cola y apertura del registro; 2027-01-31, veredicto de los canales.

**Para Fredy**
- Dejé listo el último «programa de calificación» para enero: medirá si mirar los segundos dentro de cada vela mejora
  de verdad el modelo de BTC con datos nuevos.
- Una revisión independiente no encontró errores de criterio; apliqué 3 mejoras pequeñas antes de ver ningún dato.
- Ya están los programas de todas las pruebas finales; solo queda una decisión técnica mañana.
- Miré rankings de copy trading: quien copia casi siempre gana menos que el original porque entra tarde. Es lo mismo
  que vimos con tu clic: los segundos importan.
- Todo lo automático va bien (56 de 56 días registrados). No abrí ningún resultado sellado. Solo demo; no operes con
  dinero real.

## 2026-12-23 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min. Tarea con plazo: la **decisión sobre H16a** (aviso en el
segundo 55 con clic a +5 s), la única hipótesis pre-registrada que aún no tenía con qué evaluarse.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: 57 días en cada carpeta. Vigilancia de canales y libro de OKX con archivos del 12-22/23.

**Búsqueda (solo resúmenes del buscador; docs/06, 3z):** ningún trabajo nuevo que prediga BTC a 1 min con datos de
segundos. Solo avisos de método: fuga temporal en predicción por minutos
(https://www.atlantis-press.com/article/126029298.pdf), 20 modelos sin superar a un pronóstico constante a un día
(https://arxiv.org/abs/2612.18797) y AUC de 0,57–0,61 a 15 min, insuficiente según sus autores
(https://www.mdpi.com/2571-9394/8/3/40). Ningún estudio nuevo.

**Decisión sobre H16a: se evalúa** (nota de procedimiento 927f51e, antes del código; el pre-registro pedía confirmar
toda hipótesis que pasara, y H16a pasó con 57,33 %):
- `tbot research study16aconf` entrena UNA vez la receta exacta del modelo congelado de H16b (`train_frozen`) con k = 55
  y L = 5 y velas ≤ 2026-10-25, decide los 85 días del 2026-10-26 al 2027-01-18 con el mismo `registro.btc_day` y aplica
  los criterios de H16b (α 0,025, Wilson, EV por semanas). Salida `results/estudio16/confirmacion_h16a.json`;
- 26 pruebas; una comprueba que da lo mismo, bit a bit, que `train_frozen`; 19 errores sembrados, todos detectados;
- revisión independiente: sin diferencias de criterio ni fugas; 3 mejoras aplicadas antes de ver datos (precisión en
  docs/01). Dato curioso: H16a y H16b usan la MISMA etiqueta (entrada al cierre de la vela); solo cambia cuándo se decide;
- la cola acepta ahora órdenes con una «a» (`study16aconf`); añadida al plan del 2027-01-19 (docs/10).
**Con esto ya no queda nada por preparar antes del 2027-01-18.**

**Estudio nuevo:** ninguno.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones por la cola y
apertura del registro (decidir antes cuándo romper el sello); 2027-01-31, veredicto de los canales; febrero, `study29`.

**Para Fredy**
- Quedaba una decisión técnica: una de las dos variantes del aviso de BTC (avisar 5 s antes del cierre) no tenía
  programa para su prueba final. Ya lo tiene: se probará en enero, igual que la otra.
- Esa variante pide hacer clic en 5 segundos; la demo seguirá usando el aviso 10 s antes del cierre.
- Una revisión independiente no encontró errores; apliqué 3 mejoras antes de mirar ningún dato.
- Ya está TODO preparado para las pruebas del 19 de enero. Hasta entonces, solo vigilar que lo automático siga bien.
- Todo lo automático va bien (57 de 57 días registrados). No abrí ningún resultado sellado. Solo demo; no operes con
  dinero real.

## 2026-12-24 (autónoma)

**Tema del día (jueves):** mejorar la reversión nocturna en divisas o buscar mecanismos parecidos de liquidez.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: código 0, 58 días en cada carpeta. Vigilancia de canales (10:17 UTC) y libro de OKX
(01:10 UTC) con archivos de hoy.

**Búsqueda (solo resúmenes del buscador; docs/06, 3aa):** lo ya conocido sobre las 17:00 de Nueva York (CME, BidFX,
Krohn y otros). Única pista nueva: un trabajo de congreso de 2020 (https://benny.aeaweb.org/conference/2020/preliminary/paper/2dedYfDH)
dice que la reversión es más fuerte con volatilidad esperada alta. Ya lo habíamos medido en el Estudio 28: con la
volatilidad del día anterior alta 55,1 %, baja 55,6 %; no cambia nada. No se fuerza un estudio.

**Estudio nuevo:** ninguno.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones por la cola y
apertura del registro; 2027-01-31, veredicto de los canales; febrero, `study29` (cuando HistData publique enero).

**Para Fredy**
- Hoy busqué estudios nuevos sobre la «reversión de la tarde» en divisas (16:00–19:00 en Bogotá).
- Solo apareció una idea nueva (que funciona mejor en días agitados) y ya la habíamos probado: no cambia nada.
- No hice un estudio nuevo porque no había nada que valiera la pena.
- Todo lo automático va bien (58 de 58 días registrados). No abrí ningún resultado sellado.
- Feliz Navidad. Solo demo; no operes con dinero real.

## 2026-12-25 (autónoma)

**Tema del día (viernes):** canales de señales.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola vacía en [pendientes]; nada nuevo en [hechas].
`tbot registro faltantes`: código 0, 59 días en cada carpeta. `tbot okx cobertura`: código 0 (ETH 99,8 %, BTC 99,9 %,
dentro 100 %; sin huecos de 3+ ventanas). Vigilancia de canales y libro de OKX con archivos de hoy.

**Canales:** t.me sigue bloqueado desde la nube (proxy 403). La búsqueda web solo devolvió páginas comerciales con
cifras propias sin auditar (p. ej. https://www.fxpremiere.com/es/best-forex-signals-telegram/,
https://www.dailyforex.com/press-release/2026/06/9-best-forex-signals-telegram-channels-in-2026-top-9-and-ranked/246382),
un canal de forex con niveles de objetivo y sin vencimiento (https://t.me/s/forexlifeup/3446; no sirve para nuestro
auditor de binarias) y otra vez vfxAlert (publicidad; https://t.me/s/vfxAlert_binarysignals/1003). No se añadió ningún canal.

Tabla descriptiva (`tbot canales tabla`, SIN veredicto hasta el 2027-01-31):

| Canal | Verificadas | Acierto 1.ª entrada | Lím. inf. 95 % |
|---|---|---|---|
| QuotexSignalfreee | 1 290 | 51,1 % | 48,4 % |
| PocketSignalsM1 | 992 | 48,1 % | 45,0 % |
| PocketOptionSignalsM5 | 397 | 46,6 % | 41,7 % |
| quotexsignals2814 | 156 | 46,8 % | 39,1 % |
| gotraderssinaisfree | 58 | 48,3 % | 35,9 % |
| Unidos | 5 | 20,0 % | 3,6 % |

Lo que se ve: igual que la semana pasada. Ningún canal tiene el límite inferior por encima del 50 %; PocketOptionSignalsM5
bajó de 51,4 % a 46,6 % al pasar de 185 a 397 señales (lo esperable si es azar).

**Estudio nuevo:** ninguno (nada que valiera la pena).

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones por la cola y
apertura del registro; 2027-01-31, veredicto de los canales; febrero, `study29`.

**Para Fredy**
- Hoy revisé los canales de señales de Telegram que el bot vigila cada hora.
- Con casi 2 900 señales comprobadas, ninguno acierta más que tirar una moneda (46–51 %); hace falta 54 % para ganar.
- No encontré canales nuevos que valgan la pena: solo publicidad.
- Todo lo automático va bien (59 de 59 días registrados). No abrí ningún resultado sellado.
- Solo demo; no operes con dinero real.

## 2026-12-25 — sesión local (con Fredy: «como vamos»): revisión independiente de los evaluadores de la rutina

**Desde el 2026-12-12:** GitHub en verde (cola, registro diario, libro de OKX, vigilancia de canales e integración de
las rutinas); la cola sin [pendientes]; `tbot registro faltantes` con código 0 (12 carpetas, 60 días cada una, ningún
día perdido); `tbot okx cobertura` con código 0. El Estudio 62 (evaluación única del 2026-12-13) NO PASA: el favorito
gana 70,26 % pagando 0,7227, −0,029 por contrato. Las 24 órdenes del plan del 2027-01-19 son válidas para la cola.

**Revisión (regla 5 de docs/10; docs/04, ítem 74):** 8 verificadores, uno por evaluador escrito por la rutina del
2026-12-14 al 2026-12-23 (12, 14, 15, H16a, 40, 43, 44/46 y 68), sembraron 707 errores en copias y un juez comprobó sus
26 hallazgos: 23 confirmados y 3 descartados (ya anotados en sus notas). Sin errores en las hipótesis, el α, los
umbrales ni las pruebas estadísticas, y ningún resultado visto. Lo más serio: el tope del 43 se leía distinto que en
44, 46 y 49, con la misma frase (y que la fecha que escriben 52 y 55), y su final contaba señales en vez de operaciones:
**los dos podían cambiar su veredicto**; el horario de IQ no tenía protección ni validación; H16a no tenía regla para un
día que Binance no publicara tras el plazo; el 40 no reintentaba un día vacío pasajero de Deriv. (Párrafo corregido el
2026-12-26: decía que ningún hallazgo cambiaba un criterio.)

**Precisiones fechadas ANTES del código** (docs/01; 9f152b0 y, tras revisar los parches, c51d97b):
- horario de IQ congelado con huella SHA-256 (`horario_iq.HUELLA_CONGELADA`, `cargar_congelado`) y validado al leerlo;
- 43: tope en la vela del 2027-04-26, final de la muestra contado con operaciones con precio compuesto, 2 reintentos de
  días viejos sin datos y, con más de 3 días sin datos en una bolsa, espera con `::error::`;
- H16a: pasado el 2027-02-02, un día sin publicar cuenta como día sin decisiones, tras 2 reintentos (10 y 30 s) y con un
  tope de 3 días (con más, error y no se escribe nada);
- 40: 2 reintentos de un día vacío de Deriv (salvo el sábado) y lista informativa de domingos sin velas a las 22 h.

**Código (6 correctores en copias aisladas, 2 revisores de sus parches y 2 más de los últimos arreglos):** además de lo
anterior, 12 y 14 esperan (3) con un zip o un CSV dañado; el 1 s vacío del 15 también; las esperas por red llevan
`::error::` y el tipo de error; el 15 comprueba el 2027-01-18 antes de bajar el año; 44 y 46 dicen cuántas operaciones
llevan (nunca aciertos); los informes de 12, 14, 15 y H16a guardan las versiones de Python y de las librerías
(`experiment.versiones()`); `tests/test_huella_configs_congeladas.py` fija el SHA-256 de los archivos congelados del
gran bot y de las señales. La validación nueva del horario rompía 2 pruebas del panel (un horario «nunca» con apertura =
cierre): ahora usan 23:57 → 23:59 del domingo, donde no cabe ningún blitz. Lección 23.

**Revisión final de esos arreglos (2 revisores más, en copias):** sin errores en el código nuevo; pidieron:
- un solo lector de zips de Binance (`data.binance.velas_del_zip`) para `download_daily` (registro diario y H16a),
  `study12._archivo` (12, 14 y el entrenamiento de H16a) y `study15conf._archivo_1s`: un zip sin archivos, un CSV vacío,
  con solo la cabecera, ilegible o con una fila incompleta nunca pasa como datos ni se guarda en la caché (antes: un
  error 1 o, peor, un día vacío o con huecos guardado sin aviso). 12, 14, 15 y 43 esperan (3); H16a también, hasta el
  2027-02-02 (después, error); 19 y 72, error (1), como cualquier fallo de descarga;
- en el registro diario, un archivo dañado de Binance queda pendiente con `::error::` y ya no detiene a las demás
  carpetas (antes detenía toda la corrida, también las carpetas cuyas fuentes estaban bien; los de Bybit y Gate la
  detenían todavía: se corrigió el 2026-12-26);
- el 43 espera también con un gzip de Bybit cortado («una respuesta que no sea 404», enmienda de su punto 5);
- huella de `config/research.toml` (la batería pasaba con la semilla cambiada), calculada con finales de línea LF;
- pruebas nuevas de H16a (el cuarto día sin publicar como último día, red en un reintento, 404 pasajeros, mismo modelo)
  y del 40 (día parcial entre semana).

**Pruebas:** 1 585 pasan y 1 omitida (1 586; eran 1 152 al empezar, +434). Unos 1 000 errores sembrados a propósito en
copias del código (707 en la revisión, el resto en los parches y en las revisiones de los parches): todos los que
cambian algo fueron detectados; sin detectar quedan solo los equivalentes (unos 47) y dos sin efecto. Archivos reales de
Binance del 2026-10-20 (BTC, ETH, SOL, XRP y DOGE) dan exactamente las mismas velas que antes con el lector nuevo.
Copias de los resultados de los revisores en `logs_locales/sesion-2026-12-25/` (no versionado).

**Para Fredy**
- Revisé a fondo, con ayudantes independientes, los 8 programas de evaluación que la rutina escribió del 14 al 23 de
  diciembre. No cambió ninguna regla para aprobar. Encontré puntos que podían trabar la evaluación de enero y, en un
  estudio (el 43), cambiar su resultado; ya quedaron corregidos. (Corregido el 2026-12-26: antes decía que no había
  errores de criterio.)
- Todo lo automático sigue en verde; no abrí ningún resultado sellado.
- Tu computador da las mismas probabilidades que GitHub en la prueba que hay para eso.
- Solo demo; no operes con dinero real.

## 2026-12-26 (autónoma)

**Tema del día (sábado):** robustez y calidad.

**Preparación:** sin ramas de rutina pendientes; cola de estudios sin [pendientes] y lo hecho ya documentado.

**Flujos de GitHub** (https://api.github.com/repos/fredy286/trading-bot/actions/runs, últimas 40 corridas): todo en
verde. La única corrida en rojo («Pruebas», 2026-12-26 03:57 UTC) era la prueba de zips dañados de Binance que fijaba
el texto de error de pandas; la arregló d1c7e3a y la siguiente (04:09 UTC) pasó. El registro diario corre cada día,
aunque GitHub lo lanza entre las 12:40 y las 17:30 UTC en vez de las 06:40 (ya conocido, ítem 46).

**Comprobaciones (solo conteos y campos vacíos; nunca valores de `resultado`):**
- `tbot registro faltantes`: código 0, 60 días (2026-10-26 → 12-24) en las 12 carpetas.
- `tbot okx cobertura`: código 0; últimos 7 días, libro ETH 99,8 %, BTC 99,9 %, dentro de la ventana 100 %.
- Vigilancia de canales: archivos de hoy en 8 de 12 canales (los otros 4 llevan días sin publicar, lo normal en ellos).
- Filas por día de cada carpeta del registro: los picos son fines de semana (más señales, ya conocido) y ningún día
  tiene más de 2 % de filas sin resultado, salvo dos casos:
  - **`gran5`, 2026-12-13: 574 filas en vez de 576.** Falta la ventana de las 02:25 UTC de ETH y de BTC: alguna
    opinión del metamodelo no tenía dato a las 02:24 y `gran5_day` descarta esa ventana (`dropna`) para el gran bot y
    para su base a la vez. No cambia la comparación; queda solo anotado.
  - **`nocturna`, 2026-12-24 (víspera de Navidad): 22 de 108 avisos sin resultado.** Deriv dejó de cotizar divisas a
    las 22:00 UTC (cierre temprano por el festivo) y 38 avisos cayeron entre las 21:50 y las 22:00, cuando el
    diferencial se abre antes del cierre; los de las 21:56–22:00 ya no tenían precio de salida. Ningún evaluador lee
    ese registro. Comprobado en el código: el Estudio 40 exige velas en al menos 80 % de las 49 noches de lunes a
    jueves (24 y 31 de diciembre son jueves: caben de sobra), y el 29 descarta una salida cuyo último tick tenga más
    de 60 s (`study27.price_at`). Lo mismo pasará el 2026-12-31. Anotado en docs/10 («Trampas ya vistas»).

**Estudio nuevo:** ninguno (día de revisión; no apareció nada que lo justificara).

**Pruebas:** `python -m pytest -q` en verde (código 0) antes de subir.

**Próximas fechas:** 2027-01-12, horario del blitz en IQ Option (Fredy); 2027-01-19, confirmaciones por la cola y
apertura del registro; 2027-01-31, veredicto de los canales; febrero, `study29` (cuando HistData publique enero).

**Para Fredy**
- Hoy tocaba revisar que todo funcione: registro diario (60 de 60 días), grabación de OKX y vigilancia de canales, bien.
- El 24 de diciembre el mercado de divisas cerró temprano y el bot nocturno lanzó muchos avisos justo antes del cierre,
  que no se podían cobrar. El 31 de diciembre pasará igual: esos días, ignora los avisos nocturnos de divisas.
- Eso no daña las pruebas finales de enero (lo comprobé en su código).
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-26 — sesión local (con Fredy: «como vamos»): registro diario más firme y correcciones a lo escrito el 25

**Desde anoche:** todo en verde en GitHub (d1c7e3a arregló las pruebas en rojo de 120e254); registro con 61 días en las
12 carpetas, sin días perdidos; libro de OKX completo; cola sin [pendientes]; la rutina de hoy, integrada.

**Los dos revisores de anoche (el del código quedó a medias al apagar el PC y hoy terminó):**
- *Documentación:* 9 imprecisiones en lo escrito el 25. La mayor: «sin errores de criterio». El juez había confirmado
  dos fallos en la muestra del 43 (su tope y cómo se contaba su final) que podían cambiar su veredicto; ya estaban
  corregidos con una precisión fechada antes del código, pero el resumen no lo decía, y a Fredy se le dijo lo contrario.
  Corregidas todas en su sitio; lo del protocolo, con una aclaración fechada en docs/01 (fd422a4).
- *Código:* el lector de zips dejaba escapar algunos daños con otros tipos de error, y un archivo cortado de Bybit o de
  Gate todavía detenía TODO el registro diario.

**Lo que salió al arreglarlo (docs/04, ítem 76):** un error de la API de OKX llega como una respuesta normal sin velas,
y el registro lo habría escrito como un rato, o un día, sin señales. Ahora cada carpeta falla por su cuenta, lo bueno se
guarda, lo inesperado pone la corrida en rojo después de guardar y ni un error de OKX ni un archivo de Bybit sin
operaciones se escriben como un día sin señales.

**¿Pasó alguna vez? No, en todo lo que se puede comprobar.** Cruce de carpetas, solo con hora, lado y probabilidad
(nunca resultados): las 5 851 señales que se pueden comparar con las que el gran bot recalcula con sus propias consultas
a OKX (el 68 % de las 8 628 de esas ocho carpetas) coinciden una por una en los 61 días. `gran15` tiene todas sus
ventanas y a `gran5` solo le faltan las 2 del 2026-12-13 ya anotadas. Queda como comando: `tbot registro cruce`. No
revisa `nocturna`, que solo está vacía los viernes, sábados y domingos, siempre.

**Otro hallazgo: OKX no borra los resultados de sus contratos viejos, les borra el nombre (docs/04, ítem 77; nota común
10 de docs/01, c7f72cb, subida antes que el código).** La lista pública guarda 35 días de contratos vencidos con su
resultado, pero a los pocos días deja vacío el nombre, y el registro los buscaba por el nombre. Por eso los primeros
días (2026-10-26 a 2026-11-09, según la carpeta) y 6 señales sueltas llevan la etiqueta reconstruida (97,8–100 % igual a
la oficial en el desarrollo). Ahora se buscan por la hora de vencimiento; lo ya escrito no se toca. Un día que se
registre tarde tendrá su resultado oficial hasta 35 días después.

**Revisión independiente (3 revisores y 3 verificadores escépticos; nada grave).** 16 hallazgos en la documentación, 7
en el código y 8 en el cruce y sus pruebas, todos arreglados o anotados. Los tres que importan:
- **El sello se abría solo** (docs/04, ítem 78; nota común 11, 408517a): desde el 2027-01-19, `tbot registro resumen`
  habría mostrado los aciertos sin pedirlo, también cada mañana en GitHub, con varias muestras aún abiertas. Ahora solo
  se ven con `--abrir`, y queda anotado.
- **Gate podía costar un día del blitz** (ítem 79; misma nota), aunque solo sirve para el precio reconstruido de IQ
  Option. A los 10 días se registra sin ese dato.
- **Un día a medias se escribía para siempre** (ítem 80; nota común 12, 8af0e47): si Binance publicaba medio día, se
  guardaba medio día, sin aviso. Ahora espera y, a los 10 días, se registra con lo que haya. De paso, un archivo de otro
  día que no se publique nunca ya no cuesta un día bueno.

Antes de subir, otro revisor comparó el código y los textos con la nota 12: dos casos límite del código (un día sin
ningún minuto completo y un índice de OKX vacío) y varias frases imprecisas, todo corregido.

**Comprobaciones:** un día de desarrollo (2026-10-20) registrado con el código viejo y con el final en 11 carpetas:
idéntico byte a byte. 36 000 archivos dañados al azar: todo lo que pasó como datos era idéntico al original. Más de 200
errores sembrados a propósito en el código nuevo: 11 pasaban sin que las pruebas los vieran; con las añadidas, ninguno.

**Plan del 2027-01-19:** revisado; las 24 órdenes las pone la rutina ese día (docs/10).

**Para Fredy**
- Todo lo automático va bien: 61 de 61 días guardados. Busqué huecos escondidos donde se puede comprobar: solo falta un
  momento (el 12 de diciembre a las 9:25 p. m., en Bitcoin y en Ethereum), que ya estaba anotado.
- Corrección: el 25 te dije que no había errores en cómo se juzgan los resultados. Sí había dos fallos en un estudio (el
  43: las señales de Bitcoin de 1 minuto juzgadas con el precio promedio de tres bolsas) que podían cambiar su
  resultado. Ya estaban arreglados, pero debí decírtelo así.
- Hoy arreglé otro punto débil: un solo archivo malo de una bolsa podía dejar sin guardar todo un día, y uno a medias se
  habría guardado como si estuviera completo. Ahora solo espera lo que necesita ese archivo y se vuelve a intentar cada
  día. Si llegó a medias, a los 10 días se guarda con lo que haya; si nunca llega bien, esa parte del día se da por
  perdida a los 14. No ha pasado nunca.
- Los aciertos se habrían empezado a mostrar solos el 19 de enero, antes de terminar algunas pruebas. Ahora solo se ven
  si tú decides abrirlos.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-26 — sesión local, tarde (con Fredy: «me dijeron que a largo plazo es más predecible»): Estudio 73

**Pedido.** A Fredy le recomendaron el largo plazo por ser «más fácil de predecir»: se ponen 100, suben si el mercado
sube y, si baja, el monto va bajando «hasta que quede en 0». Pide analizarlo. De paso decidió **cuándo abrir el registro
sellado: al terminar enero** (docs/10).

**Hecho.** Estudio 73, descriptivo: pre-registro (9d21f12) y código (dd1c98a) subidos antes de descargar los precios;
una sola corrida; precios diarios de 11 mercados (12 series: el S&P 500, también con dividendos) hasta el 2026-10-25. Se
cumplen las cuatro lecturas (docs/01):
- a más plazo, más veces arriba en los 5 índices de acciones (S&P 500: 52 % a 1 día, 70 % a 1 año, 89 % a 10);
- en divisas, no (48–52 % a 1 año);
- con multiplicador, esperar no salva (BTC ×10: 69 % llega a 0 antes de un año);
- dos reglas conocidas no aciertan el mes siguiente más que decir siempre «sube» (7 de 8 mercados, sin contar divisas).

Después de ver el resultado se añadió un cálculo informativo (cuántas de las que acertaron el rumbo ya estaban en 0, y
el último año entero); no decide nada.

**Comprobado por otros.** Un agente recalculó todo a ciegas, solo con el pre-registro: 1 010 cifras, 29 distintas, todas
explicadas, y ninguna cambia una lectura. Dos buscaron fuentes y un cuarto las abrió una por una: 42 de 50 afirmaciones
confirmadas, 7 corregidas y 1 descartada. La corrección que más importa: la frase de la Superfinanciera «no hay ninguna
plataforma autorizada» es de 2021 y ya no es cierta. Más de 90 errores sembrados en el código: 22 pasaban sin que las
pruebas los vieran (casi todos en los intervalos y las reglas); con las pruebas nuevas, ninguno. Dos revisores finales
leyeron los textos y la respuesta a Fredy: 24 hallazgos, todos aplicados. El grave: la respuesta le decía que le
preguntara si la empresa está vigilada **a la misma persona que le ofrece el negocio**; ahora le dice que lo compruebe
por su cuenta.

**Lección.** «Más plazo» sube el porcentaje de veces arriba, pero eso es tendencia, no predicción. Y a 1 año casi no se
puede comprobar: con una bolsa que ya sube 7 de cada 10 veces, demostrar 8 de cada 10 toma más de un siglo.

**Para Fredy**
- Es verdad a medias. En la bolsa de EE. UU., comprada entera y sin multiplicador, quien esperó 1 año ganó 70 de cada
  100 veces y quien esperó 10 años, 89 (casi 100 años de precios). Es el pasado, no una promesa: en el peor año, 100
  quedaron en 30; Japón tardó 34 años en recuperarse, y en divisas esperar un año es como lanzar una moneda.
- «Baja hasta quedar en 0» suena a operación con multiplicador. Ahí esperar no salva: con ×10 en Bitcoin, 7 de cada 10
  compras quedaron en 0 antes de un año.
- Antes de decidir nada: el nombre exacto de la empresa y del producto, y si tiene multiplicador, margen o cobro por
  noche. Compruébalo tú en la lista de la Superintendencia Financiera (01 8000 120 100), no con quien te lo ofrece.
- Esto es información general; no soy asesor financiero. Solo demo; no operes con dinero real.

## 2026-12-26 — sesión local, tarde (con Fredy: «quiero saber si es rentable»): Estudio 74

**Pedido.** Fredy aclara que no le hablaron de una compañía sino de «una operación de trading que es a largo plazo» y
quiere saber si es rentable.

**Hecho.** Estudio 74, descriptivo: pre-registro (9badaaf) y código (953c758) subidos antes de calcular; una sola
corrida; 11 mercados, comprando o apostando a que baja, de ×1 a ×20, de 1 semana a 1 año, con el cobro por mantenerla
abierta. Se cumplen 2 de 5 lecturas (docs/01):
- sin multiplicador, los 5 índices dejaron ganancia a 1 año y las divisas no; apostar a que baja, en ninguno de los 11;
- **no** se cumplieron tres suposiciones: con ×10 y el cobro más barato, la ganancia media sí quedó demostrada en 6 de
  11 mercados, y en 4 ganó más de la mitad.

**Error propio.** Puse para los índices de IQ Option la tarifa de un fondo (16 % al año en vez de 10,6 %). Corregido y
calculado aparte (docs/04, ítem 81). Con la tarifa correcta y multiplicador, solo Bitcoin conserva ganancia demostrada a
1 año, y sale de pocos años de compra.

**Comprobado por otros.** Un agente lo recalculó a ciegas (6 380 cifras; las cinco lecturas, iguales). Otro intentó
tumbarlo: confirmó las cuentas y encontró la misma tarifa equivocada, que el cobro barato es optimista para hoy y que
casi nadie que repita con ×10 conserva algo. De 32 afirmaciones de las fuentes, 22 confirmadas, 9 corregidas y 1
descartada.

Otros dos leyeron los textos y la respuesta a Fredy antes de publicarlos: 11 y 13 hallazgos, aplicados. El grave: la
respuesta decía «con un cobro barato sí dejó ganancia» sin avisar que ese cobro no es el de hoy; se leía como «busca una
plataforma más barata y ya».

**Lección.** El promedio con multiplicador engaña: con ×10 en el S&P 500 fue +46 por cada 100, con 43 de cada 100 en 0.
Lo que decide es el cobro por noche: con un 8–9 % al año, la ganancia media del S&P 500 llega a 0; con un 6 %, ya no
está demostrada.

**Para Fredy**
- Con multiplicador y lo que cobra hoy una plataforma como IQ Option, no hay pruebas de que sea rentable. No quiere
  decir que siempre pierda: la ganancia no se distingue de la suerte.
- Depende de tres cosas: qué se compra, el multiplicador y cuánto cobran por cada noche. Se ven en la pantalla como
  «apalancamiento» y «tarifa nocturna».
- Sin multiplicador, una bolsa entera sí dejó ganancia en el pasado: el S&P 500, en promedio unos 8 por cada 100 al año;
  ganó 70 de cada 100 veces.
- Con multiplicador y lo que cobra IQ Option, a 1 año no se demuestra ganancia salvo en Bitcoin: el S&P 500 con ×2
  perdió 5 por cada 100 en promedio, y con ×10, 56 de cada 100 operaciones quedaron en 0.
- Bitcoin subió muchísimo, pero unas cuatro quintas partes de esa ganancia salen de quienes compraron en 2016, 2017 y
  2020. Con ×10, 7 de cada 10 quedaron en 0.
- Divisas y apostar a que baja: no.
- Es el pasado, sin impuestos ni inflación, y puede ser peor: según la plataforma, se puede perder también el resto del
  saldo de la cuenta. Información general; no soy asesor financiero. Solo demo; no operes con dinero real.

## 2026-12-27 (autónoma)

**Tema del día (domingo):** resumen semanal (2026-12-21 → 12-27) y repriorización de docs/10.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; en [hechas] nada sin documentar. GitHub
en verde (cola, pruebas, libro de OKX y vigilancia de canales hoy; el registro diario corre tarde, hacia las 14 UTC, como
todos los días de la semana). `tbot registro faltantes`: código 0, 61 días en las 12 carpetas (2026-10-26 → 12-25).
`tbot okx cobertura`: última ventana hace 1,7 h; ETH 99,8 %, BTC 99,9 %, dentro 100 %; sin huecos de 3+ ventanas.

**Resumen de la semana**
- **Evaluadores de enero terminados:** 14 (lunes), 15 (martes) y la decisión de evaluar H16a (miércoles,
  `study16aconf`). Ya no falta ningún programa antes del 2027-01-18.
- **Revisión independiente (sesión local del 25):** sin errores de criterio, pero dos fallos en la muestra del 43 que
  podían cambiar su veredicto, corregidos con nota fechada antes de ver datos (docs/04, ítem 74).
- **Registro diario más firme (sesión local del 26):** cada carpeta falla por su cuenta, un día a medias espera, el
  sello ya no se abre solo el 2027-01-19 (ítems 76–80). Fredy decidió abrirlo al terminar enero, con él.
- **Estudios 73 y 74 (preguntas de Fredy sobre el largo plazo):** tendencia sí, predicción no; con multiplicador y el
  cobro de IQ Option, sin ganancia demostrada salvo Bitcoin. Ninguna señal. Error propio de tarifa (ítem 81), corregido.
- **Estudio 75 (sesión local del 26, noche): pre-registrado (a6ac5bd) y programado (128e433), aún sin correr.** Opción de
  15 min de IQ Option en ETH y BTC, comprada 6–19 min antes de vencer. Usa datos procesados que solo están en la PC de
  Fredy, así que la rutina no lo pone en la cola: una sola corrida en la sesión local.
- **Búsquedas de la rutina** (literatura, copy trading, BTC 1 min, reversión nocturna, canales): nada nuevo que valiera
  un estudio (séptima semana sin estudio nuevo de la rutina).
- **Canales (tabla hasta el 12-25, sin veredicto):** QuotexSignalfreee 1 323 verificadas (50,9 %), PocketSignalsM1 1 020 (48,2 %),
  PocketOptionSignalsM5 427 (47,3 %): ninguno sobre el azar.
- **Registro (solo conteos, 61 días):** BTC 2 752 señales (224 con p ≥ 0,60); ETH 91 (0 con p ≥ 0,60); blitz 531 (308 con
  p ≥ 0,57); blitz ETH 2 545; gran bot frente a su base: OKX 5 min 2 708 / 1 755, OKX 15 min 1 589 / 954, blitz
  2 303 / 531. Aciertos sellados.

**Repriorización (docs/10):** arriba, la corrida única del Estudio 75 (sesión local); luego 7b (horario de IQ Option,
plazo 2027-01-12) y el plan del 2027-01-19. Fila nueva «75» en la tabla de ideas.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** sesión local: correr `tbot research study75` una vez; 2026-12-31: cierre temprano de divisas
(ignorar los avisos nocturnos); 2027-01-12: horario del blitz en IQ Option (Fredy); 2027-01-19: las 24 órdenes de
confirmación en la cola; fin de enero: apertura del registro con Fredy; 2027-01-31: veredicto de los canales.

**Para Fredy**
- Semana tranquila: todo lo automático va bien (61 de 61 días guardados) y ya están listos todos los programas para las
  pruebas del 19 de enero.
- Tus dos preguntas sobre el largo plazo quedaron respondidas: sin multiplicador hay tendencia en la bolsa, pero no es
  una señal; con multiplicador y los cobros de IQ Option, no se demuestra ganancia.
- Queda pendiente una prueba que preparamos el sábado en la noche (opción de 15 min de IQ Option en Ethereum y Bitcoin).
  Se corre en tu PC, una sola vez, en tu próxima sesión.
- El 31 de diciembre el mercado de divisas cierra temprano: ignora los avisos nocturnos de divisas ese día.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-28 (autónoma)

**Tema del día (lunes):** literatura y microestructura.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; nada sin documentar en [hechas].
`tbot registro faltantes`: código 0, 62 días en cada carpeta. `tbot okx cobertura`: ETH 99,8 %, BTC 99,8 %, dentro 100 %;
sin huecos de 3+ ventanas; última ventana hace 2,5 h. Vigilancia de canales con archivos de hoy.

**Búsquedas (solo resúmenes del buscador; smart-lab.ru y dev.to bloqueados por la red de este entorno):** cripto de alta
frecuencia, financiación de perpetuos, competiciones tipo Kaggle a 1 min, foros rusos, último precio frente a precio medio.
Lo nuevo (docs/06, 3ad): con datos de Binance el precio medio predice mejor que el último precio a corto plazo
(https://arxiv.org/pdf/2607.09426, apéndice); a 1 s el rebote no se nota (https://arxiv.org/pdf/2610.21510); velas de 5 min
de un instrumento no bastan (https://arxiv.org/abs/2605.17724). Encaja con los Estudios 37–38; no cambia nada.

**Estudio nuevo:** ninguno (no se fuerza).

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** sesión local: `tbot research study75` una vez; 2026-12-31: cierre temprano de divisas; 2027-01-12:
horario del blitz en IQ Option (Fredy); 2027-01-19: las 24 órdenes de confirmación; fin de enero: apertura del registro con
Fredy; 2027-01-31: veredicto de los canales.

**Para Fredy**
- Todo lo automático va bien: 62 de 62 días guardados.
- Leí trabajos nuevos sobre cómo se mueve el precio segundo a segundo; ninguno trae una idea que valga una prueba nueva.
- Sigue pendiente la prueba de la opción de 15 min de IQ Option, que se corre en tu PC en tu próxima sesión.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-29 (autónoma)

**Tema del día (martes):** estrategias de otras personas con historial verificado.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; nada sin documentar en [hechas].
`tbot registro faltantes`: código 0, 63 días en cada carpeta. `tbot okx cobertura`: ETH 99,7 %, BTC 99,8 %, dentro 100 %;
sin huecos de 3+ ventanas; última ventana hace 3,2 h. Vigilancia de canales con archivos de hoy.

**Búsquedas (solo resúmenes del buscador):** copy trading y empresas de fondeo (docs/06, 3ae). Followme: acierto medio
67,6 % y solo 47 % de cuentas de copy trading con ganancia
(https://www.financemagnates.com/thought-leadership/followmes-2025-mid-year-report-reveals-global-retail-trends/); fondeo:
el «7 % cobra» sigue saliendo de un único conjunto de 2024 (https://track360.io/blog/prop-trading-industry-statistics-2026).
Nada que desarmar: nadie publica qué hacen los que ganan.

**Estudio nuevo:** ninguno (no se fuerza). Las ideas de mayor prioridad de docs/10 (corrida del 75, horario de IQ) dependen
de la sesión local con Fredy.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** sesión local: `tbot research study75` una vez; 2026-12-31: cierre temprano de divisas; 2027-01-12:
horario del blitz en IQ Option (Fredy); 2027-01-19: las 24 órdenes de confirmación; fin de enero: apertura del registro con
Fredy; 2027-01-31: veredicto de los canales.

**Para Fredy**
- Todo lo automático va bien: 63 de 63 días guardados.
- Busqué otra vez gente con historial verificado: muchos aciertan 60–70 % de las operaciones, pero menos de la mitad gana
  dinero. Acertar mucho no es ganar.
- Sigue pendiente la prueba de la opción de 15 min de IQ Option, que se corre en tu PC en tu próxima sesión.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-30 (autónoma)

**Tema del día (miércoles):** mejorar el modelo de BTC 1 min o el de ETH.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; nada sin documentar en [hechas].
`tbot registro faltantes`: código 0, 64 días en cada carpeta. `tbot okx cobertura`: ETH 99,8 %, BTC 99,8 %, dentro 100 %;
sin huecos de 3+ ventanas; última ventana hace 4,0 h. Vigilancia de canales con archivos de hoy.

**Búsquedas (solo resúmenes del buscador; docs/06, 3af):** flujo de órdenes de BTC a 1 min, umbrales de confianza en
cripto, abstención. Lo más cercano: un artículo de 2026 que opera solo el cuantil superior de confianza de cada día en
contratos «sube/baja» de BTCUSDT (Hao, Chen y Qi, *Algorithms* 19, 704; prueba de concepto, sin cifras abiertas) y
https://arxiv.org/abs/2602.00776 (el desequilibrio del flujo de órdenes ayuda; el diferencial ancho resta), que coincide
con lo nuestro. Una cifra de 82–95 % de acierto (https://api.crossref.org/works/10.3390%2FA18120758) no es comprobable.

**Estudio nuevo:** ninguno. El cuantil diario es una variante del filtro por confianza ya probado (Estudios 20, 21, 48)
y, hecho sin información futura, obligaría a operar en las épocas malas. Anotado como idea cerrada en docs/10.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** sesión local: `tbot research study75` una vez; 2026-12-31: cierre temprano de divisas (ignorar los
avisos nocturnos); 2027-01-12: horario del blitz en IQ Option (Fredy); 2027-01-19: las 24 órdenes de confirmación;
fin de enero: apertura del registro con Fredy; 2027-01-31: veredicto de los canales.

**Para Fredy**
- Todo lo automático va bien: 64 de 64 días guardados.
- Busqué ideas nuevas para el modelo de Bitcoin de 1 minuto; la única («operar solo las señales más seguras de cada
  día») es parecida a lo que ya hacemos con «p ≥ 0,60», y nuestra versión es más segura.
- Mañana 31 el mercado de divisas cierra temprano: ignora los avisos nocturnos de divisas.
- Sigue pendiente la prueba de la opción de 15 min de IQ Option, en tu PC.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2026-12-31 (autónoma)

**Tema del día (jueves):** reversión nocturna en divisas (21–24 UTC) o mecanismos parecidos de liquidez.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; nada sin documentar en [hechas].
`tbot registro faltantes`: código 0, 65 días en cada carpeta. `tbot okx cobertura`: ETH 99,8 %, BTC 99,8 %, dentro 99,9 %;
sin huecos de 3+ ventanas; última ventana hace 4,8 h. Vigilancia de canales con archivos de hoy.

**Búsquedas (solo resúmenes del buscador; repec.cepr.org bloqueado por la red de este entorno; docs/06, 3ag):** cambio
de día de las 17:00 de Nueva York y apertura de Asia con poca liquidez. Lo nuevo: la reversión del día siguiente es más
fuerte cuando el volumen de un par está muy por debajo de lo normal (Cespa, Gargano, Riddiough y Sarno, CEPR DP16128,
https://cepr.org/publications/dp16128); y un bróker dice que el diferencial se multiplica por ~4 en el cambio de día
(https://www.vtmarkets.com/live-updates/eur-usd-and-usd-jpy-spreads-quadruple-at-rollover-as-traders-brace-for-thin-year-end-liquidity/,
publicidad, sin método).

**Estudio nuevo:** ninguno. El trabajo del volumen es a 1 día; nuestro equivalente (ticks por minuto) mide la misma falta
de liquidez que el diferencial, y el Estudio 34 ya mostró que la ventaja nocturna vive ahí. Anotado en docs/10.

**Registro (solo conteos, 65 días):** BTC 2 918 señales (236 con p ≥ 0,60); ETH 97 (0); nocturna 8 022; blitz 593; gran
bot frente a su base: OKX 5 min 2 927 / 1 890, OKX 15 min 1 719 / 1 035, blitz 2 522 / 593. Aciertos sellados.

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** sesión local: `tbot research study75` una vez; hoy 31: cierre temprano de divisas (ignorar los avisos
nocturnos); 2027-01-12: horario del blitz en IQ Option (Fredy); 2027-01-19: las 24 órdenes de confirmación; fin de enero:
apertura del registro con Fredy; 2027-01-31: veredicto de los canales.

**Para Fredy**
- Todo lo automático va bien: 65 de 65 días guardados.
- Busqué ideas nuevas para la estrategia nocturna de divisas: la única nueva («funciona mejor cuando hay poco volumen»)
  ya la tenemos medida de otra forma (el diferencial abierto). Nada nuevo que probar.
- Hoy 31 el mercado de divisas cierra temprano: ignora los avisos nocturnos de divisas esta noche.
- Sigue pendiente la prueba de la opción de 15 min de IQ Option, en tu PC.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real. ¡Feliz año!

## 2027-01-01 (autónoma)

**Tema del día (viernes):** canales de señales.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; nada sin documentar en [hechas].
`tbot registro faltantes`: código 0, 66 días en cada carpeta. `tbot okx cobertura`: código 0 (ETH 99,8 %, BTC 99,8 %,
dentro 99,9 %; sin huecos de 3+ ventanas; última ventana hace 5,6 h). Vigilancia de canales con archivos de hoy en 6
canales (PocketOptionSignalsM5 y Pocket_Option_Signal_OTC_market hasta el 12-31; gotraderssinaisfree, PocketSignalsM15
y Unidos llevan días sin publicar, como antes).

**Canales:** t.me sigue bloqueado desde la nube (proxy 403). Dos búsquedas (inglés y español) solo devolvieron otra vez
vfxAlert (publicidad con código de descuento y enlace de bróker; https://t.me/s/vfxAlert_binarysignals/1345), páginas
comerciales (https://es.dailyforex.com/forex-brokers/best-forex-brokers/top-signals-telegram,
https://www.fxpremiere.com/es/best-forex-signals-telegram/), productos de Hotmart con «75 % de acierto» sin comprobante
(https://hotmart.com/es/marketplace/productos/binary-tpo-vip/P46639646B) y un foro con opiniones sueltas
(https://www.rankia.mx/foros/bolsa/temas/4802503-provedor-senales-para-binarias-efectividad-80-porciento-adelante-opciones).
No se añadió ningún canal.

Tabla descriptiva (`tbot canales tabla`, SIN veredicto hasta el 2027-01-31):

| Canal | Verificadas | Acierto 1.ª entrada | Lím. inf. 95 % |
|---|---|---|---|
| QuotexSignalfreee | 1 457 | 50,7 % | 48,1 % |
| PocketSignalsM1 | 1 142 | 47,7 % | 44,8 % |
| PocketOptionSignalsM5 | 460 | 47,8 % | 43,3 % |
| quotexsignals2814 | 177 | 46,3 % | 39,1 % |
| gotraderssinaisfree | 58 | 48,3 % | 35,9 % |
| Unidos | 5 | 20,0 % | 3,6 % |

Lo que se ve: igual que la semana pasada; ningún canal tiene el límite inferior por encima del 50 %.

**Estudio nuevo:** ninguno (nada que valiera la pena).

**Pruebas:** `python -m pytest -q` en verde antes de subir.

**Próximas fechas:** sesión local: `tbot research study75` una vez; 2027-01-12: horario del blitz en IQ Option (Fredy);
2027-01-19: las 24 órdenes de confirmación; fin de enero: apertura del registro con Fredy; 2027-01-31: veredicto de los
canales.

**Para Fredy**
- ¡Feliz año! Todo lo automático va bien: 66 de 66 días guardados.
- Revisé los canales de Telegram: con casi 3 300 señales comprobadas, ninguno acierta más que tirar una moneda (46–51 %);
  para ganar hace falta 54 %.
- No encontré canales nuevos que valgan la pena: solo publicidad.
- Sigue pendiente la prueba de la opción de 15 min de IQ Option, en tu PC.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.

## 2027-01-02 (autónoma)

**Tema del día (sábado):** robustez y calidad.

**Preparación:** sin ramas `claude/rutina-*` pendientes. Cola sin [pendientes]; nada sin documentar en [hechas].

**Flujos de GitHub** (https://api.github.com/repos/fredy286/trading-bot/actions/runs, últimas 100 corridas): todas en
verde; la única sin terminar era la grabación del libro de OKX en curso.

**Comprobaciones (solo conteos, horas y campos vacíos; nunca valores de `resultado`):**
- `tbot registro faltantes`: código 0, 67 días (2026-10-26 → 12-31) en las 12 carpetas, sin días perdidos.
- `tbot okx cobertura`: código 0; últimos 7 días, libro ETH, BTC y dentro de la ventana 99,9 % (3 ventanas sueltas sin
  foto, ningún hueco de 3+); última ventana hace 0,6 h.
- Vigilancia de canales: archivos recientes en los canales que publican.
- `tbot registro cruce`: **código 0**, todas las señales comparables iguales en los 67 días. Nuevo: a `gran5` y a
  `gran15` les falta la ventana que cierra a las 10:00 UTC del **2026-12-29** (ETH y BTC a la vez; 2 filas en cada
  carpeta), igual que las 2 del 2026-12-13: alguna opinión del gran bot no tenía dato en ese minuto y la ventana se
  descarta para el gran bot y para su base a la vez. Dentro del margen (≤ 6 y ≤ 2); no cambia la comparación.
- `nocturna`, 2026-12-31 (cierre temprano de Año Nuevo): 13 de 126 avisos sin resultado, como se anticipó el 12-26 con
  el 24; ningún evaluador lee esa carpeta.
- **Cambio de año:** revisé el lector de señales de los canales (Estudio 32): una lista «01/01» publicada el 31/12 se
  fecha en 2027, una hora sin fecha publicada antes de medianoche pasa al día siguiente y una lista «31/12» leída el 1/1
  queda en 2026. Correcto. Las fechas fijas del código son de los pre-registros (inicio del registro, fin de
  entrenamiento), no dependen del año en curso.

**Estudio nuevo:** ninguno (día de revisión; nada lo justificaba).

**Pruebas:** `python -m pytest -q` en verde (código 0) antes de subir.

**Próximas fechas:** sesión local: `tbot research study75` una vez; 2027-01-12: horario del blitz en IQ Option (Fredy);
2027-01-19: las 24 órdenes de confirmación (antes, `faltantes` y `cruce`); fin de enero: apertura del registro con Fredy;
2027-01-31: veredicto de los canales; febrero: `study29`.

**Para Fredy**
- Hoy tocaba revisar que todo funcione: registro diario (67 de 67 días), grabación de OKX y vigilancia de canales, bien.
- Las señales guardadas coinciden una por una con las que el bot recalcula por su cuenta.
- El cambio de año no rompió nada (lo comprobé en la lectura de las señales de los canales).
- Faltan 17 días para las pruebas finales de enero.
- No abrí ningún resultado sellado. Solo demo; no operes con dinero real.
