# Performance

Historical WebRTC baseline. On the RTX 5080, 31 samples spaced ten seconds apart during a five-minute four-browser run averaged 60.065 FPS (59.8–60.2), 0.287 ms for NVENC submission, 0.366 ms for conversion and 8.155 ms from pipe submission to core polling (30 samples with input). Three uninterrupted viewers each decoded about 19,283 frames, and the reconnecting viewer decoded 18,143 after reconnecting. All reported zero lost video packets. The first viewer received 201 MB of video over about 321 seconds, approximately 5 Mbps.

The baseline is 960 × 720 at 60 Hz with a 5 Mbps target. The emulator renders in software and NVENC encodes once. P1, ultra-low latency, zero latency, no B frames and a one-second GOP prioritize responsiveness. The browser sends ordered WebSocket snapshots at a nominal 60 Hz. Sequence checks discard stale updates. Brief key taps are latched until the next poll.

Core Hz counts retro_run calls. Stream FPS counts output packets. Capture time measures frame conversion and scaling. Encode time measures the synchronous encoder call, including submission, and can understate hardware completion time. Input time measures host pipe submission to the next observed core input poll. These are one-second averages. RTT comes from sampled controller acknowledgements. The dashboard bitrate includes video and audio. Dropped frames count frames skipped while waiting for a keyframe. TCP retransmissions can delay playback. The 32 kHz stereo PCM adds 1.024 Mbps per viewer. CPU and GPU are machine-wide.

The 50 ms input-to-display goal requires an optical or synchronized event-to-frame test. These metrics cannot establish it. Fixed bitrate is used for shared encoding. Automatic adaptation and fairness delay remain future work.
