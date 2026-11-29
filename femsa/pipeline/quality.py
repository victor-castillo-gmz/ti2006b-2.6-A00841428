"""Perfilado de columnas, pruebas de calidad y bitácora de inconsistencias.

Todas las cifras de la bitácora se calculan aquí a partir de los datos; nada
está escrito a mano. La numeración INC-xx / RN-xx continúa la del Avance de la
Etapa 2 del equipo para mantener la trazabilidad con el reporte escolar.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import PARAMS, Parametros


# ---------------------------------------------------------------------------
# Perfilado
# ---------------------------------------------------------------------------
def _infer_kind(s: pd.Series) -> str:
    non_null = s.dropna()
    if non_null.empty:
        return "vacía"
    num = pd.to_numeric(non_null, errors="coerce")
    if num.notna().all():
        if non_null.astype(str).str.fullmatch(r"\d{8}").all() and num.between(19000101, 21001231).all():
            return "fecha AAAAMMDD (texto)"
        return "numérico (texto)" if non_null.map(type).eq(str).all() else "numérico"
    return "texto"


def profile_column(s: pd.Series, top: int = 5) -> dict:
    n = len(s)
    nulls = int(s.isna().sum())
    kind = _infer_kind(s)
    out = {"columna": s.name, "tipo_inferido": kind, "filas": n, "nulos": nulls,
           "pct_nulos": round(100 * nulls / n, 2) if n else 0.0, "cardinalidad": int(s.nunique(dropna=True))}
    non_null = s.dropna()
    if kind.startswith("numérico") or kind.startswith("fecha"):
        num = pd.to_numeric(non_null, errors="coerce")
        out.update({"min": num.min(), "max": num.max(),
                    "media": round(float(num.mean()), 4) if kind.startswith("numérico") else None})
    else:
        lens = non_null.astype(str).str.len()
        out.update({"min": f"len {lens.min()}" if len(lens) else None, "max": f"len {lens.max()}" if len(lens) else None,
                    "media": None})
    if kind.startswith("numérico") and out["cardinalidad"] > 1000:
        # Importes individuales no se publican (confidencialidad): basta con el rango.
        out["top_valores"] = "(alta cardinalidad: se reporta solo el rango)"
    else:
        vc = non_null.astype(str).value_counts().head(top)
        out["top_valores"] = "; ".join(f"{k} ({v:,})" for k, v in vc.items())
    return out


def profile_sheet(df: pd.DataFrame, top: int = 5) -> pd.DataFrame:
    return pd.DataFrame([profile_column(df[c], top) for c in df.columns])


# ---------------------------------------------------------------------------
# Pruebas de calidad
# ---------------------------------------------------------------------------
def quality_checks(raw: dict[str, pd.DataFrame], clean: dict[str, pd.DataFrame], ln: pd.DataFrame,
                   doc: pd.DataFrame, params: Parametros = PARAMS) -> pd.DataFrame:
    """Batería de pruebas. Cada fila: prueba, resultado numérico, esperado, ok."""
    reg = raw["Registros"]
    l = clean["lineas"]
    cat, td, soc, us = raw["Cat_Cuentas"], raw["Cat_TiposDoc"], raw["Cat_Sociedades"], raw["Cat_Usuarios"]
    res = []

    def add(area, prueba, valor, esperado, ok, nota=""):
        res.append({"area": area, "prueba": prueba, "valor": valor, "esperado": esperado, "ok": bool(ok), "nota": nota})

    add("Importación", "Partidas cargadas", len(reg), "200,000", len(reg) == 200_000)
    add("Importación", "Documentos (llave sociedad+año+número)", doc.shape[0], "84,893", doc.shape[0] == 84_893)
    add("Duplicados", "Filas idénticas repetidas", int(reg.duplicated().sum()), 0, reg.duplicated().sum() == 0)
    key_dup = l.duplicated(["doc_id", "num_linea"]).sum()
    add("Duplicados", "Llave de partida (doc_id, num_linea) repetida", int(key_dup), 0, key_dup == 0)
    add("Tipos", "Fechas contables inválidas", int(l.fecha_contable.isna().sum()), 0, l.fecha_contable.isna().sum() == 0)
    add("Tipos", "Fechas de creación inválidas", int(l.fecha_creacion.isna().sum()), 0, l.fecha_creacion.isna().sum() == 0)
    add("Tipos", "Importes no numéricos", int(l.importe_mxn.isna().sum() + l.importe_mo.isna().sum()), 0,
        l.importe_mxn.isna().sum() + l.importe_mo.isna().sum() == 0)
    descuadrados = int((~doc.cuadra).sum())
    add("Cuadre", "Documentos descuadrados en MXN (|Σ| > tolerancia)", descuadrados, 0, descuadrados == 0,
        f"tolerancia {params.tolerancia_cuadre}")
    desc_mo = int((doc.suma_mo.abs() > params.tolerancia_cuadre).sum())
    add("Cuadre", "Documentos descuadrados en moneda original", desc_mo, 0, desc_mo == 0)
    add("Cuadre", "Máximo |Σ importe_mxn| por documento", float(doc.suma_mxn.abs().max()), "≈ 0",
        doc.suma_mxn.abs().max() <= params.tolerancia_cuadre)
    signo = int((((l.dh == "S") & (l.importe_mxn < 0)) | ((l.dh == "H") & (l.importe_mxn > 0))).sum())
    add("Signo", "Partidas con signo contrario a su D/H", signo, 0, signo == 0)
    add("Signo", "Partidas con importe cero", int((l.importe_mxn == 0).sum()), 0, (l.importe_mxn == 0).sum() == 0)
    dif = (l.importe_mo * l.tc_aplicado - l.importe_mxn).abs()
    add("Conversión", "Máx |varAmt × TC_aplicado − valAmt_mxp| (MXN)", round(float(dif.max()), 4),
        f"≤ {params.tolerancia_conversion}", dif.max() <= params.tolerancia_conversion)
    add("Conversión", "Partidas que exceden la tolerancia de conversión", int((dif > params.tolerancia_conversion).sum()), 0,
        (dif > params.tolerancia_conversion).sum() == 0)
    mxn_tc0 = int(((l.moneda == "MXN") & (l.tc_original == 0)).sum())
    add("Conversión", "Partidas MXN con txtTC = 0 en la fuente (INC-03)", mxn_tc0, "documentado", True, "se corrige con RN-05")
    for name, col, catcol, catdf in [("cuenta", "txtAccNo", "txtAccNo", cat), ("tipo de documento", "txtDocType", "txtDocType", td),
                                     ("sociedad", "txtCia", "txtCia", soc), ("usuario", "txtUserId", "txtUserId", us)]:
        orph = int((~reg[col].isin(catdf[catcol])).sum())
        add("Integridad referencial", f"Partidas con {name} fuera de catálogo", orph, 0, orph == 0)
    orph_us = int((~us.txtCia.isin(soc.txtCia)).sum())
    add("Integridad referencial", "Usuarios con sociedad fuera de catálogo", orph_us, 0, orph_us == 0)
    for col in ["usuario", "tipo_doc", "transaccion", "fecha_contable", "fecha_creacion", "periodo", "moneda", "tp_afec"]:
        inc = int((doc[f"nunique_{col}"] > 1).sum())
        add("Consistencia de documento", f"Documentos con más de un valor de {col}", inc, 0, inc == 0)
    per_mes = int((l.periodo != l.fecha_contable.dt.month).sum())
    add("Consistencia", "Partidas con periodo ≠ mes de la fecha contable", per_mes, 0, per_mes == 0)
    anio = int((l.anio != l.fecha_contable.dt.year).sum())
    add("Consistencia", "Partidas con año ≠ año de la fecha contable", anio, 0, anio == 0)
    mon = l.merge(clean["sociedades"][["sociedad", "moneda_funcional"]], on="sociedad", how="left")
    mon_bad = int((mon.moneda != mon.moneda_funcional).sum())
    add("Consistencia", "Partidas con moneda ≠ moneda funcional de la sociedad", mon_bad, 0, mon_bad == 0)
    neg_lag = int((doc.rezago_dias < 0).sum())
    add("Fechas", "Documentos creados antes de su fecha contable", neg_lag, "documentado", True,
        "rezago negativo = registro anticipado")
    add("Fechas", "Rango fecha contable", f"{doc.fecha_contable.min().date()} a {doc.fecha_contable.max().date()}", "ene–sep 2026",
        doc.fecha_contable.min() >= pd.Timestamp("2026-01-01") and doc.fecha_contable.max() <= pd.Timestamp(params.fecha_corte))
    add("Fechas", "Rango fecha de creación", f"{doc.fecha_creacion.min().date()} a {doc.fecha_creacion.max().date()}",
        "documentado", True)
    # Numeración consecutiva por sociedad y tipo de documento
    nums = doc.assign(n=pd.to_numeric(doc.num_doc)).groupby(["sociedad", "tipo_doc"]).n.agg(["min", "max", "count"])
    gaps = int(((nums["max"] - nums["min"] + 1) - nums["count"]).clip(lower=0).sum())
    add("Numeración", "Huecos en la numeración por sociedad y tipo de documento", gaps, 0, gaps == 0)
    unmapped = ln.loc[ln.grupo_analisis.isna(), "cuenta"].nunique()
    add("Catálogo", "Cuentas con movimientos sin grupo de análisis", int(unmapped), 0, unmapped == 0)
    return pd.DataFrame(res)


# ---------------------------------------------------------------------------
# Bitácora de inconsistencias
# ---------------------------------------------------------------------------
@dataclass
class Inconsistencia:
    id: str
    titulo: str
    evidencia: str
    efecto: str
    regla: str
    tratamiento: str
    afectados: int


def bitacora(raw: dict[str, pd.DataFrame], clean: dict[str, pd.DataFrame], ln: pd.DataFrame, doc: pd.DataFrame,
             params: Parametros = PARAMS) -> pd.DataFrame:
    reg, cat, us = raw["Registros"], raw["Cat_Cuentas"], raw["Cat_Usuarios"]
    cc = clean["cuentas"]
    items: list[Inconsistencia] = []

    n_num = reg.txtDocNo.nunique()
    multi = int((reg.groupby("txtDocNo").txtCia.nunique() > 1).sum())
    tc0 = int(((reg.txtCurncy == "MXN") & (pd.to_numeric(reg.txtTC) == 0)).sum())
    unit_null = int(reg.txtUnitNo.isna().sum())
    unit_trans = reg.loc[reg.txtUnitNo.notna(), "txtTrans"].value_counts().to_dict()
    sa_auto = int(((doc.tipo_doc_origen == "Manual") & ~doc.captura_manual).sum())
    aut_man = int(((doc.tipo_doc_origen == "Automático") & doc.captura_manual).sum())
    otra = doc[doc.usuario_otra_sociedad]
    otra_users = otra.usuario.value_counts()
    post = int(doc.creado_post_corte.sum())
    fut = int(doc.fecha_creacion_futura.sum())
    max_cr = doc.fecha_creacion.max().date()
    rub_raw = cat.Rubro.nunique()
    rub_std = cc.rubro.nunique()
    nbsp = int(cat.Rubro.str.contains(" ", na=False).sum())
    nat_vals = sorted(cat.Naturaleza.dropna().unique())
    dup_desc = int(cat.txtAccDesc.duplicated().sum())
    len39 = int((cat.txtAccDesc.str.len() >= 39).sum())
    used = set(reg.txtAccNo)
    far = cc[cc.grupo_analisis == "PROVEEDORES_FAR"].cuenta
    wip = cc[cc.grupo_analisis == "INVERSIONES_PROCESO"].cuenta
    far_used = int(far.isin(used).sum())
    wip_used = int(wip.isin(used).sum())
    comp = cc[cc.es_complementaria & cc.cuenta.isin(used)]
    comp_docs = int(ln[ln.cuenta.isin(comp.cuenta)].doc_id.nunique())
    iva_tras = cc[cc.es_iva_trasladado & cc.cuenta.isin(used)]
    iva_docs = int(ln[ln.cuenta.isin(iva_tras.cuenta)].doc_id.nunique())
    iva_acr = cc[cc.es_iva_acreditable & cc.cuenta.isin(used)]
    sis = doc[doc.usuario_sistema]

    items += [
        Inconsistencia("INC-01", "Fechas, periodo, año y numéricos guardados como texto",
                       f"txtGLcreate y datGLdate vienen como AAAAMMDD en {len(reg):,} partidas; txtPeriod, txtYear, txtBatchNo y txtUnitNo son texto.",
                       "No se pueden restar fechas ni ordenar por periodo sin convertir.", "RN-03",
                       "Conversión explícita a fecha/entero (pd.to_datetime / CAST en SQL). 0 fechas inválidas.", len(reg)),
        Inconsistencia("INC-02", "Número de documento repetido entre sociedades",
                       f"{n_num:,} números distintos para {doc.shape[0]:,} documentos; {multi:,} números aparecen en más de una sociedad.",
                       "Contar o unir por número mezcla documentos de sociedades distintas.", "RN-01",
                       "Llave compuesta doc_id = sociedad-año-número.", multi),
        Inconsistencia("INC-03", "Tipo de cambio en cero para pesos",
                       f"{tc0:,} partidas en MXN tienen txtTC = 0.",
                       "Multiplicar por el tipo de cambio anula el importe.", "RN-05",
                       "tc_aplicado = 1 para MXN; el TC de COP y GTQ no se modifica.", tc0),
        Inconsistencia("INC-04", "Unidades casi vacías",
                       f"txtUnitNo/txtUnit vacíos en {unit_null:,} partidas ({100*unit_null/len(reg):.2f}%). Solo traen unidades: {unit_trans}.",
                       "Esperado: solo los movimientos de inventario llevan unidades.", "RN-06",
                       "Se conservan los vacíos; no se imputa.", unit_null),
        Inconsistencia("INC-05", "Origen del catálogo distinto a la marca de captura",
                       f"{sa_auto:,} documentos de clases que el catálogo marca como Manual traen txtTpAfec = A; {aut_man:,} de clases Automático traen M.",
                       "Contar capturas manuales por clase de documento da una cifra equivocada.", "RN-04",
                       "captura_manual = (txtTpAfec = 'M'); bandera origen_difiere_catalogo.", sa_auto + aut_man),
        Inconsistencia("INC-06", "Usuarios de sistema registran en sociedades distintas a la de su catálogo",
                       f"{len(otra):,} documentos de usuarios cuya sociedad de catálogo ≠ sociedad del documento: {otra_users.head(4).to_dict()}. "
                       f"Los usuarios de sistema comparten posición GT000000/MX000000 ({len(sis):,} documentos de sistema).",
                       "La sociedad del catálogo de usuarios no identifica dónde captura una interfaz; no es por sí sola una anomalía.", "RN-10",
                       "tipo_usuario (Persona/Sistema/Genérico) y bandera usuario_otra_sociedad; para interfaces no se interpreta como riesgo.", len(otra)),
        Inconsistencia("INC-07", "Fechas de creación posteriores al corte y a la fecha de referencia",
                       f"{post:,} documentos creados después del {params.fecha_corte} (máximo {max_cr}); {fut:,} con creación posterior al {params.fecha_referencia}.",
                       "Hay documentos con fechas que todavía no ocurren; pendiente confirmar con el socio si es efecto del dato sintético.", "RN-03, RN-12",
                       "Banderas creado_post_corte y fecha_creacion_futura; ninguno se elimina.", post),
        Inconsistencia("INC-08", "Catálogo de cuentas con texto sucio y vocabularios mezclados",
                       f"{rub_raw} rubros con variantes (ej. 'Efectivo' vs 'Efectivo y equivalentes'); {nbsp} rubros con espacios no separables; "
                       f"Naturaleza mezcla {nat_vals}; {dup_desc} descripciones repetidas y {len39} de 39+ caracteres (posible truncado).",
                       "Agrupar por rubro o naturaleza fragmenta los grupos.", "RN-07, RN-08, RN-09",
                       f"Normalización de texto, sinónimos de rubro ({rub_raw} → {rub_std}), naturaleza a Deudora/Acreedora/Resultados y grupo_analisis.", rub_raw),
        Inconsistencia("INC-09", "Catálogos más amplios que los registros",
                       f"Solo {len(used)} de {len(cat):,} cuentas, {reg.txtCia.nunique()} de {len(raw['Cat_Sociedades'])} sociedades y "
                       f"{reg.txtDocType.nunique()} de {len(raw['Cat_TiposDoc'])} clases de documento tienen movimientos.",
                       "No afecta el análisis, pero el catálogo no dice qué se espera ver.", "—",
                       "Se cargan los catálogos completos; el análisis usa las cuentas con movimientos.", len(cat) - len(used)),
        Inconsistencia("INC-10", "Sin movimientos en FAR ni en inversiones en proceso",
                       f"El catálogo tiene {len(far)} cuentas de Proveedores - FAR y {len(wip)} de inversiones en proceso; con movimientos: {far_used} y {wip_used}.",
                       "No se pueden probar los dos flujos de 'deben coexistir' del socio (FAR → CxP, inversión en proceso → activo).", "—",
                       "Las reglas se configuran igual; su cobertura se reporta como 0% hasta que lleguen datos reales.", len(far) + len(wip)),
        Inconsistencia("INC-11", "Balanzas contables pendientes",
                       "El archivo no incluye saldos por cuenta.",
                       "No se puede conciliar el libro mayor contra la balanza (integridad del universo).", "—",
                       "Pendiente de entrega por el socio; el pipeline deja lista la conciliación por sociedad-cuenta-mes.", 0),
        Inconsistencia("INC-12", "Cuentas complementarias dentro de rubros de activo",
                       f"{len(comp)} cuentas con movimientos tienen naturaleza contraria a su rubro: "
                       f"{'; '.join(comp.cuenta + ' ' + comp.cuenta_desc + ' (' + comp.rubro + ')')}. Aparecen en {comp_docs:,} documentos.",
                       "Las reglas 3 y 5 (Activos vs Gastos/Provisiones) marcan depreciaciones y estimaciones de incobrables normales.", "RN-13",
                       "Bandera es_complementaria en dim_cuenta; las reglas pueden excluirlas como excepción configurable.", comp_docs),
        Inconsistencia("INC-13", "IVA clasificado dentro de Pasivos / Otros activos",
                       f"IVA trasladado ({', '.join(iva_tras.cuenta)}) está en el rubro Pasivos y aparece en {iva_docs:,} documentos; "
                       f"el IVA acreditable ({', '.join(iva_acr.cuenta)}) está en Otros activos.",
                       "La regla 4 (Pasivos vs Ingresos) marca cada factura de venta normal: falso positivo masivo.", "RN-13",
                       "Bandera es_impuesto / es_iva_trasladado; se resuelve como excepción configurable de la regla, no en código.", iva_docs),
    ]
    return pd.DataFrame([i.__dict__ for i in items])


REGLAS_TRATAMIENTO = [
    ("RN-01", "La llave de un documento es sociedad + año + número. Nunca se usa el número solo."),
    ("RN-02", "El importe de análisis es el importe en pesos (valAmt_mxp). El importe en moneda original solo valida la conversión."),
    ("RN-03", "La fecha contable define el periodo. La fecha de creación solo mide rezago y documentos posteriores al corte."),
    ("RN-04", "Una captura es manual cuando txtTpAfec = 'M'. El origen del catálogo de clases no se usa para esto."),
    ("RN-05", "El tipo de cambio de las partidas en pesos es 1. El de COP y GTQ no se modifica."),
    ("RN-06", "Las unidades vacías se dejan vacías. No se imputa ningún valor."),
    ("RN-07", "Los textos se estandarizan sin espacios dobles ni no separables, con acentos y un solo nombre por rubro."),
    ("RN-08", "Naturaleza: Activo ≡ Deudora y Pasivo ≡ Acreedora. Resultados se conserva."),
    ("RN-09", "Cada cuenta se asigna a un grupo de análisis (EFECTIVO, INGRESOS, GASTOS, COSTO, CLIENTES, INVENTARIOS, "
              "ACTIVO_FIJO, INVERSIONES_PROCESO, OTROS_ACTIVOS, PASIVOS, PROVEEDORES_FAR, IMPUESTOS, PROVISIONES, CAPITAL). "
              "El mapeo es una tabla editable, no código."),
    ("RN-10", "Los usuarios se clasifican como Persona, Sistema o Genérico. A las interfaces no se les exige la sociedad del catálogo."),
    ("RN-11", "No se elimina ningún documento ni partida. Las señales de control marcan, no borran."),
    ("RN-12", "Fecha de corte, fecha de referencia, rezago máximo y umbrales viven en la tabla de parámetros."),
    ("RN-13", "Las cuentas de impuestos y las complementarias se marcan con banderas en el catálogo para que las reglas "
              "puedan excluirlas como excepciones configurables."),
]


def reglas_tratamiento_df() -> pd.DataFrame:
    return pd.DataFrame(REGLAS_TRATAMIENTO, columns=["id", "regla"])
