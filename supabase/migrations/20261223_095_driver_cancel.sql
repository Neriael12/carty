-- AB#95. Cancelling a ride and its live requests is one transaction.
create or replace function public.driver_cancel_ride(p_ride_id uuid, p_driver_id uuid)
returns jsonb language plpgsql set search_path = pg_catalog, public as $$
declare
  v_ride public.rides;
  v_event_id uuid;
  v_cancelled integer;
begin
  select event_id into v_event_id from public.rides where id = p_ride_id;
  if not found then raise exception 'ride_not_found'; end if;
  perform 1 from public.events where id = v_event_id for share;
  select * into v_ride from public.rides where id = p_ride_id for update;
  if not found then raise exception 'ride_not_found'; end if;
  if v_ride.driver_id is distinct from p_driver_id then raise exception 'not_driver'; end if;
  update public.rides set status = 'cancelled' where id = p_ride_id returning * into v_ride;
  update public.ride_requests set status = 'cancelled'
    where ride_id = p_ride_id and status in ('pending', 'approved');
  get diagnostics v_cancelled = row_count;
  return jsonb_build_object('updated', to_jsonb(v_ride), 'cancelled_requests', v_cancelled);
end;
$$;

-- A request that passed the HTTP pre-check must not slip in after cancellation,
-- an edit that removed its direction, or an approval that took the final seat.
create or replace function public.driver_check_new_request()
returns trigger language plpgsql set search_path = pg_catalog, public as $$
declare
  v_ride public.rides;
  v_event_id uuid;
  v_event_status text;
begin
  if new.status <> 'pending' then return new; end if;
  select event_id into v_event_id from public.rides where id = new.ride_id;
  if not found then raise exception 'ride_not_found'; end if;
  select status into v_event_status from public.events where id = v_event_id for share;
  if not found or v_event_status <> 'active' then raise exception 'event_inactive'; end if;
  select * into v_ride from public.rides where id = new.ride_id for update;
  if not found then raise exception 'ride_not_found'; end if;
  if v_ride.status <> 'active' then raise exception 'ride_inactive'; end if;
  if new.event_id is distinct from v_ride.event_id then raise exception 'request_event_mismatch'; end if;
  if new.passenger_id = v_ride.driver_id then raise exception 'self_request'; end if;
  if new.direction not in ('outbound','return','both') or
     (new.direction = 'both' and v_ride.direction <> 'both') or
     (new.direction <> 'both' and v_ride.direction not in (new.direction, 'both')) then
    raise exception 'request_direction_unavailable';
  end if;
  if (new.direction in ('outbound','both') and new.seats_requested > v_ride.seats_outbound) or
     (new.direction in ('return','both') and new.seats_requested > v_ride.seats_return) then
    raise exception 'insufficient_seats';
  end if;
  return new;
end;
$$;
drop trigger if exists check_new_ride_request on public.ride_requests;
create trigger check_new_ride_request before insert on public.ride_requests
  for each row execute function public.driver_check_new_request();
notify pgrst, 'reload schema';
