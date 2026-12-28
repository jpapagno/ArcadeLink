# Arcade Link

Windows multiplayer for local Nintendo 64 cartridges and GameCube discs. Launch from PowerShell with `./Start.ps1`. The host page opens automatically. Create a room, then open http://127.0.0.1:8765 in separate Chrome profiles for guests. Enter the room code and ready each player. Launch and click the page to enable audio. Use a current Chrome or Edge browser with WebCodecs. All gameplay uses WebSockets. For the separate guest gateway see [Quick Tunnel setup](HOSTING.md).

Use Enter for Start, X for A, C for B, Z for trigger, WASD for stick, arrows for D-pad, IJKL for C buttons and Q/E for shoulders. Select Keyboard mapping to change keys. Press a button on a standard gamepad to activate it. Each browser uses its first visible pad. For Mario Party select Depart for Adventure and 4P in the game.

For Mario Party 6, choose the GameCube entry. Press Enter to advance past the opening screens, then X to confirm a profile. The GameCube controls use X for A, C for B, F for X, V for Y, Z for Z, Q/E for L/R and IJKL for the C-stick. Use the standard controller minigames with the microphone disabled.

Stop before closing the server with Ctrl+C. See [setup](SETUP.md), [architecture](ARCHITECTURE.md), [testing](TESTING.md), [performance](PERFORMANCE.md), [security](SECURITY.md), and [future deployment](DEPLOYMENT.md).
