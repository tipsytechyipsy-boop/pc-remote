/*
  ESP32 Wake-on-LAN relay for PC Remote
  ------------------------------------
  An always-on ESP32 on your home Wi-Fi that wakes your laptop.
  Open http://<esp32-ip>/ on your phone, enter the PIN, tap WAKE.

  1. Fill in WIFI_SSID, WIFI_PASS, PC_MAC (Ethernet adapter MAC) and PIN.
  2. Board: "ESP32 Dev Module" in Arduino IDE, upload.
  3. Open Serial Monitor (115200) to see its IP. Reserve that IP in your router.
  4. Put http://<esp32-ip> in PC Remote > Settings > ESP32 wake page.
*/
#include <WiFi.h>
#include <WiFiUdp.h>
#include <WebServer.h>
#include <ESPmDNS.h>

const char* WIFI_SSID = "YOUR_WIFI";
const char* WIFI_PASS = "YOUR_PASSWORD";
const char* PC_MAC    = "AA:BB:CC:DD:EE:FF";   // ipconfig /all -> Ethernet "Physical Address"
const char* PIN       = "4321";                // change this

WebServer server(80);
WiFiUDP udp;

bool parseMac(const char* s, uint8_t* mac) {
  return sscanf(s, "%hhx%*c%hhx%*c%hhx%*c%hhx%*c%hhx%*c%hhx",
                &mac[0], &mac[1], &mac[2], &mac[3], &mac[4], &mac[5]) == 6;
}

bool sendMagicPacket() {
  uint8_t mac[6];
  if (!parseMac(PC_MAC, mac)) return false;
  uint8_t pkt[102];
  memset(pkt, 0xFF, 6);
  for (int i = 0; i < 16; i++) memcpy(pkt + 6 + i * 6, mac, 6);
  IPAddress bcast = WiFi.localIP();
  bcast[3] = 255;                                // e.g. 192.168.1.255
  for (int i = 0; i < 3; i++) {                  // send a few times, UDP can drop
    const uint16_t ports[] = {9, 7};
    for (uint16_t port : ports) {
      udp.beginPacket(bcast, port); udp.write(pkt, sizeof(pkt)); udp.endPacket();
    }
    delay(50);
  }
  return true;
}

const char PAGE[] PROGMEM = R"HTML(
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes"><title>Wake PC</title>
<style>body{background:#0b0b0f;color:#f2f2f5;font-family:-apple-system,system-ui;display:flex;flex-direction:column;
align-items:center;justify-content:center;height:90vh;gap:18px}input{font-size:22px;padding:12px;border-radius:12px;
border:1px solid #333;background:#15151c;color:#fff;width:160px;text-align:center}
button{font-size:22px;font-weight:700;background:#ff6b2c;border:0;border-radius:50%;width:170px;height:170px;color:#140700}
#m{color:#8b8b99}</style></head><body>
<button onclick="w()">&#x23FB;<br>WAKE</button>
<input id="p" type="password" inputmode="numeric" placeholder="PIN">
<div id="m">PC Remote wake relay</div>
<script>
const p=document.getElementById('p');p.value=localStorage.pin||'';
async function w(){localStorage.pin=p.value;const r=await fetch('/wake?pin='+encodeURIComponent(p.value));
document.getElementById('m').textContent=await r.text();}
</script></body></html>)HTML";

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(400); Serial.print("."); }
  Serial.printf("\nWake relay ready: http://%s/\n", WiFi.localIP().toString().c_str());
  MDNS.begin("wakepc");                          // also http://wakepc.local on some devices

  server.on("/", [] { server.send_P(200, "text/html", PAGE); });
  server.on("/wake", [] {
    if (server.arg("pin") != PIN) { server.send(403, "text/plain", "Wrong PIN"); return; }
    server.send(200, "text/plain",
                sendMagicPacket() ? "Magic packet sent - give it ~20 s" : "Bad MAC in sketch");
  });
  server.begin();
}

void loop() {
  server.handleClient();
  if (WiFi.status() != WL_CONNECTED) { WiFi.reconnect(); delay(2000); }
}
