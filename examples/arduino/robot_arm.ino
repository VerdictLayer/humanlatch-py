/*
  HumanLatch + Arduino (ESP32 / ESP8266) — Hello World
  ─────────────────────────────────────────────────────
  Before a robot arm enters a maintenance zone, it proposes
  the motion to HumanLatch. The motion only executes if the
  control plane returns an approved decision.

  Hardware:
    - ESP32 or ESP8266 with WiFi
    - Replace SSID/password and HumanLatch credentials below

  Libraries required (install via Arduino Library Manager):
    - ArduinoJson  (Benoit Blanchon)
    - HTTPClient   (built-in with ESP32/ESP8266 Arduino core)

  Wiring:
    - Connect to WiFi
    - Optionally connect a relay or servo on OUTPUT_PIN
      that fires when the motion is approved.
*/

#include <Arduino.h>
#include <WiFi.h>           // Use <ESP8266WiFi.h> on ESP8266
#include <HTTPClient.h>
#include <ArduinoJson.h>

// ─── Configuration ────────────────────────────────────────────────────────────

const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

const char* HL_API_KEY      = "hl_your_api_key_here";
const char* HL_WORKSPACE_ID = "your-workspace-uuid";
const char* HL_BASE_URL     = "https://api.humanlatch.verdictlayer.com";

const int   OUTPUT_PIN      = 26;   // Relay / servo signal pin

// ─── HumanLatch helper ────────────────────────────────────────────────────────

struct HLDecision {
  String id;
  String status;   // approved_auto | pending_approval | blocked | rejected
  int    riskScore;
  bool   ok;
};

HLDecision proposeAction(
    const char* actionType,
    const char* target,
    const char* summary,
    JsonObject  payload,
    JsonObject  context)
{
  HLDecision result = {"", "error", 0, false};

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[HL] WiFi not connected");
    return result;
  }

  HTTPClient http;
  String url = String(HL_BASE_URL)
    + "/api/v1/actions/propose?workspace_id="
    + String(HL_WORKSPACE_ID);

  http.begin(url);
  http.addHeader("Content-Type",  "application/json");
  http.addHeader("Authorization", String("Bearer ") + HL_API_KEY);
  http.addHeader("User-Agent",    "humanlatch-arduino/0.1.0");

  // Build JSON body
  StaticJsonDocument<512> doc;
  doc["action_type"] = actionType;
  doc["target"]      = target;
  doc["summary"]     = summary;
  if (!payload.isNull())  doc["payload"]  = payload;
  if (!context.isNull())  doc["context"]  = context;

  String body;
  serializeJson(doc, body);

  int httpCode = http.POST(body);

  if (httpCode == 201) {
    String response = http.getString();
    StaticJsonDocument<256> resp;
    if (deserializeJson(resp, response) == DeserializationError::Ok) {
      result.id        = resp["id"].as<String>();
      result.status    = resp["status"].as<String>();
      result.riskScore = resp["risk_score"] | 0;
      result.ok        = true;
    }
  } else {
    Serial.printf("[HL] API error: HTTP %d\n", httpCode);
  }

  http.end();
  return result;
}

// ─── Setup ────────────────────────────────────────────────────────────────────

void setup() {
  Serial.begin(115200);
  pinMode(OUTPUT_PIN, OUTPUT);
  digitalWrite(OUTPUT_PIN, LOW);

  Serial.print("Connecting to WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected: " + WiFi.localIP().toString());
}

// ─── Main loop ────────────────────────────────────────────────────────────────

void loop() {
  Serial.println("\n[Robot] Requesting entry to maintenance zone...");

  // Build payload and context inline
  StaticJsonDocument<256> payloadDoc;
  JsonObject payload = payloadDoc.to<JsonObject>();
  payload["command"] = "enter_maintenance_zone";
  payload["speed"]   = "reduced";

  StaticJsonDocument<256> contextDoc;
  JsonObject context = contextDoc.to<JsonObject>();
  context["environment"]  = "factory";
  context["requested_by"] = "agent:cell-controller";
  context["domain"]       = "robotics";

  HLDecision decision = proposeAction(
    "robot.motion.execute",
    "cell-7-arm-a",
    "Move robot arm into maintenance zone — requires human confirmation",
    payload,
    context
  );

  if (!decision.ok) {
    Serial.println("[Robot] Could not reach HumanLatch — motion halted.");
    delay(10000);
    return;
  }

  Serial.printf("[HL] Status: %s  Risk: %d\n",
    decision.status.c_str(), decision.riskScore);

  if (decision.status == "approved_auto") {
    Serial.println("[Robot] Auto-approved — executing motion.");
    digitalWrite(OUTPUT_PIN, HIGH);
    delay(3000);
    digitalWrite(OUTPUT_PIN, LOW);

  } else if (decision.status == "pending_approval") {
    Serial.println("[Robot] Waiting for human approval in dashboard...");
    Serial.println("[Robot] Motion halted until approved.");
    // In production: poll GET /api/v1/actions/{id} until status changes,
    // or listen for a webhook event on your server and signal the device.

  } else {
    Serial.printf("[Robot] Motion blocked: %s\n", decision.status.c_str());
  }

  delay(30000);  // Wait 30 s before next loop iteration
}
