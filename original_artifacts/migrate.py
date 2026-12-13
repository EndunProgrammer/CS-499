import csv
import time
import spotipy
from spotipy.oauth2 import SpotifyOAuth

# --- CONFIGURATION ---
# The CLIENT_ID and CLIENT_SECRET Will Be Provided From Spotify's API
CLIENT_ID = ""
CLIENT_SECRET = ""
REDIRECT_URI = "http://127.0.0.1:8888/callback"
CSV_FILE = "apple_music_library_clean.csv"
# ---------------------

# Initialize Spotify Client With Correct Scope to Modify 'Liked Songs'
sp = spotipy.Spotify(
    auth_manager=SpotifyOAuth(
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        redirect_uri=REDIRECT_URI,
        scope="user-library-modify",
    )
)

print("Reading Apple Music CSV...")
songs_to_find = []

# Open The File, and Read In Reverse to Add Oldest Songs First.
with open(CSV_FILE, mode="r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reversed(reader):
        songs_to_find.append({"title": row["Track Name"], "artist": row["Artist Name"]})

print(
    f"Loaded {len(songs_to_find)} Songs. Beginning Spotify Match and Like Process...\n"
)

for index, song in enumerate(songs_to_find, start=1):
    title = song["title"]
    artist = song["artist"]

    # Search Formatting Using Spotify Field Filters
    query = f"track:{title} artist:{artist}"

    try:
        results = sp.search(q=query, type="track", limit=1)
        tracks = results.get("tracks", {}).get("items", [])  # type: ignore

        if tracks:
            track_id = tracks[0]["id"]
            actual_title = tracks[0]["name"]
            actual_artist = tracks[0]["artists"][0]["name"]

            # Add To Spotify "Liked Songs" Library via Track IDs
            sp.current_user_saved_tracks_add(tracks=[track_id])
            print(
                f"[{index}/{len(songs_to_find)}] ✅ Liked: '{actual_title}' by {actual_artist}"
            )
        else:
            print(f"[{index}/{len(songs_to_find)}] ❌ NOT FOUND: '{title}' by {artist}")

        # Handle Any Exceptions That May Occur During The Process
    except Exception as e:
        print(f"[{index}/{len(songs_to_find)}] ⚠️ Error Processing '{title}': {e}")

    # Rate Limiting Prevents Overloading Spotify's API Thresholds
    time.sleep(0.2)

# Print Completion Message After All Songs Have Been Processed
print("\nMigration finished! Open Spotify and check your Liked Songs library.")
