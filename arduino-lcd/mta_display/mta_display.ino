#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// Change 0x27 to 0x3F if your LCD screen stays blank
LiquidCrystal_I2C lcd(0x27, 16, 2);

const int MAX_LEN = 64;
char inputBuf[MAX_LEN];
int bufIndex = 0;

void printPaddedLine(int row, const char* text) {
  lcd.setCursor(0, row);
  int len = strlen(text);
  for (int i = 0; i < 16; i++) {
    lcd.print(i < len ? text[i] : ' ');
  }
}

void setup() {
  Serial.begin(9600);
  lcd.init();
  lcd.backlight();
  printPaddedLine(0, "MTA Tracker");
  printPaddedLine(1, "Waiting data...");
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\n') {
      inputBuf[bufIndex] = '\0';

      // Expected format from Python: "LINE1|LINE2"
      char* sep = strchr(inputBuf, '|');
      if (sep != nullptr) {
        *sep = '\0';
        printPaddedLine(0, inputBuf);
        printPaddedLine(1, sep + 1);
      } else if (bufIndex > 0) {
        printPaddedLine(0, inputBuf);
      }

      bufIndex = 0;
    } else if (c != '\r' && bufIndex < MAX_LEN - 1) {
      inputBuf[bufIndex++] = c;
    }
  }
}
