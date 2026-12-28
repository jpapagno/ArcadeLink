# Local security

The HTTP and WebSocket listener uses 127.0.0.1:8765. The server checks the peer address, Host and WebSocket Origin. The pinned aioice address override binds UDP only to 127.0.0.1. ICE servers are empty and browser-supplied candidates are removed before negotiation. WebRTC encrypts media and controller traffic. Browser ICE gathering remains browser-controlled.

The host capability is random per process and passed through the URL fragment. The browser removes it from the address bar and stores it in sessionStorage. Protect the host tab and avoid duplicating it. Room codes have 40 random bits. Reconnect tokens have 256 random bits. Rooms expire after four hours. The server resolves the controller slot from the authenticated connection. Stale sequences, malformed axes and oversized snapshots are discarded. Inputs expire after inactivity. Lobby and controller rates are limited per connection.

The HTTP routes serve only three named files. The worker accepts a discovered game ID and validated settings through a fixed executable and argument list. No shell or file upload is exposed. Keep the project and ROM folders trusted. Native cores process untrusted binary formats with the user's privileges. Use only trusted cartridges. The test harness writes a temporary host URL under runtime.

This prototype assumes a trusted local machine. Per-connection throttling cannot prevent distributed abuse. The ICE override depends on pinned internals. There is no account authentication, TLS termination, native sandbox or remote access switch.
