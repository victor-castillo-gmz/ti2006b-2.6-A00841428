# Fase 1 · Bitácora de inconsistencias, reglas de tratamiento y pruebas de calidad

> Archivo generado automáticamente por el pipeline (2026-11-26 12:18). No editar a mano.

## Bitácora

| id | titulo | evidencia | efecto | regla | tratamiento | afectados |
|---|---|---|---|---|---|---|
| INC-01 | Fechas, periodo, año y numéricos guardados como texto | txtGLcreate y datGLdate vienen como AAAAMMDD en 200,000 partidas; txtPeriod, txtYear, txtBatchNo y txtUnitNo son texto. | No se pueden restar fechas ni ordenar por periodo sin convertir. | RN-03 | Conversión explícita a fecha/entero (pd.to_datetime / CAST en SQL). 0 fechas inválidas. | 200,000 |
| INC-02 | Número de documento repetido entre sociedades | 38,873 números distintos para 84,893 documentos; 17,112 números aparecen en más de una sociedad. | Contar o unir por número mezcla documentos de sociedades distintas. | RN-01 | Llave compuesta doc_id = sociedad-año-número. | 17,112 |
| INC-03 | Tipo de cambio en cero para pesos | 132,014 partidas en MXN tienen txtTC = 0. | Multiplicar por el tipo de cambio anula el importe. | RN-05 | tc_aplicado = 1 para MXN; el TC de COP y GTQ no se modifica. | 132,014 |
| INC-04 | Unidades casi vacías | txtUnitNo/txtUnit vacíos en 184,496 partidas (92.25%). Solo traen unidades: {'MIGO': 15104, 'MI07': 317, 'FB01': 83}. | Esperado: solo los movimientos de inventario llevan unidades. | RN-06 | Se conservan los vacíos; no se imputa. | 184,496 |
| INC-05 | Origen del catálogo distinto a la marca de captura | 12,057 documentos de clases que el catálogo marca como Manual traen txtTpAfec = A; 64 de clases Automático traen M. | Contar capturas manuales por clase de documento da una cifra equivocada. | RN-04 | captura_manual = (txtTpAfec = 'M'); bandera origen_difiere_catalogo. | 12,121 |
| INC-06 | Usuarios de sistema registran en sociedades distintas a la de su catálogo | 41,699 documentos de usuarios cuya sociedad de catálogo ≠ sociedad del documento: {'RFC_BCO5': 20077, 'BATCH_SD5': 11636, 'BATCH_MM5': 9932, 'JOB_AFAB5': 54}. Los usuarios de sistema comparten posición GT000000/MX000000 (64,212 documentos de sistema). | La sociedad del catálogo de usuarios no identifica dónde captura una interfaz; no es por sí sola una anomalía. | RN-10 | tipo_usuario (Persona/Sistema/Genérico) y bandera usuario_otra_sociedad; para interfaces no se interpreta como riesgo. | 41,699 |
| INC-07 | Fechas de creación posteriores al corte y a la fecha de referencia | 204 documentos creados después del 2026-09-30 (máximo 2027-01-04); 10 con creación posterior al 2026-11-19. | Hay documentos con fechas que todavía no ocurren; pendiente confirmar con el socio si es efecto del dato sintético. | RN-03, RN-12 | Banderas creado_post_corte y fecha_creacion_futura; ninguno se elimina. | 204 |
| INC-08 | Catálogo de cuentas con texto sucio y vocabularios mezclados | 25 rubros con variantes (ej. 'Efectivo' vs 'Efectivo y equivalentes'); 3 rubros con espacios no separables; Naturaleza mezcla ['Acreedora', 'Activo', 'Deudora', 'Pasivo', 'Resultados']; 45 descripciones repetidas y 423 de 39+ caracteres (posible truncado). | Agrupar por rubro o naturaleza fragmenta los grupos. | RN-07, RN-08, RN-09 | Normalización de texto, sinónimos de rubro (25 → 24), naturaleza a Deudora/Acreedora/Resultados y grupo_analisis. | 25 |
| INC-09 | Catálogos más amplios que los registros | Solo 44 de 1,707 cuentas, 4 de 50 sociedades y 11 de 14 clases de documento tienen movimientos. | No afecta el análisis, pero el catálogo no dice qué se espera ver. | — | Se cargan los catálogos completos; el análisis usa las cuentas con movimientos. | 1,663 |
| INC-10 | Sin movimientos en FAR ni en inversiones en proceso | El catálogo tiene 5 cuentas de Proveedores - FAR y 23 de inversiones en proceso; con movimientos: 0 y 0. | No se pueden probar los dos flujos de 'deben coexistir' del socio (FAR → CxP, inversión en proceso → activo). | — | Las reglas se configuran igual; su cobertura se reporta como 0% hasta que lleguen datos reales. | 28 |
| INC-11 | Balanzas contables pendientes | El archivo no incluye saldos por cuenta. | No se puede conciliar el libro mayor contra la balanza (integridad del universo). | — | Pendiente de entrega por el socio; el pipeline deja lista la conciliación por sociedad-cuenta-mes. | 0 |
| INC-12 | Cuentas complementarias dentro de rubros de activo | 2 cuentas con movimientos tienen naturaleza contraria a su rubro: B103090001 Estimación para cuentas incobrables (Clientes); B120900001 Depreciación acumulada (Activo fijo). Aparecen en 144 documentos. | Las reglas 3 y 5 (Activos vs Gastos/Provisiones) marcan depreciaciones y estimaciones de incobrables normales. | RN-13 | Bandera es_complementaria en dim_cuenta; las reglas pueden excluirlas como excepción configurable. | 144 |
| INC-13 | IVA clasificado dentro de Pasivos / Otros activos | IVA trasladado (B205010001) está en el rubro Pasivos y aparece en 17,859 documentos; el IVA acreditable (A105010001, A105010002) está en Otros activos. | La regla 4 (Pasivos vs Ingresos) marca cada factura de venta normal: falso positivo masivo. | RN-13 | Bandera es_impuesto / es_iva_trasladado; se resuelve como excepción configurable de la regla, no en código. | 17,859 |

## Reglas de tratamiento

| id | regla |
|---|---|
| RN-01 | La llave de un documento es sociedad + año + número. Nunca se usa el número solo. |
| RN-02 | El importe de análisis es el importe en pesos (valAmt_mxp). El importe en moneda original solo valida la conversión. |
| RN-03 | La fecha contable define el periodo. La fecha de creación solo mide rezago y documentos posteriores al corte. |
| RN-04 | Una captura es manual cuando txtTpAfec = 'M'. El origen del catálogo de clases no se usa para esto. |
| RN-05 | El tipo de cambio de las partidas en pesos es 1. El de COP y GTQ no se modifica. |
| RN-06 | Las unidades vacías se dejan vacías. No se imputa ningún valor. |
| RN-07 | Los textos se estandarizan sin espacios dobles ni no separables, con acentos y un solo nombre por rubro. |
| RN-08 | Naturaleza: Activo ≡ Deudora y Pasivo ≡ Acreedora. Resultados se conserva. |
| RN-09 | Cada cuenta se asigna a un grupo de análisis (EFECTIVO, INGRESOS, GASTOS, COSTO, CLIENTES, INVENTARIOS, ACTIVO_FIJO, INVERSIONES_PROCESO, OTROS_ACTIVOS, PASIVOS, PROVEEDORES_FAR, IMPUESTOS, PROVISIONES, CAPITAL). El mapeo es una tabla editable, no código. |
| RN-10 | Los usuarios se clasifican como Persona, Sistema o Genérico. A las interfaces no se les exige la sociedad del catálogo. |
| RN-11 | No se elimina ningún documento ni partida. Las señales de control marcan, no borran. |
| RN-12 | Fecha de corte, fecha de referencia, rezago máximo y umbrales viven en la tabla de parámetros. |
| RN-13 | Las cuentas de impuestos y las complementarias se marcan con banderas en el catálogo para que las reglas puedan excluirlas como excepciones configurables. |

## Pruebas de calidad

| area | prueba | valor | esperado | ok | nota |
|---|---|---|---|---|---|
| Importación | Partidas cargadas | 200,000 | 200,000 | ✅ |  |
| Importación | Documentos (llave sociedad+año+número) | 84,893 | 84,893 | ✅ |  |
| Duplicados | Filas idénticas repetidas | 0 | 0 | ✅ |  |
| Duplicados | Llave de partida (doc_id, num_linea) repetida | 0 | 0 | ✅ |  |
| Tipos | Fechas contables inválidas | 0 | 0 | ✅ |  |
| Tipos | Fechas de creación inválidas | 0 | 0 | ✅ |  |
| Tipos | Importes no numéricos | 0 | 0 | ✅ |  |
| Cuadre | Documentos descuadrados en MXN (\|Σ\| > tolerancia) | 0 | 0 | ✅ | tolerancia 0.05 |
| Cuadre | Documentos descuadrados en moneda original | 0 | 0 | ✅ |  |
| Cuadre | Máximo \|Σ importe_mxn\| por documento | 0.0100 | ≈ 0 | ✅ |  |
| Signo | Partidas con signo contrario a su D/H | 0 | 0 | ✅ |  |
| Signo | Partidas con importe cero | 0 | 0 | ✅ |  |
| Conversión | Máx \|varAmt × TC_aplicado − valAmt_mxp\| (MXN) | 0.0050 | ≤ 0.01 | ✅ |  |
| Conversión | Partidas que exceden la tolerancia de conversión | 0 | 0 | ✅ |  |
| Conversión | Partidas MXN con txtTC = 0 en la fuente (INC-03) | 132,014 | documentado | ✅ | se corrige con RN-05 |
| Integridad referencial | Partidas con cuenta fuera de catálogo | 0 | 0 | ✅ |  |
| Integridad referencial | Partidas con tipo de documento fuera de catálogo | 0 | 0 | ✅ |  |
| Integridad referencial | Partidas con sociedad fuera de catálogo | 0 | 0 | ✅ |  |
| Integridad referencial | Partidas con usuario fuera de catálogo | 0 | 0 | ✅ |  |
| Integridad referencial | Usuarios con sociedad fuera de catálogo | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de usuario | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de tipo_doc | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de transaccion | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de fecha_contable | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de fecha_creacion | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de periodo | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de moneda | 0 | 0 | ✅ |  |
| Consistencia de documento | Documentos con más de un valor de tp_afec | 0 | 0 | ✅ |  |
| Consistencia | Partidas con periodo ≠ mes de la fecha contable | 0 | 0 | ✅ |  |
| Consistencia | Partidas con año ≠ año de la fecha contable | 0 | 0 | ✅ |  |
| Consistencia | Partidas con moneda ≠ moneda funcional de la sociedad | 0 | 0 | ✅ |  |
| Fechas | Documentos creados antes de su fecha contable | 0 | documentado | ✅ | rezago negativo = registro anticipado |
| Fechas | Rango fecha contable | 2026-01-02 a 2026-09-30 | ene–sep 2026 | ✅ |  |
| Fechas | Rango fecha de creación | 2026-01-02 a 2027-01-04 | documentado | ✅ |  |
| Numeración | Huecos en la numeración por sociedad y tipo de documento | 0 | 0 | ✅ |  |
| Catálogo | Cuentas con movimientos sin grupo de análisis | 0 | 0 | ✅ |  |
