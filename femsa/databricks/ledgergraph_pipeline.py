# Databricks notebook source
# MAGIC %md
# MAGIC # LedgerGraph · Pipeline completo para Databricks
# MAGIC
# MAGIC **Auditoría Interna Financiera FEMSA – revisión del 100% de los registros de diario (journal entries) de KOF.**
# MAGIC
# MAGIC Este notebook es **autocontenido**: no importa código externo ni se conecta a Supabase ni a internet. Hace todo el flujo:
# MAGIC
# MAGIC | Paso | Qué hace | Salida |
# MAGIC |---|---|---|
# MAGIC | 1. Ingesta | Lee las 5 hojas del Excel del socio (o tablas ya cargadas en el catálogo) | DataFrames raw |
# MAGIC | 2. Limpieza | Tipos, textos, llave de documento, grupo de análisis por cuenta (reglas RN-01…RN-13) | `lg_lineas` |
# MAGIC | 3. Atributos | Un renglón por documento con señales de control y combinación de cuentas | `lg_documentos` |
# MAGIC | 4. Calidad | Cuadre, conversión de moneda, integridad referencial | tabla de pruebas |
# MAGIC | 5. Reglas variables | Las reglas del socio guardadas como **datos** en la tabla `lg_reglas` (editable) | `lg_excepciones` |
# MAGIC | 6. Grafo | Co-ocurrencia de cuentas, comunidades (ciclos contables), aristas raras | `lg_grafo_aristas` |
# MAGIC | 7. Score LedgerGraph | Sorpresa (bits) por evidencia, prioridad alta/media/baja y explicación | `lg_scores` |
# MAGIC | 8. Exportación | Tablas Delta + CSV en el Volume para Excel / Power BI | CSV |
# MAGIC
# MAGIC **Cómo correrlo:** configura los widgets de arriba (catálogo, esquema y ruta del Excel en el Volume) y da **Run all**.
# MAGIC Guía paso a paso: `docs/DATABRICKS.md` del repositorio.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 0. Configuración
# MAGIC Los parámetros de negocio viven aquí (y en la tabla `lg_parametros`): se cambian sin tocar la lógica.

# COMMAND ----------

import json
import os
import re
import unicodedata

import numpy as np
import pandas as pd

try:  # ¿Estamos en Databricks?
    spark  # noqa: F821  (definida por Databricks)
    EN_DATABRICKS = True
except NameError:
    EN_DATABRICKS = False

if EN_DATABRICKS:
    dbutils.widgets.text("catalogo", "workspace", "Catálogo")                       # noqa: F821
    dbutils.widgets.text("esquema", "ledgergraph", "Esquema")                       # noqa: F821
    dbutils.widgets.text("excel", "/Volumes/workspace/ledgergraph/insumos/AnalisisDeRegistros_Datos.xlsx", "Excel en Volume")  # noqa: F821
    dbutils.widgets.text("salida_csv", "/Volumes/workspace/ledgergraph/insumos/salidas", "Carpeta CSV de salida")  # noqa: F821
    dbutils.widgets.dropdown("fuente", "excel", ["excel", "tablas"], "Fuente de datos")  # noqa: F821
    CATALOGO = dbutils.widgets.get("catalogo")      # noqa: F821
    ESQUEMA = dbutils.widgets.get("esquema")        # noqa: F821
    EXCEL = dbutils.widgets.get("excel")            # noqa: F821
    SALIDA_CSV = dbutils.widgets.get("salida_csv")  # noqa: F821
    FUENTE = dbutils.widgets.get("fuente")          # noqa: F821
else:  # ejecución local (validación contra el pipeline de Python del repositorio)
    CATALOGO, ESQUEMA, FUENTE = "local", "ledgergraph", "excel"
    EXCEL = os.environ.get("LEDGERGRAPH_EXCEL", "../data/raw/AnalisisDeRegistros_Datos.xlsx")
    SALIDA_CSV = os.environ.get("LEDGERGRAPH_SALIDA", "../outputs/databricks")

PARAMS = {
    "fecha_corte": "2026-09-30",          # creación posterior = creado después del corte
    "fecha_referencia": "2026-11-19",     # "hoy": fechas de creación futuras
    "rezago_max_dias": 5,
    "rezago_extremo_dias": 30,
    "multiplo_redondo": 1000,
    "monto_min_redondo": 10000.0,
    "umbrales_autorizacion": [10000.0, 50000.0, 100000.0],
    "fraccion_bajo_umbral": 0.90,
    "tolerancia_cuadre": 0.05,
    "pct_prioridad_alta": 99.0,           # top 1% del universo
    "pct_prioridad_media": 95.0,          # del 1% al 5%
}
print("Databricks:", EN_DATABRICKS, "| fuente:", FUENTE, "| destino:", f"{CATALOGO}.{ESQUEMA}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Ingesta
# MAGIC Se lee **todo como texto** (capa raw): ninguna conversión es implícita.
# MAGIC - `fuente = excel`: el Excel del socio subido a un Volume (requiere `openpyxl`, incluido en el runtime de Databricks).
# MAGIC - `fuente = tablas`: si subiste cada hoja como tabla (`registros`, `cat_cuentas`, `cat_tiposdoc`, `cat_sociedades`, `cat_usuarios`).

# COMMAND ----------

HOJAS = ["Registros", "Cat_Cuentas", "Cat_TiposDoc", "Cat_Sociedades", "Cat_Usuarios"]

def leer_raw():
    if FUENTE == "tablas" and EN_DATABRICKS:
        return {h: spark.table(f"{CATALOGO}.{ESQUEMA}.{h.lower()}").toPandas().astype(str).replace({"None": np.nan, "nan": np.nan})  # noqa: F821
                for h in HOJAS}
    return pd.read_excel(EXCEL, sheet_name=HOJAS, dtype=str)

raw = leer_raw()
for h, df in raw.items():
    print(f"{h:15s} {df.shape[0]:>8,} filas × {df.shape[1]} columnas")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Limpieza (reglas de tratamiento)
# MAGIC | Regla | Tratamiento |
# MAGIC |---|---|
# MAGIC | RN-01 | Llave del documento = sociedad + año + número (el número se repite entre sociedades) |
# MAGIC | RN-03 | Fechas AAAAMMDD → fecha |
# MAGIC | RN-04 | Captura manual = `txtTpAfec = 'M'` |
# MAGIC | RN-05 | Tipo de cambio = 1 para MXN (en la fuente viene 0) |
# MAGIC | RN-07/08/09 | Textos limpios, rubro canónico, naturaleza unificada y **grupo de análisis** por cuenta |
# MAGIC | RN-11 | No se elimina ningún registro: los problemas se marcan, no se borran |

# COMMAND ----------

_WS = re.compile(r"\s+")

def norm(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return v
    s = unicodedata.normalize("NFC", str(v)).replace(" ", " ")
    return _WS.sub(" ", s).strip()

RUBRO_CANONICO = {"Efectivo": "Efectivo y equivalentes", "Gastos de Administracion": "Gastos de Administración",
                  "Efectivo - Deposito Liquidación Vendedores": "Efectivo - Depósito Liquidación Vendedores"}
GRUPO_POR_RUBRO = {
    "Efectivo y equivalentes": "EFECTIVO", "Caja Chica y fondo fijo": "EFECTIVO", "Efectivo - Depósito Liquidación Vendedores": "EFECTIVO",
    "Ingresos": "INGRESOS", "Ventas": "INGRESOS", "Gastos": "GASTOS", "Gastos de Administración": "GASTOS", "Otros Gastos": "GASTOS",
    "Costo": "COSTO", "Clientes": "CLIENTES", "Inventarios": "INVENTARIOS", "Activo fijo": "ACTIVO_FIJO",
    "Propiedad, Planta y Equipo": "ACTIVO_FIJO", "Terrenos": "ACTIVO_FIJO", "Inversiones en proceso": "INVERSIONES_PROCESO",
    "Inversiones en proceso Intangibles": "INVERSIONES_PROCESO", "Otros activos": "OTROS_ACTIVOS", "Proveedores - FAR": "PROVEEDORES_FAR",
    "Proveedores": "PASIVOS", "Pasivos": "PASIVOS", "Impuestos": "IMPUESTOS", "Provisiones": "PROVISIONES",
    "Provisiones Nómina": "PROVISIONES", "Capital": "CAPITAL",
}
CLASE = {"EFECTIVO": "Activo", "CLIENTES": "Activo", "INVENTARIOS": "Activo", "ACTIVO_FIJO": "Activo", "INVERSIONES_PROCESO": "Activo",
         "OTROS_ACTIVOS": "Activo", "PASIVOS": "Pasivo", "PROVEEDORES_FAR": "Pasivo", "IMPUESTOS": "Pasivo", "PROVISIONES": "Pasivo",
         "CAPITAL": "Capital", "INGRESOS": "Resultados", "GASTOS": "Resultados", "COSTO": "Resultados"}
NAT_NORMAL = {"Activo": "Deudora", "Pasivo": "Acreedora", "Capital": "Acreedora"}
NAT = {"Activo": "Deudora", "Deudora": "Deudora", "Pasivo": "Acreedora", "Acreedora": "Acreedora", "Resultados": "Resultados"}

def limpiar_cuentas(cat):
    c = cat.apply(lambda s: s.map(norm))
    c["rubro"] = c["Rubro"].map(lambda r: RUBRO_CANONICO.get(r, r))
    c["grupo_analisis"] = c["rubro"].map(GRUPO_POR_RUBRO)
    c["clase"] = c["grupo_analisis"].map(CLASE)
    c["naturaleza"] = c["Naturaleza"].map(NAT)
    normal = c["clase"].map(NAT_NORMAL)
    c["es_complementaria"] = normal.notna() & c["naturaleza"].isin(["Deudora", "Acreedora"]) & (c["naturaleza"] != normal)
    desc = c["txtAccDesc"].fillna("")
    c["es_impuesto"] = desc.str.match(r"^(?:IVA|ISR|IEPS)\b")
    c["es_iva_trasladado"] = desc.str.contains(r"\bIVA trasladado\b", case=False)
    c["es_iva_acreditable"] = desc.str.contains(r"\bIVA (?:acreditable|pendiente de acreditar)\b", case=False)
    return c.rename(columns={"txtAccNo": "cuenta", "txtAccDesc": "cuenta_desc"})[
        ["cuenta", "cuenta_desc", "rubro", "grupo_analisis", "clase", "naturaleza", "es_complementaria", "es_impuesto",
         "es_iva_trasladado", "es_iva_acreditable"]]

def limpiar_registros(reg):
    r = reg.copy()
    for col in ["txtCia", "txtAccNo", "txtTrans", "txtDocNo", "txtDocType", "txt_D/H", "txtUserId", "txtCurncy", "txtTpAfec"]:
        r[col] = r[col].map(norm)
    out = pd.DataFrame({
        "sociedad": r["txtCia"], "anio": pd.to_numeric(r["txtYear"]).astype(int), "num_doc": r["txtDocNo"],
        "num_linea": pd.to_numeric(r["txtBatchNo"]).astype(int), "cuenta": r["txtAccNo"], "transaccion": r["txtTrans"],
        "tipo_doc": r["txtDocType"], "dh": r["txt_D/H"], "usuario": r["txtUserId"], "moneda": r["txtCurncy"],
        "importe_mo": pd.to_numeric(r["varAmt"]), "tc_original": pd.to_numeric(r["txtTC"]), "importe_mxn": pd.to_numeric(r["valAmt_mxp"]),
        "tp_afec": r["txtTpAfec"],
        "fecha_contable": pd.to_datetime(r["datGLdate"], format="%Y%m%d"), "fecha_creacion": pd.to_datetime(r["txtGLcreate"], format="%Y%m%d"),
    })
    out["tc_aplicado"] = np.where((out.moneda == "MXN") & (out.tc_original == 0), 1.0, out.tc_original)   # RN-05
    out["captura_manual"] = out.tp_afec.eq("M")                                                         # RN-04
    out["doc_id"] = out.sociedad + "-" + out.anio.astype(str) + "-" + out.num_doc                       # RN-01
    out["cargo_mxn"] = np.where(out.dh == "S", out.importe_mxn, 0.0)
    out["abono_mxn"] = np.where(out.dh == "H", -out.importe_mxn, 0.0)
    return out

cuentas = limpiar_cuentas(raw["Cat_Cuentas"])
tipos_doc = raw["Cat_TiposDoc"].apply(lambda s: s.map(norm)).rename(columns={"txtDocType": "tipo_doc", "Descripcion": "tipo_doc_desc", "Origen": "tipo_doc_origen"})
sociedades = raw["Cat_Sociedades"].apply(lambda s: s.map(norm)).rename(columns={"txtCia": "sociedad", "Sociedad": "sociedad_nombre", "Pais": "pais", "Moneda": "moneda_funcional"})
usuarios = raw["Cat_Usuarios"].apply(lambda s: s.map(norm)).rename(columns={"txtUserId": "usuario", "Nombre": "usuario_nombre", "Area": "area", "txtCia": "usuario_sociedad", "Estatus": "estatus"})
usuarios["fecha_baja"] = pd.to_datetime(usuarios["FechaBaja"], format="%Y%m%d", errors="coerce")
usuarios["tipo_usuario"] = usuarios["TipoUsuario"].map({"Dialog": "Persona", "Sistema": "Sistema", "Genérico": "Genérico"}).fillna(usuarios["TipoUsuario"])

ln = (limpiar_registros(raw["Registros"])
      .merge(cuentas, on="cuenta", how="left")
      .merge(sociedades[["sociedad", "sociedad_nombre", "pais"]], on="sociedad", how="left")
      .merge(usuarios[["usuario", "area", "usuario_sociedad", "tipo_usuario", "fecha_baja"]], on="usuario", how="left")
      .merge(tipos_doc, on="tipo_doc", how="left"))
print(f"{len(ln):,} partidas limpias · {ln.doc_id.nunique():,} documentos · {ln.cuenta.nunique()} cuentas con movimiento")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Tabla acondicionada a nivel documento
# MAGIC El documento es la unidad de análisis: una regla de devengación no se puede evaluar en una línea suelta.

# COMMAND ----------

def construir_documentos(ln, p=PARAMS):
    ln = ln.sort_values(["doc_id", "num_linea"])
    g = ln.groupby("doc_id", sort=False)
    f = g.first()
    d = f[["sociedad", "sociedad_nombre", "pais", "num_doc", "tipo_doc", "tipo_doc_desc", "tipo_doc_origen", "transaccion", "usuario",
           "area", "tipo_usuario", "usuario_sociedad", "fecha_contable", "fecha_creacion", "moneda"]].copy()
    d["fecha_baja_usuario"] = f["fecha_baja"]
    d["n_lineas"] = g.size()
    d["monto_mxn"] = g["cargo_mxn"].sum().round(2)
    d["cuadra"] = g["importe_mxn"].sum().round(2).abs() <= p["tolerancia_cuadre"]
    d["captura_manual"] = g["captura_manual"].any()
    d["mes"] = d.fecha_contable.dt.month
    d["rezago_dias"] = (d.fecha_creacion - d.fecha_contable).dt.days
    d["rezago_extremo"] = d.rezago_dias > p["rezago_extremo_dias"]
    d["fin_semana"] = (d.fecha_contable.dt.weekday >= 5) | (d.fecha_creacion.dt.weekday >= 5)
    d["captura_manual_fin_semana"] = d.captura_manual & d.fin_semana
    d["usuario_baja_a_fecha"] = d.fecha_baja_usuario.notna() & (d.fecha_creacion > d.fecha_baja_usuario)
    d["usuario_generico"] = d.tipo_usuario.eq("Genérico")
    d["usuario_sistema"] = d.tipo_usuario.eq("Sistema")
    d["creado_post_corte"] = d.fecha_creacion > pd.Timestamp(p["fecha_corte"])
    d["fecha_creacion_futura"] = d.fecha_creacion > pd.Timestamp(p["fecha_referencia"])
    cents = np.round(d.monto_mxn * 100).astype("int64")
    d["importe_redondo"] = (cents % (p["multiplo_redondo"] * 100) == 0) & (d.monto_mxn >= p["monto_min_redondo"])
    bajo = pd.Series(False, index=d.index)
    for t in p["umbrales_autorizacion"]:
        bajo |= (d.monto_mxn >= p["fraccion_bajo_umbral"] * t) & (d.monto_mxn < t)
    d["justo_bajo_umbral"] = bajo
    tok = ln.cuenta + ":" + ln.dh
    d["combinacion"] = tok.groupby(ln.doc_id).agg(lambda s: "|".join(sorted(set(s))))
    d["combinacion_grupos"] = g["grupo_analisis"].agg(lambda s: "|".join(sorted(set(s.dropna()))))
    d.index.name = "doc_id"
    return d.reset_index()

doc = construir_documentos(ln)
senales = ["usuario_baja_a_fecha", "usuario_generico", "captura_manual_fin_semana", "creado_post_corte", "fecha_creacion_futura",
           "rezago_extremo", "importe_redondo"]
print(doc[senales].sum().to_string())

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Pruebas de calidad
# MAGIC Si alguna prueba falla, el notebook se detiene antes de calcular excepciones.

# COMMAND ----------

dif_conv = (ln.importe_mo * ln.tc_aplicado - ln.importe_mxn).abs().max()
calidad = pd.DataFrame([
    ("Documentos descuadrados", int((~doc.cuadra).sum()), 0),
    ("Máx |varAmt × TC − valAmt_mxp|", round(float(dif_conv), 4), "≤ 0.01"),
    ("Partidas con cuenta fuera de catálogo", int(ln.grupo_analisis.isna().sum()), 0),
    ("Partidas con usuario fuera de catálogo", int(ln.tipo_usuario.isna().sum()), 0),
    ("Partidas con signo contrario a D/H", int((((ln.dh == "S") & (ln.importe_mxn < 0)) | ((ln.dh == "H") & (ln.importe_mxn > 0))).sum()), 0),
], columns=["prueba", "valor", "esperado"])
calidad["ok"] = [calidad.valor[0] == 0, dif_conv <= 0.01, calidad.valor[2] == 0, calidad.valor[3] == 0, calidad.valor[4] == 0]
print(calidad.to_string(index=False))
assert calidad.ok.all(), "Falló una prueba de calidad: revisar los datos antes de continuar"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Reglas variables (datos, no código)
# MAGIC Las reglas viven en la tabla **`lg_reglas`**. La primera vez se crea con las reglas del socio (con las excepciones
# MAGIC configurables que resuelven los falsos positivos: IVA en R4, interfaz bancaria en R1/R2, depreciación e inventario
# MAGIC físico en R3). **Para cambiar una regla, edita la columna `definicion` (JSON) de esa tabla y vuelve a correr.**
# MAGIC
# MAGIC Semántica: `no_deben_coexistir` viola si hay partidas del lado A y del lado B; `deben_coexistir` viola si hay lado A
# MAGIC sin lado B. Un documento que cumple todos los criterios de una excepción queda como *explicado*.

# COMMAND ----------

REGLAS_INICIALES = [
    {"id": "R1", "nombre": "Efectivo y equivalentes vs Ingresos", "riesgo": "Ingresos duplicados o depósitos erróneamente clasificados.",
     "tipo": "no_deben_coexistir", "severidad": "alta", "activa": True,
     "lado_a": {"grupo": ["EFECTIVO"]}, "lado_b": {"grupo": ["INGRESOS"]}, "filtros": {},
     "excepciones": [{"motivo": "Intereses de inversiones temporales registrados por la interfaz bancaria", "cuenta_presente": ["B403010001"], "tipo_usuario": ["Sistema"]}]},
    {"id": "R2", "nombre": "Efectivo y equivalentes vs Gastos", "riesgo": "Falta de autorización en gastos o compras.",
     "tipo": "no_deben_coexistir", "severidad": "alta", "activa": True,
     "lado_a": {"grupo": ["EFECTIVO"]}, "lado_b": {"grupo": ["GASTOS"]}, "filtros": {},
     "excepciones": [{"motivo": "Comisiones bancarias registradas por la interfaz bancaria", "cuenta_presente": ["A601030001"], "tipo_usuario": ["Sistema"]}]},
    {"id": "R3", "nombre": "Activos (Clientes, Inventarios, Activo fijo) vs Gastos", "riesgo": "Posibles robos, mermas, depuraciones o ajustes no autorizados.",
     "tipo": "no_deben_coexistir", "severidad": "alta", "activa": True,
     "lado_a": {"grupo": ["CLIENTES", "INVENTARIOS", "ACTIVO_FIJO"], "excluir_si": ["es_complementaria"]}, "lado_b": {"grupo": ["GASTOS"]}, "filtros": {},
     "excepciones": [{"motivo": "Depreciación del ejercicio generada por el job de activo fijo", "cuenta_presente": ["A601020001"], "tipo_usuario": ["Sistema"]},
                     {"motivo": "Diferencias de inventario físico (MI07) registradas automáticamente", "tipo_doc": ["WI"], "tipo_usuario": ["Sistema"]}]},
    {"id": "R4", "nombre": "Pasivos o Provisiones vs Ingresos", "riesgo": "Posible manipulación de resultados.",
     "tipo": "no_deben_coexistir", "severidad": "alta", "activa": True,
     "lado_a": {"grupo": ["PASIVOS", "PROVISIONES"], "excluir_si": ["es_iva_trasladado"]}, "lado_b": {"grupo": ["INGRESOS"]}, "filtros": {}, "excepciones": []},
    {"id": "R5", "nombre": "Activos vs Provisiones", "riesgo": "Posible manipulación de los libros contables.",
     "tipo": "no_deben_coexistir", "severidad": "media", "activa": True,
     "lado_a": {"grupo": ["CLIENTES", "INVENTARIOS", "ACTIVO_FIJO"], "excluir_si": ["es_complementaria"]}, "lado_b": {"grupo": ["PROVISIONES"]}, "filtros": {}, "excepciones": []},
    {"id": "R6", "nombre": "Alta de activo fijo sin inversión en proceso", "riesgo": "Todo activo capitalizado debe provenir de un proyecto de inversión.",
     "tipo": "deben_coexistir", "severidad": "media", "activa": False,
     "lado_a": {"grupo": ["ACTIVO_FIJO"], "dh": "S", "excluir_si": ["es_complementaria"]}, "lado_b": {"grupo": ["INVERSIONES_PROCESO"], "dh": "H"}, "filtros": {}, "excepciones": []},
    {"id": "R7", "nombre": "Cuenta por pagar sin FAR", "riesgo": "Toda factura de operación debe pasar por FAR antes de la cuenta por pagar.",
     "tipo": "deben_coexistir", "severidad": "media", "activa": False,
     "lado_a": {"cuenta": ["B201010001", "B201010002"], "dh": "H"}, "lado_b": {"grupo": ["PROVEEDORES_FAR"], "dh": "S"}, "filtros": {}, "excepciones": []},
    {"id": "R8", "nombre": "Venta sin cliente", "riesgo": "El ingreso por venta debe reconocerse contra la cuenta del cliente (devengación).",
     "tipo": "deben_coexistir", "severidad": "alta", "activa": True,
     "lado_a": {"cuenta": ["B401010001", "B401010002"], "dh": "H"}, "lado_b": {"grupo": ["CLIENTES"], "dh": "S"}, "filtros": {}, "excepciones": []},
    {"id": "R9", "nombre": "Provisión de nómina sin gasto de nómina", "riesgo": "Las provisiones de sueldos deben ir contra los gastos de nómina.",
     "tipo": "deben_coexistir", "severidad": "media", "activa": True,
     "lado_a": {"cuenta": ["B209020002", "B207010001"], "dh": "H"}, "lado_b": {"cuenta": ["A601010001"], "dh": "S"}, "filtros": {}, "excepciones": []},
]

def cargar_reglas():
    """En Databricks: lee lg_reglas (y la crea la primera vez). Local: usa las reglas iniciales."""
    if not EN_DATABRICKS:
        return REGLAS_INICIALES
    tabla = f"{CATALOGO}.{ESQUEMA}.lg_reglas"
    if not spark.catalog.tableExists(tabla):  # noqa: F821
        filas = [{"id": r["id"], "nombre": r["nombre"], "riesgo": r["riesgo"], "tipo": r["tipo"], "severidad": r["severidad"],
                  "activa": r["activa"], "definicion": json.dumps({k: r[k] for k in ("lado_a", "lado_b", "filtros", "excepciones")}, ensure_ascii=False)}
                 for r in REGLAS_INICIALES]
        spark.createDataFrame(pd.DataFrame(filas)).write.mode("overwrite").saveAsTable(tabla)  # noqa: F821
    out = []
    for r in spark.table(tabla).toPandas().to_dict("records"):  # noqa: F821
        out.append({**{k: r[k] for k in ("id", "nombre", "riesgo", "tipo", "severidad", "activa")}, **json.loads(r["definicion"])})
    return out

BANDERAS = ["es_impuesto", "es_complementaria", "es_iva_trasladado", "es_iva_acreditable"]

def lado(ln, s):
    if not s:
        return pd.Series(False, index=ln.index)
    m, hay = pd.Series(False, index=ln.index), False
    for k, col in (("grupo", "grupo_analisis"), ("rubro", "rubro"), ("cuenta", "cuenta")):
        if s.get(k):
            hay, m = True, m | ln[col].isin(s[k])
    if not hay:
        m = pd.Series(True, index=ln.index)
    if s.get("dh"):
        m &= ln.dh.eq(s["dh"])
    if s.get("excluir_cuentas"):
        m &= ~ln.cuenta.isin(s["excluir_cuentas"])
    for b in s.get("excluir_si") or []:
        m &= ~ln[b].fillna(False).astype(bool)
    return m

def filtros_doc(d, f):
    m = pd.Series(True, index=d.index)
    for k in ("tipo_doc", "transaccion", "usuario", "tipo_usuario", "sociedad", "pais", "area"):
        if f.get(k):
            m &= d[k].isin(f[k])
    if f.get("captura") == "manual":
        m &= d.captura_manual
    elif f.get("captura") == "automatica":
        m &= ~d.captura_manual
    for k, col, op in (("monto_min", "monto_mxn", "ge"), ("monto_max", "monto_mxn", "le"), ("rezago_min", "rezago_dias", "ge"), ("rezago_max", "rezago_dias", "le")):
        if f.get(k) is not None:
            m &= getattr(d[col], op)(f[k])
    return m

def evaluar(regla, ln, doc):
    d = doc.set_index("doc_id")
    a, b = lado(ln, regla.get("lado_a")), lado(ln, regla.get("lado_b"))
    na, nb, nab = a.groupby(ln.doc_id).sum(), b.groupby(ln.doc_id).sum(), (a & b).groupby(ln.doc_id).sum()
    viol = ((na > 0) & (nb > 0) & ((na + nb - nab) >= 2)) if regla["tipo"] == "no_deben_coexistir" else ((na > 0) & (nb == 0))
    viol = viol.reindex(d.index, fill_value=False) & filtros_doc(d, regla.get("filtros") or {})
    ids = viol[viol].index
    out = pd.DataFrame({"doc_id": ids, "regla_id": regla["id"], "estado": "excepcion", "motivo": None})
    if len(ids) and regla.get("excepciones"):
        cuentas_doc = ln[ln.doc_id.isin(ids)].groupby("doc_id").cuenta.agg(frozenset)
        sub, expl = d.loc[ids], pd.Series(False, index=ids)
        mot = pd.Series(None, index=ids, dtype=object)
        for e in regla["excepciones"]:
            m = pd.Series(True, index=ids)
            if e.get("cuenta_presente"):
                w = set(e["cuenta_presente"])
                m &= cuentas_doc.reindex(ids).map(lambda s: bool(w & s))
            for k in ("tipo_doc", "transaccion", "usuario", "tipo_usuario", "sociedad", "pais", "combinacion"):
                if e.get(k):
                    m &= sub[k].isin(e[k])
            m &= ~expl
            mot[m], expl = e.get("motivo", "excepción configurada"), expl | m
        out["estado"], out["motivo"] = np.where(expl.values, "explicado", "excepcion"), mot.values
    return out

reglas = cargar_reglas()
excepciones = pd.concat([evaluar(r, ln, doc) for r in reglas if r.get("activa", True)], ignore_index=True)
dmon = doc.set_index("doc_id").monto_mxn
resumen_reglas = (excepciones.assign(monto=excepciones.doc_id.map(dmon))
                  .pivot_table(index="regla_id", columns="estado", values="monto", aggfunc=["count", "sum"], fill_value=0))
print(resumen_reglas.round(0).to_string())

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. El grafo contable
# MAGIC Cada cuenta es un nodo; dos cuentas se unen si aparecen en el mismo documento. Las **comunidades** (algoritmo Louvain)
# MAGIC recuperan los ciclos contables sin supervisión. Si `networkx` no está disponible, se usa la partición de referencia
# MAGIC obtenida en el repositorio (Leiden = Louvain, 7 comunidades, modularidad 0.551).

# COMMAND ----------

acc = ln[["doc_id", "cuenta"]].drop_duplicates()
pares = acc.merge(acc, on="doc_id", suffixes=("_a", "_b"))
pares = pares[pares.cuenta_a < pares.cuenta_b]
N = len(doc)
nodo_docs = acc.groupby("cuenta").size()
aristas = pares.groupby(["cuenta_a", "cuenta_b"]).size().rename("docs").reset_index()
aristas["pmi"] = np.log((aristas.docs / N) / ((aristas.cuenta_a.map(nodo_docs) / N) * (aristas.cuenta_b.map(nodo_docs) / N)))
aristas["rara"] = aristas.docs <= 10

COMUNIDADES_REFERENCIA = {
    "A103010001": 0, "B205010001": 0, "B401010001": 0, "B401010002": 0, "A101020001": 0, "A101020003": 0, "A103010002": 0, "A601030001": 0,
    "A105010002": 1, "B201010001": 1, "A101020002": 1, "A105010001": 1, "A601010003": 1, "A601010002": 1, "A601010004": 1, "A601010005": 1,
    "A602010001": 1, "B201010002": 1, "A120010001": 1, "A120010002": 1, "A120010003": 1, "B201030001": 2, "A501010001": 2, "A104010003": 2,
    "A104010001": 2, "A104010002": 2, "A601040001": 2, "B201020001": 3, "B209020004": 3, "B209020003": 3, "B209020002": 3, "B209020001": 3,
    "A601010001": 3, "B207010001": 3, "B205020001": 3, "B402010001": 3, "A101010001": 3, "A106010001": 3, "A102010001": 4, "B403010001": 4,
    "A601020001": 5, "B120900001": 5, "A601050001": 6, "B103090001": 6,
}
try:
    import networkx as nx
    G = nx.Graph()
    G.add_weighted_edges_from(aristas[["cuenta_a", "cuenta_b", "docs"]].itertuples(index=False), weight="docs")
    comms = nx.community.louvain_communities(G, weight="docs", resolution=1.0, seed=42)
    memb = {n: i for i, c in enumerate(sorted(comms, key=lambda c: -sum(dict(G.degree(c, weight="docs")).values()))) for n in c}
    origen_comunidades = "Louvain (networkx)"
except Exception as e:  # sin networkx: partición de referencia
    memb, origen_comunidades = dict(COMUNIDADES_REFERENCIA), f"referencia del repositorio ({type(e).__name__})"
cruces = acc.assign(c=acc.cuenta.map(memb)).groupby("doc_id").c.nunique()
print(f"{len(nodo_docs)} cuentas · {len(aristas)} aristas · {int(aristas.rara.sum())} raras · {len(set(memb.values()))} comunidades ({origen_comunidades})")
print(f"Documentos que cruzan comunidades: {100 * (cruces > 1).mean():.2f}%")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Score LedgerGraph (método elegido en el benchmark)
# MAGIC Cada evidencia se convierte en **bits de sorpresa**: −log₂(fracción de documentos igual o más extremos). El score es la
# MAGIC suma ponderada (pesos congelados del benchmark, mínimo 0.5: ninguna evidencia se apaga). Prioridad: **alta** = top 1%,
# MAGIC **media** = 1%–5% (con 4% del universo se capturó ~90% de las anomalías inyectadas), **baja** = resto.

# COMMAND ----------

PESOS = {"regla_socio": 0.5, "rareza_combo": 3.0, "rareza_combo_usuario": 0.5, "rareza_cuenta_usuario": 0.5, "rareza_flujo": 0.5,
         "n_comunidades": 0.5, "distancia_pares": 1.0, "z_monto_combo": 1.0, "rezago_log": 0.5, "manual_fin_semana": 0.5,
         "usuario_baja_a_fecha": 3.0, "usuario_generico": 1.0, "creado_post_corte": 0.5, "importe_redondo": 3.0, "justo_bajo_umbral": 0.5}
EVIDENCIA = {"regla_socio": "viola al menos una regla del socio", "rareza_combo": "combinación de cuentas rara en el universo",
             "rareza_combo_usuario": "combinación rara para este usuario", "rareza_cuenta_usuario": "el usuario casi nunca usa alguna de estas cuentas",
             "rareza_flujo": "flujo cargo→abono raro", "n_comunidades": "cruza ciclos contables", "distancia_pares": "el usuario se comporta distinto a su área",
             "z_monto_combo": "monto atípico para esta combinación", "rezago_log": "rezago entre contabilización y creación",
             "manual_fin_semana": "captura manual en fin de semana", "usuario_baja_a_fecha": "usuario dado de baja", "usuario_generico": "usuario genérico",
             "creado_post_corte": "creado después del corte", "importe_redondo": "importe redondo", "justo_bajo_umbral": "monto justo debajo de un umbral de autorización"}

def neglog(p):
    return -np.log(np.clip(p, 1e-12, 1.0))

def bits_cola(x):
    x = np.asarray(x, dtype=float)
    ge = len(x) - np.searchsorted(np.sort(x), x, side="left")
    return -np.log2(ge / len(x))

def distancia_pares(doc, ln):
    M = pd.crosstab(ln.drop_duplicates(["doc_id", "cuenta"]).usuario, ln.drop_duplicates(["doc_id", "cuenta"]).cuenta)
    P = M.div(M.sum(axis=1), axis=0)
    info = doc.drop_duplicates("usuario").set_index("usuario")[["area", "tipo_usuario"]].reindex(P.index)
    info = info[info.tipo_usuario == "Persona"]
    out = {}
    for _, users in info.groupby("area").groups.items():
        users = list(users)
        for u in users:
            peers = [x for x in users if x != u]
            if peers:
                c, v = P.loc[peers].mean(), P.loc[u]
                out[u] = 1 - float(v @ c / (np.linalg.norm(v) * np.linalg.norm(c)))
    return pd.Series(out)

d = doc.set_index("doc_id")
X = pd.DataFrame(index=d.index)
combo, K = d.combinacion, d.combinacion.nunique()
X["rareza_combo"] = neglog(combo.map(combo.value_counts()) / N)
n_uc, n_u = d.groupby(["usuario", "combinacion"]).size(), d.groupby("usuario").size()
X["rareza_combo_usuario"] = neglog((pd.Series(list(zip(d.usuario, combo)), index=d.index).map(n_uc) + 1) / (d.usuario.map(n_u) + K))
ua = ln[["doc_id", "usuario", "cuenta"]].drop_duplicates()
n_ua, A = ua.groupby(["usuario", "cuenta"]).size(), ua.cuenta.nunique()
p_ua = (pd.Series(list(zip(ua.usuario, ua.cuenta)), index=ua.index).map(n_ua) + 1) / (ua.usuario.map(n_u) + A)
X["rareza_cuenta_usuario"] = neglog(p_ua).groupby(ua.doc_id).max().reindex(d.index)
deb = ln.loc[ln.dh == "S", ["doc_id", "cuenta"]].drop_duplicates()
cre = ln.loc[ln.dh == "H", ["doc_id", "cuenta"]].drop_duplicates()
fl = deb.merge(cre, on="doc_id", suffixes=("_c", "_a"))
fl["cnt"] = fl.groupby(["cuenta_c", "cuenta_a"]).doc_id.transform("nunique")
X["rareza_flujo"] = neglog(fl.groupby("doc_id").cnt.min() / N).reindex(d.index).fillna(0.0)
X["n_comunidades"] = cruces.reindex(d.index).fillna(1).astype(float)
X["distancia_pares"] = d.usuario.map(distancia_pares(doc, ln)).fillna(0.0)
lm = np.log1p(d.monto_mxn)
grp = lm.groupby(combo)
med, mad = grp.transform("median"), grp.transform(lambda s: (s - s.median()).abs().median())
chico = combo.map(combo.value_counts()) < 5
med, mad = med.where(~chico, lm.median()), mad.where(~chico, (lm - lm.median()).abs().median())
X["z_monto_combo"] = ((lm - med) / (1.4826 * mad + 1e-6)).abs().clip(upper=20)
X["rezago_log"] = np.log1p(d.rezago_dias.clip(lower=0))
X["manual_fin_semana"] = (d.captura_manual & d.fin_semana).astype(float)
for c in ["usuario_baja_a_fecha", "usuario_generico", "creado_post_corte", "importe_redondo", "justo_bajo_umbral"]:
    X[c] = d[c].astype(float)
viola_socio = excepciones[(excepciones.estado == "excepcion") & excepciones.regla_id.isin(["R1", "R2", "R3", "R4", "R5"])].doc_id
X["regla_socio"] = d.index.isin(viola_socio).astype(float)

bits = pd.DataFrame({c: bits_cola(X[c].values) for c in PESOS}, index=X.index)
puntos = bits * pd.Series(PESOS)
score = puntos.sum(axis=1)
score_t = score + 1e-6 * d.monto_mxn.rank(pct=True)
pct = 100 * score_t.rank(pct=True)
scores = pd.DataFrame({"doc_id": score.index, "score": score.round(3).values,
                       "ranking": score_t.rank(ascending=False, method="first").astype(int).values, "percentil": pct.round(3).values})
scores["prioridad"] = np.where(scores.percentil >= PARAMS["pct_prioridad_alta"], "alta",
                               np.where(scores.percentil >= PARAMS["pct_prioridad_media"], "media", "baja"))
top_ev = puntos.apply(lambda r: " · ".join(f"{EVIDENCIA[c]} ({v:.1f} pts)" for c, v in r.sort_values(ascending=False).head(4).items() if v > 0), axis=1)
scores["explicacion"] = top_ev.reindex(scores.doc_id).values
scores = scores.sort_values("ranking").reset_index(drop=True)
print(scores.prioridad.value_counts().to_string())
print(scores.head(10).merge(doc[["doc_id", "usuario", "pais", "monto_mxn"]], on="doc_id").to_string(index=False))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Salidas: tablas Delta y CSV
# MAGIC - Tablas Delta en `catalogo.esquema`: `lg_lineas`, `lg_documentos`, `lg_excepciones`, `lg_scores`, `lg_grafo_aristas`,
# MAGIC   `lg_calidad`, `lg_reglas` (editable).
# MAGIC - CSV en la carpeta de salida del Volume: `excepciones_activas.csv` (una fila por documento, lista para Excel/Power BI),
# MAGIC   `documentos_scores.csv` y `resumen_por_sociedad.csv`.

# COMMAND ----------

activas = (excepciones[excepciones.estado == "excepcion"].groupby("doc_id").regla_id.agg(lambda s: ", ".join(sorted(s))).rename("reglas_violadas"))
bandeja = (doc.merge(scores, on="doc_id").merge(activas, on="doc_id", how="left"))
bandeja = bandeja[bandeja.reglas_violadas.notna() | (bandeja.prioridad == "alta")].sort_values("ranking")
cols_bandeja = ["doc_id", "fecha_contable", "fecha_creacion", "pais", "sociedad", "usuario", "area", "tipo_doc", "transaccion", "captura_manual",
                "monto_mxn", "score", "percentil", "prioridad", "reglas_violadas", "explicacion"]
por_sociedad = (doc.merge(scores, on="doc_id").merge(activas, on="doc_id", how="left")
                .assign(en_excepcion=lambda x: x.reglas_violadas.notna() | (x.prioridad == "alta"))
                .groupby(["pais", "sociedad"]).agg(documentos=("doc_id", "size"), en_excepcion=("en_excepcion", "sum"),
                                                   prioridad_alta=("prioridad", lambda s: (s == "alta").sum()), monto_mxn=("monto_mxn", "sum"))
                .reset_index())

salidas = {
    "lg_lineas": ln[["doc_id", "sociedad", "num_doc", "num_linea", "cuenta", "cuenta_desc", "grupo_analisis", "rubro", "dh", "usuario", "tipo_doc",
                     "transaccion", "moneda", "importe_mo", "tc_aplicado", "importe_mxn", "cargo_mxn", "abono_mxn", "captura_manual",
                     "fecha_contable", "fecha_creacion", "pais"]],
    "lg_documentos": doc, "lg_excepciones": excepciones, "lg_scores": scores, "lg_grafo_aristas": aristas.assign(
        comunidad_a=aristas.cuenta_a.map(memb), comunidad_b=aristas.cuenta_b.map(memb)), "lg_calidad": calidad.astype(str),
}
if EN_DATABRICKS:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOGO}.{ESQUEMA}")  # noqa: F821
    for nombre, df in salidas.items():
        spark.createDataFrame(df).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{CATALOGO}.{ESQUEMA}.{nombre}")  # noqa: F821
        print("Delta:", f"{CATALOGO}.{ESQUEMA}.{nombre}", f"{len(df):,} filas")
    dbutils.fs.mkdirs(SALIDA_CSV)  # noqa: F821
else:
    os.makedirs(SALIDA_CSV, exist_ok=True)
    for nombre, df in salidas.items():
        df.to_parquet(os.path.join(SALIDA_CSV, f"{nombre}.parquet"), index=False)
bandeja[cols_bandeja].to_csv(os.path.join(SALIDA_CSV, "excepciones_activas.csv"), index=False, encoding="utf-8-sig")
doc.merge(scores, on="doc_id").to_csv(os.path.join(SALIDA_CSV, "documentos_scores.csv"), index=False, encoding="utf-8-sig")
por_sociedad.to_csv(os.path.join(SALIDA_CSV, "resumen_por_sociedad.csv"), index=False, encoding="utf-8-sig")
print(f"CSV en {SALIDA_CSV}: excepciones_activas.csv ({len(bandeja):,} documentos), documentos_scores.csv, resumen_por_sociedad.csv")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 9. Resumen de la corrida
# MAGIC Cifras de control para comparar contra el pipeline del repositorio (deben coincidir con `docs/generated/fase1_metricas.json`).

# COMMAND ----------

resumen = {
    "documentos": len(doc), "partidas": len(ln), "monto_total_mxn": round(float(doc.monto_mxn.sum()), 2),
    "pruebas_calidad_ok": bool(calidad.ok.all()),
    "senales": {s: int(doc[s].sum()) for s in senales},
    "reglas_excepcion": excepciones[excepciones.estado == "excepcion"].regla_id.value_counts().sort_index().to_dict(),
    "reglas_explicadas": excepciones[excepciones.estado == "explicado"].regla_id.value_counts().sort_index().to_dict(),
    "prioridad": scores.prioridad.value_counts().to_dict(),
    "documentos_en_bandeja": len(bandeja), "comunidades": origen_comunidades,
}
print(json.dumps(resumen, ensure_ascii=False, indent=2))
