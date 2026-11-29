"""Ingesta: lee las 5 hojas del Excel del socio *tal como vienen* (todo texto).

Leer todo como texto es deliberado: así la capa raw conserva el dato original
(ceros a la izquierda, fechas AAAAMMDD) y cualquier conversión queda explícita
y documentada en `clean.py`. La lectura del Excel tarda ~1 min, así que se
guarda una copia en Parquet en `data/interim/` (no versionada).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from . import config


def _file_hash(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()[:16]


def load_raw(excel_path: Path | None = None, use_cache: bool = True) -> dict[str, pd.DataFrame]:
    """Devuelve {hoja: DataFrame} con todas las columnas como texto (str o NaN).

    La caché se invalida automáticamente si cambia el contenido del Excel
    (se compara un hash SHA-256 del archivo).
    """
    excel_path = Path(excel_path or config.EXCEL_PATH)
    if not excel_path.exists():
        raise FileNotFoundError(
            f"No encuentro el Excel del socio en {excel_path}. Cópialo a data/raw/ "
            "o define la variable de entorno LEDGERGRAPH_EXCEL."
        )
    config.ensure_dirs()
    digest = _file_hash(excel_path)
    cache = {s: config.INTERIM_DIR / f"raw_{s.lower()}_{digest}.parquet" for s in config.SHEETS}

    if use_cache and all(p.exists() for p in cache.values()):
        return {s: pd.read_parquet(p) for s, p in cache.items()}

    sheets = pd.read_excel(excel_path, sheet_name=config.SHEETS, dtype=str)
    for s, df in sheets.items():
        df.to_parquet(cache[s], index=False)
    return sheets


def raw_summary(raw: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Tabla de evidencia de importación: filas y columnas por hoja."""
    return pd.DataFrame(
        [{"hoja": s, "filas": len(df), "columnas": df.shape[1], "campos": ", ".join(df.columns)} for s, df in raw.items()]
    )
