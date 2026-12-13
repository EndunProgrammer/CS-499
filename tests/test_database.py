# --- TEST DATABASE ---
# The test_database.py file contains automated units tests using pytest.
# This allows the testing of edge cases and any future features.

import csv
import sqlite3
import pytest
from src.models.database import MigrationDatabase


@pytest.fixture

# Provides an isolated temporary SQLite database instance for each test.
def temp_db(tmp_path) -> MigrationDatabase:

    db_file = tmp_path / "test_migration_state.db"
    return MigrationDatabase(db_path=str(db_file))


# ==============================================================================
# SCHEMA, NORMALIZATION (3NF) & CONSTRAINT TESTS
# ==============================================================================


class TestDatabaseSchemaAndConstraints:

    # Verifies that all normalized 3NF tables and lookup indexes exist.
    def test_tables_and_indexes_initialized(self, temp_db: MigrationDatabase):

        with temp_db.get_connection() as conn:
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table';"
                ).fetchall()
            }
            indexes = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='index';"
                ).fetchall()
            }

        assert {"users", "tracks", "sync_logs"}.issubset(tables)
        assert {"idx_tracks_normalized_key", "idx_sync_logs_user_status"}.issubset(
            indexes
        )

    # Verifies inserting the same normalized track reuses a single track_id.
    def test_track_deduplication_enforces_3nf(self, temp_db: MigrationDatabase):

        id_1 = temp_db.get_or_create_track(
            "Blinding Lights", "The Weeknd", "blinding lights::the weeknd"
        )
        id_2 = temp_db.get_or_create_track(
            "Blinding Lights", "The Weeknd", "blinding lights::the weeknd"
        )

        assert id_1 == id_2
        with temp_db.get_connection() as conn:
            count = conn.execute("SELECT COUNT(*) AS cnt FROM tracks;").fetchone()[
                "cnt"
            ]
        assert count == 1

    def test_invalid_status_rejected_by_check_constraint(
        self, temp_db: MigrationDatabase
    ):
        """Ensures database-level CHECK constraints block invalid sync statuses."""
        temp_db.upsert_user("user_123", "Test User")
        with pytest.raises(sqlite3.IntegrityError):
            temp_db.record_sync_result(
                user_id="user_123",
                title="Test Song",
                artist="Test Artist",
                normalized_key="test song::test artist",
                status="INVALID_STATUS",
            )


# ==============================================================================
# INCREMENTAL SYNC, FAULT RECOVERY & SECURITY TESTS
# ==============================================================================


class TestSyncStateAndSecurity:

    # Verifies that only 'SUCCESS' records are skipped on subsequent runs,
    # while 'NOT_FOUND' or 'LOW_CONFIDENCE' tracks remain eligible for retry.
    def test_incremental_sync_skip_logic(self, temp_db: MigrationDatabase):

        temp_db.upsert_user("user_123", "Hunter")

        # 1. Record a successful migration
        temp_db.record_sync_result(
            "user_123",
            "A Change Is Gonna Come",
            "Sam Cooke",
            "a change is gonna come::sam cooke",
            status="SUCCESS",
            confidence_score=1.0,
            spotify_track_id="sp_001",
        )
        # 2. Record a failed/low-confidence lookup
        temp_db.record_sync_result(
            "user_123",
            "Obscure Live Track",
            "Indie Band",
            "obscure live track::indie band",
            status="LOW_CONFIDENCE",
            confidence_score=0.62,
        )

        assert (
            temp_db.is_track_synced("user_123", "a change is gonna come::sam cooke")
            is True
        )
        assert (
            temp_db.is_track_synced("user_123", "obscure live track::indie band")
            is False
        )
        assert (
            temp_db.is_track_synced("other_user", "a change is gonna come::sam cooke")
            is False
        )

    # Verifies retrying a failed track updates its existing sync_log row cleanly.
    def test_upsert_updates_existing_log_on_retry(self, temp_db: MigrationDatabase):

        temp_db.upsert_user("user_123", "Hunter")
        key = "hotel california::eagles"

        temp_db.record_sync_result(
            "user_123",
            "Hotel California",
            "Eagles",
            key,
            status="ERROR",
            details="Timeout",
        )
        assert temp_db.is_track_synced("user_123", key) is False

        temp_db.record_sync_result(
            "user_123",
            "Hotel California",
            "Eagles",
            key,
            status="SUCCESS",
            confidence_score=0.98,
        )
        assert temp_db.is_track_synced("user_123", key) is True

        summary = temp_db.get_sync_summary("user_123")
        assert summary["SUCCESS"] == 1
        assert summary["ERROR"] == 0

    # Confirms SQL injection strings are stored as literal text without altering schema.
    def test_parameterized_queries_prevent_sql_injection(
        self, temp_db: MigrationDatabase
    ):
        malicious_title = "Song'); DROP TABLE sync_logs; --"
        malicious_user = "admin' OR '1'='1"

        temp_db.upsert_user(malicious_user, "Attacker Test")
        temp_db.record_sync_result(
            user_id=malicious_user,
            title=malicious_title,
            artist="Evil Artist",
            normalized_key=f"{malicious_title.lower()}::evil artist",
            status="NOT_FOUND",
        )

        # Verify sync_logs table still exists and holds the escaped literal record
        summary = temp_db.get_sync_summary(malicious_user)
        assert summary["NOT_FOUND"] == 1


# ==============================================================================
# USER AUDIT REPORT EXPORT TESTS
# ==============================================================================


class TestAuditReportExport:

    # Verifies the 3-table relational JOIN exports a valid user CSV report.
    def test_export_audit_report_csv(self, temp_db: MigrationDatabase, tmp_path):

        temp_db.upsert_user("user_123", "Hunter")
        temp_db.record_sync_result(
            "user_123",
            "Lovely Day",
            "Bill Withers",
            "lovely day::bill withers",
            status="SUCCESS",
            confidence_score=0.95,
            spotify_track_id="sp_777",
            details="Matched 'Lovely Day' by Bill Withers",
        )

        report_file = tmp_path / "audit_report.csv"
        exported_count = temp_db.export_audit_report_csv(
            str(report_file), user_id="user_123"
        )

        assert exported_count == 1
        assert report_file.exists()

        with open(report_file, mode="r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        assert len(rows) == 1
        assert rows[0]["Spotify User"] == "Hunter"
        assert rows[0]["Track Title"] == "Lovely Day"
        assert rows[0]["Sync Status"] == "SUCCESS"
        assert rows[0]["Match Confidence (%)"] == "95.0"
