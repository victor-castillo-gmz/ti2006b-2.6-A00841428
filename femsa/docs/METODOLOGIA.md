# Metodología de LedgerGraph, explicada desde cero

Este documento explica **cada pieza** del proyecto como si nunca hubieras visto contabilidad de auditoría, grafos ni
machine learning. Cada sección tiene: (1) la idea con una analogía, (2) un dibujo y (3) la parte técnica para defenderla
ante FEMSA. Todas las cifras salen de `docs/generated/*.json`.

---

## 1. El problema en una frase

Auditoría Interna revisa los **registros de diario** (asientos contables) de Coca-Cola FEMSA **con muestras**, porque son
demasiados. Queremos revisar **el 100%** y decirle al auditor **cuáles mirar primero y por qué**.

**Conceptos básicos**

| Término | Qué es | Ejemplo |
|---|---|---|
| Asiento / documento | Un registro contable completo; siempre cuadra (cargos = abonos) | Una venta: cargo a Clientes, abono a Ventas e IVA |
| Partida / línea | Cada renglón del asiento | "Clientes nacionales, cargo, $116" |
| Cargo (S) / Abono (H) | Los dos lados de la partida doble (en SAP: *Soll* / *Haben*) | |
| Cuenta | Dónde se registra el dinero; se agrupan en rubros | Bancos, Ventas, Proveedores |
| Devengación (NIIF) | Los ingresos y gastos se registran cuando ocurren, no cuando se cobran o pagan | La venta se registra al facturar, aunque se cobre después |
| Excepción | Documento que una regla o el modelo marca para revisar. **No es un error**: es un caso a indagar | |

Datos: **200,000 partidas**, **84,893 documentos**, 4 sociedades (México 1505 y 1506, Colombia 2105, Guatemala 3105),
enero–septiembre 2026. Son **sintéticos** con el formato real de SAP.

---

## 2. Limpieza y calidad (Fase 1)

**Analogía:** antes de cocinar se lavan los ingredientes. Si un dato viene mal, cualquier análisis encima estará mal.

```
Excel (texto)  →  capa RAW  →  limpieza (RN-01…RN-13)  →  capa LIMPIA  →  tabla acondicionada (1 fila por documento)
```

- **Se lee todo como texto** para que ninguna conversión sea "mágica".
- **36 pruebas de calidad**, todas OK: los 84,893 documentos cuadran, la conversión de moneda cuadra al medio centavo,
  ningún registro apunta a una cuenta o usuario inexistente.
- **Bitácora de inconsistencias (INC-01…INC-13)**, cada una con su regla de tratamiento. Las más importantes:
  - **INC-02**: el número de documento se repite entre sociedades → la llave es *sociedad + año + número*.
  - **INC-03**: el tipo de cambio viene en 0 para pesos → se usa 1.
  - **INC-12**: la *depreciación acumulada* está dentro del rubro "Activo fijo" → las reglas confundían depreciaciones normales con anomalías.
  - **INC-13**: el *IVA trasladado* está en el rubro "Pasivos" → la regla 4 marcaba **cada factura de venta**.
- **Nunca se borra nada (RN-11)**: los problemas se marcan con banderas.

**Atributos derivados** (con fórmula en `docs/generated/fase1_diccionario_atributos.md`): rezago en días, fin de semana,
usuario activo a la fecha, importe redondo, monto justo debajo de un umbral, combinación de cuentas, país, etc.

---

## 3. Las reglas del socio y por qué deben ser variables (Fase 4)

**Analogía:** una regla es como una alarma de "estas dos cosas no deberían estar juntas". Si la alarma suena con cada
venta normal, nadie le hace caso.

Las 5 reglas del socio son pares de grupos de cuentas que **no deben coexistir** en un asiento:

| Regla | Lado A | Lado B | Riesgo | Literal | Con excepciones |
|---|---|---|---|---|---|
| R1 | Efectivo | Ingresos | Ingresos duplicados / depósitos mal clasificados | 547 | **116** |
| R2 | Efectivo | Gastos | Falta de autorización | 3,194 | **156** |
| R3 | Clientes, Inventarios, Activo fijo | Gastos | Robos, mermas, ajustes no autorizados | 596 | **135** |
| R4 | Pasivos o Provisiones | Ingresos | Manipulación de resultados | 17,917 | **58** |
| R5 | Activos | Provisiones | Manipulación de libros | 54 | **54** |

Además, de las juntas salieron reglas de **"deben coexistir"** (si hay A, debe haber B): venta ⇒ cliente (R8), provisión
de nómina ⇒ gasto de nómina (R9), y FAR ⇒ cuenta por pagar / inversión en proceso ⇒ activo (R6, R7, inactivas porque los
datos no traen movimientos de FAR ni de inversiones en proceso).

**¿Por qué "con excepciones"?** La mayoría de lo que marcaban las reglas literales era flujo normal: intereses y
comisiones que registra la interfaz bancaria, la depreciación automática, el conteo físico de inventario y **el IVA de
cada factura** (R4: de 17,917 a 58). Esas excepciones **son datos**, no código: Auditoría las puede quitar o agregar.

**Cómo funciona el motor (igual en Python, en SQL y en Databricks)**

```
regla = { tipo, lado_a, lado_b, filtros, excepciones }

Para cada documento:
  ¿tiene partidas del lado A?  ¿tiene partidas del lado B?
  no_deben_coexistir → viola si tiene A y B
  deben_coexistir    → viola si tiene A pero no B
  ¿pasa los filtros (país, sociedad, monto, rezago, tipo de usuario…)?
  ¿cumple TODOS los criterios de alguna excepción? → "explicado" (no se cuenta)
```

En Supabase la regla se guarda como JSON; al editarla, un *trigger* guarda la versión (quién y cuándo) y recalcula sus
excepciones en **~0.4 s**. Python y SQL dan **exactamente** el mismo resultado (33/33 verificaciones).

**Reglas sugeridas.** El sistema propone reglas nuevas con su evidencia: relaciones de cuentas casi inexistentes,
pares de grupos que ninguna regla revisa y patrones que se cumplen ≥ 97% de las veces (los documentos que los rompen
son la evidencia). Y **aprende del feedback**: si Auditoría marca 3 documentos del mismo patrón como "esperados", se
propone agregarlos como excepción de la regla.

---

## 4. El grafo contable (Fase 2)

**Analogía:** piensa en una **red social de cuentas**. Cada cuenta es una persona; dos cuentas son "amigas" si aparecen
en el mismo asiento. "Clientes" y "Ventas" son mejores amigas (juntas miles de veces). Si "Caja general" aparece con
"Ventas" sin pasar por "Clientes", es una amistad rara que hay que revisar.

```
   Clientes ──────── Ventas            (13,000+ documentos juntos: relación normal)
      │                │
   Bancos ───────── IVA trasladado
      ╎
   Caja general ┄┄┄┄ Ventas            (pocos documentos: arista RARA)
```

**Términos de grafos**

| Término | Significado aquí |
|---|---|
| Nodo | Una cuenta (44 con movimientos) |
| Arista | Dos cuentas aparecen en el mismo documento (150 aristas) |
| Peso | Cuántos documentos las juntan |
| Arista rara | Juntas en ≤ 10 documentos (55 de 150) |
| PMI | ¿Aparecen juntas más o menos de lo que esperaríamos por azar? |
| Comunidad | Grupo de cuentas muy conectadas entre sí y poco con el resto |
| Centralidad | Qué tan "importante" o "puente" es una cuenta |

**Comunidades = ciclos contables.** Los algoritmos **Louvain** y **Leiden** agrupan las cuentas maximizando la
*modularidad* (cuánto más conectadas están dentro del grupo que lo esperado al azar). **Sin saber nada de contabilidad**,
encontraron 7 grupos que son exactamente los ciclos del negocio: ventas y cobranza, compras y pagos, inventarios y costo,
provisiones, tesorería e intereses, depreciación e incobrables. Ambos algoritmos dan la misma partición (ARI = 1.0) y es
estable entre semillas; modularidad 0.551.

**Por qué importa:** un asiento normal vive dentro de un ciclo. El **9%** del universo cruza ciclos, pero el **52%** de
los casos sospechosos conocidos lo hace (5.7× más).

**Otras vistas:** flujo dirigido (cargo → abono, "por dónde viaja el dinero"), bipartito usuario–cuenta (con qué cuentas
trabaja cada usuario) y grafo heterogéneo documento–cuenta–usuario–sociedad (para explicar un documento).

**Distancia a pares:** comparamos el "perfil" de cuentas de cada usuario contra el de sus compañeros de área (similitud
coseno). FTREJO (0.77), CAGUILAR (0.70), GSALINAS (0.58) y RMORALESC (0.44) se alejan mucho de sus pares.

---

## 5. ¿Cómo sabemos qué método es mejor? (Fase 3: benchmark)

**Analogía:** para probar un detector de metales escondes monedas en la arena (sabes dónde están) y ves cuántas encuentra
y cuánta basura levanta. Aquí **escondemos asientos anómalos** en una copia de los datos.

**Verdad de referencia (sin etiquetas reales)**
1. **Anomalías inyectadas**: 7 tipos × 30 documentos, en 15 copias del universo:
   combinación prohibida, usuario fuera de su área, captura manual en fin de semana, usuario dado de baja, monto
   redondo atípico, rezago extremo, combinación nunca vista.
2. **Casos conocidos**: FTREJO, SAP_SOPORTE, RMORALESC (dados) y 7 usuarios descubiertos en la exploración (219 documentos).

**Contra el autoengaño (sobreajuste):** con las copias 0–4 **se ajusta**; con las 5–14 **solo se reporta**. Además se
prueba si generaliza a un tipo de anomalía que el ajuste nunca vio (*leave-one-type-out*).

**Métricas**

| Métrica | En palabras |
|---|---|
| Precision@k | De los k documentos que el método pone arriba, ¿qué fracción son anomalías? |
| Recall@k | De todas las anomalías, ¿qué fracción quedó en esos k? |
| PR-AUC | Resumen de toda la curva precisión–recall; la principal porque las anomalías son ~0.25% |
| ROC-AUC | Probabilidad de que una anomalía quede arriba de un documento normal |
| Docs para 90% | Cuántos documentos hay que revisar para encontrar 90% de las anomalías |

**Los 13 métodos comparados**

| Método | Idea en una frase |
|---|---|
| Reglas del socio | Las 5 alarmas de pares de cuentas |
| Sorpresa en el grafo | −log P(combinación) − log P(combinación \| usuario): qué tan rara es la combinación, en general y para ese usuario |
| Isolation Forest | Un dato raro se "aísla" con pocos cortes al azar |
| LOF | Un dato raro está lejos de sus vecinos |
| HBOS / ECOD | Qué tan en la cola está cada atributo (histogramas / distribución empírica) |
| Autoencoder | Una red neuronal aprende a "reconstruir" lo normal; lo que reconstruye mal es raro |
| Node2Vec + IF | Convierte cuentas y usuarios en vectores con caminatas aleatorias en el grafo |
| Cruce de comunidades | Cuántos ciclos contables toca el asiento |
| **LedgerGraph** | Suma de "sorpresas" en bits de cada evidencia (nuestro método) |
| Ensamble | Promedio de rangos de los 3 mejores |

---

## 6. LedgerGraph: el método elegido

**Idea:** cada evidencia aporta **puntos de sorpresa**. Algo que le pasa a la mitad de los documentos no sorprende (≈1
bit); algo que le pasa a 1 de cada 1,000 sorprende mucho (≈10 bits).

```
bits(evidencia) = −log₂( fracción de documentos igual o más extremos que este )
score = Σ  peso × bits        (15 evidencias: regla del socio, rareza de la combinación, usuario de baja, monto redondo, …)
```

**Ejemplo real (documento de FTREJO):** usuario dado de baja (35.0 pts) + combinación rara en el universo (24.3) +
se comporta distinto a su área (11.7) + monto atípico (5.9) → prioridad **alta**. Eso es exactamente lo que ve el auditor.

**Resultados (10 semillas de reporte)**

| | LedgerGraph | Autoencoder | Reglas del socio |
|---|---|---|---|
| PR-AUC | **0.364 ± 0.042** | 0.324 | 0.052 |
| Docs para capturar 90% | **3,394 (4.0%)** | 1,908 | 65,191 (77%) |
| Explicabilidad (1–5) | **5** | 2 | 5 |
| Casos dados en top 500 (datos reales) | **100%** | 100% | 100% |

Con muestreo aleatorio habría que revisar el 90% del universo para encontrar el 90% de las anomalías.

**Decisiones de diseño (con experimento de ablación):** los pesos se ajustan con las semillas 0–4, pero **ninguno puede
bajar de 0.5**: si se permite 0, el ajuste "apaga" la regla del socio y otras 9 evidencias. Gana PR-AUC (0.546) pero
pierde casos conocidos y explicabilidad. Auditoría pidió que sus reglas siempre cuenten.

**Límites honestos**
- Casi no detecta un asiento típico capturado por un usuario de otra área (recall 0.05); el autoencoder sí (0.88). Por
  eso la app muestra la **segunda opinión** del autoencoder.
- "Manual en fin de semana" y "rezago extremo" ya existen 394 y 114 veces en el dato real sin etiqueta, así que la
  evaluación con inyecciones subestima a todos los métodos en esos tipos.
- Si el ajuste no ve "monto redondo", su recall cae de 1.00 a 0.20: ese peso viene de las inyecciones.
- **Datos sintéticos**: los casos conocidos probablemente los "sembró" el generador. El método prueba que detecta
  patrones plantados; con datos reales hay que recalibrar con el feedback de Auditoría.

**Prioridad:** alta = top 1% (850 documentos), media = 1–5% (3,396), baja = resto.

---

## 7. Modelo de datos (Kimball) y Supabase (Fase 5)

**Analogía:** una tabla de hechos es el ticket de compra (qué pasó y cuánto); las dimensiones son el contexto (cuándo,
dónde, quién, qué cuenta).

- **Proceso de negocio:** registro de partidas de diario. **Grano:** una partida.
- **Hecho:** `fact_registro_diario` (importe MXN, cargo, abono, unidades, rezago).
- **Dimensiones:** fecha (dos roles: contable y creación), cuenta, sociedad, usuario, tipo de documento, transacción SAP.
- Capas: `raw` (copia fiel) → `limpio` (tipado) → `dw` (estrella) y `public` (app). Diagrama en [MODELO_DIMENSIONAL.md](MODELO_DIMENSIONAL.md).
- Seguridad: RLS en todas las tablas; la llave anónima no ve nada; la app usa la service role solo en el servidor.

---

## 8. La app y el copiloto (Fases 6 y 7)

La app (Next.js) **no tiene lógica propia**: solo llama funciones SQL. Pantallas: resumen ejecutivo, explorador del
grafo, bandeja de excepciones (con exportación a Excel), detalle de documento (explicación en lenguaje claro, feedback,
cédula), constructor de reglas con vista previa en vivo, reglas sugeridas, riesgo por usuario y laboratorio de modelos.

El **copiloto** (Gemini) redacta la cédula de auditoría con formato fijo usando **solo** un JSON de hechos del documento;
después, un verificador revisa que **cada cifra** del texto exista en esos hechos y avisa si alguna no coincide.

---

## 9. Preguntas difíciles que pueden hacer (y cómo responder)

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué no un modelo supervisado? | No hay etiquetas reales de fraude. Construimos verdad de referencia (inyecciones + casos conocidos) y separamos ajuste de reporte. |
| ¿No es trampa evaluar con anomalías que ustedes inventaron? | Por eso: 15 semillas, ajuste ≠ reporte, *leave-one-type-out* y casos conocidos independientes. Y lo decimos como límite. |
| ¿Qué pasa si cambian las reglas el próximo año? | Son datos: se editan en la app (o en `lg_reglas` en Databricks) y se recalculan en < 1 s. |
| ¿Por qué no el autoencoder si encuentra más rápido el 90%? | No se puede explicar al auditor. Lo usamos como segunda opinión. |
| ¿El LLM puede inventar? | Solo recibe hechos y cada cifra se verifica. Si algo no cuadra, la cédula lo marca. |
| ¿Funciona con datos reales? | La estructura es la de SAP; hay que conectar la extracción real y recalibrar pesos con el feedback. |
| ¿Por qué FAR e inversiones en proceso no aparecen? | Los datos no tienen movimientos en esas cuentas (INC-10). Las reglas existen y se activan cuando lleguen los datos. |
