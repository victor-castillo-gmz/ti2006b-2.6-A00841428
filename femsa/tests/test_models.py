"""Pruebas de los componentes del benchmark (Fase 3)."""
import numpy as np
import pandas as pd
import pytest

from pipeline import metrics, models


def test_tail_bits():
    x = np.array([0, 0, 0, 0, 0, 0, 0, 1.0])
    b = models.tail_bits(x)
    assert b[0] == pytest.approx(0.0)               # el valor más común no sorprende
    assert b[-1] == pytest.approx(3.0)              # 1 de 8 → 3 bits
    assert (np.diff(models.tail_bits(np.arange(10.0))) > 0).all()   # monótona


def test_rank_average():
    a = pd.Series([1, 2, 3], index=list("xyz"))
    b = pd.Series([3, 2, 1], index=list("xyz"))
    r = models.rank_average([a, b])
    assert r.nunique() == 1


def test_precision_recall_at_k():
    s = pd.Series([0.9, 0.8, 0.1, 0.05], index=list("abcd"))
    y = pd.Series([1, 0, 1, 0], index=list("abcd"))
    m = metrics.precision_recall_at_k(s, y, ks=(1, 2, 4))
    assert m["P@1"] == 1.0 and m["P@2"] == 0.5 and m["R@4"] == 1.0
    ev = metrics.evaluate(s, y, ks=(1, 2))
    assert 0 < ev["PR-AUC"] <= 1 and 0 <= ev["ROC-AUC"] <= 1


def test_docs_for_recall():
    s = pd.Series(np.arange(10.0)[::-1], index=[f"d{i}" for i in range(10)])
    y = pd.Series([1, 0, 0, 1, 0, 0, 0, 0, 0, 0], index=s.index)
    assert metrics.docs_for_recall(s, y, targets=(50, 100)) == {50: 1, 100: 4}


def test_ledgergraph_y_explicacion(mini_master):
    from pipeline.doc_features import build_features
    m = mini_master
    X = build_features(m["lineas"], m["documentos"], m["cuentas"])
    ctx = models.Contexto(X=X, ln=m["lineas"], doc=m["documentos"])
    s = models.ledgergraph(ctx)
    # El documento de usuario dado de baja, en sábado, efectivo contra ingreso, debe quedar arriba de la factura normal
    assert s["1505-2026-2"] > s["1505-2026-1"]
    exp = models.explicar(ctx, "1505-2026-2")
    assert any("baja" in d for d, _ in exp)
    # pesos en cero apagan un componente
    s0 = models.ledgergraph(ctx, {c: 0.0 for c in models.COMPONENTES})
    assert (s0 == 0).all()


@pytest.mark.datos
@pytest.mark.lento
def test_inyeccion_datos_reales():
    from pipeline.build import load_master
    from pipeline.clean import clean_all
    from pipeline.features import build_documentos, enrich_lineas
    from pipeline.ingest import load_raw
    from pipeline.inject import TIPOS, inject
    from pipeline.known_cases import label_known
    m = load_master()
    kc = set(label_known(m["documentos"]).doc_id)
    inj = inject(clean_all(load_raw()), m, seed=123, n_per_type=4, exclude_docs=kc)
    assert inj.etiquetas.tipo_anomalia.value_counts().to_dict() == {t: 4 for t in TIPOS}
    d = build_documentos(enrich_lineas(inj.clean)).set_index("doc_id")
    nuevos = d.loc[inj.etiquetas.doc_id]
    assert nuevos.cuadra.all()                                        # todo asiento inyectado cuadra
    assert len(d) == len(m["documentos"]) + 4 * len(TIPOS)           # el original no se toca
    lab = inj.etiquetas.set_index("doc_id").tipo_anomalia
    assert nuevos[lab == "manual_fin_de_semana"].fin_semana.all()
    assert nuevos[lab == "usuario_baja"].usuario_baja_a_fecha.all()
    assert nuevos[lab == "rezago_extremo"].rezago_dias.ge(45).all()
    assert nuevos[lab == "monto_redondo_atipico"].importe_redondo.all()
    vistos = set(m["documentos"].combinacion)
    assert not nuevos[lab == "combinacion_nunca_vista"].combinacion.isin(vistos).any()


def test_pr_interpolada_no_creciente():
    rng = np.random.default_rng(0)
    y = pd.Series((rng.random(500) < 0.05).astype(int))
    s = pd.Series(rng.random(500) + y * 0.5)
    pr = metrics.pr_curve_points(s, y)
    assert (np.diff(pr.precision.values) <= 1e-12).all()      # la precisión interpolada nunca sube con el recall
    assert pr.recall.iloc[0] == 0 and pr.recall.iloc[-1] == 1
