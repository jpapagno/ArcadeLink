# Hosting Arcade Link with friends

**Status** — Planning only. The current build runs locally. The owner must approve and attend the first external session. Keep the existing local mode as the default.

## Choose a route

| | Private Tailscale session | Browser-only website |
|---|---|---|
| Friends need | Tailscale installed and signed in, then a browser | Browser and approved login |
| Website | Private HTTPS link through Tailscale Serve | Public hostname with an identity gate |
| Gameplay | WebRTC over the private network | WebRTC through an authenticated TURN relay |
| Host | Windows PC runs the game and encoder | Same PC, plus an outbound web connector |
| Recommended use | First session with trusted friends | Later, when installation is a dealbreaker |

A random URL is easy to forward. Use a stable hostname, named identities and a short-lived room code. Keep host privileges local. The game and saves stay on the PC.

## Required development before either route

1. Add an explicit remote mode. Keep the local server on 127.0.0.1:8765 and preserve the original loopback-only ICE behavior by default. Add a separate loopback guest gateway with a fixed public origin and a guest-only permission boundary. Reject administrative actions on that gateway, even with a host token.
2. Update app.tsx to derive the WebSocket endpoint from the page origin and use WSS on HTTPS. In server.py validate the exact Host and Origin, authenticate the upgrade and bind the session to the approved identity. Enforce membership again on reconnect. Check revocation during active play and close both the socket and peer when access ends.
3. Change stream.py to support an explicit transport policy. Today it forces 127.0.0.1 and discards browser candidates. Allow only the approved private interface or relay candidates in the selected mode. Fail closed if the required route is unavailable. Keep STUN and public candidates disabled for the private route.
4. Add automated tests for denied identities, forged headers, expired invites, slot takeover, revocation and shutdown. Confirm local mode still works with the remote configuration absent. Review the diff together before any external test.

## Route A — Private Tailscale session

1. With the owner present, install Tailscale on the PC and each friend's device. Use individual accounts with MFA. Review any Windows elevation request before accepting it. Use a dedicated gaming tailnet where practical. Otherwise, share only the gaming PC with named recipients and check existing rules. Sharing a machine grants network reachability according to policy, so review every service on that device.
2. Choose a dedicated HTTPS hostname and enable MagicDNS and HTTPS. Use a neutral machine name because certificate names can appear in public transparency logs. Use Serve for the guest gateway. Keep Funnel disabled. Confirm the gateway trusts Serve identity headers only through its controlled proxy path. Treat ordinary local requests as untrusted and require an independent authenticated session.
3. Configure grants for the named players to reach only the gaming PC on TCP 443 and a small, fixed UDP range reserved for WebRTC. Implement and test that range in the ICE layer first. Remove overlapping broad grants. Verify that 8765, file sharing, remote desktop and unrelated services are unreachable by guests.
4. Bind the media sockets only to the PC's Tailscale address. Review any required Windows Firewall exception separately with the owner. Scope it to that interface, approved peers, process and port range. Leave router forwarding and UPnP disabled. Check the chosen ICE candidate pair before play.
5. After approval, start the guest gateway and Serve for that gateway. Send the private HTTPS link and room code to the invited players. Each player connects Tailscale, opens the link and joins. Check whether the route is direct or relayed with tailscale status. Measure actual latency before adding more players.

References — [Serve](https://tailscale.com/docs/features/tailscale-serve) · [Sharing](https://tailscale.com/docs/features/sharing) · [Grants](https://tailscale.com/docs/features/access-control/grants) · [Connection types](https://tailscale.com/docs/reference/connection-types) · [HTTPS names](https://tailscale.com/kb/1153/enabling-https)

## Domain options for browser-only play

- **Free temporary link** — Cloudflare Quick Tunnels provide a random trycloudflare.com address without buying a domain or creating an account. For an attended pilot, require cloudflared 2026.9.2 or newer and an explicit email allowlist using one --allowed-mail per friend. Each visitor enters an emailed PIN. Verify the login and WebSocket upgrade before using it. The address expires when the connector stops. Treat this as a testing option. The guest gateway must still enforce its own authentication and exact origin. A temporary public tunnel requires separate approval.
- **Stable link** — Reuse a domain you already control and add a subdomain such as play.example.com. If you need a new domain, search Cloudflare Registrar, compare the initial and renewal prices, enable MFA, register the name and verify the registrant email. Cloudflare Registrar uses Cloudflare DNS. For an existing domain, confirm DNS ownership and preserve existing records, especially email records, before any nameserver change. Use the named tunnel's published application route to associate the subdomain with the guest gateway. Avoid a public DNS record pointing at the home IP.
- **Relay budget** — Cloudflare lists standalone TURN at $0.05 per outbound GB. At the tested 5 Mbps, one remote viewer receives about 2.25 GB per hour of video. Three remote viewers cost roughly $0.34 per hour before audio, overhead and any additional relayed traffic. Verify pricing and usage limits before approval.

References — [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) · [Registration](https://developers.cloudflare.com/registrar/get-started/register-domain/) · [Tunnel setup](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/) · [TURN rates](https://developers.cloudflare.com/realtime/turn/)

## Route B — Browser-only website

This route requires separate approval for a public hostname and tunnel. A website proxy handles the page and signaling. The gameplay stream and controller channel need their own WebRTC path.

1. Choose a domain and a dedicated subdomain. Configure Cloudflare Access for exact approved accounts with MFA and short sessions before publishing any route. Require validated Access tokens on the guest gateway, including the correct issuer, audience, signature and expiry. Reject missing or invalid tokens.
2. After explicit approval, map a named Cloudflare Tunnel to the loopback guest gateway. Keep the host console local. Require HTTPS and WSS. Verify the origin has no direct public route. Test the WebSocket upgrade and reconnect with an expired login.
3. Use managed TURN with short-lived credentials issued only to authorized players. Keep the provider API secret on the server. Configure relay-only ICE on both ends, validate selected candidate pairs, cap usage and revoke allocations on shutdown. Test UDP first and TLS fallback separately. Review provider privacy, cost and latency.
4. Invite one player by website link. They authenticate, enter the room code and play in the browser. Test a second unapproved account and a forwarded link. Expand to four players only after the denial checks pass.

References — [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) · [Tunnel protocols](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/protocols/) · [Managed TURN](https://developers.cloudflare.com/realtime/turn/)

## First session and shutdown checklist

- [ ] Owner approves the exact route, identities, permissions and rollback plan. Back up runtime saves.
- [ ] Confirm the local host console works. Check listening addresses and the guest policy.
- [ ] Verify an uninvited account cannot join, a guest cannot launch or stop the game, and a forwarded room code alone grants no access.
- [ ] Check the selected WebRTC route, audio, input isolation, reconnects and latency with one guest, then four players.
- [ ] Revoke a test guest during play. Confirm their stream ends and their buttons release.
- [ ] Stop the game and verify the save. Close the room, stop the guest gateway and Serve or the approved connector, revoke invitations and temporary credentials, and remove any temporary rules.
- [ ] Confirm the link fails from a guest device, no remote media sockets remain, and the local launcher still works.

Stop immediately if a guest reaches the host console, a media socket binds to an unexpected interface, or access survives revocation. Return to local mode and review the logs.
