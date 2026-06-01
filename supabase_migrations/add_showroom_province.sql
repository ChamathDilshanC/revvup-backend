-- Showroom province for client location filtering (Explore / Rent).
ALTER TABLE profiles
  ADD COLUMN IF NOT EXISTS showroom_province text;

COMMENT ON COLUMN profiles.showroom_province IS 'Sri Lanka province for showroom (e.g. Western, Central).';
