# %% [markdown]
# # 01 · Ingesta, exploración y calidad de datos
#
# **LedgerGraph – Reto FEMSA, Auditoría Interna Financiera (KOF)**
#
# Este notebook es la **Fase 1**: carga las 5 hojas del Excel del socio, perfila cada columna,
# prueba la calidad (cuadre, conversión, integridad referencial), arma la **bitácora de
# inconsistencias** con su regla de tratamiento y genera la **tabla acondicionada** (dataset
# maestro) con los atributos derivados documentados.
#
# | Entrada | Salida (no versionada, contiene datos) | Salida (versionada, solo agregados) |
# |---|---|---|
# | `data/raw/AnalisisDeRegistros_Datos.xlsx` | `data/processed/*.parquet` (lineas, documentos, catálogos) | `docs/generated/fase1_*.md`, `docs/img/f1_*.png`, `docs/generated/fase1_metricas.json` |
#
# **Cómo correrlo:** `Run All`. Toda la lógica vive en el paquete `pipeline/` (este notebook solo
# la orquesta y explica), así que el mismo código corre en las pruebas, en Supabase (SQL
# equivalente) y en Databricks.

# %%
import sys
from pathlib import Path

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pipeline").is_dir())
sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pipeline import config, quality, reporting, viz
from pipeline import rules_engine as reng
from pipeline.build import build_master
from pipeline.clean import clean_all
from pipeline.features import atributos_df
from pipeline.ingest import load_raw, raw_summary
from pipeline.known_cases import casos_df, label_known

pd.set_option("display.max_columns", 40)
pd.set_option("display.width", 200)
print("Parámetros:", config.PARAMS)

# %% [markdown]
# ## 1. Ingesta
# Se lee el Excel **todo como texto** (capa raw). Así ninguna conversión es implícita: cada
# cambio de tipo queda en `pipeline/clean.py` y en `sql/02_limpio.sql`.

# %%
raw = load_raw()
raw_summary(raw)

# %% [markdown]
# ## 2. Perfil de cada columna de cada hoja
# Tipo inferido, nulos, cardinalidad, rangos y los 5 valores más frecuentes.

# %%
perfiles = {s: quality.profile_sheet(df) for s, df in raw.items()}
for s, p in perfiles.items():
    print(f"\n=== {s} ({len(raw[s]):,} filas)")
    display(p)

reporting.write_md("fase1_perfil_columnas",
                   [(f"{s} ({len(raw[s]):,} filas × {raw[s].shape[1]} columnas)", p) for s, p in perfiles.items()],
                   title="Fase 1 · Perfil de columnas por hoja")

# %% [markdown]
# ## 3. Limpieza y tabla acondicionada
# `build_master` aplica las reglas de tratamiento RN-01…RN-13, une los catálogos y calcula los
# atributos derivados a nivel partida y documento. **No elimina ningún registro** (RN-11).

# %%
m = build_master(raw)
ln, doc = m["lineas"], m["documentos"]
clean = clean_all(raw)
print(f"Partidas: {len(ln):,} · Documentos: {len(doc):,} · Columnas documento: {doc.shape[1]}")
doc.head(3).T

# %% [markdown]
# ## 4. Pruebas de calidad
# Cuadre de cada documento (cargos = abonos), conversión `varAmt × TC = valAmt_mxp`,
# integridad referencial contra los 4 catálogos, consistencia interna de cada documento,
# numeración y cobertura temporal.

# %%
qc = quality.quality_checks(raw, clean, ln, doc)
display(qc)
assert qc["ok"].all(), "Alguna prueba de calidad falló: revisar antes de continuar"
print(f"{qc['ok'].sum()} de {len(qc)} pruebas OK")

# %% [markdown]
# ## 5. Bitácora de inconsistencias y reglas de tratamiento
# Continúa la numeración del Avance de la Etapa 2 (INC-01…INC-11) y agrega dos hallazgos que
# afectan directamente a las reglas del socio: **INC-12** (cuentas complementarias dentro de
# rubros de activo) e **INC-13** (IVA clasificado como pasivo).

# %%
bit = quality.bitacora(raw, clean, ln, doc)
rn = quality.reglas_tratamiento_df()
display(bit)
display(rn)
reporting.write_md("fase1_bitacora_inconsistencias",
                   [("Bitácora", bit), ("Reglas de tratamiento", rn), ("Pruebas de calidad", qc)],
                   title="Fase 1 · Bitácora de inconsistencias, reglas de tratamiento y pruebas de calidad")

# %% [markdown]
# ## 6. Diccionario de atributos derivados
# Cada atributo de la tabla acondicionada con su fórmula. La misma fórmula está en SQL
# (`sql/03_vistas_derivadas.sql`).

# %%
attrs = atributos_df()
display(attrs)
cuentas_uso = (ln.groupby(["grupo_analisis", "rubro", "cuenta", "cuenta_desc"]).agg(
    partidas=("doc_id", "size"), documentos=("doc_id", "nunique"), monto_mxn=("importe_abs_mxn", "sum"))
    .reset_index().sort_values(["grupo_analisis", "cuenta"]))
cuentas_uso = cuentas_uso.merge(m["cuentas"][["cuenta", "naturaleza", "es_complementaria", "es_impuesto"]], on="cuenta")
reporting.write_md("fase1_diccionario_atributos",
                   [("Atributos derivados", attrs),
                    ("Cuentas con movimientos (44) y su grupo de análisis", cuentas_uso)],
                   title="Fase 1 · Diccionario de atributos derivados")
cuentas_uso

# %% [markdown]
# ## 7. Exploración: volumen por sociedad, país y mes
# Toda la información se puede segmentar por **sociedad y país**, que es como Auditoría decide
# con quién escalar cada hallazgo.

# %%
por_soc = (doc.groupby(["pais", "sociedad", "sociedad_nombre", "moneda"])
           .agg(documentos=("doc_id", "size"), monto_mxn=("monto_mxn", "sum"),
                manuales=("captura_manual", "sum"), usuarios=("usuario", "nunique")).reset_index())
por_soc["pct_docs"] = (100 * por_soc.documentos / por_soc.documentos.sum()).round(2)
por_mes = doc.groupby(["mes", "pais"]).agg(documentos=("doc_id", "size"), monto_mxn=("monto_mxn", "sum")).reset_index()
display(por_soc)

fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
for pais, g in por_mes.groupby("pais"):
    axes[0].plot(g.mes, g.documentos, marker="o", ms=4, color=viz.COLOR_PAIS[pais], label=pais)
    axes[1].plot(g.mes, g.monto_mxn / 1e6, marker="o", ms=4, color=viz.COLOR_PAIS[pais], label=pais)
axes[0].set_title("Documentos por mes"); axes[1].set_title("Monto por mes (M MXN)")
for ax in axes:
    ax.set_xticks(range(1, 10)); ax.set_xticklabels(["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep"])
fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=3, bbox_to_anchor=(0.98, 1.08))
viz.save(fig, "f1_volumen_mensual_pais"); plt.show()

# %% [markdown]
# **Tipos de documento y origen.** Se ve el peso de las interfaces: ventas (RV), facturas de
# proveedor (KR), cobros (DZ) y pagos (ZP) son automáticos; lo manual se concentra en SA, SB y AA.

# %%
por_tipo = (doc.groupby(["tipo_doc", "tipo_doc_desc", "tipo_doc_origen"])
            .agg(documentos=("doc_id", "size"), manuales=("captura_manual", "sum"),
                 monto_mxn=("monto_mxn", "sum"), monto_mediano=("monto_mxn", "median"))
            .reset_index().sort_values("documentos", ascending=False))
por_usuario_tipo = doc.groupby("tipo_usuario").agg(documentos=("doc_id", "size"), usuarios=("usuario", "nunique"),
                                                   monto_mxn=("monto_mxn", "sum")).reset_index()
display(por_tipo); display(por_usuario_tipo)

# %% [markdown]
# ## 8. Combinaciones de cuentas: pocas y con cola larga
# Cada documento se resume en su **combinación** (cuentas + dirección S/H). Si el universo usa
# pocas combinaciones, lo raro salta a la vista: esa es la intuición que explota el grafo (Fase 2)
# y el score de sorpresa (Fase 3).

# %%
vc = doc.combinacion.value_counts()
raras = vc[vc <= 10]
combo_stats = {
    "combinaciones_distintas": int(vc.size),
    "combinaciones_con_10_o_menos_docs": int(raras.size),
    "documentos_en_combinaciones_raras": int(raras.sum()),
    "monto_en_combinaciones_raras_mxn": float(doc[doc.combinacion.isin(raras.index)].monto_mxn.sum()),
    "pct_docs_top10_combinaciones": float(round(100 * vc.head(10).sum() / vc.sum(), 2)),
}
print(combo_stats)

fig, ax = plt.subplots(figsize=(8, 3.6))
ax.loglog(np.arange(1, len(vc) + 1), vc.values, marker="o", ms=3, lw=1.5, color=viz.CATEGORICA[0])
ax.axhline(10, color=viz.ESTADO["serio"], lw=1, ls="--")
ax.text(2, 12, "10 documentos", color=viz.TEXTO_2, fontsize=9)
ax.set_xlabel("Rango de la combinación (1 = más frecuente)"); ax.set_ylabel("Documentos")
ax.set_title(f"{vc.size} combinaciones de cuenta+S/H: {raras.size} aparecen 10 veces o menos")
viz.save(fig, "f1_cola_larga_combinaciones"); plt.show()

# %% [markdown]
# ## 9. Señales de control por sociedad
# Banderas que no dependen de las cuentas: usuario dado de baja, usuario genérico, captura manual
# en fin de semana, creación posterior al corte, rezago extremo, importe redondo.

# %%
senales = ["usuario_baja_a_fecha", "usuario_generico", "captura_manual_fin_semana", "creado_post_corte",
           "fecha_creacion_futura", "rezago_mayor_max", "rezago_extremo", "importe_redondo", "justo_bajo_umbral"]
sen_soc = doc.groupby(["pais", "sociedad"])[senales].sum()
sen_soc.loc[("Total", "")] = sen_soc.sum()
display(sen_soc)
rezago = doc.rezago_dias.describe(percentiles=[.5, .9, .99]).round(2)
print("Rezago (días):", rezago.to_dict())

# %% [markdown]
# ## 10. Primera lectura de las reglas del socio (adelanto de la Fase 4)
# Las 5 reglas **tal como están escritas** vs **ajustadas** con excepciones configurables
# (datos, no código: `pipeline/reglas/*.json`). La diferencia en R4 es el falso positivo del IVA.

# %%
reglas_lit = reng.load_rules("reglas_socio.json")
reglas_aj = reng.load_rules("reglas_socio_ajustadas.json")
h_lit = reng.evaluate_rules(reglas_lit, ln, doc, only_active=False)
h_aj = reng.evaluate_rules(reglas_aj, ln, doc, only_active=False)
s_lit = reng.summarize(h_lit, doc, reglas_lit)
s_aj = reng.summarize(h_aj, doc, reglas_aj)
comp = s_lit[["regla", "nombre", "docs_excepcion", "monto_excepcion_mxn"]].merge(
    s_aj[["regla", "docs_excepcion", "monto_excepcion_mxn", "docs_explicados"]], on="regla", suffixes=("_literal", "_ajustada"))
display(comp)

fig, ax = plt.subplots(figsize=(8, 3.4))
c5 = comp[comp.regla.isin(["R1", "R2", "R3", "R4", "R5"])]
y = np.arange(len(c5))
ax.barh(y + 0.2, c5.docs_excepcion_literal, height=0.38, color=viz.NEUTRO, label="Regla literal")
ax.barh(y - 0.2, c5.docs_excepcion_ajustada, height=0.38, color=viz.CATEGORICA[0], label="Regla con excepciones configurables")
cortos = {"R1": "Efectivo vs Ingresos", "R2": "Efectivo vs Gastos", "R3": "Activos vs Gastos", "R4": "Pasivos/Prov. vs Ingresos", "R5": "Activos vs Provisiones"}
ax.set_yticks(y); ax.set_yticklabels(c5.regla + "  " + c5.regla.map(cortos)); ax.invert_yaxis()
ax.set_xscale("log"); ax.set_xlabel("Documentos marcados (escala log)")
for yi, (a, b) in enumerate(zip(c5.docs_excepcion_literal, c5.docs_excepcion_ajustada)):
    ax.text(a * 1.08, yi + 0.2, f"{a:,}", va="center", fontsize=8, color=viz.TEXTO_2)
    ax.text(b * 1.08, yi - 0.2, f"{b:,}", va="center", fontsize=8, color=viz.TEXTO)
ax.legend(loc="lower right"); ax.set_title("Reglas del socio: literal vs con excepciones configurables")
viz.save(fig, "f1_reglas_literal_vs_ajustada"); plt.show()

# %% [markdown]
# ## 11. Casos sospechosos conocidos
# FTREJO, SAP_SOPORTE y RMORALESC venían en el planteamiento. En la exploración encontramos
# 7 usuarios más cuyo **100%** de documentos viola alguna regla ajustada. Se guardan como verdad
# de referencia para la Fase 3, separados en *dados* y *descubiertos* (los descubiertos favorecen a
# la línea base de reglas porque se encontraron con ellas).

# %%
kc = label_known(doc)
casos = casos_df().merge(kc.groupby("usuario").size().rename("documentos").reset_index(), on="usuario")
casos = casos.merge(doc[doc.doc_id.isin(kc.doc_id)].groupby("usuario").monto_mxn.sum().rename("monto_mxn").reset_index(), on="usuario")
u_hits = h_aj[h_aj.estado == "excepcion"].drop_duplicates("doc_id").doc_id.map(doc.set_index("doc_id").usuario).value_counts()
u_docs = doc.usuario.value_counts()
tasa = (u_hits / u_docs).fillna(0).sort_values(ascending=False)
print("Usuarios con 100% de documentos en excepción:", tasa[tasa >= 1].index.tolist())
display(casos)

# %% [markdown]
# ## 12. Métricas de la fase (fuente de las cifras de la documentación)

# %%
metricas = {
    "partidas": len(ln), "documentos": len(doc), "sociedades": int(doc.sociedad.nunique()),
    "paises": sorted(doc.pais.unique().tolist()), "cuentas_con_movimiento": int(ln.cuenta.nunique()),
    "cuentas_catalogo": len(m["cuentas"]), "usuarios_con_movimiento": int(doc.usuario.nunique()),
    "fecha_contable_min": str(doc.fecha_contable.min().date()), "fecha_contable_max": str(doc.fecha_contable.max().date()),
    "monto_total_mxn": float(doc.monto_mxn.sum()), "pruebas_calidad_ok": int(qc.ok.sum()), "pruebas_calidad_total": len(qc),
    "documentos_descuadrados": int((~doc.cuadra).sum()), **combo_stats,
    "senales": {k: int(doc[k].sum()) for k in senales},
    "reglas_literal": s_lit.set_index("regla")[["docs_excepcion", "monto_excepcion_mxn"]].to_dict("index"),
    "reglas_ajustadas": s_aj.set_index("regla")[["docs_excepcion", "monto_excepcion_mxn", "docs_explicados"]].to_dict("index"),
    "casos_conocidos": casos.set_index("usuario")[["grupo", "documentos", "monto_mxn"]].to_dict("index"),
    "inconsistencias": bit.set_index("id")["afectados"].to_dict(),
}
reporting.write_metrics("fase1_metricas", metricas)
reporting.write_md("fase1_exploracion", [
    ("Volumen por sociedad y país", por_soc), ("Tipos de documento", por_tipo), ("Tipo de usuario", por_usuario_tipo),
    ("Combinaciones", pd.DataFrame([combo_stats])), ("Señales de control por sociedad", sen_soc.reset_index()),
    ("Reglas del socio: literal vs ajustada", comp), ("Casos sospechosos conocidos", casos)],
    title="Fase 1 · Exploración (agregados)")
print("Listo. Métricas en docs/generated/fase1_metricas.json")
