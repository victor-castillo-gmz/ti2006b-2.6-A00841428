-- =====================================================================
-- LedgerGraph · 01_raw.sql
-- Capa RAW: copia fiel de las 5 hojas del Excel del socio, TODO como texto.
-- No se transforma nada aquí; las conversiones viven en 02_limpio.sql.
-- La carga la hace pipeline/load_supabase.py (COPY, idempotente: TRUNCATE + COPY).
-- =====================================================================

create schema if not exists raw;
comment on schema raw is 'Capa raw: datos del socio tal como vienen en AnalisisDeRegistros_Datos.xlsx (todo texto).';

-- Bitácora de cargas: cada corrida del loader deja un registro (trazabilidad).
create table if not exists raw.cargas (
    carga_id      bigint generated always as identity primary key,
    archivo       text        not null,
    hash_archivo  text        not null,
    filas         jsonb       not null,           -- {"Registros": 200000, ...}
    cargado_en    timestamptz not null default now()
);

-- Hoja Registros (200,000 partidas). Nombres de columna iguales a la fuente.
create table if not exists raw.registros (
    "txtCia"        text,
    "txtAccNo"      text,
    "txtAccDesc"    text,
    "txtTrans"      text,
    "txtDocNo"      text,
    "txtBatchNo"    text,
    "txtGLcreate"   text,   -- fecha de creación AAAAMMDD
    "datGLdate"     text,   -- fecha contable AAAAMMDD
    "txtDocType"    text,
    "txt_D/H"       text,   -- S = cargo (Soll), H = abono (Haben)
    "txtUserId"     text,
    "txtUserIdpos"  text,
    "txtPeriod"     text,
    "txtYear"       text,
    "txtCurncy"     text,
    "varAmt"        text,   -- importe en moneda original (texto en raw)
    "txtTC"         text,   -- tipo de cambio a MXN (0 para MXN en la fuente: INC-03)
    "valAmt_mxp"    text,   -- importe en pesos
    "txtUnitNo"     text,
    "txtUnit"       text,
    "txtPosicion"   text,
    "txtTpAfec"     text    -- M = manual, A = automático
);
comment on table raw.registros is 'Partidas del libro mayor (journal entries) ene–sep 2026, 4 sociedades. Llave natural: txtCia+txtYear+txtDocNo+txtBatchNo.';

create table if not exists raw.cat_cuentas (
    "txtAccNo"   text,
    "txtAccDesc" text,
    "Rubro"      text,
    "Naturaleza" text
);
create table if not exists raw.cat_tiposdoc (
    "txtDocType"  text,
    "Descripcion" text,
    "Origen"      text
);
create table if not exists raw.cat_sociedades (
    "txtCia"   text,
    "Sociedad" text,
    "Pais"     text,
    "Moneda"   text
);
create table if not exists raw.cat_usuarios (
    "txtUserId"    text,
    "Nombre"       text,
    "Area"         text,
    "txtCia"       text,
    "txtUserIdpos" text,
    "Estatus"      text,
    "FechaBaja"    text,
    "TipoUsuario"  text
);

-- RLS activado desde el inicio: sin políticas, nadie con la llave anónima puede leer.
alter table raw.cargas         enable row level security;
alter table raw.registros      enable row level security;
alter table raw.cat_cuentas    enable row level security;
alter table raw.cat_tiposdoc   enable row level security;
alter table raw.cat_sociedades enable row level security;
alter table raw.cat_usuarios   enable row level security;
