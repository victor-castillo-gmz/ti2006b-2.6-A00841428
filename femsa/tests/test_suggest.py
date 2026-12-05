"""Pruebas de reglas sugeridas y score de producción (Fase 4)."""
import json

import pytest

pytestmark = [pytest.mark.datos, pytest.mark.lento]


@pytest.fixture(scope="module")
def master():
    from pipeline.build import load_master
    return load_master()


def test_sugerencias_son_reglas_validas_y_su_evidencia_cuadra(master):
    from pipeline import rules_engine as reng
    from pipeline.suggest import generar
    sug = generar(master, reng.load_rules("reglas_socio_ajustadas.json"))
    assert len(sug) > 0
    assert sug.clave.is_unique
    for r in sug.to_dict("records"):
        regla = {"id": "S", **json.loads(r["regla_propuesta"])}
        ev = json.loads(r["evidencia"])
        hits = reng.evaluate_rule(regla, master["lineas"], master["documentos"])
        # la regla propuesta, al evaluarse, atrapa exactamente los documentos que cita como evidencia
        assert int((hits.estado == "excepcion").sum()) == ev["soporte_docs"], r["clave"]


def test_score_produccion(master):
    from pipeline.scoring import score_universo
    s = score_universo(master, segunda_opinion=False)
    assert len(s) == len(master["documentos"]) and s.doc_id.is_unique
    frac = s.prioridad.value_counts(normalize=True)
    assert 0.009 < frac["alta"] < 0.011 and 0.035 < frac["media"] < 0.045
    top = s.iloc[0]
    exp = json.loads(top.explicacion)
    assert 1 <= len(exp) <= 4 and exp[0]["puntos"] >= exp[-1]["puntos"]
    # los casos dados están en prioridad alta
    from pipeline.known_cases import label_known
    kc = label_known(master["documentos"])
    dados = s[s.doc_id.isin(kc[kc.grupo == "dados"].doc_id)]
    assert (dados.prioridad == "alta").mean() >= 0.9
