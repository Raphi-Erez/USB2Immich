# USB2Immich

Python and Tkinter utility for Orange Pi and other small Linux boards. It uploads SD and USB media to Immich. **This repository is public.**

## Layout

- `main.py`: the whole application.
- `usb2immich_1.3_all.deb`: packaged release, including the Node.js setup for the Immich CLI.

## Rules

- Never commit API keys, server addresses, card UUIDs or real media names. API keys are stored in `~/.usb2immich_config.json`; do not read or print it.
- `.immich_history.json` lives on the SD card and prevents repeat uploads. Keep its format backward compatible.
- Preserve both duplicate checks: local history, then the Immich CLI fingerprint.
- Never delete or alter media on a card. The history file is the only thing the app writes there.
- Keep memory use low. The README promises under 50 MB on ARM boards.
- There are no automated tests. Test with a disposable folder and a non-production Immich account.
- Pushing here publishes. Ask first.
