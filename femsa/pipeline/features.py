"""Atributos derivados a nivel partida y a nivel documento (tabla acondicionada).

Cada atributo tiene su fórmula documentada en `ATRIBUTOS` (se exporta al
diccionario de datos en docs/DICCIONARIO_DATOS.md). La misma lógica vive en
SQL en las vistas `limpio.v_lineas` y `limpio.v_documentos`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import PARAMS, Parametros

GRUPOS = ["EFECTIVO", "INGRESOS", "GASTOS", "COSTO", "CLIENTES", "INVENTARIOS", "ACTIVO_FIJO",
          "INVERSIONES_PROCESO", "OTROS_ACTIVOS", "PASIVOS", "PROVEEDORES_FAR", "IMPUESTOS", "PROVISIONES", "CAPITAL"]

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# (nivel, atributo, fórmula) — fuente única para el diccionario de datos.
ATRIBUTOS = [
    ("partida", "doc_id", "sociedad || '-' || año || '-' || num_doc (RN-01)"),
    ("partida", "tc_aplicado", "1 si moneda = 'MXN' y txtTC = 0; en otro caso txtTC (RN-05)"),
    ("partida", "captura_manual", "txtTpAfec = 'M' (RN-04)"),
    ("partida", "cargo_mxn / abono_mxn", "importe_mxn si D/H = S; −importe_mxn si D/H = H"),
    ("partida", "rubro, grupo_analisis, naturaleza", "del catálogo de cuentas estandarizado (RN-07, RN-08, RN-09)"),
    ("partida", "pais", "Cat_Sociedades.Pais de la sociedad de la partida"),
    ("documento", "n_lineas", "número de partidas del documento"),
    ("documento", "n_cuentas", "número de cuentas distintas del documento"),
    ("documento", "monto_mxn", "Σ cargo_mxn del documento (= Σ abonos si cuadra)"),
    ("documento", "cuadra", "|Σ importe_mxn| ≤ tolerancia_cuadre"),
    ("documento", "rezago_dias", "fecha_creacion − fecha_contable, en días"),
    ("documento", "rezago_mayor_max", f"rezago_dias > rezago_max_dias ({PARAMS.rezago_max_dias})"),
    ("documento", "rezago_extremo", f"rezago_dias > rezago_extremo_dias ({PARAMS.rezago_extremo_dias})"),
    ("documento", "fin_semana", "fecha_contable o fecha_creacion cae en sábado o domingo"),
    ("documento", "captura_manual_fin_semana", "captura_manual AND fin_semana"),
    ("documento", "usuario_activo_a_fecha", "NOT (fecha_baja del usuario no nula AND fecha_creacion > fecha_baja)"),
    ("documento", "usuario_baja_a_fecha", "NOT usuario_activo_a_fecha"),
    ("documento", "usuario_generico", "tipo_usuario = 'Genérico'"),
    ("documento", "usuario_sistema", "tipo_usuario = 'Sistema'"),
    ("documento", "usuario_otra_sociedad", "sociedad del usuario en el catálogo ≠ sociedad del documento"),
    ("documento", "creado_post_corte", f"fecha_creacion > fecha_corte ({PARAMS.fecha_corte})"),
    ("documento", "fecha_creacion_futura", f"fecha_creacion > fecha_referencia ({PARAMS.fecha_referencia})"),
    ("documento", "importe_redondo", f"monto_mxn múltiplo exacto de {PARAMS.multiplo_redondo:,} y ≥ {PARAMS.monto_min_redondo:,.0f}"),
    ("documento", "justo_bajo_umbral", f"existe T en {list(PARAMS.umbrales_autorizacion)} con {PARAMS.fraccion_bajo_umbral}·T ≤ monto_mxn < T"),
    ("documento", "origen_difiere_catalogo", "captura_manual ≠ (Cat_TiposDoc.Origen = 'Manual') (INC-05)"),
    ("documento", "combinacion", "cuentas con su D/H, ordenadas y unidas con '|': ej. A103010001:S|B205010001:H|B401010001:H"),
    ("documento", "combinacion_cuentas", "cuentas distintas ordenadas, sin D/H"),
    ("documento", "combinacion_grupos", "grupos de análisis distintos ordenados"),
    ("documento", "tiene_<GRUPO>", "el documento tiene al menos una partida de ese grupo de análisis"),
    ("documento", "n_senales_control", "usuario_baja_a_fecha + usuario_generico + captura_manual_fin_semana + creado_post_corte + rezago_extremo + importe_redondo (justo_bajo_umbral se usa como atributo del modelo, no como señal, porque por sí solo marca ~7% de los documentos)"),
]


def enrich_lineas(c: dict[str, pd.DataFrame], params: Parametros = PARAMS) -> pd.DataFrame:
    """Une las partidas con los catálogos limpios y calcula atributos de partida."""
    ln = c["lineas"].merge(
        c["cuentas"][["cuenta", "cuenta_desc", "rubro", "grupo_analisis", "clase", "naturaleza", "es_complementaria",
                      "es_impuesto", "es_iva_trasladado", "es_iva_acreditable"]], on="cuenta", how="left")
    ln = ln.merge(c["sociedades"][["sociedad", "sociedad_nombre", "pais", "moneda_funcional"]], on="sociedad", how="left")
    ln = ln.merge(c["usuarios"][["usuario", "area", "usuario_sociedad", "tipo_usuario", "estatus", "fecha_baja"]],
                  on="usuario", how="left")
    ln = ln.merge(c["tipos_doc"], on="tipo_doc", how="left")
    ln["rezago_dias"] = (ln["fecha_creacion"] - ln["fecha_contable"]).dt.days
    ln["importe_abs_mxn"] = ln["importe_mxn"].abs()
    return ln


def _round_flag(monto: pd.Series, params: Parametros) -> pd.Series:
    cents = np.round(monto * 100).astype("int64")
    return (cents % (params.multiplo_redondo * 100) == 0) & (monto >= params.monto_min_redondo)


def _below_threshold(monto: pd.Series, params: Parametros) -> pd.Series:
    flag = pd.Series(False, index=monto.index)
    for t in params.umbrales_autorizacion:
        flag |= (monto >= params.fraccion_bajo_umbral * t) & (monto < t)
    return flag


def build_documentos(ln: pd.DataFrame, params: Parametros = PARAMS) -> pd.DataFrame:
    """Tabla acondicionada a nivel documento (unidad de análisis)."""
    ln = ln.sort_values(["doc_id", "num_linea"])
    g = ln.groupby("doc_id", sort=False)
    first = g.first()
    doc = pd.DataFrame({
        "sociedad": first["sociedad"], "sociedad_nombre": first["sociedad_nombre"], "pais": first["pais"],
        "anio": first["anio"], "num_doc": first["num_doc"], "tipo_doc": first["tipo_doc"],
        "tipo_doc_desc": first["tipo_doc_desc"], "tipo_doc_origen": first["tipo_doc_origen"],
        "transaccion": first["transaccion"], "usuario": first["usuario"], "area": first["area"],
        "tipo_usuario": first["tipo_usuario"], "usuario_sociedad": first["usuario_sociedad"],
        "fecha_contable": first["fecha_contable"], "fecha_creacion": first["fecha_creacion"],
        "periodo": first["periodo"], "moneda": first["moneda"], "fecha_baja_usuario": first["fecha_baja"],
    })
    doc["n_lineas"] = g.size()
    doc["n_cuentas"] = g["cuenta"].nunique()
    doc["monto_mxn"] = g["cargo_mxn"].sum().round(2)
    doc["monto_mo"] = g["importe_mo"].apply(lambda s: s[s > 0].sum()).round(2)
    doc["suma_mxn"] = g["importe_mxn"].sum().round(2)
    doc["suma_mo"] = g["importe_mo"].sum().round(2)
    doc["cuadra"] = doc["suma_mxn"].abs() <= params.tolerancia_cuadre
    doc["captura_manual"] = g["captura_manual"].any()
    # Atributos que deberían ser constantes dentro del documento (prueba de consistencia)
    for col in ["usuario", "tipo_doc", "transaccion", "fecha_contable", "fecha_creacion", "periodo", "moneda", "tp_afec"]:
        doc[f"nunique_{col}"] = g[col].nunique()

    fc, fcr = doc["fecha_contable"], doc["fecha_creacion"]
    doc["mes"] = fc.dt.month
    doc["dia_semana"] = fc.dt.weekday.map(dict(enumerate(DIAS)))
    doc["rezago_dias"] = (fcr - fc).dt.days
    doc["rezago_mayor_max"] = doc["rezago_dias"] > params.rezago_max_dias
    doc["rezago_extremo"] = doc["rezago_dias"] > params.rezago_extremo_dias
    doc["fin_semana"] = (fc.dt.weekday >= 5) | (fcr.dt.weekday >= 5)
    doc["captura_manual_fin_semana"] = doc["captura_manual"] & doc["fin_semana"]
    doc["usuario_baja_a_fecha"] = doc["fecha_baja_usuario"].notna() & (fcr > doc["fecha_baja_usuario"])
    doc["usuario_activo_a_fecha"] = ~doc["usuario_baja_a_fecha"]
    doc["usuario_generico"] = doc["tipo_usuario"].eq("Genérico")
    doc["usuario_sistema"] = doc["tipo_usuario"].eq("Sistema")
    doc["usuario_otra_sociedad"] = doc["usuario_sociedad"] != doc["sociedad"]
    doc["creado_post_corte"] = fcr > pd.Timestamp(params.fecha_corte)
    doc["fecha_creacion_futura"] = fcr > pd.Timestamp(params.fecha_referencia)
    doc["importe_redondo"] = _round_flag(doc["monto_mxn"], params)
    doc["justo_bajo_umbral"] = _below_threshold(doc["monto_mxn"], params)
    doc["origen_difiere_catalogo"] = doc["captura_manual"] != doc["tipo_doc_origen"].eq("Manual")

    tok = ln["cuenta"] + ":" + ln["dh"]
    doc["combinacion"] = tok.groupby(ln["doc_id"]).agg(lambda s: "|".join(sorted(set(s))))
    doc["combinacion_cuentas"] = g["cuenta"].agg(lambda s: "|".join(sorted(set(s))))
    doc["combinacion_grupos"] = g["grupo_analisis"].agg(lambda s: "|".join(sorted(set(s.dropna()))))
    present = pd.crosstab(ln["doc_id"], ln["grupo_analisis"]) > 0
    for grp in GRUPOS:
        doc[f"tiene_{grp}"] = present[grp].reindex(doc.index, fill_value=False) if grp in present else False

    doc["n_senales_control"] = doc[["usuario_baja_a_fecha", "usuario_generico", "captura_manual_fin_semana",
                                    "creado_post_corte", "rezago_extremo", "importe_redondo"]].sum(axis=1)
    doc.index.name = "doc_id"
    return doc.reset_index()


def atributos_df() -> pd.DataFrame:
    return pd.DataFrame(ATRIBUTOS, columns=["nivel", "atributo", "formula"])
