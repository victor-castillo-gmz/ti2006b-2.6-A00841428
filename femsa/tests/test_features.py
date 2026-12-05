"""Pruebas de atributos derivados a nivel documento (Fase 1)."""


def _d(mini_master):
    return mini_master["documentos"].set_index("doc_id")


def test_monto_y_lineas(mini_master):
    d = _d(mini_master)
    assert d.loc["1505-2026-1", "n_lineas"] == 3
    assert d.loc["1505-2026-1", "monto_mxn"] == 116.0
    assert d.cuadra.all()


def test_combinacion_ordenada(mini_master):
    d = _d(mini_master)
    assert d.loc["1505-2026-1", "combinacion"] == "CLI:S|IVAT:H|VTA:H"
    assert d.loc["1505-2026-1", "combinacion_grupos"] == "CLIENTES|INGRESOS|PASIVOS"


def test_senales_de_control(mini_master):
    d = _d(mini_master)
    x = d.loc["1505-2026-2"]                       # BAJA, sábado 13-jun, 50,000
    assert x.usuario_baja_a_fecha and not x.usuario_activo_a_fecha
    assert x.fin_semana and x.captura_manual_fin_semana
    assert x.importe_redondo
    assert not d.loc["1505-2026-1", "usuario_baja_a_fecha"]
    assert d.loc["1505-2026-6", "usuario_generico"]


def test_rezago_y_otra_sociedad(mini_master):
    d = _d(mini_master)
    assert d.loc["2105-2026-1", "rezago_dias"] == 40
    assert d.loc["2105-2026-1", "rezago_extremo"]
    assert d.loc["1505-2026-1", "usuario_otra_sociedad"]          # BATCH dado de alta en 2105
    assert d.loc["2105-2026-1", "usuario_otra_sociedad"]          # JPEREZ (1505) capturando en 2105
    assert not d.loc["1505-2026-7", "usuario_otra_sociedad"]


def test_justo_bajo_umbral(mini_master):
    d = _d(mini_master)
    assert not d.loc["1505-2026-2", "justo_bajo_umbral"]           # 50,000 = umbral, no debajo
    assert d.tiene_EFECTIVO.sum() == 2
