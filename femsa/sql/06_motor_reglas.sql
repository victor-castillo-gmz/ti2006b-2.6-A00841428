-- =====================================================================
-- LedgerGraph · 06_motor_reglas.sql  (Fase 4)
-- Motor de reglas variables en Postgres. Misma semántica que pipeline/rules_engine.py:
--   * Una partida pertenece a un lado si cumple grupo/rubro/cuenta (OR entre sí), dh, y no está excluida.
--   * no_deben_coexistir: viola si hay ≥1 partida del lado A y ≥1 partida distinta del lado B.
--   * deben_coexistir:    viola si hay partidas del lado A y ninguna del lado B.
--   * filtros: restringen el universo de documentos.
--   * excepciones: un documento que viola pero cumple TODOS los criterios de una excepción queda "explicado".
-- Funciones:
--   evaluar_definicion(jsonb)  → documentos que violan una definición (sin guardar)
--   vista_previa_regla(jsonb)  → resumen para el constructor de reglas (docs, monto, por país)
--   evaluar_regla(id)          → recalcula y guarda public.excepciones de una regla
--   evaluar_todas()            → recalcula todas las reglas activas
-- Al insertar/editar una regla, un trigger guarda la versión en reglas_historial y la re-evalúa.
-- =====================================================================

-- Arreglo JSON → contiene el texto (tolerante a null / no-arreglo)
create or replace function public.jarr_tiene(arr jsonb, val text) returns boolean
language sql immutable as $$
    select coalesce(jsonb_typeof(arr) = 'array' and arr ? val, false)
$$;

create or replace function public.jarr_vacio(arr jsonb) returns boolean
language sql immutable as $$
    select arr is null or jsonb_typeof(arr) <> 'array' or jsonb_array_length(arr) = 0
$$;

-- ¿La partida pertenece al lado de la regla?
create or replace function public.lado_coincide(lado jsonb, p_grupo text, p_rubro text, p_cuenta text, p_dh text,
                                                p_compl boolean, p_imp boolean, p_ivat boolean, p_ivaa boolean)
returns boolean language sql immutable as $$
    select case
        when lado is null or jsonb_typeof(lado) <> 'object' or lado = '{}'::jsonb then false
        else
            (case when public.jarr_vacio(lado->'grupo') and public.jarr_vacio(lado->'rubro') and public.jarr_vacio(lado->'cuenta')
                  then true
                  else public.jarr_tiene(lado->'grupo', p_grupo) or public.jarr_tiene(lado->'rubro', p_rubro)
                       or public.jarr_tiene(lado->'cuenta', p_cuenta) end)
            and (lado->>'dh' is null or lado->>'dh' = p_dh)
            and not public.jarr_tiene(lado->'excluir_cuentas', p_cuenta)
            and not (public.jarr_tiene(lado->'excluir_si', 'es_complementaria') and coalesce(p_compl, false))
            and not (public.jarr_tiene(lado->'excluir_si', 'es_impuesto') and coalesce(p_imp, false))
            and not (public.jarr_tiene(lado->'excluir_si', 'es_iva_trasladado') and coalesce(p_ivat, false))
            and not (public.jarr_tiene(lado->'excluir_si', 'es_iva_acreditable') and coalesce(p_ivaa, false))
    end
$$;

-- ¿El documento pasa los filtros de la regla?
create or replace function public.doc_pasa_filtros(f jsonb, d limpio.mv_documentos) returns boolean
language sql stable as $$
    select f is null or jsonb_typeof(f) <> 'object' or (
            (public.jarr_vacio(f->'tipo_doc')     or public.jarr_tiene(f->'tipo_doc', d.tipo_doc))
        and (public.jarr_vacio(f->'transaccion')  or public.jarr_tiene(f->'transaccion', d.transaccion))
        and (public.jarr_vacio(f->'usuario')      or public.jarr_tiene(f->'usuario', d.usuario))
        and (public.jarr_vacio(f->'tipo_usuario') or public.jarr_tiene(f->'tipo_usuario', d.tipo_usuario))
        and (public.jarr_vacio(f->'sociedad')     or public.jarr_tiene(f->'sociedad', d.sociedad))
        and (public.jarr_vacio(f->'pais')         or public.jarr_tiene(f->'pais', d.pais))
        and (public.jarr_vacio(f->'area')         or public.jarr_tiene(f->'area', d.area))
        and (f->>'captura' is null or (f->>'captura' = 'manual' and d.captura_manual)
                                   or (f->>'captura' = 'automatica' and not d.captura_manual))
        and (f->>'monto_min'  is null or d.monto_mxn   >= (f->>'monto_min')::numeric)
        and (f->>'monto_max'  is null or d.monto_mxn   <= (f->>'monto_max')::numeric)
        and (f->>'rezago_min' is null or d.rezago_dias >= (f->>'rezago_min')::int)
        and (f->>'rezago_max' is null or d.rezago_dias <= (f->>'rezago_max')::int))
$$;

-- ¿El documento cumple TODOS los criterios de una excepción?
create or replace function public.doc_cumple_excepcion(e jsonb, d limpio.mv_documentos) returns boolean
language sql stable as $$
    select (public.jarr_vacio(e->'cuenta_presente') or exists (
                select 1 from limpio.lineas l where l.doc_id = d.doc_id and public.jarr_tiene(e->'cuenta_presente', l.cuenta)))
       and (public.jarr_vacio(e->'tipo_doc')     or public.jarr_tiene(e->'tipo_doc', d.tipo_doc))
       and (public.jarr_vacio(e->'transaccion')  or public.jarr_tiene(e->'transaccion', d.transaccion))
       and (public.jarr_vacio(e->'tipo_usuario') or public.jarr_tiene(e->'tipo_usuario', d.tipo_usuario))
       and (public.jarr_vacio(e->'usuario')      or public.jarr_tiene(e->'usuario', d.usuario))
       and (public.jarr_vacio(e->'sociedad')     or public.jarr_tiene(e->'sociedad', d.sociedad))
       and (public.jarr_vacio(e->'pais')         or public.jarr_tiene(e->'pais', d.pais))
       and (public.jarr_vacio(e->'combinacion')  or public.jarr_tiene(e->'combinacion', d.combinacion))
$$;

-- Evalúa una definición (sin guardar). def = {tipo, lado_a, lado_b, filtros, excepciones}
create or replace function public.evaluar_definicion(def jsonb)
returns table (doc_id text, estado text, motivo text)
language sql stable as $$
    with l as (
        select l.doc_id,
               public.lado_coincide(def->'lado_a', c.grupo_analisis, c.rubro, l.cuenta, l.dh,
                                    c.es_complementaria, c.es_impuesto, c.es_iva_trasladado, c.es_iva_acreditable) as a,
               public.lado_coincide(def->'lado_b', c.grupo_analisis, c.rubro, l.cuenta, l.dh,
                                    c.es_complementaria, c.es_impuesto, c.es_iva_trasladado, c.es_iva_acreditable) as b
        from limpio.lineas l join limpio.cuentas c on c.cuenta = l.cuenta
    ),
    agg as (
        select l.doc_id, count(*) filter (where a) na, count(*) filter (where b) nb, count(*) filter (where a and b) nab
        from l group by l.doc_id
    ),
    viol as (
        select agg.doc_id from agg
        where case def->>'tipo'
                when 'no_deben_coexistir' then na > 0 and nb > 0 and (na + nb - nab) >= 2
                when 'deben_coexistir'    then na > 0 and nb = 0
                else false end
    ),
    f as (
        select d.* from viol v join limpio.mv_documentos d on d.doc_id = v.doc_id
        where public.doc_pasa_filtros(def->'filtros', d)
    )
    select f.doc_id,
           case when e.motivo is null then 'excepcion' else 'explicado' end,
           e.motivo
    from f
    left join lateral (
        select coalesce(x.value->>'motivo', 'excepción configurada') as motivo
        from jsonb_array_elements(case when jsonb_typeof(def->'excepciones') = 'array' then def->'excepciones' else '[]'::jsonb end)
             with ordinality as x(value, ord)
        where public.doc_cumple_excepcion(x.value, f)
        order by x.ord limit 1
    ) e on true
$$;

-- Resumen para la vista previa del constructor de reglas (no guarda nada).
-- Se ejecuta con EXECUTE y la definición como literal: así Postgres planea la consulta con la definición
-- como constante e "inlinea" las funciones del motor (de ~25 s a < 1 s).
create or replace function public.vista_previa_regla(def jsonb) returns jsonb
language plpgsql stable as $$
declare res jsonb;
begin
    execute format($q$
    with r as (select * from public.evaluar_definicion(%L::jsonb)),
         d as (select r.estado, m.* from r join limpio.mv_documentos m on m.doc_id = r.doc_id)
    select jsonb_build_object(
        'docs_excepcion',  (select count(*) from d where estado = 'excepcion'),
        'monto_excepcion', coalesce((select sum(monto_mxn) from d where estado = 'excepcion'), 0),
        'docs_explicados', (select count(*) from d where estado = 'explicado'),
        'monto_explicado', coalesce((select sum(monto_mxn) from d where estado = 'explicado'), 0),
        'universo',        (select count(*) from limpio.mv_documentos),
        'por_pais', coalesce((select jsonb_agg(jsonb_build_object('pais', pais, 'sociedad', sociedad, 'docs', n, 'monto', mt) order by n desc)
                              from (select pais, sociedad, count(*) n, sum(monto_mxn) mt from d where estado = 'excepcion' group by 1, 2) t), '[]'::jsonb),
        'por_usuario', coalesce((select jsonb_agg(jsonb_build_object('usuario', usuario, 'docs', n) order by n desc)
                              from (select usuario, count(*) n from d where estado = 'excepcion' group by 1 order by 2 desc limit 8) t), '[]'::jsonb),
        'ejemplos', coalesce((select jsonb_agg(doc_id) from (select d.doc_id from d left join public.scores_documento s using (doc_id)
                              where estado = 'excepcion' order by s.score desc nulls last limit 10) t), '[]'::jsonb))
    $q$, def) into res;
    return res;
end $$;

-- Recalcula y guarda las excepciones de una regla (EXECUTE con literal, ver nota arriba)
create or replace function public.evaluar_regla(p_id text) returns int
language plpgsql as $$
declare
    r public.reglas;
    n int := 0;
begin
    select * into r from public.reglas where id = p_id;
    delete from public.excepciones where regla_id = p_id;
    if r.id is null or not r.activa then
        return 0;
    end if;
    execute format('insert into public.excepciones (regla_id, doc_id, estado, motivo)
                    select %L, e.doc_id, e.estado, e.motivo from public.evaluar_definicion(%L::jsonb) e',
                   p_id, r.definicion || jsonb_build_object('tipo', r.tipo));
    get diagnostics n = row_count;
    return n;
end $$;

create or replace function public.evaluar_todas() returns table (regla_id text, documentos int)
language sql as $$
    select id, public.evaluar_regla(id) from public.reglas order by id
$$;

-- Historial + re-evaluación automática al guardar una regla
create or replace function public.reglas_tg() returns trigger
language plpgsql as $$
begin
    if tg_op = 'UPDATE' then
        new.version := old.version + 1;
        new.actualizado_en := now();
    end if;
    insert into public.reglas_historial (regla_id, version, nombre, definicion, activa, severidad, cambiado_por, accion)
    values (new.id, new.version, new.nombre, new.definicion, new.activa, new.severidad,
            coalesce(new.actualizado_por, new.creado_por), case when tg_op = 'INSERT' then 'alta' else 'edicion' end);
    return new;
end $$;

create or replace function public.reglas_eval_tg() returns trigger
language plpgsql as $$
begin
    perform public.evaluar_regla(new.id);
    return null;
end $$;

drop trigger if exists reglas_version on public.reglas;
create trigger reglas_version before insert or update on public.reglas
    for each row execute function public.reglas_tg();
drop trigger if exists reglas_evaluar on public.reglas;
create trigger reglas_evaluar after insert or update on public.reglas
    for each row execute function public.reglas_eval_tg();

-- ---------------------------------------------------------------------
-- Vistas para la app
-- ---------------------------------------------------------------------
-- Último veredicto del auditor por documento
create or replace view public.v_feedback_ultimo as
select distinct on (doc_id) doc_id, veredicto, comentario, auditor, creado_en
from public.feedback order by doc_id, creado_en desc;

-- Documentos con score, reglas violadas y estado de revisión (base de la bandeja)
create or replace view public.v_documentos as
select d.doc_id, d.sociedad, d.sociedad_nombre, d.pais, d.num_doc, d.tipo_doc, d.tipo_doc_desc, d.transaccion,
       d.usuario, d.area, d.tipo_usuario, d.fecha_contable, d.fecha_creacion, d.periodo, d.mes, d.moneda,
       d.n_lineas, d.monto_mxn, d.captura_manual, d.rezago_dias, d.fin_semana, d.usuario_baja_a_fecha,
       d.usuario_generico, d.creado_post_corte, d.importe_redondo, d.combinacion, d.combinacion_grupos,
       s.score, s.ranking, s.percentil, s.prioridad, s.explicacion, s.segunda_opinion,
       coalesce(x.reglas, '{}') as reglas_violadas,
       coalesce(array_length(x.reglas, 1), 0) as n_reglas,
       f.veredicto as veredicto_auditor, f.comentario as comentario_auditor, f.auditor, f.creado_en as revisado_en
from limpio.mv_documentos d
left join public.scores_documento s on s.doc_id = d.doc_id
left join (select e.doc_id, array_agg(e.regla_id order by e.regla_id) reglas
           from public.excepciones e join public.reglas r on r.id = e.regla_id and r.activa
           where e.estado = 'excepcion' group by e.doc_id) x on x.doc_id = d.doc_id
left join public.v_feedback_ultimo f on f.doc_id = d.doc_id;

-- Excepciones activas: viola una regla activa o está en prioridad alta del score,
-- y el auditor no la marcó como "esperada".
create or replace view public.v_excepciones_activas as
select * from public.v_documentos
where (n_reglas > 0 or prioridad = 'alta')
  and coalesce(veredicto_auditor, '') <> 'esperada';

-- Resumen por regla (para el constructor y el resumen ejecutivo)
create or replace view public.v_resumen_reglas as
select r.id, r.nombre, r.tipo, r.severidad, r.activa, r.origen, r.version, r.actualizado_en,
       count(e.doc_id) filter (where e.estado = 'excepcion') as docs_excepcion,
       count(e.doc_id) filter (where e.estado = 'explicado') as docs_explicados,
       coalesce(sum(d.monto_mxn) filter (where e.estado = 'excepcion'), 0) as monto_excepcion
from public.reglas r
left join public.excepciones e on e.regla_id = r.id
left join limpio.mv_documentos d on d.doc_id = e.doc_id
group by r.id;
