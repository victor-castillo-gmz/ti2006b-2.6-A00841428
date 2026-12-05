# Reto FEMSA - Auditoría Financiera (aportación individual)

Víctor Manuel Castillo Gómez, A00841428. Soporte analítico para la toma de decisiones, Gpo 303, Equipo 5. Tec de Monterrey.

Esta carpeta reúne mi parte del proyecto Argus Audit: la limpieza y transformación del Excel del socio, las pruebas de calidad y el modelo dimensional. El paquete pipeline incluye también los módulos del resto del equipo (grafo, score y reglas); mi parte son clean.py, quality.py, el notebook 01_exploracion y el modelo dimensional. La página web y el tablero de Power BI son del equipo.

> Confidencialidad: el Excel del socio y cualquier archivo con datos a nivel registro no se suben a Git (ver .gitignore).

## Estructura

| Carpeta | Contenido |
|---|---|
| notebooks/ | 01_exploracion.ipynb: ingesta, perfil, limpieza, pruebas y casos sospechosos |
| pipeline/ | Paquete Python: clean.py, quality.py y atributos derivados |
| sql/ | Capas raw, limpio, dimensional y motor de reglas (Supabase/Postgres) |
| databricks/ | Notebook autocontenido que reproduce el algoritmo |
| tests/ | Pruebas automáticas del pipeline |
| docs/ | Modelo dimensional, metodología, resultados y bitácora de inconsistencias |

## Cómo correrlo

1. Crear entorno: `py -3.11 -m venv .venv` y `.venv\Scripts\activate`
2. Instalar: `pip install -r requirements.txt`
3. Copiar el Excel del socio a `data/raw/AnalisisDeRegistros_Datos.xlsx` (no viene en el repo)
4. Pruebas: `pytest -q`
5. Abrir `notebooks/01_exploracion.ipynb` y ejecutar todo

## Documentos clave

- docs/generated/fase1_bitacora_inconsistencias.md: las 13 inconsistencias y sus reglas de tratamiento
- docs/generated/fase1_diccionario_atributos.md: atributos derivados con su fórmula
- docs/MODELO_DIMENSIONAL.md: modelo Kimball de las partidas de diario
- docs/RESULTADOS.md: resultados y límites de la evaluación

## Enlaces

- Página Argus Audit: https://femsa-web.vercel.app/
- Reporte final: Evidencia 2 (entregado en Canvas)

