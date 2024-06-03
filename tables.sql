create table
  public.events (
    id uuid not null default gen_random_uuid (),
    created_at timestamp with time zone not null default now(),
    round_number integer null,
    country text null,
    location text null,
    official_name text null,
    name text null,
    date timestamp without time zone null,
    format text null,
    f1_api_support boolean null,
    circuit uuid null,
    constraint events_pkey primary key (id)
  ) tablespace pg_default;
  