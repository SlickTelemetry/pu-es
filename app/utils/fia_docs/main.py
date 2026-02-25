import json
import os
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import sentry_sdk
from loguru import logger as log

from app.models import FiaDocument
from app.utils.constants import FIA_DOCS_JSON_OUTPUT_DIR, FIA_DOCS_POLL_INTERVAL, FIA_DOCS_URLS
from app.utils.utils import download_files_from_json, generate_and_save_json, upsert_into_table

from .scrapper import Scraper


def get_project_root() -> Path:
    """Get the project root directory (pu-es).

    Returns:
    - Path: The project root directory.
    """

    # Navigate up from app/utils/fia_docs to project root
    return Path(__file__).parent.parent.parent.parent


def get_json_output_dir() -> str:
    """Get the absolute path to the JSON output directory at project root.

    Returns:
    - str: The absolute path to the JSON output directory.
    """

    return str(get_project_root() / FIA_DOCS_JSON_OUTPUT_DIR)


def scrape_fia_documents(years: List[int]) -> None:
    """
    Scrape FIA documents for the specified years and save to JSON cache.

    Args:
    - years: List of years to scrape documents for
    """

    selected_years = set(years)

    for entry in FIA_DOCS_URLS:
        year = int(str(entry["year"]))
        if year not in selected_years:
            continue
        link = str(entry["link"])
        log.info(f"Processing documents for year: {year}")

        scraper = Scraper(link, year)
        docs = scraper.fetch_all_documents()
        generate_and_save_json(docs, get_json_output_dir(), year)
        log.info(f"Finished processing for year: {year}")


def download_fia_documents(years: List[int]) -> None:
    """
    Download FIA documents from JSON cache for the specified years.

    Args:
    - years: List of years to download documents for
    """

    download_files_from_json(years)


def ingest_fia_documents_to_db(years: List[int]) -> bool:
    """
    Ingest FIA documents from JSON cache into the database.

    Args:
    - years: List of years to ingest documents for

    Returns:
    - bool: True if all years were successfully ingested, False if any failed.
    """

    success = True  # Start with True, set to False if any year fails
    for year in years:
        json_path = os.path.join(get_json_output_dir(), f"fia_documents_{year}.json")
        if not os.path.exists(json_path):
            log.warning(f"JSON file for year {year} not found: {json_path}")
            success = False
            continue

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        documents_to_insert = []
        seen_ids = set()  # Track IDs to prevent duplicates

        for event_name, docs in data.items():
            for doc_data in docs:
                # Parse publish_time from string to datetime if needed
                publish_time = doc_data.get("publish_time")
                if publish_time and isinstance(publish_time, str):
                    try:
                        from datetime import datetime

                        publish_time = datetime.fromisoformat(publish_time.replace("Z", "+00:00"))
                    except ValueError:
                        publish_time = None

                doc_id = f"{event_name}_{doc_data['document_name']}_{doc_data.get('publish_time', '')}".replace(
                    " ", "_"
                ).replace(":", "_")

                # Skip if we've already seen this ID (duplicate)
                # 2021 Italia Grand Prix - Race Directors Note - Post Sprint Qualifying Procedure is a duplicate
                if doc_id in seen_ids:
                    log.warning(f"Skipping duplicate document ID: {doc_id}")
                    continue

                seen_ids.add(doc_id)

                # Convert JSON data to FiaDocument model
                doc = FiaDocument(
                    id=doc_id,
                    title=doc_data["document_name"],
                    url=doc_data.get("link"),
                    publish_time=publish_time,
                    event_name=event_name,
                    year=doc_data["year"],
                    downloaded=False,  # Will be updated when files are downloaded
                    created_at=None,  # Let database set this with DEFAULT NOW()
                    updated_at=None,  # Let database set this with DEFAULT NOW()
                )
                # Convert to dict and ensure datetime is serialized as string
                doc_dict = doc.dict()
                if doc_dict.get("publish_time") and hasattr(doc_dict["publish_time"], "isoformat"):
                    doc_dict["publish_time"] = doc_dict["publish_time"].isoformat()

                # Remove created_at and updated_at from the dict so database defaults are used
                doc_dict.pop("created_at", None)
                doc_dict.pop("updated_at", None)

                documents_to_insert.append(doc_dict)

        if documents_to_insert:
            try:
                upsert_into_table("fia_documents", documents_to_insert, on_conflict="id")
                log.info(f"Successfully ingested {len(documents_to_insert)} documents for year {year}")
            except Exception as e:
                log.error(f"Error ingesting documents for year {year}: {e}")
                success = False

    return success


def poll_latest_fia_documents(ingest_to_db: bool = True) -> None:
    """
    Poll for the latest FIA documents for the current year.

    Args:
    - ingest_to_db: If True, ingest documents to database when found. If False, only save to JSON cache.
    """

    log.info("FIA polling: Starting document poller...")

    # Ensure the output directory exists
    os.makedirs(get_json_output_dir(), exist_ok=True)

    current_year = datetime.now().year
    # Find the URL for the current year
    base_url: Optional[str] = next(
        (str(item["link"]) for item in FIA_DOCS_URLS if int(str(item["year"])) == current_year),
        None,
    )

    if not base_url:
        log.error(f"FIA polling: No FIA docs URL found for the current year: {current_year}.")
        return

    log.debug(f"Polling documents for current year {current_year} from: {base_url}.")
    scraper = Scraper(base_url=base_url, year=current_year)
    newly_scraped_documents = scraper.fetch_current_event_documents()

    if newly_scraped_documents:
        log.debug(f"Found {len(newly_scraped_documents)} documents for the current event.")
        new_docs_count = generate_and_save_json(newly_scraped_documents, get_json_output_dir(), current_year)

        if new_docs_count > 0:
            log.info(f"FIA polling: Added {new_docs_count} new documents to JSON cache.")
            # Ingest to database only if requested
            if ingest_to_db:
                if ingest_fia_documents_to_db([current_year]):
                    log.info("FIA polling: Documents ingested to database.")
                else:
                    log.error("FIA polling: Failed to ingest documents to database.")
            else:
                log.info("FIA polling: Skipping database ingestion as requested.")
        else:
            log.info("FIA polling: No new documents found.")
    else:
        log.warning("FIA polling: No documents found for the current event.")


def handle_signal(_signal_received, _frame):
    """Handle a signal received by the program.

    Args:
    - _signal_received: The signal received.
    - _frame: The frame of the signal.
    """

    log.info("FIA polling: Polling interrupted.")
    sys.exit(0)


def start_polling(ingest_to_db: bool = True) -> None:
    """
    Start continuous polling for FIA documents.

    Args:
    - ingest_to_db: If True, ingest documents to database when found. If False, only save to JSON cache.
    """

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    try:
        while True:
            poll_latest_fia_documents(ingest_to_db=ingest_to_db)
            log.info(f"FIA polling: Waiting {FIA_DOCS_POLL_INTERVAL} seconds before next poll...")
            import time

            time.sleep(FIA_DOCS_POLL_INTERVAL)
    except Exception as e:
        log.error(f"FIA polling: An error occurred during polling: {e}")
        sentry_sdk.capture_exception(e)
