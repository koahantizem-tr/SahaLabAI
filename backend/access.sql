CREATE TABLE IF NOT EXISTS public.mobile_passes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 digest text NOT NULL UNIQUE,
 plan text NOT NULL CHECK(plan IN ('trial','week','fortnight','month','unlimited','owner')),
 bound text, activated timestamptz, expires timestamptz,
 created timestamptz NOT NULL DEFAULT now(), disabled boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS mobile_passes_bound ON public.mobile_passes(bound);
GRANT SELECT,INSERT,UPDATE ON public.mobile_passes TO saha_app;
CREATE UNIQUE INDEX IF NOT EXISTS mobile_single_owner ON public.mobile_passes(plan) WHERE plan='owner';
