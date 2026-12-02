#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

typedef struct struct_message { 
    int mode; 
} struct_message;
struct_message myData;

typedef struct struct_ordre { 
    int v1; 
    int v2; 
    int v3; 
    int ext; 
} struct_ordre;
struct_ordre ordresRecus;

uint8_t slaveMacs[3][6] = {
    {0x9C, 0xCC, 0x01, 0xD0, 0x87, 0x04},
    {0x9C, 0xCC, 0x01, 0xD0, 0x87, 0xDC},
    {0x9C, 0xCC, 0x01, 0xD0, 0x8B, 0xE0}
};

uint8_t extracteurMac[6] = {0x20, 0xE7, 0xC8, 0x6B, 0x1E, 0x90};

int convertPercentToMode(int percent) {
    if (percent <= 0) return 0;   
    if (percent <= 35) return 1;  
    if (percent <= 75) return 2;  
    return 3;                     
}

#if ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 0)
void OnDataRecv(const esp_now_recv_info_t * esp_now_info, const uint8_t *incomingData, int len) {
#else
void OnDataRecv(const uint8_t * mac, const uint8_t *incomingData, int len) {
#endif
    if (len == sizeof(struct_ordre)) {
        memcpy(&ordresRecus, incomingData, sizeof(ordresRecus));
        
        for(int i = 0; i < 3; i++) {
            int targetPercent = (i == 0) ? ordresRecus.v1 : (i == 1) ? ordresRecus.v2 : ordresRecus.v3;
            myData.mode = convertPercentToMode(targetPercent);
            esp_now_send(slaveMacs[i], (uint8_t *)&myData, sizeof(myData));
        }
        
        esp_now_send(extracteurMac, (uint8_t *)&ordresRecus, sizeof(ordresRecus));
        Serial.println("Ordres envoyés (3 ventilos + extracteur)");
    }
}

void setup() {
    Serial.begin(115200);
    WiFi.mode(WIFI_STA);
    WiFi.disconnect();
    esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

    if (esp_now_init() == ESP_OK) {
        esp_now_register_recv_cb(OnDataRecv);
        esp_now_peer_info_t peerInfo = {};
        peerInfo.channel = 1;
        peerInfo.encrypt = false;
        
        for(int i = 0; i < 3; i++) {
            memcpy(peerInfo.peer_addr, slaveMacs[i], 6);
            esp_now_add_peer(&peerInfo);
        }
        
        memcpy(peerInfo.peer_addr, extracteurMac, 6);
        esp_now_add_peer(&peerInfo);
        Serial.println("S3 OK (version originale)");
    }
}

void loop() { delay(10); }
