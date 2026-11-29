"""Construye las tablas agregadas que consume la app (grafo, perfil, laboratorio, métricas).

Todas salen del mismo código de las Fases 2 y 3; nada se calcula a mano.
"""
from __future__ import annotations

import json

import networkx as nx
import numpy as np
import pandas as pd

from . import config
from . import graph as gr
from .reporting import read_metrics


def tablas_grafo(master: dict) -> dict[str, pd.DataFrame]:
    ln, doc, cuentas = master["lineas"], master["documentos"], master["cuentas"]
    G = gr.cooccurrence_graph(ln, doc, cuentas)
    memb = gr.leiden(G, weight="docs", resolution=1.0, seed=config.SEED)
    rep = gr.community_report(G, memb, doc, ln)
    cent = gr.centrality(G, gr.flow_graph(ln, cuentas))
    pos = gr.community_layout(G, memb, seed=config.SEED)
    comunidades = rep.resumen.rename(columns={"monto_mxn": "monto_mxn"})[["comunidad", "nombre", "n_cuentas", "documentos", "monto_mxn"]]
    part = rep.miembros.set_index("cuenta").participacion
    nodos = pd.DataFrame({
        "cuenta": list(G.nodes()),
        "cuenta_desc": [G.nodes[n]["desc"] for n in G], "grupo_analisis": [G.nodes[n]["grupo"] for n in G],
        "rubro": [G.nodes[n]["rubro"] for n in G], "comunidad": [memb[n] for n in G],
        "docs": [G.nodes[n]["docs"] for n in G], "monto_mxn": [round(G.nodes[n]["monto"], 2) for n in G],
        "fuerza": [cent.at[n, "fuerza_docs"] for n in G], "intermediacion": [round(cent.at[n, "intermediacion"], 6) for n in G],
        "pagerank": [round(cent.at[n, "pagerank"], 6) for n in G], "participacion": [round(part[n], 4) for n in G],
        "x": [round(float(pos[n][0]), 4) for n in G], "y": [round(float(pos[n][1]), 4) for n in G]})
    E = gr.edges_df(G)
    aristas = pd.DataFrame({"cuenta_a": E.cuenta_a, "cuenta_b": E.cuenta_b, "docs": E.docs,
                            "monto_mxn": E.monto.round(2), "pmi": E.pmi.round(4), "rara": E.docs <= 10})
    return {"comunidades": comunidades, "grafo_nodos": nodos, "grafo_aristas": aristas}


def tabla_perfil_usuario(master: dict) -> pd.DataFrame:
    doc, ln = master["documentos"], master["lineas"]
    pdist = gr.peer_distance(doc, ln).set_index("usuario")
    uk = doc.groupby("combinacion").usuario.nunique()
    excl = doc[doc.combinacion.isin(uk[uk == 1].index)]
    ex = excl.groupby("usuario").agg(combinaciones_exclusivas=("combinacion", "nunique"), docs_exclusivos=("doc_id", "size"))
    users = pd.DataFrame(index=sorted(doc.usuario.unique()))
    out = users.join(pdist[["distancia_pares", "n_pares"]]).join(ex).fillna({"combinaciones_exclusivas": 0, "docs_exclusivos": 0})
    out["distancia_pares"] = out.distancia_pares.round(4)
    out["n_pares"] = out.n_pares.astype("Int64")
    return out.reset_index(names="usuario").astype({"combinaciones_exclusivas": int, "docs_exclusivos": int})


def tabla_laboratorio() -> pd.DataFrame:
    f3 = read_metrics("fase3_metricas")
    elegido = f3["decision"]["metodo_elegido"]
    kc = pd.DataFrame(f3["casos_conocidos"])
    rows = []
    for metodo, v in f3["leaderboard"].items():
        k = kc[kc.metodo == metodo].set_index("grupo")[["R@100", "R@500", "R@1000"]].to_dict("index")
        rows.append({"metodo": metodo, "nombre": v["metodo_nombre"], "pr_auc": v["PR-AUC"], "pr_auc_sd": v["PR-AUC_sd"],
                     "p_at_50": v["P@50"], "p_at_100": v["P@100"], "p_at_500": v["P@500"],
                     "r_at_50": v["R@50"], "r_at_100": v["R@100"], "r_at_500": v["R@500"], "roc_auc": v["ROC-AUC"],
                     "segundos": v["segundos"], "explicabilidad": int(v["explicabilidad"]) if v.get("explicabilidad") == v.get("explicabilidad") else None,
                     "docs_para_90": None, "elegido": metodo == elegido,
                     "recall_por_tipo": json.dumps(f3["recall_por_tipo"].get(metodo, {})), "casos_conocidos": json.dumps(k)})
    lab = pd.DataFrame(rows)
    sens = f3.get("sensibilidad", {})
    nombre_a_metodo = dict(zip(lab.nombre, lab.metodo))
    for nombre, s in sens.items():
        if nombre in nombre_a_metodo:
            lab.loc[lab.metodo == nombre_a_metodo[nombre], "docs_para_90"] = s["docs_para_90"]
    return lab


def tabla_metricas() -> pd.DataFrame:
    rows = []
    for k in ("fase1_metricas", "fase2_metricas", "fase3_metricas"):
        p = config.DOCS_GENERATED / f"{k}.json"
        if p.exists():
            rows.append({"clave": k.replace("_metricas", ""), "valor": p.read_text(encoding="utf-8")})
    return pd.DataFrame(rows)


def reglas_iniciales() -> list[dict]:
    from .rules_engine import load_rules
    out = []
    for r in load_rules("reglas_socio_ajustadas.json"):
        definicion = {k: r.get(k, {} if k in ("lado_a", "lado_b", "filtros") else []) for k in
                      ("lado_a", "lado_b", "filtros", "excepciones")}
        out.append({"id": r["id"], "nombre": r["nombre"], "riesgo": r.get("riesgo"), "tipo": r["tipo"],
                    "definicion": json.dumps(definicion, ensure_ascii=False), "severidad": r.get("severidad", "media"),
                    "activa": bool(r.get("activa", True)), "origen": "socio", "fuente": r.get("fuente"),
                    "nota": " ".join(x for x in (r.get("ajuste"), r.get("nota")) if x) or None})
    return out
