"""Pruebas de integración contra Supabase (Fases 4 y 5).

Se saltan si no hay SUPABASE_DB_URL en .env. No modifican datos: solo leen y llaman funciones de solo lectura.
"""
import json
import os

import pytest

from pipeline import config


def _url():
    try:
        from dotenv import dotenv_values
        return dotenv_values(config.REPO_ROOT / ".env").get("SUPABASE_DB_URL") or os.environ.get("SUPABASE_DB_URL")
    except ImportError:
        return os.environ.get("SUPABASE_DB_URL")


pytestmark = [pytest.mark.supabase, pytest.mark.skipif(not _url(), reason="sin SUPABASE_DB_URL")]


@pytest.fixture(scope="module")
def conn():
    import psycopg
    with psycopg.connect(_url(), autocommit=True) as c:
        c.execute("set statement_timeout = '5min'")
        yield c


@pytest.fixture(scope="module")
def master():
    from pipeline.build import load_master
    return load_master()


def test_carga_coincide_con_python(conn, master):
    from pipeline.load_supabase import verify
    v = verify(conn, master)
    assert v.coincide.all(), v[~v.coincide]


def test_modelo_dimensional_cuadra(conn):
    n_fact, dif = conn.execute(
        "select count(*), sum(cargo_mxn) - sum(abono_mxn) from dw.fact_registro_diario").fetchone()
    assert n_fact == 200_000
    assert abs(float(dif)) < 1.0      # redondeos de conversión COP/GTQ (cada documento cuadra a ±0.05)
    huerfanos = conn.execute("""select count(*) from dw.fact_registro_diario f
                                left join dw.dim_fecha d on d.fecha_key = f.fecha_contable_key where d.fecha_key is null""").fetchone()[0]
    assert huerfanos == 0


def test_vista_previa_sql_igual_a_python(conn, master):
    """Una regla nueva escrita por el auditor da el mismo resultado en SQL (vista previa) y en Python."""
    from pipeline import rules_engine as reng
    regla = {"id": "TMP", "nombre": "Efectivo vs Ingresos > 100k manual", "tipo": "no_deben_coexistir",
             "lado_a": {"grupo": ["EFECTIVO"]}, "lado_b": {"grupo": ["INGRESOS"]},
             "filtros": {"monto_min": 100000, "captura": "manual"}, "excepciones": []}
    py = reng.evaluate_rule(regla, master["lineas"], master["documentos"])
    sql = conn.execute("select public.vista_previa_regla(%s::jsonb)", (json.dumps(regla),)).fetchone()[0]
    assert sql["docs_excepcion"] == int((py.estado == "excepcion").sum())


def test_tablas_app_pobladas(conn):
    for t, minimo in [("scores_documento", 84_893), ("grafo_nodos", 44), ("grafo_aristas", 150), ("comunidades", 7),
                      ("reglas", 9), ("laboratorio_modelos", 13)]:
        assert conn.execute(f"select count(*) from public.{t}").fetchone()[0] >= minimo, t
    alta = conn.execute("select count(*) from public.scores_documento where prioridad = 'alta'").fetchone()[0]
    assert 800 <= alta <= 900        # top 1% del universo
