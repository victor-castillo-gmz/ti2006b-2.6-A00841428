-- =====================================================================
-- LedgerGraph · 03_vistas_derivadas.sql
-- Atributos derivados (tabla acondicionada) y pruebas de calidad en SQL.
-- Equivale a pipeline/features.py (build_documentos) y pipeline/quality.py.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Partidas enriquecidas con catálogos (nivel partida)
-- ---------------------------------------------------------------------
create or replace view limpio.v_lineas as
select l.*,
       c.cuenta_desc, c.rubro, c.grupo_analisis, c.clase, c.naturaleza,
       c.es_complementaria, c.es_impuesto, c.es_iva_trasladado, c.es_iva_acreditable,
       s.sociedad_nombre, s.pais, s.moneda_funcional,
       u.area, u.usuario_sociedad, u.tipo_usuario, u.estatus, u.fecha_baja,
       t.tipo_doc_desc, t.tipo_doc_origen,
       (l.fecha_creacion - l.fecha_contable)   as rezago_dias,
       abs(l.importe_mxn)                      as importe_abs_mxn
from limpio.lineas l
left join limpio.cuentas    c on c.cuenta   = l.cuenta
left join limpio.sociedades s on s.sociedad = l.sociedad
left join limpio.usuarios   u on u.usuario  = l.usuario
left join limpio.tipos_doc  t on t.tipo_doc = l.tipo_doc;
comment on view limpio.v_lineas is 'Partidas limpias unidas a los catálogos (cuenta, sociedad/país, usuario, tipo de documento).';

-- ---------------------------------------------------------------------
-- Documentos (unidad de análisis) con todos los atributos derivados.
-- Materializada porque la consultan el motor de reglas y la app.
-- ---------------------------------------------------------------------
drop materialized view if exists limpio.mv_documentos cascade;
create materialized view limpio.mv_documentos as
with p as (
    select limpio.param_date('fecha_corte')            as fecha_corte,
           limpio.param_date('fecha_referencia')       as fecha_ref,
           limpio.param_num('rezago_max_dias')         as rezago_max,
           limpio.param_num('rezago_extremo_dias')     as rezago_ext,
           limpio.param_num('multiplo_redondo')        as mult,
           limpio.param_num('monto_min_redondo')       as monto_min_red,
           limpio.param_num('fraccion_bajo_umbral')    as frac,
           limpio.param_num('tolerancia_cuadre')       as tol,
           string_to_array((select valor from limpio.parametros where clave = 'umbrales_autorizacion'), ',')::numeric[] as umbrales
),
d as (
    select l.doc_id,
           min(l.sociedad) sociedad, min(l.anio) anio, min(l.num_doc) num_doc,
           min(l.tipo_doc) tipo_doc, min(l.transaccion) transaccion, min(l.usuario) usuario,
           min(l.fecha_contable) fecha_contable, min(l.fecha_creacion) fecha_creacion,
           min(l.periodo) periodo, min(l.moneda) moneda,
           count(*)                                   n_lineas,
           count(distinct l.cuenta)                   n_cuentas,
           round(sum(l.cargo_mxn), 2)                 monto_mxn,
           round(sum(l.importe_mo) filter (where l.importe_mo > 0), 2) monto_mo,
           round(sum(l.importe_mxn), 2)               suma_mxn,
           bool_or(l.captura_manual)                  captura_manual,
           string_agg(distinct l.cuenta || ':' || l.dh, '|' order by l.cuenta || ':' || l.dh) combinacion,
           string_agg(distinct l.cuenta, '|' order by l.cuenta)                                combinacion_cuentas,
           string_agg(distinct c.grupo_analisis, '|' order by c.grupo_analisis)               combinacion_grupos,
           array_agg(distinct c.grupo_analisis)       grupos
    from limpio.lineas l
    left join limpio.cuentas c on c.cuenta = l.cuenta
    group by l.doc_id
)
select d.doc_id, d.sociedad, s.sociedad_nombre, s.pais, d.anio, d.num_doc,
       d.tipo_doc, t.tipo_doc_desc, t.tipo_doc_origen, d.transaccion,
       d.usuario, u.area, u.tipo_usuario, u.usuario_sociedad, u.fecha_baja as fecha_baja_usuario,
       d.fecha_contable, d.fecha_creacion, d.periodo, extract(month from d.fecha_contable)::int as mes,
       d.moneda, d.n_lineas, d.n_cuentas, d.monto_mxn, d.monto_mo, d.suma_mxn,
       abs(d.suma_mxn) <= p.tol                                             as cuadra,
       d.captura_manual,
       (d.fecha_creacion - d.fecha_contable)                                as rezago_dias,
       (d.fecha_creacion - d.fecha_contable) > p.rezago_max                 as rezago_mayor_max,
       (d.fecha_creacion - d.fecha_contable) > p.rezago_ext                 as rezago_extremo,
       (extract(isodow from d.fecha_contable) in (6,7) or extract(isodow from d.fecha_creacion) in (6,7)) as fin_semana,
       d.captura_manual and (extract(isodow from d.fecha_contable) in (6,7) or extract(isodow from d.fecha_creacion) in (6,7))
                                                                            as captura_manual_fin_semana,
       coalesce(u.fecha_baja is not null and d.fecha_creacion > u.fecha_baja, false) as usuario_baja_a_fecha,
       coalesce(u.tipo_usuario = 'Genérico', false)                         as usuario_generico,
       coalesce(u.tipo_usuario = 'Sistema', false)                          as usuario_sistema,
       coalesce(u.usuario_sociedad <> d.sociedad, true)                     as usuario_otra_sociedad,
       d.fecha_creacion > p.fecha_corte                                     as creado_post_corte,
       d.fecha_creacion > p.fecha_ref                                       as fecha_creacion_futura,
       (round(d.monto_mxn * 100)::bigint % (p.mult * 100)::bigint = 0 and d.monto_mxn >= p.monto_min_red) as importe_redondo,
       exists (select 1 from unnest(p.umbrales) t where d.monto_mxn >= p.frac * t and d.monto_mxn < t)    as justo_bajo_umbral,
       d.captura_manual <> coalesce(t.tipo_doc_origen = 'Manual', false)   as origen_difiere_catalogo,
       d.combinacion, d.combinacion_cuentas, d.combinacion_grupos, d.grupos
from d
cross join p
left join limpio.sociedades s on s.sociedad = d.sociedad
left join limpio.usuarios   u on u.usuario  = d.usuario
left join limpio.tipos_doc  t on t.tipo_doc = d.tipo_doc;

create unique index if not exists mv_documentos_pk on limpio.mv_documentos (doc_id);
create index if not exists mv_documentos_soc_idx   on limpio.mv_documentos (pais, sociedad, periodo);
create index if not exists mv_documentos_combo_idx on limpio.mv_documentos (combinacion);
create index if not exists mv_documentos_user_idx  on limpio.mv_documentos (usuario);
create index if not exists mv_documentos_grupos_gin on limpio.mv_documentos using gin (grupos);

-- ---------------------------------------------------------------------
-- Pruebas de calidad en SQL (mismas que pipeline/quality.py)
-- ---------------------------------------------------------------------
create or replace view limpio.v_calidad as
select 'Partidas cargadas' prueba, (select count(*) from limpio.lineas)::text valor, '200000' esperado
union all select 'Documentos', (select count(*) from limpio.mv_documentos)::text, '84893'
union all select 'Documentos descuadrados', (select count(*) from limpio.mv_documentos where not cuadra)::text, '0'
union all select 'Partidas con signo contrario a D/H',
    (select count(*) from limpio.lineas where (dh = 'S' and importe_mxn < 0) or (dh = 'H' and importe_mxn > 0))::text, '0'
union all select 'Máx |varAmt×TC − valAmt_mxp|',
    (select max(abs(importe_mo * tc_aplicado - importe_mxn)) from limpio.lineas)::text, '<= 0.01'
union all select 'Partidas con cuenta fuera de catálogo',
    (select count(*) from limpio.lineas l where not exists (select 1 from limpio.cuentas c where c.cuenta = l.cuenta))::text, '0'
union all select 'Partidas con usuario fuera de catálogo',
    (select count(*) from limpio.lineas l where not exists (select 1 from limpio.usuarios u where u.usuario = l.usuario))::text, '0'
union all select 'Partidas con periodo ≠ mes contable',
    (select count(*) from limpio.lineas where periodo <> extract(month from fecha_contable))::text, '0'
union all select 'Cuentas con movimientos sin grupo de análisis',
    (select count(distinct l.cuenta) from limpio.lineas l join limpio.cuentas c using (cuenta) where c.grupo_analisis is null)::text, '0'
union all select 'Docs captura manual en fin de semana', (select count(*) from limpio.mv_documentos where captura_manual_fin_semana)::text, 'señal'
union all select 'Docs usuario dado de baja', (select count(*) from limpio.mv_documentos where usuario_baja_a_fecha)::text, 'señal'
union all select 'Docs usuario genérico', (select count(*) from limpio.mv_documentos where usuario_generico)::text, 'señal'
union all select 'Docs creados post corte', (select count(*) from limpio.mv_documentos where creado_post_corte)::text, 'señal'
union all select 'Docs con creación futura', (select count(*) from limpio.mv_documentos where fecha_creacion_futura)::text, 'señal'
union all select 'Docs rezago > máximo', (select count(*) from limpio.mv_documentos where rezago_mayor_max)::text, 'señal'
union all select 'Docs origen ≠ catálogo', (select count(*) from limpio.mv_documentos where origen_difiere_catalogo)::text, 'INC-05';
comment on view limpio.v_calidad is 'Pruebas de calidad y conteo de señales de control (deben coincidir con docs/generated/fase1_metricas.json).';

-- Las vistas no se exponen a la llave anónima: se revoca el acceso por defecto.
revoke all on limpio.v_lineas, limpio.v_calidad, limpio.mv_documentos from anon, authenticated;
