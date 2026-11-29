-- =====================================================================
-- LedgerGraph · 08_api_app.sql  (Fase 6)
-- API de la app: una función por pantalla (supabase.rpc). Toda la lógica de negocio vive en SQL.
-- Filtros comunes (jsonb f): {"pais": "...", "sociedad": "...", "mes_desde": 1, "mes_hasta": 9, "usuario": "..."}
-- Solo la service role (servidor de la app) puede ejecutarlas.
-- =====================================================================

-- ¿El documento pasa los filtros de pantalla?
create or replace function public.app_pasa(f jsonb, p_pais text, p_sociedad text, p_mes int, p_usuario text)
returns boolean language sql immutable as $$
    select (f is null or (
            (nullif(f->>'pais', '') is null      or p_pais = f->>'pais')
        and (nullif(f->>'sociedad', '') is null  or p_sociedad = f->>'sociedad')
        and (nullif(f->>'mes_desde', '') is null or p_mes >= (f->>'mes_desde')::int)
        and (nullif(f->>'mes_hasta', '') is null or p_mes <= (f->>'mes_hasta')::int)
        and (nullif(f->>'usuario', '') is null   or p_usuario = f->>'usuario')))
$$;

-- ---------------------------------------------------------------------
-- 1. Resumen ejecutivo
-- ---------------------------------------------------------------------
create or replace function public.app_resumen(f jsonb default '{}'::jsonb) returns jsonb
language sql stable as $$
    with d as materialized (
        -- solo las columnas que se usan: materializar filas angostas es ~10× más rápido
        select v.doc_id, v.pais, v.sociedad, v.sociedad_nombre, v.mes, v.monto_mxn, v.prioridad, v.n_reglas,
               v.veredicto_auditor, v.score, (v.n_reglas > 0 or v.prioridad = 'alta') as en_excepcion
        from public.v_documentos v
        where public.app_pasa(f, v.pais, v.sociedad, v.mes, v.usuario)
    ),
    e as (select * from d where en_excepcion and coalesce(veredicto_auditor, '') <> 'esperada')
    select jsonb_build_object(
        'kpis', jsonb_build_object(
            'documentos',      (select count(*) from d),
            'monto_total',     (select coalesce(sum(monto_mxn), 0) from d),
            'docs_excepcion',  (select count(*) from e),
            'monto_riesgo',    (select coalesce(sum(monto_mxn), 0) from e),
            'docs_alta',       (select count(*) from d where prioridad = 'alta'),
            'docs_reglas',     (select count(*) from d where n_reglas > 0),
            'revisados',       (select count(*) from d where veredicto_auditor is not null),
            'a_investigar',    (select count(*) from d where veredicto_auditor = 'a_investigar'),
            'reglas_activas',  (select count(*) from public.reglas where activa),
            'sugerencias_pendientes', (select count(*) from public.sugerencias where estado = 'pendiente'),
            'cobertura_pct',   100),
        'mensual', coalesce((select jsonb_agg(t order by t.mes) from (
            select mes, count(*) as docs, count(*) filter (where en_excepcion) as docs_excepcion,
                   count(*) filter (where prioridad = 'alta') as docs_alta,
                   coalesce(sum(monto_mxn) filter (where en_excepcion), 0) as monto_excepcion
            from d group by mes) t), '[]'::jsonb),
        'por_sociedad', coalesce((select jsonb_agg(t order by t.docs_excepcion desc) from (
            select pais, sociedad, min(sociedad_nombre) as sociedad_nombre, count(*) as docs,
                   count(*) filter (where en_excepcion) as docs_excepcion,
                   count(*) filter (where prioridad = 'alta') as docs_alta,
                   coalesce(sum(monto_mxn) filter (where en_excepcion), 0) as monto_excepcion,
                   round(100.0 * count(*) filter (where en_excepcion) / count(*), 2) as pct_excepcion
            from d group by pais, sociedad) t), '[]'::jsonb),
        'por_regla', coalesce((select jsonb_agg(t order by t.docs desc) from (
            select r.id, r.nombre, r.severidad, count(*) as docs, coalesce(sum(d.monto_mxn), 0) as monto
            from public.excepciones x join public.reglas r on r.id = x.regla_id and r.activa
            join d on d.doc_id = x.doc_id where x.estado = 'excepcion' group by r.id, r.nombre, r.severidad) t), '[]'::jsonb),
        'prioridad', coalesce((select jsonb_object_agg(prioridad, n) from (
            select prioridad, count(*) n from d where prioridad is not null group by 1) t), '{}'::jsonb),
        'top', coalesce((select jsonb_agg(t) from (
            select v.doc_id, v.usuario, v.pais, v.sociedad, v.monto_mxn, v.score, v.prioridad, v.reglas_violadas, v.explicacion
            from public.v_documentos v
            where v.doc_id in (select doc_id from e order by score desc nulls last limit 8)
            order by v.score desc nulls last) t), '[]'::jsonb))
$$;

-- ---------------------------------------------------------------------
-- 2. Explorador del grafo (se recalcula con los filtros)
-- ---------------------------------------------------------------------
create or replace function public.app_grafo(f jsonb default '{}'::jsonb) returns jsonb
language plpgsql stable as $fn$
begin
    -- Sin filtros: el grafo global ya está precalculado (grafo_nodos / grafo_aristas)
    if f is null or not exists (select 1 from jsonb_each_text(f) where nullif(value, '') is not null) then
        return jsonb_build_object(
            'total_docs', (select count(*) from limpio.mv_documentos),
            'nodos', (select jsonb_agg(jsonb_build_object(
                        'id', g.cuenta, 'label', g.cuenta_desc, 'grupo', g.grupo_analisis, 'rubro', g.rubro,
                        'comunidad', g.comunidad, 'docs', g.docs, 'docs_global', g.docs, 'pagerank', g.pagerank,
                        'intermediacion', g.intermediacion, 'participacion', g.participacion, 'x', g.x, 'y', g.y))
                      from public.grafo_nodos g),
            'aristas', (select jsonb_agg(jsonb_build_object(
                        'source', a.cuenta_a, 'target', a.cuenta_b, 'docs', a.docs, 'docs_global', a.docs,
                        'rara', a.rara, 'pmi', a.pmi)) from public.grafo_aristas a),
            'comunidades', (select jsonb_agg(c order by c.comunidad) from public.comunidades c));
    end if;
    return (
    with docs as (
        select d.doc_id from limpio.mv_documentos d
        where public.app_pasa(f, d.pais, d.sociedad, d.mes, d.usuario)
    ),
    acc as (select distinct l.doc_id, l.cuenta from limpio.lineas l join docs on docs.doc_id = l.doc_id),
    nodos as (select cuenta, count(*) as n from acc group by cuenta),
    pares as (
        select a.cuenta as ca, b.cuenta as cb, count(*) as n
        from acc a join acc b on a.doc_id = b.doc_id and a.cuenta < b.cuenta group by 1, 2
    )
    select jsonb_build_object(
        'total_docs', (select count(*) from docs),
        'nodos', coalesce((select jsonb_agg(jsonb_build_object(
                    'id', g.cuenta, 'label', g.cuenta_desc, 'grupo', g.grupo_analisis, 'rubro', g.rubro,
                    'comunidad', g.comunidad, 'docs', n.n, 'docs_global', g.docs, 'pagerank', g.pagerank,
                    'intermediacion', g.intermediacion, 'participacion', g.participacion, 'x', g.x, 'y', g.y))
                 from nodos n join public.grafo_nodos g on g.cuenta = n.cuenta), '[]'::jsonb),
        'aristas', coalesce((select jsonb_agg(jsonb_build_object(
                    'source', p.ca, 'target', p.cb, 'docs', p.n, 'docs_global', a.docs,
                    'rara', coalesce(a.rara, true), 'pmi', a.pmi))
                 from pares p left join public.grafo_aristas a on a.cuenta_a = p.ca and a.cuenta_b = p.cb), '[]'::jsonb),
        'comunidades', coalesce((select jsonb_agg(c order by c.comunidad) from public.comunidades c), '[]'::jsonb)));
end $fn$;

-- Documentos detrás de un nodo (cuenta_b null) o de una arista
create or replace function public.app_docs_grafo(f jsonb, p_cuenta_a text, p_cuenta_b text default null) returns jsonb
language sql stable as $$
    with base as (
        select v.* from public.v_documentos v
        where public.app_pasa(f, v.pais, v.sociedad, v.mes, v.usuario)
          and exists (select 1 from limpio.lineas l where l.doc_id = v.doc_id and l.cuenta = p_cuenta_a)
          and (p_cuenta_b is null or exists (select 1 from limpio.lineas l where l.doc_id = v.doc_id and l.cuenta = p_cuenta_b))
    )
    select jsonb_build_object(
        'total', (select count(*) from base),
        'monto', (select coalesce(sum(monto_mxn), 0) from base),
        'usuarios', coalesce((select jsonb_agg(t) from (select usuario, count(*) n from base group by 1 order by 2 desc limit 6) t), '[]'::jsonb),
        'documentos', coalesce((select jsonb_agg(t) from (
            select doc_id, fecha_contable, usuario, pais, sociedad, tipo_doc, monto_mxn, score, prioridad, n_reglas, reglas_violadas
            from base order by score desc nulls last limit 100) t), '[]'::jsonb))
$$;

-- ---------------------------------------------------------------------
-- 4. Detalle de documento (todo lo necesario para explicarlo con números)
-- ---------------------------------------------------------------------
create or replace function public.app_documento(p_doc text) returns jsonb
language sql stable as $$
    with d as (select * from public.v_documentos where doc_id = p_doc),
    m as (select * from limpio.mv_documentos where doc_id = p_doc),
    lin as (
        select l.num_linea, l.cuenta, c.cuenta_desc, c.grupo_analisis, c.rubro, g.comunidad, l.dh, l.moneda,
               l.importe_mo, l.importe_mxn, l.tc_aplicado, l.posicion
        from limpio.lineas l join limpio.cuentas c on c.cuenta = l.cuenta
        left join public.grafo_nodos g on g.cuenta = l.cuenta
        where l.doc_id = p_doc order by l.num_linea
    )
    select jsonb_build_object(
        'documento', (select to_jsonb(d) from d),
        'atributos', (select to_jsonb(m) - 'grupos' from m),
        'score', (select to_jsonb(s) from public.scores_documento s where s.doc_id = p_doc),
        'lineas', coalesce((select jsonb_agg(lin) from lin), '[]'::jsonb),
        'reglas', coalesce((select jsonb_agg(t) from (
            select x.regla_id, r.nombre, r.riesgo, r.severidad, r.activa, x.estado, x.motivo
            from public.excepciones x join public.reglas r on r.id = x.regla_id
            where x.doc_id = p_doc order by x.estado, x.regla_id) t), '[]'::jsonb),
        'estadisticas', (select jsonb_build_object(
            'universo', (select count(*) from limpio.mv_documentos),
            'docs_misma_combinacion', (select count(*) from limpio.mv_documentos x where x.combinacion = m.combinacion),
            'docs_usuario', (select count(*) from limpio.mv_documentos x where x.usuario = m.usuario),
            'docs_usuario_misma_combinacion', (select count(*) from limpio.mv_documentos x where x.usuario = m.usuario and x.combinacion = m.combinacion),
            'usuarios_con_esta_combinacion', (select count(distinct x.usuario) from limpio.mv_documentos x where x.combinacion = m.combinacion),
            'monto_mediano_combinacion', (select percentile_cont(0.5) within group (order by x.monto_mxn) from limpio.mv_documentos x where x.combinacion = m.combinacion)
        ) from m),
        'cuentas_usuario', coalesce((select jsonb_agg(t) from (
            select lin.cuenta, lin.cuenta_desc,
                   (select count(distinct l2.doc_id) from limpio.lineas l2 where l2.cuenta = lin.cuenta and l2.usuario = (select usuario from m)) as docs_usuario,
                   (select count(distinct l2.doc_id) from limpio.lineas l2 where l2.cuenta = lin.cuenta) as docs_universo
            from (select distinct cuenta, cuenta_desc from lin) lin) t), '[]'::jsonb),
        'aristas', coalesce((select jsonb_agg(t) from (
            select a.cuenta_a, a.cuenta_b, a.docs, a.pmi, a.rara
            from public.grafo_aristas a
            where a.cuenta_a in (select cuenta from lin) and a.cuenta_b in (select cuenta from lin)
            order by a.docs) t), '[]'::jsonb),
        'feedback', coalesce((select jsonb_agg(t order by t.creado_en desc) from (
            select f.id, f.veredicto, f.comentario, f.auditor, a.nombre as auditor_nombre, f.regla_id, f.creado_en
            from public.feedback f left join public.auditores a on a.id = f.auditor where f.doc_id = p_doc) t), '[]'::jsonb),
        'cedulas', coalesce((select jsonb_agg(t order by t.creado_en desc) from (
            select id, modelo, creado_en, creado_por from public.cedulas where doc_id = p_doc) t), '[]'::jsonb))
$$;

-- ---------------------------------------------------------------------
-- 5. Catálogos para filtros y constructor de reglas
-- ---------------------------------------------------------------------
create or replace function public.app_catalogos() returns jsonb
language sql stable as $$
    select jsonb_build_object(
        'paises', (select jsonb_agg(distinct pais order by pais) from limpio.mv_documentos),
        'sociedades', (select jsonb_agg(t order by t.sociedad) from (select distinct sociedad, sociedad_nombre, pais from limpio.mv_documentos) t),
        'usuarios', (select jsonb_agg(t order by t.usuario) from (select usuario, usuario_nombre, area, tipo_usuario, estatus from limpio.usuarios
                     where usuario in (select distinct usuario from limpio.mv_documentos)) t),
        'grupos', (select jsonb_agg(distinct grupo_analisis order by grupo_analisis) from limpio.cuentas where grupo_analisis is not null),
        'rubros', (select jsonb_agg(distinct rubro order by rubro) from limpio.cuentas c where exists (select 1 from limpio.lineas l where l.cuenta = c.cuenta)),
        'cuentas', (select jsonb_agg(t order by t.cuenta) from (select c.cuenta, c.cuenta_desc, c.grupo_analisis, c.rubro, c.es_complementaria, c.es_impuesto
                    from limpio.cuentas c where exists (select 1 from limpio.lineas l where l.cuenta = c.cuenta)) t),
        'tipos_doc', (select jsonb_agg(t order by t.tipo_doc) from (select tipo_doc, tipo_doc_desc, tipo_doc_origen from limpio.tipos_doc
                      where tipo_doc in (select distinct tipo_doc from limpio.mv_documentos)) t),
        'transacciones', (select jsonb_agg(t order by t.transaccion) from (select transaccion, descripcion from dw.dim_transaccion) t),
        'auditores', (select jsonb_agg(a order by a.id) from public.auditores a),
        'meses', jsonb_build_array(1, 2, 3, 4, 5, 6, 7, 8, 9))
$$;

-- ---------------------------------------------------------------------
-- 8. Riesgo por usuario
-- ---------------------------------------------------------------------
create or replace function public.app_usuarios(f jsonb default '{}'::jsonb) returns jsonb
language sql stable as $$
    with d as (select * from public.v_documentos v where public.app_pasa(f - 'usuario', v.pais, v.sociedad, v.mes, v.usuario))
    select coalesce(jsonb_agg(t order by t.score_promedio desc nulls last), '[]'::jsonb) from (
        select u.usuario, u.usuario_nombre, u.area, u.tipo_usuario, u.estatus, u.fecha_baja, u.usuario_sociedad,
               count(d.doc_id) as docs,
               round(100.0 * avg(d.captura_manual::int), 1) as pct_manual,
               count(*) filter (where d.n_reglas > 0) as docs_reglas,
               count(*) filter (where d.prioridad = 'alta') as docs_alta,
               round(avg(d.score)::numeric, 2) as score_promedio,
               round(100.0 * count(*) filter (where d.prioridad = 'alta') / nullif(count(d.doc_id), 0), 2) as pct_alta,
               coalesce(sum(d.monto_mxn), 0) as monto,
               count(*) filter (where d.fin_semana and d.captura_manual) as fin_semana_manual,
               count(*) filter (where d.usuario_baja_a_fecha) as despues_de_baja,
               p.distancia_pares, p.combinaciones_exclusivas, p.docs_exclusivos
        from limpio.usuarios u
        join d on d.usuario = u.usuario
        left join public.perfil_usuario p on p.usuario = u.usuario
        group by u.usuario, u.usuario_nombre, u.area, u.tipo_usuario, u.estatus, u.fecha_baja, u.usuario_sociedad,
                 p.distancia_pares, p.combinaciones_exclusivas, p.docs_exclusivos) t
$$;

create or replace function public.app_usuario(p_usuario text) returns jsonb
language sql stable as $$
    with u as (select * from limpio.usuarios where usuario = p_usuario),
    pares as (select usuario from limpio.usuarios where area = (select area from u) and tipo_usuario = (select tipo_usuario from u)
              and usuario <> p_usuario),
    uso as (
        select l.usuario, l.cuenta, count(distinct l.doc_id) as docs
        from limpio.lineas l where l.usuario = p_usuario or l.usuario in (select usuario from pares) group by 1, 2
    ),
    tot as (select usuario, count(*) as docs from limpio.mv_documentos where usuario = p_usuario or usuario in (select usuario from pares) group by 1)
    select jsonb_build_object(
        'usuario', (select to_jsonb(u) from u),
        'perfil', (select to_jsonb(p) from public.perfil_usuario p where p.usuario = p_usuario),
        'pares', (select coalesce(jsonb_agg(usuario), '[]'::jsonb) from pares),
        'cuentas', coalesce((select jsonb_agg(t order by t.pct_usuario desc nulls last, t.pct_pares desc) from (
            select c.cuenta, c.cuenta_desc, c.grupo_analisis,
                   round(100.0 * coalesce((select docs from uso where usuario = p_usuario and cuenta = c.cuenta), 0)
                         / nullif((select docs from tot where usuario = p_usuario), 0), 2) as pct_usuario,
                   round((select avg(100.0 * coalesce(x.docs, 0) / t2.docs) from tot t2
                          left join uso x on x.usuario = t2.usuario and x.cuenta = c.cuenta
                          where t2.usuario <> p_usuario), 2) as pct_pares
            from limpio.cuentas c where c.cuenta in (select cuenta from uso)) t
            where coalesce(t.pct_usuario, 0) > 0 or coalesce(t.pct_pares, 0) >= 1), '[]'::jsonb),
        'mensual', coalesce((select jsonb_agg(t order by t.mes) from (
            select mes, count(*) docs, count(*) filter (where n_reglas > 0 or prioridad = 'alta') as docs_excepcion
            from public.v_documentos where usuario = p_usuario group by mes) t), '[]'::jsonb),
        'top', coalesce((select jsonb_agg(t) from (
            select doc_id, fecha_contable, sociedad, monto_mxn, score, prioridad, reglas_violadas, explicacion
            from public.v_documentos where usuario = p_usuario order by score desc nulls last limit 10) t), '[]'::jsonb))
$$;

-- ---------------------------------------------------------------------
-- Feedback → aprendizaje: si el auditor marca como "esperada" ≥ 3 documentos con la MISMA combinación de cuentas
-- que violan la MISMA regla, el sistema propone agregar esa combinación como excepción de la regla.
-- ---------------------------------------------------------------------
create or replace function public.feedback_tg() returns trigger
language plpgsql set search_path = '' as $$
declare
    x record;
    n int;
    combo text;
begin
    if new.veredicto <> 'esperada' then
        return new;
    end if;
    select d.combinacion into combo from limpio.mv_documentos d where d.doc_id = new.doc_id;
    for x in select e.regla_id from public.excepciones e where e.doc_id = new.doc_id and e.estado = 'excepcion'
             and (new.regla_id is null or e.regla_id = new.regla_id) loop
        select count(distinct f.doc_id) into n
        from public.feedback f
        join limpio.mv_documentos d on d.doc_id = f.doc_id and d.combinacion = combo
        join public.excepciones e on e.doc_id = f.doc_id and e.regla_id = x.regla_id
        where f.veredicto = 'esperada';
        if n >= 3 then
            insert into public.sugerencias (clave, tipo, titulo, descripcion, regla_propuesta, evidencia, soporte_docs, monto_mxn)
            select 'feedback:' || x.regla_id || ':' || combo, 'excepcion_por_feedback',
                   'Excepción aprendida del feedback en ' || x.regla_id,
                   n || ' documentos con la misma combinación de cuentas fueron marcados como esperados por Auditoría.',
                   jsonb_build_object('regla_id', x.regla_id,
                                      'agregar_excepcion', jsonb_build_object('motivo', 'Patrón validado por Auditoría (feedback)',
                                                                             'combinacion', jsonb_build_array(combo))),
                   jsonb_build_object('soporte_docs', n, 'combinacion', combo,
                                      'docs_afectados', (select count(*) from public.excepciones e2 join limpio.mv_documentos d2 on d2.doc_id = e2.doc_id
                                                         where e2.regla_id = x.regla_id and d2.combinacion = combo and e2.estado = 'excepcion'),
                                      'auditores', (select jsonb_agg(distinct f.auditor) from public.feedback f
                                                    join limpio.mv_documentos d on d.doc_id = f.doc_id and d.combinacion = combo
                                                    where f.veredicto = 'esperada')),
                   n, null
            on conflict (clave) do update set soporte_docs = excluded.soporte_docs, evidencia = excluded.evidencia,
                                              descripcion = excluded.descripcion
            where public.sugerencias.estado = 'pendiente';
        end if;
    end loop;
    return new;
end $$;

drop trigger if exists feedback_aprende on public.feedback;
create trigger feedback_aprende after insert on public.feedback for each row execute function public.feedback_tg();

-- Calibración del score con el feedback: para cada evidencia principal, ¿qué fracción de los documentos revisados
-- resultó "a investigar"? Es la señal que se usa para re-ajustar los pesos (pipeline/recalibrar.py).
create or replace view public.v_calibracion_feedback with (security_invoker = true) as
with ult as (select * from public.v_feedback_ultimo),
     top as (select s.doc_id, (s.explicacion->0->>'componente') as componente, s.prioridad
             from public.scores_documento s join ult on ult.doc_id = s.doc_id)
select top.componente, count(*) as revisados,
       count(*) filter (where ult.veredicto = 'a_investigar') as a_investigar,
       round(100.0 * count(*) filter (where ult.veredicto = 'a_investigar') / count(*), 1) as pct_a_investigar
from top join ult on ult.doc_id = top.doc_id group by top.componente;

-- Permisos: solo la service role
do $$
declare fn text;
begin
    foreach fn in array array['public.app_pasa(jsonb,text,text,int,text)', 'public.app_resumen(jsonb)', 'public.app_grafo(jsonb)',
                              'public.app_docs_grafo(jsonb,text,text)', 'public.app_documento(text)', 'public.app_catalogos()',
                              'public.app_usuarios(jsonb)', 'public.app_usuario(text)']
    loop
        execute format('revoke execute on function %s from public, anon, authenticated', fn);
        execute format('grant execute on function %s to service_role', fn);
    end loop;
end $$;
grant select on public.v_calibracion_feedback to service_role;
grant select on dw.dim_transaccion to service_role;
