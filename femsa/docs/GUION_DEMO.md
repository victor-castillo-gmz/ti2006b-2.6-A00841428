# Guion de la demo (8–10 minutos)

**Preparación:** app abierta en el Resumen, sin filtros, auditor "Auditor(a) demo". Pestañas listas: Grafo, documento
`1505-2026-110005068` (FTREJO), Constructor de reglas con R4, Laboratorio.

| Min | Pantalla | Qué decir | Momento "wow" |
|---|---|---|---|
| 0:00 | (sin pantalla) | "Hoy Auditoría revisa con muestras porque son demasiados asientos. Nosotros revisamos **el 100%**: 84,893 documentos de 4 sociedades, y le decimos al auditor cuáles mirar primero y por qué." | — |
| 0:45 | Resumen ejecutivo | KPIs: 100% de cobertura, 856 documentos en excepción (1% del universo), $136.7 M en riesgo, 850 de prioridad alta. Desglose por sociedad y país "para saber con quién escalar". | La cobertura pasa de muestra a 100%. |
| 2:00 | Constructor de reglas → R4 | "Sus reglas son datos, no código. Miren la R4 con el IVA excluido: 58 casos. Si quito la exclusión…" (quitar el chip *sin IVA trasladado*) | **La vista previa salta a 17,917 documentos ($1.2 mil M) sin guardar nada**: por eso las reglas deben ser variables. |
| 3:15 | Explorador del grafo | "Convertimos el libro mayor en una red de cuentas. El algoritmo, sin saber contabilidad, encontró solo los ciclos: ventas, compras, inventarios, provisiones…" Activar *Solo aristas raras*. Clic en una arista roja → documentos. | El grafo descubre los ciclos contables y las relaciones raras. |
| 4:30 | Bandeja → documento de FTREJO | "Cada documento trae su explicación con números": combinación que aparece 13 veces en 84,893; el usuario estaba **dado de baja** desde mayo; captura manual en fin de semana; 67 días de rezago. Subgrafo y reglas violadas (R1, R8). | Explicación en lenguaje claro que el auditor puede repetir. |
| 5:45 | Mismo documento | Registrar veredicto "a investigar" con comentario. "Queda quién, cuándo y por qué. Si marcan 3 iguales como esperados, el sistema propone una excepción: aprende del feedback." (Opcional: generar la cédula con el copiloto.) | El sistema aprende del auditor. |
| 6:45 | Reglas sugeridas | Tarjeta "Cuando aparece Ventas nacionales, casi siempre aparece IVA trasladado (99.4%); 88 lo rompen". Aceptar → se vuelve regla. | El sistema propone reglas nuevas con evidencia. |
| 7:30 | Laboratorio de modelos | "Probamos 13 métodos con anomalías escondidas en 15 copias del universo. LedgerGraph: PR-AUC 0.36 vs 0.05 de las reglas; encuentra el 90% revisando 4% del universo, y es explicable." Mencionar el límite (usuario fuera de su área → segunda opinión). | "Probamos varios y este es el mejor, con números." |
| 8:30 | Cierre | Entregables: notebook de Databricks (mismos resultados), modelo en Supabase, Power BI, exportación a Excel. Próximos pasos: datos reales, balanzas, FAR. | — |

**Frases clave**
- "Una excepción no es un error: es un caso que Auditoría debe indagar."
- "Las reglas son de Auditoría: se cambian sin programar y se recalculan en menos de un segundo."
- "Preferimos un método un poco menos preciso pero que el auditor pueda explicar."

**Si algo falla:** usar las capturas de `docs/img/` y los números de `docs/RESULTADOS.md`.
