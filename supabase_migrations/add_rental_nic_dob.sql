-- NIC + date of birth on rental bookings.

ALTER TABLE public.rental_bookings
  ADD COLUMN IF NOT EXISTS nic_no text,
  ADD COLUMN IF NOT EXISTS date_of_birth date;

-- Backfill not required; new bookings must supply values via API.
