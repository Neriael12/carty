-- AB#96, integrated with AB#90: the request and both seat counters commit together.
create or replace function public.driver_lock_pending_request(p_request_id uuid, p_driver_id uuid)
returns public.ride_requests language plpgsql set search_path = pg_catalog, public as $$
declare
  v_ride_id uuid;
  v_ride public.rides;
  v_request public.ride_requests;
begin
  select ride_id into v_ride_id from public.ride_requests where id = p_request_id;
  if not found then raise exception 'request_not_found'; end if;
  v_ride := public.driver_lock_active_ride(v_ride_id, p_driver_id);
  select * into v_request from public.ride_requests where id = p_request_id for update;
  if not found then raise exception 'request_not_found'; end if;
  if v_request.ride_id is distinct from v_ride.id or
     v_request.event_id is distinct from v_ride.event_id then
    raise exception 'request_event_mismatch';
  end if;
  if v_request.status <> 'pending' then raise exception 'request_not_pending'; end if;
  return v_request;
end;
$$;

create or replace function public.driver_approve_request(p_request_id uuid, p_driver_id uuid)
returns jsonb language plpgsql set search_path = pg_catalog, public as $$
declare
  v_request public.ride_requests;
  v_ride public.rides;
  v_out integer;
  v_return integer;
begin
  v_request := public.driver_lock_pending_request(p_request_id, p_driver_id);
  select * into v_ride from public.rides where id = v_request.ride_id;
  if v_request.passenger_id = v_ride.driver_id then raise exception 'self_request'; end if;
  if (v_request.direction = 'both' and v_ride.direction <> 'both') or
     (v_request.direction <> 'both' and v_ride.direction not in (v_request.direction, 'both')) then
    raise exception 'request_direction_unavailable';
  end if;
  v_out := case when v_request.direction in ('outbound','both') then v_request.seats_requested else 0 end;
  v_return := case when v_request.direction in ('return','both') then v_request.seats_requested else 0 end;
  if v_ride.seats_outbound < v_out or v_ride.seats_return < v_return then
    raise exception 'insufficient_seats';
  end if;
  update public.rides set seats_outbound = seats_outbound - v_out, seats_return = seats_return - v_return
    where id = v_ride.id returning * into v_ride;
  update public.ride_requests set status = 'approved' where id = p_request_id returning * into v_request;
  return jsonb_build_object('approved', to_jsonb(v_request), 'updated_ride', to_jsonb(v_ride));
end;
$$;
notify pgrst, 'reload schema';
