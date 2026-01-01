# USB2Immich (Jerusalem Edition)

A lightweight, hardware-aware sync utility designed for the Orange Pi and other SBCs to bridge the gap between physical SD cards and an Immich server.

I built this because the standard web/mobile upload flow isn't ideal when you're dealing with 64GB+ camera cards from a DSLR or GoPro. This tool allows for a "plug and forget" workflow where the hardware does the heavy lifting.

### The "Jerusalem Edition" Logic
Unlike generic sync scripts, this version is optimized for multi-user households and limited hardware:
* **Hardware UUID Tracking:** Each card is identified by its unique hardware ID. You can assign specific cards to different Immich users (via API keys) or target specific albums.
* **Local History Buffering:** It writes a `.immich_history.json` directly to the **SD card**. This ensures that even if you wipe your Orange Pi or move the card to a different device, it won't attempt to re-upload thousands of duplicates.
* **SBC Optimized:** The UI is built on a modernized, dark-mode Tkinter implementation that remains stable on ARM-based display drivers and uses less than 50MB of RAM.



---

### Core Functionality
* **Smart Scanning:** Checks for new files using `os.stat` metadata (fast) before hitting the network.
* **Multi-User Support:** Override the global API key for specific cards in the "Manage Cards" tab.
* **Format Control:** Toggle support for RAW files (`.arw`, `.cr2`, `.dng`) or high-bitrate video per-card or globally.
* **Collision Handling:** Uses a two-layer duplicate check (Local History + Immich CLI fingerprinting).

### Installation
The included `.deb` package handles the messy parts, including the Node.js environment.
