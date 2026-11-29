-- =====================================================================
-- LedgerGraph · 10_api_cedulas.sql  (Fase 7)
-- Caché y guardado de las cédulas del copiloto. La caché se busca por (documento, hash del contexto):
-- si los datos del documento no cambiaron, se reutiliza la cédula sin volver a llamar al LLM.
-- =====================================================================

create or replace function public.app_cedula_buscar(p_doc text, p_hash text) returns jsonb
language sql stable set search_path = '' as $$
    select to_jsonb(c) from public.cedulas c
    where c.contexto_hash = p_hash and (c.doc_id = p_doc or (p_doc is null and c.doc_id is null))
    order by c.creado_en desc limit 1
$$;

create or replace function public.app_guardar_cedula(p_doc text, p_tipo text, p_contenido jsonb, p_markdown text,
                                                     p_modelo text, p_hash text, p_auditor text) returns jsonb
language plpgsql set search_path = '' as $fn$
declare v_id bigint;
begin
    insert into public.cedulas (doc_id, tipo, contenido, markdown, modelo, contexto_hash, creado_por)
    values (p_doc, p_tipo, p_contenido, p_markdown, p_modelo, p_hash, p_auditor) returning id into v_id;
    return (select to_jsonb(c) from public.cedulas c where c.id = v_id);
end $fn$;

create or replace function public.app_cedula(p_id bigint) returns jsonb
language sql stable set search_path = '' as $$
    select to_jsonb(c) || jsonb_build_object('auditor_nombre', a.nombre)
    from public.cedulas c left join public.auditores a on a.id = c.creado_por where c.id = p_id
$$;

create or replace function public.app_cedulas(p_tipo text default null) returns jsonb
language sql stable set search_path = '' as $$
    select coalesce(jsonb_agg(t order by t.creado_en desc), '[]'::jsonb) from (
        select c.id, c.doc_id, c.tipo, c.modelo, c.creado_en, c.creado_por, c.contenido->>'prioridad' as prioridad
        from public.cedulas c where p_tipo is null or c.tipo = p_tipo limit 200) t
$$;

do $$
declare fn text;
begin
    foreach fn in array array['public.app_cedula_buscar(text,text)',
                              'public.app_guardar_cedula(text,text,jsonb,text,text,text,text)',
                              'public.app_cedula(bigint)', 'public.app_cedulas(text)']
    loop
        execute format('revoke execute on function %s from public, anon, authenticated', fn);
        execute format('grant execute on function %s to service_role', fn);
    end loop;
end $$;
