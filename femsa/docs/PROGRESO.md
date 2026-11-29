# Progreso de LedgerGraph

Todas las cifras de este archivo salen de `docs/generated/*.json` (generados por los notebooks).

## Fase 1 · Ingesta, exploración y calidad de datos — ✅ completa (26-nov-2026)

**Qué se construyó**
- `pipeline/ingest.py`, `clean.py`, `features.py`, `quality.py`, `build.py`: ingesta (todo texto), limpieza con
  reglas RN-01…RN-13, tabla acondicionada a nivel partida y documento, perfil de columnas, 36 pruebas de calidad
  y bitácora INC-01…INC-13.
- `pipeline/rules_engine.py` + `pipeline/reglas/*.json`: motor de reglas declarativas (adelanto de la Fase 4,
  necesario como línea base del benchmark).
- `notebooks/01_exploracion.ipynb` (Run All ≈ 40 s).
- SQL en Supabase (aplicado): `raw.*` (5 tablas), `limpio.*` (parámetros, mapeo de rubros editable, catálogos,
  `lineas`), `limpio.refrescar()`, `limpio.v_lineas`, `limpio.mv_documentos`, `limpio.v_calidad`. RLS activo.
- `pipeline/load_supabase.py`: carga idempotente con COPY + verificación SQL vs Python.
- `tests/`: 23 pruebas (limpieza, atributos, motor de reglas con casos conocidos, integración con datos reales).

**Números clave**
| Métrica | Valor |
|---|---|
| Partidas / documentos | 200,000 / 84,893 (4 sociedades, 3 países, ene–sep 2026) |
| Pruebas de calidad | 36 de 36 OK (0 descuadrados, conversión ≤ $0.005, 0 huérfanos) |
| Combinaciones cuenta+S/H | 161 (66 con ≤ 10 documentos: 246 docs, $27.79 M) |
| Señales de control | baja 26 · genérico 15 · manual en fin de semana 394 · post-corte 204 · creación futura 10 · rezago > 30 d 114 · redondo 27 |
| Regla R4 literal → ajustada | 17,917 → 58 documentos (IVA trasladado excluido por configuración) |
| Casos conocidos | 10 usuarios, 219 documentos (3 dados + 7 descubiertos) |

**Hallazgos nuevos de la fase**
- **INC-12**: Depreciación acumulada y Estimación de incobrables (cuentas complementarias) están dentro de rubros
  de activo → R3/R5 marcan depreciaciones normales.
- **INC-13**: IVA trasladado está en el rubro Pasivos → R4 marca cada factura de venta.
- R1/R2 literales están dominadas por flujos automáticos normales: intereses (431) y comisiones bancarias (3,038)
  registrados por la interfaz bancaria.
- RMORALESC: además de montos redondos, sus importes no redondos se agrupan justo debajo de $50,000
  (patrón típico de fraccionamiento para no rebasar un umbral de autorización).

**Pendiente**
- ✅ (resuelto en la Fase 5) Datos cargados a Supabase y verificados contra Python.
- Balanzas contables (INC-11) y movimientos FAR / inversiones en proceso (INC-10): dependen del socio.

## Fase 2 · El grafo contable — ✅ completa (26-nov-2026)

**Qué se construyó**
- `pipeline/graph.py`: grafo de co-ocurrencia (docs, monto, PMI), flujo dirigido cargo → abono con reparto
  proporcional, bipartitos usuario–cuenta y usuario–combinación, grafo heterogéneo documento–cuenta–usuario–sociedad
  y subgrafo de explicación; Louvain y Leiden con barrido de resolución y estabilidad (ARI entre semillas);
  centralidad (fuerza, intermediación, PageRank, PageRank del flujo); coeficiente de participación; distancia a pares.
- `notebooks/02_grafo.ipynb` (Run All ≈ 20 s), `docs/generated/fase2_*`, 4 gráficas en `docs/img/f2_*`.
- 6 pruebas nuevas (`tests/test_graph.py`).

**Números clave** (fuente: `docs/generated/fase2_metricas.json`)
| Métrica | Valor |
|---|---|
| Grafo de cuentas | 44 nodos, 150 aristas, densidad 0.159, 2 componentes (la depreciación queda aislada) |
| Comunidades | 7 · modularidad 0.551 · Louvain = Leiden (ARI 1.0) · estable entre 10 semillas (ARI 1.0) |
| Ciclos recuperados sin supervisión | Ventas y cobranza · Compras y pagos · Inventarios y costo · Provisiones · Tesorería e intereses · Depreciación · Incobrables |
| Aristas raras (≤ 10 docs) | 55 de 150 |
| Documentos que cruzan comunidades | 9.07% del universo vs **52.05%** de los casos conocidos (5.7×) |
| Distancia a pares (top) | FTREJO 0.77 · CAGUILAR 0.70 · GSALINAS 0.58 · RMORALESC 0.44 |

**Lectura**: las cuentas de bancos, clientes y proveedores son los grandes puentes entre ciclos; por eso tocar bancos
no es raro por sí mismo, lo raro es *con qué* se toca. El grafo convierte esa intuición en números (rareza de aristas,
cruce de comunidades, distancia a pares) que alimentan el score de la Fase 3.

## Fase 3 · Benchmark de algoritmos — ✅ completa (26-nov-2026)

**Qué se construyó**
- `pipeline/doc_features.py`: 21 atributos por documento (9 del grafo + 12 tabulares), recalculados en cada universo.
- `pipeline/inject.py`: 7 tipos de anomalía documentados × 30 documentos, en copias del universo (nunca el original).
- `pipeline/models.py`: 13 métodos — reglas literales y ajustadas, sorpresa en el grafo, Isolation Forest, LOF, HBOS,
  ECOD, autoencoder, Node2Vec + IF, cruce de comunidades, **LedgerGraph** (score aditivo en bits de sorpresa, pesos
  iguales y ajustados) y ensamble por promedio de rangos.
- `pipeline/benchmark.py` (12.7 min la corrida completa) y `pipeline/ablation.py`; `notebooks/03_benchmark.ipynb`.
- Protocolo: semillas 0–4 de ajuste y 5–14 de reporte; leave-one-type-out; casos conocidos sin inyección; los casos
  conocidos y los documentos ambiguos se excluyen del pool de evaluación.
- 8 pruebas nuevas (36 en total, todas pasan).

**Números clave** (fuente: `docs/generated/fase3_metricas.json`, media ± d.e. en 10 semillas de reporte)
| Método | PR-AUC | P@100 | R@500 | Docs para capturar 90% | Explicabilidad |
|---|---|---|---|---|---|
| **LedgerGraph (pesos ajustados)** ← elegido | **0.364 ± 0.042** | 0.53 | 0.58 | 3,394 (4.0%) | 5 |
| Autoencoder | 0.324 ± 0.050 | 0.46 | 0.61 | 1,908 (2.3%) | 2 |
| Sorpresa en el grafo | 0.250 ± 0.010 | 0.54 | 0.34 | — | 5 |
| Reglas del socio (con excepciones) | 0.052 ± 0.014 | 0.13 | 0.23 | 65,191 (76.9%) | 5 |
| Reglas del socio (literales) | 0.008 ± 0.004 | 0.04 | 0.04 | 70,047 (82.7%) | 5 |

- Casos conocidos (universo real): LedgerGraph pone al **100% de los documentos dados** (FTREJO, SAP_SOPORTE,
  RMORALESC) en el top 500 y al **100% de los 219** en el top 1,000. El top 10 del universo real son todos casos conocidos.
- Muestreo aleatorio: para capturar el 90% hay que revisar el 90% del universo.

**Por qué LedgerGraph:** mejor PR-AUC entre todos los métodos y explicabilidad máxima: cada documento se explica con
puntos por evidencia (regla del socio, rareza de la combinación, usuario de baja, monto redondo…). Nunca apaga las
reglas del socio (piso de peso 0.5; ver ablación).

**Límites (reportados, no escondidos)**
- LedgerGraph casi no detecta "usuario fuera de su área" (recall@500 = 0.05); el autoencoder (0.88) y LOF (0.86) sí.
  → Recomendación para la Fase 4/6: una "segunda opinión" del autoencoder en la bandeja.
- "Manual en fin de semana" y "rezago extremo" compiten con 394 y 114 documentos reales con la misma señal (sin
  etiqueta), así que la evaluación por inyección subestima a todos los métodos en esos tipos.
- Leave-one-type-out: los pesos generalizan en 6 de 7 tipos; en "monto redondo" el recall cae de 1.00 a 0.20 si el
  ajuste no vio ese tipo (su peso alto viene de las inyecciones).
- Ablación: permitir pesos en 0 sube el PR-AUC a 0.546 pero apaga 10 de 15 evidencias, incluida la regla del socio;
  se descartó por diseño.
- Datos sintéticos y verdad de referencia construida: estas cifras demuestran que el método detecta patrones
  plantados, no fraude real.

## Fases 4 y 5 · Motor de reglas variables y modelo de datos en Supabase — ✅ completas (26-nov-2026)

**Qué se construyó**
- `sql/04_dimensional.sql`: modelo Kimball en `dw` (grano = partida; `dim_fecha` con rol doble; 6 dimensiones con
  llave sustituta; `dw.refrescar()`). Diagrama y decisiones en [MODELO_DIMENSIONAL.md](MODELO_DIMENSIONAL.md).
- `sql/05_app.sql`: tablas de la app en `public` (reglas + historial, excepciones, scores, grafo, sugerencias, feedback,
  cédulas, auditores, perfil de usuario, laboratorio de modelos).
- `sql/06_motor_reglas.sql`: motor de reglas en Postgres con la misma semántica que Python: `evaluar_definicion`,
  `vista_previa_regla`, `evaluar_regla`, `evaluar_todas`; trigger que versiona y re-evalúa al editar; vistas
  `v_documentos`, `v_excepciones_activas`, `v_resumen_reglas`.
- `sql/07_seguridad.sql`: RLS en todo, políticas mínimas, `security_invoker` en vistas, permisos de la service role.
- `pipeline/scoring.py` (score de producción + explicación + segunda opinión del autoencoder),
  `pipeline/suggest.py` (reglas sugeridas con evidencia), `pipeline/export_app.py` y
  `pipeline/load_supabase.py` (despliegue completo e idempotente con verificación SQL vs Python).
- 10 pruebas nuevas (`tests/test_supabase.py`, `tests/test_suggest.py`).

**Números clave**
| Métrica | Valor |
|---|---|
| Cargado en Supabase | 200,000 partidas · 84,893 documentos · 200,000 hechos en `dw` · 84,893 scores |
| Verificación SQL vs Python | **33 de 33 coinciden** (conteos, señales y resultado de cada regla R1–R9) |
| Editar una regla → re-evaluación | ~0.4 s (vista previa ~0.4 s; las 9 reglas ~5 s) |
| Prioridad del score | alta 850 (1%) · media 3,396 (4%) · baja 80,647 |
| Reglas sugeridas | 10 (8 asociaciones fuertes, 1 arista rara, 1 par de grupos nuevo) |
| Despliegue completo | ~3 min (`python -m pipeline.load_supabase`) |

**Hallazgo técnico**: la primera versión del motor tardaba ~25 s por regla dentro de PL/pgSQL (Postgres no inlinea las
funciones cuando la definición llega como variable). Ejecutarlo con `EXECUTE` y la definición como literal lo bajó a < 1 s.

## Fase 6 · App web — ✅ completa (26-nov-2026)

**Qué se construyó**
- `sql/08_api_app.sql`, `sql/09_api_acciones.sql`: API en SQL, una función por pantalla (lecturas y escrituras).
  La app no tiene lógica de negocio: solo llama `rpc`. Tiempos medidos: < 1.3 s por pantalla (resumen global ~1 s).
- Next.js 14 (App Router) + TypeScript + Tailwind + componentes estilo shadcn/ui (Radix + cva), Sigma.js (grafo),
  Recharts (gráficas), ExcelJS (exportación). 8 pantallas: resumen, grafo, bandeja, documento, constructor de reglas,
  sugeridas, usuarios, laboratorio. Filtros globales por país, sociedad y periodo en la URL.
- Bucle de aprendizaje: marcar 3 documentos con la misma combinación como "esperados" genera una sugerencia de
  excepción; al aceptarla, la regla se actualiza y se re-evalúa (probado: R2 156 → 142 excepciones activas).
- `npm run build` compila las 11 rutas; ESLint sin errores.

**Verificado en el navegador con datos reales**: resumen (856 excepciones, $136.7 M en riesgo, 850 prioridad alta),
bandeja con exportación (Excel válido y CSV de 856 filas), detalle de documento con explicación en lenguaje claro,
clic en el grafo → documentos detrás, constructor de reglas (quitar la exclusión de IVA en R4: vista previa 58 → 17,917
documentos sin guardar), sugerencias, usuarios y laboratorio. Las escrituras (regla nueva, edición con versión,
feedback, aceptar/rechazar sugerencias) se probaron dentro de una transacción con ROLLBACK.

## Fase 7 · Copiloto de auditoría — 🟡 construido, pendiente de probar con la llave de Gemini

**Qué se construyó**
- `web/src/lib/copiloto.ts` + `web/src/app/actions-copiloto.ts`: cédula por documento con formato fijo (qué pasó, por
  qué es atípico, riesgo, evidencia sugerida, a quién escalar, prioridad, limitaciones) y resumen ejecutivo del periodo.
  Vercel AI SDK (`generateText` + salida estructurada con zod) con Gemini.
- Anti-alucinación: el LLM solo recibe un JSON de hechos; después, **cada cifra del texto se verifica contra el
  contexto** y las que no se encuentran se listan en la cédula como "cifras no verificadas".
- Caché en Supabase por hash del contexto (`sql/10_api_cedulas.sql`); exportación a Word (.docx) y a PDF (impresión).

**Pendiente**: agregar `GEMINI_API_KEY` en `web/.env.local` y probar una cédula real. Sin la llave, el botón muestra
claramente que falta la configuración (no simula una respuesta).

## Fase 8 · Databricks — ✅ completa (26-nov-2026)

- `databricks/ledgergraph_pipeline.py` (formato fuente de Databricks) y `.ipynb`: notebook autocontenido (sin Supabase
  ni internet) con ingesta, limpieza, calidad, reglas variables en la tabla Delta `lg_reglas`, grafo, score LedgerGraph
  y salidas Delta + CSV. Guía paso a paso en [DATABRICKS.md](DATABRICKS.md).
- **Validado localmente** (corre en ~1 min): scores idénticos al pipeline para los 84,893 documentos, mismas
  prioridades (850 / 3,396 / 80,647), mismas reglas (R1=116 … R9=10) y 856 documentos en la bandeja, igual que la app.

## Fase 9 · Documentación — ✅ completa (26-nov-2026)

[METODOLOGIA](METODOLOGIA.md), [RESULTADOS](RESULTADOS.md), [DIAGRAMA_PROCESO](DIAGRAMA_PROCESO.md),
[POWERBI_SPEC](POWERBI_SPEC.md), [GUION_DEMO](GUION_DEMO.md), README y la guía PDF para el equipo (`docs/GUIA_EQUIPO.pdf`).

### Pendientes que dependen de terceros
- Probar el copiloto con `GEMINI_API_KEY`; `SUPABASE_SERVICE_ROLE_KEY` para el despliegue en Vercel.
- Balanzas contables y movimientos de FAR / inversiones en proceso (socio).

## Rediseño visual (rama `ui-artista`)

- Dirección "observatorio": fondo tinta con grano, tipografía editorial (Instrument Serif para cifras y títulos, Geist Mono
  para etiquetas) y un solo color de señal (#ff5a36) para lo que pide atención.
- **Portada:** galaxia WebGL con los 84,893 documentos reales (un punto por documento, un brazo por sociedad; rojo =
  prioridad alta, ámbar = resto de excepciones). Cifras que cuentan al aparecer.
- **Grafo 3D** (three.js + react-force-graph-3d): cada ciclo contable es una constelación; brillo (bloom), partículas en
  las aristas raras, cámara que vuela a la cuenta o relación elegida, lista de relaciones raras clicable.
- Bandeja, expediente de documento (anillo de percentil, explicación numerada, subgrafo animado, partidas en cargos/abonos),
  constructor de reglas con vista previa gigante, mapa de usuarios (distancia a pares vs score), laboratorio con mapa de
  calor y barras de esfuerzo, cédula como hoja de papel.
- Mismas funciones SQL y mismos datos: solo cambió la capa visual. `next build` y `next lint` sin errores.

### Versión clara estilo Apple (reemplaza al tema oscuro)

- Fondo blanco, tipografía Inter (legible, cercana a SF Pro), navegación superior translúcida y barra de alcance como la
  sub-navegación de apple.com. Azul #0071e3 para acciones, rojo #ff3b30 solo para lo que pide atención.
- Guía de diseño en `web/DISENO.md`. Las pantallas se rediseñaron en paralelo (portada con esfera de documentos, grafo 3D
  con esferas de estudio, bandeja tipo lista iOS, expediente de documento, reglas con interruptores iOS y vista previa
  gigante, mapa de usuarios, laboratorio, cédula como hoja). `next build` y `next lint` sin errores.
