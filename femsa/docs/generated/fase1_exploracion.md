# Fase 1 · Exploración (agregados)

> Archivo generado automáticamente por el pipeline (2026-11-26 12:19). No editar a mano.

## Volumen por sociedad y país

| pais | sociedad | sociedad_nombre | moneda | documentos | monto_mxn | manuales | usuarios | pct_docs |
|---|---|---|---|---|---|---|---|---|
| Colombia | 2105 | Sociedad Dummy Colombia | COP | 16,019 | 969,360,461.69 | 1,159 | 14 | 18.87 |
| Guatemala | 3105 | Sociedad Dummy Guatemala | GTQ | 12,914 | 777,191,236.01 | 1,009 | 14 | 15.21 |
| México | 1505 | Sociedad Dummy México Operadora | MXN | 38,872 | 2,315,274,824.87 | 2,024 | 16 | 45.79 |
| México | 1506 | Sociedad Dummy México Servicios | MXN | 17,088 | 1,025,714,677.93 | 1,224 | 14 | 20.13 |

## Tipos de documento

| tipo_doc | tipo_doc_desc | tipo_doc_origen | documentos | manuales | monto_mxn | monto_mediano |
|---|---|---|---|---|---|---|
| RV | Factura SD a contabilidad | Automático | 17,859 | 0 | 1,185,057,994.31 | 43,813.06 |
| SA | Documento contable general | Manual | 15,154 | 3,097 | 845,210,547.75 | 3,602.23 |
| DZ | Cobro de cliente | Automático | 13,558 | 64 | 901,037,597.51 | 44,109.50 |
| KR | Factura de proveedor | Automático | 11,878 | 0 | 490,855,623.97 | 25,533.66 |
| ZP | Pago por corrida automática | Automático | 8,660 | 0 | 410,348,341.53 | 25,608.26 |
| WE | Entrada de mercancías | Automático | 7,769 | 0 | 585,663,222.56 | 54,787.55 |
| WA | Salida de mercancías | Automático | 7,335 | 0 | 444,055,289.52 | 43,245.92 |
| SB | Provisión / reclasificación manual | Manual | 1,745 | 1,745 | 113,618,002.07 | 48,194.41 |
| AA | Contabilización activo fijo | Manual | 510 | 510 | 103,553,463.67 | 168,183.72 |
| WI | Documento de inventario físico | Automático | 317 | 0 | 1,343,996.07 | 3,401.22 |
| AF | Depreciación | Automático | 108 | 0 | 6,797,121.54 | 59,173.76 |

## Tipo de usuario

| tipo_usuario | documentos | usuarios | monto_mxn |
|---|---|---|---|
| Genérico | 15 | 1 | 1,712,183.98 |
| Persona | 20,666 | 41 | 1,723,364,353.98 |
| Sistema | 64,212 | 8 | 3,362,464,662.54 |

## Combinaciones

| combinaciones_distintas | combinaciones_con_10_o_menos_docs | documentos_en_combinaciones_raras | monto_en_combinaciones_raras_mxn | pct_docs_top10_combinaciones |
|---|---|---|---|---|
| 161 | 66 | 246 | 27,790,761.32 | 63.62 |

## Señales de control por sociedad

| pais | sociedad | usuario_baja_a_fecha | usuario_generico | captura_manual_fin_semana | creado_post_corte | fecha_creacion_futura | rezago_mayor_max | rezago_extremo | importe_redondo | justo_bajo_umbral |  |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Colombia | 2105 | 0.00 | 0.00 | 114.00 | 44.00 | 2.00 | 210.00 | 34.00 | 0.00 | 1,209.00 |  |
| Guatemala | 3105 | 0.00 | 0.00 | 84.00 | 48.00 | 4.00 | 154.00 | 25.00 | 0.00 | 991.00 |  |
| México | 1505 | 26.00 | 15.00 | 107.00 | 69.00 | 1.00 | 418.00 | 31.00 | 0.00 | 2,862.00 |  |
| México | 1506 | 0.00 | 0.00 | 89.00 | 43.00 | 3.00 | 211.00 | 24.00 | 27.00 | 1,333.00 |  |
| Total |  |  |  |  |  |  |  |  |  |  |  |

## Reglas del socio: literal vs ajustada

| regla | nombre | docs_excepcion_literal | monto_excepcion_mxn_literal | docs_excepcion_ajustada | monto_excepcion_mxn_ajustada | docs_explicados |
|---|---|---|---|---|---|---|
| R1 | Efectivo y equivalentes vs Ingresos | 547 | 14,964,531.11 | 116 | 10,333,608.22 | 431 |
| R2 | Efectivo y equivalentes vs Gastos | 3,194 | 8,169,249.21 | 156 | 5,403,452.56 | 3,038 |
| R3 | Activos (Clientes, Inventarios, Activo fijo) vs Gastos | 596 | 31,042,350.15 | 135 | 20,465,617.80 | 317 |
| R4 | Pasivos o Provisiones vs Ingresos | 17,917 | 1,198,212,988.69 | 58 | 13,154,994.38 | 0 |
| R5 | Activos vs Provisiones | 54 | 9,542,804.61 | 54 | 9,542,804.61 | 0 |
| R6 | Alta de activo fijo sin inversión en proceso | 424 | 101,747,082.70 | 424 | 101,747,082.70 | 0 |
| R7 | Cuenta por pagar sin FAR | 12,283 | 588,586,061.42 | 12,283 | 588,586,061.42 | 0 |
| R8 | Venta sin cliente | 88 | 12,503,061.99 | 88 | 12,503,061.99 | 0 |
| R9 | Provisión de nómina sin gasto de nómina | 10 | 2,486,247.04 | 10 | 2,486,247.04 | 0 |

## Casos sospechosos conocidos

| usuario | grupo | criterio | escenario | documentos | monto_mxn |
|---|---|---|---|---|---|
| FTREJO | dados | documentos creados después de su fecha de baja | Usuario de Cuentas por cobrar dado de baja el 2026-05-15 que siguió registrando efectivo contra ingresos. | 26 | 2,703,925.17 |
| SAP_SOPORTE | dados | todos sus documentos | Usuario genérico de soporte (no identifica a una persona) registrando efectivo contra ingresos. | 15 | 1,712,183.98 |
| RMORALESC | dados | todos sus documentos | Tesorería: salidas de efectivo directo a gasto con montos redondos o justo debajo de $50,000. | 52 | 2,534,103.45 |
| CAGUILAR | descubiertos | todos sus documentos | Contabilidad general: activos contra provisiones (R5) y provisión de nómina sin gasto (R9). | 20 | 2,904,845.15 |
| GSALINAS | descubiertos | todos sus documentos | Cierre contable: provisiones canceladas contra ingresos (R4), posible manipulación de resultados. | 21 | 4,326,970.95 |
| JQUINTERO | descubiertos | todos sus documentos | Inventarios: bajas manuales de inventario contra gasto (R3), con rezagos largos. | 52 | 6,403,721.32 |
| EVEGA | descubiertos | todos sus documentos | Inventarios: bajas manuales de inventario contra gasto (R3). | 16 | 2,913,274.58 |
| KREYES | descubiertos | todos sus documentos | Inventarios: bajas manuales de inventario contra gasto (R3). | 10 | 1,545,470.97 |
| SGOMEZ | descubiertos | todos sus documentos | Inventarios: bajas manuales de inventario contra gasto (R3). | 5 | 337,907.10 |
| ARUIZ | descubiertos | todos sus documentos | Inventarios: bajas manuales de inventario contra gasto (R3). | 2 | 375,141.77 |
