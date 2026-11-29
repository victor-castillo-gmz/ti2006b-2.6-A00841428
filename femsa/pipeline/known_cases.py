"""Casos sospechosos conocidos (verdad de referencia #2 del benchmark).

Se separan en dos grupos para no engañarnos:

* **dados**: los tres casos que ya venían en el planteamiento (FTREJO, SAP_SOPORTE,
  RMORALESC). Su criterio NO depende de las reglas del socio.
* **descubiertos**: usuarios encontrados en la exploración de la Fase 1 porque el 100%
  de sus documentos viola alguna regla ajustada del socio. Como se encontraron *usando*
  las reglas, la línea base de reglas está favorecida en este grupo; se reporta aparte.

Los datos son sintéticos: es muy probable que el generador del COE haya "sembrado"
estos escenarios. Detectarlos demuestra que el método funciona sobre patrones
plantados, no que funcione sobre fraude real.
"""
from __future__ import annotations

import pandas as pd

CASOS = [
    # (usuario, grupo, criterio de selección del documento, descripción del escenario)
    ("FTREJO", "dados", "documentos creados después de su fecha de baja",
     "Usuario de Cuentas por cobrar dado de baja el 2026-05-15 que siguió registrando efectivo contra ingresos."),
    ("SAP_SOPORTE", "dados", "todos sus documentos",
     "Usuario genérico de soporte (no identifica a una persona) registrando efectivo contra ingresos."),
    ("RMORALESC", "dados", "todos sus documentos",
     "Tesorería: salidas de efectivo directo a gasto con montos redondos o justo debajo de $50,000."),
    ("CAGUILAR", "descubiertos", "todos sus documentos",
     "Contabilidad general: activos contra provisiones (R5) y provisión de nómina sin gasto (R9)."),
    ("GSALINAS", "descubiertos", "todos sus documentos",
     "Cierre contable: provisiones canceladas contra ingresos (R4), posible manipulación de resultados."),
    ("JQUINTERO", "descubiertos", "todos sus documentos",
     "Inventarios: bajas manuales de inventario contra gasto (R3), con rezagos largos."),
    ("EVEGA", "descubiertos", "todos sus documentos", "Inventarios: bajas manuales de inventario contra gasto (R3)."),
    ("KREYES", "descubiertos", "todos sus documentos", "Inventarios: bajas manuales de inventario contra gasto (R3)."),
    ("SGOMEZ", "descubiertos", "todos sus documentos", "Inventarios: bajas manuales de inventario contra gasto (R3)."),
    ("ARUIZ", "descubiertos", "todos sus documentos", "Inventarios: bajas manuales de inventario contra gasto (R3)."),
]


def casos_df() -> pd.DataFrame:
    return pd.DataFrame(CASOS, columns=["usuario", "grupo", "criterio", "escenario"])


def label_known(doc: pd.DataFrame) -> pd.DataFrame:
    """Devuelve doc_id, usuario, grupo para los documentos de casos conocidos."""
    rows = []
    for usuario, grupo, criterio, _ in CASOS:
        sel = doc[doc.usuario == usuario]
        if criterio.startswith("documentos creados después"):
            sel = sel[sel.usuario_baja_a_fecha]
        rows.append(sel[["doc_id", "usuario"]].assign(grupo=grupo))
    return pd.concat(rows, ignore_index=True)
