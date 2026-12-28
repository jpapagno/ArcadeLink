# Architecture

```text
React clients ── WebSocket ── FastAPI lobby and signaling
      │                        │    │
      │ WebRTC pad snapshots   │    └── local library and host metrics
      └─────────────────── aiortc peers
                             │    ▲
                  slot states│    │ shared H.264 and PCM
                             ▼    │
                       emulator worker
                      Retro adapter ── atomic SRAM
                             │
                   ParaLLEl N64 + Angrylion
                             │
                  video → NVENC    audio → Opus per peer
```

The worker reads four independent virtual RetroPads through the libretro input callback. Native code runs in a child process. The adapter owns load, video, audio, polling and shutdown. Add a backend by registering its cartridge formats and implementing that interface with a matching pad translation and audio resampling. Current discovery and worker selection support N64 only.

One encoder serves up to four peers. Each peer has a bounded queue and waits for a keyframe after overflow. The browser negotiates H.264 and Opus. A single in-memory room assigns the first available slot and reserves disconnected players for 90 seconds. Closing the worker pipe requests save and unload.
