"""Pruebas de limpieza (Fase 1): cada regla de tratamiento RN-xx con un caso conocido."""
import numpy as np
import pandas as pd
import pytest

from pipeline import clean, quality


def test_normalize_text_quita_nbsp_y_espacios_dobles():
    assert clean.normalize_text("  Efectivo -  Deposito Liquidación  ") == "Efectivo - Deposito Liquidación"
    assert np.isnan(clean.normalize_text(np.nan))


def test_rubro_canonico_y_grupo(mini_raw):
    c = clean.clean_cuentas(mini_raw["Cat_Cuentas"]).set_index("cuenta")
    assert c.loc["BCO", "rubro"] == "Efectivo y equivalentes"          # sinónimo 'Efectivo'
    assert c.loc["X", "rubro"] == "Efectivo - Depósito Liquidación Vendedores"  # nbsp + acento
    assert c.loc["X", "grupo_analisis"] == "EFECTIVO"
    assert c.loc["PRV", "grupo_analisis"] == "PROVISIONES"
    assert c.grupo_analisis.notna().all()


def test_naturaleza_unificada_y_complementarias(mini_raw):
    c = clean.clean_cuentas(mini_raw["Cat_Cuentas"]).set_index("cuenta")
    assert c.loc["BCO", "naturaleza"] == "Deudora"        # 'Activo' -> Deudora (RN-08)
    assert bool(c.loc["DEPAC", "es_complementaria"])      # dep. acumulada dentro de activo fijo
    assert not bool(c.loc["AF1", "es_complementaria"])
    assert bool(c.loc["IVAT", "es_iva_trasladado"]) and bool(c.loc["IVAT", "es_impuesto"])


def test_doc_id_distingue_sociedades(mini_raw):
    l = clean.clean_registros(mini_raw["Registros"])
    ids = l[l.num_doc == "1"].doc_id.unique()
    assert set(ids) == {"1505-2026-1", "2105-2026-1"}       # RN-01 / INC-02


def test_tc_aplicado_y_conversion(mini_raw):
    l = clean.clean_registros(mini_raw["Registros"])
    assert (l.loc[l.moneda == "MXN", "tc_aplicado"] == 1.0).all()     # RN-05
    cop = l[l.moneda == "COP"]
    assert np.allclose(cop.importe_mo * cop.tc_aplicado, cop.importe_mxn)


def test_fechas_y_captura_manual(mini_raw):
    l = clean.clean_registros(mini_raw["Registros"])
    assert l.fecha_contable.notna().all() and l.fecha_creacion.notna().all()
    assert l.captura_manual.equals(l.tp_afec.eq("M"))                 # RN-04


def test_no_se_pierden_filas(mini_raw, mini_master):
    assert len(mini_master["lineas"]) == len(mini_raw["Registros"])   # RN-11
    assert mini_master["documentos"].doc_id.nunique() == 7


def test_pruebas_calidad_mini(mini_raw, mini_master):
    c = clean.clean_all(mini_raw)
    qc = quality.quality_checks(mini_raw, c, mini_master["lineas"], mini_master["documentos"]).set_index("prueba")
    assert qc.loc["Documentos descuadrados en MXN (|Σ| > tolerancia)", "valor"] == 0
    assert qc.loc["Partidas con cuenta fuera de catálogo", "valor"] == 0


def test_detecta_descuadre(mini_raw):
    from pipeline.build import build_master
    raw = {k: v.copy() for k, v in mini_raw.items()}
    raw["Registros"].loc[0, "valAmt_mxp"] = "999.0"
    d = build_master(raw, save=False)["documentos"].set_index("doc_id")
    assert not d.loc["1505-2026-1", "cuadra"]
    assert d.drop("1505-2026-1").cuadra.all()


@pytest.mark.datos
def test_datos_reales_calidad():
    from pipeline.build import build_master
    from pipeline.ingest import load_raw
    raw = load_raw()
    m = build_master(raw, save=False)
    c = clean.clean_all(raw)
    qc = quality.quality_checks(raw, c, m["lineas"], m["documentos"])
    assert qc.ok.all(), qc[~qc.ok]
    d = m["documentos"]
    # Cifras de referencia verificadas en la Fase 1 (coinciden con el Avance de la Etapa 2)
    assert len(d) == 84_893
    assert int(d.captura_manual_fin_semana.sum()) == 394
    assert int(d.usuario_baja_a_fecha.sum()) == 26
    assert int(d.usuario_generico.sum()) == 15
    assert int(d.creado_post_corte.sum()) == 204
    assert int(d.origen_difiere_catalogo.sum()) == 12_121
    assert d.combinacion.nunique() == 161
