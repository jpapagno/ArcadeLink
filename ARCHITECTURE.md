# Architecture

```text
React clients ── WebSocket ── FastAPI lobby and controls
      │                        │    │
      │ Controller snapshots   │    └── local library and host metrics
      └─────────────────── WebSocket media feeds
                             │    ▲
                  slot states│    │ shared H.264 and PCM
                             ▼    │
                       emulator worker
                      Retro adapter ── SRAM / Dolphin memory cards
                             │
                   ParaLLEl N64 or Dolphin + OpenGL
                             │
                  video → NVENC    audio → stereo PCM
```

The worker reads four independent virtual RetroPads through the libretro input callback. Native code runs in a child process. The adapter owns load, video, audio, polling and shutdown. Add a backend by registering its cartridge formats and implementing that interface with a matching pad translation and audio resampling. The scanner identifies N64 cartridges and GameCube discs by header. The worker loads the corresponding core, maps four controllers and converts Dolphin's 48 kHz stereo audio to the existing 32 kHz stream. Dolphin renders to a hidden OpenGL framebuffer. Only that surface is read back for NVENC.

One encoder serves up to four peers. Each peer has a bounded queue and waits for a keyframe after overflow. The browser decodes H.264 using WebCodecs and schedules PCM using Web Audio. The host runs on loopback port 8765. The optional guest gateway runs on loopback port 8766. A one-use ticket authorizes a separate binary media socket. The lobby socket carries input snapshots and sampled RTT acknowledgements. A single in-memory room assigns the first available slot and reserves disconnected players for 90 seconds. Closing the worker pipe requests save and unload.
