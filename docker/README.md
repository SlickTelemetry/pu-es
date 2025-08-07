# PU-ES Docker Setup <!-- omit from toc -->

This is a Docker Compose setup for self-hosting Slick Telemetry's PU-ES infrastucture.

Check the [compose.dev.yaml](/docker/compose.dev.yaml) for the configuration.

## Services <!-- omit from toc -->

bring up (from project root):
```sh
docker compose --file docker/compose.dev.yaml --env-file docker/.env.docker up --build --detach
```

- [GUI](#gui)
- [Database](#database)
  - [Dashboard](#dashboard)
  - [Analytics](#analytics)
- [Graphql Engine](#graphql-engine)


### GUI

[NiceGUI](https://nicegui.io/)

docs: https://nicegui.io/documentation/section_configuration_deployment

http://localhost:54321/


### Database

[Supabase](https://supabase.com/)

docs: https://supabase.com/docs/guides/hosting/docker


#### Dashboard

http://localhost:8000/

- Username: `supabase`
- Password: `this_password_is_insecure_and_should_be_updated`


#### Analytics

http://localhost:4000

docs: https://supabase.com/docs/reference/self-hosting-analytics/introduction


### Graphql Engine

[Hasura](https://hasura.io/)

docs: https://hasura.io/docs/2.0/deployment/deployment-guides/docker/

http://localhost:54323

- Admin secret: `myadminsecretkey`
- Add the supabase db from the data tab with this psql connection string - `postgres://postgres:your-super-secret-and-long-postgres-password@db:5432/postgres`
