-- =====================================================================
-- LedgerGraph · 02_limpio.sql
-- Capa LIMPIO: tipos correctos, textos estandarizados y catálogos con grupo de análisis.
-- Replica exactamente pipeline/clean.py y pipeline/features.py.
-- Cada bloque cita la regla de tratamiento (RN-xx) y la inconsistencia (INC-xx).
-- Uso: después de cargar raw, ejecutar  select limpio.refrescar();
-- =====================================================================

create schema if not exists limpio;
comment on schema limpio is 'Capa limpia: datos tipados y estandarizados + atributos derivados (tabla acondicionada).';

-- ---------------------------------------------------------------------
-- Parámetros de negocio (RN-12). Se cambian aquí sin tocar código.
-- ---------------------------------------------------------------------
create table if not exists limpio.parametros (
    clave        text primary key,
    valor        text not null,
    descripcion  text not null,
    actualizado  timestamptz not null default now()
);
insert into limpio.parametros (clave, valor, descripcion) values
    ('fecha_corte',            '2026-09-30', 'Fecha de corte del periodo auditado. Creación posterior = creado_post_corte.'),
    ('fecha_referencia',       '2026-11-19', 'Fecha "hoy" para detectar fechas de creación futuras (INC-07).'),
    ('rezago_max_dias',        '5',          'Rezago máximo esperado entre fecha contable y creación (valor de prueba).'),
    ('rezago_extremo_dias',    '30',         'Rezago considerado extremo (señal de control).'),
    ('multiplo_redondo',       '1000',       'Un importe es redondo si es múltiplo exacto de este valor (MXN).'),
    ('monto_min_redondo',      '10000',      'Monto mínimo para considerar relevante un importe redondo (MXN).'),
    ('umbrales_autorizacion',  '10000,50000,100000', 'Umbrales de autorización para detectar montos justo debajo (fraccionamiento).'),
    ('fraccion_bajo_umbral',   '0.90',       'Fracción del umbral desde la cual un monto está "justo debajo".'),
    ('tolerancia_cuadre',      '0.05',       'Tolerancia para considerar que un documento cuadra (MXN).')
on conflict (clave) do nothing;

create or replace function limpio.param_num(p_clave text) returns numeric
language sql stable as $$ select valor::numeric from limpio.parametros where clave = p_clave $$;
create or replace function limpio.param_date(p_clave text) returns date
language sql stable as $$ select valor::date from limpio.parametros where clave = p_clave $$;

-- ---------------------------------------------------------------------
-- RN-07: normalización de texto (espacios no separables, dobles, bordes; NFC).
-- ---------------------------------------------------------------------
create or replace function limpio.normaliza_texto(p text) returns text
language sql immutable as $$
    select nullif(btrim(regexp_replace(replace(normalize(p, NFC), chr(160), ' '), '\s+', ' ', 'g')), '')
$$;

-- ---------------------------------------------------------------------
-- RN-07 / RN-09: mapeo editable de rubro -> rubro canónico -> grupo de análisis.
-- Es DATO, no código: Auditoría puede reasignar un rubro a otro grupo.
-- ---------------------------------------------------------------------
create table if not exists limpio.map_rubro (
    rubro_fuente    text primary key,      -- rubro ya normalizado (sin espacios raros)
    rubro           text not null,         -- nombre canónico
    grupo_analisis  text not null
);
insert into limpio.map_rubro (rubro_fuente, rubro, grupo_analisis) values
    ('Efectivo',                                   'Efectivo y equivalentes',                    'EFECTIVO'),
    ('Efectivo y equivalentes',                    'Efectivo y equivalentes',                    'EFECTIVO'),
    ('Caja Chica y fondo fijo',                    'Caja Chica y fondo fijo',                    'EFECTIVO'),
    ('Efectivo - Deposito Liquidación Vendedores', 'Efectivo - Depósito Liquidación Vendedores', 'EFECTIVO'),
    ('Ingresos',                                   'Ingresos',                                   'INGRESOS'),
    ('Ventas',                                     'Ventas',                                     'INGRESOS'),
    ('Gastos',                                     'Gastos',                                     'GASTOS'),
    ('Gastos de Administracion',                   'Gastos de Administración',                   'GASTOS'),
    ('Otros Gastos',                               'Otros Gastos',                               'GASTOS'),
    ('Costo',                                      'Costo',                                      'COSTO'),
    ('Clientes',                                   'Clientes',                                   'CLIENTES'),
    ('Inventarios',                                'Inventarios',                                'INVENTARIOS'),
    ('Activo fijo',                                'Activo fijo',                                'ACTIVO_FIJO'),
    ('Propiedad, Planta y Equipo',                 'Propiedad, Planta y Equipo',                 'ACTIVO_FIJO'),
    ('Terrenos',                                   'Terrenos',                                   'ACTIVO_FIJO'),
    ('Inversiones en proceso',                     'Inversiones en proceso',                     'INVERSIONES_PROCESO'),
    ('Inversiones en proceso Intangibles',         'Inversiones en proceso Intangibles',         'INVERSIONES_PROCESO'),
    ('Otros activos',                              'Otros activos',                              'OTROS_ACTIVOS'),
    ('Proveedores - FAR',                          'Proveedores - FAR',                          'PROVEEDORES_FAR'),
    ('Proveedores',                                'Proveedores',                                'PASIVOS'),
    ('Pasivos',                                    'Pasivos',                                    'PASIVOS'),
    ('Impuestos',                                  'Impuestos',                                  'IMPUESTOS'),
    ('Provisiones',                                'Provisiones',                                'PROVISIONES'),
    ('Provisiones Nómina',                         'Provisiones Nómina',                         'PROVISIONES'),
    ('Capital',                                    'Capital',                                    'CAPITAL')
on conflict (rubro_fuente) do nothing;

create table if not exists limpio.map_grupo (
    grupo_analisis     text primary key,
    clase              text not null,     -- Activo | Pasivo | Capital | Resultados
    naturaleza_normal  text               -- Deudora | Acreedora | null (resultados)
);
insert into limpio.map_grupo values
    ('EFECTIVO','Activo','Deudora'), ('CLIENTES','Activo','Deudora'), ('INVENTARIOS','Activo','Deudora'),
    ('ACTIVO_FIJO','Activo','Deudora'), ('INVERSIONES_PROCESO','Activo','Deudora'), ('OTROS_ACTIVOS','Activo','Deudora'),
    ('PASIVOS','Pasivo','Acreedora'), ('PROVEEDORES_FAR','Pasivo','Acreedora'), ('IMPUESTOS','Pasivo','Acreedora'),
    ('PROVISIONES','Pasivo','Acreedora'), ('CAPITAL','Capital','Acreedora'),
    ('INGRESOS','Resultados',null), ('GASTOS','Resultados',null), ('COSTO','Resultados',null)
on conflict (grupo_analisis) do nothing;

-- ---------------------------------------------------------------------
-- Catálogos limpios
-- ---------------------------------------------------------------------
create table if not exists limpio.cuentas (
    cuenta               text primary key,
    cuenta_desc          text,
    rubro                text,
    rubro_original       text,
    grupo_analisis       text,
    clase                text,
    naturaleza           text,      -- RN-08: Deudora | Acreedora | Resultados
    naturaleza_original  text,
    es_complementaria    boolean,   -- INC-12: naturaleza contraria a la de su clase (dep. acumulada, estimaciones)
    es_impuesto          boolean,   -- INC-13: IVA / ISR / IEPS
    es_iva_trasladado    boolean,
    es_iva_acreditable   boolean
);
create table if not exists limpio.tipos_doc (
    tipo_doc         text primary key,
    tipo_doc_desc    text,
    tipo_doc_origen  text
);
create table if not exists limpio.sociedades (
    sociedad          text primary key,
    sociedad_nombre   text,
    pais              text,
    moneda_funcional  text
);
create table if not exists limpio.usuarios (
    usuario            text primary key,
    usuario_nombre     text,
    area               text,
    usuario_sociedad   text,
    usuario_pos        text,
    estatus            text,
    fecha_baja         date,
    tipo_usuario       text       -- RN-10: Persona | Sistema | Genérico
);

-- ---------------------------------------------------------------------
-- Partidas tipadas (INC-01, INC-02, INC-03, INC-05)
-- ---------------------------------------------------------------------
create table if not exists limpio.lineas (
    doc_id                text    not null,   -- RN-01: sociedad-año-número
    sociedad              text    not null,
    anio                  int     not null,
    num_doc               text    not null,
    num_linea             int     not null,
    cuenta                text    not null,
    cuenta_desc_registro  text,
    transaccion           text,
    tipo_doc              text,
    dh                    char(1) not null,   -- S cargo | H abono
    usuario               text,
    usuario_pos_registro  text,
    periodo               int,
    moneda                text,
    importe_mo            numeric(18,2),
    tc_original           numeric(18,8),
    tc_aplicado           numeric(18,8),      -- RN-05
    importe_mxn           numeric(18,2),      -- RN-02: importe de análisis
    cargo_mxn             numeric(18,2),
    abono_mxn             numeric(18,2),
    unidades              numeric(18,4),      -- RN-06: vacíos se quedan vacíos
    unidad                text,
    posicion              text,
    pos_moneda            text,
    pos_centro            text,
    pos_area              text,
    tp_afec               char(1),
    captura_manual        boolean,            -- RN-04
    fecha_contable        date,               -- RN-03
    fecha_creacion        date,
    primary key (doc_id, num_linea)
);
create index if not exists lineas_cuenta_idx   on limpio.lineas (cuenta);
create index if not exists lineas_usuario_idx  on limpio.lineas (usuario);
create index if not exists lineas_fecha_idx    on limpio.lineas (fecha_contable);

-- ---------------------------------------------------------------------
-- Refresco completo raw -> limpio (idempotente). Devuelve conteos.
-- ---------------------------------------------------------------------
create or replace function limpio.refrescar() returns jsonb
language plpgsql as $$
declare
    v jsonb;
begin
    truncate limpio.cuentas, limpio.tipos_doc, limpio.sociedades, limpio.usuarios, limpio.lineas;

    insert into limpio.cuentas
    select c.cuenta, c.cuenta_desc, m.rubro, c.rubro_original, m.grupo_analisis, g.clase,
           case c.nat when 'Activo' then 'Deudora' when 'Pasivo' then 'Acreedora' else c.nat end,
           c.nat,
           (g.naturaleza_normal is not null
              and (case c.nat when 'Activo' then 'Deudora' when 'Pasivo' then 'Acreedora' else c.nat end) in ('Deudora','Acreedora')
              and (case c.nat when 'Activo' then 'Deudora' when 'Pasivo' then 'Acreedora' else c.nat end) <> g.naturaleza_normal),
           coalesce(c.cuenta_desc ~ '^(IVA|ISR|IEPS)\M', false),
           coalesce(c.cuenta_desc ~* '\mIVA trasladado\M', false),
           coalesce(c.cuenta_desc ~* '\mIVA (acreditable|pendiente de acreditar)\M', false)
    from (select limpio.normaliza_texto("txtAccNo") cuenta, limpio.normaliza_texto("txtAccDesc") cuenta_desc,
                 limpio.normaliza_texto("Rubro") rubro_original, limpio.normaliza_texto("Naturaleza") nat
          from raw.cat_cuentas) c
    left join limpio.map_rubro m on m.rubro_fuente = c.rubro_original
    left join limpio.map_grupo g on g.grupo_analisis = m.grupo_analisis;

    insert into limpio.tipos_doc
    select limpio.normaliza_texto("txtDocType"), limpio.normaliza_texto("Descripcion"), limpio.normaliza_texto("Origen")
    from raw.cat_tiposdoc;

    insert into limpio.sociedades
    select limpio.normaliza_texto("txtCia"), limpio.normaliza_texto("Sociedad"),
           limpio.normaliza_texto("Pais"), limpio.normaliza_texto("Moneda")
    from raw.cat_sociedades;

    insert into limpio.usuarios
    select limpio.normaliza_texto("txtUserId"), limpio.normaliza_texto("Nombre"), limpio.normaliza_texto("Area"),
           limpio.normaliza_texto("txtCia"), limpio.normaliza_texto("txtUserIdpos"), limpio.normaliza_texto("Estatus"),
           to_date(nullif(limpio.normaliza_texto("FechaBaja"), ''), 'YYYYMMDD'),
           case limpio.normaliza_texto("TipoUsuario") when 'Dialog' then 'Persona' else limpio.normaliza_texto("TipoUsuario") end
    from raw.cat_usuarios;

    insert into limpio.lineas
    select
        r.cia || '-' || r."txtYear" || '-' || r.docno                         as doc_id,      -- RN-01 / INC-02
        r.cia, r."txtYear"::int, r.docno, r."txtBatchNo"::int,
        limpio.normaliza_texto(r."txtAccNo"), limpio.normaliza_texto(r."txtAccDesc"),
        limpio.normaliza_texto(r."txtTrans"), limpio.normaliza_texto(r."txtDocType"),
        limpio.normaliza_texto(r."txt_D/H"), limpio.normaliza_texto(r."txtUserId"),
        limpio.normaliza_texto(r."txtUserIdpos"), r."txtPeriod"::int, r.moneda,
        r."varAmt"::numeric, r."txtTC"::numeric,
        case when r.moneda = 'MXN' and r."txtTC"::numeric = 0 then 1 else r."txtTC"::numeric end,   -- RN-05 / INC-03
        r."valAmt_mxp"::numeric,
        case when r."txt_D/H" = 'S' then r."valAmt_mxp"::numeric else 0 end,
        case when r."txt_D/H" = 'H' then -r."valAmt_mxp"::numeric else 0 end,
        nullif(r."txtUnitNo", '')::numeric,                                    -- RN-06 / INC-04
        limpio.normaliza_texto(r."txtUnit"),
        limpio.normaliza_texto(r."txtPosicion"),
        split_part(r."txtPosicion", '-', 1), split_part(r."txtPosicion", '-', 2), split_part(r."txtPosicion", '-', 3),
        limpio.normaliza_texto(r."txtTpAfec"),
        limpio.normaliza_texto(r."txtTpAfec") = 'M',                            -- RN-04 / INC-05
        to_date(r."datGLdate", 'YYYYMMDD'),                                     -- RN-03 / INC-01
        to_date(r."txtGLcreate", 'YYYYMMDD')
    from (select *, limpio.normaliza_texto("txtCia") cia, limpio.normaliza_texto("txtDocNo") docno,
                 limpio.normaliza_texto("txtCurncy") moneda
          from raw.registros) r;

    refresh materialized view limpio.mv_documentos;

    select jsonb_build_object(
        'cuentas',    (select count(*) from limpio.cuentas),
        'tipos_doc',  (select count(*) from limpio.tipos_doc),
        'sociedades', (select count(*) from limpio.sociedades),
        'usuarios',   (select count(*) from limpio.usuarios),
        'lineas',     (select count(*) from limpio.lineas),
        'documentos', (select count(*) from limpio.mv_documentos)) into v;
    return v;
end $$;

alter table limpio.parametros enable row level security;
alter table limpio.map_rubro  enable row level security;
alter table limpio.map_grupo  enable row level security;
alter table limpio.cuentas    enable row level security;
alter table limpio.tipos_doc  enable row level security;
alter table limpio.sociedades enable row level security;
alter table limpio.usuarios   enable row level security;
alter table limpio.lineas     enable row level security;
