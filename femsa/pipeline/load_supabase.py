"""Despliegue reproducible e idempotente de LedgerGraph en Supabase (Postgres).

Uso:
    python -m pipeline.load_supabase                 # todo: SQL → raw → limpio → dw → tablas de la app → reglas → verificación
    python -m pipeline.load_supabase --sin-sql       # no re-aplica los scripts de /sql
    python -m pipeline.load_supabase --sin-raw       # no recarga el Excel (usa lo que ya está en raw)
    python -m pipeline.load_supabase --verificar     # solo compara SQL vs Python

Requiere en `.env` (raíz del repo, NO se versiona):
    SUPABASE_DB_URL=postgresql://postgres.<ref>:<password>@aws-X-<region>.pooler.supabase.com:5432/postgres

Idempotencia:
- Los scripts SQL usan `create … if not exists` / `create or replace` / `on conflict do nothing`.
- Las tablas raw y las tablas de análisis (scores, grafo, laboratorio, métricas) se vacían y se recargan con COPY
  dentro de una transacción: si algo falla, rollback y la base queda como estaba.
- Lo que escribe el auditor (reglas editadas, feedback, decisiones sobre sugerencias, cédulas) NUNCA se borra:
  las reglas y sugerencias se insertan con `on conflict do nothing`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import pandas as pd

from . import config
from .ingest import _file_hash, load_raw

RAW_TABLES = {
    "Registros": "raw.registros",
    "Cat_Cuentas": "raw.cat_cuentas",
    "Cat_TiposDoc": "raw.cat_tiposdoc",
    "Cat_Sociedades": "raw.cat_sociedades",
    "Cat_Usuarios": "raw.cat_usuarios",
}
SQL_DIR = config.REPO_ROOT / "sql"


def get_db_url() -> str:
    try:
        from dotenv import load_dotenv
        load_dotenv(config.REPO_ROOT / ".env")
    except ImportError:
        pass
    url = os.environ.get("SUPABASE_DB_URL")
    if not url:
        sys.exit("Falta SUPABASE_DB_URL en .env (Supabase → Project Settings → Database → Connection string, "
                 "modo 'Session pooler'). Ver .env.example.")
    return url


def _val(v):
    if v is None:
        return None
    if isinstance(v, float) and pd.isna(v):
        return None
    if v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def copy_df(cur, table: str, df: pd.DataFrame) -> int:
    cols = ", ".join(f'"{c}"' for c in df.columns)
    with cur.copy(f"copy {table} ({cols}) from stdin") as cp:
        for rec in df.itertuples(index=False, name=None):
            cp.write_row(tuple(_val(v) for v in rec))
    return len(df)


def apply_sql(conn) -> list[str]:
    done = []
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        conn.execute(path.read_text(encoding="utf-8"))
        conn.commit()
        done.append(path.name)
    return done


def load_raw_to_db(conn, raw: dict[str, pd.DataFrame]) -> dict:
    counts = {}
    with conn.cursor() as cur:
        cur.execute("truncate " + ", ".join(RAW_TABLES.values()))
        for sheet, table in RAW_TABLES.items():
            counts[sheet] = copy_df(cur, table, raw[sheet])
        cur.execute("insert into raw.cargas (archivo, hash_archivo, filas) values (%s, %s, %s)",
                    (config.EXCEL_PATH.name, _file_hash(config.EXCEL_PATH), json.dumps(counts)))
    conn.commit()
    return counts


def load_app_tables(conn, master: dict) -> dict:
    from .export_app import reglas_iniciales, tabla_laboratorio, tabla_metricas, tabla_perfil_usuario, tablas_grafo
    from .rules_engine import load_rules
    from .scoring import score_universo
    from .suggest import generar

    scores = score_universo(master)
    g = tablas_grafo(master)
    sug = generar(master, load_rules("reglas_socio_ajustadas.json"), scores.set_index("doc_id").score)
    n = {}
    with conn.cursor() as cur:
        cur.execute("truncate public.scores_documento, public.grafo_aristas, public.grafo_nodos, public.comunidades, "
                    "public.perfil_usuario, public.laboratorio_modelos, public.metricas_generales")
        n["scores_documento"] = copy_df(cur, "public.scores_documento", scores.drop(columns=[]))
        n["comunidades"] = copy_df(cur, "public.comunidades", g["comunidades"])
        n["grafo_nodos"] = copy_df(cur, "public.grafo_nodos", g["grafo_nodos"])
        n["grafo_aristas"] = copy_df(cur, "public.grafo_aristas", g["grafo_aristas"])
        n["perfil_usuario"] = copy_df(cur, "public.perfil_usuario", tabla_perfil_usuario(master))
        n["laboratorio_modelos"] = copy_df(cur, "public.laboratorio_modelos", tabla_laboratorio())
        n["metricas_generales"] = copy_df(cur, "public.metricas_generales", tabla_metricas())
        # Reglas del socio: solo se insertan si no existen (no se pisan ediciones del auditor)
        nuevas = 0
        for r in reglas_iniciales():
            cur.execute("""insert into public.reglas (id, nombre, riesgo, tipo, definicion, severidad, activa, origen, fuente, nota)
                           values (%(id)s, %(nombre)s, %(riesgo)s, %(tipo)s, %(definicion)s::jsonb, %(severidad)s, %(activa)s,
                                   %(origen)s, %(fuente)s, %(nota)s)
                           on conflict (id) do nothing""", r)
            nuevas += cur.rowcount
        n["reglas_nuevas"] = nuevas
        nuevas = 0
        for r in sug.to_dict("records"):
            cur.execute("""insert into public.sugerencias (clave, tipo, titulo, descripcion, regla_propuesta, evidencia, soporte_docs, monto_mxn)
                           values (%(clave)s, %(tipo)s, %(titulo)s, %(descripcion)s, %(regla_propuesta)s::jsonb, %(evidencia)s::jsonb,
                                   %(soporte_docs)s, %(monto_mxn)s)
                           on conflict (clave) do nothing""", r)
            nuevas += cur.rowcount
        n["sugerencias_nuevas"] = nuevas
    conn.commit()
    return n


def verify(conn, master: dict | None = None) -> pd.DataFrame:
    """Compara SQL contra Python: conteos de la capa limpia y resultado del motor de reglas."""
    from .reporting import read_metrics
    py = read_metrics("fase1_metricas")
    q = {
        "documentos": "select count(*) from limpio.mv_documentos",
        "partidas": "select count(*) from limpio.lineas",
        "documentos_descuadrados": "select count(*) from limpio.mv_documentos where not cuadra",
        "combinaciones_distintas": "select count(distinct combinacion) from limpio.mv_documentos",
        "monto_total_mxn": "select round(sum(monto_mxn), 2) from limpio.mv_documentos",
    }
    for s in py["senales"]:
        q[f"senales.{s}"] = f"select count(*) from limpio.mv_documentos where {s}"
    rows = []
    with conn.cursor() as cur:
        for k, sql in q.items():
            cur.execute(sql)
            v_sql = cur.fetchone()[0]
            v_py = py["senales"][k.split(".", 1)[1]] if k.startswith("senales.") else py[k]
            rows.append({"metrica": k, "sql": float(v_sql), "python": float(v_py)})
        cur.execute("select count(*) from dw.fact_registro_diario")
        rows.append({"metrica": "dw.fact_registro_diario", "sql": float(cur.fetchone()[0]), "python": float(py["partidas"])})
        # Motor de reglas: SQL vs Python (reglas ajustadas)
        if master is not None:
            from .rules_engine import evaluate_rules, load_rules
            rules = load_rules("reglas_socio_ajustadas.json")
            h = evaluate_rules(rules, master["lineas"], master["documentos"])
            cur.execute("select regla_id, estado, count(*) from public.excepciones group by 1, 2")
            sql_counts = {(a, b): c for a, b, c in cur.fetchall()}
            for r in rules:
                for est in ("excepcion", "explicado"):
                    rows.append({"metrica": f"regla {r['id']} {est}", "sql": float(sql_counts.get((r["id"], est), 0)),
                                 "python": float(((h.regla_id == r["id"]) & (h.estado == est)).sum())})
    df = pd.DataFrame(rows)
    df["coincide"] = (df.sql - df.python).abs() <= 0.05
    return df


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--sin-sql", action="store_true")
    ap.add_argument("--sin-raw", action="store_true")
    args = ap.parse_args(argv)
    import psycopg

    from .build import load_master
    master = load_master()
    t0 = time.time()
    with psycopg.connect(get_db_url(), autocommit=False) as conn:
        if not args.verificar:
            if not args.sin_sql:
                print("SQL aplicado:", apply_sql(conn), flush=True)
            if not args.sin_raw:
                print("raw:", load_raw_to_db(conn, load_raw()), flush=True)
                print("limpio:", conn.execute("select limpio.refrescar()").fetchone()[0], flush=True)
                conn.commit()
            print("dw:", conn.execute("select dw.refrescar()").fetchone()[0], flush=True)
            conn.commit()
            print("app:", load_app_tables(conn, master), flush=True)
            t = time.time()
            res = conn.execute("select * from public.evaluar_todas()").fetchall()
            conn.commit()
            print(f"reglas evaluadas en SQL ({time.time() - t:.1f} s):", dict(res), flush=True)
        v = verify(conn, master)
        print(v.to_string(index=False))
        print(f"Total {time.time() - t0:.0f} s")
        return 0 if v.coincide.all() else 1


if __name__ == "__main__":
    raise SystemExit(main())
