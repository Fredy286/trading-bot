# Fase 1A — Informe de investigación y protocolo pre-registrado

> **Estado del documento:** protocolo congelado **antes** de descargar o analizar datos de precios.
> Cualquier cambio posterior a este archivo queda en el historial de git y debe justificarse en
> `docs/04_registro_de_errores.md`. Los resultados empíricos van en `docs/02_resultados_empiricos.md`.

---

## 0. Resumen ejecutivo (lo que ya se sabe antes de mirar datos)

1. **El 80 % de acierto a 1 minuto no está respaldado por ninguna evidencia pública seria para
   pares de divisas líquidos.** Los estudios que reportan cifras así suelen predecir *otra cosa*
   (por ejemplo, el signo del **siguiente cambio** del precio medio en un libro de órdenes, no la
   dirección a un plazo fijo), usan datos que no estarían disponibles en el momento de decidir, o
   no descuentan costos. La literatura revisada coincide en que mejoras de acierto **no se traducen
   necesariamente en beneficio** después de costos, deslizamiento y latencia
   ([ScienceDirect 2025](https://sciencedirect.com/science/article/pii/S095741742501351X);
   [ACM MLMI 2024](https://dl.acm.org/doi/10.1145/3696271.3696272)).
2. **Una tasa de acierto de 80 % con pago de 85 % implicaría un valor esperado de +0,48 unidades por
   operación** y una fracción de Kelly de 56 % del capital por operación. Eso sería una de las
   anomalías más rentables jamás documentadas; si existiera de forma persistente y accesible con
   datos gratuitos, sería arbitrada rápidamente
   ([Neely, Weller y Ulrich — JFQA](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/abs/adaptive-markets-hypothesis-evidence-from-the-foreign-exchange-market/9D336CDCA83233819EB5CDD0F4BC0DAA):
   las ganancias de reglas técnicas en divisas desaparecieron a inicios de los 90).
3. **Acertar la dirección no es lo mismo que ganar dinero.** Con opciones de pago fijo el umbral
   mínimo depende del pago; con contado/CFD depende del spread frente al movimiento típico. A 1
   minuto, el spread de un intermediario minorista puede ser del mismo orden que el movimiento medio
   del precio, lo que hace el umbral inalcanzable (sección 6).
4. **Las noticias a 1 minuto no son utilizables como señal direccional para un minorista.** El precio
   salta *inmediatamente* después del dato, antes incluso de que suba el volumen
   ([Chaboud, Chernenko y Wright, JEEA 2008](https://academic.oup.com/jeea/article-abstract/6/2-3/589/2295924));
   las respuestas dependen de la *sorpresa* frente al consenso
   ([Andersen, Bollerslev, Diebold y Vega, AER 2003](https://www.aeaweb.org/articles?id=10.1257%2F000282803321455151)),
   y las API de calendario accesibles actualizan el dato real con minutos de retraso
   ([ejemplo: FinanceFlowAPI, 5–10 min](https://financeflowapi.com/world_economic_calendar)). Sí son
   útiles como **filtro de riesgo** (no operar alrededor de publicaciones programadas).
5. **Regulación en Colombia:** la SFC advierte que las actividades de trading/forex del exterior **no
   pueden promocionarse** en Colombia sin su autorización y que no hay firmas autorizadas para
   promover forex ([SFC en Facebook](https://www.facebook.com/superintendencia.financiera/posts/las-actividades-de-trading-forex-o-mercado-de-valores-del-exterior-no-pueden-pro/1513155767510374/);
   [Ámbito Jurídico](https://www.ambitojuridico.com/noticias/mercantil/financiero-cambiario-y-seguros/ofrecimiento-de-forex-por-personas-no-0)).
   Las plataformas de opciones binarias de 1 minuto más conocidas (IQ Option, Quotex, Pocket
   Option) no están vigiladas por la SFC y **no ofrecen API oficial**
   ([iqoptionapi — "ONLY FOR STUDY"](https://github.com/iqoptionapi/iqoptionapi)). En la UE, la ESMA
   **prohibió** la venta de opciones binarias a minoristas en 2018
   ([ESMA](https://www.esma.europa.eu/press-news/esma-news/esma-agrees-prohibit-binary-options-and-restrict-cfds-protect-retail-investors)).

**Conclusión preliminar (a confirmar o refutar con datos en la Fase 1B):** la hipótesis nula de
trabajo es que **no existe señal explotable a 1 minuto** en los instrumentos evaluados. El sistema se
diseña para que, si los datos lo confirman, emita «SIN SEÑAL» en lugar de forzar operaciones.

---

## 1. Qué se intentará predecir (definición exacta)

| Elemento | Definición |
|---|---|
| **Instrumentos (fijados de antemano, no se eliminan después)** | EUR/USD, GBP/USD, USD/JPY, AUD/USD, XAU/USD (oro) y BTC/USDT (cripto, como «otro instrumento» con volumen real). |
| **Fuente de cotización histórica** | Dukascopy Bank SA: velas de 1 minuto **BID y ASK** por separado ([datafeed público](https://www.dukascopy.com/swiss/english/marketwatch/historical/); [descripción del feed](https://www.dukascopy.com/wiki/en/faq/feed/)). BTC/USDT: archivos públicos de Binance (`data.binance.vision`) con volumen negociado. |
| **Precio de referencia** | Precio medio `mid = (bid + ask) / 2` por minuto (para BTC/USDT: precio de negociación, sin bid/ask). |
| **Marca temporal** | Inicio del minuto en **UTC**. La vela `t` cubre `[t, t+60 s)`. Su cierre está disponible en `t+60 s` (+ retraso del proveedor, configurable). Reportes y alertas se muestran en **America/Bogota** (UTC−5, sin horario de verano). |
| **Momento de decisión** | `τ = t + 60 s` (cierre de la vela `t`). Solo se usan datos con marca `≤ t`. |
| **Precio de entrada** | Apertura de la vela `t + d` con `d = 1` (primer precio tras la decisión). Sensibilidad con `d = 2` (≈ 1 minuto de retraso total, conservador para operación manual). |
| **Horizontes** | 1, 5, 15 y 60 minutos. Salida = cierre de la vela `t + d + h − 1`. |
| **«Sube» / «Baja»** | Sube si `mid_salida > mid_entrada`; baja si `mid_salida < mid_entrada`. |
| **Empate** | `mid_salida == mid_entrada` (a la precisión del proveedor). Regla configurable: **reembolso** (resultado 0, por defecto) o **pérdida**. Se reporta la frecuencia de empates. |
| **Cotizaciones faltantes** | Si falta alguna vela entre la entrada y la salida, la observación se marca **no evaluable** (no se rellena). Si el mercado está cerrado (> 30 min sin ticks, p. ej. fin de semana) no hay decisión. Minutos aislados sin ticks dentro de la sesión se conservan como «sin cambio». |
| **Muestreo** | Para `h = 1` se decide en cada minuto. Para `h > 1` solo en minutos múltiplos de `h` para que las etiquetas **no se solapen**. |

**Limitación declarada:** con velas de 1 minuto no se puede modelar con exactitud una latencia de, por
ejemplo, 7 segundos. Se acota con dos escenarios (`d = 1` optimista y `d = 2` pesimista) y se marca
como **caducada** toda señal cuya latencia configurada supere la vigencia máxima.

---

## 2. Fuentes de información: utilidad real, costo y latencia

| Fuente | Disponibilidad | Costo | Latencia típica | ¿Usable antes de emitir una señal de 1 min? | Evaluación |
|---|---|---|---|---|---|
| Retornos y volatilidad históricos (M1 bid/ask) | Dukascopy, HistData, OANDA/Deriv API | Gratis | Histórico | Sí (solo pasado) | Base de todo. La volatilidad **sí** es predecible (estacionalidad intradía); la dirección, mucho menos. |
| Tendencia / reversión (momentum, medias, RSI, Bollinger) | Derivado del precio | Gratis | 0 | Sí | Hipótesis a probar contra el azar; evidencia histórica de decaimiento ([Neely et al.](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1403345)). |
| Volumen | Divisas: **no hay volumen consolidado** (mercado OTC); Dukascopy solo da el volumen de su propia liquidez. Cripto: volumen real del exchange. | Gratis | 0 | Sí | Proxy débil en FX; medible en BTC. |
| Spread / liquidez | Dukascopy (bid/ask) | Gratis | 0 | Sí | Clave para costos y como filtro (spread anormal = no operar). |
| Horarios de mercado / sesiones | Calendario fijo | Gratis | 0 | Sí | La volatilidad por hora es muy estable; útil para filtrar. |
| Calendario macroeconómico (hora programada) | ForexFactory (web, sin API oficial), Trading Economics (pago), FMP (freemium) | 0 – pago | Conocido con días de antelación | **Sí, como filtro** | Útil para *no* operar en ventanas de publicación. |
| Dato publicado vs. consenso (sorpresa) | Trading Economics, FMP, FinanceFlow… | Pago | Segundos a 10 min tras la publicación en API accesibles | **No** a 1 minuto | El mercado reacciona en segundos ([Chaboud et al.](https://www.federalreserve.gov/pubs/ifdp/2007/903/ifdp903.pdf)). |
| Noticias textuales en tiempo real | Newswires institucionales (Bloomberg, Refinitiv, Dow Jones) | Muy alto | ms | Solo con infraestructura institucional | Fuera del alcance de un minorista. |
| Tipos de interés | FRED, bancos centrales | Gratis | Diario | Sí | Relevante a horizontes de días/semanas (carry), **irrelevante a 1 minuto**. |
| Eventos extraordinarios | No programables | — | — | No | Se tratan como riesgo: detección de saltos de spread/volatilidad → pausa. |
| Régimen de mercado (volatilidad) | Derivado del precio | Gratis | 0 | Sí | Se reporta desempeño por terciles de volatilidad calculados solo con pasado. |

**No se supone que más indicadores mejoren el pronóstico.** Cada bloque de variables debe demostrar
mejora fuera de muestra frente a los modelos de referencia; si no, se descarta.

### Restricciones reales de este entorno de trabajo (declaradas)

- El contenedor en la nube donde se desarrolló este proyecto **no tiene acceso de red** a Dukascopy,
  Binance, Yahoo, HistData, Deriv, FRED ni calendarios económicos (respuesta 403 del proxy). Solo
  alcanza GitHub y los registros de paquetes.
- Por eso la descarga de datos y el estudio empírico se ejecutan en **GitHub Actions** (servidores con
  internet), con resultados versionados en el repositorio. El mismo código corre en el PC local.
- **No se consultaron noticias en tiempo real, no se abrió ninguna cuenta, no se operó y no se probó
  ninguna integración con intermediarios.**

---

## 3. ¿Sirven las noticias a 1 minuto?

- Andersen et al. (2003) muestran que las sorpresas macro producen **saltos** en la media condicional
  del tipo de cambio; la reacción depende de la *sorpresa* (dato − consenso), no del dato en sí.
- Chaboud et al. (2008), con datos EBS a 1 segundo: el precio **salta inmediatamente** tras el anuncio
  con poco volumen; el volumen y la volatilidad se disparan unos 15 s después.
- Implicación: para usar noticias como señal direccional a 1 minuto se necesitaría (a) el consenso,
  (b) el dato real en milisegundos y (c) ejecución en milisegundos. Un minorista con API de calendario
  que actualiza en minutos **llega tarde**.
- **Uso que sí se evaluará:** ventanas de exclusión (de 5 min antes a 10 min después) alrededor de
  horas típicas de publicación, conocidas de antemano: 08:30, 10:00 y 14:00 hora de Nueva York
  (datos de EE. UU. y FOMC); 07:00 y 09:30 hora de Londres (datos del Reino Unido); 14:15 hora de
  Fráncfort (BCE); 11:30 hora de Sídney (Australia); 08:50 hora de Tokio (Japón). Se aplican en
  días hábiles, haya o no publicación ese día (no se usa el calendario real para no introducir
  información no disponible). Hipótesis H5.

---

## 4. Modelos: referencia primero, complejidad solo si se gana fuera de muestra

Modelos pre-registrados (hiperparámetros **fijos**, sin búsqueda):

| Tipo | Modelo | Regla |
|---|---|---|
| Referencia | Azar | Moneda con semilla fija. |
| Referencia | Dirección mayoritaria | La clase más frecuente en el tramo de entrenamiento. |
| Técnica | Momentum-1 | Misma dirección que el último minuto. |
| Técnica | Reversión-1 | Dirección contraria al último minuto. |
| Técnica | Tendencia SMA20 | Sube si `cierre > SMA(20)`. |
| Técnica | RSI(14) extremos | Sube si RSI < 30, baja si RSI > 70, si no, no opera. |
| Técnica | Bollinger(20, 2) reversión | Sube si z < −2, baja si z > 2, si no, no opera. |
| Estadístico | Regresión logística L2 (C = 1) | Variables estandarizadas con el tramo de ajuste. |
| Aprendizaje automático | HistGradientBoosting | `max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, l2_regularization=1.0`. |

Variables (todas calculadas con datos `≤ t`): retornos de los últimos 5 minutos normalizados por
volatilidad; retornos acumulados 5/15/60/240 min; volatilidad realizada 15/60/240 y su cociente; rango
de la vela; posición del cierre en la vela; distancia a SMA20/SMA60; RSI14; z de Bollinger; spread
relativo; volumen relativo; frecuencia reciente de minutos sin cambio; hora del día (seno/coseno);
día de la semana; indicador de ventana de publicación programada.

La logística o el boosting solo se prefieren a una referencia si su **valor esperado neto** fuera de
muestra es mayor y el intervalo de confianza lo respalda.

---

## 5. Sesgos y cómo se evitan

| Riesgo | Control implementado |
|---|---|
| Sesgo de anticipación (lookahead) | Variables solo con datos `≤ t`; prueba automática que **altera el futuro** y verifica que las variables pasadas no cambian. |
| Solapamiento de etiquetas | Purga: se eliminan del entrenamiento las muestras cuya etiqueta termina después del inicio del tramo de prueba; muestreo no solapado para `h > 1`. |
| Sobreajuste | Hiperparámetros fijos pre-registrados; validación walk-forward trimestral; periodo final **bloqueado**. |
| Selección oportunista de pares/horarios | Instrumentos y horarios fijados en este documento; se reportan **todos**, incluidos los malos. |
| Pruebas repetidas | Registro de cada experimento (`results/registry.jsonl`); corrección de Holm sobre todas las hipótesis; se informa el número total de configuraciones probadas ([Bailey y López de Prado, *Deflated Sharpe Ratio*](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)). |
| Proveedor ≠ intermediario | La liquidación de un contrato binario usa el feed **del intermediario**, que puede diferir de Dukascopy. Se declara como limitación; en la fase de observación en vivo se compara el feed del intermediario. |
| Cambio de régimen | Resultados por trimestre y por tercil de volatilidad; monitor de deterioro en vivo que pausa alertas. |
| Calibración engañosa | Calibración isotónica ajustada en un tramo distinto del de ajuste y evaluada en datos no vistos (ECE, Brier, tabla de confiabilidad). |

---

## 6. Umbral mínimo de acierto según el contrato

### 6.1 Opciones de pago fijo («binarias», «digitales», «turbo»)

Si se arriesga 1 y se gana `b` (pago neto) o se pierde 1, el acierto mínimo (sin contar empates) es
`p* = 1 / (1 + b)`. Si los empates cuentan como pérdida y ocurren con frecuencia `q`, el acierto
mínimo entre las operaciones sin empate sube a `p* = 1 / ((1 − q)(1 + b))`.

| Pago `b` | `p*` (empate = reembolso) | `p*` (empate = pérdida, q = 10 %) | EV si el acierto fuera 80 % |
|---|---|---|---|
| 70 % | 58,82 % | 65,36 % | +0,36 |
| 80 % | 55,56 % | 61,73 % | +0,44 |
| 85 % | 54,05 % | 60,06 % | +0,48 |
| 90 % | 52,63 % | 58,48 % | +0,52 |
| 92 % | 52,08 % | 57,87 % | +0,54 |

Los pagos anunciados por plataformas de 1 minuto fluctúan por activo y hora
([comparativa](https://tradersunion.com/brokers/forex/view/pocket-option/pocket-option-vs-quotex/));
**no se han verificado** pagos reales. El sistema los recibe como parámetro.

### 6.2 Contado / CFD

Con movimiento medio absoluto `m` en el horizonte y costo total `c` (spread + comisión + deslizamiento)
por operación de ida y vuelta, el acierto mínimo aproximado es `p* ≈ 0,5 + c / (2m)`.
**Si `c ≥ m`, ni un acierto del 100 % sería rentable en promedio.** La Fase 1B medirá `m` por
instrumento, hora y horizonte, y `c` con el spread observado.

**Regla de publicación:** no basta con `p > 50 %`. Se exige `EV neto estimado ≥ margen` y que la
configuración haya superado los criterios de validación de la sección 8.

---

## 7. Hipótesis comprobables

| ID | Hipótesis | Se considera **respaldada** si… |
|---|---|---|
| H1 | Algún modelo predice la dirección a 1 min por encima del umbral de rentabilidad de una opción con pago 85 % | Límite inferior de Wilson 95 % del acierto > 54,05 %, EV con IC bootstrap > 0 y p-valor ajustado por Holm < 0,05, en validación y en el periodo bloqueado. |
| H2 | Existe algún subconjunto (umbral de confianza) con acierto ≥ 80 % | Límite inferior de Wilson ≥ 80 % con n ≥ 100 fuera de muestra y EV > 0. **Expectativa previa: no.** |
| H3 | Horizontes más largos (5–60 min) mejoran el EV neto frente a 1 min | EV neto mayor con IC que no se solapa. |
| H4 | Las reglas técnicas populares no superan al azar después de costos | Su EV neto es ≤ 0 o su IC incluye 0. |
| H5 | Excluir ventanas de publicación programada reduce pérdidas/varianza | Menor pérdida máxima y EV no inferior. |
| H6 | Los modelos estadísticos/ML superan a la mejor referencia fuera de muestra | Diferencia de EV con IC > 0. |
| H7 | Las probabilidades calibradas son fiables | ECE < 2 puntos porcentuales y bins alineados con la diagonal en datos no vistos. |

---

## 8. Protocolo de validación (pre-registro)

- **Periodo de datos:** 2021-01-01 a 2026-08-31 (UTC).
- **Desarrollo (walk-forward):** pruebas trimestrales desde 2022-T1 hasta 2025-08-31. Para cada
  trimestre se entrena con los **12 meses inmediatamente anteriores**; el último 20 % de ese tramo se
  reserva para calibrar; entre tramos se aplica una purga de `d + h` minutos.
- **Periodo final bloqueado:** 2025-09-01 a 2026-08-31. El código se niega a evaluarlo salvo con
  `--stage holdout` y un archivo de configuración congelada (`config/frozen.json`) generado de forma
  **mecánica** por la etapa de desarrollo. Se ejecuta **una sola vez**.
- **Políticas:** (A) operar todas las decisiones; (B) operar solo si `EV estimado ≥ 0,02` (binaria) o
  `EV estimado ≥ 0,25 × costo` (contado); (B+N) igual que B con exclusión de ventanas de noticias.
- **Contratos:** binaria con pago 85 % y empate reembolsado (principal); contado con spread observado
  + comisión de 0,7 pips ida y vuelta (FX), 0,07 USD/oz (oro), 0,2 % ida y vuelta (BTC).
  Sensibilidad (no son hipótesis nuevas): pago 70–95 %, empate = pérdida, `d = 2`.
- **Métricas:** número de decisiones, operaciones, descartadas (sin señal, filtradas, caducadas,
  desconexión, no evaluables), empates; acierto con IC de Wilson; rentabilidad neta; EV por operación
  con IC bootstrap por bloques diarios; reducción máxima del capital; resultados por instrumento, hora
  (America/Bogota), trimestre y régimen de volatilidad; comparación con referencias; ECE, Brier,
  tabla de confiabilidad; curva cobertura-acierto (umbrales fijados con el tramo de calibración).
- **Criterios para declarar una configuración «candidata» (todos obligatorios):**
  1. ≥ 300 operaciones fuera de muestra en desarrollo;
  2. límite inferior de Wilson 95 % del acierto > umbral `p*` (binaria) o IC 95 % del EV > 0 (contado);
  3. p-valor ajustado por Holm < 0,05 sobre **todas** las configuraciones probadas;
  4. EV positivo en ≥ 60 % de los trimestres y ningún trimestre aporta > 50 % del beneficio total;
  5. EV mayor que el de la mejor referencia.
- **Criterios de descarte:** incumplir cualquiera de los anteriores; o, en el periodo bloqueado,
  EV ≤ 0 o acierto ≤ `p*`; o, en observación en vivo, límite superior de Wilson del acierto
  acumulado < `p*` tras ≥ 50 señales → **pausa automática**.
- **Si ninguna configuración supera los criterios:** el sistema opera en modo **«SIN SEÑAL»** y solo
  ofrece investigación y monitoreo.

---

## 9. Datos necesarios, limitaciones y costos aproximados

| Necesidad | Solución | Costo | Limitación |
|---|---|---|---|
| Histórico M1 bid/ask FX y oro | Dukascopy datafeed | 0 | Es el precio de Dukascopy (ECN), no el del intermediario donde se operaría. |
| Histórico M1 cripto con volumen | Binance public data | 0 | Solo un exchange. |
| Precio en tiempo real (FX) | Deriv API (WebSocket, app_id gratuito), OANDA v20 (cuenta demo), MT5 (Windows) o IB | 0 con cuenta demo | Requiere cuenta y credenciales **que no tengo**. Disponibilidad para residentes en Colombia a confirmar por el usuario. |
| Precio en tiempo real (cripto) | Binance REST/WebSocket público | 0 | — |
| Calendario económico | CSV importable (ForexFactory exportado manualmente, o API de pago) | 0 – pago | Sin API oficial gratuita confiable. |
| Cómputo | PC personal o GitHub Actions (repos públicos) | 0 | Estudios de 1 minuto con varios años requieren minutos a horas. |

---

## 10. Fuentes consultadas

- Andersen, Bollerslev, Diebold y Vega (2003), *Micro Effects of Macro Announcements*, AER — [AEA](https://www.aeaweb.org/articles?id=10.1257%2F000282803321455151), [PDF](https://public.econ.duke.edu/~boller/Published_Papers/aer_03.pdf)
- Chaboud, Chernenko y Wright (2008), *Trading Activity and Macroeconomic Announcements in High-Frequency Exchange Rate Data*, JEEA — [OUP](https://academic.oup.com/jeea/article-abstract/6/2-3/589/2295924), [Fed IFDP 903](https://www.federalreserve.gov/pubs/ifdp/2007/903/ifdp903.pdf)
- Neely, Weller y Ulrich, *The Adaptive Markets Hypothesis: Evidence from the Foreign Exchange Market*, JFQA — [Cambridge](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/abs/adaptive-markets-hypothesis-evidence-from-the-foreign-exchange-market/9D336CDCA83233819EB5CDD0F4BC0DAA), [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1403345)
- Bailey y López de Prado, *The Deflated Sharpe Ratio* — [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551), [PDF](https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf)
- *Predictive modeling of foreign exchange trading signals using machine learning techniques* (2025) — [ScienceDirect](https://sciencedirect.com/science/article/pii/S095741742501351X)
- *Predicting Foreign Exchange EUR/USD Direction Using Machine Learning* (MLMI 2024) — [ACM](https://dl.acm.org/doi/10.1145/3696271.3696272)
- *From orders to prices: a stochastic description of the limit order book to forecast intraday returns* — [arXiv 2004.11953](https://arxiv.org/pdf/2004.11953) (ejemplo de «80 %» que predice el **siguiente cambio** del precio en el libro de órdenes, no la dirección a plazo fijo ni el beneficio neto)
- ESMA, prohibición de opciones binarias para minoristas (2018) — [ESMA](https://www.esma.europa.eu/press-news/esma-news/esma-agrees-prohibit-binary-options-and-restrict-cfds-protect-retail-investors)
- Superintendencia Financiera de Colombia — [publicación sobre trading/forex del exterior](https://www.facebook.com/superintendencia.financiera/posts/las-actividades-de-trading-forex-o-mercado-de-valores-del-exterior-no-pueden-pro/1513155767510374/), [¿De qué se trata el mercado forex?](https://www.superfinanciera.gov.co/publicaciones/10115325/de-que-se-trata-el-mercado-forex/), [advertencias por ejercicio ilegal](https://www.superfinanciera.gov.co/publicaciones/10107761/sala-de-prensaadvertencias-y-medidas-administrativas-por-ejercicio-ilegal-de-actividad-financiera-no-se-deje-enganar-10107761/)
- Ámbito Jurídico, *Ofrecimiento de Forex por personas no autorizadas se considera ilegal* — [enlace](https://www.ambitojuridico.com/noticias/mercantil/financiero-cambiario-y-seguros/ofrecimiento-de-forex-por-personas-no-0)
- Dukascopy — [feed de precios](https://www.dukascopy.com/wiki/en/faq/feed/), [exportación histórica](https://www.dukascopy.com/swiss/english/marketwatch/historical/)
- Deriv — [documentación de la API](https://developers.deriv.com/docs/), [índices sintéticos (RNG)](https://deriv.com/markets/derived-indices/synthetic-indices)
- IQ Option API no oficial — [GitHub](https://github.com/iqoptionapi/iqoptionapi)
- Interactive Brokers API — [IBKR](https://www.interactivebrokers.com/en/trading/ib-api.php); OANDA v20 — [developer.oanda.com](https://developer.oanda.com/rest-live-v20/introduction/); MetaTrader 5 Python — [MQL5](https://www.mql5.com/en/docs/python_metatrader5)

---

## Enmienda 1 — cambio de fuente para divisas y oro (2026-09-30, ANTES de ver resultados de divisas)

**Motivo verificable.** Desde los servidores de GitHub Actions, el datafeed de Dukascopy respondió
13–17 s por archivo y luego HTTP 503 y 429 (limitación de tasa explícita) — ejecuciones
`36666769740` y `36667788455` del workflow, registradas en `docs/04_registro_de_errores.md`. Descargar
los ~15 000 archivos diarios necesarios así es inviable. HistData respondió con normalidad.

**Cambio.** Para EUR/USD, GBP/USD, USD/JPY, AUD/USD y XAU/USD el estudio ejecutado en GitHub usa
**HistData.com, velas M1 de precio BID** (zona EST fija, convertida a UTC). BTC/USDT sigue con Binance.
Todo lo demás del protocolo (hipótesis, particiones, modelos, políticas, criterios) queda **igual**.

**Consecuencias declaradas:**
1. La dirección se mide con el precio **BID**, no con el precio medio. Con spread aproximadamente
   constante dentro de un minuto la diferencia es pequeña, pero no nula.
2. El spread **no se observa**: para el contrato de contado se usa un spread **supuesto optimista**
   tipo cuenta ECN (EUR/USD 0,2 pips; GBP/USD 0,5; USD/JPY 0,3; AUD/USD 0,4; oro 0,25 USD) más la
   comisión pre-registrada. Si el contado no es rentable ni con costos optimistas, la conclusión es más
   robusta; si lo fuera, habría que confirmarlo con spreads observados. El informe añade una tabla de
   sensibilidad del umbral a costos de 0,5–10 pb que no depende del supuesto.
3. Las variables de spread (`spread_vol`, `spread_rel`) quedan constantes y no aportan información.
4. HistData omite los minutos sin ticks; se reconstruyen como velas planas al último cierre conocido
   (sin información futura) si el hueco dura < 30 min; huecos más largos = mercado cerrado.
5. El contrato binario no depende del spread, por lo que la hipótesis principal (H1) no se ve afectada
   por el supuesto de costos.

El código conserva el descargador de Dukascopy (bid/ask) para ejecutar el mismo estudio desde un PC
personal, donde la limitación de tasa probablemente no aplique (`tbot data download --source dukascopy`).

## Aclaración 1 — criterio del periodo bloqueado (2026-09-30, después de desarrollo y ANTES del periodo bloqueado)

El protocolo contenía dos redacciones: la de descarte (sección 8: «EV ≤ 0 o acierto ≤ p*») y la de
H1 («límite inferior de Wilson > p*, IC del EV > 0 y Holm < 0,05, en validación y en el periodo
bloqueado»). Se adopta la **más exigente** para otorgar `VALIDADO_HOLDOUT`: límite inferior de Wilson
95 % del acierto > umbral, límite inferior del IC 95 % del EV > 0 y p-valor de Holm < 0,05 sobre la
familia de candidatas congeladas. El criterio mínimo se reporta solo como información. Además se
informa si el EV del periodo bloqueado cae por debajo del IC de desarrollo (deterioro). Implementado en
`research/report.py::holdout_verdict` y probado antes de ejecutar el periodo bloqueado.

Observación registrada antes del periodo bloqueado: en desarrollo, las candidatas de BTC/USDT a 1 y
5 minutos **pierden la ventaja con 60 s de retraso** en la entrada (sensibilidad `B_lat60`), por lo que
serían inoperables con latencia humana aunque superen el periodo bloqueado.

## Aclaración 2 — observación en vivo sin dinero (2026-10-03, ANTES de iniciarla)

La sección 8 solo fijaba la regla de **pausa** en vivo. Los criterios para **aprobar** la observación
(≥ 200 alertas, límite inferior > p*, EV > 0) estaban en el código, pero podían relajarse por línea de
comandos. Además, consultar el veredicto cada día y parar en el primer «aprobado» infla los falsos
positivos: en una simulación sin ventaja real (20 000 repeticiones, 28 días, 40–160 alertas/día) se
aprueba por azar el 10,5–12,5 % de las veces, frente a 2,9 % con una muestra fija de 200. Se fijan aquí, **antes de ver
ningún resultado en vivo del modelo real**. La única ejecución contra Binance hasta hoy usó un modelo
sintético con alertas forzadas, para probar la conexión; no aporta información sobre la ventaja.

1. **Objeto:** BTC/USDT, horizonte 1 min, modelo `gbm` entrenado con
   `tbot train --symbol BTCUSDT --horizon 1 --model gbm` con los 12 meses completos disponibles
   (2025-09-01 a 2026-08-31; el archivo de septiembre de Binance aún no estaba publicado). Se observa
   **un único entrenamiento**, registrado antes de empezar en `config/observacion_en_vivo.json`:
   `BTCUSDT-h1-gbm-2026-08-31-e436ef`. `tbot live` se niega a observar otro y `tbot live-verdict` solo
   cuenta ese (no hay opción para elegir otro después).
2. **Regla de decisión = la política validada** en el periodo bloqueado: alerta si el EV estimado con
   la probabilidad calibrada es ≥ 0,02 (pago supuesto 85 %, empate reembolsado), excluyendo las
   ventanas de publicación programada (BN). El filtro adicional del motor (límite inferior del acierto
   histórico de señales parecidas > p*) **no** formaba parte de la política validada: en la observación
   no bloquea. Se anota en cada alerta (`ic_filter_ok`) para un análisis **secundario** que no decide.
   Los parámetros de la política (contrato binaria, pago 0,85, empate reembolsado, margen de EV 0,02,
   horario 0–24 h, espera 1 s, antigüedad máxima de los datos 11 s) quedan en el mismo registro y
   `tbot live` los **impone** sobre el `.env`. Cada fila del libro guarda la política con que se midió;
   las filas con otra política no cuentan. El umbral p* sale del contrato registrado, no del `.env`.
3. **Medición:** la decisión se toma 1 s después del cierre de la vela **según el reloj de Binance**
   (el desfase del PC se mide cada hora y se corrige; Binance publica la vela definitiva a ~0,3 s,
   medido el 2026-10-03). El precio de entrada es el último negociado en Binance obtenido en ese
   ciclo; el de vencimiento, el del ciclo del minuto siguiente. La duración real entre ambos precios
   debe estar en 60 ± 10 s; si no, «no evaluable». Precio igual = empate (reembolso). Si en un ciclo no
   llega la vela nueva, no se repite la decisión anterior: cada vela cuenta una sola vez.
4. **Muestra fija:** las **primeras 3 500 alertas sin empate** medidas con precio real, en orden de
   tiempo. El veredicto se juzga **una sola vez** sobre esa muestra; antes de completarla es
   «muestra insuficiente» y no puede aprobar. Consultarlo antes no cambia el resultado final. Si a
   las **8 semanas** de iniciada la observación la muestra no está completa, el resultado es «no
   concluyente» y no aprueba.

   *Corrección del mismo día, antes de iniciar la observación y sin ningún dato en vivo:* la primera
   redacción de esta aclaración fijaba 200 alertas, el valor que tenía el código. Al entrenar el
   modelo real se calculó la potencia (simulación de 4 000 repeticiones, empates 1,5 %): con 200
   alertas, una ventaja igual a la del periodo bloqueado (56,4 %) solo aprobaría el 11 % de las
   veces; con 3 500, el 80 %. La probabilidad de aprobar sin ventaja es ~2,3 % en ambos casos. Con
   ~153 alertas/día (ritmo de la política BN en el periodo bloqueado: 55 955 en 12 meses), 3 500 se
   reúnen en ~3 semanas. Conteo con el modelo registrado (solo cuántas alertas, sin mirar aciertos):
   ~240/día de media en el tramo de calibración (mediana 141; los fines de semana triplican a los días
   laborables), así que la muestra se completaría en ~2–4 semanas. Los empates observados en todos los
   minutos son ~4–5 % (la simulación supuso 1,5 %); no cambian el tamaño, porque la muestra cuenta
   alertas **sin** empate. El filtro adicional del punto 2 aprobó el 100 % de las alertas del modelo
   registrado en esos conteos, así que el análisis secundario probablemente coincidirá con el principal.
5. **Criterio de aprobación (todos):** límite inferior de Wilson 95 % del acierto > p* = 1/(1+0,85) =
   54,05 %, y EV medio > 0 en la misma muestra (empates con PnL 0).
6. **Pausa (sección 8):** si tras ≥ 50 señales el límite superior queda por debajo de p*, el monitor
   pausa. Las alertas que se habrían emitido se siguen evaluando como hipotéticas y cuentan para la
   muestra (la pausa no detiene la observación ni la convierte en un resultado mejor).
7. **Se reporta siempre:** alertas no evaluables por motivo, duración real y retraso medidos, desfase
   del reloj, desglose por hora de Bogotá y el resultado secundario con el filtro adicional.
8. **Consecuencia:** si aprueba → estado `VALIDADO` (procedimiento BTC/USDT h1 gbm, política BN) y
   solo entonces podría considerarse la Fase 2, con autorización expresa del usuario. Si no aprueba →
   BTC/USDT queda en «SIN SEÑAL». Expectativa declarada de antemano: la latencia real probablemente
   borra la ventaja.
9. **Fuera de la observación:** las pruebas manuales que el usuario haga en cuentas demo de cualquier
   plataforma no cuentan para este veredicto, porque usan otro feed de precios y otra latencia.

Implementado en `config/observacion_en_vivo.json` (registro), `signals/monitor.py::fixed_sample`,
`cli.py::cmd_live_verdict` (sin opciones para cambiar entrenamiento, muestra ni umbral; informa lo del
punto 7), `live/runner.py::run_live` (impone el registro) y `signals/registry.py::validation_status_for`
(solo valida el veredicto del entrenamiento y la política registrados, con la muestra fija de 3 500 y
el umbral p* del contrato registrado). Pruebas en `tests/test_alerts_system.py`.

## Enmienda 2 — la observación en vivo se sustituye por datos de 1 segundo (2026-10-03, ANTES de descargarlos)

**Motivo:** el usuario no puede dejar el portátil encendido semanas. La observación en vivo de la
Aclaración 2 se detuvo el 2026-10-03 a las 21:01 UTC por su decisión. Sus 103 alertas evaluadas se
conservan en `runtime/live`, **no se han inspeccionado** y no deciden nada (se informarán aparte).
Binance publica gratis las velas de **1 segundo** de BTC/USDT (archivos diarios). Con ellas se mide
exactamente lo mismo que en vivo, con datos que el modelo nunca vio, sin tener un equipo encendido.

**Datos de evaluación:** velas de contado de BTC/USDT de 1 minuto (para las variables) y de 1 segundo
(para los precios) **desde el 2026-09-01 00:00 UTC**. El entrenamiento del modelo registrado terminó el
2026-08-31 23:58 y ninguna evaluación usó esos datos. Lo único que se vio de ese periodo: conteos de
alertas (sin aciertos) del 2026-09-30 al 2026-10-03 hechos por un revisor, la estructura de un archivo
y las 103 alertas en vivo del 2026-10-03, cuyos resultados no se miraron.

**Procedimiento (el mismo código que en vivo):** se reproduce minuto a minuto `SignalEngine` +
`AlertLoop` con el modelo `BTCUSDT-h1-gbm-2026-08-31-e436ef` y la política registrada en
`config/observacion_en_vivo.json`, sin ningún cambio.
- **Decisión:** 1 s después del cierre de cada vela, con las velas de 1 minuto ya cerradas.
- **Entrada:** el último precio negociado antes de cierre + 2 s, es decir, el cierre de la vela de 1 s que
  empieza en +1 s. En vivo se midió ~1,5 s; se usa +2 s para no favorecer al modelo.
- **Vencimiento:** el último precio negociado antes de cierre + 62 s, lo que da una duración de 60 s.
- **Velas de 1 s sin operaciones:** se toma la última anterior, hasta 5 s antes; si no hay ninguna, la
  alerta es «no evaluable».
- **Empate:** precio igual, que se reembolsa.

**Muestra y criterio (sin cambios respecto a la Aclaración 2):**
- Muestra: las primeras **3 500 alertas sin empate** desde el 2026-09-01, en orden de tiempo.
- Aprobación: límite inferior de Wilson 95 % > 54,05 % y EV medio > 0.
- Plazo: si con los datos hasta el 2026-10-27 (8 semanas) no se completa, el resultado es «no
  concluyente».
- Sensibilidad informativa, que no decide: entrada a +1, +3, +5, +10 y +30 s, y pago del 80 %.

**Consecuencia:** si aprueba, el procedimiento pasa a `VALIDADO` **solo para una eventual
automatización**, que el usuario hoy no quiere y que exigiría su autorización expresa. Si no aprueba,
BTC/USDT a 1 minuto queda en «SIN SEÑAL».

**Ejecución:** la primera reproducción en el portátil se interrumpió el 2026-10-03 a las 21:44 UTC
(consola cerrada, con el equipo en batería), en el minuto simulado 2026-09-12 08:38. Sus resultados **no se
inspeccionaron** y no cuentan. La ejecución oficial se hace en GitHub Actions
(`.github/workflows/replay.yml`) con el mismo código y el modelo registrado copiado en
`config/modelos/BTCUSDT_h1_gbm.pkl`. Su SHA-256 queda en el registro y la reproducción lo verifica.

**Resultado (GitHub Actions, run 37178839251, commit 66bd077) — PENDIENTE DE VERIFICACIÓN ADVERSARIA:**
muestra fija de 3 500 alertas sin empate (1–~16 de septiembre de 2026), acierto **57,63 %** (límite inferior
95 % 55,98 % > 54,05 %), EV **+0,060**, entrada a +2,0 s y duración de 60,0 s en todas, sin alertas no
evaluables. Según el criterio registrado, **aprueba**. Sensibilidad informativa: +1 a +3 s → 56,8–57,6 %;
+5 a +10 s → 56,4–56,5 % (límite inferior ≈ 54,7 %); +30 s → 55,4 % (límite inferior 53,8 %, no
supera). Ese EV supone empate reembolsado; con empate = pérdida sería negativo (empates 8,9 %). Las 103
alertas en vivo del 2026-10-03 (informativas): 81 sin empate, 61,7 % [50,8–71,6 %].
**Verificación adversaria (2026-10-04, independiente del código de la reproducción; script fuera del
repositorio sobre el libro del artefacto del run 37178839251):**
- **Fuga de información: no hay.** La probabilidad recalculada con la serie completa de septiembre (incluido
  el futuro) en la vela que cierra en el instante de decisión coincide con la del libro (diferencia máxima
  1e-15); con la vela siguiente no coincide (diferencia mediana 0,05). Placebo con dirección aleatoria sobre
  las mismas alertas: 50,32 %.
- **Precios y resultados: correctos.** Entrada y vencimiento recalculados desde las velas de 1 s coinciden
  con el libro en el 100 % de las 6 229 alertas; muestra fija 57,63 %, EV +0,060, igual que el veredicto.
- **Pero la ventaja es menor y menos estable que el titular:**
  | Tramo (entrada +2 s, pago 85 %, empate reembolsado) | n sin empate | Acierto [IC95] | EV |
  |---|---|---|---|
  | Muestra fija (1–~16 sep, la que decide) | 3 500 | 57,63 % [55,98–59,26] | +0,060 |
  | Después de la muestra (~16 sep – 2 oct, control) | 2 219 | 54,12 % [52,04–56,19] | +0,001 |
  | Todo el periodo | 5 719 | 56,27 % [54,98–57,55] | +0,038 |
  | Fin de semana / laborable (todo el periodo) | 2 885 / 2 834 | 58,37 % / 54,13 % | +0,069 / +0,001 |
  Intervalo bootstrap por días (32 días): 54,32–57,81 %. 12 de 32 días por debajo de 54,05 %. Un tercio
  de las alertas son de minutos consecutivos. Entrada a +0/+1/+5/+10/+30/+60 s (todo el periodo):
  54,6/55,7/55,5/55,2/53,8/52,4 %.
- **Conclusión:** el resultado registrado es **auténtico** (no es un error) y el criterio se cumple, pero la
  estimación honesta para el futuro es **~55–56 % con entrada inmediata, cerca del punto de equilibrio
  entre semana y en la segunda mitad de septiembre**. El desglose por fin de semana es *post hoc*: no se
  usa como regla sin confirmarlo en datos nuevos (Estudio 5). No se recomienda operar con dinero real.

**Limitaciones declaradas:**
- Supone que el bucle habría funcionado todos los minutos, sin cortes.
- Mide con el precio de Binance, no con el del intermediario.
- La latencia real de un sistema automático (+2 s) es imposible a mano.

## Estudio 2 — señales manuales con 1 minuto de anticipación (pre-registro, 2026-10-03)

**Motivo (decisión del usuario, 2026-10-03):** no automatizar. El usuario operará a mano en cualquier
intermediario y necesita, para cada señal, la hora de apertura con su zona horaria, el instrumento, la
duración y la dirección, con **al menos 1 minuto de anticipación**. Prioriza acertar y ganar; el
instrumento y la duración pueden ser los que resulten más predecibles.

**Equivalencia con el estudio.** La señal se calcula al cierre de la vela de decisión (minuto `t`) y la
entrada ocurre en la apertura de la vela `t+2`, es decir, 60 s después. Es exactamente la política
`B_lat60` ya calculada en la Fase 1B: EV estimado ≥ 0,02, binaria con pago 85 % y empate reembolsado,
y etiquetas con retraso de entrada 2. En la Fase 1B era una política de **sensibilidad**, no elegible
como candidata, así que estas hipótesis son **nuevas**.

**Regla de selección (mecánica, solo con desarrollo, `results/dev/all_evaluations.csv`):** entre las
48 configuraciones binarias `B_lat60` (6 instrumentos × 4 horizontes × 2 modelos), son hipótesis las
que cumplen los 5 criterios de la sección 8, con Holm calculado **dentro de esas 48**. Resultado
(calculado antes de este registro):

| Hipótesis | Instrumento | Duración | Modelo | Desarrollo: operaciones, acierto, límite inferior 95 %, EV | Holm (48) |
|---|---|---|---|---|---|
| M1 | BTC/USDT | 15 min | logit | 30 856; 55,37 %; 54,82 %; +0,024 | 0,00008 |
| M2 | BTC/USDT | 60 min | logit | 5 914; 56,48 %; 55,21 %; +0,045 | 0,0045 |

AUD/USD a 15 y 5 min (gbm) tenían buen acierto, pero no superan Holm (p ajustado 0,15 y 0,21).
**No** se incluyen.

**Confirmación 1: periodo bloqueado (2025-09-01 a 2026-08-31).** Las filas `B_lat60` de M1 y M2 se
calcularon en la ejecución del periodo bloqueado (`results/holdout/all_evaluations.csv`), pero **no se
han leído para esta decisión**; se leen por primera vez después de este registro. Advertencia
honesta: ese periodo ya se usó una vez para otras hipótesis y en sesiones anteriores se miraron otras
de sus filas (USD/JPY 1 min y BTC 1 min con retraso). Por eso no es un periodo «virgen», aunque sí es
fuera de muestra para estas dos hipótesis, elegidas sin él. Criterio estricto (Aclaración 1), para
cada hipótesis: límite inferior de Wilson 95 % del acierto > p* = 54,05 %, límite inferior del IC 95 %
del EV > 0 y p de Holm < 0,05 entre las 2. Se informa además si el EV cae por debajo del IC de
desarrollo (deterioro).

**Consecuencias:**
1. La que no confirme queda descartada. Si ninguna confirma: «SIN SEÑAL» también para el modo manual.
2. La que confirme pasa a **señales manuales experimentales**: formato «instrumento | ABRIR a las HH:MM:00
   (hora de Colombia, UTC−5) | duración | ARRIBA/ABAJO», emitidas ~58 s antes de la apertura, solo para
   **cuenta demo** mientras no esté validada en vivo. El usuario debe configurar su intermediario en
   UTC−5 o convertir la hora.
3. **Confirmación 2 (definitiva): observación en vivo sin dinero** con precios reales de Binance (entrada
   en el precio a la hora indicada, vencimiento a la duración indicada). Antes de iniciarla se fijará
   con fecha su tamaño de muestra mediante un cálculo de potencia. Advertencia anticipada: con efectos de
   este tamaño (55–56 % frente a 54,05 %), una confirmación con 80 % de potencia requiere miles de
   operaciones (≈ 11 000 para M1 y ≈ 3 300 para M2), es decir, **más de un año** al ritmo de desarrollo
   (~23 y ~4,5 señales al día). La observación en vivo servirá sobre todo para detectar fallos graves
   (feed, horario, ejecución), no para confirmar la ventaja con rapidez.
4. Expectativa declarada: aunque confirme, el acierto esperado es **~55–56 %, no 80 %**, con una ganancia
   esperada pequeña (+0,02 a +0,045 por unidad apostada) y medida con el precio de Binance, no con el del
   intermediario donde se opere.

**Resultado de la confirmación 1 (leído después del commit `23a59da`, aplicado mecánicamente):**

| Hipótesis | Operaciones | Acierto | Límite inferior 95 % | EV [IC 95 %] | p | ¿Confirma? |
|---|---|---|---|---|---|---|
| M1 BTC/USDT 15 min | 4 187 | 54,15 % | 52,64 % | +0,002 [−0,027; +0,028] | 0,46 | **No** (y deterioro: EV bajo el IC de desarrollo) |
| M2 BTC/USDT 60 min | 0 | — | — | — | — | **No** (el modelo no generó ninguna señal en el año) |

**Conclusión:** ninguna configuración es predecible con 1 minuto de anticipación según la evidencia
disponible. El modo manual queda en **«SIN SEÑAL»**. No se emiten señales manuales del Estudio 2.

## Estudio 3 — información nueva para señales manuales (pre-registro, 2026-10-03, ANTES de calcularla)

**Pregunta:** ¿la información que el sistema nunca usó (flujo de órdenes agresor de contado y de futuros,
prima y financiación del perpetuo, y el otro activo) permite acertar la dirección a 15 minutos entrando
1 minuto después de la señal? La revisión previa (docs/02, sección 6.3) anticipa que **probablemente no**.
Expectativa declarada: «SIN SEÑAL».

**Hipótesis (familia de 2, Holm entre ellas):**
- **H3-BTC:** BTC/USDT.
- **H3-ETH:** ETH/USDT.

**Diseño común a las dos hipótesis:**
- **Duración:** 15 minutos.
- **Decisión:** al cierre de las velas que empiezan en minutos múltiplos de 15 (UTC).
- **Entrada:** apertura de la vela `t+2`, es decir, 1 minuto después de la señal. Etiquetas con retraso 2.
- **Precio de referencia:** contado de Binance.
- **Contrato:** binaria, pago 85 %, empate reembolsado; p* = 54,05 %.
- **Política:** B, es decir, EV estimado ≥ 0,02 con la probabilidad calibrada (isotónica por bins, como en
  la Fase 1B).
- **Modelo:** el `logit` del proyecto (estandarización + regresión logística, C = 1).
  - Modelo de **referencia:** solo las variables de precio actuales (`FEATURES`).
  - Modelo **de prueba:** las mismas variables más el bloque nuevo fijo, que se describe abajo.
- **Validación:** walk-forward idéntico a la sección 8.
  - Pruebas trimestrales del 2022-01-01 al 2025-08-31.
  - Entrenamiento con los 12 meses anteriores: el 20 % final para calibrar y purga entre tramos.
  - El periodo 2025-09 → 2026-08 no se usa en esta fase.

**Bloque nuevo (17 variables, fijadas ahora).** Todas se calculan con datos de minutos que terminan en el
cierre de la vela de decisión:

| Grupo | Variables | Definición |
|---|---|---|
| Flujo agresor en contado | `tib_s_5`, `tib_s_15`, `tib_s_60`, `tib_s_240` | 2·Σ compras agresoras / Σ volumen − 1 en los últimos 5, 15, 60 y 240 min (columna `taker_buy_base`) |
| Flujo agresor en el perpetuo USD-M | `tib_p_5`, `tib_p_15`, `tib_p_60`, `tib_p_240` | Lo mismo, con las velas del perpetuo |
| Diferencia de flujo | `tib_d_15`, `tib_d_60` | Perpetuo menos contado, a 15 y 60 min |
| Prima del perpetuo | `prem_c`, `prem_d15`, `prem_d60` | Cierre de la prima en la vela de decisión y su cambio en 15 y 60 min |
| Financiación | `fund` | Última tasa liquidada con `calc_time` ≤ cierre de la vela de decisión |
| Otro activo (ETH para BTC, BTC para ETH) | `x_r5`, `x_r15`, `x_r60` | Rendimientos del otro activo en 5, 15 y 60 min |
| Diferencia con el otro activo | `x_rel15`, `x_rel60` | Rendimiento propio menos el del otro, en 15 y 60 min |

*Nota del mismo día, antes de calcular nada:* el texto de arriba dice «17 variables», pero la tabla
enumera **19** por nombre (el conteo estaba mal). Se usan las 19 de la tabla, que es la lista explícita.
Además, «etiquetas con retraso 2» se aplica tanto al ajuste como a la evaluación de los dos modelos.
Registro de errores, ítem 38.

**Criterios para «pasa la fase de desarrollo»** (los 5, para cada hipótesis):
1. ≥ 300 operaciones.
2. Límite inferior de Wilson 95 % > 54,05 %.
3. p de Holm < 0,05 entre las 2 hipótesis.
4. EV > 0 en ≥ 60 % de los trimestres y ningún trimestre aporta > 50 % del beneficio.
5. **Mejora frente al modelo de referencia en las mismas decisiones.** Hacen falta las dos condiciones:
   - IC 95 % por bootstrap de bloques diarios de la diferencia de log-loss (referencia − prueba) > 0;
   - EV de la prueba ≥ EV de la referencia.

   Sustituye a «supera la mejor referencia de reglas», porque aquí la pregunta es si la información
   nueva aporta.

**Si alguna pasa:**
1. **Filtro no confirmatorio** en 2025-09 → 2026-08, periodo ya usado, declarado: se sigue solo si el
   acierto puntual es > 54,05 % y el log-loss es mejor que el de referencia.
2. **Confirmación limpia** con datos posteriores al 2026-09-01, evaluada con los archivos de Binance (sin
   equipo encendido):
   - muestra fija de 5 136 operaciones por hipótesis (potencia 80 % si el acierto real es ≥ 56 %);
   - fecha límite 2027-09-30, y si no se completa, «no concluyente»;
   - controles de inutilidad con 1 700 y 3 400 operaciones, solo para parar, nunca para aprobar antes.

**Si ninguna pasa:** se cierra con «SIN SEÑAL».

**Fuera de la familia (solo informativo):** GBM, duraciones de 5 y 60 min y efecto del cuarto de hora.
Las divisas no entran (HistData no tiene volumen agresor).

**Resultado de la fase de desarrollo (commit 86faa7c; la primera ejecución no vale, ítem 39):**

| Hipótesis | Modelo | Operaciones | Acierto [lím. inf. 95 %] | EV [IC 95 %] | Trimestres EV > 0 | Mejora de log-loss [IC 95 %] |
|---|---|---|---|---|---|---|
| H3-BTC | solo precio (referencia) | 30 837 | 55,67 % [55,12 %] | +0,030 [+0,020; +0,041] | 87 % | — |
| H3-BTC | precio + bloque nuevo | 33 855 | 55,11 % [54,58 %] | +0,020 [+0,010; +0,029] | 67 % | −0,00009 [−0,00030; +0,00011] |
| H3-ETH | solo precio (referencia) | 32 168 | 55,35 % [54,80 %] | +0,024 [+0,014; +0,034] | 87 % | — |
| H3-ETH | precio + bloque nuevo | 29 234 | 55,29 % [54,72 %] | +0,023 [+0,012; +0,033] | 79 % | −0,00020 [−0,00041; −0,00001] |

**Veredicto: ninguna hipótesis pasa.** Falla el criterio 5: la información nueva no mejora la predicción
(en ETH la empeora de forma significativa) ni la ganancia esperada. **Estudio 3: SIN SEÑAL.**

## Estudio 4 — ETH/USDT a 15 min, solo precio, 1 min de anticipación (pre-registro, 2026-10-03)

**Origen:** en la fase de desarrollo del Estudio 3, el modelo de **referencia** de ETH (solo variables de
precio) cumplió los criterios 1–4 de la sección 8 con entrada 1 minuto después de la señal. Para
ETH/USDT el periodo 2025-09-01 → 2026-08-31 **nunca se usó**: ni en la Fase 1B (que no incluía ETH) ni
en los Estudios 2–3. Es, para esta hipótesis, un periodo de confirmación limpio. Advertencia
declarada: la combinación análoga de BTC (Estudio 2, M1) bajó de 55,4 % en desarrollo a 54,15 % en ese
periodo.

**Hipótesis única H4-ETH:** ETH/USDT, 15 min, decisión al cierre de las velas de minutos múltiplos de 15
(UTC), entrada en la apertura de `t+2` (1 min después), `logit` con solo `FEATURES`, etiquetas con
retraso 2, política B (EV ≥ 0,02), binaria 85 % con empate reembolsado. Mismo código que el Estudio 3
(`research/study3.py`, modelo de referencia).

**Confirmación:** walk-forward trimestral en 2025-09-01 → 2026-08-31 (12 meses de entrenamiento
anteriores, 20 % de calibración, purga). Para confirmar debe cumplir los tres criterios estrictos
(Aclaración 1):
- límite inferior de Wilson 95 % > 54,05 %;
- límite inferior del IC 95 % del EV > 0;
- p < 0,05 (una sola hipótesis).

Se informa además el deterioro frente al desarrollo y la sensibilidad con pago del 80 %.

**Consecuencias:**
- **Si confirma:** señales manuales **experimentales, solo para cuenta demo**, con el formato «ETH/USD |
  ABRIR a las HH:MM:00 (hora de Colombia, UTC−5) | 15 minutos | ARRIBA/ABAJO». Seguimiento con datos
  posteriores al 2026-09-01, evaluados con los archivos de Binance, sin necesidad de un equipo encendido.
- **Si no confirma:** ETH también queda en «SIN SEÑAL».

**Resultado (commit 41ec483, aplicado mecánicamente):**

| Periodo | Operaciones | Acierto [lím. inf. 95 %] | EV [lím. inf. IC 95 %] |
|---|---|---|---|
| Desarrollo 2022-01 → 2025-08 | 32 168 | 55,35 % [54,80 %] | +0,024 [+0,014] |
| Confirmación 2025-09 → 2026-08 | 3 550 | **52,87 % [51,23 %]** | **−0,022 [−0,052]** |

**No confirma** (falla los tres criterios) y hay deterioro claro frente al desarrollo. **Estudio 4: SIN
SEÑAL.** Es el mismo patrón que BTC en el Estudio 2: ventajas de ~55 % hasta 2025 que desaparecen en el
último año.

## Estudio 5 — confirmación en datos nuevos, con entrada manual realista (pre-registro, 2026-10-04)

**Origen:** la Enmienda 2 aprobó y la verificación adversaria confirmó que no hay errores, pero la ventaja
cae a ~54 % en la segunda mitad de septiembre y entre semana. El desglose por fin de semana surgió
*después* de mirar los datos, así que solo vale como hipótesis nueva. El usuario operaría **a mano**: la
alerta aparece ~1,5 s después del cierre y necesita unos segundos para pulsar. Por eso se evalúa con
entrada a **+10 s**.

**Datos:** solo velas de Binance (1 min y 1 s) **desde el 2026-10-04 00:00 UTC**, que nadie ha visto (el
libro de septiembre termina el 2026-10-02 y las 103 alertas en vivo son del 2026-10-03). Se evalúan con
la misma reproducción de GitHub Actions (`tbot replay --entry-delay-s 10`), sin el portátil.

**Sin cambios:** modelo `BTCUSDT-h1-gbm-2026-08-31-e436ef` (mismo SHA-256), política registrada (EV ≥ 0,02,
todas las horas), duración 60 s, pago 85 %, empate reembolsado, código de la Enmienda 2.

**Hipótesis (corrección de Holm, α = 0,05, pruebas binomiales unilaterales frente a 54,05 %):**
- **H5a (todas las horas):** muestra fija = las primeras **3 500** alertas sin empate desde el 2026-10-04.
- **H5b (solo sábado y domingo, en UTC):** muestra fija = las primeras **2 500** alertas sin empate de fin
  de semana desde el 2026-10-04, tomadas del mismo libro.

Cada hipótesis aprueba si, además de Holm, cumple: límite inferior de Wilson 95 % > 54,05 % y EV > 0. Se
informa sin decidir: entrada a +2, +5 y +20 s, pago del 80 % y desglose por día.

**Plazo:** si al **2026-12-13** (10 semanas) no se completa una muestra, esa hipótesis queda «no
concluyente».

**Consecuencias:**
- **Si aprueba H5a:** señales manuales experimentales para **cuenta demo**, a cualquier hora, con el
  formato «BTC/USD | ENTRAR YA (antes de 10 s) | 1 minuto | ARRIBA/ABAJO | hora de Colombia».
- **Si solo aprueba H5b:** lo mismo, pero solo sábados y domingos.
- **Si no aprueba ninguna:** BTC a 1 minuto queda «SIN SEÑAL» también para uso manual.

En ningún caso se usa dinero real sin autorización expresa. Antes, una prueba en demo debe comprobar que
el precio del intermediario sigue al de Binance, que el empate se reembolsa y que el pago es ≥ 85 %.

*Nota de implementación (2026-10-24, antes de reproducir ningún dato posterior al 2026-10-03).* Código:
`tbot study5-verdict` (`live/study5.py`) y el flujo `.github/workflows/estudio5.yml`, que se ejecuta a
mano. Se precisan cinco puntos que el texto dejaba abiertos:
1. **Fin de semana:** sábado o domingo en UTC según la vela de decisión (hora de la alerta).
2. **Plazo:** cuentan las alertas de todo el 2026-12-13 (UTC), es decir, hasta el 2026-12-14 excluido.
3. **Alertas válidas:**
   - solo el modelo, el método y la política registrados;
   - una alerta por vela de decisión;
   - entrada a +10 s (si el libro tiene otra, el código se detiene).
4. **Muestra incompleta al vencer el plazo:** esa hipótesis es «no concluyente» y entra en Holm con p = 1.
5. **Una sola evaluación:** mientras falte alguna muestra y no haya vencido el plazo, el comando solo
   informa conteos (nunca aciertos) y el flujo no guarda el libro. El veredicto se calcula una vez, con las
   dos muestras completas o al vencer el plazo.

La sensibilidad informativa usa entradas a +2, +5, +10 y +20 s y pagos del 85 % y 80 %. Además, la
reproducción descarga las velas de 1 min desde 3 días antes del inicio, para el calentamiento de las
variables (antes dependía del histórico mensual, que no cubre el 1–3 de octubre).

**Enmienda al Estudio 5 (2026-10-24, a pedido del usuario, ANTES de reproducir datos posteriores al
2026-10-03).**
- **Motivo:** la muestra de fin de semana (H5b) no se completa hasta ~2026-11-22. La de todas las horas
  (H5a) estaría completa ya.
- **Cambio:** la corrección de Holm se sustituye por **Bonferroni**. Cada hipótesis se prueba con
  α = 0,025: p unilateral < 0,025 frente a p* = 54,05 %.
- **Por qué es válido:** Bonferroni controla el error de familia igual que Holm (≤ 5 %) y es algo más
  exigente. Permite evaluar cada hipótesis **por separado**, en cuanto su muestra fija esté completa o
  vence el plazo, sin esperar a la otra.
- **Sin cambios:** muestras (3 500 y 2 500), límite inferior de Wilson 95 % > p*, EV > 0, plazo y
  consecuencias.
- **Consecuencias:**
  - si H5a aprueba, las señales experimentales en demo valen para todas las horas (H5b se evalúa
    igual cuando se complete y se informa);
  - si H5a no aprueba, se espera a H5b (solo fines de semana);
  - si ninguna aprueba, SIN SEÑAL.
- **Una sola evaluación:** cada hipótesis se evalúa una vez. Mientras la muestra de una hipótesis esté
  incompleta, el comando solo informa su conteo.

**Resultado de H5a (run 40160162254 de GitHub Actions, datos 2026-10-04 → 2026-10-24, aplicado
mecánicamente; `results/estudio5/verdict.json`):**

| | Valor |
|---|---|
| Muestra fija | 3 500 alertas sin empate (2026-10-04 → 2026-10-19), más 481 empates |
| Aciertos | 1 964 = **56,11 %** [IC 95 %: 54,46 %; 57,75 %] |
| Umbral p* | 54,05 % (pago 85 %, empate reembolsado) |
| EV por unidad apostada | **+0,034** |
| p unilateral | 0,0075 (< 0,025) |
| **Veredicto** | **H5a APRUEBA** |

**Sensibilidad (informativa, no decide):**

| Entrada tras el cierre | +2 s | +5 s | +10 s | +20 s |
|---|---|---|---|---|
| Acierto | 58,1 % | 57,0 % | 56,1 % | 55,4 % |
| EV con pago 85 % | +0,066 | +0,049 | +0,034 | +0,023 |
| EV con pago 80 % | +0,040 | +0,023 | +0,009 | −0,002 |

**Desglose descriptivo (no es una prueba; el de fin de semana es la hipótesis H5b, aún incompleta):**
- **entre semana:** 813/1 529 = **53,2 %** [50,7 %; 55,7 %], por debajo del umbral;
- **sábado y domingo UTC:** 1 151/1 971 = **58,4 %** [56,2 %; 60,6 %].

La ventaja de la muestra se concentra en el fin de semana, como en la verificación adversaria de la
Enmienda 2.

**Control interno:** la sensibilidad a +10 s, calculada por otro camino de código (directamente sobre
las velas de 1 s), reproduce exactamente el resultado del bucle: 1 964 aciertos y 481 empates.

**Consecuencia pre-registrada:** señales manuales experimentales **solo en cuenta demo**, a cualquier
hora. Antes, la prueba en demo debe comprobar que el precio del intermediario sigue al de Binance, que
el empate se reembolsa y que el pago es ≥ 85 % (con 80 % el EV a +10 s es casi nulo). H5b
(2 286 de 2 500) se evalúa en cuanto se complete. Nunca dinero real sin autorización expresa.

**Resultado de H5b (run 43763624113 de GitHub Actions, 2026-11-15, datos 2026-10-04 → 2026-10-25, aplicado
mecánicamente; `results/estudio5/verdict.json`, estado «final»):**

| | Valor |
|---|---|
| Muestra fija | 2 500 alertas sin empate de sábado y domingo UTC (7 días de fin de semana, 2026-10-04 → 2026-10-25), más 478 empates |
| Aciertos | 1 454 = **58,16 %** [IC 95 %: 56,22 %; 60,08 %] |
| Umbral p* | 54,05 % (pago 85 %, empate reembolsado) |
| EV por unidad apostada | **+0,064** |
| p unilateral | 0,00002 (< 0,025) |
| **Veredicto** | **H5b APRUEBA** |

- Sábado 57,7 % (721/1 250); domingo 58,6 % (733/1 250).
- La reproducción repitió H5a exactamente (1 964 de 3 500).
- Como estaba pre-registrado («del mismo libro»), H5a y H5b comparten las alertas de fin de semana del 4 al 19 de
  octubre: no son pruebas independientes.

**Sensibilidad (informativa, no decide):**

| Entrada tras el cierre | +2 s | +5 s | +10 s | +20 s |
|---|---|---|---|---|
| Acierto | 59,3 % | 58,8 % | 58,2 % | 57,6 % |
| EV con pago 85 % | +0,083 | +0,075 | +0,064 | +0,055 |
| EV con pago 80 % | +0,058 | +0,050 | +0,039 | +0,031 |

**Consecuencia:**
- H5a ya había aprobado (señales experimentales en demo a cualquier hora). H5b confirma, con datos que nadie había
  visto, que el fin de semana es más fuerte: 58,2 % frente a 56,1 % en todas las horas.
- Es independiente del Estudio 70, cuyos datos empiezan el 2026-10-26.
- Recordatorio de los Estudios 37 y 38: esta ventaja es del último precio de Binance y no vale para plataformas que
  liquidan con otro precio.
- Nunca dinero real sin autorización expresa y específica.

## Estudio 6 — zonas de precio (pre-registro, 2026-10-24, ANTES de calcular ninguna variable de zona)

**Origen:** análisis del PDF «El secreto del trading profesional» (docs/05). La única idea del PDF con
respaldo académico que el proyecto no ha probado son las **zonas**:
- números redondos, máximo y mínimo del día anterior y extremos recientes;
- Osler (2000): rebote en niveles publicados del 60,8 % frente al 56,2 % en niveles arbitrarios;
- Osler (2003): toma de ganancias en números redondos y stop-loss justo después.

El modelo actual no sabe dónde están esos niveles. Nadie ha calculado estas variables sobre datos reales.

**Expectativa declarada:** «SIN SEÑAL». Si existe efecto, lo plausible es 52–55 %.

**Pregunta:** ¿saber dónde están las zonas mejora la predicción de la dirección a 15 minutos, entrando
1 minuto después de la señal?

**Hipótesis (familia de 2, Holm entre ellas):**
- **H6-BTC:** BTC/USDT, contado de Binance (`research/study3.py`: `spot_bars` sobre `data/raw/estudio3`);
  número redondo = múltiplo de **1 000 USD**.
- **H6-EUR:** EUR/USD, HistData M1 BID, la fuente de la Fase 1B (Enmienda 1); número redondo = múltiplo
  de **0,0100**. Es el mercado de los estudios de Osler.

**Diseño común (el del Estudio 3, para que la comparación sea limpia):**
- **Duración:** 15 minutos.
- **Decisión:** al cierre de las velas que empiezan en minutos múltiplos de 15 (UTC).
- **Entrada:** apertura de `t+2`, con etiquetas con retraso 2 en el ajuste y en la evaluación.
- **Contrato:** binaria, pago 85 %, empate reembolsado; p* = 54,05 %.
- **Política:** B (EV estimado ≥ 0,02 con la probabilidad calibrada).
- **Ejecución simulada:** la del Estudio 3 (`simulate` con los parámetros de `config/research.toml`).
- **Modelo:** `logit` del proyecto.
  - **Referencia:** solo `FEATURES`.
  - **Prueba:** `FEATURES` más el bloque de zonas.
  - Las dos usan las **mismas decisiones**: filas donde existen todas las variables de los dos.
- **Desarrollo:** walk-forward de la sección 8.
  - Pruebas trimestrales del 2022-01-01 al 2025-08-31.
  - Entrenamiento con los 12 meses anteriores: el 20 % final para calibrar y purga entre tramos.

**Bloque de zonas (10 variables, fijadas ahora).** Fila t usa solo velas hasta el cierre de t.

Notación:
- `c`, `h`, `l`: cierre, máximo y mínimo de cada vela de 1 minuto;
- `σ` = `vol60 · √15`, donde `vol60` es la desviación de los rendimientos logarítmicos de 1 minuto en
  60 velas, igual que en `compute_features` (sin `σ` > 0 no hay decisión);
- `paso` = 1 000 (BTC) o 0,0100 (EUR/USD);
- `R` = `round(c / paso) · paso`, el número redondo más cercano;
- «distancia a X» = `(ln c − ln X) / σ`.

| Variable | Definición |
|---|---|
| `z_rn` | Distancia a `R` |
| `z_rn_x15` | `signo(floor(c_t / paso) − floor(c_{t−15} / paso))`: +1 si en 15 min cruzó un número redondo hacia arriba, −1 hacia abajo, 0 si no |
| `z_rn_n` | Minutos desde la última vela de 1 min cuyo intervalo [`l`, `h`] contiene un múltiplo de `paso` (0 si es la vela t; tope 240) |
| `z_pdh`, `z_pdl` | Distancia al máximo `h` y al mínimo `l` del día UTC anterior completo (NaN si ese día tiene < 720 velas) |
| `z_hi240`, `z_lo240` | Distancia a `H` = máx. de `h` y a `L` = mín. de `l` en las velas t−239 … t−15 |
| `z_t_hi`, `z_t_lo` | Número de velas en t−239 … t−15 con `(ln H − ln h) ≤ 0,25·σ` (resp. `(ln l − ln L) ≤ 0,25·σ`): «toques» del extremo |
| `z_rej15` | `(c − mín l) / (máx h − mín l)` en las velas t−14 … t (0,5 si el rango es 0) |

**Criterios para «pasa la fase de desarrollo»** (los 5 del Estudio 3, para cada hipótesis):
1. ≥ 300 operaciones.
2. Límite inferior de Wilson 95 % > 54,05 %.
3. p de Holm < 0,05 entre las 2 hipótesis.
4. EV > 0 en ≥ 60 % de los trimestres y ningún trimestre aporta > 50 % del beneficio.
5. **Mejora frente a la referencia en las mismas decisiones:**
   - IC 95 % por bootstrap de bloques diarios de la diferencia de log-loss (referencia − prueba) > 0,
     medida en todas las decisiones sin empate;
   - EV de la prueba ≥ EV de la referencia.

**Control obligatorio (ítem 39):** si los dos modelos predicen igual, la ejecución se aborta y no vale.

**Si alguna pasa:**
1. **Filtro no confirmatorio** en 2025-09 → 2026-08, periodo ya usado y así declarado: se sigue solo si el
   acierto puntual es > 54,05 % y el log-loss mejora frente a la referencia.
2. **Confirmación limpia** con datos desde el **2026-09-01**:
   - mismo walk-forward trimestral, continuado (12 meses de entrenamiento anteriores a cada trimestre);
   - evaluada en GitHub Actions, sin el portátil;
   - muestra fija = las primeras **5 136 operaciones sin empate** por hipótesis (potencia 80 % si el
     acierto real es ≥ 56 %);
   - aprueba si cumple, con Holm entre las hipótesis que lleguen: Wilson 95 % > 54,05 %, límite
     inferior del IC 95 % del EV > 0 y p de Holm < 0,05;
   - **inutilidad**, solo para parar y nunca para aprobar antes: con 1 700 y con 3 400 operaciones, si el
     límite **superior** de Wilson 95 % es < 54,05 %, esa hipótesis termina en «SIN SEÑAL»;
   - plazo **2027-09-30**: si no se completa la muestra, «no concluyente».

**Si ninguna pasa:** se cierra con «SIN SEÑAL».

**Consecuencias:**
- **Si confirma:** señales manuales experimentales **solo en cuenta demo**, con el formato «instrumento |
  ABRIR a las HH:MM (hora de Colombia, UTC−5) | 15 minutos | ARRIBA/ABAJO».
- **Si no confirma:** SIN SEÑAL.
- Nunca dinero real sin autorización expresa.

**Fuera de la familia (solo informativo):** GBM, duraciones de 5 y 60 min, otros pasos de número redondo
(500 USD; 0,0050), y la frecuencia de «rebote» al estilo de Osler (no cruzar el nivel en 15 min) en
números redondos frente a niveles desplazados medio paso.

*Nota de implementación (2026-10-24, antes de ejecutar).* Código: `research/study6.py` y
`tbot research study6`, con el mismo comparador que el Estudio 3 (`study3.compare`, extraído sin cambiar
resultados: el Estudio 4 se reprodujo idéntico). Detalles que el texto dejaba abiertos:
- **Mínimo de velas con precio:** 200 de las 225 para los extremos de 240 min (como `vol240`) y 12 de 15
  para `z_rej15` (como `vol15`).
- **Velas de HistData:** las rellenadas por falta de ticks (huecos < 30 min) cuentan como velas con
  precio para el umbral de 720 del día anterior.
- **Lunes de EUR/USD:** el «día anterior» es el domingo UTC, que casi nunca tiene 720 velas. Por eso
  esas decisiones quedan fuera **en los dos modelos**, como dicta la definición.
- **Tolerancia de redondeo:** 1e-9 al dividir por el paso, para que un toque exacto de 1,1000 cuente.

**Resultado de la fase de desarrollo (commit 37fdd3f, aplicado mecánicamente; `results/estudio6/dev.json`):**

| Hipótesis | Modelo | Operaciones | Acierto [lím. inf. 95 %] | EV [IC 95 %] | Trimestres EV > 0 | Mejora de log-loss [IC 95 %] |
|---|---|---|---|---|---|---|
| H6-BTC | solo precio (referencia) | 30 320 | 55,61 % [55,05 %] | +0,029 [+0,018; +0,040] | 93 % | — |
| H6-BTC | precio + zonas | 33 016 | 55,19 % [54,65 %] | +0,021 [+0,010; +0,031] | 80 % | +0,00002 [−0,00015; +0,00019] |
| H6-EUR | solo precio (referencia) | 1 411 | 53,76 % [51,14 %] | −0,005 [−0,054; +0,041] | 60 % | — |
| H6-EUR | precio + zonas | 1 380 | 51,64 % [48,99 %] | −0,044 [−0,091; +0,003] | 0 % | −0,00008 [−0,00027; +0,00010] |

**Veredicto: ninguna hipótesis pasa.**
- **BTC:** cumple los criterios 1–4 (como ya los cumplía el modelo de solo precio), pero falla el 5: las
  zonas no mejoran la predicción (el IC del log-loss incluye 0) y **bajan** la ganancia esperada.
- **EUR/USD:** falla 2–5.
- **Estudio 6: SIN SEÑAL.**

En EUR/USD, el acierto sobre todas las decisiones coincidió en los dos modelos (51,00 %). Se comprobó que
no es el fallo del ítem 39: los modelos eligen lados distintos en el 12 % de las decisiones (correlación
de probabilidades 0,85).

## Estudio 7 — herramientas de «Kronos» y del video del usuario (pre-registro, 2026-10-25, ANTES de calcularlas)

**Origen:** el usuario vio un video sobre «Kronos AI». El video describe esta estrategia:
1. cada vela se convierte en 6 dimensiones y se traduce a tokens binarios;
2. se buscan en el historial los momentos más parecidos al actual y se promedia lo que pasó después;
3. un filtro de Kalman y otros activos afinan la proyección;
4. se dibujan las próximas 12 velas y, si el retorno supera un umbral, se marca señal larga o corta.

**Qué es Kronos** (revisión del 2026-10-25, detalles en docs/05, sección 7):
- modelo de Tsinghua (arXiv 2508.02739, AAAI 2026), código MIT: `shiyu-coder/Kronos`, commit `67b630e`;
- tokeniza OHLCV + importe (6 dimensiones) con cuantización binaria esférica (2 × 10 bits);
- preentrenado con más de 12 000 millones de velas, **hasta junio de 2024**, incluidas velas de 1 min de
  perpetuos de Binance;
- en cripto, su correlación de rango con el rendimiento siguiente es ≈ 0,03–0,04. Eso equivale, como
  mucho, a ~51 % de acierto direccional. No publica acierto direccional ni pruebas en cripto.

**Pregunta:** cada una de cuatro herramientas, ¿mejora la probabilidad del modelo GBM del proyecto para
la dirección de BTC/USDT a 1 minuto? Es la configuración que aprobó H5a.

**Expectativa declarada:** «SIN SEÑAL» en las cuatro. El GBM ya usa los rendimientos recientes, de los
que dependen el análogo y el Kalman. La correlación publicada de Kronos es baja. El adelanto de ETH sobre
BTC en 1 minuto no está documentado.

**Herramientas (familia de 4; corrección de Bonferroni):**

| ID | Herramienta | Definición fija (todo causal, con velas que cierran en t) |
|---|---|---|
| T7-KRONOS | Kronos-small, sin reentrenar | `NeoQuasar/Kronos-small` + `Kronos-Tokenizer-base`, contexto de 512 velas de 1 min (OHLCV, importe = volumen × media de OHLC, como el código oficial), 1 vela predicha, T = 0,6, top-p = 0,9, 5 muestras promediadas, semilla fija por bloque. Variable: `ln(cierre predicho de t+1 / cierre reconstruido de t) / vol60`, ambos del mismo decodificado. Sin 512 velas completas, no hay decisión |
| T7-ANALOG | Momentos más parecidos | Patrón = 12 últimos rendimientos de 1 min / vol60. Biblioteca = los minutos del tramo de entrenamiento del trimestre (mismos 12 meses y purga que el GBM). Se toman los 100 vecinos más cercanos (distancia euclídea). Variable: media del signo del minuto siguiente de esos vecinos (empates = 0) |
| T7-KALMAN | Kalman de tendencia | Filtro de Kalman estacionario de nivel y pendiente (equivale a Holt) sobre el logaritmo del cierre, ganancias fijas α = 0,3, β = 0,05. Variable: pendiente / vol60 |
| T7-ETH | Otro activo | Rendimientos de ETH/USDT de 1 y 5 min (contado de Binance) / vol60 de ETH: dos variables |

**Diseño:**
- **Etiqueta:** dirección de la vela t+1 (entrada en su apertura, salida en su cierre). Es `make_labels(h = 1,
  d = 1)` de la Fase 1B, binaria al 85 %, empate reembolsado.
- **Referencia:** GBM del proyecto con `FEATURES`, en walk-forward trimestral: pruebas del 2024-10-01 al
  2025-08-31, entrenamiento con los 12 meses previos, 20 % final para calibración isotónica y purga.
  Sale una probabilidad calibrada `p` para cada minuto.
- **Conjunto de evaluación E:** 20 000 minutos sorteados al azar (semilla 20261025), uniformes en
  2024-10-01 → 2025-08-31, entre los que tienen `p`, etiqueta y todas las variables de las cuatro
  herramientas. Kronos se calcula solo en E, por su costo (~0,7 s por decisión en este PC).
  - El periodo empieza **3 meses después** del fin del preentrenamiento de Kronos, que no vio estos datos.
  - El GBM y las otras herramientas solo usan datos anteriores a cada trimestre.
- **Combinador:** regresión logística (C = 1, variables estandarizadas con el tramo de ajuste).
  - **Base:** `[logit(p)]`, que es solo recalibración.
  - **Prueba de cada herramienta:** `[logit(p), variables de la herramienta]`.
  - **Ajuste expansivo:** con las decisiones de E sin empate de los trimestres anteriores. Para probar
    2025-T1 se usa 2024-T4; para 2025-T2, 2024-T4 + 2025-T1; para 2025-07/08, todo lo anterior.
  - **Prueba:** las decisiones de E del 2025-01-01 al 2025-08-31.

**Criterios (cada herramienta pasa si cumple los dos):**
1. Límite inferior del IC **98,75 %** (Bonferroni 0,05/4) por bootstrap de bloques diarios de la mejora de
   log-loss (base − prueba), en las decisiones de prueba sin empate, > 0.
2. EV de la política B (EV estimado ≥ 0,02 con la probabilidad combinada y la tasa de empates causal de
   la Fase 1B) **≥** el de la base, en las mismas decisiones.

**Solo informativo:** acierto de cada herramienta sola (signo de su variable), acierto y EV de la base y
de cada combinación, desglose entre semana y fin de semana UTC.

**Consecuencias:**
- **Si alguna pasa:** es candidata a incorporarse al modelo. Su confirmación se pre-registra **antes** de
  mirar datos posteriores al 2026-10-26, con la entrada a +10 s del Estudio 5. No cambia nada de lo que
  ya está aprobado hasta entonces.
- **Si ninguna pasa:** las cuatro quedan en «SIN SEÑAL» y no se incorporan.
- Nada de esto autoriza dinero real.

**Resultado (commit de8de82; Kronos-small revisión `901c26c`, 20 000 predicciones calculadas en el PC del
usuario; aplicado mecánicamente; `results/estudio7/dev.json`).** Prueba: 14 444 decisiones de E en
2025-01 → 2025-08, de ellas 13 943 sin empate.

| Herramienta | Mejora de log-loss [IC 98,75 %] | Política B: operaciones / acierto / EV | EV base | Acierto de la herramienta sola |
|---|---|---|---|---|
| Solo GBM (base) | — | 1 322 / 55,76 % / +0,028 | — | — |
| T7-KRONOS | −0,000016 [−0,00015; +0,00012] | 1 375 / 56,15 % / +0,035 | +0,028 | **50,03 %** |
| T7-ANALOG | −0,000070 [−0,00026; +0,00012] | 1 338 / 55,47 % / +0,023 | +0,028 | 50,36 % |
| T7-KALMAN | −0,000002 [−0,00007; +0,00006] | 1 193 / 56,18 % / +0,035 | +0,028 | 50,43 % |
| T7-ETH | **+0,000259** [−0,00048; +0,00101] | 2 003 / 56,97 % / +0,050 | +0,028 | **51,98 %** |

**Veredicto:** ninguna pasa el criterio 1; en las cuatro, el IC de la mejora incluye 0. **Estudio 7: SIN
SEÑAL.** No se incorpora ninguna.
- **Kronos** sola acierta 50,03 %, igual que una moneda, en la dirección del minuto siguiente de BTC. No
  añade información al GBM.
- **Análogos y Kalman** no aportan: el GBM ya usa los rendimientos recientes.
- **ETH** es la única con mejora puntual positiva: más operaciones (2 003) con más acierto (57,0 %) y el
  doble de EV. Pero su intervalo es ancho e incluye 0, y esa lectura es posterior a ver los datos.
  **Queda como hipótesis nueva**, que solo puede confirmarse con datos que nadie haya visto (posteriores al
  2026-10-26) y un pre-registro propio.

## Estudio 8 — «Golden BIAS 200» reconstruido en oro (pre-registro, 2026-10-25, ANTES de calcularlo)

**Origen:** el usuario encontró en TradingView el indicador «Golden BIAS 200» v6.4. Es de solo
invitación: se paga 50 USD por Telegram y el código es cerrado. Su descripción publica estas reglas
para XAU/USD:
- tendencia: SMA 15 y SMA 200, con el precio por encima de ambas para comprar (debajo para vender);
- distancia mínima entre las medias («minDistance»);
- la vela debe mantener la dirección durante el minuto;
- entrada solo si el precio toca un retroceso («offset») desde la SMA 15;
- sesiones en hora de México: 08:00–12:00, 17:30–23:00 y 01:00–07:00;
- panel multitemporal de M5 a H4 («si todas las flechas coinciden, alta probabilidad»);
- TP y SL dibujados al entrar.

No publica parámetros ni resultados verificables. Se reconstruye con parámetros fijados **ahora**, sin
mirar datos de oro con estas reglas. El proyecto ya sabe que el oro no tuvo señal con sus modelos
(Fase 1B).

**Expectativa declarada:** «SIN SEÑAL». Las reglas de medias móviles no superaron al azar tras costos en
oro (H4 de la Fase 1B). Un TP y un SL simétricos dan un acierto cercano al 50 % menos los costos.

**Datos:** XAU/USD HistData M1 BID, la fuente de la Fase 1B (Enmienda 1). Se usan velas medias = BID +
spread supuesto / 2, con `to_canonical(fill_gaps=True)`. Costo por operación de contado: spread supuesto
0,25 + comisión 0,07 = **0,32 USD/oz** ida y vuelta, el escenario optimista del proyecto.

**Reglas reconstruidas (velas de 1 min; todo con información hasta el cierre de t):**
- SMA15 y SMA200 de los cierres; ATR14 = media de 14 rangos verdaderos.
- **Compra** si se cumplen todas (venta: simétrico):
  1. `c_t > SMA15_t`, `c_t > SMA200_t` y `SMA15_t > SMA200_t`;
  2. `SMA15_t − SMA200_t ≥ 1,0 · ATR14_t` (distancia mínima);
  3. vela t alcista: `c_t > o_t` (dirección mantenida durante el minuto);
  4. cierre de t dentro de una sesión en hora de Ciudad de México (`America/Mexico_City`):
     [08:00, 12:00), [17:30, 23:00) o [01:00, 07:00).
- **Multitemporal (MTF)**, solo en las variantes que lo dicen: en 5, 15, 60 y 240 min, la última vela
  **cerrada** de ese marco (cortes en UTC) cierra por encima de la SMA20 de sus cierres, para comprar
  (por debajo, para vender). Las cuatro deben coincidir.
- **Una operación a la vez:** no hay señal nueva mientras haya una orden pendiente o una posición abierta.

**Ejecución de contado / CFD (hipótesis H8a y H8b):**
- **Orden límite** en `L = SMA15_t + 0,25·ATR14_t` para compras (`SMA15_t − 0,25·ATR14_t` para ventas),
  válida en las velas t+1 … t+10.
  - Se llena en la primera vela con `l ≤ L` (compra), al precio `min(L, apertura)`.
  - Si `L ≥ c_t`, se entra a mercado en la apertura de t+1.
  - Si no se llena, no hay operación.
- **Salidas:** SL a 1,5·ATR14_t y TP a 1,5·ATR14_t desde la entrada, o cierre a mercado 60 velas después
  de entrar.
  - Si SL y TP caen en la misma vela, cuenta el SL (conservador).
  - Los cierres parciales no se modelan.
- **Resultado:** `(salida − entrada) · lado − 0,32` USD/oz. También se informa en múltiplos del riesgo (R).

**Versión binaria (H8c y H8d):**
- Misma señal; dirección = lado.
- **Entrada:** apertura de t+2, es decir, 1 min después, como operación manual.
- **Vencimiento:** 5 min (`make_labels(h = 5, d = 2)`).
- Pago 85 %, empate reembolsado.
- Sin solapamiento: tras una señal, no hay otra hasta que vence.

**Hipótesis (familia de 4, Bonferroni α = 0,0125 cada una):**
- **H8a:** contado, sin MTF.
- **H8b:** contado, con MTF.
- **H8c:** binaria a 5 min, sin MTF.
- **H8d:** binaria a 5 min, con MTF.

**Fase A, prueba directa sin ajuste** (las reglas no se entrenan), 2022-01-01 → 2025-08-31. Pasa si:
- **contado:**
  - ≥ 300 operaciones;
  - límite inferior del IC 98,75 % (bootstrap por días) del resultado neto medio > 0;
  - resultado > 0 en ≥ 60 % de los trimestres;
- **binaria:**
  - ≥ 300 operaciones;
  - p unilateral < 0,0125 frente a 54,05 %;
  - Wilson 95 % > 54,05 %;
  - EV > 0.

**Fase B**, solo para las que pasen A: 2025-09-01 → 2026-08-31, con los mismos criterios. Ese periodo nunca
se usó con esta estrategia; sí con los modelos de oro de la Fase 1B, y así se declara. Si pasa, la
confirmación final se hará con datos posteriores al 2026-09-01.

**Solo informativo:** «winrate» (porcentaje de TP antes que SL), que es lo que muestra la tabla del
indicador; resultado por sesión y por año; operaciones sin llenar.

**Consecuencias:**
- Si alguna pasa las dos fases, se propone su confirmación con datos nuevos.
- Si ninguna pasa, SIN SEÑAL y **no se recomienda pagar el indicador**.
- Nada de esto autoriza dinero real.

*Nota de implementación (2026-10-25, antes de ejecutar).* Código: `research/study8.py` y
`tbot research study8`. Detalles que el texto dejaba abiertos:
- **Vela de entrada:** solo se comprueba el SL. Dentro de esa vela no se sabe si el máximo llegó antes
  o después de la entrada, así que el TP se comprueba desde la vela siguiente (conservador).
- **Minutos sin datos:** se saltan. La salida por tiempo usa el último cierre conocido.
- **Orden no llenada:** bloquea nuevas señales durante sus 10 velas de vigencia.

**Resultado de la fase A (2022-01 → 2025-08, commit 952d2d9, aplicado mecánicamente;
`results/estudio8/resultado.json`):**

| Hipótesis | Operaciones | «Winrate» (TP antes que SL) / acierto | Resultado | Trimestres positivos |
|---|---|---|---|---|
| H8a contado | 30 169 (12 126 órdenes sin llenar) | 48,8 % | **−0,34 USD/oz** por operación [IC 98,75 %: −0,36; −0,32]; bruto −0,02 R | 0 % |
| H8b contado + MTF | 11 516 | 48,6 % | **−0,34 USD/oz** [−0,37; −0,31] | 0 % |
| H8c binaria 5 min | 54 743 | **49,1 %** [lím. inf. 48,7 %] | EV −0,091 | — |
| H8d binaria 5 min + MTF | 21 347 | **49,3 %** [48,6 %] | EV −0,087 | — |

**Veredicto: ninguna pasa la fase A** (no hay fase B). Las cuatro pierden en todas las sesiones y en
todos los años, de 2022 a 2025.
- **Contado:** antes de costos, las reglas no ganan nada (−0,02 R). El costo optimista de 0,32 USD/oz
  se lleva el resto.
- **Binaria:** la dirección después de la señal acierta **menos** del 50 %; el oro tiende a revertir un
  poco tras una vela a favor de la tendencia.
- La confirmación multitemporal no cambia nada.
- **Estudio 8: SIN SEÑAL. No se recomienda pagar el indicador.**

El desglose por sesión y por año se añadió después de la primera ejecución, porque el pre-registro lo
pedía y faltaba en el código. Es informativo y no cambia ningún criterio.

## Estudio 9 — regla «RSI diario y semanal + estructura 4H + entrada en 15M» de redes sociales (pre-registro, 2026-10-25, ANTES de calcularla)

**Origen:** consejo publicado en un comentario de Facebook que mostró el usuario: «si el RSI toca la línea de
sobrecompra en el gráfico 1D y W, solo dedícate a meter operaciones a la venta y viceversa, confirma la
estructura de 4H y opera en 15M».

**Expectativa declarada:** «SIN SEÑAL». La literatura sobre momentum (Moskowitz, Ooi y Pedersen, 2012)
encuentra que las subidas fuertes tienden a **continuar** durante meses, lo contrario de lo que asume la
regla. Además, los periodos con RSI extremo en diario y semanal son pocos, así que habrá pocos episodios
independientes.

**Instrumentos (familia de 4, Bonferroni α = 0,0125):**
- **H9-BTC** y **H9-ETH:** contado de Binance (`data/raw/estudio3`);
- **H9-XAU** y **H9-EUR:** HistData M1 BID (Enmienda 1).

**Reglas (todo con velas ya cerradas en el momento de decidir):**
- **RSI14 de Wilder** sobre los cierres de la última vela diaria (día UTC) y semanal (lunes a domingo,
  UTC) **completas**.
  - Sobrecompra: los dos ≥ 70 → solo ventas.
  - Sobreventa: los dos ≤ 30 → solo compras.
- **Estructura 4H** (velas de 4 h con cortes en UTC), con la última vela de 4 h cerrada (X) frente a
  la anterior (X−1):
  - **venta:** máximo de X < máximo de X−1 y cierre de X < cierre de X−1 (máximo más bajo y cierre más
    bajo);
  - **compra:** mínimo de X > mínimo de X−1 y cierre de X > cierre de X−1.
- **Ejecución en 15M:**
  - decisión al cierre de las velas de minutos múltiplos de 15 (UTC);
  - binaria a 15 min, entrada en la apertura de t+2 (1 min después, manual): `make_labels(h = 15, d = 2)`;
  - pago 85 %, empate reembolsado;
  - sin solapamiento.

**Periodo:** 2022-01-01 → 2025-08-31. Es una prueba directa: la regla no se entrena. Se necesitan 250 días
de historia previa para el RSI semanal, que se toman de 2021.

**Criterios (cada instrumento):**
1. ≥ 300 operaciones;
2. p binomial unilateral < 0,0125 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. límite inferior del IC 98,75 % del EV por bootstrap de bloques **semanales** > 0 (las operaciones de
   un mismo episodio no son independientes).

**Solo informativo:**
- número de semanas con operaciones (episodios);
- la misma regla sin la confirmación 4H;
- la regla al revés (seguir la tendencia).

**Consecuencias:**
- Si alguna pasa, se pre-registra su confirmación con datos posteriores al 2026-09-01.
- Si ninguna pasa, SIN SEÑAL.

**Resultado (commit a166394, aplicado mecánicamente; `results/estudio9/resultado.json`):**

| Instrumento | Operaciones (episodios: semanas) | Acierto [lím. inf. 95 %] | EV [IC 98,75 % semanal] |
|---|---|---|---|
| BTC/USDT | 1 224 (17) | **47,7 %** [44,9 %] | −0,117 [−0,161; −0,056] |
| ETH/USDT | 592 (9) | **45,9 %** [42,0 %] | −0,150 [−0,234; −0,072] |
| XAU/USD | 594 (15) | **48,0 %** [44,0 %] | −0,112 [−0,206; −0,022] |
| EUR/USD | 524 (11) | **49,3 %** [45,0 %] | −0,086 [−0,164; −0,021] |

**Veredicto:** ninguna pasa. Las cuatro aciertan **menos del 50 %** y pierden con un IC entero por debajo
de 0. **Estudio 9: SIN SEÑAL.**

Informativo:
- **Sin la confirmación 4H:** 47,1–49,6 %; la confirmación no ayuda.
- **Al revés (seguir la tendencia):** 50,7–54,1 %, con EV entre −0,061 y 0,000. Es coherente con el
  momentum, pero no gana y se basa en solo 9–17 semanas. Si se quisiera probar, sería una hipótesis
  nueva con datos nuevos.

## Estudio 10 — oro con correlación negativa y zonas del índice del dólar (pre-registro, 2026-10-25, ANTES de calcularlo)

**Origen:** estrategia de redes que mostró el usuario.
1. Abrir el oro y el índice del dólar (DXY), y ponerle al oro el «coeficiente de correlación» con el DXY.
2. Si la correlación está por debajo de 0 y el oro entra en una zona de demanda mientras el DXY
   **reacciona** en una zona de oferta, buscar compras de oro (al revés, ventas). Si el DXY no ha llegado
   a su zona, esperar.
3. El video afirma: «la mayoría de tus operaciones perdedoras las podrías haber evitado si hubieras
   mirado antes la correlación».

**Base real:** el oro y el dólar suelen moverse en sentido contrario, pero esa relación cambia con el tiempo
y entre regímenes (p. ej., estudio con datos de 5 min de 2017–2019, PMC8566682). Ver que se mueven al revés
en el mismo momento no implica poder anticipar el siguiente movimiento.

**Expectativa declarada:** «SIN SEÑAL». Puede que el filtro mejore algo el acierto de la regla de zonas sola,
pero difícilmente por encima de 54,05 %.

**Datos (velas de 1 min; prueba directa sin ajuste, 2022-01-01 → 2025-08-31, calentamiento desde 2021):**
- **Oro:** XAU/USD de HistData, velas medias (BID + spread supuesto / 2).
- **DXY aproximado:** el índice oficial no está en las fuentes gratuitas de velas de 1 min del proyecto.
  - Se construye con los cierres de 1 min de EUR/USD, USD/JPY y GBP/USD (HistData):
    `ln DXY* = (−0,576·ln EURUSD + 0,136·ln USDJPY − 0,119·ln GBPUSD) / 0,831`.
  - Son los pesos oficiales del ICE de esas tres monedas (83 % del índice), renormalizados. Faltan CAD,
    SEK y CHF (17 %).
  - Solo se usan los minutos con las tres monedas.
- **Velas de 15 min (cortes UTC):** OHLC del oro; para el DXY*, OHLC de sus cierres de 1 min.

**Reglas (velas de 15 min; decisión al cierre de la vela t):**
- **Correlación:** Pearson entre los **cierres** del oro y del DXY* en las 20 últimas velas, como
  `ta.correlation` de TradingView. Condición: < 0.
- **ATR14** de 15 min, para cada activo.
- **Zona de demanda del oro:** L = mínimo de los mínimos de las 96 velas anteriores (24 h, sin incluir t).
  El oro está en la zona si `mín_t ≤ L + 0,5·ATR` y `cierre_t ≥ L`. Zona de oferta: simétrica, con H =
  máximo de los máximos.
- **El DXY* respeta su zona de oferta:** con H' = máximo de sus 96 velas anteriores,
  `máx'_t ≥ H' − 0,5·ATR'`, `cierre'_t < H'` y vela bajista. Demanda: simétrica.
- **Compra de oro:** correlación < 0, oro en zona de demanda y DXY* respetando su oferta. Venta: simétrica.

**Ejecución:**
- binaria; entrada en la apertura del minuto que empieza **1 min después** del cierre de la vela de
  15 min (manual);
- vencimiento de 15 min (**H10a**) o de 60 min (**H10b**);
- pago 85 %, empate reembolsado, sin solapamiento.

**Criterios (cada hipótesis; Bonferroni α = 0,025):**
1. ≥ 300 operaciones; si hay menos, «insuficiente» y no pasa;
2. p binomial unilateral < 0,025 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. límite inferior del IC 97,5 % del EV por bootstrap de bloques semanales > 0.

**Comprobación de lo que afirma el video (pre-registrada, informativa):** con el mismo vencimiento, el
acierto de la regla completa frente a la **regla de zonas del oro sola** (comprar en demanda, vender en
oferta, sin correlación ni DXY). Se informa la diferencia con IC 95 % por bootstrap semanal y la parte de
operaciones perdedoras de la regla sola que el filtro evita.

**Consecuencias:**
- Si alguna pasa, se pre-registra su confirmación con datos posteriores, cuando haya divisas de HistData
  después de 2025-08.
- Si no, SIN SEÑAL.

*Nota de implementación (2026-10-25, antes de ver ningún acierto).* «Velas» son las de 15 min con datos en
el oro y en el DXY*, como en TradingView. La primera ejecución usó la rejilla del calendario, con fines de
semana y la pausa diaria del oro, y no produjo ninguna operación (registro de errores, ítem 40).

**Resultado (commit 24ac3c0, aplicado mecánicamente; `results/estudio10/resultado.json`):**
- En 2022–2025, la correlación de 20 velas entre el oro y el DXY* fue negativa el **79 %** del tiempo
  (media −0,40). La relación existe.

| Hipótesis | Operaciones (semanas) | Acierto [lím. inf. 95 %] | EV [IC 97,5 % semanal] |
|---|---|---|---|
| H10a, 15 min | 1 106 (180) | **48,2 %** [45,3 %] | −0,108 [−0,164; −0,053] |
| H10b, 60 min | 862 (179) | **49,9 %** [46,6 %] | −0,076 [−0,150; −0,004] |

**Veredicto:** ninguna pasa. **Estudio 10: SIN SEÑAL.**

**Lo que afirma el video («la mayoría de tus operaciones perdedoras las podrías haber evitado»):**
- **Regla de zonas del oro sola:** 7 167 operaciones a 15 min, 50,0 % de acierto (60 min: 50,2 %).
- **El filtro de correlación + DXY:**
  - evita el **89 %** de las perdedoras de la regla sola, pero también elimina el **90 %** de las
    ganadoras;
  - las operaciones que deja pasar aciertan 47,6 %; las que quita, 50,3 %;
  - diferencia: −2,7 puntos [IC 95 %: −6,1; +0,9].
- **Conclusión:** el filtro no selecciona mejores operaciones. Solo opera menos. «Evitar perdedoras» no
  sirve si se evitan las ganadoras en la misma proporción.

## Estudio 11 — «regla de la primera vela» con FVG y envolvente, 3:1 (pre-registro, 2026-10-25, ANTES de calcularla)

**Origen:** video de redes que mostró el usuario. Las capturas de comentarios que lo acompañan usan el mismo
lenguaje del «Smart Money Concept»: barridos de liquidez, CHoCH, FVG y retesteo. La regla del video:
1. a las 9:30 de Nueva York, marcar el máximo y el mínimo de la primera vela de 5 min (9:30–9:35);
2. en 1 min, esperar a que el precio **rompa** uno de esos niveles dejando un **FVG** (hueco entre las
   mechas de tres velas);
3. esperar a que el precio **vuelva al FVG** y forme una **vela envolvente**;
4. entrar con riesgo/beneficio fijo **3:1**;
5. el autor dice operar una sola vez al día.

**Evidencia previa:**
- Zarattini y Aziz (SSRN 4416622): un ORB de 5 min en QQQ (2016–2023) da alfa alto antes de spread y
  deslizamiento.
- Una réplica práctica en CFD de índices (2015–2026) reproduce el bruto, pero queda en **cero neto** tras
  costos (blog de MQL5).
- Para los FVG solo hay estudios de vendedores, sin control con placebo publicado.

**Expectativa declarada:** «SIN SEÑAL» tras costos.

**Instrumentos (familia de 3, Bonferroni α = 0,0167):**
- **H11-NQ:** Nasdaq 100 (HistData NSXUSD; spread supuesto 1,0 punto);
- **H11-SPX:** S&P 500 (SPXUSD; 0,5 punto);
- **H11-XAU:** oro (XAUUSD; 0,25 + comisión 0,07 USD/oz), el mercado de la mayoría de las capturas.

Se usan velas medias de 1 min (BID + spread / 2) y la hora de Nueva York (`America/New_York`, con su
horario de verano).

**Reglas exactas:**
- **Rango:** máximo (ORH) y mínimo (ORL) de las velas de 1 min de 9:30 a 9:34. Si falta alguna, no se
  opera ese día.
- **Ruptura con FVG alcista** en la vela k (k ≥ 9:37 y antes de las 11:00):
  - `máx[k−2] < mín[k]`, que es el hueco;
  - `cierre[k−1] > ORH`: la vela del medio rompe el nivel.
  - Zona FVG = [`máx[k−2]`, `mín[k]`]. Bajista: simétrico, con `mín[k−2] > máx[k]` y `cierre[k−1] < ORL`.
- **Retesteo y envolvente:** en una vela j > k (antes de las 11:00):
  - **alcista:**
    - `mín[j] ≤ mín[k]` (toca el FVG);
    - la vela j−1 es bajista y la j es alcista;
    - `apertura[j] ≤ cierre[j−1]` y `cierre[j] ≥ apertura[j−1]` (envuelve el cuerpo).
  - **Cancelación:** el FVG se cancela si, antes, alguna vela cierra por debajo de `máx[k−2]`.
  - Bajista: simétrico.
- **Entrada:** cierre de j.
  - **SL** = mínimo entre `mín[j]` y `máx[k−2]` (en ventas, el máximo de los simétricos).
  - **TP** = entrada + 3 × (entrada − SL).
- **Salida:**
  - TP o SL, desde la vela j+1; si los dos caen en la misma vela, cuenta el SL;
  - si no se toca ninguno, cierre a las 16:00 de Nueva York.
- **Una operación por día:** la del primer FVG que llegue a entrada, en cualquier dirección. Mientras haya
  un FVG pendiente se siguen buscando otros; vale el primero que cumpla.
- **Resultado:**
  - en R (múltiplos del riesgo inicial), neto del costo: `(salida − entrada)·lado − costo`, dividido por
    el riesgo;
  - si el riesgo es menor que el costo, el día no se opera (operación irreal).

**Periodo:**
- **Fase A:** 2022-01-01 → 2025-08-31. Es una prueba directa; la regla no se entrena.
- **Fase B:** 2025-09-01 → 2026-08-31, solo para las que pasen A.

**Criterios (cada instrumento):**
1. ≥ 200 operaciones;
2. límite inferior del IC 98,33 % (bootstrap por semanas) del R neto medio > 0;
3. R neto > 0 en ≥ 60 % de los trimestres.

**Solo informativo:**
- «winrate» (porcentaje de TP);
- días sin operación;
- el ORB simple de Zarattini y Aziz: dirección de la primera vela de 5 min, entrada a las 9:35, salida a
  las 16:00, con el mismo costo.

**Consecuencias:**
- Si alguna pasa las dos fases, se pre-registra su confirmación con datos posteriores a 2026-09.
- Si no, SIN SEÑAL.

**Resultado de la fase A (2022-01 → 2025-08, commit a3d039f, aplicado mecánicamente;
`results/estudio11/resultado.json`):**

| Instrumento | Operaciones | TP / SL | R neto medio [IC 98,33 % semanal] | Trimestres positivos |
|---|---|---|---|---|
| Nasdaq 100 | 588 | 22,8 % / 76,7 % | **−0,18 R** [−0,35; −0,03] | 27 % |
| S&P 500 | 524 | 28,1 % / 71,2 % | **−0,09 R** [−0,26; +0,11] | 47 % |
| Oro | 616 | 22,7 % / 76,6 % | **−0,34 R** [−0,50; −0,18] | 0 % |

**Veredicto:** ninguna pasa la fase A. **Estudio 11: SIN SEÑAL.**
- Con 3:1 hace falta ganar más del 25 % de las veces solo para cubrir los costos. El TP se alcanzó en
  el 23–28 % de los casos.
- En el 30–38 % de los días no hubo entrada.
- El ORB simple de Zarattini y Aziz, informativo, quedó en −0,1 a −0,7 puntos básicos netos por día,
  con 49–51 % de días positivos. Es coherente con la réplica que lo deja en cero tras costos.
- HistData no tiene NSXUSD a partir de 2026-05. No hizo falta la fase B.

## Estudio 12 — ¿el movimiento reciente de ETH ayuda a predecir el minuto siguiente de BTC? (pre-registro, 2026-10-25, ANTES de ver datos posteriores al 2026-10-25)

**Origen:** en el Estudio 7, la herramienta T7-ETH fue la única con una mejora puntual positiva frente al GBM:
- log-loss +0,00026, con un IC 98,75 % de [−0,00048; +0,00101];
- política B con 57,0 % de acierto frente a 55,8 %.

Como esa lectura se hizo **después** de ver los datos, solo puede confirmarse con datos que nadie ha visto.

**Por qué podría existir (mecanismo):**
- **Adelanto entre activos muy relacionados:** cuando llega información común, uno de los dos mercados
  reacciona segundos o minutos antes. Pasa por diferencias de liquidez, de participantes o de latencia de
  los algoritmos de arbitraje.
- **Por qué podría no existir o desaparecer:** ese arbitraje es fácil para los operadores rápidos. Si el
  adelanto fuera grande, ya lo habrían eliminado.

**Hipótesis única H12:** añadir `eth_r1` y `eth_r5` al GBM de BTC a 1 minuto mejora la predicción de la
dirección de la vela siguiente. Las dos variables son rendimientos logarítmicos de ETH/USDT a 1 y 5 min
divididos por su vol60 (la de 5 min por √5), con la definición del Estudio 7.

**Diseño:**
- **Modelos:** GBM del proyecto (`make_prob_model("gbm")`, mismos parámetros).
  - **Referencia:** `FEATURES`.
  - **Prueba:** `FEATURES` + `eth_r1` + `eth_r5`.
  - Mismas filas para los dos.
- **Entrenamiento (una vez):** contado de Binance de BTC y ETH de 1 min, del 2026-10-26 − 12 meses al
  2026-10-25 23:59 UTC. El último 20 % se usa para la calibración isotónica, con purga.
- **Evaluación:** todas las decisiones de 1 min de BTC del **2026-10-26 00:00 UTC al 2027-01-18 00:00 UTC**
  (12 semanas, ~120 000 decisiones).
  - Etiqueta: dirección de la vela siguiente (`make_labels(h = 1, d = 1)`), binaria al 85 %, empate
    reembolsado.
  - Se calcula **una sola vez**, después del 2027-01-18, con los archivos públicos de Binance. No hace
    falta el portátil encendido.

**Criterios (los dos):**
1. Límite inferior **unilateral del 95 %** (cuantil 5 % del bootstrap de bloques diarios) de la mejora de
   log-loss (referencia − prueba), en las decisiones sin empate, > 0.
2. EV de la política B (EV estimado ≥ 0,02, tasa de empates causal de la Fase 1B) de la prueba ≥ EV de la
   referencia, en las mismas decisiones.

**Potencia declarada:**
- Con la variabilidad del Estudio 7, el error estándar de la mejora en ~120 000 decisiones es ≈ 0,0001.
- Si la mejora real fuera la vista (+0,00026), se detectaría con ≈ 85 % de probabilidad.
- Si es menor, lo más probable es «no pasa».

**Solo informativo:**
- acierto y EV de los dos modelos a +10 s de entrada, medidos con velas de 1 s;
- desglose entre semana y fin de semana UTC.

**Consecuencias:**
- **Si pasa:** ETH se incorpora como candidata al modelo registrado. Su efecto en la operación manual
  (+10 s) se confirma con una reproducción pre-registrada aparte, antes de cambiar las señales.
- **Si no pasa:** no se incorpora.

**Nota de procedimiento del Estudio 12 (2026-12-18, rutina; ANTES de escribir su evaluador y sin descargar ninguna vela
posterior al 2026-10-25):** fija lo que el pre-registro no dice, sin cambiar hipótesis, criterios, α ni periodo.
1. **Datos:** contado de Binance de 1 min de BTC/USDT y ETH/USDT, archivos públicos (data.binance.vision): mensuales de
   2025-09 a 2026-12 (septiembre solo como calentamiento de las variables) y diarios del 2027-01-01 al 2027-01-18 (el 18
   hace falta para la etiqueta de las últimas decisiones). ETH se alinea a los minutos de BTC. Variables `eth_r1` y
   `eth_r5` con la MISMA fórmula del Estudio 7 (`study7.prepare`): log-rendimiento a 1 y 5 min dividido por la
   desviación de 60 rendimientos de 1 min (mínimo 50), la de 5 min además por √5.
2. **Entrenamiento (una vez, en la misma corrida):** velas t del 2025-10-26 00:00 al 2026-10-25 23:59 UTC con un único
   tramo del walk-forward del proyecto (`walkforward.Fold`): calibración = último 20 % (inicio redondeado al día, como
   `make_folds`), con purga (ajuste: etiqueta resuelta antes del inicio de la calibración; calibración: etiqueta
   resuelta a más tardar el 2026-10-26 00:00, o sea, solo precios hasta el 2026-10-25 23:59). GBM
   `fit_predict_proba("gbm", …)` con la semilla y el tope de filas de `config/research.toml` (solo se lee) y calibración
   isotónica (`Calibrator`), como el Estudio 7. «Mismas filas»: una fila entra si tiene todas las `FEATURES`, `eth_r1`,
   `eth_r5` y etiqueta sin empate; los dos modelos usan exactamente esas filas.
3. **Decisiones evaluadas:** velas t (índice = apertura; decisión al cierre) del 2026-10-26 00:00 al 2027-01-17 23:59
   UTC, con todas las variables de los dos modelos, etiqueta `make_labels(h = 1, d = 1)` (entrada a la apertura de t+1,
   salida a su cierre; medio tic) y tasa de empates causal `q̂` (la del Estudio 7: indicador de empate desplazado 2
   velas, media móvil de 1 440 con mínimo 200; continua desde el entrenamiento). Las mismas decisiones para los dos.
4. **Criterio 1:** media de (log-loss de referencia − log-loss de prueba) en las decisiones sin empate; remuestreo de
   bloques por día UTC de t (`metrics.block_bootstrap_mean`, 10 000 remuestreos, semilla 12, `level = 0,90`, cuyo límite
   inferior es el cuantil 5 %: el «unilateral del 95 %» del pre-registro). Pasa si ese límite es > 0.
5. **Criterio 2:** política B del Estudio 7 (`study7._policy`): lado = el más probable; opera si
   `contrato.ev(p_lado, q̂) ≥ 0,02` con pago 0,85 y empate reembolsado; EV = media por operación (gana +0,85, pierde −1,
   empate 0). Pasa si EV de prueba ≥ EV de referencia. Si un modelo no opera nunca, su EV no existe y el criterio no se
   cumple.
6. **Veredicto:** CONFIRMA solo si se cumplen los dos; si no, NO CONFIRMA. Resultado en `results/estudio12/confirmacion.json`.
7. **Informativo (no decide nada):** (a) acierto y EV de la política B de los dos modelos con clic a +10 s: entrada = último
   precio negociado de 1 s antes de t + 70 s, salida = el de t + 130 s (hueco ≤ 5 s, regla del Estudio 16), medio tic,
   misma `q̂`; con velas de 1 s de Binance (mensuales 2026-11 y 2026-12; diarias del 2026-10-26 al 31 y del 2027-01-01 al
   18). Si Binance no tiene algún archivo de 1 s, este punto queda «no disponible» y lo demás se evalúa igual.
   (b) Política B por tipo de día UTC (lunes a viernes; sábado y domingo). (c) Acierto de las dos con todas las
   decisiones sin empate (p ≥ 0,5 = sube) y log-loss medio de cada uno.
8. **Cuándo y códigos de salida (`tbot research study12`, por la cola):** antes del 2027-01-19 sale con error (1) sin
   descargar nada. Si `confirmacion.json` ya existe, sale (0) sin descargar ni mostrar nada. Un archivo de 1 min que
   Binance aún no publica: espera (código 3) hasta 14 días después del 2027-01-19; después, error. Un fallo de red
   también espera (3). Nunca se escribe nada con descargas a medias.
   *Precisión del mismo día (revisión independiente, antes de ver ningún dato y sin cambiar criterios):* un zip
   descargado corrupto o cortado cuenta como fallo de red (espera, 3), no como error.

## Estudio 13 — selector multimoneda: cada minuto, la moneda con mayor ganancia esperada (pre-registro, 2026-10-25, ANTES de descargar los datos de las monedas nuevas)

**Origen:** pedido del usuario: «el bot debe analizar todas las monedas y decidir cuál tiene más
probabilidad de acierto en cada momento».

**Por qué podría ayudar:**
- más candidatas significa más minutos con una oportunidad que supere el margen;
- el efecto de microestructura que el GBM detecta en BTC puede existir en otras monedas.

**Por qué podría empeorar:**
- **Maldición del ganador:** elegir el máximo de 7 estimaciones con ruido favorece las sobreestimadas.
- Las monedas menos líquidas tienen más empates y más ruido.
- No todas las plataformas ofrecen todas las monedas a 1 minuto.

La validación fuera de muestra decide.

**Universo fijo (contado de Binance, USDT):** BTC, ETH, SOL, BNB, XRP, DOGE y ADA.

**Diseño (fase de desarrollo):**
- **Por moneda:** GBM del proyecto con `FEATURES`, walk-forward trimestral de la sección 8.
  - Pruebas del 2022-01-01 al 2025-08-31.
  - Entrenamiento con los 12 meses previos: el 20 % final para la calibración isotónica, con purga.
  - Etiquetas `h = 1`, `d = 1`.
  - Tasa de empates causal por moneda, como en la Fase 1B.
- **Selector:**
  - en cada minuto se calcula el EV estimado de cada moneda (binaria al 85 %, empate reembolsado);
  - candidatas: EV ≥ 0,02 (política B);
  - se opera **solo la de mayor EV estimado**: una operación por minuto, como máximo.
- **Comparación:** BTC sola con la política B, en el mismo código y periodo.

**Criterios de la fase de desarrollo (H13, todos):**
1. ≥ 300 operaciones;
2. Wilson 95 % del acierto > 54,05 %;
3. límite inferior del IC 95 % del EV por bootstrap de bloques semanales > 0;
4. EV > 0 en ≥ 60 % de los trimestres;
5. EV por operación del selector ≥ el de BTC sola, que el selector no sea peor.

**Solo informativo:**
- reparto de las elecciones por moneda;
- resultados por moneda sola;
- operaciones por día;
- EV total por día del selector frente a BTC sola.

**Confirmación, solo si pasa la fase de desarrollo:**
- modelos por moneda entrenados con los 12 meses hasta el 2026-10-25;
- evaluados una sola vez con todos los minutos del 2026-10-26 al 2027-01-18, la misma ventana que el
  Estudio 12, con archivos públicos de Binance;
- **aprueba si:**
  - el límite inferior de Wilson 95 % > 54,05 %;
  - el cuantil 5 % del bootstrap semanal del EV es > 0;
  - el EV por operación es ≥ el de BTC sola;
- informativo: entrada a +10 s con velas de 1 s.

**Consecuencia:** solo si confirma, el bot pasa a vigilar las 7 monedas, en modo experimental y en demo.

**Resultado de la fase de desarrollo (commit c2afdae, aplicado mecánicamente; `results/estudio13/dev.json`).**
Prueba 2022-01 → 2025-08, entrada en la apertura de la vela siguiente:

| | Operaciones (por día) | Acierto [lím. inf. 95 %] | EV por operación [IC 95 % semanal] | Trimestres EV > 0 | EV total por día |
|---|---|---|---|---|---|
| **Selector** | 640 735 (478,5) | 56,72 % [56,59 %] | +0,0418 [+0,0354; +0,0475] | 87 % | **+19,99** |
| BTC sola | 219 856 (164,3) | 56,60 % [56,39 %] | **+0,0437** [+0,0360; +0,0509] | 87 % | +7,18 |
| XRP sola | 341 985 (263,5) | 57,46 % [57,28 %] | +0,0526 [+0,0435; +0,0613] | 80 % | +13,86 |
| ETH sola | 80 714 (69,7) | 55,40 % | +0,0239 | 92 % | +1,66 |
| BNB sola | 185 632 (219,4) | 54,98 % | +0,0116 | 90 % | +2,54 |
| SOL sola | 10 407 (10,3) | 55,10 % | +0,0181 | 50 % | +0,19 |
| DOGE sola | 33 248 (30,8) | 54,51 % | +0,0074 | 69 % | +0,23 |
| ADA sola | 11 534 (13,5) | 53,02 % | −0,0169 | 40 % | −0,23 |

Elecciones del selector: XRP 47 %, BTC 25 %, BNB 15 %, ETH 8 %, DOGE 3 %, ADA 1 %, SOL 1 %.

**Veredicto: no pasa.** Cumple los criterios 1–4, pero falla el 5: el EV por operación del selector
(+0,0418) es algo **menor** que el de BTC sola (+0,0437). Según el pre-registro, no hay fase de
confirmación.

**Lectura:**
- El selector multiplica por 2,8 el EV total por día porque encuentra muchas más oportunidades, sobre
  todo en XRP. Pero el criterio fijado era por operación, y no se cambia después de mirar.
- XRP sola parece la más fuerte. Es una observación posterior a ver los datos.
- Las dos ideas (juzgar el selector por EV diario y probar XRP sola) solo pueden probarse como
  **hipótesis nuevas con datos nuevos**.
- Todo esto es con entrada en la apertura de la vela siguiente; con entrada manual a +10 s será menor.

## Estudio 14 — selector multimoneda juzgado por ganancia diaria y XRP sola (pre-registro, 2026-10-25, ANTES de existir datos posteriores al 2026-10-25)

**Origen y advertencia:** las dos hipótesis nacen de **mirar** la fase de desarrollo del Estudio 13:
- el selector multiplicó por 2,8 el EV total por día, aunque su EV por operación fue algo menor que el de
  BTC sola;
- XRP sola fue la más fuerte: 57,46 %, EV +0,0526.

Por eso **solo cuentan datos nuevos**. Ninguna cifra de 2022–2025 sirve como evidencia para ellas.

**Por qué podrían ser reales:**
- la pieza que explica la ventaja de BTC (continuación de la presión del final de la vela, docs/08)
  debería existir en otras monedas;
- XRP tiene un tick grande respecto de su precio, lo que puede volver la presión de corto plazo más
  persistente.

**Por qué podrían fallar:**
- maldición del ganador: XRP pudo ser la mejor por suerte entre 7;
- las ventajas de 2022–2025 se debilitaron en el último año en otros estudios.

**Común a las dos hipótesis:**
- **Universo, modelo, etiquetas y política:** los del Estudio 13 (GBM con `FEATURES`, `h = 1`, `d = 1`, EV
  estimado ≥ 0,02, binaria al 85 %, empate reembolsado).
- **Entrenamiento (una vez):** por moneda, con los 12 meses hasta el 2026-10-25 23:59 UTC. El 20 % final se
  usa para la calibración isotónica.
- **Evaluación:** todos los minutos del **2026-10-26 00:00 UTC al 2027-01-18 00:00 UTC**, con los archivos
  públicos de Binance. Se calcula una sola vez, después del 2027-01-18. Es la misma ventana que los
  Estudios 12 y 13.
- **Corrección:** Bonferroni, α = 0,025 por hipótesis.

**Hipótesis y criterios:**
- **H14a, selector:**
  1. Wilson 95 % > 54,05 %;
  2. cuantil 2,5 % del bootstrap semanal del EV por operación > 0;
  3. EV total por día del selector ≥ el de BTC sola en el mismo periodo.
- **H14b, XRP sola:**
  1. Wilson 95 % > 54,05 %;
  2. cuantil 2,5 % del bootstrap semanal del EV por operación > 0.

**Solo informativo:**
- entrada a +10 s, con velas de 1 s de cada moneda elegida;
- reparto de las elecciones por moneda;
- entre semana frente a fin de semana.

**Consecuencias:**
- **Si H14a aprueba:** el bot pasa a vigilar las 7 monedas en demo. Como sigue siendo con entrada
  inmediata, antes se mide su efecto con entrada manual en una reproducción pre-registrada aparte.
- **Si solo H14b aprueba:** XRP se añade a BTC en demo, con la misma condición.
- **Si no aprueba ninguna:** sigue solo BTC.

**Nota de procedimiento del Estudio 14 (2026-12-21, rutina; ANTES de escribir su evaluador y sin descargar ninguna vela
posterior al 2026-10-25):** fija lo que el pre-registro no dice, sin cambiar hipótesis, criterios, α ni periodo. Lo
común con el Estudio 12 (misma ventana y mismo entrenamiento) se programa igual que su nota del 2026-12-18.
1. **Datos:** contado de Binance de 1 min de las 7 monedas del Estudio 13 (BTC, ETH, SOL, BNB, XRP, DOGE y ADA, en USDT),
   archivos públicos (data.binance.vision): mensuales de 2025-09 a 2026-12 (septiembre solo como calentamiento) y diarios
   del 2027-01-01 al 2027-01-18 (el 18 hace falta para la etiqueta de las últimas decisiones). Cada moneda con su propio
   tic (`instruments`).
2. **Entrenamiento (una vez, por moneda, en la misma corrida):** velas t del 2025-10-26 00:00 al 2026-10-25 23:59 UTC
   con un único tramo del walk-forward (`walkforward.Fold`): calibración = último 20 % (inicio redondeado al día), con
   purga (ajuste: etiqueta resuelta antes del inicio de la calibración; calibración: a más tardar el 2026-10-26 00:00).
   GBM `fit_predict_proba("gbm", …)` con `FEATURES`, la semilla y el tope de filas de `config/research.toml` (solo se
   lee) y calibración isotónica (`Calibrator`), como `study13.coin_probabilities`. Filas: todas las `FEATURES` y
   etiqueta sin empate.
3. **Decisiones:** velas t (índice = apertura; decisión al cierre) del 2026-10-26 00:00 al 2027-01-17 23:59 UTC con todas
   las `FEATURES`, etiqueta `make_labels(h = 1, d = 1)` y `q̂` causal del Estudio 13 (indicador de empate desplazado 2
   velas, media móvil de 1 440 con mínimo 200; continua desde el entrenamiento). Como en el Estudio 13, un minuto sin
   etiqueta (falta la vela siguiente) no es decisión de esa moneda; se cuenta en lo informativo.
4. **Política y selector (los del Estudio 13):** lado = el más probable; EV estimado = `BinaryContract(0,85,
   reembolso).ev(p_lado, q̂)`; candidata si EV estimado ≥ 0,02 (`binary_ev_margin`). Selector: en cada minuto, la
   candidata de mayor EV estimado (empate exacto: la primera en el orden BTC, ETH, SOL, BNB, XRP, DOGE, ADA, como
   `idxmax` del 13). Resultado: gana +0,85, pierde −1, empate 0 (cuenta como operación).
5. **Criterio 1 (H14a y H14b):** límite inferior de Wilson (`metrics.wilson`, z = 1,96, como el 13) del acierto en las
   operaciones sin empate > 1/1,85 = 54,05 %, estricto.
6. **Criterio 2 (H14a y H14b):** EV por operación (empates incluidos como 0) con remuestreo de bloques por semana ISO
   de t (`%G-%V`, como el 13): `metrics.block_bootstrap_mean`, 10 000 remuestreos, semilla 14, `level = 0,95`, cuyo
   límite inferior es exactamente el cuantil 2,5 % que pide el pre-registro. Pasa si es > 0, estricto. (La ventana son
   12 semanas ISO completas, del lunes 2026-10-26 al domingo 2027-01-17.)
7. **Criterio 3 (H14a):** «EV total por día» con la definición del Estudio 13 (`study13._stats`): suma de resultados
   dividida por los días UTC con al menos una operación de esa estrategia. Pasa si el del selector es ≥ el de BTC sola
   (política B, mismas decisiones de BTC). Como cada minuto en que BTC opera también es candidato para el selector, los
   días del selector incluyen siempre los de BTC: esta definición nunca es más fácil de pasar que dividir los dos por los
   84 días del periodo. Ese segundo cálculo se informa al lado y no decide nada. Si BTC no opera nunca, su EV total por
   día es 0.
8. **Veredictos:** cada hipótesis por separado, «APRUEBA» solo si cumple todos sus criterios; si no, «NO APRUEBA». Sin
   operaciones sin empate, los criterios 1 y 2 no se cumplen. Resultado en `results/estudio14/confirmacion.json`.
9. **Informativo (no decide nada):** (a) clic a +10 s con velas de 1 s de cada moneda (entrada = último precio antes de
   t + 70 s, salida = el de t + 130 s, hueco ≤ 5 s, medio tic; mensuales 2026-11 y 2026-12, diarias del 2026-10-26 al
   31 y del 2027-01-01 al 18) para el selector, XRP sola y BTC sola. Si Binance no tiene algún archivo de 1 s de una
   moneda, esa moneda queda «no disponible» y el selector solo se informa si están todas las que eligió. (b) Reparto de
   las elecciones por moneda. (c) Selector, XRP y BTC de lunes a viernes y en sábado y domingo UTC. (d) Cada moneda sola
   con la política B y el acierto con todos los minutos sin empate (p ≥ 0,5 = sube).
10. **Cuándo y códigos de salida (`tbot research study14`, por la cola):** antes del 2027-01-19 sale con error (1) sin
    descargar nada. Si `confirmacion.json` ya existe, sale (0) sin descargar ni mostrar nada. Un archivo de 1 min que
    Binance aún no publica: espera (3) hasta 14 días después del 2027-01-19; después, error. Un fallo de red o un zip
    corrupto también espera (3). Las velas de 1 s se descargan ANTES de entrenar, para que un fallo de red salga con 3 sin
    haber calculado nada. Nunca se escribe nada con descargas a medias.
   *Precisión del mismo día (revisión independiente, antes de ver ningún dato y sin cambiar criterios):* la frase del
   punto 7 («nunca es más fácil de pasar») solo vale si la suma de BTC es ≥ 0. Con suma negativa, dividir por los días
   con operaciones sí puede ser más fácil, pero no cambia ningún veredicto de H14a: si el selector pasa así el criterio 3
   con suma negativa, su EV por operación es negativo y el criterio 2 ya falla. Se mantiene la
   definición del Estudio 13 y el cálculo con 84 días sigue en lo informativo. «Sin haber calculado nada» (punto 10)
   significa sin entrenar ni escribir: las variables de 1 min sí se calculan antes de bajar las de 1 s. «Ya evaluado»
   escribe una sola línea de aviso, sin ningún resultado (como el 12).

## Estudio 15 — presión dentro del minuto con velas de 1 segundo (mejora P1) (pre-registro, 2026-10-25, ANTES de descargar las velas de 1 s)

**Origen:** según el análisis de docs/08 (sección 2), la ventaja del GBM de BTC a 1 minuto sale sobre todo de
`clpos`, dónde cerró la vela dentro de su rango. Es la continuación de la presión de los últimos segundos,
más fuerte con volatilidad baja. El modelo la ve solo de forma indirecta. Las velas de 1 s de Binance
(gratuitas, con volumen comprador agresor) permiten medirla directamente.

**Mecanismo:** las órdenes grandes repartidas en pedazos (flujo con memoria) siguen empujando al inicio del
minuto siguiente. Cuanto más concentrada y unilateral sea la presión al final de la vela, más probable es
que continúe.

**Por qué podría no mejorar:** `clpos` y `r0` ya capturan la mayor parte. Lo que queda puede ser ruido de
segundos.

**Expectativa declarada:** mejora pequeña o nula.

**Hipótesis única H15:** añadir al GBM de BTC/USDT a 1 minuto un bloque fijo de 6 variables medidas
**dentro** de la vela de decisión mejora la predicción de la dirección de la vela siguiente.

**Bloque nuevo.** Todo con las velas de 1 s de la vela de decisión t, segundos 0–59:

| Variable | Definición |
|---|---|
| `s_r5`, `s_r10`, `s_r20` | ln(cierre del segundo 59 / cierre del segundo 59−k), dividido por `vol60 · √(k/60)`, con k = 5, 10, 20 |
| `s_tib10` | 2 · Σ compras agresoras / Σ volumen − 1, en los segundos 50–59 (0 si no hubo volumen) |
| `s_vol10` | Volumen de los segundos 50–59 / volumen del minuto |
| `s_n10` | Operaciones de los segundos 50–59 / operaciones del minuto |

`vol60` es el de `compute_features`. Si al minuto le faltan más de 10 velas de 1 s, sus variables valen
NaN y no hay decisión **en ninguno de los dos modelos**. Cada segundo sin vela toma el cierre anterior y
volumen 0.

**Diseño (fase de desarrollo):**
- **Modelos:** GBM del proyecto. Referencia `FEATURES`; prueba `FEATURES` + el bloque nuevo. Mismas
  decisiones.
- **Etiquetas:** `h = 1`, `d = 1`, binaria al 85 %, empate reembolsado, política B (EV estimado ≥ 0,02).
- **Walk-forward trimestral:** pruebas del 2024-07-01 al 2025-08-31 (5 trimestres), entrenamiento con los
  12 meses anteriores, 20 % de calibración isotónica, purga. Hacen falta velas de 1 s desde 2023-07.

**Criterios (todos):**
1. ≥ 300 operaciones del modelo de prueba;
2. Wilson 95 % > 54,05 %;
3. IC 95 % de la mejora de log-loss (bootstrap de bloques diarios, en todas las decisiones sin empate) con
   límite inferior > 0;
4. EV de la política B del modelo de prueba ≥ el de la referencia;
5. EV > 0 en ≥ 60 % de los trimestres.

**Control obligatorio (ítem 39):** si los dos modelos predicen igual, la ejecución se aborta.

**Confirmación, solo si pasa la fase de desarrollo:**
- los dos modelos se entrenan con los 12 meses hasta el 2026-10-25;
- se evalúan una sola vez con todos los minutos del 2026-10-26 al 2027-01-18 (velas de 1 s de Binance);
- criterios: cuantil 5 % del bootstrap diario de la mejora de log-loss > 0 y EV de la prueba ≥ el de la
  referencia;
- informativo: entrada a +10 s.

**Consecuencia:** solo si confirma, el bloque se incorpora al modelo registrado. Antes, una reproducción
pre-registrada mide su efecto con entrada manual.

**Resultado de la fase de desarrollo (commit 4e9a70b, aplicado mecánicamente; `results/estudio15/dev.json`).**
Prueba 2024-07 → 2025-08, 26 meses de velas de 1 s de Binance, entrada en la apertura de la vela siguiente:

| Modelo | Operaciones política B | Acierto [lím. inf. 95 %] | EV | Acierto en todas las decisiones |
|---|---|---|---|---|
| Referencia (`FEATURES`) | 51 386 | 56,89 % [56,44 %] | +0,048 | 52,00 % |
| **Prueba (+ bloque de 1 s)** | **104 813** | **58,56 % [58,25 %]** | **+0,079** | 52,82 % |

- Mejora de log-loss: **+0,00206** [IC 95 %: +0,00182; +0,00230], unas 7 veces la importancia de `clpos`.
- **Veredicto: PASA los 5 criterios.**
- La ejecución se repitió para guardar las predicciones y dio resultados idénticos.

**Verificación adversaria (informativa; `scripts/verificacion_estudio15.py` → `results/estudio15/verificacion.json`):**

**Sin fuga:** el cierre del segundo 59 coincide con el de la vela de 1 min en el **100 %** de los minutos.
Con un desfase de un minuto coincidiría solo el 2,7 %.

**Etiqueta recalculada solo con velas de 1 s, por retraso de entrada** (políticas B de cada modelo):

| Entrada tras el cierre | Referencia: acierto / EV | Prueba: acierto / EV |
|---|---|---|
| +1 s | 55,99 % / +0,033 | **57,31 % / +0,057** |
| +2 s | 55,69 % / +0,028 | 56,69 % / +0,046 |
| +5 s | 54,93 % / +0,015 | 55,34 % / +0,023 |
| +10 s | 53,96 % / −0,002 | 54,11 % / +0,001 |
| +20 s | 53,26 % / −0,013 | 52,66 % / −0,024 |
| +30 s | 52,55 % / −0,025 | 51,93 % / −0,037 |

**Lectura:**
- El bloque de 1 s **añade información real** y duplica las oportunidades. Pero su ventaja extra, como la
  del modelo base, vive en los **primeros segundos**.
- Con entrada en ≤ 2 s: 56,7–57,3 % y EV casi el doble que la referencia.
- A +5 s la ventaja es pequeña. A +10 s, en este periodo, desaparece en los dos modelos.
- El H5a de octubre de 2026 (56,1 % a +10 s) muestra que eso cambia según el periodo. La confirmación
  pre-registrada decide.
- **Implicación:** el camino a 57–60 % pasa por **entrar en 1–2 segundos**, lo que en la práctica exige
  automatizar.

**Nota de procedimiento de la confirmación del Estudio 15 (2026-12-22, rutina; ANTES de escribir su evaluador y sin
descargar ninguna vela posterior al 2026-10-25):** fija lo que el pre-registro no dice, sin cambiar hipótesis, criterios
ni periodo. Sigue punto por punto la nota del Estudio 12 (2026-12-18), que tiene el mismo diseño (GBM con y sin un
bloque, mismas filas, dos criterios); solo cambia el bloque y que las velas de 1 s ya no son opcionales.
1. **Datos:** contado de Binance de BTC/USDT (data.binance.vision). Velas de 1 min: mensuales de 2025-09 a 2026-12
   (septiembre solo como calentamiento) y diarias del 2027-01-01 al 2027-01-18 (el 18, para la etiqueta de las últimas
   decisiones). Velas de 1 s: mensuales de 2025-10 a 2026-12 y diarias del 2027-01-01 al 2027-01-18. Cada archivo de
   1 s se resume por minuto con la MISMA función del desarrollo (`study15.minute_summary`: cada segundo sin vela toma
   el cierre anterior y volumen 0, dentro del archivo). Solo se guardan sin resumir las velas de 1 s desde el
   2026-10-26, para el punto 8.
2. **Variables:** el bloque fijo del pre-registro con la MISMA función del desarrollo (`study15.sec_features`):
   `s_r5`, `s_r10`, `s_r20` (divididos por `vol60 · √(k/60)`, con `vol60 = exp(lvol60)` de `compute_features`),
   `s_tib10`, `s_vol10`, `s_n10`; un minuto con más de 10 segundos sin vela, o sin resumen, no tiene bloque y no es
   decisión en ninguno de los dos modelos.
3. **Entrenamiento (una vez, en la misma corrida):** como la nota del 12, punto 2: velas t del 2025-10-26 00:00 al
   2026-10-25 23:59 UTC; un único tramo (`walkforward.Fold`) con calibración = último 20 % (inicio redondeado al día),
   purga (ajuste: etiqueta resuelta antes del inicio de la calibración; calibración: etiqueta resuelta a más tardar el
   2026-10-26 00:00); GBM `fit_predict_proba("gbm", …)` con la semilla y el tope de filas de `config/research.toml`
   (solo se lee) y calibración isotónica. Referencia = `FEATURES`; prueba = `FEATURES` + el bloque. «Mismas filas»: una
   fila entra si tiene todas las `FEATURES`, las 6 del bloque y etiqueta sin empate.
4. **Decisiones evaluadas:** velas t del 2026-10-26 00:00 al 2027-01-17 23:59 UTC con todas las variables de los dos
   modelos, etiqueta `make_labels(h = 1, d = 1)` (entrada a la apertura de t+1, salida a su cierre; medio tic) y `q̂`
   causal (indicador de empate desplazado 2 velas, media móvil de 1 440 con mínimo 200, como el desarrollo). Las mismas
   decisiones para los dos.
5. **Control obligatorio (ítem 39):** si las probabilidades de los dos modelos en las decisiones son iguales
   (`np.allclose`), la corrida termina con error y no escribe nada.
6. **Criterio 1:** media de (log-loss de referencia − log-loss de prueba) en las decisiones sin empate; remuestreo de
   bloques por día UTC de t (`metrics.block_bootstrap_mean`, 10 000 remuestreos, semilla 15, `level = 0,90`: el límite
   inferior es el cuantil 5 % que pide el pre-registro). Pasa si ese límite es > 0.
   **Criterio 2:** política B (`study7._policy`, la misma regla del desarrollo): lado = el más probable; opera si
   `contrato.ev(p_lado, q̂) ≥ 0,02`, pago 0,85, empate reembolsado; EV = media por operación (+0,85 / −1 / 0). Pasa si EV
   de prueba ≥ EV de referencia. Si un modelo no opera nunca, su EV no existe y el criterio no se cumple.
7. **Veredicto:** CONFIRMA solo si se cumplen los dos; si no, NO CONFIRMA. Resultado en
   `results/estudio15/confirmacion.json` (no toca `dev.json` ni `verificacion.json`). Aunque confirme, el bloque NO
   entra en ningún modo en vivo: el pre-registro exige antes una reproducción pre-registrada con entrada manual.
8. **Informativo (no decide nada):** (a) política B de los dos con clic a +10 s (entrada = último precio de 1 s antes de
   t + 70 s, salida = el de t + 130 s, hueco ≤ 5 s, medio tic, misma `q̂`; la regla del Estudio 12, punto 7);
   (b) política B por tipo de día UTC; (c) acierto con todas las decisiones sin empate y log-loss medio de cada uno;
   (d) minutos del periodo sin bloque por más de 10 segundos sin vela; (e) valores del desarrollo como referencia.
9. **Cuándo y códigos de salida (`tbot research study15conf`, por la cola):** antes del 2027-01-19 sale con error sin
   descargar nada. Si `confirmacion.json` ya existe, sale (0) sin descargar ni mostrar nada. Un archivo de 1 min **o de
   1 s** que Binance aún no publica: espera (código 3) hasta 14 días después del 2027-01-19; después, error (decidir en
   una nota nueva). Un fallo de red o un zip corrupto: espera (3). Todo se descarga antes de entrenar; nunca se escribe
   nada con descargas a medias.
   *Precisión del mismo día (revisión independiente, antes de ver ningún dato y sin cambiar criterios):* «zip corrupto»
   incluye un flujo comprimido cortado y un CSV ilegible (espera, 3); el punto 8(d) se informa en tres conteos: minutos
   con más de 10 segundos sin vela, minutos sin ningún resumen de 1 s y minutos sin variables por otra causa.

## Estudio 16 — señal anticipada para que el clic manual caiga al cierre (propuesta P8) (pre-registro, 2026-10-25, ANTES de calcular nada)

**Origen:**
- la ventaja de BTC a 1 minuto vive en los primeros 1–2 s después del cierre de la vela (Estudio 15:
  57,3 % a +1 s, 54,1 % a +10 s);
- no hay plataforma legal con API para automatizar la entrada (docs/03, 2.2).

**Idea:** el bot decide **antes** del cierre, en el segundo k de la vela t, con la información disponible
hasta ese segundo. El usuario hace clic L segundos después; la entrada cae en t + k + L y el contrato vence
60 s más tarde. Con k + L = 60, el clic cae justo al cierre.

**Por qué podría funcionar:** la presión que continúa después del cierre ya está en marcha en los segundos
50–59.

**Por qué podría fallar:** lo que ocurra entre el segundo k y el cierre es información que el modelo ya no
ve. Si la ventaja depende de los últimos segundos exactos, se pierde.

**Expectativa declarada:** acierto menor que con entrada inmediata, pero quizá mayor que el de avisar al
cierre y entrar a +10 s (54,1 % en el desarrollo del Estudio 15).

**Hipótesis (familia de 2, Bonferroni α = 0,025):**
- **H16a:** decisión en el segundo **k = 55**, clic con latencia **L = 5 s**.
- **H16b:** decisión en el segundo **k = 50**, clic con latencia **L = 10 s**.

**Datos:** velas de 1 s de BTC/USDT de Binance (cierre, volumen, compras agresoras y operaciones) de
2023-07 a 2025-08, y velas de 1 min de contado.

**Variables (todas con información hasta el segundo k de la vela t):**
- `FEATURES` de la vela **t−1** (ya cerrada);
- **bloque parcial**, con `P_j` = último precio negociado antes del segundo j de la vela t y `vol60` de
  t−1:

| Variable | Definición |
|---|---|
| `p_ret` | ln(`P_k` / apertura de t) / (`vol60` · √(k/60)) |
| `p_clpos` | (`P_k` − mín. parcial) / (máx. parcial − mín. parcial) en los segundos 0…k−1 (0,5 si el rango es 0) |
| `p_range` | ln(máx. parcial / mín. parcial) / `vol60` |
| `p_r5`, `p_r10`, `p_r20` | ln(`P_k` / `P_{k−j}`) / (`vol60` · √(j/60)), con j = 5, 10, 20 |
| `p_tib10` | 2 · Σ compras agresoras / Σ volumen − 1 en los segundos k−10…k−1 (0 sin volumen) |
| `p_vol10` | Volumen de los segundos k−10…k−1 / volumen de los segundos 0…k−1 |
| `p_n10` | Ídem con el número de operaciones |

Si faltan más de 10 velas de 1 s entre los segundos 0…k−1, no hay decisión.

**Etiqueta (específica de cada hipótesis):**
- entrada = último precio negociado antes de t + k + L;
- salida = último precio negociado antes de t + k + L + 60 s;
- dirección con el redondeo a medio tick del proyecto; empate si no se mueve.
- El modelo se entrena con esa misma etiqueta.

**Modelo y validación:**
- GBM del proyecto, política B (EV estimado ≥ 0,02, binaria 85 %, empate reembolsado).
- Tasa de empates causal: media de 1 440 min de la etiqueta, desplazada 3 minutos.
- Walk-forward trimestral con pruebas del 2024-07-01 al 2025-08-31, 12 meses de entrenamiento, 20 % de
  calibración isotónica y purga.

**Criterios por hipótesis (todos):**
1. ≥ 300 operaciones;
2. p binomial unilateral < 0,025 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. límite inferior del IC 97,5 % del EV (bootstrap semanal) > 0;
5. EV > 0 en ≥ 60 % de los trimestres.

**Comparación informativa:** el modelo de prueba del Estudio 15 avisando al cierre con entrada a +10 s,
en el mismo periodo: 54,11 %, EV +0,001.

**Solo informativo:** sensibilidad a la latencia real. El modelo de cada hipótesis se evalúa con
L ∈ {0, 3, 5, 8, 10, 15} s.

**Confirmación, solo si alguna pasa:**
- se entrena con los 12 meses hasta el 2026-10-25;
- se evalúa una sola vez con todos los minutos del 2026-10-26 al 2027-01-18;
- mismos criterios 2–4, con IC unilateral 97,5 %.
- Antes de usarla en la demo hay que medir la latencia real del usuario.

**Resultado de la fase de desarrollo (commit 6559817, aplicado mecánicamente; `results/estudio16/dev.json`).**
Prueba 2024-07 → 2025-08:

| Hipótesis | Operaciones | Acierto [lím. inf. 95 %] | p | EV [IC 97,5 % semanal] | Trimestres EV > 0 | Veredicto |
|---|---|---|---|---|---|---|
| **H16a**: aviso en el segundo 55, clic a +5 s | 51 738 | **57,33 %** [56,88 %] | 1,5·10⁻⁴⁷ | **+0,056** [+0,039; +0,072] | 5/5 | **PASA** |
| **H16b**: aviso en el segundo 50, clic a +10 s | 27 673 | **57,00 %** [56,39 %] | 1,3·10⁻²¹ | **+0,050** [+0,031; +0,070] | 5/5 | **PASA** |

**Sensibilidad a la latencia real del clic** (informativa; cada modelo con su etiqueta a otras latencias):

| Clic tras el aviso | H16a (aviso en el s 55) | H16b (aviso en el s 50) |
|---|---|---|
| 0 s | 58,1 % / +0,070 | 59,2 % / +0,089 |
| 3 s | 57,8 % / +0,065 | 58,9 % / +0,083 |
| 5 s | **57,3 % / +0,056** | 58,3 % / +0,074 |
| 8 s | 55,8 % / +0,029 | 57,4 % / +0,057 |
| 10 s | 55,2 % / +0,020 | **57,0 % / +0,050** |
| 15 s | 54,3 % / +0,005 | 55,6 % / +0,027 |

**Comparación con avisar al cierre:** en el mismo periodo, el modelo del Estudio 15 avisando al cierre con
clic a +10 s daba 54,1 % y EV +0,001. **Anticipar el aviso recupera la ventaja para la operación manual.**
H16b es la más tolerante: aún con 15 s de demora da 55,6 % y EV +0,027.

**Verificación:**
- el precio «último antes de t+60 s» de las velas de 1 s coincide con el cierre de la vela de 1 min en el
  **100 %** de 1 141 920 minutos (control con un minuto de desfase: 3,9 %);
- las pruebas automáticas confirman que el bloque parcial no cambia si se altera lo que ocurre desde el
  segundo k.

**Siguiente paso pre-registrado:** confirmación con los datos del 2026-10-26 al 2027-01-18. Antes de usarla
en la demo, medir la latencia real del clic del usuario.

**Nota de procedimiento (2026-12-06, código de evaluación escrito ANTES de abrir el registro, sellado hasta el
2027-01-19; sin mirar ningún acierto):**
- **H16b** se evalúa con `tbot research study16conf` (`research/confirmacion_btc.py`), con las señales del registro
  diario (`results/registro/btc/`, modelo congelado `BTCUSDT-anticipada-k50-L10-35b764`, regla EV ≥ 0,02 con pago 85 %).
  Velas del 2026-10-26 al 2027-01-18. Si falta un día en el registro, no se evalúa (ítem 54). Una sola vez.
- Lo que el texto no fijaba con palabras: acierto = ganadas / (ganadas + perdidas); empate = 0 en el EV; «IC unilateral
  97,5 %» = cuantil 2,5 % del EV medio remuestreando semanas ISO (10 000 veces, semilla 16); Wilson bilateral 95 %;
  α = 0,025 (familia de 2 del desarrollo). El criterio 1 (≥ 300) no está entre los «criterios 2–4», así que no se exige.
- **H16a no tiene modelo congelado** (el 2026-10-27 solo se congeló H16b, el de la demo). Queda pendiente decidir,
  antes del 2027-01-18, si se congela uno entrenado SOLO con datos hasta el 2026-10-25 y se evalúa con velas nuevas por
  la cola de GitHub, o si H16a se declara no evaluada. Mientras tanto, nada de H16a se calcula con datos nuevos.

**Nota de procedimiento — decisión sobre H16a (2026-12-23, rutina diaria; escrita ANTES del código y sin descargar ni
calcular nada posterior al 2026-10-25; el registro de H16b sigue sellado y no se abrió):**
1. **Decisión: H16a SÍ se evalúa** (no se declara no evaluada). El pre-registro (dc5ff77) pedía confirmar toda hipótesis
   que pasara el desarrollo, y H16a pasó. Las dos conservan su α = 0,025 (familia de 2 del desarrollo): evaluar H16a no
   cambia nada de H16b.
2. **Modelo (receta congelada hoy en el código, sin archivo en `config/modelos/`):** la MISMA receta con la que se congeló
   H16b (`live/anticipada.train_frozen`), cambiando solo k = 55 y L = 5:
   - velas de contado de Binance, de 1 min y de 1 s: archivos mensuales 2025-10 → 2026-09 y diarios 2026-10-01 →
     2026-10-25 (ningún archivo posterior se descarga para entrenar); variables desde las velas ≥ 2025-10-23;
   - filas: velas de 2025-10-26 00:00 a 2026-10-25 23:59 cuyo resultado se conoce antes del 2026-10-26 00:00 (vela + 3 min),
     con todas las variables y etiqueta;
   - corte de calibración en la fila del 80 % redondeado al día; ajuste antes del corte − 3 min (purga) y sin empates;
     calibración isotónica desde el corte, sin empates; GBM con semilla 2024; q = tasa de empates del tramo de
     calibración;
   - se entrena UNA vez dentro del evaluador; una prueba comprueba que, con k = 50 y L = 10, la función da exactamente las
     mismas probabilidades que `train_frozen` sobre los mismos datos.
3. **Decisiones:** cada día UTC del 2026-10-26 al 2027-01-18 (85 días, la ventana de H16b) con `registro.btc_day(día,
   modelo H16a)`, el MISMO código del registro diario de H16b: variables con 3 días de velas previas, bloque parcial hasta
   el segundo 55, lado = p ≥ 0,5, señal si EV ≥ 0,02 con pago 85 %, empate reembolsado y q fija; entrada = último precio
   antes de t + 60 s, vencimiento = último precio antes de t + 120 s (velas de 1 s). Sin precio → fila sin resultado,
   excluida y contada (como en H16b).
4. **Criterios (los de H16b, `confirmacion_btc.evaluar` con la configuración del Estudio 16):** binomial unilateral
   p < 0,025 frente a 54,05 %; Wilson 95 % > 54,05 %; cuantil 2,5 % del EV medio remuestreando semanas ISO (10 000
   veces, semilla 16) > 0. Los tres → CONFIRMA. El criterio 1 (≥ 300) no se exige, como en H16b. Informativos: p ≥ 0,60
   (marca exacta) y cuarto de hora con pago 87 %.
5. **Una sola vez, desde el 2027-01-19:** `tbot research study16aconf` → `results/estudio16/confirmacion_h16a.json`.
   Antes de la puerta: error. Ya evaluado: 0 sin descargar. Un archivo de Binance aún no publicado: espera (3) hasta el
   2027-02-02; después, error. Fallo de red o archivo cortado: espera (3). La cola admite ahora una letra tras el número
   (`studyNNa`, `studyNNaconf`).
6. **Expectativa declarada:** sin cifra. Desarrollo 57,33 %; los Estudios 37–38 y los meses tranquilos del registro
   (solo conteos) hacen esperar menos. H16a no cambia la demo: el aviso de la demo es el del segundo 50 (H16b), y un
   clic a +5 s exigiría medir antes la latencia real de Fredy.

**Precisión (2026-12-23, el mismo día, tras la revisión independiente del código; antes de descargar nada posterior al
2026-10-25 y sin cambiar ningún criterio):** la revisión no halló diferencias de criterio ni fugas. Cambios de
procedimiento: (a) antes de descargar el año de entrenamiento se comprueba que Binance ya publicó el 1 min y el 1 s del
2027-01-18; si no, espera (3) sin más trabajo; (b) la carpeta de meses de 1 s debe tener exactamente 2025-10 → 2026-09
(la receta lee todos los archivos de la carpeta); si no, error; (c) un fallo de red o de E/S espera (3) solo hasta el
2027-02-02, después es error. Queda anotado, como en H16b: si la evaluación corre antes de que Binance publique el
2027-01-19, las 1–2 últimas velas del 2027-01-18 quedan sin resultado (excluidas y contadas). No se puede probar sin
datos que las velas mensuales de 1 min de los archivos públicos sean idénticas a las que usó el modelo de H16b
(`data/raw/estudio3`); la receta y la fuente son las mismas.

**Precisión de H16a (2026-12-25, sesión local; revisión independiente del código, ANTES de descargar nada posterior al
2026-10-25 y con el registro de H16b sellado; ningún criterio cambia; registro de errores 74):** un día de decisión
cuyo cálculo necesita un archivo que Binance sigue sin publicar (404) pasado el 2027-02-02 ya no detiene la evaluación:
cuenta como día sin decisiones, igual que un día perdido del registro (notas comunes, 1), y el informe lo lista en
`dias_sin_publicar`. Vale también para el 2027-01-18 en la comprobación previa (a). Antes, pasado ese plazo, salía un
error sin regla para seguir, y esa regla se habría escrito con el registro de H16b, muy parecido, ya abierto. La regla
solo mira si el archivo existe, nunca un resultado. Sin cambio: si falta un archivo del entrenamiento (todos están
publicados desde hace meses), o si un fallo de red o de E/S sigue pasado el plazo, es error.

**Segunda precisión de H16a (2026-12-25, misma sesión; al revisar el código de la primera, ANTES de programarla, sin
descargar nada posterior al 2026-10-25 y con el registro de H16b sellado; ningún criterio cambia; registro de errores
74):** la primera no traía reintentos ni tope, que el Estudio 43 sí recibió esa misma noche. Si Binance dejara de
publicar muchos días, se escribiría un veredicto definitivo con esos huecos (con todos los días sin publicar, «NO
CONFIRMA» con 0 operaciones), y un 404 pasajero en una sola petición sacaría su día de la muestra para siempre.
- Pasado el 2027-02-02, un día de decisión cuyo archivo da 404 se vuelve a pedir **2 veces más** en la misma corrida,
  con pausas de 10 y 30 s, antes de contarlo como sin publicar.
- Si quedan **más de 3 días de decisión** sin publicar, no se escribe nada y es error (código 1, con `::error::` y la
  lista de días). Ya no serían días sueltos, sino un cambio o una caída de la fuente; se decide en una nota nueva de
  docs/01. Al cuarto día se detiene, sin pedir más. Con 3 o menos sigue la primera precisión. Cada día usa las velas de
  1 min de los 3 días anteriores, así que un solo archivo de 1 min sin publicar deja sin decisiones hasta 4 días y
  basta para ese error. *(Aclaración del 2026-12-26: desde la nota común 12, ese archivo deja sin decisiones
  solo su día.)*
- Antes del plazo nada cambia: un 404 espera (3).

## Estudio 17 — Fibonacci («zona dorada») e ICT, desarmados (pre-registro, 2026-10-26, ANTES de calcular nada)

**Origen:** dos transcripciones de videos de redes que trajo el usuario:
1. **Fibonacci:** marcar el impulso (de su inicio a su fin), esperar a que el retroceso toque la «zona
   dorada» del **50–61,8 %** y entrar a favor del impulso. Si la estructura es «irregular», la extensión
   une varios impulsos.
2. **ICT:** «10 conceptos» (FVG, FVG inverso, *order blocks*, liquidez por tiempo, toma de liquidez,
   estructura, quiebre de estructura, máximos y mínimos iguales, premium/descuento y desplazamiento).

**Evidencia previa (2026-10-26):**
- No hay estudios revisados por pares que respalden Fibonacci. Un análisis práctico de 40 243 correcciones
  concluye que la concentración cerca de sus niveles es la que daría el azar.
- El único test sistemático de ICT es un preprint (Mahadzva, 2026: walk-forward, permutación y periodo
  bloqueado en divisas intradía). No encuentra que funcione «tal como se enseña». La toma de liquidez
  predice **continuación**, no la reversión que se enseña.

**Expectativa declarada:** «SIN SEÑAL» en las dos partes.

### Parte A — ¿la zona dorada es especial? (H17-FIB-BTC, H17-FIB-XAU, H17-FIB-EUR; Bonferroni α = 0,0167)

**Datos:** velas de 15 min (UTC) de BTC/USDT (contado de Binance), XAU/USD y EUR/USD (HistData, velas
medias), 2022-01-01 → 2025-08-31. Se usan solo las velas con datos.

**Impulsos (zigzag causal):** umbral = 3 × ATR14 de 15 min.
- Un mínimo de giro queda **confirmado** cuando el cierre sube ≥ umbral sobre el mínimo acumulado desde el
  último máximo de giro; un máximo, de forma simétrica.
- Impulso alcista = del mínimo confirmado L al máximo H, en la vela en que H queda confirmado. Bajista:
  simétrico.

**Retroceso:** desde la confirmación de H, r(t) = (H − mín_t) / (H − L). Bajista: simétrico.

**Eventos:** primer toque de cada zona en ese retroceso, mientras no se toque ni H ni L:
- Z1 = [0,382; 0,5);
- **Z2 = [0,5; 0,618] (dorada)**;
- Z3 = (0,618; 0,786].

El precio de entrada es el borde menos profundo de la zona, en `r_e`.

**Resultado:** a partir de la vela siguiente al toque, qué se alcanza primero:
- H (continuación, acierto) o L (fallo);
- si caen en la misma vela, cuenta fallo;
- sin resolución en 200 velas, el evento se descarta.

**Referencia del azar:** sin tendencia, partiendo de `r_e`, la probabilidad de llegar antes a H es 1 − `r_e`.
**Exceso** = continuación observada − (1 − `r_e`).

**Criterios por instrumento (los dos):**
1. límite inferior del IC 98,33 % (bootstrap semanal) del exceso en Z2 > 0;
2. límite inferior del IC 98,33 % de [exceso Z2 − media(exceso Z1, exceso Z3)] > 0: la zona dorada mejor
   que sus vecinas.

### Parte B — ¿los conceptos ICT y Fibonacci añaden información a nuestro modelo? (H17-ICT, una hipótesis)

**Diseño:** el del Estudio 15. GBM de BTC a 1 min, `FEATURES` frente a `FEATURES` + bloque nuevo, mismas
decisiones, etiquetas `h = 1`, `d = 1`, política B, walk-forward con pruebas 2024-07 → 2025-08.

**Bloque nuevo (10 variables; velas de 1 min, causales, fila t con velas hasta su cierre):**

| Variable | Concepto | Definición |
|---|---|---|
| `ict_sweep_hi` | Toma de liquidez arriba | 1 si `máx_t` > máx(máx de t−60…t−1) y `cierre_t` < ese máximo; si no, 0 |
| `ict_sweep_lo` | Toma de liquidez abajo | 1 si `mín_t` < mín(mín de t−60…t−1) y `cierre_t` > ese mínimo |
| `ict_bos` | Quiebre de estructura | +1 si `cierre_t` > máx(máx de t−60…t−1); −1 si `cierre_t` < mín(mín de t−60…t−1); 0 si no |
| `ict_fvg` | FVG o desplazamiento en t | (`mín_t` − `máx_{t−2}`) / (`c_t`·vol60) si > 0; (`máx_t` − `mín_{t−2}`) / (`c_t`·vol60) si < 0; 0 si no |
| `ict_fvg15` | FVG recientes | Nº de FVG alcistas − Nº de bajistas en las velas t−14…t |
| `ict_pd` | Premium/descuento | (`c_t` − mín de 240) / (máx de 240 − mín de 240) en t−239…t (0,5 si el rango es 0) |
| `ict_eqh` | Máximos iguales | Nº de velas en t−59…t−1 con (máx de 60 − `máx_j`) ≤ 0,1·vol60·`c_t`, sin contar la del máximo |
| `ict_eql` | Mínimos iguales | Ídem con los mínimos |
| `fib_r` | Retroceso actual | Profundidad r del retroceso del último impulso del zigzag de 1 min (umbral 3·ATR14 de 1 min), con signo + si el impulso fue alcista y − si bajista; 0 sin impulso confirmado |
| `fib_gold` | En zona dorada | 1 si \|`fib_r`\| ∈ [0,5; 0,618], 0 si no |

**Criterios (los 5 del Estudio 15):**
1. ≥ 300 operaciones;
2. Wilson 95 % > 54,05 %;
3. IC 95 % de la mejora de log-loss (bootstrap diario) con límite inferior > 0;
4. EV de la prueba ≥ EV de la referencia;
5. EV > 0 en ≥ 60 % de los trimestres.

Control del ítem 39 obligatorio.

**Si la Parte B pasa:** confirmación con los datos del 2026-10-26 al 2027-01-18, como en el Estudio 15.
**Si no pasa ninguna parte:** SIN SEÑAL. Se documenta qué pieza, si alguna, mostró información.

**Resultado (commit a1b2de9, aplicado mecánicamente; `results/estudio17/resultado.json`):**

**Parte A, Fibonacci.** Porcentaje de veces que el precio retoma el impulso antes de volver a su inicio,
frente a lo que daría el azar:

| Instrumento | Z1 (38,2–50 %) | **Z2 dorada (50–61,8 %)** | Z3 (61,8–78,6 %) | Dorada − vecinas [IC 98,33 %] |
|---|---|---|---|---|
| BTC/USDT | 62,7 % vs 61,8 % (656) | **50,0 % vs 50,0 %** (1 257) | 39,2 % vs 38,2 % (1 810) | −0,009 [−0,034; +0,014] |
| XAU/USD | 62,3 % vs 61,8 % (469) | **50,4 % vs 50,0 %** (754) | 39,7 % vs 38,2 % (1 053) | −0,006 [−0,034; +0,023] |
| EUR/USD | 60,5 % vs 61,8 % (517) | **49,8 % vs 50,0 %** (791) | 39,5 % vs 38,2 % (1 010) | −0,002 [−0,032; +0,025] |

**Ninguna pasa.** La zona dorada se comporta **exactamente como el azar** en los tres mercados, y no es
mejor que sus vecinas. El 50 % de «acierto» que se ve en la zona dorada es pura geometría: el precio está a
la misma distancia del fin y del inicio del impulso.

**Parte B, ICT y Fibonacci en el modelo de BTC a 1 min:**

| Modelo | Operaciones | Acierto [lím. inf.] | EV |
|---|---|---|---|
| Referencia | 51 386 | 56,89 % [56,44 %] | +0,048 |
| + bloque ICT/Fibonacci | 65 730 | 56,30 % [55,90 %] | +0,038 |

- Mejora de log-loss: +0,00002 [IC 95 %: −0,00004; +0,00009], que incluye 0.
- **No pasa:** fallan los criterios 3 y 4. El bloque no añade información y baja la ganancia esperada.

**Estudio 17: SIN SEÑAL.**

## Estudio 18 — aviso anticipado con contratos que SÍ existen: BTC a 3, 5 y 15 minutos (pre-registro, 2026-10-27, ANTES de calcular nada)

**Origen:** el usuario comprobó en su plataforma demo (IQ Option) que **no hay BTC/USD a 1 minuto**. Hay
binaria de BTC con vencimiento de **15 minutos** y «blitz» de **3 minutos** como mínimo. La ventaja
validada en desarrollo (Estudios 15 y 16) es a 1 minuto y vive en los primeros segundos. Pregunta: con el
mismo aviso anticipado (segundo 50, clic 10 s después), ¿hay ventaja aprovechable si el contrato dura 3,
5 o 15 minutos?

**Por qué podría haberla:**
- la presión del final de la vela continúa unos segundos;
- la tendencia y la volatilidad de varios minutos (`FEATURES`: rendimientos de 5–240 min, medias, RSI,
  volatilidad) pueden informar plazos más largos.

**Por qué podría no haberla:**
- a 3–15 minutos el efecto de los primeros segundos se diluye en el ruido;
- a 15 minutos los Estudios 2 y 4 no confirmaron ventaja (con entrada a 1 min y sin velas de 1 s).

**Expectativa declarada:** ventaja menor que a 1 minuto; probable «SIN SEÑAL» a 15 minutos.

**Hipótesis (familia de 3, Bonferroni α = 0,0167):**
- **H18-3:** vencimiento de 180 s;
- **H18-5:** 300 s;
- **H18-15:** 900 s.

**Diseño común:**
- **Variables:** las del Estudio 16 con k = 50, es decir, `FEATURES` de la vela t−1 + bloque parcial
  de la vela t hasta el segundo 50.
- **Entrada:** último precio negociado antes de t + 60 s (clic 10 s después del aviso, como H16b).
- **Salida:** último precio negociado antes de t + 60 s + duración. Dirección con redondeo a medio tick;
  empate si no se mueve.
- El modelo de cada hipótesis se entrena con su propia etiqueta.
- **Validación:** GBM del proyecto, política B (EV ≥ 0,02; binaria 85 %; empate reembolsado; tasa de
  empates causal desplazada lo suficiente para que la etiqueta ya sea conocida). Walk-forward con pruebas
  2024-07 → 2025-08, 12 meses de entrenamiento, 20 % de calibración y purga igual a la duración más 2 min.

**Criterios (cada hipótesis, todos):**
1. ≥ 300 operaciones;
2. p binomial unilateral < 0,0167 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. límite inferior del IC 98,33 % del EV (bootstrap semanal) > 0;
5. EV > 0 en ≥ 60 % de los trimestres.

**Solo informativo:**
- **«Una operación a la vez»:** solo se toma una señal si no hay otra abierta. Es lo realista a mano.
  Se informan sus operaciones, acierto y EV.
- **Latencia del clic:** L ∈ {0, 5, 10, 15, 20} s.
- **Pago del 80 %.**

**Consecuencias:**
- Si alguna pasa, se pre-registra su confirmación con los datos del 2026-10-26 al 2027-01-18 y se añade
  esa duración al modo de señales de la demo, marcada «experimental».
- Si ninguna pasa, SIN SEÑAL para esas duraciones.

**Resultado de la fase de desarrollo (commit e286b2c, aplicado mecánicamente; `results/estudio18/dev.json`).**
Prueba 2024-07 → 2025-08, aviso en el segundo 50 y clic a +10 s:

| Hipótesis | Operaciones (por día) | Acierto [lím. inf. 95 %] | p | EV [IC 98,33 %] | Una a la vez: ops/día, acierto, EV |
|---|---|---|---|---|---|
| H18-3 (3 min) | 30 680 (84) | 54,09 % [53,53 %] | — | +0,001 [−0,016; +0,018] | 55/día, 53,5 %, −0,010 |
| H18-5 (5 min) | 22 691 (54) | **54,70 %** [54,05 %] | 0,025 | +0,012 [−0,016; +0,039] | 26/día, 54,0 %, −0,000 |
| H18-15 (15 min) | 69 206 (162) | 54,19 % [53,82 %] | 0,24 | +0,002 [−0,021; +0,025] | 28/día, 54,1 %, +0,001 |

**Veredicto: ninguna pasa.** Las tres quedan en ~54 %, justo en el punto de equilibrio con pago del 85 %.
**Estudio 18: SIN SEÑAL** con pago del 85 %.

**Lectura:**
- La ventaja de BTC está concentrada en el **contrato de 1 minuto** (57,0 % en el Estudio 16). A 3–15
  minutos se diluye hasta el empate económico.
- Con pago del 80 % todas pierden: EV entre −0,025 y −0,015.
- **Observación posterior a ver los datos (no es evidencia):** el punto de equilibrio baja si el pago es
  mayor. Con 54,1–54,7 % de acierto, un pago del **90 %** daría EV de +0,028 a +0,039 por operación. Si
  la plataforma paga ≥ 90 % en esas duraciones, haría falta un estudio nuevo con ese pago, confirmado con
  datos nuevos.

## Estudio 19 — vencimiento fijo cada 15 minutos: entrar en el último tramo (pre-registro, 2026-10-27, ANTES de calcular nada)

**Origen:**
- en la plataforma del usuario (IQ Option), la binaria de BTC vence **cada 15 minutos** con pago del
  **87 %**, es decir, equilibrio en 53,48 %;
- según la guía de la plataforma, se puede comprar hasta una línea punteada antes del vencimiento.

**Idea:** si el vencimiento es a hora fija (:00, :15, :30, :45 UTC), entrar R minutos antes convierte el
contrato en uno de R minutos. La ventaja de BTC es mayor cuanto más corto el plazo (Estudio 16: 57,0 % a
1 min; Estudio 18: ~54 % a 3–15 min).

**Expectativa declarada:**
- R = 1 debería parecerse al Estudio 16 (≈ 57 %);
- R = 2–5, entre 54 y 56 %.

El usuario debe confirmar el R mínimo que permite la plataforma.

**Diseño (fase de desarrollo):**
- **Señal:** aviso en el segundo 50 de la vela t; entrada = último precio negociado antes de t + 60 s
  (clic ≤ 10 s); salida = último precio antes del vencimiento, en t + 60 s + R·60 s.
- **Solo se evalúan las velas t** con (minuto de t + 1 + R) múltiplo de 15, es decir, las que dejan el
  vencimiento exactamente en un cuarto de hora.
- **Variables:** las del Estudio 16 con k = 50.
- **Modelo:** GBM entrenado con la etiqueta de duración R·60 s en **todas** las velas (la hora del reloj
  no cambia el contrato). Walk-forward con pruebas 2024-07 → 2025-08, 12 meses de entrenamiento, 20 % de
  calibración y purga.
- **Política:** EV estimado ≥ 0,02 con el **pago del 87 %**, empate reembolsado.

**Hipótesis (familia de 4, Bonferroni α = 0,0125):**
- **H19-R1:** R = 1;
- **H19-R2:** R = 2;
- **H19-R3:** R = 3;
- **H19-R5:** R = 5.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p binomial unilateral < 0,0125 frente a 53,48 %;
3. Wilson 95 % > 53,48 %;
4. límite inferior del IC 98,75 % del EV (bootstrap semanal) > 0;
5. EV > 0 en ≥ 60 % de los trimestres.

**Solo informativo:** latencia del clic L ∈ {0, 5, 10, 15} s y pago del 85 %.

**Confirmación:** para la R que el usuario confirme como la mínima disponible, se usa el mismo modelo
congelado:
- **R = 1:** el modelo ya congelado del Estudio 16, `BTCUSDT-anticipada-k50-L10-35b764`, porque su
  etiqueta es idéntica;
- **R > 1:** un modelo congelado nuevo, entrenado con los 12 meses hasta el 2026-10-25.

Se evalúa una sola vez con los datos del 2026-10-26 al 2027-01-18.

**Consecuencia:** si pasa el desarrollo, la demo avisa solo en esas velas, con la hora de vencimiento a
elegir. Siempre solo en demo.

**Resultado de la fase de desarrollo (commit 75102ce, aplicado mecánicamente; `results/estudio19/dev.json`).**
Prueba 2024-07 → 2025-08, pago del 87 %, solo velas alineadas al cuarto de hora:

| Hipótesis | Operaciones (por día) | Acierto [lím. inf. 95 %] | EV [IC 98,75 %] | Latencia 0 / 5 / 10 / 15 s |
|---|---|---|---|---|
| **H19-R1** (1 min antes) | 2 769 (7,3) | **55,42 %** [53,47 %] | **+0,033** [−0,013; +0,079] | 57,4 / **58,1** / 55,4 / 53,2 % |
| H19-R2 | 3 025 (7,4) | 53,24 % [51,44 %] | −0,004 | 54,2 / 53,9 / 53,2 / 50,9 % |
| H19-R3 | 2 576 (6,3) | 53,69 % [51,75 %] | +0,004 | 53,6 / 53,4 / 53,7 / 52,1 % |
| H19-R5 | 2 417 (6,6) | 53,22 % [51,22 %] | −0,005 | 52,7 / 52,7 / 53,2 / 50,6 % |

**Veredicto:** ninguna pasa los criterios estrictos. **R = 1 es la única con ventaja puntual.** No
alcanza significación porque las velas alineadas son 1 de cada 15 (≈ 7 operaciones al día). Su etiqueta
es la misma del Estudio 16 (H16b: 57,00 % con 27 673 operaciones, que sí pasó); el subconjunto alineado
queda 1,6 puntos por debajo, dentro de lo esperable por azar con 2 769 operaciones.

**Consecuencia práctica:**
- Si la plataforma deja comprar la binaria de 15 min con ≥ 1 min hasta el vencimiento, la demo puede
  usar el modelo congelado H16b en modo `--cuarto 1 --pago 87`.
- Es solo práctica: la confirmación de H16b con datos nuevos sigue siendo la que decide (enero de 2027).
- R ≥ 2 no tiene ventaja: no se usa.

**Nota de procedimiento al Estudio 19 (2026-12-09, rutina; ANTES de abrir el registro sellado y de calcular ningún
acierto posterior al 2026-10-25).** El pre-registro deja la confirmación «para la R que el usuario confirme como la
mínima disponible», pero no fija sus criterios. Se precisa así, sin haber visto ningún resultado de la ventana:

1. **Qué R se evalúa.** En IQ Option la compra de la binaria de 15 min se cierra 5 min antes (capturas del usuario,
   2026-10-29), así que la R mínima real es 5. **R = 5 no se evalúa como confirmación:** (a) no pasó el desarrollo y
   su EV fue negativo (53,22 % frente a 53,48 %); (b) no existe su modelo congelado, y entrenarlo exigiría un año de
   velas de 1 s en la nube; (c) esa binaria se liquida con el promedio de bolsas en USDT, no con Binance (Estudios 41
   y 47), así que una confirmación con Binance no respondería la pregunta práctica. Queda declarada **no evaluada**.
   Se evalúa **R = 1**, la única con ventaja puntual en desarrollo y la que el pre-registro ligó al modelo ya congelado
   `BTCUSDT-anticipada-k50-L10-35b764` (su etiqueta es idéntica). Es una medida científica: hoy ninguna plataforma
   del usuario permite R = 1.
2. **Muestra.** Velas del 2026-10-26 al 2027-01-18 (UTC) con vencimiento en :00, :15, :30 o :45 (`quarter_turn(t, 1)`),
   política EV ≥ 0,02 con pago del 87 % y la tasa de empates del modelo congelado (como en el registro diario).
   **Ojo:** el registro diario (`results/registro/btc/`) solo guarda las velas con EV ≥ 0,02 al 85 %, que son un
   subconjunto de la política del 87 %. Por eso el evaluador **recalcula** cada día con el mismo código del registro
   (`btc_day`, con el filtro al 87 %) y los archivos públicos de Binance. Comprobación: las velas con EV ≥ 0,02 al
   85 % recalculadas deben coincidir con las del registro. Si no coinciden, o falta algún día, no se evalúa y se
   anota.
3. **Criterios (todos), los del desarrollo con la misma α = 0,0125:**
   - ≥ 300 operaciones (empates incluidos);
   - binomial unilateral p < 0,0125 frente a 53,48 % (sin empates);
   - Wilson 95 % > 53,48 %;
   - límite inferior del IC 98,75 % del EV (remuestreo por semanas ISO, 10 000 réplicas) > 0;
   - EV > 0 en ≥ 60 % de los meses naturales con ≥ 50 operaciones (la ventana dura menos de un trimestre, así que
     los trimestres del desarrollo se cambian por meses).
4. **Solo informativo:** las mismas señales con pago del 85 %; el subconjunto con EV ≥ 0,02 al 85 %; con p ≥ 0,60.
   No hay latencias (el registro solo usa el clic a +10 s).
5. **Una sola vez**, desde el 2027-01-19, con `tbot research study19` por la cola de GitHub (necesita internet);
   antes de esa fecha el comando se niega. Resultado en `results/estudio19/confirmacion.json`.

**Expectativa declarada:** con ~7 señales al día habrá unas 600 operaciones; si el acierto real fuese el del
desarrollo (55,4 %), la potencia es de solo ~10 %. Lo más probable es «NO CONFIRMA» aunque la ventaja exista. La
confirmación que decide sobre el modelo de BTC sigue siendo la de H16b (Estudio 16).

**Precisión a la nota del Estudio 19 (2026-12-09, sesión local por la noche; ANTES de abrir el registro sellado y sin
calcular ningún acierto de la ventana; ningún criterio cambia).** Revisión del evaluador que escribió la rutina ese
mismo día, al juntarlo con las notas comunes del 2026-12-08 (al final de este documento), que la rutina aún no podía ver
porque no se habían subido (registro de errores 67):
1. **Comando:** es `tbot research study19conf`. El punto 5 dice `tbot research study19`, que es el estudio de desarrollo.
2. **Paridad sin redondeos.** El registro elige sus velas con el EV sin redondear y lo guarda redondeado a 4 decimales.
   Comparar con el EV guardado da por distintas las velas con EV al 85 % entre 0,01995 y 0,02: con el modelo congelado,
   en 24 días de desarrollo (2026-10-01 → 10-24) pasó 2 veces (2026-10-01 y 2026-10-10), así que en los 85 días de la
   ventana la confirmación casi seguro no se habría evaluado. El evaluador recalcula cada día DOS veces con el mismo
   `btc_day` y el mismo modelo congelado: con el filtro del registro (85 %), que debe dar exactamente las velas
   registradas ese día, y con el del 87 %, que da la muestra. Además, todas las velas del registro deben estar en la
   política del 87 % (con más pago, más EV).
3. **«Falta algún día»** se precisa con las notas comunes 1 y 2:
   - un día sin archivo en el registro y todavía sin declarar perdido: no se evalúa y la orden espera (código 3; la cola
     la repite) en vez de fallar. El 2027-01-19 la cola puede correr antes que el registro diario (registro de errores
     66 (c));
   - un día declarado perdido cuenta como registrado y sin señales: no se recalcula ni se compara, y el informe lo lista
     (`dias_perdidos`; `por_dia` se calcula sobre los días evaluados);
   - Binance sin un día que el registro sí tiene, una paridad que falla o un modelo cargado distinto del congelado son
     un error (código 1): no se evalúa y se anota en docs/04.
4. **Informativos:** p ≥ 0,60 con la marca exacta `umbral_060` (nota común 4); el subconjunto «EV ≥ 0,02 al 85 %» con
   la elección del registro, no con el EV redondeado. Con todo en empate, `min_300` según las operaciones (como el 52).
5. **Ninguna vela de la muestra depende del día siguiente a la ventana.** La etiqueta compara el último precio antes de
   t + 60 s con el último antes de t + 120 s (`study16.label`, k = 50 y latencia 10 s). La última vela de cuarto de hora
   con R = 1 es la de las 23:58 (entra a las 23:59:00 y vence a las 00:00:00) y se calcula con los segundos del propio
   día; solo la de las 23:59, que no es de cuarto de hora, necesita el día siguiente (la de la nota común 3). Comprobado
   con el modelo congelado en 23 días de desarrollo (2026-10-01 → 10-23) quitando el día siguiente: solo pierde su
   resultado una vela de las 23:59 (2026-10-19), y las 2 señales de cuarto de hora de las 23:58 lo conservan. Así, el
   resultado no depende de la hora a la que corra la evaluación.
6. **Semilla del remuestreo: 19**, el número del estudio, como en los demás evaluadores (16, 21, 55, 56, 60, 62, 64, 70,
   71, 72…). La nota de la rutina no la nombra y el desarrollo (`study18._evaluate`) usó la de por defecto, 12345; se
   fija aquí, antes de abrir el registro (regla 1 de docs/10). Lo demás del intervalo, como en la nota: 10 000
   remuestreos de semanas ISO completas y nivel 1 − α = 98,75 %, bilateral. «Wilson 95 %» usa z = 1,96, el de
   `metrics.wilson`, como el desarrollo (`study18._evaluate`); el z exacto 1,959964 (precisión del Estudio 55) solo
   cambiaría algún caso en la frontera (p. ej., 630 aciertos de 1 117).
7. **Pruebas de los criterios (regla 4 de docs/10).** Una revisión independiente de la misma noche halló que las
   pruebas del evaluador no fallaban si se cambiaba un criterio (α, el nivel, los umbrales, la semilla, el bloque, las
   filas sin resultado…), porque solo usaban datos lejos de los umbrales. Se añadieron pruebas con valores al borde
   calculados a mano y una réplica independiente (registro de errores 68). Una segunda verificación (2026-12-12) añadió
   el lado «justo por encima» de los criterios 3, 4 y 5, «pasa» con un solo criterio en contra y los valores por
   defecto con que la cola llama al evaluador. El código y los criterios no cambian.

## Estudio 20 — repetición mes a mes «como si no hubiera pasado» (2025-09 → 2026-10) (pre-registro, 2026-10-27, ANTES de calcular nada)

**Origen (pedido del usuario, 2026-10-27):** probar mes a mes lo corrido del mercado, decidiendo cada mes
solo con la información anterior, para ver si de verdad «se habría acertado».

**Periodo:** del 2025-09-01 al 2026-10-25 (14 meses; octubre de 2026 incompleto). Este tramo **nunca se usó
para elegir ni ajustar** el modelo del Estudio 16 (su desarrollo fue 2024-07 → 2025-08), pero **no es virgen**:
- la Fase 1B evaluó allí (2025-09 → 2026-08) otro modelo GBM de BTC a 1 min (56,4 %);
- el Estudio 5 evaluó otro modelo con datos desde el 2026-10-04 (H5a 56,11 %);
- el modelo congelado de la demo se entrenó con 2025-10-26 → 2026-10-25, pero nunca se evaluó allí.

Por eso es una **verificación de solidez**, no una confirmación. La confirmación sigue siendo la de
2026-10-26 → 2027-01-18 (Estudios 12, 14, 15, 16 y 19), que este estudio **no mira**.

**Diseño:**
- **Modelo:** exactamente el de H16b (variables `FEATURES` de la vela anterior + bloque parcial de 1 s
  hasta el segundo 49, k = 50; etiqueta: último precio antes de t + 60 s contra último precio antes de
  t + 120 s, con clic a +10 s). GBM con la misma semilla.
- **Repetición mensual:** para cada mes M, se entrena con los 12 meses anteriores al inicio de M (último
  20 % para calibrar, con purga) y se aplica solo a M. Nada de M ni de meses posteriores entra en el
  entrenamiento, la calibración ni la estimación de empates (tasa móvil de 1 440 minutos, desplazada).
- **Datos:** velas de 1 s y 1 min de Binance (data.binance.vision), las mismas fuentes que el Estudio 16.
- **Política:** EV estimado ≥ 0,02, empate reembolsado.

**Hipótesis (familia de 2, Bonferroni α = 0,025):**
- **H20a:** contrato de 1 min en todas las velas, pago del 85 % (equilibrio 54,05 %).
- **H20b:** solo las velas que dejan el vencimiento en un cuarto de hora exacto (modo `--cuarto 1` de la
  demo, binaria de 15 min de la plataforma del usuario), pago del 87 % (equilibrio 53,48 %).

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p binomial unilateral < 0,025 frente al equilibrio;
3. límite inferior de Wilson 95 % > equilibrio;
4. límite inferior del IC 97,5 % del EV (bootstrap por semanas) > 0;
5. EV > 0 en ≥ 60 % de los meses.

**Expectativa declarada:** si la ventaja del Estudio 16 se mantiene, H20a ≈ 55–57 %. Riesgo conocido: en
los Estudios 2–4 las ventajas de ~55 % hasta 2025 desaparecieron en el último año.

**Solo informativo (no decide nada):**
- tabla mes a mes (operaciones, acierto, EV);
- latencia del clic L ∈ {0, 5, 10, 15} s;
- **selectividad:** acierto y EV si solo se operara cuando la probabilidad del modelo es ≥ 0,56 / 0,58 /
  0,60 / 0,62 (menos señales, ¿más acierto?). Usar un umbral así exigiría un pre-registro propio.

**Consecuencia:**
- si H20a o H20b no pasan, la demo sigue siendo solo práctica y se informa con claridad;
- si pasan, se refuerza (sin sustituir) la confirmación de enero de 2027.

**Resultado (commit 2958e67, aplicado mecánicamente; `results/estudio20/resultado.json`).** Se repitió con
la misma semilla para guardar las predicciones: resultado idéntico.

| Hipótesis | Operaciones (por día) | Acierto [lím. inf. 95 %] | EV [IC 97,5 %] | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|
| **H20a** (1 min, pago 85 %) | 22 129 (52,8) | **57,60 %** [56,91 %] | **+0,059** [+0,038; +0,075] | 10 de 14 | **PASA** |
| H20b (cuarto de hora, pago 87 %) | 2 174 (6,1) | 54,90 % [52,69 %] | +0,024 [−0,019; +0,068] | 9 de 14 | no pasa |

Mes a mes (H20a): 61,6 / 56,0 / 52,2 / 55,0 / 61,1 / 51,8 / 53,2 / 56,3 / 61,2 / 53,1 / 59,7 / 58,8 /
58,6 / 58,7 % (2025-09 → 2026-10). Latencia del clic 0 / 5 / 10 / 15 s: 58,9 / 59,2 / 57,6 / 55,8 %.

**Selectividad (informativo):** al operar solo cuando la probabilidad del modelo alcanza un umbral,

| Umbral | 2025-09 → 2026-10 | Verificación 2024-07 → 2025-08 (mismo esquema mensual, periodo ya usado) |
|---|---|---|
| todas | 57,60 % (22 129) | 56,92 % (28 160) |
| p ≥ 0,58 | 60,15 % (9 640) | 58,49 % (12 026) |
| **p ≥ 0,60** | **62,53 %** [61,10 %] (5 185), EV +0,135 | **59,71 %** [58,21 %] (4 494), EV +0,096 |
| p ≥ 0,62 | 62,58 % (1 754) | 61,68 % (2 254) |

Con p ≥ 0,60 las señales se concentran en algunos meses (en 2026-01 y 2026-04/05/06 no hubo ninguna: la
calibración de esos modelos no llegó a 0,60). De los meses con ≥ 100 señales, todos quedaron entre 57 y
66 %. Hipótesis nueva, sin decidir nada aquí: Estudio 21.

**Verificación del «efecto cuarto de hora»:** en los Estudios 19 y 20 las velas alineadas al cuarto de hora
quedaron por debajo del total, pero la comparación mezclaba dos cosas. Con pago 87 % el filtro de EV admite
señales de menor probabilidad. Con la misma regla, la diferencia casi desaparece:

| Regla | Periodo | Alineadas | Resto |
|---|---|---|---|
| pago 85 % | 2025-09 → 2026-10 | 56,6 % (1 279) | 57,7 % (18 539) |
| pago 85 % | 2024-07 → 2025-08 | 56,6 % (1 702) | 56,9 % (24 353) |
| pago 87 % | 2024-07 → 2025-08 | 55,9 % | 56,0 % |

Conclusión: no hay un efecto especial del cuarto de hora. El modo `--cuarto 1` pierde sobre todo porque
tiene 15 veces menos señales, no porque esas velas sean peores.

## Estudio 21 — umbral de confianza p ≥ 0,60 con el modelo congelado (pre-registro, 2026-10-27, ANTES de ver datos posteriores al 2026-10-25)

**Origen:** Estudio 20, parte informativa. Con p ≥ 0,60 se obtuvo 62,53 % (2025-09 → 2026-10) y 59,71 %
(2024-07 → 2025-08), es decir, menos señales y más acierto en los dos periodos.

**Diseño:**
- **Modelo:** el congelado `BTCUSDT-anticipada-k50-L10-35b764` (SHA-256 5ebfa485…), sin reentrenar.
- **Etiqueta:** la de H16b (aviso en el segundo 50, clic a +10 s, contrato de 1 min).
- **Datos:** velas de 1 s y 1 min de Binance del 2026-10-26 al 2027-01-18, los mismos de la confirmación
  del Estudio 16.
- **Política:** EV ≥ 0,02 y además probabilidad de la dirección ≥ 0,60; pago 85 %, empate reembolsado.

**Hipótesis H21 (familia de 1, α = 0,05). Criterios (todos):**
1. ≥ 200 operaciones;
2. p binomial unilateral < 0,05 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. límite inferior del IC 95 % del EV (bootstrap por semanas) > 0.

**Declarado de antemano:** la meta del usuario (60 %) se informa aparte (¿acierto puntual ≥ 60 %? ¿límite
inferior ≥ 58 %?), pero **no** decide la hipótesis.

**Solo informativo:** modo cuarto de hora con pago 87 % (muestra demasiado pequeña para decidir) y
latencias 0 / 5 / 15 s.

**Consecuencia:** la demo gana la opción `--umbral 0.60` desde ya, **solo como práctica**. Si H21 pasa, el
umbral queda como la forma recomendada de usar la demo.

**Nota de procedimiento (2026-12-06, código escrito ANTES de abrir el registro; sin mirar ningún acierto):**
`tbot research study21` (`research/confirmacion_btc.py`): las mismas señales registradas de H16b con probabilidad
≥ 0,60; acierto sin empates; empate = 0 en el EV; «límite inferior del IC 95 %» = cuantil 2,5 % del EV medio
remuestreando semanas ISO (10 000 veces, semilla 21); Wilson bilateral 95 %; α = 0,05. La meta del 60 % y el cuarto de
hora con pago 87 % (señales del registro con `cuarto_hora` y EV87 ≥ 0,02) se informan aparte. Las latencias 0 / 5 / 15 s
no salen del registro (que solo guarda la de 10 s); si se quieren, se calculan aparte, después, como informativas.

## Estudio 22 — estrategias de comunidades de binarias (Brasil, Rusia, Asia, bots de GitHub), desarmadas y probadas mes a mes (pre-registro, 2026-10-27, ANTES de calcular nada)

**Origen:** pedido del usuario (2026-10-27): investigar cómo «aciertan» los canales que envían señales todos
los días. Un investigador reunió las reglas exactas de unas 40 estrategias (catálogo local en
`data/raw/senales_terceros/CATALOGO_ESTRATEGIAS.md`; fuentes: blogs y PDF brasileños, repositorios de bots
de IQ Option / Pocket Option, smart-lab.ru, winoptionweb). Se descartan las que no tienen regla escrita,
las que repintan (ZigZag, fractales, Super Signals) y las de índices sintéticos.

**Convenciones:**
- color de la vela = signo de cierre − apertura (doji = 0);
- cuadrante = bloque de 5 velas de 1 min alineado al reloj (minuto % 5 = 0 → posición 1);
- entrada en la apertura de la vela objetivo y salida en su cierre (aproximación optimista: el clic real
  llega después);
- solo se opera si existen todas las velas que la regla mira y la vela objetivo es la inmediata siguiente
  en el reloj;
- se mide la **primera entrada (G0)**; el ciclo con gale se informa aparte.

**Instrumentos y datos:** BTC/USDT (Binance contado, 1 min); EUR/USD, GBP/USD, USD/JPY y XAU/USD (HistData,
1 min, precio bid).

**Periodo principal:** 2025-09-01 → 2026-10-25, mes a mes. **Informativo:** 2021-01 → 2025-08.

**Reglas (20 por instrumento; 100 hipótesis, Holm α = 0,05):**
- *Cuadrantes (1 min):*
  - MHI1, MHI2 y MHI3 minoría: posiciones 3–5 del cuadrante anterior → contra la mayoría en la posición
    1 / 2 / 3;
  - MHI1, MHI2 y MHI3 mayoría: a favor;
  - Milhão mayoría y minoría: las 5 velas del cuadrante anterior → posición 1;
  - Vituxo mayoría: posiciones 1–3 del anterior → posición 3;
  - Torres Gêmeas: posición 5 = color de la 1 del mismo cuadrante;
  - Três Vizinhos: posición 4 = color de la 3;
  - Padrão 23: posición 2 = color de la 1;
  - Melhor de 3: mayoría de las posiciones 2–4 del anterior → posición 3;
  - 3x1: minoría de las posiciones 1–3 → posición 5;
  - C3: posición 1 = color de la posición 1 del anterior;
  - Moonwalker: posición 1 = opuesto de la posición 3 del anterior;
  - «3 velas» de Bullex: en la posición 1, si las 3 velas anteriores son iguales → contra.
- *Indicadores (1 min, se evalúa la vela siguiente a la señal):*
  - SMA3/SMA8 + 3 cierres seguidos (bot de Pocket Option);
  - EMA20/EMA50 + RSI14 con zona neutra y filtro de rango (bot de Pocket Option);
  - EMA5/EMA20 + RSI14 > 50 (guías de Quotex).

Si alguna vela mirada es doji, no se opera.

**Hipótesis aparte (3 por instrumento, en la misma familia de Holm, que queda en 115):**
- Bollinger (20, 2) con reversión, vencimiento 3 min, solo 21–24 UTC (smart-lab);
- catalogación por horario (D = 10 días, horarios con ≥ 80 % de un color → al día siguiente);
- Turn Over: vela de 15 min de `:45` → contra en la de `:00`, vencimiento 15 min.

**Criterio para que una regla «funcione» (todos):**
1. ≥ 300 operaciones en el periodo principal;
2. acierto G0 (sin dojis) con p de Holm < 0,05 frente a 54,05 % (pago 85 %);
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 60 % de los meses.

**Solo informativo:**
- acierto con doji contado como pérdida;
- ciclo con 2 gales (apuestas 1 / 2,18 / 4,74) y su EV;
- placebo con la misma regla desplazada 1–4 minutos (sin alineación al reloj);
- el periodo 2021–2025.

**Expectativa declarada:** ~50 % en todas. Los catálogos de estas comunidades reconocen que sus patrones
dan cerca del 50 % a largo plazo. Si alguna mayoría de BTC supera el 50 %, se esperará que lo explique la
continuación ya conocida (`clpos`, Estudio 16), no la posición en el reloj.

**Consecuencia:** lo que pase se tratará como hipótesis nueva solo para datos posteriores al 2026-10-25,
con pre-registro propio. Lo que no pase se documenta en docs/06 como desarmado.

## Estudio 23 — auditoría de canales de señales de Telegram con precios reales (pre-registro, 2026-10-27, ANTES de cruzar ninguna señal con precios)

**Origen:** pedido del usuario: «ingresa a una plataforma donde envíen trading todos los días, busca su lógica,
su patrón». Un investigador leyó, sin cuenta, las vistas web públicas de unos 70 canales de Telegram
(`t.me/s/<canal>`) y extrajo 55 887 señales a CSV (`data/raw/senales_terceros/`; informe en `INFORME.md` de
esa carpeta). Las 33 186 que no son OTC se pueden cruzar con precios reales.

**Qué se mide:** si las señales, tal como se publicaron **antes** de la hora de entrada, aciertan más que el
azar y más que el equilibrio con pago del 85 %.

**Reglas de lectura (fijas):**
- **Zona horaria:**
  - la declarada por el canal;
  - si no la declara y es brasileño: UTC−3 (Brasil no tiene horario de verano desde 2019);
  - si no: la que el investigador anotó como inferida.
- **Fecha de entrada:**
  - si el texto trae la fecha completa, se usa esa;
  - si trae día/mes sin año, se toma el año que deja la fecha más cerca de la publicación;
  - si trae solo la hora, se toma la primera vez que llega esa hora local **después** de la publicación.
- **Solo cuentan las señales publicadas antes de la hora de entrada.** Las publicadas después (resultados
  «a posteriori») se excluyen y se cuentan aparte.
- **binomo_vip_ind** («Entry time: Now»): entrada al inicio del minuto siguiente a la publicación,
  vencimiento 5 min.
- **Resultado:** precio de apertura de la vela de 1 min de la hora de entrada contra el cierre de la última
  vela del vencimiento (HistData, bid, 1 min). Cuenta como empate si es igual. Se exige que existan las
  velas de inicio y de fin.
- **Pares:** los que HistData publica. Solo se mide la primera entrada (G0). El gale se informa aparte.

**Hipótesis:** una por canal con ≥ 300 señales verificables (Holm sobre los canales). Para cada canal:
- **H23-azar:** acierto G0 > 50 % (p de Holm < 0,05);
- **H23-rentable:** límite inferior de Wilson 95 % > 54,05 %.

**Informativo:**
- acierto declarado por el canal frente al medido en las mismas señales: ¿cuántas marcan «WIN» cuando el
  precio dice pérdida?
- acierto con otras zonas horarias (de −5 a +1 h respecto de la usada), como control: si el canal dice la
  verdad sobre su hora, el máximo debería caer en la hora usada;
- canales con menos de 300 señales.

**Expectativa declarada:** ~50 % en todos. El acierto que publican sale de la martingala (G1/G2) y de
editar los resultados.

**Nota de implementación (2026-10-27, antes de cruzar precios):**
- si una señal no trae vencimiento, se usa el vencimiento más frecuente que declara ese mismo canal
  (afecta sobre todo a VIPBinary_signals: 894 de 943 sin vencimiento, listas en marcas de 5 min; los 49 que
  lo declaran dicen 5 min);
- los pares sin datos en HistData (cripto de Quotex, CHFNZD) se cuentan como no verificables.

**Resultado del Estudio 22 (commit de la corrección del ítem 42, aplicado mecánicamente; `results/estudio22/resultado.json`).**
Periodo 2025-09 → 2026-10, 5 instrumentos, 115 hipótesis: **ninguna pasa** (todas con p de Holm = 1).

| Familia | Reglas × instrumentos | Operaciones | Acierto G0 (mín. / mediana / máx.) | 2021–2025 (mediana) | Ciclo con 2 gales |
|---|---|---|---|---|---|
| Cuadrantes (MHI, Milhão, Torres, Padrão 23, C3…) | 85 | 6,57 millones | 48,9 / **50,0** / 51,3 % | 50,0 % | acierta 84,5–88,8 %, **EV −0,13 a −0,51** |
| Placebo (las mismas reglas sin alinear al reloj) | — | — | mediana 50,0 % | — | — |
| Indicadores de bots (SMA3/8, EMA20/50+RSI, EMA5/20+RSI) | 15 | 978 418 | 47,6 / 48,9 / 50,0 % | 48,9 % | EV −0,24 a −0,54 |
| Catalogación por horario (≥ 80 % en 10 días → día siguiente) | 5 | 195 307 | 50,0 / 51,1 / 51,5 % | 51,1 % | EV −0,19 a −0,45 |
| Turn Over (15 min) | 5 | 37 241 | 51,1 / 51,6 / 52,4 % | 51,9 % | — |
| Bollinger con reversión, 3 min, 21–24 UTC | 5 | 16 098 | 53,3 / 54,6 / **55,6 %** (GBP/USD) | 54,7 % | — |

**Lectura:**
- La posición en el reloj no aporta nada: las reglas alineadas y el placebo dan lo mismo (50,0 %).
- El «85–89 %» que anuncian sale del gale, y con gale se pierde entre 13 y 51 centavos por ciclo.
- La catalogación elige horarios que acertaron ≥ 80 % en 10 días; al día siguiente aciertan ~51 %.
- **Única pieza con información:** la reversión nocturna de Bollinger en divisas (54,6–55,6 % en 2025–2026 y
  54,7–57,6 % en 2021–2025). Pero:
  - con el empate contado como pérdida (contrato digital) baja a 51,5–52,8 %;
  - los datos son solo bid y a esas horas el diferencial del bróker es mayor;
  - se debilita (GBP/USD: 57,6 % → 55,6 %).

  Queda como candidata (P10 en docs/08). Solo se probaría con un pre-registro propio, datos nuevos y el pago
  y la regla de empate reales del intermediario a esas horas.

## Estudio 24 — ¿ETH o BTC/USDC se adelantan unos segundos a BTC/USDT? (pre-registro, 2026-10-27, ANTES de descargar sus velas de 1 s)

**Origen:** informe de microestructura del 2026-10-27 (local, `data/raw/senales_terceros/MICROESTRUCTURA.md`):
- entre mercados de cripto, el que lidera explica parte del retorno del rezagado en segundos (Albers y
  otros, 2021);
- el régimen de comisiones decide qué par de BTC lidera dentro de Binance.

El Estudio 3 miró ETH y el perpetuo a escala de minutos, sin resultado. Aquí se mira **dentro del minuto,
hasta el segundo 49**, que es lo que el aviso del segundo 50 puede usar.

**Variables nuevas** (último precio antes de t + 50 s, igual que el Estudio 16; normalizadas con la
volatilidad de 60 min de BTC de la vela anterior):
- **ETH/USDT:** retornos de 5, 10 y 20 s, y su diferencia con los de BTC/USDT en esas mismas ventanas;
- **BTC/USDC:** diferencia de precio con BTC/USDT (en pb) en el segundo 49, su cambio en 10 s, y la
  diferencia de retornos de 10 s.

**Hipótesis (Bonferroni α = 0,025):**
- **H24a:** H16b + variables de ETH;
- **H24b:** H16b + variables de BTC/USDC.

**Diseño:**
- el mismo GBM, la misma semilla, la etiqueta de H16b (clic +10 s) y la política (EV ≥ 0,02, pago 85 %);
- repetición mensual con 12 meses de entrenamiento (Estudio 20);
- **desarrollo:** 2024-07 → 2025-08;
- **verificación:** 2025-09 → 2026-10-25.

**Criterios (cada hipótesis, todos):**
1. desarrollo: mejora media del log-loss por minuto > 0, con límite inferior del IC 97,5 % (bootstrap por
   semanas) > 0;
2. desarrollo: EV por operación de la política ≥ el del modelo base;
3. verificación: mejora del log-loss > 0 (puntual) y EV ≥ el del base.

**Consecuencia:** si pasa, un modelo congelado nuevo con los 12 meses hasta el 2026-10-25 y confirmación
con 2026-10-26 → 2027-01-18. Si no pasa, se documenta como desarmado.

**Resultado del Estudio 23 (aplicado mecánicamente; `results/estudio23/resultado.json`).** La primera ejecución
se detuvo antes de calcular nada (zona horaria vacía leída como NaN); se corrigió la comprobación.

| Canal (idioma, años) | Señales verificables publicadas antes de la entrada | Acierto G0 medido [lím. inf.] | Declarado por el canal: G0 / con gale | «WIN» declarado que el mercado real contradice |
|---|---|---|---|---|
| gotraderssinaisfree (pt, 2024–26) | 8 295 | 49,3 % [48,2] | sin resultados | — |
| mestredossinaiis (pt, 2021–23) | 6 316 | 50,9 % [49,6] | 58,8 % / 86,8 % | 36,5 % |
| Tigers_Iqoption, lista gratuita (pt, 2022–23) | 1 916 | 49,2 % [46,9] | 54,2 % / 83,5 % | 51,0 % |
| Unidos (pt, 2025–26) | 1 397 | 51,5 % [48,9] | sin resultados | — |
| sinaisOBM5 (pt, 2020) | 1 190 | 49,5 % [46,7] | 53,9 % / 90,0 % | 48,4 % |
| sinaistraderpassos (pt, 2021–22) | 859 | 48,5 % [45,2] | 49,9 % / 91,4 % | 19,7 % |
| binomo_vip_ind (en, 2025) | 320 | 45,3 % [40,0] | sin resultados | — |
| PocketSignalsM1, fxrealbot, quotexsignals2814 | 89–117 cada uno | 42,7–53,2 % | 49–68 % / 77–99 % | 36–48 % |

**Veredicto:**
- **H23-azar y H23-rentable: ningún canal pasa** (8 evaluados, Holm).
- Con 20 000 señales publicadas por adelantado, el acierto real de la primera entrada es el de una moneda
  al aire (49–51 %). El «83–99 %» que anuncian es el acierto **con gale**.
- **Control de zona horaria:** con cualquier desplazamiento de −5 a +1 h, todos siguen entre 47 y 53 %. No
  hay una hora «correcta» escondida que les dé ventaja.
- Tigers publicó 9 372 de sus 11 472 señales **después** de la hora de entrada (las «premium», ya con
  resultado); VIPBinary, 875 de 943.
- Los «WIN» declarados no concuerdan con el mercado real en el 20–51 % de los casos. Los precios de otra
  fuente explican parte del desacuerdo; un 50 % equivale a no tener relación con el mercado (precio propio
  del bróker o resultado inventado).

**Resultado del Estudio 24 (commit e09beae, aplicado mecánicamente; `results/estudio24/resultado.json`).**

| Hipótesis | Periodo | Mejora del log-loss [IC 97,5 %] | Acierto base → nuevo | EV base → nuevo | Veredicto |
|---|---|---|---|---|---|
| H24a (+ ETH) | desarrollo | +0,00024 [+0,00011; +0,00037] | 56,92 → 56,59 % | +0,049 → +0,043 | **no pasa** (criterios 2 y 4) |
| | verificación | +0,00030 [+0,00018; +0,00042] | 57,83 → 57,05 % | +0,063 → +0,050 | |
| H24b (+ BTC/USDC) | desarrollo | +0,00007 [−0,00003; +0,00015] | 56,92 → 56,87 % | +0,049 → +0,048 | **no pasa** |
| | verificación | +0,00015 [+0,00004; +0,00025] | 57,83 → 57,09 % | +0,063 → +0,051 | |

**Lectura:** los segundos de ETH contienen un poco de información (el log-loss mejora en los dos periodos),
pero repartida en minutos de poca confianza. Al sumarla, el modelo dispara más señales mediocres y el acierto
de la política baja. El base del Estudio 24 (57,83 %) difiere del Estudio 20 (57,60 %) porque exige que
existan también los segundos de ETH y de USDC (misma muestra para comparar).

## Estudio 25 — reversión nocturna (Bollinger 20, 2; 3 min; 21–24 UTC) en 24 pares que el Estudio 22 no usó (pre-registro, 2026-10-27, ANTES de calcularla en esos pares)

**Origen:** en el Estudio 22, la única regla de comunidades con algo de información fue la de smart-lab.ru:
- 54,6–55,6 % en EUR/USD, GBP/USD y USD/JPY (2025–2026), sin pasar la corrección de Holm;
- 54,7–57,6 % en 2021–2025.

Para no reutilizar los mismos mercados, se prueba en pares distintos: es una réplica fuera de muestra
*entre mercados*.

**Pares (24, fijos):** AUDCAD, AUDCHF, AUDJPY, AUDNZD, AUDUSD, CADCHF, CADJPY, CHFJPY, EURAUD, EURCAD, EURCHF,
EURGBP, EURJPY, EURNZD, GBPAUD, GBPCAD, GBPCHF, GBPJPY, GBPNZD, NZDCAD, NZDCHF, NZDJPY, NZDUSD, USDCAD. Datos:
HistData de 1 min, bid (`data/raw/histdata_pares/`).

**Periodo:** 2025-09-01 → 2026-10-23 (último día publicado).

**Regla (idéntica al código del Estudio 22, `indicator_rules`):**
- al cierre de la vela s, entre las 21:00 y las 23:59 UTC: si el cierre está por encima de la banda superior
  de Bollinger (20, 2) → PUT; si está por debajo de la inferior → CALL;
- resultado = apertura de s + 1 contra cierre de s + 3;
- una operación a la vez.

**Hipótesis H25 (una, con todos los pares juntos). Criterios (todos):**
1. ≥ 1 000 operaciones;
2. p binomial unilateral < 0,05 frente a 54,05 % (pago 85 %, empate reembolsado);
3. límite inferior de Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 60 % de los meses.

**Declarado de antemano:**
- se informa también el acierto con el empate contado como pérdida (contrato digital) y por par, por hora y
  frente al azar (50 %);
- de noche, en pares poco líquidos, los precios bid de HistData pueden tener ruido de cotización que imita
  la reversión. Por eso, aunque pase, **solo** se llevaría a la demo tras comprobar en la plataforma el pago
  y la regla de empate a esas horas (16:00–19:00 en Bogotá).

**Expectativa:** si el efecto es real, ~54–55 %; es decir, cerca del equilibrio y probablemente **no** rentable.

**Resultado de H25 (commit del código del Estudio 25, aplicado mecánicamente; `results/estudio25/resultado.json`).**
Con los criterios pre-registrados, **PASA**:
- 71 438 operaciones; acierto **57,30 %** [56,93 %]; EV +0,058;
- los 14 meses con EV > 0;
- con el empate contado como pérdida, 54,96 %.

**Pero la advertencia declarada de antemano se confirma.** Las dos direcciones no se comportan igual:

| Momento | CALL (precio bajo la banda) | PUT (sobre la banda) |
|---|---|---|
| 0–5 min después de las 17:00 de Nueva York (cierre diario, el diferencial se abre) | **75,5 %** | 62,0 % |
| 5 min antes de las 17:00 | 21,9 % | 79,5 % |
| A más de 60 min del cierre | **61,6 %** | 53,2 % |

Una reversión de verdad sería parecida en las dos direcciones. Con precios solo bid, cuando el diferencial
se abre el bid «cae» sin que el mercado se mueva, y vuelve cuando se cierra. Eso regala aciertos a las CALL.
**No se puede declarar operable** con datos bid.

### Verificación de H25 con precio medio (pre-registro, 2026-10-27, ANTES de descargar los ticks)

- **Datos:** ticks de HistData (bid y ask) de los 6 pares con mayor acierto en H25 (EURGBP, EURCHF, EURAUD,
  GBPCAD, CHFJPY, EURJPY) y de los meses 2026-04 → 2026-09. Con ellos se construyen velas de 1 min con el
  **precio medio** (bid + ask) / 2; se usa el último tick de cada minuto.
- **Regla:** la misma de H25, sobre esas velas.
- **Criterio (todos):**
  1. acierto con precio medio > 54,05 % con límite de Wilson > 54,05 %;
  2. diferencia entre CALL y PUT < 5 puntos.

  Si no se cumple, H25 se declara **artefacto del precio bid** y P10 se descarta.
- **Informativo:** el mismo cálculo con el bid de los ticks, para comprobar que reproduce lo de las velas de
  HistData.

## Estudio 26 — aviso anticipado con umbral de confianza en otras monedas (pre-registro, 2026-10-27, ANTES de descargar sus velas de 1 s)

**Origen:**
- en BTC, filtrar por confianza (p ≥ 0,60) subió el acierto a 60–62 % (Estudio 20, informativo);
- en el Estudio 13 (modelo sin anticipación, entrada al cierre), XRP, SOL y DOGE mostraron el mismo patrón
  al exigir más EV (XRP 62,9 % con EV ≥ 0,12; SOL 61,7 %; DOGE 61,0 %), y ETH 58,1 %. BNB y ADA casi no
  tenían señales de alta confianza.

Elegir estas 4 monedas usa lo visto en el Estudio 13 (periodo 2022–2025); la prueba es en 2025-09 → 2026-10,
que el Estudio 13 no tocó.

**Monedas (fijas):** XRP/USDT, SOL/USDT, ETH/USDT y DOGE/USDT (Binance contado).

**Modelo:** la receta de H16b para cada moneda, sin cambiar nada:
- `FEATURES` de sus velas de 1 min y bloque parcial de sus velas de 1 s hasta el segundo 49;
- etiqueta: último precio antes de t + 60 s contra último precio antes de t + 120 s;
- GBM con la misma semilla;
- repetición mensual 2025-09 → 2026-10-25, con 12 meses de entrenamiento y 20 % de calibración (Estudio 20).

**Política:** EV ≥ 0,02 (pago 85 %) **y** probabilidad de la dirección ≥ 0,60.

**Hipótesis (una por moneda; Bonferroni α = 0,0125). Criterios (todos):**
1. ≥ 300 operaciones;
2. p binomial < 0,0125 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 60 % de los meses con operaciones;
5. **robustez contra el «rebote» del último precio:** en monedas de precio bajo, el último precio salta entre
   compra y venta. Con la etiqueta recalculada usando el **promedio de los 5 últimos cierres de 1 s** antes
   de t + 60 y de t + 120, el acierto en las mismas operaciones debe seguir > 54,05 %.

**Informativo:**
- todas las señales sin umbral;
- el tamaño relativo del tic de precio de cada moneda;
- un selector conjunto (cuántas señales al día suman las 4 monedas + BTC).

**Consecuencia:** lo que pase se confirmará con modelos congelados y datos posteriores al 2026-10-25 (nuevo
pre-registro). Solo demo.

**Nota de implementación (antes de descargar):** la etiqueta de H16b redondea con el tic de BTC (0,01 USD). En
cada moneda se usa su propio tic de Binance (XRP 0,0001; SOL 0,01; ETH 0,01; DOGE 0,00001). Con el de BTC,
casi todos los minutos de XRP y DOGE quedarían como empate.

**Resultado de la verificación con precio medio (`results/estudio25/verificacion_precio_medio.json`): PASA.**

| Precio | Operaciones | Acierto [lím. inf.] | Empate = pierde | CALL | PUT |
|---|---|---|---|---|---|
| **Medio** (ticks bid + ask) | 7 640 | **59,78 %** [58,66 %] | 58,08 % | 60,6 % | 59,0 % |
| Bid de los ticks | 7 500 | 59,96 % | 57,04 % | 62,0 % | 58,0 % |

**Lectura:**
- La asimetría se debía al bid; con precio medio, la reversión nocturna es simétrica y se mantiene.
- Hay dos límites:
  1. los 6 pares se eligieron por ser los mejores del Estudio 25 (sesgo de selección);
  2. se supuso entrada en la apertura exacta de la vela siguiente.

## Estudio 27 — reversión nocturna en divisas: operatividad con clic humano y los 24 pares (pre-registro, 2026-10-27, ANTES de descargar más ticks)

**Diseño:**
- **Datos:** ticks de HistData (precio medio) de los 24 pares del Estudio 25, 2026-04 → 2026-09.
- **Regla:** la de H25, con dos cambios:
  - la señal se conoce al cierre de la vela s (último tick antes de s + 60 s);
  - **la entrada es el precio medio del último tick antes de s + 60 s + L** (L = demora del clic), y el
    vencimiento es exactamente 3 min después de la entrada (último tick antes de entrada + 180 s).
- **Hipótesis (Bonferroni α = 0,025):**
  - **H27a:** L = 5 s;
  - **H27b:** L = 10 s.
- **Criterios (cada una, todos):**
  1. ≥ 1 000 operaciones;
  2. p < 0,025 frente a 54,05 % (pago 85 %);
  3. Wilson 95 % > 54,05 %;
  4. EV > 0 en ≥ 5 de los 6 meses;
  5. CALL y PUT a menos de 5 puntos entre sí.
- **Informativo:**
  - L = 0, 2, 20 y 30 s;
  - el acierto con el empate contado como pérdida;
  - los equilibrios con pagos del 70, 75 y 80 % (57,1 %; 57,1 %; 55,6 %) — de noche las plataformas suelen
    bajar el pago;
  - acierto por par y por hora.
- **Confirmación (si pasa):** las mismas reglas con los ticks de 2026-10-26 → 2027-01-18 en cuanto HistData los
  publique (sale cada mes), una sola vez.
- **Condición para la demo:** que el usuario confirme en su plataforma que esos pares se pueden operar sin
  OTC entre las 16:00 y las 19:00 de Bogotá, con vencimiento de 3 min, y el pago real a esas horas.

**Nota de implementación del Estudio 27 (antes de descargar):** un precio de entrada o de salida solo vale si su
último tick tiene ≤ 60 s de antigüedad; si no, la operación no se cuenta. La señal se calcula con velas de 1 min
del precio medio, construidas con los mismos ticks.

**Resultado del Estudio 26 (commit 83d434e, aplicado mecánicamente; `results/estudio26/resultado.json`).**

| Moneda | Con p ≥ 0,60: operaciones | Acierto [lím. inf.] | Etiqueta robusta | Sin umbral (robusta) | Veredicto |
|---|---|---|---|---|---|
| **ETH/USDT** | 653 | **58,80 %** [54,97 %], EV +0,087 | 60,62 % | 54,80 % (55,13 %) | **PASA** |
| XRP/USDT | 0 (la probabilidad máxima fue 0,576) | — | — | 54,75 % (54,43 %) | no pasa |
| SOL/USDT | 0 (máx. 0,578) | — | — | 54,35 % (54,54 %) | no pasa |
| DOGE/USDT | 0 | — | — | 51,44 % (51,80 %) | no pasa |

**Lectura:**
- Con aviso anticipado y clic a +10 s, el modelo de las otras monedas casi nunca está seguro. El 62,9 % de XRP
  del Estudio 13 venía de entrar justo al cierre.
- ETH pasa, pero con pocas señales (653 en 14 meses). Hipótesis para confirmar con modelo congelado y datos
  nuevos.

**Resultado del Estudio 27 (commit 8d2abb4, aplicado mecánicamente; `results/estudio27/resultado.json`).**
24 pares, precio medio de ticks, 2026-04 → 2026-09:

| Hipótesis | Clic | Operaciones | Acierto [lím. inf.] | Empate = pierde | CALL / PUT | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|---|---|
| **H27a** | +5 s | 31 195 | **57,58 %** [57,03 %] | 56,15 % | 58,1 / 57,1 % | 6 de 6 | **PASA** |
| **H27b** | +10 s | 31 166 | **57,17 %** [56,61 %] | 55,71 % | 57,6 / 56,7 % | 6 de 6 | **PASA** |

**Informativo:**
- **Por clic:** 0 s 59,5 %; 2 s 58,0 %; 20 s 56,4 %; 30 s 55,8 %.
- **Por hora (UTC, clic +10 s):** 21 h 54,2 %; **22 h 62,3 %**; 23 h 54,8 %. De abril a septiembre (horario de
  verano de Nueva York), 22 UTC es una hora después del cierre de Nueva York, es decir, las 17:00 de Bogotá.
- **Mejores pares (clic +10 s):** GBPCAD 61,9 %, EURCHF 61,4 %, CADCHF 60,1 %, EURAUD y EURGBP 59,0 %.
  Peores: NZDUSD 53,3 %, NZDCAD 54,4 %.
- **Equilibrio según el pago:** 80 % → 55,6 % (rentable); 75 % → 57,1 % (justo); 70 % → 58,8 % (no).
- **Señales:** unas 200 por día hábil entre los 24 pares.

**Advertencias:**
- Es precio medio de HistData. Cada plataforma tiene su propio precio, y de noche su diferencial y su pago
  pueden ser peores.
- La confirmación con datos posteriores al 2026-10-25 sigue pendiente (pre-registrada).

## Estudio 28 — reversión nocturna en invierno: ¿ventana UTC fija o anclada al cierre de Nueva York? (pre-registro, 2026-10-28, ANTES de descargar los ticks de invierno)

**Origen:**
- el Estudio 27 usó solo meses de verano en Nueva York (2026-04 → 2026-09), con el cierre de las 17:00 NY a
  las 21:00 UTC. La mejor hora fue la siguiente al cierre (22 UTC, 62,3 %);
- el 2026-11-01 Nueva York pasa a invierno: el cierre queda a las 22:00 UTC (las 17:00 en Bogotá). La
  bitácora del 2026-10-28 propuso esta prueba.

**Datos:** ticks de HistData (precio medio), los mismos 24 pares, **2025-11 → 2026-03** (invierno en Nueva
York; meses no usados en los Estudios 25 y 27 con precio medio).

**Regla:** la de H27b (Bollinger 20, 2 sobre velas de 1 min de precio medio; reversión; clic a +10 s;
vencimiento 3 min desde la entrada; una operación a la vez). Solo cambia la ventana horaria.

**Hipótesis (Bonferroni α = 0,025):**
- **H28a:** ventana fija de 21:00 a 23:59 UTC (la actual);
- **H28b:** ventana anclada a Nueva York: de las 17:00 a las 19:59 hora de Nueva York (en invierno, de 22:00 a
  00:59 UTC).

**Criterios (cada una, todos):**
1. ≥ 1 000 operaciones;
2. p < 0,025 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 4 de los 5 meses;
5. CALL y PUT a menos de 5 puntos.

**Regla de decisión para el modo en vivo (fijada ahora):**
- si H28b pasa y su acierto es ≥ al de H28a, la ventana se ancla a Nueva York: **de las 17:00 a las 19:59
  NY**, es decir, de 16:00 a 18:59 en Bogotá en verano y de 17:00 a 19:59 en invierno;
- si no, se mantiene la ventana UTC.

**Informativo:**
- acierto por hora contada desde el cierre de Nueva York, juntando verano e invierno;
- acierto según la volatilidad del día anterior (por encima o por debajo de la mediana), de la bitácora.

**Resultado del Estudio 28 (commit 9592c1a, aplicado mecánicamente; `results/estudio28/resultado.json`).**
Invierno de Nueva York, 2025-11 → 2026-03, 24 pares, precio medio de ticks, clic a +10 s:

| Hipótesis | Ventana | Operaciones | Acierto [lím. inf.] | CALL / PUT | Veredicto |
|---|---|---|---|---|---|
| **H28a** | 21:00–23:59 UTC (fija) | 26 832 | **56,79 %** [56,20 %] | 57,3 / 56,3 % | **PASA** |
| H28b | 17:00–19:59 Nueva York | 28 472 | 55,37 % [54,79 %] | 55,1 / 55,7 % | pasa |

**Decisión según la regla fijada de antemano:** la ventana del modo en vivo queda en **UTC fija**, es decir, de
**16:00 a 18:59 en Bogotá todo el año** (Colombia no cambia de hora). La ventaja **no** se ancla al cierre de
Nueva York.

**Informativo:**
- **Acierto por hora:**

  | Estación | 17:00 NY | 18:00 NY | 19:00 NY |
  |---|---|---|---|
  | Invierno | 61,7 % (= 22 UTC) | 54,5 % | 51,4 % |
  | Verano | 54,5 % | 62,3 % (= 22 UTC) | 54,8 % |

  La hora fuerte es **siempre las 22 UTC (17:00 en Bogotá)**, en las dos estaciones.
- **Volatilidad del día anterior:** alta 55,1 %, baja 55,6 %; no cambia nada.

## Estudio 29 — confirmación de la reversión nocturna con datos nuevos (pre-registro, 2026-10-28, ANTES de existir los datos)

**Datos:** ticks de HistData (precio medio) del 2026-10-26 al 2027-01-18, de los 24 pares, en cuanto HistData
los publique (sale cada mes). Se evalúa **una sola vez**, con todo el periodo.

**Regla:** la de H27b/H28a (ventana 21–24 UTC, Bollinger 20, 2; reversión; clic a +10 s; vencimiento de 3 min;
una operación a la vez). El código es `study28.pair_rows` con la ventana H28a, sin cambios.

**Hipótesis (Holm α = 0,05):**
- **H29a:** toda la ventana 21:00–23:59 UTC;
- **H29b:** solo la hora fuerte, 22:00–22:59 UTC. Es *post hoc* de los Estudios 27 y 28, por eso se confirma aquí.

**Criterios (cada una):**
1. ≥ 500 operaciones (H29a) / ≥ 200 (H29b);
2. p de Holm < 0,05 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. CALL y PUT a menos de 5 puntos.

**Informativo:** el diario del modo en vivo (precio de Deriv y clics reales del usuario) se compara con lo que
dice HistData para los mismos minutos.

## Estudio 30 — ¿la reversión de Bollinger funciona en otras horas y en otros mercados? (pre-registro, 2026-10-28, ANTES de calcularla fuera de 21–24 UTC y fuera de divisas)

**Origen:** el pedido del usuario de buscar más piezas como la reversión nocturna (Estudios 27 y 28). Hasta
hoy la regla solo se midió entre las 21 y las 24 UTC. Su explicación (poca liquidez) predice que podría
aparecer en otras horas tranquilas (sesión asiática) y no en las horas de mucha liquidez (Londres y Nueva
York).

**Regla:** la de H27b/H28a, sin cambiar nada salvo la hora y el mercado: Bollinger (20, 2) sobre velas de 1 min
de precio medio, reversión, clic a +10 s, vencimiento 3 min desde la entrada, una operación a la vez por
instrumento.

**Datos:**
- **Divisas:** ticks de HistData ya descargados (24 pares, 2025-11 → 2026-09, 11 meses).
- **Otros mercados:** ticks de HistData de oro (XAUUSD) y S&P 500 (SPXUSD) del mismo periodo, y BTC/USDT
  con velas de 1 s de Binance (precio negociado; el tic de BTC es despreciable).

**Hipótesis (24, Holm α = 0,05):**
- **Parte A (21):** divisas, cada hora UTC de 0 a 20 por separado (la hora de entrada t de la operación);
- **Parte B (3):** ventana nocturna 21–24 UTC en XAUUSD, SPXUSD y BTCUSDT.

**Criterios (cada una, todos):**
1. ≥ 1 000 operaciones (Parte B: ≥ 500);
2. p de Holm < 0,05 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 8 de los 11 meses;
5. CALL y PUT a menos de 5 puntos.

**Expectativa declarada:**
- horas de Asia (0–6 UTC): acierto parecido a la noche (~55 %);
- horas de Londres y Nueva York (7–20 UTC): ~50 %, o incluso continuación (< 50 %);
- oro y S&P: dudoso; BTC: sin reversión (su ventaja conocida es la continuación).

**Consecuencia:** lo que pase se confirma con datos posteriores al 2026-10-25 (se suma a la familia del Estudio 29)
antes de llevarlo al modo en vivo.

**Resultado del Estudio 30 (aplicado mecánicamente; `results/estudio30/resultado.json`): ninguna de las 24 pasa.**

| Grupo | Acierto (clic +10 s, 3 min) | Comentario |
|---|---|---|
| Divisas 0–6 UTC (Asia) | 51,9–53,4 % | por debajo del equilibrio, contra lo esperado |
| Divisas 7–15 UTC (Londres / Nueva York) | 50,9–52,9 % | casi azar |
| Divisas 16–20 UTC | 52,6–53,6 % | por debajo del equilibrio |
| Oro (21–24 UTC) | 52,4 % (1 680 ops) | asimétrico (CALL 55,7 / PUT 49,3) |
| S&P 500 (21–24 UTC) | 48,0 % (924 ops) | no |
| BTC/USDT (21–24 UTC) | 54,5 % (3 800 ops), Wilson 52,9 % | no supera el equilibrio |

**Lectura:**
- En divisas hay una reversión pequeña a toda hora (51–54 %), pero solo entre las 21 y las 24 UTC llega a ser
  rentable (56,8–57,2 %, Estudios 27 y 28).
- La ventaja no es «cualquier hora tranquila»: está en ese tramo concreto, el que sigue al cierre de Nueva York,
  justo cuando abren Sídney y Wellington.
- El modo en vivo se queda como está.

## Estudio 31 — solidez de los parámetros de la reversión nocturna (pre-registro, 2026-10-28, SOLO INFORMATIVO, ANTES de calcularlo)

**Pregunta:** ¿el 57 % depende de los números exactos (20 velas, 2 desviaciones, 3 min) o se sostiene con
valores vecinos? Si solo funciona en un punto aislado, es frágil (sobreajuste); si funciona en una zona, es más
creíble.

**Rejilla:** ventana 21–24 UTC, 24 pares, precio medio de ticks, clic a +10 s, 2025-11 → 2026-09:
- velas de la banda N ∈ {14, 20, 30};
- desviaciones K ∈ {1,5; 2; 2,5};
- vencimiento ∈ {1, 2, 3, 5} min.

En total, 36 combinaciones.

**Criterio de solidez, declarado de antemano:** la regla se considera sólida si las combinaciones vecinas de
(20, 2, 3 min) —cambiando un solo parámetro a la vez: N 14 y 30, K 1,5 y 2,5, vencimiento 2 y 5 min; 6 en total (corregido antes de ejecutar: decía 5 por un error de conteo)— superan todas el 54,05 % (Wilson, límite
inferior > 52 %).

**No decide nada:** el modo en vivo **no** cambia de parámetros por este estudio. Un cambio exigiría
pre-registrarlo y confirmarlo con datos nuevos.

**Resultado del Estudio 31 (`results/estudio31/resultado.json`): SÓLIDA.**

Acierto con clic a +10 s, 21–24 UTC, 24 pares, 2025-11 → 2026-09:

| N, K | 1 min | 2 min | 3 min | 5 min |
|---|---|---|---|---|
| 14, 1,5 | 53,7 % | 54,5 % | 55,3 % | 55,6 % |
| 14, 2,0 | 54,6 % | 55,5 % | 56,0 % | 56,9 % |
| 14, 2,5 | 55,9 % | 57,1 % | 57,7 % | 58,5 % |
| 20, 1,5 | 54,1 % | 55,0 % | 55,9 % | 56,9 % |
| **20, 2,0 (regla actual)** | 54,9 % | 56,0 % | **57,0 %** | 57,8 % |
| 20, 2,5 | 56,4 % | 58,0 % | 59,0 % | 59,8 % |
| 30, 1,5 | 54,3 % | 55,6 % | 56,5 % | 57,7 % |
| 30, 2,0 | 55,4 % | 56,9 % | 58,3 % | 59,5 % |
| 30, 2,5 | 57,1 % | 58,7 % | 60,4 % | **61,3 %** (21 302 ops) |

**Lectura:**
- La superficie es suave y monótona: más acierto con bandas más anchas (precio más extremo), más velas y
  vencimiento más largo.
- No hay picos aislados, que serían la huella del sobreajuste; las 6 vecinas pasan.
- La de 1 min con la regla actual queda justo en el equilibrio (54,9 %): no conviene usar 1 min.
- Elegir ahora la mejor casilla sería *post hoc*. Por eso se añade a la confirmación como hipótesis aparte.

**Enmienda al Estudio 29 (2026-10-28, ANTES de existir los datos de confirmación):**
- se añade **H29c**: N = 30, K = 2,5, vencimiento 5 min (la casilla más fuerte del Estudio 31), con ≥ 200
  operaciones;
- la familia del Estudio 29 pasa a 3 hipótesis (Holm).

El modo en vivo ofrecerá esta variante como **opción de práctica** (útil también si la plataforma solo deja
vencimientos de 5 min), sin dejar de usar la regla actual por defecto.

**Nota de procedimiento de la confirmación del Estudio 29 (2026-12-10, rutina autónoma; ANTES de descargar ningún tick
posterior al 2026-10-25 y sin cambiar ningún criterio).** El pre-registro fija la regla (`study28.pair_rows`, ventana
H28a), las tres hipótesis, Holm y los criterios. Lo que no fijaba, y cómo lo programa `tbot research study29`
(`research/study29.py`):
1. **Muestra:** operaciones cuya vela objetivo t (la de entrada, a t + 10 s) cae del 2026-10-26 00:00 al 2027-01-18
   23:59 UTC, ambos incluidos. Se descargan los meses 2026-10, 2026-11, 2026-12 y 2027-01 de los 24 pares; los días de
   octubre anteriores al 26 solo sirven para calentar la banda (20 velas), como el mes previo en el desarrollo. La
   salida de las últimas operaciones cae el 2027-01-19 (hasta las 00:05:10 UTC en H29c) y se toma del mismo archivo.
2. **H29a y H29b:** `study28.pair_rows` sin cambios, filas «H28a». H29b son las filas de H29a con t entre 22:00 y 22:59
   UTC (la regla de «una operación a la vez» se aplica en toda la ventana, como en las tablas por hora de los Estudios
   27 y 28 de donde sale la hipótesis). **H29c:** la casilla N = 30, K = 2,5, 5 min del Estudio 31, con su mismo código
   (banda con desviación poblacional, una operación a la vez con 5 min, entrada a +10 s y salida a +310 s).
3. **Conteo y medidas:** las de `study27.stats`, como en el desarrollo. «Operaciones» incluye los empates (que no
   cuentan en el acierto, el p ni Wilson); una operación sin precio de entrada o de salida con ≤ 60 s de antigüedad no
   cuenta. p binomial unilateral frente a 54,05 % (pago 85 %); p de Holm con `metrics.holm` sobre las tres (criterio:
   p ajustada < 0,05); Wilson 95 % (z = 1,96); CALL y PUT: |diferencia| < 0,05.
4. **Datos completos:** se evalúa solo si los ticks de los 24 pares llegan por lo menos al 2027-01-19 01:00 UTC. Si
   falta el archivo de enero de algún par (HistData publica cada mes cuando termina) o no llega a esa hora, sale con
   código 3 («todavía no»), borra la copia local incompleta de enero de ese par y la cola de GitHub repite la orden. Si
   falla la descarga de un mes ya cerrado antes (octubre a diciembre), es un error (código 1). Desde el 2027-03-01 la
   falta de enero también es error (código 1), para que no quede esperando para siempre: un par que HistData no
   publique se decide en una nota nueva, a la vista, antes de evaluar.
5. **Una sola vez:** con `results/estudio29/confirmacion.json` presente sale sin descargar ni mostrar nada (código 0).
   Antes del 2027-01-19 se niega (código 1), como los demás evaluadores.
6. **Informativo, sin decidir nada:** acierto por hora y por par, el acierto con empate = pérdida, EV con pago 85 %,
   mes a mes, y los días hábiles (lunes a viernes) sin ningún tick entre las 21 y las 24 UTC de cada par. La comparación
   con el diario en vivo de Deriv (informativo del pre-registro) NO la hace este evaluador: se hará aparte, después,
   porque el registro `nocturna` está sellado hasta el 2027-01-19.

## Estudio 32 — auditoría PROSPECTIVA de canales de señales (pre-registro, 2026-10-29, ANTES de capturar ninguna señal nueva)

**Origen:** el usuario no cree que quienes «aciertan 60 % o más todos los días» tiren al azar. El Estudio 23
miró el pasado de 21 canales (49–51 % en la primera entrada), pero el pasado se puede editar o borrar. Aquí se
vigila **hacia adelante**: cada hora se guarda lo que publican los canales (`.github/workflows/vigilancia_canales.yml`,
`src/tradingbot/data/telegram_publico.py`), con la hora de Telegram y la nuestra, y cada día se cruza con precios
reales. Nadie puede corregir después lo que ya guardamos.

**Canales:** los de `config/canales_vigilados.txt`. La investigación diaria puede añadir más, pero cada canal
entra en la evaluación solo con las señales capturadas **después** de añadirlo.

**Lectura de señales (reglas fijas):**
- Cada línea del mensaje que contenga a la vez:
  - un par de divisas verificable en Deriv (los 25 `frx…`, escrito con o sin «/»);
  - una hora HH:MM;
  - una dirección: CALL / PUT / BUY / SELL / COMPRA / VENDA / VENTA / UP / DOWN, o los emojis 🟩 🟥 ⬆ ⬇ 🔼 🔽.
- **Vencimiento:** el marcado en la línea o en el mensaje (M1 / M5 / M15). Si no hay ninguno, la señal no es
  verificable.
- **Se excluyen** las líneas o los mensajes que digan «OTC».
- **Zona horaria:** la anotada para el canal en la lista. Sin zona, ninguna señal del canal es verificable.
- **Fecha de entrada:** la primera vez que llega esa hora local **después** de la publicación (regla del Estudio 23).
- **Resultado:** apertura de la vela de 1 min de la entrada frente al cierre de la última vela del vencimiento
  (velas de precio medio de la API pública de Deriv); empate si son iguales. Solo cuenta la primera entrada (G0);
  la martingala no se cuenta como acierto.

**Hipótesis (una por canal con ≥ 100 señales verificadas; Holm entre canales):**
- **H32-azar:** acierto G0 > 50 %;
- **H32-rentable:** límite inferior de Wilson 95 % > 54,05 % (pago 85 %).

**Evaluación formal:** una sola vez, el 2027-01-31, con las señales publicadas entre el 2026-10-29 y el 2027-01-25.
Antes de esa fecha solo se informan tablas descriptivas mensuales, sin veredicto.

**Si algún canal pasa:** se pre-registra un estudio para desarmar sus señales (horario, par, dirección frente
al movimiento reciente, posición en las bandas, etc.) y buscar qué dato usa.

**Nota sobre datos reservados:** auditar canales de terceros con precios posteriores al 2026-10-25 **no** evalúa
ninguna estrategia propia, así que se permite. Nunca se calculan aquí aciertos de los Estudios 12–29.

**Expectativa declarada:** ~50 % en todos, como en el Estudio 23.

**Enmienda 1 (2026-10-30, rutina autónoma; ANTES de auditar ningún día: `results/auditoria_canales/` vacío y ningún
precio consultado).** Al revisar a mano las capturas del 29 y 30 de octubre aparecieron dos fallos de lectura que no
dependen del resultado de ninguna señal:
1. **Fecha de la lista.** Muchos canales publican listas fechadas («Sinais … 30/10», «🗓 22/10/2026») después de
   que pasaran sus primeras horas (p. ej. una «Lista m1» publicada a las 00:42 de Brasília con entradas a las
   00:08 y 00:36). La regla «primera vez que llega esa hora después de la publicación» las llevaba al día
   siguiente, que el canal no anunció. Nueva regla: si el mensaje trae una fecha dd/mm (o dd/mm/aaaa), la entrada
   es esa fecha a esa hora local; si así queda **en o antes** de la publicación, la señal **se descarta** (no se
   publicó antes de la entrada). Sin fecha en el mensaje, sigue la regla original.
2. **Texto recortado.** La captura guardaba solo los primeros 500 caracteres de cada mensaje, así que las listas
   largas perdían sus últimas señales (el corte depende de la posición, no del resultado: no sesga, pero reduce
   la muestra). Desde esta enmienda se guardan hasta 4 096 caracteres (el máximo de Telegram). Los mensajes ya
   capturados se quedan como están.
Hipótesis, criterios, fechas y expectativa no cambian.

**Enmienda 2 (2026-11-20, rutina autónoma; ANTES de cruzar con precios ninguna de las señales que esta enmienda
añade).** Al revisar a mano las capturas (sin precios) aparecieron dos fallos de lectura que no dependen del resultado
de ninguna señal (registro de errores 60):
1. **Señales tardías movidas al día siguiente.** QuotexSignalfreee publica dos clases de mensaje con la misma
   plantilla: en varias líneas, 635 mensajes publicados **antes** de su hora (1–3 min); en una sola línea, 626
   publicados **después** de su hora (sin gemelo previo con el mismo par y hora). La lectura por líneas solo leía los de
   una línea y, como su hora ya había pasado, la regla «primera vez que llega esa hora» los llevaba al **día siguiente**,
   que el canal nunca anunció. Las 485 señales de ese canal auditadas hasta el 2026-11-18 son todas de esa clase (entrada
   más de 12 h después de la publicación). **Nueva regla:** sin fecha en el mensaje, si la entrada queda más de 12 h
   después de la publicación, la señal **se descarta** (tardía).
   *Transparencia:* ya se había visto la tabla descriptiva agregada de esas 485 (46,5 % con 376 verificadas; 49,6 % con
   274 el 2026-11-13). La regla nueva depende solo de la hora de publicación y de la hora anunciada, no del resultado.
2. **Formatos no leídos.** Las señales con el par, la hora y la dirección en líneas distintas (QuotexSignalfreee en
   varias líneas; «GAVIN — POCKETOPTION [M1]» y «POCKET OPTION [M5]» de PocketSignalsM1 y PocketOptionSignalsM5) y las
   que anuncian el vencimiento como «5Minute Expiration» (quotexsignals2814) no se leían: unas 1 270 señales no OTC
   publicadas desde el 2026-10-29, nunca cruzadas con precios. **Nuevas reglas, solo para los mensajes de los que la
   lectura por líneas no saca ninguna señal:**
   - **vencimiento escrito**: además de M1/M5/M15, «N min», «N minute(s)» o «N-minute», con N = 1, 5 o 15;
   - **lectura por mensaje**: si el mensaje (sin «OTC») no tiene palabras de resultado (WIN, LOSS, ✅, ❌, RESULT,
     REPORT, ACCURACY) y contiene exactamente un par de Deriv, exactamente una hora HH:MM distinta, una sola dirección y
     un vencimiento, es **una** señal; la fecha y la regla de tardías son las mismas.
   La lectura por líneas no cambia para los mensajes que ya daban señales (salvo la regla de tardías).
3. **Reauditoría:** todos los días desde el 2026-10-29 se auditan otra vez con estas reglas (nuevo archivo de días
   hechos). Los archivos con la lectura original pasan a `results/auditoria_canales_lectura_original/` (solo
   informativos). Se descartan las velas de Deriv fuera del día pedido (registro de errores 48).
4. **Evaluación del 2027-01-31:** hipótesis, umbrales, Holm, fechas y expectativa **no cambian**; se aplican a la
   lectura enmendada. Como información, se dará también la tabla con la lectura original.

## Estudio 33 — variables de «reloj» (cuarto de hora y hora de financiación) en el modelo de BTC 1 min (pre-registro, 2026-10-29, ANTES de calcularlas)

*Renumerado de 32 a 33 el mismo día, antes de ejecutar nada: el número 32 ya lo usaba la auditoría prospectiva de canales.*

**Origen:** bitácora del 2026-10-26 y del 2026-10-27 (propuesta repetida dos días, nunca probada):
- Kim y Hansen (preprint de 2026, futuros de cripto; https://arxiv.org/abs/2607.09426, **no se pudo leer el
  texto completo**, solo su resumen en la bitácora y en buscadores): el volumen, la volatilidad y la dependencia
  serial del flujo de órdenes y de los retornos se concentran en los minutos :00, :15, :30 y :45, sobre todo en
  sus primeros 10 s; según un resumen de prensa (https://cryptoslate.com/?p=559513, **no se pudo leer**: dominio
  bloqueado en este entorno), el efecto sigue al quitar las horas de financiación;
- Binance liquida la financiación de los perpetuos a las 00:00, 08:00 y 16:00 UTC.

El modelo actual ve la hora del día (`tod_sin`, `tod_cos`) y el día de la semana, pero **no** la posición del
minuto dentro del cuarto de hora ni la distancia a la financiación.

**Datos:** velas de 1 min del contado BTC/USDT de Binance (data.binance.vision, archivos mensuales), 2021-01 →
2026-09. Nada posterior al 2026-10-25.

**Modelo base (sin cambios):** el de los Estudios 7 y 13 — GBM con `FEATURES`, horizonte 1 min, entrada en la
apertura de la vela siguiente (d = 1), walk-forward trimestral con 12 meses de entrenamiento, 20 % de calibración
isotónica, misma semilla, política B (EV estimado ≥ 0,02; pago 85 %; empate reembolsado; probabilidad de empate
estimada de forma causal como en el Estudio 13).

**Bloque nuevo (8 variables, todas de calendario, calculadas sobre el minuto que se opera, t + 1):**
- `k_q15`: 1 si ese minuto empieza en :00, :15, :30 o :45;
- `k_m5`: 1 si empieza en un múltiplo de 5 que no es cuarto de hora;
- `k_ph15_sin`, `k_ph15_cos`: fase del minuto dentro del cuarto de hora (minuto mod 15);
- `k_hora0`: 1 si empieza en :00;
- `k_fund_min`: minutos hasta la próxima financiación (00/08/16 UTC), dividido por 480;
- `k_fund0`: 1 si el minuto empieza exactamente a una hora de financiación;
- `k_fund_post`: 1 si está entre 1 y 5 minutos después de una hora de financiación.

**Hipótesis única H33 (α = 0,05; una sola familia, sin más pruebas):** base + bloque de reloj mejora al base.

**Criterios (todos):**
1. **desarrollo** (prueba 2022-01 → 2025-08): mejora media del log-loss por minuto > 0, con límite inferior del IC
   95 % (bootstrap por semanas) > 0;
2. desarrollo: EV por operación de la política ≥ el del base;
3. **verificación** (prueba 2025-09 → 2026-09): mejora del log-loss > 0 (puntual) y EV ≥ el del base.

**Informativo (no decide):** acierto y número de operaciones del base y del nuevo en los minutos `k_q15` = 1 frente
al resto, y en las horas de financiación.

**Limitación declarada:** el modelo base entra en la apertura (sin demora). La ráfaga del cuarto de hora vive en
los primeros 10 s, que el aviso del segundo 50 con clic a +10 s (H16b) no puede aprovechar igual. Si H33 pasa, la
pieza se lleva a H16b solo con un estudio nuevo pre-registrado y confirmación con datos posteriores al
2026-10-25.

**Expectativa declarada:** SIN SEÑAL o mejora muy pequeña (< 0,5 puntos de acierto). Dos indicios en contra: la
hora del día ya está en el modelo, y en el Estudio 24 una mejora del log-loss no se tradujo en mejor política.

### Resultado del Estudio 33 (ejecutado por la cola de GitHub Actions el 2026-10-29 18:03 UTC, código 3fd4d23; documentado el 2026-10-31)

`results/estudio33/resultado.json`. Criterios aplicados tal como se pre-registraron:

| Periodo | Mejora del log-loss (IC 95 %) | Base: acierto / EV / ops | Base + reloj: acierto / EV / ops |
|---|---|---|---|
| Desarrollo 2022-01 → 2025-08 | +0,00056 [+0,00047; +0,00065] | 56,60 % / +0,0437 / 219 856 | 56,55 % / +0,0435 / 311 660 |
| Verificación 2025-09 → 2026-09 | +0,00010 [+0,00003; +0,00017] | 56,49 % / +0,0408 / 63 367 | 56,40 % / +0,0395 / 72 958 |

| Criterio | ¿Cumple? |
|---|---|
| 1. Desarrollo: log-loss mejora, límite inferior > 0 | Sí |
| 2. Desarrollo: EV por operación ≥ base | **No** (0,0435 < 0,0437) |
| 3. Verificación: log-loss > 0 y EV ≥ base | Log-loss sí; EV **no** (0,0395 < 0,0408) |

**Veredicto: H33 NO PASA → SIN SEÑAL** para la política (coincide con la expectativa declarada).

Informativo (no decide): en los minutos :00/:15/:30/:45 del desarrollo, el modelo con reloj acierta 57,92 % (34 007
ops, EV +0,070) frente a 55,11 % del base (14 310 ops); en el resto de minutos baja (56,37 % frente a 56,71 %). En la
verificación esa diferencia casi desaparece: 55,19 % (5 395 ops, IC del EV [−0,009; +0,042]) frente a 54,48 %. En los
5 minutos tras la financiación, la verificación empeora (52,6 % frente a 56,3 %, ~1 000 ops).

**Lectura honesta:** el reloj sí dice algo sobre la probabilidad (el log-loss mejora en los dos periodos), pero
añade operaciones de menor calidad y la política no gana. La ventaja aparente del cuarto de hora en desarrollo no se
sostiene en el último año (patrón ya visto: ventajas hasta 2025 que se apagan). No se lleva a la demo ni a H16b; si
alguna vez se retoma el cuarto de hora, es una hipótesis nueva, con pre-registro y datos posteriores al 2026-10-25.

## Estudio 34 — réplica de la reversión nocturna en un año nunca usado (2024-09 → 2025-08) y filtro de diferencial (pre-registro, 2026-10-29, ANTES de descargar ningún tick de ese periodo)

**Origen:** diseño de la rutina autónoma del 2026-10-29 (docs/10, idea 5).
- **Réplica:** los Estudios 27, 28 y 31 usaron 2025-11 → 2026-09. El año 2024-09 → 2025-08 **nunca** se miró con
  precio medio en los 24 pares (el Estudio 22 usó solo 4 pares, con bid). Es una réplica limpia en otro periodo.
- **Filtro:** tras el cierre de Nueva York los brókeres abren el diferencial (CME 2026; BidFX vía financefeeds).
  Un diferencial abierto puede fabricar movimientos del precio medio que ninguna plataforma paga. Si la ventaja
  sobrevive solo con diferencial normal, es más creíble y más operable.

**Datos:** ticks de HistData (bid y ask) de los 24 pares de los Estudios 25 y 27, 2024-09 → 2025-08 (12 meses;
incluye inviernos y veranos de Nueva York).

**Reglas comunes (las de H27b/H28a):** Bollinger sobre velas de 1 min de precio medio, señal al cierre de la vela s,
reversión, ventana 21:00–23:59 UTC (hora de la vela de entrada), clic a +10 s, una operación a la vez por par,
precio válido si su último tick tiene ≤ 60 s.

**Hipótesis (Holm α = 0,05 entre las tres):**
- **H34a:** regla base (N = 20, K = 2, vencimiento 3 min);
- **H34b:** H34a solo cuando el diferencial (ask − bid) del último tick antes del cierre de s es ≤ 1,5 veces la
  mediana, en los 20 días hábiles anteriores del mismo par, de las medianas de diferencial por minuto entre las 21 y
  las 24 UTC (si no hay 20 días previos, la señal no cuenta);
- **H34c:** variante fuerte (N = 30, K = 2,5, vencimiento 5 min; H29c).

**Criterios (cada una, todos):**
1. ≥ 1 000 operaciones (H34c: ≥ 500);
2. p de Holm < 0,05 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 9 de los 12 meses;
5. CALL y PUT a menos de 5 puntos.

**Informativo:**
- acierto por decil del diferencial relativo;
- acierto a las 22 UTC;
- acierto con el empate contado como pérdida;
- acierto por par.

**Expectativa declarada:** H34a ~55–57 % si el efecto es estable; H34b igual o algo mayor; H34c ~58–60 %.
**Consecuencia:** si H34a no se replica, la reversión nocturna pierde credibilidad y la demo nocturna queda solo
como observación hasta la confirmación del Estudio 29.

## Estudio 35 — confirmación de ETH con aviso anticipado y umbral p ≥ 0,60 (pre-registro, 2026-10-29, ANTES de entrenar el modelo y de ver datos posteriores al 2026-10-25)

**Origen:** Estudio 26: ETH/USDT con la receta de H16b y p ≥ 0,60 pasó en 2025-09 → 2026-10 (653 operaciones,
58,80 % [54,97 %], etiqueta robusta 60,62 %). Docs/10, idea 2.

**Modelo congelado (se entrena UNA vez, hoy):**
- la receta exacta de `train_frozen` (BTC, Estudio 16), aplicada a ETH/USDT: 12 meses (2025-10-26 → 2026-10-25),
  último 20 % para calibrar con purga, GBM con semilla 2024;
- etiqueta de H16b: clic a +10 s, contrato de 1 min, tic de 0,01;
- archivo `config/modelos/ETHUSDT_senal_anticipada_k50.pkl`, con su SHA-256 en `config/senal_anticipada_eth.json`.

**Datos de confirmación:** velas de 1 s y 1 min de Binance del 2026-10-26 al 2027-01-18. Se evalúa una sola vez
después del 2027-01-18. El registro diario automático guarda las señales y su resultado cada día, con los aciertos
sellados igual que BTC.

**Hipótesis H35 (familia de 1, α = 0,05). Política:** EV ≥ 0,02 (pago 85 %) y probabilidad de la dirección ≥ 0,60.

**Criterios (todos):**
1. ≥ 100 operaciones;
2. p binomial unilateral < 0,05 frente a 54,05 %.

**Informativo:**
- Wilson 95 %;
- EV;
- la etiqueta robusta (promedio de los 5 últimos segundos);
- todas las señales sin umbral.

**Potencia declarada:** con ~140 operaciones esperadas (≈ 47 al mes en el Estudio 26), un acierto real del 59 % se
detectaría solo la mitad de las veces. Un «no pasa» por pocas operaciones no refuta la idea; se informaría como «sin
muestra suficiente» y se extendería con un pre-registro nuevo.

**Nota del Estudio 35 (2026-10-29, tras congelar el modelo, sin mirar ningún resultado).** Modelo
`ETHUSDT-anticipada-k50-L10-02b1e4` (SHA-256 71aaa021…; ajuste 412 346 y calibración 103 808 minutos; q = 0,0258).

En sus primeros 3 días (2026-10-26 → 28), la probabilidad máxima de la dirección fue 0,546–0,551. En el Estudio 26
llegaba a 0,61. Por eso no hubo ninguna señal con EV ≥ 0,02 y, menos aún, con p ≥ 0,60. Solo se miraron
probabilidades, no aciertos.

Si sigue así, H35 terminará con «sin muestra suficiente». No se cambia nada: el modelo y el umbral quedan
congelados.

**Nota de procedimiento del Estudio 35 (2026-12-07, rutina; ANTES de abrir `results/registro/eth/`, sellado hasta el
2027-01-19; no se leyó ninguna fila del registro).** Evaluador `tbot research study35`
(`src/tradingbot/research/confirmacion_eth.py`, 6 pruebas sintéticas), al pie del pre-registro:
- muestra: señales del registro diario de ETH del modelo `ETHUSDT-anticipada-k50-L10-02b1e4`, velas del 2026-10-26 al
  2027-01-18, EV ≥ 0,02 (pago 85 %, empate reembolsado) y p ≥ 0,60; una fila por vela;
- criterios: ≥ 100 operaciones (con empates) y binomial exacta unilateral p < 0,05 frente a 54,05 % (ganadas sobre
  ganadas + perdidas);
- veredicto: «CONFIRMA» si se cumplen ambos; «SIN MUESTRA SUFICIENTE» si hay menos de 100 operaciones (como dice el
  pre-registro: no refuta la idea); si no, «NO CONFIRMA»;
- informativo: Wilson 95 % bilateral, ganancia total y EV medio, y todas las señales sin umbral;
- la etiqueta robusta (promedio de los 5 últimos segundos) NO está en el registro; queda sin calcular (informativa);
- se niega a correr antes del 2027-01-19, si falta algún día del registro o si ya existe
  `results/estudio35/confirmacion.json` (una sola evaluación).

## Estudio 36 — ¿la reversión nocturna existe en el precio de un bróker (Deriv)? (pre-registro, 2026-10-29, ANTES de descargar velas históricas de Deriv)

**Origen:** docs/10, idea 7. Los Estudios 25–31 midieron con precios de HistData. Una plataforma de binarias liquida
con su propio precio. Deriv es un bróker con API pública: si la ventaja también aparece en su precio medio, es más
probable que exista en otras plataformas (y la demo en vivo usa precisamente Deriv).

**Datos:** velas de 1 min de precio medio de la API pública de Deriv (`ticks_history`, granularidad 60), 19 pares
(los de Deriv entre los 24 de los Estudios 25 y 27), 2026-04-01 → 2026-09-30 (los mismos meses que el Estudio 27),
ventana 21:00–23:59 UTC.

**Regla:** Bollinger (20, 2), señal al cierre de la vela s, reversión, una operación a la vez por par. Solo hay velas
de Deriv, no ticks: la entrada es la **apertura** de la vela t = s + 1 min (L = 0) y la salida, el cierre de la vela
t + 2 (3 min). En el Estudio 27 el equivalente con HistData (L = 0) dio 59,5 %; con el clic a +10 s, 57,2 %.

**Hipótesis H36 (familia de 1). Criterios (todos):**
1. ≥ 1 000 operaciones;
2. p binomial < 0,05 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. CALL y PUT a menos de 5 puntos.

**Informativo:**
- variante fuerte (30 / 2,5 / 5 min);
- coincidencia de señales con HistData en el mismo par y minuto, y del resultado en las señales comunes;
- acierto con el empate contado como pérdida;
- hora 22 UTC.

**Expectativa declarada:** 56–60 %. Si el precio de Deriv no muestra la ventaja, la demo en vivo pierde su base y se
anotaría como advertencia mayor.

**Resultado del Estudio 34 (commit 954284d, aplicado mecánicamente; `results/estudio34/resultado.json`).**
Año 2024-09 → 2025-08, nunca usado; 24 pares; precio medio de ticks; clic a +10 s:

| Hipótesis | Operaciones | Acierto [lím. inf.] | Empate = pierde | CALL / PUT | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|---|
| **H34a** (regla actual, 3 min) | 65 119 | **56,21 %** [55,82 %], EV +0,039 | 55,23 % | 56,6 / 55,9 % | **12 de 12** | **PASA** (se replica) |
| H34b (solo con diferencial normal) | 41 268 | 53,27 % [52,78 %], EV −0,014 | 52,24 % | 53,5 / 53,1 % | 3 de 12 | no pasa |
| **H34c** (30 / 2,5 / 5 min) | 23 594 | **59,59 %** [58,95 %], EV +0,101 | 58,85 % | 60,2 / 59,0 % | **12 de 12** | **PASA** |

**Hallazgo clave (informativo): la ventaja vive en los minutos de diferencial muy abierto.** Acierto de H34a por
decil del diferencial relativo (diferencial en la señal ÷ referencia nocturna de los 20 días previos):

| Decil | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Diferencial relativo hasta | 0,67 | 0,77 | 0,85 | 0,95 | 1,09 | 1,48 | 2,61 | 4,39 | 7,33 | 61 |
| Acierto | 54,0 % | 52,9 % | 52,9 % | 53,3 % | 54,1 % | 53,3 % | 53,8 % | **60,1 %** | **63,1 %** | **65,9 %** |

**Lectura:**
- La reversión nocturna se replica en otro año, pero su mecanismo es de **microestructura**. Cuando el
  diferencial se abre 3–60 veces lo normal (poca liquidez tras el cierre de Nueva York), el **precio medio** se mueve
  porque cambia una de las dos puntas y luego vuelve. Con diferencial normal, el acierto (~53–54 %) queda por
  debajo del equilibrio.
- Que una plataforma de binarias pague ese movimiento depende de **qué precio usa** y de si a esas horas baja el pago
  o suspende la operación. Es la mayor duda práctica de P10. El Estudio 36 (precio de Deriv) y la confirmación del
  Estudio 29 la acotan.
- Hora 22 UTC: 61,7 %.
- Mejores pares: GBPAUD 60,1 %, EURGBP 59,0 %. Peores: USDCAD 52,9 %, NZDUSD 53,4 %.

## Estudio 37 — ¿la ventaja de BTC a 1 min existe en el precio de otra bolsa (Coinbase)? (pre-registro, 2026-10-29, ANTES de descargar velas de Coinbase)

**Origen:** el Estudio 34 mostró que una ventaja puede depender de cómo se forma el precio en una fuente concreta.
El modelo de BTC aprende y se juzga con el último precio de Binance (BTC/USDT). Las plataformas de binarias usan su
propio precio, a menudo un índice de varias bolsas. Si la continuación del final de la vela es un movimiento real de
BTC, también debe verse en Coinbase (BTC/USD).

**Señales:** las de H20a (Estudio 20): predicciones mes a mes 2025-09-01 → 2026-10-25 (`results/estudio20/predicciones.parquet`,
calculadas solo con datos de Binance), con la misma política: EV ≥ 0,02 con pago del 85 % y la tasa de empates de
Binance. Son las mismas 22 129 operaciones.

**Resultado con Coinbase:** velas de 1 min de BTC-USD de la API pública de Coinbase Exchange. La señal se decide en
el segundo 50 de la vela t y el clic a +10 s cae en su cierre. Por eso, resultado = signo(cierre de la vela t + 1 −
cierre de la vela t) en Coinbase (empate si son iguales). Si falta alguna de las dos velas, la operación no se cuenta.

**Hipótesis (Bonferroni α = 0,025):**
- **H37a:** todas las señales de H20a;
- **H37b:** solo las de probabilidad ≥ 0,60.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p binomial < 0,025 frente a 54,05 %;
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 60 % de los meses.

**Informativo:**
- en cuántas operaciones coinciden los resultados de Binance y Coinbase;
- el acierto cuando no coinciden.

**Expectativa declarada:** algo menos que en Binance (57,6 % / 62,5 %). Un acierto cercano al 50 % indicaría que la
ventaja es propia del precio de Binance y no un movimiento de BTC.

**Resultado del Estudio 37 (aplicado mecánicamente; `results/estudio37/resultado.json`): NO PASA. Advertencia mayor.**

| Hipótesis | Operaciones | Acierto con Coinbase [lím. inf.] | Mismas señales con Binance | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|
| H37a (todas) | 22 030 | **52,22 %** [51,55 %] | 57,60 % | 0 de 14 | no pasa |
| H37b (p ≥ 0,60) | 5 148 | **53,75 %** [52,35 %] | 62,53 % | 4 de 10 | no pasa |

**Informativo:**
- el resultado coincide entre Binance y Coinbase en el 88,2 % de las operaciones;
- cuando no coincide, Binance da la razón al modelo el 67,1 % de las veces.

**Lectura:**
- La mayor parte de la ventaja del modelo de BTC (5–9 puntos de 7–12) **es propia del último precio de Binance** en
  esos segundos. No es un movimiento de BTC visible en otra bolsa grande.
- En Coinbase queda un resto de información (52–54 %), por debajo del equilibrio.
- Consecuencia práctica: una plataforma que liquide con su propio precio (índice de varias bolsas) probablemente
  **no** pague la ventaja medida con Binance. Los Estudios 5, 16, 20 y 21 siguen siendo válidos **para el precio de
  Binance**; su utilidad real depende del precio de liquidación de cada plataforma.
- Siguiente: medir con el precio de un bróker (Deriv, Estudio 38).

## Estudio 38 — señales de BTC juzgadas con el precio de un bróker (Deriv, cryBTCUSD) (pre-registro, 2026-10-29, ANTES de descargarlo)

**Origen:** el Estudio 37. Las plataformas de binarias liquidan con su propio precio. Deriv es un bróker con API
pública, y su precio de BTC es lo más parecido disponible.

**Diseño:** idéntico al Estudio 37:
- las señales de H20a;
- resultado = signo(cierre de la vela t + 1 − cierre de la vela t) con las velas de 1 min de `cryBTCUSD` de Deriv;
- periodo 2025-09-01 → 2026-10-25, o el tramo que Deriv tenga disponible (se informa la cobertura).

**Hipótesis (Bonferroni α = 0,025):**
- **H38a:** todas;
- **H38b:** p ≥ 0,60.

**Criterios:** los del Estudio 37 (≥ 300 operaciones, p < 0,025, Wilson > 54,05 %, EV > 0 en ≥ 60 % de los meses).

**Expectativa declarada:** parecido a Coinbase (52–54 %).

**Resultado del Estudio 36 (commit a0921d8, aplicado mecánicamente; `results/estudio36/resultado.json`): PASA.**

| Precio | Operaciones | Acierto [lím. inf.] | Empate = pierde | CALL / PUT |
|---|---|---|---|---|
| **Deriv, regla actual (H36)** | 22 981 | **56,35 %** [55,69 %], EV +0,040 | 53,64 % | 56,3 / 56,4 % |
| Deriv, variante 30 / 2,5 / 5 min | 8 669 | 60,67 % [59,62 %], EV +0,119 | 58,75 % | 61,3 / 60,0 % |
| HistData, mismas reglas (L = 0) | 24 778 | 57,43 % | 55,94 % | 57,7 / 57,2 % |

**Hallazgo clave:**
- Las señales de las dos fuentes **casi no coinciden**: solo 1 565 caen en el mismo par y minuto, y en ellas la
  dirección coincide el 45,9 % de las veces (como el azar). Cada fuente tiene sus propios saltos de diferencial, y la
  reversión ocurre **dentro de cada fuente**.
- Junto con el Estudio 34, la conclusión es que la reversión nocturna es un fenómeno del precio de cada proveedor en
  las horas de poca liquidez.
- **Consecuencia práctica:** las señales deben calcularse **con el mismo precio con el que liquida la plataforma**.
  Las señales del modo en vivo (precio de Deriv) solo son coherentes para operar en Deriv. Para otra plataforma
  (por ejemplo, IQ Option), la regla tendría que aplicarse sobre su propio gráfico (Bollinger 20, 2 en velas de
  1 min, de 16:00 a 19:00 en Bogotá).
- Hora 22 UTC con Deriv: 55,7 %.

**Resultado del Estudio 38 (aplicado mecánicamente; `results/estudio38/resultado.json`): NO PASA.** Cobertura del historial
de Deriv para `cryBTCUSD`: desde el 2025-10-29 (un año); los meses anteriores no existen en su API.

| Hipótesis | Operaciones | Acierto con Deriv [lím. inf.] | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|
| H38a (todas) | 17 560 | **52,36 %** [51,61 %] | 3 de 13 | no pasa |
| H38b (p ≥ 0,60) | 3 690 | **53,20 %** [51,55 %] | 3 de 9 | no pasa |

**Lectura:**
- Coincide con Coinbase (Estudio 37). El resultado es el mismo que en Binance en el 87,7 % de las operaciones,
  pero la ventaja se queda en Binance.
- **Conclusión firme:** el modelo de BTC a 1 min (Estudios 15, 16, 20 y 21) predice el **último precio de Binance**,
  no el precio de BTC que usan otras bolsas y brókeres. Para una plataforma de binarias que liquida con su propio
  precio, su acierto esperado es ~52–53 %, por debajo del equilibrio.
- Las confirmaciones pre-registradas siguen su curso (miden lo que dicen medir, con Binance), pero **no** son una
  recomendación para operar en otra plataforma.

## Estudio 39 — reversión nocturna operable en Deriv: su precio, 22–24 UTC, vencimiento 15 min (pre-registro, 2026-10-29, ANTES de calcularla a 15 min)

**Origen:**
- el Estudio 36 mostró que la reversión existe con el precio de Deriv (56,4 % a 3 min; 60,7 % a 5 min);
- la API de Deriv (`contracts_for` y `proposal`, 2026-10-29) muestra que:
  - en divisas, el «sube/baja» (CALL/PUT) dura **como mínimo 15 min**;
  - Deriv **no deja operar de 20:50 a 22:00 UTC**.

Por eso la única versión operable en Deriv es: su precio, entradas de **22:00 a 23:59 UTC** y vencimiento de 15 min.
Además, señal y pago usarían el mismo precio.

**Datos:** las velas de 1 min de Deriv ya descargadas para el Estudio 36 (`data/raw/deriv_velas/`, 19 pares,
2026-04 → 2026-09, 19:30–00:10 UTC). Es el mismo periodo, con un vencimiento que no se había calculado.

**Regla:**
- Bollinger sobre velas de 1 min de Deriv; señal al cierre de la vela s; reversión;
- entrada en la apertura de la vela t = s + 1 (L = 0), solo si t está entre las 22:00 y las 23:59 UTC;
- salida en el cierre de la vela t + 14 (15 min);
- una operación a la vez por par (15 min).

**Hipótesis (Bonferroni α = 0,025):**
- **H39a:** N = 20, K = 2;
- **H39b:** N = 30, K = 2,5.

**Criterios (cada una, todos):**
1. ≥ 500 operaciones;
2. p < 0,025 frente a 54,05 % (pago 85 %);
3. Wilson 95 % > 54,05 %;
4. CALL y PUT a menos de 5 puntos.

El pago real de Deriv a esas horas se consultará con `proposal` y se informará el equilibrio correspondiente.

**Expectativa declarada:** dudosa. A 15 min, el rebote del diferencial pesa menos y el movimiento real del mercado
pesa más.

**Consecuencia:** solo si pasa, se pre-registra su confirmación con datos de Deriv posteriores al 2026-10-25 y se
propone al usuario una demo **automática** en Deriv con su API oficial (cuenta demo y token del usuario, guardado
solo en `.env`).

**Resultado del Estudio 39 (aplicado mecánicamente; `results/estudio39/resultado.json`): NO PASA.**

| Hipótesis | Operaciones | Acierto [lím. inf.] | CALL / PUT | 22 UTC | 23 UTC |
|---|---|---|---|---|---|
| H39a (20 / 2) | 8 697 | 53,83 % [52,77 %] | 53,1 / 54,6 % | 56,7 % | 51,2 % |
| H39b (30 / 2,5) | 4 214 | 53,36 % [51,84 %] | 53,4 / 53,4 % | 57,3 % | 50,6 % |

**Lectura:**
- A 15 min la reversión se diluye, y Deriv no deja operar en su tramo más fuerte (20:50–22:00 UTC).
- La hora de las 22 UTC (56,7–57,3 %) es una lectura *post hoc*: solo vale como hipótesis para datos nuevos
  (Estudio 40).
- Pago de Deriv a 15 min en esas horas: por consultar con `proposal` después de las 22:00 UTC (a las 21:00 UTC la API
  respondió «Trading is not available from 20:50:00 to 22:00:00»).

**Nota (2026-10-29, 22:05 UTC; consulta `proposal` a 15 min en los 19 pares, CALL y PUT):** Deriv no da precio.
Respondió en las 38 consultas: «Trading on forex contracts with duration less than 5 hours is not available from
21:00:00 to 23:59:59». Es decir:
- de 20:50 a 22:00 UTC no se opera nada;
- de 21:00 a 23:59 UTC no se opera ningún contrato de divisas de **menos de 5 horas**.

La premisa del Estudio 39 («de 22:00 a 23:59 UTC sí se puede operar») era **falsa**: se dedujo del primer mensaje sin
comprobarlo a las 22:00 (registro de errores, ítem 49). El resultado del Estudio 39 no cambia (no pasa). Conclusión:
**en Deriv la reversión nocturna de divisas no se puede operar a ninguna hora útil**, porque la ventaja existe solo de
21 a 24 UTC (Estudio 30) y a 5 horas o más no tiene sentido. No hay pago que informar.

## Estudio 40 — confirmación: reversión en Deriv de 22:00 a 22:59 UTC a 15 min (pre-registro, 2026-10-29, ANTES de ver datos de Deriv posteriores al 2026-10-25)

**Origen:** Estudio 39, lectura *post hoc* por hora.

**Regla:** la de H39a (Bollinger 20, 2 sobre velas de 1 min de Deriv; reversión; entrada en la apertura de t;
vencimiento de 15 min; una a la vez por par), solo con t de 22:00 a 22:59 UTC, en los 19 pares.

**Datos:** velas de Deriv del 2026-10-26 al 2027-01-18. Deriv guarda un año, así que se descargan después.
Evaluación **única** después del 2027-01-18.

**Hipótesis H40 (α = 0,05). Criterios (todos):**
1. ≥ 300 operaciones;
2. p < 0,05 frente al equilibrio del **pago real** de Deriv a esa hora (consultado con `proposal` antes de evaluar;
   si no se puede consultar, 85 %);
3. Wilson 95 % por encima de ese equilibrio.

**Consecuencia:** si pasa, se propone al usuario una demo automática en Deriv con su API oficial.

**Nota (2026-10-29, 22:05 UTC, después del pre-registro y antes de ver datos nuevos):** Deriv no permite contratos de
divisas de menos de 5 horas de 21:00 a 23:59 UTC (nota del Estudio 39). Por eso la consecuencia anterior **no se puede
cumplir**: el Estudio 40 se conserva sin cambios (regla, datos, criterios y fecha), pero solo como medida científica de
si la reversión de las 22 UTC con el precio de Deriv persiste a 15 min. Aunque pase, **no** se propondrá ninguna
operación en Deriv. Como no hay pago real a esa hora, el criterio 2 usa el 85 % (equilibrio 54,05 %), tal como prevé
el propio pre-registro.

**Nota de procedimiento del Estudio 40 (2026-12-17, rutina; ANTES de escribir su evaluador y sin descargar velas de
Deriv posteriores al 2026-10-25; no cambia la regla, los datos, los criterios ni la fecha):** lo que el pre-registro no
fijaba, y cómo se programa:
1. **Comando y fecha:** `tbot research study40`, una sola vez, desde el 2027-01-19 00:00 UTC; antes sale con error
   (código 1: la orden no se pone en la cola antes). Si ya existe `results/estudio40/confirmacion.json`, sale con 0 sin
   descargar ni mostrar nada.
2. **Datos:** velas de 1 min de Deriv (`ticks_history`, `style: candles`, `granularity: 60`, el precio de Deriv tal cual,
   como en los Estudios 36 y 39), de 19:30 a 00:10 UTC de cada día UTC del 2026-10-26 al 2027-01-18 (el mismo tramo que
   `study36.deriv_month`), en los 19 pares de `live/nocturna.py`. Se piden por día (no por mes) y se guardan en
   `data/raw/deriv_velas_conf/<par>/<día>.parquet`, separadas de las de desarrollo.
3. **Regla:** la MISMA función del Estudio 39 (`study39.trades`, N = 20, K = 2, entrada en la apertura de t, salida al
   cierre de t + 14, una a la vez por par contando desde las 22:00), con la muestra empezando el 2026-10-26; después se
   quedan las operaciones con t de 22:00 a 22:59 UTC y fecha de t del 2026-10-26 al 2027-01-18. Es exactamente la
   lectura «22 UTC» de H39a (las de las 23 h van después y no pueden bloquear ninguna de las 22 h).
4. **Resultado:** signo de (cierre de t + 14 − apertura de t); |diferencia| < 1e-9 es empate: cuenta como operación,
   pero no entra en el acierto ni en la binomial (como en 36 y 39). Si falta la vela de entrada o la de salida, la
   operación no tiene resultado y no cuenta.
5. **Criterios (todos; H40 «CONFIRMA» solo si se cumplen los tres):** operaciones con resultado (empates incluidos,
   como «operaciones» en el 39) ≥ 300; binomial unilateral p < 0,05 frente a 54,05 % (pago 85 %, nota del
   2026-10-29); límite inferior de Wilson 95 % (z = 1,96) > 54,05 %. Con menos de 300 no se espera más: NO CONFIRMA
   (el pre-registro fija el periodo).
6. **Fallos:** si Deriv no responde tras los reintentos (fallo de red), sale con código 3 sin escribir nada (la cola la
   repite); los días ya descargados se conservan. Si Deriv devuelve un mensaje de error, sale con error (código 1).
   **Integridad (antes de calcular nada):** de las noches de domingo a jueves (UTC) de la muestra, cada par debe tener
   alguna vela entre las 22:00 y las 22:59 en al menos el 80 %; si no, error (código 1), sin evaluar, y se decide en una
   nota nueva antes de evaluar (protege de que Deriv devuelva vacío o «las velas de hoy» fuera de su historial; docs/04,
   ítems 47–48). Las noches de domingo a jueves sin velas se listan en el informe.
7. **Informativo (no decide):** acierto con empate perdido, EV al 85 %, CALL y PUT, acierto por par, operaciones por
   noche y la referencia del desarrollo (H39a a las 22 UTC: 56,7 %). No se calcula nada de otras horas.

**Enmienda a la nota de procedimiento del Estudio 40 (2026-12-17, rutina, el mismo día y todavía sin descargar velas de
Deriv posteriores al 2026-10-25; tras la revisión independiente; solo integridad e informe, no cambia regla, datos ni
criterios):**
- **Integridad, punto 6:** se cuentan solo las noches de **lunes a jueves** UTC (49 en la muestra) y una noche cuenta
  como «con velas» solo si tiene **al menos 30** velas entre las 22:00 y las 22:59. Motivo: desde el 2026-11-01 (horario
  de invierno de Nueva York) las 22 UTC son la reapertura del domingo, que Deriv podría abrir más tarde (12 domingos), y
  los jueves 2026-12-24 y 2026-12-31 son festivos; con la versión anterior, 14 noches vacías (77 %) habrían dado error
  sin que los datos estuvieran mal. Las operaciones de los domingos SIGUEN en la muestra (la regla no cambia). El error
  de integridad lista las fechas.
- **Caché:** un día sin velas no se guarda (se vuelve a pedir en cada corrida), para que una respuesta vacía pasajera
  no quede fijada. En GitHub la caché no persiste entre corridas.
- **Informativo:** «operaciones por noche» se divide entre las noches con alguna operación (así se llama en el informe).
- **Para leer el resultado (no decide):** el desarrollo (abril–septiembre) fue en horario de verano, cuando las 22 UTC
  eran las 18:00 de Nueva York; en la confirmación (casi toda en invierno) son las 17:00, la hora del cambio de día, y el
  domingo la banda de Bollinger usa cierres del viernes. Es la hora UTC pre-registrada, pero otra fase del día.

**Precisión de la nota del Estudio 40 (2026-12-25, sesión local; revisión independiente del código, todavía sin
descargar velas de Deriv posteriores al 2026-10-25; no cambia regla, datos ni criterios; registro de errores 74):** un
día que Deriv devuelve sin ninguna vela (salvo los sábados, con el mercado cerrado) se vuelve a pedir 2 veces más en la
misma corrida, con pausa, antes de darlo por vacío, para que una respuesta vacía pasajera no quite noches de la muestra
sin aviso (la comprobación de integridad solo salta con más de 9 noches malas por par). El informe lista también las
noches de domingo sin velas a las 22 h; es solo informativo y no entra en la comprobación de integridad, como dice la
enmienda.

## Estudio 41 — señales de BTC juzgadas con el precio que parece usar IQ Option: promedio de Binance, Bybit y OKX (pre-registro, 2026-10-30, ANTES de descargar velas de Bybit y OKX del periodo)

**Origen: captura del usuario** (IQ Option, Bitcoin «Binaria», 2026-10-29 23:06:57 Bogotá = 2026-10-30 04:06:57 UTC).

En la captura:
- precio 77 925,99;
- abajo, compra/venta 77 925,5690 / 77 925,5680. Tiene 4 decimales y 0,001 de diferencial: es un precio
  **calculado**, no el libro de una bolsa.

Precios de las bolsas en ese segundo (Binance y OKX, velas de 1 s) o en el cierre de ese minuto (el resto):

| Bolsa | Precio |
|---|---|
| Binance | 77 934,00 |
| OKX | 77 925,0 |
| Bybit | 77 918,9 |
| Bitget | 77 929,12 |
| KuCoin | 77 930,6 |
| Gate | 77 917,8 |
| Coinbase (en dólares) | 77 725,46 |

- El promedio de Binance, Bybit y OKX da 77 925,97; el de las seis bolsas en USDT, 77 925,9.
- Las 31 velas de 1 min de la captura (22:36–23:06 Bogotá), leídas en píxeles (±2 USD), se parecen más a ese
  promedio que a Binance solo, que va unos 10 USD más arriba.

Conclusión provisional: IQ Option liquida BTC con un **promedio de bolsas en USDT**, de composición exacta desconocida.

**La binaria de BTC de IQ Option (lo que muestra la misma captura):**
- vencimiento fijo (23:15);
- la compra se cierra 5 min antes (a las 23:06:57 quedaban 3:03 para comprar);
- pago 87 %.

Es el caso R = 5 del Estudio 19: 53,22 % con el precio de Binance, por debajo del equilibrio de 53,48 %.
Consecuencia directa de un resultado ya medido (no es un estudio nuevo): **la binaria de BTC de IQ Option no tiene
ventaja con nuestro modelo**, ni siquiera con el precio de Binance. Queda por saber qué duraciones y pago tiene el
«blitz» de BTC (se pidió al usuario).

**Pregunta del Estudio 41:** la ventaja de 1 min, ¿sobrevive al promedio de varias bolsas en USDT?
- Es un diagnóstico: si no sobrevive a 1 min, menos sobrevivirá a 3–5 min.
- La respuesta decide si el modelo de BTC sirve en IQ Option o si hay que aprender con su precio reconstruido
  (idea 0 de docs/10).

**Señales:** las de H20a (las mismas de los Estudios 37 y 38): predicciones mes a mes 2025-09-01 → 2026-10-25
(`results/estudio20/predicciones.parquet`), política EV ≥ 0,02 con pago del 85 %.

**Precio de juicio:**
- velas de 1 min de BTC/USDT al contado de Binance, Bybit y OKX, de sus API públicas;
- precio compuesto = promedio simple de los tres cierres del minuto. Si falta alguna de las tres, la operación no se
  cuenta;
- resultado = signo(compuesto de la vela t + 1 − compuesto de la vela t), con la misma alineación que los Estudios 37
  y 38: la señal se decide en el segundo 50 de la vela t y el clic a +10 s cae en su cierre. Empate si la diferencia
  es menor de 0,005.

**Hipótesis (Bonferroni α = 0,025):**
- **H41a:** todas las señales de H20a, juzgadas con el compuesto;
- **H41b:** solo las de probabilidad ≥ 0,60.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p binomial < 0,025 frente a 54,05 % (pago 85 %, como en los Estudios 37 y 38);
3. Wilson 95 % > 54,05 %;
4. EV > 0 en ≥ 60 % de los meses.

**Informativo:**
- las mismas señales juzgadas con Bybit solo, con OKX solo y con Binance (velas de su API, como referencia);
- coincidencia de resultados entre Binance y el compuesto, y acierto cuando no coinciden.

**Expectativa declarada:** entre Coinbase (52,2 %) y Binance (57,6 %). El compuesto incluye a Binance con un tercio del
peso.

**Consecuencia:**
- Si H41a o H41b pasa: se pre-registra un estudio del blitz de BTC con la duración y el pago reales que dé el usuario.
- Si ninguna pasa: el modelo de BTC no sirve con el precio de IQ Option. Solo quedaría entrenar un modelo nuevo con
  el precio compuesto (idea 0), con pre-registro propio.

## Estudio 42 — blitz de BTC de IQ Option (3 min, pago 86 %): modelo que aprende con el precio compuesto (pre-registro, 2026-10-30, ANTES de ver el resultado del Estudio 41 y de calcular nada a 3 min con el compuesto)

**Origen:** segunda captura del usuario (IQ Option, Bitcoin «Blitz», 2026-10-29 23:15:34 Bogotá = 04:15:34 UTC):
- vencimiento fijo de **3 min desde la compra** (no se puede cambiar);
- beneficio 86 %, así que el equilibrio es 1/1,86 = 53,76 %;
- precio 78 210,15 (compra/venta con 4 decimales). Un instante antes de una caída brusca, Binance marcaba 78 218,26 y
  OKX 78 213,1. Con Bybit cerca de 78 199, el promedio de las tres da unos 78 210: **otra vez el promedio, no Binance**.

Es la idea 0 de docs/10 («aprender con el precio de la plataforma») aplicada al único contrato corto de BTC que tiene
el usuario. La binaria (5–20 min, pago 87 %) ya quedó sin ventaja (Estudio 41, R = 5 del Estudio 19).

**Precio compuesto:** promedio simple de los cierres de 1 min de BTC/USDT al contado de Binance, Bybit y OKX, con las
mismas velas y la misma caché que el Estudio 41 (`data/raw/bolsas_usdt/`), ampliadas hacia atrás hasta 2024-08 para
entrenar.

**Etiqueta:**
- decisión en el segundo 50 de la vela t; clic a +10 s, que cae en el cierre de t;
- el blitz dura 3 min, así que resultado = signo(compuesto(t + 3) − compuesto(t)), con los cierres de cada minuto;
- empate si la diferencia es menor de 0,005.

**Variables:** las del modelo H16b / Estudio 20 (vela anterior de Binance y bloque parcial hasta el segundo 50 con
velas de 1 s de Binance) más tres del compuesto, todas conocidas en el segundo 50 de t (vol = exp(lvol60) de la vela
t − 1, como en las demás):
1. `c_r1` = log(compuesto(t − 1) / compuesto(t − 2)) / vol;
2. `c_r3` = log(compuesto(t − 1) / compuesto(t − 4)) / (vol · √3);
3. `c_disp` = diferencia en puntos básicos entre Binance y el compuesto al cierre de t − 1, menos su media de los 60
   minutos anteriores (qué bolsa va adelantada).

**Modelo y periodo:** la receta del Estudio 20, sin cambios salvo la etiqueta:
- GBM mes a mes, periodo de prueba 2025-09-01 → 2026-10-25;
- cada mes se entrena solo con los 12 meses anteriores (el último 20 % para calibrar), con purga de 5 min porque la
  etiqueta dura 3;
- mismos ajustes de `config/research.toml`;
- tasa de empates estimada con las 1 440 etiquetas anteriores ya conocidas (desfase de 5 min).

**Política:** EV estimado ≥ 0,02 con pago del 86 % y empate reembolsado (con el compuesto casi no hay empates).

**Hipótesis (Bonferroni α = 0,025):**
- **H42a:** todas las operaciones de la política;
- **H42b:** solo las de probabilidad ≥ 0,60.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,76 %;
3. Wilson 95 % > 53,76 %;
4. intervalo del EV (bootstrap por semanas, 97,5 %) por encima de 0;
5. EV > 0 en ≥ 60 % de los meses.

Las operaciones de 3 min se solapan (una por minuto). Por eso el criterio 4 usa bloques semanales.

**Informativo:**
- una a la vez (sin operaciones solapadas);
- referencia: el mismo modelo entrenado con la etiqueta de **Binance** a 3 min y juzgado con el compuesto. Mide si
  aprender con el precio de la plataforma ayuda;
- acierto en el horario del usuario (21:00–01:00 Bogotá).

**Expectativa declarada:** dudosa. A 3 min, con el precio de Binance, el modelo dio 54,1 % (Estudio 18, otro periodo).

**Consecuencia:**
- Si H42a o H42b pasa: se pre-registra su confirmación con datos posteriores al 2026-10-25 (evaluación única después
  del 2027-01-18) y se construye un modo de práctica para el blitz (aviso en el segundo 50 con el precio compuesto).
- Si no pasa: el blitz de BTC de IQ Option queda **sin señal**.

El resultado del Estudio 41 se lee después de este commit y no cambia este diseño.

**Resultado del Estudio 41 (aplicado mecánicamente; `results/estudio41/resultado.json`; las tres bolsas completas,
604 805 minutos cada una): H41a NO PASA (solo por el criterio de los meses); H41b PASA.**

| Hipótesis | Operaciones | Acierto con el compuesto [lím. inf.] | EV (pago 85 %) | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|
| H41a (todas) | 22 129 | **55,48 %** [54,81 %] | +0,026 | 8 de 14 (57 %) | no pasa (criterio 4) |
| H41b (p ≥ 0,60) | 5 185 | **58,64 %** [57,26 %] | +0,081 | 9 de 10 | **pasa** |

Las mismas señales juzgadas con cada bolsa por separado (informativo):

| Precio de juicio | Todas | p ≥ 0,60 |
|---|---|---|
| Binance | 57,60 % | 62,53 % |
| OKX | 54,90 % | 57,43 % |
| Bybit | 54,26 % | 57,00 % |
| Compuesto (promedio de las tres) | 55,48 % | 58,64 % |
| *Coinbase (Estudio 37, en dólares)* | *52,22 %* | *53,75 %* |
| *Deriv (Estudio 38, en dólares)* | *52,36 %* | *53,20 %* |

- El resultado coincide entre Binance y el compuesto en el 92,6 % de las operaciones. Cuando no coincide, Binance da
  la razón al modelo el 59,1 % de las veces.
- En H41b no hubo señales con p ≥ 0,60 en 2026-01, 2026-04, 2026-05 ni 2026-06: se concentran en algunos meses, como
  ya se vio en el Estudio 20.

**Lectura:**
- Una parte grande de la ventaja **sí sobrevive** en las otras bolsas en USDT (OKX, Bybit) y en su promedio. Se pierde
  en las bolsas en dólares (Coinbase, Deriv). Probablemente las bolsas en USDT siguen a Binance en los mismos
  segundos, y las de dólares tienen su propio ruido (más la diferencia entre USDT y dólar).
- Para IQ Option, que liquida con un promedio en USDT, el filtro p ≥ 0,60 daría ~58,6 % **a 1 min**. Pero IQ Option no
  tiene BTC a 1 min. Su contrato corto es el blitz de 3 min (Estudio 42, ya pre-registrado).
- Es desarrollo con datos ya usados por el modelo (2025-09 → 2026-10-25). La confirmación con datos nuevos es el
  Estudio 43.

## Estudio 43 — confirmación: señales de alta confianza juzgadas con el precio compuesto (pre-registro, 2026-10-30, ANTES de mirar velas de Bybit u OKX posteriores al 2026-10-25)

**Señales:** las del Estudio 21, es decir, el modelo congelado `BTCUSDT-anticipada-k50-L10-35b764` con p ≥ 0,60 y la
política de H16b, del 2026-10-26 al 2027-01-18. Son las que guarda el registro diario (`results/registro/btc/`), con
los aciertos sellados.

**Precio de juicio:** el compuesto del Estudio 41: promedio simple de los cierres de 1 min de BTC/USDT al contado de
Binance, Bybit y OKX, con la misma alineación. Las velas se descargan después del 2027-01-18.

**Hipótesis H43 (α = 0,05). Criterios (todos):**
1. ≥ 300 operaciones;
2. p < 0,05 frente a 54,05 % (pago 85 %);
3. Wilson 95 % > 54,05 %.

**Evaluación:** una sola vez, después del 2027-01-18, junto con el Estudio 21. Si hay menos de 300 operaciones, se
informa el conteo y se espera hasta llegar a 300, con un máximo de 6 meses.

**Consecuencia:** si pasa, queda confirmado que las señales de 1 min de alta confianza sirven con un precio promedio
en USDT, como el de IQ Option. Aun así, solo serían operables donde exista un contrato de 1 min con ese precio.

**Nota de procedimiento del evaluador del Estudio 43 (2026-12-16, rutina; escrita ANTES del código, sin abrir
`results/registro/btc/` y sin descargar ninguna vela de Bybit u OKX posterior al 2026-10-25).** No cambia ningún
criterio; fija lo que el pre-registro no decía, siguiendo los Estudios 21 y 41 y las notas comunes del 2026-12-08:
1. **Señales:** exactamente las del evaluador del Estudio 21 (`confirmacion_btc.cargar`): registro `btc` sin los días
   declarados perdidos, modelo `BTCUSDT-anticipada-k50-L10-35b764`, EV ≥ 0,02 al 85 %, una por vela, con la marca exacta
   `umbral_060` (nota común 4). Las filas sin resultado en el registro (`null`, p. ej., la vela de las 23:59 UTC) se
   excluyen y se cuentan en `sin_resultado` (nota común 3), para que la muestra sea la misma del 21.
2. **Precio compuesto:** el del Estudio 41 (`study41.composite` y `study41.outcome`: cierre de t + 1 menos cierre de t,
   empate si |d| < 0,005; si falta alguna de las tres bolsas en t o en t + 1, la operación no se cuenta y va a
   `sin_compuesto`). Fuentes, porque desde GitHub (EE. UU.) las API de Binance y Bybit están bloqueadas: Binance, sus
   archivos diarios de 1 min (data.binance.vision, las mismas velas que su API); Bybit, el último precio de cada minuto
   de su archivo público diario (`registro.bybit_closes`; coincidió con el cierre de sus velas en 1 440 de 1 440 minutos
   el 2026-11-01); OKX, su API pública `history-candles` (`registro.okx_closes`). Es la misma receta del registro diario
   del blitz.
3. **Fin de la muestra:** solo se CUENTAN señales con resultado en el registro (nunca si ganan). Si hay ≥ 300 con vela
   ≤ 2027-01-18, la muestra es 2026-10-26 → 2027-01-18. Si no, se amplía de día en día, solo con días ya registrados
   (o declarados perdidos), hasta el primer día en que se llega a 300. «Un máximo de 6 meses» = la espera termina como
   mucho 6 meses después del 2027-01-18: la última vela posible es la del 2027-07-18; si ni así se llega a 300, se
   evalúa con lo que haya (criterio 1 no cumplido, veredicto «SIN DATOS SUFICIENTES»). Mientras la muestra esté
   incompleta solo se informa el conteo (código 3).
4. **Criterio 1** cuenta las operaciones juzgadas con el compuesto, incluidos los empates (como «operaciones» en el
   Estudio 41). Si por velas faltantes quedan menos de 300, no se cumple (no se amplía por eso). Criterios 2 y 3:
   binomial unilateral p < 0,05 frente a 1/1,85 exacto y Wilson 95 % (z = 1,96) > 1/1,85; el acierto excluye empates.
5. **Datos que no llegan:** si Binance o Bybit no tienen el archivo de un día (404) o OKX no devuelve ninguna vela de ese
   día, y ese día terminó hace menos de 14 días, se espera (código 3). Pasados 14 días (la misma regla mecánica de los
   días perdidos), sus operaciones quedan sin compuesto y el informe lista el día. Cualquier otro fallo de red es error
   (código 1) y no se escribe nada. La regla solo mira si el dato existe, nunca un resultado.
6. **Informativo (no decide):** las mismas señales con Binance, Bybit y OKX por separado; coincidencia del resultado de
   Binance (1 min) con el del registro (1 s, clic a +10 s) y con el compuesto; acierto cuando Binance y el compuesto no
   coinciden; CALL y PUT; horario del usuario (02:00–05:59 UTC); EV con pago 85 %.
7. Evaluación única desde el 2027-01-19 (antes: error, sin leer el registro); con el resultado ya escrito
   (`results/estudio43/confirmacion.json`), sale sin leer ni mostrar nada (código 0). Comando `tbot research study43`.

*Enmienda del punto 5 (2026-12-16, mismo día, tras la revisión independiente; antes de descargar ninguna vela y sin abrir
el registro; registro de errores 71):* un fallo de red pasajero (sin respuesta, conexión caída, tiempo agotado, o una
respuesta que no sea 404) ya no es error: se espera (código 3, con `::error::` visible) y la cola repite la orden. Nunca
se escribe nada con descargas a medias. Solo cambia cuándo se evalúa, no qué se mide.

*Precisión de la nota del Estudio 43 (2026-12-25, sesión local; revisión independiente del código, ANTES de descargar
ninguna vela de Bybit u OKX posterior al 2026-10-25 y sin abrir `results/registro/btc/`; ningún criterio de aprobación
cambia; registro de errores 74):*
- **Tope de la espera (punto 3):** «un máximo de 6 meses» se lee como en los Estudios 44, 46, 49, 52 y 55: seis meses
  desde el inicio de la muestra, con la vela del **2027-04-26** como última posible (antes, la del 2027-07-18). Los
  pre-registros del 43 y del 44 se escribieron la misma noche con la misma frase, y los posteriores del mismo autor (49,
  52 y 55) escriben esa fecha. Una frase, una sola lectura.
- **Qué se cuenta para fijar el final (puntos 3 y 4):** las mismas «operaciones» del criterio 1, es decir, señales con
  resultado en el registro y con precio compuesto en t y en t + 1. Solo se mira si el precio existe, nunca si la señal
  gana. Si con las velas hasta el 2027-01-18 hay 300 o más, la muestra es esa; si no, se suman días enteros ya
  registrados, de uno en uno, hasta llegar a 300 o al tope. Antes se contaban las señales del registro: en una muestra
  ampliada que llegara justo a 300, bastaba un minuto sin precio de una bolsa para quedar en 299 y escribir «SIN DATOS
  SUFICIENTES» como veredicto definitivo, aunque el día siguiente ya estuviera registrado.
- **Días sin datos (punto 5):** antes de dar por perdido un día viejo (404, o OKX sin ninguna vela), se vuelve a pedir 2
  veces más en la misma corrida, con pausa. Si a una bolsa le faltan más de 3 días de la muestra, lo más probable es que
  la fuente cambió (dirección o formato): no se escribe nada y se espera (código 3, con `::error::` visible) hasta que
  se revise y se anote en el registro de errores. Con 3 días o menos sigue la regla anterior: sus operaciones quedan sin
  compuesto y el informe lista los días.

*Aclaración de esa precisión (2026-12-26, sesión local; antes de evaluar nada, sin abrir el registro y sin descargar
datos posteriores al 2026-10-25; ninguna regla cambia; registro de errores 76):*
- **Tope:** en el primer punto sobra el Estudio 49. La frase «un máximo de 6 meses» solo la comparten el 43, el 44 y el
  46; el 52 y el 55 escriben la fecha 2027-04-26 y terminan en esa vela, igual que el 44 y el 46; el 49 (y el 58, que lo
  copia) usa el 2027-04-26 como primer día excluido y termina en la vela del 2027-04-25. El tope del 43 sigue siendo la
  vela del 2027-04-26. *(Corregido ese mismo día, nota común 11: el 49 sí tiene esa frase; los topes no cambian.)*
- **Días sin datos:** «OKX sin ninguna vela» es una respuesta normal de OKX sin velas. Un error de su API (llega con
  HTTP 200, un código distinto de «0» y ninguna vela) es «una respuesta que no sea 404» de la enmienda del punto 5: se
  espera (código 3). Lo mismo un archivo de Bybit que solo trae la cabecera. El código confundía el primero con un día
  sin velas y el segundo con un día con datos; se corrige después de esta aclaración.

**Resultado del Estudio 42 (aplicado mecánicamente; `results/estudio42/resultado.json`): H42a PASA; H42b no pasa
(pocas operaciones).**

| Hipótesis | Operaciones (por día con señal) | Acierto [lím. inf.] | EV por operación [IC 97,5 %] | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|
| H42a (política EV ≥ 0,02 al 86 %) | 13 066 (34) | **55,34 %** [54,48 %] | +0,029 [+0,013; +0,048] | 12 de 13 | **pasa** |
| H42b (p ≥ 0,60) | 242 | 60,33 % [54,05 %] | +0,122 [−0,005; +0,208] | 2 de 2 | no pasa (< 300 y IC del EV) |

Equilibrio: 53,76 %. En 2025-09 la política no hizo ninguna operación. El único mes negativo fue 2026-05 (52,6 %).

**Informativo (H42a):**

| Variante | Operaciones | Acierto | EV |
|---|---|---|---|
| Una a la vez (sin solaparse) | 9 545 | 55,22 % [54,22 %] | +0,027 [+0,008; +0,045] |
| Referencia: el mismo modelo entrenado con la etiqueta de Binance | 26 239 | 54,88 % | +0,021 |
| Solo en el horario del usuario (21:00–01:00 Bogotá) | 1 589 (5 por noche) | 56,81 % [54,36 %] | +0,057 [+0,007; +0,103] |

**Lectura:**
- Con el precio que usa IQ Option, reconstruido como el promedio de Binance, Bybit y OKX, el blitz de BTC de 3 min
  muestra una ventaja **pequeña pero estable** en desarrollo: 55,3 % frente al 53,8 % necesario. Equivale a unos
  +3 centavos por cada dólar apostado.
- **Aprender con el precio de la plataforma ayuda.** El modelo entrenado con el promedio gana más por operación que el
  entrenado con Binance (+0,029 frente a +0,021) y es más selectivo.
- En el horario del usuario el acierto fue mayor (56,8 %), pero es una lectura *post hoc*, con pocas operaciones.
- Es desarrollo: los meses de prueba se predicen sin mirar el futuro, pero el diseño ya se conocía. **Falta la
  confirmación con datos nuevos (Estudio 44).** Hasta entonces, solo práctica en la cuenta demo.
- Supuestos que la confirmación no puede comprobar:
  - el promedio de tres bolsas es una aproximación del precio de IQ Option, verificada en dos momentos;
  - el clic cae 10 s después del aviso, es decir, el blitz empieza al cierre de la vela;
  - el pago sigue en 86 %.

## Estudio 44 — confirmación del blitz de BTC con el precio compuesto (pre-registro, 2026-10-30, ANTES de entrenar el modelo congelado y de mirar datos posteriores al 2026-10-25)

**Modelo congelado:**
- la receta exacta del Estudio 42 (mismas variables, etiqueta del compuesto a 3 min, GBM y calibración);
- entrenado **una sola vez** con los 12 meses del 2025-10-26 al 2026-10-25, el último 20 % para calibrar, con purga
  de 5 min;
- se guarda en `config/modelos/BTCUSDT_blitz3_compuesto.pkl`; el SHA-256 y los datos del entrenamiento van en
  `config/senal_blitz.json`;
- no se vuelve a entrenar ni se cambia hasta la evaluación. El modo de práctica usa este mismo modelo.

**Política:** la de H42a: EV estimado ≥ 0,02 con pago del 86 %. La tasa de empates es la del entrenamiento (con el
compuesto es casi cero).

**Datos:** del 2026-10-26 al 2027-01-18:
- velas de 1 s de Binance (archivos diarios públicos), para las variables del segundo 50;
- cierres de 1 min de Binance, Bybit y OKX, para las variables y el resultado con el compuesto.

Se descargan después del 2027-01-18.

**Hipótesis (Bonferroni α = 0,025):**
- **H44a:** todas las horas;
- **H44b:** solo el horario del usuario: decisión de 02:00 a 05:59 UTC (21:00–00:59 Bogotá).

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,76 %;
3. Wilson 95 % > 53,76 %.

Si H44b no llega a 300 operaciones, se informa el conteo y se espera hasta llegar, con un máximo de 6 meses.

**Evaluación:** una sola vez, después del 2027-01-18.

**Consecuencia:**
- Si pasa, el aviso del blitz queda confirmado para seguir practicando en la cuenta demo.
- Operar con dinero real sigue prohibido sin una autorización expresa y específica del usuario.
- Si no pasa, el blitz de BTC queda sin señal y se retira el modo de práctica.

## Estudio 45 — «Le di $1 000 a ChatGPT»: cinco estrategias típicas de BTC, elegir las dos mejores y ver qué pasa después (pre-registro, 2026-10-30, ANTES de calcular nada)

**Origen:** audio de un video corto que mandó el usuario (85 s, transcrito en local). El autor pidió a ChatGPT cinco
estrategias «rentables» para Bitcoin, las pasó a Pine Script y las probó en TradingView sobre el pasado:
- tres perdieron;
- dos ganaron +927 % y +1 588 % en 6 meses («500 dólares serían 8 440; 44 dólares al día»).

No dice las reglas, la temporalidad, el apalancamiento ni las comisiones.

**Qué se mide:** el método, no sus cifras.
1. Elegir las 2 mejores de 5 estrategias en un periodo pasado, ¿predice algo del periodo siguiente?
2. ¿Cuánto apalancamiento hace falta para que una estrategia corriente dé +927 % o +1 588 % en 6 meses, y qué
   caída sufre por el camino?

**Las cinco estrategias** (las que ChatGPT suele proponer para BTC; fijadas antes de calcular). Todas compran y
venden en largo, sin apalancamiento, sobre velas de **4 h** de BTC/USDT de Binance, y deciden al cierre de la vela
para operar desde la siguiente:
1. **Cruce de EMA 9/21:** dentro mientras la EMA 9 esté por encima de la EMA 21.
2. **RSI (14):** entra cuando el RSI cruza hacia arriba el 30; sale cuando cruza hacia abajo el 70.
3. **MACD (12, 26, 9):** dentro mientras el MACD esté por encima de su señal.
4. **Bollinger (20, 2):** entra cuando el cierre queda bajo la banda inferior; sale cuando supera la media de 20.
5. **Supertrend (ATR 10, multiplicador 3):** dentro mientras la tendencia sea alcista.

Referencia: comprar y mantener.

**Costos:** 0,1 % por lado (comisión de contado de Binance); informativo: sin costos (lo que TradingView usa por
defecto).

**Datos y ventanas:**
- velas de 1 min de BTC/USDT de Binance del 2020-12 al 2026-10-25, agrupadas en 4 h;
- semestres consecutivos desde el 2021-01-01, con el último del 2026-04-25 al 2026-10-25, el equivalente a «hace 6
  meses» del video;
- no se usa nada posterior al 2026-10-25.

**Procedimiento:** en cada semestre k se eligen las 2 estrategias con mayor rendimiento, con costos. Se mide su
rendimiento en el semestre k + 1 y se compara con el promedio de las 5 y con comprar y mantener.

**Hipótesis H45 (α = 0,05):** en el semestre siguiente, las 2 elegidas rinden más que el promedio de las 5. Se usa
una prueba de signos sobre los pares de semestres, unilateral.

**Informativo:**
- en el último semestre: el rendimiento de cada estrategia;
- el apalancamiento constante que haría falta para llegar a +927 % y +1 588 %, y la mayor caída del capital con ese
  apalancamiento;
- lo mismo con velas de 1 h.

**Expectativa declarada:** H45 no pasa. Las elegidas no deberían destacar después (los Estudios 8, 9, 17 y 22 ya
mostraron que estos indicadores no tienen ventaja). Las cifras del video deberían requerir mucho apalancamiento o
errores de prueba.

**Nota de implementación (2026-10-30, antes de calcular):**
- Los semestres van anclados al final: el último es [2026-04-26, 2026-10-26), es decir, incluye el 25 de octubre
  completo. Los anteriores retroceden de 6 en 6 meses, y el primero empieza el 2021-04-26.
- Los meses previos (desde 2020-12) solo sirven para calentar los indicadores.
- Cada vela de 4 h cuenta en el semestre en que abre.

**Resultado del Estudio 45 (aplicado mecánicamente; `results/estudio45/resultado.json`): H45 NO PASA.**

| Temporalidad | Las 2 elegidas superan al promedio de las 5 en el semestre siguiente | p (signos) |
|---|---|---|
| 4 h (principal) | 6 de 10 | 0,377 |
| 1 h (informativo) | 8 de 10 | 0,055 |

Con 4 h, el promedio de las elegidas en el semestre siguiente fue **+2,7 % por semestre**. Comprar y mantener dio
+10,0 % en los mismos 10 semestres.

**Último semestre (2026-04-26 → 2026-10-25, «hace 6 meses» del video), 4 h, sin apalancamiento:**

| Estrategia | Con costos (0,1 %) | Sin costos | Operaciones |
|---|---|---|---|
| MACD | +9,9 % | +18,6 % | 38 |
| Supertrend | +2,7 % | +5,5 % | 13 |
| Bollinger | 0,0 % | +4,9 % | 24 |
| EMA 9/21 | −8,2 % | −2,6 % | 29 |
| RSI 30/70 | −8,5 % | −7,8 % | 3 |
| *Comprar y mantener* | *+3,3 %* | | |

- Ninguna de las dos mejores llega a +927 % ni con 50 veces de apalancamiento: el capital se liquida antes, aun sin
  contar los movimientos dentro de cada vela.
- **Lectura adicional (*post hoc*, `results/estudio45/maximo_con_apalancamiento.json`):** se tomó, en cada semestre
  desde 2021, la mejor estrategia y el mejor apalancamiento **después** de conocer el resultado, es decir, la
  elección más tramposa posible. El máximo fue +687 % (RSI con 10×, 2023-04 → 2023-10), con una caída del 86 % por el
  camino. Nunca se llega a +927 % ni a +1 588 %.

**Lectura:**
- Pedir estrategias a ChatGPT, probarlas en el pasado y quedarse con las que salieron bien no predice el futuro: las
  elegidas rinden en el semestre siguiente como las demás.
- Cifras de +927 % o +1 588 % en 6 meses con estas estrategias exigen al menos una de estas cosas:
  - mucho apalancamiento y un semestre muy favorable, con caídas de 60–90 % por el camino;
  - errores de la prueba de TradingView: sin comisiones, mirar el futuro con `request.security` o repintado,
    rellenos imposibles (docs/07);
  - elegir el periodo y los parámetros después de ver el resultado.
- Además el método mezcla tres sesgos: probar varias y mostrar las mejores (5 → 2), mirar solo el pasado y no
  restar costos.
- Nada de esto aplica al blitz: es otro mercado (contado o futuros con apalancamiento), no opciones de pago fijo.

## Estudio 46 — confirmación: blitz con filtro de confianza p ≥ 0,57 (pre-registro, 2026-10-31, ANTES de mirar datos posteriores al 2026-10-25)

**Origen:** exploración *post hoc* de las predicciones de desarrollo del Estudio 42
(`results/estudio42/predicciones.parquet`, 2025-09 → 2026-10-25). Pago 86 %, equilibrio 53,76 %:

| Filtro | Operaciones | Acierto | EV | Meses con EV > 0 |
|---|---|---|---|---|
| Política del Estudio 42 (p ≥ 0,548) | 13 066 | 55,34 % | +0,029 | 12 de 13 |
| p ≥ 0,56 | 6 117 | 56,11 % | +0,044 | 10 de 11 |
| p ≥ 0,57 | 2 896 | 56,94 % | +0,059 | 8 de 8 |
| p ≥ 0,58 | 1 349 | 57,67 % | +0,073 | 5 de 6 |
| p ≥ 0,60 | 242 | 60,33 % | +0,122 | 2 de 2 |

- El acierto sube con la confianza del modelo, como en los Estudios 20 y 41, pero las operaciones caen rápido.
- En el horario del usuario (21:00–01:00 Bogotá), p ≥ 0,57 deja 315 operaciones en 14 meses: menos de una por
  noche. Para practicar sigue siendo mejor la política completa (unas 4–5 por noche).

**Regla:** el modelo congelado del Estudio 44 (`BTCUSDT-blitz3-compuesto-0f8694`), con la política de H42a, solo
cuando la probabilidad de la dirección es ≥ 0,57.

**Datos y evaluación:** los mismos del Estudio 44 (2026-10-26 → 2027-01-18), evaluados una sola vez junto con él.

**Hipótesis H46 (α = 0,025, para no inflar los falsos positivos junto al Estudio 44). Criterios (todos):**
1. ≥ 300 operaciones (si no llega, se informa el conteo y se espera, con un máximo de 6 meses);
2. p < 0,025 frente a 53,76 %;
3. Wilson 95 % > 53,76 %.

**Consecuencia:**
- Si pasa, queda confirmado que en el blitz conviene filtrar por confianza cuando el usuario tenga más horas libres.
- No cambia el modelo ni la política del Estudio 44.

## Nota de solidez del Estudio 42: ¿qué promedio usa IQ Option? (2026-10-31, *post hoc*, solo datos de desarrollo)

**Medición:** señales del Estudio 42 de octubre de 2026 (1 → 25), juzgadas con distintos promedios. Velas de 1 min de
KuCoin y Bitget descargadas para ese mes; Gate solo guarda 7 días y queda fuera.

| Promedio de juicio | Operaciones | Acierto | Resultados distintos del de 3 bolsas (a favor del de 3 / de este) |
|---|---|---|---|
| 3 bolsas (Binance, Bybit, OKX), con el que se entrenó | 569 | 56,77 % | — |
| 5 bolsas (+ KuCoin, Bitget) | 559 | 54,38 % | 16 (14 / 2; p = 0,002) |
| 4 bolsas, sin Binance | 558 | 54,48 % | 19 (15 / 4; p = 0,010) |
| Binance sola | 543 | 55,80 % | 22 (13 / 9) |

- Los resultados a 3 min del promedio de 3 bolsas y del de 5 coinciden en el 98,5 % de los minutos. Aun así, las
  diferencias caen justo en las operaciones del modelo, como con Binance y Coinbase (Estudio 37).
- La ventaja depende de **qué promedio exacto** use IQ Option. Con 5 bolsas, el acierto de octubre queda en ~54,4 %,
  apenas por encima del equilibrio (53,76 %).

**Lo que dicen las capturas del usuario hasta hoy** (evidencia débil, porque las lecturas de píxeles se hicieron a ojo):

| Promedio | Error medio frente a 27 velas leídas | Error cuadrático |
|---|---|---|
| 3 bolsas | +0,93 USD | 3,26 |
| 5 bolsas | +3,07 USD | 4,26 |
| 6 bolsas | +4,29 USD | 5,13 |
| Binance sola | −9,61 USD | 10,81 |

- En el punto exacto de las 23:06:57: 3 bolsas 77 925,97; IQ Option 77 925,99; 5 bolsas 77 927,52.
- Las capturas favorecen al de 3 bolsas, pero hace falta confirmarlo.

**Cómo se resuelve:**
- El modo blitz graba, tras cada aviso, el precio de 6 bolsas cada segundo (`precios.jsonl`).
- `tbot blitz comparar` mide qué promedio coincide con el precio de entrada exacto que el usuario anota de IQ Option.

**Regla fijada hoy:**
- Con ≥ 10 operaciones comparables, si el promedio con menor error cuadrático no es el de 3 bolsas, se avisa al
  usuario y el modo de práctica se marca «precio no verificado».
- El Estudio 44 se evalúa igual con el promedio pre-registrado (3 bolsas). Su consecuencia práctica depende de esta
  verificación.

## Estudio 47 — el modelo del blitz juzgado con el precio reconstruido de IQ Option (pre-registro, 2026-10-31, ANTES de descargar el historial de Gate y de calcular nada)

**Origen: seis capturas del usuario del 2026-10-31 (00:39:49 → 00:40:54 Bogotá)**, Bitcoin «Blitz» y «Binaria», con
la hora de IQ Option al segundo.

*Medición 1 — precio exacto:* las 6 etiquetas de precio, frente a 6 bolsas grabadas cada segundo:

| Promedio | Error medio | Error cuadrático |
|---|---|---|
| Binance sola | −33,3 USD | 33,3 |
| OKX sola | +14,0 USD | 14,2 |
| 3 bolsas (Binance, Bybit, OKX) | −1,6 USD | 2,0 |
| 5 bolsas (+ KuCoin, Bitget) | +1,7 USD | 2,0 |
| 6 bolsas (+ Gate) | +4,7 USD | 4,8 |

*Medición 2 — 275 cierres de velas de 1 min* (22:00 → 00:40 Bogotá):
- Se leyeron píxel a píxel: la escala era de 1,8 a 3,2 píxeles por dólar. Las 116 velas que aparecen en dos capturas
  difieren en 0,10 USD de media.
- Se compararon con los cierres de 1 min de 11 bolsas en USDT:
  - Binance −30,5 USD; OKX +16,5; promedio de 3 bolsas: error cuadrático 3,21;
  - el mejor promedio simple es Binance + OKX + Gate: 1,61.
- **Mezcla con pesos** (≥ 0, que suman 1):
  - con las 11 bolsas: Binance 0,33, OKX 0,21, Gate 0,32 y MEXC 0,13, error 1,39 USD;
  - es estable entre la primera y la segunda mitad de las velas;
  - el error que queda (más que el ruido de lectura) probablemente es un pequeño retraso del precio de IQ Option.
- MEXC no guarda historial en su API. Con las 4 bolsas que sí lo guardan, los pesos son:
  **Binance 0,336, Bybit 0,071, OKX 0,223, Gate 0,370** (error 1,54 USD).

**Precio «IQ reconstruido»:** ese promedio con pesos, con los cierres de 1 min de las cuatro bolsas. Para Gate se usan
sus archivos diarios públicos de velas de 1 min (download.gatedata.org). Los pesos salen de comparar niveles de
precio, no de resultados de operaciones: no adelantan nada sobre el acierto.

**Señales:** las predicciones de desarrollo del Estudio 42 (`results/estudio42/predicciones.parquet`, 2025-09-01 →
2026-10-25), con la política de H42a (EV ≥ 0,02 con pago del 86 %).

**Resultado de cada operación:** signo(IQ reconstruido(t + 3) − IQ reconstruido(t)), con la misma alineación del
Estudio 42. Si falta alguna bolsa, la operación no se cuenta.

**Hipótesis H47a (α = 0,025). Criterios (todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,76 %;
3. Wilson 95 % > 53,76 %;
4. intervalo del EV (bootstrap por semanas, 97,5 %) > 0;
5. EV > 0 en ≥ 60 % de los meses.

**Informativo:**
- con p ≥ 0,57;
- en el horario del usuario;
- coincidencia de resultados con el promedio de 3 bolsas.

**Consecuencia:**
- **Si H47a no pasa:** el modelo congelado no muestra ventaja con el precio que de verdad usa IQ Option. El modo de
  práctica se marca «sin ventaja con el precio de IQ Option» y se pre-registra un modelo nuevo que aprenda con el
  precio reconstruido (desarrollo y confirmación propios).
- **Si pasa:** se mantiene el modo de práctica. Se añade a la confirmación (antes de mirar datos nuevos) la misma
  medida con el precio reconstruido.

**Resultado del Estudio 47 (aplicado mecánicamente; `results/estudio47/resultado.json`; Gate completo, 604 799
minutos): H47a PASA.**

| Precio de juicio | Operaciones | Acierto [lím. inf.] | EV [IC 97,5 %] | Meses con EV > 0 |
|---|---|---|---|---|
| **IQ reconstruido** (Binance 0,336, Bybit 0,071, OKX 0,223, Gate 0,370) | 13 066 | **55,32 %** [54,47 %] | +0,029 [+0,011; +0,049] | 12 de 13 |
| *Promedio de 3 bolsas (Estudio 42)* | *13 066* | *55,34 %* | *+0,029* | *12 de 13* |

**Informativo:**
- con p ≥ 0,57: 56,83 % (2 896 operaciones);
- en el horario del usuario: 56,68 % (1 589);
- el resultado coincide con el de 3 bolsas en el 98,3 % de los minutos;
- octubre de 2026: 56,3 % (570), frente a 56,8 % con 3 bolsas y 54,4 % con la mezcla de 5 bolsas de la nota de
  solidez. **Esa mezcla no es la que usa IQ Option.**

**Lectura:**
- La ventaja de desarrollo del blitz **se sostiene con el precio que de verdad usa IQ Option**, reconstruido a partir
  de las capturas del usuario.
- La duda de la nota de solidez queda resuelta: el modelo es sensible a la mezcla de bolsas, pero la de IQ Option
  (con mucho peso de Binance, OKX y Gate) se comporta como la de entrenamiento.
- Sigue siendo desarrollo. Falta la confirmación con datos nuevos.

**Enmienda 1 al Estudio 44 (2026-10-31, antes de mirar datos posteriores al 2026-10-25):** se añade **H44c**, la
política de H44a juzgada con el precio IQ reconstruido (los mismos pesos, fijos), con los mismos criterios.
- La consecuencia práctica (seguir practicando el blitz) exige que pasen H44a **y** H44c. Es una exigencia más
  estricta, no una prueba más que pueda salir bien por azar.
- Gate se descarga de sus archivos diarios públicos.

**Nota de procedimiento a los Estudios 44 (H44c) y 52 (2026-11-14, sin mirar ningún acierto; no cambia criterios):**
Gate no publicó su archivo diario del 2026-11-06 (BTC ni ETH) y el registro diario dejaba ese día pendiente sin fin
(registro de errores, ítem 59). Desde hoy, si Gate sigue sin un día 5 días después, el día se registra igual y
`resultado_iq` queda vacío solo ese día. H44c (y su equivalente de ETH) se evalúa con los minutos que tengan precio
IQ reconstruido, como ya hacía `iq_price` (solo minutos con las 4 bolsas); H44a y el Estudio 52 (3 bolsas) no cambian.
Al evaluar en enero, informar cuántos días quedaron sin Gate. *(Ampliada el 2026-12-26 a un archivo dañado o un Gate que
no responde: nota común 11.)*

## Nota del blitz: ¿cuánto puede tardar el clic? (2026-11-03, informativa, solo datos de desarrollo; regla fijada ANTES de calcular)

**Pregunta:** el panel del blitz marca «TARDE» a los 15 s del aviso, un límite que viene del modelo de 1 min
(Estudio 16). El blitz dura 3 min y podría tolerar más demora. Se mide el acierto de la política de H42a si el clic
llega L segundos después del cierre de la vela, con L = 0, 5, 10, 15, 20 y 30 s.

**Método:**
- El precio IQ reconstruido (Estudio 47) solo existe en cierres de 1 min. Dentro de cada minuto se aproxima como el
  precio de Binance al segundo menos la diferencia entre Binance y el precio reconstruido, interpolada en línea recta
  entre los cierres de cada minuto.
- Con L = 0 la aproximación es exacta y debe reproducir el 55,32 % del Estudio 47 (control).
- Resultado = signo(IQ(t + 60 + L + 180) − IQ(t + 60 + L)).

**Regla fijada antes de calcular:**
- El nuevo límite «TARDE» del panel blitz será el mayor L cuyo límite inferior de Wilson (95 %) siga por encima de
  53,76 %, contado desde el aviso (segundo 50): límite = 10 + L.
- Si el control con L = 0 no reproduce el 55,32 % (±0,1 puntos), no se cambia nada.
- No cambia el modelo congelado ni ninguna confirmación: solo cuánto tiempo deja el panel para hacer clic.

**Resultado de la nota de la demora del clic (`results/estudio47/latencia.json`):** el control con L = 0 reproduce el
55,32 %.

| Demora tras el cierre (L) | Clic tras el aviso | Acierto [lím. inf.] | EV por operación |
|---|---|---|---|
| 0 s | 10 s | 55,32 % [54,47 %] | +0,029 |
| 5 s | 15 s | 55,22 % [54,37 %] | +0,027 |
| 10 s | 20 s | 54,90 % [54,05 %] | +0,021 |
| 15 s | 25 s | 54,64 % [53,78 %] | +0,016 |
| 20 s | 30 s | 54,63 % [53,77 %] | +0,016 |
| 30 s | 40 s | 54,19 % [53,33 %] | +0,008 |

- La ventaja del blitz baja despacio con la demora, porque el contrato dura 3 min.
- Por la regla fijada, el límite «TARDE» del panel blitz pasa a **30 s desde el aviso**. Con 30 s el límite inferior
  queda justo en el borde (53,77 % frente a 53,76 %), así que el panel recomienda clic **antes de 15 s**. Entre 15 y
  30 s muestra «aún vale», con la mitad de la ganancia esperada.
- El modo de 1 min (`/senales`) sigue con 15 s (Estudio 16).

## Estudio 48 — filtro de «racha reciente» del propio modelo de BTC 1 min (pre-registro, 2026-11-04, ANTES de calcular nada)

**Origen:**
- Lección de docs/10: lo único que sube el acierto es filtrar por confianza; las variables nuevas mejoran el log-loss
  pero no la política (Estudios 24 y 33).
- Las señales y la ventaja se concentran en algunos meses (Estudios 20 y 41; patrón de la Fase 1B: ventajas de ~55 %
  que se apagan por épocas). Si el acierto del modelo **persiste** de una semana a la siguiente, el acierto reciente ya
  conocido sería una segunda forma de «confianza», distinta de la probabilidad del modelo.
- En la literatura se conoce como *meta-etiquetado* (López de Prado, *Advances in Financial Machine Learning*, 2018,
  cap. 3) y, en su forma más simple, como «operar la curva de capital». Los foros de trading lo discuten mucho, con
  resultados mixtos. No lo encontré probado con un protocolo pre-registrado; ese texto no lo leí completo (solo lo cito
  como origen de la idea).

**Base (sin cambios):** el GBM de BTC/USDT 1 min del Estudio 33 sin las variables de reloj (`FEATURES` de la Fase 1B),
etiqueta a 1 min con entrada en la apertura de t + 1, walk-forward trimestral con 12 meses de entrenamiento y los
ajustes de `config/research.toml` (solo se lee). Mismos periodos: desarrollo 2022-01-01 → 2025-09-01 y verificación
2025-09-01 → 2026-10-01 (datos de Binance hasta 2026-09; nada posterior al 2026-10-25). Política base: EV estimado ≥
margen, pago 85 %, empate reembolsado.

**Filtro (reglas fijas, sin ajustar nada):** para cada operación de la política base decidida en la vela t se cuentan
solo las operaciones base anteriores **ya resueltas** (fin de su etiqueta ≤ apertura de t), sin empates:
- **H48a:** acierto de las últimas 500 operaciones resueltas ≥ 54,05 % (equilibrio con pago 85 %) → se opera; si no,
  se salta;
- **H48b:** acierto de las operaciones resueltas en los 7 días anteriores ≥ 54,05 %, si son al menos 50 → se opera.

La racha se calcula siempre con las operaciones **base** (también las que el filtro saltó), así que no se vuelve ciega
tras una mala racha. Muestra común: solo las operaciones base en las que la racha está definida (los primeros días de
cada periodo quedan fuera, para la base y para el filtro).

**Hipótesis (Bonferroni α = 0,025 cada una).** Criterios, todos:
1. desarrollo: acierto de las operaciones **tomadas** − acierto de las **saltadas** > 0, con el límite inferior del
   intervalo bootstrap por semanas (97,5 %, unilateral) por encima de 0;
2. desarrollo: EV por operación filtrado > EV base;
3. verificación: acierto tomadas > acierto saltadas y EV por operación filtrado > EV base;
4. ≥ 300 operaciones tomadas y ≥ 300 saltadas en cada periodo.

**Informativo:** operaciones por día y EV total por día (filtrado frente a base); acierto por trimestre; la correlación
entre el acierto de una semana y el de la siguiente (persistencia), sin veredicto.

**Expectativa declarada:** dudosa. Con decenas de miles de operaciones por trimestre, un acierto que cambia por épocas
debería verse; pero el filtro puede solo quitar operaciones al azar (como pasó con el filtro de DXY del Estudio 10).

**Consecuencia:**
- Si pasa: se pre-registra su confirmación con datos posteriores al 2026-10-25 (evaluación única después del
  2027-01-18), aplicada a las señales ya registradas del modelo congelado (H16b) y del blitz; no se toca ningún modelo
  congelado ni los modos en vivo.
- Si no pasa: «racha reciente del modelo» queda cerrada en docs/10.

### Resultado del Estudio 48 (2026-11-05; ejecutado en GitHub Actions el 2026-11-04 12:24 UTC, código 7c7902a; aplicado mecánicamente)

Archivo: `results/estudio48/resultado.json`. Pago 85 %, equilibrio 54,05 %, empate reembolsado.

| Hipótesis | Periodo | Base: ops / acierto / EV | Tomadas: ops / acierto / EV | Saltadas: ops / acierto / EV | Tomadas − saltadas [lím. inf. 97,5 %] |
|---|---|---|---|---|---|
| H48a (últimas 500) | Desarrollo | 219 355 / 56,60 % / +0,044 | 169 477 / 57,19 % / +0,053 | 49 878 / 54,69 % / +0,011 | +2,50 pp [+1,80] |
| H48a | Verificación | 62 856 / 56,49 % / +0,041 | 47 928 / 57,45 % / +0,056 | 14 928 / 53,57 % / −0,008 | +3,87 pp [+2,55] |
| H48b (7 días, ≥ 50) | Desarrollo | 219 806 / 56,60 % / +0,044 | 185 559 / 56,98 % / +0,050 | 34 247 / 54,64 % / +0,011 | +2,34 pp [+1,63] |
| H48b | Verificación | 63 316 / 56,49 % / +0,041 | 51 059 / 57,38 % / +0,055 | 12 257 / 52,92 % / −0,020 | +4,45 pp [+3,24] |

Criterios 1–4: todos se cumplen en H48a y en H48b. **Veredicto: H48a PASA y H48b PASA** (desarrollo y verificación,
datos hasta 2026-09).

**Informativo (sin veredicto):**
- Persistencia: la correlación del acierto de una semana con el de la siguiente es 0,36 en desarrollo (187 semanas) y
  0,40 en verificación (57 semanas). El acierto semanal va de 50,2 % a 64,5 % (desarrollo) y de 44,6 % a 62,8 %
  (verificación).
- **Ganancia total, no solo por operación.** El campo `ev_total_por_dia` divide entre los días en que cada grupo tuvo
  operaciones, así que no sirve para comparar grupos (registro de errores, ítem 53). Calculado como EV × operaciones:
  - desarrollo: base ≈ 9 590 unidades, tomadas ≈ 9 020 (−6 %): las saltadas todavía ganaban (EV +0,011);
  - verificación: base ≈ 2 560, tomadas ≈ 2 690 (+5 %): las saltadas perdían.

**Lectura honesta:**
- Busqué la trampa:
  - fuga de futuro: no la hay. Una operación cuenta para la racha solo si su etiqueta terminó (apertura + 2 min) antes de
    la **apertura** de la vela que se decide, un minuto antes de lo necesario;
  - la racha se calcula con todas las operaciones base, también las saltadas.
- El filtro funciona como se esperaba: cuando el modelo viene fallando, sigue fallando un poco más (persistencia 0,36–0,40).
  Sube el acierto por operación alrededor de 0,6–0,9 puntos y quita las operaciones peores (53–55 %).
- Pero la ganancia total casi no cambia (−6 % y +5 %). Sirve sobre todo para **operar menos con casi la misma ganancia**:
  menos clics y menos exposición en las malas épocas. No es una ventaja nueva.
- Sigue valiendo la advertencia de los Estudios 37–38: el modelo predice el último precio de **Binance**. El filtro no
  cambia eso.
- Consecuencia (según el pre-registro): confirmación con datos posteriores al 2026-10-25, **Estudio 49**. No se toca
  ningún modelo congelado ni los modos en vivo.

## Estudio 49 — confirmación: filtro de «racha reciente» sobre las señales registradas del modelo congelado de BTC (H16b) (pre-registro, 2026-11-05, ANTES de mirar datos posteriores al 2026-10-25)

**Origen:** el Estudio 48 pasó (H48a y H48b, sección anterior). Su pre-registro manda confirmarlo con datos nuevos,
una sola vez, sin tocar modelos ni modos en vivo. No he leído ningún acierto de `results/registro/` (sellado hasta el
2027-01-19); solo los conteos de `tbot registro resumen` (BTC: 583 señales en 9 días, unas 65 por día).

**Datos:** las señales ya registradas cada día por la nube del modelo congelado `BTCUSDT-anticipada-k50-L10-35b764`
(H16b: aviso en el segundo 50, clic a +10 s, juicio con Binance), archivos `results/registro/btc/*.jsonl` con
`vela` de 2026-10-26 00:00 a 2027-01-18 23:59 UTC. Señales base = todas las registradas (EV con pago 85 % ≥ margen),
campo `resultado` («gana», «pierde», «empate»; las que queden sin resultado se excluyen).

**Filtro (las mismas reglas del Estudio 48, sin ajustar nada):** para cada señal de la vela t se usan solo señales
base anteriores ya resueltas, `vela` ≤ t − 3 min (el contrato vence a más tardar a los 2 min), sin empates:
- **H49a:** acierto de las últimas 500 resueltas ≥ 54,05 % → se toma; si no, se salta;
- **H49b:** acierto de las resueltas en los 7 días anteriores ≥ 54,05 %, si son ≥ 50 → se toma.

La racha usa todas las señales base (también las saltadas). Solo señales de la ventana; no se usa nada anterior al
2026-10-26 para calentar la racha. Muestra común: las señales en las que la racha está definida (base y filtro).

**Hipótesis (Bonferroni α = 0,025 cada una). Criterios, todos:**
1. acierto tomadas − acierto saltadas > 0, con el límite inferior del intervalo bootstrap por semanas ISO completas
   (10 000 remuestreos, semilla 12345, 97,5 % unilateral) por encima de 0;
2. EV por operación de las tomadas > EV de la base (pago 85 %, empate reembolsado);
3. ≥ 300 tomadas y ≥ 300 saltadas. Si no llega, se informa el conteo y se amplía la ventana con datos registrados
   después, hasta un máximo de 6 meses (2027-04-26); entonces se evalúa con lo que haya y, si sigue sin llegar,
   queda «sin datos suficientes».

**Informativo:** EV × operaciones (ganancia total) de tomadas frente a base; persistencia semanal; lo mismo con p ≥ 0,60.

**Potencia declarada:** con unas 5 000 señales y ~1 000–1 500 saltadas, una diferencia real de 3 puntos da una
potencia de ~45 %. Un «no pasa» será «no confirmado», no «refutado».

**Por qué no el blitz:** el pre-registro del 48 lo nombraba, pero el blitz registra unas 8 señales por día; en 84 días
no llega a 300 saltadas. Se deja fuera antes de mirar nada.

**Expectativa:** dudosa, por la potencia baja y porque la ventaja de base (Estudio 16) también está por confirmar.

**Consecuencia:**
- Si pasa: el modo de práctica podría mostrar «racha baja: mejor no operar» como aviso informativo. Solo con un cambio
  documentado, y nunca cambiando el modelo.
- Si no pasa: el filtro queda como «no confirmado» en docs/10.

**Evaluación:** una sola vez, después del 2027-01-19 (cuando se abra el sello del registro), junto con el Estudio 16.

**Nota de procedimiento (2026-11-07, rutina del sábado; sin mirar ningún acierto ni cambiar criterios):** como la
evaluación es única, `tbot research study49` ahora se niega a correr si falta el archivo de algún día de la ventana
(2026-10-26 → 2027-01-18) en `results/registro/btc/` (el registro diario reintenta los días pendientes, y su horario en
GitHub no es fiable, ítem 46). La ampliación de la ventana, si hiciera falta, solo usa días seguidos ya registrados.
No cambia datos, reglas, hipótesis ni umbrales (registro de errores, ítem 54).

**Nota de procedimiento (2026-12-06, sesión local; sin mirar ningún acierto ni cambiar criterios):**
- `tbot research study49` no corre si ya existe `results/estudio49/resultado.json` (evaluación única; antes podía
  repetirse y sobrescribirlo).
- La ampliación del criterio 3 va de 7 en 7 días, como la del Estudio 58: el último día de la ventana es el 2027-01-18
  más 7·k días, con el menor k que da 300 tomadas y 300 saltadas en las dos hipótesis (la ventana es común, como en el
  código congelado con el pre-registro, 7ac6117). Así el final no depende del día en que corra la cola. El tope
  «2027-04-26» se lee como en ese código: es el primer día que ya no entra, así que la ventana acaba como mucho el
  2027-04-25 (el último tramo es de 6 días).
- Mientras la muestra no llega y la ventana aún puede ampliarse, o falta el archivo de algún día, solo informa conteos
  (nunca aciertos), no escribe nada y sale con código 3: la cola deja la orden pendiente y la repite en la próxima
  corrida («se informa el conteo y se amplía»).
- Si al tope una hipótesis sigue sin llegar, solo esa queda «sin datos suficientes»; la otra se evalúa.

Registro de errores 64 y 65.

## Estudio 50 — «blitz continuo»: el modelo del blitz decide cada 10 s y no una vez por minuto (pre-registro, 2026-11-07, ANTES de calcular nada con este diseño)

**Origen:** pedido del usuario del 2026-11-07: «la prioridad ahora es tener mejores probabilidades en las señales y
tener más señales».

El blitz de BTC de IQ Option dura 3 min **desde la compra**, así que se puede comprar en cualquier segundo, no solo al
cierre de cada minuto. Hoy el bot decide una sola vez por minuto (segundo 50, Estudio 42). Con p ≥ 0,57 da unas
7 señales por día y menos de 1 por noche en el horario del usuario. Si el modelo decide cada 10 s, tiene 6 veces más
momentos para encontrar una señal de alta confianza.

**Antecedente externo:** Kim y Hansen (arXiv 2607.09426, futuros perpetuos de Binance 2021–2024) encuentran ráfagas de
volumen y volatilidad en las marcas de 1, 5 y 15 min (algoritmos que operan con el reloj). Puede que la ventaja del
modelo viva solo en los cierres de minuto. Este estudio lo mide (informativo por segundo del minuto).

**Precio:**
- **Entrenamiento:** el compuesto de 3 bolsas del Estudio 42 (promedio simple de los cierres de 1 min de Binance,
  Bybit y OKX). Es el único disponible desde 2024-08; Gate solo existe desde 2025-09.
- **Juicio (decide):** el precio de IQ reconstruido con los pesos del Estudio 47 (Binance 0,336, Bybit 0,071,
  OKX 0,223, Gate 0,370).
- **Al segundo:** último precio de Binance (vela de 1 s cerrada antes del instante) menos la diferencia
  Binance − compuesto, interpolada en línea recta entre cierres de minuto. Es exacta en cada cierre; es el mismo método
  de la nota de demora del blitz.

**Decisión, clic y etiqueta:**
- se decide en cada instante t múltiplo de 10 s (segundos 0, 10, 20, 30, 40 y 50 de cada minuto);
- solo se usan velas de 1 s cerradas antes de t (abiertas en t − 1 s o antes) y velas de 1 min cerradas;
- clic a t + 10 s: entrada = precio en t + 10 s; vencimiento = t + 190 s;
- resultado = signo(precio(t + 190 s) − precio(t + 10 s)); empate si la diferencia es menor de 0,005 (reembolso);
- si en la entrada o el vencimiento faltan velas de Binance (más de 5 s sin velas), no hay resultado.

**Variables (51, fijas):**
1. las 27 `FEATURES` de la vela de 1 min de Binance anterior (ya cerrada) y las 3 del compuesto del Estudio 42
   (`c_r1`, `c_r3`, `c_disp`) de esa misma vela;
2. 21 variables «deslizantes» con las velas de 1 s cerradas antes de t (vol = exp(lvol60) de la vela de 1 min
   anterior):
   - `s_r{k}` = log(precio / precio k s antes) / (vol · √(k/60)), con k = 5, 10, 20, 30, 60, 120, 180 y 300;
   - `s_pos{w}` = posición del último precio entre el mínimo y el máximo de los últimos w s (0,5 si no hay rango),
     con w = 30, 60, 180 y 300;
   - `s_rng{w}` = log(máximo / mínimo) de los últimos w s / (vol · √(w/60)), con w = 60 y 300;
   - `s_tib{w}` = 2 · volumen comprador agresor / volumen − 1 de los últimos w s (0 sin volumen), con w = 10, 30, 60
     y 300;
   - `s_vrel60` = log(volumen de los últimos 60 s / volumen medio por minuto de la última hora);
   - `s_rv300` = log(desvío de los rendimientos de 1 s de los últimos 300 s · √60 / vol);
   - `s_sec` = segundo del minuto (0–50).

Si faltan más de 10 de las últimas 60 velas de 1 s, no hay decisión.

**Modelo:**
- GBM de `config/research.toml`, sin cambios, mes a mes;
- prueba 2025-09-01 → 2026-10-25, entrenando con los 12 meses anteriores (el último 20 % para calibrar, isotónica);
- purga de 5 min;
- el ajuste usa como mucho 400 000 filas (`max_fit_rows`), con una submuestra regular cuyo paso no es múltiplo de 2
  ni de 3, para que entren los seis segundos del minuto.

**Política:**
- p de la dirección ≥ umbral, y EV ≥ 0,02 con pago 86 % y empate reembolsado;
- después de cada señal, **60 s de espera** antes de la siguiente (como mucho una por minuto, igual que hoy).

**Referencia (el blitz actual):** las predicciones del Estudio 42 (decisión en el segundo 50, entrada al cierre del
minuto), con el mismo umbral y juzgadas con el mismo precio de IQ al segundo. En los cierres de minuto ese precio es
exacto, así que reproduce el 55,32 % del Estudio 47.

**Hipótesis (Bonferroni α = 0,025 cada una):**
- **H50a:** umbral 0,57 (el filtro del Estudio 46);
- **H50b:** umbral 0,60.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,76 % (binomial);
3. Wilson 95 % > 53,76 %;
4. intervalo del EV (bootstrap por semanas ISO, 97,5 %) por encima de 0;
5. EV > 0 en ≥ 60 % de los meses;
6. **más señales:** operaciones por día (sobre los 420 días del periodo) ≥ 1,5 veces las de la referencia con el
   mismo umbral;
7. **buena probabilidad:** acierto ≥ 56,0 % (H50a) o ≥ 58,0 % (H50b).

**Informativo (no decide nada):**
- demora del clic de 20 y 30 s;
- horario del usuario (21:00–01:00 Bogotá = 02–06 UTC): señales por noche y acierto, nuevo frente a referencia;
- sin la espera de 60 s;
- acierto por segundo del minuto;
- umbrales de 0,55 a 0,62;
- juicio con el compuesto de 3 bolsas y con Binance solo.

**Expectativa declarada:** incierta. Si la ventaja vive en los cierres de minuto, los segundos 10–40 aportarán poco y
fallará el criterio 6 o el 7.

**Consecuencia:**
- **Si H50a o H50b pasa:**
  - se entrena una sola vez el modelo congelado (12 meses hasta el 2026-10-25);
  - se construye el modo de práctica «blitz continuo»: aviso cada vez que aparezca una señal, con Telegram;
  - se pre-registra su confirmación (Estudio 51) con datos posteriores al 2026-10-25: evaluación única después del
    2027-01-18, con registro diario sellado en la nube.
- **Si ninguna pasa:** el blitz sigue decidiendo una vez por minuto.

Código: `src/tradingbot/research/study50.py`, `tbot research study50`; pruebas en `tests/test_study50.py` (causalidad de
las variables deslizantes, espera de 60 s, submuestra).

## Estudio 51 — blitz de ETH en IQ Option con la receta del Estudio 42: más señales vigilando otra moneda (pre-registro, 2026-11-07, ANTES de calcular nada de ETH con el compuesto)

**Origen:** el usuario pide más señales con buena probabilidad. El Estudio 50 mostró que revisar BTC más seguido no las
da: H50a dio 8,0 señales por día con 54,7 % de acierto, frente a 6,9 por día con 56,8 % del blitz actual. La otra vía
es vigilar más monedas con la misma receta.

**Supuestos que el usuario debe verificar (no deciden este estudio, sí su uso):**
- que IQ Option tenga «Ethereum Blitz» de 3 min con pago del 86 %. Si el pago o la duración cambian, este estudio no
  aplica tal cual;
- que su precio de ETH sea un promedio de bolsas como el de BTC. Se comprobará con capturas y con
  `tbot blitz comparar`.

**Datos:**
- velas de 1 min de ETH/USDT de Binance: las del Estudio 3 hasta 2026-08 y las del Estudio 26 para
  2025-09 → 2026-10;
- tabla de velas de 1 s de ETH del Estudio 26 (bloque parcial hasta el segundo 50);
- cierres de 1 min de ETH/USDT en Binance, Bybit y OKX (API) desde 2024-08, y en Gate (archivos diarios) desde
  2025-09. Se descargaron el 2026-11-07, solo hasta el 2026-10-26 00:05 (`data/raw/bolsas_usdt/ETHUSDT/`).

**Precio:**
- **Entrenamiento y juicio principal:** compuesto de 3 bolsas (promedio simple de Binance, Bybit y OKX), como en el
  Estudio 42.
- **Juicio adicional obligatorio:** compuesto de 4 bolsas con los pesos de BTC del Estudio 47 (Binance 0,336,
  Bybit 0,071, OKX 0,223, Gate 0,370). Como no se conocen los pesos de ETH, la señal debe pasar con los dos.

**Receta:** la del Estudio 42, sin cambios:
- mismas variables, con datos de ETH;
- GBM mes a mes, 2025-09-01 → 2026-10-25, con 12 meses de entrenamiento (el último 20 % para calibrar) y purga de
  5 min;
- decisión en el segundo 50; clic a +10 s, al cierre de la vela; vencimiento 3 min después;
- empate si la diferencia es menor de 0,005; tasa de empates estimada con las 1 440 etiquetas anteriores.

**Política:** EV estimado ≥ 0,02 con pago del 86 % y empate reembolsado.

**Hipótesis (Bonferroni α = 0,025):**
- **H51a:** todas las operaciones de la política;
- **H51b:** solo las de p ≥ 0,57 (el filtro del Estudio 46).

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,76 % (binomial, compuesto de 3 bolsas);
3. Wilson 95 % > 53,76 % con el compuesto de 3 bolsas;
4. Wilson 95 % > 53,76 % con el compuesto de 4 bolsas;
5. intervalo del EV (bootstrap por semanas ISO, 97,5 %) por encima de 0;
6. EV > 0 en ≥ 60 % de los meses.

**Informativo:**
- señales por día y por noche (horario del usuario);
- juicio con Binance sola;
- solapamiento con las señales del blitz de BTC (mismo minuto) y minutos con alguna señal (BTC o ETH) por día.

**Expectativa declarada:** dudosa. ETH a 1 min con el precio de Binance tuvo ventaja con p ≥ 0,60 (Estudio 26:
58,8 % en 653 operaciones). Pero en BTC la ventaja bajó al pasar de Binance al compuesto (Estudio 41).

**Consecuencia:**
- **Si H51a o H51b pasa:**
  - se entrena una vez el modelo congelado de ETH (12 meses hasta el 2026-10-25);
  - el modo de práctica del blitz vigila BTC y ETH, y cada aviso dice la moneda;
  - ETH se suma al registro diario en la nube;
  - se pre-registra su confirmación con datos posteriores al 2026-10-25.

  Se usa **solo** si el usuario confirma que IQ Option tiene «Ethereum Blitz» de 3 min y cuál es su pago.
- **Si no pasa:** ETH queda sin señal para el blitz.

El informe completo del Estudio 50 (H50b y lo informativo) se lee después de este commit y no cambia este diseño.

Código: `src/tradingbot/research/study51.py`, `tbot research study51`; descarga de bolsas en
`src/tradingbot/research/bolsas.py`.

### Resultado del Estudio 50 (2026-11-07; código 0ad5de4 y 1b3688a, aplicado mecánicamente): NO PASA

La primera ejecución se cayó al imprimir H50b, después de calcular todo (registro de errores, ítem 55). Se corrigió
solo el mensaje y se repitió igual; H50a dio lo mismo. `results/estudio50/resultado.json`: 3 628 394 decisiones con
predicción.

| Hipótesis | Operaciones (por día) | Acierto [lím. inf.] | EV | Blitz actual, mismo umbral | Veredicto |
|---|---|---|---|---|---|
| H50a (p ≥ 0,57) | 3 368 (8,0) | 54,68 % [52,99 %] | +0,017 | 2 896 (6,9), 56,83 %, EV +0,057 | **no pasa** (falla todo salvo el mínimo de 300) |
| H50b (p ≥ 0,60) | **0** | — | — | 242 (0,6), 60,33 % | **no pasa** (el modelo continuo nunca llega a 0,60) |

**Lo informativo dice dónde vive la ventaja.** Acierto de las señales de H50a según el segundo del minuto en que se
decidió (la entrada es 10 s después):

| Segundo | 0 | 10 | 20 | 30 | 40 | 50 |
|---|---|---|---|---|---|---|
| Señales | 1 176 | 607 | 479 | 430 | 353 | 323 |
| Acierto | 54,8 % | 55,9 % | **50,9 %** | **51,6 %** | 57,8 % | 58,2 % |

- La ventaja está en las decisiones cercanas al cierre del minuto (segundos 40–50, entrada en el 50–60). A mitad del
  minuto es azar. Coincide con las ráfagas de algoritmos en las marcas de minuto (Kim y Hansen, docs/06, 3d). El blitz
  actual ya decide en el mejor momento (segundo 50).
- En todos los umbrales (0,55–0,59) el modelo continuo acierta menos que el blitz actual (54,0–55,4 % frente a
  55,5–62,9 %), aunque da más señales.
- Sin la espera de 60 s: 20 por día con 55,6 %. La espera se queda con la primera señal de cada racha (a menudo a
  mitad del minuto) y bloquea las mejores.
- **Horario del usuario:** 1,0 por noche con 53,5 %, frente a 0,75 con 58,0 % del blitz actual.
- Con clic a +20 s, 54,4 %; a +30 s, 54,0 %.

**Consecuencia (pre-registrada):** el blitz sigue decidiendo una vez por minuto, en el segundo 50. No se construye el
modo continuo (el código preparado se retiró sin usarse). No hay Estudio de confirmación del blitz continuo.

**Idea nueva, solo para datos posteriores al 2026-10-25 (*post hoc*):** una segunda decisión en el segundo 40 con un
modelo propio de esa fase. Lo que se vio aquí (57,8 %, 353 señales) sale del modelo genérico y de datos ya mirados.

### Resultado del Estudio 51 (2026-11-07; código 596a400, aplicado mecánicamente): PASA (H51a y H51b)

`results/estudio51/resultado.json`. Cierres de ETH completos en las 4 bolsas: 1 175 045 minutos por bolsa desde
2024-08 (Gate: 604 705 desde 2025-09).

| Hipótesis | Operaciones (por día) | Acierto, 3 bolsas [lím. inf.] | Acierto, 4 bolsas con pesos de BTC [lím. inf.] | EV [IC 97,5 %] | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|---|
| H51a (todas, EV ≥ 0,02) | 47 127 (112,2) | 54,94 % [54,49 %] | 54,80 % [54,34 %] | +0,022 [+0,008; +0,035] | 10 de 14 | **pasa** |
| H51b (p ≥ 0,57) | 13 032 (31,0) | **56,92 %** [56,07 %] | 56,71 % [55,86 %] | +0,059 [+0,033; +0,083] | 9 de 12 | **pasa** |

**Informativo:**
- **Pocas coincidencias con BTC:** de los 13 032 minutos con señal de ETH (p ≥ 0,57), solo 793 tienen también señal del
  blitz de BTC. Entre las dos monedas hay unos 36 minutos con señal por día, frente a 6,9 con BTC sola.
- **Horario del usuario (02–06 UTC):** H51b, 4,3 señales por noche con 58,4 % (EV +0,086). H51a, 16,5 por noche con
  56,3 %.
- **Juicio con Binance sola:** 56,85 % (H51b). La ventaja no depende de la mezcla de bolsas.
- **Umbrales más altos no mejoran mucho (*post hoc*):** 0,58 → 56,9 %; 0,60 → 57,7 % (2,5 por día).
- **Meses irregulares:** H51b no tuvo ninguna señal en 2025-12 ni en 2026-01, y en 2026-09 acertó 53,3 %. La cantidad
  de señales cambia mucho de un mes a otro.

**Consecuencia (pre-registrada):**
- se entrena el modelo congelado de ETH;
- el modo de práctica del blitz vigila BTC y ETH;
- ETH entra al registro diario en la nube;
- su confirmación es el Estudio 52.

Se usa solo si el usuario confirma que IQ Option tiene «Ethereum Blitz» de 3 min y su pago.

## Estudio 52 — confirmación del blitz de ETH con datos nuevos (pre-registro, 2026-11-07, ANTES de entrenar el modelo congelado de ETH y de mirar datos de ETH posteriores al 2026-10-25)

**Modelo congelado:**
- la receta del Estudio 51, sin cambios;
- se entrena una sola vez con los 12 meses que terminan el 2026-10-25 (decisiones desde el 2025-10-26);
- el último 20 % (desde el inicio de su día) sirve para calibrar, con 5 min de purga; semilla 2024;
- `tbot blitz entrenar --eth`; el SHA-256 queda en `config/senal_blitz_eth.json`.

**Datos:** del 2026-10-26 al 2027-01-18. Se registran cada día en la nube (`results/registro/blitz_eth/`), con las
mismas fuentes que el blitz de BTC, pero de ETH/USDT:
- velas de 1 s y de 1 min de Binance (archivos diarios);
- Bybit (archivo público de operaciones);
- OKX (API);
- Gate (archivo diario).

Los aciertos quedan sellados hasta el 2027-01-19.

**Hipótesis (Bonferroni α = 0,025):**
- **H52a:** todas las operaciones de la política (EV ≥ 0,02);
- **H52b:** solo las de p ≥ 0,57.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,76 % (binomial, compuesto de 3 bolsas);
3. Wilson 95 % > 53,76 % con el compuesto de 3 bolsas;
4. Wilson 95 % > 53,76 % con el compuesto de 4 bolsas (pesos de BTC del Estudio 47);
5. intervalo del EV (bootstrap por semanas ISO, 97,5 %) por encima de 0.

Si no hay 300 operaciones el 2027-01-18, se amplía la ventana con días seguidos ya registrados, hasta el 2027-04-26.
Si aun así no llega, queda «sin datos suficientes».

**Evaluación:** una sola vez, después del 2027-01-19. Antes se comprueba que estén los archivos de todos los días
(ítem 54).

**Consecuencia:**
- **Si pasa:** ETH queda en el modo de práctica del blitz, siempre en demo.
- **Si no pasa:** el blitz vuelve a vigilar solo BTC.
- **Si el usuario comprueba que IQ Option no tiene «Ethereum Blitz»:** el modo de práctica no vigila ETH. El registro
  sigue como medida científica.

**Nota de procedimiento (2026-12-06, sesión local; ANTES de escribir el evaluador y sin abrir el registro):** el
criterio 5 («intervalo del EV (bootstrap por semanas ISO, 97,5 %) por encima de 0») se calcula como en los Estudios 50
(0ad5de4) y 51 (596a400), de donde sale la frase: límite inferior del intervalo BILATERAL de 97,5 % (cuantiles 1,25 % y
98,75 %; `metrics.block_bootstrap_mean` con level = 1 − α) por encima de 0. No es el cuantil 2,5 % (registro de
errores 63).

**Nota sobre los identificadores de commit de los Estudios 50–52 (2026-11-07):** al subirlos, los commits se
reordenaron sobre uno automático de la nube («Vigilancia de canales», 18:42 UTC), así que cambiaron de identificador.
Fecha, autor y contenido son los mismos; los originales siguen en GitHub con la etiqueta `prerregistros-2026-11-07`.

| Original | Nuevo | Qué es |
|---|---|---|
| 7d8108c | 0ad5de4 | Estudio 50: pre-registro y código |
| d58a587 | 1b3688a | Estudio 50: arreglo del mensaje (ítem 55) |
| 42144b0 | 596a400 | Estudio 51: pre-registro y código |
| 706b6ab | ad3ce59 | Estudio 51: resultado; Estudio 52: pre-registro |
| 1cdb459 | ecf3ed0 | código con el que se entrenó el modelo congelado de ETH |
| 68a00d5 | d1ca213 | Estudio 52: modelo congelado de ETH |

`config/senal_blitz_eth.json` cita los originales (706b6ab y 1cdb459), tal como quedaron al entrenar.

### Comprobación en IQ Option (2026-11-07, 16:07–16:30 de Bogotá; sesión abierta por el usuario, solo lectura, sin operar)

El usuario envió una captura de «ETH/USD (OTC)» en Blitz (vencimiento desde 30 s, pago 84 %) y abrió su sesión para que
se revisara directamente. Velas de 1 min leídas en la plataforma (pasando el cursor), comparadas con las de las bolsas
en los mismos minutos:

| Activo de IQ Option | 16:07–16:12 (cierres) | Bolsas (Binance, Bybit, OKX, Gate) | Conclusión |
|---|---|---|---|
| **ETH/USD (OTC)**, Blitz | 2 364,97 → 2 348,78 (bajó 16 USD) | 2 226,6 → 2 228,6 (subió 2 USD) | **precio propio de IQ Option** (≈ +140 USD y otra dirección) |
| **Ethereum**, Digital (16:11–16:19, 7 velas) | 2 227,57; 2 228,51; … | diferencia de 0,15–0,30 USD en apertura, máximo, mínimo y cierre | **precio real** (mezcla de bolsas, como el BTC del blitz) |

Lista de activos de IQ Option ese sábado:
- **Blitz con precio real:** solo **Bitcoin** y **Solana**, las dos cerradas el fin de semana («abre mañana 22:00»).
- **Solo versión OTC (precio propio):** Ethereum, XRP, Litecoin, Dogecoin, Cardano y Polkadot.
- **«Ethereum» real:** como binaria (pago 87 %, vencimientos cada 15 min; no hay binarias de 1 min) y como digital
  (pago 84 %, un único vencimiento en la próxima marca de 5 min; la compra cierra 30 s antes).

**Consecuencias:**
1. **Estudio 52:** la condición de uso no se cumple, porque IQ Option no tiene «Ethereum Blitz» con precio real. El
   modo de práctica no debe vigilar ETH (`--eth`) para el ETH/USD (OTC). El registro diario `blitz_eth` sigue como
   medida científica, como dice el pre-registro.
2. **Ethereum digital (lectura *post hoc* de las predicciones del Estudio 51):** solo sirven las entradas 3 min antes de
   una marca de 5 min (decisión en el segundo 50 de los minutos :x1 y :x6). Con p ≥ 0,57 serían 6,1 señales por día con
   55,0 % [53,1 %]; con pago del 84 % el equilibrio es 54,35 % y el EV queda en +0,012. **Sin señal útil.**
3. **Los activos OTC no se pueden estudiar ni predecir con datos de mercado:** su precio lo produce la plataforma, que
   además es la contraparte. Ningún modelo de este proyecto aplica a ellos.
4. **Siguiente:** Solana es la única otra criptomoneda con blitz de precio real → Estudio 53.

**Nota de procedimiento al Estudio 52 (2026-12-08, rutina; ANTES de abrir el registro sellado y sin cambiar ningún
criterio).** El código de evaluación (`research/study52.py`, `tbot research study52 [--hipotesis H52a|H52b]`) se
escribió hoy, sin calcular nada con datos posteriores al 2026-10-25. Al leer la estructura del registro `blitz_eth`
para escribirlo se vio por descuido una sola fila (la primera del 2026-10-26); no cambia nada. Lo que el pre-registro no
fijaba con palabras se toma, tal cual, de la implementación del Estudio 51 que este confirma (`study20.evaluate`):
- política: modelo `ETHUSDT-blitz3-compuesto-5d7319`, `ev86` ≥ 0,02; H52b además `p057` (p de la dirección ≥ 0,57,
  sin redondeo);
- operaciones (criterio 1): señales con resultado del compuesto de 3 bolsas «gana», «pierde» o «empate» (el empate se
  reembolsa y cuenta como operación, como en el 51); acierto, binomial exacta unilateral y Wilson bilateral 95 % sobre
  las que no empatan, frente a 1/1,86 = 53,76 %;
- criterio 4: lo mismo con `resultado_iq` (4 bolsas, pesos del Estudio 47), solo en las señales que lo tienen (los días
  sin Gate quedan fuera y se informan, nota del 2026-11-14);
- criterio 5: ganancia +0,86 / −1 / 0 (empate); remuestreo de semanas ISO completas (semana de la vela), 1 000
  remuestreos, semilla 12345, intervalo bilateral 97,5 % (cuantiles 1,25 % y 98,75 %); pasa si el límite inferior > 0;
- ampliación del criterio 1: para fijar dónde termina la muestra solo se CUENTAN operaciones (nunca si ganan); se
  añaden días enteros seguidos desde el 2027-01-19 hasta llegar a 300, como mucho hasta el 2027-04-26. Cada hipótesis
  se evalúa una sola vez, cuando su muestra está completa y registrada día por día (ítem 54); si al tope no llega a 300,
  queda «sin datos suficientes»;
- informativo: horario del usuario, CALL/PUT por separado y días sin Gate.

## Estudio 53 — blitz de Solana en IQ Option con la receta del Estudio 42 (pre-registro, 2026-11-07, ANTES de calcular nada de SOL con el compuesto)

**Origen:**
- El usuario pide más señales.
- La revisión de IQ Option del 2026-11-07 mostró que, además de Bitcoin, solo **Solana** tiene blitz con precio real
  (cerrado el fin de semana); el de ETH es OTC.
- El Estudio 51 mostró que la receta del blitz funciona con otra moneda (ETH: 56,9 % con p ≥ 0,57).

**Supuestos que se verificarán cuando abra (domingo 22:00 de Bogotá), sin cambiar este estudio:**
- que el blitz de Solana dure 3 min y pague 86 %, como el de BTC. Si dura otra cosa, este estudio no aplica tal cual;
- que su precio sea una mezcla de bolsas, como el de BTC. Se compararán sus velas con las de las bolsas, igual que el
  2026-11-07.

**Datos:**
- velas de 1 min de SOL/USDT de Binance: las del Estudio 3 hasta 2025-08 y las del Estudio 26 para 2025-09 → 2026-10;
- tabla de velas de 1 s de SOL del Estudio 26;
- cierres de 1 min de SOL/USDT en Binance, Bybit y OKX desde 2024-08, y en Gate desde 2025-09, descargados el
  2026-11-07 solo hasta el 2026-10-26 00:05.

**Receta, precio, política, hipótesis y criterios:** idénticos a los del Estudio 51, cambiando ETH por SOL:
- **Precio:** compuesto de 3 bolsas para entrenar y juzgar. Juicio adicional obligatorio con 4 bolsas y los pesos de
  BTC del Estudio 47.
- **Política:** EV ≥ 0,02 con pago del 86 %.
- **H53a:** todas las operaciones de la política; **H53b:** p ≥ 0,57. Bonferroni α = 0,025.
- **Criterios (cada una, todos):**
  1. ≥ 300 operaciones;
  2. p < 0,025;
  3. Wilson 95 % > 53,76 % con 3 bolsas;
  4. Wilson 95 % > 53,76 % con 4 bolsas;
  5. intervalo del EV (bootstrap por semanas, 97,5 %) > 0;
  6. EV > 0 en ≥ 60 % de los meses.

**Informativo:**
- señales por día y en el horario del usuario;
- juicio con Binance sola;
- solapamiento con las señales del blitz de BTC.

**Expectativa declarada:** dudosa. En SOL a 1 min con el precio de Binance, el modelo nunca llegó a p ≥ 0,60 con clic a
+10 s (Estudio 26).

**Consecuencia:**
- **Si H53a o H53b pasa:**
  - se pre-registra su confirmación (Estudio 54) antes de entrenar el modelo congelado de SOL;
  - el modo de práctica del blitz podrá vigilar BTC y SOL, solo cuando se compruebe en IQ Option la duración, el pago
    y el precio del blitz de Solana.
- **Si no pasa:** Solana queda sin señal.

Código: `src/tradingbot/research/study53.py` (usa `study51.run` con SOL; con sus valores por defecto, `study51.run`
sigue siendo exactamente el Estudio 51), `tbot research study53`.

### Resultado del Estudio 53 (2026-11-07; código 3205a36, aplicado mecánicamente): NO PASA

`results/estudio53/resultado.json`. Cierres de SOL completos (1 175 045 minutos por bolsa; Gate 604 462).

| Hipótesis | Operaciones (por día) | Acierto, 3 bolsas [lím. inf.] | 4 bolsas [lím. inf.] | EV [IC 97,5 %] | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|---|
| H53a (todas) | 7 803 (18,6) | 53,68 % [52,54 %] | 53,75 % [52,62 %] | −0,002 [−0,027; +0,026] | 56 % | **no pasa** |
| H53b (p ≥ 0,57) | 1 073 (2,6) | 55,17 % [52,10 %] | 55,08 % [52,02 %] | +0,025 [−0,041; +0,100] | 100 % (pocos meses con señales) | **no pasa** (p, Wilson, IC) |

**Informativo:**
- horario del usuario: H53a 2,4 por noche con 53,7 %; H53b 0,26 por noche;
- juicio con Binance sola: 53,8 % / 54,9 %.

**Consecuencia (pre-registrada):** Solana queda sin señal. No se congela modelo ni hay Estudio 54. El código preparado
para vigilar SOL se retiró sin usarse.

**Situación de IQ Option tras los Estudios 50–53:** el único contrato donde el bot tiene ventaja medida sigue siendo el
**blitz de Bitcoin**, que abre de domingo 22:00 a viernes. Revisar más seguido no ayuda (Estudio 50). ETH tiene ventaja
con su precio real (Estudio 51), pero IQ Option solo lo ofrece en blitz como OTC. Solana no tiene ventaja (Estudio 53).

## Estudio 54 — «event contracts» de OKX: ETH y BTC «Up or Down 5min» con el aviso anticipado (pre-registro, 2026-11-07, ANTES de calcular nada con el índice de OKX)

**Origen:** el usuario pidió buscar una plataforma con ETH a precio real y vencimiento corto (2026-11-07).

OKX, una de las bolsas más grandes, ofrece desde mayo de 2026 «event contracts» Up/Down («sube o baja») de 5 y 15 min
sobre BTC, ETH y SOL. Se liquidan con su índice, que es una mezcla de bolsas. Consulta pública del 2026-11-07, sin
cuenta:
- **Índice ETH-USDT:** OKX 25 %, Binance 25 %, Bybit 18,75 %, Coinbase (ETH/USD) 18,75 % y Bitget 12,5 %. BTC-USDT usa
  los mismos pesos.
- **Reglas, verificadas con 6 contratos vencidos de ETH 5 min (coincidencia exacta):**
  - partida = índice al comenzar la ventana;
  - liquidación = media de los 30 cierres de 1 s antes del vencimiento;
  - «sube» si la liquidación es mayor o igual que la partida.
- **Libro de órdenes:**
  - antes de que empiece cada ventana: compra a 0,51–0,52 USDT y venta a 0,48–0,49 (20–500 acciones);
  - dentro de la ventana el diferencial se abre (por ejemplo, 0,81/0,11).

  Cada acción ganadora paga 1 USDT, menos una comisión de liquidación que OKX no publica.

**Costos supuestos (fijos):**
- compra antes de la ventana a 0,52 USDT por acción;
- comisión de liquidación del 2 % del pago (0,02 USDT);
- equilibrio = 0,52 / 0,98 = **53,06 %**.

Si la comisión real (la verá el usuario en la app) es otra, el resultado se recalcula con ella como información. El
veredicto queda con estos valores.

**Aviso:**
- decisión en el segundo 50 del minuto anterior a la ventana (las ventanas empiezan en minutos múltiplos de 5);
- receta del Estudio 42: vela anterior de Binance, bloque parcial hasta el segundo 50 y compuesto de 3 bolsas;
- el usuario compra antes de que empiece la ventana (≤ 10 s).

**Etiqueta:** la regla de OKX, con el índice reconstruido al segundo:
- cierres de 1 s de Binance más la diferencia índice − Binance, interpolada entre cierres de minuto;
- los cierres de minuto del índice vienen de la API pública `history-index-candles`;
- partida = cierre de minuto del índice justo antes de la ventana (exacta);
- liquidación = media de los 30 cierres de 1 s antes del vencimiento.

**Modelo:**
- GBM mes a mes, 2025-09-01 → 2026-10-25, 12 meses de entrenamiento (20 % para calibrar), purga de 8 min;
- entrena con todos los minutos (cada minuto como posible ventana);
- se evalúa solo en los minutos de decisión de las ventanas reales (:04, :09, …).

**Política:** p de la dirección × 0,98 − 0,52 ≥ 0,02, es decir, p ≥ 0,551.

**Hipótesis (Bonferroni α = 0,025):**
- **H54a:** ETH a 5 min;
- **H54b:** BTC a 5 min.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. p < 0,025 frente a 53,06 % (binomial);
3. Wilson 95 % > 53,06 %;
4. intervalo del EV por acción (bootstrap por semanas ISO, 97,5 %) por encima de 0;
5. EV > 0 en ≥ 60 % de los meses.

**Informativo:**
- contratos de 15 min (mismo procedimiento, liquidación con 60 s);
- precio de 0,51 sin comisión;
- umbrales de 0,53 a 0,60;
- horario del usuario;
- proporción de ventanas que suben.

**Advertencias:**
1. OKX no está supervisada por la SFC. Los event contracts podrían considerarse juego: Coljuegos bloqueó Polymarket en
   2025. No se encontró ningún bloqueo a OKX.
2. No se sabe si OKX ofrece estos contratos a residentes en Colombia ni si hay cuenta de práctica para ellos. Lo
   comprueba el usuario en la app, sin depositar.
3. Nunca dinero real sin autorización expresa.

**Expectativa declarada:** incierta. El equilibrio es más bajo que en IQ Option (53,06 % frente a 53,76 %). Pero el
horizonte es de 5 min, y a 5 min el aviso anticipado de BTC dio 54,70 % con el precio de Binance (Estudio 18).

**Consecuencia:**
- **Si H54a o H54b pasa:**
  - se pre-registra su confirmación con datos posteriores al 2026-10-25. La API de OKX publica la partida, la
    liquidación y el resultado oficial de cada contrato (`floorStrike`, `settleValue`, `outcome`);
  - se construye un modo de aviso (Telegram) para seguir las señales sin dinero, anotando la decisión y comparándola con
    el resultado oficial.
- **Si no pasa:** sin señal.

Código: `src/tradingbot/research/study54.py`, `tbot research study54`; pruebas en `tests/test_study54.py`. Descarga del
índice en `research/bolsas.py` (`okx_index_month`).

### Resultado del Estudio 54 (2026-11-07; código e4bd5d9 y 9e09c96, aplicado mecánicamente): PASA (H54a y H54b)

`results/estudio54/resultado.json`:
- índice de OKX completo: 1 175 045 minutos por moneda, 2024-08 → 2026-10-26 00:04;
- la etiqueta reconstruida coincidió con el resultado oficial de OKX en 93 de 93 contratos de ETH y en 90 de 92 de BTC
  (validación del 2026-11-07 con contratos recientes).

| Hipótesis | Operaciones (por día) | Acierto [lím. inf.] | Equilibrio | EV por acción [IC 97,5 %] | Rendimiento por operación | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|---|---|
| H54a (ETH, 5 min) | 10 711 (25,5) | **55,86 %** [54,92 %] | 53,06 % | +0,027 [+0,017; +0,037] | +5,3 % | 13 de 14 | **pasa** |
| H54b (BTC, 5 min) | 4 811 (11,5) | **56,50 %** [55,09 %] | 53,06 % | +0,034 [+0,018; +0,051] | +6,5 % | 13 de 14 | **pasa** |

**Informativo:**
- **horario del usuario (02–06 UTC):** ETH 3,7 por noche con 55,7 %; BTC 1,5 por noche con 57,4 %;
- **contratos de 15 min:**
  - ETH: 3 269 operaciones, 56,93 % [55,22 %], EV +0,038;
  - BTC: 1 991 operaciones, 56,20 % [54,01 %], EV +0,031;
- **con p ≥ 0,57:** ETH 3 310 operaciones con 57,3 %; BTC 858 con 58,5 %;
- **comprando a 0,51 sin comisión (umbral más bajo):** ETH 30 523 operaciones con 54,6 %; BTC 18 166 con 54,3 %;
- ventanas que suben: 49,8 % en las dos monedas.

**Consecuencia (pre-registrada):**
- confirmación con datos posteriores al 2026-10-25 (Estudio 55, abajo);
- modo de aviso para seguir las señales sin dinero (`tbot okx vivo`, panel /okx);
- registro diario en la nube con el resultado oficial de OKX.

## Estudio 55 — confirmación de los event contracts de OKX con datos nuevos (pre-registro, 2026-11-07, ANTES de entrenar los modelos congelados y de calcular señales posteriores al 2026-10-25)

**Modelos congelados (ETH y BTC):**
- la receta del Estudio 54 a 5 min, entrenada una sola vez con los 12 meses que terminan el 2026-10-25;
- el último 20 % (desde el inicio de su día) para calibrar, con 8 min de purga; semilla 2024;
- `tbot okx entrenar --eth --btc`; el SHA-256 queda en `config/senal_okx5_eth.json` y `config/senal_okx5_btc.json`.

**Datos:**
- todas las ventanas de 5 min del 2026-10-26 al 2027-01-18;
- resultado = el **oficial de OKX** (`outcome` de la API) cuando la API todavía lo guarda;
- si ya no lo guarda (OKX conserva pocos días), la etiqueta reconstruida del Estudio 54 (97,8–100 % de coincidencia);
- cada fila del registro dice su fuente (`results/registro/okx_eth/`, `okx_btc/`). Sellado hasta el 2027-01-19.

**Costo (con las comisiones publicadas por OKX desde el 2026-05-06):**
- compra a 0,52 más la comisión del tomador, 0,045 × 0,52 × 0,48 = 0,0112;
- costo 0,5312 y **equilibrio 53,12 %**;
- política: p − 0,5312 ≥ 0,02.

**Hipótesis (Bonferroni α = 0,025):**
- **H55a:** ETH a 5 min;
- **H55b:** BTC a 5 min.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones. Si no se llega, se amplía con días seguidos ya registrados hasta el 2027-04-26.
2. p < 0,025 frente a 53,12 % (binomial);
3. Wilson 95 % > 53,12 %;
4. intervalo del EV por acción (bootstrap por semanas ISO, 97,5 %) por encima de 0.

**Informativo:**
- solo filas con resultado oficial;
- horario del usuario;
- comprando a 0,51.

**Evaluación:** una sola vez, después del 2027-01-19. Antes se comprueba que estén todos los días (ítem 54).

**Consecuencia:**
- **Si pasa:** el aviso de OKX queda como la vía recomendada para practicar. Operar con dinero real sigue requiriendo
  la autorización expresa y específica del usuario.
- **Si no pasa:** sin señal.

**Lo que debe comprobar el usuario, sin depositar:**
- si a su cuenta de OKX en Colombia le aparecen los «Eventos»;
- si hay modo de práctica;
- cuál es el precio real antes de cada ventana.

**Comprobado (2026-11-07/08, docs/03, 2.3):**
- los «Eventos» aparecen para su cuenta (exigen «Modo de futuros»);
- la demo de OKX no sirve (libro vacío, otro índice);
- antes de la ventana se compra a 0,51–0,52, con poca cantidad, y a veces un lado cuesta 0,55. De ahí el Estudio 56.

**Nota de procedimiento (2026-12-05, rutina; ANTES de abrir el registro sellado y sin cambiar ningún criterio).** El
código de evaluación (`research/study55.py`, `tbot research study55 [--hipotesis H55a|H55b]`) se escribió hoy, sin
datos posteriores al 2026-10-25 a la vista. Lo que el pre-registro no fijaba con palabras, se fija así:
- criterio 4: cuantil 2,5 % (unilateral, igual a α) de la media del EV por acción en 10 000 remuestreos de semanas ISO
  completas con reemplazo, semilla 55; la semana es la del inicio de la ventana;
- criterio 2: binomial exacta unilateral («mayor que») frente a 0,5312; criterio 3: Wilson bilateral 95 % (z = 1,96);
- solo cuentan las señales con resultado «gana» o «pierde»; las que no tienen resultado se informan aparte;
- ampliación del criterio 1: para fijar dónde termina la muestra solo se cuentan operaciones (nunca si ganan); se
  añaden días enteros seguidos desde el 2027-01-19 hasta llegar a 300, como mucho hasta el 2027-04-26. Cada hipótesis
  se evalúa una sola vez, cuando su muestra está completa y registrada día por día; si al tope no llega a 300, no
  confirma;
- informativo extra: al alza y a la baja por separado.

**Corrección de la nota de procedimiento (2026-12-06, sesión local; ANTES de abrir el registro sellado, sin ningún
acierto posterior al 2026-10-25 a la vista).** La nota anterior fijó el criterio 4 como «cuantil 2,5 % (unilateral)», y
eso sí cambiaba el criterio. El Estudio 54 usa las mismas palabras («intervalo del EV por acción (bootstrap por semanas
ISO, 97,5 %)») y su código, del mismo commit que su pre-registro (e4bd5d9), lo calcula como intervalo BILATERAL de
97,5 % (cuantiles 1,25 % y 98,75 %; `metrics.block_bootstrap_mean` con level = 1 − α). Su resultado se publicó así en
1067c6f, el commit que pre-registró este estudio. Cuando el autor quiso un límite unilateral lo escribió («97,5 %
unilateral», «cuantil α»). Queda así:
- **criterio 4:** límite inferior del intervalo bilateral de 97,5 % del EV medio por acción (10 000 remuestreos de
  semanas ISO completas con reemplazo, semilla 55; la semana es la del inicio de la ventana) por encima de 0. Es más
  exigente que la nota anterior (registro de errores 63);
- la ventana del 2026-10-26 00:00 UTC se decidió el 2026-10-25 a las 23:59:50 y el registro empieza el 2026-10-26: la
  muestra empieza en la ventana de las 00:05 (como mucho 1 operación; se espera menos de 0,1);
- `tbot research study55` sale con código 0 cuando ya existen los resultados de todas las hipótesis pedidas (evaluadas en
  esa corrida o antes) y con código 3 mientras falte alguno (muestra incompleta o días sin registrar): la cola de GitHub
  deja la orden pendiente y la repite en la próxima corrida (registro de errores 65).

Nada más cambia.

**Precisión de la nota del 2026-12-05 (2026-12-08, sesión local; ANTES de abrir el registro sellado, sin cambiar
ningún criterio).** En esa nota, «0,5312» y «z = 1,96» son redondeos. El código usa los valores exactos, y así se queda:
- costo y equilibrio = 0,52 + 0,045 × 0,52 × 0,48 = **0,531232**: la fórmula del pre-registro (su «0,0112» es 0,011232
  redondeado), la misma que usó el Estudio 54 y con la que el registro elige las señales;
- z = **1,959964** (cuantil 97,5 % de la normal) en el intervalo de Wilson.
Solo importa en casos al borde: 179 aciertos de 304 dan p = 0,02503 frente a 0,531232 y NO pasan el criterio 2 (frente
a 0,5312 darían 0,02497). Una prueba de tests/test_study55.py fija ese caso (registro de errores 66).

## Estudio 56 — las señales de OKX al precio real del libro (pre-registro, 2026-11-08, ANTES de grabar el libro de las ventanas del estudio y de mirar resultados posteriores al 2026-10-25)

**Origen.** La comprobación del 2026-11-07/08 (docs/03, 2.3) mostró tres cosas que el Estudio 55 no cuenta:
- a 0,52 suele haber poca cantidad (unos 13 contratos 10 s antes de la ventana);
- a veces el libro se inclina y un lado cuesta 0,55;
- en el primer caso con señal, el libro se inclinó **igual** que el modelo.

Si el creador de mercado usa la misma información que el modelo, las señales que se pueden comprar barato serían las
peores (selección adversa). El Estudio 55 supone que todo se compra a 0,52. Este estudio mide la ganancia **al precio
que de verdad ofrece el libro**. Como OKX no publica la historia del libro, hay que grabarlo en vivo.

**Datos:**
- **Libro:** el de la ventana siguiente de ETH y de BTC (5 min), 10, 7, 5 y 3 s antes de cada inicio. Lo graba
  `.github/workflows/libro_okx.yml` (`python -m tradingbot.live.okx_libro`, cada 6 h) en `results/okx_libro/`.
  - Solo cuentan las grabaciones de GitHub («fuente» = github).
  - Si una ventana quedó grabada dos veces, cuenta la primera (por nombre de archivo) con la foto de −10 s sin error.
- **Señales:** las del registro diario (`results/registro/okx_eth/`, `okx_btc/`). Son las de los modelos congelados
  del Estudio 55 (ETHUSDT-okx5-2fffa5, BTCUSDT-okx5-da65c6), con su regla: p − 0,5312 ≥ 0,02.
- **Resultado:** el del registro, es decir, el oficial de OKX o, si ya no está, el reconstruido.
- **Ventanas:** del 2026-11-09 00:00 UTC en adelante. Se unen señal y libro por el nombre del contrato.
- **Exclusiones:**
  - señales sin foto válida de −10 s (huecos o atrasos de GitHub, errores de la API). La falta de foto no depende del
    resultado. Se informan como cobertura;
  - señales sin resultado.

**Política (la del bot en vivo):**
- en la foto de −10 s, que es cuando sale el aviso, se compra **1 contrato** del lado de la señal;
- se recorre el libro: «Al alza» compra en las ventas; «A la baja» cuesta 1 − cada compra de «Al alza»;
- solo se compra si ese contrato completo cuesta ≤ 0,53. Si no, la señal queda **bloqueada**;
- ganancia por contrato = 1 si acierta − (P + 0,045 × P × (1 − P)), con P el precio medio pagado.

**Hipótesis H56 (una sola, ETH y BTC juntos para tener potencia):** la ganancia media por contrato de las señales
compradas es mayor que 0.

**Dos miradas, cada una una sola vez, con α repartido (Bonferroni, total 0,05):**
- **enero:** ventanas del 2026-11-09 al 2027-01-18, α = 0,01. Se evalúa desde el 2027-01-19.
- **abril:** ventanas del 2026-11-09 al 2027-04-26, α = 0,04. Se evalúa desde el 2027-04-27, y solo si enero no pasó.

**Criterios (todos, en cada mirada):**
1. ≥ 500 operaciones compradas;
2. p < α. La prueba es unilateral, con aproximación normal sobre la ganancia por contrato;
3. límite inferior > 0. Es el cuantil α de la media en 10 000 remuestreos por semanas ISO, semilla 56.

**Veredicto:**
- **enero:** «PASA» si se cumplen los tres; si no, «sigue hasta abril», sin veredicto;
- **abril:** «PASA», «NO PASA», o «SIN CONCLUSIÓN» si hay menos de 500 operaciones.

**Informativo (sin veredicto), en cada mirada:**
- cobertura;
- fracción de señales bloqueadas por precio, por moneda;
- precio medio pagado;
- ganancia con el precio real frente a la que supone 0,52, en las mismas señales;
- **selección adversa:** acierto de las compradas frente a las bloqueadas, con IC 95 % por semanas;
- resultado por moneda y en el horario del usuario;
- la misma política con las fotos de −7, −5 y −3 s (si el clic llega más tarde);
- contratos disponibles a ≤ 0,53 (mediana y percentil 10).

**Potencia (calculada antes de empezar).**
- El registro del 2026-10-26 al 11-06 tuvo unas 26 señales por día (ETH 8,2, BTC 18,2).
- Con 90 % de cobertura y 70 % compradas, salen ≈ 16,6 operaciones por día: ≈ 1 180 en enero y ≈ 2 800 en abril.
- Con una desviación de 0,5 por contrato:

| Ganancia media real por contrato | Potencia en enero | Potencia en abril |
|---|---|---|
| +0,028 (la del desarrollo) | 34 % | 89 % |
| +0,015 | 10 % | 44 % |

- Por eso la mirada principal es la de abril. Enero solo sirve para pasar antes si la ventaja es clara.

**Código congelado en este mismo commit:**
- `src/tradingbot/research/study56.py` (`tbot research study56 --mirada enero|abril`). Se niega a correr antes de
  tiempo, dos veces o con días del registro sin grabar;
- `src/tradingbot/live/okx_libro.py`;
- `.github/workflows/libro_okx.yml`.

**El Estudio 55 no cambia.** Sigue su propio pre-registro, que supone 0,52.

**Nota operativa (2026-11-08, antes del inicio del estudio).** El horario de GitHub falló el primer día (ítem 57).
Por eso el flujo pasó a funcionar en cadena: cada grabación lanza la siguiente, y un vigía cada hora la relanza si
se corta. No cambia nada del análisis.

**Consecuencia:**
- **Si pasa:** las señales de OKX ganan al precio real, y el aviso de OKX queda como la vía para practicar. El dinero
  real sigue requiriendo la autorización expresa y específica del usuario.
- **Si no pasa:** la ventaja del Estudio 54 no sobrevive al libro real, aunque el Estudio 55 pase. Sin señal para
  operar.

**Nota operativa (2026-12-06, sesión local; sin unir ninguna foto con su resultado):** GitHub perdió la máquina de dos
grabaciones y quedaron sin foto, en ETH y BTC, 95 ventanas de 5 min el 2026-11-16 (03:35 → 11:25 UTC) y 101 el
2026-11-30/12-01 (17:55 → 02:15 UTC). Este pre-registro ya lo cubre: se excluyen como «sin foto» y se informan como
cobertura (hasta el 2026-12-05, 97,4 % de las ventanas con foto válida de −10 s, frente al 90 % supuesto en la
potencia). Nada cambia. Desde el 2026-12-06 un trabajo de relevo relanza la cadena en cuanto se pierde una máquina y
`tbot okx cobertura` lista los huecos (registro de errores 62).

**Corrección de la nota operativa anterior (2026-12-08, sesión local; sin unir ninguna foto con su resultado):** la
última frase era inexacta. El relevo se subió a GitHub el 2026-12-08 (antes solo estaba en la copia local) y relanza la
cadena cuando GitHub da por terminado el trabajo «grabar», lo que puede tardar horas. El 2026-12-07 GitHub perdió otra
máquina y no cerró la grabación hasta que venció su tiempo (6 h después, como «cancelled»); el vigía tardó 11 h más: sin
foto 204 ventanas en ETH y BTC (2026-12-07 09:10 → 2026-12-08 02:05 UTC). Del 2026-11-11 13:45 al 2026-12-08 13:40 UTC
quedan con foto el 94,7 % (ETH) y el 94,8 % (BTC) de las ventanas, todavía por encima del 90 % supuesto en la potencia.
Nada cambia: se excluyen y se informan como cobertura (registro de errores 66).

## Estudio 57 — ¿la manipulación del cierre de los contratos de 5 min de Polymarket dejó huella en Binance y en nuestro modelo de BTC? (pre-registro, 2026-11-09, ANTES de calcular nada con este diseño)

**Origen (literatura del lunes, docs/09 del 2026-11-09):**
- Dai, Jia y Yu (Stanford y Singapore Management University), «Settlement Manipulation in Prediction Markets»,
  preprint de junio de 2026: https://arxiv.org/abs/2606.31675 . **No se pudo leer el texto** (arxiv.org no abre
  desde este entorno); solo resúmenes de buscador y de prensa (https://cointelegraph.com/news/stanford-study-5-minute-bitcoin-prediction-markets-enable-settlement-manipulation ,
  https://bitcoinmagazine.com/news/traders-took-8-2-million-from-polymarkets , tampoco leídas directamente).
- Lo que dicen esos resúmenes: tras el lanzamiento del contrato «BTC Up or Down 5 min» de Polymarket (**2026-02-12**
  según el artículo y Bitcoin Magazine; Cointelegraph dice julio de 2024, que parece un error), el flujo de órdenes
  del contado en los **últimos 10 s antes de cada cierre de 5 min subió ~50 %** y el precio **se revirtió en los
  10 s siguientes**; ~8,2 millones de USD en dos meses pasaron de minoristas a ~821 posibles manipuladores; el
  efecto casi no aparece en los contratos de 15 min.
- Por qué nos importa: nuestras entradas caen justo en el cambio de minuto. El GBM de BTC entra en la apertura de la
  vela siguiente (Estudios 33 y 48) y el aviso H16b entra en el segundo 60 (clic +10 s). Si en las marcas de 5 min el
  precio de entrada está empujado y luego se revierte, el acierto en esos minutos pudo empeorar desde febrero.
  Además, la partida de los contratos de OKX (Estudios 54–56) se fija justo en una marca de 5 min.
- No sé en qué bolsa empujaban (Polymarket liquida con un dato de Chainlink que agrega bolsas); por eso se mide en
  Binance, que es el precio de nuestro modelo. Si allí no hay huella, la respuesta también sirve.

**Datos:**
- H57a y H57b: velas de 1 s del contado BTC/USDT de Binance (data.binance.vision, archivos mensuales 2025-09 →
  2026-09, misma lectura que el Estudio 16). Nada posterior al 2026-10-25.
- H57c: el GBM de BTC 1 min del Estudio 48 (base sin filtro; `study33._predict`, walk-forward trimestral, 12 meses,
  `config/research.toml` solo leído), periodo de verificación 2025-09-01 → 2026-10-01, sus operaciones de política
  base (EV estimado ≥ margen, pago 85 %, empate reembolsado, sin empates en el acierto).

**Periodos:** ANTES = 2025-09-01 00:00 → 2026-02-12 00:00 UTC; DESPUÉS = 2026-02-12 00:00 → 2026-10-01 00:00 UTC.

**Definiciones (por cada cambio de minuto t, en UTC):**
- P(x) = último precio negociado antes de t + x s (cierre de la última vela de 1 s que abre como mucho en t + x − 1;
  hueco máximo 5 s; si no, se descarta). Igual que `last_before` del Estudio 16.
- **Marca de 5 min (M5):** minuto de t múltiplo de 5 (incluye los cuartos de hora). **Otras (O):** el resto.
- **Cuota de flujo** = volumen de las velas de 1 s en [t − 10 s, t) / volumen en [t − 60 s, t) (solo si este > 0).
- **Reversión** = −signo(ln P(0)/P(−10)) · signo(ln P(10)/P(0)), solo si los dos movimientos son ≠ 0 (vale +1 si el
  precio vuelve, −1 si sigue).
- Para H57c, la operación del GBM decidida en la vela i entra en la apertura de la vela i + 1: es M5 si ese instante
  de entrada es múltiplo de 5 min.

**Estadístico común (diferencia en diferencias):** D = (media M5 − media O)_DESPUÉS − (media M5 − media O)_ANTES.
Intervalo y valor p por bootstrap de días UTC completos (remuestreo de días dentro de cada periodo; 2 000
repeticiones; semilla 12345); p unilateral = (nº de D* en contra + 1) / 2 001.

**Hipótesis (Holm sobre las 3, α = 0,05 unilateral):**
- **H57a (flujo):** D de la cuota de flujo > 0 (más volumen en los últimos 10 s antes de las marcas de 5 min desde
  febrero, comparado con los demás minutos y con antes).
- **H57b (reversión):** D de la reversión > 0.
- **H57c (nuestro modelo):** D del acierto del GBM < 0 (empeora en las entradas M5 desde febrero).

**Criterios:** cada una pasa si su p ajustado por Holm < 0,05. Además, para H57c: ≥ 1 500 operaciones M5 en cada
periodo (si no, «sin potencia», no pasa).

**Potencia declarada (antes de calcular):** el GBM tuvo ~62 900 operaciones en la verificación (~160 por día). Con
~20 % en M5, quedan ~5 000 M5 antes y ~7 000 después: el error típico de D es ~1 punto. Solo se detectaría un daño
de ~2,5 puntos o más. H57a y H57b usan todos los minutos (~45 000 M5 por periodo) y tienen mucha más potencia.

**Informativo (no decide):** los tres D con «cuartos de hora» frente a «otras M5»; la serie mes a mes de (M5 − O)
de cada medida; un placebo con fecha falsa 2025-11-27 (mitad del periodo ANTES, comparando sus dos mitades); acierto y
operaciones del GBM en M5 y O por periodo; EV por operación con pago 85 %.

**Expectativa declarada:** H57a probable (el artículo lo reporta, aunque quizá en otras bolsas); H57b dudosa en
Binance, la bolsa más profunda; H57c poco probable de detectar con esta potencia. Una trampa a vigilar: los cuartos de
hora ya tenían más actividad antes (Kim y Hansen, Estudio 33); la diferencia en diferencias la descuenta, pero otros
cambios del mercado en febrero de 2026 también caerían en D (no prueba causa).

**Consecuencia:**
- Si H57c pasa: pre-registrar como confirmación, con las señales registradas después del 2026-10-25 (evaluación única
  tras el 2027-01-18), un filtro que salte las entradas M5 de BTC (H16b y blitz). No se toca ningún modelo congelado.
- Si H57a o H57b pasan y H57c no: anotar en docs/03 (OKX) y docs/10 que la partida de OKX cae en un instante
  empujado; sin cambios en el bot.
- Si nada pasa: idea cerrada en docs/10.

### Resultado del Estudio 57 (2026-11-10; ejecutado en GitHub Actions el 2026-11-09 12:36 UTC, código 01b8835, `results/estudio57/resultado.json`; aplicado mecánicamente): H57a y H57b PASAN, H57c NO PASA

D = (M5 − otras)_DESPUÉS − (M5 − otras)_ANTES; bootstrap de días (164 antes, 231 después); Holm sobre las 3.

| Hipótesis | M5 − otras, antes | M5 − otras, después | D [IC 95 %] | p (Holm) | Veredicto |
|---|---|---|---|---|---|
| H57a cuota de flujo en los últimos 10 s | +0,0041 | +0,0409 | **+0,0369** [+0,032; +0,042] | 0,0015 | **PASA** |
| H57b reversión en ±10 s | +0,0090 | +0,0497 | **+0,0407** [+0,025; +0,057] | 0,0015 | **PASA** |
| H57c acierto del GBM al entrar en M5 | −1,16 pts | −2,10 pts | −0,94 pts [−3,1; +1,2] | 0,21 | NO PASA (potencia mínima cumplida: 6 465 y 5 032 M5 sin empate) |

**Informativo:**
- Flujo, mes a mes (M5 − otras): +0,001 a +0,006 de septiembre de 2025 a enero de 2026; **+0,025 en febrero, +0,070 en
  marzo**, +0,04–0,06 de abril a julio, y baja a +0,008/+0,021 en agosto y septiembre. Placebo (2025-11-27):
  D = +0,0035 (diez veces menor). Cuartos de hora frente a otras M5: +0,011 (el salto es de todas las marcas de 5 min,
  no solo de los cuartos).
- Reversión: la serie mensual salta también en febrero (+0,069) y se mantiene hasta julio. **Ojo:** la media en M5
  después es −0,003 (casi neutra), no una reversión clara; D sale positivo sobre todo porque los **demás** minutos se
  volvieron más «de continuación» (−0,018 → −0,053). Placebo: D = −0,027 (signo contrario).
- GBM de BTC 1 min, operaciones y EV (pago 85 %):

  | Periodo | M5: ops / acierto / EV | Otras: ops / acierto / EV |
  |---|---|---|
  | Antes | 7 014 / 54,99 % / +0,016 | 28 252 / 56,15 % / +0,035 |
  | Después | 5 598 / 55,54 % / +0,025 | 22 503 / 57,65 % / +0,059 |

  Placebo de H57c: D = −3,3 pts (p 0,008): en la primera mitad del periodo ANTES no había diferencia (57,0 % frente a
  56,9 %), y en la segunda (2025-11-27 → 2026-02-12) M5 51,7 % frente a 55,0 %. Cuartos frente a otras M5: −3,2 pts
  (p 0,054).

**Lectura honesta:**
- En Binance sí hay huella desde febrero de 2026: más volumen en los 10 s antes de cada marca de 5 min, justo cuando
  dicen los resúmenes del artículo, y se va apagando desde agosto. No prueba que sea manipulación (otros cambios del
  mercado de febrero también caerían en D), pero la fecha y la forma encajan.
- La «reversión» es más débil de lo que parece: lo que cambió es sobre todo el resto de los minutos.
- Nuestro modelo **no** empeoró en M5 *por* febrero (H57c no pasa). Pero, mirando los números (esto es *post hoc*), el
  GBM acierta **menos en las entradas M5 en los dos periodos** (−1,2 y −2,1 pts; EV por operación más o menos la
  mitad). El placebo muestra que esa brecha no es pareja: aparece desde finales de noviembre de 2025. Es una hipótesis
  nueva, no un hallazgo: solo se puede probar con datos nuevos (Estudio 58).
- Consecuencia pre-registrada (H57a/H57b pasan, H57c no): anotarlo en docs/03 (OKX) y docs/10; sin cambios en el bot.

## Estudio 58 — confirmación: ¿las señales de BTC que entran en una marca de 5 min aciertan menos? (pre-registro, 2026-11-10, ANTES de mirar ningún acierto posterior al 2026-10-25)

**Origen:** observación *post hoc* del Estudio 57 (sección anterior). El GBM base de BTC 1 min acertó menos cuando su
entrada caía en un minuto múltiplo de 5 («M5»: :00, :05, :10…) en los dos periodos medidos: 54,99 % frente a 56,15 %
(2025-09 → 2026-02-11) y 55,54 % frente a 57,65 % (2026-02-12 → 2026-09-30); EV por operación más o menos la mitad.
Mecanismo posible: desde febrero de 2026 hay más volumen justo antes de esas marcas (H57a), lo que añade ruido al
precio de entrada. Como se vio mirando los datos, solo puede probarse con datos nuevos y una sola vez.

**Datos:** las señales registradas cada día por la nube del modelo congelado `BTCUSDT-anticipada-k50-L10-35b764`
(H16b: aviso en el segundo 50 de la vela `vela`, clic a +10 s, juicio con Binance), `results/registro/btc/*.jsonl`
con `vela` de 2026-10-26 00:00 a 2027-01-18 23:59 UTC; resultado «gana», «pierde» o «empate» (las que no tengan
resultado se excluyen). Es otro modelo que el del Estudio 57 (el GBM base); eso se declara como debilidad.

**Definición:** la entrada de la señal de la vela t ocurre en t + 60 s (segundo 50 + 10 s), es decir, en la apertura
del minuto siguiente. **M5** si (minuto de t + 1) es múltiplo de 5; **O** el resto. Acierto sin empates.

**Hipótesis única (α = 0,05 unilateral):** **H58:** acierto(O) − acierto(M5) > 0.

**Estadístico:** D = acierto(O) − acierto(M5). Valor p por bootstrap de días UTC completos (10 000 remuestreos,
semilla 12345): p = (nº de D* ≤ 0 + 1) / 10 001; IC 95 % por percentiles.

**Criterios (todos):**
1. p < 0,05;
2. EV por operación de «solo O» > EV de todas las señales (pago 85 %, empate reembolsado);
3. ≥ 500 señales M5 sin empate. Si no se llega, se amplía la ventana con días seguidos ya registrados, de 7 en 7, hasta
   el 2027-04-26; entonces se evalúa con lo que haya y, si sigue sin llegar, queda «sin datos suficientes».

**Informativo (no decide):** lo mismo con p ≥ 0,60; cuartos de hora frente a las demás M5; ganancia total
(EV × operaciones) de todas frente a solo O; serie semanal de D.

**Potencia declarada:** con ~65 señales por día (conteo de `tbot registro resumen`, sin aciertos) y ~20 % en M5, en
84 días habría ~1 100 M5 y ~4 400 O. El error típico de D es ~1,7 puntos: una diferencia real de 1,6–2,1 puntos (la
vista en desarrollo) se detectaría solo con probabilidad ~25–40 %. Un «no pasa» será «no confirmado», no «refutado».

**Por qué no otras señales:** el blitz registra ~8 señales por día (no llega a 500 M5); las de OKX empiezan todas en
una marca de 5 min por diseño (no hay grupo de comparación); ETH (Estudio 35) casi no da señales.

**Expectativa:** dudosa (potencia baja; observación *post hoc*; en la primera mitad del periodo ANTES la brecha no
existía; otro modelo).

**Consecuencia:**
- Si pasa: el modo de práctica podría marcar «entrada en :00/:05…: mejor no operar» como aviso informativo, con un
  cambio documentado y sin tocar el modelo congelado.
- Si no pasa: idea cerrada como «no confirmada» en docs/10.

**Evaluación:** una sola vez, después del 2027-01-19 (sello del registro), con `tbot research study58`, que se niega a
correr antes y si falta el archivo de algún día de la ventana (igual que el Estudio 49).

**Nota de procedimiento (2026-12-06, sesión local; sin mirar ningún acierto ni cambiar criterios):**
- `tbot research study58` no corre si ya existe `results/estudio58/resultado.json` (evaluación única; antes podía
  repetirse y sobrescribirlo).
- La ampliación «de 7 en 7» usa una rejilla fija: el último día de la ventana es el 2027-01-18 más 7·k días (el menor k
  que da 500 señales M5 sin empate). Así el final no depende del día en que corra la cola. El tope es el del código
  congelado con el pre-registro (4e21135, que lo toma del Estudio 49): la ventana acaba como mucho el 2027-04-25.
- Mientras no llega y la ventana aún puede ampliarse, o falta el archivo de algún día, solo informa el conteo (nunca
  aciertos), no escribe nada y sale con código 3: la cola deja la orden pendiente y la repite en la próxima corrida.

Registro de errores 64 y 65.

## Estudio 59 — ¿el mercado ya sabía lo que sabe nuestro modelo? Polymarket 5 min, BTC y ETH, marzo–mayo de 2026 (pre-registro, 2026-11-10, ANTES de descargar los datos de Polymarket)

**Pedido del usuario (2026-11-10):** «busca más estrategias a ver qué más encontramos».

**Por qué.** El mayor riesgo de los contratos de OKX es la selección adversa (Estudio 56): si quien pone los precios ya
usa la misma información que el modelo, el lado de la señal costaría más justo cuando el modelo acierta. El Estudio 56
lo medirá con el libro de OKX en enero y en abril. Hay una forma de adelantarse con datos que ya existen:
- Polymarket tiene el mismo contrato («BTC/ETH Up or Down 5 min»), con muchos más participantes y bots.
- Un conjunto público (kachoio, `polymarket-5-minute-crypto-up-down-markets`, licencia CC0) trae su libro segundo a
  segundo: BTC del 2026-03-24 al 2026-05-18 y ETH del 2026-04-05 al 2026-05-18.
- Para esas mismas ventanas ya tenemos las predicciones fuera de muestra del Estudio 54
  (`results/estudio54/predicciones.parquet`, 5 min). Nunca se unieron con Polymarket.

**Datos:**
- `btc_markets/ticks` y `eth_markets/ticks` del conjunto, en `data/raw/polymarket_5m/` (no versionado). Por mercado:
  `market_start`, `outcome` (Up/Down; las filas sin resultado se excluyen); por segundo: mejor compra y venta de
  «Up» (`bu`, `au`) y de «Down» (`bd`, `ad`).
- Predicción: la del Estudio 54 para la ventana que empieza en `market_start` (decisión en el segundo 50 del minuto
  anterior, la misma regla del Estudio 55: p − 0,5312 ≥ 0,02).
- **Precio de referencia:**
  - si el conjunto trae ticks antes de `market_start` en al menos el 80 % de los mercados, el último tick entre 10 y
    3 s antes del inicio (lo que tendría el usuario);
  - si no, el primer tick entre el inicio y 5 s después. Eso favorece al mercado, que ya vio 10 s más que el modelo.
- Se excluyen las ventanas sin tick en ese tramo o sin venta en el lado de la señal.

**Hipótesis H59 (ETH y BTC juntos, α = 0,05):** comprando el lado de la señal a la venta de Polymarket en el precio de
referencia, la ganancia media por acción (1 si acierta − precio pagado, sin comisión) es mayor que 0.

**Criterios (todos):**
1. ≥ 500 señales con precio;
2. p < 0,05, unilateral, con aproximación normal;
3. el cuantil 5 % de la media en 10 000 remuestreos por días UTC (semilla 59) es mayor que 0.

**Informativo:**
- correlación de rangos entre la p del modelo y el precio medio de «Up» en el mercado, en todas las ventanas y en las
  señales;
- precio medio pagado frente al acierto de las señales;
- regresión logística del resultado con el precio del mercado y la p del modelo (coeficiente del modelo, IC por días);
- la misma ganancia comprando 10, 30 y 60 s después del inicio;
- por moneda;
- coincidencia entre el resultado de Polymarket (Chainlink) y la etiqueta de OKX del Estudio 54.

**Interpretación fijada de antemano:**
- **Si pasa:** un mercado mucho más competido no tenía en cuenta la información del modelo al empezar la ventana. Es una
  buena señal para OKX, cuyo creador de mercado casi siempre cotiza 0,52/0,48. No reemplaza al Estudio 56.
- **Si no pasa,** pero el acierto sigue siendo ~56 %: el mercado ya cobraba esa información. Aviso fuerte de selección
  adversa también para OKX.

**Evaluación:** una vez (datos ya cerrados), con `tbot research study59`.

## Estudio 60 — confirmación de los contratos de 15 min de OKX, ETH y BTC (pre-registro, 2026-11-10, ANTES de entrenar los modelos congelados de 15 min y de calcular ninguna señal de 15 min posterior al 2026-10-25)

**Por qué.** Son más señales con la misma ventaja. En el desarrollo del Estudio 54 se calcularon también, como
información, los contratos de 15 min:
- ETH: 56,9 % [55,2 %], 7,8 señales por día;
- BTC: 56,2 % [54,0 %], 4,7 por día;
- en los dos casos frente a un equilibrio de 53,1 %.

OKX los tiene (`ETH-UPDOWN-15MIN` y `BTC-UPDOWN-15MIN`; lista de series del 2026-11-10). Sus ventanas empiezan en :00,
:15, :30 y :45, y la liquidación es la media de los 60 cierres de 1 s antes del vencimiento.

**Modelos congelados (ETH y BTC):**
- la receta del Estudio 54 a 15 min: decisión en el segundo 50 del minuto anterior a cada ventana;
- entrenada una sola vez con los 12 meses que terminan el 2026-10-25;
- el último 20 % para calibrar, purga de 18 min, semilla 2024;
- `tbot okx entrenar --dur 15 --eth --btc`. El SHA-256 queda en `config/senal_okx15_eth.json` y `_btc.json`.

**Datos:**
- todas las ventanas de 15 min desde el 2026-10-26;
- resultado oficial de OKX cuando la API lo guarda. Si no, la etiqueta reconstruida (media de 60 s), igual que en el
  Estudio 55;
- registro diario en `results/registro/okx15_eth/` y `okx15_btc/`, sellado hasta el 2027-01-19 como los demás.

**Costo y política:** 0,52 + comisión del tomador = 0,5312. Se opera si p − 0,5312 ≥ 0,02.

**Hipótesis H60 (ETH y BTC juntos, para tener potencia):** el acierto de las señales es mayor que 53,12 %. Es lo mismo
que pedir ganancia media por acción mayor que 0.

**Dos miradas, cada una una sola vez (Bonferroni, total 0,05):**
- **enero:** ventanas del 2026-10-26 al 2027-01-18, α = 0,01, desde el 2027-01-19;
- **abril:** ventanas hasta el 2027-04-26, α = 0,04, desde el 2027-04-27, y solo si enero no pasó.

**Criterios (todos, en cada mirada):**
1. ≥ 300 señales con resultado;
2. p < α, unilateral (binomial frente a 53,12 %);
3. el cuantil α de la ganancia media por acción en 10 000 remuestreos por semanas ISO (semilla 60) es mayor que 0.

Antes de calcular se comprueba que estén todos los días del registro (ítem 54).

**Informativo:** por moneda; horario del usuario; solo filas con resultado oficial; con p ≥ 0,58.

**Potencia:**
- unas 12,5 señales por día en desarrollo: ≈ 1 060 en enero y ≈ 2 290 en abril;
- con el acierto del desarrollo (~56,6 %, ganancia +0,035), la potencia es ~48 % en enero y ~95 % en abril.

**Consecuencia:**
- **si pasa:** los avisos de 15 min se suman al modo de práctica, siempre sin dinero real sin autorización expresa;
- **si no pasa:** sin señal a 15 min.

## Estudio 61 — Solana en los contratos de OKX, 5 y 15 min: desarrollo (pre-registro, 2026-11-10, ANTES de descargar el índice de SOL de OKX y de calcular nada de SOL con el índice)

**Por qué.** Más señales. OKX tiene `SOL-UPDOWN-5MIN` y `SOL-UPDOWN-15MIN`. En el blitz de IQ Option, Solana no pasó
(Estudio 53: 55,2 % con p ≥ 0,57, límite inferior 52,1 %, frente a un equilibrio de 53,76 %). En OKX el equilibrio es
más bajo (53,12 %) y el precio es el índice de OKX.

**Receta:** la del Estudio 54, sin cambios, con los datos de SOL:
- velas de 1 min y de 1 s de Binance SOLUSDT (`data/raw/estudio3/SOLUSDT`, `data/processed/estudio26/SOLUSDT/`);
- cierres de Bybit y OKX (`data/raw/bolsas_usdt/SOLUSDT/`);
- índice `SOL-USDT` de OKX de 1 min (API pública `history-index-candles`, 2024-08 → 2026-10);
- mes a mes del 2025-09 al 2026-10-25, 12 meses de entrenamiento, 20 % de calibración.

**Costo y política:** 0,5312 (precio 0,52 + comisión del tomador); se opera si p − 0,5312 ≥ 0,02.

**Hipótesis (Bonferroni α = 0,025):**
- **H61a:** SOL a 5 min;
- **H61b:** SOL a 15 min.

**Criterios (cada una, todos, los del Estudio 54):**
1. ≥ 300 operaciones;
2. p < 0,025 (binomial frente a 53,12 %);
3. Wilson 95 % > 53,12 %;
4. IC 97,5 % del EV por acción (bootstrap por semanas ISO) por encima de 0;
5. EV > 0 en ≥ 60 % de los meses.

**Informativo:** horario del usuario; umbrales 0,55, 0,57 y 0,60; coincidencia con las señales de ETH y BTC.

**Consecuencia:**
- **si pasa:** se pre-registra una confirmación con datos posteriores al 2026-10-25 (modelos congelados y registro);
- **si no pasa:** Solana queda cerrada también en OKX.

### Resultado del Estudio 59 (2026-11-10, aplicado mecánicamente)

- **Datos:**
  - 25 468 ventanas unidas, del 2026-03-24 al 2026-05-18;
  - el conjunto no trae precios antes del inicio. Según la regla del pre-registro, el precio de referencia es el
    primer tick al empezar la ventana, segundo 0.
- **H59 NO PASA:**
  - 2 141 señales; acierto con el resultado de Polymarket 56,8 %;
  - **precio medio pagado por el lado de la señal: 0,5545**;
  - ganancia +0,014 por acción, p = 0,097, límite inferior del 5 % −0,005;
  - por moneda: BTC 572 señales, 54,4 % a 0,539 (+0,005); ETH 1 569, 57,7 % a 0,560 (+0,017).
- **Informativo:**
  - correlación de rangos entre la p del modelo y el precio del mercado: 0,47 en todas las ventanas y **0,71 en las
    señales**;
  - regresión logística: coeficiente del mercado 1,04 (precio bien calibrado). El del modelo es 0,26 [0,04; 0,50]:
    aporta algo, pero poco, una vez conocido el precio;
  - comprando 10 o 30 s después del inicio, el mismo lado costaba 0,531 (ganancia +0,037), y a los 60 s, 0,539
    (+0,029). El precio del segundo 0 sale inflado y se desinfla en segundos. Es *post hoc*;
  - el resultado de Polymarket (Chainlink) coincide con la etiqueta de OKX en el 95,1 % de las ventanas.
- **Lectura (la fijada de antemano):** un mercado competido ya cobraba casi toda la información del modelo al empezar
  la ventana. Es un aviso fuerte de selección adversa: la ventaja solo existe frente a quien cotiza sin mirar lo mismo.
  - En OKX el creador de mercado suele dejar 0,52/0,48 fijos (docs/03, 2.3), lo que sería favorable.
  - Pero si se inclina justo cuando el modelo tiene razón, la ventaja desaparece. Lo decidirá el Estudio 56.

**Nota exploratoria del Estudio 59 (2026-11-10, *post hoc*, no decide nada).** Dentro de la ventana, el lado que va
ganando en Polymarket gana más veces de lo que dice su precio. Es el sesgo del favorito: los precios bajos están caros y
los altos, baratos. Datos de BTC y ETH, marzo–mayo de 2026, libros con diferencial ≤ 0,05:

| Segundo de la ventana | Precio medio ~0,65 | ~0,75 | ~0,85 |
|---|---|---|---|
| 60 | gana 65,7 % (+0,9) | 78,0 % (+3,4) | 88,6 % (+4,6) |
| 240 | 68,8 % (+3,6) | 79,0 % (+3,7) | 87,8 % (+2,4) |
| 285 (15 s antes del final) | 76,0 % (+10,7) | 83,7 % (+8,6) | 91,7 % (+6,0) |

- Es lo que explotan varios bots públicos («comprar al que va ganando al final»).
- Para OKX haría falta su libro dentro de la ventana, que OKX no publica. Desde el 2026-11-11 lo graba
  `live/okx_libro_dentro.py`, en el mismo flujo de GitHub y aparte del Estudio 56.
- **Primera foto real (2026-11-11 03:07 UTC):** a mitad de la ventana, BTC 0,97/0,03 y ETH 0,99/0,48. Dentro de la
  ventana casi nadie cotiza en OKX. Si sigue así, la idea no sirve allí. Se decide con una semana de datos y, si hay
  libro, con un pre-registro propio.

## Estudio 62 — el favorito dentro de la ventana en OKX: comprar al que va ganando al minuto 1 (BTC, 5 min) (pre-registro, 2026-11-11, ANTES de unir ningún libro de dentro de la ventana con su resultado)

**Por qué.** Hay dos indicios, ninguno confirmado:
- **Polymarket** (nota exploratoria del Estudio 59, *post hoc*): dentro de la ventana, el lado que va ganando gana más
  de lo que dice su precio (+3 a +5 puntos al minuto 1 con precios de 0,70–0,90). Varios bots públicos lo explotan.
- **OKX** (libro grabado el 2026-11-11, solo libro, sin resultados): dentro de la ventana casi nunca hay precios
  útiles, salvo en **BTC a 5 min al segundo 60**:
  - diferencial ≤ 0,10 en 108 de 140 ventanas;
  - en 76 de 140 había un favorito a 0,60–0,90, con unos 10 contratos;
  - en los segundos 150, 240 y 285, y en ETH, SOL y 15 min, casi nunca.

Sería una operación con un minuto de margen y no 7 segundos, mucho más fácil a mano.

**Datos:**
- **Fotos:** las de `results/okx_dentro/` grabadas por GitHub («fuente» = github), contrato `BTC-UPDOWN-5MIN`, foto
  del segundo 60. Ventanas del **2026-11-12 00:00 al 2026-12-11 23:55 UTC** (30 días). Si una ventana tiene dos
  fotos, cuenta la primera por nombre de archivo.
- **Resultado:** el oficial de OKX (`outcome`) que el mismo grabador guarda en `*_resultados.jsonl`. Las ventanas sin
  resultado se excluyen y se cuentan.
- **No cuentan** las fotos del 2026-11-11, cuyo libro ya se miró.

**Regla (fijada aquí):**
1. En la foto del segundo 60, el diferencial de «Al alza» (mejor venta − mejor compra) es ≤ 0,10.
2. **Favorito:** «Al alza» si el precio medio es ≥ 0,5; si no, «A la baja», que cuesta 1 − cada compra de «Al alza».
3. Se compra **1 contrato** del favorito, recorriendo el libro, solo si su mejor precio está entre 0,60 y 0,90 y el
   contrato completo cuesta ≤ 0,90.
4. Ganancia = 1 si el favorito gana − precio − comisión del tomador 0,045 × precio × (1 − precio).

**Hipótesis H62 (α = 0,05):** la ganancia media por contrato es mayor que 0.

**Criterios (todos):**
1. ≥ 300 operaciones;
2. p < 0,05, unilateral, con aproximación normal;
3. el cuantil 5 % de la media en 10 000 remuestreos por días UTC (semilla 62) es mayor que 0.

Con menos de 300 operaciones: «SIN CONCLUSIÓN».

**Informativo:**
- por tramo de precio (0,60–0,70, 0,70–0,80, 0,80–0,90);
- la misma regla al precio medio (sin pagar el diferencial);
- calibración de OKX: frecuencia de «Al alza» frente al precio medio, en cada segundo grabado, con diferencial ≤ 0,10;
- horario del usuario (02–06 UTC);
- cobertura (ventanas con foto del segundo 60 frente a 8 640).

**Potencia:** con ~70 operaciones por día habrá ≈ 2 100 en 30 días. Una ganancia real de +0,02 por contrato
(desviación ~0,43) se detectaría con probabilidad ~70 %; una de +0,03, con ~95 %.

**Evaluación:** una sola vez, desde el 2026-12-13, con `tbot research study62`. Se niega a correr antes y dos veces.

**Consecuencia:**
- **Si pasa:** se pre-registra una confirmación con datos nuevos y se diseña un aviso de práctica al minuto 1, siempre
  sin dinero real sin autorización expresa.
- **Si no pasa:** el sesgo del favorito no sirve en OKX.

**Estudio 62 — nota operativa (2026-12-06, sesión local; sin unir ninguna foto con su resultado):** faltan las fotos
del segundo 60 de 95 ventanas el 2026-11-16 (03:35 → 11:25 UTC) y de 100 el 2026-11-30/12-01 (17:55 → 02:10 UTC),
porque GitHub perdió la máquina de esas grabaciones. El pre-registro ya lo cubre: la cobertura se informa frente a
8 640 ventanas, y las ventanas sin resultado se excluyen y se cuentan. La evaluación única del 2026-12-13 no cambia
(cobertura esperada ~97,7 %; registro de errores 62).

**Estudio 62 — nota operativa (2026-12-08, sesión local; sin unir ninguna foto con su resultado):** faltan además las
fotos del segundo 60 de 204 ventanas, del 2026-12-07 09:10 al 2026-12-08 02:05 UTC (otra máquina perdida; registro de
errores 66). Del 2026-11-11 13:45 al 2026-12-08 13:40 UTC hay foto en el 94,8 % de las ventanas (7 373 de 7 776). La
evaluación única del 2026-12-13 no cambia; la cobertura se informa frente a 8 640 ventanas.

### Resultado del Estudio 62 (evaluación única: cola de GitHub, 2026-12-13 12:19 UTC; documentado el 2026-12-14, aplicado mecánicamente): **NO PASA**

Archivo: `results/estudio62/resultado.json` (código en `58bc257`). Ventanas 2026-11-12 00:00 → 2026-12-11 23:55 UTC.
Cobertura: foto del segundo 60 en 8 237 de 8 640 ventanas (95,3 %); 2 favoritas sin resultado oficial (excluidas).

| | Operaciones | Acierto del favorito | Precio medio pagado | Ganancia media por contrato | Cuantil 5 % (remuestreo por días) | p | Veredicto |
|---|---|---|---|---|---|---|---|
| H62 | 3 924 (~131/día) | 70,26 % | 0,7227 | **−0,0288** | −0,0411 | 0,99997 | **NO PASA** (criterios 2 y 3) |

**Informativo:**
- al precio medio (sin pagar el diferencial): +0,0058 por contrato. El diferencial y la comisión se comen todo;
- por tramo de precio: 0,60–0,70: 63,7 % (1 839; −0,024; al medio +0,010); 0,70–0,80: 71,6 % (1 369; −0,045; al
  medio −0,010); 0,80–0,90: 84,6 % (716; −0,009; al medio +0,025);
- horario del usuario (02–06 UTC): 692 operaciones, 74,0 % con precio medio 0,727, +0,004 (*post hoc*, sin peso);
- calibración de OKX, BTC 5 min al segundo 60 (diferencial ≤ 0,10): el precio medio coincide con la frecuencia real en
  casi todos los tramos (0,65 → 65,2 %; 0,75 → 74,7 %; 0,85 → 88,7 % en 274; 0,93 → 100 % en 70). Al final de la
  ventana (segundos 240 y 285, precios 0,97) el favorito gana 98,9–99,9 %: un sesgo de favorito pequeño en precios
  extremos, visto *post hoc* y sin medir aquí el diferencial que habría que pagar en esos segundos.

**Lectura honesta:** el favorito gana casi exactamente lo que dice su precio; OKX está bien calibrado al minuto 1. El
sesgo del favorito que se veía en Polymarket (Estudio 59, *post hoc*) no aparece aquí, y comprando al precio real del
libro se pierden ~3 centavos por contrato. Hubo muchas más operaciones de las previstas (131/día frente a ~70), así que
la prueba tenía potencia de sobra: no es falta de muestra. **Consecuencia (según el pre-registro): el sesgo del favorito
no sirve en OKX; no se hace confirmación.** El sesgo en precios extremos al final de la ventana queda solo como idea para
datos nuevos (posteriores al 2026-12-11), con su propio pre-registro y midiendo el precio de compra real.

### Resultado del Estudio 61 (2026-11-11, aplicado mecánicamente): Solana NO PASA en OKX

| Hipótesis | Operaciones | Acierto [Wilson 95 %] | p | EV por acción [IC 97,5 %] | Meses con EV > 0 | Veredicto |
|---|---|---|---|---|---|---|
| H61a, 5 min | 2 366 (5,6/día) | 54,27 % [52,26 %] | 0,137 | +0,011 [−0,017; +0,039] | 67 % | **NO PASA** (p, Wilson, IC) |
| H61b, 15 min | 1 021 (2,4/día) | 53,09 % [50,02 %] | 0,52 | −0,000 [−0,031; +0,035] | 45 % | **NO PASA** |

**Informativo:**
- horario del usuario: 5 min, 57,6 % en 271 señales; 15 min, 55,0 % en 160. Es *post hoc*;
- con umbrales altos casi no hay señales (p ≥ 0,57: 157; p ≥ 0,60: 23);
- el 36 % de las señales de SOL caen en una ventana con señal de ETH o BTC.

**Consecuencia:** Solana queda cerrada también en OKX, como en el blitz de IQ Option (Estudio 53). No se hace
confirmación.

## Estudio 63 — el «gran bot»: combinar las opiniones de todos nuestros modelos para los contratos de 5 min de OKX (pre-registro, 2026-11-11, ANTES de combinar ninguna predicción)

**Pedido del usuario (2026-11-11):** «juntar todo en un gran bot de predicción… combinarlos y mejorar aún más el nuestro,
así sea muy poquito».

**Idea.** Seis modelos nuestros ya tienen predicciones fuera de muestra, mes a mes, del 2025-09 al 2026-10-25. Todas
se calcularon con información hasta el segundo 49 de la misma vela de decisión. Ninguna mira el futuro. Son seis
«opiniones» distintas sobre el mismo momento:

| Opinión | Fuente | Qué predice |
|---|---|---|
| propia | Estudio 54, 5 min | el contrato de OKX de esa moneda |
| la otra moneda | Estudio 54, 5 min | el contrato de OKX de ETH si se juzga BTC, y al revés |
| BTC 1 min | Estudio 20 (H16b) | la vela siguiente de Binance |
| BTC 3 min | Estudio 42 | el compuesto de 3 bolsas, 3 min |
| ETH 3 min | Estudio 51 | lo mismo con ETH |
| SOL 3 min | Estudio 53 | lo mismo con SOL |

Un **metamodelo** (regresión logística con constante, sin penalización, una por moneda) aprende cuánto pesa cada
opinión. Usa los logits recortados a [0,01; 0,99].

**Cómo se entrena, sin mirar el futuro:**
- mes a mes;
- para el mes de prueba M, solo con las filas desde el 2025-09-01 hasta 10 min antes de que empiece M;
- meses de prueba: 2025-11 → 2026-10-25 (12 meses);
- filas: los minutos de decisión de las ventanas de 5 min, con las seis opiniones y la etiqueta del Estudio 54.

**Comparación (mismas filas, misma regla de operar: p − 0,5312 ≥ 0,02; gana +0,4688, pierde −0,5312):**
- **base:** la opinión propia sola, que es lo que hoy usa el bot;
- **gran bot:** la probabilidad del metamodelo.

**Hipótesis H63 (ETH y BTC juntos, α = 0,05):** la ganancia total del gran bot supera a la de la base. Así cuenta
tanto acertar más como tener más señales.

**Criterios (todos):**
1. el cuantil 5 % de ΔG (ganancia total del gran bot − la de la base), con 10 000 remuestreos pareados por semanas
   ISO (semilla 63), es mayor que 0;
2. el gran bot tiene ≥ 300 operaciones.

**Informativo:**
- diferencia de log-loss con su IC;
- por moneda: ΔG, acierto y señales por día;
- coeficientes del metamodelo por mes (estabilidad);
- «acuerdo»: la base solo cuando la otra moneda apunta igual, sin ajustar nada;
- el gran bot con p ≥ 0,57 y 0,60;
- horario del usuario.

**Consecuencia:**
- **si pasa:** se pre-registra una confirmación con el metamodelo congelado (ajustado con todo el desarrollo) sobre
  datos posteriores al 2026-10-25. Para eso el registro diario tendrá que guardar las seis opiniones de cada ventana;
- **si no pasa:** el bot sigue con la opinión propia y la idea queda anotada en docs/10.

### Resultado del Estudio 63 (2026-11-11, aplicado mecánicamente): el gran bot PASA el desarrollo

Meses de prueba 2025-11 → 2026-10-25; ETH y BTC juntos; misma regla de operar (p − 0,5312 ≥ 0,02).

| | Operaciones (por día) | Acierto | EV por operación | Ganancia total |
|---|---|---|---|---|
| Base (opinión propia) | 14 348 (40,0) | 56,13 % | +0,030 | +431,9 |
| **Gran bot** | **26 330 (73,3)** | **55,94 %** | +0,028 | **+740,7** |

- **H63 PASA:** ΔG = +308,8. El cuantil 5 % del bootstrap por semanas es +189,0, y ninguno de los 10 000 remuestreos
  queda ≤ 0. El gran bot tiene ≥ 300 operaciones.
- **Log-loss:** 0,69197 → 0,69161 (Δ −0,00035, IC 95 % [−0,00057; −0,00014]). Las probabilidades mejoran de verdad.
- **Por moneda:**
  - ETH: de 27,1 a 45,5 señales por día (55,96 % → 55,90 %), ΔG +177,8;
  - BTC: de 12,9 a 27,9 por día (56,49 % → 55,99 %), ΔG +131,0.
- **Horario del usuario:** de 5,5 a 10,3 señales por día (56,1 % → 56,2 %).
- **Umbrales del gran bot:** con p ≥ 0,57, 31,6 por día con 57,0 % (EV +0,039); con p ≥ 0,60, 6,6 por día con 56,9 %.
- **«Acuerdo»** (la base solo cuando la otra moneda apunta igual): 33,5 por día con 56,3 %.
- **Coeficientes:** todas las opiniones pesan a favor, y los pesos cambian de mes a mes.
  - Para ETH pesan más ETH a 3 min (0,5–0,8), SOL a 3 min (0,3–0,6), la opinión propia y BTC.
  - Para BTC, la propia (0,4–0,9), BTC a 3 min y SOL a 3 min.

**Consecuencia (la fijada):** se pre-registra la confirmación con el metamodelo congelado (Estudio 64).

## Estudio 64 — confirmación del gran bot con datos nuevos (pre-registro, 2026-11-11, ANTES de entrenar el modelo congelado de SOL, de ajustar el metamodelo congelado y de calcular ninguna opinión posterior al 2026-10-25)

**Piezas congeladas:**
- **opiniones**: los modelos congelados que ya existen:
  - OKX 5 min ETHUSDT-okx5-2fffa5 y BTCUSDT-okx5-da65c6 (opinión propia y de la otra moneda);
  - BTC 1 min BTCUSDT-anticipada-k50-L10-35b764;
  - blitz BTC BTCUSDT-blitz3-compuesto-0f8694;
  - blitz ETH ETHUSDT-blitz3-compuesto-5d7319.
- **SOL a 3 min:** como no tiene modelo congelado, se entrena **una sola vez** con la receta de los Estudios 51 y 53 y
  los 12 meses que terminan el 2026-10-25 (`tbot blitz entrenar --sol`). El SHA-256 queda en
  `config/senal_blitz_sol.json`.
- **Metamodelo:** la regresión logística del Estudio 63, por moneda, ajustada **una vez** con todas las filas de
  desarrollo (2025-09-01 → 2026-10-25). Los coeficientes quedan en `config/gran_bot_okx5.json`.

**Datos:**
- todas las ventanas de 5 min de ETH y BTC desde el 2026-10-26;
- las seis opiniones de cada minuto de decisión las calcula el registro diario con los modelos congelados, en
  `results/registro/gran5/`, sellado hasta el 2027-01-19;
- resultado: el oficial de OKX cuando se tiene (registro y `results/okx_dentro/`); si no, el reconstruido del
  Estudio 54.

**Regla de operar (las dos versiones):** p − 0,5312 ≥ 0,02. Gana +0,4688 y pierde −0,5312.
- **gran bot:** la probabilidad del metamodelo congelado;
- **base:** la opinión propia congelada.

**Hipótesis H64 (ETH y BTC juntos):** el gran bot gana y mejora a la base.

**Criterios (todos, en cada mirada):**
1. ganancia total del gran bot > 0: su cuantil α en 10 000 remuestreos por semanas ISO (semilla 64) es mayor que 0;
2. ΔG = ganancia del gran bot − la de la base > 0: su cuantil α en remuestreos pareados por semanas es mayor que 0;
3. ≥ 300 operaciones del gran bot.

**Dos miradas, cada una una sola vez (Bonferroni, total 0,05):**
- **enero:** ventanas del 2026-10-26 al 2027-01-18, α = 0,01, desde el 2027-01-19;
- **abril:** hasta el 2027-04-26, α = 0,04, desde el 2027-04-27, y solo si enero no pasó.

Antes de calcular se comprueba que estén todos los días (ítem 54).

**Informativo:** por moneda; con p ≥ 0,57; horario del usuario; solo filas con resultado oficial.

**Potencia** (escalando el desarrollo: ΔG ≈ +26 por mes, desviación ≈ 73 en 12 meses):
- enero: ΔG ≈ +72 ± 35, potencia ~40 %;
- abril: ΔG ≈ +154 ± 52, potencia ~90 %. La mirada principal es la de abril.

**Consecuencia:**
- **si pasa:** el modo de práctica usa el gran bot en lugar de la opinión propia, siempre sin dinero real sin
  autorización expresa;
- **si no pasa:** se queda la opinión propia.

## Estudio 65 — gran bot ampliado: cuatro opiniones más (ETH, SOL, XRP y DOGE a 1 min) (pre-registro, 2026-11-12, ANTES de combinar estas opiniones)

**Por qué.** El Estudio 63 mostró que sumar opiniones de otras monedas casi duplica las señales sin bajar el acierto.
El Estudio 26 dejó predicciones fuera de muestra, mes a mes, del 2025-09 al 2026-10-25, para cuatro monedas más con
la receta H16b. Se calculan con información hasta el segundo 49 de la vela de decisión y predicen la vela siguiente
de Binance:
- `data/processed/estudio26/ETHUSDT/predicciones.parquet`;
- y lo mismo para SOLUSDT, XRPUSDT y DOGEUSDT.

**Diseño:** el mismo del Estudio 63 (metamodelo logístico por moneda, mes a mes solo con el pasado, meses de prueba
2025-11 → 2026-10-25, misma regla de operar), con 10 opiniones: las 6 del 63 más `e26_eth`, `e26_sol`, `e26_xrp` y
`e26_doge`.
- **Comparación:** contra el gran bot de 6 opiniones, recalculado en las mismas filas (las que tienen las 10).

**Hipótesis H65 (ETH y BTC juntos, α = 0,05):** la ganancia total del gran bot de 10 opiniones supera a la del de 6.

**Criterios (todos):**
1. el cuantil 5 % de ΔG en 10 000 remuestreos pareados por semanas ISO (semilla 65) es mayor que 0;
2. ≥ 300 operaciones.

**Informativo:** Δ log-loss; por moneda; coeficientes; comparación con la base.

**Consecuencia:**
- **si pasa:** se pre-registra aparte su confirmación (Estudio 66), con modelos congelados de 1 min para SOL, XRP y
  DOGE entrenados una vez con datos hasta el 2026-10-25. El Estudio 64 sigue igual;
- **si no pasa:** el gran bot se queda con 6 opiniones.

### Resultado del Estudio 65 (2026-11-12, aplicado mecánicamente): NO PASA

| | Operaciones por día | Acierto | Ganancia total |
|---|---|---|---|
| Gran bot de 6 opiniones | 73,3 | 55,94 % | +740,8 |
| Gran bot de 10 opiniones | 81,0 | 55,97 % | +827,8 |

- **H65 NO PASA:** ΔG = +87,0. El cuantil 5 % es −8,0, y el 6,7 % de los remuestreos quedan ≤ 0. La log-loss casi
  no cambia (−0,000008).
- **Por moneda (informativo):** ETH +82,7 (49,4 por día con 56,15 %, frente a 45,5 con 55,91 %); BTC +4,3.
- **Consecuencia (la fijada):** el gran bot se queda con 6 opiniones. Que ETH mejore con las opiniones de 1 min de
  otras monedas es solo una pista, para un estudio nuevo con datos nuevos.

## Estudios 66 y 67 — el gran bot en otros contratos: blitz de BTC de IQ Option y OKX a 15 min (pre-registro, 2026-11-12, ANTES de combinar estas opiniones)

Misma idea y mismo método que el Estudio 63:
- metamodelo logístico mes a mes, solo con el pasado, desde el 2025-09-01 hasta 10 min antes del mes de prueba;
- meses de prueba 2025-11 → 2026-10-25;
- logits recortados a [0,01; 0,99];
- las opiniones son predicciones fuera de muestra ya guardadas, calculadas con información hasta el segundo 49 de la
  vela de decisión.

**Estudio 66 — blitz de BTC de IQ Option (3 min, pago 86 %).**
- **Filas:** todas las velas (decisión en el segundo 50).
- **Ocho opiniones:**
  - p42 (propia, Estudio 42);
  - p51 y p53 (ETH y SOL a 3 min);
  - p20 (BTC 1 min);
  - e26_eth, e26_sol, e26_xrp y e26_doge (1 min, Estudio 26).
- **Etiqueta:** la del Estudio 42 (compuesto de 3 bolsas, 3 min). El metamodelo se ajusta sin los empates.
- **Regla de operar:** la del Estudio 42 (EV con pago 0,86 y reembolso del empate, con el q de cada fila, ≥ 0,02).
  Gana +0,86, pierde −1 y el empate da 0.
- **Base:** p42 sola.
- **H66 (α = 0,05):** la ganancia total del gran bot del blitz supera a la de la base.

**Estudio 67 — OKX a 15 min (ETH y BTC).**
- **Filas:** los minutos de decisión de 15 min.
- **Ocho opiniones:**
  - la propia de 15 min y la de la otra moneda a 15 min (Estudio 54);
  - la propia de 5 min y la de la otra moneda a 5 min (la ventana de 5 min empieza a la misma hora);
  - p20, p42, p51 y p53.
- **Etiqueta:** la del Estudio 54 a 15 min.
- **Regla de operar:** p − 0,5312 ≥ 0,02.
- **Base:** la propia de 15 min.
- **H67 (ETH y BTC juntos, α = 0,05):** la ganancia total del gran bot de 15 min supera a la de la base.

**Criterios (cada uno, todos):**
1. el cuantil 5 % de ΔG en 10 000 remuestreos pareados por semanas ISO (semillas 66 y 67) es mayor que 0;
2. ≥ 300 operaciones del gran bot.

Son estudios distintos con contratos distintos, así que no se corrige entre ellos.

**Informativo:** acierto y señales por día; Δ log-loss; coeficientes; horario del usuario.

**Consecuencia:** si pasan, se pre-registra su confirmación con piezas congeladas. Si no, se quedan las opiniones
propias.

### Resultados de los Estudios 66 y 67 (2026-11-12, aplicados mecánicamente): los dos PASAN el desarrollo

**Estudio 66, blitz de BTC de IQ Option (3 min, pago 86 %):**

| | Operaciones por día | Acierto sin empates | EV por operación | Ganancia total |
|---|---|---|---|---|
| Base (p42) | 36,0 | 55,34 % | +0,029 | +378,4 |
| **Gran bot del blitz** | **77,0** | **55,33 %** | +0,029 | **+802,1** |

- ΔG +423,7, cuantil 5 % +149,9 (p del bootstrap 0,006): **H66 PASA**.
- Log-loss sin empates: 0,69269 → 0,69238.
- Horario del usuario: de 4,4 a 10,2 por día (56,7 % → 56,3 %).
- Coeficientes de 2026-10: propia 0,40, ETH 1 min 0,32, BTC 1 min 0,25, ETH 3 min 0,21, SOL 3 min 0,19, XRP 1 min
  0,13; SOL y DOGE a 1 min ≈ 0.

**Estudio 67, OKX 15 min (ETH y BTC):**

| | Operaciones por día | Acierto | EV por operación | Ganancia total |
|---|---|---|---|---|
| Base (propia de 15 min) | 13,9 | 56,89 % | +0,038 | +187,7 |
| **Gran bot de 15 min** | **50,5** | **55,79 %** | +0,027 | **+484,1** |

- ΔG +296,4, cuantil 5 % +159,3: **H67 PASA**.
- Log-loss: 0,69169 → 0,69156.
- Por moneda: ETH de 8,7 a 25,6 por día y BTC de 5,2 a 25,0.
- Horario del usuario: de 1,9 a 7,3 por día (58,1 % → 56,0 %).

**Consecuencia (la fijada):** se pre-registran sus confirmaciones con piezas congeladas (Estudios 68 y 69).

## Estudios 68 y 69 — confirmación del gran bot del blitz de BTC y del gran bot de OKX 15 min (pre-registro, 2026-11-12, ANTES de entrenar los modelos congelados de 1 min de SOL, XRP y DOGE, de ajustar los metamodelos congelados y de calcular ninguna opinión posterior al 2026-10-25)

**Piezas congeladas comunes:** las de los Estudios 55, 60 y 64:
- OKX 5 min ETH y BTC;
- OKX 15 min ETH y BTC;
- BTC 1 min (H16b);
- blitz BTC, ETH y SOL a 3 min.

**Nuevas, que se entrenan una sola vez:**
- **ETH 1 min:** el modelo congelado del Estudio 35 (ETHUSDT-anticipada-k50-L10-02b1e4).
- **SOL, XRP y DOGE a 1 min:** la receta del Estudio 35, con los 12 meses que terminan el 2026-10-25 y las velas del
  Estudio 26 (`tbot senal entrenar --moneda SOLUSDT|XRPUSDT|DOGEUSDT`). Sus SHA-256 quedan en
  `config/senal_anticipada_<moneda>.json`.
- **Metamodelos:** el del Estudio 66 (blitz, 8 opiniones) y el del 67 (OKX 15 min, 8 opiniones). Se ajustan **una
  vez** con todas sus filas de desarrollo (2025-09-01 → 2026-10-25) y quedan en `config/gran_bot_blitz.json` y
  `config/gran_bot_okx15.json`.

**Registro diario (sellado hasta el 2027-01-19), desde el 2026-10-26:**
- `results/registro/granblitz/`: cada vela donde opera el gran bot del blitz o la base, con las opiniones, la p de
  cada uno, el q y el resultado. El resultado es el compuesto de 3 bolsas a 3 min, como en el Estudio 44.
- `results/registro/gran15/`: todas las ventanas de 15 min de ETH y BTC, con el resultado oficial de OKX o, si no
  está, el reconstruido (media de 60 s).

**Reglas de operar:**
- **blitz:** la del Estudio 44 (EV con pago 0,86 y el q del modelo congelado ≥ 0,02). Gana +0,86, pierde −1 y el
  empate da 0;
- **OKX 15 min:** p − 0,5312 ≥ 0,02.

**Hipótesis (cada una sobre su contrato; para OKX, ETH y BTC juntos):**
- **H68:** el gran bot del blitz gana y mejora a p42 sola;
- **H69:** el gran bot de 15 min gana y mejora a la opinión propia de 15 min.

**Criterios (cada una, todos, como el Estudio 64):**
1. el cuantil α de la ganancia total del gran bot (10 000 remuestreos por semanas ISO) es mayor que 0;
2. el cuantil α de ΔG frente a la base (remuestreos pareados) es mayor que 0;
3. ≥ 300 operaciones del gran bot.

**Dos miradas, cada una una sola vez:**
- **enero:** ventanas del 2026-10-26 al 2027-01-18, α = 0,01, desde el 2027-01-19;
- **abril:** hasta el 2027-04-26, α = 0,04, solo si enero no pasó.

Semillas 68 y 69. Antes se comprueba que estén todos los días.

**Consecuencia:**
- **si pasan:** el modo de práctica del blitz (IQ Option, solo demo) y el de OKX 15 min usan su gran bot;
- **si no:** se quedan las opiniones propias.

**Enmienda al Estudio 68 (2026-11-12, antes de calcular ninguna opinión posterior al 2026-10-25).** La receta del
Estudio 35 mide «sube o baja» con el tic de BTC (0,01). Con XRP y DOGE eso convierte casi todo en empate. Los modelos
quedaron con 30 399 y 24 filas de ajuste (registro de errores 58).
- Se borraron sin usarlos y se reentrenaron **una sola vez** con el tic de cada moneda (XRP 0,0001; DOGE 0,00001). Es
  la etiqueta del Estudio 26, de donde salen las opiniones que aprendió el metamodelo.
- SOL y ETH no cambian: su tic es 0,01, la misma etiqueta.
- El metamodelo del blitz se volvió a congelar con los mismos coeficientes y la cita de los modelos correctos.

**Nota de procedimiento del Estudio 69 (2026-12-12, rutina; ANTES de escribir su evaluador y sin abrir
`results/registro/gran15/`, sellado hasta el 2027-01-19).** El pre-registro dice «criterios como el Estudio 64»; el
evaluador (`tbot research study69 --mirada enero|abril`) usa por eso el MISMO código que el 64 (`study64.cargar`,
`study64.dias_faltantes` y `study64.evaluar`). Lo que el pre-registro no fija, elegido así:
- **cuantil α unilateral** de la ganancia y de ΔG (el pre-registro dice «el cuantil α», como el 64), α = 0,01 en enero
  y 0,04 en abril;
- **semilla 69** para la ganancia total y **70** para ΔG (la misma convención que el 64 con 64/65);
- **costo exacto** 0,52 + 0,045·0,52·0,48 = 0,531232 (el «0,5312» del texto es ese número redondeado; mismo código
  que el 63–67): se opera si p_dir − 0,531232 ≥ 0,02;
- **filas:** ventanas con `resultado` ±1 (el empate o sin resultado no cuentan), sin duplicados por moneda e
  instrumento, ventana en [2026-10-26, fin de la mirada);
- **informativo** (no decide): el mismo que el 64 (por moneda, p ≥ 0,57, horario del usuario 2–6 UTC, solo resultado
  oficial). Los días perdidos (regla mecánica) cuentan como registrados y sin señales;
- **códigos de salida** como el resto de las miradas: «todavía no» (días sin registrar, falta la mirada de enero) → 3;
  antes de la fecha, «ya se evaluó» o «ya pasó en enero» → error.
Ningún criterio de aprobación cambia.

**Nota de procedimiento del Estudio 68 (2026-12-14, rutina; ANTES de escribir su evaluador y sin abrir
`results/registro/granblitz/`, sellado hasta el 2027-01-19).** Cubre H68 y H68-ab (enmienda del 2026-11-15, «Enmienda 2
al Estudio 44 y enmiendas a los Estudios 46 y 68»). El evaluador (`tbot research study68 --mirada enero|abril`) usa
los mismos criterios y el mismo remuestreo que el 64 (`study63._boot_semanas`). Lo que el pre-registro no fija,
elegido así:
- **cuantil α unilateral** de la ganancia total del gran bot y de ΔG (gran bot − p42, pareado por fila), 10 000
  remuestreos por semanas ISO; α = 0,01 en enero y 0,04 en abril; **semilla 68** para la ganancia y **69** para ΔG
  (la convención del 64: semilla + 1), en H68 y en H68-ab;
- **quién opera:** las marcas `senal_gran` y `senal_base` que escribió el registro (`gran_bot.filas_blitz`: EV con
  pago 0,86, empate reembolsado y el q del modelo congelado ≥ 0,02, calculado con las p EXACTAS). No se recalcula con
  las p redondeadas a 5 decimales que guarda el registro (registro de errores, ítem 67). Informativo: cuántas filas
  cambiarían de marca si se recalculara con las redondeadas;
- **lado:** CALL si p ≥ 0,5 (como `filas_blitz` y `study66.politica`); **ganancia:** +0,86 si el lado coincide con el
  `resultado` (compuesto de 3 bolsas a 3 min), −1 si no, 0 si `resultado` = 0 (empate);
- **filas:** `vela` en [2026-10-26, fin de la mirada), sin duplicados por vela (se queda la primera). Las filas sin
  `resultado` no cuentan y se informan (`sin_resultado`, del gran bot y de la base). El registro solo guarda velas
  donde opera alguno de los dos; las demás valen 0 para ambos, así que la suma y ΔG no cambian;
- **H68-ab:** las mismas filas con `horario_iq.abierto_vec` (compra en t + 1 min y vencimiento en t + 4 min dentro del
  horario) y el horario de `config/horario_iq_blitz.json` tal como esté el día de la evaluación (congelado desde el
  2027-01-12; si no existe, el prudente);
- **miradas, por hipótesis (como el Estudio 72):** enero evalúa H68 y H68-ab; abril, solo las que no pasaron en enero;
  si las dos pasaron, abril sale con error («no hay más miradas»); abril sin el informe de enero → código 3;
- **veredicto de cada una:** PASA / «sigue hasta abril» (en enero) / «SIN CONCLUSIÓN (menos de 300 operaciones)» /
  NO PASA. El informe dice además si se cumple la consecuencia práctica (H68 **y** H68-ab aprobadas, en cualquier
  mirada: usar el gran bot en lugar de p42 en la práctica del blitz, solo demo);
- **informativo** (no decide): horas cerradas (lo mismo fuera del horario), por día de la semana (UTC), viernes de
  17:00 a 22:00 de Bogotá (velas de decisión del viernes 22:00 al sábado 02:59 UTC), la primera hora tras la apertura
  semanal del horario congelado (compra en [apertura, apertura + 60 min)) y el horario del usuario (02–06 UTC);
- **días:** antes se comprueba que estén todos los días de `granblitz` (los declarados perdidos por la regla mecánica
  cuentan como registrados y sin señales, no se leen y el informe los lista); códigos de salida como el resto de las
  miradas: «todavía no» → 3; antes de la fecha, «ya se evaluó» o «no hay más miradas» → error.
Ningún criterio de aprobación cambia.


## Estudio 70 — margen 0 los sábados y domingos (UTC) en el gran bot de OKX 5 min (pre-registro, 2026-11-15, ANTES de abrir `results/registro/gran5/`, sellado hasta el 2027-01-19, y de calcular ningún acierto posterior al 2026-10-25)

**Origen (desarrollo, *post hoc*).** Ronda de mejoras del 2026-11-15. Las cifras se recalcularon de forma
independiente con las predicciones fuera de muestra del Estudio 63: metamodelo mes a mes, solo con el pasado;
ventanas 2025-11-01 → 2026-10-25; `results/estudio63/predicciones.parquet`.
- Regla actual (p_dir − 0,5312 ≥ 0,02): 73,3 señales/día, 55,94 %, ganancia +740,7.
- El gran bot está bien calibrado el fin de semana y exagera entre semana. Pendiente de la logística de y sobre
  logit p: 1,11 el fin de semana y 0,68 entre semana.
- Operaciones «extra» del fin de semana (0 ≤ p_dir − 0,5312 < 0,02):
  - 11 051 operaciones, **55,18 %** [Wilson 54,25; 56,11], **+227,4**;
  - cuantil 5 % de 10 000 remuestreos por semanas ISO: +137,9 (1 %: +100,0);
  - 12 de 12 meses positivos;
  - ETH 55,9 % (+160,6); BTC 54,4 % (+66,8); sábado 55,6 %; domingo 54,8 %;
  - horario del usuario (02:00–05:59 UTC): 1 827 con 57,1 %.
- Control: la misma franja entre semana da 52,66 % (−110,4; 4 de 12 meses positivos).
- Réplica con otro modelo y en otro año: BTC 1 min (H16b, pago 85 %), verificación 2024-07 → 2025-08. La misma
  franja (0 ≤ EV < 0,02) el fin de semana: 9 468 operaciones, 55,62 % (equilibrio 54,05 %), +250,4, cuantil 5 %
  +123,7, 11 de 14 meses. Entre semana: 52,38 % (−345,7).
- Coincide con H5a del Estudio 5 (fin de semana 58,4 % frente a 53,2 % entre semana, descriptivo) y con su
  hipótesis H5b, pre-registrada en octubre y todavía sin evaluar.
- Con el metamodelo congelado aplicado a esas filas (en muestra, solo para contar): ~95 operaciones extra por día
  de fin de semana.

**Piezas congeladas (no cambian):**
- el metamodelo `config/gran_bot_okx5.json` del Estudio 64 (commit e04e832; SHA-256 6a8035d247bbb592…);
- sus seis opiniones: ETHUSDT-okx5-2fffa5, BTCUSDT-okx5-da65c6, BTCUSDT-anticipada-k50-L10-35b764,
  BTCUSDT-blitz3-compuesto-0f8694, ETHUSDT-blitz3-compuesto-5d7319 y SOLUSDT-blitz3-compuesto-675060;
- el costo 0,5312 (0,52 + comisión 0,045·0,52·0,48);
- el registro diario `gran5` tal como está. Ya guarda TODAS las ventanas, con p_gran, p_base y el resultado oficial
  o reconstruido, así que no se toca el código en vivo.

**Definiciones (fijas):**
- **fin de semana:** la ventana (campo `ventana`) empieza en sábado o domingo UTC, es decir, de viernes 19:00 a
  domingo 18:59 de Bogotá (la definición de H5b);
- **p_dir** = max(p_gran, 1 − p_gran); el lado es «Al alza» si p_gran ≥ 0,5;
- **regla actual (H64):** operar si p_dir − 0,5312 ≥ 0,02;
- **regla nueva:** el fin de semana, operar si p_dir − 0,5312 ≥ 0; de lunes a viernes, igual que hoy;
- **operaciones extra:** ventanas de fin de semana con 0 ≤ p_dir − 0,5312 < 0,02. Cada una gana +0,4688 o pierde
  −0,5312.

**Hipótesis H70 (ETH y BTC juntos):** la ganancia total de las operaciones extra es mayor que 0. Equivale a que la
regla nueva gane más que la actual.

**Criterios (todos, en cada mirada):**
1. el cuantil α de la suma, en 10 000 remuestreos de semanas ISO completas con reemplazo (semilla 70; la semana es
   la del inicio de la ventana), es mayor que 0;
2. hay ≥ 300 operaciones extra.

**Datos:** `results/registro/gran5/` desde el 2026-10-26. Solo filas con resultado ±1, sin duplicados por moneda e
instrumento, como en el Estudio 64. Antes de calcular se comprueba que no falte ningún día (ítem 54); si falta
alguno, no se evalúa.

**Dos miradas, cada una una sola vez (Bonferroni, total 0,05), como en el Estudio 64:**
- **enero:** ventanas del 2026-10-26 al 2027-01-18 (12 fines de semana); se evalúa desde el 2027-01-19 con α = 0,01;
- **abril:** ventanas hasta el 2027-04-26 (26 fines de semana); se evalúa desde el 2027-04-27 con α = 0,04, solo si
  enero no pasó.

**Informativo (no decide):**
- acierto de las extra con IC de Wilson frente a 53,12 %;
- por moneda, al alza y a la baja, sábado y domingo, y en el horario del usuario;
- solo filas con resultado oficial;
- la misma franja entre semana, como control (se espera ≤ 0);
- pendiente de calibración por régimen;
- cuando el Estudio 56 haga su mirada: las extra con el precio real del libro a −10 s, con costo
  P + 0,045·P·(1 − P).

**Potencia** (desarrollo: +4,4 por semana, desviación 7,7): enero ~35 % con el efecto completo y ~9 % con la
mitad; abril ~85 % y ~38 %. La mirada principal es la de abril.

**Riesgos que quedan escritos:**
- el borde es fino: en desarrollo, comprando a 0,53 las extra ganaban +117 y a 0,54, +7;
- el libro de ETH estuvo vacío 1,5 h el domingo 2026-11-08 (Estudio 56);
- por regresión a la media, hay que esperar menos que en desarrollo.

**Orden con el Estudio 71:** el 71 va detrás de este, en secuencia fija. El 70 no le cede α.

**Consecuencia:**
- **si pasan H70 y H64** (en la misma mirada o antes): el modo de práctica del gran bot de OKX 5 min usa margen 0
  los sábados y domingos UTC. En las operaciones extra solo compra si el lado cuesta ≤ 0,52;
- **si no pasa:** el margen sigue en 0,02 todos los días.
Siempre sin dinero real; nunca dinero real sin autorización expresa y específica del usuario.

## Estudio 71 — apoyo del gran bot de 15 min para el contrato de 5 min de OKX, de lunes a viernes (pre-registro, 2026-11-15, en el mismo commit que el Estudio 70, ANTES de abrir `results/registro/gran5/` y `results/registro/gran15/`, sellados hasta el 2027-01-19)

**Origen (desarrollo, *post hoc*; cifras recalculadas de forma independiente).** Predicciones fuera de muestra de los
Estudios 63 (5 min) y 67 (15 min; walk-forward regenerado, reproduce +484,1); ventanas 2025-11 → 2026-10-25. En
las ventanas de 5 min que empiezan a la misma hora que una de 15 min (minutos 0, 15, 30 y 45):
- de lunes a viernes, cuando el gran bot de 15 min da señal y el de 5 min apunta al mismo lado sin llegar al
  margen (0 ≤ p_dir5 − 0,5312 < 0,02):
  - 4 188 operaciones (unas 16 por día laborable), **55,06 %** [Wilson 53,55; 56,56], **+81,2**;
  - cuantil 5 % por semanas ISO +14,6; cuantil 1 % −13,1;
  - 10 de 12 meses positivos;
- control: la misma franja sin ese apoyo da 51,17 % (−73,4; 2 de 12 meses positivos);
- con la señal de 15 min de 5 y 10 min antes (2.ª y 3.ª ventana del bloque), el efecto se apaga (53,2 % y 52,0 %):
  es información que caduca;
- los dos gran bots nunca dieron señales opuestas en la misma ventana (0 casos);
- en el horario del usuario no aporta (53,4 %);
- comprando a 0,53: +39; a 0,54: −2.
Varias decisiones de diseño se tomaron mirando estos datos: por eso la potencia y el orden se fijan con prudencia.

**Piezas congeladas (no cambian):**
- `config/gran_bot_okx5.json` (Estudio 64);
- `config/gran_bot_okx15.json` (Estudio 69; commit 5063cfc; SHA-256 ee93275b43dd6786…);
- sus opiniones congeladas: ETHUSDT-okx15-6a2d32, BTCUSDT-okx15-765c4c y las seis del Estudio 64;
- costo 0,5312 y margen 0,02.
No se tocan los registros ni el código en vivo.

**Regla (congelada).** Se compra 1 contrato de 5 min cuando se cumple todo:
1. la ventana de 5 min empieza de lunes a viernes UTC, en el minuto 0, 15, 30 o 45;
2. el gran bot de 15 min de la misma moneda da señal en la ventana de 15 min que empieza a la misma hora:
   max(p15, 1 − p15) − 0,5312 ≥ 0,02 (campo `senal_gran` del registro `gran15`);
3. el gran bot de 5 min apunta al mismo lado: signo(p5 − 0,5) = signo(p15 − 0,5);
4. el de 5 min solo no llegaba al margen: 0 ≤ max(p5, 1 − p5) − 0,5312 < 0,02.
Gana +0,4688 o pierde −0,5312, con el resultado del contrato de 5 min (registro `gran5`).

**Hipótesis H71 (ETH y BTC juntos):** la ganancia total de esas operaciones es mayor que 0. Es la mejora frente al
gran bot de 5 min actual, que no las toma.

**Criterios (todos):**
1. el cuantil α de la suma, en 10 000 remuestreos de semanas ISO completas (semilla 71), es mayor que 0;
2. hay ≥ 300 operaciones.

**Orden y α (secuencia fija con el Estudio 70; no se reparte α).** En cada mirada, H71 solo se evalúa si H70 ya
pasó, en esa mirada o en la de enero. Entonces usa el α de esa mirada:
- **enero:** ventanas 2026-10-26 → 2027-01-18, desde el 2027-01-19, α = 0,01;
- **abril:** ventanas hasta el 2027-04-26, desde el 2027-04-27, α = 0,04, solo si H71 no pasó en enero.
Si H70 no pasa nunca, H71 queda «no evaluada».

**Datos:** `results/registro/gran5/` y `results/registro/gran15/`, unidos por inicio de ventana (`ventana`) y
moneda. Solo filas con resultado ±1 del contrato de 5 min. Antes de calcular se comprueba que no falte ningún día en
ninguno de los dos registros.

**Informativo:** la misma regla en la 2.ª y la 3.ª ventana del bloque (se espera ≈ 0); por moneda; horario del
usuario; solo resultado oficial; con el precio real del libro (Estudio 56), cuando haya hecho su mirada; cuántas
operaciones añade por día laborable.

**Potencia** (desarrollo: +1,6 por semana, desviación ≈ 5,6): enero ~8 % con el efecto completo; abril ~35 %. Lo más
probable en enero es «sin confirmar».

**Consecuencia:**
- **si pasan H71, H64 y H69:** el modo de práctica del gran bot de 5 min añade esta regla de lunes a viernes,
  comprando solo a ≤ 0,52 (a 0,53 la ventaja casi desaparece). Siempre sin dinero real;
- **si no pasa:** nada cambia.

## Enmienda 2 al Estudio 44 y enmiendas a los Estudios 46 y 68: el blitz de BTC se juzga también solo en el horario en que IQ Option lo abre (pre-registro, 2026-11-15, ANTES de abrir `results/registro/blitz/` y `results/registro/granblitz/`, sellados hasta el 2027-01-19)

**Motivo.** En IQ Option, el blitz de Bitcoin con precio real cierra el fin de semana y abre el domingo a las 22:00
de Bogotá (lunes 03:00 UTC). El fin de semana solo hay versiones OTC, que nunca se estudian ni se recomiendan.
H44a, H44c, H46 y H68 cuentan todas las velas, también las de horas en que la plataforma está cerrada.

**Desarrollo (*post hoc*, cifras recalculadas de forma independiente).** Predicciones fuera de muestra de los Estudios
42 y 66 (walk-forward regenerado, reproduce +802,1 y +378,4), 2025-11 → 2026-10-25, con cierre prudente el viernes
22:00 UTC (17:00 de Bogotá):

| | Horas abiertas | Horas cerradas |
|---|---|---|
| p42 (base) | ~31–33/día, 54,53 %, +113,9 | +264,5 |
| Gran bot del blitz | ~70–73/día, 54,54 %, +256,8 (cuantil 5 % por semanas ≈ +34 a +36) | +545,3 |

- Dos tercios de la ganancia de desarrollo vienen de horas en que IQ Option tiene cerrado el blitz con precio real.
- ΔG gran bot − p42 en horas abiertas: +142,9 (cuantil 5 % −78,9; p ≈ 0,15). En todas las horas era +424.
- El equilibrio del blitz es 53,76 %: en horas abiertas el borde es fino.

**Paso 0 (antes del 2027-01-12; sesión con Fredy, sin operar):** anotar en IQ Option el horario del activo
«Bitcoin» en Blitz, en hora de Bogotá: apertura del domingo, cierre del viernes y pausas diarias. Se congela en
`config/horario_iq_blitz.json` con commit fechado. Si no se confirma antes del 2027-01-12, queda el horario prudente:
lunes 03:00 UTC → viernes 22:00 UTC (domingo 22:00 → viernes 17:00 de Bogotá), sin pausas. Bogotá = UTC−5 todo el
año. El horario es un dato de la plataforma, no un corte elegido mirando resultados.
*Precisión (2026-12-25; notas comunes, 9):* los evaluadores comprueban la huella SHA-256 del horario congelado y lo
validan al leerlo. Si Fredy confirma el horario, el mismo commit fechado cambia el archivo y la huella fijada en el
código.

**Definición:** una vela de decisión t (campo `vela` de los registros) está «en horario abierto» si su contrato
entero cae dentro del horario congelado: la compra, al cierre de t (t + 1 min), y el vencimiento 3 min después
(t + 4 min).

**Hipótesis nuevas.** Mismos modelos congelados (BTCUSDT-blitz3-compuesto-0f8694; `config/gran_bot_blitz.json`,
SHA-256 43723c2b5f6a1986…), reglas de operar, datos, criterios, semillas y miradas que la hipótesis original. Solo
cambian las velas que cuentan:
- **H44a-ab:** H44a con las velas en horario abierto: ≥ 300 operaciones; p binomial unilateral < 0,025 frente a
  53,76 %; Wilson 95 % > 53,76 %. Una sola evaluación, después del 2027-01-18;
- **H44c-ab:** lo mismo con el precio IQ reconstruido (H44c);
- **H44b-ab:** H44b (decisión de 02:00 a 05:59 UTC) en horario abierto. Si no llega a 300 operaciones, se espera como
  en H44b, con un máximo de 6 meses;
- **H46-ab:** H46 (p ≥ 0,57) en horario abierto, con sus mismos criterios;
- **H68-ab:** los tres criterios de H68 con las velas en horario abierto (ganancia del gran bot del blitz > 0 y ΔG
  frente a p42 > 0 en el cuantil α de 10 000 remuestreos pareados por semanas ISO, semilla 68; ≥ 300 operaciones).
  Miradas de enero (α = 0,01) y abril (α = 0,04, solo si enero no pasó), como H68.

**Regla de decisión (intersección-unión; no se reparte α).** Cada consecuencia práctica para IQ Option exige que
pasen la hipótesis original **y** su versión «-ab», cada una con su α:
- seguir practicando el blitz en la demo: H44a, H44c, H44a-ab y H44c-ab;
- avisos en el horario del usuario: además, H44b y H44b-ab;
- filtro p ≥ 0,57: H46 y H46-ab;
- usar el gran bot del blitz en lugar de p42: H68 y H68-ab.
Las hipótesis originales se informan igual, como medida científica.

**Informativo:** las mismas cifras en horas cerradas; por día de la semana; el viernes de 17:00 a 22:00 de Bogotá,
aparte; la primera hora del lunes.

**Potencia** (escalando el desarrollo): H44a-ab ~10 %; H44b-ab ~27 % a los 6 meses; H46-ab ~20 %; H68-ab ~3 % en
enero y ~16 % en abril. Lo más probable es «sin confirmar en horario abierto», y eso es justo lo que hay que saber
antes de recomendar IQ Option.

**Consecuencia inmediata (no depende de ningún resultado):** el panel `/blitz` deja de avisar fuera del horario
congelado y muestra «IQ cerrado: no operar OTC». Nunca dinero real sin autorización expresa y específica.

**Nota de procedimiento de los Estudios 44 y 46 (2026-12-15, rutina; ANTES de escribir su evaluador y sin abrir
`results/registro/blitz/`, sellado hasta el 2027-01-19; ningún criterio de aprobación cambia).** Un solo código
(`research/study44.py`) evalúa H44a, H44b, H44c, H44a-ab, H44b-ab y H44c-ab (`tbot research study44`, salida
`results/estudio44/<H>.json`) y H46 y H46-ab (`tbot research study46`, salida `results/estudio46/<H>.json`), porque el
46 «se evalúa junto con el 44» con los mismos datos. Lo que los pre-registros no fijan con palabras se toma, tal cual,
del Estudio 52 (la misma receta con ETH; nota del 2026-12-08), que a su vez copia el desarrollo (Estudio 42,
`study20.evaluate`):
- **señales:** filas de `results/registro/blitz/` (leídas con `dias_perdidos.archivos`) con el modelo
  `BTCUSDT-blitz3-compuesto-0f8694` y `ev86` ≥ 0,02 (la política de H42a), vela ≥ 2026-10-26, sin duplicados por
  vela. H44b: la marca `horario_usuario` (vela de decisión de 02:00 a 05:59 UTC, hora exacta). H46: la marca `p057`
  (p de la dirección ≥ 0,57, sin redondeo). Las «-ab»: `horario_iq.abierto_vec` (compra en t + 1 min y vencimiento en
  t + 4 min dentro del horario) con `config/horario_iq_blitz.json` tal como esté el día de la evaluación (congelado
  desde el 2027-01-12; si no existe, el prudente);
- **operaciones (criterio 1):** señales con resultado «gana», «pierde» o «empate» (el empate se reembolsa y cuenta como
  operación, como en 42 y 52). Acierto, binomial exacta unilateral (p < 0,025) y Wilson bilateral 95 % sobre las que no
  empatan, frente a 1/1,86 = 53,76 %. H44a, H44b, H46 y sus «-ab» usan `resultado` (compuesto de 3 bolsas, el
  pre-registrado); H44c y H44c-ab usan `resultado_iq` (4 bolsas, pesos del Estudio 47) y solo las señales que lo
  tienen (los días sin Gate quedan fuera y se informan, nota del 2026-11-14). Las filas sin resultado no cuentan y se
  informan en `sin_resultado` (nota común 3);
- **muestra:** H44a, H44c, H44a-ab y H44c-ab: velas del 2026-10-26 al 2027-01-18, una sola vez desde el 2027-01-19;
  si no llegan a 300 operaciones, no pasan («SIN DATOS SUFICIENTES»), porque su pre-registro no prevé esperar.
  H44b, H44b-ab, H46 y H46-ab («se espera hasta llegar, con un máximo de 6 meses»): si el 2027-01-18 no hay 300
  operaciones, se añaden días enteros seguidos ya registrados hasta llegar, como mucho hasta el **2027-04-26** (6 meses
  desde el inicio de la muestra, la misma lectura que los Estudios 49 y 52); para fijar el final solo se CUENTAN
  operaciones (nunca si ganan); al tope se evalúa con lo que haya. Cada hipótesis se evalúa una sola vez, cuando su
  muestra está completa y registrada día por día; «todavía no» sale con código 3 y la orden sigue en la cola;
- **consecuencias (intersección-unión, como dice la Enmienda 2):** el informe de cada corrida dice cuáles se cumplen ya
  con los archivos existentes: practicar el blitz en la demo (H44a, H44c, H44a-ab y H44c-ab), avisos en el horario del
  usuario (además H44b y H44b-ab), filtro p ≥ 0,57 (H46 y H46-ab);
- **informativo** (no decide): CALL/PUT, horario del usuario y días sin Gate en todas; en las «-ab», además, las
  mismas cifras en horas cerradas, por día de la semana (UTC), el viernes de 17:00 a 22:00 de Bogotá (velas del
  viernes 22:00 al sábado 02:59 UTC) y la primera hora tras la apertura semanal (compra en [apertura, apertura + 60 min)),
  como el Estudio 68.

## Estudio 72 — capa de vetos: no seguir la tendencia de la última hora y no operar en la apertura de Nueva York (pre-registro, 2026-11-21, ANTES de abrir `results/registro/blitz/` y `results/registro/gran15/`, sellados hasta el 2027-01-19)

**Origen.** Investigación del prompt de datos alternativos del usuario (2026-11-15 → 11-21; informe en
docs/11). Las redes, el posicionamiento de la multitud y las noticias dieron SIN SEÑAL. Al medir las lógicas de las
comunidades apareció lo contrario de «la tendencia es tu amiga»: a 5–15 min, la tendencia de 60 min continúa solo
el 47–49 % de las veces. Nuestras señales que van a favor de esa tendencia aciertan menos.

Las cifras son *post hoc*, con predicciones de desarrollo ≤ 2026-10-25. Se recalcularon con código propio,
independiente del agente que las propuso:
- **Blitz con p42** (Estudio 42), en las horas en que IQ Option abre el blitz real (horario prudente congelado,
  enmienda del 2026-11-15), 2025-11 → 2026-10:
  - sin veto: 7 979 operaciones, 54,53 %, ganancia +113,9;
  - D1 (señal a favor de la tendencia de 60 min): 1 086 vetadas, 48,6 %, EV −0,096. Dentro de cada tercil de
    confianza, 47,5–50,1 % frente a 54,5–56,9 %. En una logística del acierto con logit(p_dir), el coeficiente de D1
    es −0,27 (z −4,1): no es «poca confianza». Con la tendencia del compuesto de IQ da lo mismo (coincide 99,7 %);
  - D2 (apertura de Nueva York, 9:30–10:59 ET): 741 vetadas, 50,3 %, EV −0,064;
  - **D1 o D2:** 1 722 vetadas (21,6 %), 49,6 %, EV −0,078, suma −133,6; cuantil 95 % de la suma por semanas
    −59,2 (p ≈ 0,001); peores en 12 de 12 meses. Con el veto: 6 257 operaciones, **55,89 %**, ganancia +247,4.
- **Gran bot de OKX 15 min** (Estudio 67, regenerado; control +484,1): D1 o D2 veta 3 273 (18 %), con 51,3 % y EV
  −0,018; suma −58,7 (p ≈ 0,044); peores en 11 de 12 meses.
- **No sirve:**
  - gran bot de OKX 5 min: +6,5 (p ≈ 0,42);
  - BTC 1 min: D1 no aplica, las señales a favor de la tendencia son iguales o mejores; D2 da +18,6 (p ≈ 0,17), y
    +18,2 en 2024-07 → 2025-08.
- **Gran bot del blitz en horas abiertas (informativo):** D1 o D2 +96,5 (p ≈ 0,068); D2 sola +119,1 (p ≈ 0,009);
  D1 sola +15,3.
- **Mecanismo:**
  - D1: a minutos domina la reversión, y el modelo sigue confiado cuando apuesta a que la tendencia continúa.
  - D2: la apertura de la bolsa de EE. UU. trae flujos (ETF, institucionales) que nuestras variables de microestructura
    de Binance no ven. El «desplome de las 10» como dirección NO existe: las ventanas bajan el 49,5–50,4 %.
- **Advertencia:**
  - el agente hizo ~110 comparaciones y aquí se eligieron 2 contratos de 4, después de mirar los datos;
  - lo único que vale es la confirmación con datos nuevos.

**Reglas (congeladas):**
- **vela de decisión t:** para el blitz, el campo `vela` del registro; para OKX 15 min, el inicio de la ventana
  menos 1 min;
- **tendencia de 60 min:** tend60(t) = signo(ln C[t−1] − ln C[t−61]), donde C es el cierre de 1 min del contado de
  Binance de la moneda (BTCUSDT o ETHUSDT; archivos diarios públicos de data.binance.vision);
- **lado:** +1 si la señal es al alza (CALL, «Al alza»), −1 si es a la baja;
- **D1:** veto si tend60 ≠ 0 y lado = tend60;
- **D2:** veto si el inicio del contrato, T0 = t + 1 min, cae de lunes a viernes entre las 9:30 y las 10:59 de Nueva
  York (America/New_York, con horario de verano);
- **veto** = D1 o D2.

**Hipótesis:**
- **H72a:** blitz de BTC con el p42 congelado (registro `blitz`, modelo BTCUSDT-blitz3-compuesto-0f8694, política
  de H42a, resultado de H44a con 3 bolsas), solo velas en horario abierto de IQ (`config/horario_iq_blitz.json`,
  congelado el 2027-01-12). La suma de la ganancia de las señales vetadas es < 0. Cada una vale +0,86 si gana, −1 si
  pierde y 0 si empata.
- **H72b:** gran bot de OKX 15 min (registro `gran15`, filas con `senal_gran` = true y resultado ±1). La suma de la
  ganancia de las señales vetadas es < 0. Cada una vale +0,4688 o −0,5312.
Que esa suma sea negativa equivale a que quitar las vetadas sube la ganancia total.

**Criterios (cada hipótesis):**
1. p < α_H, donde p es la fracción de 10 000 remuestreos de semanas ISO completas (semilla 72; semana de la vela
   de decisión) en que la suma de lo vetado es ≥ 0;
2. hay ≥ 100 señales vetadas. Si no se llega a 100, esa mirada es «sin conclusión» para esa hipótesis.

**Tres miradas, cada una una sola vez (Bonferroni entre miradas, total 0,05):**
- **enero:** señales 2026-10-26 → 2027-01-18; desde el 2027-01-19; α = 0,01;
- **abril:** señales hasta el 2027-04-26; desde el 2027-04-27; α = 0,02;
- **julio:** señales hasta el 2027-07-26; desde el 2027-07-27; α = 0,02.
En cada mirada se evalúan solo las hipótesis que aún no pasaron, con Holm entre ellas: la de menor p contra α/m (m
= hipótesis pendientes) y la siguiente contra α/(m − 1). Antes de calcular se comprueba que no falte ningún día en
los registros usados.

**Potencia (realista).** En el registro hay muchas menos señales que en desarrollo: el p42 da ~9 al día frente a 36,
y gran15 ~28 frente a 50 (conteos sin aciertos, 2026-10-26 → 11-13).
- H72a: ~100 vetadas en enero, ~220 en abril y ~330 en julio; potencia ~5 %, ~20 % y ~30 %.
- H72b: potencia ~15–25 % en abril y julio.
Lo más probable es «sin confirmar». Si el mercado se mueve más, habrá más señales y más potencia.

**Informativo (no decide):**
- D1 y D2 por separado;
- el gran bot del blitz en horario abierto;
- gran5;
- BTC 1 min (H16b), solo D2;
- el horario del usuario (02:00–05:59 UTC);
- la tendencia con el compuesto de IQ.

**Consecuencia:**
- **si pasa H72a** (y pasaron H44a y H44a-ab): el modo de práctica del blitz deja de avisar las señales vetadas y
  dice por qué («a favor de la tendencia de 1 h» o «apertura de Nueva York»);
- **si pasa H72b** (y pasó H69): lo mismo en el gran bot de OKX 15 min;
- **si no:** nada cambia.
Siempre sin dinero real; nunca dinero real sin autorización expresa y específica del usuario.

## Estudio 73 — ¿es más predecible el largo plazo? «Pongo 100 y suben o bajan con el precio» (pre-registro, 2026-12-26, ANTES de descargar ningún precio diario y de calcular nada con este diseño)

**Origen.** Fredy (2026-12-26): le dijeron que el largo plazo es más fácil de predecir: se invierten, por ejemplo, 100;
si el precio sube se va ganando y, si baja, el monto va bajando «hasta que quede en 0». Pide analizarlo.

**Qué es y qué no.** Un estudio descriptivo y de una sola corrida. No busca una señal para el bot, no cambia nada de las
confirmaciones y no usa datos posteriores al 2026-10-25. Lo general ya se conoce por la literatura (las acciones de EE.
UU. suben en unos tres de cada cuatro años; las divisas no tienen esa tendencia), así que no son hipótesis a ciegas. Lo
que aporta es medir todo con la misma regla, también en un mercado que salió mal (Japón) y con multiplicador.

**Datos.** Precio diario público de Yahoo Finance, desde el primer día disponible hasta el 2026-10-25. Al escribir esto
solo se han mirado la primera y la última fecha y el número de filas:
- acciones (5 índices): S&P 500 (`^GSPC`, 1927-12-30), Nasdaq Composite (`^IXIC`, 1971-02-05), Nikkei 225 (`^N225`,
  1965-01-05), FTSE 100 (`^FTSE`, 1984-01-03) y DAX (`^GDAXI`, 1987-12-30; ya incluye dividendos);
- informativo: S&P 500 con dividendos (`^SP500TR`, 1988-01-04);
- oro (`GC=F`, 2000-08-30);
- divisas: EUR/USD y GBP/USD (`EURUSD=X`, `GBPUSD=X`, 2003-12-01) y USD/JPY (`JPY=X`, 1996-10-30);
- cripto: BTC/USD (`BTC-USD`, 2014-09-17) y ETH/USD (`ETH-USD`, 2017-11-09).
Se quitan las filas sin cierre. En divisas se quita además un cierre que se aleje más de 10 % del anterior y del
siguiente hacia el mismo lado (dato erróneo; se informa cuántos), y no se usan los mínimos del día, que en esa fuente
traen precios falsos: solo cierres.

**Medidas.**
1. **¿Termina arriba?** Para cada día de compra (al cierre) y cada plazo (día siguiente, 1 semana, 1 mes, 3 meses, 1, 3,
   5, 10 y 20 años de calendario; se vende al último cierre hasta esa fecha), porcentaje de compras que acaban por encima
   del precio de compra. Solo plazos que quepan al menos 3 veces seguidas en la historia del activo; se informa cuántas
   caben, porque las compras de días vecinos son casi la misma. Intervalo del 95 % a 1 mes y a 1, 5 y 10 años:
   remuestreo circular de los rendimientos diarios en bloques de un año, 1 000 repeticiones, semilla 73.
2. **¿Qué pasa con los 100?** Mediana, percentiles 10 y 90 y peor caso (con su fecha) en cada plazo; mayor caída desde
   un máximo y el tiempo más largo hasta recuperarlo, en toda la historia.
3. **¿Cuándo llegan a 0?** Con multiplicador L = 1, 2, 5, 10, 20, 50 y 100, porcentaje de compras en que el precio cae
   1/L o más desde el de compra dentro de 1 semana, 1 mes y 1 año (con el mínimo de cada día; en divisas, con los
   cierres). No incluye el costo de mantener la posición, que lo empeora: es un mínimo.
4. **¿Se puede predecir?** Al cierre de cada mes, dos reglas de la literatura, sin ajustar nada: (a) «sube» si el cierre
   supera la media de los últimos 10 cierres de mes (Faber, 2007); (b) «sube» si supera el cierre de 12 meses antes
   (Moskowitz, Ooi y Pedersen, 2012). Se compara su acierto sobre el mes siguiente con el de decir siempre «sube», y el
   capital de estar dentro solo cuando la regla dice «sube» (fuera, 0 %; 0,1 % por cada cambio) con comprar y mantener.
5. **¿Cuánto se tarda en comprobar a un predictor?** Número de apuestas independientes para demostrar, con 95 % de
   confianza (una cola) y 80 % de potencia, (a) el 57,6 % de BTC a 1 min frente a su equilibrio de 54,05 % y (b) un
   predictor a 1 año que acierte 80 % frente a decir siempre «sube» en el S&P 500.

**Lecturas mecánicas (fijadas antes de calcular):**
- **L1, «a más plazo, más veces arriba» (acciones):** se cumple si en al menos 4 de los 5 índices el porcentaje de la
  medida 1 crece del día siguiente a 1 mes, de 1 mes a 1 año y de 1 año a 10 años.
- **L2, «en divisas, no»:** se cumple si en los 3 pares el porcentaje a 1 año está entre 35 % y 65 %.
- **L3, «con multiplicador, esperar no salva»:** se cumple si, a 1 año, más de la mitad de las compras llega a 0 en BTC
  con L = 10 y en el S&P 500 con L = 20.
- **L4, «las reglas conocidas no predicen mejor que decir siempre "sube"»:** se cumple si en al menos 6 de los 8 activos
  que no son divisas (5 índices, oro, BTC y ETH) ninguna de las dos reglas acierta más el mes siguiente que «siempre
  sube».

**Consecuencia.** Ninguna señal ni operación. Sirve para responderle a Fredy con cifras y, solo si lo pide, para llevar
una cartera simulada. No es una recomendación de inversión. Se añadirá a docs/06 y docs/10.

### Resultado del Estudio 73 (2026-12-26; código dd1c98a, una sola corrida, `results/estudio73/resultado.json`; aplicado mecánicamente): se cumplen L1, L2, L3 y L4

**1. ¿Termina arriba?** Porcentaje de los días de compra; entre corchetes, el intervalo del 95 %.

| Activo (desde) | 1 día | 1 mes | 1 año | 5 años | 10 años | caben 10 años |
|---|---|---|---|---|---|---|
| S&P 500 (1927) | 52 | 60 | 70 [60–76] | 80 | 89 [61–99] | 9 |
| Nasdaq Composite (1971) | 56 | 62 | 76 [62–84] | 87 | 95 [64–100] | 5 |
| Nikkei 225 (Japón) (1965) | 52 | 58 | 65 [53–75] | 69 | 69 [53–100] | 6 |
| FTSE 100 (Reino Unido) (1984) | 53 | 59 | 72 [58–83] | 79 | 91 [56–100] | 4 |
| DAX (Alemania) (1987) | 53 | 60 | 70 [57–84] | 83 | 94 [55–100] | 3 |
| S&P 500 con dividendos (1988) | 54 | 65 | 83 [69–92] | 87 | 93 [78–100] | 3 |
| Oro (2000) | 53 | 57 | 76 [57–88] | 82 | — | — |
| EUR/USD (2003) | 50 | 49 | 51 [33–69] | 34 | — | — |
| GBP/USD (2003) | 50 | 51 | 48 [34–66] | 19 | — | — |
| USD/JPY (1996) | 51 | 53 | 52 [38–69] | 54 | — | — |
| Bitcoin (2014) | 52 | 57 | 72 [42–90] | — | — | — |
| Ethereum (2017) | 51 | 52 | 55 [32–85] | — | — | — |

- **L1 se cumple** (5 de 5 índices). En Japón casi no mejora después de los 3 años (72 %, 69 % y 69 % a 3, 5 y 10 años).
- **L2 se cumple:** a 1 año, las divisas terminan arriba el 48–52 % de las veces. A 5 años, EUR/USD terminó
  arriba una de cada tres veces (34 % [7–89]) y GBP/USD, una de cada cinco (19 % [4–84]), pero solo caben 4 periodos: es
  una sola racha larga del dólar, no una regla.

**2. ¿Qué pasa con los 100?** Mediana (percentiles 10–90) y peor caso.

| Activo | 100, un año después | 100, diez años después | Mayor caída | Más tiempo sin recuperar un máximo |
|---|---|---|---|---|
| S&P 500 | 110 (84–131); peor 30 | 207 (98–323); peor 35 | −86 % | 25,0 años (1929–1954) |
| Nasdaq Composite | 115 (80–140); peor 37 | 295 (154–487); peor 46 | −78 % | 15,1 años (2000–2015) |
| Nikkei 225 (Japón) | 109 (81–136); peor 46 | 191 (55–380); peor 37 | −82 % | 34,1 años (1989–2024) |
| FTSE 100 (Reino Unido) | 108 (87–123); peor 58 | 143 (101–278); peor 57 | −53 % | 15,2 años (1999–2015) |
| DAX (Alemania) | 114 (83–135); peor 42 | 208 (118–363); peor 71 | −73 % | 7,3 años (2000–2007) |
| S&P 500 con dividendos | 114 (90–131); peor 53 | 269 (131–495); peor 63 | −55 % | 6,1 años (2000–2006) |
| Oro | 111 (93–136); peor 71 | — | −44 % | 8,9 años (2011–2020) |
| EUR/USD | 100 (88–111); peor 76 | — | −40 % | 18,5 años (2008–2026, aún no) |
| GBP/USD | 100 (88–109); peor 69 | — | −49 % | 19,0 años (2007–2026, aún no) |
| USD/JPY | 100 (89–116); peor 77 | — | −49 % | 24,2 años (1998–2022) |
| Bitcoin | 171 (57–484); peor 17 | — | −83 % | 3,0 años (2017–2020) |
| Ethereum | 113 (41–732); peor 8 | — | −94 % | 3,8 años (2021–2025) |

**3. ¿Cuándo llegan a 0?** Porcentaje de compras cuyos 100 llegan a 0 antes de un año, según el multiplicador.

| Activo | ×2 | ×5 | ×10 | ×20 | ×50 | ×100 |
|---|---|---|---|---|---|---|
| S&P 500 | 1 | 19 | 39 | 60 | 79 | 87 |
| Nasdaq Composite | 2 | 21 | 42 | 63 | 80 | 87 |
| Nikkei 225 (Japón) | 1 | 23 | 47 | 64 | 80 | 87 |
| FTSE 100 (Reino Unido) | 0 | 14 | 35 | 62 | 82 | 90 |
| DAX (Alemania) | 1 | 25 | 44 | 66 | 84 | 90 |
| S&P 500 con dividendos | 0 | 13 | 30 | 48 | 72 | 82 |
| Oro | 0 | 6 | 28 | 51 | 75 | 86 |
| EUR/USD | 0 | 4 | 23 | 48 | 76 | 86 |
| GBP/USD | 0 | 6 | 27 | 53 | 80 | 89 |
| USD/JPY | 0 | 2 | 26 | 52 | 74 | 84 |
| Bitcoin | 24 | 54 | 69 | 77 | 87 | 92 |
| Ethereum | 42 | 67 | 82 | 89 | 95 | 97 |

- **L3 se cumple:** BTC ×10, 69,3 %; S&P 500 ×20, 59,9 %. Sin multiplicador, ninguno.
- Son cifras mínimas: no cuentan el costo de mantener la posición y, en los años viejos, la fuente solo trae el cierre
  como mínimo del día (S&P 500, casi siempre hasta 1962; Nasdaq, 1984; Nikkei, 1988; DAX, 1994; S&P 500 con dividendos,
  2009; oro, cerca de la mitad de los días hasta 2007). Por eso la fila «con dividendos» no se compara con la del S&P
  500: desde 1988, con ×20, el S&P 500 da 54 % con los mínimos y 48 % solo con cierres.

**4. ¿Se puede predecir el mes siguiente?** Porcentaje de aciertos.

| Activo (meses) | Siempre «sube» | Media de 10 meses | 12 meses atrás | Mayor caída: mantener / 10 meses / 12 meses |
|---|---|---|---|---|
| S&P 500 (1173) | 59,4 | 57,4 | 56,1 | −86 % / −52 % / −52 % |
| Nasdaq Composite (655) | 60,0 | 58,3 | 59,2 | −75 % / −47 % / −50 % |
| Nikkei 225 (Japón) (728) | 57,0 | 53,6 | 55,4 | −81 % / −52 % / −44 % |
| FTSE 100 (Reino Unido) (500) | 59,0 | 54,4 | 55,6 | −49 % / −41 % / −33 % |
| DAX (Alemania) (453) | 59,4 | 57,0 | 56,5 | −68 % / −30 % / −40 % |
| S&P 500 con dividendos (452) | 65,7 | 61,7 | 63,9 | −51 % / −23 % / −20 % |
| Oro (301) | 56,1 | 52,2 | 55,1 | −42 % / −40 % / −28 % |
| EUR/USD (261) | 49,0 | 55,2 | 47,5 | −38 % / −16 % / −41 % |
| GBP/USD (261) | 48,7 | 49,0 | 48,7 | −46 % / −19 % / −32 % |
| USD/JPY (347) | 50,7 | 51,6 | 55,6 | −48 % / −38 % / −20 % |
| Bitcoin (132) | 57,6 | 61,4 | 53,8 | −76 % / −60 % / −67 % |
| Ethereum (94) | 55,3 | 46,8 | 50,0 | −77 % / −67 % / −54 % |

- **L4 se cumple** (7 de 8). La excepción es BTC con la media de 10 meses: 5 aciertos más en 132 meses.
- En las divisas, fuera de L4 por el pre-registro, alguna regla acertó algo más: EUR/USD, 144 aciertos frente a 128 en
  261 meses; USD/JPY, 193 frente a 176 en 347; GBP/USD, 128 frente a 127. No se distingue del azar (prueba pareada de
  una cola, calculada después: p = 0,09, 0,11 y 0,50).
- Lo que sí hacen las reglas, salvo la de 12 meses en EUR/USD, es caer menos (S&P 500: de −86 % a −52 %), con una
  ganancia anual parecida o menor en 5 de los 6 mercados de acciones y oro. Evitan parte de las caídas; no adivinan.

**5. ¿Cuánto se tarda en comprobar a un predictor?** BTC a 1 min (57,6 % frente a 54,05 %): 1 212 apuestas,
unos 23 días. Uno a 1 año que acierte 80 % frente a decir siempre «sube» en el S&P 500: 117 años. Con dividendos,
decir siempre «sube» ya acierta 83 % (1988–2026): ese experto del 80 % sería peor que no predecir nada.

**Recálculo independiente.** Otro agente, solo con el texto del pre-registro y con código propio. De 1 010 cifras
comparadas (margen de 0,2–0,5 puntos; 3 en los intervalos), 29 distintas y ninguna cambia una lectura: 27 porque contó
octubre de 2026, que no había terminado, y 2 porque en EUR/USD y GBP/USD contó solo las caídas ya recuperadas. Con otras
fuentes diarias (FRED, BCE y Binance: Nasdaq, Nikkei, S&P 500 desde 2016, divisas y cripto), el porcentaje a 1 año
cambia 0,2 puntos o menos. FTSE, DAX, oro y el S&P 500 antiguo solo se pudieron comparar con promedios mensuales: 0,4
puntos o menos, salvo el DAX (2,9; esa serie no coincide del todo con él).

**Datos dudosos (no cambian ninguna lectura).** En 2008 Yahoo trae varios cierres falsos de divisas; la regla de
limpieza solo quitó dos. Por eso el peor caso a 1 día, 1 semana y 1 mes de EUR/USD y a 1 día de USD/JPY no es real; a 1
año o más, casi igual que con FRED.

**Informativo (añadido después de ver las cifras; `informativo.json`):**
- **Acertar no basta con multiplicador.** De las compras de BTC que un año después estaban arriba, el 57 % ya había
  llegado a 0 por el camino con ×10 (S&P 500: 20 % con ×10 y 44 % con ×20).
- **El último año entero.** 100 en BTC el 2025-10-25: 72 un año después; con ×10, 0 el 2025-11-04. 100 en el S&P 500 el
  2025-10-23: 113; con ×10, 231, y con ×20, 0 el 2026-03-27. 100 en EUR/USD: 97; con ×50, 0 el 2026-06-25.

**Límites.** Índices sin dividendos (salvo el DAX y el informativo). Sin descontar inflación, comisiones, impuestos ni
el cambio a pesos. Son mercados que hoy conocemos porque sobrevivieron: con 39 países, la literatura da un 12 % de
probabilidad de perder poder de compra a 30 años (docs/06, 3ab). A 10 y 20 años caben entre 3 y 9 periodos distintos.

**Consecuencia.** Ninguna señal y nada cambia en las confirmaciones. Resumen y fuentes en docs/06 (3ab) y docs/10.

## Estudio 74 — ¿deja ganancia una operación de trading a largo plazo? (pre-registro, 2026-12-26, ANTES de calcular ninguna ganancia con multiplicador, con costos o apostando a que baja)

**Origen.** Fredy (2026-12-26, después del Estudio 73): no le hablaron de una compañía, sino de «una operación de
trading que es a largo plazo», y quiere saber si es rentable.

**Qué es y qué no.** Descriptivo, una sola corrida, con los mismos precios diarios del Estudio 73 (11 mercados, hasta el
2026-10-25). Esos precios ya se vieron: se conocen el porcentaje de compras que termina arriba, en qué quedan 100 sin
multiplicador y el porcentaje que llega a 0 sin contar costos. No se ha calculado ninguna ganancia media, ningún
resultado con costos ni ninguna operación de venta. No busca una señal y no cambia nada de las confirmaciones.

**La operación.** Se ponen 100 al cierre de un día con multiplicador L = 1, 2, 5, 10 o 20, comprando (gana si sube) o
vendiendo (gana si baja). El saldo es 100 + 100 × L × el cambio del precio a favor − los costos. Si algún día posterior
llega a 0 (con el mínimo de ese día al comprar y el máximo al vender; en divisas, con el cierre), se cierra y quedan 0.
Si no, se cierra al último cierre hasta la fecha del plazo: 1 semana, 1 mes, 3 meses o 1 año. Con L = 1, comprar es
comprar al contado: no hay cobro por mantener.

**Costos,** en porcentaje del total de la posición (100 × L). Mantener, por año y por día de calendario; abrir y cerrar,
una vez. Fuentes abiertas hoy por dos agentes (docs/06, 3ac):

| | Costo bajo: comprar / vender | Tarifa de IQ Option: comprar / vender | Abrir y cerrar |
|---|---|---|---|
| Índices de acciones | 2,5 / 2,5 | 16,0 / 11,0 | 0,02 |
| Oro | 2,5 / 2,5 | 12,1 / 3,2 | 0,02 |
| Divisas | 0,3 / 0,3 | 0,9 / 1,0 | 0,02 |
| Bitcoin | 6 / −6 (la recibe) | 9,0 / 7,0 | 0,04 |
| Ethereum | 6 / −6 (la recibe) | 14,0 / 11,0 | 0,04 |

- «Costo bajo» es lo más barato que se encontró, a favor de la operación. En los índices es el recargo de OANDA: la tasa
  de referencia y los dividendos, que se abonan, se dan por compensados. En divisas, el de IG, sin la diferencia de
  tasas. En cripto, la financiación media real de los perpetuos de Binance desde 2022 (6,6 % en BTC y 6,0 % en ETH).
- «Tarifa de IQ Option» es la nocturna publicada para la semana del 23 al 29 de diciembre de 2026 (SPY, oro, EUR/USD,
  BTC y ETH), aplicada a toda la historia. También se informa sin ningún costo.

**Medidas** (en los tres casos: costo bajo, IQ Option y sin costos).
1. **Operación suelta.** Todas las operaciones abiertas en cualquier día cuyo plazo cabe entero, por lado, plazo y
   multiplicador: porcentaje que termina con más de 100, porcentaje que queda en 0, la de en medio (mediana), la
   ganancia media por cada 100 y esa media sin el 5 % de operaciones mejores.
2. **Una operación al mes durante un año.** 100 nuevos al cierre de cada mes hasta el cierre del siguiente, con tres
   formas de elegir: siempre comprar, y las dos reglas del Estudio 73 (media de 10 meses; 12 meses atrás), que compran
   si dicen «sube» y venden si no. Además de lo anterior: porcentaje de años (12 operaciones seguidas) que terminan con
   ganancia.

Intervalo del 95 % de la ganancia media: remuestreo circular en bloques seguidos de 1 año de operaciones (2 años en las
de 1 año; 12 operaciones en las mensuales), 2 000 repeticiones, semilla 74. En cripto hay pocos bloques: orientativo.

**Palabras fijadas para cada casilla:** «rentable» (límite inferior > 0 y más de la mitad gana), «solo en promedio»
(límite inferior > 0, pero la mitad o más no gana), «sin demostrar» (el intervalo incluye 0) y «pierde» (límite superior
< 0).

**Lecturas mecánicas (con el costo bajo, en operaciones de 1 año salvo R5):**
- **R1, «sin multiplicador, la bolsa sí y las divisas no»:** comprando con L = 1, límite inferior > 0 en al menos 4 de
  los 5 índices y en ninguno de los 3 pares de divisas.
- **R2, «con ×10, la mayoría pierde»:** comprando con L = 10, menos de la mitad termina con más de 100 en al menos 9 de
  los 11 mercados.
- **R3, «con ×10 no se demuestra ganancia»:** comprando con L = 10, límite inferior ≤ 0 en al menos 8 de los 11.
- **R4, «apostar a que baja tampoco»:** vendiendo con L = 10, límite inferior ≤ 0 en los 11.
- **R5, «seguir la tendencia mes a mes con ×10 tampoco»:** ninguna de las dos reglas tiene límite inferior > 0 en al
  menos 8 de los 11.

**Límites conocidos de antemano.** El pasado no se repite: las medias dependen de años extraordinarios (BTC, la bolsa de
EE. UU.). En los años viejos falta el mínimo del día, así que se llega a 0 más de lo que se cuenta. No incluye
impuestos, inflación, el cambio a pesos ni que la plataforma cierre antes de 0 (IQ Option, con nivel de margen del 50
%).

**Consecuencia.** Ninguna señal ni operación, ni cambia la regla de solo demo. Sirve para responderle a Fredy con
cifras. No es una recomendación de inversión. Se añadirá a docs/06 y docs/10.

### Resultado del Estudio 74 (2026-12-26; código 953c758, una sola corrida, `results/estudio74/resultado.json`; aplicado mecánicamente): se cumplen R1 y R4; **no** se cumplen R2, R3 y R5

**Corrección de una tarifa (del pre-registro, mía).** Los 16,0 / 11,0 % al año que la tabla da para los índices en IQ
Option son los del **fondo** SPY y de las acciones sueltas. Sus **índices** (US500, US100, US30, GER30, UK100, CAC40)
cobran 0,029 % por noche al comprar y 0,0203 % al vender: 10,6 y 7,4 % al año. Las lecturas usan el costo bajo y no
cambian. La corrida oficial se deja como está; las cifras de IQ Option que valen para los índices son las del punto 4.

**1. Comprar y esperar 1 año, con el costo bajo.** Terminan con más de 100 / quedan en 0 (%) / ganancia media por cada
100 [intervalo del 95 %]. Sin palabra: «sin demostrar».

| Mercado | ×1 | ×2 | ×5 | ×10 |
|---|---|---|---|---|
| S&P 500 | 70 / 0 / +8 [+5, +12] **rentable** | 65 / 2 / +11 [+4, +18] **rentable** | 62 / 21 / +26 [+11, +40] **rentable** | 52 / 43 / +46 [+23, +69] **rentable** |
| Nasdaq Composite | 76 / 0 / +13 [+8, +18] **rentable** | 74 / 2 / +21 [+10, +30] **rentable** | 68 / 23 / +47 [+26, +64] **rentable** | 52 / 46 / +72 [+44, +101] **rentable** |
| Nikkei 225 (Japón) | 65 / 0 / +9 [+3, +14] **rentable** | 61 / 1 / +13 [+2, +23] **rentable** | 58 / 26 / +27 [+3, +51] **rentable** | 47 / 50 / +51 [+14, +89] **solo en promedio** |
| FTSE 100 (Reino Unido) | 72 / 0 / +7 [+2, +10] **rentable** | 67 / 0 / +8 [0, +16] | 65 / 16 / +18 [−1, +36] | 54 / 41 / +27 [−2, +59] |
| DAX (Alemania) | 70 / 0 / +11 [+5, +16] **rentable** | 67 / 3 / +16 [+4, +27] **rentable** | 63 / 27 / +35 [+10, +61] **rentable** | 49 / 48 / +64 [+25, +108] **solo en promedio** |
| Oro | 76 / 0 / +13 [+6, +20] **rentable** | 70 / 0 / +21 [+7, +35] **rentable** | 69 / 7 / +51 [+18, +85] **rentable** | 62 / 33 / +93 [+29, +162] **rentable** |
| EUR/USD | 51 / 0 / 0 [−2, +3] | 49 / 0 / 0 [−5, +4] | 49 / 4 / −2 [−14, +11] | 48 / 24 / −1 [−22, +23] |
| GBP/USD | 48 / 0 / −1 [−4, +1] | 46 / 0 / −3 [−8, +2] | 46 / 6 / −7 [−20, +5] | 43 / 27 / −12 [−32, +7] |
| USD/JPY | 52 / 0 / +2 [−2, +5] | 51 / 0 / +2 [−4, +10] | 51 / 2 / +6 [−11, +24] | 49 / 27 / +12 [−20, +47] |
| Bitcoin | 72 / 0 / +142 [+50, +260] **rentable** | 62 / 30 / +246 [+64, +486] **rentable** | 44 / 56 / +542 [+150, +1050] **solo en promedio** | 30 / 70 / +841 [+205, +1669] **solo en promedio** |
| Ethereum | 55 / 0 / +121 [−9, +331] | 46 / 46 / +199 [−37, +568] | 31 / 69 / +433 [−42, +1221] | 17 / 83 / +640 [−47, +1837] |

Con ×20, ningún mercado es «rentable»: gana entre el 9 % (ETH) y el 45 % (oro) y quedan en 0 entre el 50 % (EUR/USD) y
el 91 % (ETH).

**2. Vender (apostar a que baja), 1 año, con el costo bajo.**

| Mercado | ×1 | ×10 |
|---|---|---|
| S&P 500 | 26 / 0 / −11 [−14, −7] **pierde** | 20 / 73 / −47 [−64, −27] **pierde** |
| Nasdaq Composite | 21 / 1 / −16 [−20, −10] **pierde** | 14 / 82 / −55 [−76, −28] **pierde** |
| Nikkei 225 (Japón) | 31 / 0 / −11 [−16, −6] **pierde** | 22 / 72 / −42 [−62, −17] **pierde** |
| FTSE 100 (Reino Unido) | 23 / 0 / −9 [−13, −5] **pierde** | 20 / 68 / −49 [−72, −21] **pierde** |
| DAX (Alemania) | 27 / 0 / −13 [−19, −7] **pierde** | 21 / 74 / −45 [−72, −13] **pierde** |
| Oro | 19 / 0 / −16 [−23, −9] **pierde** | 15 / 79 / −70 [−91, −44] **pierde** |
| EUR/USD | 48 / 0 / 0 [−3, +2] | 45 / 25 / −6 [−29, +18] |
| GBP/USD | 50 / 0 / +1 [−2, +3] | 49 / 18 / +5 [−19, +31] |
| USD/JPY | 46 / 0 / −2 [−5, +1] | 43 / 34 / −11 [−38, +14] |
| Bitcoin | 28 / 55 / −50 [−73, −26] **pierde** | 8 / 92 / −55 [−85, −22] **pierde** |
| Ethereum | 41 / 43 / −31 [−63, −3] **pierde** | 12 / 88 / −23 [−74, +31] |

**3. Una operación al mes durante un año, ×10, con el costo bajo.** Años con ganancia / ganancia media por cada 100 de
cada operación.

| Mercado | Siempre comprar | Media de 10 meses | 12 meses atrás |
|---|---|---|---|
| S&P 500 | 67 % / +4,6 **rentable** | 60 % / +3,2 **rentable** | 59 % / +2,8 |
| Nasdaq Composite | 74 % / +7,6 **rentable** | 62 % / +4,8 **rentable** | 65 % / +5,5 **rentable** |
| Nikkei 225 (Japón) | 60 % / +3,2 | 57 % / +2,0 | 57 % / +3,4 |
| FTSE 100 (Reino Unido) | 66 % / +2,1 | 50 % / −0,9 | 50 % / −0,6 |
| DAX (Alemania) | 67 % / +4,8 | 59 % / +4,0 | 57 % / +2,0 |
| Oro | 70 % / +7,8 **rentable** | 54 % / +2,2 | 60 % / +4,8 |
| EUR/USD | 48 % / −0,8 | 54 % / +0,8 | 40 % / −2,5 |
| GBP/USD | 44 % / −1,8 | 47 % / −0,1 | 38 % / −1,5 |
| USD/JPY | 50 % / +0,8 | 49 % / +0,4 | 62 % / +2,8 **rentable** |
| Bitcoin | 75 % / +47,1 **solo en promedio** | 83 % / +47,9 **solo en promedio** | 75 % / +34,8 **solo en promedio** |
| Ethereum | 78 % / +60,1 **solo en promedio** | 54 % / +15,7 | 57 % / +20,5 |

**Lecturas (mecánicas):**
- **R1 se cumple:** sin multiplicador, límite inferior > 0 en los 5 índices y en ninguna divisa.
- **R2 no se cumple:** con ×10 menos de la mitad gana en 7 de 11 mercados, no en 9. Pasan de la mitad, por poco, el S&P
  500, el Nasdaq y el FTSE (52–54 %) y, con más margen, el oro (62 %).
- **R3 no se cumple:** con ×10 no se demuestra ganancia en 5 de 11 (FTSE, las 3 divisas y ETH), no en 8.
- **R4 se cumple:** apostar a que baja no tiene ganancia demostrada en ninguno de los 11.
- **R5 no se cumple, por uno:** ninguna de las dos reglas tiene ganancia demostrada en 7 de 11, no en 8 (alguna la tiene
  en el S&P 500, el Nasdaq, USD/JPY y BTC). En los índices y el oro, ninguna deja más que comprar siempre, salvo una y
  por muy poco (Japón, 12 meses atrás: 3,4 frente a 3,2).

Es decir: tres suposiciones más pesimistas que la historia, **con el costo más barato que se encontró**. Lo que sigue
mide cuánto pesa ese supuesto.

**4. Informativo (añadido después de ver las cifras; `tbot research study74 --informativo`,
`results/estudio74/informativo.json`; no cambia ninguna lectura).** Comprar 1 año con la tarifa de IQ Option corregida;
«cobro máximo» es el que habría dejado la ganancia media en 0 (0,0 %: perdía aun sin cobro).

| Mercado (cobro anual al comprar) | ×2 | ×10 | cobro máximo ×2 / ×10 | 5 años seguidos con todo el saldo, ×2 / ×10: quedan en 0 |
|---|---|---|---|---|
| S&P 500 (10,6 %) | 47 / 4 / −5 [−12, +2] | 36 / 56 / −9 [−26, +11] | 8,1 % / 9,2 % | 15 % / 100 % |
| Nasdaq Composite (10,6 %) | 59 / 5 / +5 [−6, +14] | 39 / 57 / +15 [−7, +38] | 13,2 % / 12,9 % | 21 % / 99 % |
| Nikkei 225 (Japón) (10,6 %) | 46 / 3 / −4 [−15, +6] | 33 / 60 / +1 [−27, +31] | 8,8 % / 10,8 % | 13 % / 98 % |
| FTSE 100 (Reino Unido) (10,6 %) | 41 / 1 / −8 [−16, 0] **pierde** | 31 / 59 / −32 [−54, −9] **pierde** | 6,5 % / 5,9 % | 6 % / 100 % |
| DAX (Alemania) (10,6 %) | 55 / 6 / 0 [−13, +11] | 40 / 58 / +11 [−20, +46] | 10,4 % / 12,5 % | 27 % / 100 % |
| Oro (12,1 %) | 49 / 0 / +2 [−12, +16] | 44 / 47 / +22 [−29, +77] | 13,2 % / 15,1 % | 0 % / 97 % |
| EUR/USD (0,9 %) | 47 / 0 / −2 [−6, +3] | 45 / 25 / −6 [−26, +18] | 0,1 % / 0,1 % | 0 % / 89 % |
| GBP/USD (0,9 %) | 43 / 0 / −4 [−9, +1] | 40 / 29 / −17 [−36, +2] | 0,0 % / 0,0 % | 0 % / 95 % |
| USD/JPY (0,9 %) | 48 / 0 / +1 [−5, +8] | 46 / 28 / +7 [−24, +41] | 1,5 % / 1,8 % | 0 % / 80 % |
| Bitcoin (9,0 %) | 61 / 31 / +241 [+60, +481] **rentable** | 29 / 71 / +824 [+194, +1646] **solo en promedio** | 203,5 % / 144,4 % | 100 % / 100 % |
| Ethereum (14,0 %) | 41 / 52 / +182 [−49, +549] | 15 / 85 / +600 [−68, +1773] | 282,7 % / 267,3 % | 100 % / 100 % |

- **El cobro por mantenerla abierta decide.** Con multiplicador, la ganancia media del S&P 500 llega a 0 con un 8–9 % al
  año; IQ Option cobra 10,6 %. Con esa tarifa, solo Bitcoin conserva una ganancia media demostrada a 1 año; el FTSE
  pierde.
- **El «costo bajo» es optimista para hoy.** Con la tasa de referencia actual (SOFR 4,19 %) menos unos dividendos del
  1,2 % (supuesto), mantener el S&P 500 cuesta unos 5,5–6 % al año en OANDA o IG, no 2,5 %. Con 6 %: ×2, +4 [−3, +11];
  ×10, +21 [0, +42] con 49 % en 0: «sin demostrar» los dos. El Nasdaq sí aguanta (×2, +14 [+3, +23]).
- **Depende de los años.** Solo con mínimos del día de verdad: Japón desde 1988, ×1 +4 [−2, +11] y ×10 +20 [−21, +65],
  sin demostrar; oro desde 2009, ×2 +17 [−2, +38], sin demostrar; el S&P 500 desde 1962 no cambia (×2 +13; ×10 +43).
- **Bitcoin y Ethereum salen de pocos años de compra.** BTC sin multiplicador: +515 comprando en 2016, +345 en 2017 y
  +373 en 2020 (esos tres años aportan el 78 % de toda la ganancia); −38 en 2021 y −28 en 2025. Con ×5 o ×10, **todas**
  las compras de 2025 (hasta el 25 de octubre) quedaron en 0. En ETH, casi todo sale de 2020 (+869). Comprando BTC desde
  2021, el otro revisor ya no encontró ganancia demostrada con ningún multiplicador (×1, +32 [−22, +84]).
- **El promedio con ×10 no es lo que vive una persona.** Cinco años seguidos poniendo cada vez todo el saldo en el S&P
  500: con el costo bajo, ×1 termina con ganancia el 80 % de las veces, ×2 el 67 % y ×10 el 7 % (93 % en 0). Con la
  tarifa de IQ Option, ×2 el 26 %.
- **Si la plataforma cierra al perder la mitad** (nivel de margen del 50 %), con ×10 y la tarifa de IQ Option ganan el
  22 % en el S&P 500 y el 21 % en BTC; al 77–79 % las sacan antes.

**Comprobado por otros.**
- Un agente lo recalculó a ciegas, solo con el pre-registro: las cinco lecturas salen igual y con las mismas cuentas (5
  y 0; 7; 5; 11; 7). De 6 380 cifras, 355 difieren más de un 1 %: 12 en las operaciones sueltas (redondeos) y 343 en las
  mensuales, donde el texto no decía desde qué mes empieza «siempre comprar» ni la media de 10 meses (aquí, las tres
  desde el mes 13, para compararlas en los mismos meses; el agente, cada una desde que existe).
- Señaló que R5 se puede leer de otra forma («ninguna regla llega a 8 mercados»), con la que sí se cumpliría. Vale la
  lectura del código, escrita antes de calcular: no se cumple.
- Otro intentó refutarlo: rehízo 24 casillas con código propio (idénticas) y encontró, por su lado, la misma tarifa
  equivocada, el costo bajo optimista y la dependencia de los años. Sus cifras están en el punto 4.

**Límites.** Los del pre-registro y además: el costo se cobra sobre el valor inicial, no sobre el de cada día; el oro no
reparte dividendos, así que su costo barato real fue de 4–5 % y hoy, de unos 7 % (con 7,2 % fijo: ×2 +12 [−2, +26]);
USD/JPY gana en yenes; no hay saltos de precio y lo peor es quedar en 0 (IQ Option solo promete que no se pierde más que
el saldo de la cuenta); sus páginas no dicen sobre qué monto cobran la noche (aquí, sobre el total); en BTC y ETH caben
12 y 8 años: el intervalo es solo orientativo.

**Respuesta corta.** Sin multiplicador y en una bolsa entera, en el pasado sí dejó ganancia (7 de cada 10 veces a 1
año). Con multiplicador, depende de cuánto cobren por mantenerla: con cobro barato, la ganancia media quedó demostrada
en 4 de los 5 índices y en el oro, con muchas en 0 si es ×10; con lo que cobra IQ Option, a 1 año no se demuestra salvo
en Bitcoin, por unos pocos años. (A 1 semana, 1 mes y 3 meses también la tienen algunas casillas de ETH, de ×5 a ×20, y
una del Nasdaq, 1 mes con ×20.) En divisas, no. Apostar a que baja, no. Ninguna señal, y sigue la regla de solo demo.

## Estudio 75 — opción de 15 minutos de IQ Option en Ethereum y Bitcoin, comprada entre 6 y 19 minutos antes de vencer (pre-registro, 2026-12-26, ANTES de calcular nada de este contrato con datos posteriores al 2025-08-31)

**Origen.** Fredy (2026-12-26): seguir con lo más rentable, mejorarlo y probarlo. Al buscar qué mejorar salieron dos
cosas:
1. **En OKX casi no hay a quién comprarle.** Libro grabado 10 s antes de cada ventana de 5 min, del 2026-11-08 al 12-26,
   sin mirar ningún resultado (13 482 ventanas de ETH y 13 496 de BTC). Comprar un lado cualquiera a 0,53 o menos se
   podía en el 14 % de los casos en ETH (desde mediados de noviembre, entre el 0,1 y el 10 % según la semana) y en el
   79 % en BTC, pero con 2,8 contratos de mediana: unos 1,5 USDT. Mejorar el acierto ahí ya no sirve de mucho.
2. **La opción de 15 min de IQ Option se descartó mirando un solo caso:** BTC comprado 5 min antes de vencer (Estudio
   19, R = 5: 53,22 %). Pero se puede comprar desde unos 20 min antes, y también existe para «Ethereum» con precio real
   (comprobación del 2026-11-07, un sábado). La plataforma es la contraparte, así que no depende de que alguien venda.

**Contrato.** Vence en :00, :15, :30 y :45. La compra se cierra 5 min antes. Paga 87 %: equilibrio en 1/1,87 = 53,48 %.
El empate devuelve el dinero. En cada minuto solo se mira el vencimiento más cercano que aún se puede comprar.

**Momento.** Decisión en el segundo 50 de la vela t; compra en su cierre (≤ 10 s); el vencimiento llega R minutos después
de la compra, con R de 6 a 19. R = 5 se deja fuera a propósito: con un clic 10 s tarde la plataforma ya vendería el
vencimiento siguiente. Así siempre queda al menos 1 min de margen para el clic.

**Precio de juicio.** Compuesto de 3 bolsas (media simple de los cierres de 1 min de Binance, Bybit y OKX), como en los
Estudios 42 y 51: signo de compuesto(t + R) − compuesto(t); empate si la diferencia es menor de 0,005.

**Receta (fijada con datos anteriores al 2025-09-01).** Por moneda y por cada R, una regresión logística sin
penalización (la de `study63.logistica`) con 9 entradas, todas conocidas en el segundo 50 de t:
- las 8 opiniones del Estudio 67 (la propia y la de la otra moneda a 15 y a 5 min, p20, p42, p51 y p53), en logit y
  recortadas como allí. Las de 15 y 5 min (Estudio 54) se vuelven a calcular para TODOS los minutos con el mismo código
  y semilla; en los minutos que ya existían deben salir idénticas o no se sigue;
- **una medida nueva, `z60`:** distancia del precio a su media de 60 min dividida por la volatilidad de 1 min
  (`d_sma60` de la vela t − 1 de Binance, de la propia moneda), recortada a ±8. Si el precio está muy por encima de su
  media, tiende a bajar en los minutos siguientes, y al revés.

Se ajusta mes a mes con todos los minutos desde el 2025-09-01 hasta 25 min antes de empezar el mes, y predice el mes
entero. Meses de prueba: 2025-11 → 2026-10-25, los del gran bot.

**Política.** Ganancia estimada 0,87·p − (1 − p) ≥ 0,04, es decir, p ≥ 55,6 %. El margen es el doble del habitual porque
el pago cambia y el clic puede tardar. Por moneda y vencimiento se toma solo la PRIMERA señal; las demás se ignoran.

**Hipótesis (Bonferroni, α = 0,05/3 = 0,0167):**
- **H75a:** Ethereum, todos los días;
- **H75b:** Ethereum, solo sábados y domingos (UTC), con el mismo modelo y la misma política;
- **H75c:** Bitcoin, todos los días.

**Criterios (cada una, todos):**
1. ≥ 300 operaciones;
2. binomial unilateral p < 0,0167 frente a 53,48 %, sin empates;
3. límite inferior de Wilson 95 % (z = 1,96) > 53,48 %;
4. límite inferior del intervalo bilateral del 98,33 % de la ganancia media por operación > 0 (remuestreo de semanas ISO
   completas, 10 000 repeticiones, semilla 75);
5. ganancia media > 0 en al menos el 60 % de los meses;
6. ganancia media > 0 también con el precio de 4 bolsas y los pesos del Estudio 47. En ETH esos pesos son un supuesto:
   se midieron en BTC.

**Lo que ya se sabe: NO es una prueba a ciegas.**
- En datos antiguos (2025-03 → 2025-08) se probaron más de 200 variantes de motor, entradas, contratos, R y margen. Con
  esta receta exacta:

  | | Operaciones por día | Acierto | Ganancia media [98,33 %] |
  |---|---|---|---|
  | ETH, todos los días | 31,4 | 57,1 % | +0,068 [+0,037; +0,100] |
  | ETH, fin de semana | 32,6 | 59,8 % | +0,118 [+0,084; +0,151] |
  | BTC, todos los días | 11,3 | 55,6 % | +0,041 [−0,012; +0,090] |

- `z60` subió la ganancia de los tres gran bots en esos datos (OKX 5 min: +115, límite del 5 % en +43), pero en julio y
  agosto de 2025 ya casi no ayudaba. En el periodo de prueba, el Estudio 72 miró una idea parecida (no seguir la
  tendencia de la última hora) y apenas movió la ganancia.
- En el periodo de prueba, el gran bot de OKX 15 min ya dio 55,9 % en ETH y 55,7 % en BTC (Estudio 67). Ese contrato es
  casi el mismo que R = 14 y 15: lo nuevo son los demás R, el precio de IQ Option y su pago. Por eso el informe dará
  también el resultado sin R = 14 ni 15.
- En contra: ETH a 15 min solo con precio dio 52,9 % (Estudio 4) y BTC a 15 min no pasó (Estudio 18). A favor del fin de
  semana: H5b, en BTC a 1 min, confirmada con datos nuevos.

**Expectativa declarada:** ETH 55–57 %; fin de semana 56–60 %; BTC 54,5–56 %.

**Informativo (no decide):** compra 1, 2, 3 y 5 min tarde; sin `z60`; solo `z60`; solo la opinión propia a 15 min y
`z60`; margen 0,02 y 0,06; p ≥ 0,58 y ≥ 0,60; horario de Fredy; lunes a viernes; horario abierto prudente del blitz; por
mes, por R, al alza y a la baja; las mismas señales con pago del 85, 82 y 80 %; cuántas veces ETH y BTC avisan lo mismo en
el mismo vencimiento; y `z60` añadida a los tres gran bots actuales, sin tocar sus confirmaciones.

**Límites.** No se sabe a qué horas ofrece IQ Option estas opciones, si el pago baja de noche o en fin de semana ni si su
precio de ETH sigue siendo el de las bolsas: hay que comprobarlo en la cuenta de práctica. IQ Option no está vigilada por
la Superintendencia Financiera.

**Consecuencia.** Si pasa H75a o H75c, se congela esa moneda con datos hasta el 2026-10-25, se pre-registra su
confirmación con datos del 2026-10-26 en adelante y se hace un modo de práctica sin dinero. Si solo pasa H75b, lo mismo
pero solo en fin de semana. Si no pasa ninguna, SIN SEÑAL y se cierra. En ningún caso autoriza dinero real: eso lo deciden
las condiciones de docs/03, sección 6. Una sola corrida, con el código subido antes: `tbot research study75`.

## Notas de procedimiento comunes a las confirmaciones (2026-12-08, sesión local; ANTES de abrir el registro sellado y sin cambiar ningún criterio de aprobación)

Tercera revisión independiente del código de evaluación (registro de errores 66). Nada de esto cambia qué se mide ni con
qué umbral; fija cosas que los pre-registros no decían o que el código hacía distinto de lo escrito. La nota 1 sí cambia
una condición de PROCEDIMIENTO de varios pre-registros («se comprueba que estén los archivos de todos los días»): un día
que nunca llega deja de bloquear para siempre. Es mecánica y no depende de ningún resultado.

**1. Días perdidos (16, 21, 35, 49, 52, 55, 58 y las miradas de 56, 60, 64, 70, 71 y 72).** Todas estas evaluaciones
únicas se niegan a evaluar mientras falte algún día del registro en su ventana (registro de errores 54). Si una fuente
nunca publica un día (como Gate el 2026-11-06, ítem 59), la espera sería eterna. Regla: si el archivo de un día sigue
sin existir 14 días después de que ese día terminó, el registro diario de GitHub (`tbot registro faltantes --declarar`)
lo anota en `results/registro/<carpeta>/perdidos.txt`; desde entonces cuenta como registrado y sin señales (el registro
diario ya no lo registra aunque sus datos aparezcan después), y el informe de cada evaluador lista sus días perdidos. La regla es mecánica: solo mira si el archivo existe, nunca la causa ni ningún
resultado, y nadie escribe ese archivo a mano. Así, después del 2027-01-19, cuando los aciertos ya se publican, ninguna
decisión humana puede adelantar ni atrasar el final de una muestra. Mientras tanto, el aviso de cada evaluador nombra el
día que falta y su atraso; con más de 3 días sale como error en GitHub (`::error::`).

**2. «Todavía no» no es un error.** Código de salida (`cli._cumplida` y la excepción `SinEvaluar`): 0 = existen todos los
archivos de resultado; 3 = todavía no se puede evaluar (muestra incompleta, días sin registrar o, en las miradas, la
mirada previa que falta), y la cola de GitHub deja la orden en [pendientes] y la repite en cada corrida; 1 = error: la
puerta de fecha (una orden puesta antes de su fecha), «ya se evaluó» en las miradas y en el 62, o un fallo del código.
Antes, en las miradas, «faltan días» salía con 1: el 2027-01-19 las de enero habrían quedado como FALLÓ, porque el
registro diario suele correr después de la cola. Los evaluadores 35 y 52, escritos por la rutina el 2026-12-07 y el
2026-12-08, salían con 0 sin haber evaluado; ahora siguen la misma regla.

**3. Filas sin resultado (16, 21 y 35).** Las señales registradas sin resultado (por ejemplo, la vela de las 23:59 UTC,
que se registra antes de que Binance publique el día siguiente; registro de errores 52) se excluyen del acierto, de la
ganancia y de los bloques, como en el desarrollo (el Estudio 16 descartaba los minutos sin resultado), y se cuentan
aparte en `sin_resultado`. En el blitz de ETH (Estudio 52, y en enero 44, 46 y 68) son las velas de las 23:57 a las
23:59 UTC (3 por día, ~0,2 %), porque el registro corre antes de que existan el 1 min de Binance y el archivo de Bybit
del día siguiente; en los días registrados con retraso sí tienen resultado. 49 y 58 también las dejan fuera. No se recalculan al evaluar: esto reemplaza lo que decía el ítem 52 («se recalcula al evaluar
la confirmación»), que nunca se programó. La exclusión depende de la hora, no de si la señal acertó.

**4. «p ≥ 0,60» (Estudio 21, el informativo del 16, el Estudio 35 y los informativos de 49 y 58).** Se usa la marca `umbral_060` que el registro
calcula con la probabilidad exacta, como dicen los pre-registros («probabilidad ≥ 0,60») y como la usan el desarrollo
(Estudio 20) y la demo. El registro también guarda la p redondeada a 4 decimales; solo si una fila no trae la marca se
compara esa p con 0,60. Así el evaluador y `tbot registro resumen` eligen las mismas señales p ≥ 0,60. Sus números no
tienen por qué coincidir: el resumen cuenta todo el registro (también las filas sin resultado y los días posteriores a la
muestra) y sus `medidas` no incluyen los empates; el informe del evaluador da `sin_resultado` aparte (corregido en la
revisión final del 2026-12-08: antes esta nota decía que los números coincidían).

**5. Estudio 55:** valores exactos del equilibrio (0,531232) y del z (1,959964); ver la precisión al final de su
sección.

**6. Lecturas e informes (pruebas de mutación del 2026-12-08; ningún criterio cambia).**
- El informe de cada evaluador lista solo los días perdidos de SU muestra (antes, todos los de `perdidos.txt`).
- Un día declarado perdido ya no se registra aunque sus datos aparezcan después (`live/registro.run_day`): así se cumple
  «sin señales» de la nota 1 y la muestra no depende de si un archivo tardío llegó antes de la evaluación única.
- Estudio 52: lee el registro solo si queda alguna hipótesis por evaluar (antes lo leía aunque las dos ya existieran;
  regla 2 de docs/10). Con todas las operaciones en empate, el informe da `min_300` según el número de operaciones y
  los demás criterios como no cumplidos (el veredicto ya era «NO CONFIRMA»).
- Estudios 49 y 58: solo cuentan las filas del modelo congelado `BTCUSDT-anticipada-k50-L10-35b764`, como 16 y 21 (hoy
  el registro de BTC solo trae ese modelo); con el registro completo pero sin ninguna señal informan el conteo 0 en
  vez de fallar.
- Estudio 49, criterio 1 (se mantiene como se pre-registró): `diff_bootstrap` del Estudio 48 (7ac6117) no descarta los
  remuestreos sin ninguna saltada o sin ninguna tomada. Si las saltadas se concentran en k semanas ISO de las 12, la
  parte de remuestreos sin saltadas es ((12 − k)/12)^12: 11 % con k = 2, 3 % con k = 3 y menos del 1 % con k ≥ 4. En
  ese caso el límite inferior es algo optimista (en una simulación con k = 2, −0,0080 en vez de −0,0084). Al
  interpretar el 49 se mirará en cuántas semanas hay saltadas.

**7. Revisión final antes de subir (2026-12-08; ningún criterio cambia; sin abrir el registro).**
- Todos los evaluadores leen el registro SIN los archivos de los días declarados perdidos (`dias_perdidos.archivos`):
  si el archivo de un día perdido aparece igual (p. ej., lo escribió una corrida que partió de un commit viejo, que aún
  no veía la línea de `perdidos.txt`), sus señales no cuentan. Así «sin señales» de la nota 1 se cumple también al leer.
  Además, el registro diario de GitHub ahora parte de la punta de la rama, como la cola (registro de errores 65).
- Los informes de las miradas de 56, 60, 64, 70, 71 y 72 también listan los días perdidos de su muestra (por carpeta
  si leen varias), como prometía la nota 1; antes solo lo hacían 16, 21, 35, 49, 52, 55 y 58.
- Estudio 71: la mirada de abril espera (código 3) a la de enero del propio 71, aunque el 70 ya haya pasado. Antes la
  evaluaba fuera de orden si la de enero del 71 faltaba; el pre-registro dice «abril solo si H71 no pasó en enero».
- Estudio 72: si las dos hipótesis ya pasaron, la mirada de julio sale con «no hay más miradas» (código 1), como la de
  abril. Antes esperaba (código 3) una mirada de abril que nunca iba a existir, y la cola la repetía para siempre.
- `tbot registro faltantes`: si un `perdidos.txt` tiene una fecha imposible, esa carpeta no declara nada, las demás
  siguen y el código es 2 (error), distinto del 1 (atraso). El registro diario lo muestra como error y termina en rojo
  después de guardar. Antes salía como un simple aviso de atraso, en verde, y frenaba a las carpetas siguientes.

**8. Revisión independiente de lo integrado el 2026-12-09 (sesión local de esa noche, ya 2026-12-10 en UTC, terminada
el 2026-12-12; registro de errores 68; ningún criterio cambia; sin abrir el registro).**
- Estudio 72: «antes de calcular se comprueba que no falte ningún día en los registros usados» se aplica solo a las
  carpetas de las hipótesis que evalúa esa mirada (`blitz` para H72a, `gran15` para H72b). Antes revisaba siempre las
  dos: si en enero pasaba una hipótesis y en abril faltaba un día en la carpeta de esa hipótesis, la mirada de la
  otra esperaba (código 3) hasta que ese día se declarara perdido (unos 14 días), y una fecha imposible en el
  `perdidos.txt` de la carpeta que ya no se usa la paraba con un error. Ningún resultado cambia; solo cuándo se puede
  evaluar. Anotado, sin cambio: si una carpeta usada no tuviera ni una fila en toda la muestra, el 72 saldría con error
  (código 1) en vez de «sin conclusión»; con decenas de señales al día no puede pasar, y si pasara se vería.
- Solo pruebas nuevas, sin cambiar el código: los informes de 35, 49, 52, 55, 58, 60, 64, 70 y 71 listan los días
  perdidos de su muestra, también los de sus dos extremos (el 2026-10-26 y el último día de cada tipo de muestra), en
  orden de fecha, y ninguno de fuera (nota 6); las del Estudio 19 (punto 7 de su precisión) y las del 72.
- **Muestras de OKX (aclaración, sin cambio de código):** los evaluadores 55, 56, 60, 64, 69, 71 y 72 cortan su
  muestra por el INICIO de la ventana: entran las ventanas que empiezan en [2026-10-26 00:00, fin) UTC. La ventana de
  las 00:00 del día final (se decide el día anterior a las 23:59 y va en su archivo) queda fuera, y la de las 00:00 del
  2026-10-26 iría en el archivo del 2026-10-25, que no es del registro. Afecta como mucho a una ventana por moneda y
  mirada, por igual al gran bot y a la base, y no depende de ningún resultado.
- **Estudio 29 fuera de GitHub (aclaración):** la cobertura solo se comprueba en enero; si alguna vez se corre en un
  PC local, borrar antes `data/raw/histdata_ticks_seg/*/2026-1[0-2]_*.parquet` si hubo descargas parciales. La vía
  oficial es la cola de GitHub, que no guarda datos entre corridas.

**9. Revisión independiente del 2026-12-25 (sesión local; registro de errores 74; sin abrir el registro y sin descargar
datos posteriores al 2026-10-25; ningún criterio de aprobación cambia).** Ocho verificadores revisaron los evaluadores
que la rutina escribió del 2026-12-13 al 2026-12-23 (12, 14, 15, H16a, 40, 43, 44/46 y 68), sembraron 707 errores en
copias del código y un juez comprobó sus 26 hallazgos (23 confirmados, 3 descartados). Ninguno cambia un resultado ya
visto ni un criterio. Cambios de procedimiento:
- **Horario de IQ Option (44, 46, 68 y 72).** El horario congelado (`config/horario_iq_blitz.json`) se lee con una
  comprobación: su SHA-256 debe ser el fijado en el código (`horario_iq.HUELLA_CONGELADA`); si no coincide o falta el
  archivo, error (código 1) y no se escribe nada. Antes nada impedía editarlo después del 2027-01-12, y lo usa también
  el panel de práctica. Si Fredy confirma el horario antes del 2027-01-12 (Paso 0 de la Enmienda 2), el mismo commit
  fechado cambia el archivo y la huella; después no se toca (si el panel necesitara otro horario, irá en otro archivo).
  Además, el horario se valida al leerlo: la apertura debe ir antes del cierre dentro de la semana que empieza el lunes
  00:00 UTC (una apertura en domingo UTC, antes de las 19:00 del domingo en Bogotá, dejaba cero velas abiertas sin
  aviso), las horas deben ser válidas y ninguna pausa puede empezar y terminar a la misma hora (se leía como una pausa
  de 24 h). Con el horario prudente vigente quedan abiertas exactamente las mismas velas.
- **Estudio 43:** tope en la vela del 2027-04-26 (la misma lectura de «6 meses» que 44, 46, 49, 52 y 55), final de la
  muestra contado con operaciones que tienen precio compuesto, y reintentos de días sin datos; ver la precisión al final
  de su nota (y su aclaración del 2026-12-26: el 49 termina un día antes, en la vela del 2027-04-25).
- **H16a:** un día que Binance no publique pasado el 2027-02-02 cuenta como día sin decisiones, tras 2 reintentos y
  con un tope de 3 días (con más, error); ver sus dos precisiones.
- **Estudio 40:** reintentos de días vacíos de Deriv; ver su precisión.
- **Estudio 15 (lectura confirmada, sin cambio):** su muestra de decisiones termina el 2027-01-17 23:59 UTC, como la del
  12 (doce semanas exactas; el pre-registro del 13 aclara «la misma ventana que el Estudio 12»). La de H16b y H16a sí
  incluye el 2027-01-18 (85 días), como fijó la nota de H16b.
- **Sin cambio de procedimiento (solo cómo se avisa o qué se guarda; registro de errores 74):** en 12 y 14 un zip o un
  CSV dañado espera (3), como ya decía la precisión del 12; los fallos de red que esperan llevan `::error::` y el tipo
  de error en 12, 14, 15, H16a y 40, como en 43 y 44; el 15 comprueba que exista el 2027-01-18 antes de bajar el año
  de velas de 1 s; 44 y 46 dicen cuántas operaciones llevan mientras esperan (nunca los aciertos), como pide su
  pre-registro; los informes de 12, 14, 15 y H16a, que entrenan su modelo al evaluar, guardan las versiones de Python
  y de las librerías; una prueba fija el SHA-256 de los archivos congelados del gran bot y de las señales
  (`config/gran_bot_*.json`, `config/senal_*.json`).

**10. Resultado oficial de los contratos de OKX (2026-12-26, sesión local; registro de errores 77; sin abrir el registro
y ANTES de cambiar el código; ningún criterio de aprobación cambia).** Los pre-registros de los contratos de OKX usan el
resultado oficial de OKX mientras la API lo guarda y, si no, la etiqueta reconstruida del Estudio 54 (regla del 55, que
siguen 56, 60, 64, 69, 70, 71 y H72b), y dan por hecho que OKX lo guarda «pocos días». No es así: OKX lista los
contratos vencidos 35 días con su partida, su liquidación y su resultado, pero a los pocos días les borra el **nombre**
(`instId` vacío), por tandas.
Comprobado el 2026-12-26 en la API pública, mirando solo si cada campo trae algo, nunca su valor: 26 812 contratos de
ETH y BTC (5 y 15 min) desde el 2026-11-21 16:05 UTC, sin huecos y todos con resultado; con nombre, solo los vencidos
desde el 2026-12-21 01:05 (5 min) y el 2026-12-18 23:15 (15 min).
- **Qué pasó:** el registro diario los buscaba por el nombre. Por eso llevan la etiqueta reconstruida los días
  registrados con retraso al empezar (del 2026-10-26 al 2026-11-09, según la carpeta; el oficial seguramente todavía
  estaba en la lista) y 6 señales sueltas (1 de `okx_btc` del 2026-11-25, 3 de `okx_eth` del 2026-12-14 y 2 de
  `okx_btc` del 2026-12-21; su oficial sigue en la lista hoy).
- **Desde hoy** se buscan por la hora de vencimiento, de la que sale el nombre (4 652 de 4 652 contratos con nombre
  coinciden), y un error de OKX en medio de la lista se repite en vez de darla por terminada. Se aplica a los días que
  se registren a partir de ahora.
- **Lo ya escrito no se toca** (regla del registro). Es la misma regla de los pre-registros, no depende de ningún
  resultado y cada fila dice su fuente; la etiqueta reconstruida coincidió con la oficial en 97,8–100 % en el
  desarrollo, y los informes de 55, 60, 64, 69, 70 y 71 dan aparte el acierto con solo las oficiales. Los oficiales de
  esos primeros días ya no están en la lista de OKX.

**11. Tres correcciones y dos reglas de funcionamiento (2026-12-26, sesión local, más tarde que la nota 10; registro de
errores 76, 78 y 79; sin abrir el registro; ningún criterio de aprobación cambia).** Salen de la revisión independiente
de lo escrito ese día.
- **Corrección de la aclaración del 43:** la frase «un máximo de 6 meses» la comparten el 43, el 44, el 46 **y el 49**,
  que le añade la fecha: «hasta un máximo de 6 meses (2027-04-26)». Su código, congelado con el pre-registro, toma esa
  fecha como primer día excluido y termina en la vela del 2027-04-25 (nota del 2026-12-06). El 52, el 55 y el 58
  escriben solo la fecha: el 52 y el 55 terminan en la vela de ese día; el 58, que copia el tope del 49, en la del día
  anterior. Ningún tope cambia.
- **Corrección de la nota 9:** dos de sus 23 hallazgos confirmados, el tope y el final de la muestra del 43, **podían
  cambiar su veredicto**; se corrigieron antes de abrir el registro. Y el primero de los evaluadores revisados es del
  2026-12-14, no del 13.
- **Sobre el orden en la aclaración del 43 y la nota 10:** se subieron antes que el código, pero el cambio ya estaba
  escrito en el PC cuando se redactaron. No se había mirado ningún resultado. Las dos reglas que siguen se escriben y se
  suben antes de tocar el código.
- **El sello del registro ya no se abre solo.** El 2027-01-19 `tbot registro resumen` habría empezado a mostrar los
  aciertos sin pedirlos, y el registro diario de GitHub los habría impreso cada día, con muestras todavía abiertas (43,
  44, 46, 49, 52, 55 y 58 pueden ampliar la suya hasta abril) y las miradas de abril y julio por hacer. Los veredictos
  son mecánicos y no cambiarían, pero es mejor seguir sin mirar. Desde hoy, sea cual sea la fecha, el resumen solo
  muestra conteos; los aciertos se ven con `--abrir`, y cada apertura queda anotada en
  `results/registro/aperturas_del_sello.log`. La puerta de fecha de los evaluadores no cambia.
- **Gate dañado o sin responder** (amplía la nota del 2026-11-14 a H44c y al Estudio 52). Gate solo sirve para
  `resultado_iq`, y la regla de los 5 días solo cubría que no publicara el archivo (o que lo publicara vacío). Con un
  archivo dañado, o con Gate sin responder, el día del blitz quedaba pendiente y a los 14 días se habría declarado
  perdido entero, aunque Binance, Bybit y OKX estuvieran bien. Desde hoy, si eso sigue igual 10 días después de terminar
  el día, el día se registra sin `resultado_iq`, con un aviso. El archivo de Gate del día siguiente (solo cierra las
  etiquetas de los últimos minutos, y en un registro puntual todavía no existe) cuenta como no publicado si falla. No
  depende de ningún resultado, y hasta hoy no se ha perdido ningún día por eso.

**12. Un día a medias espera, y a los 10 días se registra con lo que haya (2026-12-26, sesión local, más tarde que la
nota 11; registro de errores 80; antes de escribir el código y sin abrir el registro; ningún criterio de aprobación
cambia).** Sale de los otros dos informes de la misma revisión. Lo que el registro escribe ya no cambia, y hasta hoy
escribía un día en cuanto cada fuente entregara algo: si Binance hubiera publicado medio día, o si OKX hubiera
contestado con una página vacía (100 minutos), el día habría quedado para siempre con menos señales y sin ningún aviso.
No ha pasado: en los 61 días registrados, a `gran15` no le falta ninguna ventana y a `gran5` solo 2 (2026-12-13, 02:25
UTC). Desde hoy, en todas las carpetas menos `nocturna`:
- **Día a medias.** Si menos de 1 397 de los 1 440 minutos del día (el 97 %) tienen todos los datos que pide el modelo
  de la carpeta (en el gran bot, los de todas las opiniones que usa), el día queda pendiente y se vuelve a pedir en
  cada corrida. Con ese número, perder una sola página de OKX del día ya lo deja pendiente, y ningún día completo se
  frena: en 420 días de desarrollo, el que menos tuvo llegó a 1 435 (velas de DOGE).
- **Resultado oficial de OKX.** Si su lista sigue dando error tras los reintentos y hace falta, la carpeta también
  espera, en vez de usar enseguida la etiqueta reconstruida: OKX guarda los resultados 35 días (nota 10).
- **Archivos de otros días e índice de OKX.** Para registrar un día también se piden las velas de 1 min de Binance de
  los 3 días anteriores (el arranque de las variables; les bastan unas 4 horas), el archivo de Bybit del día anterior,
  los del día siguiente (cierran las últimas etiquetas; si aún no existen se sigue sin ellos, como hasta ahora) y, para
  la etiqueta reconstruida, el índice de OKX. Si alguno falta o está dañado, la carpeta espera, como hasta ahora.
- **Plazo: 10 días después de terminar el día** (el mismo de Gate, nota 11) se registra con lo que haya, con un aviso.
  Así, ni un corte verdadero de una bolsa ni un archivo vecino que no llegue nunca cuestan el día entero, que a los 14
  días la regla mecánica declararía perdido. En Binance hubo 9 días con cortes de 60 a 284 minutos entre diciembre de
  2020 y marzo de 2023, y ninguno desde entonces hasta el final del desarrollo.
- Si falta el archivo propio del día de Binance o de Bybit, o no hay ninguna vela de OKX, no hay con qué registrar:
  sigue pendiente y a los 14 días se declara perdido, como hasta ahora.
- **H16a** decide con la misma función del registro. Un día a medias con menos de 10 días también lo hará esperar (3). Y
  cambia lo que decía su segunda precisión: un archivo de 1 min que Binance no publicara nunca dejaría sin decisiones
  solo su día (y las primeras 4 horas del siguiente), no 4 días, que con el tope de 3 habrían terminado en error sin
  evaluar. El tope sigue igual. El 19 usa esa función después de comprobar que el registro ya tiene todos sus días. Los
  evaluadores que bajan sus propios datos (12, 14, 15, 43 y 72) no cambian.
