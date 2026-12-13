# --- TEST ALGORITHMS & DATA STRUCTURES ---
# The test_algorithms.py file contains automated units tests using pytest.
# This allows the testing of edge cases and any future features.

import pytest
from src.models.data_structures import TrackRecord, TrackStack, TrackQueue
from src.utils.matcher import MetaDataMatcher

# ==============================================================================
# DATA STRUCTURE TESTS (TrackRecord - LIFO TrackStack & FIFO TrackQueue)
# ==============================================================================


class TestTrackStack:

    # Verifies that the popping order is correct for oldest to newest track.
    def test_lifo_inversion_order(self):

        stack = TrackStack()
        tracks = [
            TrackRecord("Newest Song", "Artist A"),
            TrackRecord("Middle Song", "Artist B"),
            TrackRecord("Oldest Song", "Artist C"),
        ]

        for song in tracks:
            stack.push(song)

        assert stack.size() == 3
        assert stack.peek() == TrackRecord("Oldest Song", "Artist C")

        drained = list(stack.drain())
        assert [song.title for song in drained] == [
            "Oldest Song",
            "Middle Song",
            "Newest Song",
        ]
        assert stack.is_empty()

    # Verifies bounds checking when popping an empty stack.
    def test_empty_stack_pop_raises_index_error(self):

        stack = TrackStack()
        assert stack.is_empty()
        assert stack.peek() is None
        with pytest.raises(IndexError):
            stack.pop()

    # Verifies whitespace and case normalization for duplicate detection.
    def test_track_record_normalized_key_deduplication(self):

        track1 = TrackRecord("  Everybody Loves Somebody", "Dean Martin")
        track2 = TrackRecord("evERybody lovEs sOMEbody", " dEAn mArTIn")
        assert track1.normalized_key == track2.normalized_key


class TestTrackQueue:

    # Verifies that enqueuing tracks drains them in exact First-In, First-Out order.
    def test_fifo_preserves_original_order(self):

        queue = TrackQueue()
        tracks = [
            TrackRecord("Track 1", "Artist A"),
            TrackRecord("Track 2", "Artist B"),
            TrackRecord("Track 3", "Artist C"),
        ]
        for t in tracks:
            queue.enqueue(t)

        assert queue.size() == 3
        assert queue.peek() == TrackRecord("Track 1", "Artist A")

        drained = list(queue.drain())
        assert [t.title for t in drained] == ["Track 1", "Track 2", "Track 3"]
        assert queue.is_empty()

    # Verified defensive bounds checking when dequeing from an empty queue.
    def test_empty_queue_dequeue_raises_index_error(self):

        queue = TrackQueue()
        assert queue.is_empty()
        assert queue.peek() is None
        with pytest.raises(IndexError):
            queue.dequeue()


# ==============================================================================
# ALGORITHM TESTS (TrackRecord & LIFO TrackStack)
# ==============================================================================


class TestMetaDataMatcher:

    # Verify Levenschtein Distance algorithm and matrix.
    def test_levenshtein_exact_and_empty_strings(self):

        assert MetaDataMatcher.levenshtein_distance("Dean Martin", "Dean Martin") == 0
        assert (
            MetaDataMatcher.levenshtein_distance("Not Dean Martin", "Dean Martin") == 4
        )
        assert (
            MetaDataMatcher.levenshtein_distance("Dean Martin", "Not Dean Martin") == 4
        )
        assert MetaDataMatcher.levenshtein_distance("Bing Crosby", "Dean Martin") == 10
        assert MetaDataMatcher.levenshtein_distance("Dean Crosby", "Dean Martin") == 6

    # Verify variations in remasters / accents are handled and normalized properly.
    def test_normalization_handles(self):

        score_remaster = MetaDataMatcher.similarity_score(
            "Hotel California", "Hotel California - Remastered 2013"
        )

        score_diacritics = MetaDataMatcher.similarity_score("Beyonce", "Beyoncé")

        assert score_remaster == 1.0
        assert score_diacritics == 1.0

    def test_find_best_candidate_high_confidence(self):

        candidates = [
            {
                "id": "bad_1",
                "name": "A Change Is Gonna Come (Club Remix)",
                "artists": [{"name": "DJ Khalid"}],
            },
            {
                "id": "good_1",
                "name": "A Change Is Gonna Come",
                "artists": [{"name": "Sam Cooke"}],
            },
        ]

        match, score = MetaDataMatcher.find_best_candidate(
            "A Change Is Gonna Come", "Sam Cooke", candidates, threshold=0.85
        )

        assert match is not None
        assert match["id"] == "good_1"
        assert score >= 0.95

    def test_find_best_candidate_low_confidence(self):

        candidates = [
            {
                "id": "really_bad_1",
                "name": "Something Absolutely Wrong",
                "artists": [{"name": "That One Artist"}],
            }
        ]

        match, score = MetaDataMatcher.find_best_candidate(
            "A Change Is Gonna Come", "Sam Cooke", candidates, threshold=0.85
        )

        assert match is None
        assert score < 0.85
