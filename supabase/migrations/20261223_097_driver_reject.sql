-- AB#97. Rejection shares the approval lock order and never changes capacity.
create or replace function public.driver_reject_request(p_request_id uuid, p_driver_id uuid)
returns jsonb language plpgsql set search_path = pg_catalog, public as $$
declare
  v_request public.ride_requests;
begin
  v_request := public.driver_lock_pending_request(p_request_id, p_driver_id);
  update public.ride_requests set status = 'rejected' where id = p_request_id returning * into v_request;
  return jsonb_build_object('rejected', to_jsonb(v_request));
end;
$$;
notify pgrst, 'reload schema';
