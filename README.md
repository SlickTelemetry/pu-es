# pu-es <!-- omit from toc -->

Slick Telemetry Database Ingestor written in python.

Table of Contents:

- [What you'll need](#what-youll-need)
- [Python virtual environment](#python-virtual-environment)
  - [Virtual environment sanity check](#virtual-environment-sanity-check)
  - [Installing dependencies](#installing-dependencies)
  - [Installing git hooks](#installing-git-hooks)
  - [Installing Poetry plugins](#installing-poetry-plugins)
  - [Exporting requirements.txt](#exporting-requirementstxt)
  - [Environment variables (for cli)](#environment-variables-for-cli)
- [Docker](#docker)
  - [Services](#services)
- [Prep for data ingestion](#prep-for-data-ingestion)
- [CLI](#cli)
- [GUI](#gui)
- [Supabase clean slate](#supabase-clean-slate)
- [Contribution Guidelines](#contribution-guidelines)


## What you'll need

- [VSCode](https://code.visualstudio.com/) / [Pycharm](https://www.jetbrains.com/pycharm/)
- [Python 3](https://www.python.org/) (Please check [`.tool-versions`](./.tool-versions) OR [`.python-version`](./.python-version) for the latest supported python version)
- [Poetry](https://python-poetry.org/docs/#installing-with-the-official-installer) for dependency management
- [Docker](https://www.docker.com/)

## Python virtual environment

### Virtual environment sanity check

- Your IDE should activate the virtual environment for you automatically.
- If it doesn't, you can follow either of these steps:
  - Check the path of poetry env - `poetry env info`.
  -  Set poetry [python interpreter path in VS Code](https://code.visualstudio.com/docs/python/environments#_working-with-python-interpreters) <u> ***OR*** </u>
  -  Run `poetry shell` (see *Installing Poetry plugins* section below ) <u> ***OR*** </u>
  -  Execute the `/Scripts/Activate` script from the virtual environment located [here](https://python-poetry.org/docs/configuration/#cache-directory).

### Installing dependencies

```sh
# poetry sync --no-root --with dev,lint,test # no test dependencies yet
poetry sync --no-root --with dev,lint
```

**Note**: Ensure that the python interpreter in your IDE is set to the newly created virtual environment by poetry. If you have not modified poetry configuration, you can find the virtual environment location as stated [here](https://python-poetry.org/docs/configuration/#cache-directory).

### Installing git hooks

```sh
poetry run poe git-hooks-setup
```

### Installing Poetry plugins

```sh
poetry self add poetry-plugin-export
poetry self add poetry-plugin-shell
```

### Exporting requirements.txt

```sh
poetry export -f requirements.txt --without-hashes -o requirements.txt
```

### Environment variables (for cli)

Copy `.env.example` into `.env`
```sh
# Linux, MacOS, Windows WSL
cp .env.example .env

# Windows Powershell
copy .env.example .env
```

## Docker

Bring up the services
```sh
docker compose --file docker/compose.dev.yaml --env-file .env.docker up --build --detach
```

### Services

[`docker/README.md`](docker/README.md)

## Prep for data ingestion

**Create db tables**

```sh
python cli.py working-state
```

## CLI
This data ingestion tool is a cli built with [Typer](https://github.com/fastapi/typer).

```sh
python cli.py # and away we go
```

## GUI
This app can serve a GUI for the data ingestion tool.

```sh
reflex run # http://localhost:54321/
```

## Supabase clean slate
If you find yourself in need of starting from scratch or just need a clean slate when working with Supabase, you can leverage any of the options below.

1. Dropping tables (clean slate)
    ```sh
    python cli.py clean-slate
    ```
2. Dropping tables and recreating them (working state)
    ```sh
    python cli.py working-state
    ```


## Contribution Guidelines

- Follow [conventional commit format](https://www.conventionalcommits.org/en/v1.0.0/) when authoring commit messages.
