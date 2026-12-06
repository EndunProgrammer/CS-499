# Milestone One: Software Design and Engineering Narrative

[&larr; Back to Nomad Music Showcase](../index.html)

## 1. Artifact Description
The artifact I worked on for this milestone is **Nomad Music**, a music migration desktop application that I originally created back in August 2026 as a personal project. It allowed me to download a CSV from my Apple Music library and automatically transfer those songs into Spotify without paying for a third-party service or spending hours adding tracks manually.

## 2. Justification & Architectural Improvements
I included this artifact in my ePortfolio because it solves a real-world platform interoperability problem while showcasing my ability to apply security-first design, clean software engineering standards, and user-centered interface development:

* **Model-View-Controller (MVC) & Executable Packaging:** Upgraded the application from a single-file procedural CLI script into a modular MVC desktop application compiled into a standalone Windows `.exe` file via PyInstaller.
* **Strategy Design Pattern (`TrackParserStrategy`):** Separated file ingestion from Spotify API logic, establishing an abstract parser interface (`ScrapedCSVParser`) capable of supporting additional file formats (such as XML or JSON) in future updates without altering the core migration engine.
* **Asynchronous Multi-Threading:** Isolated the GUI (`CustomTkinter`) from network-bound Spotify API calls and file processing using a background daemon thread (`MigrationWorker`) communicating via a thread-safe `queue.Queue`, preventing UI freezing during large library migrations.
* **Security & Credential Isolation:** Eliminated hardcoded credentials, implemented SHA-256 credential-scoped OAuth token caching to prevent session bleed, added pre-flight credential verification with timeout protection, and migrated to **OAuth 2.0 PKCE** so no `Client Secret` is ever required in the desktop client.

These improvements transformed a command-line utility into an accessible, secure desktop product for everyday users who do not work in PowerShell.

## 3. Course Outcomes Alignment
I met and exceeded my planned objectives for **Outcome 4** (Software Engineering and Design techniques) and **Outcome 6** (Security Mindset). Because this single artifact spans all three capstone categories, I continued building on this modular foundation in subsequent milestones to satisfy **Outcomes 1, 2, and 3**.

## 4. Reflection & Lessons Learned
* **Holistic Planning:** Designing a structured MVC architecture before writing implementation code saved significant refactoring time and made debugging individual modules far cleaner. Comparing Python's automatic memory management and dynamic typing against my prior experience in C and C++ highlighted how high-level abstractions accelerate UI and API development when paired with disciplined class design.
* **Technical Challenges:** The biggest challenge was handling negative credential testing cleanly without hanging the GUI or leaking cached OAuth sessions. Investigating Spotipy's authentication lifecycle led me to implement SHA-256 cache file isolation, a custom timeout-protected local HTTP callback listener, and OAuth 2.0 PKCE authentication, alongside building a responsive dark-mode interface in `CustomTkinter`.
