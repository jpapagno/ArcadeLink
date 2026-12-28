# Future hosting review

Keep the current loopback configuration until the owner approves an attended review. No external deployment is configured.

1. Choose a private authenticated overlay with explicit member ACLs or a reviewed HTTPS gateway. Prefer the private network for friends. Verify every invited device and plan revocation.
2. Require TLS and WSS with a trusted certificate, a strict origin allowlist, user identities, short-lived room grants and separate administrator authorization. Replace the fragment capability and rate-limit by identity and source.
3. Design an explicit media transport policy. A reverse proxy for HTTPS alone cannot carry WebRTC UDP. For an overlay, restrict candidate addresses to approved interfaces. For NAT traversal, evaluate STUN and authenticated TURN with short-lived credentials, relay quotas and restricted destinations. Test relay-only privacy and measure latency.
4. Review Windows Firewall scope with the owner. Restrict approved interfaces, sources and ports. Keep router forwarding and UPnP off. Confirm that other interfaces reject connections. Audit logs for secrets and file paths.
5. Run the emulator under a restricted account with isolated saves and read-only cartridge access. Review dependencies, resource limits, disconnect handling, backups and recovery.
6. Test an invited account and revoked account with the owner present. Inspect packet destinations, slot isolation, latency and bandwidth. Verify shutdown removes all listeners and revokes session credentials.
