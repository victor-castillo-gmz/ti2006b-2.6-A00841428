"""Métodos de detección de anomalías comparados en el benchmark (Fase 3).

Todos reciben un contexto con la matriz de características `X` (index = doc_id) y devuelven un
`pd.Series` de score con el mismo índice: **más alto = más sospechoso**.

Métodos:
  reglas_literal / reglas_ajustadas   línea base: solo las reglas del socio
  sorpresa_grafo                      −log P(combinación) − log P(combinación | usuario)
  isolation_forest, lof, hbos, ecod   detectores clásicos sobre la matriz de características
  autoencoder                         error de reconstrucción de un MLP con cuello de botella
  node2vec_if                         embeddings Node2Vec del grafo usuario–cuenta + Isolation Forest
  cruce_comunidades                   nº de ciclos contables que toca + rareza de la arista más rara
  ledgergraph                         score aditivo explicable: Σ pesos × sorpresa (bits) de cada evidencia
  ensamble                            promedio de rangos de los mejores métodos (elegidos con semillas de ajuste)
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

from . import rules_engine as reng
from .doc_features import FEATURES


@dataclass
class Contexto:
    X: pd.DataFrame                       # características por documento
    ln: pd.DataFrame                      # partidas enriquecidas
    doc: pd.DataFrame                     # documentos
    seed: int = 42
    cache: dict = field(default_factory=dict)


def _tiebreak(s: pd.Series, ctx: Contexto, eps: float = 1e-6) -> pd.Series:
    """Desempate determinista por monto (lo que haría un auditor: revisar primero lo más grande)."""
    m = ctx.doc.set_index("doc_id").monto_mxn.reindex(s.index)
    return s + eps * m.rank(pct=True)


def _scaled(ctx: Contexto) -> np.ndarray:
    if "Xs" not in ctx.cache:
        Xs = StandardScaler().fit_transform(ctx.X[FEATURES].values)
        rng = np.random.default_rng(ctx.seed)
        ctx.cache["Xs"] = Xs + rng.normal(0, 1e-6, Xs.shape)    # jitter mínimo: evita duplicados exactos en LOF
    return ctx.cache["Xs"]


# ---------------------------------------------------------------------------
# Líneas base
# ---------------------------------------------------------------------------
def reglas(ctx: Contexto, archivo: str = "reglas_socio_ajustadas.json") -> pd.Series:
    key = f"hits::{archivo}"
    if key not in ctx.cache:
        rules = [r for r in reng.load_rules(archivo) if r["id"] in {"R1", "R2", "R3", "R4", "R5"}]
        ctx.cache[key] = (reng.evaluate_rules(rules, ctx.ln, ctx.doc), rules)
    hits, rules = ctx.cache[key]
    s = reng.rule_score(hits, ctx.doc, rules)
    s.index = ctx.doc.doc_id.values
    return _tiebreak(s.reindex(ctx.X.index).fillna(0.0), ctx)


def sorpresa_grafo(ctx: Contexto) -> pd.Series:
    return ctx.X.rareza_combo + ctx.X.rareza_combo_usuario


def cruce_comunidades(ctx: Contexto) -> pd.Series:
    r = ctx.X.rareza_arista
    return (ctx.X.n_comunidades - 1) + r / (r.max() + 1e-9)


# ---------------------------------------------------------------------------
# Detectores clásicos
# ---------------------------------------------------------------------------
def isolation_forest(ctx: Contexto, n_estimators: int = 300, max_features: float = 1.0) -> pd.Series:
    m = IsolationForest(n_estimators=n_estimators, max_features=max_features, random_state=ctx.seed, n_jobs=-1)
    m.fit(_scaled(ctx))
    return pd.Series(-m.score_samples(_scaled(ctx)), index=ctx.X.index)


def lof(ctx: Contexto, n_neighbors: int = 35) -> pd.Series:
    m = LocalOutlierFactor(n_neighbors=n_neighbors, n_jobs=-1)
    m.fit(_scaled(ctx))
    return pd.Series(-m.negative_outlier_factor_, index=ctx.X.index)


def hbos(ctx: Contexto, n_bins: int | str = 20) -> pd.Series:
    from pyod.models.hbos import HBOS
    m = HBOS(n_bins=n_bins)
    m.fit(_scaled(ctx))
    return pd.Series(m.decision_scores_, index=ctx.X.index)


def ecod(ctx: Contexto) -> pd.Series:
    from pyod.models.ecod import ECOD
    m = ECOD()
    m.fit(_scaled(ctx))
    return pd.Series(m.decision_scores_, index=ctx.X.index)


def autoencoder(ctx: Contexto, hidden: tuple = (16, 6, 16), n_fit: int = 40_000, max_iter: int = 80) -> pd.Series:
    Xs = _scaled(ctx)
    rng = np.random.default_rng(ctx.seed)
    idx = rng.choice(len(Xs), size=min(n_fit, len(Xs)), replace=False)
    m = MLPRegressor(hidden_layer_sizes=hidden, activation="relu", max_iter=max_iter, random_state=ctx.seed,
                     early_stopping=True, n_iter_no_change=8)
    m.fit(Xs[idx], Xs[idx])
    err = ((m.predict(Xs) - Xs) ** 2).mean(axis=1)
    return pd.Series(err, index=ctx.X.index)


# ---------------------------------------------------------------------------
# Node2Vec (caminatas sesgadas + skip-gram) sobre el grafo usuario–cuenta + co-ocurrencia
# ---------------------------------------------------------------------------
def _stable_hash(s: str) -> int:
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16)


def node2vec_embeddings(G: nx.Graph, dim: int = 16, walks_per_node: int = 20, walk_length: int = 20,
                        p: float = 1.0, q: float = 1.0, seed: int = 42) -> dict:
    from gensim.models import Word2Vec
    rng = np.random.default_rng(seed)
    nodes = list(G.nodes())
    nbrs = {n: list(G[n]) for n in nodes}
    wts = {n: np.array([G[n][v].get("weight", 1.0) for v in nbrs[n]], dtype=float) for n in nodes}
    walks = []
    for _ in range(walks_per_node):
        for start in rng.permutation(nodes):
            walk = [start]
            while len(walk) < walk_length:
                cur = walk[-1]
                if not nbrs[cur]:
                    break
                w = wts[cur].copy()
                if len(walk) > 1:
                    prev = walk[-2]
                    prev_n = set(nbrs[prev])
                    bias = np.array([1 / p if v == prev else (1.0 if v in prev_n else 1 / q) for v in nbrs[cur]])
                    w = w * bias
                walk.append(nbrs[cur][rng.choice(len(w), p=w / w.sum())])
            walks.append([str(x) for x in walk])
    model = Word2Vec(walks, vector_size=dim, window=5, min_count=1, sg=1, workers=1, epochs=10, seed=seed,
                     hashfxn=_stable_hash)
    return {n: model.wv[str(n)] for n in nodes}


def node2vec_if(ctx: Contexto, dim: int = 16, p: float = 1.0, q: float = 1.0) -> pd.Series:
    ln = ctx.ln
    G = nx.Graph()
    ua = ln.drop_duplicates(["doc_id", "cuenta"]).groupby(["usuario", "cuenta"]).size()
    for (u, a), n in ua.items():
        G.add_edge(f"U:{u}", f"C:{a}", weight=float(np.log1p(n)))
    from .graph import doc_account_pairs
    pr = doc_account_pairs(ln).groupby(["cuenta_a", "cuenta_b"]).size()
    for (a, b), n in pr.items():
        G.add_edge(f"C:{a}", f"C:{b}", weight=float(np.log1p(n)))
    emb = node2vec_embeddings(G, dim=dim, p=p, q=q, seed=ctx.seed)
    acc = ln[["doc_id", "cuenta"]].drop_duplicates()
    A = np.vstack([emb[f"C:{c}"] for c in acc.cuenta])
    acc_mean = pd.DataFrame(A, index=acc.doc_id.values).groupby(level=0).mean().reindex(ctx.X.index)
    d = ctx.doc.set_index("doc_id").reindex(ctx.X.index)
    U = np.vstack([emb[f"U:{u}"] for u in d.usuario])
    am = acc_mean.values
    cos = (U * am).sum(1) / (np.linalg.norm(U, axis=1) * np.linalg.norm(am, axis=1) + 1e-9)
    Z = np.hstack([am, U, (1 - cos)[:, None]])
    m = IsolationForest(n_estimators=300, random_state=ctx.seed, n_jobs=-1).fit(Z)
    return pd.Series(-m.score_samples(Z), index=ctx.X.index)


# ---------------------------------------------------------------------------
# LedgerGraph: score aditivo explicable en bits de sorpresa
# ---------------------------------------------------------------------------
COMPONENTES = {
    "regla_socio": "viola al menos una regla (ajustada) del socio",
    "rareza_combo": "combinación de cuentas rara en el universo",
    "rareza_combo_usuario": "combinación rara para este usuario",
    "rareza_cuenta_usuario": "el usuario casi nunca usa alguna de estas cuentas",
    "rareza_flujo": "flujo cargo→abono raro",
    "n_comunidades": "cruza ciclos contables",
    "distancia_pares": "el usuario se comporta distinto a su área",
    "z_monto_combo": "monto atípico para esta combinación",
    "rezago_log": "rezago entre contabilización y creación",
    "manual_fin_semana": "captura manual en fin de semana",
    "usuario_baja_a_fecha": "usuario dado de baja",
    "usuario_generico": "usuario genérico",
    "creado_post_corte": "creado después del corte",
    "importe_redondo": "importe redondo",
    "justo_bajo_umbral": "monto justo debajo de un umbral de autorización",
}


def tail_bits(x: np.ndarray) -> np.ndarray:
    """−log2 P(X ≥ x) empírica: 0 bits si el valor es el más común; ~log2(N) bits si es único y extremo."""
    x = np.asarray(x, dtype=float)
    srt = np.sort(x)
    ge = len(x) - np.searchsorted(srt, x, side="left")
    return -np.log2(ge / len(x))


def ledgergraph_bits(ctx: Contexto) -> pd.DataFrame:
    """Matriz de sorpresa (bits) por componente. Se cachea porque se reutiliza al ajustar pesos."""
    if "bits" in ctx.cache:
        return ctx.cache["bits"]
    X = ctx.X
    raw = pd.DataFrame(index=X.index)
    raw["regla_socio"] = (reglas(ctx) >= 1).astype(float)
    for c in ["rareza_combo", "rareza_combo_usuario", "rareza_cuenta_usuario", "rareza_flujo", "n_comunidades",
              "distancia_pares", "z_monto_combo", "rezago_log", "usuario_baja_a_fecha", "usuario_generico",
              "creado_post_corte", "importe_redondo", "justo_bajo_umbral"]:
        raw[c] = X[c]
    raw["manual_fin_semana"] = X.captura_manual * X.fin_semana
    bits = pd.DataFrame({c: tail_bits(raw[c].values) for c in COMPONENTES}, index=X.index)
    ctx.cache["bits"] = bits
    return bits


def ledgergraph(ctx: Contexto, pesos: dict | None = None) -> pd.Series:
    bits = ledgergraph_bits(ctx)
    w = pd.Series({c: 1.0 for c in COMPONENTES})
    if pesos:
        w.update(pd.Series(pesos))
    return bits[list(COMPONENTES)] @ w[list(COMPONENTES)]


def explicar(ctx: Contexto, doc_id: str, pesos: dict | None = None, top: int = 4) -> list[tuple[str, float]]:
    """Top componentes (descripción, bits ponderados) que explican el score de un documento."""
    bits = ledgergraph_bits(ctx).loc[doc_id]
    w = pd.Series({c: 1.0 for c in COMPONENTES})
    if pesos:
        w.update(pd.Series(pesos))
    contrib = (bits * w).sort_values(ascending=False)
    return [(COMPONENTES[c], round(float(v), 2)) for c, v in contrib.head(top).items() if v > 0]


# ---------------------------------------------------------------------------
# Registro de métodos (nombre → función, rejilla de hiperparámetros, explicabilidad)
# ---------------------------------------------------------------------------
METODOS = {
    "reglas_literal": (lambda c: reglas(c, "reglas_socio.json"), [{}]),
    "reglas_ajustadas": (lambda c: reglas(c, "reglas_socio_ajustadas.json"), [{}]),
    "sorpresa_grafo": (sorpresa_grafo, [{}]),
    "isolation_forest": (isolation_forest, [{"n_estimators": 300, "max_features": 1.0},
                                            {"n_estimators": 300, "max_features": 0.5}]),
    "lof": (lof, [{"n_neighbors": 20}, {"n_neighbors": 50}]),
    "hbos": (hbos, [{"n_bins": 10}, {"n_bins": 30}]),
    "ecod": (ecod, [{}]),
    "autoencoder": (autoencoder, [{"hidden": (16, 6, 16)}, {"hidden": (32, 8, 32)}]),
    "node2vec_if": (node2vec_if, [{"p": 1.0, "q": 1.0}, {"p": 1.0, "q": 0.5}]),
    "cruce_comunidades": (cruce_comunidades, [{}]),
    "ledgergraph": (ledgergraph, [{}]),
}

# Explicabilidad (1–5): ¿se le puede decir al auditor, con números, por qué se marcó el documento?
EXPLICABILIDAD = {
    "reglas_literal": (5, "Regla violada en lenguaje de negocio; trivial de explicar."),
    "reglas_ajustadas": (5, "Igual que la literal, más la excepción que aplicó."),
    "sorpresa_grafo": (5, "'Esta combinación aparece N veces; este usuario nunca la había usado'."),
    "cruce_comunidades": (4, "'El asiento mezcla el ciclo de ventas con el de provisiones'."),
    "ledgergraph": (5, "Desglose en bits por evidencia (regla, rareza, usuario, monto, fechas)."),
    "hbos": (3, "Contribución por variable vía histogramas; requiere traducción."),
    "ecod": (3, "Probabilidad de cola por variable; requiere traducción."),
    "isolation_forest": (2, "Caja gris: se explica con SHAP aproximado, no de forma nativa."),
    "lof": (2, "'Está lejos de sus vecinos' en un espacio de 21 dimensiones: difícil de narrar."),
    "autoencoder": (2, "Error de reconstrucción por variable; poco intuitivo."),
    "node2vec_if": (1, "Embeddings latentes: caja negra para el auditor."),
    "ensamble": (3, "Hereda la explicación de sus miembros; depende de cuáles sean."),
}


def run_method(name: str, ctx: Contexto, params: dict | None = None) -> tuple[pd.Series, float]:
    fn = METODOS[name][0]
    t = time.perf_counter()
    s = fn(ctx, **(params or {}))
    return s.reindex(ctx.X.index).astype(float), time.perf_counter() - t


def rank_average(scores: list[pd.Series]) -> pd.Series:
    return pd.concat([s.rank(pct=True) for s in scores], axis=1).mean(axis=1)
