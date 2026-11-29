-- =====================================================================
-- LedgerGraph · 05_app.sql  (Fases 4 y 5)
-- Tablas que usa la app (esquema public, expuesto por la API de Supabase solo a la service role).
--   reglas (+ historial), excepciones, scores_documento, grafo_*, comunidades, sugerencias,
--   feedback, cedulas, auditores, perfil_usuario, laboratorio_modelos.
-- Las tablas con datos de análisis las llena pipeline/load_supabase.py; las de interacción
-- (feedback, sugerencias decididas, reglas editadas, cédulas) las escribe la app.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Auditores (identidad mínima para registrar quién decide qué)
-- ---------------------------------------------------------------------
create table if not exists public.auditores (
    id      text primary key,
    nombre  text not null,
    rol     text not null default 'Auditor'
);
insert into public.auditores values
    ('auditor_demo', 'Auditor(a) demo', 'Auditor'),
    ('lider_demo',   'Líder de auditoría demo', 'Jefatura')
on conflict (id) do nothing;

-- ---------------------------------------------------------------------
-- Reglas variables: la definición es un JSON declarativo (ver pipeline/rules_engine.py)
-- ---------------------------------------------------------------------
create table if not exists public.reglas (
    id              text primary key,
    nombre          text not null,
    riesgo          text,
    tipo            text not null check (tipo in ('no_deben_coexistir', 'deben_coexistir')),
    definicion      jsonb not null,          -- {lado_a, lado_b, filtros, excepciones}
    severidad       text not null default 'media' check (severidad in ('alta', 'media', 'baja')),
    activa          boolean not null default true,
    origen          text not null default 'socio' check (origen in ('socio', 'sugerida', 'auditor')),
    fuente          text,
    nota            text,
    version         int not null default 1,
    creado_por      text not null default 'sistema',
    creado_en       timestamptz not null default now(),
    actualizado_por text,
    actualizado_en  timestamptz not null default now()
);

create table if not exists public.reglas_historial (
    id            bigint generated always as identity primary key,
    regla_id      text not null,
    version       int not null,
    nombre        text,
    definicion    jsonb,
    activa        boolean,
    severidad     text,
    cambiado_por  text,
    cambiado_en   timestamptz not null default now(),
    accion        text not null              -- alta | edicion | baja
);

-- ---------------------------------------------------------------------
-- Excepciones (resultado de evaluar las reglas; se recalcula al editar una regla)
-- ---------------------------------------------------------------------
create table if not exists public.excepciones (
    regla_id     text not null references public.reglas (id) on delete cascade,
    doc_id       text not null,
    estado       text not null check (estado in ('excepcion', 'explicado')),
    motivo       text,
    evaluado_en  timestamptz not null default now(),
    primary key (regla_id, doc_id)
);
create index if not exists excepciones_doc_idx on public.excepciones (doc_id);

-- ---------------------------------------------------------------------
-- Score por documento (método elegido en la Fase 3) y su explicación
-- ---------------------------------------------------------------------
create table if not exists public.scores_documento (
    doc_id           text primary key,
    score            numeric not null,
    ranking          int not null,
    percentil        numeric not null,      -- 0–100 (100 = más sospechoso)
    prioridad        text not null check (prioridad in ('alta', 'media', 'baja')),
    componentes      jsonb not null,        -- {componente: puntos}
    bits             jsonb not null,        -- {componente: bits de sorpresa sin ponderar}
    explicacion      jsonb not null,        -- [{evidencia, puntos}] top 4
    segunda_opinion  numeric,               -- percentil del autoencoder (detector complementario)
    metodo           text not null,
    version          text not null,
    calculado_en     timestamptz not null default now()
);
create index if not exists scores_rank_idx on public.scores_documento (ranking);

-- ---------------------------------------------------------------------
-- Grafo contable (para el explorador)
-- ---------------------------------------------------------------------
create table if not exists public.comunidades (
    comunidad   int primary key,
    nombre      text not null,
    n_cuentas   int,
    documentos  int,
    monto_mxn   numeric
);
create table if not exists public.grafo_nodos (
    cuenta          text primary key,
    cuenta_desc     text,
    grupo_analisis  text,
    rubro           text,
    comunidad       int references public.comunidades (comunidad),
    docs            int,
    monto_mxn       numeric,
    fuerza          numeric,
    intermediacion  numeric,
    pagerank        numeric,
    participacion   numeric,
    x               numeric,
    y               numeric
);
create table if not exists public.grafo_aristas (
    cuenta_a   text not null,
    cuenta_b   text not null,
    docs       int not null,
    monto_mxn  numeric,
    pmi        numeric,
    rara       boolean not null,
    primary key (cuenta_a, cuenta_b)
);

-- ---------------------------------------------------------------------
-- Reglas sugeridas por el sistema (con evidencia) y decisión del auditor
-- ---------------------------------------------------------------------
create table if not exists public.sugerencias (
    id            bigint generated always as identity primary key,
    clave         text not null unique,      -- identificador estable (para recargas idempotentes)
    tipo          text not null,             -- arista_rara | asociacion_fuerte | combinacion_exclusiva
    titulo        text not null,
    descripcion   text,
    regla_propuesta jsonb not null,          -- misma forma que public.reglas (sin id)
    evidencia     jsonb not null,            -- {soporte_docs, monto_mxn, usuarios, sociedades, ejemplos, ...}
    soporte_docs  int,
    monto_mxn     numeric,
    estado        text not null default 'pendiente' check (estado in ('pendiente', 'aceptada', 'rechazada')),
    decidido_por  text,
    decidido_en   timestamptz,
    motivo        text,
    regla_id      text,
    creado_en     timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- Feedback del auditor (quién, cuándo, por qué)
-- ---------------------------------------------------------------------
create table if not exists public.feedback (
    id          bigint generated always as identity primary key,
    doc_id      text not null,
    regla_id    text,
    veredicto   text not null check (veredicto in ('esperada', 'a_investigar')),
    comentario  text not null,
    auditor     text not null references public.auditores (id),
    creado_en   timestamptz not null default now()
);
create index if not exists feedback_doc_idx on public.feedback (doc_id, creado_en desc);

-- ---------------------------------------------------------------------
-- Cédulas de auditoría generadas por el copiloto (Fase 7)
-- ---------------------------------------------------------------------
create table if not exists public.cedulas (
    id          bigint generated always as identity primary key,
    doc_id      text,                         -- null = resumen ejecutivo del periodo
    tipo        text not null default 'documento' check (tipo in ('documento', 'resumen_periodo')),
    contenido   jsonb not null,
    markdown    text not null,
    modelo      text not null,
    contexto_hash text not null,              -- hash de los datos enviados al LLM (caché)
    creado_por  text,
    creado_en   timestamptz not null default now()
);
create index if not exists cedulas_doc_idx on public.cedulas (doc_id, contexto_hash);

-- ---------------------------------------------------------------------
-- Perfil de riesgo por usuario y laboratorio de modelos (agregados de Python)
-- ---------------------------------------------------------------------
create table if not exists public.perfil_usuario (
    usuario            text primary key,
    distancia_pares    numeric,
    n_pares            int,
    combinaciones_exclusivas int,
    docs_exclusivos    int
);
create table if not exists public.laboratorio_modelos (
    metodo          text primary key,
    nombre          text not null,
    pr_auc          numeric, pr_auc_sd numeric,
    p_at_50 numeric, p_at_100 numeric, p_at_500 numeric,
    r_at_50 numeric, r_at_100 numeric, r_at_500 numeric,
    roc_auc         numeric,
    segundos        numeric,
    explicabilidad  int,
    docs_para_90    int,
    elegido         boolean not null default false,
    recall_por_tipo jsonb,
    casos_conocidos jsonb
);
create table if not exists public.metricas_generales (
    clave  text primary key,
    valor  jsonb not null
);
