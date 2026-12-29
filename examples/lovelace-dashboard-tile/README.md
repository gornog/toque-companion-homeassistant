# Toque Companion — Interactive Monsieur Cuisine Connect Dashboard Tile (v0.4.0 Layouts A & B)

A ready-to-use, 100% vector Home Assistant Lovelace card package for **[Toque Companion](https://github.com/gornog/toque-companion-homeassistant)** and **[Toque](https://github.com/Wuki60/MrCuisineVibeConnect)** on the **Silvercrest Monsieur Cuisine Connect (SKMC 1100 / 1200)**.

> **Try it live:** **[Interactive v0.4.0 Lovelace Card Showcase & YAML Generator](https://gornog.github.io/toque-companion-homeassistant/)** — preview every simulated state (active guided recipe, steaming preheat, waiting recipe, deep sleep standby, read-only lock, idle) across both **Layout A** and **Layout B**, customize your entity prefix, and copy or download the validated EN/FR YAML.
>
> **Example only.** This tile is a community example of how to build an interactive dashboard on top of the `toque_companion` entities. It is not part of the integration itself and needs `custom:button-card` from the Marketplace/HACS. Verified with `tools/validate_card.py` against all `v0.4.0` entities and states.

![Toque Companion Dashboard Tile](preview/live-preview.png)

## Highlights

- **Two Layouts (EN & FR Ready)**:
  - **Layout A (`toque-card.yaml` / `toque-card-fr.yaml`)** — single `picture-elements` card (`1200×920`) expanding the bottom-left context box to embed `image.<p>recipe_photo`, 2-line step text, metadata chips, and the mutually exclusive `Stop recipe` / `🔒 Read-only` slot (while always preserving the top-right `Step X/Y` badge).
  - **Layout B (`toque-card-layout-b.yaml` / `toque-card-layout-b-fr.yaml`)** — `vertical-stack` pairing the classic spacious `1024×600` screen (with `Step X/Y` top-right and `🔒 Read-only` bottom-right of the compact context bar when locked) with a conditional **4:3 Recipe Hero Drawer** (full step instructions, steaming preheat banner, weighing target progress bar, metadata strip) and guarded conditional Full-mode action pills (**Skip preheat**, **Stop recipe**, **Remove waiting**).
- **Crisp Native Vector Hardware Frame** (`www/toque/monsieur-cuisine-connect-frame.svg`, `1200×920`): Lightweight, Retina-sharp SVG frame with brushed stainless-steel bowl detail, slim white console bezel, and centered brushed-silver rotary dial with glowing halo ring.
- **Faithful Toque v0.14–v0.17 Screen**: Uses Toque's official `Ui.kt` palette (`#16294A → #0D1A31 → #070E1B`, `#131D2E`, `#FF8A3D`, `#5CC8FF`, `#3DDC97`, `#FFC14D`, `#FF5A5F`), 270° `TempRing` arc with target tick, 10 RPM speed bars + live measured RPM readout, scale weight + stability (`—` / unavailable in deep sleep), top-bar `Standby` chip and `HARDWARE`/`DEMO` mode tag, and **steaming preheat badge**.
- **30 Core Entities + 4 Optional Full-Mode Controls**: Safe-mode **Pause**, **Stop**, and **Tare** buttons are always shown (auto-dimmed when `unavailable`). In **Full controls** mode, **Resume** (overlays Pause when paused), **Clear** (overlays Stop when ended), **Skip preheat** (bottom of TIME card during steaming preheat), and **Stop recipe** (bottom-right slot of Layout A or Hero Drawer action row in Layout B) appear automatically when allowed by the robot and stay click-through (`display: none; pointer-events: none`) or conditionally hidden when locked read-only.
- **Minimal Dependencies**: Uses Home Assistant's built-in `picture-elements`, `vertical-stack`, `horizontal-stack`, and `conditional` cards plus **`custom:button-card`** (from HACS). No `card-mod` required.
- **Prefix Generator**: `tools/generate_card.py` supports `--layout A|B`, `--lang en|fr`, `--prefix`, and `--asset-base`.

---

## Quick Start (Manual Install)

1. **Install prerequisites**:
   - Install and configure the **`toque_companion`** integration (`v0.4.0+`) in Home Assistant.
   - Install **`button-card`** (`custom:button-card`) via HACS.
2. **Copy the two SVG assets** from `www/toque/` to `/config/www/toque/` on your Home Assistant server:
   - `/config/www/toque/monsieur-cuisine-connect-frame.svg`
   - `/config/www/toque/touch-target.svg`
3. **Check your entity prefix** in **Developer Tools → States**:
   - Example: if your status sensor is `sensor.monsieur_cuisine_connect_status`, your prefix is `monsieur_cuisine_connect_` (the default in the bundled YAML files).
   - You can customize it right inside the **[interactive GitHub Pages showcase](https://gornog.github.io/toque-companion-homeassistant/)** or run:
     ```bash
     python tools/generate_card.py --layout A --prefix my_area_monsieur_cuisine_connect_ --lang en --out my-toque-card.yaml
     python tools/generate_card.py --layout B --prefix my_area_monsieur_cuisine_connect_ --lang en --out my-toque-card-layout-b.yaml
     ```
4. **Add to your dashboard**:
   - Edit your view → **Add card** → **Manual** → paste the contents of `toque-card.yaml` / `toque-card-layout-b.yaml` (or French `-fr` equivalents / your generated file).
   - **Recommended layout**: In Home Assistant **Sections** views (`max_columns: 3`), place this card inside a **2-column section** (`column_span: 2`) so the `Pause`, `Stop`, `Tare`, and recipe preview stay large and touch-friendly on desktop and wall tablets.
5. **Hard-refresh your browser** (`Ctrl+Shift+R`) if `/local/toque/...` SVGs do not appear immediately.

---

## Package Contents

| Path | Description |
| --- | --- |
| `toque-card.yaml` | Standalone English Lovelace card (`prefix: monsieur_cuisine_connect_`, **Layout A**) |
| `toque-card-fr.yaml` | Standalone French Lovelace card (`prefix: monsieur_cuisine_connect_`, **Layout A**) |
| `toque-card-layout-b.yaml` | Standalone English Lovelace `vertical-stack` card with Hero Drawer (**Layout B**) |
| `toque-card-layout-b-fr.yaml` | Standalone French Lovelace `vertical-stack` card with Hero Drawer (**Layout B**) |
| `www/toque/monsieur-cuisine-connect-frame.svg` | Native `1200×920` vector hardware frame |
| `www/toque/touch-target.svg` | Transparent `100×100` hit-target SVG for `more-info` regions |
| `tools/generate_card.py` | CLI generator supporting `--layout (A\|B)`, `--prefix`, `--lang (en\|fr)`, and `--asset-base` |
| `tools/validate_card.py` | Offline YAML, SVG XML, and Node.js state/drawer/button test suite for all 4 cards |
| `AGENTS.md` | Step-by-step installation and customization instructions for AI coding agents |
| `preview/` | Sample Layout A idle and running screen SVGs (plus live card screenshot) |

---

## Integrated `toque_companion` Entities (30 Core + 4 Optional Full-Mode Buttons)

Replace `<p>` with your device prefix (default `monsieur_cuisine_connect_`):

| Domain | Entities | Screen Location |
| --- | --- | --- |
| `sensor` (15) | `<p>status`, `<p>base_link` (`label`, `standby`, `mode`), `<p>temperature`, `<p>target_temperature`, `<p>speed_level` (`measured_speed_level`, `rpm`), `<p>time_remaining`, `<p>estimated_end`, `<p>weight`, `<p>program` (`preheating`, `ferment`), `<p>current_recipe` (`suspended`), `<p>step`, `<p>current_step`, `<p>waiting_recipe` (`servings`, `step_count`, `total_minutes`, `has_image`), `<p>last_activity`, `<p>fault_message` | TopBar, Time/Temp/Speed cards, `TempRing` + RPM readout, Scale, expanded Recipe preview card, Fault banner |
| `binary_sensor` (10) | `<p>lid_open`, `<p>bowl_present`, `<p>motor`, `<p>heater`, `<p>hot_contents`, `<p>scale_stable`, `<p>fault`, `<p>preheating`, `<p>standby`, `<p>read_only_on_robot` | TopBar chips (`Standby`), card borders (`PREHEAT → 95°C`), Scale stability, bottom status pills, bottom-right `🔒 Read-only` slot (keeps step badge visible) |
| `image` (1) | `<p>recipe_photo` | Rounded thumbnail in the expanded bottom-left Recipe preview card (falls back to chef-hat silhouette if missing/404) |
| `button` (3 core) | `<p>pause`, `<p>stop`, `<p>tare_scale` | Bottom-right interactive dock (`button.press` on tap, `more-info` on hold) |
| `button` (4 optional Full-mode) | `<p>resume`, `<p>dismiss_ended_job`, `<p>skip_preheat`, `<p>stop_guided_recipe` | Contextual overlays hidden (`display: none; pointer-events: none`) when absent, `unavailable`, or robot-locked read-only |
| `event` (1) | `<p>cooking` | Context badge fallback when idle |

> **Note**: `binary_sensor.<p>turbo` and `sensor.<p>blade_speed` (`rpm`) are disabled by default in `toque_companion` and are intentionally not required (the card reads `rpm` directly from `sensor.<p>speed_level` attributes).

---

## Offline Validation

Requires Python 3 (`pyyaml`) and Node.js on `PATH`:

```bash
python tools/validate_card.py
```

Checks YAML structure, SVG XML validity, presence of all 30 core entities and 4 optional Full-mode buttons, click-through `pointer-events: none` safety on conditional overlays, and evaluates the JS/SVG templates across idle, running with RPM, short `s` duration, paused with lid open, guided recipe with photo & XML-special characters, guided recipe under read-only lock (asserting step badge stays visible alongside the read-only pill and Full-mode buttons hide), steaming preheat, waiting recipe with photo metadata, deep sleep standby, and fault banner states.
