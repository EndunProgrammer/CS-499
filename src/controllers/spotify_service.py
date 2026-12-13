# --- SPOTIFY SERVICE ---
# The spotify_service.py file contains functions for interacting with the Spotify API.
# It handles authentication, track searching, and playlist management.

import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from typing import Optional, Dict, Any

# Import all of the necessary components for the Spotify API connection and usage.
import spotipy
from spotipy.oauth2 import SpotifyPKCE, SpotifyOauthError
from spotipy.exceptions import SpotifyException
from src.config.settings import AppConfig


# Capture and handle OAuth codes and errors using HTTP.
class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    auth_code: Optional[str] = None
    auth_error: Optional[str] = None

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return

        # Handle different codes and errors received from Spotify's API when authenticating
        # a user's credentials.
        params = parse_qs(parsed.query)
        if "error" in params:
            _OAuthCallbackHandler.auth_error = params["error"][0]
            body = b"<h2>Spotify Authorization Failed. You may close this tab.</h2>"
        elif "code" in params:
            _OAuthCallbackHandler.auth_code = params["code"][0]
            body = b"<h2>Spotify Connected! You may close this tab and return to Nomad Music.</h2>"
        else:
            _OAuthCallbackHandler.auth_error = "missing_code"
            body = b"<h2>Invalid callback response. You may close this tab.</h2>"

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    # Suppress HTTP server console logs.
    def log_message(self, format, *args):
        pass


# Isolates the Spotify API interactions using a token cache for authentication.
# Timeout protection added to prevent invalid credentials from freezing UI.
class SpotifyService:

    # Set to limit the amount of time waiting for a response from the Spotify API.
    AUTH_TIMEOUT_SECONDS = 30

    # Encapsulates the Spotify API authentication and client initialization.
    def __init__(self, client_id: str):
        clean_id = client_id.strip()
        if (
            not clean_id
            or len(clean_id) != 32
            or not all(c in "0123456789abcdefABCDEF" for c in clean_id)
        ):
            raise ValueError(
                "Invalid Client ID format. Spotify Client IDs must be 32 hexadecimal characters."
            )

        # Updated from standard authenication with a client secret
        # to using PKCE instead.
        self.auth_manager = SpotifyPKCE(
            client_id=clean_id,
            redirect_uri=AppConfig.REDIRECT_URI,
            scope=AppConfig.SPOTIFY_SCOPE,
            cache_path=AppConfig.get_cache_path(clean_id, "pkce"),
            # Prevents a browser from opening when authenticating credentials.
            open_browser=False,
        )
        self.client = spotipy.Spotify(auth_manager=self.auth_manager)

    # Ensures a valid PKCE access token exists. If no cached token is found,
    # launches the browser OAuth consent flow and waits up to AUTH_TIMEOUT_SECONDS.
    def authenticate_with_timeout(self) -> None:
        token_info = self.auth_manager.validate_token(
            self.auth_manager.cache_handler.get_cached_token()
        )
        if token_info:
            return

        _OAuthCallbackHandler.auth_code = None
        _OAuthCallbackHandler.auth_error = None

        try:
            server = HTTPServer(("127.0.0.1", 8888), _OAuthCallbackHandler)
        except OSError as port_err:
            raise ConnectionError(
                f"Local callback port 8888 is already in use: {port_err}"
            )

        server.timeout = 0.5
        webbrowser.open(self.auth_manager.get_authorize_url())

        elapsed = 0.0
        try:
            while elapsed < self.AUTH_TIMEOUT_SECONDS:
                server.handle_request()
                if _OAuthCallbackHandler.auth_code or _OAuthCallbackHandler.auth_error:
                    break
                elapsed += 0.5
        finally:
            server.server_close()

        if _OAuthCallbackHandler.auth_error:
            raise ConnectionError(
                f"Spotify denied authorization: {_OAuthCallbackHandler.auth_error}"
            )
        if not _OAuthCallbackHandler.auth_code:
            raise TimeoutError(
                "Authorization timed out (30s). Ensure your Client ID is valid and approve the browser prompt."
            )

        try:
            self.auth_manager.get_access_token(_OAuthCallbackHandler.auth_code)
        except SpotifyOauthError as oauth_err:
            raise ConnectionError(f"PKCE token exchange failed: {oauth_err}")

    # Verifies the connection to the Spotify API by retrieving the current user's profile information.
    # Uses the timeout protection to prevent UI freezing.
    def verify_connection(self) -> tuple[str, str]:
        try:
            self.authenticate_with_timeout()
            user_profile = self.client.current_user()

            # If the user profile is not retrieved successfully, raise a ConnectionError with a descriptive message.
            if not user_profile or "id" not in user_profile:
                raise ConnectionError(
                    "Connected to Spotify, but failed to retrieve user profile."
                )
            user_id = user_profile["id"]
            display_name = user_profile.get("display_name") or user_id
            return user_id, display_name

        # If the Spotify API rejects the credentials or if there is a network/OAuth handshake failure,
        # raise a ConnectionError with a descriptive message.
        except (ConnectionError, TimeoutError):
            raise
        except SpotifyException as api_err:
            raise ConnectionError(
                f"Spotify API rejected credentials (HTTP {api_err.http_status}): {api_err.msg}"
            )
        except Exception as net_err:
            raise ConnectionError(f"Network or OAuth handshake failed: {net_err}")

    # Queries the Spotify API for a track and returns the best matching candidates up to the "limit" for algorithmic simliarty scoring.
    # If no match is found, returns None.
    def search_tracks(
        self, title: str, artist: str, limit: int = 5
    ) -> list[Dict[str, Any]]:
        query = f"track:{title} artist:{artist}"
        results = self.client.search(q=query, type="track", limit=limit)

        if results is None:
            return []
        else:
            return results.get("tracks", {}).get("items", [])

    # Adds a verified track to the user's Spotify 'Liked Songs' library.
    def like_track(self, track_id: str) -> None:
        self.client.current_user_saved_tracks_add(tracks=[track_id])

    # Searches the authenticated user's playlists for a case-insensitive match.
    # If found, returns its playlist ID; otherwise creates a new private playlist.
    def get_or_create_playlist(self, user_id: str, playlist_name: str) -> str:
        clean_name = playlist_name.strip()
        if not clean_name:
            raise ValueError("Playlist name cannot be empty.")

        playlists = self.client.current_user_playlists(limit=50)
        if playlists:
            for item in playlists.get("items", []):
                if item.get("name", "").strip().lower() == clean_name.lower():
                    return item["id"]

        created = self.client._post(
            "me/playlists",
            payload={
                "name": clean_name,
                "public": False,
                "description": "Migrated from Apple Music via Nomad Music",
            },
        )
        if not created or "id" not in created:
            raise ConnectionError(f"Failed to create Spotify playlist '{clean_name}'.")
        return created["id"]

    # Fetches all track IDs currently inside the target Spotify playlist
    # to prevent duplicate entries on resumed or repeated migrations.
    def get_playlist_track_ids(self, playlist_id: str) -> set[str]:

        existing_ids: set[str] = set()
        results = self.client.playlist_items(
            playlist_id, fields="items(track(id)),next", limit=100
        )
        while results:
            for item in results.get("items", []):
                track = item.get("track")
                if track and track.get("id"):
                    existing_ids.add(track["id"])
            results = self.client.next(results) if results.get("next") else None
        return existing_ids

    # Appends a verified Spotify track ID to the target playlist.
    def add_track_to_playlist(self, playlist_id: str, track_id: str) -> None:

        self.client.playlist_add_items(playlist_id=playlist_id, items=[track_id])
