// Drives three servos from speed commands sent by pc/controller.py.
// Command (UDP packet or serial line): "pan,tilt,head,center"
// Speeds are -1000..1000; center is 0 or 1.
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>

#if __has_include("secrets.h")
#include "secrets.h"
#endif

struct Joint {
  const char *name;
  int pin;
  int channel;  // PWM channel; 0 and 1 are left free for the camera clock
  float minDeg, maxDeg;
  float homeDeg;
  float angle;
  int speed;
};

// GPIO 0, 45 and 46 are boot strapping pins. If the board fails to boot or
// upload with servos attached, rewire to 47, 14 and 21 and change them here.
// Widen the angle limits only after checking the arm's mechanical range.
Joint joints[] = {
    {"pan", 45, 2, 20, 160, 90, 90, 0},
    {"tilt", 46, 3, 45, 135, 90, 90, 0},
    {"head", 0, 4, 45, 135, 90, 90, 0},
};

const float MAX_DEG_PER_SEC = 90;
const uint32_t COMMAND_TIMEOUT_MS = 300;
const uint32_t UPDATE_MS = 20;
const uint16_t UDP_PORT = 4210;
const int PWM_BITS = 14;  // at 50 Hz, so one period is 20000 us

WiFiUDP udp;
bool udpReady = false;
bool centering = false;
uint32_t lastCommandMs = 0;

void writeJoint(Joint &j) {
  const float pulseUs = 500 + j.angle * 1900 / 180;
  ledcWrite(j.channel, lroundf(pulseUs * (1 << PWM_BITS) / 20000));
}

void handleCommand(const char *text) {
  int v[3], center;
  if (sscanf(text, "%d,%d,%d,%d", &v[0], &v[1], &v[2], &center) != 4) return;
  bool moving = false;
  for (int i = 0; i < 3; i++) {
    joints[i].speed = constrain(v[i], -1000, 1000);
    moving |= joints[i].speed != 0;
  }
  if (center) centering = true;
  else if (moving) centering = false;
  lastCommandMs = millis();
}

void readSerial() {
  static char line[48];
  static size_t len = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line[len] = 0;
      handleCommand(line);
      len = 0;
    } else if (len < sizeof(line) - 1) {
      line[len++] = c;
    }
  }
}

void readUdp() {
#ifdef WIFI_SSID
  if (WiFi.status() != WL_CONNECTED) return;
  if (!udpReady) {
    udpReady = udp.begin(UDP_PORT);
    Serial.printf("WiFi ready: python pc/controller.py --host %s\n",
                  WiFi.localIP().toString().c_str());
  }
  while (udp.parsePacket() > 0) {
    char packet[48];
    int n = udp.read(packet, sizeof(packet) - 1);
    if (n > 0) {
      packet[n] = 0;
      handleCommand(packet);
    }
  }
#endif
}

void updateJoints(float dt) {
  // Lost connection: stop and hold position.
  if (millis() - lastCommandMs > COMMAND_TIMEOUT_MS) {
    for (Joint &j : joints) j.speed = 0;
    centering = false;
  }
  const float maxStep = MAX_DEG_PER_SEC * dt;
  for (Joint &j : joints) {
    float step = centering ? constrain(j.homeDeg - j.angle, -maxStep, maxStep)
                           : j.speed / 1000.0f * maxStep;
    if (step == 0) continue;
    j.angle = constrain(j.angle + step, j.minDeg, j.maxDeg);
    writeJoint(j);
  }
}

void setup() {
  Serial.begin(115200);
  for (Joint &j : joints) {
    ledcSetup(j.channel, 50, PWM_BITS);
    writeJoint(j);
    ledcAttachPin(j.pin, j.channel);
    Serial.printf("%s servo on GPIO %d\n", j.name, j.pin);
    delay(300);  // stagger startup current
  }
#ifdef WIFI_SSID
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
#else
  Serial.println("No include/secrets.h: serial control only");
#endif
}

void loop() {
  static uint32_t lastUpdate = millis();
  readSerial();
  readUdp();
  uint32_t now = millis();
  if (now - lastUpdate >= UPDATE_MS) {
    updateJoints(min(now - lastUpdate, (uint32_t)100) / 1000.0f);
    lastUpdate = now;
  }
}
