"""Motor de reglas declarativas (versión Python; la versión SQL vive en /sql).

Una regla es un diccionario (JSON) — nunca código — con esta forma:

    {
      "id": "R4", "nombre": "Pasivos o provisiones vs Ingresos", "riesgo": "...",
      "tipo": "no_deben_coexistir" | "deben_coexistir",
      "lado_a": {"grupo": [...], "rubro": [...], "cuenta": [...], "dh": "S"|"H"|null,
                 "excluir_cuentas": [...], "excluir_si": ["es_impuesto", "es_complementaria", ...]},
      "lado_b": { ...mismo formato... },
      "filtros": {"tipo_doc": [...], "transaccion": [...], "captura": "manual"|"automatica",
                  "usuario": [...], "tipo_usuario": [...], "sociedad": [...], "pais": [...],
                  "monto_min": n, "monto_max": n, "rezago_min": n, "rezago_max": n},
      "excepciones": [{"motivo": "...", "cuenta_presente": [...], "tipo_doc": [...],
                       "transaccion": [...], "tipo_usuario": [...], "usuario": [...],
                       "combinacion": [...]}],
      "activa": true, "severidad": "alta"|"media"|"baja"
    }

Semántica:
* Una partida "pertenece a un lado" si cumple todos los criterios no vacíos del lado
  (grupo/rubro/cuenta se combinan con OR entre sí; dh y exclusiones con AND).
* no_deben_coexistir: el documento viola la regla si tiene ≥1 partida del lado A y ≥1
  partida *distinta* del lado B.
* deben_coexistir: el documento viola la regla si tiene partidas del lado A pero ninguna del lado B.
* filtros: restringen el universo de documentos a los que aplica la regla.
* excepciones: un documento que viola la regla pero cumple *todos* los criterios de alguna
  excepción queda como "explicado" (no se cuenta como excepción activa, pero se reporta).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

REGLAS_DIR = Path(__file__).resolve().parent / "reglas"

_ACCOUNT_FLAGS = ["es_impuesto", "es_complementaria", "es_iva_trasladado", "es_iva_acreditable"]


def load_rules(name: str = "reglas_socio.json") -> list[dict]:
    path = Path(name) if Path(name).is_absolute() else REGLAS_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def _side_mask(ln: pd.DataFrame, side: dict) -> pd.Series:
    if not side:
        return pd.Series(False, index=ln.index)
    any_crit = pd.Series(False, index=ln.index)
    has_crit = False
    for key, col in (("grupo", "grupo_analisis"), ("rubro", "rubro"), ("cuenta", "cuenta")):
        vals = side.get(key)
        if vals:
            has_crit = True
            any_crit |= ln[col].isin(vals)
    m = any_crit if has_crit else pd.Series(True, index=ln.index)
    if side.get("dh"):
        m &= ln["dh"].eq(side["dh"])
    if side.get("excluir_cuentas"):
        m &= ~ln["cuenta"].isin(side["excluir_cuentas"])
    for flag in side.get("excluir_si", []) or []:
        if flag not in _ACCOUNT_FLAGS:
            raise ValueError(f"Bandera desconocida en excluir_si: {flag}")
        m &= ~ln[flag].fillna(False).astype(bool)
    return m


def _doc_filter(doc: pd.DataFrame, f: dict | None) -> pd.Series:
    m = pd.Series(True, index=doc.index)
    if not f:
        return m
    for key in ("tipo_doc", "transaccion", "usuario", "tipo_usuario", "sociedad", "pais", "area"):
        if f.get(key):
            m &= doc[key].isin(f[key])
    if f.get("captura") == "manual":
        m &= doc["captura_manual"]
    elif f.get("captura") == "automatica":
        m &= ~doc["captura_manual"]
    if f.get("monto_min") is not None:
        m &= doc["monto_mxn"] >= f["monto_min"]
    if f.get("monto_max") is not None:
        m &= doc["monto_mxn"] <= f["monto_max"]
    if f.get("rezago_min") is not None:
        m &= doc["rezago_dias"] >= f["rezago_min"]
    if f.get("rezago_max") is not None:
        m &= doc["rezago_dias"] <= f["rezago_max"]
    return m


def _exception_mask(doc: pd.DataFrame, accounts_by_doc: pd.Series, exc: dict) -> pd.Series:
    m = pd.Series(True, index=doc.index)
    if exc.get("cuenta_presente"):
        want = set(exc["cuenta_presente"])
        m &= accounts_by_doc.reindex(doc.index).map(lambda s: bool(want & s) if isinstance(s, (set, frozenset)) else False)
    for key in ("tipo_doc", "transaccion", "usuario", "tipo_usuario", "sociedad", "pais", "combinacion"):
        if exc.get(key):
            m &= doc[key].isin(exc[key])
    return m


def evaluate_rule(rule: dict, ln: pd.DataFrame, doc: pd.DataFrame) -> pd.DataFrame:
    """Devuelve un DataFrame por documento afectado: doc_id, regla_id, estado ('excepcion'|'explicado'), motivo.

    `ln` = partidas enriquecidas (con grupo_analisis, rubro, banderas de cuenta);
    `doc` = tabla de documentos (index cualquiera, con columna doc_id).
    """
    d = doc.set_index("doc_id")
    a = _side_mask(ln, rule.get("lado_a", {}))
    b = _side_mask(ln, rule.get("lado_b", {}))
    na = a.groupby(ln["doc_id"]).sum()
    nb = b.groupby(ln["doc_id"]).sum()
    nab = (a & b).groupby(ln["doc_id"]).sum()
    if rule["tipo"] == "no_deben_coexistir":
        # Requiere partidas distintas: si una misma partida cumple A y B no cuenta doble.
        viol = (na > 0) & (nb > 0) & ((na + nb - nab) >= 2)
    elif rule["tipo"] == "deben_coexistir":
        viol = (na > 0) & (nb == 0)
    else:
        raise ValueError(f"Tipo de regla desconocido: {rule['tipo']}")
    viol = viol.reindex(d.index, fill_value=False) & _doc_filter(d, rule.get("filtros"))
    ids = viol[viol].index
    out = pd.DataFrame({"doc_id": ids, "regla_id": rule["id"], "estado": "excepcion", "motivo": None})
    if len(ids) and rule.get("excepciones"):
        acc = ln[ln["doc_id"].isin(ids)].groupby("doc_id")["cuenta"].agg(lambda s: frozenset(s))
        sub = d.loc[ids]
        explained = pd.Series(False, index=ids)
        motivo = pd.Series(None, index=ids, dtype=object)
        for exc in rule["excepciones"]:
            em = _exception_mask(sub, acc, exc) & ~explained
            motivo[em] = exc.get("motivo", "excepción configurada")
            explained |= em
        out["estado"] = np.where(explained.values, "explicado", "excepcion")
        out["motivo"] = motivo.values
    return out


def evaluate_rules(rules: list[dict], ln: pd.DataFrame, doc: pd.DataFrame, only_active: bool = True) -> pd.DataFrame:
    frames = [evaluate_rule(r, ln, doc) for r in rules if r.get("activa", True) or not only_active]
    if not frames:
        return pd.DataFrame(columns=["doc_id", "regla_id", "estado", "motivo"])
    return pd.concat(frames, ignore_index=True)


def summarize(hits: pd.DataFrame, doc: pd.DataFrame, rules: list[dict]) -> pd.DataFrame:
    """Resumen por regla: documentos y monto en excepción vs explicados."""
    d = doc.set_index("doc_id")
    rows = []
    for r in rules:
        h = hits[hits.regla_id == r["id"]]
        exc = h[h.estado == "excepcion"].doc_id
        expl = h[h.estado == "explicado"].doc_id
        rows.append({"regla": r["id"], "nombre": r["nombre"], "tipo": r["tipo"], "activa": r.get("activa", True),
                     "docs_excepcion": len(exc), "monto_excepcion_mxn": float(d.loc[exc, "monto_mxn"].sum()),
                     "docs_explicados": len(expl), "monto_explicado_mxn": float(d.loc[expl, "monto_mxn"].sum()),
                     "pct_docs_universo": round(100 * len(exc) / len(d), 3)})
    return pd.DataFrame(rows)


def rule_score(hits: pd.DataFrame, doc: pd.DataFrame, rules: list[dict]) -> pd.Series:
    """Score de la línea base de reglas: Σ pesos de severidad de las reglas violadas (estado 'excepcion')."""
    w = {"alta": 3.0, "media": 2.0, "baja": 1.0}
    sev = {r["id"]: w.get(r.get("severidad", "media"), 2.0) for r in rules}
    h = hits[hits.estado == "excepcion"]
    s = h.assign(w=h.regla_id.map(sev)).groupby("doc_id").w.sum()
    return s.reindex(doc["doc_id"]).fillna(0.0).set_axis(doc.index)
