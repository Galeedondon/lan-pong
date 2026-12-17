# Release verification

- 5 deterministic physics/protocol tests pass, including timed swing contact, missing/early swing misses, cooldown, first-to-three scoring and HMAC verification.
- Installer checked in a temporary HOME with --no-start: fresh configuration, 0600 permissions and settings preserved on update.
- Game previews render using the actual production view.py renderer.
- Local practice and paired networking were exercised in the development installation. Packaging did not open any peer UI or game.
- This source release has not been freshly installed on every Ubuntu version; X11 is the supported desktop target.
