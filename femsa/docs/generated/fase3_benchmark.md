# Fase 3 · Benchmark de algoritmos (agregados)

> Archivo generado automáticamente por el pipeline (2026-11-26 13:44). No editar a mano.

## Decisión

Método elegido: **LedgerGraph (pesos ajustados)** (criterio: mayor PR-AUC con explicabilidad ≥ 4).

## Tabla de clasificación (media ± d.e., semillas de reporte)

| metodo | P@50 | P@100 | P@500 | R@50 | R@100 | R@500 | PR-AUC | ROC-AUC | segundos | explicabilidad | docs_para_90% |
|---|---|---|---|---|---|---|---|---|---|---|---|
| LedgerGraph (pesos ajustados) | 0.712 ± 0.077 | 0.530 ± 0.025 | 0.244 ± 0.021 | 0.170 ± 0.018 | 0.252 ± 0.012 | 0.580 ± 0.050 | 0.364 ± 0.042 | 0.985 ± 0.001 | 0.059 ± 0.003 | 5 | 3,394 |
| Autoencoder (MLP) | 0.524 ± 0.101 | 0.463 ± 0.072 | 0.254 ± 0.040 | 0.125 ± 0.024 | 0.220 ± 0.034 | 0.605 ± 0.094 | 0.324 ± 0.050 | 0.992 ± 0.002 | 4.805 ± 0.488 | 2 | 1,908 |
| Sorpresa en el grafo | 0.768 ± 0.029 | 0.538 ± 0.019 | 0.142 ± 0.005 | 0.183 ± 0.007 | 0.256 ± 0.009 | 0.338 ± 0.011 | 0.250 ± 0.010 | 0.939 ± 0.021 | 0.000 ± 0.000 | 5 | 8,486 |
| Cruce de comunidades | 0.840 ± 0.068 | 0.488 ± 0.041 | 0.117 ± 0.007 | 0.200 ± 0.016 | 0.232 ± 0.020 | 0.278 ± 0.018 | 0.231 ± 0.021 | 0.894 ± 0.019 | 0.001 ± 0.000 | 4 | 21,414 |
| ECOD | 0.516 ± 0.047 | 0.397 ± 0.029 | 0.190 ± 0.010 | 0.123 ± 0.011 | 0.189 ± 0.014 | 0.452 ± 0.023 | 0.223 ± 0.013 | 0.960 ± 0.017 | 0.307 ± 0.012 | 3 | 10,667 |
| Ensamble (promedio de rangos) | 0.380 ± 0.088 | 0.358 ± 0.058 | 0.178 ± 0.010 | 0.090 ± 0.021 | 0.170 ± 0.028 | 0.424 ± 0.023 | 0.197 ± 0.025 | 0.978 ± 0.009 | 5.131 ± 0.491 | 3 | 5,206 |
| LedgerGraph (pesos iguales) | 0.086 ± 0.044 | 0.137 ± 0.029 | 0.196 ± 0.009 | 0.020 ± 0.011 | 0.065 ± 0.014 | 0.466 ± 0.021 | 0.152 ± 0.013 | 0.985 ± 0.006 | 0.058 ± 0.003 | 5 | 2,767 |
| Isolation Forest | 0.148 ± 0.054 | 0.218 ± 0.032 | 0.169 ± 0.007 | 0.035 ± 0.013 | 0.104 ± 0.015 | 0.402 ± 0.018 | 0.146 ± 0.012 | 0.980 ± 0.004 | 1.164 ± 0.025 | 2 | 5,975 |
| HBOS | 0.124 ± 0.048 | 0.171 ± 0.038 | 0.163 ± 0.007 | 0.030 ± 0.011 | 0.081 ± 0.018 | 0.387 ± 0.017 | 0.117 ± 0.011 | 0.963 ± 0.010 | 0.069 ± 0.006 | 3 | 15,737 |
| Local Outlier Factor | 0.374 ± 0.025 | 0.345 ± 0.037 | 0.097 ± 0.012 | 0.089 ± 0.006 | 0.164 ± 0.017 | 0.231 ± 0.030 | 0.080 ± 0.016 | 0.772 ± 0.018 | 4.475 ± 0.061 | 2 | 57,643 |
| Reglas del socio (con excepciones) | 0.192 ± 0.065 | 0.134 ± 0.031 | 0.096 ± 0.005 | 0.046 ± 0.016 | 0.064 ± 0.015 | 0.228 ± 0.012 | 0.052 ± 0.014 | 0.721 ± 0.026 | 0.807 ± 0.024 | 5 | 65,191 |
| Node2Vec + Isolation Forest | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.029 ± 0.014 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.070 ± 0.033 | 0.024 ± 0.005 | 0.928 ± 0.021 | 2.172 ± 0.069 | 1 | 10,330 |
| Reglas del socio (literales) | 0.058 ± 0.026 | 0.043 ± 0.018 | 0.016 ± 0.006 | 0.014 ± 0.006 | 0.020 ± 0.009 | 0.037 ± 0.015 | 0.008 ± 0.004 | 0.559 ± 0.021 | 0.674 ± 0.007 | 5 | 70,047 |

## Recall@500 por tipo de anomalía

| metodo | combinacion_prohibida | usuario_fuera_de_area | manual_fin_de_semana | usuario_baja | monto_redondo_atipico | rezago_extremo | combinacion_nunca_vista |
|---|---|---|---|---|---|---|---|
| LedgerGraph (pesos ajustados) | 0.9930 | 0.0470 | 0.1030 | 0.6270 | 1.00 | 0.2930 | 1.00 |
| Autoencoder (MLP) | 0.4700 | 0.8830 | 0.5430 | 0.4530 | 0.8500 | 0.4970 | 0.5370 |
| Sorpresa en el grafo | 0.9700 | 0.2030 | 0.0500 | 0.0230 | 0.0670 | 0.0500 | 1.00 |
| Cruce de comunidades | 0.8400 | 0.0030 | 0.0600 | 0.0430 | 0.0570 | 0.0670 | 0.8770 |
| ECOD | 0.9830 | 0.0900 | 0.0770 | 0.1200 | 0.5930 | 0.3000 | 1.00 |
| Ensamble (promedio de rangos) | 0.9700 | 0.2430 | 0.1630 | 0.1270 | 0.2830 | 0.1830 | 1.00 |
| LedgerGraph (pesos iguales) | 0.9970 | 0.1470 | 0.0730 | 0.1600 | 0.4630 | 0.4300 | 0.9930 |
| Isolation Forest | 0.9630 | 0.0430 | 0.1070 | 0.1770 | 0.1370 | 0.4000 | 0.9870 |
| HBOS | 0.8100 | 0.0400 | 0.1970 | 0.1700 | 0.3030 | 0.3270 | 0.8630 |
| Local Outlier Factor | 0.0400 | 0.8600 | 0.0970 | 0.2530 | 0.0300 | 0.3170 | 0.0230 |
| Reglas del socio (con excepciones) | 1.00 | 0.0070 | 0.0700 | 0.0230 | 0.4000 | 0.0770 | 0.0200 |
| Node2Vec + Isolation Forest | 0.0730 | 0.0530 | 0.0570 | 0.1030 | 0.0730 | 0.0530 | 0.0730 |
| Reglas del socio (literales) | 0.1970 | 0.00 | 0.00 | 0.0070 | 0.0430 | 0.0130 | 0.00 |

## Leave-one-type-out (LedgerGraph)

| tipo | pesos_con_todos | pesos_iguales | pesos_sin_este_tipo | perdida_por_no_verlo |
|---|---|---|---|---|
| combinacion_prohibida | 0.9930 | 0.9970 | 0.9930 | 0.00 |
| usuario_fuera_de_area | 0.0470 | 0.1470 | 0.0530 | -0.0060 |
| manual_fin_de_semana | 0.1030 | 0.0730 | 0.1030 | 0.00 |
| usuario_baja | 0.6270 | 0.1600 | 0.6270 | 0.00 |
| monto_redondo_atipico | 1.00 | 0.4630 | 0.2000 | 0.8000 |
| rezago_extremo | 0.2930 | 0.4300 | 0.2970 | -0.0040 |
| combinacion_nunca_vista | 1.00 | 0.9930 | 0.9830 | 0.0170 |

## Casos conocidos (universo original)

| metodo | R@100 dados | R@100 descubiertos | R@100 todos | R@1000 dados | R@1000 descubiertos | R@1000 todos | R@500 dados | R@500 descubiertos | R@500 todos |
|---|---|---|---|---|---|---|---|---|---|
| LedgerGraph (pesos ajustados) | 0.5910 | 0.1110 | 0.3150 | 1.00 | 1.00 | 1.00 | 1.00 | 0.6750 | 0.8130 |
| Autoencoder (MLP) | 0.7420 | 0.2060 | 0.4340 | 1.00 | 0.6350 | 0.7900 | 1.00 | 0.4680 | 0.6940 |
| Sorpresa en el grafo | 0.00 | 0.1270 | 0.0730 | 1.00 | 0.4520 | 0.6850 | 0.8170 | 0.4290 | 0.5940 |
| Cruce de comunidades | 0.1400 | 0.1510 | 0.1460 | 0.6340 | 0.4370 | 0.5210 | 0.6340 | 0.4370 | 0.5210 |
| ECOD | 0.2900 | 0.1030 | 0.1830 | 1.00 | 0.8100 | 0.8900 | 0.9780 | 0.4920 | 0.6990 |
| Ensamble (promedio de rangos) | 0.3010 | 0.1830 | 0.2330 | 1.00 | 0.7700 | 0.8680 | 1.00 | 0.4920 | 0.7080 |
| LedgerGraph (pesos iguales) | 0.3010 | 0.0790 | 0.1740 | 1.00 | 1.00 | 1.00 | 0.9890 | 0.6750 | 0.8080 |
| Isolation Forest | 0.3120 | 0.0560 | 0.1640 | 0.9890 | 0.8650 | 0.9180 | 0.9250 | 0.5160 | 0.6890 |
| HBOS | 0.3660 | 0.1110 | 0.2190 | 0.9570 | 0.5950 | 0.7490 | 0.8390 | 0.3570 | 0.5620 |
| Local Outlier Factor | 0.1610 | 0.0950 | 0.1230 | 0.1720 | 0.2620 | 0.2240 | 0.1720 | 0.1900 | 0.1830 |
| Reglas del socio (con excepciones) | 0.0970 | 0.3020 | 0.2150 | 1.00 | 0.9920 | 0.9950 | 1.00 | 0.9290 | 0.9590 |
| Node2Vec + Isolation Forest | 0.00 | 0.00 | 0.00 | 0.00 | 0.1030 | 0.0590 | 0.00 | 0.00 | 0.00 |
| Reglas del socio (literales) | 0.0110 | 0.0320 | 0.0230 | 0.0750 | 0.2460 | 0.1740 | 0.0320 | 0.1510 | 0.1000 |

## Sensibilidad del umbral (mediana entre semillas)

| metodo | docs_para_50 | docs_para_80 | docs_para_90 | docs_para_95 | pct_universo_para_90 |
|---|---|---|---|---|---|
| Autoencoder (MLP) | 327 | 924 | 1,908 | 2,680 | 2.25 |
| Ensamble (promedio de rangos) | 694 | 1,863 | 5,206 | 9,299 | 6.14 |
| Isolation Forest | 704 | 1,927 | 5,975 | 8,474 | 7.05 |
| LedgerGraph (pesos ajustados) | 331 | 1,922 | 3,394 | 7,447 | 4.01 |
| Reglas del socio (con excepciones) | 11,049 | 52,852 | 65,191 | 70,882 | 76.93 |
| Reglas del socio (literales) | 29,911 | 60,558 | 70,047 | 74,683 | 82.66 |

## Configuraciones del ajuste (semillas 0–4)

| metodo | params | mean | std |
|---|---|---|---|
| autoencoder | {"hidden": [32, 8, 32]} | 0.3179 | 0.0306 |
| autoencoder | {"hidden": [16, 6, 16]} | 0.2506 | 0.0628 |
| cruce_comunidades | {} | 0.2169 | 0.0158 |
| ecod | {} | 0.2299 | 0.0273 |
| hbos | {"n_bins": 10} | 0.1109 | 0.0131 |
| hbos | {"n_bins": 30} | 0.0900 | 0.0107 |
| isolation_forest | {"n_estimators": 300, "max_features": 1.0} | 0.1401 | 0.0174 |
| isolation_forest | {"n_estimators": 300, "max_features": 0.5} | 0.1333 | 0.0139 |
| ledgergraph | {} | 0.1476 | 0.0130 |
| lof | {"n_neighbors": 20} | 0.0789 | 0.0146 |
| lof | {"n_neighbors": 50} | 0.0582 | 0.0074 |
| node2vec_if | {"p": 1.0, "q": 1.0} | 0.0242 | 0.0049 |
| node2vec_if | {"p": 1.0, "q": 0.5} | 0.0241 | 0.0029 |
| reglas_ajustadas | {} | 0.0519 | 0.0098 |
| reglas_literal | {} | 0.0066 | 0.0022 |
| sorpresa_grafo | {} | 0.2408 | 0.0103 |

## Pesos de LedgerGraph ajustados

| componente | peso |
|---|---|
| regla_socio | 0.5000 |
| rareza_combo | 3.00 |
| rareza_combo_usuario | 0.5000 |
| rareza_cuenta_usuario | 0.5000 |
| rareza_flujo | 0.5000 |
| n_comunidades | 0.5000 |
| distancia_pares | 1.00 |
| z_monto_combo | 1.00 |
| rezago_log | 0.5000 |
| manual_fin_semana | 0.5000 |
| usuario_baja_a_fecha | 3.00 |
| usuario_generico | 1.00 |
| creado_post_corte | 0.5000 |
| importe_redondo | 3.00 |
| justo_bajo_umbral | 0.5000 |

## Ablación del diseño de LedgerGraph

| variante | PR-AUC_reporte | PR-AUC_sd | casos_dados_R@500 | casos_descubiertos_R@500 | componentes_apagados |
|---|---|---|---|---|---|
| A. pesos iguales | 0.1520 | 0.0130 | 0.9890 | 0.6750 | 0 |
| B. ajustados, piso 0.5 (final) | 0.3640 | 0.0420 | 1.00 | 0.6750 | 0 |
| C. ajustados, se permite 0 | 0.5460 | 0.0250 | 1.00 | 0.6430 | 10 |
| D. iguales, solo evidencia en el 5% extremo | 0.1360 | 0.0110 | 0.9140 | 0.6590 | 0 |

## Explicabilidad (1–5)

| metodo | explicabilidad | justificacion |
|---|---|---|
| Reglas del socio (literales) | 5 | Regla violada en lenguaje de negocio; trivial de explicar. |
| Reglas del socio (con excepciones) | 5 | Igual que la literal, más la excepción que aplicó. |
| Sorpresa en el grafo | 5 | 'Esta combinación aparece N veces; este usuario nunca la había usado'. |
| Cruce de comunidades | 4 | 'El asiento mezcla el ciclo de ventas con el de provisiones'. |
| LedgerGraph (pesos iguales) | 5 | Desglose en bits por evidencia (regla, rareza, usuario, monto, fechas). |
| HBOS | 3 | Contribución por variable vía histogramas; requiere traducción. |
| ECOD | 3 | Probabilidad de cola por variable; requiere traducción. |
| Isolation Forest | 2 | Caja gris: se explica con SHAP aproximado, no de forma nativa. |
| Local Outlier Factor | 2 | 'Está lejos de sus vecinos' en un espacio de 21 dimensiones: difícil de narrar. |
| Autoencoder (MLP) | 2 | Error de reconstrucción por variable; poco intuitivo. |
| Node2Vec + Isolation Forest | 1 | Embeddings latentes: caja negra para el auditor. |
| Ensamble (promedio de rangos) | 3 | Hereda la explicación de sus miembros; depende de cuáles sean. |
