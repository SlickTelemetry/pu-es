# PU-ES Docker Setup <!-- omit from toc -->

This is a Docker Compose setup for self-hosting Slick Telemetry's PU-ES infrastucture.

Check the [compose.dev.yaml](/docker/compose.dev.yaml) and [compose.prod.yaml](docker/compose.prod.yaml) for the configuration.

Table of contents
- [Common commands](#common-commands)
- [Scripts](#scripts)
  - [`docker/utils/`](#dockerutils)
  - [`docker/tests/`](#dockertests)
- [Services](#services)
  - [GUI](#gui)
  - [Database](#database)
    - [Dashboard](#dashboard)
  - [Graphql Engine](#graphql-engine)

## Common commands

Bring up **dev** (from project root):
```sh
docker compose --file docker/compose.dev.yaml --env-file docker/.env.docker up --build --detach
```

Bring up **prod** (from project root):
```sh
docker compose --file docker/compose.prod.yaml --env-file docker/.env.docker.prod up --detach
```

## Scripts

All scripts in `docker/utils/` and `docker/tests/` auto-detect **dev vs prod** env the same way:

- **Dev**: `docker/compose.dev.yaml` exists
  - **Env file**: `docker/.env.docker`
  - **Compose file**: `docker/compose.dev.yaml`
- **Prod**: otherwise
  - **Env file**: `docker/.env.docker.prod`
  - **Compose file**: `docker/compose.prod.yaml` (only used by scripts that need `docker compose`)

This detection is done **relative to the script location**, so you can run them from any working directory.

### `docker/utils/`

- **`generate-keys.sh`**: generates base secrets and writes them to the detected env file when `--update-env` is used
- **`add-new-auth-keys.sh`**: generates asymmetric keypair + opaque keys and updates the detected env file when `--update-env` is used
- **`rotate-new-api-keys.sh`**: rotates only opaque keys and updates the detected env file when `--update-env` is used
- **`reset.sh`**: already detects dev vs prod for volume locations (and does not use env files)

### `docker/tests/`

- **`test-self-hosted.sh`**: smoke test for self-hosted Supabase - verifies core functionality end-to-end
- **`test-container-logs.sh`**: verify all self-hosted Supabase services started correctly by checking log output
- **`test-auth-keys.sh`**: test API key types and asymmetric auth against a running self-hosted instance

## Services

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

### Graphql Engine

[Hasura](https://hasura.io/)

docs: https://hasura.io/docs/2.0/deployment/deployment-guides/docker/

http://localhost:54323

- Admin secret: `myadminsecretkey`
- Add the supabase db from the data tab with this psql connection string - `postgres://postgres:your-super-secret-and-long-postgres-password@db:5432/postgres`
