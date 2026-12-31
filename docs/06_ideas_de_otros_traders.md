# Ideas de otros traders: qué probamos, qué aprendimos y cómo detectar estafas

> Documento vivo (inicio: 2026-10-25). Reúne las herramientas, consejos y errores que el usuario encuentra en
> redes sociales, videos y vendedores de indicadores. Cada idea se trata como una **pieza que podría mejorar
> nuestro modelo**, nunca como un servicio para contratar. Una idea entra al bot solo si pasa una prueba
> pre-registrada con datos antiguos y luego con datos nuevos (docs/01).

## 1. Lo que dicen los estudios serios sobre los traders de redes

| Estudio | Qué midió | Resultado |
|---|---|---|
| Kakhbod, Kazempour, Livdan y Schürhoff, *Finfluencers* (SFI 23-30; AEA 2025) | Recomendaciones de «finfluencers» en una plataforma de acciones | 28 % con habilidad, 16 % sin habilidad, **56 % «antihabilidad»** (sus consejos rinden peor que el azar). Los de antihabilidad tienen **más seguidores**. Hacer lo contrario de lo que recomiendan daba +1,2 % al mes |
| Chague, De-Losso y Giovannetti, *Day Trading for a Living?* (Brasil, 2013–2015) | Todos los que hicieron day trading en futuros de índice ≥ 300 días | **97 % perdió dinero**; solo 0,4 % ganó más que un cajero de banco; no hay evidencia de que aprendan con la práctica |
| Barber, Lee, Liu y Odean (Taiwán, *Review of Financial Studies* 2011) | Más de 360 000 day traders | La mayoría pierde después de costos; según una reseña, menos del 1 % gana de forma consistente |

**Lección:** la popularidad en redes no mide la calidad. Lo que más se comparte suele ser lo más
entretenido u optimista, no lo que funciona. Por eso aquí nada se acepta sin prueba.

## 2. Errores que se repiten (y cómo los evita el bot)

| Error visto en redes | Ejemplo | Por qué engaña | Cómo lo evita el proyecto |
|---|---|---|---|
| **Sumar «confirmaciones» que dicen lo mismo** | Roger: compras agresivas en verde + CVD en verde + velas verdes + rebote en muro de compras… y el precio cayó | Las tres primeras miden lo mismo: el flujo de los últimos minutos. Tres copias de una señal no son tres señales. Un vendedor pasivo grande puede absorber las compras agresivas, y un muro del libro puede retirarse antes de tocarse (*spoofing*, documentado en cripto) | El modelo pondera cada dato según cuánto predice de verdad. El flujo agresor se probó (Estudio 3) y **no mejoró** la predicción a 15 min. En la literatura solo anticipa segundos |
| **Explicar después lo que no se predijo antes** | El autor respondió: «el precio bajó para buscar stops y liquidez» | Siempre se puede inventar una historia después. Si no se dice **antes**, cuándo ocurrirá, no sirve para operar | Cada regla se escribe y se congela antes de mirar los datos |
| **Reglas contrarias a la tendencia por «sobrecompra»** | Danny: RSI sobrecomprado en diario y semanal → solo ventas | Lo sobrecomprado tiende a seguir subiendo durante un tiempo (momentum) | **Estudio 9:** la regla acierta 46–49 % en BTC, ETH, oro y EUR/USD; pierde en los cuatro |
| **Contar el acierto con repeticiones** | «M2/M3», «gale» | Con 2 repeticiones, una moneda «acierta» 87 % y aun así pierde | docs/05, sección 2: medimos una sola entrada |
| **Winrate sin costos ni tamaño de pérdidas** | Tabla de «Winrate» del Golden BIAS | Un TP pequeño con SL grande da un winrate alto y pierde | Exigimos ganancia esperada neta > 0, no solo acierto |
| **«Habrías evitado tus perdedoras»** | Video oro–DXY: mirar la correlación antes de entrar | Cualquier filtro que opere menos «evita» perdedoras. La pregunta correcta es si evita **más** perdedoras que ganadoras | **Estudio 10:** el filtro quitó el 89 % de las perdedoras y el 90 % de las ganadoras: no mejora nada |
| **Confundir relación simultánea con anticipación** | «El oro y el dólar van al revés» | Es cierto en el mismo momento (correlación −0,40), pero eso no dice qué hará el oro **después** | Solo cuenta lo que se sabe antes de entrar |
| **Captura de una sola operación ganadora** | «XAUUSD buy 10, +9 266 USD», «cobré 9,8 lotes» | Una ganancia no dice nada sin todas las pérdidas. Cerrar parciales no cambia la ganancia esperada | Solo cuentan los historiales completos |
| **Respuestas imposibles de comprobar** | «¿Cómo ves la dirección?» → «descuentos y desplazamientos» | Si no se puede escribir como regla exacta, no se puede probar | Cada regla se escribe completa antes de probarla |
| **Un 50 % que parece «funcionar»** | «El precio rebota en la zona dorada» | Desde la mitad del impulso, cualquier punto da 50 % de llegar arriba antes que abajo: es geometría, no Fibonacci | Se compara siempre con la referencia del azar y con zonas vecinas (Estudio 17) |
| **Mostrar el mejor mes** | Capturas de canales | De 1 000 canales al azar, 124 muestran ≥ 90 % en un mes | Muestra fija y datos nuevos |
| **Comprar indicadores** | Isaac Martínez: «no conozco un solo trader que haya hecho mucho dinero comprando indicadores» | — | Coincide con lo medido: el Golden BIAS reconstruido pierde (Estudio 8) |

## 3. Herramientas de otros probadas hasta hoy

| Fuente | Herramienta | Estudio | Resultado |
|---|---|---|---|
| PDF «El secreto del trading profesional» | Zonas: números redondos, máx./mín. del día anterior, toques | 6 | SIN SEÑAL: no mejora el modelo (BTC, EUR/USD) |
| PDF | Flujo de órdenes y desequilibrio | 3 | SIN SEÑAL a 15 min |
| PDF y grupos de señales | Reentradas M2/M3 (martingala) | docs/02 §6.1, docs/05 §2 | Descartada: no cambia la ganancia esperada |
| Video de «Kronos AI» | Kronos, análogos, Kalman, otro activo (ETH) | 7 | SIN SEÑAL: Kronos solo acierta 50,03 %; análogos y Kalman no aportan. ETH, prometedora (57,0 % frente a 55,8 %) pero no significativa: hipótesis para datos nuevos |
| TradingView «Golden BIAS 200» | SMA15/SMA200, retroceso, sesiones, flechas multitemporales | 8 | SIN SEÑAL: pierde en las 4 versiones |
| Comentario de Facebook (Danny Roggers) | RSI diario + semanal, estructura 4H, entrada 15M | 9 | SIN SEÑAL: acierta < 50 % |
| Video de redes: oro + índice del dólar | Correlación negativa (< 0) + oro en zona de demanda + DXY respetando su zona de oferta | 10 | SIN SEÑAL: 48,2 % a 15 min y 49,9 % a 60 min. El filtro evita el 89 % de las perdedoras… y el 90 % de las ganadoras |
| Video «regla de la primera vela» + capturas de «Smart Money Concept» | Rango de 9:30–9:35 NY, ruptura con FVG, retesteo con envolvente, 3:1 | 11 | SIN SEÑAL: Nasdaq −0,18 R, S&P −0,09 R, oro −0,34 R por operación; TP solo 23–28 % |
| Video «Así se usa Fibonacci» | Retroceso al 50–61,8 % («zona dorada») y extensiones | 17 A | SIN SEÑAL: en BTC, oro y EUR/USD la zona dorada se comporta exactamente como el azar (50,0 / 50,4 / 49,8 % frente a 50 % de referencia) y no es mejor que sus vecinas |
| Video «10 conceptos ICT» | FVG, toma de liquidez, quiebre de estructura, premium/descuento, máximos y mínimos iguales | 17 B | SIN SEÑAL: no mejora el modelo de BTC (log-loss sin cambio; EV baja de +0,048 a +0,038). Un preprint de 2026 tampoco encuentra ventaja en ICT y muestra que el barrido de liquidez predice **continuación** |
| Comentario de Facebook (Roger Va Cr) | Mapa de calor del libro, CVD, muros | — | No se puede probar con datos históricos gratuitos del libro completo. Lo más cercano (flujo agresor) ya falló en el Estudio 3. Candidata futura: profundidad agregada del libro de futuros de Binance |
| Comunidades brasileñas de binarias (blogs, PDF del Catalogador OB, bots de GitHub) | 17 reglas de «cuadrantes»: MHI 1/2/3 mayoría y minoría, Milhão, Torres Gêmeas, Três Vizinhos, Padrão 23, Melhor de 3, 3x1, C3, Moonwalker, «3 velas» | 22 | SIN SEÑAL: 6,6 millones de operaciones en 5 mercados, mediana **50,0 %**; igual que el placebo sin alinear al reloj. Con 2 gales «aciertan» 85–89 % de los ciclos y pierden 13–51 centavos por ciclo |
| Bots de Pocket Option / guías de Quotex (GitHub, India) | SMA3/SMA8 + 3 cierres; EMA20/EMA50 + RSI14; EMA5/EMA20 + RSI 50 | 22 | SIN SEÑAL: 47,6–50,0 % (por debajo del azar) |
| «Listas de señales» (catalogadores) | Horarios HH:MM que acertaron ≥ 80 % en los últimos 10 días | 22 | SIN SEÑAL: al día siguiente aciertan 50,0–51,5 %: es elegir el pasado, no predecir |
| Turn Over (IQ Option, 15 min) | Vela de :45 → contra en la de :00 | 22 | SIN SEÑAL: 51,1–52,4 % |
| smart-lab.ru (Rusia) | Bollinger (20, 2) con reversión, 3 min, 21–24 UTC | 22, 25, 27 | **Desarmada y pasa el desarrollo** (Estudio 27: 57,2 % con precio medio y clic a +10 s en 24 pares). Antes, en el Estudio 22: 53,3–55,6 % (2025–26) y 54,7–57,6 % (2021–25) en divisas. No pasa Holm, cae a 51,5–52,8 % si el empate pierde y se debilita con los años. Candidata P10 (docs/08) |
| 70 canales públicos de Telegram (pt, es, en, ru, id, hi) | Señales publicadas a diario (55 887 extraídas; 33 186 no OTC) | 23 | SIN SEÑAL: con ~20 000 señales publicadas ANTES de la entrada, la primera entrada acierta 49–51 % (como el azar). Lo que anuncian (83–99 %) es con gale; Tigers y VIPBinary publican casi todo después de la hora |
| Video «Le doy $1 000 a ChatGPT para que haga trading por mí» (audio por WhatsApp, 2026-10-30) | Pedir 5 estrategias «rentables» de BTC a ChatGPT, probarlas en TradingView sobre el pasado y quedarse con las 2 que ganaron (+927 % y +1 588 % en 6 meses) | 45 | SIN SEÑAL: elegir las 2 mejores de 5 no predice el semestre siguiente (6 de 10, p = 0,38); rinden +2,7 % por semestre frente a +10,0 % de comprar y mantener. En los últimos 6 meses la mejor dio +9,9 % sin apalancamiento y no llega a +927 % ni con 50×. Ni eligiendo después la mejor estrategia y el mejor apalancamiento de cada semestre desde 2021 se pasa de +687 % (con caída del 86 %) |
| Foros de trading: «operar la curva de capital» (meta-etiquetado de López de Prado) | Seguir operando solo si el sistema viene acertando (últimas 500 operaciones o 7 días ≥ equilibrio) | 48, 49 | **Pasa en desarrollo** con el modelo propio de BTC: el acierto sube ~0,6–0,9 puntos, pero la ganancia total casi no cambia. Confirmación con datos nuevos (Estudio 49, enero) |
| Video «Conecta Claude a TradingView y que haga por ti en menos de 1 minuto» (WhatsApp, 2026-11-15) | Instalar un MCP de terceros (tradesdontlie/tradingview-mcp) y abrir TradingView Desktop con el puerto de depuración 9222 para que Claude cambie el gráfico, ponga indicadores, dibuje máximos y mínimos (de ayer, de la semana y de 52 semanas) y cree alertas. Al final: «uso la IA para crear estrategias rentables y ponerlas en mis cuentas», con capturas de pagos (axi SELECT, Darwinex, certificados de fondeo) y un formulario de nombre y correo | — | **Sin estudio: no es una regla, es un control remoto del gráfico.** No da datos que el bot no tenga (Binance de 1 s, libro de OKX). Los máximos y mínimos de ayer ya se probaron como zonas (Estudio 6, sin señal). Su propio README advierte que puede violar los términos de TradingView (riesgo de que cierren la cuenta), que usa interfaces internas que pueden romperse y que no se debe usar para decisiones automáticas con los datos extraídos. Lo de «estrategias rentables» cumple las alertas 6 y 10 de la sección 4 y termina en un formulario; los dos pagos grandes de la captura (29 274 y 207 397 USD) llevan nombres de otras personas. Pedirle estrategias a una IA ya se probó (Estudio 45) |
| Prompt de «Quantitative Trader y NLP» (WhatsApp, 2026-11-15): redes, foros y comunidades | Sentimiento de Reddit, Telegram, Bluesky y otros; velocidad de menciones; polaridad; divergencia entre narrativa y precio | docs/11 | **SIN SEÑAL.** Ninguna fuente de texto sirve en vivo sin cuenta (Reddit llega 4–6 h tarde). 11 111 titulares de Telegram: la polaridad acierta 50,1 % y las noticias van detrás del precio. La literatura (52 hallazgos) dice lo mismo: el sentimiento predice volatilidad, no dirección |
| Mismo prompt: posicionamiento de la multitud | Ratio largo/corto de cuentas (Binance, Bybit), interés abierto, liquidaciones (Gate), «la multitud siempre pierde» | docs/11 (P7) | **SIN SEÑAL:** AUC 0,500; las liquidaciones copian el movimiento ya ocurrido. Trampa: en los «metrics» de Binance, `create_time` es el inicio del periodo (5 min de futuro si se une mal) |
| Mismo prompt: 13 creencias de las comunidades | «Desplome de las 10», subida del domingo, caída del lunes, venta asiática, hueco del CME, comprar el miedo, squeeze por financiación, números redondos | docs/11 | **Azar (49,5–51 %).** «La tendencia es tu amiga» funciona AL REVÉS a 5–15 min (continúa 47–49 %) → vetos D1 (no seguir la tendencia de 60 min) y D2 (no operar en la apertura de Nueva York), pre-registrados como **Estudio 72**: en el blitz en horas abiertas de IQ, 54,5 % → 55,9 % y +114 → +247 en desarrollo |

**Lo que sí funcionó:** solo el modelo propio de BTC a 1 minuto:
- Estudio 5 (H5a): 56,11 % con datos nuevos y entrada a +10 s;
- Estudio 20: repetido mes a mes en 2025-09 → 2026-10 con el aviso del segundo 50, 57,60 % en 22 129
  operaciones, y **62,5 % cuando el modelo está seguro (p ≥ 0,60)**.

Ninguna herramienta de terceros lo ha mejorado todavía.

**Cómo «aciertan» los canales (Estudios 22 y 23 y el informe local `data/raw/senales_terceros/INFORME.md`):**
1. cuentan como acierto lo ganado tras 1 o 2 gales: al azar eso ya da 87,5 %;
2. ponen los ✅ después o editan las listas;
3. reciclan marcadores, a veces con cifras imposibles;
4. esconden las pérdidas;
5. operan casi todo en OTC (precio propio del bróker, imposible de verificar).

El negocio está en el enlace de registro y el «grupo VIP», no en la señal.

## 3b. ¿Hay gente que acierta 60 % o más de verdad? (2026-10-29)

Pregunta del usuario: «no creo que tiren al azar; debe haber algo detrás de quien acierta todos los días».
Lo que dicen los estudios con datos completos (no capturas de pantalla):

1. **Sí existen traders con habilidad, pero son rarísimos.**
   - En Taiwán (1992–2006, todos los day traders del país), **menos del 1 %** gana de forma predecible y repetida
     después de comisiones. Los 500 mejores del año anterior siguieron ganando unos 0,38 % al día; los peores
     siguieron perdiendo.
   - En Brasil, de 19 646 personas que empezaron a hacer day trading en el mini-índice (2013–2015), solo el 7,9 %
     siguió más de 300 sesiones. De esas, **17 personas (1,1 %) ganaron más que el salario mínimo** y nadie mostró
     aprendizaje.
2. **«Verificado» no quiere decir «rentable».** El sello de Myfxbook solo confirma que los datos vienen del bróker;
   muchas cuentas verificadas pierden. Un acierto alto suele esconder **pérdidas grandes y raras**: muchas ganancias
   pequeñas y, de vez en cuando, una pérdida que se lo lleva todo (martingala, rejillas, operar sin stop). Las
   propias tiendas de robots de MQL5 muestran que sus sistemas de mayor acierto tienen las caídas más profundas.
3. **Lo que se ve en redes está filtrado.** Miles de personas lo intentan y solo se muestran las rachas buenas
   (sesgo de supervivencia). Las cifras de las plataformas («79 % de nuestros Popular Investors ganaron en 2021») las
   publican ellas mismas y no cuentan a los que se fueron.
4. **En binarias, el acierto sí importa, porque el pago es fijo.** Pero ahí aparecen otras trampas, ya medidas en
   este proyecto:
   - el gale (al azar da 87,5 %);
   - el OTC (precio del propio bróker, imposible de verificar);
   - publicar después de la operación.

   En 20 000 señales publicadas por adelantado, la primera entrada acertó 49–51 % (Estudio 23).

**Qué hay «detrás» cuando alguien acierta de verdad:** una ventaja pequeña (55–60 %), en condiciones concretas
(hora, mercado, volatilidad) y medida con disciplina. Es lo mismo que encontramos aquí: BTC a 1 min ~57 % y ~60 %
con alta confianza; la reversión nocturna en divisas ~57 % y ~62 % a las 17 h de Bogotá. **No** hay evidencia de nadie
con 80–90 % sostenido sin martingala ni OTC.

**Cómo lo seguimos comprobando:** la vigilancia hacia adelante de canales (Estudio 32) guarda lo que publican antes
de la operación. Si alguien acierta de verdad, aparecerá ahí, y entonces desarmaremos qué hace.

Fuentes:
- [Barber, Lee, Liu y Odean, *The cross-section of speculator skill: Evidence from day trading* (J. Financial Markets, 2014)](https://ideas.repec.org/a/eee/finmar/v18y2014icp1-24.html)
  y [documento de trabajo](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf);
- [Chague, De-Losso y Giovannetti, *Day Trading for a Living?* (FGV, 2020)](https://repositorio.fgv.br/items/e87d04fc-4b4c-4a56-ab5a-1c84c1afde1b/full);
- [MQL5: los tres mayores aciertos tienen las tres mayores caídas](https://www.mql5.com/en/blogs/post/777108) y
  [por qué un acierto alto puede perder](https://www.mql5.com/en/blogs/post/778171) (blogs de vendedores);
- [Reseña de Myfxbook 2026](https://takeprofitapp.com/en/learn/myfxbook-review-2026);
- [eToro sobre sus Popular Investors (cifras propias)](https://etoro.com/news-and-analysis/copytrader/popular-investors-with-3-or-more-years-profit);
- [Darwinex: atributos invertibles (compara contra 10 000 estrategias al azar)](https://help.darwinex.com/what-are-investable-attributes).

## 3c. Copy trading, plataformas de señales y empresas de fondeo (2026-11-03)

Segunda revisión (martes). Objetivo: encontrar cuentas concretas con historial largo y verificado y desarmar su estilo.
**No se logró:** desde la nube no abren darwinex.com, mql5.com, ideas.repec.org ni thegodfunded.com; solo vi los
resúmenes del buscador, así que las cifras de abajo no están comprobadas en el original.

1. **Copiar aumenta el riesgo, no el acierto.** En un experimento publicado en *Management Science* (2020), ver el éxito
   de otros subió la toma de riesgo y poder copiarlos la subió aún más. Unos dos tercios no copiaron; quienes copiaron
   ya habían elegido antes los activos más riesgosos. Motivo: el que «va ganando» puede haber tenido suerte o haber
   corrido más riesgo, y el que copia hereda ese riesgo sin saberlo.
2. **Tras costos no queda ganancia.** Un estudio de 2018 sobre plataformas de social trading (*Quarterly Review of
   Economics and Finance*) dice que ninguna estrategia de copia da rentabilidad anormal positiva tras costos de
   transacción (modelo de cuatro factores de Carhart).
3. **La persistencia es débil en los extremos.** En asesores de futuros (CTA), algo de persistencia a 3 meses, pero se
   desvanece al mirar solo el mejor y el peor cuartil: el «número uno» de hoy no suele seguir arriba.
4. **Las listas ya vienen filtradas.** MQL5 y Darwinex solo muestran las cuentas que siguen vivas; la mayoría termina
   en silencio (se deja de operar o se cierra la cuenta), no con una pérdida visible. ZuluTrade tuvo que poner avisos a
   proveedores con 100 % de operaciones ganadoras y un tope de pérdida flotante de 700 pips (señal de martingala y de
   operar sin stop).
5. **Empresas de fondeo (datos más grandes, aunque de segunda mano):** en un conjunto de más de 100 000 cuentas de
   10 empresas, el 86 % falló el examen y solo ~7 % llegó a cobrar algo (en promedio ~4 % del tamaño de la cuenta).
   FTMO publica solo totales pagados, no qué parte de sus clientes cobra.

**Pieza útil para el bot:** ninguna regla nueva. Se confirma lo de la sección 3b: no hay evidencia pública verificable
de alguien con ≥ 60 % sostenido en plazos cortos sin martingala; los historiales «verificados» se eligen después de ver
quién sobrevivió. Para desarmar una cuenta concreta hace falta su lista completa de operaciones (CSV de Myfxbook o
Darwinex), y eso solo se puede bajar en una sesión local.

Fuentes (resúmenes del buscador):
- [Apesteguia, Oechssler y Weidenholzer, *Copy Trading*, Management Science 66(12), 2020](https://bse.eu/research/publications/copy-trading)
  y [resumen de la BSE](https://focus.bse.eu/copy-trading-risk-taking/);
- [Estudio de 2018 sobre social trading (QREF, vol. 70)](https://ideas.repec.org/a/eee/quaeco/v70y2018icp160-171.html) (no abrió);
- [Persistencia de CTA (J. Futures Markets, 2010)](https://ideas.repec.org/a/wly/jfutmk/v30y2010i8p725-752.html) (no abrió);
- [MQL5: sesgo de supervivencia en las listas de señales](https://www.mql5.com/en/blogs/post/777995) (no abrió);
- [ZuluTrade explicado (forexop)](https://forexop.com/signals/zulutrade);
- [Tasa de cobro en empresas de fondeo (tradeinformer)](https://www.tradeinformer.com/prop-weekly/what-ftmo-tells-us-about-prop-firm-finances)
  y [The Funded Trader: 1 de cada 20 aprueba (Finance Magnates)](https://www.financemagnates.com/forex/only-1-in-20-traders-pass-prop-firm-challenges-reports-the-funded-trader/).

## 3d. Investigación académica reciente sobre BTC a segundos y minutos (2026-11-07)

Búsqueda pedida por el usuario («busca estrategias, investiga»). Sirvió para diseñar el Estudio 50, no para copiar
nada:

| Trabajo | Qué encontró | Qué nos sirve |
|---|---|---|
| Kim y Hansen, *The Quarter-Hour Effect* (arXiv 2607.09426, 2026). Futuros perpetuos de Binance (BTC, ETH, XRP, SOL, DOGE, ADA), 2021–2024 | Ráfagas de volumen y volatilidad en las marcas de 1, 5 y 15 min (algoritmos que operan con el reloj). El rendimiento de los primeros 10 s tras cada cuarto de hora se puede predecir fuera de muestra (acierto medio 57 %), pero vale unos 0,5 puntos básicos: menos que cualquier costo. El desequilibrio de órdenes del primer tramo anticipa movimientos de 4 a 12 h | La ventaja de nuestro modelo podría vivir en los cierres de minuto. El Estudio 50 lo mide (acierto por segundo del minuto). Nada operable a 3 min |
| Bieganowski y Ślepaczuk, *Explainable Patterns in Cryptocurrency Microstructure* (arXiv 2602.00776, 2026). Libro de órdenes y operaciones de futuros de Binance cada segundo, 2022–2025 | El desequilibrio del flujo de órdenes y el diferencial explican el rendimiento de corto plazo de forma parecida en BTC, LTC, ETC y otras | Apoya usar el desequilibrio comprador/vendedor de las velas de 1 s (`s_tib`, ya en el Estudio 50). El libro de órdenes completo no está en los archivos públicos que usamos |
| Descubrimiento de precio entre futuros de CME y contado de Binance (arXiv 2506.08718, 2025) | Los futuros de CME van ~0,05 s por delante del contado de Binance | Demasiado rápido para una operación manual |

## 3e. Bots públicos de los contratos de 5 min de Polymarket (2026-11-10)

Búsqueda pedida por el usuario («busca más estrategias»). Ninguno publica resultados verificados; se desarmó qué
explota cada uno:

| Bot (GitHub) | Qué hace | Qué medimos |
|---|---|---|
| AllAboutAI-YT/polymarket_bot_beginner; jmazzini/5m-poly-bot | Compra el lado que va ganando en los últimos segundos | En Polymarket (marzo–mayo de 2026) el favorito gana más de lo que dice su precio: +6 a +11 puntos con 15 s por delante (*post hoc*, docs/01, nota del Estudio 59). En OKX, dentro de la ventana casi no hay libro (0,97/0,03). **Estudio 62 (BTC 5 min, segundo 60): NO PASA**: el favorito gana lo que dice su precio (70,3 % pagando 0,723) y al precio real se pierde −0,029 por contrato |
| Novals83/5min-btc-polymarket | Entra con ~2 min por delante si BTC ya se movió 70–100 USD | Es el mismo sesgo del favorito, más temprano (+3 a +4 puntos a los 150–240 s en Polymarket) |
| dearolaf/Polymarket-BTC-5Minutes-Trading-Bot; Josh-Alot/polymarket_5min_bot | Velas y libro de Coinbase o Binance para adivinar la dirección antes de la ventana | Es lo que hace nuestro modelo. **Estudio 59:** al abrir la ventana, Polymarket ya cobraba casi toda esa información (0,555 por un lado que acierta 56,8 %) |
| AI-Degen-69/polymarket-btc-updown-bot | Kelly para el tamaño de apuesta | No cambia la ganancia esperada; ya está en docs/08 (P5) |

**Lección:** en un mercado con muchos bots, la información de los últimos segundos ya está en el precio al empezar
la ventana. La ventaja solo existe frente a quien cotiza sin mirarla, o en sesgos de comportamiento como el del
favorito, que necesitan alguien dispuesto a vender en la ventana.

## 3f. Los resultados publicados por la familia «Gavin» (GavinVIPResults, 2026-11-13)

El canal público GavinVIPResults (vigilado desde el 2026-10-28) publica cada hora la lista de sus operaciones con
«WIN», «WIN¹», «WIN²» o «LOSS». Contando **sus propias listas** del 2026-10-28 al 2026-11-13 (5 138 operaciones, todas
en activos OTC: no se pueden comprobar con un precio real):

| Resultado según el canal | Operaciones | Proporción |
|---|---|---|
| Gana en la 1.ª entrada | 2 562 | 49,9 % |
| Gana en la 2.ª (gale 1) | 1 278 | 24,9 % |
| Gana en la 3.ª (gale 2) | 621 | 12,1 % |
| Pierde las tres | 677 | 13,2 % |

Su «tasa de acierto» publicada (69–74 % en los resúmenes diarios, 86,8 % con gales) es **exactamente lo que da una
moneda al aire**: con 50 % por intento, ganar en alguno de tres intentos es 87,5 %. Ni siquiera con sus propias cifras
la primera entrada supera el azar, y con pago 85 % y martingala la ganancia esperada es negativa (docs/05). Descriptivo,
con las cifras del propio canal (puede haber operaciones repetidas entre listas); no cambia el veredicto del Estudio 32.

## 3g. Literatura del 2026-11-16: fin de semana, apertura de Asia y sesgo del favorito (solo resúmenes)

Las páginas no abren desde la nube (concretumgroup.com, karlwhelan.com, ifo.de dan «host no permitido»); todo sale de
los resúmenes del buscador, sin cifras de rentabilidad verificadas.

- **«Monday Asia Open Effect»** (Zarattini, Pagani y Barbon, *Catching Crypto Trends*, SSRN 2025, rev. oct. 2025): una
  cartera de modelos de tendencia de alta frecuencia en BTC gana más al abrir Asia el lunes; lo atribuyen a liquidez y
  posiciones nuevas que marcan movimientos de varias horas, más fuerte desde mediados de 2020. En contra: Kaiser (Finance
  Research Letters 64, 2024) dice que el «efecto lunes» de BTC no persiste después de 2015 y que la estacionalidad en
  cripto no es robusta. **Lectura:** es tendencia de horas, no de 1 min; no se convierte en estudio (sería buscar una
  franja horaria a posteriori, lo que ya falló con la «catalogación»). Nuestro efecto de fin de semana (H5b confirmada)
  es otro: se mide en datos nuevos y no depende de una hora concreta.
- **Sesgo del favorito en Kalshi** (Bürgi, Deng y Whelan, *Makers and Takers*, CESifo WP 12122 / CEPR DP20631, 2025–26;
  más de 300 000 contratos): los contratos baratos ganan menos de lo que dice su precio (sesgo favorito–longshot); los
  precios mejoran cerca del cierre; los que ponen órdenes en el libro (*makers*) ganan más que los que las toman
  (*takers*); rendimiento medio de −20 % a −22 %. Un blog sin método verificable dice que el sesgo es más fuerte en los
  contratos de 5 min de cripto. **Lectura:** apoya la lógica del Estudio 62 (comprar al favorito dentro de la ventana de
  OKX), ya pre-registrado; no se cambia nada. Y recuerda que en OKX compramos como *taker*: la parte que gana en esos
  mercados es la que deja órdenes esperando (anotado como idea 1d en docs/10, sin estudio).
  **Resultado del Estudio 62 (2026-12-13): NO PASA.** En OKX, al minuto 1 de BTC 5 min, no hay sesgo del favorito
  (calibración casi perfecta); comprando como *taker* se pierden ~3 centavos por contrato.

## 3h. Hyperliquid: el único historial de traders verificado al 100 % (2026-11-17, solo resúmenes)

En Hyperliquid (bolsa de futuros perpetuos en su propia cadena) cada orden y cada cuenta son públicas: es el único
sitio donde el «historial verificado» no depende de una captura ni de un bróker. Las páginas y la API
(api.hyperliquid.xyz, stats-data.hyperliquid.xyz, htx.com, hyprswarm.pages.dev) **no abren desde la nube**; todo sale de
los resúmenes del buscador, sin poder comprobar cifras.

- **La mayoría pierde:** de 1 000 cuentas, 166 con ganancia (16,6 %, The Coin Republic, 2025-06); otro informe con datos
  de Hyperdash da 14 %; otro, 75 % pierde (HTX).
- **Acierto alto ≠ ganancia:** según HyprSwarm, las carteras más grandes aciertan menos del 40 % y son las que más ganan;
  una cuenta con 28 % de acierto ganó 4,48 M USD en 50 operaciones; la de «64,75 % de acierto» es de alta frecuencia (por
  su estilo, probablemente un creador de mercado que cobra el diferencial, no alguien que adivina la dirección).
- **Las listas engañan:** Protos (2025) cuenta cifras de ganancias mal leídas de las tablas de clasificación que se
  difundieron en redes; ordenar por acierto saca arriba a cuentas de poca ganancia.

**Lectura:** confirma las secciones 3b y 3c con datos que nadie puede maquillar: quien acierta ≥ 60 % de forma estable
suele ganar poco por operación o cobrar el diferencial (lo que hace el *maker*, idea 1d de docs/10), no predecir mejor.
No hay estudio: no tenemos acceso a la API desde la nube, y «seguir a las ballenas» es copiar, lo que ya se descartó.
Queda como idea 2b de baja prioridad (docs/10): solo si GitHub Actions llega a la API, medir si las posiciones de las
cuentas grandes anticipan el minuto siguiente de BTC, con pre-registro y datos hasta el 2026-10-25.

## 3i. El «efecto del cuarto de hora» en futuros cripto (2026-11-18, solo resúmenes)

- **Fuente:** Kim y Hansen (UNC), *The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictability in
  Cryptocurrency Futures*, arXiv 2607.09426 (julio de 2026; https://ideas.repec.org/p/arx/papers/2607.09426.html).
  arxiv.org, alphaxiv.org y cryptoslate.com no abren desde la nube: solo resúmenes del buscador; autoría y cifras sin
  verificar en el texto.
- **Qué dice:** la actividad se dispara en los **primeros 10 s** de cada cuarto de hora (sobre todo en la hora en punto)
  y casi desaparece en el bloque siguiente; bajan las operaciones de tamaño «redondo» (bots programados). Con datos
  previos a la marca predicen la dirección de esos 10 s (AUC ~0,60), pero la mejor regla gana en promedio **0,51 pb por
  operación antes de comisiones** (según la reseña de cryptoslate).
- **Lectura para nosotros:** encaja con el Estudio 57 (más volumen en Binance en torno a las marcas de 5 min) y con la
  observación *post hoc* de que nuestro GBM acierta 1–2 puntos menos al entrar en :00/:05… Lo que se puede predecir dura
  10 s y ya pasó cuando entra un clic humano (+10 s); 0,51 pb no paga ni la comisión de Binance Futures (4–10 pb).
  **Sin estudio nuevo:** las variables de «reloj» ya fallaron (Estudio 33) y la brecha en las marcas se confirma con el
  Estudio 58 (enero de 2027). Si el 58 la confirma, la mejora natural es **no avisar en las entradas de :00/:15/:30/:45**,
  pre-registrada aparte con datos nuevos.

## 3j. Horas de financiación de los perpetuos: el «17:00 de Nueva York» de las cripto (2026-11-19, solo resúmenes)

Búsqueda del jueves (mecanismos de liquidez parecidos a la reversión nocturna de divisas). Solo resúmenes del buscador;
mdpi.com no abre desde la nube.
- «Perpetual Futures Contracts and Cryptocurrency Market Quality» (afajof.org, datos de libro 2017–2023; resumen del
  Cornell): alrededor de cada liquidación de la financiación (00:00, 08:00 y 16:00 UTC en Binance) suben el volumen
  al contado y el diferencial, en forma de U dentro del ciclo de 8 h; lo explican por más operadores informados, no
  por presión de precio que luego se devuelva.
- Un artículo de MDPI de 2026 (26 bolsas, 812 símbolos, nov-2025 → ene-2026) ve el máximo del diferencial unas 2 h
  después de esas horas. Es un resultado de diferencial, no de reversión.
- Quantpedia (Padyšák y Vojtko) ve rendimientos horarios de BTC mayores a las 22–23 UTC: es una deriva de horas, no
  algo medible en una vela de 1 min.

**Lectura:** a diferencia de las 17:00 de NY en divisas, aquí el diferencial se abre por información, no por falta de
liquidez; no hay motivo para esperar una reversión. Y la distancia a la financiación ya se probó como variable en el
Estudio 33 (no mejoró la política). **Sin estudio nuevo.**

## 3k. Microestructura de cripto: flujo de órdenes, Hawkes y umbral de confianza (2026-11-23, solo resúmenes)

Búsqueda del lunes (literatura). Solo resúmenes del buscador: mdpi.com, link.springer.com, ceur-ws.org y
delphicalpha.substack.com no abren desde la nube.
- Informe de Delphi Digital (feb-2026, blog sin revisión; https://delphicalpha.substack.com/p/crypto-orderflow-alpha-report-feb):
  con fotos de 1 s de Binance (BTC, ETH, SOL, BNB), las señales de desequilibrio del flujo pierden la mitad de su valor
  en 5 s de retraso. Coincide con nuestro Estudio 15 (la ventaja extra vive en 1–2 s; a +10 s ≈ 0).
- Raffaelli, Cestari, Marazzina y Formentin, «Forecasting Bitcoin price movements using multivariate Hawkes processes
  and limit order book data» (Decisions in Economics and Finance, 2026; precursor https://arxiv.org/abs/2312.16190):
  predicen el signo del siguiente movimiento con eventos del libro. Necesita el libro completo evento a evento, que no
  tenemos en historia pública (Binance solo publica operaciones y velas).
- Kuznetsov, «Blockchain-Native Asset Direction Prediction: A Confidence-Threshold Approach…» (Algorithms 18(12) 758,
  2025; https://www.mdpi.com/1999-4893/18/12/758): separar «hacia dónde» de «cuándo operar» con un umbral de confianza
  posterior; con más confianza, menos operaciones y más ganancia por operación; lo mejor a 400–600 min. Un artículo del
  mismo autor (Applied Sciences 15(20) 11145) dice 82,68 % de acierto con 12 % de cobertura: **no verificado** (no
  pudimos leer el método) y a horizontes de horas, no de 1–5 min.
- Krohn, Mueller y Whelan (ya en la bitácora): las 17:00 de NY son la hora de mayor diferencial y menor volumen en
  divisas; Mueller (BIS, https://www.bis.org/events/221213_bis_bdi_ecb_exchange_rates/mueller.pdf) dice que el patrón
  diario no lo explica el diferencial. Es un patrón de horas; nuestro Estudio 34 mide minutos y sí ve que la reversión
  vive en el diferencial abierto. No se contradicen: son horizontes distintos.

**Lectura:** todo repite dos lecciones que ya teníamos: (1) filtrar por confianza es lo único que sube el acierto, y
(2) la información del flujo dura segundos. **Sin estudio nuevo.**

## 3l. Historial verificado, cuarta pasada: Darwinex, señales de MQL5 y concentración de ganancias (2026-11-24, solo resúmenes)

Búsqueda de los martes (traders con historial verificado). Solo resúmenes del buscador; no se abrieron las páginas.

- **Darwinex (resumen DarwinIA, enero de 2026):** publica rentabilidades medianas a 6 meses y caídas, sin porcentaje de
  acierto, y antes de comisiones (1,2 % de gestión y 20 % de éxito). Es material de la propia empresa.
- **Señales de MQL5 enlazadas a Darwinex:** cuentas sueltas con aciertos muy distintos (57 % en 962 operaciones; 12 % en
  una cuenta con apalancamiento 1:200). Son autodeclaradas y elegidas por quien las publica; no se pueden generalizar.
- **Concentración (Finance Magnates sobre datos de iSAM Securities):** el 1 % de las cuentas minoristas ganadoras se
  llevó el 66,5 % de la ganancia de todos los clientes en un año, y el 5 %, el 85,5 %. Encaja con Hyperliquid (3h).
- **Acierto ≠ ganancia (reseña de Cohen, Makov y Schwartz, «The Winning Trade», 2023; no se leyó el artículo):** la
  mayoría de los minoristas gana más operaciones de las que pierde y aun así el 82 % pierde dinero.

**Lectura:** nada nuevo para probar. Repite lo de 3b, 3c y 3h: el acierto alto no es la medida, la ganancia se concentra
en muy pocos y las listas verificadas no dan reglas desarmables sin el historial completo de cada cuenta (solo en sesión
local, idea 2 de docs/10).

Fuentes: https://blog.darwinex.com/hubfs/DarwinIA_SILVER_GOLD_Darwinex/Recap%20Jan%2026.pdf?hsLang=en ;
https://www.mql5.com/en/signals/2310741 ; https://mql5.com/en/signals/2235392 ;
https://www.financemagnates.com/forex/the-winning-few-top-1-of-retail-traders-cause-two-thirds-of-broker-losses/ ;
https://dataconomy.com/?p=98348 ; https://www.mql5.com/en/blogs/post/775015

## 3m. Modelo de BTC 1 min: perpetuo frente a contado y variables de varios plazos (2026-11-25, solo resúmenes)

Búsqueda de los miércoles (mejorar el modelo de BTC 1 min). Solo resúmenes del buscador; researchsquare.com y mdpi.com
no abren desde la nube.

- **Perpetuo frente a contado, al segundo:** no apareció ningún estudio revisado de 2026 que mida, al segundo, si el
  perpetuo de Binance adelanta al contado. Un preprint de Research Square (sin revisión) compara el perpetuo de Binance
  con el de Hyperliquid: Binance recibe los datos casi sin demora y Hyperliquid ~0,48 s después; su medida de
  adelanto usa casillas de 5 s. Lo demás que circula (perpetuos con 4–10 veces el volumen del contado) son cifras de
  volumen, no pruebas de adelanto, y en parte contenido patrocinado.
- **Variables de varios plazos (revista Forecasting 8(3) 40, 2026):** según el resumen, un AUC de 0,60 no basta para
  operar con ganancia y las variables más útiles son de 4 h o más, no de 1 min.
- **«Separation Index» para el minuto de BTC (arXiv 2406.17083, 2024):** elegir las observaciones más informativas;
  es otra forma del filtro por confianza (Estudios 20–21).

**Lectura:** nada que pruebe algo nuevo. La única pieza no probada es el perpetuo de Binance en los segundos 0–49 del
minuto (idea 2c de docs/10), pero el Estudio 24 (ETH y BTC/USDC en esos segundos) mejoró el log-loss sin mejorar la
política, y el Estudio 15 mostró que la información de segundos se pierde antes del clic a +10 s. No se pre-registra.

Fuentes: https://www.researchsquare.com/article/rs-10147582/v1 ; https://www.mdpi.com/2571-9394/8/3/40 ;
https://arxiv.org/html/2406.17083v2 ;
https://cryptoquant.com/insights/quicktake/6a1c6342ae348e5baf3fbb6a-Bitcoin-Dominates-the-Perpetuals-Arena-as-Altcoin-Derivatives-Heat-Up

## 3n. Reversión nocturna: ¿qué plataformas liquidan divisas con precio medio a esas horas? (2026-11-26, solo resúmenes)

Búsqueda de los jueves (reversión nocturna, 21–24 UTC). Solo resúmenes del buscador; kalshi.com y datawallet.com no
abren desde la nube.

- **Nadex (hoy Crypto.com Derivatives North America, solo EE. UU.):** binarias de divisas de 5 min que liquidan con la
  media de los últimos 10 precios MEDIOS antes del vencimiento (justo lo que nuestra reversión necesita). Pero vencen
  cada 5 min de 18:05 a 17:00 de Nueva York: **cierran de 17:00 a 18:05 NY**, que es exactamente nuestra hora fuerte
  (22 UTC en invierno, 21 UTC en verano). Lectura: quien liquida con precio medio se aparta justo cuando el diferencial
  se abre; refuerza que parte de la reversión es efecto de la cotización (docs/10).
- **IG «digital 100s» de 5 min** (EUR/USD, GBP/USD, AUD/USD, USD/JPY): liquidan con el precio medio de IG; no se pudo
  ver su horario a 21–24 UTC. Es un producto de apuestas con diferencial del Reino Unido, no disponible en Colombia.
- **Kalshi:** existe una serie de contratos de EUR/USD a 15 min (KXEURUSD15M; un ejemplo con vencimiento a las 04:00
  de NY del 2026-10-21). Un registro ante la CFTC de un contrato «EUR/USD por encima/debajo de… en <periodo>» nombra
  como fuente a **Pyth Network** (no se pudo leer la regla exacta de la serie de 15 min). Kalshi dice operar en más de
  140 países sin publicar la lista; no se encontró un bloqueo de Kalshi en Colombia, pero Coljuegos bloqueó Polymarket y
  su presidente llama «apuestas disfrazadas» a los mercados de predicción.

**Lectura:** nada que probar hoy. Kalshi 15 min sería la única vía con precio externo (Pyth), pero falta saber (1) si
abre de 21 a 24 UTC, (2) cómo calcula Pyth el precio a esas horas (medio o no) y (3) si es legal y accesible desde
Colombia. Las tres respuestas requieren una sesión local (kalshi.com no abre desde la nube). Queda como idea 5b de
docs/10, de prioridad baja. No se pre-registra nada.

## 3o. Microestructura, 3.ª pasada: ruido del último precio y quién descubre el precio (2026-11-30, solo resúmenes)

Búsqueda de los lunes. Solo resúmenes del buscador; arxiv.org no resolvió desde la nube (ENOTFOUND).

- **Respuesta de la volatilidad a la tendencia previa** (preprint de noviembre de 2026, https://arxiv.org/abs/2611.04533):
  según el resumen, con muestreo de 2 s el rebote entre compra y venta infla la varianza; los retornos de 1 min casi no
  lo contienen y las medidas se estabilizan desde ~30 s. Encaja con lo nuestro: la ventaja de BTC vive en el último
  precio de Binance y se apaga entre +1 s y +10 s (Estudios 15, 16, 37, 38). No da nada nuevo que probar.
- **Encuesta de predicción de BTC** (https://arxiv.org/abs/2606.00071): atribuye la autocorrelación de corto plazo al
  rebote, al descubrimiento lento del precio y al desequilibrio del flujo; nada sobrevive al agregar a meses.
- **Precio de Coinbase frente a Binance** (NYDIG, https://www.nydig.com/research/correct-coinbase-premium-implies-capital-flight):
  la «prima de Coinbase» habitual mezcla el precio de BTC con el del USDT (BTC-USD frente a BTC-USDT). Es la misma
  frontera que vimos: la ventaja sobrevive en bolsas en USDT (Estudio 41) y no en las de dólares (37, 38).
- Ya conocidos y anotados: Bieganowski y Ślepaczuk (arXiv 2602.00776), Delphi Digital (flujo de órdenes, IC 0,01–0,05),
  Binance frente a Hyperliquid (Research Square rs-10147582), efecto del cuarto de hora (2607.09426).

**Lectura:** nada que probar. Las tres piezas nuevas explican por qué la ventaja depende de la fuente de precio y del
segundo exacto, pero no aportan una variable nueva con datos públicos. No se pre-registra nada.

Fuentes: https://cftc.gov/filings/ptc/ptc121614nadexdcm003.pdf ; https://website-prod.nadex.com/contract-specs-forex ;
https://www.ig.com/en/help-and-support/articles/681865-digital-100s-spread-bet-product-details ;
https://kalshi.com/markets/kxeurusd15m/15minute-eurusd/kxeurusd15m-26oct210400 (no abrió) ;
https://www.cftc.gov/filings/orgrules/rules042623963.pdf ; https://help.kalshi.com/en/articles/14026044-international-access-eligibility ;
https://www.bloomberglinea.com/mercados/el-boom-de-polymarket-y-kalshi-apunta-a-us1-billon-pero-enfrenta-bloqueos-en-america-latina/ ;
https://www.pulzo.com/nacion/bloquean-polymarket-colombia-denuncia-por-apuestas-electorales-PP5102235

## 3p. Historial verificado, 5.ª pasada: quién gana en los mercados de predicción y cuánto acierta el minorista (2026-12-01, solo resúmenes)

Búsqueda de los martes. Solo resúmenes del buscador; kucoin.com y cryptobriefing.com no resolvieron desde la nube
(ENOTFOUND), así que las cifras no se comprobaron en la fuente original.

- **Kalshi, 72,1 millones de operaciones (análisis de Jonathan Becker, según el resumen de KuCoin,
  https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets):** hay una
  transferencia constante de quien toma la orden (*taker*) a quien la deja puesta (*maker*). En contratos a 0,50, los
  *takers* tienen −2,65 % de rendimiento extra y los *makers* +2,66 %. Coincide con Bürgi, Deng y Whelan (ya anotado,
  3g: https://ideas.repec.org/p/cpr/ceprdp/20631.html). Para nosotros: apoya la idea 1d (OKX como *maker*), pero no
  dice nada de la selección adversa en ventanas de 5 min, que es justo el riesgo de esa idea.
- **Kalshi 15 min (OddsShopper, https://www.oddsshopper.com/articles/prediction-markets/kalshi-15-minute-markets):** un
  sitio comercial dice que en esas ventanas la ventaja se la queda el diferencial (los creadores de mercado) y que en
  dos semanas de pruebas con órdenes reales no halló ventaja repetible. Una sola fuente, sin método publicado.
- **Roosevelt Institute (https://rooseveltinstitute.org/blog/since-kalshis-launch-ordinary-users-have-lost-half-a-billion-dollars/):**
  los *takers* minoristas de Kalshi habrían perdido ~583,5 M USD hasta el 2026-05-15, sobre todo en deportes.
- **Polymarket (Galaxy Research, según https://cryptobriefing.com/galaxy-research-polymarket-retail-losses/):** 69,2 % de
  2,9 millones de cuentas minoristas por debajo del equilibrio.
- **Minoristas que aciertan y pierden:** un informe de 2025 citado por
  https://briefglance.com/articles/retail-traders-win-64-of-trades-but-still-lose-money-report-finds da 63,8 % de
  acierto medio con una relación ganancia/pérdida de 0,5 (pierden el doble cuando pierden). Repite a Cohen, Makov y
  Schwartz (ya anotado en 3l).

**Lectura:** nada que probar. Lo nuevo es una cifra más fuerte a favor de dejar la orden puesta en vez de tomarla
(idea 1d), pero sin historial público del libro de OKX con colas no se puede medir el riesgo de que solo se llene
cuando va a perder. La idea sigue esperando a la mirada de enero del Estudio 56. Confirma, otra vez, que «acertar más
de la mitad» no es lo mismo que ganar.

## 4. Señales de alerta de estafa (lista de control)

Si una oferta cumple **dos o más**, trátala como sospechosa:

1. Se paga por Telegram o por mensaje privado, sin factura ni empresa identificable.
2. Código cerrado o «solo invitación», sin forma de revisar las reglas.
3. «Alta precisión», «90 %», «sin pérdidas», sin un registro verificable de señales publicadas **antes**
   de cada operación.
4. Incluye «canal VIP» o «grupo de señales» (el negocio es vender la suscripción, no operar).
5. Cuenta los aciertos con «gale», «M2/M3» o «recuperación».
6. Muestra capturas de ganancias, nunca un historial completo con pérdidas.
7. No menciona costos (spread, comisión, pago de la plataforma, empates).
8. Presiona con urgencia («últimos cupos», «precio sube mañana»).
9. Explica las pérdidas después con historias («cazaron stops») en lugar de reglas fijadas antes.
10. Muestra solo las estrategias que salieron bien en una prueba sobre el pasado (por ejemplo, «2 de 5») y no las prueba en un periodo posterior (Estudio 45).
11. Da señales para activos «(OTC)» de las plataformas de binarias: su precio lo produce la propia plataforma, que también es la contraparte. En IQ Option, el «ETH/USD (OTC)» iba 140 USD por encima del Ethereum real y en otra dirección (2026-11-07, docs/01). Ninguna estrategia basada en el mercado aplica ahí.

**TradingView:** guía de uso y trampas de su backtest en `docs/07_tradingview.md`.

## 5. Cómo traer una idea nueva para probarla

Lo más útil es copiar la regla **exacta**: qué indicador, qué valores, qué marco de tiempo, cuándo se entra,
cuándo se sale y en qué instrumento. Con eso:
1. la regla se escribe y se congela en docs/01;
2. se prueba con años de datos antiguos;
3. si pasa, se confirma con datos nuevos;
4. solo entonces se suma al bot.

Si la regla es vaga, la reconstrucción se declara como interpretación nuestra (así se hizo con el Golden
BIAS).

## Fuentes

- Sesgo del favorito (2026-12-14, solo resúmenes): https://arxiv.org/pdf/2609.12878 ; https://arxiv.org/html/2602.19520v1 ;
  https://arxiv.org/pdf/2610.13593 ; https://www2.gwu.edu/~forcpgm/2026-001.pdf

- Efecto del cuarto de hora: https://arxiv.org/abs/2607.09426 ; microestructura explicable: https://arxiv.org/abs/2602.00776 ;
  descubrimiento de precio CME/Binance: https://arxiv.org/abs/2506.08718

- Finfluencers: https://www.sfi.ch/en/publications/n-23-30-finfluencers ;
  https://www.aeaweb.org/conference/2025/program/paper/i3ry3n4t ; resumen:
  https://quantpedia.com/what-can-we-extract-from-the-financial-influencers-advice/
- Day Trading for a Living?: https://repositorio.fgv.br/items/e87d04fc-4b4c-4a56-ab5a-1c84c1afde1b/full ;
  https://www.cxoadvisory.com/investing-expertise/day-trading-a-bust/
- Taiwán: https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf ;
  reseña con la cifra de < 1 %:
  https://my.tradingview.com/chart/EURUSD/pJsnrpJF-The-Ineffectiveness-of-Day-Trading-A-Critical-Review-of-Empiric
- Spoofing en cripto: https://arxiv.org/pdf/2504.15908 ;
  https://www.elliptic.co/corpus/gen-2504/market-abuse/spoofing-and-layering-in-crypto-order-books-on-chain-and-off-chain-detection-signals.html ;
  https://bookmap.com/blog/how-price-reacts-around-fake-liquidity-bait-walls-and-phantom-size
- Oro y dólar, dependencia cambiante (datos de 5 min, 2017–2019): https://pmc.ncbi.nlm.nih.gov/articles/PMC8566682 ;
  indicador público oro vs DXY: https://jp.tradingview.com/script/FsuB2iFG-Gold-vs-DXY
- Momentum: Moskowitz, Ooi y Pedersen, *Time Series Momentum*: https://papers.ssrn.com/abstract=2089463 ;
  RSI sobrecomprado (practicante): https://sentimentrader.com/blog/overbought-on-every-time-frame
- MCP de TradingView (README con sus advertencias sobre términos de uso y riesgo de la cuenta): https://github.com/tradesdontlie/tradingview-mcp
- Literatura del 2026-11-16: Concretum (SSRN): https://concretumgroup.com/seasonality-in-bitcoin-intraday-trend-trading/ ;
  Kaiser 2024: https://ideas.repec.org/a/eee/finlet/v64y2024ics1544612324004598.html ;
  Kalshi: https://www.ifo.de/DocDL/cesifo1_wp12122.pdf ; https://econpapers.repec.org/RePEc:cpr:ceprdp:20631 ;
  https://www.ucd.ie/economics/t4media/WP2025_19.pdf ; blog de contratos de 5 min (sin verificar):
  https://oddsreference.pages.dev/predictions/research/kalshi-crypto-binary-options
- Hyperliquid (2026-11-17, solo resúmenes): https://www.thecoinrepublic.com/2025/06/16/hyperliquid-crypto-only-166-of-1000-traders-profitable-whats-going-on/ ;
  https://hyprswarm.pages.dev/blog/why-biggest-wallets-worst-win-rate/ ;
  https://www.htx.com/news/data-75-of-traders-on-hyperliquid-are-losing-money-what-are-R2h1lIXH/ ;
  https://beincrypto.com/hyperliquid-traders-profitability ;
  https://protos.com/hyperliquid-leaderboards-confuse-traders-as-hype-hits-all-time-high
- Efecto del cuarto de hora (2026-11-18, solo resúmenes): https://ideas.repec.org/p/arx/papers/2607.09426.html ;
  https://www.emergentmind.com/papers/2607.09426 ; https://cryptoslate.com/the-invisible-opening-bell-inside-cryptos-endless-trading-day/ ;
  líder futuros/contado (resumen de CCN sobre Easley, O'Hara, Yang y Zhang 2024): https://www.ccn.com/analysis/technology/perpetuals-account-majority-crypto-market-behavior/
- Horas de financiación (2026-11-19, solo resúmenes): https://afajof.org/management/viewp.php?n=169764 ;
  https://business.cornell.edu/centers/?p=5984 ; https://www.mdpi.com/2227-7072/14/5/103 (no abre desde la nube) ;
  https://quantpedia.com/strategies/intraday-seasonality-in-bitcoin ; https://ledger.pitt.edu/ojs/ledger/article/view/213

## 3q. Mejorar BTC/ETH a 1 min: literatura, 4.ª pasada (2026-12-02, solo resúmenes)

Búsqueda de los miércoles. Solo resúmenes del buscador; no se abrieron las páginas.

- **Bieganowski y Ślepaczuk (https://arxiv.org/abs/2602.00776):** ya anotado (sección 3k y tabla). El resumen añade que
  usan el *micro-price* de Stoikov (precio medio corregido por el desequilibrio del libro). Requiere el libro de órdenes
  al segundo, que no está en los archivos públicos que usamos para el contado de Binance.
- **«When Does Order Flow Matter?» (https://arxiv.org/abs/2607.09230):** futuros BTCUSDT/ETHUSDT de Binance; predice
  cambios del estado de liquidez, no la dirección. El flujo de órdenes solo suma encima del estado del libro L2.
- **Hawkes en el libro de BTC/USD (https://link.springer.com/article/10.1007/s10203-026-00570-z):** predice el signo del
  siguiente cambio del precio medio (horizonte de eventos, no de 1 min).
- **MDPI Forecasting 2026 (https://www.mdpi.com/2571-9394/8/3/40):** GBM con 37 variables en BTC a ≥ 15 min; dice que un
  AUC de 0,60 no basta para señales rentables. Coincide con nuestra lección: mejorar la medida (log-loss/AUC) no garantiza
  mejorar la política.

**Lectura:** nada que probar. Todo lo nuevo necesita el libro de órdenes al segundo (no público para el contado) o mira
otro horizonte. La idea 2c (perpetuo en los segundos 0–49) sigue en baja prioridad por las razones ya anotadas.

## 3r. Kalshi EUR/USD 15 min y el precio de Pyth a la hora fuerte, 2.ª pasada (2026-12-03, solo resúmenes)

Búsqueda de los jueves (reversión nocturna). Solo resúmenes del buscador; kalshi.com, help.kalshi.com, public.com,
cftc.gov y docs.pyth.network no abren desde la nube, y la API de Kalshi la rechaza el proxy (403). Avance sobre las tres
preguntas de la idea 5b (docs/10):

1. **¿Hay contratos de 21 a 24 UTC?** Probablemente sí, al menos el domingo: el buscador lista contratos con nombres
   `KXEURUSD15M-26OCT041730`, `…041800`, `…041845`, `…041900`, `…042000`, `…042130`
   (https://kalshi.com/markets/kxeurusd15m/15minute-eurusd/kxeurusd15m-26oct041730). Si la hora del nombre es la de Nueva
   York (no confirmado), son las 21:30–01:30 UTC del domingo 2026-10-04, la reapertura semanal. No se vio ninguno de
   17:00–18:00 NY entre semana. Kalshi pausa todo de 03:00 a 05:00 ET por mantenimiento (resumen de una página de Kalshi).
2. **¿Con qué precio liquida?** Páginas de Public.com que ofrecen los contratos de Kalshi
   (https://public.com/prediction-markets/eurusd-15-minutes-26nov231445-75ecwcq) dicen que la partida es el EUR/USD de
   **Pyth** al empezar cada ventana de 15 min y el resultado, el precio de **cierre** de Pyth al final. Un registro ante la
   CFTC de un contrato EURUSD más general nombra a ICE (https://www.cftc.gov/filings/orgrules/rules042623963.pdf); no se
   pudo leer cuál vale para la serie de 15 min. No se pudo ver si el precio de Pyth es medio ni qué hace cuando el
   diferencial se abre. Pyth sigue el horario de CME en metales (pausa de 17:00 a 18:00 ET); para las divisas mayores no
   se encontró (https://docs.pyth.network/price-feeds/pro/faq). El futuro de divisas de CME también pausa de 17:00 a
   18:00 NY (https://www.cmegroup.com/articles/2026/when-fx-futures-pause.html), y Chainlink da divisas de domingo 17:00 a
   viernes 17:00 ET sin pausa diaria (https://docs.chain.link/data-streams/market-hours). Desde el 2026-08-18 Pyth Core
   exige una clave de API.
3. **¿Accesible y legal desde Colombia?** Las fuentes se contradicen: un listado dice «disponible, sin licencia local»
   (https://coinstats.app/prediction-markets/legal/availability/), otro pone a Colombia entre los restringidos
   (https://www.coinperps.com/learn/kalshi-restricted-countries); Kalshi dice que el acceso depende de la región
   (https://help.kalshi.com/en/articles/14026044-international-access-eligibility). Colombia ha bloqueado mercados de
   predicción (Polymarket; https://www.bloomberglinea.com/mercados/kalshi-da-el-salto-al-espanol-tras-el-mundial-y-ubica-la-expansion-internacional-como-prioridad/).

**Lectura (por qué no se pre-registra nada hoy):**
- La ventana de Kalshi es FIJA (cada cuarto de hora) y dura 15 min. Nuestra reversión vive en 3–5 min desde el clic;
  a 15 min, en Deriv, dio 53,8 % (Estudio 39). Lo más probable es que, aun con precio medio, la ventaja se diluya.
- Es un libro de órdenes con bots: el Estudio 59 (Polymarket) mostró que un mercado así ya cobra lo que sabe el modelo.
- Si Pyth pausa a las 17:00 NY como sus metales, la hora fuerte quedaría fuera, igual que en Nadex (sección 3n).
- Para medirlo haría falta el historial de 1 min de Pyth (`benchmarks.pyth.network`), que no abre desde aquí.

Queda como idea 5b de baja prioridad, con un paso concreto para una sesión local (docs/10).

## 3s. Microestructura y reversión, 4.ª pasada del lunes (2026-12-07, solo resúmenes del buscador)

arxiv.org no se pudo abrir (límite de comprobaciones de la red de la nube); todo sale de los resúmenes del buscador.
- **Nuevo:** *Short-horizon mean reversion in cryptocurrency markets: a matched cross-market measurement*
  (https://arxiv.org/pdf/2608.21888, 2026). Según el resumen: en 183 pares de cripto hay reversión a 15 min (el signo del
  siguiente cuarto de hora tiende a ir contra el anterior) fuera de muestra, y en 187 acciones y ETF de EE. UU. es demasiado
  débil. No se pudo leer el tamaño del efecto ni si sobrevive a costos.
  - Lectura: es una reversión de 15 min sobre 15 min; nuestro modelo de 15 min (Estudios 18, 60 y 67) ya ve los
    retornos de 15 y 60 min como variables (`cum15`, `cum60`) y no pasó con pago 85 % (Estudio 18). Probarla sola sería una
    variante de lo ya probado; queda anotada sin estudio. Si algún día se lee el texto y el efecto supera ~54 % de signo,
    pasaría a idea con su propio pre-registro (datos hasta el 2026-10-25).
- Ya conocidos: efecto del cuarto de hora (2607.09426), microestructura explicable (2602.00776), Krohn, Mueller y Whelan
  (las 17:00 de NY, mayor diferencial y menor volumen; base de la reversión nocturna), CME sobre la pausa de 17:00–18:00
  NY (https://www.cmegroup.com/news/2026/when-fx-futures-pause.html).
- Procesos de Hawkes sobre el libro de BTC/USD (Springer, https://link.springer.com/article/10.1007/s10203-026-00570-z):
  necesitan el flujo de eventos del libro, que no es público (misma conclusión que la sección 3q).

## 3t. Historial verificado, 4.ª pasada del martes (2026-12-08, solo resúmenes del buscador)

Las páginas no se pudieron abrir desde la nube (ideas.repec.org y kucoin.com no resuelven); todo sale de los resúmenes
del buscador y de noticias que citan los trabajos.
- **Polymarket, 1,72 millones de cuentas (2023–2025), documento de trabajo de London Business School y Yale** (según
  https://www.theblock.co/amp/post/398902/skilled-polymarket-traders-are-a-3-minority-and-everyone-else-funds-their-gains-study
  y https://news.bitcoin.com/polymarket-study-finds-3-14-drive-accuracy/): solo el **3,14 %** son «ganadores con
  habilidad» (su flujo predice el movimiento corto del precio y el resultado final); 29,0 % «ganadores con suerte»,
  61,4 % «perdedores con suerte» y 6,4 % «perdedores sin habilidad». Para separar habilidad de suerte usan un método de
  **signos al azar** (comparan con lo que daría apostar con el mismo tamaño y el lado sorteado), que es nuestra prueba
  placebo. Junto con los creadores de mercado se llevan más del 30 % de las ganancias.
- **Motley Fool, ~313 000 billeteras de Polymarket** (https://www.fool.com/research/prediction-markets-vs-stock-market-returns/):
  más del 82 % perdió en lo resuelto en 2025; el 1 % de arriba se llevó ~85 % de las ganancias. Bloomberg (2026-04-29,
  https://bloomberg.com/news/newsletters/2026-04-29/most-traders-lose-on-polymarket-and-winners-look-like-bots): los
  ganadores «parecen bots».
- **Acierto alto que engaña** (blogs y un informe de prensa, cifras ilustrativas): un informe de abril de 2026 da un
  acierto medio de 63,8 % de los minoristas con una relación ganancia/pérdida de 0,5, es decir, pierden
  (https://briefglance.com/articles/retail-traders-win-64-of-trades-but-still-lose-money-report-finds); los rastreadores
  de billeteras inflan el acierto contando mercados casi decididos (99 % → 63–71 %).
- **Lectura para el bot (sin estudio):**
  - lo que ya sabíamos se repite con otra base de datos: quien gana de forma repetida es una minoría que opera como una
    máquina (rápida, con flujo informado) o que deja la orden puesta; no hay reglas sencillas que copiar;
  - la pieza útil es el **método**: medir la habilidad contra un placebo de signos al azar con el mismo tamaño. Ya lo
    hacemos en los estudios de canales (Estudio 32) y en la verificación adversaria; no hace falta nada nuevo;
  - refuerza el aviso del Estudio 59: en los mercados «sube/baja» la contraparte suele ser esa minoría informada; la
    respuesta para OKX la da el Estudio 56 (libro grabado), no una búsqueda más.
- Darwinex, eToro y Myfxbook: la búsqueda no dio nada nuevo frente a las secciones 3b y 3c.

## 3u. Sesgo del favorito en mercados de predicción y microestructura, 5.ª pasada del lunes (2026-12-14, solo resúmenes del buscador)

arXiv no se pudo abrir desde la nube (el dominio no resuelve); todo lo de abajo sale de los resúmenes del buscador.
- **Cardozo y Rivero-Wildemauwe, *The Favorite-Longshot Bias in Prediction Markets: Evidence from Polymarket*** (arXiv
  2609.12878, septiembre de 2026; https://arxiv.org/pdf/2609.12878): 588 millones de operaciones. En **cripto** y
  política el sesgo es de dos lados: los contratos baratos pierden ~13–15 % y los favoritos ganan «poco» (sin cifra
  en el resumen); en deportes no. No separa los contratos de 5 o 15 min. **Lectura:** coincide con el Estudio 62 de
  hoy: en OKX, al precio medio, el favorito de BTC 5 min al minuto 1 ganó +0,006 por contrato (casi nada), y al
  precio real del libro −0,029. El sesgo, si existe, es más pequeño que el diferencial.
- **Le, descomposición de la calibración** (arXiv 2602.19520, febrero de 2026; https://arxiv.org/html/2602.19520v1):
  el sesgo crece con el tiempo que falta para el cierre; Polymarket mejor calibrado que Kalshi. Lo nuestro (5 min) es
  el extremo corto, donde se espera el sesgo mínimo: coherente con el 62.
- **Sesgo variable en el tiempo, mercados de clima de Polymarket** (arXiv 2610.13593; https://arxiv.org/pdf/2610.13593):
  el favorito queda **sobrevalorado** en las últimas 1–12 h, al revés que en cripto. Otra categoría; nada que probar.
- **Bürgi, Deng y Whelan (Kalshi)** y **GWU 2026-001** (https://www2.gwu.edu/~forcpgm/2026-001.pdf): ya anotados en 3g;
  el sesgo pesa más para quien toma la orden (*taker*). Refuerza la idea 1d (OKX como *maker*), que sigue sin datos.
- Microestructura (orden de flujo a 1 min en BTC): solo salieron trabajos ya anotados (2602.00776, 2607.09426) y un
  documento de trabajo de un autor con 3 días de datos (sin valor como evidencia).

**Conclusión:** ningún estudio nuevo. Lo leído explica el resultado del Estudio 62 en vez de abrir otra vía.

## 3v. Historial verificado, 5.ª pasada del martes (2026-12-15, solo resúmenes del buscador)

Dos búsquedas; las páginas no se abrieron (solo resúmenes). Nada nuevo que se pueda probar con datos públicos:
- **Las listas de copy trading esconden a los que pierden tarde** (https://brokerlistings.com/research-hub/copy-trading-blow-ups,
  sitio comercial, no revisado por pares): en cTrader Copy una estrategia sigue visible hasta perder el 90 %; ningún
  regulador publica cuántas sobreviven. En MQL5 aparecen cuentas con 95 % de acierto, 40 % de caída y factor de
  beneficio 1,06: acertar mucho no es ganar (como la martingala, docs/02 6.1).
- **A quién copia la gente:** por popularidad, que casi no se relaciona con el rendimiento (https://www.arxiv.org/pdf/2507.01817);
  las tablas de «los más rentables» empujan a arriesgar más (https://www.andrew.cmu.edu/user/nicolasc/publications/Kawai-CHI24.pdf).
- Sin estudio nuevo: refuerza la regla de mirar la ganancia neta y la caída, nunca el porcentaje de acierto solo.

## 3w. Reversión nocturna y el cambio de día de Nueva York, 3.ª pasada del jueves (2026-12-17, solo resúmenes del buscador)

Una búsqueda; las páginas no se abrieron (solo el resumen del buscador). Nada que no supiéramos:
- Los futuros de divisas de CME paran de 17:00 a 18:00 de Nueva York, mientras los brókeres siguen cotizando
  (https://www.cmegroup.com/articles/2026/when-fx-futures-pause.html); en ese tramo se ensancha el diferencial y, en un
  ejemplo, el precio «rebota» minutos después (ilustración, no medida).
- Un estudio de BidFX (resumen de prensa, https://www.globaltrading.net/?p=27059) describe diferenciales más anchos y
  menos liquidez de 16:00 a 18:00 de Nueva York en los pares del G10, porque los motores de precios de los bancos se
  reinician a las 17:00.
- Coincide con el Estudio 34 (la ventaja vive en los minutos de diferencial 3–60 veces lo normal). Sin estudio nuevo.


## 3x. Literatura del lunes: maldición del ganador al elegir entre muchas estrategias (2026-12-21, solo resúmenes del buscador)

Tres búsquedas; las páginas no se abrieron (solo resúmenes). Lo de microestructura ya estaba anotado (2602.00776,
2607.09426, 2607.26245). Lo nuevo es de método y toca justo al Estudio 14 (XRP fue la mejor de 7 monedas):
- Un preprint de 2026 sobre 652 señales mecánicas en acciones grandes de EE. UU. (https://www.preprints.org/manuscript/202610.1262,
  sin revisión de pares): la ganadora de una búsqueda de 256 estrategias daba +432 pb al año en el pasado y −84 pb
  fuera de muestra.
- La maldición del ganador en la elección de modelos (Hansen, https://www.tse-fr.eu/sites/default/files/medias/stories/SEMIN_10_11/ECONOMETRIE/hansen.pdf)
  y el sesgo de elegir el máximo, que se acumula sobre todo con pocas observaciones (https://arxiv.org/abs/2602.19481).
- Consecuencia: ninguna estrategia nueva que probar. Refuerza que H14b (XRP sola) solo cuenta con datos nuevos y que
  lo esperable es que rinda menos que en el desarrollo (57,46 %).

## 3y. Historial verificado del martes: rankings de Darwinex y estudio de copy trading de bolsas (2026-12-22, solo resúmenes del buscador)

Dos búsquedas; las páginas no se abrieron (solo resúmenes del buscador). Nada nuevo que desarmar:
- Los resúmenes mensuales de DarwinIA (p. ej. https://blog.darwinex.com/hubfs/DarwinIA_SILVER_GOLD_Darwinex/Recap%20Jan%2026.pdf?hsLang=en)
  ordenan por ganancia del mes con caída a 6 meses; no dan acierto ni dicen qué estrategia usa cada uno. Darwinex
  reescala todo a un mismo riesgo (VaR mensual 6,5 %), por eso el resultado del inversor difiere de la cuenta del
  operador; un usuario se queja de que los costos hacen inviable el scalping (respuestas en
  https://nz.trustpilot.com/review/www.darwinex.com).
- Un blog de KuCoin (parte interesada; estudio original no encontrado) resume un análisis de 90 días y >100 000
  seguidores en Binance, Bybit y MEXC: 97 % de los líderes ganan en su cuenta, pero solo 43,6 % dan ganancia a quienes
  los copian (entrada más tarde y otro deslizamiento), y marca un acierto > 80 % como señal de riesgo oculto
  (https://www.kucoin.com/blog/id-is-crypto-copytrading-profitable-in-2026).
- Coincide con lo aprendido (Estudios 15/16 y 37–38): la ventaja corta vive en los primeros segundos y en el precio de
  quien liquida; quien copia llega tarde. Sin estudio nuevo.

## 3z. BTC 1 min del miércoles: literatura con datos de segundos (2026-12-23, solo resúmenes del buscador)

- Una búsqueda (predicción de la dirección de BTC a 1 min con variables de segundos, fuera de muestra) no dio ningún
  trabajo nuevo con ese diseño. Lo más cercano ya estaba anotado (velas de 1 s de los perpetuos de Binance,
  https://arxiv.org/pdf/2602.00776).
- Avisos de método: un trabajo de predicción por minutos insiste en la fuga temporal cuando el objetivo dura más que el
  paso entre predicciones (https://www.atlantis-press.com/article/126029298.pdf), algo que ya cubrimos con la purga. Un
  preprint de diciembre de 2026 prueba 20 modelos para la dirección del día siguiente y ninguno supera a un pronóstico
  constante en log-loss (https://arxiv.org/abs/2612.18797, citado por https://www.mql5.com/en/blogs/post/785394). A
  15 min, AUC de 0,57–0,61, insuficiente según sus autores (https://www.mdpi.com/2571-9394/8/3/40). Nada que desarmar y
  ningún estudio nuevo.

## 3aa. Reversión nocturna del jueves: liquidez al cierre de Nueva York, 4.ª pasada (2026-12-24, solo resúmenes del buscador)

- Dos búsquedas (reversión y liquidez a las 17:00 de Nueva York; reversión de fin de día en divisas con datos de alta
  frecuencia) devolvieron lo ya anotado: CME sobre la pausa de los futuros
  (https://www.cmegroup.com/articles/2026/when-fx-futures-pause.html), BidFX (https://www.globaltrading.net/?p=27059) y
  Krohn, Mueller y Whelan (https://www.bankofcanada.ca/wp-content/uploads/2021/10/swp2021-48.pdf).
- Única pista nueva, del resumen de un trabajo de congreso de 2020 con datos de 5 min de nueve monedas
  (https://benny.aeaweb.org/conference/2020/preliminary/paper/2dedYfDH, no se leyó el texto): el patrón de deriva y
  reversión sería más fuerte con volatilidad esperada alta (opciones o VIX). **Ya medido en lo nuestro:** en el Estudio 28
  (informativo), con la volatilidad del día anterior alta 55,1 % y baja 55,6 %: no cambia nada. Y el Estudio 34 mostró
  que la ventaja vive en los minutos de diferencial abierto, no en los días agitados. Sin estudio nuevo.

## 3ab. «El largo plazo es más fácil de predecir» y «pongo 100 y bajan hasta quedar en 0» (2026-12-26, idea que le dieron a Fredy; Estudio 73)

**Veredicto: cierto a medias.** Una bolsa entera, comprada sin multiplicador y aguantada 10 años, terminó arriba el
89–95 % de las veces en 4 de las 5 medidas; en Japón, el 69 %. Eso es la tendencia histórica de mercados que crecieron,
no saber a dónde irá el precio, y no vale para divisas ni para una acción suelta. Además, «el monto baja hasta quedar en
0» describe un producto **con multiplicador**, donde esperar no salva.

**Lo medido (Estudio 73, docs/01; precios diarios hasta el 2026-10-25):**
- termina arriba, S&P 500: 52 % al día siguiente, 60 % al mes, 70 % al año y 89 % a los 10 años (con solo 9 periodos
  distintos). Japón, 65 % al año y 69 % a los 10; tardó 34 años en volver a su máximo de 1989. Divisas, 48–52 % al año;
- con multiplicador, los 100 llegaron a 0 antes de un año en el 69 % de las compras de BTC con ×10 y en el 60 % de las
  del S&P 500 con ×20. De las compras de BTC que al año estaban arriba, el 57 % ya había quedado en 0 por el camino
  (informativo, calculado después);
- dos reglas conocidas (media de 10 meses, 12 meses atrás) no aciertan el mes siguiente más que decir siempre «sube» en
  7 de 8 mercados de bolsa, oro y cripto; en divisas alguna acertó algo más, sin distinguirse del azar;
- la bolsa de EE. UU. ya sube a 1 año 7 de cada 10 veces: demostrar que alguien acierta 8 de cada 10 tomaría más de un
  siglo. A 1 minuto, comprobar un modelo toma unas semanas.

**Lo que dicen los estudios** (cada cifra, comprobada en su fuente por un segundo agente):
- En 39 países desarrollados, quien invierte en bolsa a 30 años pierde poder de compra con una probabilidad del 12 %
  (solo con datos de EE. UU., 1 %). Japón, de 1989 a 2019: −21 % contando la inflación
  (https://corpgov.law.harvard.edu/2021/12/13/stocks-for-the-long-run-evidence-from-a-broad-sample-of-developed-markets/).
- De 1900 a 2025, sobre la inflación: 6,6 % anual en EE. UU. y 4,5 % en el resto del mundo
  (https://rpc.cfainstitute.org/sites/default/files/docs/research-reports/rf_ibbotson_2026_exponentialwealth_section-3_online.pdf).
- Predecir la bolsa es otra cosa: los modelos llevaban 30 años fallando (Welch y Goyal, 2008,
  https://econpapers.repec.org/RePEc:oup:rfinst:v:21:y:2008:i:4:p:1455-1508). Con las variables usuales, que cambian muy
  despacio, la predicción **parece** mejorar con el plazo aunque no haya ninguna (Boudoukh, Richardson y Whitelaw, 2008,
  https://econpapers.repec.org/RePEc:oup:rfinst:v:21:y:2008:i:4:p:1577-1605).
- Divisas: de 1 a 12 meses, ningún modelo superó a suponer que el precio se queda igual (Meese y Rogoff, 1983,
  https://users.ssc.wisc.edu/~behansen/390/MeeseRogoff.pdf); ningún plazo se predice mejor de forma sistemática (Rossi,
  2013, https://econ-papers.upf.edu/papers/1369.pdf).
- Acciones sueltas: el 58 % de las de EE. UU. rindió, en toda su vida, menos que las letras del Tesoro (Bessembinder,
  https://wpcarey.asu.edu/sites/default/files/2021-10/do-stocks-outperform-treasury-bills.pdf).
- Profesionales: a diciembre de 2025, el 79 % de los fondos de grandes empresas de EE. UU. rindió menos que el S&P 500
  en 1 año y el 93 % en 20 (SPIVA, en fuente secundaria:
  https://walnutinvest.com/stats/active-fund-underperformance-spiva).
- Reglas de tendencia: ganaron en 58 de 58 futuros (Moskowitz, Ooi y Pedersen, 2012,
  https://fairmodel.econ.yale.edu/ec439/jpde.pdf), pero una revisión halló poca evidencia de predicción (Huang y otros,
  2020, https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:774-794) y otra, resultados publicados muy
  exagerados (Zakamulin, 2014, https://ideas.repec.org/a/pal/assmgt/v15y2014i4d10.1057_jam.2014.25.html).

**Cómo saber qué producto es:**

| | Comprar y esperar | Con multiplicador, margen o CFD |
|---|---|---|
| La pantalla muestra | cuántas acciones, partes de un fondo o monedas son tuyas | ×5, ×30, 1:20, margen, precio de liquidación, «stop out», swap o tarifa nocturna |
| Los 100 llegan a 0 | si el activo cae 100 % | si cae 100 ÷ multiplicador: con ×10, 10 %; con ×100, 1 % |
| Si luego se recupera | sigues dentro | ya cerraron tu operación |
| Costo de esperar | el de administración o custodia, si lo hay | por noche y sobre el total, no sobre los 100 (los multiplicadores de Deriv, una comisión al abrir) |

- Lo más parecido a lo que cuenta Fredy son los multiplicadores de Deriv: como mucho se pierde lo puesto y se cierran
  solos. Su documento oficial (el europeo, de divisas) los pone en riesgo 7 de 7 y dice que, en general, **no son para
  inversiones a largo plazo** (https://docs.deriv.com/regulatory/kid/kid_deriv_multipliers_forex.pdf).
- En divisas con margen de IQ Option, las posiciones se cierran solas cuando el nivel de margen baja al 50 %
  (https://blog.iqoption.com/en/margin-trading-how-does-it-work/). Deducción nuestra, no de la página: una operación puede
  perder más que lo puesto en ella y gastar el saldo de la cuenta.
- Costo por noche: IG cobra (3 % + tasa SOFR) ÷ 360 sobre el total de la posición
  (https://www.ig.com/en/help-and-support/articles/865613-what-is-overnight-funding-how-is-it-charged-and-how-is-it-calculated).
  Con la SOFR en 4,19 % (2026-12-23), 100 con ×5 pagan unos 36 al año aunque el precio no se mueva (cálculo propio).
- Entre el 74 % y el 89 % de las cuentas de particulares con CFD perdía dinero (ESMA, 2018,
  https://www.esma.europa.eu/press-news/esma-news/esma-agrees-prohibit-binary-options-and-restrict-cfds-protect-retail-investors);
  hoy XTB declara 78 % y CMC Markets 69 %.

**Colombia.** Promocionar forex necesita autorización de la Superintendencia Financiera, y una persona natural no puede
hacerlo (https://www.superfinanciera.gov.co/publicaciones/10115325/de-que-se-trata-el-mercado-forex/). La lista oficial
de entidades vigiladas (https://www.superfinanciera.gov.co/publicaciones/13067/) o la línea 01 8000 120 100 dicen si una
empresa lo está. Su frase de 2021 «no hay ninguna plataforma autorizada» quedó vieja (la prensa informó de una en 2024):
mirar siempre la lista, uno mismo y con el nombre exacto (hay quien usa nombres parecidos), nunca preguntarle a quien
ofrece el negocio. Y «autorizada» no quiere decir «segura». Nunca con dinero prestado ni con el que se necesita para
vivir.

**Qué queda para el bot:** nada que añadir. El largo plazo no necesita señales y no se puede comprobar en poco tiempo.
Información general, no una recomendación de inversión.

## 3ac. «Una operación de trading a largo plazo»: ¿es rentable? (2026-12-26, pregunta de Fredy; Estudio 74)

**Veredicto: depende de qué se compra, del multiplicador y de cuánto cobran por mantenerla abierta.** Sin multiplicador
y en una bolsa entera, en el pasado dejó ganancia. Con multiplicador, la ganancia media quedó demostrada en 4 de los 5
índices y en el oro solo con el cobro barato; con ×10, entre 33 y 50 de cada 100 quedan en 0. Con lo que cobra hoy IQ
Option no se demuestra ganancia a 1 año en ningún mercado (el promedio aún es positivo en el Nasdaq y el oro), salvo
Bitcoin, y ahí sale de unos pocos años. En divisas, no. Apostar a que baja, no.

**Lo medido (docs/01; comprar y esperar 1 año; ganancia media por cada 100 y cuántas quedan en 0):**

| | Sin multiplicador | ×2, cobro barato (2,5 %) | ×2, IQ Option | ×10, cobro barato | ×10, IQ Option |
|---|---|---|---|---|---|
| S&P 500 | +8; 0 % | +11; 2 % | −5 (sin demostrar); 4 % | +46; 43 % | −9 (sin demostrar); 56 % |
| Oro | +13; 0 % | +21; 0 % | +2 (sin demostrar); 0 % | +93; 33 % | +22 (sin demostrar); 47 % |
| EUR/USD (barato: 0,3 %) | 0 (sin demostrar); 0 % | 0 (sin demostrar); 0 % | −2 (sin demostrar); 0 % | −1 (sin demostrar); 24 % | −6 (sin demostrar); 25 % |
| Bitcoin (barato: 6 %) | +142; 0 % | +246; 30 % | +241; 31 % | +841; 70 % | +824; 71 % |

- El promedio con ×10 engaña: junta operaciones que quedan en 0 (43 de cada 100 en el S&P 500, con cobro barato) con
  otras que ganan mucho; sin el 5 % mejor, el del S&P 500 baja de +46 a +25. Cinco años seguidos poniendo todo el saldo
  en el S&P 500 con ×10 y cobro barato terminan en 0 el 93 % de las veces.
- Bitcoin: la mayor parte de la ganancia (78 % sin multiplicador, 84–89 % con multiplicador) viene de comprar en 2016,
  2017 y 2020. Las compras de 2025 (hasta el 25 de octubre) con ×5 o ×10 quedaron todas en 0.

**Lo que cobran por mantenerla abierta** (sobre el total de la posición, no sobre lo puesto; con ×10 se multiplica por
10). Fuentes abiertas por un agente y comprobadas por otro el 2026-12-26; las de IQ Option, además, por la sesión
principal, sin iniciar sesión:

| Dónde | Cobro al comprar | Fuente |
|---|---|---|
| IQ Option, índices (US500 y otros) | 0,029 % por noche = 10,6 % al año | https://iqoption.com/es/indices/US500 |
| IQ Option, acciones y fondo SPY | 0,0438 % = 16,0 % | https://iqoption.com/es/etfs/SPY |
| IQ Option, oro | 0,0331 % = 12,1 % | https://iqoption.com/es/commodities/XAU |
| IQ Option, EUR/USD | 0,0024 % = 0,9 % | https://iqoption.com/es/forex/EURUSD |
| IQ Option, Bitcoin / Ethereum | 0,0247 % = 9,0 % / 0,0384 % = 14,0 % | https://iqoption.com/es/crypto/BTC y /ETH |
| IG, índices de EE. UU. | 3 % + SOFR (4,19 %) = 7,2 %; abona los dividendos | https://www.ig.com/en/help-and-support/articles/865613-what-is-overnight-funding-how-is-it-charged-and-how-is-it-calculated |
| OANDA, índices | 2,5 % + tasa de referencia | https://www.oanda.com/bvi-en/cfds/financing-costs |
| Perpetuos de Binance (real, 2020-01 → 2026-09) | BTC 11,7 %; ETH 13,8 % (desde 2022, 6,6 y 6,0 %) | archivos públicos de financiación, recalculados |

- IQ Option solo cobra la noche con multiplicador mayor que ×1; el viernes cobra triple, menos en cripto. Sus tarifas
  cambian cada semana: estas son las del 23 al 29 de diciembre. Da el porcentaje, pero no dice sobre qué monto: que sea
  sobre el total es lo normal en estos productos y el supuesto del estudio. Si fuera así, con ×10 en un índice son unos
  106 al año por cada 100 puestos. En sus divisas cierra sola la posición con el nivel de margen en 50 %
  (https://blog.iqoption.com/en/margin-trading-how-does-it-work/).
- Se puede perder más que lo puesto en la operación: IQ Option solo promete que las pérdidas «nunca superarán el saldo
  de tu cuenta» (sus páginas de cada instrumento). El estudio supone que lo peor es quedar en 0.
- En la pantalla se reconoce por «Apalancamiento», «Tarifa nocturna», «CFD» o «Futuros perpetuos».
- Los multiplicadores de Deriv no sirven para meses en cripto: el mínimo es ×100 y vencen a los pocos días.

**Lo que le pasa a la gente** (ninguna fuente seria compara aguantar meses con operar en el día):
- Australia, julio de 2023 a junio de 2024: el 68 % de los clientes particulares de CFD perdió y el 29 % ganó
  (https://download.asic.gov.au/media/tq0he35c/rep828-published-20-january-2026.pdf).
- Reino Unido, antes de limitar los multiplicadores: perdió el 82 %
  (https://www.fca.org.uk/publication/consultation/cp16-40.pdf).
- Clientes europeos activos, 2015–2019: perdió el 84 % y el 47 % perdió casi todo lo puesto (90–100 %)
  (https://www.iki.bas.bg/Journals/EconomicStudies/2021/2021-4/3_Peshev.pdf).
- Bajar el multiplicador ayuda: al limitarlo en EE. UU., quienes usaban el más alto perdían un 44 % al mes y pasaron a
  perder cerca de un 40 % menos, pero siguieron perdiendo
  (https://corpgov.law.harvard.edu/2019/06/13/should-retail-investors-leverage-be-limited).
- Seguir tendencias con profesionales: 3,4 % anual en 2000–2025, con 8 años en rojo de 26 (índice Barclay CTA).

**Qué queda para el bot:** nada que añadir: no es una señal. Se podría seguir una operación así en simulado para verla,
pero no comprobaría nada (docs/06, 3ab). Información general, no una recomendación de inversión.

## 3ad. Literatura del lunes: precio de la última operación frente al precio medio (2026-12-28, solo resúmenes del buscador)

La red de este entorno no dejó abrir smart-lab.ru ni dev.to; todo sale de los resúmenes del buscador.
- **Quarter-Hour Effect** (https://arxiv.org/pdf/2607.09426, ya anotado): en su apéndice, con precios de compra/venta de
  Binance (2023-05 → 2024-03), la predicción fuera de muestra explica más con el precio medio (R² ≈ 5,0 %) que con el de
  la última operación (≈ 2,4 %), porque el último precio lleva el «rebote» entre compra y venta.
- **DEX frente a Binance** (https://arxiv.org/pdf/2610.21510): en una rejilla de 1 s, el último precio y el medio de
  Binance tienen la misma autocorrelación de primer orden (+0,093): a esa escala el rebote no se ve.
- **Velas de 5 min** (https://arxiv.org/abs/2605.17724, vía https://ideas.repec.org/p/arx/papers/2605.17724.html): cuatro
  años de velas de 5 min de un solo instrumento no bastan para predecir de forma fiable con aprendizaje automático.
- Un resumen de un trabajo que se atribuye a ICAIF 2026 dice que la dirección a 1 min con solo velas se queda cerca del
  52 %; no se pudo leer ni encontrar el trabajo original: no se usa.

**Qué queda para el bot:** nada nuevo. Lo del precio medio encaja con los Estudios 37 y 38 (la ventaja de BTC es propia
del último precio de Binance) y con la regla de usar el MISMO precio con que liquida la plataforma; un modelo con precio
medio no serviría para un contrato que liquida con el último precio. Ningún estudio nuevo.

## 3ae. Historial verificado del martes: seguidores de copy trading y empresas de fondeo, 6.ª pasada (2026-12-29, solo resúmenes del buscador)

Dos búsquedas; las páginas no se abrieron (solo resúmenes). Nada nuevo que desarmar:
- **Followme, informe del primer semestre de 2025** (https://www.financemagnates.com/thought-leadership/followmes-2025-mid-year-report-reveals-global-retail-trends/,
  informe de la propia plataforma): 17 727 cuentas activas con acierto medio **67,6 %**, y aun así en copy trading solo
  el 47,27 % terminó con ganancia neta. Otra vez: acierto alto ≠ ganancia (ganancias pequeñas, pérdidas grandes).
- El blog de KuCoin (ya en 3y) da además el acierto de los seguidores por bolsa (Binance 66,5 %, Bybit 43,65 %,
  MEXC 57,79 % con ganancia negativa): el acierto no ordena la ganancia (https://www.kucoin.com/blog/is-crypto-copytrading-profitable-in-2026).
- **Empresas de fondeo:** la cifra de «7 % cobra alguna vez» sigue saliendo de un único conjunto de 2024 (FPFX Tech,
  100 000 cuentas en 10 empresas: 14 % aprueba, 7 % cobra) que los artículos de 2026 repiten
  (https://coingape.com/blog/93-of-funded-prop-traders-never-see-a-payout-a-new-report-explains-why/,
  https://track360.io/blog/prop-trading-industry-statistics-2026). Ninguna cifra está auditada y ninguna dice qué
  estrategia usan los que cobran.
- Sin estudio nuevo: coincide con 3c, 3v y 3y.


## 3af. BTC/ETH a muy corto plazo y «abstenerse si no hay confianza» (miércoles 2026-12-30, solo resúmenes del buscador)

Tres búsquedas; las páginas no se abrieron (solo resúmenes). Lo encontrado:
- **Hao, Chen y Qi, «Coverage-Constrained Selective Prediction for Short-Horizon Cryptocurrency Event Contracts via
  Adaptive Quantile Thresholds»**, *Algorithms* 19 (2026) 704 (citado por el buscador; no se pudo abrir). GBM sobre
  contratos «sube/baja» de BTCUSDT; en vez de un umbral fijo de probabilidad, opera solo el cuantil superior de cada día
  calendario (cobertura fija), comparado con predicción conformal. Los autores dicen que es una **prueba de concepto,
  sin afirmar que el precio sea predecible**.
- **«Explainable Patterns in Cryptocurrency Microstructure»** (https://arxiv.org/abs/2602.00776): con libro y operaciones
  tick a tick de cinco monedas, el desequilibrio del flujo de órdenes tiene un efecto casi monótono y el diferencial
  ancho va con menos predictibilidad. Coincide con nuestro `clpos` y con el Estudio 15 (presión dentro del minuto).
- **Signo del siguiente cambio de precio con procesos de Hawkes** en el libro de BTC/USD
  (https://link.springer.com/article/10.1007/s10203-026-00570-z): horizonte de fracciones de segundo; no sirve con
  clic humano.
- Un trabajo de «umbral de confianza» que dice 82–95 % de acierto en las operaciones ejecutadas mezcla datos diarios
  con libro (https://api.crossref.org/works/10.3390%2FA18120758, solo el resumen de Crossref): cifra no comprobable y
  típica de selección en muestra; no se toma.

**Qué queda para el bot:** nada que valga un estudio. El umbral por cuantil diario es una variante del filtro por
confianza que ya tenemos (Estudios 20, 21 y 48), y tiene una trampa: el cuantil «de ese día» necesita las
probabilidades de todo el día (información futura); hecho bien, con el cuantil de días anteriores, obliga a operar
también en las épocas en que el modelo no ve nada, que el Estudio 48 mostró que son las malas (persistencia 0,36–0,40).
El umbral fijo p ≥ 0,60 ya se adapta solo: en meses tranquilos da pocas señales. Sin estudio nuevo.

## 3ag. Reversión nocturna del jueves: volumen anormalmente bajo y diferencial de fin de año, 5.ª pasada (2026-12-31, solo resúmenes del buscador)

Dos búsquedas (reversión y diferencial en el cambio de día de las 17:00 de Nueva York; reversión al abrir Asia con poca
liquidez). Lo ya anotado volvió a salir (Krohn, Mueller y Whelan; Banco de Canadá; CME). Lo nuevo:
- **Cespa, Gargano, Riddiough y Sarno, «Foreign Exchange Volume»** (CEPR DP16128, 2021; publicado en 2022;
  https://cepr.org/publications/dp16128 y la columna https://cepr.org/voxeu/columns/learning-volume-asymmetric-information-foreign-exchange-market;
  el PDF de repec.cepr.org no se pudo abrir: la red de este entorno no llega a ese sitio). Con el volumen real del
  mercado OTC (31 pares, seis años), la reversión del **día siguiente** es más fuerte en los pares cuyo volumen de hoy está
  muy por debajo de su media de 21 días, y se vuelve continuación cuando el volumen es muy alto. Dicen 17,6 % al año
  (Sharpe 1,70) con costos.
- **Diferencial en el cambio de día** (https://www.vtmarkets.com/live-updates/eur-usd-and-usd-jpy-spreads-quadruple-at-rollover-as-traders-brace-for-thin-year-end-liquidity/,
  29-12-2026; publicidad de un bróker, sin método): el diferencial medio de EUR/USD y USD/JPY se multiplicaría por ~4 de
  la mañana de Nueva York a las 17–18 h de Nueva York (≈ 22–23 UTC en invierno). Encaja con el Estudio 34, que no se
  apoya en esta cifra.

**Qué queda para el bot:** nada que valga un estudio. El trabajo del volumen es a horizonte de un día y usa un volumen
que no es público en vivo; lo más parecido que tenemos (cuántos ticks llegan en el minuto, HistData) mide la misma falta
de liquidez que el diferencial, y el Estudio 34 ya mostró que la ventaja nocturna vive en los minutos de diferencial
abierto (60–66 %) y no en los normales (53 %). Un filtro de «pocos ticks» sería, casi seguro, el mismo filtro con otro
nombre y operaría menos sin ganar más. Anotado en docs/10 como idea de baja prioridad. Sin estudio nuevo.
