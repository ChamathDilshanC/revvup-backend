-- Run in Supabase SQL Editor — lets owners mark bikes available / not available for clients.

ALTER TABLE public.bikes
  ADD COLUMN IF NOT EXISTS is_available boolean NOT NULL DEFAULT true;
