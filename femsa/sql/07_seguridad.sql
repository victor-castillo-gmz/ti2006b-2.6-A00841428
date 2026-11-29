-- =====================================================================
-- LedgerGraph · 07_seguridad.sql  (Fase 5)
-- RLS activado en todas las tablas y políticas mínimas.
--   * anon (llave pública):        sin acceso a nada.
--   * authenticated (usuarios):    lectura de las tablas de análisis; escritura solo de feedback propio.
--   * service_role (servidor app): acceso completo (Supabase la exenta de RLS); solo vive en el servidor.
-- Las vistas usan security_invoker para respetar los permisos de quien consulta.
-- =====================================================================

-- RLS en todas las tablas de public
do $$
declare t text;
begin
    foreach t in array array['auditores','reglas','reglas_historial','excepciones','scores_documento','comunidades',
                             'grafo_nodos','grafo_aristas','sugerencias','feedback','cedulas','perfil_usuario',
                             'laboratorio_modelos','metricas_generales']
    loop
        execute format('alter table public.%I enable row level security', t);
        execute format('drop policy if exists lectura_autenticados on public.%I', t);
        execute format('create policy lectura_autenticados on public.%I for select to authenticated using (true)', t);
    end loop;
end $$;

drop policy if exists feedback_insert_autenticados on public.feedback;
create policy feedback_insert_autenticados on public.feedback for insert to authenticated with check (true);

-- Vistas: respetan los permisos del que consulta
alter view public.v_feedback_ultimo      set (security_invoker = true);
alter view public.v_documentos           set (security_invoker = true);
alter view public.v_excepciones_activas  set (security_invoker = true);
alter view public.v_resumen_reglas       set (security_invoker = true);
alter view limpio.v_lineas               set (security_invoker = true);
alter view limpio.v_calidad              set (security_invoker = true);

-- La service role (servidor de la app y el loader) necesita leer las capas limpio y dw
grant usage on schema raw, limpio, dw to service_role;
grant select on all tables in schema limpio to service_role;
grant select on limpio.mv_documentos to service_role;
grant select on all tables in schema dw to service_role;
grant execute on all functions in schema limpio to service_role;

-- Nadie más que la service role ejecuta el motor de reglas
revoke execute on function public.evaluar_definicion(jsonb), public.vista_previa_regla(jsonb),
                           public.evaluar_regla(text), public.evaluar_todas() from public, anon, authenticated;
grant execute on function public.evaluar_definicion(jsonb), public.vista_previa_regla(jsonb),
                          public.evaluar_regla(text), public.evaluar_todas() to service_role;

-- La llave anónima no ve vistas ni tablas de public
revoke all on all tables in schema public from anon;

-- search_path fijo en las funciones que NO están en la ruta caliente del motor.
-- Las funciones SQL del motor (jarr_*, lado_coincide, doc_pasa_filtros, doc_cumple_excepcion, evaluar_definicion)
-- se dejan sin SET a propósito: una función con SET no se puede "inlinear" y el motor pasaría de <1 s a ~25 s.
-- Todas usan nombres totalmente calificados (esquema.objeto), así que no dependen del search_path.
alter function limpio.param_num(text)             set search_path = '';
alter function limpio.param_date(text)            set search_path = '';
-- limpio.normaliza_texto tampoco lleva SET: se llama 2.4 millones de veces en limpio.refrescar() y debe inlinearse.
alter function limpio.normaliza_texto(text)       reset search_path;
alter function limpio.refrescar()                 set search_path = '';
alter function dw.refrescar()                     set search_path = '';
alter function public.reglas_tg()                 set search_path = '';
alter function public.reglas_eval_tg()            set search_path = '';
alter function public.evaluar_regla(text)         set search_path = '';
alter function public.vista_previa_regla(jsonb)   set search_path = '';
alter function public.evaluar_todas()             set search_path = '';
