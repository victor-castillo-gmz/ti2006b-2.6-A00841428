"""Fixtures: un mini libro mayor sintético con casos conocidos, independiente del Excel del socio.

Las pruebas de integración contra los datos reales se marcan con @pytest.mark.datos y se
saltan automáticamente si el Excel no está en data/raw/.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import config  # noqa: E402


def pytest_collection_modifyitems(config, items):
    if not config_has_data():
        skip = pytest.mark.skip(reason="Excel del socio no disponible en data/raw/")
        for item in items:
            if "datos" in item.keywords:
                item.add_marker(skip)


def config_has_data() -> bool:
    return config.EXCEL_PATH.exists()


def _line(cia, doc, n, acc, dh, amt, user="JPEREZ", gl="20260310", cr="20260310", dt="SA", tr="FB01", cur="MXN",
          tc="0.0", tp="M", desc=None):
    return {"txtCia": cia, "txtAccNo": acc, "txtAccDesc": desc or acc, "txtTrans": tr, "txtDocNo": doc,
            "txtBatchNo": str(n), "txtGLcreate": cr, "datGLdate": gl, "txtDocType": dt, "txt_D/H": dh,
            "txtUserId": user, "txtUserIdpos": "MX1", "txtPeriod": str(int(gl[4:6])), "txtYear": gl[:4],
            "txtCurncy": cur, "varAmt": str(amt if dh == "S" else -amt), "txtTC": tc,
            "valAmt_mxp": str(amt if dh == "S" else -amt), "txtUnitNo": None, "txtUnit": None,
            "txtPosicion": "MXN-MXN00000-OPER1000", "txtTpAfec": tp}


@pytest.fixture
def mini_raw():
    """7 documentos que ejercitan cada regla y cada señal."""
    L = []
    # D1: factura de venta normal con IVA (R4 literal la marca; ajustada no)
    L += [_line("1505", "1", 1, "CLI", "S", 116.0, user="BATCH", dt="RV", tr="VF01", tp="A"),
          _line("1505", "1", 2, "IVAT", "H", 16.0, user="BATCH", dt="RV", tr="VF01", tp="A"),
          _line("1505", "1", 3, "VTA", "H", 100.0, user="BATCH", dt="RV", tr="VF01", tp="A")]
    # D2: efectivo contra ingreso (R1) por usuario dado de baja, en sábado, monto redondo
    L += [_line("1505", "2", 1, "BCO", "S", 50000.0, user="BAJA", gl="20260613", cr="20260613"),
          _line("1505", "2", 2, "VTA", "H", 50000.0, user="BAJA", gl="20260613", cr="20260613")]
    # D3: efectivo contra gasto (R2), comisión bancaria por interfaz (excepción en ajustada)
    L += [_line("1505", "3", 1, "COM", "S", 10.0, user="BATCH", tp="A"),
          _line("1505", "3", 2, "BCO", "H", 10.0, user="BATCH", tp="A")]
    # D4: depreciación (R3 literal por dep. acumulada; ajustada la excluye)
    L += [_line("1505", "4", 1, "GDEP", "S", 500.0, user="BATCH", dt="AF", tr="AFAB", tp="A"),
          _line("1505", "4", 2, "DEPAC", "H", 500.0, user="BATCH", dt="AF", tr="AFAB", tp="A")]
    # D5: mismo número de documento en OTRA sociedad (INC-02), compra normal, rezago 40 días
    L += [_line("2105", "1", 1, "INV", "S", 300.0, cur="COP", tc="0.5", cr="20260419"),
          _line("2105", "1", 2, "PROV", "H", 300.0, cur="COP", tc="0.5", cr="20260419")]
    # D6: provisión cancelada contra ingreso (R4 ajustada sí la marca) por usuario genérico
    L += [_line("1505", "6", 1, "PRV", "S", 900.0, user="GEN", dt="SB"),
          _line("1505", "6", 2, "VTA", "H", 900.0, user="GEN", dt="SB")]
    # D7: activo contra provisión (R5)
    L += [_line("1505", "7", 1, "AF1", "S", 700.0), _line("1505", "7", 2, "PRV", "H", 700.0)]
    reg = pd.DataFrame(L)
    # En COP el importe en MXN = varAmt × TC
    cop = reg.txtCurncy == "COP"
    reg.loc[cop, "valAmt_mxp"] = (pd.to_numeric(reg.loc[cop, "varAmt"]) * 0.5).astype(str)
    cat = pd.DataFrame([
        ("CLI", "Clientes nacionales", "Clientes", "Deudora"), ("IVAT", "IVA trasladado", "Pasivos", "Acreedora"),
        ("VTA", "Ventas nacionales", "Ingresos", "Acreedora"), ("BCO", "Bancos", "Efectivo", "Activo"),
        ("COM", "Comisiones bancarias", "Gastos", "Deudora"), ("GDEP", "Depreciación del ejercicio", "Gastos", "Deudora"),
        ("DEPAC", "Depreciación acumulada", "Activo fijo", "Acreedora"), ("INV", "Inventario", "Inventarios", "Deudora"),
        ("PROV", "Proveedores", "Pasivos", "Acreedora"), ("PRV", "Provisión gastos", "Provisiones", "Acreedora"),
        ("AF1", "Equipo de cómputo", "Activo fijo", "Deudora"),
        ("X", "Cuenta con  espacios", "Efectivo -  Deposito Liquidación Vendedores", "Activo"),
    ], columns=["txtAccNo", "txtAccDesc", "Rubro", "Naturaleza"])
    td = pd.DataFrame([("RV", "Factura SD", "Automático"), ("SA", "Doc general", "Manual"), ("AF", "Depreciación", "Automático"),
                       ("SB", "Provisión", "Manual")], columns=["txtDocType", "Descripcion", "Origen"])
    soc = pd.DataFrame([("1505", "Soc MX", "México", "MXN"), ("2105", "Soc CO", "Colombia", "COP")],
                       columns=["txtCia", "Sociedad", "Pais", "Moneda"])
    us = pd.DataFrame([("JPEREZ", "Juan", "Contabilidad", "1505", "MX1", "Activo", None, "Dialog"),
                       ("BATCH", "Interfaz", "Sistemas", "2105", "MX0", "Activo", None, "Sistema"),
                       ("BAJA", "Ex empleado", "CxC", "1505", "MX2", "Baja", "20260515", "Dialog"),
                       ("GEN", "Soporte", "Sistemas", "1505", "MX0", "Activo", None, "Genérico")],
                      columns=["txtUserId", "Nombre", "Area", "txtCia", "txtUserIdpos", "Estatus", "FechaBaja", "TipoUsuario"])
    return {"Registros": reg, "Cat_Cuentas": cat, "Cat_TiposDoc": td, "Cat_Sociedades": soc, "Cat_Usuarios": us}


@pytest.fixture
def mini_master(mini_raw):
    from pipeline.build import build_master
    return build_master(mini_raw, save=False)
