-- =====================================================================
-- LedgerGraph · 09_api_acciones.sql  (Fase 6)
-- Resto de la API de la app: bandeja, reglas, sugerencias, feedback y laboratorio.
-- Las escrituras también son funciones: validan en la base y dejan rastro de quién y cuándo.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 3. Bandeja de excepciones (paginada, con filtros y orden)
--    f: filtros de pantalla + {"regla": "R1", "prioridad": "alta|media", "estado": "pendiente|esperada|a_investigar|todos",
--        "texto": "busca en doc_id/usuario", "solo_reglas": true}
--    Universo de la bandeja: documentos que violan una regla activa o con prioridad alta
--    (si se filtra prioridad = media, se incluyen también los de prioridad media).
-- ---------------------------------------------------------------------
create or replace function public.app_bandeja(f jsonb default '{}'::jsonb, p_orden text default 'score',
                                              p_desc boolean default true, p_pagina int default 1, p_tam int default 50)
returns jsonb language plpgsql stable set search_path = '' as $fn$
declare
    ord text := case p_orden when 'monto' then 'monto_mxn' when 'fecha' then 'fecha_contable'
                             when 'reglas' then 'n_reglas' when 'usuario' then 'usuario' else 'score' end;
    tam int := greatest(1, least(coalesce(p_tam, 50), 5000));
    res jsonb;
begin
    execute format($q$
        with p as (select %1$L::jsonb as f),
        b as materialized (
            select v.doc_id, v.fecha_contable, v.fecha_creacion, v.pais, v.sociedad, v.usuario, v.area, v.tipo_doc,
                   v.transaccion, v.monto_mxn, v.moneda, v.captura_manual, v.score, v.percentil, v.prioridad,
                   v.reglas_violadas, v.n_reglas, v.explicacion, v.segunda_opinion, v.veredicto_auditor,
                   v.comentario_auditor, v.auditor, v.revisado_en, v.mes
            from public.v_documentos v, p
            where public.app_pasa(p.f, v.pais, v.sociedad, v.mes, v.usuario)
              and (v.n_reglas > 0 or v.prioridad = 'alta' or (nullif(p.f->>'prioridad', '') = 'media' and v.prioridad = 'media'))
              and (nullif(p.f->>'regla', '') is null or (p.f->>'regla') = any (v.reglas_violadas))
              and (nullif(p.f->>'prioridad', '') is null or v.prioridad = p.f->>'prioridad')
              and (coalesce((p.f->>'solo_reglas')::boolean, false) = false or v.n_reglas > 0)
              and (nullif(p.f->>'texto', '') is null or v.doc_id ilike '%%' || (p.f->>'texto') || '%%'
                   or v.usuario ilike '%%' || (p.f->>'texto') || '%%')
              and case coalesce(nullif(p.f->>'estado', ''), 'pendiente')
                    when 'pendiente'    then v.veredicto_auditor is null
                    when 'esperada'     then v.veredicto_auditor = 'esperada'
                    when 'a_investigar' then v.veredicto_auditor = 'a_investigar'
                    else true end
        )
        select jsonb_build_object(
            'total', (select count(*) from b),
            'monto', (select coalesce(sum(monto_mxn), 0) from b),
            'filas', coalesce((select jsonb_agg(t) from (select * from b order by %2$I %3$s nulls last, doc_id
                                                         limit %4$s offset %5$s) t), '[]'::jsonb))
    $q$, f, ord, case when p_desc then 'desc' else 'asc' end, tam, (greatest(coalesce(p_pagina, 1), 1) - 1) * tam) into res;
    return res;
end $fn$;

-- ---------------------------------------------------------------------
-- 5. Reglas: listado, detalle con historial, guardado (alta/edición) y activación
-- ---------------------------------------------------------------------
create or replace function public.app_reglas() returns jsonb
language sql stable set search_path = '' as $$
    select coalesce(jsonb_agg(t order by t.origen <> 'socio', t.id), '[]'::jsonb) from (
        select r.id, r.nombre, r.riesgo, r.tipo, r.definicion, r.severidad, r.activa, r.origen, r.fuente, r.nota,
               r.version, r.creado_por, r.actualizado_por, r.actualizado_en,
               s.docs_excepcion, s.docs_explicados, s.monto_excepcion
        from public.reglas r join public.v_resumen_reglas s on s.id = r.id) t
$$;

create or replace function public.app_regla(p_id text) returns jsonb
language sql stable set search_path = '' as $$
    select jsonb_build_object(
        'regla', (select to_jsonb(r) from public.reglas r where r.id = p_id),
        'resumen', (select to_jsonb(s) from public.v_resumen_reglas s where s.id = p_id),
        'historial', coalesce((select jsonb_agg(h order by h.version desc) from public.reglas_historial h where h.regla_id = p_id), '[]'::jsonb))
$$;

-- p_regla = {id?, nombre, riesgo, tipo, severidad, activa, definicion:{lado_a, lado_b, filtros, excepciones}}
create or replace function public.app_guardar_regla(p_regla jsonb, p_auditor text) returns jsonb
language plpgsql set search_path = '' as $fn$
declare
    v_id text := nullif(p_regla->>'id', '');
    v_def jsonb := coalesce(p_regla->'definicion', '{}'::jsonb);
begin
    if not exists (select 1 from public.auditores where id = p_auditor) then
        raise exception 'Auditor desconocido: %', p_auditor;
    end if;
    if coalesce(p_regla->>'tipo', '') not in ('no_deben_coexistir', 'deben_coexistir') then
        raise exception 'Tipo de regla inválido';
    end if;
    if coalesce(jsonb_typeof(v_def->'lado_a'), '') <> 'object' or coalesce(jsonb_typeof(v_def->'lado_b'), '') <> 'object' then
        raise exception 'La regla necesita lado A y lado B';
    end if;
    if coalesce(btrim(p_regla->>'nombre'), '') = '' then
        raise exception 'La regla necesita un nombre';
    end if;
    if v_id is null then
        v_id := 'A' || lpad((coalesce((select max(substring(id from 2)::int) from public.reglas where id ~ '^A[0-9]+$'), 0) + 1)::text, 3, '0');
        insert into public.reglas (id, nombre, riesgo, tipo, definicion, severidad, activa, origen, fuente, creado_por, actualizado_por)
        values (v_id, p_regla->>'nombre', p_regla->>'riesgo', p_regla->>'tipo', v_def,
                coalesce(p_regla->>'severidad', 'media'), coalesce((p_regla->>'activa')::boolean, true),
                coalesce(nullif(p_regla->>'origen', ''), 'auditor'), p_regla->>'fuente', p_auditor, p_auditor);
    else
        update public.reglas set nombre = p_regla->>'nombre', riesgo = p_regla->>'riesgo', tipo = p_regla->>'tipo',
               definicion = v_def, severidad = coalesce(p_regla->>'severidad', severidad),
               activa = coalesce((p_regla->>'activa')::boolean, activa), actualizado_por = p_auditor
        where id = v_id;
        if not found then raise exception 'No existe la regla %', v_id; end if;
    end if;
    return public.app_regla(v_id);
end $fn$;

create or replace function public.app_activar_regla(p_id text, p_activa boolean, p_auditor text) returns jsonb
language plpgsql set search_path = '' as $fn$
begin
    update public.reglas set activa = p_activa, actualizado_por = p_auditor where id = p_id;
    return public.app_regla(p_id);
end $fn$;

-- ---------------------------------------------------------------------
-- 6. Sugerencias
-- ---------------------------------------------------------------------
create or replace function public.app_sugerencias(p_estado text default 'pendiente') returns jsonb
language sql stable set search_path = '' as $$
    select coalesce(jsonb_agg(s order by s.estado, s.tipo, s.soporte_docs desc), '[]'::jsonb)
    from public.sugerencias s where p_estado = 'todas' or s.estado = p_estado
$$;

create or replace function public.app_decidir_sugerencia(p_id bigint, p_decision text, p_auditor text, p_motivo text)
returns jsonb language plpgsql set search_path = '' as $fn$
declare
    s public.sugerencias;
    rp jsonb;
    nueva jsonb;
    v_regla text;
begin
    select * into s from public.sugerencias where id = p_id;
    if s.id is null then raise exception 'No existe la sugerencia %', p_id; end if;
    if s.estado <> 'pendiente' then raise exception 'La sugerencia ya fue decidida'; end if;
    if p_decision not in ('aceptada', 'rechazada') then raise exception 'Decisión inválida'; end if;
    if p_decision = 'rechazada' and coalesce(btrim(p_motivo), '') = '' then raise exception 'Indica el motivo del rechazo'; end if;
    rp := s.regla_propuesta;
    if p_decision = 'aceptada' then
        if s.tipo = 'excepcion_por_feedback' then
            v_regla := rp->>'regla_id';
            update public.reglas
               set definicion = jsonb_set(definicion, '{excepciones}',
                                          coalesce(definicion->'excepciones', '[]'::jsonb) || jsonb_build_array(rp->'agregar_excepcion')),
                   actualizado_por = p_auditor
             where id = v_regla;
        else
            nueva := jsonb_build_object('nombre', rp->>'nombre', 'riesgo', rp->>'riesgo', 'tipo', rp->>'tipo',
                                        'severidad', coalesce(rp->>'severidad', 'media'), 'activa', true, 'origen', 'sugerida',
                                        'fuente', 'Sugerencia #' || s.id || ' (' || s.tipo || ')',
                                        'definicion', jsonb_build_object('lado_a', rp->'lado_a', 'lado_b', rp->'lado_b',
                                                                         'filtros', coalesce(rp->'filtros', '{}'::jsonb),
                                                                         'excepciones', coalesce(rp->'excepciones', '[]'::jsonb)));
            v_regla := (public.app_guardar_regla(nueva, p_auditor)->'regla'->>'id');
        end if;
    end if;
    update public.sugerencias set estado = p_decision, decidido_por = p_auditor, decidido_en = now(),
                                  motivo = p_motivo, regla_id = v_regla where id = p_id;
    return (select to_jsonb(x) from public.sugerencias x where x.id = p_id);
end $fn$;

-- ---------------------------------------------------------------------
-- 4b. Feedback del auditor (el trigger feedback_aprende puede proponer una excepción)
-- ---------------------------------------------------------------------
create or replace function public.app_feedback(p_doc text, p_veredicto text, p_comentario text, p_auditor text,
                                               p_regla text default null) returns jsonb
language plpgsql set search_path = '' as $fn$
begin
    if coalesce(btrim(p_comentario), '') = '' then raise exception 'El comentario es obligatorio: ¿por qué?'; end if;
    if not exists (select 1 from limpio.mv_documentos where doc_id = p_doc) then raise exception 'Documento inexistente'; end if;
    insert into public.feedback (doc_id, regla_id, veredicto, comentario, auditor)
    values (p_doc, nullif(p_regla, ''), p_veredicto, p_comentario, p_auditor);
    return (select coalesce(jsonb_agg(f order by f.creado_en desc), '[]'::jsonb) from public.feedback f where f.doc_id = p_doc);
end $fn$;

-- ---------------------------------------------------------------------
-- 7. Laboratorio de modelos
-- ---------------------------------------------------------------------
create or replace function public.app_laboratorio() returns jsonb
language sql stable set search_path = '' as $$
    select jsonb_build_object(
        'modelos', coalesce((select jsonb_agg(l order by l.pr_auc desc) from public.laboratorio_modelos l), '[]'::jsonb),
        'fase3', (select valor from public.metricas_generales where clave = 'fase3'),
        'calibracion_feedback', coalesce((select jsonb_agg(c) from public.v_calibracion_feedback c), '[]'::jsonb))
$$;

do $$
declare fn text;
begin
    foreach fn in array array['public.app_bandeja(jsonb,text,boolean,int,int)', 'public.app_reglas()', 'public.app_regla(text)',
                              'public.app_guardar_regla(jsonb,text)', 'public.app_activar_regla(text,boolean,text)',
                              'public.app_sugerencias(text)', 'public.app_decidir_sugerencia(bigint,text,text,text)',
                              'public.app_feedback(text,text,text,text,text)', 'public.app_laboratorio()']
    loop
        execute format('revoke execute on function %s from public, anon, authenticated', fn);
        execute format('grant execute on function %s to service_role', fn);
    end loop;
end $$;
