# Arcade Link Quick Tunnel pilot

**Local testing only so far.** The owner must approve and attend the first external session. The app never launches a tunnel itself. The default launcher opens only the host console on 127.0.0.1:8765. `Start.ps1 -Guests` adds a separate guest listener on 127.0.0.1:8766.

## How it works

One Quick Tunnel handles the site, lobby, controller inputs and gameplay. The browser uses one WebSocket for controls and another for H.264 video and PCM audio. No Cloudflare account, purchased domain, TURN service, virtual network client or router port is needed. Cloudflare terminates the encrypted browser connection and can inspect the media and input traffic. Only use this route if that trust model is acceptable.

## Code-only access

For a session without Cloudflare email authentication, stop the previous tunnel and close the previous room. Restart Arcade Link with `./Start.ps1 -Guests` after updating. Create a room, then run `./GuestAccess.ps1 -CodeOnly` for a preview. Only when approved and present, run `./GuestAccess.ps1 -CodeOnly -StartTunnel`. The public guest page is reachable to anyone with the URL. Arcade Link requires the shared room code or a private one-use link to join. Share credentials through a trusted channel. This mode does not verify identity through email. The normal launcher defaults to email protection.

Paste the new tunnel address into Guest invitations and click **Use address**. Use **Copy guest code** and **Copy guest address** to share the same code with everyone. Alternatively, use **Create one-use link** and **Copy one-use link** for individual invitations. Guests enter a display name and the shared code, then click Join room. A one-use link already contains its own credential. Refresh in the same tab to reconnect within 90 seconds. The shared code stays valid until room closure, expiration or **Remove guests**, which rotates the code and revokes guest sessions and links. Stop the tunnel at the end.

## First attended session

1. Run the local tests with `./Test.ps1 -Intervals 3` and verify both listeners close. Use a current Chrome or Edge browser with WebCodecs. Start with one friend. At the default 5 Mbps setting, allow roughly 6 Mbps of upload per viewer plus overhead.
2. Obtain a current Windows cloudflared binary from [Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). Verify the version with `cloudflared --version`. The email allowlist requires 2026.9.2 or newer. Review the [Quick Tunnel documentation](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/). No login is required for the tunnel itself.
3. Run `./Start.ps1 -Guests` and create a room locally. The guest service rejects requests until the host selects the exact tunnel hostname.
4. **Only with the owner's approval**, start the temporary tunnel in a second terminal. Edit guest-emails.txt in the repository root, one approved email per line. Blank lines and comments beginning with # are ignored. This file is excluded from Git. You can override the file with -Emails for one run. The first command previews the list locally. Only the second starts the tunnel. Restart the tunnel to change the list and generate new invitations for the new hostname. Never point this command at port 8765 or omit the allowlist.

   ```powershell
   ./GuestAccess.ps1
   ./GuestAccess.ps1 -StartTunnel
   ```

5. Paste the generated HTTPS trycloudflare.com address into **Guest invitations** on the local console. Click **Use address** and share the room code or create a one-use link for each guest. The fragment contains a secret. Friends open their link, enter their approved email on the Cloudflare page, then type the emailed one-time PIN into that page. In Arcade Link they enter a display name and click Join room. Click the page to enable audio. A refresh in the same tab can resume the session.
6. Confirm a second, unapproved account is blocked by Cloudflare. Confirm the plain site URL alone cannot join, a consumed invitation cannot be replayed and the guest cannot launch or stop the game. Verify media and control sockets both work through the email gate. Test simultaneous inputs, latency and audio before adding players.
7. Use **Remove guests** during play. Check that streams end, buttons release and old credentials fail. This removes all remote players and outstanding invites. Stop the game, close the room, stop cloudflared with Ctrl+C and then stop the application. Confirm the link fails, the save exists and neither port remains listening.

If any access check fails, stop the tunnel immediately. Quick Tunnels are intended for testing. The current implementation has only been exercised on loopback. Actual Cloudflare routing, email authentication and internet latency require the attended test.
