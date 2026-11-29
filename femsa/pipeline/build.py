"""Construcción y carga del dataset maestro (tabla acondicionada).

    from pipeline.build import build_master, load_master
    m = build_master()          # ingesta + limpieza + atributos, guarda en data/processed/
    m = load_master()           # lee lo guardado (rápido)

`m` es un dict con: lineas (partidas enriquecidas), documentos, cuentas,
tipos_doc, sociedades, usuarios.
"""
from __future__ import annotations

import pandas as pd

from . import config
from .clean import clean_all
from .features import build_documentos, enrich_lineas
from .ingest import load_raw

TABLAS = ["lineas", "documentos", "cuentas", "tipos_doc", "sociedades", "usuarios"]


def build_master(raw: dict | None = None, save: bool = True) -> dict[str, pd.DataFrame]:
    raw = raw or load_raw()
    c = clean_all(raw)
    ln = enrich_lineas(c)
    doc = build_documentos(ln)
    m = {"lineas": ln, "documentos": doc, "cuentas": c["cuentas"], "tipos_doc": c["tipos_doc"],
         "sociedades": c["sociedades"], "usuarios": c["usuarios"]}
    if save:
        config.ensure_dirs()
        for k, df in m.items():
            df.to_parquet(config.PROCESSED_DIR / f"{k}.parquet", index=False)
    return m


def load_master() -> dict[str, pd.DataFrame]:
    paths = {k: config.PROCESSED_DIR / f"{k}.parquet" for k in TABLAS}
    if not all(p.exists() for p in paths.values()):
        return build_master()
    return {k: pd.read_parquet(p) for k, p in paths.items()}
