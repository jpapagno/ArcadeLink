# Local testing

For Mario Party 6 run `./Test.ps1 -GameCube -Intervals 1`. Tests use a separate Dolphin profile in runtime/test-saves. The GameCube run confirmed four browser inputs, video, audio, reconnect, guest removal and 2× speed. A separate emulator run created a profile and verified it reappeared at file selection on restart. The browser test compares the existing .gci save when present. The GameCube microphone and physical gamepads were outside this test.

Run `./Test.ps1 -Intervals 30` with the server stopped. It runs four isolated Chrome contexts, joins a room through the separate guest port, rejects a replayed invitation, checks guest controls, launches, holds four distinct buttons, releases them, reconnects P3 and simulates 30 ms delay with about 10% random loss on outgoing controller messages. It adds 30 ms of media delay and occasional 100 ms stalls to guest playback, checks decoded video and audio energy at ten-second intervals, stops and restarts, revokes guests while a button is held, then compares save bytes. The impairment is simulated at the browser message layer. Use the dedicated test profile and back up saves first. Chrome test flags disable background throttling and autoplay restrictions.

A separate native core test used a temporary save and selected four human players on DK's Jungle Adventure. Simultaneous A presses on ports two and four stopped Luigi's and Yoshi's roulettes while Mario's and Peach's continued. The browser test checks port delivery separately.

In the earlier WebRTC version, a separate single-client Chrome run without the test flags connected and played 960-wide video. The packaged test passed with isolated saves, matching 296,960 bytes after restart. A wrong WebSocket origin returned 403 and a direct save URL returned 404. Windows logged a connection reset during browser teardown. The test completed and the listener closed.

Manual checks still needed include physical gamepad mappings, background tab behavior, simultaneous character movement in a minigame, audible playback, and restoring a saved board. Test actual network loss separately from simulated browser stalls. No external sessions were run.
