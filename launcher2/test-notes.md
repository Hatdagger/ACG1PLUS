New in 0.2.5.2:
- **VS split-screen works again on the title menu.** The game kept thinking a link cable was plugged in and offered VERSUS (LINK). The serial port now reports an idle status (`patches/psxrecomp/0002-sio1-idle-status.patch`). Value 0x85, checked against Phantasma's own code: the title's VS entry (menu module `0x8009E9D0`) opens split-screen when status bit 0x80 is set (or a second controller is plugged in), otherwise the link menu.

To test: UPDATES → TEST channel → install test-launcher-0.2.5.2, then UPDATE THE GAME (a rebuild, a few minutes). On the title screen VS should say plain VERSUS and open split-screen. If it still says LINK, tell me.

Everything else is as in 0.2.5.1 below.

**Test build, not a release.** Launcher 0.2.5.1: a small addition on top of 0.2.5 (SETTINGS) and 0.2.4 (UPDATES), built on GitHub by the "Launcher test release" workflow.

New in 0.2.5.1:
- **Play the game you have while the new one builds.** When the game is being built again (UPDATE THE GAME after an update), press **B** on "Preparing game" and choose **BACK TO THE MENU (KEEPS BUILDING)**. START GAME then plays your current game; the main menu says BUILDING THE NEW ONE...
- When the new game is ready, it **waits for you to close the game**, then swaps it in (a few seconds). Your settings, button layout, saves and installed mods stay.
- A note on the menu says when the build has finished (or stopped).

To test: from a 0.2.4 or 0.2.5 launcher, UPDATES → TEST channel → install test-launcher-0.2.5.1. Choose UPDATE THE GAME, then B → BACK TO THE MENU, and play while it builds. Close the game and check UPDATES says the game is up to date.

Files:
- `ACG1PLUS.exe`: Windows 10/11. "Windows protected your PC": More info → Run anyway.
- `ACG1PLUS`: Steam Deck / Linux. Mark it as a program (Properties → Permissions → "Is executable").
- `acg1plus-source-0.2.5.1.zip`: the source the launcher builds the game from (no game code).
- `manifest.json`, `SHA256SUMS.txt`: checksums.

Tested in the sandbox on Linux with a test disc: the old game ran through the whole rebuild, the swap waited for it to close, then the new game went in and started. Not yet on Windows or a real Deck.
