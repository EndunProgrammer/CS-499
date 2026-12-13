# --- WORKER THREAD ---
# The worker_thread.py file contains the implementation for the background thread that handles Spotify API requests.
# This frees up asynchronous user interface and prevents the application from freezing during long-running operations.

import threading
import time
import queue
from typing import List, Dict, Optional
from src.controllers.spotify_service import SpotifyService
from src.config.settings import AppConfig
from src.models.data_structures import TrackRecord, TrackStack, TrackQueue
from src.models.database import MigrationDatabase
from src.utils.matcher import MetaDataMatcher


# The MigrationWorker class is a background thread that handles the migration of tracks to Spotify.
# Communicates progress and status messages back to the main thread via a thread-safe message queue.
class MigrationWorker(threading.Thread):
    def __init__(
        self,
        tracks: List[Dict[str, str]],
        client_id: str,
        msq_queue: queue.Queue,
        order_mode: str = "LIFO",
        target_playlist: Optional[str] = None,
    ):
        super().__init__(daemon=True)
        self.tracks = tracks
        self.client_id = client_id
        self.msg_queue = msq_queue
        self.order_mode = order_mode.upper()
        self.target_playlist = target_playlist.strip() if target_playlist else None
        self._stop_event = threading.Event()

    # Stops the background thread in a clean manner by setting a stop event.
    def stop(self) -> None:
        self._stop_event.set()

    # The run method is the main execution loop of the background thread.
    # It handles authentication, track searching, and liking tracks on Spotify.
    def run(self) -> None:

        # The msq_queue is used to store text for logging information.
        # Called in the main_window.py file in def _poll_queue for use in the GUI.
        try:
            self.msg_queue.put(
                ("LOG", "Verifying Spotify PKCE credentials and connection...")
            )
            spotify = SpotifyService(self.client_id)
            user_id, display_name = spotify.verify_connection()

            db = MigrationDatabase()
            db.upsert_user(user_id, display_name)

            playlist_id: Optional[str] = None
            existing_playlist_ids: set[str] = set()
            dest_label = "Liked Songs"

            if self.target_playlist:
                playlist_id = spotify.get_or_create_playlist(
                    user_id, self.target_playlist
                )
                dest_label = f"Playlist: {self.target_playlist}"
                existing_playlist_ids = spotify.get_playlist_track_ids(playlist_id)

            container = TrackStack() if self.order_mode == "LIFO" else TrackQueue()
            seen_keys = set()
            skipped_count = 0

            for raw in self.tracks:
                record = TrackRecord(title=raw["title"], artist=raw["artist"])
                if record.normalized_key in seen_keys:
                    continue
                seen_keys.add(record.normalized_key)

                # Destination-aware incremental DB skip (added to assist with tracking)
                if db.is_track_synced(
                    user_id, record.normalized_key, destination=dest_label
                ):
                    skipped_count += 1
                    continue

                if isinstance(container, TrackStack):
                    container.push(record)
                else:
                    container.enqueue(record)

            total = container.size()
            self.msg_queue.put(
                (
                    "LOG",
                    f"✅ Connected as '{display_name}'! Destination: {dest_label} | Mode: {self.order_mode} | "
                    f"{total} tracks queued ({skipped_count} already synced skipped).\n",
                )
            )

            if total == 0:
                self.msg_queue.put(("PROGRESS", 1.0))
                self.msg_queue.put(
                    ("LOG", "🎉 All tracks in this file have already been synced!")
                )
                return

            # Iterates through the container list, searching for each track on Spotify.
            idx = 0
            for song in container.drain():
                if self._stop_event.is_set():
                    self.msg_queue.put(("LOG", "\n ⚠️ Migration cancelled by user."))
                    break

                idx += 1
                try:
                    candidates = spotify.search_tracks(song.title, song.artist, limit=5)
                    best_match, confidence = MetaDataMatcher.find_best_candidate(
                        song.title, song.artist, candidates, threshold=0.85
                    )

                    # If a match is found, the track is added to the relevant playlist on Spotify
                    # and a success message is sent to the message queue.
                    if best_match:
                        track_sp_id = best_match["id"]
                        found_title = best_match["name"]
                        found_artist = (
                            best_match["artists"][0]["name"]
                            if best_match.get("artists")
                            else "Unknown"
                        )

                        if playlist_id:
                            if track_sp_id in existing_playlist_ids:
                                db.record_sync_result(
                                    user_id,
                                    song.title,
                                    song.artist,
                                    song.normalized_key,
                                    status="SUCCESS",
                                    destination=dest_label,
                                    confidence_score=confidence,
                                    spotify_track_id=track_sp_id,
                                    details=f"Already existed in '{self.target_playlist}'",
                                )
                                self.msg_queue.put(
                                    (
                                        "LOG",
                                        f"[{idx}/{total}] ⏭️ Already in playlist: '{found_title}' by {found_artist}",
                                    )
                                )
                            else:
                                spotify.add_track_to_playlist(playlist_id, track_sp_id)
                                existing_playlist_ids.add(track_sp_id)
                                db.record_sync_result(
                                    user_id,
                                    song.title,
                                    song.artist,
                                    song.normalized_key,
                                    status="SUCCESS",
                                    destination=dest_label,
                                    confidence_score=confidence,
                                    spotify_track_id=track_sp_id,
                                    details=f"Added to '{self.target_playlist}'",
                                )
                                self.msg_queue.put(
                                    (
                                        "LOG",
                                        f"[{idx}/{total}] ✅ Added to {self.target_playlist} ({int(confidence * 100)}%): '{found_title}' by {found_artist}",
                                    )
                                )

                        else:
                            spotify.like_track(track_sp_id)
                            db.record_sync_result(
                                user_id,
                                song.title,
                                song.artist,
                                song.normalized_key,
                                status="SUCCESS",
                                destination=dest_label,
                                confidence_score=confidence,
                                spotify_track_id=track_sp_id,
                                details=f"Matched '{found_title}' by {found_artist}",
                            )
                            self.msg_queue.put(
                                (
                                    "LOG",
                                    f"[{idx}/{total}] ✅ Liked ({int(confidence * 100)}%): '{found_title}' by {found_artist}",
                                )
                            )

                    # If a match is found, but is lower than our confidence threshold, notify the user but do not add the song.
                    elif candidates:
                        top_cand = candidates[0].get("name", "Unknown")
                        db.record_sync_result(
                            user_id,
                            song.title,
                            song.artist,
                            song.normalized_key,
                            status="LOW_CONFIDENCE",
                            confidence_score=confidence,
                            details=f"Top candidate '{top_cand}' fell below 85% threshold",
                            destination=dest_label,
                        )
                        self.msg_queue.put(
                            (
                                "LOG",
                                f"[{idx}/{total}] ⚠️ Low Confidence ({int(confidence * 100)}%): Skipped '{song.title}' by {song.artist}",
                            )
                        )

                    # If no match is found, a not found message is sent to the message queue.
                    else:
                        db.record_sync_result(
                            user_id,
                            song.title,
                            song.artist,
                            song.normalized_key,
                            status="NOT_FOUND",
                            confidence_score=0.0,
                            details="No catalog candidates returned by Spotify search",
                            destination=dest_label,
                        )
                        self.msg_queue.put(
                            (
                                "LOG",
                                f"[{idx}/{total}] ❌ Not Found: '{song.title}' by {song.artist}",
                            )
                        )

                # If an error occurs during the API call, an error message is sent to the message queue.
                except Exception as track_err:
                    db.record_sync_result(
                        user_id,
                        song.title,
                        song.artist,
                        song.normalized_key,
                        status="ERROR",
                        details=str(track_err),
                        destination=dest_label,
                    )
                    self.msg_queue.put(
                        (
                            "LOG",
                            f"[{idx}/{total}] ⚠️ API Error on '{song.title}': {track_err}",
                        )
                    )

                # Post progress in percentage to the message queue for UI updates.
                self.msg_queue.put(("PROGRESS", idx / total))
                time.sleep(AppConfig.RATE_LIMIT_DECAY)

            # If the migration completes without being stopped, a completion message is sent to the message queue.
            if not self._stop_event.is_set():
                summary = db.get_sync_summary(user_id)
                self.msg_queue.put(
                    (
                        "LOG",
                        f"\n🎉 Migration complete! Total DB History — Synced: {summary['SUCCESS']}, "
                        f"Low Confidence: {summary['LOW_CONFIDENCE']}, Not Found: {summary['NOT_FOUND']}",
                    )
                )

        # If an unexpected error occurs during authentication or setup, an error message is sent to the message queue.
        except Exception as fatal_err:
            self.msg_queue.put(
                ("LOG", f"\n🚨 Authentication or Setup Error: {fatal_err}")
            )

        # Regardless of success or failure, a "DONE" message is sent to the message queue to signal the end of the migration process.
        finally:
            self.msg_queue.put(("DONE", None))
