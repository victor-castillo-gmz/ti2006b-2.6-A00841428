# Modelo de datos de LedgerGraph

Este documento describe cómo se organizan los datos en Supabase (Postgres): las capas del dato, el modelo
dimensional estilo Kimball (Etapa 3 del reto) y las tablas que usa la app. Los scripts están en [`/sql`](../sql)
y se despliegan con `python -m pipeline.load_supabase`.

## 1. Capas del dato

```mermaid
flowchart LR
    X[Excel del socio<br/>5 hojas] -->|COPY, todo texto| RAW[(raw<br/>copia fiel)]
    RAW -->|limpio.refrescar<br/>RN-01…RN-13| LIMPIO[(limpio<br/>tipado y estandarizado<br/>+ mv_documentos)]
    LIMPIO -->|dw.refrescar| DW[(dw<br/>modelo Kimball)]
    LIMPIO -->|motor de reglas SQL| APP[(public<br/>reglas, excepciones,<br/>scores, grafo, feedback)]
    PY[Pipeline Python<br/>grafo + score + sugerencias] -->|COPY| APP
    DW --> PBI[Power BI]
    APP --> WEB[App web]
```

| Capa | Esquema | Para qué |
|---|---|---|
| Raw | `raw` | Copia fiel del Excel (todo texto) + bitácora de cargas `raw.cargas`. Nunca se modifica a mano. |
| Limpia | `limpio` | Tipos correctos, textos estandarizados, catálogo con grupo de análisis, parámetros editables y `mv_documentos` (tabla acondicionada a nivel documento con todos los atributos derivados). |
| Dimensional | `dw` | Modelo en estrella para análisis y Power BI. |
| Aplicación | `public` | Reglas variables, excepciones, scores, grafo, sugerencias, feedback y cédulas. |

## 2. Modelo dimensional (Kimball)

**Pasos de la metodología de Kimball aplicados**

1. **Proceso de negocio:** registro de partidas de diario (journal entries) en SAP S/4HANA.
2. **Grano:** una fila = **una partida (línea) de un documento contable**. Es el nivel más atómico disponible;
   cualquier agregado (documento, cuenta, sociedad, mes) se obtiene sumando.
3. **Dimensiones:** fecha (dos roles), cuenta, sociedad, usuario, tipo de documento y transacción SAP.
   El documento (`doc_id`) es una **dimensión degenerada**: identifica el asiento pero no tiene atributos propios
   fuera de los que ya están en el hecho.
4. **Hechos (métricas):** importe en moneda original, importe en MXN, cargo, abono, unidades y rezago en días.

```mermaid
erDiagram
    dim_fecha ||--o{ fact_registro_diario : "fecha_contable_key"
    dim_fecha ||--o{ fact_registro_diario : "fecha_creacion_key"
    dim_cuenta ||--o{ fact_registro_diario : cuenta_key
    dim_sociedad ||--o{ fact_registro_diario : sociedad_key
    dim_usuario ||--o{ fact_registro_diario : usuario_key
    dim_tipo_documento ||--o{ fact_registro_diario : tipo_doc_key
    dim_transaccion ||--o{ fact_registro_diario : transaccion_key

    fact_registro_diario {
        text doc_id PK "dimensión degenerada"
        int num_linea PK
        text num_doc
        int fecha_contable_key FK
        int fecha_creacion_key FK
        int cuenta_key FK
        int sociedad_key FK
        int usuario_key FK
        int tipo_doc_key FK
        int transaccion_key FK
        char dh "S cargo / H abono"
        text moneda
        numeric importe_mo "métrica"
        numeric tc_aplicado
        numeric importe_mxn "métrica principal"
        numeric cargo_mxn "métrica aditiva"
        numeric abono_mxn "métrica aditiva"
        numeric unidades "métrica"
        boolean captura_manual
        int rezago_dias "métrica no aditiva"
    }
    dim_fecha {
        int fecha_key PK "AAAAMMDD"
        date fecha
        int anio
        int trimestre
        int mes
        text nombre_mes
        int dia_semana_iso
        text nombre_dia
        boolean es_fin_semana
        boolean es_fin_de_mes
        text anio_mes
    }
    dim_cuenta {
        int cuenta_key PK
        text cuenta "llave natural"
        text cuenta_desc
        text rubro
        text grupo_analisis
        text clase
        text naturaleza
        boolean es_complementaria
        boolean es_impuesto
        boolean tiene_movimientos
    }
    dim_sociedad {
        int sociedad_key PK
        text sociedad "llave natural"
        text sociedad_nombre
        text pais
        text moneda_funcional
    }
    dim_usuario {
        int usuario_key PK
        text usuario "llave natural"
        text usuario_nombre
        text area
        text usuario_sociedad
        text tipo_usuario "Persona/Sistema/Genérico"
        text estatus
        date fecha_baja
    }
    dim_tipo_documento {
        int tipo_doc_key PK
        text tipo_doc "llave natural"
        text tipo_doc_desc
        text tipo_doc_origen
    }
    dim_transaccion {
        int transaccion_key PK
        text transaccion "llave natural (tcode SAP)"
        text descripcion
        text modulo
    }
```

**Decisiones de diseño**

- **Llaves sustitutas** (enteros) en todas las dimensiones; la llave natural se conserva como atributo único.
- **`dim_fecha` con rol doble:** la misma dimensión se usa como fecha contable y como fecha de creación, lo que
  permite analizar el rezago y los registros posteriores al corte sin duplicar la dimensión.
- **Medidas aditivas** (`cargo_mxn`, `abono_mxn`, `importe_mxn`) vs **no aditivas** (`rezago_dias`, que se promedia).
- **Cuadre:** Σ cargos − Σ abonos = $0.34 MXN sobre 200,000 partidas. Cada documento cuadra a ±$0.05; la diferencia
  global es la suma de redondeos al convertir COP y GTQ a pesos en la fuente.
- **Atributos de análisis** (señales de control, combinación de cuentas, grupos presentes) viven a nivel documento
  en `limpio.mv_documentos`, que funciona como hecho agregado (grano: documento) para la app y el motor de reglas.

## 3. Tablas de la aplicación (`public`)

```mermaid
erDiagram
    reglas ||--o{ excepciones : evalua
    reglas ||--o{ reglas_historial : versiona
    auditores ||--o{ feedback : registra
    comunidades ||--o{ grafo_nodos : agrupa
    scores_documento }o--|| mv_documentos : "doc_id"
    excepciones }o--|| mv_documentos : "doc_id"
    feedback }o--|| mv_documentos : "doc_id"
    cedulas }o--|| mv_documentos : "doc_id"
    sugerencias }o--o| reglas : "al aceptarse"

    reglas { text id PK
             text tipo
             jsonb definicion "lado_a, lado_b, filtros, excepciones"
             text severidad
             boolean activa
             text origen "socio / sugerida / auditor"
             int version }
    excepciones { text regla_id PK
                  text doc_id PK
                  text estado "excepcion / explicado"
                  text motivo }
    scores_documento { text doc_id PK
                       numeric score
                       int ranking
                       text prioridad
                       jsonb explicacion
                       numeric segunda_opinion }
    sugerencias { bigint id PK
                  text tipo
                  jsonb regla_propuesta
                  jsonb evidencia
                  text estado }
    feedback { bigint id PK
               text doc_id
               text veredicto "esperada / a_investigar"
               text comentario
               text auditor }
```

| Tabla | Quién la escribe | Contenido |
|---|---|---|
| `reglas`, `reglas_historial` | loader (reglas del socio) y app | Reglas variables como JSON; cada cambio guarda versión, autor y fecha. |
| `excepciones` | motor SQL (`evaluar_regla`) | Documentos que violan cada regla, con estado `excepcion` o `explicado` (+ motivo). |
| `scores_documento` | loader (Python) | Score LedgerGraph, ranking, percentil, prioridad, explicación y segunda opinión (autoencoder). |
| `grafo_nodos`, `grafo_aristas`, `comunidades` | loader (Python) | Grafo de cuentas con comunidades, centralidad y posiciones. |
| `sugerencias` | loader (Python) y app | Reglas propuestas por el grafo con su evidencia; el auditor las acepta o rechaza. |
| `feedback` | app | Veredicto del auditor por documento (quién, cuándo, por qué). |
| `cedulas` | app (Fase 7) | Cédulas de auditoría generadas por el copiloto. |
| `perfil_usuario`, `laboratorio_modelos`, `metricas_generales` | loader (Python) | Agregados para las pantallas de riesgo por usuario y laboratorio de modelos. |

## 4. Motor de reglas en SQL

`public.evaluar_definicion(jsonb)` implementa exactamente la misma semántica que `pipeline/rules_engine.py`
(la prueba `tests/test_supabase.py` lo verifica regla por regla). Tiempos medidos en Supabase:

| Operación | Tiempo |
|---|---|
| Editar una regla (trigger guarda versión y re-evalúa) | ~0.4 s |
| Vista previa de una regla en el constructor (`vista_previa_regla`) | ~0.4 s |
| Re-evaluar las 9 reglas (`evaluar_todas`) | ~5 s |

## 5. Seguridad

- RLS activado en **todas** las tablas. `anon` (llave pública) no ve nada; `authenticated` solo lee tablas de
  análisis y puede insertar feedback; la **service role** (solo en el servidor de la app) tiene acceso completo.
- Las capas `raw`, `limpio` y `dw` no tienen políticas: están cerradas por defecto (aviso INFO del linter, intencional).
- Las funciones del motor que se "inlinean" no fijan `search_path` (una función con `SET` no puede inlinearse y el
  motor pasaría de < 1 s a ~25 s); todas usan nombres totalmente calificados.
