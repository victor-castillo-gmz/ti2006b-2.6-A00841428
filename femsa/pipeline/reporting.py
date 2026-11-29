"""Utilidades para escribir tablas agregadas a Markdown/JSON (trazabilidad).

Regla de oro: cualquier cifra que aparezca en docs/ se genera aquí desde el
código. Los archivos de docs/generated/ se sobrescriben en cada corrida.
Solo se escriben agregados; nunca partidas o documentos individuales con montos,
salvo los casos de referencia ya públicos dentro del equipo (usuarios sospechosos).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import config


def _fmt(v):
    if isinstance(v, (bool, np.bool_)):
        return "✅" if v else "❌"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    if isinstance(v, (float, np.floating)):
        if np.isnan(v):
            return ""
        return f"{v:,.4f}" if abs(v) < 1 and v != 0 else f"{v:,.2f}"
    if isinstance(v, pd.Timestamp):
        return str(v.date())
    return "" if v is None else str(v).replace("|", "\\|").replace("\n", " ")


def df_to_md(df: pd.DataFrame, index: bool = False) -> str:
    d = df.reset_index() if index else df
    cols = [str(c) for c in d.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for row in d.itertuples(index=False):
        lines.append("| " + " | ".join(_fmt(v) for v in row) + " |")
    return "\n".join(lines)


def write_md(name: str, sections: list[tuple[str, str | pd.DataFrame]], title: str | None = None,
             folder: Path | None = None) -> Path:
    """Escribe docs/generated/<name>.md con secciones (subtítulo, texto o DataFrame)."""
    folder = folder or config.DOCS_GENERATED
    folder.mkdir(parents=True, exist_ok=True)
    out = [f"# {title or name}", "",
           f"> Archivo generado automáticamente por el pipeline ({datetime.now():%Y-%m-%d %H:%M}). No editar a mano.", ""]
    for sub, body in sections:
        if sub:
            out += [f"## {sub}", ""]
        out += [df_to_md(body) if isinstance(body, pd.DataFrame) else str(body), ""]
    path = folder / f"{name}.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def write_metrics(name: str, metrics: dict, folder: Path | None = None) -> Path:
    """Guarda métricas agregadas en docs/generated/<name>.json (fuente de cifras para docs y app)."""
    folder = folder or config.DOCS_GENERATED
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2, default=_jsonable), encoding="utf-8")
    return path


def read_metrics(name: str, folder: Path | None = None) -> dict:
    folder = folder or config.DOCS_GENERATED
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
