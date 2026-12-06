# Milestone Three: Databases Narrative

[&larr; Back to Nomad Music Showcase](../index.html)

## 1. Artifact Description
The artifact I worked on for this milestone is **Nomad Music**, the music migration desktop application originally created in August 2026. Having established the MVC architecture, OAuth 2.0 PKCE security, and algorithmic matching engine in earlier milestones, this enhancement replaced stateless RAM-only execution with a persistent relational database layer.

## 2. Justification & Database Improvements
Migrating large music catalogs over external APIs requires reliable state persistence, crash recovery, and clear audit reporting. Designing a normalized relational database tier with atomic transactions and automated unit tests demonstrates readiness for backend and full-stack software engineering roles where data integrity and security are essential.

* **Normalized 3NF Relational Schema (`MigrationDatabase`):** Implemented an embedded SQLite database normalized to Third Normal Form across three tables: `users`, `tracks`, and `sync_logs`. Enforced referential integrity using `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` constraints (`ON DELETE CASCADE`), paired with B-tree indexes (`idx_tracks_normalized_key` and `idx_sync_logs_user_status`) for fast lookups.
* **Atomic Transactions & Concurrency Safety:** Built a context manager (`_get_connection`) enforcing `PRAGMA foreign_keys = ON`, enabling Write-Ahead Logging (`WAL`) mode, and guaranteeing atomic `commit()` and `rollback()` behavior.
* **Incremental Syncing & Fault Recovery:** Added `is_track_synced()` queries inside `MigrationWorker` so the application checks SQLite before calling Spotify's API. If a migration is interrupted by a network drop or rate limit, restarting automatically skips tracks marked `'SUCCESS'` while retrying `'NOT_FOUND'`, `'LOW_CONFIDENCE'`, or `'ERROR'` records.
* **SQL Injection Defense:** Wrote all database queries using strictly parameterized placeholders (`?`), neutralizing SQL injection payloads.
* **Stakeholder Audit Report Export:** Added an **Export Sync Report** button in the GUI that executes a three-table relational `JOIN` and exports a human-readable CSV (`nomad_music_sync_report.csv`) so non-technical users can review unmatched tracks and match confidence scores.
* **Automated Database Testing (`test_database.py`):** Added 7 PyTest unit tests using isolated temporary databases (`tmp_path`) to verify 3NF deduplication, `CHECK` constraints, incremental skip logic, SQL injection resilience, and CSV report generation—bringing the full test suite to **16 passing tests**.

## 3. Course Outcomes Alignment
* **Outcome 4 & Outcome 6:** Satisfied through normalized 3NF schema design, parameterized SQL injection protection, atomic transaction handling, and OS-level database path isolation.
* **Outcome 1 & Outcome 2:** Satisfied by delivering the one-click CSV Audit Report export for non-technical decision-making alongside clear Entity-Relationship Diagrams (`docs/architecture.md`) and technical documentation.

## 4. Reflection & Lessons Learned
* **Relational SQLite vs. Industrial Historians:** Building `MigrationDatabase` contrasted sharply with my prior experience writing C programs against Aspen InfoPlus.21 (`IP.21`) databases via `SQLPlus`. Whereas IP.21 exposes direct C record-and-field APIs on top of a real-time historian, SQLite operates natively through compiled parameterized SQL statements—keeping the standalone `.exe` lightweight while enforcing strict relational constraints.
* **Technical Challenges:** During integration and testing, I resolved list-indexing issues where helper methods returned lists of dictionaries rather than single dictionaries, and configured VS Code's integrated Testing sidebar to execute all unit tests cleanly across both my desktop and laptop environments.
