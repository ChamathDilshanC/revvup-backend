-- Run in Supabase SQL Editor if weight / engine / other specs do not save or show in Explore.
-- Safe to run more than once.

ALTER TABLE public.bikes
  ADD COLUMN IF NOT EXISTS top_speed_mph integer,
  ADD COLUMN IF NOT EXISTS weight_lbs integer,
  ADD COLUMN IF NOT EXISTS engine_cc integer,
  ADD COLUMN IF NOT EXISTS horsepower integer,
  ADD COLUMN IF NOT EXISTS year integer;
