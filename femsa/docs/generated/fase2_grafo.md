# Fase 2 · El grafo contable (agregados)

> Archivo generado automáticamente por el pipeline (2026-11-26 12:25). No editar a mano.

## Barrido de comunidades (resolución × peso)

| algoritmo | resolucion | n_comunidades | modularidad | estabilidad_ari | peso |
|---|---|---|---|---|---|
| Louvain | 0.5000 | 4.00 | 0.5450 | 1.00 | docs |
| Louvain | 0.7500 | 7.00 | 0.5510 | 1.00 | docs |
| Louvain | 1.00 | 7.00 | 0.5510 | 1.00 | docs |
| Louvain | 1.25 | 7.00 | 0.5510 | 1.00 | docs |
| Louvain | 1.50 | 7.00 | 0.5360 | 0.9640 | docs |
| Louvain | 2.00 | 8.00 | 0.5040 | 0.9740 | docs |
| Leiden | 0.5000 | 4.00 | 0.5450 | 1.00 | docs |
| Leiden | 0.7500 | 7.00 | 0.5510 | 1.00 | docs |
| Leiden | 1.00 | 7.00 | 0.5510 | 1.00 | docs |
| Leiden | 1.25 | 7.00 | 0.5510 | 1.00 | docs |
| Leiden | 1.50 | 7.00 | 0.5360 | 0.9520 | docs |
| Leiden | 2.00 | 8.00 | 0.5050 | 0.9740 | docs |
| Louvain | 0.5000 | 4.70 | 0.4730 | 0.7800 | log_docs |
| Louvain | 0.7500 | 5.00 | 0.5000 | 1.00 | log_docs |
| Louvain | 1.00 | 6.00 | 0.5000 | 1.00 | log_docs |
| Louvain | 1.25 | 5.90 | 0.5000 | 0.9860 | log_docs |
| Louvain | 1.50 | 7.00 | 0.4730 | 0.9860 | log_docs |
| Louvain | 2.00 | 8.20 | 0.4110 | 0.9160 | log_docs |
| Leiden | 0.5000 | 4.30 | 0.4820 | 0.7990 | log_docs |
| Leiden | 0.7500 | 5.00 | 0.4990 | 0.9640 | log_docs |
| Leiden | 1.00 | 5.90 | 0.5000 | 0.9860 | log_docs |
| Leiden | 1.25 | 5.90 | 0.5000 | 0.9860 | log_docs |
| Leiden | 1.50 | 7.00 | 0.4720 | 1.00 | log_docs |
| Leiden | 2.00 | 8.30 | 0.4080 | 0.9450 | log_docs |

## Comunidades (Leiden, peso = documentos, resolución 1.0)

| comunidad | nombre | n_cuentas | cuentas_principales | grupos | documentos | docs_solo_esta_comunidad | tipos_doc_top | monto_mxn |
|---|---|---|---|---|---|---|---|---|
| 0 | Ventas y cobranza | 8 | Clientes nacionales; IVA trasladado; Ventas nacionales; Ingresos por servicios; Bancos BBVA cta concentradora | CLIENTES, EFECTIVO, GASTOS, INGRESOS, PASIVOS | 35,698 | 29,099 | RV, DZ, SA | 2,641,851,986.49 |
| 1 | Compras y pagos a proveedores | 13 | IVA pendiente de acreditar; Proveedores nacionales; Bancos Banorte cta pagadora; IVA acreditable pagado; Gastos de operación varios | ACTIVO_FIJO, EFECTIVO, GASTOS, OTROS_ACTIVOS, PASIVOS | 37,957 | 30,831 | KR, SA, ZP | 1,759,871,875.02 |
| 2 | Inventarios y costo de ventas | 6 | Mercancía recibida no facturada (GR/IR); Costo de ventas; Inventario refacciones; Inventario producto terminado; Inventario materia prima | COSTO, GASTOS, INVENTARIOS, PASIVOS | 15,524 | 15,504 | WE, WA, WI | 1,046,051,141.11 |
| 3 | Provisiones (gastos acumulados y nómina) | 11 | Acreedores diversos; Provisión fletes y maniobras; Provisión servicios profesionales; Provisión bonos y gratificaciones; Provisión gastos acumulados | EFECTIVO, GASTOS, INGRESOS, OTROS_ACTIVOS, PASIVOS, PROVISIONES | 2,131 | 1,186 | SB, SA, AA | 261,800,835.61 |
| 4 | Tesorería e intereses | 2 | Inversiones temporales a la vista; Ingresos por intereses | EFECTIVO, INGRESOS | 1,101 | 431 | SA | 344,824,100.61 |
| 5 | Depreciación del activo fijo | 2 | Depreciación del ejercicio; Depreciación acumulada | ACTIVO_FIJO, GASTOS | 108 | 108 | AF | 6,797,121.54 |
| 6 | Incobrables | 2 | Gasto por cuentas incobrables; Estimación para cuentas incobrables | CLIENTES, GASTOS | 72 | 36 | SA | 8,660,378.88 |

## Miembros y coeficiente de participación

| cuenta | comunidad | desc | docs | fuerza | participacion |
|---|---|---|---|---|---|
| A103010001 | 0 | Clientes nacionales | 28,862 | 45,280 | 0.1700 |
| B205010001 | 0 | IVA trasladado | 17,859 | 35,718 | 0.00 |
| B401010001 | 0 | Ventas nacionales | 14,421 | 28,754 | 0.0040 |
| B401010002 | 0 | Ingresos por servicios | 3,526 | 7,052 | 0.00 |
| A101020001 | 0 | Bancos BBVA cta concentradora | 6,214 | 6,214 | 0.1520 |
| A101020003 | 0 | Bancos Santander cta cobranza | 6,201 | 6,201 | 0.1390 |
| A103010002 | 0 | Clientes partes relacionadas | 2,535 | 3,976 | 0.1690 |
| A601030001 | 0 | Comisiones bancarias | 3,038 | 3,038 | 0.4350 |
| A105010002 | 1 | IVA pendiente de acreditar | 20,871 | 33,154 | 0.00 |
| B201010001 | 1 | Proveedores nacionales | 19,420 | 30,869 | 0.00 |
| A101020002 | 1 | Bancos Banorte cta pagadora | 14,916 | 14,916 | 0.5050 |
| A105010001 | 1 | IVA acreditable pagado | 8,588 | 8,588 | 0.00 |
| A601010003 | 1 | Gastos de operación varios | 4,314 | 7,853 | 0.0590 |
| A601010002 | 1 | Honorarios profesionales | 3,696 | 6,613 | 0.0780 |
| A601010004 | 1 | Fletes y maniobras | 3,244 | 5,667 | 0.0890 |
| A601010005 | 1 | Mantenimiento y reparaciones | 2,369 | 4,194 | 0.0100 |
| A602010001 | 1 | Viáticos y gastos de viaje | 1,755 | 2,929 | 0.0160 |
| B201010002 | 1 | Proveedores extranjeros | 1,451 | 2,285 | 0.00 |
| A120010001 | 1 | Equipo de transporte | 168 | 327 | 0.0420 |
| A120010002 | 1 | Equipo de cómputo | 138 | 263 | 0.0520 |
| A120010003 | 1 | Mobiliario y equipo de oficina | 141 | 262 | 0.0870 |
| B201030001 | 2 | Mercancía recibida no facturada (GR/IR) | 7,769 | 7,769 | 0.00 |
| A501010001 | 2 | Costo de ventas | 7,335 | 7,335 | 0.00 |
| A104010003 | 2 | Inventario refacciones | 5,281 | 5,281 | 0.0030 |
| A104010001 | 2 | Inventario producto terminado | 5,149 | 5,149 | 0.0020 |
| A104010002 | 2 | Inventario materia prima | 5,094 | 5,094 | 0.0030 |
| A601040001 | 2 | Mermas y faltantes de inventario | 400 | 400 | 0.00 |
| B201020001 | 3 | Acreedores diversos | 835 | 835 | 0.00 |
| B209020004 | 3 | Provisión fletes y maniobras | 486 | 486 | 0.5230 |
| B209020003 | 3 | Provisión servicios profesionales | 477 | 477 | 0.5260 |
| B209020002 | 3 | Provisión bonos y gratificaciones | 467 | 467 | 0.0830 |
| B209020001 | 3 | Provisión gastos acumulados | 445 | 445 | 0.5420 |
| A601010001 | 3 | Sueldos y salarios | 305 | 377 | 0.00 |
| B207010001 | 3 | Sueldos y salarios por pagar | 144 | 216 | 0.4440 |
| B205020001 | 3 | ISR retenido por pagar | 72 | 144 | 0.00 |
| B402010001 | 3 | Otros ingresos | 86 | 86 | 0.5740 |
| A101010001 | 3 | Caja general | 69 | 69 | 0.6330 |
| A106010001 | 3 | Pagos anticipados | 3 | 3 | 0.00 |
| A102010001 | 4 | Inversiones temporales a la vista | 1,101 | 1,101 | 0.6460 |
| B403010001 | 4 | Ingresos por intereses | 431 | 431 | 0.00 |
| A601020001 | 5 | Depreciación del ejercicio | 108 | 108 | 0.00 |
| B120900001 | 5 | Depreciación acumulada | 108 | 108 | 0.00 |
| A601050001 | 6 | Gasto por cuentas incobrables | 72 | 72 | 0.5000 |
| B103090001 | 6 | Estimación para cuentas incobrables | 36 | 36 | 0.00 |

## Centralidad

| cuenta | desc | grupo | grado | fuerza_docs | intermediacion | pagerank | pagerank_flujo | monto_cargos | monto_abonos | comunidad |
|---|---|---|---|---|---|---|---|---|---|---|
| A103010001 | Clientes nacionales | CLIENTES | 9 | 45,280 | 0.3710 | 0.0870 | 0.1041 | 1,090,877,061.60 | 829,233,582.34 | 0 |
| B205010001 | IVA trasladado | PASIVOS | 4 | 35,718 | 0.0465 | 0.0607 | 0.0229 | 0.00 | 163,456,275.45 | 0 |
| A105010002 | IVA pendiente de acreditar | OTROS_ACTIVOS | 11 | 33,154 | 0.2298 | 0.0997 | 0.0162 | 81,184,284.20 | 48,229,647.85 | 1 |
| B201010001 | Proveedores nacionales | PASIVOS | 10 | 30,869 | 0.4358 | 0.0924 | 0.0753 | 326,400,495.81 | 556,061,960.92 | 1 |
| B401010001 | Ventas nacionales | INGRESOS | 11 | 28,754 | 0.0432 | 0.0500 | 0.0885 | 0.00 | 829,693,079.43 | 0 |
| A101020002 | Bancos Banorte cta pagadora | EFECTIVO | 16 | 14,916 | 0.4784 | 0.0434 | 0.1105 | 465,527,752.74 | 571,832,350.67 | 1 |
| A105010001 | IVA acreditable pagado | OTROS_ACTIVOS | 1 | 8,588 | 0.00 | 0.0254 | 0.0088 | 48,229,647.85 | 0.00 | 1 |
| A601010003 | Gastos de operación varios | GASTOS | 14 | 7,853 | 0.0388 | 0.0276 | 0.0095 | 143,895,154.37 | 7,337,111.02 | 1 |
| B201030001 | Mercancía recibida no facturada (GR/IR) | PASIVOS | 3 | 7,769 | 0.0853 | 0.0329 | 0.0445 | 0.00 | 585,663,222.56 | 2 |
| A501010001 | Costo de ventas | COSTO | 3 | 7,335 | 0.00 | 0.0313 | 0.0088 | 444,055,289.52 | 0.00 | 2 |
| B401010002 | Ingresos por servicios | INGRESOS | 3 | 7,052 | 0.00 | 0.0144 | 0.0265 | 0.00 | 204,411,701.67 | 0 |
| A601010002 | Honorarios profesionales | GASTOS | 12 | 6,613 | 0.2248 | 0.0245 | 0.0094 | 131,543,159.61 | 6,240,241.40 | 1 |
| A101020001 | Bancos BBVA cta concentradora | EFECTIVO | 13 | 6,214 | 0.0432 | 0.0180 | 0.0335 | 467,333,185.63 | 179,783,533.05 | 0 |
| A101020003 | Bancos Santander cta cobranza | EFECTIVO | 13 | 6,201 | 0.0089 | 0.0177 | 0.0315 | 434,148,592.67 | 159,710,038.50 | 0 |
| A601010004 | Fletes y maniobras | GASTOS | 12 | 5,667 | 0.1506 | 0.0224 | 0.0095 | 104,928,996.56 | 7,412,972.21 | 1 |
| A104010003 | Inventario refacciones | INVENTARIOS | 6 | 5,281 | 0.2049 | 0.0236 | 0.0144 | 195,121,194.80 | 153,408,021.35 | 2 |
| A104010001 | Inventario producto terminado | INVENTARIOS | 6 | 5,149 | 0.00 | 0.0229 | 0.0138 | 197,124,578.83 | 152,444,956.08 | 2 |
| A104010002 | Inventario materia prima | INVENTARIOS | 7 | 5,094 | 0.00 | 0.0229 | 0.0138 | 194,735,567.03 | 153,216,823.02 | 2 |
| A601010005 | Mantenimiento y reparaciones | GASTOS | 14 | 4,194 | 0.00 | 0.0149 | 0.0092 | 74,015,879.63 | 5,241,518.91 | 1 |
| A103010002 | Clientes partes relacionadas | CLIENTES | 6 | 3,976 | 0.00 | 0.0104 | 0.0166 | 95,134,215.09 | 71,805,568.56 | 0 |
| A601030001 | Comisiones bancarias | GASTOS | 3 | 3,038 | 0.00 | 0.0109 | 0.0088 | 2,765,796.65 | 0.00 | 0 |
| A602010001 | Viáticos y gastos de viaje | GASTOS | 11 | 2,929 | 0.00 | 0.0116 | 0.0093 | 50,239,556.53 | 7,496,386.49 | 1 |
| B201010002 | Proveedores extranjeros | PASIVOS | 7 | 2,285 | 0.00 | 0.0097 | 0.0117 | 23,264,452.09 | 32,524,099.98 | 1 |
| A102010001 | Inversiones temporales a la vista | EFECTIVO | 4 | 1,101 | 0.0443 | 0.0111 | 0.0257 | 188,784,784.35 | 156,039,316.26 | 4 |
| B201020001 | Acreedores diversos | PASIVOS | 5 | 835 | 0.1296 | 0.0224 | 0.0395 | 451,339.19 | 47,800,290.38 | 3 |
| B209020004 | Provisión fletes y maniobras | PROVISIONES | 10 | 486 | 0.1163 | 0.0096 | 0.0100 | 14,624,478.27 | 15,303,491.13 | 3 |
| B209020003 | Provisión servicios profesionales | PROVISIONES | 10 | 477 | 0.2370 | 0.0093 | 0.0099 | 15,776,678.05 | 15,467,351.89 | 3 |
| B209020002 | Provisión bonos y gratificaciones | PROVISIONES | 10 | 467 | 0.0963 | 0.0220 | 0.0183 | 15,973,255.85 | 16,162,004.76 | 3 |
| B209020001 | Provisión gastos acumulados | PROVISIONES | 10 | 445 | 0.00 | 0.0091 | 0.0097 | 17,636,486.50 | 13,402,992.51 | 3 |
| B403010001 | Ingresos por intereses | INGRESOS | 1 | 431 | 0.00 | 0.0071 | 0.0093 | 0.00 | 4,630,922.89 | 4 |
| A601040001 | Mermas y faltantes de inventario | GASTOS | 3 | 400 | 0.00 | 0.0049 | 0.0088 | 13,449,259.27 | 0.00 | 2 |
| A601010001 | Sueldos y salarios | GASTOS | 3 | 377 | 0.0155 | 0.0200 | 0.0088 | 81,859,346.02 | 0.00 | 3 |
| A120010001 | Equipo de transporte | ACTIVO_FIJO | 7 | 327 | 0.00 | 0.0044 | 0.0091 | 35,178,253.26 | 707,029.59 | 1 |
| A120010002 | Equipo de cómputo | ACTIVO_FIJO | 7 | 263 | 0.00 | 0.0042 | 0.0089 | 27,116,127.81 | 745,409.48 | 1 |
| A120010003 | Mobiliario y equipo de oficina | ACTIVO_FIJO | 8 | 262 | 0.00 | 0.0043 | 0.0093 | 25,972,641.20 | 2,165,798.10 | 1 |
| B207010001 | Sueldos y salarios por pagar | PASIVOS | 3 | 216 | 0.0299 | 0.0110 | 0.0143 | 60,683,393.63 | 60,683,393.63 | 3 |
| B205020001 | ISR retenido por pagar | PASIVOS | 2 | 144 | 0.00 | 0.0098 | 0.0095 | 0.00 | 7,500,194.67 | 3 |
| B120900001 | Depreciación acumulada | ACTIVO_FIJO | 1 | 108 | 0.00 | 0.0227 | 0.0162 | 0.00 | 6,797,121.54 | 5 |
| A601020001 | Depreciación del ejercicio | GASTOS | 1 | 108 | 0.00 | 0.0227 | 0.0088 | 6,797,121.54 | 0.00 | 5 |
| B402010001 | Otros ingresos | INGRESOS | 9 | 86 | 0.00 | 0.0053 | 0.0494 | 0.00 | 10,985,540.61 | 3 |
| A601050001 | Gasto por cuentas incobrables | GASTOS | 2 | 72 | 0.0443 | 0.0100 | 0.0088 | 8,660,378.88 | 0.00 | 6 |
| A101010001 | Caja general | EFECTIVO | 7 | 69 | 0.00 | 0.0046 | 0.0089 | 3,884,832.01 | 1,259,442.55 | 3 |
| B103090001 | Estimación para cuentas incobrables | CLIENTES | 1 | 36 | 0.00 | 0.0076 | 0.0109 | 0.00 | 2,435,614.74 | 6 |
| A106010001 | Pagos anticipados | OTROS_ACTIVOS | 1 | 3 | 0.00 | 0.0035 | 0.0090 | 167,963.11 | 252,193.97 | 3 |

## Aristas raras (≤ 10 documentos)

| desc_a | desc_b | docs | monto | pmi | usuarios | sociedades | pct_cubierto_reglas |
|---|---|---|---|---|---|---|---|
| Inventario producto terminado | Provisión servicios profesionales | 1 | 265,385.71 | -3.37 | CAGUILAR | 3105 | 100.00 |
| Mobiliario y equipo de oficina | Provisión fletes y maniobras | 1 | 214,839.66 | 0.2140 | JORTIZ | 1505 | 100.00 |
| Equipo de transporte | Provisión fletes y maniobras | 1 | 189,695.02 | 0.0390 | DPENA | 2105 | 100.00 |
| Equipo de transporte | Provisión servicios profesionales | 1 | 177,661.88 | 0.0580 | JLEON | 3105 | 100.00 |
| Inventario materia prima | Provisión fletes y maniobras | 1 | 95,300.14 | -3.37 | JORTIZ | 1505 | 100.00 |
| Inventario refacciones | Provisión bonos y gratificaciones | 1 | 88,522.62 | -3.37 | ACRUZ | 1505 | 100.00 |
| Equipo de cómputo | Provisión fletes y maniobras | 1 | 79,632.77 | 0.2360 | HTORRES | 1506 | 100.00 |
| Equipo de cómputo | Provisión bonos y gratificaciones | 2 | 1,126,456.66 | 0.9690 | JLEON, ADIAZ8 | 3105 | 100.00 |
| Inventario materia prima | Provisión servicios profesionales | 2 | 323,409.55 | -2.66 | ACRUZ, CAGUILAR | 1505, 3105 | 100.00 |
| Equipo de transporte | Provisión bonos y gratificaciones | 2 | 311,147.06 | 0.7720 | CAGUILAR, JLEON | 3105 | 100.00 |
| Inventario refacciones | Provisión gastos acumulados | 2 | 270,544.85 | -2.63 | CAGUILAR, ADIAZ8 | 3105 | 100.00 |
| Clientes nacionales | Provisión gastos acumulados | 2 | 191,222.96 | -4.33 | ADIAZ8, CAGUILAR | 3105 | 100.00 |
| Inventario producto terminado | Provisión gastos acumulados | 2 | 149,058.38 | -2.60 | MTORRES, CAGUILAR | 1506, 3105 | 100.00 |
| Inventario producto terminado | Provisión fletes y maniobras | 2 | 134,022.85 | -2.69 | DPENA, CAGUILAR | 2105, 3105 | 100.00 |
| Equipo de transporte | Mantenimiento y reparaciones | 2 | 117,255.18 | -0.8520 | MTORRES, JQUINTERO | 1506, 2105 | 100.00 |
| Inventario materia prima | Provisión bonos y gratificaciones | 2 | 102,627.10 | -2.64 | CAGUILAR, JLEON | 3105 | 100.00 |
| Mobiliario y equipo de oficina | Provisión bonos y gratificaciones | 3 | 864,274.74 | 1.35 | JORTIZ, CAGUILAR, JLEON | 1505, 3105 | 100.00 |
| Mobiliario y equipo de oficina | Provisión servicios profesionales | 3 | 842,136.85 | 1.33 | CAGUILAR, ACRUZ | 1505, 3105 | 100.00 |
| Provisión fletes y maniobras | Ventas nacionales | 3 | 576,744.35 | -3.31 | GSALINAS, DMORA, ATORRES | 1505, 2105, 3105 | 100.00 |
| Inventario materia prima | Provisión gastos acumulados | 3 | 514,301.87 | -2.19 | ADIAZ8, JLEON, CAGUILAR | 3105 | 100.00 |
| Pagos anticipados | Provisión bonos y gratificaciones | 3 | 420,157.08 | 5.20 | JORTIZ, DPENA, CAGUILAR | 1505, 2105, 3105 | 66.70 |
| Equipo de cómputo | Mantenimiento y reparaciones | 3 | 337,898.17 | -0.2500 | EVEGA, JQUINTERO | 1505, 2105 | 100.00 |
| Equipo de cómputo | Gastos de operación varios | 3 | 327,878.54 | -0.8490 | JQUINTERO | 2105 | 100.00 |
| Equipo de transporte | Provisión gastos acumulados | 3 | 310,760.76 | 1.23 | JORTIZ, DPENA, CAGUILAR | 1505, 2105, 3105 | 100.00 |
| Mobiliario y equipo de oficina | Gastos de operación varios | 3 | 178,044.31 | -0.8710 | JQUINTERO | 2105 | 100.00 |
| Inventario refacciones | Provisión servicios profesionales | 4 | 940,196.69 | -2.00 | ACRUZ, HTORRES, HSOTO | 1505, 1506, 2105, 3105 | 100.00 |
| Provisión fletes y maniobras | Otros ingresos | 4 | 676,693.11 | 2.10 | GSALINAS, LRUIZ, DMORA | 1505, 1506, 2105, 3105 | 100.00 |
| Equipo de cómputo | Provisión servicios profesionales | 4 | 557,831.45 | 1.64 | ACRUZ, CAGUILAR, ADIAZ8 | 1505, 3105 | 100.00 |
| Provisión servicios profesionales | Otros ingresos | 4 | 531,870.39 | 2.11 | LRUIZ, GSALINAS, DMORA | 1505, 1506, 2105 | 100.00 |
| Acreedores diversos | Otros ingresos | 4 | 451,339.19 | 1.55 | LRUIZ, GSALINAS, ATORRES | 1505, 1506, 3105 | 100.00 |
| Mobiliario y equipo de oficina | Mantenimiento y reparaciones | 5 | 1,174,514.26 | 0.2400 | JQUINTERO, JORTIZ, HTORRES | 1505, 1506, 2105 | 100.00 |
| Mobiliario y equipo de oficina | Provisión gastos acumulados | 5 | 824,855.11 | 1.91 | CAGUILAR, ACRUZ, DPENA | 1505, 2105, 3105 | 100.00 |
| Bancos BBVA cta concentradora | Fletes y maniobras | 5 | 212,662.11 | -3.86 | RMORALESC, DPENA, HSOTO | 1506, 2105 | 100.00 |
| Bancos Santander cta cobranza | Fletes y maniobras | 5 | 208,405.27 | -3.86 | RMORALESC, NPENA, JORTIZ | 1505, 1506 | 100.00 |
| Bancos BBVA cta concentradora | Viáticos y gastos de viaje | 5 | 178,083.11 | -3.25 | MTORRES, HTORRES, DPENA | 1506, 2105 | 100.00 |
| Caja general | Mantenimiento y reparaciones | 5 | 167,499.72 | 0.9540 | RMORALESC, NPENA, HTORRES | 1505, 1506, 2105 | 100.00 |
| Clientes nacionales | Provisión fletes y maniobras | 6 | 968,919.93 | -3.32 | CAGUILAR, ACRUZ, JORTIZ | 1505, 3105 | 100.00 |
| Provisión bonos y gratificaciones | Otros ingresos | 6 | 539,237.96 | 2.54 | GSALINAS, LRUIZ, ATORRES | 1505, 1506, 3105 | 100.00 |
| Caja general | Gastos de operación varios | 6 | 440,377.03 | 0.5370 | RMORALESC, JORTIZ, OROJAS | 1505, 1506, 2105, 3105 | 100.00 |
| Bancos Santander cta cobranza | Mantenimiento y reparaciones | 6 | 216,162.98 | -3.36 | HTORRES, JORTIZ, NPENA | 1505, 1506, 2105 | 100.00 |
| Bancos Banorte cta pagadora | Gastos de operación varios | 6 | 212,901.73 | -4.84 | ACRUZ, NPENA, RMORALESC | 1505, 1506, 2105 | 100.00 |
| Caja general | Honorarios profesionales | 6 | 191,175.51 | 0.6920 | RMORALESC, PSALAS, HTORRES | 1506, 2105, 3105 | 100.00 |
| Caja general | Viáticos y gastos de viaje | 6 | 188,831.96 | 1.44 | RMORALESC, JORTIZ, PSALAS | 1505, 1506, 3105 | 100.00 |
| Bancos Banorte cta pagadora | Fletes y maniobras | 6 | 134,126.15 | -4.55 | RMORALESC, JORTIZ, ACRUZ | 1505, 1506, 2105 | 100.00 |
| Provisión servicios profesionales | Ventas nacionales | 7 | 1,179,948.78 | -2.45 | ADIAZ, DMORA, ATORRES | 1505, 2105, 3105 | 100.00 |
| Bancos BBVA cta concentradora | Gastos de operación varios | 7 | 305,583.44 | -3.81 | RMORALESC, JORTIZ, ACRUZ1 | 1505, 1506, 3105 | 100.00 |
| Bancos Santander cta cobranza | Honorarios profesionales | 8 | 351,407.54 | -3.52 | RMORALESC, HSOTO, PSALAS | 1506, 2105 | 100.00 |
| Bancos Banorte cta pagadora | Mantenimiento y reparaciones | 8 | 293,958.74 | -3.95 | RMORALESC, NPENA, ACRUZ | 1505, 1506, 3105 | 100.00 |
| Provisión gastos acumulados | Otros ingresos | 9 | 3,840,013.07 | 2.99 | GSALINAS, ADIAZ, LRUIZ | 1505, 1506, 3105 | 100.00 |
| Bancos BBVA cta concentradora | Mantenimiento y reparaciones | 9 | 399,694.18 | -2.96 | RMORALESC, PSALAS, ACRUZ | 1505, 1506, 3105 | 100.00 |
| Bancos Banorte cta pagadora | Viáticos y gastos de viaje | 9 | 329,488.56 | -3.53 | PSALAS, RMORALESC, NPENA | 1505, 1506, 2105, 3105 | 100.00 |
| Bancos Santander cta cobranza | Gastos de operación varios | 9 | 243,842.06 | -3.56 | NPENA, JORTIZ, RMORALESC | 1505, 1506, 2105, 3105 | 100.00 |
| Provisión bonos y gratificaciones | Ventas nacionales | 10 | 2,939,861.54 | -2.07 | GSALINAS, ADIAZ, LRUIZ | 1505, 1506, 3105 | 100.00 |
| Bancos Banorte cta pagadora | Otros ingresos | 10 | 610,742.36 | -0.4130 | DLEON, SAP_SOPORTE, DNAVA | 1505, 1506, 2105, 3105 | 100.00 |
| Caja general | Fletes y maniobras | 10 | 271,558.33 | 1.33 | RMORALESC, JORTIZ, MTORRES | 1505, 1506, 2105, 3105 | 100.00 |

## Patrones que cruzan comunidades

| patron | documentos | monto_mxn | usuarios | tipo_usuario |
|---|---|---|---|---|
| Bancos Banorte cta pagador:S \| Clientes nacionales:H | 4,193 | 280,587,791.91 | 6 | Sistema |
| Bancos Banorte cta pagador:H \| Comisiones bancarias:S | 972 | 867,073.12 | 2 | Sistema |
| Bancos Banorte cta pagador:S \| Clientes partes relacionad:H | 370 | 24,390,168.34 | 6 | Sistema |
| Fletes y maniobras:S \| Provisión fletes y maniobr:H | 245 | 14,270,489.89 | 12 | Persona |
| Honorarios profesionales:S \| Provisión servicios profes:H | 240 | 13,845,664.90 | 12 | Persona |
| Gastos de operación varios:S \| Provisión gastos acumulado:H | 215 | 12,087,919.19 | 12 | Persona |
| Bancos Banorte cta pagador:H \| Inversiones temporales a l:S | 131 | 63,589,318.58 | 4 | Persona |
| Bancos BBVA cta concentrad:H \| Inversiones temporales a l:S | 121 | 64,263,512.86 | 4 | Persona |
| Bancos BBVA cta concentrad:S \| Inversiones temporales a l:H | 113 | 59,749,890.22 | 4 | Persona |
| Bancos BBVA cta concentrad:H \| Bancos Banorte cta pagador:S | 109 | 55,112,866.90 | 4 | Persona |
| Bancos Banorte cta pagador:S \| Inversiones temporales a l:H | 107 | 52,235,263.10 | 4 | Persona |
| Bancos Banorte cta pagador:S \| Bancos Santander cta cobra:H | 107 | 51,953,446.23 | 4 | Persona |
| Bancos BBVA cta concentrad:S \| Bancos Banorte cta pagador:H | 105 | 51,176,620.32 | 4 | Persona |
| Bancos Santander cta cobra:H \| Inversiones temporales a l:S | 101 | 56,301,030.02 | 4 | Persona |
| Bancos Santander cta cobra:S \| Inversiones temporales a l:H | 97 | 44,054,162.94 | 4 | Persona |
| Bancos Banorte cta pagador:H \| Bancos Santander cta cobra:S | 95 | 44,576,420.47 | 4 | Persona |
| Bancos Banorte cta pagador:H \| Sueldos y salarios por pag:S | 72 | 60,683,393.63 | 2 | Sistema |
| Clientes nacionales:H \| Gasto por cuentas incobrab:S | 36 | 6,224,764.14 | 10 | Persona |
| Caja general:S \| Ventas nacionales:H | 16 | 1,929,946.02 | 6 | Persona |
| Bancos Banorte cta pagador:S \| Ventas nacionales:H | 15 | 637,473.90 | 6 | Persona |

## Distancia de cada usuario a sus pares

| usuario | area | distancia_pares | n_pares |
|---|---|---|---|
| FTREJO | Cuentas por cobrar | 0.7690 | 4 |
| CAGUILAR | Contabilidad general | 0.6990 | 8 |
| GSALINAS | Cierre contable | 0.5750 | 4 |
| RMORALESC | Tesorería | 0.4410 | 4 |
| EVEGA | Inventarios | 0.0900 | 4 |
| DMORA | Cierre contable | 0.0840 | 4 |
| KREYES | Inventarios | 0.0760 | 4 |
| ARUIZ | Inventarios | 0.0740 | 4 |
| JORTIZ | Contabilidad general | 0.0710 | 8 |
| LRUIZ | Cierre contable | 0.0670 | 4 |
| ADIAZ | Cierre contable | 0.0650 | 4 |
| JQUINTERO | Inventarios | 0.0580 | 4 |
| ACRUZ | Contabilidad general | 0.0530 | 8 |
| ATORRES | Cierre contable | 0.0430 | 4 |
| SGOMEZ | Inventarios | 0.0380 | 4 |
| DLEON | Cuentas por cobrar | 0.0360 | 4 |
| ASALAS | Cuentas por cobrar | 0.0320 | 4 |
| DNAVA | Cuentas por cobrar | 0.0320 | 4 |
| NMORA | Cuentas por cobrar | 0.0270 | 4 |
| JLEON | Contabilidad general | 0.0250 | 8 |
| PSALAS | Tesorería | 0.0200 | 4 |
| HTORRES | Contabilidad general | 0.0200 | 8 |
| MTORRES | Contabilidad general | 0.0180 | 8 |
| ACRUZ1 | Tesorería | 0.0170 | 4 |
| HSOTO | Contabilidad general | 0.0160 | 8 |
| ADIAZ8 | Contabilidad general | 0.0140 | 8 |
| OROJAS | Tesorería | 0.0140 | 4 |
| NPENA | Tesorería | 0.0130 | 4 |
| DPENA | Contabilidad general | 0.0100 | 8 |
| IRUIZ | Activo fijo | 0.0070 | 3 |
| ONAVA | Activo fijo | 0.0040 | 3 |
| NVEGA | Activo fijo | 0.0030 | 3 |
| MREYES | Activo fijo | 0.0020 | 3 |
| EMENDEZ | Cuentas por pagar | 0.00 | 7 |
| KCRUZ | Cuentas por pagar | 0.00 | 7 |
| MORTIZ | Cuentas por pagar | 0.00 | 7 |
| EPEREZ | Cuentas por pagar | 0.00 | 7 |
| NSOTO | Cuentas por pagar | 0.00 | 7 |
| PLEON | Cuentas por pagar | 0.00 | 7 |
| PDIAZ | Cuentas por pagar | 0.00 | 7 |
| JVEGA | Cuentas por pagar | 0.00 | 7 |
