"""El grafo contable (Fase 2).

Vistas de grafo que se construyen a partir de las partidas limpias:

1. **Co-ocurrencia de cuentas** (no dirigido): nodo = cuenta; arista = las dos cuentas aparecen en el
   mismo documento. Pesos: documentos, monto y PMI (qué tanto más juntas aparecen de lo esperado por azar).
2. **Flujo del dinero** (dirigido): arista cargo → abono. En documentos de 3 partidas el monto se reparte
   proporcionalmente: m(i→j) = cargo_i × abono_j / total_documento.
3. **Bipartito usuario–cuenta** y **usuario–combinación**: qué cuentas / combinaciones usa cada usuario.
4. **Heterogéneo documento–cuenta–usuario–sociedad**: para explicar un documento con su vecindario.

Análisis: comunidades (Louvain y Leiden), centralidad, aristas raras y documentos que cruzan comunidades.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

# ---------------------------------------------------------------------------
# 1. Co-ocurrencia
# ---------------------------------------------------------------------------


def doc_account_pairs(ln: pd.DataFrame) -> pd.DataFrame:
    """Pares (cuenta_a < cuenta_b) por documento, una fila por par y documento."""
    acc = ln[["doc_id", "cuenta"]].drop_duplicates()
    pairs = acc.merge(acc, on="doc_id", suffixes=("_a", "_b"))
    return pairs[pairs.cuenta_a < pairs.cuenta_b].reset_index(drop=True)


def cooccurrence_graph(ln: pd.DataFrame, doc: pd.DataFrame, cuentas: pd.DataFrame) -> nx.Graph:
    n_docs = doc.shape[0]
    monto = doc.set_index("doc_id").monto_mxn
    acc_docs = ln[["doc_id", "cuenta"]].drop_duplicates()
    node_docs = acc_docs.groupby("cuenta").doc_id.nunique()
    node_monto = ln.groupby("cuenta").importe_abs_mxn.sum()
    pairs = doc_account_pairs(ln)
    pairs["monto"] = pairs.doc_id.map(monto)
    e = pairs.groupby(["cuenta_a", "cuenta_b"]).agg(docs=("doc_id", "size"), monto=("monto", "sum")).reset_index()
    pa = e.cuenta_a.map(node_docs) / n_docs
    pb = e.cuenta_b.map(node_docs) / n_docs
    e["pmi"] = np.log((e.docs / n_docs) / (pa * pb))
    e["log_docs"] = np.log1p(e.docs)

    G = nx.Graph()
    cat = cuentas.set_index("cuenta")
    for c in node_docs.index:
        G.add_node(c, desc=cat.at[c, "cuenta_desc"], rubro=cat.at[c, "rubro"], grupo=cat.at[c, "grupo_analisis"],
                   docs=int(node_docs[c]), monto=float(node_monto.get(c, 0.0)))
    for r in e.itertuples(index=False):
        G.add_edge(r.cuenta_a, r.cuenta_b, docs=int(r.docs), monto=float(r.monto), pmi=float(r.pmi),
                   log_docs=float(r.log_docs))
    return G


def edges_df(G: nx.Graph) -> pd.DataFrame:
    rows = [{"cuenta_a": a, "cuenta_b": b, **d} for a, b, d in G.edges(data=True)]
    df = pd.DataFrame(rows)
    df["desc_a"] = df.cuenta_a.map(nx.get_node_attributes(G, "desc"))
    df["desc_b"] = df.cuenta_b.map(nx.get_node_attributes(G, "desc"))
    return df


# ---------------------------------------------------------------------------
# 2. Flujo del dinero (dirigido)
# ---------------------------------------------------------------------------


def flow_edges(ln: pd.DataFrame) -> pd.DataFrame:
    """Aristas cargo → abono con monto repartido proporcionalmente dentro de cada documento."""
    deb = ln.loc[ln.dh == "S", ["doc_id", "cuenta", "cargo_mxn"]].rename(columns={"cuenta": "origen_cargo"})
    cre = ln.loc[ln.dh == "H", ["doc_id", "cuenta", "abono_mxn"]].rename(columns={"cuenta": "destino_abono"})
    tot = deb.groupby("doc_id").cargo_mxn.sum().rename("total")
    f = deb.merge(cre, on="doc_id").merge(tot, on="doc_id")
    f["monto"] = f.cargo_mxn * f.abono_mxn / f.total
    return f.groupby(["origen_cargo", "destino_abono"]).agg(docs=("doc_id", "nunique"), monto=("monto", "sum")).reset_index()


def flow_graph(ln: pd.DataFrame, cuentas: pd.DataFrame) -> nx.DiGraph:
    fe = flow_edges(ln)
    D = nx.DiGraph()
    cat = cuentas.set_index("cuenta")
    for c in set(fe.origen_cargo) | set(fe.destino_abono):
        D.add_node(c, desc=cat.at[c, "cuenta_desc"], grupo=cat.at[c, "grupo_analisis"])
    for r in fe.itertuples(index=False):
        D.add_edge(r.origen_cargo, r.destino_abono, docs=int(r.docs), monto=float(r.monto))
    return D


def group_flow_matrix(ln: pd.DataFrame) -> pd.DataFrame:
    """Matriz grupo de cargo × grupo de abono (monto MXN). Lectura: 'el dinero sale de la fila hacia la columna'."""
    fe = flow_edges(ln)
    g = ln.drop_duplicates("cuenta").set_index("cuenta").grupo_analisis
    fe["g_cargo"] = fe.origen_cargo.map(g)
    fe["g_abono"] = fe.destino_abono.map(g)
    return fe.pivot_table(index="g_cargo", columns="g_abono", values="monto", aggfunc="sum", fill_value=0.0)


# ---------------------------------------------------------------------------
# 3. Bipartitos usuario–cuenta y usuario–combinación
# ---------------------------------------------------------------------------


def user_account_matrix(ln: pd.DataFrame) -> pd.DataFrame:
    """Documentos por usuario (filas) y cuenta (columnas)."""
    return pd.crosstab(ln.drop_duplicates(["doc_id", "cuenta"]).usuario, ln.drop_duplicates(["doc_id", "cuenta"]).cuenta)


def bipartite_graph(doc: pd.DataFrame, ln: pd.DataFrame, kind: str = "cuenta") -> nx.Graph:
    """kind='cuenta' (usuario–cuenta) o 'combinacion' (usuario–combinación)."""
    B = nx.Graph()
    if kind == "cuenta":
        w = ln.drop_duplicates(["doc_id", "cuenta"]).groupby(["usuario", "cuenta"]).size()
    else:
        w = doc.groupby(["usuario", "combinacion"]).size()
    for (u, x), n in w.items():
        B.add_node(("U", u), tipo="usuario")
        B.add_node((kind[0].upper(), x), tipo=kind)
        B.add_edge(("U", u), (kind[0].upper(), x), docs=int(n))
    return B


def peer_distance(doc: pd.DataFrame, ln: pd.DataFrame, tipos: tuple = ("Persona",)) -> pd.DataFrame:
    """Distancia coseno del perfil de cuentas de cada usuario al centroide de sus pares (misma área).

    0 = se comporta igual que su área; 1 = no comparte ninguna cuenta con sus pares.
    Solo se calcula para usuarios del tipo indicado (por defecto Persona): las interfaces del área
    "Sistemas" hacen tareas distintas por diseño y no son pares entre sí. Si el usuario no tiene pares
    en su área, la distancia es NaN.
    """
    M = user_account_matrix(ln)
    P = M.div(M.sum(axis=1), axis=0)                         # perfil normalizado (fracción de documentos por cuenta)
    info = doc.drop_duplicates("usuario").set_index("usuario")[["area", "tipo_usuario"]].reindex(P.index)
    info = info[info.tipo_usuario.isin(tipos)]
    out = []
    for a, users in info.groupby("area").groups.items():
        users = list(users)
        for u in users:
            peers = [p for p in users if p != u]
            if not peers:
                out.append((u, a, np.nan, 0))
                continue
            c = P.loc[peers].mean()
            x = P.loc[u]
            cos = float(x @ c / (np.linalg.norm(x) * np.linalg.norm(c)))
            out.append((u, a, 1 - cos, len(peers)))
    return (pd.DataFrame(out, columns=["usuario", "area", "distancia_pares", "n_pares"])
            .sort_values("distancia_pares", ascending=False).reset_index(drop=True))


# ---------------------------------------------------------------------------
# 4. Grafo heterogéneo (explicaciones)
# ---------------------------------------------------------------------------


def hetero_graph(doc: pd.DataFrame, ln: pd.DataFrame) -> nx.MultiGraph:
    """Documento–cuenta (por partida, con D/H), documento–usuario, documento–sociedad."""
    H = nx.MultiGraph()
    for r in doc[["doc_id", "usuario", "sociedad", "pais"]].itertuples(index=False):
        H.add_node(("D", r.doc_id), tipo="documento")
        H.add_node(("U", r.usuario), tipo="usuario")
        H.add_node(("S", r.sociedad), tipo="sociedad", pais=r.pais)
        H.add_edge(("D", r.doc_id), ("U", r.usuario), rel="capturado_por")
        H.add_edge(("D", r.doc_id), ("S", r.sociedad), rel="pertenece_a")
    for r in ln[["doc_id", "cuenta", "dh", "importe_mxn"]].itertuples(index=False):
        H.add_node(("C", r.cuenta), tipo="cuenta")
        H.add_edge(("D", r.doc_id), ("C", r.cuenta), rel="cargo" if r.dh == "S" else "abono", monto=float(r.importe_mxn))
    return H


def doc_subgraph(doc_id: str, doc: pd.DataFrame, ln: pd.DataFrame) -> nx.Graph:
    """Subgrafo de explicación de un documento: sus cuentas, su usuario y su sociedad."""
    d = doc.set_index("doc_id").loc[doc_id]
    G = nx.Graph()
    G.add_node(doc_id, tipo="documento")
    G.add_node(d.usuario, tipo="usuario")
    G.add_node(d.sociedad, tipo="sociedad")
    G.add_edge(doc_id, d.usuario, rel="capturado_por")
    G.add_edge(doc_id, d.sociedad, rel="pertenece_a")
    for r in ln[ln.doc_id == doc_id].itertuples(index=False):
        G.add_node(r.cuenta, tipo="cuenta", desc=r.cuenta_desc)
        G.add_edge(doc_id, r.cuenta, rel="cargo" if r.dh == "S" else "abono", monto=float(r.importe_mxn))
    return G


# ---------------------------------------------------------------------------
# Comunidades
# ---------------------------------------------------------------------------


def louvain(G: nx.Graph, weight: str = "docs", resolution: float = 1.0, seed: int = 42) -> dict:
    comms = nx.community.louvain_communities(G, weight=weight, resolution=resolution, seed=seed)
    return _relabel({n: i for i, c in enumerate(comms) for n in c}, G, weight)


def leiden(G: nx.Graph, weight: str = "docs", resolution: float = 1.0, seed: int = 42) -> dict:
    import igraph as ig
    import leidenalg as la
    nodes = list(G.nodes())
    idx = {n: i for i, n in enumerate(nodes)}
    g = ig.Graph(n=len(nodes), edges=[(idx[a], idx[b]) for a, b in G.edges()])
    g.es["weight"] = [G[a][b][weight] for a, b in G.edges()]
    part = la.find_partition(g, la.RBConfigurationVertexPartition, weights="weight",
                             resolution_parameter=resolution, seed=seed)
    return _relabel({nodes[v]: cid for cid, comm in enumerate(part) for v in comm}, G, weight)


def _relabel(memb: dict, G: nx.Graph, weight: str) -> dict:
    """Renumera comunidades por tamaño (peso total) descendente para que los ids sean estables."""
    strength = dict(G.degree(weight=weight))
    tot = pd.Series(strength).groupby(pd.Series(memb)).sum().sort_values(ascending=False)
    order = {old: new for new, old in enumerate(tot.index)}
    return {n: order[c] for n, c in memb.items()}


def modularity(G: nx.Graph, memb: dict, weight: str = "docs", resolution: float = 1.0) -> float:
    comms = pd.Series(memb).groupby(pd.Series(memb)).groups
    return nx.community.modularity(G, [set(v) for v in comms.values()], weight=weight, resolution=resolution)


def community_sweep(G: nx.Graph, resolutions=(0.5, 0.75, 1.0, 1.25, 1.5, 2.0), seeds=range(10),
                    weight: str = "docs") -> pd.DataFrame:
    """Para cada algoritmo y resolución: nº de comunidades, modularidad y estabilidad (ARI medio entre semillas)."""
    rows = []
    for alg, fn in (("Louvain", louvain), ("Leiden", leiden)):
        for res in resolutions:
            runs = [fn(G, weight=weight, resolution=res, seed=s) for s in seeds]
            nodes = list(G.nodes())
            labs = [[r[n] for n in nodes] for r in runs]
            aris = [adjusted_rand_score(a, b) for a, b in itertools.combinations(labs, 2)]
            rows.append({"algoritmo": alg, "resolucion": res,
                         "n_comunidades": float(np.mean([len(set(l)) for l in labs])),
                         "modularidad": float(np.mean([modularity(G, r, weight) for r in runs])),
                         "estabilidad_ari": float(np.mean(aris)) if aris else 1.0})
    return pd.DataFrame(rows)


def compare_partitions(a: dict, b: dict) -> dict:
    nodes = list(a)
    la, lb = [a[n] for n in nodes], [b[n] for n in nodes]
    return {"ARI": adjusted_rand_score(la, lb), "NMI": normalized_mutual_info_score(la, lb)}


# Firmas contables para nombrar comunidades automáticamente (por palabras en la descripción de sus cuentas).
FIRMAS_CICLO = [
    ("Ventas y cobranza", ["Ventas", "Clientes", "Ingresos por servicios", "IVA trasladado"]),
    ("Compras y pagos a proveedores", ["Proveedores", "IVA pendiente", "Honorarios", "Fletes", "Mantenimiento", "Viáticos"]),
    ("Inventarios y costo de ventas", ["Inventario", "Costo de ventas", "Mercancía recibida"]),
    ("Provisiones (gastos acumulados y nómina)", ["Provisión", "Sueldos", "Acreedores diversos", "bonos"]),
    ("Depreciación del activo fijo", ["Depreciación"]),
    ("Incobrables", ["incobrables"]),
    ("Tesorería e intereses", ["Inversiones temporales", "intereses", "Comisiones bancarias"]),
    ("Impuestos (IVA)", ["IVA acreditable", "IVA pendiente"]),
]


def name_community(descs: list[str]) -> str:
    text = " | ".join(descs).lower()
    # Desempate: primero nº absoluto de palabras clave encontradas, luego la fracción.
    scores = [(sum(k.lower() in text for k in kws), sum(k.lower() in text for k in kws) / len(kws), name)
              for name, kws in FIRMAS_CICLO]
    best = max(scores, key=lambda t: (t[0], t[1]))
    return best[2] if best[0] > 0 else "Sin firma"


@dataclass
class CommunityReport:
    resumen: pd.DataFrame
    miembros: pd.DataFrame


def community_report(G: nx.Graph, memb: dict, doc: pd.DataFrame, ln: pd.DataFrame) -> CommunityReport:
    strength = dict(G.degree(weight="docs"))
    mem = pd.DataFrame({"cuenta": list(memb), "comunidad": list(memb.values())})
    mem["desc"] = mem.cuenta.map(nx.get_node_attributes(G, "desc"))
    mem["grupo"] = mem.cuenta.map(nx.get_node_attributes(G, "grupo"))
    mem["docs"] = mem.cuenta.map(nx.get_node_attributes(G, "docs"))
    mem["fuerza"] = mem.cuenta.map(strength)
    # coeficiente de participación: 1 − Σ_c (k_ic / k_i)^2 → qué tanto conecta comunidades distintas
    part = {}
    for n in G.nodes():
        k = strength[n] or 1
        by = pd.Series({nb: G[n][nb]["docs"] for nb in G[n]}).groupby(lambda x: memb[x]).sum()
        part[n] = 1 - float(((by / k) ** 2).sum())
    mem["participacion"] = mem.cuenta.map(part)
    rows = []
    acc_comm = ln[["doc_id", "cuenta"]].drop_duplicates().assign(comunidad=lambda x: x.cuenta.map(memb))
    ncom = acc_comm.groupby("doc_id").comunidad.nunique()
    for cid, g in mem.groupby("comunidad"):
        g = g.sort_values("fuerza", ascending=False)
        docs_c = acc_comm[acc_comm.comunidad == cid].doc_id.unique()
        dsub = doc[doc.doc_id.isin(docs_c)]
        intra = ncom.reindex(docs_c).eq(1).sum()
        rows.append({"comunidad": cid, "nombre": name_community(g.desc.tolist()), "n_cuentas": len(g),
                     "cuentas_principales": "; ".join(g.desc.head(5)), "grupos": ", ".join(sorted(g.grupo.unique())),
                     "documentos": len(docs_c), "docs_solo_esta_comunidad": int(intra),
                     "tipos_doc_top": ", ".join(dsub.tipo_doc.value_counts().head(3).index),
                     "monto_mxn": float(dsub.monto_mxn.sum())})
    return CommunityReport(pd.DataFrame(rows), mem.sort_values(["comunidad", "fuerza"], ascending=[True, False]))


def crossing_docs(ln: pd.DataFrame, memb: dict) -> pd.Series:
    """Número de comunidades distintas que toca cada documento."""
    a = ln[["doc_id", "cuenta"]].drop_duplicates()
    return a.assign(c=a.cuenta.map(memb)).groupby("doc_id").c.nunique()


# ---------------------------------------------------------------------------
# Centralidad
# ---------------------------------------------------------------------------


def centrality(G: nx.Graph, D: nx.DiGraph | None = None) -> pd.DataFrame:
    dist = {(a, b): 1.0 / d["docs"] for a, b, d in G.edges(data=True)}
    nx.set_edge_attributes(G, dist, "dist")
    c = pd.DataFrame({
        "desc": nx.get_node_attributes(G, "desc"), "grupo": nx.get_node_attributes(G, "grupo"),
        "grado": dict(G.degree()), "fuerza_docs": dict(G.degree(weight="docs")),
        "intermediacion": nx.betweenness_centrality(G, weight="dist", normalized=True),
        # PageRank en lugar de eigenvector: el grafo tiene 2 componentes (la depreciación queda aislada)
        # y el eigenvector no está bien definido en grafos desconectados.
        "pagerank": nx.pagerank(G, weight="docs"),
    })
    if D is not None:
        c["pagerank_flujo"] = pd.Series(nx.pagerank(D, weight="monto"))
        c["monto_cargos"] = pd.Series(dict(D.out_degree(weight="monto")))
        c["monto_abonos"] = pd.Series(dict(D.in_degree(weight="monto")))
    return c.sort_values("fuerza_docs", ascending=False)


# ---------------------------------------------------------------------------
# Layout por comunidades (para dibujar el grafo legible)
# ---------------------------------------------------------------------------


def community_layout(G: nx.Graph, memb: dict, seed: int = 42, spread: float = 3.2, inner: float = 1.0) -> dict:
    """Coloca cada comunidad en su propia zona (layout del grafo cociente) y sus cuentas alrededor.

    El tamaño de la zona crece con el número de cuentas para que las etiquetas no se encimen.
    """
    comms = pd.Series(memb).groupby(pd.Series(memb)).groups
    Q = nx.Graph()
    for c in comms:
        Q.add_node(c)
    for a, b, d in G.edges(data=True):
        ca, cb = memb[a], memb[b]
        if ca != cb:
            w = Q[ca][cb]["w"] + d["docs"] if Q.has_edge(ca, cb) else d["docs"]
            Q.add_edge(ca, cb, w=w)
    # Las comunidades conectadas se acomodan con Kamada-Kawai; las aisladas (p. ej. depreciación) se alinean a la derecha.
    parts = sorted(nx.connected_components(Q), key=len, reverse=True)
    main = Q.subgraph(parts[0])
    centers = dict(nx.kamada_kawai_layout(main, scale=spread)) if main.number_of_nodes() > 1 else {next(iter(parts[0])): np.zeros(2)}
    xmax = max(v[0] for v in centers.values())
    for i, comp in enumerate(parts[1:]):
        for j, c in enumerate(comp):
            centers[c] = np.array([xmax + 1.6, spread * (0.8 - 0.9 * (i + j))])
    pos = {}
    for c, nodes in comms.items():
        sub = G.subgraph(nodes)
        r = inner * (0.35 + 0.16 * np.sqrt(len(nodes)))
        p = nx.circular_layout(sub, scale=r) if len(nodes) <= 3 else nx.kamada_kawai_layout(sub, scale=r)
        for n, xy in p.items():
            pos[n] = np.asarray(centers[c]) + xy
    return pos
