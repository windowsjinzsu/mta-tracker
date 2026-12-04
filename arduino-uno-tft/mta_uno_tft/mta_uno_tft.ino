/*
 * Bensonhurst MTA Dashboard for Arduino Uno + 3.5" TFT LCD Shield (480x320, MCUFRIEND_kbv)
 *
 * Libraries to install via Arduino IDE Library Manager:
 *   1. MCUFRIEND_kbv  (by David Prentice)
 *   2. Adafruit GFX Library (by Adafruit)
 *
 * Wiring:
 *   None! Snap the 3.5" TFT LCD Shield straight onto the Arduino Uno.
 *
 * Serial protocol from mta_bridge_tft.py (9600 baud, newline-terminated):
 *   nUp|nDn|dBayUp|dBayDn|d71Up|d71Dn|b6W|b6E\n
 * Example:
 *   3,11m|5,14m|4,12m|2,9m|6,15m|1,8m|2,10m|7,16m
 */

#include <Adafruit_GFX.h>
#include <MCUFRIEND_kbv.h>

MCUFRIEND_kbv tft;

// RGB565 colors
#define COL_BG      0x0841  // Deep dark charcoal
#define COL_HDR     0x10A3  // Dark slate header
#define COL_DIV     0x2965  // Subtle divider gray
#define COL_WHITE   0xFFFF
#define COL_SOFT    0xCE79  // Soft silver-white
#define COL_MUTED   0x94B2  // Muted label gray
#define COL_YELLOW  0xFE61  // MTA N Yellow (#FCCC0A)
#define COL_ORANGE  0xFB03  // MTA D Orange (#FF6319)
#define COL_BLUE    0x0319  // MTA Bus Blue (#0062CF)
#define COL_GREEN   0x2E2B  // Manhattan green
#define COL_AMBER   0xFDE0  // Coney Island amber
#define COL_CYAN    0x3DFD  // Bus Westbound cyan
#define COL_BLACK   0x0000

const int ROW_H = 72;
const int HDR_H = 32;

const int BUF_SIZE = 96;
char serialBuf[BUF_SIZE];
int bufPos = 0;

void drawStaticLayout() {
  tft.fillScreen(COL_BG);

  // Header bar
  tft.fillRect(0, 0, 480, HDR_H, COL_HDR);
  tft.setTextSize(2);
  tft.setTextColor(COL_WHITE);
  tft.setCursor(12, 9);
  tft.print(F("MTA LIVE TIMES"));

  tft.setTextSize(1);
  tft.setTextColor(COL_MUTED);
  tft.setCursor(336, 12);
  tft.print(F("BAY PKWY / 71 ST"));

  // Static row metadata
  const char* stations[4] = { "Bay Pkwy", "Bay Pkwy", "71 St", "BayPk/71St" };
  const char* col1Lbl[4]  = { "MANHATTAN", "MANHATTAN", "MANHATTAN", "TO CROPSEY" };
  const char* col2Lbl[4]  = { "CONEY IS.", "CONEY IS.", "CONEY IS.", "TO EAST NY" };

  for (int i = 0; i < 4; i++) {
    int y0 = HDR_H + i * ROW_H;
    tft.drawFastHLine(0, y0, 480, COL_DIV);

    // Draw colored MTA badge
    if (i == 0) {
      tft.fillCircle(40, y0 + 36, 24, COL_YELLOW);
      tft.setTextSize(4);
      tft.setTextColor(COL_BLACK);
      tft.setCursor(30, y0 + 22);
      tft.print('N');
    } else if (i == 1 || i == 2) {
      tft.fillCircle(40, y0 + 36, 24, COL_ORANGE);
      tft.setTextSize(4);
      tft.setTextColor(COL_WHITE);
      tft.setCursor(30, y0 + 22);
      tft.print('D');
    } else {
      tft.fillRoundRect(12, y0 + 16, 56, 40, 8, COL_BLUE);
      tft.setTextSize(3);
      tft.setTextColor(COL_WHITE);
      tft.setCursor(23, y0 + 25);
      tft.print(F("B6"));
    }

    // Station name
    tft.setTextSize(2);
    tft.setTextColor(COL_WHITE);
    tft.setCursor(80, y0 + 28);
    tft.print(stations[i]);

    // Direction column labels
    tft.setTextSize(1);
    tft.setTextColor(i == 3 ? COL_CYAN : COL_GREEN);
    tft.setCursor(225, y0 + 12);
    tft.print(col1Lbl[i]);

    tft.setTextColor(COL_AMBER);
    tft.setCursor(355, y0 + 12);
    tft.print(col2Lbl[i]);
  }
}

void drawRowTimes(int row, const char* col1Val, const char* col2Val) {
  int y0 = HDR_H + row * ROW_H;

  // Clear only the value rectangles to prevent flicker
  tft.fillRect(225, y0 + 28, 124, 30, COL_BG);
  tft.fillRect(355, y0 + 28, 122, 30, COL_BG);

  tft.setTextSize(3);
  tft.setTextColor(COL_WHITE);
  tft.setCursor(225, y0 + 30);
  tft.print(col1Val);

  tft.setTextColor(COL_SOFT);
  tft.setCursor(355, y0 + 30);
  tft.print(col2Val);
}

void parseAndDisplay(char* line) {
  // Split into 8 pipe-separated fields: nU|nD|dBU|dBD|d71U|d71D|bW|bE
  char* fields[8];
  int count = 0;
  char* tok = strtok(line, "|");
  while (tok != nullptr && count < 8) {
    fields[count++] = tok;
    tok = strtok(nullptr, "|");
  }
  if (count < 8) return;

  for (int row = 0; row < 4; row++) {
    drawRowTimes(row, fields[row * 2], fields[row * 2 + 1]);
  }
}

void setup() {
  Serial.begin(9600);

  uint16_t id = tft.readID();
  if (id == 0xD3D3) id = 0x9486;  // Fallback for write-only 3.5" shields
  tft.begin(id);
  tft.setRotation(1);  // Landscape 480x320

  drawStaticLayout();
  for (int r = 0; r < 4; r++) {
    drawRowTimes(r, "--", "--");
  }
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      serialBuf[bufPos] = '\0';
      if (bufPos > 0) {
        parseAndDisplay(serialBuf);
      }
      bufPos = 0;
    } else if (c != '\r' && bufPos < BUF_SIZE - 1) {
      serialBuf[bufPos++] = c;
    }
  }
}
