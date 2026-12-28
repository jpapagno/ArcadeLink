# Local security

The HTTP and WebSocket listener uses 127.0.0.1:8765. The server checks the peer address, Host and WebSocket Origin. The optional guest gateway uses 127.0.0.1:8766 and requires an exact approved hostname and Origin. Only the local host can create guest invitations. A guest needs a one-use invitation or a valid guest reconnect token. The media ticket works once on the same gateway. Guest access cannot grant host privileges.

The host capability is random per process and passed through the URL fragment. The browser removes it from the address bar and stores it in sessionStorage. Protect the host tab and avoid duplicating it. Room codes have 40 random bits. Reconnect tokens have 256 random bits. Rooms expire after four hours. The server resolves the controller slot from the authenticated connection. Stale sequences, malformed axes and oversized snapshots are discarded. Inputs expire after inactivity. Lobby and controller rates are limited per connection.

The HTTP routes serve only three named files. The worker accepts a discovered game ID and validated settings through a fixed executable and argument list. No shell or file upload is exposed. Keep the project and ROM folders trusted. Native cores process untrusted binary formats with the user's privileges. Use only trusted cartridges. The test harness writes a temporary host URL under runtime.

This prototype assumes a trusted local machine. Per-connection throttling cannot prevent distributed abuse. The application trusts the local computer. The optional Quick Tunnel terminates HTTPS and WSS at Cloudflare, which can inspect gameplay and controls. Require the email allowlist and one-use invite together. The app does not independently verify the email identity. There is no native sandbox.
