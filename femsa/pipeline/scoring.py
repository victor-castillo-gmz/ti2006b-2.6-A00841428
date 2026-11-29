"""Score de producción (método elegido en la Fase 3) sobre el universo real.

Usa los pesos congelados en outputs/benchmark/meta.json (o pesos iguales si no existe).
Prioridad por percentil, definida con la curva de esfuerzo de la Fase 3:
  alta  = top 1% del universo   (el auditor lo revisa sí o sí)
  media = del 1% al 5%          (con 4% del universo se captura ~90% de las anomalías inyectadas)
  baja  = resto
La "segunda opinión" es el percentil del autoencoder: cubre el punto ciego documentado de LedgerGraph
(usuario fuera de su área).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config
from .doc_features import build_features
from .models import COMPONENTES, Contexto, autoencoder, ledgergraph_bits

PCT_ALTA = 99.0
PCT_MEDIA = 95.0
VERSION = "ledgergraph-v1"


def pesos_congelados() -> dict:
    p = config.OUTPUTS_DIR / "benchmark" / "meta.json"
    if p.exists():
        w = json.loads(p.read_text(encoding="utf-8"))["pesos_ledgergraph"]
        return {k: float(v) for k, v in w.items() if not k.startswith("_")}
    return {c: 1.0 for c in COMPONENTES}


def score_universo(master: dict, pesos: dict | None = None, segunda_opinion: bool = True) -> pd.DataFrame:
    ln, doc = master["lineas"], master["documentos"]
    X = build_features(ln, doc, master["cuentas"])
    ctx = Contexto(X=X, ln=ln, doc=doc, seed=config.SEED)
    w = pd.Series(pesos or pesos_congelados())[list(COMPONENTES)]
    bits = ledgergraph_bits(ctx)[list(COMPONENTES)]
    pts = bits * w
    score = pts.sum(axis=1)
    # desempate determinista por monto (como en el benchmark)
    m = doc.set_index("doc_id").monto_mxn.reindex(score.index)
    score_t = score + 1e-6 * m.rank(pct=True)
    ranking = score_t.rank(ascending=False, method="first").astype(int)
    pct = (100 * score_t.rank(pct=True, method="average")).round(3)
    prio = np.where(pct >= PCT_ALTA, "alta", np.where(pct >= PCT_MEDIA, "media", "baja"))
    out = pd.DataFrame({"doc_id": score.index, "score": score.round(3).values, "ranking": ranking.values,
                        "percentil": pct.values, "prioridad": prio})
    out["componentes"] = [json.dumps({c: round(float(v), 2) for c, v in r.items() if v > 0}) for r in pts.to_dict("records")]
    out["bits"] = [json.dumps({c: round(float(v), 2) for c, v in r.items() if v > 0}) for r in bits.to_dict("records")]
    top = []
    for r in pts.to_dict("records"):
        s = sorted(((v, c) for c, v in r.items() if v > 0), reverse=True)[:4]
        top.append(json.dumps([{"componente": c, "evidencia": COMPONENTES[c], "puntos": round(float(v), 2)} for v, c in s],
                              ensure_ascii=False))
    out["explicacion"] = top
    if segunda_opinion:
        bench = config.OUTPUTS_DIR / "benchmark" / "meta.json"
        hidden = (32, 8, 32)
        if bench.exists():
            hidden = tuple(json.loads(bench.read_text(encoding="utf-8"))["best_params"].get("autoencoder", {}).get("hidden", hidden))
        ae = autoencoder(ctx, hidden=hidden)
        out["segunda_opinion"] = (100 * ae.rank(pct=True)).round(3).reindex(out.doc_id).values
    else:
        out["segunda_opinion"] = np.nan
    out["metodo"] = "ledgergraph_ajustado"
    out["version"] = VERSION
    return out.sort_values("ranking").reset_index(drop=True)
