# Local testing

Run `./Test.ps1 -Intervals 30` with the server stopped. It runs four isolated Chrome contexts, joins a room, checks guest controls, launches, holds four distinct buttons, releases them, reconnects P3 and simulates 30 ms delay with about 10% random loss on outgoing controller messages. It checks decoded video and audio energy at ten-second intervals, stops and restarts, then compares save bytes. Use the dedicated test profile and back up saves first. Chrome test flags permit loopback and disable background throttling and autoplay restrictions.

A separate native core test used a temporary save and selected four human players on DK's Jungle Adventure. Simultaneous A presses on ports two and four stopped Luigi's and Yoshi's roulettes while Mario's and Peach's continued. The browser test checks port delivery separately.

A separate single-client Chrome run without the test flags connected and played 960-wide video. The packaged test passed with isolated saves, matching 296,960 bytes after restart. A wrong WebSocket origin returned 403 and a direct save URL returned 404. Windows logged a connection reset during browser teardown. The test completed and the listener closed.

Manual checks still needed include physical gamepad mappings, background tab behavior, simultaneous character movement in a minigame, audible playback, and restoring a saved board. Test loss on the media path separately from input loss. No external sessions were run.
