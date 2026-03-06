import os
import time
from datetime import datetime
from typing import Dict, List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from loguru import logger as log

from app.models import FiaDocument
from app.utils.utils import (
    get_random_user_agent,
    merge_documents,
    normalize_event_name,
    parse_document_rows,
    parse_local_html,
)


class Scraper:
    """A class to scrape FIA documents."""

    def __init__(self, base_url: str, year: int):
        """Initialize the Scraper.

        Args:
        - base_url: The base URL to scrape documents from.
        - year: The year to scrape documents for.
        """

        self.base_url: str = base_url
        self.year: int = year

    def _apply_year_specific_event_name_mappings(self, event_name: str) -> str:
        """Apply year-specific FIA document name → fastf1 name renames.
        https://slicktelemetry.youtrack.cloud/issue/PUES-126
        """

        year_specific_mappings = {
            2020: {
                "Formula 1 70Th Anniversary Grand Prix": "70th Anniversary Grand Prix",
            },
            2021: {
                "Mexican Grand Prix": "Mexico City Grand Prix",
                "Brazilian Grand Prix": "Sao Paulo Grand Prix",
                "Saudi Arabia Grand Prix": "Saudi Arabian Grand Prix",
            },
            2022: {
                "Mexican Grand Prix": "Mexico City Grand Prix",
            },
            2026: {
                "Grand Prix Of Australia": "Australian Grand Prix",
            },
        }
        if self.year in year_specific_mappings:
            year_mappings = year_specific_mappings[self.year]
            if event_name in year_mappings:
                return year_mappings[event_name]
        return event_name

    def fetch_event_links(self) -> List[str]:
        """Fetch event links from the base URL.

        Returns:
        - List[str]: A list of event links.
        """

        log.info(f"Fetching event links from: {self.base_url}")

        headers: Dict[str, str] = {"User-Agent": get_random_user_agent()}
        response: requests.Response = requests.get(self.base_url, headers=headers)
        if response.status_code != 200:
            log.error(f"Failed to fetch event links: {response.status_code}")
            return []

        soup: BeautifulSoup = BeautifulSoup(response.text, "html.parser")
        event_links: List[str] = []

        try:
            select_wrappers = soup.select(".select-field-wrapper select")
            for select_wrapper in select_wrappers:
                first_option_el = select_wrapper.find("option")
                if not first_option_el:
                    continue
                first_option: str = first_option_el.text.strip()
                if first_option == "Event":
                    options = select_wrapper.find_all("option")
                    for option in options:
                        value = option.get("value")
                        if value and value != "0":
                            event_links.append(urljoin("https://www.fia.com", str(value)))
                    break
        except Exception as e:
            log.error(f"Error fetching event links: {e}")

        log.debug(f"Found {len(event_links)} event links: {event_links}")
        return event_links

    def fetch_documents_for_event(self, event_url: str) -> List[FiaDocument]:
        """Fetch documents for an event.

        Args:
        - event_url: The URL of the event to fetch documents for.

        Returns:
        - List[FiaDocument]: A list of documents.
        """

        log.info(f"Fetching documents for event: {event_url}")

        headers: Dict[str, str] = {"User-Agent": get_random_user_agent()}
        response: requests.Response = requests.get(event_url, headers=headers)
        if response.status_code != 200:
            log.error(f"Failed to fetch documents for event: {response.status_code}")
            return []

        soup: BeautifulSoup = BeautifulSoup(response.text, "html.parser")
        documents: List[FiaDocument] = []
        raw_event_name: str = event_url.split("/")[-1].replace("%20", " ").replace("-", " ")
        event_name: str = normalize_event_name(raw_event_name)
        event_name = self._apply_year_specific_event_name_mappings(event_name)

        try:
            doc_rows = soup.select(".document-row")
            scraped_documents = parse_document_rows(list(doc_rows), event_name)

            # Check if this is the 2021 French GP and parse the local file
            if event_name.lower() == "french grand prix" and self.year == 2021:
                log.debug("Merging additional data from local file for 2021 French GP")
                local_html_path = os.path.join(os.path.dirname(__file__), "fixes", "french_gp_2021.html")
                local_documents = parse_local_html(local_html_path, event_name)

                # Merge scraped and local documents
                merged_documents = merge_documents(scraped_documents, local_documents)
                documents.extend(merged_documents)
            else:
                documents.extend(scraped_documents)

        except Exception as e:
            log.error(f"Error fetching documents for event: {e}")

        log.info(f"Fetched {len(documents)} documents for event: {event_name}")
        return documents

    def fetch_all_documents(self) -> List[FiaDocument]:
        """Fetch all documents for the year.

        Returns:
        - List[FiaDocument]: A list of documents.
        """

        event_links: List[str] = self.fetch_event_links()
        all_documents: List[FiaDocument] = []

        for event_url in event_links:
            time.sleep(2)
            log.info(f"Processing event: {event_url}")
            documents: List[FiaDocument] = self.fetch_documents_for_event(event_url)
            all_documents.extend(documents)

        all_documents = [d for d in all_documents if d.publish_time]
        all_documents.sort(key=lambda d: d.publish_time or datetime.min, reverse=True)
        log.info(f"Total documents fetched: {len(all_documents)}")
        return all_documents

    def fetch_current_event_documents(self) -> List[FiaDocument]:
        log.debug(f"Fetching documents for the top expanded event from: {self.base_url}")

        headers: Dict[str, str] = {"User-Agent": get_random_user_agent()}
        response: requests.Response = requests.get(self.base_url, headers=headers)
        if response.status_code != 200:
            log.error(f"Failed to fetch current event documents: {response.status_code}")
            return []

        soup: BeautifulSoup = BeautifulSoup(response.text, "html.parser")
        documents: List[FiaDocument] = []

        try:
            # Find the event-wrapper that contains document-row elements (i.e., is expanded)
            # This assumes there's only one such expanded event on the initial page
            expanded_event_wrapper = None
            event_wrappers = soup.select(".event-wrapper")
            for wrapper in event_wrappers:
                if wrapper.select_one(".document-row"):
                    expanded_event_wrapper = wrapper
                    break

            if not expanded_event_wrapper:
                log.warning("No expanded event found with document rows.")
                return []

            # Extract event name from the found expanded event wrapper
            # Look for .event-title first, then fallback to .event-name h2 or h2
            event_name_tag = expanded_event_wrapper.select_one(".event-title")

            raw_event_name = event_name_tag.text.strip() if event_name_tag else "Unknown Event"
            event_name: str = normalize_event_name(raw_event_name)
            event_name = self._apply_year_specific_event_name_mappings(event_name)

            doc_rows = expanded_event_wrapper.select(".document-row")
            scraped_documents = parse_document_rows(list(doc_rows), event_name)

            documents.extend(scraped_documents)

            log.debug(f"FIA polling: Fetched {len(documents)} documents for current event: {event_name}")
        except Exception as e:
            log.error(f"FIA polling: Error fetching documents for current event: {e}")

        return documents
