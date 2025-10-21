# pu-es <!-- omit from toc -->

Slick Telemetry Database Ingestor written in python.

Table of Contents:

- [What you'll need](#what-youll-need)
- [Python virtual environment](#python-virtual-environment)
  - [Virtual environment sanity check](#virtual-environment-sanity-check)
  - [Dependencies](#dependencies)
  - [Installing git hooks](#installing-git-hooks)
  - [Environment variables (for cli)](#environment-variables-for-cli)
- [CLI](#cli)
- [GUI](#gui)
- [Docker](#docker)
- [Prep for data ingestion](#prep-for-data-ingestion)
- [Supabase utils](#supabase-utils)
- [GraphQL utils](#graphql-utils)
- [Contribution Guidelines](#contribution-guidelines)


## What you'll need

- [VSCode](https://code.visualstudio.com/) / [Pycharm](https://www.jetbrains.com/pycharm/)
- [Python 3](https://www.python.org/) (Please check [`.tool-versions`](./.tool-versions) OR [`.python-version`](./.python-version) for the latest supported python version)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for dependency management
- [Docker](https://www.docker.com/)

## Python virtual environment

### Virtual environment sanity check

- Your IDE should activate the virtual environment for you automatically.
- If it doesn't, you can follow either of these steps:
  - Configure your IDE to use the Python interpreter at `.venv/bin/python` (Linux/macOS) or `.venv\Scripts\python.exe` (Windows)
  -  Set [python interpreter path in VS Code](https://code.visualstudio.com/docs/python/environments#_working-with-python-interpreters) to `.venv/bin/python` <u> ***OR*** </u>
  -  Manually activate the virtual environment:
    - Linux/macOS: `source .venv/bin/activate`
    - Windows: `.venv\Scripts\activate`

### Dependencies

```sh
# Install all dependencies
uv sync --all-groups

# List outdated dependencies
uv pip list --outdated
```

**Note**: Ensure that the python interpreter in your IDE is set to `.venv/bin/python` (Linux/macOS) or `.venv\Scripts\python.exe` (Windows).

### Installing git hooks

```sh
uv run poe git-hooks-setup
```

### Environment variables (for cli)

Copy `.env.example` into `.env`
```sh
# Linux, MacOS, Windows WSL
cp .env.example .env

# Windows Powershell
copy .env.example .env
```

## CLI
This data ingestion tool is a cli built with [Typer](https://github.com/fastapi/typer).

```sh
python -m app.cli # and away we go
```

**Argument examples:**
- sessions 2023 3 --sessions "1 4 5"
- sessions 2023 3 -i "1 4 5"
- sessions 2023 3 --range "1-3"
- sessions 2023 3 --r "1-3"
- weekends 2023 --gps "6 11 13"
- weekends 2023 -i "6 11 13"
- weekends 2023 --range "6-13"
- weekends 2023 --r "6-13"
- seasons --years "2018 2020 2023"
- seasons -i "2018 2020 2023"
- seasons --range "2019-2022"
- seasons --r "2019-2022"
- event-schedule ___(same as seasons)___

## GUI
This app can serve a GUI for the data ingestion tool built with [NiceGUI](https://github.com/zauberzeug/nicegui/).

```sh
python -m app.gui.main # http://localhost:54321/
```

## Docker

**Bring up the services**

```sh
# local
docker compose --file docker/compose.dev.yaml --env-file docker/.env.docker up --build --detach

# prod; .env.docker.prod uploaded on bitwarden
docker compose --file docker/compose.prod.yaml --env-file docker/.env.docker.prod up --detach
```

see docs - [`docker/README.md`](docker/README.md)

## Prep for data ingestion

**Create db tables**

```sh
python -m app.cli db-prepare
```

## Supabase utils
If you find yourself in need of starting from scratch or just need a clean base when working with Supabase, you can leverage any of the options below.

1. Dropping tables (db-clean)
    ```sh
    python -m app.cli db-clean
    ```
2. Dropping tables and recreating them (db-prepare)
    ```sh
    python -m app.cli db-prepare
    ```

## GraphQL utils

1. Setting up Hasura
    ```sh
    python -m app.cli setup-hasura
    ```
2. Exporting Hasura metadata
    ```sh
    python -m app.cli export-hasura-metadata
    ```
## Contribution Guidelines

- Follow [conventional commit format](https://www.conventionalcommits.org/en/v1.0.0/) when authoring commit messages.
