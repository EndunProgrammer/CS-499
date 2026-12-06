# Milestone Two: Algorithms and Data Structures Narrative

[&larr; Back to Nomad Music Showcase](../index.html)

## 1. Artifact Description
The artifact I worked on for this milestone is **Nomad Music**, the music migration desktop application I originally created back in August 2026 as a personal project. Expanding upon the MVC desktop architecture built in Milestone One, this enhancement focused on optimizing track ordering, deduplication, and cross-platform metadata matching.

## 2. Justification & Algorithmic Improvements
Migrating music libraries between streaming platforms presents real-world data ordering and approximate string-matching challenges that require deliberate data structures and algorithms to solve reliably. To protect intellectual property while keeping the repository transparent, the project is published under an explicit **MIT License** with `.gitignore` excluding local databases and caches.

* **Custom LIFO Stack & FIFO Queue (`TrackStack` & `TrackQueue`):** Replaced generic list reversal with explicit Last-In, First-Out (`TrackStack`) and First-In, First-Out (`TrackQueue`) data structures offering \(O(1)\) amortized insertion and removal. Users can invert newest-to-oldest Apple Music *Favorite Songs* exports (`LIFO`) or preserve top-to-bottom playlist order (`FIFO`).
* **Hash-Based Deduplication:** Implemented an \(O(1)\) average-time `set` lookup using normalized composite keys (`title::artist`) during ingestion to filter out duplicate tracks before making network requests.
* **Space-Optimized Levenshtein Minimum Edit Distance (`MetadataMatcher`):** Replaced blind single-result queries (`limit=1`) with a dynamic programming edit-distance algorithm that evaluates multiple Spotify search candidates (`limit=5`) and selects the highest-scoring match above an 85% weighted confidence threshold (60% title, 40% artist). Using a two-row rolling array reduced auxiliary space complexity from \(O(M \times N)\) down to \(O(\min(M, N))\), paired with Unicode diacritic stripping and regex normalization to handle "(Remastered)" and featured artist tags.
* **Automated Unit Testing (`test_algorithms.py`):** Built an automated PyTest suite verifying LIFO/FIFO ordering, empty-container bounds exceptions, composite key normalization, and fuzzy matching edge cases.

## 3. Course Outcomes Alignment
* **Outcome 3 (Algorithmic Principles & Trade-Offs):** Satisfied by evaluating time/space complexity trade-offs—such as optimizing Levenshtein memory usage via a rolling array and balancing strict match thresholds against false rejections.
* **Outcome 4 (Computing Techniques & Tools):** Satisfied by implementing dynamic programming and automated PyTest verification to deliver measurable reliability improvements.

## 4. Reflection & Lessons Learned
* **Practical Complexity Analysis:** Applying concepts from my Data Structures and Algorithms coursework showed how string normalization and space optimization directly improve application accuracy without inflating memory overhead.
* **Technical Challenges:** During unit testing, I caught a subtle Python syntax bug where `self.is_empty` was referenced without parentheses inside `peek()`, evaluating the bound method object as truthy and causing my first stack test to fail. Catching that bug immediately in PyTest reinforced the value of testing data structures in isolation before integrating them into the GUI.
