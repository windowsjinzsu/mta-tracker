# Bensonhurst MTA Subway & Bus Tracker

Real-time NYC MTA countdown display tracking:

| Transit | Station / Stop | MTA Feed | Stop IDs |
| :--- | :--- | :--- | :--- |
| **N Train** | **Bay Pkwy** | `nyct/gtfs-nqrw` *(no key)* | `N07N` (Manhattan) · `N07S` (Coney Island) |
| **D Train** | **Bay Pkwy** | `nyct/gtfs-bdfm` *(no key)* | `B21N` (Manhattan) · `B21S` (Coney Island) |
| **D Train** | **71 St** | `nyct/gtfs-bdfm` *(no key)* | `B17N` (Manhattan) · `B17S` (Coney Island) |
| **B6 Bus** | **Bay Pkwy / 71 St** | Bus Time SIRI *(free key)* | `300660` (toward Bensonhurst / Cropsey Ave) + optional Eastbound code |

---

## Project Structure

- **`matrixportal-p4/`** — Standalone Wi-Fi **64×64 P4 RGB LED Matrix** build (Adafruit MatrixPortal S3 + free Cloudflare Worker proxy). No PC required.
  - `code.py` — CircuitPython firmware drawing all 4 stops with colored MTA badges. Press the **UP** button on the MatrixPortal S3 to switch between **Both Directions** and **Big Text (Flip)** modes.
  - `settings.toml.example` — Template for your Wi-Fi credentials and Worker URL.
  - `cloudflare-worker/worker.js` — Zero-dependency Cloudflare Worker that decodes MTA GTFS-RT protobufs + Bus Time SIRI into one tiny JSON payload.
- **`arduino-lcd/`** — Classic **Arduino (Uno/Nano/Mega) + 16x2 I2C LCD + Python USB Bridge** build.
  - `mta_display/mta_display.ino` — Arduino sketch for a 16x2 I2C LCD (`SDA -> A4`, `SCL -> A5`).
  - `mta_bridge.py` — Python script that fetches live MTA times every 30s and sends them to the Arduino over USB Serial.
- **`preview/p4_matrix_preview.html`** — Open in any web browser to preview the exact pixel-by-pixel 64×64 P4 LED layout (with Both Dirs / Big Text / Black Acrylic toggles).

---

## Build 1: 64×64 P4 RGB LED Matrix (Standalone Wi-Fi)

### Parts Needed
1. **64×64 RGB LED Matrix Panel — P4 (4mm pitch, HUB75, 1/32 scan)** (~10" × 10")
2. **Adafruit MatrixPortal S3** *(bridge the tiny `Address E` jumper pad on the back to pin `8` for 64×64 panels)*
3. **5V 3A or 4A USB-C Power Supply** (e.g., official Raspberry Pi 4 5.1V 3A PSU)
4. *(Optional)* **10" × 10" 1/8" Black LED Acrylic Diffuser Sheet**

### Setup Steps
1. **Deploy the free Cloudflare Worker proxy:**
   - Sign in at [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages** → **Create Worker**.
   - Paste the contents of `matrixportal-p4/cloudflare-worker/worker.js` and click **Deploy**.
   - *(Optional, for B6 bus times)* In your Worker's **Settings → Variables and Secrets**, add `BUS_API_KEY` (get a free key at [bustime-classic.mta.info](https://bustime-classic.mta.info/)) and optionally `BUS_STOP_EASTBOUND` (6-digit code from the Eastbound pole across Bay Pkwy).
   - Visit your Worker URL (`https://your-worker.workers.dev`) in a browser to verify it returns JSON arrival times.
2. **Install CircuitPython on MatrixPortal S3:**
   - Download CircuitPython for **Adafruit MatrixPortal S3** from [circuitpython.org](https://circuitpython.org/board/adafruit_matrixportal_s3/).
   - Copy `adafruit_requests.mpy` and `adafruit_connection_manager.mpy` from the matching Adafruit CircuitPython Library Bundle into `CIRCUITPY/lib/`.
3. **Upload code & settings:**
   - Copy `matrixportal-p4/code.py` to `CIRCUITPY/code.py`.
   - Copy `matrixportal-p4/settings.toml.example` to `CIRCUITPY/settings.toml` and fill in your Wi-Fi SSID, password, and Cloudflare Worker URL.

---

## Build 2: Classic Arduino + 16x2 I2C LCD (USB to PC)

### Wiring (Uno / Nano)
| LCD Pin | Arduino Pin |
| :--- | :--- |
| `GND` | `GND` |
| `VCC` | `5V` |
| `SDA` | `A4` |
| `SCL` | `A5` |

### Setup Steps
1. Open `arduino-lcd/mta_display/mta_display.ino` in the Arduino IDE, install **LiquidCrystal I2C** (Frank de Brabander), and upload to your board.
2. Close the Arduino Serial Monitor so the COM port is free.
3. Install Python dependencies and run the bridge:
   ```bash
   cd arduino-lcd
   pip install -r requirements.txt
   python mta_bridge.py
   ```
   *(Update `SERIAL_PORT` and `BUS_API_KEY` at the top of `mta_bridge.py` first.)*
