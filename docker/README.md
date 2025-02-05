# PU-ES Docker Setup

This is a Docker Compose setup for self-hosting Slick Telemetry's PU-ES infrastucture.

Components:
- [Frontend GUI](https://reflex.dev/)
- [Supabase](https://supabase.com/docs/guides/hosting/docker)
- [Hasura](https://hasura.io/docs/2.0/deployment/deployment-guides/docker/)
- [Apache Superset](https://superset.apache.org/docs/installation/docker-compose)

## Services

Check the [componse.dev.yaml](/docker/compose.dev.yaml) for the configuration.

- Frontend GUI - [https://localhost:54321](https://localhost:54321)
- Supabase Dashboard - [http://localhost:8000](http://localhost:8000)
  - Username: `supabase`
  - Password: `this_password_is_insecure_and_should_be_updated`
- Hasura Console - [http://localhost:8080/console](http://localhost:8080/console)
  - Admin secret: `myadminsecretkey`
  - Add the supabase db from the data tab with this psql connection string - `postgres://postgres:your-super-secret-and-long-postgres-password@db:5432/postgres`
- Apache Dataset - [http://localhost:8088](http://localhost:8088)
  - Username: `admin`
  - Password - `admin`
  - Add the supabase db with this psql connection string - `postgres+psycopg2://postgres:your-super-secret-and-long-postgres-password@db:5432/postgres`
