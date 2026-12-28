# Windows setup

Use 64-bit Python 3.12, Node 24, Chrome and an NVIDIA driver with NVENC. No elevation or controller driver is required. Run `./Setup.ps1` once. It installs pinned Python packages into .venv, builds React with esbuild and downloads the ParaLLEl N64 core from the Libretro buildbot if missing. The nightly archive hash is pinned to the tested download. A changed nightly requires review. Keep the verified DLL in runtime for repeat builds.

Place an owned .z64, .v64 or .n64 file in Downloads, Documents, Desktop, OneDrive Desktop or Downloads, Games or ROMs under your user profile. Restart to rescan. ZIP files require local extraction. The original Mario Party cartridge is already in Downloads. Keep runtime/*.srm backed up before testing. The app writes saves every 30 seconds and at shutdown. Run one instance at a time.

Setup also installs the Dolphin libretro core and its Sys files. GameCube ISOs and GCMs are recognized by disc header. For a completed local ZIP or 7z containing a single disc, run `.\.venv\Scripts\python.exe import_game.py "C:\path\game.zip"`. This uses 7-Zip and stores the extracted disc under runtime/games. The original archive stays intact. Restart to rescan. Dolphin stores memory cards under runtime/gamecube/User/GC. Back up that folder with your N64 saves.

Use `./Start.ps1` after setup. Check runtime/worker.log for core startup issues. If playback fails, use Chrome with WebCodecs and H.264 support and click the page to enable audio. Background tabs can throttle polling. Use separate windows for local tests.
