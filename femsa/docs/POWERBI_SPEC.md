# Guía para armar el tablero de Power BI

Dos formas de conectar (elige una):

- **A. Excel / CSV (lo más rápido).** El archivo `LedgerGraph_PowerBI.xlsx` (hojas Documentos, Lineas, Cuentas, Usuarios,
  Sociedades, Tipos_doc) o los CSV del notebook de Databricks (`excepciones_activas.csv`, `documentos_scores.csv`,
  `resumen_por_sociedad.csv`). *Obtener datos → Excel* y selecciona todas las hojas.
- **B. Supabase (Postgres, datos vivos).** *Obtener datos → Base de datos PostgreSQL*. Servidor: el host del *Session
  pooler* con puerto `:5432`; base `postgres`; usuario y contraseña de la cadena de conexión. Tablas: `dw.fact_registro_diario`,
  `dw.dim_*`, `limpio.mv_documentos`, `public.scores_documento`, `public.excepciones`, `public.reglas`.

## 1. Modelo (vista de modelo)

Con Excel:

| Desde (1) | Hacia (*) | Columna |
|---|---|---|
| Sociedades | Documentos | sociedad |
| Usuarios | Documentos | usuario |
| Tipos_doc | Documentos | tipo_doc |
| Documentos | Lineas | doc_id |
| Cuentas | Lineas | cuenta |

Con Supabase (estrella Kimball): `fact_registro_diario` al centro; `dim_fecha` dos veces (relación activa con
`fecha_contable_key`, inactiva con `fecha_creacion_key`), `dim_cuenta`, `dim_sociedad`, `dim_usuario`,
`dim_tipo_documento`, `dim_transaccion`.

Crea una **tabla de calendario** si usas Excel: `Calendario = CALENDAR(DATE(2026,1,1), DATE(2026,12,31))` y relaciónala
con `Documentos[fecha_contable]`.

## 2. Medidas DAX (tabla Documentos)

```DAX
Documentos = COUNTROWS(Documentos)
Monto MXN = SUM(Documentos[monto_mxn])
Prioridad alta = CALCULATE([Documentos], Documentos[prioridad] = "alta")
Prioridad media = CALCULATE([Documentos], Documentos[prioridad] = "media")
% Prioridad alta = DIVIDE([Prioridad alta], [Documentos])
Monto en riesgo = CALCULATE([Monto MXN], Documentos[prioridad] = "alta")
% Monto en riesgo = DIVIDE([Monto en riesgo], [Monto MXN])
Score promedio = AVERAGE(Documentos[score])
Manuales = CALCULATE([Documentos], Documentos[captura_manual] = TRUE())
Manual fin de semana = CALCULATE([Documentos], Documentos[captura_manual_fin_semana] = TRUE())
Usuario dado de baja = CALCULATE([Documentos], Documentos[usuario_baja_a_fecha] = TRUE())
Usuario genérico = CALCULATE([Documentos], Documentos[usuario_generico] = TRUE())
Creado post corte = CALCULATE([Documentos], Documentos[creado_post_corte] = TRUE())
Importe redondo = CALCULATE([Documentos], Documentos[importe_redondo] = TRUE())
Rezago promedio (días) = AVERAGE(Documentos[rezago_dias])
Rezago > 30 días = CALCULATE([Documentos], Documentos[rezago_extremo] = TRUE())
Señales de control = [Usuario dado de baja] + [Usuario genérico] + [Manual fin de semana] + [Creado post corte]
Cobertura = 1   -- 100% del universo revisado (formato %)
```

Si usas `excepciones_activas.csv`: `Docs que violan reglas = CALCULATE(COUNTROWS(Excepciones), NOT ISBLANK(Excepciones[reglas_violadas]))`.

## 3. Páginas y visuales

**Página 1 · Resumen ejecutivo**
- Tarjetas: Cobertura (100%), Documentos, Monto MXN, Prioridad alta, Monto en riesgo, % Prioridad alta.
- Columnas agrupadas: Prioridad alta por mes (`Calendario[Mes]`).
- Barras horizontales: Prioridad alta por sociedad, color por país.
- Mapa o barras: Monto en riesgo por país.
- Segmentadores (arriba, en una fila): País, Sociedad, Mes.

**Página 2 · Señales de control**
- Matriz: filas Sociedad; valores Manual fin de semana, Usuario dado de baja, Usuario genérico, Creado post corte,
  Rezago > 30 días, Importe redondo.
- Barras: Top 10 usuarios por Prioridad alta (filtro Top N).
- Columnas: Rezago promedio por tipo de documento.

**Página 3 · Reglas del socio**
- Tabla: regla, documentos literal vs con excepciones (R1 547→116, R2 3,194→156, R3 596→135, R4 17,917→58, R5 54→54).
- Mensaje clave en un cuadro de texto: "La regla R4 literal marcaba 21% del universo por el IVA; con la excepción
  configurable quedan 58 casos".

**Página 4 · Detalle para el auditor**
- Tabla: doc_id, fecha_contable, pais, sociedad, usuario, tipo_doc, monto_mxn, score, prioridad (y reglas/explicación si
  usas el CSV), ordenada por score descendente, filtro de página prioridad = alta.
- Drill-through desde las páginas 1 y 2 hacia esta.

## 4. Formato

| Uso | Color |
|---|---|
| México / serie 1 | #2A78D6 |
| Colombia / serie 2 | #EB6834 |
| Guatemala / serie 3 | #1BAF7A |
| Prioridad alta (crítico) | #D03B3B |
| Prioridad media (alerta) | #FAB219 |
| Texto | #0B0B0B · secundario #52514E |
| Fondo | #FCFCFB |

Fuente Segoe UI, títulos de 14 pt, sin ejes dobles, etiquetas de datos solo donde se necesite.

## 5. Cifras para validar

84,893 documentos · $5,087.5 M · prioridad alta 850 · media 3,396 · manuales en fin de semana 394 · usuario de baja 26 ·
usuario genérico 15 · creados después del corte 204 · rezago > 30 días 114 · importes redondos 27.
