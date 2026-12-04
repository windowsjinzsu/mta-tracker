"""
Bensonhurst MTA Subway & Bus Tracker for Adafruit MatrixPortal S3 + 64x64 P4 RGB LED Matrix.

Displays all 4 stops simultaneously:
  Row 0: (N)  Bay Pkwy  (N07N / N07S)
  Row 1: (D)  Bay Pkwy  (B21N / B21S)
  Row 2: (D)  71 St     (B17N / B17S)
  Row 3: [B6] 71 St     (300660 / optional eastbound)

Controls on MatrixPortal S3:
  - UP button:   Toggle layout between "Both Directions" and "Big Text (Flip)"
  - DOWN button: Manually flip direction in Big Text mode
"""

import os
import ssl
import time
import board
import digitalio
import displayio
import framebufferio
import rgbmatrix
import socketpool
import wifi
import adafruit_requests

# === CONFIGURATION ===
POLL_SECONDS = 30
FLIP_SECONDS = 4
DEFAULT_MODE = "both"  # "both" or "flip"

WIFI_SSID = os.getenv("CIRCUITPY_WIFI_SSID")
WIFI_PASS = os.getenv("CIRCUITPY_WIFI_PASSWORD")
PROXY_URL = os.getenv("MTA_PROXY_URL")

# === DISPLAY SETUP (64x64 HUB75 on MatrixPortal S3) ===
displayio.release_displays()

matrix = rgbmatrix.RGBMatrix(
    width=64,
    height=64,
    bit_depth=4,
    rgb_pins=[
        board.MTX_R1, board.MTX_G1, board.MTX_B1,
        board.MTX_R2, board.MTX_G2, board.MTX_B2,
    ],
    addr_pins=[
        board.MTX_ADDRA, board.MTX_ADDRB, board.MTX_ADDRC,
        board.MTX_ADDRD, board.MTX_ADDRE,
    ],
    clock_pin=board.MTX_CLK,
    latch_pin=board.MTX_LAT,
    output_enable_pin=board.MTX_OE,
)
display = framebufferio.FramebufferDisplay(matrix, auto_refresh=False)

# Palette tuned for crisp indoor readability (especially behind black acrylic)
PALETTE_COLORS = [
    0x000000,  # 0: Black (off)
    0xFCCC0A,  # 1: MTA N Yellow
    0xFF6319,  # 2: MTA D Orange
    0x0062CF,  # 3: MTA Bus Blue
    0xFFFFFF,  # 4: Bright White
    0x9CA3AF,  # 5: Muted Gray (station label)
    0xCBD5E1,  # 6: Soft White (secondary row)
    0x22C55E,  # 7: Green (Manhattan up arrow)
    0xF59E0B,  # 8: Amber (Coney Island down arrow)
    0x38BDF8,  # 9: Cyan (B6 Westbound)
    0x14161C,  # 10: Subtle row divider
    0xEF4444,  # 11: Red (error)
]

palette = displayio.Palette(len(PALETTE_COLORS))
for idx, color in enumerate(PALETTE_COLORS):
    palette[idx] = color

bitmap = displayio.Bitmap(64, 64, len(PALETTE_COLORS))
tile_grid = displayio.TileGrid(bitmap, pixel_shader=palette)
root = displayio.Group()
root.append(tile_grid)
display.root_group = root

# Onboard MatrixPortal S3 tactile buttons (active-low with internal Pull.UP)
btn_up = digitalio.DigitalInOut(board.BUTTON_UP)
btn_up.direction = digitalio.Direction.INPUT
btn_up.pull = digitalio.Pull.UP

btn_down = digitalio.DigitalInOut(board.BUTTON_DOWN)
btn_down.direction = digitalio.Direction.INPUT
btn_down.pull = digitalio.Pull.UP

# === COMPLETE 3x5 PIXEL FONT (A-Z, 0-9, symbols) ===
FONT3x5 = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "011", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    "A": ("010", "101", "111", "101", "101"),
    "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"),
    "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"),
    "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"),
    "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"),
    "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "101", "110", "101", "101"),
    "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "101", "101", "101"),
    "N": ("111", "101", "101", "101", "101"),
    "O": ("111", "101", "101", "101", "111"),
    "P": ("110", "101", "110", "100", "100"),
    "Q": ("111", "101", "101", "111", "001"),
    "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"),
    "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"),
    "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "101", "111", "101"),
    "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"),
    "Z": ("111", "001", "010", "100", "111"),
    "m": ("000", "111", "111", "101", "101"),
    ",": ("0", "0", "0", "1", "1"),
    ".": ("0", "0", "0", "0", "1"),
    "-": ("000", "000", "111", "000", "000"),
    " ": ("00", "00", "00", "00", "00"),
    "^": ("010", "111", "010", "010", "010"),
    "v": ("010", "010", "010", "111", "010"),
}

FONT4x6 = {
    "0": ("0110", "1001", "1001", "1001", "1001", "0110"),
    "1": ("0100", "1100", "0100", "0100", "0100", "1110"),
    "2": ("0110", "1001", "0010", "0100", "1000", "1111"),
    "3": ("1110", "0001", "0110", "0001", "0001", "1110"),
    "4": ("1001", "1001", "1111", "0001", "0001", "0001"),
    "5": ("1111", "1000", "1110", "0001", "0001", "1110"),
    "6": ("0111", "1000", "1110", "1001", "1001", "0110"),
    "7": ("1111", "0001", "0010", "0100", "0100", "0100"),
    "8": ("0110", "1001", "0110", "1001", "1001", "0110"),
    "9": ("0110", "1001", "0111", "0001", "0001", "1110"),
    "m": ("0000", "0000", "1110", "1111", "1011", "1001"),
    ",": ("00", "00", "00", "00", "01", "10"),
    "-": ("000", "000", "111", "000", "000", "000"),
    " ": ("00", "00", "00", "00", "00", "00"),
}

BADGE_LETTER = {
    "N": ("10001", "11001", "10101", "10101", "10011", "10001", "10001"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
}

B6_GLYPHS = {
    "B": ("1110", "1001", "1110", "1001", "1110"),
    "6": ("0111", "1000", "1110", "1001", "0110"),
}


def set_px(x, y, c):
    if 0 <= x < 64 and 0 <= y < 64:
        bitmap[x, y] = c


def clear_bitmap():
    bitmap.fill(0)


def draw_glyph(glyph, x0, y0, c):
    for r, row in enumerate(glyph):
        for col, ch in enumerate(row):
            if ch == "1":
                set_px(x0 + col, y0 + r, c)


def measure_text(font, text):
    w = 0
    for i, ch in enumerate(text):
        g = font.get(ch)
        if g:
            w += len(g[0]) + (1 if i < len(text) - 1 else 0)
    return w


def draw_text(font, text, x0, y0, c):
    x = x0
    for ch in text:
        g = font.get(ch)
        if g:
            draw_glyph(g, x, y0, c)
            x += len(g[0]) + 1


def draw_subway_badge(x0, y0, bg_idx, letter, fg_idx):
    for dy in range(-5, 6):
        for dx in range(-5, 6):
            if dx * dx + dy * dy <= 29:
                set_px(x0 + 5 + dx, y0 + 5 + dy, bg_idx)
    draw_glyph(BADGE_LETTER[letter], x0 + 3, y0 + 2, fg_idx)


def draw_bus_badge(x0, y0, bg_idx, fg_idx):
    for y in range(11):
        for x in range(11):
            if not ((x in (0, 10)) and (y in (0, 10))):
                set_px(x0 + x, y0 + y, bg_idx)
    draw_glyph(B6_GLYPHS["B"], x0 + 1, y0 + 3, fg_idx)
    draw_glyph(B6_GLYPHS["6"], x0 + 6, y0 + 3, fg_idx)


def fmt_times(arr):
    if not arr:
        return "--"
    return ",".join(str(m) for m in arr[:2]) + "m"


def draw_status(line1, line2="", color=4):
    clear_bitmap()
    draw_text(FONT3x5, line1, 4, 24, color)
    if line2:
        draw_text(FONT3x5, line2, 4, 34, 5)
    display.refresh()


def render_board(data, mode, flip_up):
    clear_bitmap()

    rows = [
        ("subway", "N", 1, 0, "BAYPK", data.get("n_baypk", {}).get("u", []), data.get("n_baypk", {}).get("d", []), "^", "v"),
        ("subway", "D", 2, 4, "BAYPK", data.get("d_baypk", {}).get("u", []), data.get("d_baypk", {}).get("d", []), "^", "v"),
        ("subway", "D", 2, 4, "71 ST", data.get("d_71st", {}).get("u", []),  data.get("d_71st", {}).get("d", []),  "^", "v"),
        ("bus",    "B6",3, 4, "71 ST", data.get("b6", {}).get("w", []),      data.get("b6", {}).get("e", []),      "W", "E"),
    ]

    for i, (kind, line, bg, fg, station, up_arr, dn_arr, up_tag, dn_tag) in enumerate(rows):
        y0 = i * 16
        if i > 0:
            for x in range(1, 63):
                set_px(x, y0, 10)

        if kind == "subway":
            draw_subway_badge(1, y0 + 3, bg, line, fg)
        else:
            draw_bus_badge(1, y0 + 3, bg, fg)

        up_str = fmt_times(up_arr)
        dn_str = fmt_times(dn_arr)

        if mode == "both":
            draw_text(FONT3x5, station, 14, y0 + 5, 5)
            up_c = 9 if kind == "bus" else 7
            draw_text(FONT3x5, up_tag, 36, y0 + 2, up_c)
            draw_text(FONT3x5, dn_tag, 36, y0 + 9, 8)
            draw_text(FONT3x5, up_str, 63 - measure_text(FONT3x5, up_str), y0 + 2, 4)
            draw_text(FONT3x5, dn_str, 63 - measure_text(FONT3x5, dn_str), y0 + 9, 6)
        else:
            draw_text(FONT3x5, station, 14, y0 + 2, 5)
            dir_label = ("W" if flip_up else "E") if kind == "bus" else ("^MAN" if flip_up else "vCI")
            dir_c = 7 if flip_up else 8
            draw_text(FONT3x5, dir_label, 63 - measure_text(FONT3x5, dir_label), y0 + 2, dir_c)
            active_str = up_str if flip_up else dn_str
            draw_text(FONT4x6, active_str, 63 - measure_text(FONT4x6, active_str), y0 + 9, 4)

    display.refresh()


def ensure_wifi():
    if wifi.radio.connected:
        return
    draw_status("WIFI", "CONNECTING")
    wifi.radio.connect(WIFI_SSID, WIFI_PASS)


# === STARTUP ===
if not WIFI_SSID or not WIFI_PASS or not PROXY_URL:
    draw_status("SET UP", "SETTINGS.TOML", 11)
    while True:
        time.sleep(5)

ensure_wifi()
pool = socketpool.SocketPool(wifi.radio)
requests = adafruit_requests.Session(pool, ssl.create_default_context())

mode = DEFAULT_MODE
flip_up = True
last_fetch = -999
last_flip = time.monotonic()
latest_data = {}
prev_up = True
prev_down = True

while True:
    now = time.monotonic()

    # Button UP: toggle Both Dirs vs Big Flip
    cur_up = btn_up.value
    if prev_up and not cur_up:
        mode = "flip" if mode == "both" else "both"
        if latest_data:
            render_board(latest_data, mode, flip_up)
    prev_up = cur_up

    # Button DOWN: manually flip direction in Big Flip mode
    cur_down = btn_down.value
    if prev_down and not cur_down and mode == "flip":
        flip_up = not flip_up
        last_flip = now
        if latest_data:
            render_board(latest_data, mode, flip_up)
    prev_down = cur_down

    # Fetch fresh MTA data every POLL_SECONDS
    if (now - last_fetch) >= POLL_SECONDS:
        try:
            ensure_wifi()
            resp = requests.get(PROXY_URL, timeout=10)
            latest_data = resp.json()
            resp.close()
            last_fetch = now
            render_board(latest_data, mode, flip_up)
        except Exception as exc:
            print("Fetch error:", exc)
            if not latest_data:
                draw_status("MTA ERR", "RETRYING", 11)
            last_fetch = now - (POLL_SECONDS - 10)  # Retry in 10s

    # Auto-flip direction in Big Text mode
    if mode == "flip" and latest_data and (now - last_flip) >= FLIP_SECONDS:
        flip_up = not flip_up
        last_flip = now
        render_board(latest_data, mode, flip_up)

    time.sleep(0.05)
