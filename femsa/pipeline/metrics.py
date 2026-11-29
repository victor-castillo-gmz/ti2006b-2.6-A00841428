"""Métricas de evaluación para rankings de anomalías."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

KS = (50, 100, 500)


def _order(score: pd.Series) -> np.ndarray:
    # orden estable: score descendente; empates por índice (doc_id) para que sea determinista
    s = score.sort_index(kind="mergesort")
    return s.index[np.argsort(-s.values, kind="mergesort")].values


def precision_recall_at_k(score: pd.Series, y: pd.Series, ks=KS) -> dict:
    order = _order(score)
    yy = y.reindex(order).values.astype(bool)
    pos = yy.sum()
    out = {}
    for k in ks:
        hit = yy[:k].sum()
        out[f"P@{k}"] = hit / k
        out[f"R@{k}"] = hit / pos if pos else np.nan
    return out


def evaluate(score: pd.Series, y: pd.Series, tipo: pd.Series | None = None, ks=KS, k_tipo: int = 500) -> dict:
    """y: 1 = anomalía; el índice de y define el pool evaluado (lo que no está en y no cuenta)."""
    s = score.reindex(y.index)
    out = precision_recall_at_k(s, y, ks)
    out["PR-AUC"] = average_precision_score(y.values, s.values)
    out["ROC-AUC"] = roc_auc_score(y.values, s.values)
    if tipo is not None:
        top = set(_order(s)[:k_tipo])
        for t, ids in tipo.groupby(tipo).groups.items():
            out[f"recall_tipo::{t}"] = np.mean([i in top for i in ids])
    return out


def review_curve(score: pd.Series, y: pd.Series) -> pd.DataFrame:
    """Curva de esfuerzo: documentos revisados (en orden del score) vs % de anomalías capturadas."""
    order = _order(score.reindex(y.index))
    cum = np.cumsum(y.reindex(order).values)
    return pd.DataFrame({"revisados": np.arange(1, len(order) + 1), "capturadas_pct": 100 * cum / cum[-1]})


def docs_for_recall(score: pd.Series, y: pd.Series, targets=(50, 80, 90, 95)) -> dict:
    c = review_curve(score, y)
    return {t: int(c.revisados[c.capturadas_pct >= t].iloc[0]) for t in targets}


def pr_curve_points(score: pd.Series, y: pd.Series, n: int = 101) -> pd.DataFrame:
    """Precisión interpolada estándar en una rejilla fija de recall: p_interp(r) = máx{precisión | recall ≥ r}."""
    from sklearn.metrics import precision_recall_curve
    p, r, _ = precision_recall_curve(y.values, score.reindex(y.index).values)
    grid = np.linspace(0, 1, n)
    order = np.argsort(r)
    r_s, p_s = r[order], p[order]
    p_max_right = np.maximum.accumulate(p_s[::-1])[::-1]       # máx precisión con recall ≥ r
    idx = np.searchsorted(r_s, grid, side="left").clip(max=len(r_s) - 1)
    return pd.DataFrame({"recall": grid, "precision": p_max_right[idx]})
