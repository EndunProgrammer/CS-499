# Nomad Music — System Architecture & Database Blueprints

## 1. Model-View-Controller (MVC) & Asynchronous Concurrency Flowchart

This diagram illustrates how **Nomad Music** decouples the CustomTkinter GUI (`View`) from network-bound Spotify API operations (`Controller`) and algorithmic/database engines (`Model`) using a background `threading.Thread` and thread-safe `queue.Queue`.

```mermaid
flowchart TD
    subgraph View ["PRESENTATION LAYER (CustomTkinter GUI)"]
        UI_Start["User Configures Client ID, Order Mode & Destination"]
        UI_Help["Help Modal / Bookmarklet Exporter"]
        UI_Poll["Main Thread Queue Poller (100ms tick)"]
        UI_Export["Export Sync Audit Report (CSV)"]
    end

    subgraph Controller ["CONTROLLER LAYER (Background Worker & API)"]
        Worker["MigrationWorker (Daemon Thread)"]
        PKCE["SpotifyService (OAuth 2.0 PKCE + 30s Timeout Listener)"]
        SpotifyAPI[("Spotify Web API")]
    end

    subgraph Model ["MODEL LAYER (Data Structures, Algorithms & SQLite)"]
        Parser["ParserContext / ScrapedCSVParser (Strategy Pattern)"]
        Container{"Order Mode?"}
        Stack["TrackStack (LIFO - O(1) Push/Pop)"]
        Queue["TrackQueue (FIFO - O(1) Enqueue/Dequeue)"]
        Matcher["MetadataMatcher (Levenshtein Distance O(min(M,N)) Space)"]
        DB[("SQLite 3NF Database (WAL Mode)")]
    end

    UI_Start -->|"Parse CSV"| Parser
    Parser -->|"TrackRecord List"| Worker
    Worker -->|"1. Verify OAuth"| PKCE
    PKCE <-->|"PKCE Code Exchange"| SpotifyAPI
    Worker -->|"2. Check Sync State"| DB
    DB -->|"Skip 'SUCCESS' Tracks"| Container
    Container -->|"Oldest First"| Stack
    Container -->|"Preserve Order"| Queue
    Stack -->|"Drain Tracks"| Worker
    Queue -->|"Drain Tracks"| Worker
    Worker -->|"3. Search Top 5 Candidates"| SpotifyAPI
    SpotifyAPI -->|"Candidate Metadata"| Matcher
    Matcher -->|"Confidence >= 0.85"| Worker
    Worker -->|"4. Like Track / Add to Playlist"| SpotifyAPI
    Worker -->|"5. Atomic Upsert Log"| DB
    Worker -.->|"Thread-Safe Messages"| UI_Poll
    UI_Export -->|"3-Table Relational JOIN"| DB
```

---

## 2. Relational Database Entity-Relationship Diagram (3NF ERD)

The embedded SQLite persistence layer (`migration_state.db`) is normalized to **Third Normal Form (3NF)** to eliminate redundant track metadata, enforce referential integrity (`PRAGMA foreign_keys = ON`), and support incremental crash recovery.

```mermaid
erDiagram
    USERS ||--o{ SYNC_LOGS : "initiates"
    TRACKS ||--o{ SYNC_LOGS : "tracked_in"

    USERS {
        TEXT user_id PK "Spotify Account ID"
        TEXT display_name "Authenticated Spotify Display Name"
        TIMESTAMP last_active "Last Migration Timestamp"
    }

    TRACKS {
        INTEGER track_id PK "Auto-increment Primary Key"
        TEXT title "Original Track Title"
        TEXT artist "Original Artist Name"
        TEXT normalized_key UK "Unique Lowercase 'title::artist' Index"
    }

    SYNC_LOGS {
        INTEGER log_id PK "Auto-increment Primary Key"
        TEXT user_id FK "References USERS(user_id) ON DELETE CASCADE"
        INTEGER track_id FK "References TRACKS(track_id) ON DELETE CASCADE"
        TEXT status "CHECK IN ('SUCCESS','LOW_CONFIDENCE','NOT_FOUND','ERROR')"
        REAL confidence_score "Levenshtein Similarity Score (0.0 - 1.0)"
        TEXT spotify_track_id "Matched Spotify Track URI/ID"
        TEXT details "Human-readable Outcome Notes"
        TIMESTAMP updated_at "Last Transaction Timestamp"
    }
```