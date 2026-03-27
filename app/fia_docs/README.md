# FIA Documents Integration Guide <!-- omit from toc -->

This guide explains how the FIA documents functionality has been integrated into the pu-es project.

- [Overview](#overview)
- [Architecture](#architecture)
- [Database Schema](#database-schema)
- [Data Flow](#data-flow)
- [CLI Commands](#cli-commands)
  - [`fia-scrape`](#fia-scrape)
  - [`fia-download`](#fia-download)
  - [`fia-ingest`](#fia-ingest)
  - [`fia-poll`](#fia-poll)
- [Usage Examples](#usage-examples)
  - [Complete Workflow](#complete-workflow)
  - [Batch Processing](#batch-processing)
- [File Structure](#file-structure)
  - [JSON Metadata Cache Files](#json-metadata-cache-files)
  - [Downloaded Files](#downloaded-files)
- [Configuration](#configuration)
  - [Supported Years](#supported-years)
  - [Polling Interval](#polling-interval)
  - [Debug Mode](#debug-mode)


## Overview

The FIA documents scraper has been fully integrated into pu-es, allowing you to:
- Scrape FIA Formula 1 documents from the official website
- Store document metadata in JSON cache files
- Download actual document files
- Ingest document metadata into the database
- Poll for new documents automatically

## Architecture

The integration maintains the original fia-docs code structure under `app/fia_docs/`:

```
app/fia_docs/
├── __init__.py
├── scrapper.py       # Web scraping logic
└── main.py           # Main integration functions
└── utils.py          # Utility functions
```

**Important**: All output directories (`app/assets/fia_docs_json/` and `fia_docs/`) are created relative to the **project root** (pu-es directory), not relative to the current working directory. This ensures consistent file locations regardless of where the CLI commands are run from.

## Database Schema

A new `fia_documents` table has been added to store document metadata:

```sql
CREATE TABLE "fia_documents" (
  "id" TEXT PRIMARY KEY,
  "title" TEXT NOT NULL,
  "url" TEXT,
  "publish_time" TIMESTAMP WITH TIME ZONE,
  "event_name" TEXT,
  "year" INTEGER NOT NULL,
  "file_path" TEXT,
  "downloaded" BOOLEAN DEFAULT FALSE,
  "created_at" TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

## Data Flow

1. **Scraping**: Documents are scraped from FIA website and saved to JSON metadata cache
2. **Downloading**: Document files are downloaded from URLs in JSON metadata cache
3. **Database Ingestion**: Document metadata is ingested from JSON metadata cache to database
4. **Polling**: Continuous monitoring for new documents (optional)

## CLI Commands

New CLI commands have been added under the "FIA Documents" panel:

### `fia-scrape`
Scrape FIA documents for specified years and save to JSON metadata cache.

```bash
# Scrape documents for specific years
python -m app.cli fia-scrape --years "2023 2024"

# Scrape documents for a range of years
python -m app.cli fia-scrape --years-range "2020-2022"
```

### `fia-download`
Download FIA document files from JSON metadata cache.

```bash
# Download documents for specific years
python -m app.cli fia-download --years "2023 2024"

# Download documents for a range of years
python -m app.cli fia-download --years-range "2020-2022"
```

### `fia-ingest`
Ingest FIA document metadata from JSON metadata cache into the database.

```bash
# Ingest documents for specific years
python -m app.cli fia-ingest --years "2023 2024"

# Ingest documents for a range of years
python -m app.cli fia-ingest --years-range "2020-2022"
```

### `fia-poll`
Start continuous polling for new FIA documents for the current year.

```bash
python -m app.cli fia-poll
```

## Usage Examples

### Complete Workflow

1. **Scrape documents for 2024**:
   ```bash
   python -m app.cli fia-scrape --years "2024"
   ```

2. **Download the actual files**:
   ```bash
   python -m app.cli fia-download --years "2024"
   ```

3. **Ingest JSON metadata into database**:
   ```bash
   python -m app.cli fia-ingest --years "2024"
   ```

### Batch Processing

Process multiple years at once:

```bash
# Scrape, download, and ingest for years 2020-2024
python -m app.cli fia-scrape --years-range "2020-2024"
python -m app.cli fia-download --years-range "2020-2024"
python -m app.cli fia-ingest --years-range "2020-2024"
```

## File Structure

### JSON Metadata Cache Files
FIA documents metadata is cached in JSON format in the `app/assets/fia_docs_json/` directory:
```
pu-es/
├── app/
│   └── assets/
│       └── fia_docs_json/
│           ├── 2023.json
│           ├── 2024.json
│           └── 2025.json
│           └── ...
├── docker/
└── ...
```

### Downloaded Files
Actual document files are stored in the `fia_docs/` directory at the project root:
```
pu-es/
├── app/
├── docker/
├── fia_docs/
│   ├── 2023/
│   │   ├── Bahrain Grand Prix/
│   │   ├── Saudi Arabian Grand Prix/
│   │   └── ...
│   ├── 2024/
│   │   ├── Bahrain Grand Prix/
│   │   └── ...
│   └── 2025/
│       └── ...
└── ...
```

## Configuration

### Supported Years
The integration supports years 2019-2025, with URLs configured in `constants.py`:

```python
FIA_DOCS_URLS = [
    {"year": 2025, "link": "https://www.fia.com/..."},
    {"year": 2024, "link": "https://www.fia.com/..."},
    # ... more years
]
```

### Polling Interval
Default polling interval is 300 seconds (5 minutes), configurable in `constants.py`:

```python
POLL_INTERVAL = 300  # seconds
```

### Debug Mode

Enable debug logging for detailed operation information:
```bash
python -m app.cli fia-scrape --years "2024" --log-level DEBUG
```
