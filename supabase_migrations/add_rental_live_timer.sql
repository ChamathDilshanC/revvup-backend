-- Live rental timer: when owner confirms pickup / return.

ALTER TABLE public.rental_bookings
  ADD COLUMN IF NOT EXISTS rent_started_at timestamptz,
  ADD COLUMN IF NOT EXISTS rent_ended_at timestamptz;

CREATE INDEX IF NOT EXISTS idx_rental_bookings_owner_status
  ON public.rental_bookings (owner_id, status);
