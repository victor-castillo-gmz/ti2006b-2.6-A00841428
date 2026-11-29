# LedgerGraph en Databricks

El notebook [`databricks/ledgergraph_pipeline.py`](../databricks/ledgergraph_pipeline.py) (formato fuente de Databricks)
y su versión [`.ipynb`](../databricks/ledgergraph_pipeline.ipynb) corren **todo el flujo** sin depender de nada externo:
ingesta → limpieza → atributos → pruebas de calidad → reglas variables → grafo → score LedgerGraph → tablas Delta y CSV.

- No importa el paquete `pipeline/` ni se conecta a Supabase (Databricks Free Edition restringe internet).
- Usa solo librerías del runtime: pandas, numpy, openpyxl y (si está) networkx.
- **Validado**: corrido localmente da exactamente los mismos resultados que el pipeline del repositorio y la app
  (84,893 scores idénticos, mismas prioridades, R1=116, R2=156, R3=135, R4=58, R5=54, R8=88, R9=10, 856 documentos en la bandeja).

## 1. Importar y correr en Databricks Free Edition (paso a paso)

1. **Crear cuenta** en Databricks Free Edition y entrar al workspace.
2. **Crear el esquema y el Volume** (Catalog → `workspace` → *Create schema* `ledgergraph`; dentro, *Create volume* `insumos`).
   O desde un notebook SQL:
   ```sql
   CREATE SCHEMA IF NOT EXISTS workspace.ledgergraph;
   CREATE VOLUME IF NOT EXISTS workspace.ledgergraph.insumos;
   ```
3. **Subir el Excel** del socio al Volume: Catalog → `workspace.ledgergraph.insumos` → *Upload to this volume* →
   `AnalisisDeRegistros_Datos.xlsx`. Queda en `/Volumes/workspace/ledgergraph/insumos/AnalisisDeRegistros_Datos.xlsx`.
4. **Importar el notebook**: Workspace → tu carpeta → *Import* → archivo `ledgergraph_pipeline.ipynb` (o el `.py`).
5. **Conectar a cómputo serverless** (botón *Connect* arriba a la derecha).
6. Revisar los **widgets** de arriba: catálogo `workspace`, esquema `ledgergraph`, ruta del Excel y carpeta de salida
   (`/Volumes/workspace/ledgergraph/insumos/salidas`). Fuente = `excel`.
7. **Run all**. Tarda ~1–2 minutos.
8. Resultados:
   - Tablas Delta en `workspace.ledgergraph`: `lg_lineas`, `lg_documentos`, `lg_excepciones`, `lg_scores`,
     `lg_grafo_aristas`, `lg_calidad` y `lg_reglas`.
   - CSV en `/Volumes/workspace/ledgergraph/insumos/salidas/`: `excepciones_activas.csv` (bandeja para Excel/Power BI),
     `documentos_scores.csv`, `resumen_por_sociedad.csv`. Se descargan desde el explorador del Volume.

> Si `openpyxl` no estuviera en el runtime: sube cada hoja como tabla (*Create table* desde el archivo) con los nombres
> `registros`, `cat_cuentas`, `cat_tiposdoc`, `cat_sociedades`, `cat_usuarios` y cambia el widget *fuente* a `tablas`.

## 2. Cambiar las reglas sin tocar código

La primera corrida crea la tabla `workspace.ledgergraph.lg_reglas` con las 9 reglas del socio. Para cambiar una regla:

```sql
-- Desactivar una regla
UPDATE workspace.ledgergraph.lg_reglas SET activa = false WHERE id = 'R9';

-- Quitar la excepción del IVA en R4 (para ver el falso positivo original)
UPDATE workspace.ledgergraph.lg_reglas
SET definicion = '{"lado_a": {"grupo": ["PASIVOS","PROVISIONES"]}, "lado_b": {"grupo": ["INGRESOS"]}, "filtros": {}, "excepciones": []}'
WHERE id = 'R4';

-- Agregar una regla nueva
INSERT INTO workspace.ledgergraph.lg_reglas VALUES
('A001', 'Inventarios vs Provisiones', 'Ajustes de inventario contra provisiones', 'no_deben_coexistir', 'media', true,
 '{"lado_a": {"grupo": ["INVENTARIOS"]}, "lado_b": {"grupo": ["PROVISIONES"]}, "filtros": {}, "excepciones": []}');
```
Y volver a correr el notebook. El formato de `definicion` es el mismo que usa la app y el motor SQL de Supabase.

## 3. Cómo se conectaría en producción

```mermaid
flowchart LR
    SAP[SAP S/4HANA<br/>BKPF / BSEG / ACDOCA] -->|extracción diaria o mensual<br/>SAP Datasphere / conector| BRONZE[(Bronze<br/>tablas raw)]
    BRONZE -->|Job programado<br/>este notebook| SILVER[(Silver<br/>lg_lineas, lg_documentos)]
    SILVER --> GOLD[(Gold<br/>lg_excepciones, lg_scores)]
    REGLAS[(lg_reglas<br/>editada por Auditoría)] --> GOLD
    GOLD --> PBI[Power BI<br/>conector Databricks]
    GOLD --> APP[App LedgerGraph / Supabase]
```

1. **Ingesta**: un conector a SAP (p. ej. SAP Datasphere o una extracción de las tablas de diario `ACDOCA`/`BKPF`/`BSEG`)
   deja las partidas en tablas *bronze* del catálogo. El widget *fuente* = `tablas` ya lee desde tablas.
2. **Job programado** (Workflows → *Create job*): tarea = este notebook, cómputo serverless, programación mensual
   (al cierre) o diaria, con alertas por correo si falla. Los widgets se pasan como parámetros del job.
3. **Medallion**: limpieza → *silver*; excepciones y scores → *gold*. Las tablas Delta guardan historial (time travel),
   útil como evidencia de auditoría: qué reglas existían y qué marcaron en cada corrida.
4. **Consumo**: Power BI con el conector nativo de Databricks sobre las tablas *gold*; la app puede seguir leyendo de
   Supabase o apuntar a un SQL Warehouse de Databricks.
5. **Gobierno**: permisos de Unity Catalog (solo Auditoría edita `lg_reglas`), y el notebook versionado en el repositorio.

## 4. Regenerar el `.ipynb`

El `.py` es la fuente. Después de editarlo:
```bash
python databricks/convertir_a_ipynb.py
```
