# %% [markdown]
# # 03 · Benchmark de algoritmos: "probamos varios y este es el mejor"
#
# **Fase 3 de LedgerGraph.** Comparamos 13 métodos para ordenar los 84,893 documentos del más al menos
# sospechoso, y elegimos uno con números.
#
# **Unidad de análisis:** el documento contable. **Vector de características:** 21 atributos, 9 del grafo
# (rareza de la combinación, rareza condicional al usuario y al tipo de documento, cuenta rara para el usuario,
# arista y flujo más raros, PMI mínimo, comunidades que cruza, distancia del usuario a sus pares) y 12 tabulares
# (monto, monto atípico para su combinación, rezago, manual, fin de semana, usuario de baja/genérico/sistema,
# post-corte, importe redondo, justo bajo umbral, nº de líneas).
#
# **¿Cómo evaluar sin etiquetas reales?** Tres verdades de referencia:
# 1. **Anomalías inyectadas** (7 tipos × 30 documentos) en copias del universo, con 15 semillas.
# 2. **Casos sospechosos conocidos** (10 usuarios, 219 documentos) sobre el universo original.
# 3. **Reglas del socio** como referencia (no como verdad).
#
# **Contra el sobreajuste:** semillas 0–4 = ajuste (hiperparámetros, pesos, ensamble); semillas 5–14 = reporte
# (nada se decide ahí); *leave-one-type-out* para medir generalización a tipos de anomalía no vistos.
# Los casos conocidos se excluyen del pool de evaluación de las inyecciones.

# %%
import sys
from pathlib import Path

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pipeline").is_dir())
sys.path.insert(0, str(ROOT))

import json
import pickle

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pipeline import config, reporting, viz
from pipeline.benchmark import OUT, main as correr_benchmark
from pipeline.doc_features import DESCRIPCION, FEATURES
from pipeline.inject import TIPOS
from pipeline.models import COMPONENTES, EXPLICABILIDAD, Contexto, explicar
from pipeline.build import load_master

pd.set_option("display.max_columns", 40); pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 80)

# RECALCULAR=True vuelve a correr todo el benchmark (~30–40 min). Con False usa los resultados guardados
# en outputs/benchmark/ si existen (y si no existen, lo corre igual).
RECALCULAR = False
if RECALCULAR or not (OUT / "reporte.parquet").exists() or json.loads((OUT / "meta.json").read_text())["rapido"]:
    correr_benchmark([])

meta = json.loads((OUT / "meta.json").read_text(encoding="utf-8"))
aj = pd.read_parquet(OUT / "ajuste.parquet")
res = pd.read_parquet(OUT / "reporte.parquet")
curvas = pd.read_parquet(OUT / "curvas_revision.parquet")
prs = pd.read_parquet(OUT / "curvas_pr.parquet")
loto = pd.read_parquet(OUT / "loto.parquet")
kc = pd.read_parquet(OUT / "casos_conocidos.parquet")
print(f"Benchmark: {len(meta['semillas_ajuste'])} semillas de ajuste, {len(meta['semillas_reporte'])} de reporte, "
      f"{meta['n_por_tipo']} documentos por tipo · {meta['minutos']} min")

# %% [markdown]
# ## 1. Características y tipos de anomalía

# %%
display(pd.DataFrame({"atributo": FEATURES, "descripcion": [DESCRIPCION[f] for f in FEATURES],
                      "origen": ["grafo"] * 9 + ["tabular"] * 12}))
from pipeline import inject as _inj
print(_inj.__doc__)

# %% [markdown]
# ## 2. Ajuste (solo semillas 0–4)
# Mejor configuración por método (PR-AUC promedio), pesos de LedgerGraph y miembros del ensamble.
#
# **Decisión de diseño sobre los pesos de LedgerGraph (ver tabla de ablación abajo).** Si el ajuste puede poner
# pesos en 0, "apaga" evidencias, incluida la regla del socio: sube el PR-AUC en inyecciones pero baja la detección
# de casos conocidos. Como Auditoría pidió que sus reglas **siempre** cuenten, fijamos un piso de 0.5: el ajuste
# solo calibra la importancia relativa. También probamos contar una evidencia solo si está en el 5% más extremo.
# Todas las variantes se ajustan con semillas 0–4 y se evalúan con las semillas 5–14 (`pipeline/ablation.py`).
#
# **Límite de la evaluación por inyección.** Algunas señales ya existen en el dato real sin etiqueta (394 asientos
# manuales en fin de semana, 114 con rezago > 30 días). Una inyección de ese tipo compite con esos documentos reales,
# que cuentan como "negativos": ningún método puede distinguirlos con 500 revisiones, y no es un error del método
# sino de la verdad de referencia. Por eso reportamos también los casos conocidos (sección 5).

# %%
tab_aj = aj.groupby(["metodo", "params"])["PR-AUC"].agg(["mean", "std"]).round(4).reset_index().sort_values(["metodo", "mean"], ascending=[True, False])
display(tab_aj)
pesos = {k: v for k, v in meta["pesos_ledgergraph"].items() if not k.startswith("_")}
display(pd.DataFrame({"componente": list(pesos), "descripcion": [COMPONENTES[c] for c in pesos], "peso": list(pesos.values())}))
print("Miembros del ensamble:", meta["miembros_ensamble"])
if not (OUT / "ablacion.parquet").exists() or RECALCULAR:
    from pipeline.ablation import main as correr_ablacion
    correr_ablacion()
ablacion = pd.read_parquet(OUT / "ablacion.parquet")
display(ablacion.round(3))

# %% [markdown]
# ## 3. Tabla de clasificación (semillas de reporte 5–14)
# Media ± desviación estándar entre semillas. Precision@k = de los k documentos mejor rankeados, ¿qué fracción
# es anomalía? Recall@k = de todas las anomalías, ¿qué fracción quedó en el top k? PR-AUC resume toda la curva
# (la métrica principal porque las anomalías son ~0.25% del universo). Explicabilidad: escala 1–5.

# %%
NOMBRES = {"reglas_literal": "Reglas del socio (literales)", "reglas_ajustadas": "Reglas del socio (con excepciones)",
           "sorpresa_grafo": "Sorpresa en el grafo", "isolation_forest": "Isolation Forest", "lof": "Local Outlier Factor",
           "hbos": "HBOS", "ecod": "ECOD", "autoencoder": "Autoencoder (MLP)", "node2vec_if": "Node2Vec + Isolation Forest",
           "cruce_comunidades": "Cruce de comunidades", "ledgergraph": "LedgerGraph (pesos iguales)",
           "ledgergraph_ajustado": "LedgerGraph (pesos ajustados)", "ensamble": "Ensamble (promedio de rangos)"}
cols = ["P@50", "P@100", "P@500", "R@50", "R@100", "R@500", "PR-AUC", "ROC-AUC", "segundos"]
g = res.groupby("metodo")[cols]
lb = g.mean().round(3)
sd = g.std().round(3)
lb_fmt = pd.DataFrame({c: lb[c].map("{:.3f}".format) + " ± " + sd[c].map("{:.3f}".format) for c in cols})
expl = {m: EXPLICABILIDAD.get(m.replace("_ajustado", ""), (None, ""))[0] for m in lb.index}
lb_fmt["explicabilidad"] = pd.Series(expl)
lb_fmt["docs_para_90%"] = res.groupby("metodo")["docs_para_90"].median().astype(int)
lb_fmt = lb_fmt.loc[lb.sort_values("PR-AUC", ascending=False).index]
lb_fmt.index = [NOMBRES.get(i, i) for i in lb_fmt.index]
display(lb_fmt)

# %% [markdown]
# ### Curvas precision–recall
# Una curva por método (promedio entre semillas de reporte, interpolada en recall). Arriba y a la derecha = mejor.

# %%
CLAVE = ["ledgergraph_ajustado", "autoencoder", "sorpresa_grafo", "ecod", "ensamble", "reglas_ajustadas"]
grid = np.linspace(0, 1, 101)
fig, ax = plt.subplots(figsize=(8, 5.2))
orden = list(lb.sort_values("PR-AUC", ascending=False).index)
otros = [m for m in orden if m not in CLAVE]
for mth in otros:
    sub = prs[prs.metodo == mth]
    ys = [s.sort_values("recall").precision.values for _, s in sub.groupby("semilla")]
    ax.plot(grid, np.mean(ys, axis=0), color=viz.NEUTRO, lw=1, alpha=0.8)
for i, mth in enumerate(CLAVE):
    sub = prs[prs.metodo == mth]
    ys = [s.sort_values("recall").precision.values for _, s in sub.groupby("semilla")]
    ax.plot(grid, np.mean(ys, axis=0), color=viz.CATEGORICA[i], lw=2, label=f"{NOMBRES[mth]} (PR-AUC {lb.loc[mth, 'PR-AUC']:.2f})")
ax.set_xlabel("Recall (fracción de anomalías encontradas)"); ax.set_ylabel("Precisión")
ax.set_ylim(0, 1.02); ax.legend(fontsize=8, loc="upper right")
ax.set_title("Curvas precision–recall (gris = resto de métodos)")
viz.save(fig, "f3_curvas_pr"); plt.show()

# %% [markdown]
# ### Recall por tipo de anomalía (top 500 documentos)
# ¿Qué tipo de anomalía encuentra cada método si el auditor revisa 500 documentos (0.6% del universo)?

# %%
tcols = [c for c in res.columns if c.startswith("recall_tipo::")]
heat = res.groupby("metodo")[tcols].mean()
heat.columns = [c.split("::")[1] for c in tcols]
heat = heat.loc[orden, TIPOS]
fig, ax = plt.subplots(figsize=(10, 6))
from matplotlib.colors import LinearSegmentedColormap
im = ax.imshow(heat.values, cmap=LinearSegmentedColormap.from_list("seq", viz.SECUENCIAL), vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(len(TIPOS))); ax.set_xticklabels([t.replace("_", " ") for t in TIPOS], rotation=30, ha="right")
ax.set_yticks(range(len(heat))); ax.set_yticklabels([NOMBRES[m] for m in heat.index])
for i in range(heat.shape[0]):
    for j in range(heat.shape[1]):
        v = heat.values[i, j]
        ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8, color="white" if v > 0.55 else viz.TEXTO)
ax.grid(False); fig.colorbar(im, ax=ax, shrink=0.7, label="recall@500")
ax.set_title("Recall por tipo de anomalía (método × tipo, top 500)")
viz.save(fig, "f3_heatmap_metodo_tipo"); plt.show()

# %% [markdown]
# ### Estabilidad entre semillas

# %%
fig, ax = plt.subplots(figsize=(8, 4.8))
data = [res[res.metodo == m]["PR-AUC"].values for m in orden]
bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.55, medianprops=dict(color=viz.TEXTO))
for patch, m in zip(bp["boxes"], orden):
    patch.set_facecolor(viz.CATEGORICA[CLAVE.index(m)] if m in CLAVE else viz.NEUTRO); patch.set_edgecolor(viz.SUPERFICIE)
ax.set_yticks(range(1, len(orden) + 1)); ax.set_yticklabels([NOMBRES[m] for m in orden]); ax.invert_yaxis()
ax.set_xlabel("PR-AUC por semilla de reporte"); ax.set_title(f"Estabilidad: PR-AUC en {len(meta['semillas_reporte'])} semillas")
viz.save(fig, "f3_estabilidad"); plt.show()

# %% [markdown]
# ## 4. ¿Generaliza a anomalías que no imaginamos? (leave-one-type-out)
# Para cada tipo: se re-ajustan los pesos de LedgerGraph **sin ese tipo** y se mide su recall@500 en ese tipo.
# Si "sin este tipo" queda cerca de "con todos", los pesos no están memorizando nuestras inyecciones.

# %%
lt = loto.groupby(["tipo", "pesos"])["recall@500"].mean().unstack().loc[TIPOS].round(3)
lt["perdida_por_no_verlo"] = (lt.pesos_con_todos - lt.pesos_sin_este_tipo).round(3)
display(lt)

# %% [markdown]
# ## 5. Casos sospechosos conocidos (universo original, sin inyección)
# Recall@k = fracción de los documentos de casos conocidos que aparecen en el top k. *Dados* = FTREJO, SAP_SOPORTE,
# RMORALESC; *descubiertos* = 7 usuarios encontrados en la Fase 1 con las reglas (por eso las reglas van favorecidas ahí).

# %%
kct = kc.pivot_table(index="metodo", columns="grupo", values=["R@100", "R@500", "R@1000"]).round(3)
kct = kct.loc[orden]
kct.index = [NOMBRES[m] for m in kct.index]
display(kct)

# %% [markdown]
# ## 6. Decisión
# Criterio (fijado antes de ver el reporte): el método con mayor PR-AUC **entre los de explicabilidad ≥ 4**;
# si una caja negra lo supera por más de 0.05 de PR-AUC se discute el intercambio.

# %%
lbm = lb.copy()
lbm["explicabilidad"] = pd.Series(expl)
explicables = lbm[lbm.explicabilidad >= 4].sort_values("PR-AUC", ascending=False)
elegido = explicables.index[0]
mejor_global = lbm.sort_values("PR-AUC", ascending=False).index[0]
base = "reglas_ajustadas"
kc_all = kc[kc.grupo == "todos"].set_index("metodo")
kc_dad = kc[kc.grupo == "dados"].set_index("metodo")
dec = {
    "metodo_elegido": elegido, "nombre": NOMBRES[elegido],
    "pr_auc": float(lb.loc[elegido, "PR-AUC"]), "pr_auc_sd": float(sd.loc[elegido, "PR-AUC"]),
    "p_at_100": float(lb.loc[elegido, "P@100"]), "r_at_500": float(lb.loc[elegido, "R@500"]),
    "mejor_global": mejor_global, "pr_auc_mejor_global": float(lb.loc[mejor_global, "PR-AUC"]),
    "pr_auc_reglas": float(lb.loc[base, "PR-AUC"]), "r_at_500_reglas": float(lb.loc[base, "R@500"]),
    "casos_conocidos_r500": float(kc_all.loc[elegido, "R@500"]), "casos_conocidos_r500_reglas": float(kc_all.loc[base, "R@500"]),
    "casos_dados_r500": float(kc_dad.loc[elegido, "R@500"]),
}
print(json.dumps(dec, ensure_ascii=False, indent=2))
print(f"\nElegimos **{NOMBRES[elegido]}**: PR-AUC {dec['pr_auc']:.3f} ± {dec['pr_auc_sd']:.3f} vs {dec['pr_auc_reglas']:.3f} "
      f"de las reglas del socio; recall@500 {dec['r_at_500']:.2f} vs {dec['r_at_500_reglas']:.2f}. "
      f"En casos conocidos encuentra {dec['casos_conocidos_r500']:.0%} en el top 500 (reglas: {dec['casos_conocidos_r500_reglas']:.0%}).")
if mejor_global != elegido:
    print(f"El mejor en PR-AUC sin importar explicabilidad es {NOMBRES[mejor_global]} ({dec['pr_auc_mejor_global']:.3f}).")

# %% [markdown]
# ## 7. Sensibilidad del umbral: ¿cuántos documentos tiene que revisar el auditor?
# Curva de esfuerzo: documentos revisados en el orden del score vs % de anomalías inyectadas capturadas. La línea
# punteada es el **muestreo aleatorio** (revisar el x% del universo captura en promedio el x% de las anomalías).

# %%
fig, ax = plt.subplots(figsize=(8.5, 5))
for i, mth in enumerate([elegido, "autoencoder", "ensamble", "reglas_ajustadas", "reglas_literal"]):
    if mth not in curvas.metodo.unique():
        continue
    sub = curvas[curvas.metodo == mth]
    xs = np.unique(np.geomspace(1, sub.revisados.max(), 200).astype(int))
    ys = np.mean([np.interp(xs, s.revisados, s.capturadas_pct) for _, s in sub.groupby("semilla")], axis=0)
    ax.plot(xs, ys, lw=2.2 if mth == elegido else 1.6, color=viz.CATEGORICA[i], label=NOMBRES[mth])
n_univ = curvas.revisados.max()
xs = np.geomspace(1, n_univ, 200)
ax.plot(xs, 100 * xs / n_univ, ls=":", color=viz.TEXTO_2, label="Muestreo aleatorio")
ax.set_xscale("log"); ax.set_xlabel("Documentos revisados (escala log)"); ax.set_ylabel("% de anomalías capturadas")
ax.axhline(90, color=viz.GRID, lw=1); ax.legend(fontsize=8, loc="upper left")
ax.set_title("Esfuerzo de revisión vs anomalías capturadas")
viz.save(fig, "f3_curva_esfuerzo"); plt.show()

sens = res[res.metodo.isin([elegido, "autoencoder", "reglas_ajustadas", "reglas_literal", "isolation_forest", "ensamble"])].groupby("metodo")[
    ["docs_para_50", "docs_para_80", "docs_para_90", "docs_para_95"]].median().astype(int)
sens["pct_universo_para_90"] = (100 * sens.docs_para_90 / n_univ).round(2)
sens.index = [NOMBRES[m] for m in sens.index]
display(sens)

# %% [markdown]
# ## 8. Explicabilidad en la práctica: top 10 del universo real
# Para cada documento, las evidencias que más aportan a su score. Puntos = peso × bits de sorpresa, donde
# bits = −log₂(fracción de documentos igual o más extremos). Esta es la explicación que verá el auditor en la app.

# %%
with open(OUT / "scores_universo.pkl", "rb") as f:
    su = pickle.load(f)
m = load_master()
ctx = Contexto(X=su["X"], ln=m["lineas"], doc=m["documentos"])
s_el = su["scores"][elegido]
top10 = s_el.sort_values(ascending=False).head(10)
dmap = m["documentos"].set_index("doc_id")
w_use = pesos if elegido == "ledgergraph_ajustado" else None
ej = pd.DataFrame([{"doc_id": i, "score": round(v, 1), "usuario": dmap.at[i, "usuario"], "sociedad": dmap.at[i, "sociedad"],
                    "pais": dmap.at[i, "pais"], "monto_mxn": dmap.at[i, "monto_mxn"],
                    "explicacion": " · ".join(f"{d} ({b} pts)" for d, b in explicar(ctx, i, w_use))} for i, v in top10.items()])
display(ej)

# %% [markdown]
# ## 9. Guardar resultados agregados

# %%
lb_out = lb.join(sd.add_suffix("_sd")).assign(explicabilidad=pd.Series(expl)).sort_values("PR-AUC", ascending=False)
lb_out.insert(0, "metodo_nombre", [NOMBRES[i] for i in lb_out.index])
reporting.write_metrics("fase3_metricas", {
    "decision": dec, "meta": meta,
    "leaderboard": lb_out.round(4).to_dict("index"),
    "recall_por_tipo": heat.round(3).to_dict("index"),
    "loto": lt.to_dict("index"),
    "casos_conocidos": kc.set_index(["metodo", "grupo"])[["R@100", "R@500", "R@1000", "PR-AUC"]].round(3).reset_index().to_dict("records"),
    "sensibilidad": sens.to_dict("index"),
    "ablacion": ablacion.round(4).to_dict("records"),
})
reporting.write_md("fase3_benchmark", [
    ("Decisión", f"Método elegido: **{NOMBRES[elegido]}** (criterio: mayor PR-AUC con explicabilidad ≥ 4)."),
    ("Tabla de clasificación (media ± d.e., semillas de reporte)", lb_fmt.reset_index(names="metodo")),
    ("Recall@500 por tipo de anomalía", heat.rename(index=NOMBRES).round(3).reset_index(names="metodo")),
    ("Leave-one-type-out (LedgerGraph)", lt.reset_index()),
    ("Casos conocidos (universo original)", kct.set_axis([f"{a} {b}" for a, b in kct.columns], axis=1).reset_index(names="metodo")),
    ("Sensibilidad del umbral (mediana entre semillas)", sens.reset_index(names="metodo")),
    ("Configuraciones del ajuste (semillas 0–4)", tab_aj),
    ("Pesos de LedgerGraph ajustados", pd.DataFrame({"componente": list(pesos), "peso": list(pesos.values())})),
    ("Ablación del diseño de LedgerGraph", ablacion.round(3)),
    ("Explicabilidad (1–5)", pd.DataFrame([(NOMBRES.get(k, k), v[0], v[1]) for k, v in EXPLICABILIDAD.items()],
                                          columns=["metodo", "explicabilidad", "justificacion"])),
], title="Fase 3 · Benchmark de algoritmos (agregados)")
print("Listo.")
