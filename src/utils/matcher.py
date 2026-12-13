# --- MATCHER ---
# The matcher.py file contains the implementation of the Levenshtein Minimum Edit Distance matrix.
# It contains the algorithm, string sanitizer, and ranking engine for comparing tracks across platforms.

import re
import unicodedata
from typing import List, Dict, Any, Optional, Tuple


# The algorithmic string matching engine using the LMED ranking to compare tracks across platforms.
class MetaDataMatcher:

    # Removes any diacritics, suffixes, and punctuation to prevent minor cross platform
    # differences from triggering any false negatives.
    @staticmethod
    def normalize_text(text: str) -> str:

        # Normalize Unicode accents.
        nfkd = unicodedata.normalize("NFKD", text)
        ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()

        # Remove common bracketed/hyphenated edition tags.
        ascii_text = re.sub(r"\s*[\(\[].*?[\)\]]", "", ascii_text)
        ascii_text = re.sub(
            r"\s*-\s*(remaster(ed)?|live|acoustic|deluxe|radio edit|single version).*$",
            "",
            ascii_text,
        )

        # Retain alphanumeric characters and single spaces.
        cleaned = re.sub(r"[^a-z0-9\s]", "", ascii_text)
        return re.sub(r"\s+", " ", cleaned).strip()

    # Calculates the minimum edit distance (insertions, deletions, substitutions)
    # between two strings using a two row rolling progamming array.
    # Time Complexity: O(M * N)
    # Space Complexity: O(min(M, N)) memory
    @staticmethod
    def levenshtein_distance(source: str, target: str) -> int:

        if source == target:
            return 0

        if not source:
            return len(target)

        if not target:
            return len(source)

        if len(source) < len(target):
            source, target = target, source

        previous_row = list(range(len(target) + 1))

        for i, source_char in enumerate(source, start=1):
            current_row = [i]
            for j, target_char in enumerate(target, start=1):
                insert_cost = current_row[j - 1] + 1
                delete_cost = previous_row[j] + 1
                replace_cost = previous_row[j - 1] + (
                    0 if source_char == target_char else 1
                )
                current_row.append(min(insert_cost, delete_cost, replace_cost))
            previous_row = current_row

        return previous_row[-1]

    # Return a normalized similiarity score between [0.0 and 1.0] based on the Levenshtein distance.
    @classmethod
    def similarity_score(cls, str1: str, str2: str) -> float:

        norm1 = cls.normalize_text(str1)
        norm2 = cls.normalize_text(str2)

        if not norm1 and not norm2:
            return 1.0
        max_len = max(len(norm1), len(norm2))
        if max_len == 0:
            return 1.0

        distance = cls.levenshtein_distance(norm1, norm2)
        return 1.0 - (distance / max_len)

    # Evaluates all returned possible tracks using the weighted Levenshtein similarity (60% title, 40% artist).
    # Returns the highest-scoring candidate if it meets or exceeds the confidence threshold.
    @classmethod
    def find_best_candidate(
        cls,
        target_title: str,
        target_artist: str,
        candidates: List[Dict[str, Any]],
        threshold: float = 0.85,
    ) -> Tuple[Optional[Dict[str, Any]], float]:

        best_match: Optional[Dict[str, Any]] = None
        best_score: float = 0.0

        for candidate in candidates:
            cand_title = candidate.get("name", "")
            cand_artists = [a.get("name", "") for a in candidate.get("artists", [])]

            title_score = cls.similarity_score(target_title, cand_title)

            # Use the best matching artist found for the track.
            artist_score = max(
                (
                    cls.similarity_score(target_artist, artist)
                    for artist in cand_artists
                ),
                default=0.0,
            )

            weighted_score = (0.60 * title_score) + (0.40 * artist_score)
            if weighted_score > best_score:
                best_score = weighted_score
                best_match = candidate

        # Return the best_match rounding to three decimal places.
        if best_match and best_score >= threshold:
            return best_match, round(best_score, 3)
        else:
            return None, round(best_score, 3)
