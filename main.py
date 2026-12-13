# --- MAIN ---
# The main.py file is the entry point of the application.
# It imports necessary packages and modules, initializes the application, and starts the main loop.

import ctypes
import sys
from src.views.main_window import MainWindow

# The main function initializes the MainWindow class and starts the application's main event loop.
def main():

    # Inform Windows the application is independent so it uses the custom Nomad Music logo I created.
    if sys.platform == "win32":
        # Version information is added here for my own use when developing and maintaining tha application.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NomadMusic.Migrator.App.1.0")
    app = MainWindow()
    app.mainloop()

# If this script is run directly, the main function is called to start the application.
if __name__ == "__main__":
    main()