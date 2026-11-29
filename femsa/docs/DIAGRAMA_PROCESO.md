# Diagrama del proceso: cómo y dónde se aplican las reglas

Lo que pidió el COE (Derek Pacheco): un diagrama que muestre cómo se aplican las reglas en cada punto del proceso.

## 1. Flujo de punta a punta

```mermaid
flowchart TD
    A[SAP S/4HANA<br/>registros de diario] -->|extracción del periodo| B[Excel / tablas raw<br/>200,000 partidas]
    B --> C{Pruebas de calidad<br/>cuadre, conversión,<br/>integridad referencial}
    C -->|falla| C1[Detener y documentar<br/>en la bitácora INC-xx]
    C -->|OK| D[Limpieza RN-01…RN-13<br/>tabla acondicionada<br/>84,893 documentos]
    D --> E[Motor de reglas variables<br/>tabla reglas en JSON]
    D --> F[Grafo contable<br/>comunidades, aristas raras,<br/>distancia a pares]
    E --> G[Score LedgerGraph<br/>bits de sorpresa por evidencia]
    F --> G
    G --> H[Bandeja de excepciones<br/>reglas violadas + prioridad alta<br/>por sociedad y país]
    H --> I[Auditor revisa el documento<br/>explicación + cédula del copiloto]
    I -->|esperada| J[Feedback: 3 iguales ⇒<br/>sugerencia de excepción]
    I -->|a investigar| K[Escalar a la sociedad / país<br/>y solicitar evidencia]
    J --> E
    F -->|aristas raras, patrones ≥97%| L[Reglas sugeridas<br/>con evidencia]
    L -->|Auditoría acepta| E
```

## 2. Dónde actúa cada regla en el flujo de la transacción

```mermaid
flowchart LR
    subgraph Ventas
        V1[Factura de venta<br/>Clientes ↔ Ventas + IVA] --> V2[Cobro<br/>Bancos ↔ Clientes]
    end
    subgraph Compras
        C1[Orden de compra Ariba] --> C2[FAR<br/>facturas pendientes] --> C3[Cuenta por pagar] --> C4[Pago<br/>Bancos ↔ Proveedores]
    end
    subgraph Activo fijo
        F1[Inversión en proceso] --> F2[Capitalización<br/>Activo fijo] --> F3[Depreciación]
    end
    subgraph Cierre
        P1[Provisiones] --> P2[Cancelación de provisiones]
    end
    R1((R1 Efectivo vs Ingresos)) -.-> V2
    R8((R8 Venta sin cliente)) -.-> V1
    R4((R4 Pasivos/Provisiones vs Ingresos)) -.-> P2
    R2((R2 Efectivo vs Gastos)) -.-> C4
    R7((R7 CxP sin FAR)) -.-> C3
    R6((R6 Activo sin inversión)) -.-> F2
    R3((R3 Activos vs Gastos)) -.-> F3
    R5((R5 Activos vs Provisiones)) -.-> P1
    R9((R9 Provisión nómina sin gasto)) -.-> P1
```

| Punto del proceso | Regla | Qué detecta | Excepción configurable (flujo normal) |
|---|---|---|---|
| Cobro | R1 Efectivo vs Ingresos | Dinero que entra directo a ingresos sin pasar por el cliente | Intereses registrados por la interfaz bancaria |
| Facturación | R8 Venta sin cliente | Ingreso por venta sin la cuenta del cliente | — |
| Pago | R2 Efectivo vs Gastos | Gasto pagado directo de caja/banco | Comisiones bancarias de la interfaz |
| Cuenta por pagar | R7 CxP sin FAR (inactiva) | Factura que no pasó por FAR | Pendiente de datos de FAR |
| Capitalización | R6 Activo sin inversión (inactiva) | Activo que no vino de un proyecto | Pendiente de datos de inversiones |
| Depreciación / inventario | R3 Activos vs Gastos | Bajas de activo o inventario contra gasto | Depreciación automática; inventario físico (MI07) |
| Cierre / provisiones | R4, R5, R9 | Provisiones contra ingresos o activos | IVA trasladado excluido de R4 |

## 3. Dónde vive cada pieza

| Pieza | Python (notebooks) | Supabase (SQL) | Databricks | App |
|---|---|---|---|---|
| Limpieza | `pipeline/clean.py` | `limpio.refrescar()` | celda 2 | — |
| Reglas | `pipeline/rules_engine.py` | `public.evaluar_definicion()` | celda 5, tabla `lg_reglas` | Constructor de reglas |
| Grafo | `pipeline/graph.py` | `app_grafo()` | celda 6 | Explorador del grafo |
| Score | `pipeline/models.py` | `scores_documento` | celda 7 | Bandeja y detalle |
| Exportación | notebooks | `app_bandeja()` | celda 8 (CSV) | Botón Excel/CSV |
