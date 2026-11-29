"""Vector de características por documento (Fase 3): atributos tabulares + atributos del grafo.

Todo se calcula sobre el dataset que se recibe (original o copia con anomalías inyectadas), así
cada corrida del benchmark mide la rareza *dentro de su propio universo*, como pasaría en producción.

Convención: valores más altos = más atípico.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import graph as gr

FEATURES_GRAFO = ["rareza_combo", "rareza_combo_usuario", "rareza_combo_tipodoc", "rareza_cuenta_usuario",
                  "rareza_arista", "pmi_min_inv", "rareza_flujo", "n_comunidades", "distancia_pares"]
FEATURES_TABULARES = ["log_monto", "z_monto_combo", "rezago_log", "captura_manual", "fin_semana",
                      "usuario_baja_a_fecha", "usuario_generico", "usuario_sistema", "creado_post_corte",
                      "importe_redondo", "justo_bajo_umbral", "n_lineas"]
FEATURES = FEATURES_GRAFO + FEATURES_TABULARES

DESCRIPCION = {
    "rareza_combo": "−log P(combinación): qué tan rara es la combinación de cuentas+S/H en todo el universo",
    "rareza_combo_usuario": "−log P(combinación | usuario) con suavizado de Laplace: qué tan rara es para ESTE usuario",
    "rareza_combo_tipodoc": "−log P(combinación | tipo de documento)",
    "rareza_cuenta_usuario": "máx. sobre sus cuentas de −log P(cuenta | usuario): el usuario casi nunca toca alguna de estas cuentas",
    "rareza_arista": "−log(frecuencia de su arista más rara en el grafo de co-ocurrencia / N)",
    "pmi_min_inv": "−(PMI mínimo de sus pares de cuentas): pares que aparecen juntos menos de lo esperado",
    "rareza_flujo": "−log(frecuencia de su flujo cargo→abono más raro / N)",
    "n_comunidades": "número de comunidades (ciclos contables) que toca el documento",
    "distancia_pares": "distancia coseno del usuario al perfil de su área (0 para interfaces)",
    "log_monto": "log(1 + monto MXN)",
    "z_monto_combo": "|z robusto| del log-monto dentro de su combinación (mediana y MAD)",
    "rezago_log": "log(1 + días entre contabilización y creación)",
    "captura_manual": "1 si es captura manual", "fin_semana": "1 si cae en sábado o domingo",
    "usuario_baja_a_fecha": "1 si el usuario ya estaba dado de baja", "usuario_generico": "1 si el usuario es genérico",
    "usuario_sistema": "1 si el usuario es interfaz", "creado_post_corte": "1 si se creó después del corte",
    "importe_redondo": "1 si el monto es redondo y relevante", "justo_bajo_umbral": "1 si el monto está justo debajo de un umbral",
    "n_lineas": "número de partidas",
}


def _neglog(p: pd.Series) -> pd.Series:
    return -np.log(np.clip(p, 1e-12, 1.0))


def build_features(ln: pd.DataFrame, doc: pd.DataFrame, cuentas: pd.DataFrame, alpha: float = 1.0,
                   memb: dict | None = None) -> pd.DataFrame:
    """Devuelve un DataFrame indexado por doc_id con FEATURES (y columnas auxiliares)."""
    d = doc.set_index("doc_id")
    n = len(d)
    X = pd.DataFrame(index=d.index)

    # --- Rareza de la combinación (marginal y condicional) ----------------------------------
    combo = d.combinacion
    K = combo.nunique()
    X["rareza_combo"] = _neglog(combo.map(combo.value_counts()) / n)
    for col, name in (("usuario", "rareza_combo_usuario"), ("tipo_doc", "rareza_combo_tipodoc")):
        n_gc = d.groupby([col, "combinacion"]).size()
        n_g = d.groupby(col).size()
        num = pd.Series(list(zip(d[col], combo)), index=d.index).map(n_gc)
        X[name] = _neglog((num + alpha) / (d[col].map(n_g) + alpha * K))

    # --- Cuenta rara para el usuario ---------------------------------------------------------
    ua = ln[["doc_id", "usuario", "cuenta"]].drop_duplicates()
    A = ua.cuenta.nunique()
    n_ua = ua.groupby(["usuario", "cuenta"]).size()
    n_u = d.groupby("usuario").size()
    p = (pd.Series(list(zip(ua.usuario, ua.cuenta)), index=ua.index).map(n_ua) + alpha) / (ua.usuario.map(n_u) + alpha * A)
    X["rareza_cuenta_usuario"] = _neglog(p).groupby(ua.doc_id).max().reindex(d.index)

    # --- Rareza de aristas (co-ocurrencia) y PMI -------------------------------------------------
    pairs = gr.doc_account_pairs(ln)
    e_cnt = pairs.groupby(["cuenta_a", "cuenta_b"]).size()
    node_cnt = ln[["doc_id", "cuenta"]].drop_duplicates().groupby("cuenta").size()
    key = pd.MultiIndex.from_frame(pairs[["cuenta_a", "cuenta_b"]])
    pairs["cnt"] = e_cnt.reindex(key).values
    pairs["pmi"] = np.log((pairs.cnt / n) / ((pairs.cuenta_a.map(node_cnt) / n) * (pairs.cuenta_b.map(node_cnt) / n)))
    gp = pairs.groupby("doc_id")
    X["rareza_arista"] = _neglog(gp.cnt.min() / n).reindex(d.index).fillna(0.0)
    X["pmi_min_inv"] = (-gp.pmi.min()).reindex(d.index).fillna(0.0)

    # --- Rareza del flujo dirigido cargo → abono ---------------------------------------------------
    deb = ln.loc[ln.dh == "S", ["doc_id", "cuenta"]].drop_duplicates()
    cre = ln.loc[ln.dh == "H", ["doc_id", "cuenta"]].drop_duplicates()
    f = deb.merge(cre, on="doc_id", suffixes=("_c", "_a"))
    f_cnt = f.groupby(["cuenta_c", "cuenta_a"]).doc_id.nunique()
    f["cnt"] = f_cnt.reindex(pd.MultiIndex.from_frame(f[["cuenta_c", "cuenta_a"]])).values
    X["rareza_flujo"] = _neglog(f.groupby("doc_id").cnt.min() / n).reindex(d.index).fillna(0.0)

    # --- Comunidades (se recalculan sobre este universo) ----------------------------------------
    if memb is None:
        G = gr.cooccurrence_graph(ln, doc, cuentas)
        memb = gr.leiden(G, weight="docs", resolution=1.0, seed=42)
    X["n_comunidades"] = gr.crossing_docs(ln, memb).reindex(d.index).fillna(1).astype(float)

    # --- Distancia a pares (usuario) ----------------------------------------------------------
    pdist = gr.peer_distance(doc, ln).set_index("usuario").distancia_pares
    X["distancia_pares"] = d.usuario.map(pdist).fillna(0.0)

    # --- Tabulares ------------------------------------------------------------------------------
    X["log_monto"] = np.log1p(d.monto_mxn)
    lm = X.log_monto
    grp = lm.groupby(combo)
    med = grp.transform("median")
    mad = grp.transform(lambda s: (s - s.median()).abs().median())
    cnt = combo.map(combo.value_counts())
    gmed, gmad = lm.median(), (lm - lm.median()).abs().median()
    small = cnt < 5
    med = med.where(~small, gmed)
    mad = mad.where(~small, gmad)
    X["z_monto_combo"] = ((lm - med) / (1.4826 * mad + 1e-6)).abs().clip(upper=20)
    X["rezago_log"] = np.log1p(d.rezago_dias.clip(lower=0))
    for c in ["captura_manual", "fin_semana", "usuario_baja_a_fecha", "usuario_generico", "usuario_sistema",
              "creado_post_corte", "importe_redondo", "justo_bajo_umbral"]:
        X[c] = d[c].astype(float)
    X["n_lineas"] = d.n_lineas.astype(float)
    return X[FEATURES].astype(float)
