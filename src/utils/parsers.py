# --- PARSERS ---
# The parsers.py file contains functions for parsing and processing data from various sources.
# It ensures that data is correctly formatted and validated before being used in the application.

import csv
import os
from abc import ABC, abstractmethod
from typing import List, Dict


# The base abstract class for file parsers.
# Used to define the Strategy Pattern interface.
class TrackParserStrategy(ABC):
    @abstractmethod
    # Parses a source file and returns a list of dictionaries containing track information.
    def parse(self, file_path: str) -> List[Dict[str, str]]:
        pass


# Parsing strategy for DOM-scraped Apple Music CSV files.
# It reads the CSV file, validates the required headers, and extracts track information.
class ScrapedCSVParser(TrackParserStrategy):

    def parse(self, file_path: str) -> List[Dict[str, str]]:
        # First, verify that the source file exists. If not, send an error message.
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Source file not found: {file_path}")

        # If the source file exists, read the CSV file and return a list of dictionaries containing track information.
        tracks: List[Dict[str, str]] = []
        with open(file_path, mode="r", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)

            # Validate the required headers exist prior to processing.
            if (
                not reader.fieldnames
                or "Track Name" not in reader.fieldnames
                or "Artist Name" not in reader.fieldnames
            ):
                raise ValueError(
                    "Invalid CSV format. Missing 'Track Name' and 'Artist Name' columns."
                )

            # Process each row in the CSV file and extract the track name and artist name.
            for row in reader:
                title = row.get("Track Name", "").strip()
                artist = row.get("Artist Name", "").strip()

                # Add each track to the list if both the title and artist are present.
                if title and artist:
                    tracks.append({"title": title, "artist": artist})

                # If either the title or artist is missing, log a warning and skip the row.
                else:
                    print(f"Warning: Missing title or artist in row: {row}")

        return tracks


# The context class for the Strategy Pattern.
# It allows the client to set and execute different parsing strategies at runtime.
class ParserContext:

    def __init__(self, strategy: TrackParserStrategy):
        self._strategy = strategy

    def set_strategy(self, strategy: TrackParserStrategy) -> None:
        self._strategy = strategy

    def execute_strategy(self, file_path: str) -> List[Dict[str, str]]:
        return self._strategy.parse(file_path)
