"""Configuración central de LedgerGraph.

Todos los parámetros de negocio (fecha de corte, umbrales, semillas) viven aquí
para que los notebooks, las pruebas y el notebook de Databricks usen los mismos
valores. Cambiar un parámetro aquí cambia el resultado de todo el pipeline; los
mismos parámetros se replican en la tabla `limpio.parametros` de Supabase.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("LEDGERGRAPH_DATA_DIR", REPO_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUTS_DIR = REPO_ROOT / "outputs"          # salidas con datos a nivel registro (no se versionan)
DOCS_DIR = REPO_ROOT / "docs"
DOCS_GENERATED = DOCS_DIR / "generated"      # tablas agregadas generadas por código (sí se versionan)
DOCS_IMG = DOCS_DIR / "img"

EXCEL_PATH = Path(os.environ.get("LEDGERGRAPH_EXCEL", RAW_DIR / "AnalisisDeRegistros_Datos.xlsx"))

SHEETS = ["Registros", "Cat_Cuentas", "Cat_TiposDoc", "Cat_Sociedades", "Cat_Usuarios"]


@dataclass(frozen=True)
class Parametros:
    """Parámetros de negocio. Equivalen a la tabla `limpio.parametros`."""

    # Fecha de corte del periodo auditado (RN-12). Documentos creados después = creado_post_corte.
    fecha_corte: str = "2026-09-30"
    # Fecha de referencia ("hoy") para detectar fechas de creación futuras (INC-07).
    fecha_referencia: str = "2026-11-19"
    # Rezago máximo esperado entre fecha contable y creación, en días (RN-12, valor de prueba).
    rezago_max_dias: int = 5
    # Rezago que se considera extremo para señales de control.
    rezago_extremo_dias: int = 30
    # Un importe es "redondo" si es múltiplo exacto de este valor (en MXN).
    multiplo_redondo: int = 1_000
    # Monto mínimo para considerar relevante un importe redondo.
    monto_min_redondo: float = 10_000.0
    # Umbrales de autorización para detectar montos "justo debajo" (posible fraccionamiento).
    umbrales_autorizacion: tuple = (10_000.0, 50_000.0, 100_000.0)
    # Fracción del umbral a partir de la cual el monto está "justo debajo" (90% a <100%).
    fraccion_bajo_umbral: float = 0.90
    # Tolerancia para considerar que un documento cuadra (cargos = abonos), en MXN.
    tolerancia_cuadre: float = 0.05
    # Tolerancia de conversión varAmt × TC vs valAmt_mxp, en MXN.
    tolerancia_conversion: float = 0.01


PARAMS = Parametros()

# ---------------------------------------------------------------------------
# Reproducibilidad
# ---------------------------------------------------------------------------
SEED = 42
# Semillas para la evaluación del benchmark: las de ajuste NUNCA se usan para reportar.
SEMILLAS_AJUSTE = (0, 1, 2, 3, 4)
SEMILLAS_REPORTE = (5, 6, 7, 8, 9, 10, 11, 12, 13, 14)


def ensure_dirs() -> None:
    for d in (RAW_DIR, INTERIM_DIR, PROCESSED_DIR, OUTPUTS_DIR, DOCS_GENERATED, DOCS_IMG):
        d.mkdir(parents=True, exist_ok=True)
