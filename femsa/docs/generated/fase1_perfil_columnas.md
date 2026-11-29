# Fase 1 · Perfil de columnas por hoja

> Archivo generado automáticamente por el pipeline (2026-11-26 12:18). No editar a mano.

## Registros (200,000 filas × 22 columnas)

| columna | tipo_inferido | filas | nulos | pct_nulos | cardinalidad | min | max | media | top_valores |
|---|---|---|---|---|---|---|---|---|---|
| txtCia | numérico (texto) | 200,000 | 0 | 0.00 | 4 | 1,505 | 3,105 | 1,860.64 | 1505 (91,806); 1506 (40,208); 2105 (37,689); 3105 (30,297) |
| txtAccNo | texto | 200,000 | 0 | 0.00 | 44 | len 10 | len 10 |  | A103010001 (28,862); A105010002 (20,871); B201010001 (19,420); B205010001 (17,859); A101020002 (14,916) |
| txtAccDesc | texto | 200,000 | 0 | 0.00 | 44 | len 12 | len 39 |  | Clientes nacionales (28,862); IVA pendiente de acreditar (20,871); Proveedores nacionales (19,420); IVA trasladado (17,859); Bancos Banorte cta pagadora (14,916) |
| txtTrans | texto | 200,000 | 0 | 0.00 | 12 | len 4 | len 4 |  | VF01 (53,577); MIGO (30,208); F-28 (26,988); FB01 (24,642); MIRO (21,555) |
| txtDocNo | numérico (texto) | 200,000 | 0 | 0.00 | 38,873 | 100,000,001 | 900,008,211 | 464,330,611.60 | (alta cardinalidad: se reporta solo el rango) |
| txtBatchNo | numérico (texto) | 200,000 | 0 | 0.00 | 3 | 1 | 3 | 1.73 | 1 (84,893); 2 (84,893); 3 (30,214) |
| txtGLcreate | fecha AAAAMMDD (texto) | 200,000 | 0 | 0.00 | 239 | 20,260,102 | 20,270,104 |  | 20260430 (1,282); 20260512 (1,261); 20260731 (1,251); 20260626 (1,239); 20260818 (1,229) |
| datGLdate | fecha AAAAMMDD (texto) | 200,000 | 0 | 0.00 | 239 | 20,260,102 | 20,260,930 |  | 20260430 (1,490); 20260930 (1,469); 20260731 (1,457); 20260331 (1,404); 20260831 (1,384) |
| txtDocType | texto | 200,000 | 0 | 0.00 | 11 | len 2 | len 2 |  | RV (53,577); KR (35,634); SA (30,380); DZ (27,116); ZP (17,320) |
| txt_D/H | texto | 200,000 | 0 | 0.00 | 2 | len 1 | len 1 |  | H (102,824); S (97,176) |
| txtUserId | texto | 200,000 | 0 | 0.00 | 50 | len 5 | len 11 |  | RFC_BCO5 (49,490); BATCH_SD5 (42,831); BATCH_MM5 (24,496); RFC_BCO6 (12,158); BATCH_SD6 (10,746) |
| txtUserIdpos | texto | 200,000 | 0 | 0.00 | 43 | len 8 | len 8 |  | GT000000 (116,979); MX000000 (29,334); MX100148 (8,505); MX100111 (8,406); MX100481 (3,591) |
| txtPeriod | numérico (texto) | 200,000 | 0 | 0.00 | 9 | 1 | 9 | 5.30 | 7 (25,831); 6 (25,081); 4 (24,983); 8 (23,608); 9 (23,376) |
| txtYear | numérico (texto) | 200,000 | 0 | 0.00 | 1 | 2,026 | 2,026 | 2,026.00 | 2026 (200,000) |
| txtCurncy | texto | 200,000 | 0 | 0.00 | 3 | len 3 | len 3 |  | MXN (132,014); COP (37,689); GTQ (30,297) |
| varAmt | numérico (texto) | 200,000 | 0 | 0.00 | 166,678 | -609,368,718.46 | 609,368,718.46 | 0.00 | (alta cardinalidad: se reporta solo el rango) |
| txtTC | numérico (texto) | 200,000 | 0 | 0.00 | 19 | 0.00 | 2.41 | 0.3621 | 0 (132,014); 0.004485 (4,989); 0.00441 (4,667); 0.004472 (4,553); 0.004435 (4,510) |
| valAmt_mxp | numérico (texto) | 200,000 | 0 | 0.00 | 176,738 | -5,921,996.83 | 5,921,996.83 | 0.00 | (alta cardinalidad: se reporta solo el rango) |
| txtUnitNo | numérico (texto) | 200,000 | 184,496 | 92.25 | 2,504 | 1 | 3,984 | 1,121.95 | (alta cardinalidad: se reporta solo el rango) |
| txtUnit | texto | 200,000 | 184,496 | 92.25 | 1 | len 3 | len 3 |  | PZA (15,504) |
| txtPosicion | texto | 200,000 | 0 | 0.00 | 934 | len 21 | len 21 |  | MXN-MXN00000-OPER1000 (906); MXN-MXN01700-OPER2000 (877); MXN-MXN00100-OPER4000 (867); MXN-MXN00300-OPER4000 (866); MXN-MXN01000-OPER4000 (866) |
| txtTpAfec | texto | 200,000 | 0 | 0.00 | 2 | len 1 | len 1 |  | A (188,691); M (11,309) |

## Cat_Cuentas (1,707 filas × 4 columnas)

| columna | tipo_inferido | filas | nulos | pct_nulos | cardinalidad | min | max | media | top_valores |
|---|---|---|---|---|---|---|---|---|---|
| txtAccNo | texto | 1,707 | 0 | 0.00 | 1,707 | len 10 | len 10 |  | A101010001 (1); A101020001 (1); A101020002 (1); A101020003 (1); A102010001 (1) |
| txtAccDesc | texto | 1,707 | 0 | 0.00 | 1,662 | len 3 | len 39 |  | Transferencias Pagadas JP Morgan CNY 35 (4); Transferencias Pagadas Banco Industrial (4); Transferencias Pagadas BBVA Bancomer 04 (3); Ingresos Recibidos JP Morgan CNY 357319 (3); Tr Recibimientos Bco Santander Brasil 1 (3) |
| Rubro | texto | 1,707 | 0 | 0.00 | 25 | len 5 | len 43 |  | Efectivo (649); Gastos de Administracion (579); Ventas (254); Propiedad, Planta y Equipo (38); Provisiones Nómina (37) |
| Naturaleza | texto | 1,707 | 0 | 0.00 | 5 | len 6 | len 10 |  | Resultados (867); Activo (737); Pasivo (57); Deudora (28); Acreedora (18) |

## Cat_TiposDoc (14 filas × 3 columnas)

| columna | tipo_inferido | filas | nulos | pct_nulos | cardinalidad | min | max | media | top_valores |
|---|---|---|---|---|---|---|---|---|---|
| txtDocType | texto | 14 | 0 | 0.00 | 14 | len 2 | len 2 |  | AA (1); SA (1); AB (1); DR (1); DZ (1) |
| Descripcion | texto | 14 | 0 | 0.00 | 14 | len 12 | len 34 |  | Contabilización activo fijo (1); Documento contable general (1); Documento de compensación (1); Factura de cliente (1); Cobro de cliente (1) |
| Origen | texto | 14 | 0 | 0.00 | 2 | len 6 | len 10 |  | Automático (11); Manual (3) |

## Cat_Sociedades (50 filas × 4 columnas)

| columna | tipo_inferido | filas | nulos | pct_nulos | cardinalidad | min | max | media | top_valores |
|---|---|---|---|---|---|---|---|---|---|
| txtCia | texto | 50 | 0 | 0.00 | 50 | len 4 | len 4 |  | 1505 (1); 1506 (1); 2105 (1); 3105 (1); F158 (1) |
| Sociedad | texto | 50 | 0 | 0.00 | 50 | len 19 | len 31 |  | Sociedad Dummy México Operadora (1); Sociedad Dummy México Servicios (1); Sociedad Dummy Colombia (1); Sociedad Dummy Guatemala (1); Sociedad Corpo F158 (1) |
| Pais | texto | 50 | 0 | 0.00 | 10 | len 5 | len 10 |  | México (20); Corpo (7); Colombia (6); Guatemala (6); Brasil (5) |
| Moneda | texto | 50 | 0 | 0.00 | 9 | len 3 | len 3 |  | MXN (27); COP (6); GTQ (6); BRL (5); USD (2) |

## Cat_Usuarios (50 filas × 8 columnas)

| columna | tipo_inferido | filas | nulos | pct_nulos | cardinalidad | min | max | media | top_valores |
|---|---|---|---|---|---|---|---|---|---|
| txtUserId | texto | 50 | 0 | 0.00 | 50 | len 5 | len 11 |  | ACRUZ (1); ACRUZ1 (1); ADIAZ (1); ADIAZ8 (1); ARUIZ (1) |
| Nombre | texto | 50 | 0 | 0.00 | 45 | len 8 | len 24 |  | Andrea Cruz (2); Interfaz materiales MM (2); Interfaz ventas SD (2); Job depreciación (2); Interfaz bancos (2) |
| Area | texto | 50 | 0 | 0.00 | 8 | len 8 | len 20 |  | Contabilidad general (9); Sistemas (9); Cuentas por pagar (8); Tesorería (5); Cierre contable (5) |
| txtCia | numérico (texto) | 50 | 0 | 0.00 | 4 | 1,505 | 3,105 | 2,073.28 | 3105 (14); 1506 (14); 1505 (12); 2105 (10) |
| txtUserIdpos | texto | 50 | 0 | 0.00 | 43 | len 8 | len 8 |  | MX000000 (5); GT000000 (4); MX100074 (1); GT101221 (1); MX100333 (1) |
| Estatus | texto | 50 | 0 | 0.00 | 2 | len 4 | len 6 |  | Activo (49); Baja (1) |
| FechaBaja | fecha AAAAMMDD (texto) | 50 | 49 | 98.00 | 1 | 20,260,515 | 20,260,515 |  | 20260515 (1) |
| TipoUsuario | texto | 50 | 0 | 0.00 | 3 | len 6 | len 8 |  | Dialog (41); Sistema (8); Genérico (1) |
