"""Ablación del diseño de LedgerGraph (Fase 3), reproducible.

    python -m pipeline.ablation      # requiere haber corrido pipeline.benchmark (usa las semillas en caché)

Compara variantes de diseño con el mismo protocolo (pesos ajustados SOLO en semillas de ajuste, evaluados
en semillas de reporte y en casos conocidos):
  A. pesos iguales
  B. pesos ajustados con piso 0.5 (diseño final)
  C. pesos ajustados permitiendo 0 (el ajuste puede "apagar" evidencias)
  D. pesos iguales contando solo evidencias en el 5% más extremo (umbral de evidencia)
"""
from __future__ import annotations

import pickle

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from . import config
from .benchmark import OUT, Preparado
from .build import load_master
from .known_cases import label_known
from .models import COMPONENTES, Contexto, ledgergraph_bits

C = list(COMPONENTES)
UMBRAL_5PCT = -np.log2(0.05)    # 4.32 bits


def _load(seed: int) -> Preparado:
    with open(OUT / f"prep_seed{seed}.pkl", "rb") as f:
        d = pickle.load(f)
    return Preparado(d["seed"], Contexto(X=d["X"], ln=d["ln"], doc=d["doc"], seed=d["seed"]), d["y"], d["tipo"])


def _score(B: np.ndarray, w: np.ndarray, thr: float) -> np.ndarray:
    return np.where(B >= thr, B, 0.0) @ w


def _tune(preps, grid, thr, pasadas=2) -> np.ndarray:
    data = [(ledgergraph_bits(p.ctx).reindex(p.y.index)[C].values, p.y.values) for p in preps]
    obj = lambda w: np.mean([average_precision_score(y, _score(B, w, thr)) for B, y in data])  # noqa: E731
    w = np.ones(len(C)); best = obj(w)
    for _ in range(pasadas):
        for i in range(len(C)):
            for v in grid:
                c = w.copy(); c[i] = v
                val = obj(c)
                if val > best + 1e-6:
                    best, w = val, c
    return w


def main() -> int:
    aj = [_load(s) for s in config.SEMILLAS_AJUSTE]
    rep = [_load(s) for s in config.SEMILLAS_REPORTE]
    m = load_master()
    with open(OUT / "scores_universo.pkl", "rb") as f:
        U = Contexto(X=pickle.load(f)["X"], ln=m["lineas"], doc=m["documentos"])
    BU = ledgergraph_bits(U)[C]
    kc = label_known(m["documentos"])
    variantes = {
        "A. pesos iguales": (np.ones(len(C)), 0.0),
        "B. ajustados, piso 0.5 (final)": (_tune(aj, (0.5, 1.0, 2.0, 3.0), 0.0), 0.0),
        "C. ajustados, se permite 0": (_tune(aj, (0.0, 0.5, 1.0, 2.0, 3.0), 0.0), 0.0),
        "D. iguales, solo evidencia en el 5% extremo": (np.ones(len(C)), UMBRAL_5PCT),
    }
    rows, pesos = [], {}
    for name, (w, thr) in variantes.items():
        prs = [average_precision_score(p.y.values, _score(ledgergraph_bits(p.ctx).reindex(p.y.index)[C].values, w, thr)) for p in rep]
        rk = pd.Series(_score(BU.values, w, thr), index=BU.index).rank(ascending=False, method="first")
        row = {"variante": name, "PR-AUC_reporte": np.mean(prs), "PR-AUC_sd": np.std(prs, ddof=1)}
        for g in ("dados", "descubiertos"):
            row[f"casos_{g}_R@500"] = float((rk.reindex(kc[kc.grupo == g].doc_id) <= 500).mean())
        row["componentes_apagados"] = int((w == 0).sum())
        rows.append(row)
        pesos[name] = dict(zip(C, w.tolist()))
    out = pd.DataFrame(rows)
    out.to_parquet(OUT / "ablacion.parquet", index=False)
    pd.DataFrame(pesos).to_parquet(OUT / "ablacion_pesos.parquet")
    print(out.round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
