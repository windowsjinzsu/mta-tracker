# NYC MTA 64×64 P4 RGB LED Matrix Countdown Clock

Standalone Wi-Fi **10" × 10" 64×64 P4 RGB LED Matrix** display showing real-time NYC subway and bus arrivals for all 4 stops at once — no PC required, **$0/month** ongoing cost.

## Tracked Stops

| Row | Transit | Station / Stop | MTA Feed | Stop IDs |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **(N)** Subway | **Bay Pkwy** | `nyct/gtfs-nqrw` *(no key)* | `N07N` (Manhattan) · `N07S` (Coney Island) |
| **2** | **(D)** Subway | **Bay Pkwy** | `nyct/gtfs-bdfm` *(no key)* | `B21N` (Manhattan) · `B21S` (Coney Island) |
| **3** | **(D)** Subway | **71 St** | `nyct/gtfs-bdfm` *(no key)* | `B17N` (Manhattan) · `B17S` (Coney Island) |
| **4** | **[B6]** Bus | **Bay Pkwy / 71 St** | Bus Time SIRI *(free key)* | `300660` (Westbound / Cropsey Ave) + optional Eastbound code |

> Open [`preview/p4_matrix_preview.html`](preview/p4_matrix_preview.html) in any browser to see the interactive pixel-accurate 64×64 layout.

---

## Parts List (~$65–$87 Total)

| Item | Amazon / AliExpress | Official Adafruit *(Guaranteed Match)* |
| :--- | :---: | :---: |
| **64×64 RGB LED Matrix — P4** (4mm pitch, HUB75, 1/32 scan, ~10"×10") | ~$25–$30 | ~$45 |
| **Adafruit MatrixPortal S3** (ESP32-S3 Wi-Fi board — plugs straight into panel) | ~$20 | ~$20 |
| **5V 3A–4A USB-C Power Supply** (e.g., Raspberry Pi 4 5.1V 3A PSU) | ~$10 | ~$10 |
| **10" × 10" 1/8" Black LED Acrylic Diffuser** *(optional — huge visual upgrade)* | ~$10–$12 | ~$12 |
| **Conductive Glue/Paint Pen** *(only if you don't own a soldering iron for the Address E pad)* | ~$6 | ~$6 |

---

## Step-by-Step Build Guide

### 1. Hardware Assembly (5 Minutes)
1. **Bridge the `Address E` jumper on the MatrixPortal S3** *(required for 64-row panels)*:
   - Flip the MatrixPortal S3 over and bridge the tiny **`E`** center pad to **`8`** with a small dot of solder (or conductive paint).
2. **Plug MatrixPortal S3 into the LED panel:**
   - Align the 16-pin connector on the MatrixPortal S3 with the **`DATA IN`** (input arrow) header on the back of the 64×64 panel and press it in firmly.
3. **Connect the panel power cable:**
   - Plug the 4-pin power harness (included with the panel) into the panel's power socket, and screw the **red (`5V`)** and **black (`GND`)** spade terminals into the MatrixPortal S3's `+5V` and `GND` screw terminals.
4. *(Optional)* Tape the **10" × 10" black LED acrylic diffuser** onto the front of the panel with thin double-sided tape.

### 2. Deploy the Free Cloudflare Worker Proxy
Because MTA subway feeds are large binary Protobufs (`.pb`), a tiny free **Cloudflare Worker** converts them into a 150-byte JSON response for the MatrixPortal S3.

1. Sign in at [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages** → **Create Worker**.
2. Paste the contents of [`matrixportal-p4/cloudflare-worker/worker.js`](matrixportal-p4/cloudflare-worker/worker.js) and click **Deploy**.
3. *(For live B6 bus times)* In your Worker's **Settings → Variables and Secrets**, add:
   - `BUS_API_KEY` — free key from [bustime-classic.mta.info](https://bustime-classic.mta.info/)
   - `BUS_STOP_EASTBOUND` *(optional)* — 6-digit pole code across Bay Pkwy (toward East New York)
4. Open your Worker URL (`https://your-worker.workers.dev`) in a browser — you should immediately see live JSON arrival times.

### 3. Flash MatrixPortal S3 (CircuitPython)
1. Download the latest **CircuitPython `.uf2`** for **Adafruit MatrixPortal S3** from [circuitpython.org/board/adafruit_matrixportal_s3](https://circuitpython.org/board/adafruit_matrixportal_s3/).
2. Plug the MatrixPortal S3 into your PC via USB-C, double-click the **RESET** button (so the `MATRXS3BOOT` drive appears), and drag the `.uf2` file onto it.
3. When the `CIRCUITPY` drive appears, download the matching [Adafruit CircuitPython Library Bundle](https://circuitpython.org/libraries) and copy these two files into `CIRCUITPY/lib/`:
   - `adafruit_requests.mpy`
   - `adafruit_connection_manager.mpy`
4. Copy [`matrixportal-p4/code.py`](matrixportal-p4/code.py) → `CIRCUITPY/code.py`.
5. Copy [`matrixportal-p4/settings.toml.example`](matrixportal-p4/settings.toml.example) → `CIRCUITPY/settings.toml` and fill in your Wi-Fi SSID, password, and Cloudflare Worker URL.
6. Unplug from your PC and plug into your **5V 3A/4A USB-C wall supply** — your sign will connect to Wi-Fi and start showing live arrivals!

---

## Onboard Button Controls
- **`UP` button:** Switch between **Both Directions** (all stops + both directions on screen at once) and **Big Text (Flip)** (larger digits flipping between Manhattan & Coney Island every 4 seconds).
- **`DOWN` button:** Manually flip direction when in Big Text mode.

---

## Repository Contents

- `matrixportal-p4/` — **Main 64×64 P4 RGB LED Matrix build** (`code.py`, `settings.toml.example`, `cloudflare-worker/worker.js`, `wrangler.toml`)
- `preview/p4_matrix_preview.html` — Interactive pixel-accurate browser preview of the 64×64 P4 layout
- `arduino-uno-tft/` — Alternative build for **Arduino Uno + 3.5" Color TFT LCD Shield (480×320)** + Python USB bridge
- `arduino-lcd/` — Minimal alternative build for **Arduino Uno/Nano + 16x2 I2C LCD** + Python USB bridge
