import concurrent.futures
import json
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urljoin

import requests
from bs4 import BeautifulSoup
from loguru import logger as log

from app.models import FiaDocument
from app.utils.constants import (
    FIA_DOCS_JSON_OUTPUT_DIR,
    FIA_DOCS_OUTPUT_DIR,
    FIA_DOCS_USER_AGENTS,
)
from app.utils.utils import remove_accents


def get_project_root() -> Path:
    """Get the project root directory (pu-es).

    Returns:
    - Path: The project root directory.
    """

    # Navigate to project root
    return Path(__file__).parent.parent.parent


def get_docs_output_dir() -> str:
    """Get the absolute path to the docs output directory at project root.

    Returns:
    - str: The absolute path to the docs output directory.
    """

    return str(get_project_root() / FIA_DOCS_OUTPUT_DIR)


def get_json_output_dir() -> str:
    """Get the absolute path to the JSON output directory at project root.

    Returns:
    - str: The absolute path to the JSON output directory.
    """

    return str(get_project_root() / FIA_DOCS_JSON_OUTPUT_DIR)


def sanitize_filename(name: str) -> str:
    """Sanitize a filename by replacing invalid characters with underscores.

    Args:
    - name: The name of the file to sanitize.

    Returns:
    - str: The sanitized filename.
    """

    return re.sub(r"[\/\\\:\*\?\"\<\>\|]", "_", name)


def get_random_user_agent() -> str:
    """Get a random user agent from the FIA docs user agents.

    Returns:
    - str: A random user agent from the FIA docs user agents.
    """

    return random.choice(FIA_DOCS_USER_AGENTS)


def normalize_event_name(event_name: str) -> str:
    """
    Normalize an event name by decoding URL-encoded characters, removing accents, and converting to lowercase.

    Args:
    - event_name: The event name to normalize.

    Returns:
    - str: The normalized event name.
    """

    decoded_name = unquote(event_name)  # Decode URL-encoded characters
    no_accents_name = remove_accents(decoded_name)  # Remove accents
    title_case_name = no_accents_name.title()  # Convert to title case
    return title_case_name  # Return normalized name


def download_file(url, file_path, max_retries=3, backoff=5):
    """Download a file from a URL to a file path.

    Args:
    - url: The URL of the file to download.
    - file_path: The path to save the downloaded file.
    - max_retries: The maximum number of retries to attempt.
    - backoff: The backoff time between retries.
    """

    if os.path.exists(file_path):
        log.debug(f"File already exists, skipping: {file_path}")
        return

    for attempt in range(1, max_retries + 1):
        try:
            log.debug(f"Downloading: {url} -> {file_path} (Attempt {attempt}/{max_retries})")
            resp = requests.get(url, stream=True, timeout=30)
            resp.raise_for_status()
            with open(file_path, "wb") as out_file:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        out_file.write(chunk)
            log.debug(f"Download successful: {file_path}")
            return
        except requests.exceptions.RequestException as e:
            log.error(f"Failed to download {url} on attempt {attempt}: {e}")
            if attempt < max_retries:
                log.info(f"Retrying in {backoff} seconds...")
                time.sleep(backoff)
            else:
                log.error(f"Max retries reached. Skipping: {url}")


def download_files_from_json(years):
    """Download files from a JSON file.

    Args:
    - years: The years to download files for.
    """

    download_tasks = []

    for year in years:
        json_path = os.path.join(get_json_output_dir(), f"{year}.json")
        if not os.path.exists(json_path):
            log.warning(f"JSON file for year {year} not found: {json_path}")
            continue

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for event_name, docs in data.items():
            event_folder = os.path.join(get_docs_output_dir(), str(year), sanitize_filename(event_name))
            os.makedirs(event_folder, exist_ok=True)

            for doc in docs:
                url = doc.get("link")
                doc_name = doc.get("document_name", "document")
                if not url:
                    continue

                ext = os.path.splitext(url)[1] or ".pdf"
                publish_time = doc.get("publish_time")
                if publish_time:
                    try:
                        dt = datetime.fromisoformat(publish_time)
                        time_str = dt.strftime("%Y%m%d_%H%M")
                        filename = f"{sanitize_filename(doc_name)}_{time_str}{ext}"
                    except Exception:
                        filename = f"{sanitize_filename(doc_name)}_{random.randint(1000, 9999)}{ext}"
                else:
                    filename = f"{sanitize_filename(doc_name)}_{random.randint(1000, 9999)}{ext}"
                file_path = os.path.join(event_folder, filename)

                if os.path.exists(file_path):
                    log.debug(f"File already exists, skipping: {file_path}")
                    continue

                download_tasks.append((url, file_path))

    if not download_tasks:
        log.info("No files to download")
        return

    log.info(f"Found {len(download_tasks)} files to download")

    batch_size = 5
    with concurrent.futures.ThreadPoolExecutor(max_workers=batch_size) as executor:
        futures = []
        for i, (url, file_path) in enumerate(download_tasks, 1):
            futures.append(executor.submit(download_file, url, file_path))
            if i % batch_size == 0:
                # Wait for the current batch to finish
                concurrent.futures.wait(futures[-batch_size:])
                time.sleep(0.5)

        # Wait for any remaining downloads to finish
        concurrent.futures.wait(futures)

    log.info("Download complete")


def generate_and_save_json(documents: List[FiaDocument], output_dir: str, year: int) -> int:
    """Generate and save a JSON file with the documents.

    Args:
    - documents: The documents to save.
    - output_dir: The directory to save the JSON file.
    - year: The year to save the JSON file for.

    Returns:
    - The number of documents added to the JSON file.
    """

    # Ensure the output directory exists
    os.makedirs(output_dir, exist_ok=True)

    output_file = os.path.join(output_dir, f"{year}.json")

    # Load existing data if file exists
    all_yearly_documents_data: Dict[str, List[Dict[str, Any]]] = {}
    if os.path.exists(output_file):
        with open(output_file, "r", encoding="utf-8") as f:
            try:
                all_yearly_documents_data = json.load(f)
                log.debug(f"Loaded existing yearly document data from {output_file}")
            except json.JSONDecodeError:
                log.warning(f"Could not decode JSON from {output_file}. Starting with empty data for this year.")
                all_yearly_documents_data = {}

    # Process new documents
    documents_to_add = []
    for doc in documents:
        event: str = doc.event_name or "unknown"
        doc_entry: Dict[str, Any] = {
            "document_name": doc.title,
            "publish_time": doc.publish_time.isoformat() if doc.publish_time else None,
            "link": doc.url,
            "year": doc.year,
        }

        # Get existing documents for this event
        existing_event_documents = all_yearly_documents_data.get(event, [])

        # Create a set of unique identifiers for existing documents
        # For 'normal' docs, use URL. For 'recalled' docs (link is None), use title + publish_time.
        existing_identifiers = set()
        for doc_entry_existing in existing_event_documents:
            if doc_entry_existing.get("link"):
                existing_identifiers.add(doc_entry_existing["link"])
            else:
                # For recalled documents, use a combination of name and publish_time as a unique identifier
                id_key = (
                    doc_entry_existing.get("document_name"),
                    doc_entry_existing.get("publish_time"),
                )
                existing_identifiers.add(id_key)

        # Check for uniqueness based on the determined identifier
        is_duplicate = False
        if doc.url:
            if doc.url in existing_identifiers:
                is_duplicate = True
        else:
            # For recalled documents, check by title and publish_time
            if (
                doc.title,
                doc.publish_time.isoformat() if doc.publish_time else None,
            ) in existing_identifiers:
                is_duplicate = True

        if not is_duplicate:
            documents_to_add.append((event, doc_entry))
            # Add the new document's identifier to the set to avoid future duplicates in this run
            if doc.url:
                existing_identifiers.add(doc.url)
            else:
                existing_identifiers.add(
                    (
                        doc.title,
                        doc.publish_time.isoformat() if doc.publish_time else None,
                    )
                )

    # Add new documents to existing data
    if documents_to_add:
        for event, doc_entry in documents_to_add:
            if event not in all_yearly_documents_data:
                all_yearly_documents_data[event] = []

            # Always prepend new documents to the top of the event's list
            # This ensures newest documents appear first, regardless of their actual publish_time
            all_yearly_documents_data[event].insert(0, doc_entry)

        # Reorder events so that events with new documents appear first
        # Create a new ordered dictionary with updated events first
        reordered_data = {}

        # First, add all events that have new documents (these should appear first)
        for event, doc_entry in documents_to_add:
            if event not in reordered_data:
                # Check if documents have "Doc # -" pattern
                def extract_doc_number(doc_name: str) -> Optional[int]:
                    """Extract number from 'Doc # -' pattern, return None if not found."""
                    if not doc_name:
                        return None
                    match = re.search(r"Doc\s+(\d+)\s*-", doc_name)
                    return int(match.group(1)) if match else None

                # Check if any document in this event has the pattern
                has_doc_pattern = any(
                    extract_doc_number(d.get("document_name", "")) is not None for d in all_yearly_documents_data[event]
                )

                if has_doc_pattern:
                    # Sort by doc number (descending: ... 3, 2, 1)
                    all_yearly_documents_data[event].sort(
                        key=lambda d: extract_doc_number(d.get("document_name", "")) or float("inf"), reverse=True
                    )
                else:
                    # Sort documents within this event by publish_time (newest first)
                    all_yearly_documents_data[event].sort(
                        key=lambda d: datetime.fromisoformat(d["publish_time"]) if d["publish_time"] else datetime.min,
                        reverse=True,
                    )
                reordered_data[event] = all_yearly_documents_data[event]

        # Then add all other existing events
        for event, docs in all_yearly_documents_data.items():
            if event not in reordered_data:
                reordered_data[event] = docs

        # Write the updated data back to the file
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(reordered_data, f, indent=2, ensure_ascii=False)
        log.debug(f"Added {len(documents_to_add)} new documents to {output_file}")
        return len(documents_to_add)
    else:
        log.debug(f"No new documents found to add to {output_file}")
        return 0


def parse_document_rows(doc_rows: List, event_name: str) -> List[FiaDocument]:
    """Parse document rows and return a list of FiaDocument objects.

    Args:
    - doc_rows: The document rows to parse.
    - event_name: The name of the event.

    Returns:
    - The list of FiaDocument objects.
    """

    documents: List[FiaDocument] = []

    for doc_row in doc_rows:
        try:
            link_el = doc_row.find("a")
            if not link_el:
                continue
            title_el = link_el.select_one(".title")
            date_el = link_el.select_one(".published .date-display-single")
            if not title_el or not date_el:
                continue
            doc_title: str = title_el.text.strip()
            relative_url = link_el.get("href")
            url: Optional[str] = urljoin("https://www.fia.com", str(relative_url)) if relative_url else None
            date_str: str = date_el.text.strip()
            timezone_el = doc_row.select_one(".published")
            timezone_str: str = timezone_el.text.strip().split()[-1] if timezone_el else "CET"
        except Exception:
            try:
                title_el = doc_row.select_one(".title")
                date_el = doc_row.select_one(".published .date-display-single")
                if not title_el or not date_el:
                    continue
                doc_title = title_el.text.strip()
                url = None
                date_str = date_el.text.strip()
                timezone_str = "CET"  # Default to CET if timezone is missing
            except Exception:
                continue

        try:
            publish_time: Optional[datetime] = datetime.strptime(date_str, "%d.%m.%y %H:%M")
            # Handle timezone
            if timezone_str == "CET" and publish_time:
                publish_time = publish_time.replace(tzinfo=timezone(timedelta(hours=1)))
        except Exception:
            publish_time = None

        # Generate a unique ID for the document
        doc_id = f"{event_name}_{doc_title}_{publish_time}".replace(" ", "_").replace(":", "_")

        documents.append(
            FiaDocument(
                id=doc_id,
                title=doc_title,
                url=url,
                publish_time=publish_time,
                event_name=event_name,
                year=publish_time.year if publish_time else datetime.now().year,
            )
        )
        log.debug(f"Found document: {doc_title} ({publish_time})")

    return documents


def merge_documents(scraped_documents: List[FiaDocument], local_documents: List[FiaDocument]) -> List[FiaDocument]:
    """Merge scraped and local documents, avoiding duplicates.

    Args:
    - scraped_documents: The scraped documents to merge.
    - local_documents: The local documents to merge.

    Returns:
    - The merged list of FiaDocument objects.
    """

    merged_documents: Dict[str, FiaDocument] = {}

    # Add scraped documents to the merged dictionary
    for doc in scraped_documents:
        key = f"{doc.title}_{doc.publish_time}"  # Use title and publish_time as a unique key
        merged_documents[key] = doc

    # Add local documents, overwriting if the same key exists
    for doc in local_documents:
        key = f"{doc.title}_{doc.publish_time}"
        merged_documents[key] = doc

    return list(merged_documents.values())


def parse_local_html(local_html_path: str, event_name: str) -> List[FiaDocument]:
    """Parse documents from a local HTML file.

    Args:
    - local_html_path: The path to the local HTML file.
    - event_name: The name of the event.

    Returns:
    - The list of FiaDocument objects.
    """

    log.info(f"Parsing local HTML file: {local_html_path}")
    documents: List[FiaDocument] = []

    try:
        with open(local_html_path, "r", encoding="utf-8") as f:
            local_html = f.read()
        soup = BeautifulSoup(local_html, "html.parser")
        doc_rows = soup.select(".document-row")
        documents.extend(parse_document_rows(list(doc_rows), event_name))

    except Exception as e:
        log.error(f"Error parsing local HTML file: {e}")

    return documents
