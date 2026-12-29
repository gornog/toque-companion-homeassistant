# <sub><img src="https://raw.githubusercontent.com/gornog/toque-companion-homeassistant/main/custom_components/toque_companion/brand/icon.png" width="36" alt="Toque Companion"></sub> Toque Companion for Home Assistant

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge&logo=homeassistantcommunitystore&logoColor=white)](https://github.com/hacs/default)
[![GitHub Release](https://img.shields.io/github/v/release/gornog/toque-companion-homeassistant?style=for-the-badge&logo=github)](https://github.com/gornog/toque-companion-homeassistant/releases/latest)
[![Validate](https://img.shields.io/github/actions/workflow/status/gornog/toque-companion-homeassistant/validate.yml?branch=main&label=Validate&style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/gornog/toque-companion-homeassistant/actions/workflows/validate.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.3%2B-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![Live Card Demo](https://img.shields.io/badge/Live%20Card%20Demo-GitHub%20Pages-FF8A3D.svg?style=for-the-badge&logo=githubpages&logoColor=white)](https://gornog.github.io/toque-companion-homeassistant/)
[![License](https://img.shields.io/github/license/gornog/toque-companion-homeassistant?style=for-the-badge)](LICENSE)

Custom Home Assistant integration for **stock official [Toque](https://github.com/Wuki60/MrCuisineVibeConnect) (v0.10.0+)** on the Lidl **Monsieur Cuisine Connect** (`SKMC 1100` / `SKMC 1200`) and **Monsieur Cuisine Smart**, using the official **Toque Compagnon v1** local HTTP API (`port 8088`).

*Français : intégration Home Assistant pour **Toque officiel (v0.10.0+)** utilisant l’API locale officielle **Toque Compagnon v1** (port `8088`). Surveillance complète en temps réel, 3 modes de contrôle (Lecture seule / Commandes sûres par défaut / Contrôle complet) et détection automatique du verrouillage lecture seule sur le robot - sans fork firmware, sans broker MQTT.*

---

## Why this integration?

Official Toque **0.10.0** introduced **Toque Compagnon** directly in the stock robot app (`Réglages › Téléphone › Appairer un téléphone`). This integration talks directly to that official API:

- **No custom firmware fork or MQTT broker required** - runs against stock official Toque `0.10.0+` (and supports automatic Wi-Fi discovery via `_toque._tcp` in `0.11.0+`, `0.12.0`/`0.13.0` fields `weightValid`, `heating`, `suspendedSession`, `job.ferment`, auto-naming to `Home Assistant`, robot-side read-only recognition, `0.14.0+` steaming preheat skip, conditional `if-idle` recipe send, `standby`/`speedLevel`/`rpm`/`mode`, and `0.16.0+` recipe photo/notes APIs).
- **Real-time local push** via a single bounded long-poll loop (`GET /api/state?since=<rev>&wait=20&replace=1`) + journal alerts (`GET /api/journal`).
- **Cryptographic robot identity proof (`POST /api/prove`)** verified in constant time (HMAC-SHA256) before sending the bearer token initially, after network errors, or when updating the robot IP. If proof fails, the token is never transmitted.
- **3-tier control modes + robot-side Read-only recognition**: choose **Read-only** (monitoring only), **Safe controls** (default: **Pause**, **Stop**, **Tare** only), or **Full controls** (adds **Resume**, **Dismiss ended job**, **Stop guided recipe**, **Skip preheat**, and HA actions for manual cooking, adjusting, waiting recipes, recipe notes/photos, and appearance). Every button and action strictly respects the robot's `state.can.*` flags, *Launch from phone* switch, and Toque `0.12.0+` robot-side *Read only* lock.
- **Full French and English UI** (`fr` / `en`) and **redacted diagnostics**.

### Toque Companion vs Built-in MQTT in Toque 0.17.0+

Toque `0.17.0` added an optional built-in **read-only MQTT publisher** (*Settings › Phone › Home Assistant*). Both work alongside each other, with different trade-offs:

| Feature | Toque Companion (this integration) | Built-in MQTT (Toque 0.17.0+) |
|---|---|---|
| MQTT broker required | **No** (direct local HTTP push) | Yes |
| Controls & HA actions | **3 tiers** (read-only / safe / full) + appearance, preheat skip, waiting recipes, notes & photos | Read-only only |
| Auto-discovery | Zeroconf (`_toque._tcp`) | MQTT Discovery |
| Cooking alert events | `event.<robot>_cooking` (journal alerts) | Not included |
| Recipe photo entity | **`image.<robot>_recipe_photo`** (via `GET /api/recipes/{id}/image`) | `image` entity (base64 JPEG) |

---

## Prerequisites

- A Monsieur Cuisine running **official Toque v0.10.0 or newer** (`protocol: 1` verified against `v0.10.0` - `v0.17.0`; mDNS `_toque._tcp` requires **v0.11.0+**, `weightValid`/`heating`/`suspendedSession`/read-only/auto-rename require **v0.12.0+**, `job.ferment`/deep sleep require **v0.13.0+**, `skip-preheat`/`waiting/if-idle`/`standby`/`speedLevel`/`rpm`/`mode` require **v0.14.0+**, and own-recipe photo/notes uploads require **v0.16.0+**).
- Home Assistant **2026.3.0+** (tested against Home Assistant OS `2026.11.2`).
- Robot and Home Assistant on the **same local network**.

---

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=gornog&repository=toque-companion-homeassistant&category=integration)

**Toque Companion** is listed in the default **Home Assistant Marketplace** (HA 2026.11+) and **HACS** (HA 2026.3 - 2026.10) catalog.

### Recommended - Home Assistant Marketplace (HA 2026.11+)

1. Open Home Assistant and go to **Settings › Marketplace** (`/marketplace`).
2. Search for **Toque Companion**.
3. Open **Toque Companion**, click **Install**, and confirm **Install**.
   On Home Assistant 2026.11+, the integration installs live (no restart required) and shows a **Set up** button.

   ![Toque Companion installed in Home Assistant Marketplace](docs/images/marketplace-installed.png)

### Recommended - Classic HACS (HA 2026.3 - 2026.10)

1. Open **HACS** in Home Assistant and search for **Toque Companion**.
2. Click **Download** to install the latest release.
3. **Restart Home Assistant**.

### Alternative - Custom repository

If **Toque Companion** does not appear in your catalog yet (or you want to install a fork or branch):

- **Marketplace (HA 2026.11+)**: Open **Settings › Marketplace**, click **Add from link** (or **⋮ › Custom repositories › Add from link**), paste `https://github.com/gornog/toque-companion-homeassistant`, click **Add**, then install **Toque Companion**.

  ![Add from a GitHub link in Home Assistant Marketplace](docs/images/marketplace-add-link.png)

- **Classic HACS (HA 2026.3 - 2026.10)**: Open **HACS › ⋮ › Custom repositories**, add `https://github.com/gornog/toque-companion-homeassistant` with category **Integration**, download **Toque Companion**, and **restart Home Assistant**.

### Manual installation

Copy `custom_components/toque_companion` into your Home Assistant `config/custom_components/` directory and restart Home Assistant.

---

## Pairing & Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=toque_companion)

> **Note:** Toque's Companion HTTP server (port `8088`) only listens while the pairing screen is open or at least one client is already paired. A refused connection before pairing is normal.

1. On the robot, open **Réglages › Téléphone › Appairer un téléphone** (*Settings › Phone › Pair a phone*).
   - The robot opens a temporary **6-digit code** (and QR code) valid for **2 minutes** (locked after 5 wrong attempts; up to 8 paired clients).
   - **Automatic discovery (Toque v0.11.0+)**: While pairing is open or a client is paired, Toque announces `_toque._tcp` on your Wi-Fi network. Home Assistant detects the robot automatically under **Settings › Devices & services** - just click **Configure** and enter the 6-digit code.
2. Or configure manually: click **Set up** from Marketplace (or **Settings › Devices & services › Add integration › Toque Companion**) and enter either:
   - The robot's **local IPv4 address**, port (`8088`), and **6-digit pairing code**, **or**
   - The full **QR pairing text** (`toque://pair?v=1&h=...&p=8088&s=...&r=...`).
   - **Control mode** (can be changed anytime via **Reconfigure**):
     - **Read-only**: exposes sensors and events only; no control buttons created and all commands blocked.
     - **Safe controls (default)**: exposes **Pause**, **Stop**, and **Tare scale** buttons plus the `set_appearance` action.
     - **Full controls**: adds **Resume**, **Dismiss ended job**, **Stop guided recipe**, and **Skip preheat** buttons plus Home Assistant actions (`start_manual_cooking`, `adjust_cooking`, `send_recipe`, `remove_waiting_recipe`, `set_recipe_notes`, `set_recipe_image`).

   ![Pair Toque Companion configuration dialog](docs/images/config-pair-dialog.png)

3. Click **Submit**. Home Assistant pairs as its own dedicated client, verifies the robot's HMAC-SHA256 identity proof (`POST /api/prove`), automatically names itself `"Home Assistant"` on Toque `0.12.0+`, and creates the device.

### Re-pairing, Control modes, Read-only lock & IP changes

- **Change Control mode**: Open the integration's **⋮ › Reconfigure** menu anytime to switch between **Read-only**, **Safe controls**, and **Full controls** without re-pairing.
- **Robot-side Read-only lock (Toque 0.12.0+)**: If you enable **Read only** on the robot touchscreen (*Settings › Phone*), Home Assistant recognizes it automatically (even during initial pairing): `binary_sensor.<robot>_read_only_on_robot` turns `on`, all control buttons become unavailable, and commands are blocked cleanly until controls are re-enabled on the robot.
- **Removed on the robot (`401`)**: Home Assistant automatically starts a **Reauthentication** flow to pair with a fresh 6-digit code.
- **Robot IP changed (DHCP)**: On Toque `0.11.0+`, `_toque._tcp` mDNS updates the IP automatically after verifying `POST /api/prove`; you can also update it manually via **Reconfigure** (also proof-checked before sending the token).
- **Deleting the integration**: Performs a best-effort `DELETE /api/phones/me` to free the slot on the robot (even when locked read-only).

---

## Entities

### Sensors

| Entity | Description | Notes |
|---|---|---|
| **Status** (`status`) | `idle`, `starting`, `running`, `paused`, `stopping`, `finished`, `aborted`, `fault` | Translated in FR & EN |
| **Temperature** (`temperature`) | Bowl temperature (°C) | `unknown` below 37 °C on Connect or when `tempKnown=false` on Smart |
| **Target temperature** (`target_temperature`) | Target temperature (°C) | |
| **Weight** (`weight`) | Scale reading (g) | `unknown` when Toque `0.12.0+` reports `weightValid=false` |
| **Speed level** (`speed_level`) | Active job speed level (`0`–`10`), falling back to `machine.speedLevel` (`0.14.0+`) | Attributes: `measured_speed_level`, `rpm` |
| **Blade speed** (`rpm`, disabled by default) | Measured blade speed in RPM (`0.14.0+`) | `unknown` during deep sleep |
| **Time remaining** (`remaining_time`) | Remaining program duration (s, displayed in min) | |
| **Estimated end** (`estimated_end`) | End timestamp while `job.counting` is true | Cleared when paused, preheating, or idle |
| **Program** (`job_label`) | Active or ended program title | Attributes: `kind`, `state`, `ferment`, `preheating`, `phase`, `reverse`, `accessory`, `pause_reason`, `end_reason` |
| **Current recipe** (`recipe`) | Guided recipe title (falls back to `suspendedSession` on Toque `0.12.0+`) | Attributes: `recipe_id`, `servings`, `step_count`, `waiting_for`, `suspended` |
| **Step** (`step_number`) | Current guided step (`n/N`) | Stays populated while `suspended=true` |
| **Current step** (`current_step`) | Step text (truncated to 255 chars; full text in unrecorded `text` attribute) | Includes `machine_summary`, weighing target, and `suspended` |
| **Waiting recipe** (`waiting_recipe`) | Recipe waiting on robot home screen | Attributes: `recipe_id`, `servings`, `step_count`, `total_minutes`, `has_image` |
| **Last activity** (`last_activity`) | Last finished activity title | Attributes: `kind`, `outcome`, `summary` |
| **Base link** (`link_state`, diagnostic) | `offline`, `arming`, `ready`, `lost` | Attributes: `label`, `standby` (deep sleep `0.14.0+`), `mode` (`HARDWARE`/`DEMO`/`TWIN`) |
| **Fault message** (`fault_message`, diagnostic) | Active latched fault text | Attribute: `code` |

### Binary sensors

- **Lid open** (`lid_open`), **Bowl present** (`bowl_present`), **Motor** (`motor`), **Heater** (`heater`, uses `machine.heating` on Toque `0.12.0+` with `heaterOn` attribute), **Hot contents** (`hot`, >= 60 °C), **Scale stable** (`scale_stable`), **Fault** (`fault`), **Turbo** (`turbo`, disabled by default), **Preheating** (`preheating`, steaming preheat `0.14.0+`), **Standby** (`standby`, diagnostic deep sleep `0.14.0+`), **Read-only on robot** (`read_only`, diagnostic).

### Image

- **Recipe photo** (`image.<device>_recipe_photo`) — fetches and caches the photo of the active guided recipe, suspended recipe, or waiting recipe via `GET /api/recipes/{id}/image` (attributes: `recipe_id`, `recipe_title`, `source`). Available in all control modes, including Read-only.

### Control buttons & Home Assistant Actions

**Safe controls (default):**

- **Pause** (`pause`) - `POST /api/machine/pause`
- **Stop** (`stop`) - `POST /api/machine/stop`
- **Tare scale** (`tare`) - `POST /api/machine/tare`
- **Action (`set_appearance`)** - `POST /api/robot/appearance` (changes accent color and/or theme when idle on Home screen)

**Full controls (opt-in via Setup or Reconfigure):**

- **Resume** (`resume`) - `POST /api/machine/resume`
- **Dismiss ended job** (`clear`) - `POST /api/machine/clear`
- **Stop guided recipe** (`stop_recipe`) - `POST /api/session/stop`
- **Skip preheat** (`skip_preheat`) - `POST /api/machine/skip-preheat` (Toque `0.14.0+`, available during steaming preheat)
- **Actions (`Developer Tools > Actions` / automations)**:
  - `toque_companion.start_manual_cooking` (requires robot *Launch from phone* switch; returns `standby` error during Connect deep sleep)
  - `toque_companion.adjust_cooking`
  - `toque_companion.send_recipe` (supports optional `only_if_idle: true` using `POST /api/waiting/if-idle` on Toque `0.14.0+`)
  - `toque_companion.remove_waiting_recipe`
  - `toque_companion.set_recipe_notes` (Toque `0.16.0+`, own recipes `perso-...`, plain text up to 2000 chars)
  - `toque_companion.set_recipe_image` (Toque `0.16.0+`, own recipes `perso-...`, base64 JPEG/PNG/WebP up to 4 MiB; immediately refreshes `image.<device>_recipe_photo`)

Each button's availability tracks robot read-only state and `state.can.<action>.allowed`. Refusals (`403 read_only`, `409`) and timeouts (`504 timeout` / `504 no_answer`) are surfaced cleanly without automatic retries.

### Events

- **Cooking** (`event.<device>_cooking`) — fed by `/api/journal?after=`: `waiting`, `step_end`, `job_end`, `pause`, `fault`, `temp_reached`. Historical alerts at startup and alerts older than 2 minutes are skipped.

---

## Dashboard example (Lovelace)

- **Try it live:** **[Interactive v0.4.0 Lovelace Card Showcase & YAML Generator](https://gornog.github.io/toque-companion-homeassistant/)** — simulate every v0.4.0 state (active guided recipe, steaming preheat, waiting recipe, deep sleep standby, read-only lock, idle), switch EN/FR & Safe/Full modes, customize your entity prefix, and copy or download the validated YAML for **both layouts**.

Ready-to-use interactive dashboard tiles are in [`examples/lovelace-dashboard-tile`](examples/lovelace-dashboard-tile): a vector Monsieur Cuisine Connect frame with a faithful Toque screen driven live by this integration's entities, plus tappable **Pause / Stop / Tare** (and conditional Full-mode **Resume / Clear / Skip preheat / Stop recipe / Remove waiting**) controls in English and French, with an entity-prefix generator and offline validator:

- **Layout A** (`toque-card.yaml` / `toque-card-fr.yaml`) — single `picture-elements` card with an embedded `image.<p>recipe_photo` thumbnail, 2-line step text, and mutually exclusive `Stop recipe` / `🔒 Read-only` slot (keeping the `Step X/Y` badge visible).
- **Layout B** (`toque-card-layout-b.yaml` / `toque-card-layout-b-fr.yaml`) — `vertical-stack` pairing the classic spacious `1024×600` screen with a conditional **4:3 Recipe Hero Drawer** (full step instructions, preheat banner, weighing target progress bar, metadata strip) and guarded action pills.

![Toque Companion dashboard tile](examples/lovelace-dashboard-tile/preview/live-preview.png)

---

## Security Disclosure

- **Plain HTTP on LAN**: Per Toque's upstream Companion v1 design, traffic on port `8088` is plain HTTP without TLS. The HMAC-SHA256 proof exchange (`POST /api/prove`) prevents Home Assistant from sending its bearer token to an imposter or reassigned IP, **but does not encrypt traffic against a passive LAN eavesdropper**. Keep the robot and Home Assistant on a trusted private LAN and never expose port `8088` to the internet.
- **Credential redaction**: `diagnostics.py` redacts tokens, phone IDs, and host addresses.

---

## Development & Testing

All protocol and integration logic can be tested locally without a physical robot:

1. **Unit & fake-server tests** (`tests/test_api.py`, `tests/test_config_flow.py`, `tests/test_integration.py`):
   ```bash
   pip install -r requirements_test.txt
   pytest -m "not simulator"
   ```
2. **Official PC simulator end-to-end tests** (`tests/test_simulator_e2e.py`):
   Runs against Wuki60's real Toque `v0.10.0` JVM Companion simulator (`./gradlew :core:companionDemo -PdemoArgs="--port 18088 --fast 5"`).

---

## Attribution & Related Projects

This project builds on and respects the work of the Toque community:

- **[Wuki60/MrCuisineVibeConnect](https://github.com/Wuki60/MrCuisineVibeConnect)** & **[Wuki60/ToqueCompagnon](https://github.com/Wuki60/ToqueCompagnon)** (MIT) — Authors of Toque, the official Companion v1 HTTP protocol (`docs/COMPANION.md`, PR #97), and the PC simulator.
- **[McSoda/toque-homeassistant](https://github.com/McSoda/toque-homeassistant)** (MIT) — Earlier Home Assistant integration targeting McSoda's fork HTTP/SSE API (`/api/v1`, port `8765`), which inspired the HACS/CI layout and French/English entity design conventions.
- **[oscarsanchezdm — PR #50](https://github.com/Wuki60/MrCuisineVibeConnect/pull/50)** — Upstream read-only MQTT Discovery publisher proposal for Toque.

---

## License

[MIT](LICENSE)
