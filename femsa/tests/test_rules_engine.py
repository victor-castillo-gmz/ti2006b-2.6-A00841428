"""Pruebas del motor de reglas declarativas con casos conocidos."""
import pytest

from pipeline import rules_engine as reng


def _hits(rule, m):
    h = reng.evaluate_rule(rule, m["lineas"], m["documentos"])
    return dict(zip(h.doc_id, h.estado))


R1 = {"id": "R1", "nombre": "Efectivo vs Ingresos", "tipo": "no_deben_coexistir",
      "lado_a": {"grupo": ["EFECTIVO"]}, "lado_b": {"grupo": ["INGRESOS"]}}
R4_LIT = {"id": "R4", "nombre": "Pasivos vs Ingresos", "tipo": "no_deben_coexistir",
          "lado_a": {"grupo": ["PASIVOS", "PROVISIONES"]}, "lado_b": {"grupo": ["INGRESOS"]}}
R4_AJ = {**R4_LIT, "lado_a": {"grupo": ["PASIVOS", "PROVISIONES"], "excluir_si": ["es_iva_trasladado"]}}


def test_no_deben_coexistir(mini_master):
    assert _hits(R1, mini_master) == {"1505-2026-2": "excepcion"}


def test_falso_positivo_iva_se_resuelve_con_configuracion(mini_master):
    lit = _hits(R4_LIT, mini_master)
    aj = _hits(R4_AJ, mini_master)
    assert "1505-2026-1" in lit                 # la factura con IVA cae en la regla literal
    assert "1505-2026-1" not in aj              # la exclusión configurable la quita
    assert "1505-2026-6" in aj                  # la provisión contra ingreso sigue marcada


def test_excepcion_documental_queda_explicada(mini_master):
    r2 = {"id": "R2", "nombre": "Efectivo vs Gastos", "tipo": "no_deben_coexistir",
          "lado_a": {"grupo": ["EFECTIVO"]}, "lado_b": {"grupo": ["GASTOS"]},
          "excepciones": [{"motivo": "Comisión por interfaz", "cuenta_presente": ["COM"], "tipo_usuario": ["Sistema"]}]}
    h = reng.evaluate_rule(r2, mini_master["lineas"], mini_master["documentos"])
    row = h.set_index("doc_id").loc["1505-2026-3"]
    assert row.estado == "explicado" and row.motivo == "Comisión por interfaz"


def test_complementaria_excluida_de_r3(mini_master):
    r3 = {"id": "R3", "nombre": "Activos vs Gastos", "tipo": "no_deben_coexistir",
          "lado_a": {"grupo": ["CLIENTES", "INVENTARIOS", "ACTIVO_FIJO"]}, "lado_b": {"grupo": ["GASTOS"]}}
    assert "1505-2026-4" in _hits(r3, mini_master)
    r3["lado_a"]["excluir_si"] = ["es_complementaria"]
    assert "1505-2026-4" not in _hits(r3, mini_master)


def test_deben_coexistir(mini_master):
    venta_sin_cliente = {"id": "R8", "nombre": "Venta sin cliente", "tipo": "deben_coexistir",
                         "lado_a": {"cuenta": ["VTA"], "dh": "H"}, "lado_b": {"grupo": ["CLIENTES"], "dh": "S"}}
    hits = _hits(venta_sin_cliente, mini_master)
    assert set(hits) == {"1505-2026-2", "1505-2026-6"}     # la factura normal sí tiene cliente


def test_filtros_documento(mini_master):
    r = {**R4_AJ, "filtros": {"tipo_usuario": ["Persona"]}}
    assert _hits(r, mini_master) == {}                      # la única violación es de usuario genérico
    r = {**R1, "filtros": {"monto_min": 60_000}}
    assert _hits(r, mini_master) == {}


def test_bandera_desconocida_falla(mini_master):
    with pytest.raises(ValueError):
        reng.evaluate_rule({**R1, "lado_a": {"grupo": ["EFECTIVO"], "excluir_si": ["no_existe"]}},
                           mini_master["lineas"], mini_master["documentos"])


@pytest.mark.datos
def test_reglas_socio_datos_reales():
    from pipeline.build import load_master
    m = load_master()
    lit = reng.summarize(reng.evaluate_rules(reng.load_rules("reglas_socio.json"), m["lineas"], m["documentos"]),
                         m["documentos"], reng.load_rules("reglas_socio.json")).set_index("regla")
    aj_rules = reng.load_rules("reglas_socio_ajustadas.json")
    aj = reng.summarize(reng.evaluate_rules(aj_rules, m["lineas"], m["documentos"]), m["documentos"], aj_rules).set_index("regla")
    assert lit.loc["R4", "docs_excepcion"] == 17_917        # falso positivo masivo del IVA
    assert aj.loc["R4", "docs_excepcion"] == 58             # resuelto por configuración
    assert lit.loc["R1", "docs_excepcion"] == 547
    assert aj.loc["R1", "docs_excepcion"] + aj.loc["R1", "docs_explicados"] == 547
