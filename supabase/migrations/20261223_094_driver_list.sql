-- AB#94: free seats and approved seats must come from the same DB snapshot.
-- Otherwise an approval between two HTTP reads could inflate the edit total.
create or replace function public.driver_list_rides(p_driver_id uuid, p_event_id uuid default null)
returns jsonb language sql stable set search_path = pg_catalog, public as $$
  select jsonb_build_object('items', coalesce(jsonb_agg(
    to_jsonb(r) || jsonb_build_object(
      'approved_outbound', a.outbound, 'approved_return', a.returning
    ) order by r.created_at desc
  ), '[]'::jsonb))
  from (
    select id,event_id,driver_id,origin,direction,departure_time,return_time,pickup_notes,
      seats_outbound,seats_return,has_fee,fee_amount,gender_preference,status,created_at
    from public.rides
    where driver_id = p_driver_id and (p_event_id is null or event_id = p_event_id)
  ) r
  cross join lateral (
    select
      coalesce(sum(seats_requested) filter (where direction in ('outbound','both')), 0) as outbound,
      coalesce(sum(seats_requested) filter (where direction in ('return','both')), 0) as returning
    from public.ride_requests where ride_id = r.id and status = 'approved'
  ) a;
$$;
notify pgrst, 'reload schema';
