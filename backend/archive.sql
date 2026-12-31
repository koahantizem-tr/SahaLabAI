-- Apply once as database owner. Provision the login separately from the app.
CREATE TABLE IF NOT EXISTS public.match_archive (
  kick timestamptz NOT NULL,
  home text NOT NULL,
  away text NOT NULL,
  league text NOT NULL,
  forecast jsonb,
  live_score text,
  first_seen timestamptz DEFAULT now(),
  updated timestamptz DEFAULT now(),
  PRIMARY KEY (kick, home, away)
);
GRANT USAGE ON SCHEMA public TO saha_app;
GRANT SELECT, INSERT, UPDATE ON public.match_archive TO saha_app;
DO $$ BEGIN
CREATE TABLE IF NOT EXISTS public.radar_events (
device text NOT NULL, event_id text NOT NULL, match_key text NOT NULL,
phase text NOT NULL CHECK(phase in ('pre','live','final')), source text NOT NULL,
snapshot jsonb NOT NULL, received timestamptz NOT NULL DEFAULT now(),
PRIMARY KEY(device,event_id));
CREATE INDEX IF NOT EXISTS radar_lookup ON public.radar_events(device,match_key,received);
GRANT INSERT,SELECT ON public.radar_events TO saha_app;
END $$;

CREATE TABLE IF NOT EXISTS public.analysis_leases (job text PRIMARY KEY, holder text NOT NULL, until_at timestamptz NOT NULL);
GRANT SELECT,INSERT,UPDATE,DELETE ON public.analysis_leases TO saha_app;
CREATE TABLE IF NOT EXISTS public.forecast_scores (match_key text NOT NULL, prediction_id text NOT NULL, phase text NOT NULL, source text NOT NULL, issued_ms bigint NOT NULL, metric text NOT NULL, prediction text NOT NULL, actual text, hit boolean, counted boolean NOT NULL, ft text NOT NULL, ht text, updated timestamptz DEFAULT now(), PRIMARY KEY(match_key,prediction_id,metric));
GRANT SELECT,INSERT,UPDATE ON public.forecast_scores TO saha_app;
