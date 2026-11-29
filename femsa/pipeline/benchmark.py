"""Benchmark de métodos de detección (Fase 3).

    python -m pipeline.benchmark            # corrida completa (5 semillas de ajuste + 10 de reporte), ~30–40 min
    python -m pipeline.benchmark --rapido   # humo: 1 semilla de ajuste + 2 de reporte

Diseño contra el sobreajuste:
1. Semillas de AJUSTE (0–4): se eligen hiperparámetros, pesos de LedgerGraph y miembros del ensamble.
2. Semillas de REPORTE (5–14): solo se evalúa la configuración ya congelada. Ninguna decisión se toma aquí.
3. Leave-one-type-out (LOTO): los pesos de LedgerGraph se re-ajustan SIN un tipo de anomalía y se mide cuánto
   recall conserva en ese tipo no visto → ¿generaliza a anomalías que no imaginamos?
4. Casos conocidos (sin inyección): verdad independiente de nuestras inyecciones.
5. Los documentos de casos conocidos y los ambiguos de la inyección se EXCLUYEN del pool evaluado
   (son anomalías reales sin etiqueta; contarían como falsos positivos).

Resultados: outputs/benchmark/ (con datos) y docs/generated/fase3_* (agregados).
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from . import config
from .build import load_master
from .clean import clean_all
from .doc_features import build_features
from .features import build_documentos, enrich_lineas
from .ingest import load_raw
from .inject import TIPOS, inject
from .known_cases import label_known
from .metrics import docs_for_recall, evaluate, pr_curve_points, review_curve
from .models import COMPONENTES, METODOS, Contexto, ledgergraph, ledgergraph_bits, rank_average, run_method

OUT = config.OUTPUTS_DIR / "benchmark"
N_POR_TIPO = 30
# Pesos mínimos de 0.5: ninguna evidencia (incluidas las reglas del socio) se puede "apagar" con el ajuste;
# el ajuste solo calibra su importancia relativa. Con 0 permitido el ajuste apagaba la regla del socio y perdía
# casos conocidos (ver docs/generated/fase3_benchmark.md, sección de diseño).
GRID_PESOS = (0.5, 1.0, 2.0, 3.0)


@dataclass
class Preparado:
    seed: int
    ctx: Contexto
    y: pd.Series          # pool evaluado (index doc_id) → 1 si inyectado
    tipo: pd.Series       # doc_id inyectado → tipo


def preparar(seed: int, clean: dict, master: dict, known: set, use_cache: bool = True) -> Preparado:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"prep_seed{seed}.pkl"
    if use_cache and path.exists():
        with open(path, "rb") as f:
            d = pickle.load(f)
        return Preparado(d["seed"], Contexto(X=d["X"], ln=d["ln"], doc=d["doc"], seed=d["seed"]), d["y"], d["tipo"])
    inj = inject(clean, master, seed=seed, n_per_type=N_POR_TIPO, exclude_docs=known)
    ln = enrich_lineas(inj.clean)
    doc = build_documentos(ln)
    X = build_features(ln, doc, inj.clean["cuentas"])
    excl = known | inj.excluir
    pool = X.index[~X.index.isin(excl)]
    y = pd.Series(pool.isin(inj.etiquetas.doc_id).astype(int), index=pool)
    tipo = inj.etiquetas.set_index("doc_id").tipo_anomalia
    p = Preparado(seed, Contexto(X=X, ln=ln, doc=doc, seed=seed), y, tipo)
    with open(path, "wb") as f:   # se guarda como dict para no depender del nombre del módulo al des-serializar
        pickle.dump({"seed": seed, "X": X, "ln": ln, "doc": doc, "y": y, "tipo": tipo}, f)
    return p


def _ap(score: pd.Series, y: pd.Series) -> float:
    return float(average_precision_score(y.values, score.reindex(y.index).values))


# ---------------------------------------------------------------------------
# Ajuste
# ---------------------------------------------------------------------------
def ajustar_pesos(preps: list[Preparado], excluir_tipo: str | None = None, pasadas: int = 2) -> dict:
    """Ascenso por coordenadas de los pesos de LedgerGraph (maximiza PR-AUC promedio en semillas de ajuste)."""
    data = []
    for p in preps:
        bits = ledgergraph_bits(p.ctx).reindex(p.y.index)
        y = p.y
        if excluir_tipo:
            drop = p.tipo[p.tipo == excluir_tipo].index
            keep = ~y.index.isin(drop)
            bits, y = bits[keep], y[keep]
        data.append((bits[list(COMPONENTES)].values, y.values))
    w = np.ones(len(COMPONENTES))

    def obj(wv):
        return np.mean([average_precision_score(yv, B @ wv) for B, yv in data])

    best = obj(w)
    for _ in range(pasadas):
        for i in range(len(w)):
            for v in GRID_PESOS:
                cand = w.copy(); cand[i] = v
                val = obj(cand)
                if val > best + 1e-6:
                    best, w = val, cand
    return dict(zip(COMPONENTES, w.tolist())) | {"_objetivo": best}


def fase_ajuste(preps: list[Preparado]) -> tuple[dict, pd.DataFrame, dict, list[str]]:
    rows = []
    for p in preps:
        for name, (_, grid) in METODOS.items():
            for params in grid:
                s, secs = run_method(name, p.ctx, params)
                rows.append({"semilla": p.seed, "metodo": name, "params": json.dumps(params, default=str),
                             "PR-AUC": _ap(s, p.y), "segundos": secs})
                print(f"  ajuste seed={p.seed} {name} {params}: PR-AUC={rows[-1]['PR-AUC']:.3f} ({secs:.1f}s)", flush=True)
    tab = pd.DataFrame(rows)
    agg = tab.groupby(["metodo", "params"])["PR-AUC"].mean().reset_index()
    best = {}
    for m, g in agg.groupby("metodo"):
        best[m] = json.loads(g.sort_values("PR-AUC", ascending=False).iloc[0].params)
    for k, v in best.items():          # tuplas que JSON convierte en lista
        if "hidden" in v:
            v["hidden"] = tuple(v["hidden"])
    pesos = ajustar_pesos(preps)
    print("  pesos LedgerGraph ajustados:", {k: v for k, v in pesos.items()}, flush=True)
    # miembros del ensamble: top-3 métodos por PR-AUC promedio (con su mejor config), excluyendo reglas literales
    top = (agg.groupby("metodo")["PR-AUC"].max().drop(["reglas_literal"], errors="ignore")
           .sort_values(ascending=False))
    miembros = list(top.index[:3])
    return best, tab, pesos, miembros


# ---------------------------------------------------------------------------
# Reporte
# ---------------------------------------------------------------------------
def puntuar_todos(p: Preparado, best: dict, pesos: dict, miembros: list[str]) -> tuple[dict, dict]:
    scores, secs = {}, {}
    for name in METODOS:
        scores[name], secs[name] = run_method(name, p.ctx, best.get(name, {}))
    w = {k: v for k, v in pesos.items() if not k.startswith("_")}
    t = time.perf_counter()
    scores["ledgergraph_ajustado"] = ledgergraph(p.ctx, w)
    secs["ledgergraph_ajustado"] = secs["ledgergraph"] + (time.perf_counter() - t)
    t = time.perf_counter()
    scores["ensamble"] = rank_average([scores[m] for m in miembros])
    secs["ensamble"] = sum(secs[m] for m in miembros) + (time.perf_counter() - t)
    return scores, secs


def fase_reporte(preps: list[Preparado], best: dict, pesos: dict, miembros: list[str]):
    rows, curves, prs = [], [], []
    for p in preps:
        scores, secs = puntuar_todos(p, best, pesos, miembros)
        tipo = p.tipo.reindex(p.y.index[p.y == 1])
        for name, s in scores.items():
            ev = evaluate(s, p.y, tipo)
            rows.append({"semilla": p.seed, "metodo": name, "segundos": secs[name], **ev,
                         **{f"docs_para_{k}": v for k, v in docs_for_recall(s, p.y).items()}})
            c = review_curve(s, p.y)
            c = c.iloc[np.unique(np.geomspace(1, len(c), 300).astype(int) - 1)]
            curves.append(c.assign(semilla=p.seed, metodo=name))
            prs.append(pr_curve_points(s, p.y).assign(semilla=p.seed, metodo=name))
        print(f"  reporte seed={p.seed} listo", flush=True)
    return pd.DataFrame(rows), pd.concat(curves), pd.concat(prs)


def fase_loto(prep_aj: list[Preparado], prep_rep: list[Preparado], pesos_todos: dict) -> pd.DataFrame:
    """Recall@500 del tipo t con pesos ajustados SIN ese tipo, vs pesos con todos los tipos y pesos iguales."""
    rows = []
    w_all = {k: v for k, v in pesos_todos.items() if not k.startswith("_")}
    for t in TIPOS:
        w_sin = {k: v for k, v in ajustar_pesos(prep_aj, excluir_tipo=t).items() if not k.startswith("_")}
        for p in prep_rep:
            pos_t = p.tipo[p.tipo == t].index
            for etiqueta, w in (("pesos_iguales", None), ("pesos_con_todos", w_all), ("pesos_sin_este_tipo", w_sin)):
                s = ledgergraph(p.ctx, w).reindex(p.y.index)
                top = set(s.sort_values(ascending=False).index[:500])
                rows.append({"tipo": t, "semilla": p.seed, "pesos": etiqueta, "recall@500": np.mean([i in top for i in pos_t])})
        print(f"  LOTO {t} listo", flush=True)
    return pd.DataFrame(rows)


def fase_casos_conocidos(master: dict, best: dict, pesos: dict, miembros: list[str]) -> pd.DataFrame:
    ln, doc = master["lineas"], master["documentos"]
    X = build_features(ln, doc, master["cuentas"])
    p = Preparado(-1, Contexto(X=X, ln=ln, doc=doc, seed=config.SEED), pd.Series(dtype=int), pd.Series(dtype=str))
    scores, _ = puntuar_todos(p, best, pesos, miembros)
    kc = label_known(doc)
    rows = []
    for name, s in scores.items():
        rk = s.rank(ascending=False, method="first")
        for grupo in ("dados", "descubiertos", "todos"):
            ids = kc.doc_id if grupo == "todos" else kc[kc.grupo == grupo].doc_id
            r = rk.reindex(ids)
            y = pd.Series(s.index.isin(ids).astype(int), index=s.index)
            rows.append({"metodo": name, "grupo": grupo, "docs": len(ids),
                         **{f"R@{k}": float((r <= k).mean()) for k in (100, 500, 1000)},
                         "PR-AUC": _ap(s, y), "rango_mediano": float(r.median())})
    with open(OUT / "scores_universo.pkl", "wb") as f:
        pickle.dump({"scores": scores, "X": X}, f)
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--sin-cache", action="store_true")
    a = ap.parse_args(argv)
    seeds_aj = config.SEMILLAS_AJUSTE[:1] if a.rapido else config.SEMILLAS_AJUSTE
    seeds_rep = config.SEMILLAS_REPORTE[:2] if a.rapido else config.SEMILLAS_REPORTE
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    master = load_master()
    clean = clean_all(load_raw())
    known = set(label_known(master["documentos"]).doc_id)
    print("Preparando semillas de ajuste…", flush=True)
    prep_aj = [preparar(s, clean, master, known, not a.sin_cache) for s in seeds_aj]
    best, tab_aj, pesos, miembros = fase_ajuste(prep_aj)
    print("Mejores configuraciones:", best, "| ensamble:", miembros, flush=True)
    print("Preparando semillas de reporte…", flush=True)
    prep_rep = [preparar(s, clean, master, known, not a.sin_cache) for s in seeds_rep]
    res, curves, prs = fase_reporte(prep_rep, best, pesos, miembros)
    loto = fase_loto(prep_aj, prep_rep, pesos)
    kc = fase_casos_conocidos(master, best, pesos, miembros)
    tab_aj.to_parquet(OUT / "ajuste.parquet", index=False)
    res.to_parquet(OUT / "reporte.parquet", index=False)
    curves.to_parquet(OUT / "curvas_revision.parquet", index=False)
    prs.to_parquet(OUT / "curvas_pr.parquet", index=False)
    loto.to_parquet(OUT / "loto.parquet", index=False)
    kc.to_parquet(OUT / "casos_conocidos.parquet", index=False)
    meta = {"best_params": {k: {kk: (list(vv) if isinstance(vv, tuple) else vv) for kk, vv in v.items()} for k, v in best.items()},
            "pesos_ledgergraph": pesos, "miembros_ensamble": miembros, "semillas_ajuste": list(seeds_aj),
            "semillas_reporte": list(seeds_rep), "n_por_tipo": N_POR_TIPO, "tipos": TIPOS,
            "minutos": round((time.time() - t0) / 60, 1), "rapido": a.rapido}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"Listo en {meta['minutos']} min", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
