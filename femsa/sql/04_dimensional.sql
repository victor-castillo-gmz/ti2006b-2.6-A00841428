-- =====================================================================
-- LedgerGraph · 04_dimensional.sql  (Fase 5)
-- Modelo dimensional estilo Kimball en el esquema dw.
--   Proceso de negocio: registro de partidas de diario (journal entries).
--   Grano de la tabla de hechos: UNA partida (línea) de un documento contable.
--   Dimensiones: fecha (2 roles: contable y creación), cuenta, sociedad, usuario,
--                tipo de documento, transacción SAP. Documento = dimensión degenerada.
-- Se construye 100% en SQL desde la capa limpio:  select dw.refrescar();
-- Lo consume Power BI (conexión Postgres directa) y la app (vistas en public).
-- =====================================================================

create schema if not exists dw;
comment on schema dw is 'Modelo dimensional (Kimball): fact_registro_diario + dimensiones conformadas.';

-- ---------------------------------------------------------------------
-- dim_fecha (role-playing: fecha contable y fecha de creación)
-- ---------------------------------------------------------------------
create table if not exists dw.dim_fecha (
    fecha_key        int primary key,          -- AAAAMMDD
    fecha            date not null unique,
    anio             int not null,
    trimestre        int not null,
    mes              int not null,
    nombre_mes       text not null,
    dia              int not null,
    dia_semana_iso   int not null,             -- 1 = lunes … 7 = domingo
    nombre_dia       text not null,
    es_fin_semana    boolean not null,
    es_fin_de_mes    boolean not null,
    semana_iso       int not null,
    anio_mes         text not null             -- '2026-03'
);

-- ---------------------------------------------------------------------
-- Dimensiones de negocio (llave sustituta + llave natural)
-- ---------------------------------------------------------------------
create table if not exists dw.dim_cuenta (
    cuenta_key          int generated always as identity primary key,
    cuenta              text not null unique,
    cuenta_desc         text,
    rubro               text,
    grupo_analisis      text,
    clase               text,
    naturaleza          text,
    es_complementaria   boolean,
    es_impuesto         boolean,
    es_iva_trasladado   boolean,
    es_iva_acreditable  boolean,
    tiene_movimientos   boolean
);
create table if not exists dw.dim_sociedad (
    sociedad_key      int generated always as identity primary key,
    sociedad          text not null unique,
    sociedad_nombre   text,
    pais              text,
    moneda_funcional  text
);
create table if not exists dw.dim_usuario (
    usuario_key        int generated always as identity primary key,
    usuario            text not null unique,
    usuario_nombre     text,
    area               text,
    usuario_sociedad   text,
    tipo_usuario       text,
    estatus            text,
    fecha_baja         date
);
create table if not exists dw.dim_tipo_documento (
    tipo_doc_key     int generated always as identity primary key,
    tipo_doc         text not null unique,
    tipo_doc_desc    text,
    tipo_doc_origen  text
);
create table if not exists dw.dim_transaccion (
    transaccion_key   int generated always as identity primary key,
    transaccion       text not null unique,
    descripcion       text,
    modulo            text
);

-- Catálogo descriptivo de transacciones SAP observadas (dato de referencia, editable)
create table if not exists dw.ref_transaccion_sap (
    transaccion  text primary key,
    descripcion  text not null,
    modulo       text not null
);
insert into dw.ref_transaccion_sap values
    ('VF01', 'Crear factura de venta', 'SD'),
    ('MIGO', 'Movimiento de mercancías', 'MM'),
    ('F-28', 'Registrar cobro de cliente', 'FI-AR'),
    ('FB01', 'Contabilizar documento (manual)', 'FI-GL'),
    ('MIRO', 'Verificación de factura de proveedor', 'MM'),
    ('F110', 'Corrida de pagos automática', 'FI-AP'),
    ('FB60', 'Registrar factura de acreedor', 'FI-AP'),
    ('FF_5', 'Importar extracto bancario', 'FI-BL'),
    ('FB50', 'Asiento en cuenta de mayor', 'FI-GL'),
    ('F-90', 'Alta de activo fijo con proveedor', 'FI-AA'),
    ('MI07', 'Contabilizar diferencias de inventario', 'MM'),
    ('AFAB', 'Corrida de depreciación', 'FI-AA')
on conflict (transaccion) do nothing;

-- ---------------------------------------------------------------------
-- Tabla de hechos: una fila por partida
-- ---------------------------------------------------------------------
create table if not exists dw.fact_registro_diario (
    doc_id               text    not null,     -- dimensión degenerada (sociedad-año-número)
    num_linea            int     not null,
    num_doc              text    not null,
    fecha_contable_key   int     not null references dw.dim_fecha (fecha_key),
    fecha_creacion_key   int     not null references dw.dim_fecha (fecha_key),
    cuenta_key           int     not null references dw.dim_cuenta (cuenta_key),
    sociedad_key         int     not null references dw.dim_sociedad (sociedad_key),
    usuario_key          int     not null references dw.dim_usuario (usuario_key),
    tipo_doc_key         int     not null references dw.dim_tipo_documento (tipo_doc_key),
    transaccion_key      int     not null references dw.dim_transaccion (transaccion_key),
    dh                   char(1) not null,
    moneda               text,
    importe_mo           numeric(18,2),        -- métrica: importe en moneda original
    tc_aplicado          numeric(18,8),
    importe_mxn          numeric(18,2),        -- métrica principal (con signo)
    cargo_mxn            numeric(18,2),        -- métrica aditiva
    abono_mxn            numeric(18,2),        -- métrica aditiva
    unidades             numeric(18,4),
    captura_manual       boolean,
    rezago_dias          int,                  -- métrica no aditiva (se promedia)
    primary key (doc_id, num_linea)
);
create index if not exists fact_fc_idx   on dw.fact_registro_diario (fecha_contable_key);
create index if not exists fact_cta_idx  on dw.fact_registro_diario (cuenta_key);
create index if not exists fact_soc_idx  on dw.fact_registro_diario (sociedad_key);
create index if not exists fact_usr_idx  on dw.fact_registro_diario (usuario_key);
create index if not exists fact_doc_idx  on dw.fact_registro_diario (doc_id);

-- ---------------------------------------------------------------------
-- Construcción (idempotente)
-- ---------------------------------------------------------------------
create or replace function dw.refrescar() returns jsonb
language plpgsql as $$
declare v jsonb;
begin
    truncate dw.fact_registro_diario;
    truncate dw.dim_cuenta, dw.dim_sociedad, dw.dim_usuario, dw.dim_tipo_documento, dw.dim_transaccion,
             dw.dim_fecha restart identity cascade;

    insert into dw.dim_fecha
    select to_char(d, 'YYYYMMDD')::int, d, extract(year from d)::int, extract(quarter from d)::int,
           extract(month from d)::int,
           (array['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'])[extract(month from d)::int],
           extract(day from d)::int, extract(isodow from d)::int,
           (array['lunes','martes','miércoles','jueves','viernes','sábado','domingo'])[extract(isodow from d)::int],
           extract(isodow from d) in (6, 7), d = (date_trunc('month', d) + interval '1 month - 1 day')::date,
           extract(week from d)::int, to_char(d, 'YYYY-MM')
    from generate_series(date '2025-01-01', date '2027-12-31', interval '1 day') g(d);

    insert into dw.dim_cuenta (cuenta, cuenta_desc, rubro, grupo_analisis, clase, naturaleza, es_complementaria,
                               es_impuesto, es_iva_trasladado, es_iva_acreditable, tiene_movimientos)
    select c.cuenta, c.cuenta_desc, c.rubro, c.grupo_analisis, c.clase, c.naturaleza, c.es_complementaria,
           c.es_impuesto, c.es_iva_trasladado, c.es_iva_acreditable,
           exists (select 1 from limpio.lineas l where l.cuenta = c.cuenta)
    from limpio.cuentas c order by c.cuenta;

    insert into dw.dim_sociedad (sociedad, sociedad_nombre, pais, moneda_funcional)
    select sociedad, sociedad_nombre, pais, moneda_funcional from limpio.sociedades order by sociedad;

    insert into dw.dim_usuario (usuario, usuario_nombre, area, usuario_sociedad, tipo_usuario, estatus, fecha_baja)
    select usuario, usuario_nombre, area, usuario_sociedad, tipo_usuario, estatus, fecha_baja from limpio.usuarios order by usuario;

    insert into dw.dim_tipo_documento (tipo_doc, tipo_doc_desc, tipo_doc_origen)
    select tipo_doc, tipo_doc_desc, tipo_doc_origen from limpio.tipos_doc order by tipo_doc;

    insert into dw.dim_transaccion (transaccion, descripcion, modulo)
    select t.transaccion, coalesce(r.descripcion, 'Sin descripción'), coalesce(r.modulo, 'N/D')
    from (select distinct transaccion from limpio.lineas) t
    left join dw.ref_transaccion_sap r using (transaccion) order by t.transaccion;

    insert into dw.fact_registro_diario
    select l.doc_id, l.num_linea, l.num_doc,
           to_char(l.fecha_contable, 'YYYYMMDD')::int, to_char(l.fecha_creacion, 'YYYYMMDD')::int,
           c.cuenta_key, s.sociedad_key, u.usuario_key, t.tipo_doc_key, x.transaccion_key,
           l.dh, l.moneda, l.importe_mo, l.tc_aplicado, l.importe_mxn, l.cargo_mxn, l.abono_mxn, l.unidades,
           l.captura_manual, l.fecha_creacion - l.fecha_contable
    from limpio.lineas l
    join dw.dim_cuenta c          on c.cuenta = l.cuenta
    join dw.dim_sociedad s        on s.sociedad = l.sociedad
    join dw.dim_usuario u         on u.usuario = l.usuario
    join dw.dim_tipo_documento t  on t.tipo_doc = l.tipo_doc
    join dw.dim_transaccion x     on x.transaccion = l.transaccion;

    select jsonb_build_object(
        'dim_fecha', (select count(*) from dw.dim_fecha),
        'dim_cuenta', (select count(*) from dw.dim_cuenta),
        'dim_sociedad', (select count(*) from dw.dim_sociedad),
        'dim_usuario', (select count(*) from dw.dim_usuario),
        'dim_tipo_documento', (select count(*) from dw.dim_tipo_documento),
        'dim_transaccion', (select count(*) from dw.dim_transaccion),
        'fact_registro_diario', (select count(*) from dw.fact_registro_diario),
        'cuadre_cargos_abonos', (select sum(cargo_mxn) - sum(abono_mxn) from dw.fact_registro_diario)) into v;
    return v;
end $$;

alter table dw.dim_fecha             enable row level security;
alter table dw.dim_cuenta            enable row level security;
alter table dw.dim_sociedad          enable row level security;
alter table dw.dim_usuario           enable row level security;
alter table dw.dim_tipo_documento    enable row level security;
alter table dw.dim_transaccion       enable row level security;
alter table dw.ref_transaccion_sap   enable row level security;
alter table dw.fact_registro_diario  enable row level security;
