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
