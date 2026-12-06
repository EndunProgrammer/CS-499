# Professional Self-Assessment — CS-499 Computer Science Capstone

[&larr; Back to Nomad Music Showcase](../index.html)

## Introduction & Career Goals
Throughout my Computer Science program, I have focused on bridging low-level systems discipline—drawn from prior experience writing C programs against industrial Aspen InfoPlus.21 (`IP.21`) historian databases—with modern Python desktop application architecture, secure API integration, and automated testing. Developing **Nomad Music** from a single-file utility script into a standalone, multi-threaded desktop application demonstrates my readiness for backend and full-stack software engineering roles where maintainability, security, and user experience are paramount.

## Course Outcomes & ePortfolio Alignment

* **Collaborative Environments & Organizational Decision Making (Outcome 1):** Decoupled the codebase using a Model-View-Controller (MVC) architecture and Strategy Pattern file parsers so developers can extend input formats independently. Added a one-click **Export Sync Report** feature that queries the relational database and outputs a clean CSV audit log, enabling non-technical users to review unmatched tracks and make informed decisions without reading console logs or SQL queries.
* **Professional-Quality Oral, Written, and Visual Communication (Outcome 2):** Delivered a recorded Initial Code Review video analyzing architectural weaknesses, designed interactive Mermaid.js MVC flowcharts and 3NF Entity-Relationship Diagrams (`docs/architecture.md`), built an in-app Help dialog tailored to everyday users, and authored structured milestone narratives.
* **Algorithmic Principles & Trade-Off Management (Outcome 3):** Replaced naive list operations and blind single-result API queries with a custom LIFO `TrackStack`, FIFO `TrackQueue`, \(O(1)\) hash-set deduplication, and a space-optimized \(O(\min(M, N))\) dynamic programming **Levenshtein Minimum Edit Distance** fuzzy matcher.
* **Well-Founded Computing Techniques & Tools (Outcome 4):** Applied industry-standard engineering tools including Python's `threading` and `queue` modules for non-blocking concurrency, `CustomTkinter` for modern UI design, `SQLite` in WAL mode for Third Normal Form (3NF) persistence, `PyTest` for 14 automated unit tests, and `PyInstaller` for single-file Windows `.exe` deployment.
* **Security Mindset & Intellectual Property Protection (Outcome 6):** Eliminated hardcoded secrets by migrating to **OAuth 2.0 PKCE**, isolated local token caches using SHA-256 credential hashing, neutralized SQL injection via parameterized queries, excluded sensitive local databases via `.gitignore`, and protected copyright ownership under an explicit **MIT License**.
