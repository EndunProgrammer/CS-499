# --- SETTINGS ---
# The settings.py file contains configuration settings for the application.
# It saves the mapping for the SQLite database to ensure data is saved when the application is closed.

import os
import sys
import hashlib
from pathlib import Path


# The main configuration class for the application. It contains constants and methods to manage application settings, paths, and resources.
class AppConfig:
    APP_NAME = "Nomad Music"
    DEFAULT_CLIENT_ID = DEFAULT_CLIENT_ID = os.getenv("NOMAD_SPOTIFY_CLIENT_ID", "")
    REDIRECT_URI = "http://127.0.0.1:8888/callback"
    SPOTIFY_SCOPE = "user-library-modify playlist-modify-private playlist-modify-public playlist-read-private"
    RATE_LIMIT_DECAY = 0.25  # The amount of seconds between API calls to Spotify to avoid rate limiting.

    # Creates and returns a dedicated hidden folder in the user's home directory.
    # This prevents the loss of temporary files.
    @classmethod
    def get_app_data_dir(cls) -> Path:
        home_dir = Path.home()
        app_dir = home_dir / f".{cls.APP_NAME.lower()}"
        app_dir.mkdir(parents=True, exist_ok=True)
        return app_dir

    # Returns the permanent file path for the embedded SQLite database.
    @classmethod
    def get_db_path(cls) -> str:
        return str(cls.get_app_data_dir() / "migration_state.db")

    # Returns the OAuth token cache path using a SHA-256 hash of credentials.
    # This prevents a session bleed between accounts or when attempting negative testing.
    @classmethod
    def get_cache_path(cls, client_id: str, client_secret: str = "pkce") -> str:
        raw_key = (
            f"{client_id.strip()}:{client_secret.strip()}:{cls.SPOTIFY_SCOPE}".encode(
                "utf-8"
            )
        )
        cred_hash = hashlib.sha256(raw_key).hexdigest()[:16]
        return str(cls.get_app_data_dir() / f".spotify_cache_{cred_hash}")

    # Resolves paths to bundled assets (such as icons) whether in development
    # or inside the compiled PyInstaller bundle.
    @staticmethod
    def get_resource_path(relative_path: str) -> str:
        if hasattr(sys, "_MEIPASS"):
            # If running in a PyInstaller bundle, use the temporary folder created by PyInstaller
            return os.path.join(
                sys._MEIPASS,  # pyright: ignore[reportAttributeAccessIssue]
                relative_path,
            )
        else:
            return os.path.join(os.path.abspath("."), relative_path)
