CREATE TABLE IF NOT EXISTS public.football_prices (
 division text NOT NULL, day date NOT NULL, home text NOT NULL, away text NOT NULL,
 early numeric[] NOT NULL, closing numeric[], hg smallint, ag smallint,
 observed timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (division,day,home,away),
 CHECK(array_length(early,1)=3 AND (closing IS NULL OR array_length(closing,1)=3)),
 CHECK((hg IS NULL)=(ag IS NULL))
);
GRANT SELECT,INSERT,UPDATE ON public.football_prices TO saha_app;
ALTER TABLE public.football_prices ADD COLUMN IF NOT EXISTS hh smallint,
 ADD COLUMN IF NOT EXISTS ah smallint;
