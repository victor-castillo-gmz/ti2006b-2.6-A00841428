"""Limpieza y acondicionamiento (capa raw -> limpio).

Cada transformación aplica una regla de tratamiento (RN-xx) de la bitácora de
inconsistencias (ver `quality.py` y docs/BITACORA_INCONSISTENCIAS.md).
Principio rector (RN-11): **no se elimina ningún documento ni partida**; los
problemas se marcan con banderas, nunca se borran.

La misma lógica está replicada en SQL en `sql/02_limpio.sql`.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Textos
# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")


def normalize_text(value):
    """RN-07: quita espacios no separables (U+00A0), espacios dobles y bordes.

    Conserva acentos y mayúsculas (solo normaliza a NFC). NaN se queda NaN.
    """
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return value
    s = unicodedata.normalize("NFC", str(value)).replace(" ", " ")
    return _WS.sub(" ", s).strip()


# Sinónimos de rubro -> nombre canónico (RN-07). Todo lo demás conserva su nombre limpio.
RUBRO_CANONICO = {
    "Efectivo": "Efectivo y equivalentes",
    "Gastos de Administracion": "Gastos de Administración",
    "Efectivo - Deposito Liquidación Vendedores": "Efectivo - Depósito Liquidación Vendedores",
}

# Rubro canónico -> grupo de análisis (RN-09). Es el nivel al que se escriben las reglas del socio.
GRUPO_POR_RUBRO = {
    "Efectivo y equivalentes": "EFECTIVO",
    "Caja Chica y fondo fijo": "EFECTIVO",
    "Efectivo - Depósito Liquidación Vendedores": "EFECTIVO",
    "Ingresos": "INGRESOS",
    "Ventas": "INGRESOS",
    "Gastos": "GASTOS",
    "Gastos de Administración": "GASTOS",
    "Otros Gastos": "GASTOS",
    "Costo": "COSTO",
    "Clientes": "CLIENTES",
    "Inventarios": "INVENTARIOS",
    "Activo fijo": "ACTIVO_FIJO",
    "Propiedad, Planta y Equipo": "ACTIVO_FIJO",
    "Terrenos": "ACTIVO_FIJO",
    "Inversiones en proceso": "INVERSIONES_PROCESO",
    "Inversiones en proceso Intangibles": "INVERSIONES_PROCESO",
    "Otros activos": "OTROS_ACTIVOS",
    "Proveedores - FAR": "PROVEEDORES_FAR",
    "Proveedores": "PASIVOS",
    "Pasivos": "PASIVOS",
    "Impuestos": "IMPUESTOS",
    "Provisiones": "PROVISIONES",
    "Provisiones Nómina": "PROVISIONES",
    "Capital": "CAPITAL",
}

# Clase de balance de cada grupo, y naturaleza "normal" esperada del grupo.
CLASE_POR_GRUPO = {
    "EFECTIVO": "Activo", "CLIENTES": "Activo", "INVENTARIOS": "Activo", "ACTIVO_FIJO": "Activo",
    "INVERSIONES_PROCESO": "Activo", "OTROS_ACTIVOS": "Activo",
    "PASIVOS": "Pasivo", "PROVEEDORES_FAR": "Pasivo", "IMPUESTOS": "Pasivo", "PROVISIONES": "Pasivo",
    "CAPITAL": "Capital",
    "INGRESOS": "Resultados", "GASTOS": "Resultados", "COSTO": "Resultados",
}
NATURALEZA_NORMAL_POR_CLASE = {"Activo": "Deudora", "Pasivo": "Acreedora", "Capital": "Acreedora"}

# RN-08: unifica dos vocabularios de naturaleza.
NATURALEZA_CANONICA = {"Activo": "Deudora", "Deudora": "Deudora", "Pasivo": "Acreedora",
                       "Acreedora": "Acreedora", "Resultados": "Resultados"}

TIPO_USUARIO_CANONICO = {"Dialog": "Persona", "Sistema": "Sistema", "Genérico": "Genérico"}


# ---------------------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------------------
def clean_cuentas(cat: pd.DataFrame) -> pd.DataFrame:
    df = cat.copy()
    for c in df.columns:
        df[c] = df[c].map(normalize_text)
    df["rubro_original"] = cat["Rubro"]
    df["rubro"] = df["Rubro"].map(lambda r: RUBRO_CANONICO.get(r, r))
    df["grupo_analisis"] = df["rubro"].map(GRUPO_POR_RUBRO)
    df["clase"] = df["grupo_analisis"].map(CLASE_POR_GRUPO)
    df["naturaleza"] = df["Naturaleza"].map(NATURALEZA_CANONICA)
    normal = df["clase"].map(NATURALEZA_NORMAL_POR_CLASE)
    # Cuenta complementaria: su naturaleza es contraria a la normal de su clase
    # (ej. Depreciación acumulada dentro de Activo fijo, Estimación de incobrables dentro de Clientes).
    df["es_complementaria"] = normal.notna() & df["naturaleza"].isin(["Deudora", "Acreedora"]) & (df["naturaleza"] != normal)
    desc = df["txtAccDesc"].fillna("")
    df["es_impuesto"] = desc.str.match(r"^(?:IVA|ISR|IEPS)\b")
    df["es_iva_trasladado"] = desc.str.contains(r"\bIVA trasladado\b", case=False)
    df["es_iva_acreditable"] = desc.str.contains(r"\bIVA (?:acreditable|pendiente de acreditar)\b", case=False)
    out = df.rename(columns={"txtAccNo": "cuenta", "txtAccDesc": "cuenta_desc", "Naturaleza": "naturaleza_original"})
    return out[["cuenta", "cuenta_desc", "rubro", "rubro_original", "grupo_analisis", "clase", "naturaleza",
                "naturaleza_original", "es_complementaria", "es_impuesto", "es_iva_trasladado", "es_iva_acreditable"]]


def clean_tipos_doc(td: pd.DataFrame) -> pd.DataFrame:
    df = td.apply(lambda s: s.map(normalize_text))
    return df.rename(columns={"txtDocType": "tipo_doc", "Descripcion": "tipo_doc_desc", "Origen": "tipo_doc_origen"})


def clean_sociedades(soc: pd.DataFrame) -> pd.DataFrame:
    df = soc.apply(lambda s: s.map(normalize_text))
    return df.rename(columns={"txtCia": "sociedad", "Sociedad": "sociedad_nombre", "Pais": "pais", "Moneda": "moneda_funcional"})


def clean_usuarios(us: pd.DataFrame) -> pd.DataFrame:
    df = us.apply(lambda s: s.map(normalize_text))
    df["fecha_baja"] = pd.to_datetime(df["FechaBaja"], format="%Y%m%d", errors="coerce")
    df["tipo_usuario"] = df["TipoUsuario"].map(TIPO_USUARIO_CANONICO).fillna(df["TipoUsuario"])
    df = df.rename(columns={"txtUserId": "usuario", "Nombre": "usuario_nombre", "Area": "area",
                            "txtCia": "usuario_sociedad", "txtUserIdpos": "usuario_pos", "Estatus": "estatus"})
    return df[["usuario", "usuario_nombre", "area", "usuario_sociedad", "usuario_pos", "estatus", "fecha_baja", "tipo_usuario"]]


# ---------------------------------------------------------------------------
# Registros (partidas)
# ---------------------------------------------------------------------------
def make_doc_id(sociedad: pd.Series, anio: pd.Series, num_doc: pd.Series) -> pd.Series:
    """RN-01: la llave del documento es sociedad + año + número. Nunca el número solo."""
    return sociedad.astype(str) + "-" + anio.astype(str) + "-" + num_doc.astype(str)


def clean_registros(reg: pd.DataFrame) -> pd.DataFrame:
    """Castea tipos y renombra a snake_case en español. No agrega ni quita filas."""
    r = reg.copy()
    for c in ["txtCia", "txtAccNo", "txtAccDesc", "txtTrans", "txtDocNo", "txtDocType", "txt_D/H", "txtUserId",
              "txtUserIdpos", "txtCurncy", "txtUnit", "txtPosicion", "txtTpAfec"]:
        r[c] = r[c].map(normalize_text)

    out = pd.DataFrame({
        "sociedad": r["txtCia"],
        "anio": pd.to_numeric(r["txtYear"], errors="coerce").astype("Int64"),
        "num_doc": r["txtDocNo"],
        "num_linea": pd.to_numeric(r["txtBatchNo"], errors="coerce").astype("Int64"),
        "cuenta": r["txtAccNo"],
        "cuenta_desc_registro": r["txtAccDesc"],
        "transaccion": r["txtTrans"],
        "tipo_doc": r["txtDocType"],
        "dh": r["txt_D/H"],
        "usuario": r["txtUserId"],
        "usuario_pos_registro": r["txtUserIdpos"],
        "periodo": pd.to_numeric(r["txtPeriod"], errors="coerce").astype("Int64"),
        "moneda": r["txtCurncy"],
        "importe_mo": pd.to_numeric(r["varAmt"], errors="coerce"),
        "tc_original": pd.to_numeric(r["txtTC"], errors="coerce"),
        "importe_mxn": pd.to_numeric(r["valAmt_mxp"], errors="coerce"),
        "unidades": pd.to_numeric(r["txtUnitNo"], errors="coerce"),   # RN-06: vacíos se quedan vacíos
        "unidad": r["txtUnit"],
        "posicion": r["txtPosicion"],
        "tp_afec": r["txtTpAfec"],
        # RN-03: fechas AAAAMMDD -> fecha. errors='coerce' para poder contar inválidas.
        "fecha_contable": pd.to_datetime(r["datGLdate"], format="%Y%m%d", errors="coerce"),
        "fecha_creacion": pd.to_datetime(r["txtGLcreate"], format="%Y%m%d", errors="coerce"),
    })
    # RN-05: el TC de las partidas en pesos es 1 (en la fuente viene 0).
    out["tc_aplicado"] = np.where((out["moneda"] == "MXN") & (out["tc_original"] == 0), 1.0, out["tc_original"])
    # RN-04: una captura es manual cuando txtTpAfec = 'M' (no se usa el origen del catálogo).
    out["captura_manual"] = out["tp_afec"].eq("M")
    # Posición: MONEDA-CENTRO-AREA (3 segmentos observados en el 100% de las partidas).
    parts = out["posicion"].str.split("-", n=2, expand=True)
    out["pos_moneda"], out["pos_centro"], out["pos_area"] = parts[0], parts[1], parts[2]
    out["doc_id"] = make_doc_id(out["sociedad"], out["anio"], out["num_doc"])
    out["cargo_mxn"] = np.where(out["dh"] == "S", out["importe_mxn"], 0.0)
    out["abono_mxn"] = np.where(out["dh"] == "H", -out["importe_mxn"], 0.0)
    cols = ["doc_id"] + [c for c in out.columns if c != "doc_id"]
    return out[cols]


def clean_all(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    return {
        "lineas": clean_registros(raw["Registros"]),
        "cuentas": clean_cuentas(raw["Cat_Cuentas"]),
        "tipos_doc": clean_tipos_doc(raw["Cat_TiposDoc"]),
        "sociedades": clean_sociedades(raw["Cat_Sociedades"]),
        "usuarios": clean_usuarios(raw["Cat_Usuarios"]),
    }
