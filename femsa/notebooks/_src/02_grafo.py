# %% [markdown]
# # 02 · El grafo contable
#
# **Fase 2 de LedgerGraph.** Convertimos el libro mayor en un **grafo**: cada cuenta es un punto
# (nodo) y dos cuentas se unen con una línea (arista) cuando aparecen en el mismo asiento.
#
# *Analogía:* piensa en una red social de cuentas. "Clientes" y "Ventas" son mejores amigas porque
# aparecen juntas miles de veces; si un día "Caja general" aparece del brazo de "Ventas" sin pasar
# por "Clientes", eso es una amistad rara que vale la pena revisar.
#
# Vistas que construimos:
# 1. **Co-ocurrencia de cuentas** (no dirigido) con peso por documentos, monto y PMI.
# 2. **Flujo del dinero** (dirigido, cargo → abono).
# 3. **Bipartitos** usuario–cuenta y usuario–combinación.
# 4. **Heterogéneo** documento–cuenta–usuario–sociedad (para explicar un documento).
#
# Y analizamos: comunidades (Louvain y Leiden) = **ciclos contables**, centralidad, aristas raras y
# documentos que cruzan comunidades. Requiere haber corrido `01_exploracion`.

# %%
import sys
from pathlib import Path

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pipeline").is_dir())
sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from pipeline import config, reporting, viz
from pipeline import graph as gr
from pipeline import rules_engine as reng
from pipeline.build import load_master
from pipeline.known_cases import label_known

pd.set_option("display.max_columns", 30); pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 90)
m = load_master()
ln, doc, cuentas = m["lineas"], m["documentos"], m["cuentas"]
print(f"{len(doc):,} documentos · {ln.cuenta.nunique()} cuentas con movimiento")

# %% [markdown]
# ## 1. Grafo de co-ocurrencia de cuentas
# Peso de una arista *a–b*:
# - `docs`: número de documentos donde aparecen juntas;
# - `monto`: suma del monto de esos documentos;
# - `pmi` (información mutua puntual) = log[ P(a,b) / (P(a)·P(b)) ]. PMI > 0: aparecen juntas más de lo que
#   esperaríamos por azar (relación contable real); PMI < 0: aparecen juntas menos de lo esperado.

# %%
G = gr.cooccurrence_graph(ln, doc, cuentas)
comp = sorted(nx.connected_components(G), key=len, reverse=True)
stats_g = {"nodos": G.number_of_nodes(), "aristas": G.number_of_edges(), "densidad": round(nx.density(G), 4),
           "componentes": len(comp), "componente_menor": sorted(G.nodes[n]["desc"] for n in comp[-1])}
print(stats_g)
E = gr.edges_df(G)
E.sort_values("docs", ascending=False).head(10)[["desc_a", "desc_b", "docs", "monto", "pmi"]]

# %% [markdown]
# ## 2. Comunidades: ¿el grafo descubre los ciclos contables solo?
# Un algoritmo de comunidades agrupa nodos que están más conectados entre sí que con el resto.
# **Louvain** y **Leiden** maximizan la *modularidad* (qué tanto peso queda dentro de los grupos vs lo
# esperado al azar). Leiden corrige un defecto de Louvain (comunidades internamente desconectadas).
#
# Barrimos la resolución (más alta = comunidades más chicas) y dos esquemas de peso, y medimos la
# **estabilidad** como el ARI promedio entre 10 semillas (1 = siempre la misma partición).

# %%
sweep = pd.concat([gr.community_sweep(G, weight=w).assign(peso=w) for w in ("docs", "log_docs")], ignore_index=True)
display(sweep.round(3))
best = sweep.sort_values(["modularidad", "estabilidad_ari"], ascending=False).iloc[0]
print("Mejor configuración:", best.to_dict())

# %%
PESO, RES = "docs", 1.0
memb_lv = gr.louvain(G, weight=PESO, resolution=RES, seed=config.SEED)
memb_ld = gr.leiden(G, weight=PESO, resolution=RES, seed=config.SEED)
cmp = gr.compare_partitions(memb_lv, memb_ld)
print(f"Louvain vs Leiden (peso={PESO}, resolución={RES}): ARI={cmp['ARI']:.3f}  NMI={cmp['NMI']:.3f}")
print(f"Modularidad Louvain={gr.modularity(G, memb_lv):.3f} · Leiden={gr.modularity(G, memb_ld):.3f}")
memb = memb_ld   # usamos Leiden (garantiza comunidades conexas); aquí coincide con Louvain
rep = gr.community_report(G, memb, doc, ln)
display(rep.resumen)

# %% [markdown]
# ### Interpretación contable de cada comunidad
# El nombre de cada comunidad se asigna automáticamente comparando las descripciones de sus cuentas
# contra firmas de ciclos contables (`pipeline/graph.py::FIRMAS_CICLO`). La lectura contable:
#
# - **Ventas y cobranza**: cliente (cargo) contra venta e IVA trasladado (abono) y la cobranza que llega a
#   bancos. Aquí vive la factura normal que la regla R4 literal marcaba por error.
# - **Compras y pagos a proveedores**: gasto o activo + IVA pendiente de acreditar contra proveedor, y el pago
#   desde la cuenta pagadora. El activo fijo comprado cae aquí porque se compra por la vía normal de proveedores.
# - **Inventarios y costo de ventas**: entrada de mercancía (GR/IR), salida a costo de ventas y mermas.
# - **Provisiones**: creación y cancelación de provisiones (fletes, honorarios, bonos) contra acreedores y gasto.
#   Es la comunidad con más cuentas "puente" (participación alta): justo donde viven las reglas R4/R5.
# - **Tesorería e intereses**, **Depreciación** e **Incobrables**: ciclos pequeños y muy cerrados.
#
# Que el algoritmo, **sin saber nada de contabilidad**, recupere estos ciclos es la validación de que el
# grafo captura el "flujo normal de la transacción" del que habla el socio.

# %%
display(rep.miembros[["comunidad", "cuenta", "desc", "grupo", "docs", "fuerza", "participacion"]])

# %% [markdown]
# ## 3. Mapa del grafo
# Color = comunidad · grosor = log(documentos) · **línea punteada roja = arista rara (≤ 10 documentos)**.

# %%
RARA = 10
nombres = rep.resumen.set_index("comunidad").nombre.to_dict()
pos = gr.community_layout(G, memb, seed=config.SEED)
fig, ax = plt.subplots(figsize=(15, 11))
normales = [(a, b) for a, b, d in G.edges(data=True) if d["docs"] > RARA]
raras = [(a, b) for a, b, d in G.edges(data=True) if d["docs"] <= RARA]
nx.draw_networkx_edges(G, pos, edgelist=normales, width=[0.3 + 0.4 * G[a][b]["log_docs"] for a, b in normales],
                       edge_color=viz.NEUTRO, alpha=0.55, ax=ax)
nx.draw_networkx_edges(G, pos, edgelist=raras, width=1.1, style="dashed", edge_color=viz.ESTADO["critico"], alpha=0.75, ax=ax)
for cid in sorted(set(memb.values())):
    nodes = [n for n in G if memb[n] == cid]
    nx.draw_networkx_nodes(G, pos, nodelist=nodes, node_color=viz.CATEGORICA[cid % 8],
                           node_size=[60 + 6 * np.sqrt(G.nodes[n]["docs"]) for n in nodes],
                           edgecolors=viz.SUPERFICIE, linewidths=1.5, ax=ax)
for n, (x, y) in pos.items():
    ax.text(x, y - 0.13, G.nodes[n]["desc"][:26], fontsize=7, ha="center", va="top", color=viz.TEXTO,
            bbox=dict(boxstyle="round,pad=0.1", fc=viz.SUPERFICIE, ec="none", alpha=0.75))
from matplotlib.lines import Line2D
handles = [Line2D([0], [0], marker="o", ls="", markersize=9, markerfacecolor=viz.CATEGORICA[c % 8], markeredgecolor="none",
                  label=f"{c}: {nombres[c]}") for c in sorted(nombres)]
handles += [Line2D([0], [0], color=viz.ESTADO["critico"], ls="--", lw=1.2, label=f"Arista rara (≤ {RARA} documentos)"),
            Line2D([0], [0], color=viz.NEUTRO, lw=2.5, label="Arista frecuente (grosor = log documentos)")]
ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=9)
ax.set_title(f"Grafo de co-ocurrencia de cuentas: {G.number_of_nodes()} cuentas, {G.number_of_edges()} aristas, "
             f"{len(raras)} raras (≤{RARA} docs)")
ax.axis("off")
viz.save(fig, "f2_grafo_cuentas_comunidades"); plt.show()

# %% [markdown]
# ## 4. Centralidad: ¿qué cuentas son el "centro" y cuáles son "puentes"?
# - **Fuerza**: suma de documentos de sus aristas (qué tanto se usa).
# - **Intermediación**: qué tan seguido está en el camino más corto entre otras dos cuentas (puente).
# - **PageRank**: importancia por estar conectada a cuentas importantes.
# - **PageRank del flujo**: lo mismo en el grafo dirigido cargo → abono ponderado por monto.

# %%
D = gr.flow_graph(ln, cuentas)
cent = gr.centrality(G, D)
cent["comunidad"] = cent.index.map(memb)
display(cent.head(12).round(4))

# %% [markdown]
# Las cuentas de **bancos**, **clientes** y **proveedores** son los grandes puentes: por ellas pasa el dinero entre
# ciclos. Por eso un asiento que toca bancos no es raro por sí mismo; lo raro es *con qué* lo toca.

# %% [markdown]
# ## 5. El flujo del dinero (grafo dirigido)
# Matriz por grupo de análisis: fila = grupo que recibe el **cargo**, columna = grupo que recibe el **abono**.
# En asientos de 3 partidas el monto se reparte proporcionalmente.

# %%
fm = gr.group_flow_matrix(ln)
fig, ax = plt.subplots(figsize=(9, 6))
from matplotlib.colors import LinearSegmentedColormap, LogNorm
cmap = LinearSegmentedColormap.from_list("seq", viz.SECUENCIAL)
vals = fm.replace(0, np.nan)
im = ax.imshow(vals.values, cmap=cmap, norm=LogNorm(vmin=max(1e4, np.nanmin(vals.values)), vmax=np.nanmax(vals.values)))
ax.set_xticks(range(fm.shape[1])); ax.set_xticklabels(fm.columns, rotation=45, ha="right")
ax.set_yticks(range(fm.shape[0])); ax.set_yticklabels(fm.index)
for i in range(fm.shape[0]):
    for j in range(fm.shape[1]):
        v = fm.values[i, j]
        if v > 0:
            ax.text(j, i, viz.fmt_mxn(v).replace("$", ""), ha="center", va="center", fontsize=7,
                    color="white" if v > np.nanmax(vals.values) / 30 else viz.TEXTO)
ax.set_xlabel("Abono (de dónde sale)"); ax.set_ylabel("Cargo (a dónde llega)")
ax.set_title("Flujo del dinero entre grupos de cuentas (MXN, escala log)"); ax.grid(False)
fig.colorbar(im, ax=ax, shrink=0.7)
viz.save(fig, "f2_flujo_grupos"); plt.show()
top_flujos = gr.flow_edges(ln).assign(
    origen=lambda x: x.origen_cargo.map(nx.get_node_attributes(G, "desc")),
    destino=lambda x: x.destino_abono.map(nx.get_node_attributes(G, "desc"))).sort_values("monto", ascending=False)
top_flujos.head(10)[["origen", "destino", "docs", "monto"]]

# %% [markdown]
# ## 6. Aristas raras: semillas de reglas nuevas
# Una arista con muy pocos documentos es una **relación entre cuentas que casi nunca ocurre**. Cada una es
# candidata a regla sugerida (Fase 4). Mostramos cuántos documentos, cuánto monto, quién la registró y si
# alguna regla del socio ya la cubre.

# %%
acc_docs = ln[["doc_id", "cuenta"]].drop_duplicates()
pares = gr.doc_account_pairs(ln)
rules_aj = reng.load_rules("reglas_socio_ajustadas.json")
hits = reng.evaluate_rules(rules_aj, ln, doc)
cubiertos = set(hits[hits.estado == "excepcion"].doc_id)
dmap = doc.set_index("doc_id")
r = E[E.docs <= RARA].copy()
info = []
for row in r.itertuples():
    ids = pares[(pares.cuenta_a == row.cuenta_a) & (pares.cuenta_b == row.cuenta_b)].doc_id
    info.append({"usuarios": ", ".join(dmap.loc[ids, "usuario"].value_counts().head(3).index),
                 "pct_cubierto_reglas": round(100 * np.mean([i in cubiertos for i in ids]), 1),
                 "sociedades": ", ".join(sorted(dmap.loc[ids, "sociedad"].unique()))})
r = pd.concat([r.reset_index(drop=True), pd.DataFrame(info)], axis=1).sort_values(["docs", "monto"], ascending=[True, False])
print(f"{len(r)} aristas raras de {len(E)} · {int(r.docs.sum())} apariciones · "
      f"{(r.pct_cubierto_reglas < 100).sum()} no están 100% cubiertas por las reglas ajustadas")
display(r[["desc_a", "desc_b", "docs", "monto", "pmi", "usuarios", "sociedades", "pct_cubierto_reglas"]].head(25))

# %% [markdown]
# ## 7. Documentos que cruzan comunidades
# Un asiento "normal" vive dentro de un solo ciclo. Si toca cuentas de dos ciclos distintos es un **puente**:
# a veces es normal (la cobranza que llega a la cuenta pagadora) y a veces es la anomalía.

# %%
cruce = gr.crossing_docs(ln, memb)
doc_c = doc.assign(n_comunidades=doc.doc_id.map(cruce))
dist_cruce = doc_c.n_comunidades.value_counts().sort_index()
print("Documentos por número de comunidades que tocan:", dist_cruce.to_dict())
combo_desc = ln.assign(t=ln.cuenta_desc.str.slice(0, 26) + ":" + ln.dh).groupby("doc_id").t.agg(lambda s: " | ".join(sorted(set(s))))
cruzan = doc_c[doc_c.n_comunidades > 1].assign(patron=lambda x: x.doc_id.map(combo_desc))
patrones = (cruzan.groupby("patron").agg(documentos=("doc_id", "size"), monto_mxn=("monto_mxn", "sum"),
                                         usuarios=("usuario", "nunique"), tipo_usuario=("tipo_usuario", lambda s: s.mode()[0]))
            .sort_values("documentos", ascending=False))
display(patrones.head(15))
kc = label_known(doc)
tasa_cruce = {"universo": round(100 * (doc_c.n_comunidades > 1).mean(), 2),
              "casos_conocidos": round(100 * doc_c[doc_c.doc_id.isin(kc.doc_id)].n_comunidades.gt(1).mean(), 2)}
print("% de documentos que cruzan comunidades:", tasa_cruce)

# %% [markdown]
# ## 8. Grafo bipartito usuario–cuenta: distancia a sus pares
# Cada usuario tiene un "perfil" (qué fracción de sus documentos toca cada cuenta). Lo comparamos con el perfil
# promedio de los demás usuarios **de su misma área** (similitud coseno). Distancia alta = se comporta distinto a
# sus compañeros. Solo para usuarios tipo Persona (las interfaces hacen tareas distintas por diseño).

# %%
B_uc = gr.bipartite_graph(doc, ln, "cuenta")
B_uk = gr.bipartite_graph(doc, ln, "combinacion")
print(f"Bipartito usuario–cuenta: {B_uc.number_of_nodes()} nodos, {B_uc.number_of_edges()} aristas")
print(f"Bipartito usuario–combinación: {B_uk.number_of_nodes()} nodos, {B_uk.number_of_edges()} aristas")
pares_df = gr.peer_distance(doc, ln)
display(pares_df.head(15).round(3))

fig, ax = plt.subplots(figsize=(8, 5))
top = pares_df.dropna().head(15).iloc[::-1]
known_users = set(kc.usuario)
colors = [viz.ESTADO["critico"] if u in known_users else viz.CATEGORICA[0] for u in top.usuario]
ax.barh(top.usuario + " · " + top.area, top.distancia_pares, color=colors, height=0.6)
for y, v in enumerate(top.distancia_pares):
    ax.text(v + 0.01, y, f"{v:.2f}", va="center", fontsize=8, color=viz.TEXTO_2)
ax.set_xlim(0, 1); ax.set_xlabel("Distancia coseno al perfil de su área (0 = igual, 1 = nada en común)")
ax.set_title("Usuarios que más se alejan de sus pares (rojo = caso conocido)")
viz.save(fig, "f2_distancia_pares"); plt.show()

# %%
# Combinaciones exclusivas: las usa un solo usuario
uk = doc.groupby("combinacion").usuario.nunique()
exclusivas = doc[doc.combinacion.isin(uk[uk == 1].index)]
excl_user = exclusivas.groupby("usuario").agg(docs=("doc_id", "size"), combinaciones=("combinacion", "nunique")).sort_values("docs", ascending=False)
print(f"{(uk == 1).sum()} combinaciones las usa un solo usuario ({len(exclusivas):,} documentos)")
excl_user.head(12)

# %% [markdown]
# ## 9. Grafo heterogéneo y subgrafo de explicación
# Documento–cuenta (cargo/abono), documento–usuario y documento–sociedad. Sirve para explicarle al auditor un
# documento con su vecindario. Ejemplo: un documento de FTREJO registrado después de su baja.

# %%
H = gr.hetero_graph(doc, ln)
tipos = pd.Series(nx.get_node_attributes(H, "tipo")).value_counts()
print("Nodos por tipo:", tipos.to_dict(), "· aristas:", H.number_of_edges())

ejemplo = kc[kc.usuario == "FTREJO"].doc_id.iloc[0]
S = gr.doc_subgraph(ejemplo, doc, ln)
fig, ax = plt.subplots(figsize=(8, 5))
p = nx.spring_layout(S, seed=config.SEED)
tcol = {"documento": viz.CATEGORICA[6], "usuario": viz.ESTADO["critico"], "sociedad": viz.CATEGORICA[2], "cuenta": viz.CATEGORICA[0]}
nx.draw_networkx_nodes(S, p, node_color=[tcol[S.nodes[n]["tipo"]] for n in S], node_size=900, edgecolors=viz.SUPERFICIE, ax=ax)
nx.draw_networkx_edges(S, p, edge_color=viz.NEUTRO, width=1.5, ax=ax)
nx.draw_networkx_labels(S, p, labels={n: S.nodes[n].get("desc", n) for n in S}, font_size=8, ax=ax)
nx.draw_networkx_edge_labels(S, p, edge_labels={(a, b): d["rel"] for a, b, d in S.edges(data=True)}, font_size=7, ax=ax)
ax.set_title(f"Subgrafo de explicación del documento {ejemplo}"); ax.axis("off")
viz.save(fig, "f2_subgrafo_ejemplo"); plt.show()

# %% [markdown]
# ## 10. Guardar resultados de la fase
# Las comunidades por cuenta se guardan en `data/processed/` (insumo de la Fase 3) y las tablas agregadas en
# `docs/generated/`.

# %%
comunidades = rep.miembros.assign(comunidad_nombre=lambda x: x.comunidad.map(nombres),
                                  comunidad_louvain=lambda x: x.cuenta.map(memb_lv))
comunidades.to_parquet(config.PROCESSED_DIR / "comunidades_cuentas.parquet", index=False)
E.assign(comunidad_a=E.cuenta_a.map(memb), comunidad_b=E.cuenta_b.map(memb)).to_parquet(
    config.PROCESSED_DIR / "aristas_cuentas.parquet", index=False)

metricas = {
    "grafo": stats_g, "config_comunidades": {"peso": PESO, "resolucion": RES},
    "louvain_vs_leiden": cmp, "modularidad": gr.modularity(G, memb),
    "n_comunidades": len(set(memb.values())), "comunidades": rep.resumen.set_index("comunidad")[["nombre", "n_cuentas", "documentos"]].to_dict("index"),
    "aristas_raras": int(len(r)), "umbral_arista_rara": RARA,
    "aristas_raras_no_cubiertas_100": int((r.pct_cubierto_reglas < 100).sum()),
    "docs_por_n_comunidades": {int(k): int(v) for k, v in dist_cruce.items()}, "pct_cruce": tasa_cruce,
    "top_distancia_pares": pares_df.dropna().head(8).set_index("usuario").distancia_pares.round(3).to_dict(),
    "combinaciones_exclusivas": int((uk == 1).sum()), "hetero_nodos": tipos.to_dict(), "hetero_aristas": H.number_of_edges(),
}
reporting.write_metrics("fase2_metricas", metricas)
reporting.write_md("fase2_grafo", [
    ("Barrido de comunidades (resolución × peso)", sweep.round(3)),
    ("Comunidades (Leiden, peso = documentos, resolución 1.0)", rep.resumen),
    ("Miembros y coeficiente de participación", rep.miembros.drop(columns=["grupo"]).round(3)),
    ("Centralidad", cent.reset_index(names="cuenta").round(4)),
    ("Aristas raras (≤ 10 documentos)", r[["desc_a", "desc_b", "docs", "monto", "pmi", "usuarios", "sociedades", "pct_cubierto_reglas"]].round(3)),
    ("Patrones que cruzan comunidades", patrones.head(20).reset_index()),
    ("Distancia de cada usuario a sus pares", pares_df.round(3)),
], title="Fase 2 · El grafo contable (agregados)")
print("Listo.")
