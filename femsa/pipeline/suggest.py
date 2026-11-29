"""Reglas sugeridas a partir del grafo (Fase 4).

Tres generadores, cada sugerencia trae su evidencia (soporte, monto, quién, dónde, ejemplos):

1. **arista_rara** — dos cuentas que casi nunca aparecen juntas (≤ 10 documentos) y que las reglas activas no
   cubren al 100%. Propone: `no_deben_coexistir` entre esas dos cuentas.
2. **par_de_grupos_raro** — dos grupos de análisis (p. ej. INVENTARIOS y PROVISIONES) que aparecen juntos en
   pocos documentos y que ninguna regla del socio contempla. Propone: `no_deben_coexistir` a nivel grupo.
3. **asociacion_fuerte** — reglas de asociación del grafo dirigido: cuando la cuenta A aparece con su D/H,
   la cuenta B aparece con su D/H en ≥ 97% de los casos (soporte ≥ 100). Los documentos que rompen el patrón
   son la evidencia. Propone: `deben_coexistir` (A ⇒ B).

El auditor acepta o rechaza cada sugerencia en la app; al aceptarla se convierte en regla (origen = 'sugerida').
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import graph as gr
from . import rules_engine as reng

UMBRAL_ARISTA_RARA = 10
UMBRAL_PAR_GRUPOS = 30
CONFIANZA_MIN = 0.97
SOPORTE_MIN = 100


def _evidencia(ids, doc: pd.DataFrame, scores: pd.Series | None, extra: dict | None = None) -> dict:
    d = doc.set_index("doc_id").loc[list(ids)]
    ej = list(d.index)
    if scores is not None:
        ej = list(scores.reindex(d.index).sort_values(ascending=False).index)
    ev = {"soporte_docs": int(len(d)), "monto_mxn": round(float(d.monto_mxn.sum()), 2),
          "usuarios": d.usuario.value_counts().head(5).to_dict(),
          "sociedades": d.groupby(["pais", "sociedad"]).size().rename("docs").reset_index().to_dict("records"),
          "tipos_doc": d.tipo_doc.value_counts().head(5).to_dict(),
          "manuales_pct": round(100 * float(d.captura_manual.mean()), 1), "ejemplos": ej[:8]}
    if extra:
        ev.update(extra)
    return ev


def generar(master: dict, reglas: list[dict], scores: pd.Series | None = None) -> pd.DataFrame:
    ln, doc, cuentas = master["lineas"], master["documentos"], master["cuentas"]
    desc = cuentas.set_index("cuenta").cuenta_desc
    grp = cuentas.set_index("cuenta").grupo_analisis
    hits = reng.evaluate_rules([r for r in reglas if r.get("activa", True)], ln, doc)
    cubiertos = set(hits[hits.estado == "excepcion"].doc_id)
    pares = gr.doc_account_pairs(ln)
    out = []

    # 1) Aristas raras
    e = pares.groupby(["cuenta_a", "cuenta_b"]).doc_id.apply(list)
    for (a, b), ids in e.items():
        if len(ids) > UMBRAL_ARISTA_RARA:
            continue
        pct_cub = 100 * np.mean([i in cubiertos for i in ids])
        if pct_cub >= 100:
            continue
        regla = {"nombre": f"{desc[a]} vs {desc[b]}", "tipo": "no_deben_coexistir",
                 "riesgo": "Relación entre cuentas casi inexistente en el universo: fuera del flujo normal de la transacción.",
                 "lado_a": {"cuenta": [a]}, "lado_b": {"cuenta": [b]}, "filtros": {}, "excepciones": [], "severidad": "media"}
        out.append({"clave": f"arista:{a}:{b}", "tipo": "arista_rara",
                    "titulo": f"{desc[a]} y {desc[b]} casi nunca van juntas",
                    "descripcion": f"Aparecen juntas en {len(ids)} de {len(doc):,} documentos; "
                                   f"{100 - pct_cub:.0f}% no lo detecta ninguna regla activa.",
                    "regla_propuesta": regla,
                    "evidencia": _evidencia(ids, doc, scores, {"pct_no_cubierto_por_reglas": round(100 - pct_cub, 1),
                                                               "grupos": [grp[a], grp[b]]})})

    # 2) Pares de grupos raros no contemplados por las reglas del socio
    pg = pares.assign(ga=pares.cuenta_a.map(grp), gb=pares.cuenta_b.map(grp))
    pg = pg[pg.ga != pg.gb]
    pg["par"] = [tuple(sorted(t)) for t in zip(pg.ga, pg.gb)]
    reglas_grupos = set()
    for r in reglas:
        for x in r.get("lado_a", {}).get("grupo", []) or []:
            for y in r.get("lado_b", {}).get("grupo", []) or []:
                reglas_grupos.add(tuple(sorted((x, y))))
    for par, g in pg.groupby("par"):
        ids = g.doc_id.unique()
        if len(ids) > UMBRAL_PAR_GRUPOS or par in reglas_grupos:
            continue
        regla = {"nombre": f"{par[0].title()} vs {par[1].title()}", "tipo": "no_deben_coexistir",
                 "riesgo": "Combinación de grupos de cuentas que no contempla ninguna regla y es muy poco frecuente.",
                 "lado_a": {"grupo": [par[0]], "excluir_si": ["es_complementaria"]}, "lado_b": {"grupo": [par[1]]},
                 "filtros": {}, "excepciones": [], "severidad": "media"}
        out.append({"clave": f"grupos:{par[0]}:{par[1]}", "tipo": "par_de_grupos_raro",
                    "titulo": f"Nueva correlación: {par[0].title()} con {par[1].title()}",
                    "descripcion": f"{len(ids)} documentos combinan estos dos grupos y ninguna regla del socio lo revisa.",
                    "regla_propuesta": regla, "evidencia": _evidencia(ids, doc, scores, {"grupos": list(par)})})

    # 3) Asociaciones fuertes (A con D/H ⇒ B con D/H)
    tok = ln.assign(t=ln.cuenta + ":" + ln.dh)[["doc_id", "t"]].drop_duplicates()
    sets = tok.groupby("doc_id").t.agg(frozenset)
    n_t = tok.t.value_counts()
    co = tok.merge(tok, on="doc_id")
    co = co[co.t_x != co.t_y].groupby(["t_x", "t_y"]).size()
    for (ta, tb), n_ab in co.items():
        n_a = n_t[ta]
        conf = n_ab / n_a
        if n_a < SOPORTE_MIN or conf < CONFIANZA_MIN or conf >= 1.0:
            continue
        a, da = ta.split(":")
        b, db = tb.split(":")
        viol = [i for i, s in sets.items() if ta in s and tb not in s]
        regla = {"nombre": f"{desc[a]} ({'cargo' if da == 'S' else 'abono'}) requiere {desc[b]}",
                 "tipo": "deben_coexistir",
                 "riesgo": "Rompe un patrón que se cumple casi siempre: posible registro incompleto o fuera de flujo.",
                 "lado_a": {"cuenta": [a], "dh": da}, "lado_b": {"cuenta": [b], "dh": db},
                 "filtros": {}, "excepciones": [], "severidad": "media"}
        out.append({"clave": f"asoc:{ta}=>{tb}", "tipo": "asociacion_fuerte",
                    "titulo": f"Cuando aparece {desc[a]}, casi siempre aparece {desc[b]}",
                    "descripcion": f"Se cumple en {conf:.1%} de {n_a:,} documentos; {len(viol)} lo rompen.",
                    "regla_propuesta": regla,
                    "evidencia": _evidencia(viol, doc, scores, {"confianza": round(float(conf), 4), "soporte_patron": int(n_a)})})

    df = pd.DataFrame(out)
    if df.empty:
        return df
    df["soporte_docs"] = df.evidencia.map(lambda e: e["soporte_docs"])
    df["monto_mxn"] = df.evidencia.map(lambda e: e["monto_mxn"])
    df["regla_propuesta"] = df.regla_propuesta.map(lambda r: json.dumps(r, ensure_ascii=False))
    df["evidencia"] = df.evidencia.map(lambda e: json.dumps(e, ensure_ascii=False, default=str))
    return df.sort_values(["tipo", "soporte_docs"]).reset_index(drop=True)
