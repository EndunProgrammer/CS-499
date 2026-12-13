# Nomad Music — Apple Music to Spotify Desktop Migrator

**The Freedom To Listen.**  
Nomad Music is a multi-threaded Python desktop application that migrates a user's Apple Music library or playlists to Spotify without subscription fees, preserving listening chronology and providing full audit reporting.

---

## Key Features & Engineering Architecture

* **Model-View-Controller (MVC) Desktop GUI:** Built with `CustomTkinter`, separating presentation (`src/views`), asynchronous thread orchestration (`src/controllers`), and data/algorithmic engines (`src/models`, `src/utils`).
* **OAuth 2.0 PKCE Security:** Authenticates users via Proof Key for Code Exchange (`SpotifyPKCE`) with a timeout-protected local callback server (`http://127.0.0.1`) and SHA-256 credential-scoped token caching—requiring **no Client Secret** in the desktop executable.
* **Selectable Data Structures (LIFO & FIFO):**
  * **LIFO Stack (`TrackStack`):** Reverses newest-to-oldest Apple Music *Favorite Songs* exports so oldest favorites are added first (O(1) amortized push/pop).
  * **FIFO Queue (`TrackQueue`):** Preserves top-to-bottom ordering when migrating Apple Music playlists (O(1) enqueue/dequeue).
* **Space-Optimized Levenshtein Fuzzy Matching (`MetaDataMatcher`):** Evaluates top Spotify search candidates (`limit=5`) using a two-row rolling dynamic programming matrix O(min(M, N)) auxiliary space) and Unicode/regex normalization to filter out false-positive covers or remixes below an 85% confidence threshold.
* **Normalized 3NF SQLite Persistence (`MigrationDatabase`):** Tracks user sync history across `users`, `tracks`, and `sync_logs` with parameterized SQL queries, foreign key constraints, incremental skip recovery, and one-click CSV audit exports.

---

## Project Structure

```text
AppleMusicToSpotify/
├── assets/                  # Application icons and branding images
├── docs/                    # Architecture flowcharts, 3NF ERD, and milestone narratives
├── src/
│   ├── config/              # OS-level path resolution & PyInstaller resource helpers
│   ├── controllers/         # Spotify PKCE service & asynchronous background worker thread
│   ├── models/              # 3NF SQLite persistence layer & LIFO/FIFO data structures
│   ├── utils/               # Strategy Pattern CSV parser & Levenshtein distance matcher
│   └── views/               # CustomTkinter main window & user help dialog
├── tests/                   # PyTest unit test suites (algorithms & database)
├── main.py                  # Desktop application entry point
├── requirements.txt         # Python package dependencies
└── LICENSE                  # MIT License
```

---

## Getting Started (Developer Setup)

### Prerequisites
* Python 3.11+ (tested on Python 3.15)
* A free Spotify Developer App Client ID with Redirect URI set to `http://127.0.0.1:8888/callback`

### Installation & Running from Source
```bash
git clone https://github.com/EndunProgrammer/CS-499
cd YOUR_REPO
pip install -r requirements.txt
python main.py
```

### Running Automated Unit Tests
```bash
python -m pytest -v
```

### Building the Standalone Windows Executable
```bash
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "NomadMusic" --icon "assets/nomad_music.ico" --add-data "assets:assets" main.py
```

---

## Visual Documentation & ePortfolio

* **System Flowchart & Database ERD:** See [`docs/architecture.html`](docs/architecture.html)
* **CS-499 ePortfolio & Initial Code Review:** Visit the live GitHub Pages showcase for video walkthroughs and milestone reflections.

---

## License

This project is licensed under the **MIT License** — see the [`LICENSE`](LICENSE) file for details.
