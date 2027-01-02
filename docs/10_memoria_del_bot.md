# Memoria del bot (aprendizaje continuo)

Archivo de trabajo de la investigación diaria autónoma. Aquí vive la **lista de ideas** con su estado, para no
repetir trabajo y para aprender de lo ya probado. La rutina la lee al empezar y la actualiza al terminar.
Lo detallado está en docs/01 (pre-registros y resultados), docs/06 (ideas de terceros), docs/08 (mejoras) y docs/09
(bitácora diaria).

## Lo aprendido (resumen que no debe olvidarse)

- **Lo que funciona en desarrollo (sin confirmar con datos nuevos):**
  1. BTC 1 min con aviso en el segundo 50 y clic a +10 s: 57–58 %. Con p ≥ 0,60, ~60–62 % (Estudios 16, 20, 21).
  2. Reversión nocturna de Bollinger (20, 2) en divisas, 21–24 UTC, 3 min: 57 % con precio medio y clic a +10 s.
     Hora fuerte 22 UTC (~62 %). Sólida ante cambios de parámetros (Estudios 25, 27, 28, 31).
  3. ETH con aviso anticipado y p ≥ 0,60: 58,8 % (653 ops; Estudio 26).
- **Lo que NO funciona (no repetir sin una idea realmente distinta):** indicadores clásicos (RSI, MACD, medias,
  Fibonacci, ICT, zonas), patrones de velas por color y posición del reloj (MHI, Milhão, Torres…), «catalogación»
  de horarios, Kronos, análogos, Kalman, ETH/USDC como variables extra para BTC, la reversión en otras horas u otros
  mercados (oro, S&P, BTC), y los canales de señales auditados (49–51 % en la primera entrada). Tampoco las
  «estrategias de ChatGPT» elegidas por su prueba sobre el pasado (Estudio 45: las 2 mejores de 5 no destacan en el
  semestre siguiente; las cifras de +900–1 500 % en 6 meses no salen ni con 50× de apalancamiento).
- **La reversión nocturna vive en el diferencial abierto (Estudio 34):** se replica en 2024–25 (56,2 %; 5 min 59,6 %),
  pero el acierto sale de los minutos con diferencial 3–60 veces lo normal (60–66 %); con diferencial normal, 53–54 %.
  Antes de mejorarla, comprobar que una plataforma real pague ese movimiento.
  **Literatura (2026-11-12, solo resúmenes del buscador):** las 17:00 de Nueva York (21 UTC en verano, 22 UTC en
  invierno) es la hora de diferencial más alto y volumen más bajo del día (BidFX: < 0,6 % del volumen entre 16:00 y
  18:00 de NY); CME advierte que el diferencial se abre y, minutos después, el precio «vuelve» al normalizarse. Es
  decir, parte de nuestra reversión puede ser **efecto de la cotización** (el diferencial que se abre y se cierra), no
  un movimiento que un bróker pague. Refuerza la regla: no mejorarla hasta tener una plataforma real que liquide con
  precio medio a esas horas (ninguna encontrada; Deriv las bloquea).
  **2026-11-19:** en cripto, el equivalente (horas de financiación 00/08/16 UTC) abre el diferencial por operadores
  informados, no por falta de liquidez; no promete reversión y ya se probó como variable (Estudio 33). No repetir
  (docs/06, 3j).
- **Las ventajas viven en el precio de cada fuente (Estudios 34, 36 y 37):**
  - BTC: las señales calificadas con Coinbase aciertan 52,2 % (Binance 57,6 %);
  - divisas de noche: la reversión existe en Deriv (56,4 %; 5 min 60,7 %) y en HistData, pero con señales distintas
    (dirección coincidente 46 %).

  - BTC con el precio del bróker Deriv: 52,4 % (Estudio 38). El modelo de BTC predice el precio de BINANCE, no
    el de BTC en general.
  - **Pero en las bolsas en USDT la ventaja sobrevive en buena parte (Estudio 41):**

    | Precio de juicio | Todas | p ≥ 0,60 |
    |---|---|---|
    | OKX | 54,9 % | 57,4 % |
    | Bybit | 54,3 % | 57,0 % |
    | Promedio de Binance, Bybit y OKX (el de IQ Option) | 55,5 % | **58,6 %** (pasa) |

    Se pierde en las bolsas en dólares (Coinbase, Deriv). Confirmación: Estudio 43 (después del 2027-01-18).
  - **Ojo: la ventaja del blitz depende del promedio exacto** (nota de solidez del Estudio 42, 2026-10-31).
    En octubre: con 3 bolsas 56,8 %; con 5 (+ KuCoin, Bitget) 54,4 %, y 14 de los 16 resultados distintos
    favorecían al de 3. Las capturas apuntan al de 3 bolsas (evidencia débil). El modo blitz graba 6 bolsas
    tras cada aviso y `tbot blitz comparar` lo resuelve con los precios de entrada que anote el usuario.
  - **Resuelto (Estudio 47, 2026-10-31):** se leyeron 275 velas de 6 capturas del usuario. El precio de BTC de
    IQ Option es un promedio con pesos: Binance 0,34, OKX 0,22, Gate 0,37 y Bybit 0,07 (con MEXC, algo de peso
    también); error de 1,5 USD. Con ese precio reconstruido, el blitz acierta 55,3 % en desarrollo (octubre 56,3 %),
    igual que con 3 bolsas. Confirmación: H44c (enmienda del Estudio 44).
  - **Demora del clic en el blitz (2026-11-03):** 10 s → 55,3 %; 20 s → 54,9 %; 30 s → 54,6 %; 40 s → 54,2 %. El panel
    blitz marca «aún vale» entre 15 y 30 s y «TARDE» después (antes eran 15 s, copiados del modelo de 1 min).
  - **El blitz ya está en el registro diario de la nube (2026-11-04):** señales del modelo congelado con su resultado
    sellado (3 bolsas y precio IQ reconstruido). Desde GitHub (EE. UU.) la API de Binance (451) y la de Bybit (403)
    están bloqueadas. Se usan los archivos públicos (data.binance.vision, public.bybit.com), la API de OKX y los
    archivos de Gate. Las variables son idénticas a las del entrenamiento (diferencia 0). Del 26-10 al 03-11: 73
    señales (unas 8 por día).
  - Gate publica su archivo diario de velas con 1–2 días de retraso: el día del blitz queda «pendiente» y se completa
    en la corrida siguiente. Para evaluar el Estudio 44 en enero, esperar a que exista el archivo del 2027-01-18.
  - **Avisos en el celular (2026-11-07):** `scripts/iniciar_blitz.sh --telegram` manda cada aviso al Telegram del
    `.env` (el usuario ya tenía token y chat configurados). `tbot telegram probar` manda un solo mensaje de prueba.

  Regla: una señal solo sirve si se calcula con el MISMO precio con el que liquida la plataforma.
- **Trampas ya vistas:**
  - el precio bid crea reversiones falsas en el cierre de Nueva York (usar precio medio);
  - con martingala, el «85–90 %» sale del azar;
  - el OTC no se puede verificar;
  - el acierto al cierre exacto de la vela desaparece con el clic humano;
  - unidades de tiempo de pandas (microsegundos).
  - estudio y modo en vivo deben usar la MISMA función para juzgar gana/pierde/empate (ítem 51: con precios
    promediados, una regla de redondeo copiada cambiaba el empate).
  - una fuente secundaria no debe bloquear para siempre lo que no depende de ella (ítem 59: Gate no publicó el
    2026-11-06 y el registro del blitz se quedó 8 días esperando; ahora espera 5 días, o 10 si el archivo está dañado
    o Gate no responde, y graba sin `resultado_iq`; ítem 79).
    En la revisión de los sábados, comparar el número de días de cada carpeta de `results/registro/`.
  - días festivos con cierre temprano (2026-12-24; se repetirá el 2026-12-31): Deriv dejó de cotizar divisas a las
    22:00 UTC y 38 de los 108 avisos nocturnos del día cayeron en los 10 min previos al cierre (22 sin resultado,
    el diferencial se abre antes del cierre). Ningún evaluador usa ese registro; el 40 admite hasta 20 % de noches
    sin velas y el 29 descarta salidas sin precio (tick de más de 60 s). En la demo, no seguir avisos nocturnos de
    esos días (revisión del 2026-12-26).
- **Deriv, desarmado (2026-10-30, consultas `proposal` y `contracts_for` a las 03:55 UTC):**
  - el pago de «sube/baja» a 15 min en divisas **depende del movimiento reciente**: tras una caída, «sube» paga
    menos (NZDJPY −3,7 pb en 15 min: CALL 51,4 %, PUT 100,1 %; AUDCAD −3,4 pb: CALL 75,1 %, PUT 81,8 %). Su modelo de
    precios ya cobra la reversión de corto plazo;
  - el lado favorable casi siempre queda en 81,8 % (equilibrio 55,0 %);
  - oro: sube/baja desde 5 min; índices (OTC_NDX, OTC_SPC, OTC_DJI): desde 15 min; BTC y ETH: solo multiplicadores;
  - más el bloqueo de 21:00 a 23:59 UTC (ítem 49). **Conclusión: Deriv no sirve para nuestras ventajas.** No
    proponer estudios de reversión ni de BTC en Deriv. Datos: `results/estudio39/ofertas_deriv_2026-10-30T0355Z.json`.
- **IQ Option, pista sobre su precio de BTC (2026-10-30, página pública iqoption.com/en, sin cuenta):**
  - «Bitcoin» aparece con compra/venta a 1 centavo (78 258,98 / 78 258,99), el formato del libro de Binance al
    contado (Bybit y OKX cotizan de 0,1 en 0,1);
  - «Bitcoin-PerpFuture» (paso de 0,1) va 53 USD por debajo, como el perpetuo de Binance (−44 ± 5 USD esa noche);
  - las bolsas en dólares (Coinbase, Kraken, Bitstamp) estaban unos 205 USD más abajo.

  Primera hipótesis: IQ Option toma el precio de BTC de Binance.
- **IQ Option, captura del usuario con hora (2026-10-29 23:06:57 Bogotá; detalle en el Estudio 41 de docs/01):**
  - marcaba 77 925,99 (compra/venta con 4 decimales: precio calculado). En ese segundo Binance marcaba 77 934, OKX
    77 925, Bybit 77 918,9 y Coinbase 77 725;
  - promedio de Binance, Bybit y OKX: 77 925,97. **IQ Option usa un PROMEDIO de bolsas en USDT**, no Binance solo;
  - su binaria de BTC vence en horas fijas (cada 15 min), cierra la compra 5 min antes y paga 87 %. Es el caso R = 5
    del Estudio 19: 53,2 % con el precio de Binance, por debajo del equilibrio (53,5 %). **Esa binaria no tiene
    ventaja con nuestro modelo.** Falta conocer duraciones y pago del «blitz» de BTC;
  - en la captura el saldo era de 0,24 USD (posible cuenta real): recordar al usuario que practique en la cuenta de
    práctica.
- **Lección de la semana 2026-10-26 → 11-01:** casi todo lo que «mejora» el modelo en log-loss no mejora la
  política (Estudios 24, 33); lo que se mueve de verdad es (1) filtrar por confianza y (2) usar el precio exacto de
  liquidación. Priorizar estudios sobre esas dos palancas antes que variables nuevas.
- **Literatura de microestructura (2026-11-02, solo resúmenes del buscador; las páginas no abren desde la nube):**
  Binance lidera la formación del precio de BTC frente a Coinbase, y la integración se rompe a frecuencias muy altas.
  Una tesis con datos tick a tick vio bolsas que siguen a otras con hasta 15 s de retraso; un tutorial no vio líder
  claro entre Binance y OKX a 1 s. Encaja con lo nuestro: las bolsas en USDT copian a Binance en segundos (la ventaja
  sobrevive), y las de dólares tienen su propio ruido. Consecuencia: variables de «qué bolsa va adelantada» solo
  pueden servir al segundo, no con velas de 1 min.
- **El acierto del modelo va por rachas (Estudio 48, 2026-11-05):** si viene fallando una semana, suele seguir algo
  peor la siguiente (correlación 0,36–0,40). Saltar las malas rachas sube el acierto por operación (~57,4 % frente a
  56,5 %), pero casi no sube la ganancia total. Es una 4.ª forma de «confianza», útil para operar menos.
- **La ventaja del blitz vive en los últimos 20 s de cada minuto (Estudio 50, 2026-11-07):** un modelo que decide
  cada 10 s acierta 58 % en los segundos 40–50 y 51 % (azar) en los segundos 20–30. En conjunto es peor que el blitz
  actual (54,7 % frente a 56,8 % con p ≥ 0,57) y nunca llega a p ≥ 0,60. Revisar más seguido no da más señales
  buenas; para más señales hay que vigilar **más monedas** (Estudio 51, ETH).
- **IQ Option por dentro (2026-11-07, revisado en la sesión del usuario, sin operar):**
  - **Blitz con precio real:** solo Bitcoin y Solana, cerrados el fin de semana (abren el domingo 22:00).
  - **ETH, XRP, Litecoin, Dogecoin, Cardano y Polkadot:** solo versión «(OTC)», con precio propio de la plataforma. El
    ETH/USD (OTC) iba 140 USD por encima del real y en otra dirección.
  - **«Ethereum» real:** solo binaria de 15 min (87 %) y digital al próximo múltiplo de 5 min (84 %, compra hasta 30 s
    antes).
  - **Regla:** nunca estudiar ni recomendar activos OTC.
- **Event contracts de OKX (Estudio 54, 2026-11-07): la mejor vía encontrada.**
  - Contratos «Up or Down» de 5 min de ETH y BTC, liquidados con el índice de OKX (precio real).
  - Comprando antes de la ventana a 0,52 con comisión, el equilibrio es 53,1 %.
  - Con el aviso anticipado: ETH 55,9 % (25,5 por día) y BTC 56,5 % (11,5 por día); 13 de 14 meses con ganancia.
  - Modelos congelados, modo `tbot okx vivo` (panel /okx) y registro `okx_eth`/`okx_btc` con el resultado oficial.
    Confirmación: Estudio 55 (enero de 2027).
  - Lección: un contrato que cobra cerca del 50 % (libro de órdenes) vale más que uno de pago fijo del 86 %.
  - **Comprobado en la cuenta del usuario (2026-11-07/08, docs/03, 2.3):**
    - aparecen los «Eventos» (exigen «Modo de futuros»);
    - la demo de OKX no sirve (libro vacío, otro índice);
    - a 0,52 solo hay ~13 contratos y OKX retira los precios 1–2 s antes de la ventana.
  - **Riesgo abierto: selección adversa.** El libro a veces se inclina: en BTC, un lado a 0,55 en 4 de 8 ventanas; en
    ETH, nunca en 8. En el primer caso visto, se
    inclinó **igual** que el modelo (BTC «Al alza» p = 0,56 con «Al alza» a 0,55), y el bot no avisó. Si el creador de
    mercado usa la misma información, las señales baratas serían las peores. El Estudio 55 supone 0,52 siempre; la
    respuesta solo sale grabando el libro en vivo. **Estudio 56** (pre-registro 8c90ebf): GitHub graba el libro cada
    6 h. Se evalúa en enero (α 0,01) y en abril (α 0,04, la mirada principal).
  - Error 56: el modo en vivo con ETH como moneda principal decidía con precios de BTC (corregido). Regla: en una prueba
    en vivo, comprobar que el precio de cada moneda es de esa moneda.
  - Minutos antes de la ventana el libro tiene cientos de contratos a 0,51–0,52, y 10 s antes solo ~13 (idea 1c).
- **Más monedas = más señales (Estudio 51, 2026-11-07):** la receta del blitz funciona con ETH tan bien como con BTC
  (56,9 % con p ≥ 0,57) y da 4,5 veces más señales; casi nunca coinciden. Es la vía para tener más señales sin bajar el
  acierto, siempre que la plataforma tenga el contrato de esa moneda.
- **Evaluaciones únicas (2026-11-07):** antes de calcular, comprobar que no falte ningún día de datos (el registro
  diario a veces llega tarde). Los Estudios 49 y 56 ya lo hacen; las confirmaciones que se programen en enero (12,
  14, 15, 16, 19, 21, 29, 35, 40, 43, 44, 46, 52, 55) deben hacerlo igual.
- **Copy trading (2026-11-03):** copiar a quien va ganando aumenta el riesgo heredado, no el acierto; las listas de
  cuentas «verificadas» ya están filtradas por supervivencia. No buscar ahí reglas; como mucho, piezas medibles con
  su historial completo.
- **Literatura del 2026-11-09 (solo resúmenes; arxiv.org y okx.com no abren desde la nube):** un preprint de Stanford/SMU
  (https://arxiv.org/abs/2606.31675) dice que el contrato de 5 min de BTC de Polymarket invita a empujar el precio del
  contado en los últimos 10 s antes de cada cierre (+50 % de flujo, reversión en 10 s; ~8,2 M USD de minoristas a ~821
  cuentas en dos meses) y que a 15 min casi no pasa. El remedio que proponen (liquidar con un promedio) es justo el de
  OKX (media de 30 s de un índice de 5 bolsas), pero la **partida** de OKX es un solo instante en una marca de 5 min.
  Lección: en contratos muy cortos, la contraparte puede ser alguien que mueve el precio de liquidación; preferir
  contratos con liquidación promediada y desconfiar de los instantes exactos (Estudio 57 lo mide en Binance).
- **Marcas de 5 min en Binance (Estudio 57, 2026-11-10):** desde febrero de 2026 se concentra más volumen en los 10 s
  previos a :00, :05, :10… (encaja con la fecha del contrato de 5 min de Polymarket, sin probar causa). Nuestro GBM
  acierta algo menos cuando entra en esas marcas, pero eso se vio mirando los datos: se confirma o no con el Estudio 58.
  La partida de OKX cae justo en esos instantes (docs/03, 2.3).
- **El usuario:** opera solo en demo; tiene libres las noches desde las 21:00 de Bogotá; su plataforma (IQ Option)
  no tiene BTC a 1 min (sí binaria de 15 min con pago del 87 %).
- **Semana 2026-11-02 → 11-08:** se encontró la mejor vía hasta ahora (OKX, Estudio 54) y se vio que más monedas dan
  más señales (Estudio 51), pero que revisar más seguido no (Estudio 50). El riesgo principal ya no es el acierto sino
  el precio real de compra (libro de OKX, Estudio 56). Nada se confirma antes de enero.

- **Polymarket como espejo (Estudio 59, 2026-11-10): un mercado con muchos bots ya cobra la información del modelo.**
  - Al abrir cada ventana de 5 min, el lado de nuestras señales costaba 0,555 de media y acertaba 56,8 %.
  - La ganancia que queda (+0,014) no es significativa. Correlación 0,71 entre la p del modelo y el precio del mercado.
  - Lección: la ventaja de los últimos segundos solo existe frente a quien cotiza sin mirarla. En OKX el creador de
    mercado suele dejar 0,52/0,48 fijos, y eso es lo que el Estudio 56 tiene que confirmar.
- **Sesgo del favorito dentro de la ventana (exploración *post hoc* del Estudio 59):** en Polymarket, el lado que va
  ganando gana +3 a +11 puntos más de lo que dice su precio, más cerca del final.
  - En OKX, dentro de la ventana casi no hay libro, salvo BTC 5 min al segundo 60 (diferencial ≤ 0,10 en 77 % de las
    ventanas; favorito a 0,60–0,90 con ~10 contratos en 54 %; libro del 2026-11-11, sin resultados).
  - **Estudio 62** (pre-registro ac1cabf): comprar ese favorito al segundo 60. Ventanas del 2026-11-12 al 12-11;
    se evalúa una vez desde el 2026-12-13. Si pasa, sería la primera señal operable con un minuto de margen.
    Datos revisados el 2026-11-28 sin unirlos con el resultado: 4 801 fotos del segundo 60, sin errores ni duplicadas,
    4 800 con resultado oficial; el empate de OKX (16 de 60 333) cuenta como «Al alza», igual que en el Estudio 54.
  - **Resultado (2026-12-13, evaluación única): NO PASA.** 3 924 operaciones; el favorito gana 70,3 % pero se paga a
    0,723 de media: −0,029 por contrato (al precio medio, +0,006). OKX está bien calibrado al minuto 1: el favorito gana
    lo que dice su precio. Idea cerrada (tabla de cerradas). Queda, solo *post hoc*, un sesgo pequeño en precios extremos
    (0,97 → 99 %) a los segundos 240–285, sin medir su diferencial: idea 1e.
- **Más contratos de OKX (2026-11-10):**
  - **15 min, ETH y BTC (Estudio 60):** modelos congelados y registro diario (`okx15_eth`, `okx15_btc`). Confirmación en
    enero (α 0,01) y abril (α 0,04).
  - **Solana (Estudio 61): NO PASA** (5 min 54,3 % [52,3 %]; 15 min 53,1 %). Cerrada, como en IQ Option.

- **Literatura de microestructura, 2.ª pasada (2026-11-11, solo resúmenes):** el desequilibrio del flujo de órdenes a
  1 s predice el retorno de muy corto plazo (Bieganowski y Ślepaczuk, https://arxiv.org/abs/2602.00776), pero eso ya
  lo usamos (Estudio 15, aviso anticipado) y el flujo de minutos anteriores no sirvió (Estudio 3). No volver a buscar
  «order flow imbalance» para el modelo de 1 min: lo único nuevo serían variables del libro, sin historial público
  del contado de Binance.

- **El gran bot (Estudios 63–69, 2026-11-11/12): combinar opiniones SÍ sirve.**
  - Lo que no lograron 30 herramientas de terceros lo logró juntar nuestros propios modelos. Un metamodelo simple
    (regresión logística mes a mes) con las opiniones de BTC, ETH y SOL a 1, 3, 5 y 15 min casi duplica las señales con
    el mismo acierto:
    - OKX 5 min: de 40 a 73 por día;
    - blitz: de 36 a 77;
    - OKX 15 min: de 14 a 50.
  - Más opiniones no siempre suman: con XRP y DOGE a 1 min (10 opiniones) no pasa.
  - Confirmaciones en enero y abril (Estudios 64, 68 y 69).
  - Lección: la información de otras monedas y otros plazos ya está en nuestros modelos. Sumar opiniones propias es
    más útil que buscar herramientas nuevas.

- **Semana 2026-11-09 → 11-15:** combinar opiniones propias (gran bot) es lo único nuevo que pasó en desarrollo; Polymarket mostró que un mercado con bots ya cobra la ventaja (Estudio 59); Solana se cerró (61). En el registro, todos los modos dan menos señales que en desarrollo (mercado tranquilo), y el gran bot sigue dando ×1,5 a ×4,7 más que su base. `tbot registro resumen` ya cuenta el gran bot (solo conteos; sus aciertos, en los Estudios 64, 68 y 69).

- **Literatura del 2026-11-16 (solo resúmenes; docs/06, 3g):** el «Monday Asia Open Effect» (Concretum, SSRN 2025) es
  tendencia de horas y la estacionalidad de BTC no es robusta según Kaiser (2024): no buscar franjas horarias nuevas
  mirando el pasado. En Kalshi (Bürgi, Deng y Whelan) hay sesgo del favorito y los *makers* ganan más que los *takers*:
  apoya el Estudio 62 y sugiere que, si alguna vez operamos en OKX, dejar la orden esperando puede valer más que
  tomarla (idea 1d).

- **Hyperliquid (2026-11-17, solo resúmenes; docs/06, 3h):** con historial imposible de maquillar, solo 14–17 % de las
  cuentas gana, y las que más ganan aciertan menos del 40 %. El acierto ≥ 60 % estable es de alta frecuencia (cobrar el
  diferencial), no de adivinar la dirección. No buscar más «traders que aciertan 60 %»: la respuesta ya es la misma en
  Myfxbook, copy trading, Telegram y en la cadena.

- **Efecto del cuarto de hora (2026-11-18, solo resúmenes; docs/06, 3i):** en futuros cripto, los bots programados
  mueven el precio en los primeros 10 s de cada cuarto de hora (Kim y Hansen, arXiv 2607.09426); se puede predecir algo
  (AUC ~0,60) pero gana ~0,5 pb antes de comisiones. Para nosotros solo importa como **zona a evitar**: el clic humano
  llega tarde. Queda esperando el Estudio 58 (enero); no volver a probar variables de reloj.

- **El fin de semana manda (ronda de mejoras del 2026-11-15, desarrollo *post hoc*):**
  - Nuestros modelos aciertan más los sábados y domingos UTC, y el gran bot está bien calibrado esos días (pendiente
    1,11) pero exagera entre semana (0,68).
  - En OKX 5 min, las operaciones que hoy se dejan pasar el fin de semana (margen entre 0 y 0,02) dan 55,18 % y +227
    (12 de 12 meses); entre semana, la misma franja pierde (52,66 %). Se repite con BTC 1 min en 2024-07 → 2025-08
    (55,62 % frente a 52,38 %). Confirmación: **Estudio 70** (margen 0 el fin de semana; enero y abril).
  - **Estudio 71**, en secuencia detrás del 70: de lunes a viernes, cuando el gran bot de 15 min da señal, el de 5 min
    del mismo lado puede operar sin margen (55,06 %, +81). La señal de 15 min caduca en 5–10 min.
  - **Advertencia para IQ Option:** dos tercios de la ganancia de desarrollo del blitz salen de horas en que IQ tiene
    cerrado el blitz con precio real (fin de semana: solo OTC). En horas abiertas, p42 da 54,5 % frente a un
    equilibrio de 53,76 %: borde fino. Enmienda a los Estudios 44, 46 y 68: se juzgan también solo en horario
    abierto, y el panel `/blitz` ya no avisa fuera de él («IQ cerrado — no operes OTC»).
  - Lección: antes de recomendar una plataforma, medir la ventaja solo en las horas en que esa plataforma está
    abierta con precio real.
  - **Confirmado con datos nuevos (2026-11-15):** H5b del Estudio 5 (BTC 1 min, solo sábados y domingos, 2 500
    alertas del 4 al 25 de octubre) APRUEBA: 58,16 % [56,22 %], EV +0,064. Es la primera confirmación del efecto de
    fin de semana; el Estudio 70 lo pone a prueba en OKX con datos posteriores.
- **Auditar canales exige mirar «entrada − publicación» (2026-11-20, error 60):** una señal publicada después de su hora no es una señal; la regla heredada la pasaba al día siguiente y toda la tabla de QuotexSignalfreee medía eso. Antes de fiarse de cualquier tabla de canales, comprobar que las señales se publican minutos ANTES de la entrada y que el lector entiende el formato del mensaje (varias líneas, vencimiento escrito).

- **Datos alternativos (prompt del usuario, 2026-11-15 → 11-21; docs/11):**
  - Redes, posicionamiento de la multitud y noticias NO predicen la dirección a 1–15 min. Siguen al precio y, a lo
    sumo, anuncian volatilidad. Probadas: ~410 variantes de posicionamiento, 89 de noticias, 52 hallazgos de
    literatura y 23 lógicas de comunidades.
  - Lo útil salió de desarmar creencias populares: «la tendencia es tu amiga» funciona al revés a 5–15 min, y en la
    apertura de Nueva York el modelo pierde la ventaja. De ahí salen dos vetos (Estudio 72).
  - Lección: el sentimiento de la multitud ya está en el precio. Sirve más preguntar «¿cuándo se equivoca NUESTRO
    modelo?» que «¿qué piensa la gente?».

- **Semana 2026-11-16 → 11-22:** ningún estudio nuevo. La literatura (efecto de Asia, cuarto de hora, horas de
  financiación, Hyperliquid) repitió lo ya visto. Lo útil fue de calidad: el error 60 (señales de canales tardías) y el
  error 61 (apertura de vela vacía en los modos en vivo) se corrigieron, y el gran bot ya tiene modo de práctica con
  paridad exacta con el registro. Lección: cuando la búsqueda no da nada nuevo, lo que más vale es revisar que lo que
  medimos y lo que mostramos en vivo sea lo mismo.

- **Literatura del 2026-11-23 (docs/06, 3k):** flujo de órdenes (pierde la mitad de su valor en 5 s), Hawkes con el libro
  y umbral de confianza posterior (Kuznetsov 2025) repiten lo ya sabido. Un 82 % de acierto publicado sin método
  verificable y a horas no a minutos: no se persigue. Sin datos públicos del libro evento a evento, Hawkes no es probable.

- **Historial verificado, 4.ª pasada (2026-11-24; docs/06, 3l):** Darwinex no publica aciertos; las señales de MQL5 son
  cuentas sueltas autodeclaradas; el 1 % de las cuentas minoristas ganadoras se lleva el 66,5 % de la ganancia (iSAM).
  Nada nuevo: los martes en la nube ya no rinden; usar el día para la idea pendiente de mayor prioridad.

- **Plataformas con precio medio para la reversión nocturna (2026-11-26; docs/06, 3n):** Nadex liquida con precio
  medio pero cierra de 17:00 a 18:05 NY, justo la hora fuerte: los que pagan con precio medio se apartan cuando el
  diferencial se abre. Kalshi tiene EUR/USD a 15 min (fuente probable Pyth), sin confirmar horario ni acceso desde
  Colombia (idea 5b).
- **Microestructura, 3.ª pasada (2026-11-30; docs/06, 3o):** el rebote compra/venta pesa a 2 s y casi nada a 1 min;
  la «prima de Coinbase» mezcla BTC con USDT (frontera USD/USDT de los Estudios 37, 38 y 41). Nada nuevo que probar.

- **Historial verificado, 5.ª pasada (2026-12-01; docs/06, 3p):** en Kalshi (72,1 M de operaciones, resumen) quien deja
  la orden puesta gana +2,66 % a 0,50 y quien la toma pierde −2,65 %; Polymarket: 69 % de cuentas por debajo del
  equilibrio. Refuerza la idea 1d sin poder medirla. Los martes en la nube siguen sin dar estudios.

- **BTC/ETH 1 min, literatura 4.ª pasada (2026-12-02; docs/06, 3q):** lo nuevo (micro-price de Stoikov, Hawkes, flujo
  de órdenes sobre el libro L2) necesita el libro de órdenes al segundo, que no es público para el contado. Un GBM de BTC
  con AUC 0,60 a ≥ 15 min no basta para ganar (MDPI 2026): misma lección que «log-loss mejor ≠ política mejor».

- **Reversión nocturna y Kalshi, 2.ª pasada (2026-12-03; docs/06, 3r):** Kalshi EUR/USD 15 min liquida con Pyth
  (partida al abrir, cierre al final; fuente secundaria). Ventana fija de 15 min y libro con bots: dos razones por las
  que nuestra reversión de 3–5 min probablemente no sobreviva allí (Estudios 39 y 59). Los jueves ya no rinden en la
  nube: las páginas que deciden (Kalshi, Pyth, CFTC) no abren desde aquí.
- **Historial verificado, 4.ª pasada (2026-12-08; docs/06, 3t):** en 1,72 millones de cuentas de Polymarket (LBS y
  Yale, según la prensa) solo el 3,14 % gana con habilidad, medida contra un placebo de signos al azar; los ganadores
  «parecen bots». Nada nuevo que copiar; los martes ya no dan piezas nuevas desde la nube (las páginas de cuentas no
  abren). Usar el martes para los evaluadores pendientes si la búsqueda no da nada.

- **El registro diario guarda solo lo que su política elige (2026-12-09):** `results/registro/btc/` solo tiene las velas
  con EV ≥ 0,02 al pago del 85 %. Una confirmación con otra política (por ejemplo, pago del 87 % del Estudio 19) no
  puede leerse del registro: hay que recalcular con el mismo código (`btc_day(..., pago_filtro=…)`) y comprobar que lo
  recalculado coincide con lo registrado. Revisar esto en cada evaluador que falta (43, 44, 46, 68, 69).
  **Precisión de la sesión local (mismo día; docs/04, ítem 67):** la paridad se comprueba llamando a la MISMA función
  con el mismo modelo y el MISMO filtro del registro, nunca con los valores redondeados que el registro guarda (EV y p
  con 4 decimales): en 24 días de desarrollo hubo 2 velas en la frontera, y la confirmación del 19 no se habría
  evaluado. Los días declarados perdidos no se recalculan; los que faltan dan código 3 antes de descargar nada.

- **En un evaluador que descarga mucho, «la red falló» es «todavía no» (2026-12-16; docs/04, ítem 71):** sale con
  código 3 y no escribe nada; solo un 404 que dura 14 días cuenta como «dato que no existe».

- **El costo de OKX es 0,531232, no 0,5312 (2026-12-12):** el texto de los pre-registros redondea; el código usa
  0,52 + 0,045·0,52·0,48. Con p_dir = 0,5512 NO se opera (margen 0,019968 < 0,02). En las pruebas de borde, construir
  el valor desde `study63.COSTO + MARGEN`, nunca escribirlo a mano.

- **Una comprobación de «hay datos» usa el calendario real del periodo (2026-12-17; docs/04, ítem 72):** cambio de
  hora de Nueva York (en invierno las 22 UTC son la reapertura del domingo y el cambio de día), festivos (24 y 31 de
  diciembre) y fines de semana. Contar solo las noches que seguro tienen mercado y exigir un mínimo de velas, no una.

- **El largo plazo tiene tendencia, no predicción (Estudio 73, 2026-12-26; pregunta de Fredy; docs/06, 3ab):**
  - una bolsa entera sin multiplicador termina arriba el 52 % de las compras al día siguiente, el 70 % a 1 año y el 89 %
    a 10 años (S&P 500; solo 9 periodos distintos). Japón tardó 34 años en volver a su máximo. Las divisas, 48–52 % a 1
    año;
  - con multiplicador, esperar no salva: BTC ×10 llega a 0 antes de un año en el 69 % de las compras (y en el 57 % de
    las que al año estaban arriba; informativo). «Pongo 100 y bajan hasta 0» describe un multiplicador, no una
    inversión;
  - la media de 10 meses y los 12 meses atrás no aciertan el mes siguiente más que decir siempre «sube» en 7 de 8
    mercados de bolsa, oro y cripto (en divisas, algo más, sin distinguirse del azar): suelen reducir las caídas, no
    adivinan;
  - a 1 minuto, saber si un modelo acierta toma semanas; a 1 año, demostrar un 80 % cuando la bolsa ya sube el 70 % toma
    más de un siglo. No buscar señales de largo plazo.

- **Una operación larga con multiplicador la decide el cobro por noche (Estudio 74, 2026-12-26; pregunta de Fredy;
  docs/06, 3ac):**
  - comprar 1 año sin multiplicador dejó ganancia en los 5 índices (S&P 500, +8 por cada 100) y el oro; en divisas, no;
  - con multiplicador, la ganancia media del S&P 500 llega a 0 con un cobro del 8–9 % al año, y con un 6 % (lo que
    costaría hoy en OANDA o IG) ya no está demostrada. IQ Option cobra 10,6 % en índices, 16 % en acciones y fondos y
    12,1 % en oro: con eso, a 1 año solo Bitcoin conserva ganancia demostrada, y de pocos años de compra;
  - nunca dar la ganancia media de ×10 sin decir cuántas quedan en 0 (S&P 500: +46 con cobro barato, 43 % en 0; 93 % en
    0 si se repite 5 años con todo el saldo);
  - apostar a que baja no dejó ganancia demostrada en ninguno de los 11 mercados;
  - tres suposiciones más pesimistas no se cumplieron: decirlo así, no solo lo que salió como se esperaba.

## Ideas pendientes (prioridad de arriba abajo; repriorizado el 2026-12-27)

**Inventario de las confirmaciones (revisión del sábado 2026-12-05; actualizado el 2026-12-06).** Escribir el código de
evaluación ANTES de que se abran los datos es parte de la honestidad del método (código congelado antes del resultado).
Estado hoy:
- **Con comando listo, que se niega a correr antes de su fecha:** Estudios 16 (H16b, `study16conf`) y 21 (`study21`)
  (escritos el 2026-12-06), 19 (`study19conf`, R = 1, 2026-12-09; recalcula con Binance por la cola, porque el registro
  solo guarda EV al 85 %; R = 5 declarada no evaluada; esa noche, en la sesión local, se le aplicaron las reglas de
  abajo: paridad sin redondeos, días perdidos y código 3; la revisión independiente (regla 5; docs/04, ítem 68) pidió
  pruebas de sus criterios con bordes calculados a mano (regla 4) y anotar su semilla, 19 (regla 1): hecho; una
  segunda verificación, el 2026-12-12, halló 15 huecos más y quedaron cubiertos), 35 (`study35`, 2026-12-07), 49, 52 (`study52`, 2026-12-08), 55
  (2026-12-05), 56, 58, 60, 62, 64, 68 (`study68 --mirada enero|abril`, 2026-12-14, rutina: H68 y H68-ab juntas,
  semillas 68/69, marcas del registro, miradas por hipótesis como el 72; nota de procedimiento en docs/01; 23 pruebas;
  revisión independiente: ver docs/09 del 2026-12-14), 44 y 46 (`study44` y `study46`, 2026-12-15, rutina: un solo
  módulo `research/study44.py` para H44a/b/c, sus «-ab», H46 y H46-ab; nota de procedimiento en docs/01, al final de la
  Enmienda 2 al 44; solo H44b, H44b-ab, H46 y H46-ab esperan hasta 300, tope 2027-04-26; 32 pruebas; revisión
  independiente: sin diferencias de criterio; corrigió dos pruebas con reloj real y 8 cambios sembrados no detectados,
  docs/04 ítem 70), 69 (`study69 --mirada enero|abril`, 2026-12-12: mismo código que el 64 con el
  registro `gran15`, semilla 69; nota de procedimiento en docs/01, al final de «Estudios 68 y 69»; revisión independiente
  del mismo día: ninguna diferencia que cambie un veredicto; las ~10 mutaciones que sobrevivían ahora mueren con 5 pruebas
  nuevas. Anotado, sin cambio: la ventana de las 00:00 del 2026-10-26 la escribe el archivo del 2026-10-25, que no
  existe; el 64 tiene lo mismo, afecta a 2 ventanas y por igual al gran bot y a la base; segunda verificación, sesión
  local del 2026-12-12: 3 pruebas más (la puerta y «ya pasó» son error y no espera, días perdidos fuera de la muestra,
  carpeta de salida)), 70, 71 y 72; 29 (`study29`, 2026-12-10: descarga los ticks de HistData de
  2026-10 → 2027-01 por la cola; con enero aún sin publicar o incompleto sale con 3 hasta el 2027-03-01 y después con
  error; nota de procedimiento en docs/01, antes del Estudio 32).
  **Cuándo ponerlo en la cola:** solo cuando HistData publique enero de 2027 (primeros días de febrero; comprobar que la
  página de ticks de enero de un par, p. ej. EURGBP, ofrece el archivo). Antes, cada corrida descargaría en vano 72
  archivos de ticks y un fallo pasajero de red en un mes cerrado sale como FALLÓ (código 1). En un PC local, borrar
  antes `data/raw/histdata_ticks_seg/*/2026-1[0-2]_*.parquet` si hubo descargas parciales (la cobertura solo se comprueba
  en enero). Revisión independiente (2026-12-10): sin diferencias con el pre-registro; detectó que las pruebas no
  protegían 8 parámetros: se añadieron pruebas y las 9 mutaciones sembradas mueren. Segunda verificación (sesión local
  del 2026-12-12; docs/04, ítem 68): sin errores; 5 pruebas más (puerta antes de descargar, constantes, cobertura con
  varios meses, error tras el plazo y una corrida completa por la CLI); de 20 errores sembrados en 29 y 69, ninguno
  sigue en verde. La cola acepta ahora también órdenes `tbot research studyNNconf`.
- **H16a: decidido (2026-12-23) — SÍ se evalúa.** Nota de procedimiento en docs/01 (927f51e, antes del código):
  `tbot research study16aconf` entrena una vez la receta EXACTA del modelo congelado de H16b (`train_frozen`) con k = 55
  y L = 5 y velas ≤ 2026-10-25, decide cada día del 2026-10-26 al 2027-01-18 con el MISMO `registro.btc_day` y aplica
  los criterios de H16b (`confirmacion_btc.evaluar`, «16»). Salida `results/estudio16/confirmacion_h16a.json`. La cola
  admite ahora una «a» tras el número. 26 pruebas (una compara bit a bit con `train_frozen`); 19 errores sembrados,
  todos detectados (uno, la purga de 3 min, solo tras añadir una prueba con segundos posteriores). Revisión independiente
  (regla 5): sin diferencias de criterio ni fugas; 3 mejoras aplicadas antes de ver datos (comprueba el último día antes
  de descargar el año, carpeta de meses exacta, fallos de red con plazo hasta el 2027-02-02; precisión en docs/01). Detalle: H16a y H16b
  tienen la MISMA etiqueta (entrada al segundo 60 = cierre); solo cambia cuándo se decide (s 55 frente a s 50).
- **Revisiones adversarias del 2026-12-05/06 (sesión local; docs/04, ítems 62–65):**
  - el evaluador del 55 usaba el cuantil 2,5 % donde el Estudio 54, con las mismas palabras, usó el intervalo BILATERAL
    de 97,5 % (corregido antes de abrir el registro);
  - los evaluadores 49 y 58 ya no corren dos veces; con la muestra incompleta solo dan el conteo, y amplían la ventana
    de 7 en 7 días desde el 2027-01-18;
  - la cola repite las órdenes que aún no pudieron evaluarse, no pisa una evaluación que otro ya subió y, si no puede
    guardar lo evaluado, falla a la vista, lo guarda como artefacto y se desactiva sola.
- **Tercera revisión (2026-12-08, sesión local; docs/04, ítem 66; notas comunes al final de docs/01):**
  - una orden FALLÓ o IGNORADA pone la corrida de la cola en rojo, con el motivo en su línea de [hechas];
  - la cola acepta `tbot research studyNN --mirada enero|abril|julio`;
  - «todavía no» (muestra incompleta, días sin registrar, mirada previa que falta) sale con código 3 en TODOS los
    evaluadores, también 35, 52 y las miradas: la orden sigue en [pendientes];
  - **días perdidos** con regla mecánica (sección propia más abajo);
  - 16, 21 y 35 cuentan las filas sin resultado y usan la marca exacta `umbral_060`;
  - el relevo del libro de OKX y el guardia de la cola se probaron en GitHub (registro de errores 66);
  - **pruebas de mutación (mismo día; nota común 6 al final de docs/01):** el informe lista solo los días perdidos de
    su muestra; un día declarado perdido ya no se registra después; el 52 lee el registro solo si queda algo por
    evaluar; 49 y 58 solo cuentan el modelo congelado, no fallan sin señales y usan `umbral_060` en lo informativo.
  - **Regla 5 aplicada a 35 y 52 (2026-12-08; revisor independiente que solo leyó código y pre-registros):** ningún
    cambio de criterio de aprobación; hipótesis, α, umbrales, equilibrio, prueba, intervalo, remuestreo, semilla,
    bloque, ventana y tope coinciden con el pre-registro y con el desarrollo (mismo cálculo que `study20.evaluate`,
    comprobado con números). Diferencias anotadas, ninguna cambia un veredicto: 35 no calcula la etiqueta robusta
    (informativa; nota del 2026-12-07); en 35 «SIN MUESTRA SUFICIENTE» es solo con menos de 100 operaciones (nota del
    2026-12-07); el 52 fija un final por hipótesis (nota de la rutina) y usa la q fija del modelo congelado. Arreglado:
    el 52 leía el registro antes de «ya se evaluó». Pruebas: con las nuevas mueren todas las mutaciones no equivalentes
    (se probaron 72 en el 35 y 86 en el 52). Las 9 que sobreviven en 16/21/35/52/55 son equivalentes: 6 bordes «<»
    frente a «≤» que ningún dato real puede tocar y 3 que no cambian ningún resultado (detalle en docs/09).
  - **Revisión final antes de subir (mismo día; nota común 7 al final de docs/01; docs/04, ítem 66 (f)):** 11 detalles,
    todos arreglados con su prueba y ninguno de criterio. «Ejecutar» y «Guardar» de la cola se lanzan con `exec` (al
    cortar un paso, GitHub avisa solo a su proceso principal; sin exec la orden en curso seguía sola); el artefacto se
    sube también si «Guardar» quedó cancelado; las órdenes se cuentan con `cola_estudios.py --contar` (el grep se
    saltaba las líneas que empiezan por «[»). Todos los evaluadores leen el registro sin los archivos de los días
    perdidos (`dias_perdidos.archivos`) y todos los informes, también los de las miradas, listan sus días perdidos. La
    mirada de abril del 71 espera a la de enero del 71; la de julio del 72 sale con «no hay más miradas» si las dos ya
    pasaron. `tbot registro faltantes` da 2 si falla (el registro diario termina en rojo después de guardar) y el
    registro diario parte de la punta de la rama. Pruebas de los pasos de GitHub tal cual, con bash: tests/test_flujos.py.
- **Reglas para escribir los que faltan (obligatorias; plantilla: `research/study55.py` y `tests/test_study55.py`):**
  1. La misma frase del pre-registro se programa como en el estudio de desarrollo del que sale. «Intervalo … 97,5 %» sin
     la palabra «unilateral» es el intervalo BILATERAL (`metrics.block_bootstrap_mean(..., level=1 − α)`, cuantil
     1,25 %); solo «unilateral» o «cuantil α» es el cuantil α. Lo que el pre-registro no fije, en una nota fechada en
     docs/01 que diga exactamente qué se eligió y por qué; nunca «sin cambiar ningún criterio» sin comprobarlo.
  2. La puerta de fecha va ANTES de leer el registro. «Ya se evaluó» (archivo de resultado presente) sale sin cargar ni
     mostrar nada. Si faltan días, no evalúa. El final de la muestra se fija solo CONTANDO operaciones y, si el
     pre-registro amplía la ventana, en una rejilla fija (p. ej., el final previsto más 7·k días), nunca con «hoy»: así
     no depende del día en que corra la cola. Mientras la muestra esté incompleta, solo se informa el conteo y no se
     escribe nada. Los días que faltan se miran con `dias_perdidos.presentes` (los perdidos cuentan como registrados y
     sin señales) y el aviso se escribe con `dias_perdidos.aviso_faltantes` (nombra el día y su atraso). El registro se
     lee SIEMPRE con `dias_perdidos.archivos` (nunca con un glob directo: no lee los días perdidos) y el informe lleva
     `"dias_perdidos": perdidos_en(carpeta, inicio, fin)` de su muestra (por carpeta si lee varias). En las miradas,
     «ya pasó / no hay más miradas» sale con error (1), también cuando la mirada previa nunca existirá.
  3. Código de salida según los archivos de resultado (`cli._cumplida`): 0 = ya existen todos (evaluados en esta corrida
     o antes); 3 = falta alguno (muestra incompleta o días sin registrar): la cola deja la orden en [pendientes] y la
     repite en cada corrida; otro = error (FALLÓ: pasa a [hechas] con el motivo y la corrida queda en rojo). Si el
     evaluador no devuelve el código (miradas), cada «todavía no» lanza `SinEvaluar` (sale con 3). La puerta de fecha
     sale con error: una orden no se pone en la cola antes de su fecha. En la cola solo van líneas
     «tbot research studyNN», «tbot research studyNNconf» o «tbot research studyNN --mirada enero|abril|julio», sin
     notas en la misma línea (se anotan IGNORADA, también con la corrida en rojo). Cada evaluador nuevo lleva una prueba
     de su código de salida por la CLI (`cli.main`): 3 con un día faltante, 0 con todos sus archivos de resultado.
  4. Las pruebas sintéticas deben fallar si se rompe cualquiera de estas cosas: el cuantil, α, los umbrales (con datos al
     borde y valores calculados a mano); el número de remuestreos, la semilla y el bloque (semana ISO o día UTC); filas
     sin resultado; el tope; puerta antes de cargar (cargadoras parcheadas para fallar); final de la muestra igual con
     todo «gana», todo «pierde» o mezclado; segunda corrida sin cargar ni mostrar; los días perdidos del informe (con
     uno anterior y otro posterior a la muestra en `perdidos.txt`, que no deben salir). Datos lejos de los umbrales
     (p. ej., 62 % contra 50 %) no protegen nada: cada criterio necesita su caso justo por encima y justo por debajo.
     Comprobarlo sembrando cada cambio en una copia, y al anotarlo decir QUÉ se sembró, no solo cuántos (docs/04,
     ítem 68). Lo que más se escapa: «pasa» con UN solo criterio en contra; `run()` sin argumentos y con el reloj
     real en UTC, como la llama la cola; y días perdidos en el PRIMER y el ÚLTIMO día de la muestra, con
     `perdidos.txt` fuera de orden. Un error sembrado solo cuenta como detectado si las pruebas corrieron y alguna
     falló (código 1 de pytest; 4 o 5 = no corrió nada): la copia sin cambios debe correr N pruebas y pasar (docs/04,
     lección 21).
  5. Antes de darlo por terminado, pedir a un subagente independiente que compare el código con el pre-registro y con
     el estudio de desarrollo del que sale. Se le da el código, no la conclusión, y se le pide que intente encontrar
     una diferencia. Anotar aquí el resultado; si no se pudo revisar, dejarlo como «pendiente de revisión».
  6. Datos que faltan y entradas congeladas (2026-12-25; docs/04, ítem 74 y lección 23): toda regla que deje seguir a
     una evaluación sin un dato (un día sin publicar, una bolsa sin velas) lleva reintentos con pausa y un tope; con más
     faltantes que el tope no se escribe nada (código 3 o 1, según su nota). Un archivo de Binance cortado o dañado
     nunca pasa como datos (`data.binance.velas_del_zip`): 12, 14, 15 y 43 esperan (3), como con un fallo de red (H16a
     también, hasta el 2027-02-02; después, error, 1); 19 y 72 lo tratan como error (1), como cualquier fallo de
     descarga. En el registro diario, un archivo dañado de Binance, Bybit o Gate, o un error de OKX, queda pendiente sin
     detener el resto, y ya no se escribe como un día sin señales un error de OKX ni un archivo de Bybit sin
     operaciones (2026-12-26; docs/04, ítem 76 y lección 25). Toda entrada congelada que no sea un modelo lleva su
     SHA-256 fijado: el horario de IQ en `horario_iq.HUELLA_CONGELADA` (se lee con `cargar_congelado`), y los archivos
     del gran bot, los de las señales y `config/research.toml` en `tests/test_huella_configs_congeladas.py`. Los parches
     de varios correctores se prueban juntos con la batería completa antes de subir. Una prueba no fija el tipo ni el
     texto de un error de pandas, numpy o scikit-learn: GitHub, la nube y el PC instalan versiones distintas (docs/04,
     ítem 75 y lección 24).
- **Evaluadores: TODOS escritos (2026-12-22).** El último fue el 15 (`tbot research study15conf`: entrena una vez
  los dos GBM de BTC 1 min, con y sin el bloque de velas de 1 s, con velas ≤ 2026-10-25, y evalúa las decisiones del
  2026-10-26 al 2027-01-17 con velas de 1 min y de 1 s de Binance descargadas en GitHub; nota de procedimiento del
  2026-12-22; 39 pruebas; 30 errores sembrados, todos detectados; revisión independiente sin diferencias de criterio,
  con 3 mejoras aplicadas antes de ver datos). (El 14 quedó hecho el 2026-12-21: `tbot research study14`, entrena una vez las 7 monedas con
  velas ≤ 2026-10-25 y evalúa H14a (selector) y H14b (XRP sola) con velas de 1 min de Binance; 48 pruebas; 34 errores
  sembrados: 33 detectados y 1 equivalente (Wilson con n = 0); revisión independiente sin diferencias de criterio (una
  frase de la nota corregida con precisión fechada y 3 pruebas de borde más). El 68 quedó hecho el 2026-12-14; 44 y 46, el 2026-12-15; 43, el 2026-12-16; 40, el
  2026-12-17: `tbot research study40`; 12, el 2026-12-18: `tbot research study12`, entrena una vez en la corrida con
  velas ≤ 2026-10-25 y evalúa con velas de 1 min de Binance; revisión independiente sin diferencias de criterio; velas de Deriv por día desde GitHub, integridad de lunes a jueves con ≥ 30 velas a
  las 22 h; revisión independiente sin diferencias de criterio, docs/04 ítem 72.) Plazo: antes del 2027-01-18. Prioridad: los de registro sellado (ya tienen sus datos guardados), luego
  los que dependen de descargas.

Avance del 2026-12-21 (lunes): evaluador del 14 hecho. Quedan el del 15 (martes 12-22) y H16a (miércoles 12-23).

Avance del 2026-12-22 (martes): evaluador del 15 hecho (`study15conf`). Ya no falta ningún evaluador; queda solo la
decisión sobre H16a (miércoles 12-23). Martes (historial verificado, docs/06 3y): nada nuevo; quien copia llega tarde,
lo mismo que vimos con el clic a +10 s.

Avance del 2026-12-23 (miércoles): decisión sobre H16a tomada (se evalúa; `study16aconf`). **Ya no queda nada por
preparar antes del 2027-01-18**: solo esperar, vigilar que los flujos sigan corriendo y el plan del 19 de enero.
Miércoles (BTC 1 min, docs/06 3z): ningún trabajo nuevo con variables de segundos; ningún estudio nuevo.

Nota del 2027-01-02 (sábado, robustez): todo en verde (GitHub, 67 días en las 12 carpetas, OKX 99,9 %, `cruce` 0). `gran5`/`gran15` pierden también la ventana de las 10:00 UTC del 2026-12-29 (2 filas cada una, dentro del margen); `nocturna` del 12-31 con 13 avisos sin resultado por el cierre temprano. El lector de canales pasa bien el cambio de año.

Avance del 2026-12-28 (lunes): literatura (docs/06, 3ad): nada nuevo que valga un estudio; el precio medio predice
mejor que el último precio en la literatura, pero nuestras plataformas liquidan con otros precios (regla de Estudios 37–38).
Sin cambios de prioridad: Estudio 75 (sesión local), 7b (2027-01-12) y el plan del 2027-01-19.

Repriorización del 2026-12-27 (domingo): **arriba, la corrida única del Estudio 75** (opción de 15 min de IQ Option en
ETH y BTC, comprada 6–19 min antes de vencer; pre-registro a6ac5bd y código 128e433, sesión local del 2026-12-26). Es
lo único nuevo con posibilidad real. Necesita los datos procesados de la PC de Fredy (`data/processed/`, no versionado):
se corre en la sesión local, una sola vez (`tbot research study75`); la rutina NO la pone en la cola, para no arriesgar
una segunda corrida. Si pasa H75a o H75c, pre-registrar su confirmación con datos desde el 2026-10-26 antes de la mirada
de enero. Después: 7b (horario de IQ Option, plazo 2027-01-12) y el plan del 2027-01-19. Lo demás, igual. Esta semana se
cerraron dos preguntas de Fredy sobre el largo plazo (Estudios 73 y 74: ninguna señal).

Repriorización del 2026-12-20 (domingo): sin cambios de orden. Arriba, con plazo fijo 2027-01-18 (4 semanas, con
Navidad y Año Nuevo en medio): **evaluador del 14** (lunes 12-21), **evaluador del 15** (martes 12-22) y la **decisión
sobre H16a** (miércoles 12-23: congelar un modelo con datos ≤ 2026-10-25 o declararla no evaluada, con nota en docs/01).
Si un día falla, el siguiente hábil; el margen es de 3 semanas. Sexta semana sin estudio nuevo de estrategia: no se fuerza.

**Plan para el 2027-01-19 (martes) — revisado en la sesión local del 2026-12-25/26 (las 24 órdenes son válidas para la
cola); nada se pone en la cola antes.** Las pone ese día la rutina de la nube, o la sesión local si llega primero; no
hace falta esperar a Fredy (son evaluaciones ya pre-registradas). Antes, `tbot registro faltantes` y `tbot registro
cruce`. Un 1 de cualquiera de los dos no detiene las órdenes (los evaluadores esperan con 3 si les falta un día):
anotarlo en docs/09. A las 12:00 UTC, cuando corre la rutina, lo normal es que todavía falte el 2027-01-18.
Órdenes para [pendientes] de `config/cola_estudios.txt` ese día (una por línea, sin notas):
- sin mirada: `study12`, `study16conf`, `study16aconf`, `study19conf`, `study21`, `study35`, `study40`, `study43`, `study44`, `study46`,
  `study49`, `study52`, `study55`, `study58`, `study14` y `study15conf`;
- mirada de enero: `study56 --mirada enero`, `study60 --mirada enero`, `study64 --mirada enero`,
  `study68 --mirada enero`, `study69 --mirada enero`, `study70 --mirada enero`, `study71 --mirada enero`,
  `study72 --mirada enero` (todas con el prefijo `tbot research`);
- NO en enero: `study29` (solo cuando HistData publique enero de 2027, primeros días de febrero; ver arriba).
Lo esperable: varias salen con código 3 unos días (Binance publica el 2027-01-18 al día siguiente; Gate, 1–2 días
después; los que piden 300 operaciones amplían de 7 en 7 días o de día en día): es normal, la cola las repite. Las
miradas de abril se ponen desde el 2027-04-27 y solo las que su código permita.
**Cuándo romper el sello (`tbot registro resumen --abrir`): decidido por Fredy el 2026-12-26, al terminar enero.** En una
sesión local, cuando TODAS las órdenes de enero hayan terminado con 0 o con 3 por «muestra incompleta, ampliando». Las
que siguen ampliando (p. ej. 43, 44b, 49, 52, 55) y las miradas de abril y julio se evalúan igual de forma mecánica, pero
quien mire el registro abierto ya no debe tocar nada de esas pruebas. La rutina y GitHub nunca usan `--abrir`; sin
`--abrir` el resumen da solo conteos, sea cual sea la fecha (docs/04, ítem 78).

Nota del 2026-12-19 (sábado, robustez): (1) **pruebas con el reloj movido**: toda la batería corrida archivo por archivo
con `faketime` en 2026-12-19 (control), 2027-01-20, 2027-04-28 y 2027-08-01: las 83 pasan en las 4 fechas (5 archivos
agotaron el tiempo al correr 4 en paralelo, por exceso de hilos; repetidos uno a uno, en verde). La integración de la
rutina no se frenará el 2027-01-19. (2) **Riesgo de versión de scikit-learn** (docs/04, ítem 73): los modelos congelados
son de 1.9.1; GitHub la usa por tener Python 3.11; la nube ya instala 1.10.0. Probabilidades idénticas bit a bit con
ambas; prueba nueva `tests/test_huella_modelos_congelados.py` (huella de 65 entradas por modelo; si falla, fijar la
versión, NO regenerar la huella). Pendiente pequeño (HECHO el 2026-12-25: en el PC de Fredy, Python 3.14.4 con
scikit-learn 1.9.1, la prueba pasa): `.venv/bin/pytest -q tests/test_huella_modelos_congelados.py` confirma su versión.
Desde el 2026-12-26 `pyproject.toml` no deja pasar a pandas 4, numpy 3 ni scikit-learn 2: quitar ese tope solo después
de la última mirada y con las pruebas en verde.
(3) Flujos al día: registro diario 53 días en las 12 carpetas (código 0), libro de OKX 99,8–100 %, vigilancia de canales
con archivos de hoy. Quedan 2 evaluadores (14 y 15) y H16a, con 4 semanas.

Nota del 2026-12-18 (viernes): evaluador del 12 escrito (`tbot research study12`: GBM de BTC 1 min con y sin
`eth_r1`/`eth_r5`, entrenado una sola vez en la corrida con velas hasta el 2026-10-25; criterio 1 = cuantil 5 % del
remuestreo por días de la mejora de log-loss > 0; criterio 2 = EV de la política B con ETH ≥ sin ETH). 37 pruebas; 31
errores sembrados, todos detectados; revisión independiente: sin diferencias de criterio (anotó que el diseño del 12,
ETH DENTRO del GBM, no es el del Estudio 7, que usó un combinador logístico: lo fija el pre-registro). Quedan 2 (14 y
15) y H16a, con 4,5 semanas. Canales: t.me sigue bloqueado desde la nube; ningún canal nuevo; tabla sin cambios de fondo.

Nota del 2026-12-25 (viernes, sesión local con Fredy: «como vamos»): **revisión independiente de los evaluadores que
escribió la rutina** (12, 14, 15, H16a, 40, 43, 44/46 y 68; docs/04, ítem 74; nota común 9 de docs/01). Sin errores en
las hipótesis, el α, los umbrales ni las pruebas; sí dos fallos en la muestra del 43 (tope y final) que podían cambiar
su veredicto. Precisiones fechadas ANTES del código (9f152b0 y c51d97b): horario de IQ congelado con huella SHA-256
(`horario_iq.HUELLA_CONGELADA`) y validado al leerlo; 43 con tope en la vela del 2027-04-26 (antes, la del 2027-07-18;
puede terminar «SIN DATOS SUFICIENTES» en el tope, y su consecuencia es solo informativa) y final de la muestra contado
con operaciones que tienen precio compuesto; H16a: pasado el 2027-02-02, un día sin publicar cuenta como día sin
decisiones tras 2 reintentos, con un tope de 3 días (con más, error); 40: reintentos de los días vacíos de Deriv. Sin
cambio de procedimiento: un zip o un CSV dañado espera (3) en 12, 14 y 15; las esperas por red llevan `::error::` y el
tipo de error; el 15 comprueba el 2027-01-18 antes de bajar el año; 44 y 46 dicen cuántas operaciones llevan (nunca
aciertos); los informes que entrenan al evaluar guardan las versiones. Regla 6 nueva (arriba). Estado: GitHub en verde
desde el 2026-12-12, cola sin pendientes, registro sin días perdidos (60 días por carpeta), libro de OKX al día. El plan
del 2027-01-19 no cambia (24 órdenes). Si Fredy confirma el horario de IQ antes del 2027-01-12, el mismo commit fechado
cambia `config/horario_iq_blitz.json` y la huella. Revisión final de esos arreglos (2 revisores más): los archivos de
Binance cortados o dañados (zip o CSV vacío, solo la cabecera, ilegible o con una fila incompleta) ya no pasan como
datos en ninguna descarga de Binance de las confirmaciones (`data.binance.velas_del_zip`; 12, 14, 15 y 43 esperan, 3;
H16a, hasta el 2027-02-02; 19 y 72, error, 1); en el registro diario quedan pendientes; `config/research.toml` también
tiene huella.

Nota del 2026-12-26 (sábado, sesión local con Fredy: «como vamos»): registro diario más firme (docs/04, ítem 76; ver
«Registro diario en rojo» y «Cruce del registro», más abajo) y 9 imprecisiones de la documentación del 25 corregidas. El
registro no tiene huecos escondidos en lo que se puede cruzar (5 851 señales de 8 628, todas iguales). OKX lista 35 días
de contratos vencidos con su resultado, pero a los pocos días les borra el nombre: el registro ya los busca por su hora
de vencimiento (docs/04, ítem 77; nota común 10 de docs/01). El sello ya no se abre solo el 2027-01-19 (ítem 78) y un
archivo malo de Gate ya no puede costar un día del blitz (ítem 79; nota común 11). Un día que las fuentes entreguen a
medias espera y, a los 10 días, se registra con lo que haya (ítem 80; nota común 12). Plan del 2027-01-19 revisado: lo
pone la rutina ese día.

Nota del 2026-12-31 (jueves): búsqueda de la reversión nocturna (docs/06, 3ag): una pista nueva, «reversión más fuerte
con volumen anormalmente bajo» (Cespa y otros, CEPR DP16128), pero a 1 día y con volumen no público; nuestro equivalente
(ticks por minuto) mide lo mismo que el diferencial del Estudio 34. Sin estudio nuevo. Registro: 65 días en cada carpeta,
código 0; libro de OKX 99,8 %. Hoy cierre temprano de divisas: avisos nocturnos de esta noche, ignorar.

Nota del 2026-12-24 (jueves): búsqueda de la reversión nocturna (docs/06, 3aa): solo una pista nueva, «más fuerte con
volatilidad esperada alta» (resumen de un trabajo de congreso de 2020), ya medida en el Estudio 28 (alta 55,1 %, baja
55,6 %: nada). Sin estudio nuevo. Registro: 58 días en cada carpeta, código 0. Nada que preparar antes del 2027-01-18.

Nota del 2026-12-17 (jueves): evaluador del 40 escrito (reversión en Deriv a las 22 UTC, 15 min; solo medida
científica). Quedan 3 (12, 14, 15) y H16a, con 4,5 semanas: siguiente, 12 (ETH → BTC 1 min, velas de Binance por la
cola), luego 14 y 15. Búsqueda del jueves (cambio de día de NY, docs/06 3w): nada nuevo que probar. Conteo del registro:
BTC 2 433 señales en 51 días; con p ≥ 0,60, 206 (sin cambios desde hace días).

Nota del 2026-12-16 (miércoles): evaluador del 43 escrito (`tbot research study43`; señales del 21 juzgadas con el
promedio de Binance, Bybit y OKX descargado en GitHub). Revisión independiente: sin diferencias de criterio; un fallo de
red ahora espera (código 3) en vez de FALLÓ (docs/04, ítem 71). Quedan 4 (12, 14, 15, 40) y H16a: siguiente, 12/14/15
(velas de Binance por la cola), luego 40 (Deriv). Conteo del registro: las señales de BTC con p ≥ 0,60 siguen en 206
desde hace días (meses tranquilos, como en desarrollo): el 43 quizá necesite ampliar la
muestra; el 43 lo hace solo, contando, hasta la vela del 2027-07-18 (desde la precisión del 2026-12-25: hasta la del
2027-04-26, como 44, 46, 52 y 55; el 49 llega a la del 2027-04-25).

Nota del 2026-12-15 (martes): evaluador de 44 y 46 escrito (un módulo, dos comandos). Quedan 5 (12, 14, 15, 40, 43) y
H16a, con 5 semanas: siguiente, 43 (registro `btc` + velas de Bybit y OKX por la cola), luego 12, 14, 15 y 40.
**Pendiente para un sábado (HECHO el 2026-12-19, ver la nota de ese día):** buscar en TODAS las pruebas las que usan el reloj real con una puerta de fecha (como las
dos del 44 que se corrigieron hoy, docs/04 ítem 70): desde el 2027-01-19 fallarían y frenarían la integración de la
rutina. Martes: historial verificado sin nada nuevo (docs/06, 3v).

Nota del 2026-12-14 (lunes): Estudio 62 documentado (NO PASA; idea cerrada; queda la 1e, prioridad baja). Evaluador
del 68 escrito. Quedan 7 (12, 14, 15, 40, 43, 44, 46) y H16a, con 5 semanas: siguiente, 44 (registro `blitz` sellado;
H44a/H44c y sus «-ab», más H44b), luego 46 y 43.

Repriorización del 2026-12-13: sin cambios de orden. Arriba siguen los **8 evaluadores que faltan** (12, 14, 15, 40,
43, 44, 46 y 68) y la decisión sobre H16a, con plazo fijo 2027-01-18: quedan 5 semanas, así que hace falta casi uno
por día hábil de rutina (prioridad: los de registro sellado 43, 44, 46 y 68; luego 12, 14, 15 y 40, que descargan
datos). Hoy se añadió `tbot research study62` a la cola (evaluación única); **mañana (lunes 2026-12-14) la rutina
lo documenta** al pie de su pre-registro (tabla, veredicto, informativos y lectura honesta; si pasa, pre-registrar la
confirmación con ventanas posteriores al 2026-12-11; si no, cerrar la idea del favorito en OKX). Si la orden siguiera
en [pendientes] o en [hechas] con «FALLÓ», revisar la cola en GitHub antes de nada. Quinta semana sin estudio nuevo de
estrategia: no se fuerza.

Repriorización del 2026-12-06: arriba de todo, **escribir los evaluadores de las confirmaciones** que faltan (uno
por día de rutina; lista arriba), porque su plazo es fijo (2027-01-18) y escribirlos con los datos a la vista sería un
riesgo. Tercera semana sin estudio nuevo: las búsquedas solo dieron variantes de lo ya probado o cosas que no se pueden
probar con datos públicos desde la nube. El **domingo 2026-12-13** la rutina añade `tbot research study62` a la cola.
El resto, igual.

**Revisión diaria de la cola de estudios (desde el 2026-12-06; registro de errores 65 y 66).** Si una orden lleva más de
un día en [pendientes], mirar en GitHub (Actions → «Cola de estudios», o la API pública del repositorio: campo `state`
del flujo `cola_estudios.yml`) si la cola corre y qué dijo la orden. «Todavía sin evaluar (código 3)» es lo esperado
mientras su muestra no esté completa: anotarlo en docs/09 una vez por semana. Revisar también las líneas NUEVAS de
[hechas] con «FALLÓ» o «IGNORADA» (traen el motivo; la corrida quedó en rojo): corregir la causa, anotarlo en docs/09 y
volver a poner la orden en [pendientes] (nunca una evaluación que ya existe). Si la cola quedó DESACTIVADA
(`disabled_manually`, con un «::error::» que lo explica: lo pone el trabajo «guardia» cuando lo evaluado pudo no llegar
a la rama, por una máquina perdida o un «Guardar» fallido o cancelado), anotarlo en docs/09 como urgente para la sesión
local. No reactivarla ni volver a poner la orden sin revisar antes el artefacto «cola-resultados-…» (es una evaluación
única; se ve en la API pública: `/actions/artifacts`). Si quedó una rama `claude/rutina-AAAA-MM-DD` de un día anterior
(`git ls-remote --heads origin 'claude/rutina-*'`), su integración falló (la corrida de «Integrar la rutina» queda en
rojo y ya no borra la rama): reaplicarla a mano sobre la rama principal y borrarla después. Las corridas de la cadena
del libro y de la cola las lanza github-actions[bot]: GitHub no avisa a nadie por correo; esta revisión es la alarma.

**Registro diario en rojo (desde el 2026-12-26; docs/04, ítem 76).** Cada carpeta falla por su cuenta y lo demás se
guarda (primero `btc`, `eth` y `nocturna`, que no consultan OKX). Tres estados:
- «pendiente (…)», sin `::error::` y en verde: la fuente aún no publicó, no respondió, o entregó el día a medias («solo
  N de los 1440 minutos…»). Se repite solo en la corrida siguiente. Un fallo largo de OKX deja así 9 de las 12 carpetas
  sin más aviso que el de `faltantes`, que salta con más de 3 días;
- «archivo dañado … queda pendiente», con `::error::` y en verde: la fuente publicó un archivo malo; igual;
- «error inesperado», en ROJO: fallo del programa, respuesta con otro formato o un archivo propio que falta (un modelo o
  su configuración). Leer la traza en el paso «Registrar los días completos…», arreglarlo dentro de los 14 días y
  anotarlo en docs/04.

El paso de días perdidos corre también esos días.

**Día a medias (desde el 2026-12-26; docs/01, nota común 12; docs/04, ítem 80).** Lo escrito no cambia, así que un día
se escribe cuando al menos 1 397 de sus 1 440 minutos tienen todos los datos del modelo y la lista de resultados de OKX
no da error. Si no, espera. A los 10 días de terminar se registra con lo que haya, con `::warning::`: anotarlo en
docs/09 con la carpeta y el día. No es una avería: como las variables miran 60 minutos atrás, basta un minuto que falte
en Binance para que ese día espere.
- Lo mismo si falta o está dañado algo que no es del propio día (velas de los 3 días anteriores, Bybit de la víspera,
  índice de OKX) o Gate. Pero si un archivo de otro día sigue dando un error de red, el día espera hasta perderse.
- Sin el archivo propio de Binance o de Bybit, o sin ninguna vela de OKX, el día no se puede registrar: perdido a los 14
  días. `gran15` espera también los de XRP y DOGE, que no usa: comparte las opiniones con `granblitz`.
- Si Binance completara después un día de `btc` ya escrito a medias, el Estudio 19 terminaría en error sin evaluar (el
  recálculo no coincide con el registro): no tocar el registro; lo decide la sesión local con una nota fechada.
- `nocturna` no tiene esta protección (una respuesta de Deriv sin velas se escribe como una noche sin señales); ningún
  evaluador usa esa carpeta.

**Cruce del registro (sábados, y el 2027-01-19 antes de poner las órdenes en la cola).** `tbot registro cruce` comprueba
que las señales de cada carpeta coinciden con las que el gran bot recalcula con sus propias consultas a OKX; solo lee
hora, lado y probabilidad, nunca resultados. Revisa todas las de los contratos de OKX y del blitz de BTC; del blitz de
ETH, de BTC 1 min y de ETH 1 min, solo las de los minutos que el gran bot guarda. No revisa `nocturna`.
- 0 = todo coincide.
- 1 = alguna falta, sobra o cambia, o a un día le faltan más de 6 ventanas de `gran5` o más de 2 de `gran15`: un día se
  escribió con datos a medias. Anotarlo en docs/09 con la carpeta y las horas, NO borrar ni reescribir archivos del
  registro y dejarlo para la sesión local. No detiene las órdenes del 2027-01-19: se evalúa con lo registrado. Lo que
  falte a la vez en las dos carpetas solo se ve en ese conteo de ventanas. «Sin ventana en el gran bot» apunta al gran
  bot, no a la carpeta: le basta un minuto sin velas de Solana (en `granblitz`, también de XRP o DOGE).
- 2 = nada que cruzar (¿carpeta equivocada?) o la revisión falló: leer la traza.

El 2026-12-26: 5 851 de las 8 628 señales de esas ocho carpetas en 61 días, todas iguales; a `gran5` le faltan 2
ventanas del 2026-12-13, ya anotadas.

**Días perdidos (desde el 2026-12-08; nota común al final de docs/01).** `tbot registro faltantes` (solo nombres de
archivo, nunca resultados) lista, por carpeta del registro, los días sin archivo del 2026-10-26 a anteayer. Código: 0
normal; 1 = algún día con más de 3 días de atraso (ALERTA: mirar el registro diario en GitHub y anotarlo en docs/09);
2 = error: no existe la carpeta o un `perdidos.txt` tiene una fecha imposible (esa carpeta no declara nada, las demás
siguen y el registro diario termina en rojo después de guardar: reparar esa línea). Si el archivo de un día sigue sin
existir 14 días después de terminar, el propio registro diario lo anota en `results/registro/<carpeta>/perdidos.txt`
(`--declarar`) y desde entonces cuenta como registrado y sin señales en todas las confirmaciones: el registro diario ya
no lo registra aunque sus datos aparezcan después, y si su archivo aparece igual, ningún evaluador lo lee
(`dias_perdidos.archivos`). Es mecánico: NADIE escribe perdidos.txt a mano (ni la rutina ni la sesión
local), ni lo borra, ni lo cambia después de ver resultados (la única excepción es reparar una fecha imposible, que no
puede salir del registro diario). Si la causa es nuestra (el registro diario falla),
arreglarlo dentro de esos 14 días: así el día se registra y no se pierde.

**Revisión diaria del libro de OKX (desde el 2026-12-06; registro de errores 62 y 65).** En la preparación diaria,
después de `git pull`, correr `tbot okx cobertura` (solo cuenta fotos; nunca abre resultados) y anotar en docs/09 los
huecos de 3 o más ventanas que aparezcan nuevos. Código de salida:
- 0: normal;
- 1: ALERTA (la última ventana guardada tiene más de 6,5 h, una serie no tiene fotos o una serie se quedó más de
  6,5 h atrás de las otras): revisar en GitHub las ejecuciones de libro_okx.yml;
- 2: falta la carpeta de fotos (se corrió fuera de la carpeta del proyecto) o `--dias` no está entre 1 y 3650.

Si avisa de líneas ilegibles, anotarlo. «Sin grabaciones antes del …» solo dice desde cuándo se cuenta esa serie. El
trabajo `relevo` relanza la cadena cuando «grabar» no lanzó la siguiente grabación (máquina perdida o intentos agotados);
en una ejecución normal sale «skipped» (saltado), y eso es lo esperado. Ojo: solo actúa cuando GitHub da «grabar» por
terminado, y con una máquina perdida eso puede tardar hasta que vence su tiempo (~6 h; el 2026-12-07 la cerró como
«cancelled»). Si «Guardar en la rama» falla, lo grabado queda 90 días como artefacto «libro-sin-subir-…» (se ve en la
API pública: `/actions/artifacts`): anotarlo en docs/09 como urgente para la sesión local.

Repriorización del 2026-11-29: sin cambios de orden. Segunda semana seguida sin estudio nuevo (la búsqueda diaria
solo halló variantes de lo ya probado o cosas que no se pueden probar con datos públicos). Lo siguiente con fecha es el
**Estudio 62** (favorito de BTC 5 min en OKX al segundo 60): sus ventanas terminan el 2026-12-11 y se evalúa UNA vez
desde el 2026-12-13 (domingo). Ese día la rutina debe añadir `tbot research study62` a [pendientes] de
`config/cola_estudios.txt` (el código se niega a correr antes) y documentarlo al día siguiente. Las ideas 1, 1b y 7b
siguen dependiendo de anotaciones de Fredy en la demo de IQ Option (plazo de la 7b: 2027-01-12).

Repriorización del 2026-11-22: la idea 7 (modo de práctica del gran bot) quedó HECHA y baja al final de la tabla. Suben
las ideas 1 y 1b (anotaciones del usuario en la demo de IQ Option): con `scripts/iniciar_gran.sh blitz` ya hay avisos
para practicar, y son lo único que falta para saber si el precio de entrada y el empate coinciden. La 7b sigue arriba
(plazo 2027-01-12). Las confirmaciones (7c, 7d, 4b, 6) no tienen nada que hacer hasta el 2027-01-19. Semana sin
estudios nuevos: la búsqueda diaria no encontró ideas que no estuvieran ya probadas o en espera de confirmación.

Repriorización del 2026-11-15: sube arriba la idea 7 (modo de práctica del gran bot), porque es lo único que pasó en
desarrollo esta semana y ya tiene piezas congeladas y registro; es trabajo de sesión local, sin estudio nuevo. La 1c
sigue, marcada como probablemente débil. Lo demás, igual.

Repriorización del 2026-11-08: OKX (Estudios 54–56) pasa a ser la vía principal, porque liquida con precio real, cobra
cerca del 50 % y el usuario ya lo vio en su cuenta. Las ideas de OKX (1c) suben arriba; las de IQ Option (0, 1, 1b)
siguen, pero dependen de anotaciones del usuario. Los números de las ideas no cambian (se citan en otros documentos).

| # | Idea | Por qué | Estado |
|---|---|---|---|
| 75 | **Estudio 75: opción de 15 min de IQ Option** (ETH y BTC; R = 6–19 min; 8 opiniones del Estudio 67 + `z60`; política ganancia estimada ≥ 0,04) | Fredy (2026-12-26): «seguir con lo más rentable». En OKX casi no hay a quién comprarle (~1,5 USDT por ventana); en IQ Option la plataforma es la contraparte, y antes solo se había mirado R = 5 (Estudio 19) | Pre-registro a6ac5bd, código 128e433. **Pendiente: una sola corrida en la sesión local** (usa `data/processed/` de la PC). Expectativa declarada: ETH 55–57 %, fin de semana 56–60 %, BTC 54,5–56 %; equilibrio 53,48 %. Advertencia propia: más de 200 variantes ya probadas en 2025-03 → 2025-08; no es a ciegas. Falta comprobar en la demo horario, pago y precio de ETH en IQ Option |
| 7b | **Horario real de IQ Option** (Paso 0 de la enmienda a los Estudios 44, 46 y 68) | El blitz se juzga también solo en horario abierto; hoy vale el prudente (domingo 22:00 → viernes 17:00 de Bogotá) en `config/horario_iq_blitz.json` | Pendiente del usuario, sin operar: anotar en IQ Option la hora de cierre del viernes y las pausas del blitz de Bitcoin, antes del 2027-01-12. Si no, queda el prudente. Si cambia, el MISMO commit fechado cambia el archivo y su huella `HUELLA_CONGELADA` en `live/horario_iq.py` (los evaluadores 44, 46, 68 y 72 comprueban esa huella desde el 2026-12-25) |
| 1 | Verificar en la demo de IQ Option el precio de entrada, el empate y el pago del blitz con las anotaciones del usuario (`tbot blitz comparar`) | Regla: la señal solo sirve con el MISMO precio de liquidación | Pendiente del usuario (sesión local). Sin esto, no recomendar el blitz ni siquiera en demo como algo más que práctica |
| 1b | **Medir el retraso del precio de IQ Option frente a Binance, al segundo** (con las capturas o anotaciones de la demo: hora al segundo + precio, frente a las 6 bolsas que graba el modo blitz) | Literatura (2026-11-02): Binance domina la formación del precio y otras bolsas lo siguen con unos segundos de retraso. El Estudio 47 sospechó un pequeño retraso de IQ Option. Si su precio va atrasado varios segundos, el movimiento de Binance en esos segundos anticiparía el precio de entrada y el de cierre del blitz | Pendiente del usuario (sesión local; se puede hacer junto con la idea 1). **No** sirve hacerlo con velas de 1 min: el retraso entre bolsas es de segundos y nuestra decisión llega ≥ 60 s después del último cierre de 1 min. Ya existe `c_disp` (Binance − compuesto) en el modelo del blitz |
| 7d | **Estudio 72: capa de vetos** (D1 no seguir la tendencia de 60 min; D2 no operar en la apertura de Nueva York) | Investigación del prompt de datos alternativos (docs/11). Desarrollo: en el blitz con p42 en horas abiertas de IQ, 54,5 % → 55,9 % y +114 → +247; en el gran bot de OKX 15 min, +484 → +543 | Pre-registro defc48c, código 33e3833. Miradas: enero (α 0,01), abril y julio (α 0,02); `tbot research study72 --mirada …`. Potencia baja en enero (~5 %); nada que hacer hasta entonces |
| 7c | **Estudios 70 y 71** (margen 0 el fin de semana; apoyo del gran bot de 15 min entre semana) | Ronda de mejoras del 2026-11-15 (pre-registro ebe2874); el registro `gran5`/`gran15` ya guarda todo | Nada que hacer hasta el 2027-01-19 (`tbot research study70 --mirada enero`, luego `study71`). Potencia: 70 ~35 % en enero y ~85 % en abril; 71 ~8 % y ~35 % |
| 1c | **OKX: decidir antes de que el libro se vacíe** (por ejemplo, 60 s antes de la ventana y no 10 s) | 10 s antes solo hay ~13 contratos a 0,52; minutos antes, cientos (docs/03, 2.3). Decidir antes daría más cantidad y quizá un libro todavía sin inclinar, a cambio de menos información para el modelo | Pendiente (2026-11-08). Es un estudio nuevo con su propio pre-registro. Conviene esperar a que el libro grabado (Estudio 56) diga cuánto se inclina y cuándo. **Ojo al preparar el pre-registro:** el libro que graba GitHub no puede mirarse para elegir el momento si luego se usa en el Estudio 56; usar solo lo grabado antes de una fecha fija o datos propios separados. Conteo del registro (2026-10-26 → 11-06, sin aciertos): ETH 98 señales (8,2/día, en desarrollo 25,5) y BTC 218 (18,2/día, en desarrollo 11,5); la regla del registro es la misma del Estudio 54 (p ≈ 0,551), así que la diferencia parece del mercado, no del código. **Ojo, probablemente débil (2026-11-08, sesión local):** el Estudio 50 mostró que la ventaja vive en los segundos 40–50 del minuto (58 %); a mitad del minuto, 51 %. Y la cantidad grande (cientos de contratos) está 3–4 min antes, mientras que 15 s antes ya solo hay ~13. Decidir tan pronto perdería casi toda la ventaja |
| 1d | **OKX como *maker***: dejar una orden límite a 0,50–0,51 minutos antes de la ventana en vez de comprar a 0,52 al final | Kalshi (Bürgi, Deng y Whelan 2025–26): los *makers* ganan más que los *takers*; pero quien deja la orden corre el riesgo de que solo se la llenen cuando va a perder (selección adversa) | Sin estudio: no hay historial público del libro de OKX con colas; la grabación del Estudio 56 solo guarda los mejores precios. Revisar tras la mirada de enero del Estudio 56. 2026-12-01: Becker (72,1 M operaciones de Kalshi, resumen) da *maker* +2,66 % / *taker* −2,65 % a 0,50 (docs/06, 3p); no mide la selección adversa en 5 min |
| 1e | **Favorito en precios extremos al final de la ventana de OKX** (BTC 5 min, segundos 240–285, precio ≥ 0,95) | Calibración informativa del Estudio 62 (*post hoc*): a 0,97 de precio medio el favorito ganó 98,9–99,9 % (~1 450 ventanas) | Sin estudio: falta saber si el diferencial en esos segundos deja algo (el grabador guarda los mejores precios, se puede medir). Solo con ventanas posteriores al 2026-12-11 y pre-registro propio; ganancia tope ~2 centavos por contrato, poca liquidez. Prioridad baja |
| 0 | **Aprender con el precio de la plataforma**: entrenar y juzgar los modelos con el precio con que liquida IQ Option (promedio con pesos de bolsas en USDT, Estudio 47) | Estudios 34, 36–38, 41, 42 y 47 | **Estudio 42 PASA en desarrollo** (55,3 %, EV +0,029, 12 de 13 meses); con el precio reconstruido del Estudio 47, 55,3 % (octubre 56,3 %). Modelo congelado `BTCUSDT-blitz3-compuesto-0f8694`, modo de práctica (`scripts/iniciar_blitz.sh`). Confirmación: Estudios 44 (H44a–c) y 46, una vez, después del 2027-01-18. **Siguiente:** (a) variables del propio precio reconstruido (no del de Binance) en un estudio nuevo pre-registrado, sin tocar el modelo congelado; (b) **ETH en blitz: Estudio 51 PASA, pero NO aplica a IQ Option** (allí solo hay ETH/USD OTC, precio propio; 2026-11-07) (2026-11-07): p ≥ 0,57 → 31 señales/día con 56,9 % (4 bolsas 56,7 %), casi sin coincidir con BTC; modelo congelado `ETHUSDT-blitz3-compuesto-5d7319`, modo `scripts/iniciar_blitz.sh --eth`, registro `blitz_eth` en la nube; confirmación: Estudio 52 (enero de 2027). **Solana (Estudio 53, la otra cripto con blitz real en IQ): NO PASA** (p ≥ 0,57: 55,2 % [52,1 %], 2,6/día). En IQ Option solo queda el blitz de BTC |
| 2 | Traders con historial **verificado** (Myfxbook, Darwinex, eToro, ranking de TradingView): ¿quién acierta ≥ 60 % de verdad y cómo? | El usuario cree que hay algo detrás de quien acierta a diario | Primera revisión hecha (docs/06, sección 3b): menos del 1 % gana de forma repetida; el acierto alto suele esconder pérdidas grandes. Segunda revisión (2026-11-03, docs/06 sección 3c): copiar sube el riesgo (Management Science 2020), sin ganancia tras costos; ~7 % cobra en empresas de fondeo. Las páginas de cuentas concretas no abren desde la nube. **Siguiente:** solo en sesión local, bajar el CSV completo de 2–3 cuentas verificadas con ≥ 3 años (Myfxbook/Darwinex) y desarmar hora, duración y riesgo; los martes en la nube, pasar a la idea pendiente de mayor prioridad . Tercera revisión (2026-11-17, docs/06 sección 3h): Hyperliquid, historial público en la cadena: 14–17 % de cuentas con ganancia; las que más ganan aciertan < 40 %; el 64,75 % es de alta frecuencia (probable *maker*). Sexta pasada (2026-12-29, docs/06 3ae): Followme 67,6 % de acierto medio y solo 47 % con ganancia; fondeo, el «7 % cobra» sigue siendo un único dato de 2024. Nada nuevo |
| 2b | **Posiciones de las cuentas grandes de Hyperliquid** como pista del minuto siguiente de BTC | Único historial de traders verificado al 100 % (docs/06, 3h) | **Baja prioridad:** la API no abre desde la nube; antes de pre-registrar, comprobar si GitHub Actions llega a api.hyperliquid.xyz y si hay historial anterior al 2026-10-25. Es «seguir a las ballenas» (copiar), ya descartado como regla; solo valdría como variable medida |
| 2c | **Perpetuo de Binance en los segundos 0–49** como variable del GBM de BTC 1 min (aggTrades de futuros en data.binance.vision) | Los perpetuos llevan la mayor parte del volumen; es la única entrada de «segundos» aún no probada (docs/06, 3m) | **Baja prioridad (2026-11-25):** el Estudio 24 (ETH y BTC/USDC en los mismos segundos) mejoró el log-loss pero no la política, y el Estudio 15 mostró que la información de segundos se pierde antes del clic a +10 s. Solo si se automatiza la entrada (≤ 2 s) valdría pre-registrarla |
| 3 | Auditoría prospectiva de canales (Estudio 32) y más canales con señales **no OTC** publicadas antes de la entrada | Comprobar con datos frescos si alguien acierta | En marcha (captura cada hora, 12 canales; auditados del 2026-10-29 al 11-04). Solo 2 canales dan señales verificables, y gotraderssinaisfree dejó de publicar señales tras el 2026-10-31 (solo publicidad): en la práctica queda 1 (QuotexSignalfreee). Canales nuevos: solo en sesión local (t.me no abre desde la nube). 2026-11-13: QuotexSignalfreee 274 verificadas, 49,6 % (antes 56,4 % con 94); los canales «Gavin» publican solo OTC y sus propias listas dan 49,9 % en la 1.ª entrada (87 % solo con 2 gales = azar; docs/06, 3f). Veredicto único el 2027-01-31. **2026-11-20: enmienda 2** (error 60): la tabla de QuotexSignalfreee medía señales TARDÍAS pasadas al día siguiente; ahora se descartan, se leen los formatos en varias líneas y «5Minute». Con eso entran ~1 200 señales no OTC publicadas 1–5 min antes de la entrada (QuotexSignalfreee 576, PocketSignalsM1 414, PocketOptionSignalsM5 111, quotexsignals2814 98). Reauditoría desde el 2026-10-29 en el registro diario de GitHub: **corrió el 2026-11-20** (22 días, del 10-29 al 11-19; QuotexSignalfreee 566, PocketSignalsM1 413, PocketOptionSignalsM5 111, quotexsignals2814 98, gotraderssinaisfree 59, Unidos 5; publicadas 0–4 min antes de la entrada en los 4 canales grandes). Quedan fuera por diseño (pre-registro, sin sesgo por resultado): ~220 señales no OTC de pares que Deriv no tiene (CADJPY, CHFJPY, CADCHF) y 22 de fin de semana sin precio. **2026-11-27, primera tabla descriptiva con la lectura enmendada (sin veredicto):** QuotexSignalfreee 672 verificadas, 51,6 %; PocketSignalsM1 494, 47,0 %; PocketOptionSignalsM5 113, 51,3 %; quotexsignals2814 98, 42,9 %; gotraderssinaisfree 58, 48,3 %; Unidos 5. Ninguno cerca del 54,05 % de equilibrio; la señal publicada a tiempo no mejora la tardía. **2026-12-04 (tabla hasta el 12-02):** QuotexSignalfreee 748, 52,1 % [48,6 %]; PocketSignalsM1 616, 47,7 %; PocketOptionSignalsM5 137, 54,0 % [45,7 %]; quotexsignals2814 100, 43,0 %; gotraderssinaisfree 58, 48,3 %; Unidos 5. Sigue sin canal cuyo límite inferior pase del 50 % **2026-12-11 (tabla hasta el 12-09):** QuotexSignalfreee 909, 51,3 % [48,0 %]; PocketSignalsM1 755, 47,0 %; PocketOptionSignalsM5 151, 53,6 % [45,7 %]; quotexsignals2814 110, 42,7 %; gotraderssinaisfree 58, 48,3 %; Unidos 5. Igual: ninguno sobre el azar. Búsqueda de canales nuevos sin resultado (t.me sigue bloqueado desde la nube) **2026-12-25 (tabla hasta el 12-24):** QuotexSignalfreee 1 290, 51,1 % [48,4 %]; PocketSignalsM1 992, 48,1 %; PocketOptionSignalsM5 397, 46,6 %; quotexsignals2814 156, 46,8 %; gotraderssinaisfree 58, 48,3 %; Unidos 5. Ninguno sobre el azar; sin canales nuevos **2027-01-01 (tabla hasta el 12-31):** QuotexSignalfreee 1 457, 50,7 % [48,1 %]; PocketSignalsM1 1 142, 47,7 %; PocketOptionSignalsM5 460, 47,8 %; quotexsignals2814 177, 46,3 %; gotraderssinaisfree 58, 48,3 %; Unidos 5. Igual; búsqueda sin canales nuevos (solo vfxAlert y páginas comerciales) |
| 4 | Selector BTC + ETH con p ≥ 0,60 en el horario del usuario (21:00–01:00 Bogotá) | Más señales de alta confianza en sus horas | **Baja prioridad:** el modelo congelado de ETH (Estudio 35) dio 0 señales en sus primeros 5 días registrados (conteo, sin aciertos); además el usuario no tiene BTC/ETH a 1 min en su plataforma |
| 4b | **Filtro de «racha reciente» del propio modelo** (acierto de sus últimas 500 operaciones o de los últimos 7 días ≥ equilibrio) | Tercera forma de «confianza»; la ventaja va por épocas (Estudios 20 y 41) | **Estudio 48 PASA** (2026-11-05): +2,3–2,5 puntos entre tomadas y saltadas en desarrollo, +3,9–4,5 en verificación; persistencia semanal 0,36–0,40. Pero la ganancia total casi no cambia (−6 % / +5 %): sirve para operar menos con la misma ganancia. Confirmación pre-registrada: **Estudio 49** (señales registradas de H16b, código listo, se niega a correr antes del 2027-01-19; potencia ~45 %). Nada que hacer hasta entonces |
| 5b | **Kalshi EUR/USD 15 min** (KXEURUSD15M) como plataforma para la reversión nocturna | Única vía hallada con precio externo (Pyth, según un registro ante la CFTC) y vencimientos cortos (docs/06, 3n) | **Baja, solo sesión local:** comprobar (1) si hay contratos de 21 a 24 UTC, (2) regla exacta y precio de Pyth a esas horas, (3) acceso y legalidad desde Colombia (Coljuegos). Sin esas tres respuestas no se pre-registra nada. **2026-12-03 (docs/06, 3r, solo resúmenes):** (1) hay contratos el domingo a las 17:30–21:30 (hora del nombre, probablemente NY); entre semana a las 17:00–18:00 NY no se vio ninguno; (2) partida = Pyth al abrir la ventana, resultado = cierre de Pyth (Public.com); no se sabe si Pyth pausa a las 17:00 NY como en metales; (3) acceso desde Colombia contradictorio. Además la ventana es fija de 15 min, donde la reversión ya falló en Deriv (53,8 %, Estudio 39). **Único paso útil (sesión local, 10 min):** abrir `https://benchmarks.pyth.network/v1/shims/tradingview/history?symbol=FX.EUR/USD&resolution=1&from=…&to=…` para un día de octubre y ver si hay precios de 21 a 23 UTC; si no hay, cerrar la idea |
| 5 | Comparar precios de Deriv con HistData en los mismos minutos | Validar la fuente del registro nocturno | **Baja:** Deriv quedó descartado para operar; solo afecta a la medida científica |
| 6 | **Manipulación del cierre de 5 min de Polymarket** (desde el 2026-02-12) | Dai, Jia y Yu (2026, https://arxiv.org/abs/2606.31675, solo resúmenes) | **Estudio 57 (2026-11-10): H57a y H57b PASAN, H57c no.** En Binance, desde febrero de 2026, más volumen en los 10 s antes de cada marca de 5 min (+0,037 de cuota; se apaga desde agosto); la «reversión» sale sobre todo de que los demás minutos cambiaron. El GBM no empeoró en M5 *por* febrero, pero (*post hoc*) acierta menos en las entradas M5 en los dos periodos (−1,2 y −2,1 pts). **Estudio 58** pre-registrado: confirmar esa brecha con las señales registradas de H16b (2026-10-26 → 2027-01-18), una vez, tras el 2027-01-19; potencia ~25–40 %. Nada que hacer hasta entonces. 2026-11-18: el «efecto del cuarto de hora» (arXiv 2607.09426, docs/06, 3i) apoya la misma lectura; si el 58 confirma, pre-registrar «no avisar en :00/:15/:30/:45» con datos nuevos |
| 7 | **Modo de práctica del gran bot** (OKX 5 y 15 min, blitz): juntar en el bucle en vivo los 6–8 modelos congelados y los metamodelos (`config/gran_bot_*.json`) | Estudios 63, 66 y 67 pasan en desarrollo (casi el doble de señales con el mismo acierto); el registro diario ya los califica (`gran5`, `gran15`, `granblitz`) | **HECHO (2026-11-21):** `live/gran_vivo.py`, `scripts/iniciar_gran.sh blitz|okx5|okx15`, paneles `/gran-blitz`, `/gran-okx5`, `/gran-okx15`. Paridad con datos reales del 2026-11-19: las 12 opiniones idénticas al camino del registro y p_gran igual a la nube (≤ 0,000005). Encontró y corrigió el error 61 (apertura de la vela en los modos en vivo). Decide en 0,4 s (prepara en el segundo 35). Solo práctica hasta las confirmaciones (64, 68, 69; enero y abril) |

### Ideas cerradas (no repetir)

| Idea | Cierre |
|---|---|
| Sentimiento de redes, foros y titulares (velocidad, polaridad, divergencia narrativa-precio) | docs/11 (2026-11-21): sin señal; las noticias van detrás del precio. Sin fuente de texto viable en vivo sin cuenta |
| Posicionamiento de la multitud: ratio largo/corto, interés abierto, liquidaciones (P7) | docs/11: AUC 0,500; las liquidaciones copian el pasado. «Giro brusco» = volatilidad (misma ganancia con menos operaciones) |
| Calendario macro como veto (IPC, empleo, FOMC) | docs/11: toca < 1 % de las operaciones; solo como aviso en el panel |
| Variables de «reloj» (:00/:15/:30/:45, financiación) en el GBM de BTC | Estudio 33: NO PASA (log-loss sí, política no). 2026-10-31 |
| Reversión en Deriv (cualquier horario) | Deriv bloquea divisas < 5 h de 21:00 a 23:59 UTC y cobra la reversión en el pago (Estudios 39–40, ítem 49) |
| Réplica de la reversión nocturna + filtro de diferencial normal | Estudio 34: se replica, pero vive en el diferencial abierto (60–66 %); con diferencial normal 53 % |
| Confirmación de ETH con umbral | Pre-registrada y con modelo congelado (Estudio 35); se evalúa tras el 2027-01-18 |
| Estrategias de «ChatGPT» elegidas por su prueba sobre el pasado | Estudio 45: no destacan después |
| Reglas de largo plazo para adivinar el mes siguiente (media de 10 meses, 12 meses atrás) | Estudio 73: en 7 de 8 mercados no aciertan más que «siempre sube»; a 1 año no se podría comprobar en una vida |
| Operaciones largas con multiplicador (medidas de 1 semana a 1 año) | Estudio 74: a 1 año y con la tarifa de IQ Option, sin ganancia demostrada salvo Bitcoin (pocos años de compra). A 1 semana, 1 mes y 3 meses también la tienen algunas casillas de ETH (×5 a ×20) y una del Nasdaq (1 mes, ×20). No es una señal |
| Blitz de Solana (receta del 42) | Estudio 53: NO PASA (2026-11-07) |
| Solana en los contratos de OKX (5 y 15 min) | Estudio 61: NO PASA (2026-11-11) |
| Blitz de ETH en IQ Option | Allí solo hay ETH/USD (OTC), precio propio de la plataforma; el Estudio 51 pasa con el precio real pero no aplica |
| Favorito de BTC 5 min en OKX al segundo 60 (sesgo favorito–longshot) | Estudio 62: NO PASA (2026-12-13): OKX bien calibrado; −0,029 por contrato al precio real |
| Blitz «continuo» (decidir cada 10 s en vez de una vez por minuto) | Estudio 50: NO PASA (2026-11-07). Queda solo la idea de una 2.ª decisión en el segundo 40, para datos nuevos |
| Filtro de «volumen anormalmente bajo» para la reversión nocturna (ticks del minuto frente a su media de 21 días; idea de Cespa, Gargano, Riddiough y Sarno, CEPR DP16128) | 2026-12-31, sin estudio (docs/06, 3ag): el trabajo es a 1 día; en lo nuestro mediría la misma falta de liquidez que el diferencial (Estudio 34). Solo si algún día hace falta separar volumen y diferencial |
| Umbral por cuantil diario (cobertura fija: operar solo el X % de mayor confianza de cada día; Hao, Chen y Qi, *Algorithms* 2026) | 2026-12-30, sin estudio (docs/06, 3af): con el cuantil del mismo día usa información futura; con el de días anteriores obliga a operar en las épocas malas (Estudio 48). El umbral fijo p ≥ 0,60 ya se adapta solo |
