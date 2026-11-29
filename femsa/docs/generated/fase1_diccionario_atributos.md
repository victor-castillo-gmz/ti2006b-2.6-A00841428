# Fase 1 · Diccionario de atributos derivados

> Archivo generado automáticamente por el pipeline (2026-11-26 12:18). No editar a mano.

## Atributos derivados

| nivel | atributo | formula |
|---|---|---|
| partida | doc_id | sociedad \|\| '-' \|\| año \|\| '-' \|\| num_doc (RN-01) |
| partida | tc_aplicado | 1 si moneda = 'MXN' y txtTC = 0; en otro caso txtTC (RN-05) |
| partida | captura_manual | txtTpAfec = 'M' (RN-04) |
| partida | cargo_mxn / abono_mxn | importe_mxn si D/H = S; −importe_mxn si D/H = H |
| partida | rubro, grupo_analisis, naturaleza | del catálogo de cuentas estandarizado (RN-07, RN-08, RN-09) |
| partida | pais | Cat_Sociedades.Pais de la sociedad de la partida |
| documento | n_lineas | número de partidas del documento |
| documento | n_cuentas | número de cuentas distintas del documento |
| documento | monto_mxn | Σ cargo_mxn del documento (= Σ abonos si cuadra) |
| documento | cuadra | \|Σ importe_mxn\| ≤ tolerancia_cuadre |
| documento | rezago_dias | fecha_creacion − fecha_contable, en días |
| documento | rezago_mayor_max | rezago_dias > rezago_max_dias (5) |
| documento | rezago_extremo | rezago_dias > rezago_extremo_dias (30) |
| documento | fin_semana | fecha_contable o fecha_creacion cae en sábado o domingo |
| documento | captura_manual_fin_semana | captura_manual AND fin_semana |
| documento | usuario_activo_a_fecha | NOT (fecha_baja del usuario no nula AND fecha_creacion > fecha_baja) |
| documento | usuario_baja_a_fecha | NOT usuario_activo_a_fecha |
| documento | usuario_generico | tipo_usuario = 'Genérico' |
| documento | usuario_sistema | tipo_usuario = 'Sistema' |
| documento | usuario_otra_sociedad | sociedad del usuario en el catálogo ≠ sociedad del documento |
| documento | creado_post_corte | fecha_creacion > fecha_corte (2026-09-30) |
| documento | fecha_creacion_futura | fecha_creacion > fecha_referencia (2026-11-19) |
| documento | importe_redondo | monto_mxn múltiplo exacto de 1,000 y ≥ 10,000 |
| documento | justo_bajo_umbral | existe T en [10000.0, 50000.0, 100000.0] con 0.9·T ≤ monto_mxn < T |
| documento | origen_difiere_catalogo | captura_manual ≠ (Cat_TiposDoc.Origen = 'Manual') (INC-05) |
| documento | combinacion | cuentas con su D/H, ordenadas y unidas con '\|': ej. A103010001:S\|B205010001:H\|B401010001:H |
| documento | combinacion_cuentas | cuentas distintas ordenadas, sin D/H |
| documento | combinacion_grupos | grupos de análisis distintos ordenados |
| documento | tiene_<GRUPO> | el documento tiene al menos una partida de ese grupo de análisis |
| documento | n_senales_control | usuario_baja_a_fecha + usuario_generico + captura_manual_fin_semana + creado_post_corte + rezago_extremo + importe_redondo (justo_bajo_umbral se usa como atributo del modelo, no como señal, porque por sí solo marca ~7% de los documentos) |

## Cuentas con movimientos (44) y su grupo de análisis

| grupo_analisis | rubro | cuenta | cuenta_desc | partidas | documentos | monto_mxn | naturaleza | es_complementaria | es_impuesto |
|---|---|---|---|---|---|---|---|---|---|
| ACTIVO_FIJO | Activo fijo | A120010001 | Equipo de transporte | 168 | 168 | 35,885,282.86 | Deudora | ❌ | ❌ |
| ACTIVO_FIJO | Activo fijo | A120010002 | Equipo de cómputo | 138 | 138 | 27,861,537.30 | Deudora | ❌ | ❌ |
| ACTIVO_FIJO | Activo fijo | A120010003 | Mobiliario y equipo de oficina | 141 | 141 | 28,138,439.32 | Deudora | ❌ | ❌ |
| ACTIVO_FIJO | Activo fijo | B120900001 | Depreciación acumulada | 108 | 108 | 6,797,121.54 | Acreedora | ✅ | ❌ |
| CLIENTES | Clientes | A103010001 | Clientes nacionales | 28,862 | 28,862 | 1,920,110,643.55 | Deudora | ❌ | ❌ |
| CLIENTES | Clientes | A103010002 | Clientes partes relacionadas | 2,535 | 2,535 | 166,939,783.79 | Deudora | ❌ | ❌ |
| CLIENTES | Clientes | B103090001 | Estimación para cuentas incobrables | 36 | 36 | 2,435,614.74 | Acreedora | ✅ | ❌ |
| COSTO | Costo | A501010001 | Costo de ventas | 7,335 | 7,335 | 444,055,289.52 | Deudora | ❌ | ❌ |
| EFECTIVO | Efectivo y equivalentes | A101010001 | Caja general | 69 | 69 | 5,144,274.56 | Deudora | ❌ | ❌ |
| EFECTIVO | Efectivo y equivalentes | A101020001 | Bancos BBVA cta concentradora | 6,214 | 6,214 | 647,116,718.68 | Deudora | ❌ | ❌ |
| EFECTIVO | Efectivo y equivalentes | A101020002 | Bancos Banorte cta pagadora | 14,916 | 14,916 | 1,037,360,103.41 | Deudora | ❌ | ❌ |
| EFECTIVO | Efectivo y equivalentes | A101020003 | Bancos Santander cta cobranza | 6,201 | 6,201 | 593,858,631.17 | Deudora | ❌ | ❌ |
| EFECTIVO | Efectivo y equivalentes | A102010001 | Inversiones temporales a la vista | 1,101 | 1,101 | 344,824,100.61 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601010001 | Sueldos y salarios | 305 | 305 | 81,859,346.09 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601010002 | Honorarios profesionales | 3,696 | 3,696 | 137,783,401.20 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601010003 | Gastos de operación varios | 4,314 | 4,314 | 151,232,265.71 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601010004 | Fletes y maniobras | 3,244 | 3,244 | 112,341,968.86 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601010005 | Mantenimiento y reparaciones | 2,369 | 2,369 | 79,257,398.45 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601020001 | Depreciación del ejercicio | 108 | 108 | 6,797,121.54 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601030001 | Comisiones bancarias | 3,038 | 3,038 | 2,765,796.65 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601040001 | Mermas y faltantes de inventario | 400 | 400 | 13,449,259.27 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A601050001 | Gasto por cuentas incobrables | 72 | 72 | 8,660,378.88 | Deudora | ❌ | ❌ |
| GASTOS | Gastos | A602010001 | Viáticos y gastos de viaje | 1,755 | 1,755 | 57,735,942.93 | Deudora | ❌ | ❌ |
| INGRESOS | Ingresos | B401010001 | Ventas nacionales | 14,421 | 14,421 | 829,693,079.43 | Acreedora | ❌ | ❌ |
| INGRESOS | Ingresos | B401010002 | Ingresos por servicios | 3,526 | 3,526 | 204,411,701.67 | Acreedora | ❌ | ❌ |
| INGRESOS | Ingresos | B402010001 | Otros ingresos | 86 | 86 | 10,985,540.61 | Acreedora | ❌ | ❌ |
| INGRESOS | Ingresos | B403010001 | Ingresos por intereses | 431 | 431 | 4,630,922.89 | Acreedora | ❌ | ❌ |
| INVENTARIOS | Inventarios | A104010001 | Inventario producto terminado | 5,149 | 5,149 | 349,569,534.91 | Deudora | ❌ | ❌ |
| INVENTARIOS | Inventarios | A104010002 | Inventario materia prima | 5,094 | 5,094 | 347,952,390.05 | Deudora | ❌ | ❌ |
| INVENTARIOS | Inventarios | A104010003 | Inventario refacciones | 5,281 | 5,281 | 348,529,216.15 | Deudora | ❌ | ❌ |
| OTROS_ACTIVOS | Otros activos | A105010001 | IVA acreditable pagado | 8,588 | 8,588 | 48,229,647.85 | Deudora | ❌ | ✅ |
| OTROS_ACTIVOS | Otros activos | A105010002 | IVA pendiente de acreditar | 20,871 | 20,871 | 129,413,932.12 | Deudora | ❌ | ✅ |
| OTROS_ACTIVOS | Otros activos | A106010001 | Pagos anticipados | 3 | 3 | 420,157.08 | Deudora | ❌ | ❌ |
| PASIVOS | Pasivos | B201010001 | Proveedores nacionales | 19,420 | 19,420 | 882,462,456.73 | Acreedora | ❌ | ❌ |
| PASIVOS | Pasivos | B201010002 | Proveedores extranjeros | 1,451 | 1,451 | 55,788,552.07 | Acreedora | ❌ | ❌ |
| PASIVOS | Pasivos | B201020001 | Acreedores diversos | 835 | 835 | 48,251,629.57 | Acreedora | ❌ | ❌ |
| PASIVOS | Pasivos | B201030001 | Mercancía recibida no facturada (GR/IR) | 7,769 | 7,769 | 585,663,222.56 | Acreedora | ❌ | ❌ |
| PASIVOS | Pasivos | B205010001 | IVA trasladado | 17,859 | 17,859 | 163,456,275.45 | Acreedora | ❌ | ✅ |
| PASIVOS | Pasivos | B205020001 | ISR retenido por pagar | 72 | 72 | 7,500,194.67 | Acreedora | ❌ | ✅ |
| PASIVOS | Pasivos | B207010001 | Sueldos y salarios por pagar | 144 | 144 | 121,366,787.26 | Acreedora | ❌ | ❌ |
| PROVISIONES | Provisiones | B209020001 | Provisión gastos acumulados | 445 | 445 | 31,039,479.01 | Acreedora | ❌ | ❌ |
| PROVISIONES | Provisiones | B209020002 | Provisión bonos y gratificaciones | 467 | 467 | 32,135,260.61 | Acreedora | ❌ | ❌ |
| PROVISIONES | Provisiones | B209020003 | Provisión servicios profesionales | 477 | 477 | 31,244,029.94 | Acreedora | ❌ | ❌ |
| PROVISIONES | Provisiones | B209020004 | Provisión fletes y maniobras | 486 | 486 | 29,927,969.40 | Acreedora | ❌ | ❌ |
