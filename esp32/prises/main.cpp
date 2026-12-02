#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <Preferences.h>
#include <Wire.h>
#include <RTClib.h>

uint8_t gatewayMac[] = {0x1C, 0xC3, 0xAB, 0xB7, 0x8F, 0xC0};

const int PIN_A = 26;   // déshumidificateur
const int PIN_B = 27;   // lampes, minuit -> midi
const float ON_AU_DESSUS = 50.0;
const float OFF_EN_DESSOUS = 45.0;
const int DEBUT_H = 0;
const int FIN_H = 12;

typedef struct struct_dehum {
  float hum;
  int mode;
  int etat;
} struct_dehum;

struct_dehum incoming;
struct_dehum outgoing;
esp_now_peer_info_t peerInfo;
Preferences prefs;
RTC_DS3231 rtc;

String mode = "auto";
float hum = -1;
bool relaisA = false;
bool relaisB = false;
bool rtcOk = false;

int modeToInt(const String& m) {
  if (m == "on") return 1;
  if (m == "off") return 2;
  return 0;
}

String intToMode(int m) {
  if (m == 1) return "on";
  if (m == 2) return "off";
  return "auto";
}

void appliquerA() {
  if (mode == "on") relaisA = true;
  else if (mode == "off") relaisA = false;
  else if (hum >= 0) {
    if (hum >= ON_AU_DESSUS) relaisA = true;
    else if (hum <= OFF_EN_DESSOUS) relaisA = false;
  }
  digitalWrite(PIN_A, relaisA ? HIGH : LOW);
}

void sauverA() {
  prefs.begin("dehum", false);
  prefs.putString("mode", mode);
  prefs.putBool("relais", relaisA);
  prefs.end();
}

void envoyerEtat() {
  outgoing.hum = hum;
  outgoing.mode = modeToInt(mode);
  outgoing.etat = relaisA ? 1 : 0;
  esp_now_send(gatewayMac, (uint8_t*)&outgoing, sizeof(outgoing));
}

bool dansFenetre(DateTime t) {
  int m = t.hour() * 60 + t.minute();
  return m >= DEBUT_H * 60 && m < FIN_H * 60;
}

void appliquerB() {
  if (!rtcOk) return;
  DateTime t = rtc.now();
  bool on = dansFenetre(t);
  digitalWrite(PIN_B, on ? HIGH : LOW);
  if (on != relaisB) {
    relaisB = on;
    Serial.println(on ? "[LAMPES] ON" : "[LAMPES] OFF");
  }
}

#if ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 0)
void OnDataRecv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
#else
void OnDataRecv(const uint8_t* mac, const uint8_t* data, int len) {
#endif
  if (len != sizeof(struct_dehum)) return;
  memcpy(&incoming, data, sizeof(incoming));
  if (incoming.mode == 0 || incoming.mode == 1 || incoming.mode == 2) {
    mode = intToMode(incoming.mode);
  }
  if (incoming.hum >= 0) hum = incoming.hum;
  appliquerA();
  sauverA();
  envoyerEtat();
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_A, OUTPUT);
  pinMode(PIN_B, OUTPUT);
  digitalWrite(PIN_A, LOW);
  digitalWrite(PIN_B, LOW);

  prefs.begin("dehum", true);
  mode = prefs.getString("mode", "auto");
  relaisA = prefs.getBool("relais", false);
  prefs.end();
  digitalWrite(PIN_A, relaisA ? HIGH : LOW);

  Wire.begin(21, 22);
  rtcOk = rtc.begin();
  if (!rtcOk) {
    Serial.println("DS3231 absent");
  } else {
    if (rtc.lostPower()) {
      rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
      Serial.println("Heure calee a l'heure du flash");
    }
    DateTime t = rtc.now();
    Serial.printf("Heure RTC : %02d:%02d:%02d\n", t.hour(), t.minute(), t.second());
    appliquerB();
  }

  WiFi.mode(WIFI_STA);
  Serial.print("MAC PRISE : ");
  Serial.println(WiFi.macAddress());
  WiFi.disconnect();

  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW impossible");
    return;
  }
  esp_now_register_recv_cb(OnDataRecv);
  memset(&peerInfo, 0, sizeof(peerInfo));
  memcpy(peerInfo.peer_addr, gatewayMac, 6);
  peerInfo.channel = 1;
  peerInfo.encrypt = false;
  esp_now_add_peer(&peerInfo);
  Serial.println("Prise A ESP-NOW, prise B 12/12");
}

void loop() {
  appliquerB();
  delay(200);
}
