# --- MAIN WINDOW ---
# The main_window.py file contains the implementation for the main application window.
# It provides the user interface for interacting with the Spotify migration tool.

import os
import queue
import threading
import webbrowser
from pathlib import Path
import customtkinter as ctk
from PIL import Image
from tkinter import filedialog, messagebox

from src.config.settings import AppConfig
from src.utils.parsers import ParserContext, ScrapedCSVParser
from src.controllers.spotify_service import SpotifyService
from src.models.database import MigrationDatabase
from src.controllers.worker_thread import MigrationWorker

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("green")

BG_PRIMARY = "#121212"
BG_CARD = "#181818"
BG_SUBTLE = "#282828"
BG_SUBTLE_HOVER = "#3E3E3E"
SPOTIFY_GREEN = "#1DB954"
SPOTIFY_GREEN_HOVER = "#1ED760"
TEXT_PRIMARY = "#FFFFFF"
TEXT_MUTED = "#B3B3B3"


BOOKMARKLET_JS = (
    "javascript:(function(){let tracks=[];let seen=new Set();"
    "document.querySelectorAll('.songs-list-row,[class*=\"songs-list-row\"]').forEach(row=>{"
    "let t=row.querySelector('[data-testid=\"track-title\"]');"
    "let a=row.querySelector('.songs-list__col--secondary a,[class*=\"col--secondary\"] a');"
    "if(t&&a){let ts=t.innerText.trim(),as=a.innerText.trim();"
    "if(!seen.has(ts)){seen.add(ts);tracks.push({title:ts,artist:as})}}});"
    "if(tracks.length===0){alert('Nomad Music: No tracks found. Scroll down to load songs first!');return;}"
    'let csv="Track Name,Artist Name\\n"+tracks.map(e=>`"${e.title.replace(/"/g,\'""\')}","${e.artist.replace(/"/g,\'""\')}"`).join("\\n");'
    "let b=new Blob([csv],{type:'text/csv;charset=utf-8;'});let l=document.createElement('a');"
    "l.href=URL.createObjectURL(b);l.setAttribute('download','apple_music_library_clean.csv');"
    "document.body.appendChild(l);l.click();document.body.removeChild(l);})();"
)


# A separate GUI windows to keep instructions for using the application.
class HelpWindow(ctk.CTkToplevel):

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Nomad Music — User Guide & Setup Instructions")
        self.geometry("640x590")
        self.configure(fg_color=BG_PRIMARY)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        icon_path = AppConfig.get_resource_path(
            os.path.join("assets", "nomad_music.ico")
        )
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)

        title_lbl = ctk.CTkLabel(
            self,
            text="How to Migrate Your Apple Music Library",
            font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        title_lbl.pack(pady=(18, 10))

        guide_text = ctk.CTkTextbox(
            self,
            fg_color=BG_CARD,
            text_color=TEXT_PRIMARY,
            corner_radius=12,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            wrap="word",
        )
        guide_text.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        instructions = (
            "STEP 1: One-Click Bookmarklet Export (No DevTools Required)\n"
            "A. Click 'Copy Bookmarklet & Open Apple Music' below.\n"
            "B. Create a new bookmark in your browser bar (Ctrl+D / Cmd+D) and paste the "
            "copied code into the bookmark's URL field.\n"
            "C. Open your Apple Music Songs or Playlist page, scroll to the bottom so every "
            "song loads, and click your bookmark—'apple_music_library_clean.csv' will download!\n\n"
            "STEP 2: Connect Your Spotify Account (OAuth 2.0 PKCE)\n"
            "A. Click 'Connect Spotify Account' on the main screen to log in securely via your browser.\n"
            "B. Note: While the built-in app ID is in Spotify Development Mode (up to 25 allowlisted "
            "users), any external user can also paste their own free Spotify Client ID.\n\n"
            "STEP 3: Choose Ordering & Destination\n"
            "A. LIFO (Oldest First): Best for Apple Music Favorite Songs so your newest favorites "
            "appear at the top of Spotify.\n"
            "B. FIFO (Preserve Order): Best for copying an Apple Music playlist top-to-bottom."
        )
        guide_text.insert("1.0", instructions)
        guide_text.configure(state="disabled")

        copyright_frame = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12)
        copyright_frame.pack(fill="x", padx=20, pady=(0, 12))
        copyright_frame.grid_columnconfigure(0, weight=1)

        disclaimer_label = ctk.CTkLabel(
            copyright_frame,
            text=(
                "Powered by the Spotify Web API.\n"
                "Nomad Music is an independent open-source project and is not affiliated with,\n"
                "endorsed, or sponsored by Spotify AB or Apple Inc. (MIT License)"
            ),
            font=ctk.CTkFont(size=11),
            text_color="gray",
            justify="left",
            anchor="w",
        )
        disclaimer_label.grid(row=0, column=0, padx=(14, 10), pady=10, sticky="w")

        spotify_logo_path = AppConfig.get_resource_path(
            os.path.join("assets", "Spotify_Full_Logo_RGB_White.png")
        )
        if os.path.exists(spotify_logo_path):
            sp_img = Image.open(spotify_logo_path)
            sp_ctk = ctk.CTkImage(light_image=sp_img, dark_image=sp_img, size=(110, 30))
            ctk.CTkLabel(copyright_frame, image=sp_ctk, text="").grid(
                row=0, column=1, padx=(10, 14), pady=10, sticky="e"
            )

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(pady=(0, 16))

        ctk.CTkButton(
            btn_row,
            text="Copy Bookmarklet & Open Apple Music",
            height=36,
            corner_radius=18,
            fg_color=SPOTIFY_GREEN,
            hover_color=SPOTIFY_GREEN_HOVER,
            text_color="#000000",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.copy_and_launch,
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            btn_row,
            text="Close",
            width=110,
            height=36,
            corner_radius=18,
            fg_color=BG_SUBTLE,
            hover_color=BG_SUBTLE_HOVER,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.destroy,
        ).pack(side="left", padx=8)

    def copy_and_launch(self):
        self.clipboard_clear()
        self.clipboard_append(BOOKMARKLET_JS)
        webbrowser.open("https://music.apple.com")
        messagebox.showinfo(
            "Bookmarklet Copied!",
            "The scraper bookmarklet is copied to your clipboard.\n"
            "Paste it as the URL of a browser bookmark, open any Apple Music list, scroll down, and click it!",
        )


# Primary view for the GUI. This is built using CustomTkinter (thank you to those developers)!
class MainWindow(ctk.CTk):

    # Initializes the main application window, sets up the UI components, and starts the message queue polling.
    def __init__(self):
        super().__init__()
        self.title("Nomad Music")
        self.geometry("840x720")
        self.configure(fg_color=BG_PRIMARY)
        self.minsize(680, 620)
        self.resizable(True, True)
        self.configure(fg_color="#121212")

        icon_path = AppConfig.get_resource_path(
            os.path.join("assets", "nomad_music.ico")
        )
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)

        self.selected_file_path = ""
        self.msg_queue = queue.Queue()
        self.worker = None

        self.build_ui()
        self.auto_detect_downloads_csv()
        self.poll_queue()

    def build_ui(self):

        ui_font_bold = ctk.CTkFont(family="Segoe UI", size=12, weight="bold")
        btn_font_bold = ctk.CTkFont(family="Segoe UI", size=13, weight="bold")

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=25, pady=(18, 8))

        logo_path = AppConfig.get_resource_path(
            os.path.join("assets", "nomad_music_icon_128.png")
        )
        if os.path.exists(logo_path):
            pil_logo = Image.open(logo_path)
            ctk_logo = ctk.CTkImage(
                light_image=pil_logo, dark_image=pil_logo, size=(42, 42)
            )
            logo_label = ctk.CTkLabel(top_bar, image=ctk_logo, text="")
            logo_label.pack(side="left", padx=(0, 12))

        title_stack = ctk.CTkFrame(top_bar, fg_color="transparent")
        title_stack.pack(side="left")
        ctk.CTkLabel(
            title_stack,
            text="Nomad Music",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_stack,
            text="The Freedom To Listen — Apple Music to Spotify Migration",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=TEXT_MUTED,
        ).pack(anchor="w")

        # Help Button
        # References the HelpWindow class.
        help_btn = ctk.CTkButton(
            top_bar,
            text="Help / Quick Export",
            width=145,
            height=34,
            corner_radius=17,
            fg_color=BG_SUBTLE,
            hover_color=BG_SUBTLE_HOVER,
            text_color=TEXT_PRIMARY,
            font=ui_font_bold,
            command=self.open_help,
        )
        help_btn.pack(side="right", pady=5)

        # Spotify PKCE Connection Frame
        cred_frame = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12)
        cred_frame.pack(fill="x", padx=25, pady=8)
        cred_frame.grid_columnconfigure(1, weight=1)

        self.verify_btn = ctk.CTkButton(
            cred_frame,
            text="Connect Spotify Account",
            width=190,
            height=36,
            corner_radius=18,
            fg_color="#1DB954",
            hover_color="#1ED760",
            text_color="#000000",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.verify_credentials,
        )

        self.verify_btn.grid(row=0, column=0, padx=15, pady=(12, 6), sticky="w")

        self.conn_status_label = ctk.CTkLabel(
            cred_frame, text="Status: Not connected", text_color="gray"
        )
        self.conn_status_label.grid(row=0, column=1, padx=5, pady=(12, 6), sticky="w")

        spotify_icon_path = AppConfig.get_resource_path(
            os.path.join("assets", "Spotify_Primary_Logo_RGB_White.png")
        )

        if os.path.exists(spotify_icon_path):
            sp_img = Image.open(spotify_icon_path)
            sp_ctk = ctk.CTkImage(light_image=sp_img, dark_image=sp_img, size=(30, 30))
            ctk.CTkLabel(cred_frame, image=sp_ctk, text="").grid(
                row=0, column=2, padx=(10, 15), pady=(12, 6), sticky="e"
            )

        ctk.CTkLabel(
            cred_frame,
            text="API Client ID:",
            text_color="gray",
            font=ctk.CTkFont(size=12),
        ).grid(row=1, column=0, padx=(15, 10), pady=(2, 12), sticky="w")

        self.client_id_entry = ctk.CTkEntry(
            cred_frame,
            show="*",
            fg_color=BG_SUBTLE,
            border_color="#3E3E3E",
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        if (
            AppConfig.DEFAULT_CLIENT_ID
            and "YOUR_32_CHAR" not in AppConfig.DEFAULT_CLIENT_ID
        ):
            self.client_id_entry.insert(0, AppConfig.DEFAULT_CLIENT_ID)
        else:
            self.client_id_entry.configure(
                placeholder_text="Paste 32-character Spotify Client ID"
            )
        self.client_id_entry.grid(
            row=1, column=1, padx=(0, 8), pady=(2, 12), sticky="ew"
        )

        self.toggle_id_btn = ctk.CTkButton(
            cred_frame,
            text="Show",
            width=60,
            height=28,
            corner_radius=17,
            fg_color=BG_SUBTLE,
            hover_color=BG_SUBTLE_HOVER,
            text_color=TEXT_PRIMARY,
            font=ui_font_bold,
            command=self.toggle_client_id_visibility,
        )
        self.toggle_id_btn.grid(row=1, column=2, padx=(0, 15), pady=(2, 12))

        # File Selection & Report Export Frame
        file_frame = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12)
        file_frame.pack(fill="x", padx=25, pady=10)

        self.browse_btn = ctk.CTkButton(
            file_frame,
            text="Select Scraped CSV",
            corner_radius=17,
            fg_color=BG_SUBTLE,
            hover_color=BG_SUBTLE_HOVER,
            text_color=TEXT_PRIMARY,
            font=ui_font_bold,
            command=self.select_file,
        )
        self.browse_btn.pack(side="left", padx=15, pady=12)

        self.export_btn = ctk.CTkButton(
            file_frame,
            text="Export Sync Report",
            corner_radius=17,
            fg_color=BG_SUBTLE,
            hover_color=BG_SUBTLE_HOVER,
            text_color=TEXT_PRIMARY,
            font=ui_font_bold,
            width=150,
            command=self.export_report,
        )
        self.export_btn.pack(side="right", padx=15, pady=12)

        self.file_label = ctk.CTkLabel(
            file_frame, text="No file selected", text_color="gray"
        )
        self.file_label.pack(side="left", padx=10)

        # Track Ordering Mode Frame (LIFO Stack vs. FIFO Queue)
        order_frame = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12)
        order_frame.pack(fill="x", padx=25, pady=6)

        ctk.CTkLabel(order_frame, text="Processing Order:").pack(
            side="left", padx=(15, 10), pady=10
        )
        self.order_selector = ctk.CTkSegmentedButton(
            order_frame,
            values=["LIFO (Oldest First)", "FIFO (Preserve Order)"],
            selected_color=SPOTIFY_GREEN,
            selected_hover_color=SPOTIFY_GREEN_HOVER,
            text_color=TEXT_PRIMARY,
            font=ui_font_bold,
        )
        self.order_selector.set("LIFO (Oldest First)")
        self.order_selector.pack(side="left", padx=(0, 15), pady=10)

        # Spotify Playlist Destination Frame
        ctk.CTkLabel(order_frame, text="Destination:").pack(
            side="left", padx=(4, 6), pady=10
        )
        self.dest_menu = ctk.CTkOptionMenu(
            order_frame,
            values=["Liked Songs", "Spotify Playlist"],
            width=145,
            corner_radius=14,
            fg_color=BG_SUBTLE,
            button_color="#3E3E3E",
            button_hover_color="#535353",
            font=ui_font_bold,
            command=self.on_destination_change,
        )
        self.dest_menu.pack(side="left", padx=(0, 8), pady=10)

        self.playlist_entry = ctk.CTkEntry(
            order_frame,
            placeholder_text="Enter Spotify playlist name...",
            state="disabled",
            fg_color=BG_SUBTLE,
            border_color="#3E3E3E",
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.playlist_entry.pack(
            side="left", fill="x", expand=True, padx=(0, 15), pady=10
        )

        # Action Buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=25, pady=5)

        self.start_btn = ctk.CTkButton(
            btn_frame,
            text="Start Migration",
            command=self.start_migration,
            height=40,
            corner_radius=20,
            fg_color=SPOTIFY_GREEN,
            hover_color=SPOTIFY_GREEN_HOVER,
            text_color="#000000",
            font=btn_font_bold,
        )
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))

        self.cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancel",
            command=self.cancel_migration,
            width=140,
            height=40,
            corner_radius=20,
            fg_color="#E91429",
            hover_color="#B81020",
            text_color=TEXT_PRIMARY,
            font=btn_font_bold,
            state="disabled",
        )
        self.cancel_btn.pack(side="right")

        # Progress Bar
        self.progress_bar = ctk.CTkProgressBar(
            self,
            fg_color=BG_SUBTLE,
            progress_color=SPOTIFY_GREEN,
            height=8,
        )
        self.progress_bar.pack(fill="x", padx=25, pady=(15, 5))
        self.progress_bar.set(0)

        # Live Log Output Console
        self.log_box = ctk.CTkTextbox(
            self,
            height=210,
            fg_color=BG_CARD,
            text_color=TEXT_PRIMARY,
            corner_radius=12,
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self.log_box.pack(fill="both", expand=True, padx=25, pady=(8, 20))
        self.append_log(
            "Ready. Click 'Connect Spotify Account' to sign in, or 'Help / Quick Export' for CSV setup."
        )

    def toggle_client_id_visibility(self):
        if self.client_id_entry.cget("show") == "*":
            self.client_id_entry.configure(show="")
            self.toggle_id_btn.configure(text="Hide")
        else:
            self.client_id_entry.configure(show="*")
            self.toggle_id_btn.configure(text="Show")

    # Provides the pop-up dialog box for a user to select a CSV file to upload into the application.
    def select_file(self):
        path = filedialog.askopenfilename(
            title="Select Apple Music CSV", filetypes=[("CSV Files", "*.csv")]
        )
        if path:
            self.selected_file_path = path
            self.file_label.configure(text=path.split("/")[-1], text_color="white")
            self.append_log(f"Selected file: {path}")

    # Detect if the correct file already exists in the user's local download folder.
    def auto_detect_downloads_csv(self):

        default_csv = Path.home() / "Downloads" / "apple_music_library_clean.csv"

        if default_csv.exists():
            self.selected_file_path = str(default_csv)
            self.file_label.configure(
                text="apple_music_library_clean.csv (Auto-detected)",
                text_color="#2eb82e",
            )
            self.append_log(f"Auto-detected exported CSV in Downloads: {default_csv}")

    # Callback method in response to a Spotify playlist destination change.
    def on_destination_change(self, choice: str):
        if choice == "Spotify Playlist":
            self.playlist_entry.configure(state="normal")
        else:
            self.playlist_entry.delete(0, "end")
            self.playlist_entry.configure(state="disabled")

    # Starts the migration process by validating inputs, parsing the CSV file *(more files to come)*, and launching the background worker thread.
    def start_migration(self):
        client_id = self.client_id_entry.get().strip()

        # Validates that the Spotify Client ID is provided before proceeding with the migration process.
        if not client_id:
            messagebox.showwarning(
                "Missing Credentials",
                "Please enter your Spotify Client ID.",
            )
            return

        # Validates that a CSV file has been selected before proceeding with the migration process.
        if not self.selected_file_path:
            messagebox.showwarning(
                "Missing File", "Please select your scraped Apple Music CSV file first."
            )
            return

        try:
            parser = ParserContext(ScrapedCSVParser())
            tracks = parser.execute_strategy(self.selected_file_path)
        except Exception as e:
            messagebox.showerror("File Parse Error", str(e))
            return

        # Validates that the parsed CSV file contains valid track data before proceeding with the migration process.
        if not tracks:
            messagebox.showinfo(
                "Empty File", "No valid tracks were found in the selected CSV."
            )
            return

        target_playlist = None
        if self.dest_menu.get() == "Spotify Playlist":
            target_playlist = self.playlist_entry.get().strip()
            if not target_playlist:
                messagebox.showwarning(
                    "Missing Playlist Name",
                    "Please enter a name for the destination Spotify playlist.",
                )
                return

        # Locks the UI controls during background execution, while allowing a cancel command to be given from the user.
        self.verify_btn.configure(state="disabled")
        self.start_btn.configure(state="disabled")
        self.browse_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.log_box.delete("1.0", "end")

        order_mode = "LIFO" if self.order_selector.get().startswith("LIFO") else "FIFO"
        self.worker = MigrationWorker(
            tracks,
            client_id,
            self.msg_queue,
            order_mode=order_mode,
            target_playlist=target_playlist,
        )
        self.worker.start()

    # Cancels the ongoing migration process by signaling the background thread to stop and disabling the cancel button.
    def cancel_migration(self):
        if self.worker and self.worker.is_alive():
            self.worker.stop()
            self.cancel_btn.configure(state="disabled")

    # Verifies the Spotify API credentials and connection in a separate thread to avoid blocking the main UI thread.
    def verify_credentials(self):
        client_id = self.client_id_entry.get().strip()
        if not client_id:
            messagebox.showwarning(
                "Missing Client ID", "Please enter your Spotify Client ID first."
            )
            return

        self.verify_btn.configure(state="disabled")
        self.conn_status_label.configure(
            text="Status: Waiting for browser login...", text_color="#e6b800"
        )
        self.append_log("Initiating Spotify OAuth 2.0 PKCE handshake...")

        # Begins a separate thread to verify Spotify credentials without blocking the main UI thread.
        def _check_task():
            try:
                service = SpotifyService(client_id)
                user_id, display_name = service.verify_connection()
                self.msg_queue.put(("CONN_OK", (user_id, display_name)))
            except Exception as err:
                self.msg_queue.put(("CONN_ERR", str(err)))

        threading.Thread(target=_check_task, daemon=True).start()

    # Checks the thread-safe queue every 100ms to update the GUI safely.
    def poll_queue(self):
        try:
            while True:
                msg_type, payload = self.msg_queue.get_nowait()
                if msg_type == "LOG":
                    self.append_log(payload)

                elif msg_type == "PROGRESS":
                    self.progress_bar.set(payload)

                # Updates the Status Connection label with a success message in green text.
                elif msg_type == "CONN_OK":
                    user_id, display_name = payload
                    self.verify_btn.configure(state="normal")
                    self.conn_status_label.configure(
                        text=f"Status: Connected ({display_name})",
                        text_color=SPOTIFY_GREEN,
                    )
                    self.append_log(
                        f"✅ Connection verified! Authenticated as Spotify user: {display_name} ({user_id})"
                    )

                # Updates the Status Connection label with an error message in red text.
                elif msg_type == "CONN_ERR":
                    self.verify_btn.configure(state="normal")
                    self.conn_status_label.configure(
                        text="Status: Connection failed", text_color="#ff4d4d"
                    )
                    self.append_log(f"🚨 Verification failed: {payload}")

                elif msg_type == "DONE":
                    self.verify_btn.configure(state="normal")
                    self.start_btn.configure(state="normal")
                    self.browse_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
        except queue.Empty:
            pass
        finally:
            self.after(100, self.poll_queue)

    def export_report(self):
        save_path = filedialog.asksaveasfilename(
            title="Save Sync Audit Report",
            defaultextension=".csv",
            initialfile="nomad_music_sync_report.csv",
            filetypes=[("CSV Files", "*.csv")],
        )
        if not save_path:
            return
        try:
            db = MigrationDatabase()
            row_count = db.export_audit_report_csv(save_path)
            self.append_log(
                f"📊 Exported {row_count} database audit records to: {save_path}"
            )
            messagebox.showinfo(
                "Export Complete",
                f"Successfully exported {row_count} sync records to CSV.",
            )
        except Exception as err:
            messagebox.showerror(
                "Export Error", f"Failed to export database report: {err}"
            )

    # Appends a log message to the live output console and scrolls to the end.
    def append_log(self, text: str):
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    # Added for HelpWindow
    def open_help(self):
        HelpWindow(self)
