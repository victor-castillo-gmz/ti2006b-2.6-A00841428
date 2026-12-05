"""Pruebas del grafo contable (Fase 2) sobre el mini libro mayor."""
import networkx as nx
import pytest

from pipeline import graph as gr


def test_coocurrencia_pesos(mini_master):
    m = mini_master
    G = gr.cooccurrence_graph(m["lineas"], m["documentos"], m["cuentas"])
    assert G.has_edge("CLI", "VTA") and G["CLI"]["VTA"]["docs"] == 1
    assert G.has_edge("BCO", "VTA")
    assert not G.has_edge("CLI", "BCO")
    # PMI simétrico y definido
    assert all(abs(d["pmi"]) < 50 for _, _, d in G.edges(data=True))


def test_flujo_reparte_proporcional(mini_master):
    fe = gr.flow_edges(mini_master["lineas"]).set_index(["origen_cargo", "destino_abono"])
    # Factura: cargo CLI 116 → abonos IVAT 16 y VTA 100
    assert fe.loc[("CLI", "VTA"), "monto"] == pytest.approx(100.0)
    assert fe.loc[("CLI", "IVAT"), "monto"] == pytest.approx(16.0)


def test_comunidades_louvain_leiden_coinciden_en_grafo_claro():
    G = nx.Graph()
    for a, b in [("a", "b"), ("b", "c"), ("a", "c"), ("x", "y"), ("y", "z"), ("x", "z")]:
        G.add_edge(a, b, docs=100)
    G.add_edge("c", "x", docs=1)
    lv, ld = gr.louvain(G), gr.leiden(G)
    assert lv["a"] == lv["b"] == lv["c"] != lv["x"]
    assert gr.compare_partitions(lv, ld)["ARI"] == pytest.approx(1.0)


def test_cruce_de_comunidades(mini_master):
    memb = {c: (0 if c in {"CLI", "IVAT", "VTA"} else 1) for c in mini_master["lineas"].cuenta.unique()}
    x = gr.crossing_docs(mini_master["lineas"], memb)
    assert x["1505-2026-1"] == 1      # factura dentro de su ciclo
    assert x["1505-2026-2"] == 2      # banco (1) contra venta (0): cruza


def test_nombre_comunidad():
    assert gr.name_community(["Clientes nacionales", "Ventas nacionales", "IVA trasladado"]) == "Ventas y cobranza"
    assert gr.name_community(["Depreciación del ejercicio", "Depreciación acumulada"]) == "Depreciación del activo fijo"


def test_subgrafo_documento(mini_master):
    S = gr.doc_subgraph("1505-2026-2", mini_master["documentos"], mini_master["lineas"])
    assert {"BAJA", "1505", "BCO", "VTA"} <= set(S.nodes)
