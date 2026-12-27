-- AB#94. Apply migrations in filename order in the target PostgreSQL database.
-- Functions run with the caller's privileges; no new table grants are added.
create index if not exists rides_driver_event_idx on public.rides(driver_id, event_id, created_at);
create index if not exists ride_requests_ride_status_idx on public.ride_requests(ride_id, status);

create or replace function public.driver_lock_active_ride(p_ride_id uuid, p_driver_id uuid)
returns public.rides language plpgsql set search_path = pg_catalog, public as $$
declare
  v_ride public.rides;
  v_event_id uuid;
  v_event_status text;
begin
  select event_id into v_event_id from public.rides where id = p_ride_id;
  if not found then raise exception 'ride_not_found'; end if;
  -- Common lock order for edit, cancel, approve and reject: event, ride, request.
  select status into v_event_status from public.events where id = v_event_id for share;
  if not found or v_event_status <> 'active' then raise exception 'event_inactive'; end if;
  select * into v_ride from public.rides where id = p_ride_id for update;
  if not found then raise exception 'ride_not_found'; end if;
  if v_ride.driver_id is distinct from p_driver_id then raise exception 'not_driver'; end if;
  if v_ride.status <> 'active' then raise exception 'ride_inactive'; end if;
  return v_ride;
end;
$$;

create or replace function public.driver_edit_ride(p_ride_id uuid, p_driver_id uuid, p_values jsonb)
returns jsonb language plpgsql set search_path = pg_catalog, public as $$
declare
  v_ride public.rides;
  v_out integer := (p_values->>'seats_outbound')::integer;
  v_return integer := (p_values->>'seats_return')::integer;
  v_direction text := p_values->>'direction';
  v_approved_out integer;
  v_approved_return integer;
begin
  v_ride := public.driver_lock_active_ride(p_ride_id, p_driver_id);
  if v_direction not in ('outbound', 'return', 'both') or
     v_out not between 0 and 8 or v_return not between 0 and 8 or
     nullif(btrim(p_values->>'origin'), '') is null then
    raise exception 'invalid_ride';
  end if;
  select
    coalesce(sum(seats_requested) filter (where direction in ('outbound','both')), 0),
    coalesce(sum(seats_requested) filter (where direction in ('return','both')), 0)
    into v_approved_out, v_approved_return
    from public.ride_requests where ride_id = p_ride_id and status = 'approved';
  if (v_direction = 'return' and v_approved_out > 0) or
     (v_direction = 'outbound' and v_approved_return > 0) then
    raise exception 'approved_direction_conflict';
  end if;
  if v_out < v_approved_out or v_return < v_approved_return then
    raise exception 'capacity_below_approved';
  end if;
  update public.rides set
    origin = p_values->>'origin', direction = v_direction,
    departure_time = p_values->>'departure_time', return_time = p_values->>'return_time',
    pickup_notes = p_values->>'pickup_notes',
    seats_outbound = v_out - v_approved_out, seats_return = v_return - v_approved_return,
    has_fee = (p_values->>'has_fee')::boolean, fee_amount = (p_values->>'fee_amount')::numeric,
    gender_preference = p_values->>'gender_preference'
    where id = p_ride_id returning * into v_ride;
  return to_jsonb(v_ride) || jsonb_build_object('approved_outbound', v_approved_out, 'approved_return', v_approved_return);
end;
$$;
notify pgrst, 'reload schema';
