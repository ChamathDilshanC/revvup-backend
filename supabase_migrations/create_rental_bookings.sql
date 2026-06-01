-- Rental bookings + RLS (API also uses service role).

CREATE TABLE IF NOT EXISTS public.rental_bookings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
  bike_id uuid NOT NULL REFERENCES public.bikes (id) ON DELETE RESTRICT,
  owner_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE RESTRICT,
  customer_name text NOT NULL,
  phone text NOT NULL,
  license_no text NOT NULL,
  license_image_url text,
  pickup_at timestamptz NOT NULL,
  return_at timestamptz NOT NULL,
  duration_hours numeric NOT NULL,
  duration_label text NOT NULL,
  rate_label text NOT NULL,
  rental_fee numeric NOT NULL,
  deposit_amount numeric NOT NULL,
  total_amount numeric NOT NULL,
  currency text NOT NULL DEFAULT 'LKR',
  status text NOT NULL DEFAULT 'PENDING_PICKUP'
    CHECK (status IN ('PENDING_PICKUP', 'ACTIVE', 'COMPLETED', 'CANCELLED')),
  qr_payload text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_rental_bookings_user_id ON public.rental_bookings (user_id);
CREATE INDEX IF NOT EXISTS idx_rental_bookings_owner_id ON public.rental_bookings (owner_id);
CREATE INDEX IF NOT EXISTS idx_rental_bookings_bike_id ON public.rental_bookings (bike_id);
CREATE INDEX IF NOT EXISTS idx_rental_bookings_status ON public.rental_bookings (status);

ALTER TABLE public.rental_bookings ENABLE ROW LEVEL SECURITY;

-- Clients: read own bookings, insert own (when using user JWT)
DROP POLICY IF EXISTS "Users read own rental bookings" ON public.rental_bookings;
CREATE POLICY "Users read own rental bookings"
  ON public.rental_bookings FOR SELECT
  TO authenticated
  USING (user_id = auth.uid());

DROP POLICY IF EXISTS "Users insert own rental bookings" ON public.rental_bookings;
CREATE POLICY "Users insert own rental bookings"
  ON public.rental_bookings FOR INSERT
  TO authenticated
  WITH CHECK (user_id = auth.uid());

-- Showroom owners: read bookings for their showroom
DROP POLICY IF EXISTS "Owners read showroom rental bookings" ON public.rental_bookings;
CREATE POLICY "Owners read showroom rental bookings"
  ON public.rental_bookings FOR SELECT
  TO authenticated
  USING (
    owner_id = auth.uid()
    AND EXISTS (
      SELECT 1 FROM public.profiles p
      WHERE p.id = auth.uid()
        AND p.role IN ('showroom_owner', 'admin')
        AND p.status = 'active'
    )
  );

DROP POLICY IF EXISTS "Owners update showroom rental status" ON public.rental_bookings;
CREATE POLICY "Owners update showroom rental status"
  ON public.rental_bookings FOR UPDATE
  TO authenticated
  USING (owner_id = auth.uid())
  WITH CHECK (owner_id = auth.uid());
