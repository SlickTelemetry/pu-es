# pu-es <!-- omit from toc -->

Slick Telemetry Database Ingestor written in python.

Table of Contents:

- [What you'll need](#what-youll-need)
- [Python virtual environment](#python-virtual-environment)
  - [Virtual environment sanity check](#virtual-environment-sanity-check)
  - [Installing dependencies](#installing-dependencies)
  - [Installing git hooks](#installing-git-hooks)
  - [Poe the Poet (info)](#poe-the-poet-info)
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
  -  Run `poetry shell` <u> ***OR*** </u>
  -  Execute the `/Scripts/Activate` script from the virtual environment located [here](https://python-poetry.org/docs/configuration/#cache-directory).

### Installing dependencies

```sh
# poetry install --sync --no-root --with dev,lint,test # no test dependencies yet
poetry install --sync --no-root --with dev,lint
```

**Note**: Ensure that the python interpreter in your IDE is set to the newly created virtual environment by poetry. If you have not modified poetry configuration, you can find the virtual environment location as stated [here](https://python-poetry.org/docs/configuration/#cache-directory).

### Installing git hooks

```sh
poetry run poe git-hooks-setup
```

### Poe the Poet (info)

https://github.com/nat-n/poethepoet

1. Check available tasks:
   ```sh
   poetry run poe
   ```
2. Execute a task:
   ```sh
   poetry run poe <task-name>
   ```
    For example, running the project formatters:
    ```sh
    poetry run poe formatters
    ```

## Docker

- cd into `/docker`
- Copy .env.example into .env
  ```sh
  cp .env.example .env
  ```
  ```pwsh
  copy .env.example .env # pwsh
  ```
- Bring up the services
  ```sh
  docker compose --file compose.dev.yaml up --build --detach
  ```

## Services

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

## Prep for data ingestion

**Create db tables**
- Open Supabase Dashboard and navigate to the [SQL Editor](http://localhost:8000/project/default/sql/1)
  - Copy and paste the content of [`scripts/PU ES.sql`](scripts/PU%20ES.sql) into the editor and run the command.

**Data Cache**
- In the root directory create a `cache` folder for fastf1 to cache data.
- Alternatively comment out `fastf1.Cache.enable_cache("cache")` from `app.py` and use the default cache location.

## CLI
This data ingestion tool is a cli built with [Typer](https://github.com/fastapi/typer).

```sh
python cli.py # and away we go
```

## GUI
This app can serve a GUI to execute the ingesting scripts.

```sh
python main.py
```

## Supabase clean slate
If you find yourself in need of starting from scratch or just need a clean slate when working with Docker, you can leverage any of the options below.

1. Dropping tables and enums (soft reset)
   1. Open [SQL editor]((http://localhost:8000/project/default/sql/1)) from Supabase Studio.
   2. Run the [clean slate.sql](/scripts/clean%20slate.sql) script.
   3. Then run the [PU ES.sql](/scripts/PU%20ES.sql) script.
2. Deleting docker data volume
    ```sh
    rm -rf docker/volumes/db/data # sh
    ```
    ```pwsh
    Remove-Item -Recurse -Force .\docker\volumes\db\data # pwsh
    rmdir /s /q docker\volumes\db\data # cmd
    ```

## Contribution Guidelines

- <u> ***NEVER MERGE YOUR OWN CODE; ALWAYS RAISE A PR AGAINST `main`!*** </u>
- Follow [conventional commit format](https://www.conventionalcommits.org/en/v1.0.0/) when authoring commit messages.
- **Always pull latest changes**
  - There are several developers working on this project. Always pull/pull-rebase the latest, as necessary, from the branch you intend to commit your changes to.
  - If there are local staged/unstaged changes, please stash or discard them as appropriate and then use `git pull --rebase`.
  - If you don't want to use git CLI, to simplify these operations and have a visual representation of the git tree, we suggest to use a git GUI -
    - [Github Desktop](https://desktop.github.com/) (free)
    - [GitKraken](https://www.gitkraken.com/) (paid)
    - [Fork](https://git-fork.com/) (paid)
    - [GitLens](https://marketplace.visualstudio.com/items?itemName=eamodio.gitlens) (freemium)
    - [Git Graph](https://marketplace.visualstudio.com/items?itemName=mhutchie.git-graph) (free)
- **Branches**:
  - `main` is the production mainline (***default branch***).
- **PR merge strategy on Github**
  - Code should flow in the following direction through branches:
    ```
    feature/bug fix -> main
    ```
  - We'll be keeping a linear commit history by using the `Rebase and merge` merge strategy.
    - Use `Rebase and merge` as ***default*** to ensure all commits from the branch to be merged are brought in individually to the target branch.
  - [More information on git rebase](https://www.atlassian.com/git/tutorials/rewriting-history/git-rebase).
  - [More information on PR merge strategies](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/about-merge-methods-on-github).
- **Jira issue linking**
  - Commits and PRs ***must*** be linked to a Jira issue.
  - To do so, include the Jira issue key in the PR title and/or the commit message after the conventional commit type.
  - [More information on Jira smart commits](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/).