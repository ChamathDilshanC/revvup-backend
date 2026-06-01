-- Bike rental pricing (showroom owners can set per listing).

ALTER TABLE public.bikes
  ADD COLUMN IF NOT EXISTS is_rentable boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS rent_per_day numeric,
  ADD COLUMN IF NOT EXISTS rent_per_hour numeric,
  ADD COLUMN IF NOT EXISTS security_deposit numeric DEFAULT 5000;
