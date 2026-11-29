# Resultados de LedgerGraph

Cifras trazables a `docs/generated/fase1_metricas.json`, `fase2_metricas.json` y `fase3_metricas.json`.
Datos sintéticos con formato SAP; ver límites al final.

## Hallazgo 1 · Los datos son confiables y el universo cabe completo
84,893 documentos (200,000 partidas, $5,087.5 M MXN) de 4 sociedades en 3 países. Las **36 pruebas de calidad pasan**:
0 documentos descuadrados, conversión de moneda exacta al medio centavo, 0 registros huérfanos. Revisar el 100% es viable.

![Volumen mensual por país](img/f1_volumen_mensual_pais.png)

## Hallazgo 2 · Las reglas literales del socio generan ruido masivo; con excepciones configurables se vuelven útiles
La regla R4 (Pasivos vs Ingresos) marca **17,917 documentos (21% del universo)** porque el IVA trasladado está clasificado
como pasivo: cada factura de venta "viola" la regla. Configurado como excepción, quedan **58**. Lo mismo con intereses y
comisiones de la interfaz bancaria (R1, R2) y la depreciación automática (R3).

![Reglas literal vs ajustada](img/f1_reglas_literal_vs_ajustada.png)

| Regla | Literal | Con excepciones | Explicados |
|---|---|---|---|
| R1 Efectivo vs Ingresos | 547 | 116 | 431 |
| R2 Efectivo vs Gastos | 3,194 | 156 | 3,038 |
| R3 Activos vs Gastos | 596 | 135 | 317 |
| R4 Pasivos/Provisiones vs Ingresos | 17,917 | 58 | — (excluido en el lado A) |
| R5 Activos vs Provisiones | 54 | 54 | 0 |

**Por qué importa:** demuestra con números por qué el socio necesita reglas *variables*.

## Hallazgo 3 · El grafo descubre solo los ciclos contables
161 combinaciones de cuenta+S/H cubren todo el universo; 66 aparecen 10 veces o menos (246 documentos, $27.8 M). El
algoritmo de comunidades encontró **7 ciclos** (ventas y cobranza, compras y pagos, inventarios y costo, provisiones,
tesorería, depreciación, incobrables) sin saber contabilidad. El 9% de los documentos cruza ciclos; entre los casos
sospechosos, el 52%.

![Grafo de cuentas](img/f2_grafo_cuentas_comunidades.png)

![Cola larga de combinaciones](img/f1_cola_larga_combinaciones.png)

## Hallazgo 4 · Diez usuarios concentran los patrones sospechosos
| Usuario | Patrón | Documentos |
|---|---|---|
| FTREJO | Dado de baja el 15-may-2026; siguió registrando efectivo contra ingresos | 26 |
| SAP_SOPORTE | Usuario genérico registrando efectivo contra ingresos | 15 |
| RMORALESC | Tesorería: efectivo directo a gasto, montos redondos o **justo debajo de $50,000** (posible fraccionamiento) | 52 |
| CAGUILAR | Activos contra provisiones (R5) y provisión de nómina sin gasto (R9) | 20 |
| GSALINAS | Cancelación de provisiones contra ingresos (R4) | 21 |
| JQUINTERO, EVEGA, KREYES, SGOMEZ, ARUIZ | Bajas manuales de inventario contra gasto (R3) | 85 |

![Distancia a pares](img/f2_distancia_pares.png)

Otras señales: 394 capturas manuales en fin de semana, 114 documentos creados más de 30 días después de su fecha
contable, 204 creados después del corte (10 con fecha de creación futura).

## Hallazgo 5 · LedgerGraph encuentra 7 veces más que las reglas con una fracción del esfuerzo
| | LedgerGraph | Reglas del socio | Muestreo aleatorio |
|---|---|---|---|
| PR-AUC | 0.364 ± 0.042 | 0.052 | — |
| Documentos a revisar para encontrar 90% | 3,394 (4.0%) | 65,191 (76.9%) | ~76,400 (90%) |
| Casos conocidos dados en top 500 | 100% | 100% | — |
| Los 219 documentos conocidos en top 1,000 | 100% | 99.5% | — |

![Curva de esfuerzo](img/f3_curva_esfuerzo.png)

![Recall por tipo](img/f3_heatmap_metodo_tipo.png)

Los 10 documentos con mayor score del universo real son todos casos conocidos (RMORALESC y FTREJO).

## Recomendaciones
1. **Adoptar reglas variables con excepciones** documentadas (IVA, interfaces, depreciación) y revisarlas cada periodo.
2. **Revisar primero la prioridad alta** (850 documentos = 1%) y usar la segunda opinión del autoencoder para el punto
   ciego "usuario fuera de su área".
3. **Control de accesos**: revocar usuarios dados de baja y prohibir usuarios genéricos para capturas manuales.
4. **Umbrales de autorización**: investigar montos justo debajo de $50,000 en tesorería.
5. **Pedir al socio** balanzas (para conciliar integridad) y movimientos de FAR e inversiones en proceso (activar R6 y R7).
6. **Recalibrar** los pesos del score con el feedback de Auditoría cuando se use con datos reales.

## Límites
- Datos sintéticos: los casos conocidos probablemente fueron sembrados por el generador.
- La verdad de referencia se construyó (inyecciones); por eso se separó ajuste de reporte y se probó generalización.
- Sin balanzas contables no se pudo conciliar la integridad del universo.
- Sin movimientos de FAR ni de inversiones en proceso, las reglas R6 y R7 no se pudieron probar.
- El copiloto está construido pero se debe probar con la llave de Gemini.
