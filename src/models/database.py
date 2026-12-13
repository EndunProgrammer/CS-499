# --- SQLITE 3 DATABASE ---
# The database.py file contains the SQLite imports to create the MigrationDatabase class.
# This allows a persistence layer to exist for the application, storing relevant data for future use.

import csv
import sqlite3
from contextlib import contextmanager
from typing import List, Dict, Any, Optional, Tuple
from src.config.settings import AppConfig


# The MigrationDatabase class manages profiles, deduplicated tracks,
# sync state, and logs for auditing purposes.
class MigrationDatabase:

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path or AppConfig.get_db_path()
        self.initialize_schema()

    # Ensures foreign key enforcement, Write-Ahead Logging (WAL) concurrency,
    # and atomic commit/rollback enforcement.
    @contextmanager
    def get_connection(self):

        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            yield conn
            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

    # Initializes and creates normalized 3NF tables
    # and lookup indexes if they do not exist.
    def initialize_schema(self) -> None:

        with self.get_connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS tracks (
                    track_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    normalized_key TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS sync_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    track_id INTEGER NOT NULL,
                    destination TEXT NOT NULL DEFAULT 'Liked Songs',
                    status TEXT NOT NULL CHECK(status IN ('SUCCESS', 'LOW_CONFIDENCE', 'NOT_FOUND', 'ERROR')),
                    confidence_score REAL DEFAULT 0.0,
                    spotify_track_id TEXT,
                    details TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, track_id, destination),
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (track_id) REFERENCES tracks(track_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_tracks_normalized_key ON tracks(normalized_key);
                CREATE INDEX IF NOT EXISTS idx_sync_logs_user_status ON sync_logs(user_id, status);
            """)

    # Inserts or updates an authenticated Spotify user record safely.
    def upsert_user(self, user_id: str, display_name: str) -> None:

        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, display_name, last_active)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    display_name = excluded.display_name,
                    last_active = CURRENT_TIMESTAMP;
                """,
                (user_id, display_name),
            )

    # Inserts a track into the normalized "tracks" table if unviewed
    # and returns its primary key "track_id".
    def get_or_create_track(self, title: str, artist: str, normalized_key: str) -> int:

        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO tracks (title, artist, normalized_key)
                VALUES (?, ?, ?);
                """,
                (title, artist, normalized_key),
            )
            row = conn.execute(
                "SELECT track_id FROM tracks WHERE normalized_key = ?;",
                (normalized_key,),
            ).fetchone()
            return int(row["track_id"])

    # Returns True if the given user already has a "SUCCESS" log entry for this track,
    # enabling fault tolerant & incremental syncing without duplicate API requests.
    def is_track_synced(
        self, user_id: str, normalized_key: str, destination: str = "Liked Songs"
    ) -> bool:
        with self.get_connection() as conn:
            row = conn.execute(
                """
                SELECT 1
                FROM sync_logs sl
                INNER JOIN tracks t ON sl.track_id = t.track_id
                WHERE sl.user_id = ?
                AND t.normalized_key = ?
                AND sl.destination = ?
                AND sl.status = 'SUCCESS'
                LIMIT 1;
                """,
                (user_id, normalized_key, destination),
            ).fetchone()
            return row is not None

    # Logs or updates the migration outcome for a user-track pair.
    def record_sync_result(
        self,
        user_id: str,
        title: str,
        artist: str,
        normalized_key: str,
        status: str,
        destination: str = "Liked Songs",
        confidence_score: float = 0.0,
        spotify_track_id: Optional[str] = None,
        details: str = "",
    ) -> None:

        track_id = self.get_or_create_track(title, artist, normalized_key)
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO sync_logs (
                    user_id, track_id, destination, status, confidence_score, spotify_track_id, details, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id, track_id, destination) DO UPDATE SET
                    status = excluded.status,
                    confidence_score = excluded.confidence_score,
                    spotify_track_id = excluded.spotify_track_id,
                    details = excluded.details,
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (
                    user_id,
                    track_id,
                    destination,
                    status,
                    confidence_score,
                    spotify_track_id,
                    details,
                ),
            )

    # Returns aggregated status counts for UI summaries and analytical views.
    def get_sync_summary(self, user_id: Optional[str] = None) -> Dict[str, int]:

        summary = {"SUCCESS": 0, "LOW_CONFIDENCE": 0, "NOT_FOUND": 0, "ERROR": 0}

        with self.get_connection() as conn:
            if user_id:
                rows = conn.execute(
                    "SELECT status, COUNT(*) AS cnt FROM sync_logs WHERE user_id = ? GROUP BY status;",
                    (user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT status, COUNT(*) AS cnt FROM sync_logs GROUP BY status;"
                ).fetchall()

            for row in rows:
                summary[row["status"]] = int(row["cnt"])
        return summary

    # Exports a relational JOIN of users, tracks, and sync_logs to a CSV file
    # so non-technical individuals can review unmatched or low-confidence songs.
    # Returns the number of exported rows.
    def export_audit_report_csv(
        self, output_path: str, user_id: Optional[str] = None
    ) -> int:

        query = """
            SELECT
                u.display_name AS spotify_user,
                t.title AS track_title,
                t.artist AS artist_name,
                sl.status AS sync_status,
                ROUND(sl.confidence_score * 100, 1) AS match_confidence_pct,
                COALESCE(sl.spotify_track_id, '') AS spotify_track_id,
                COALESCE(sl.details, '') AS notes,
                sl.updated_at AS last_updated
            FROM sync_logs sl
            INNER JOIN tracks t ON sl.track_id = t.track_id
            INNER JOIN users u ON sl.user_id = u.user_id
        """
        params: Tuple[Any, ...] = ()
        if user_id:
            query += " WHERE sl.user_id = ?"
            params = (user_id,)
        query += " ORDER BY sl.updated_at DESC;"

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        with open(output_path, mode="w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(
                [
                    "Spotify User",
                    "Track Title",
                    "Artist Name",
                    "Sync Status",
                    "Match Confidence (%)",
                    "Spotify Track ID",
                    "Notes",
                    "Last Updated",
                ]
            )
            for r in rows:
                writer.writerow(
                    [
                        r["spotify_user"],
                        r["track_title"],
                        r["artist_name"],
                        r["sync_status"],
                        r["match_confidence_pct"],
                        r["spotify_track_id"],
                        r["notes"],
                        r["last_updated"],
                    ]
                )

        return len(rows)
