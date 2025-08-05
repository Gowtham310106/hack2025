#include <Servo.h>
#include <ArduinoJson.h>

#define trigPin 9
#define echoPin 10

int redLed = 2;
int yellowLed = 3;
int greenLed = 4;

Servo gateServo;

String inputString = "";
bool objectDetected = false;

void setup() {
  Serial.begin(9600);

  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);

  pinMode(redLed, OUTPUT);
  pinMode(yellowLed, OUTPUT);
  pinMode(greenLed, OUTPUT);

  gateServo.attach(6);
  gateServo.write(90);  // Open gate by default

  Serial.println("✅ Arduino Ready");
}

void loop() {
  readUltrasonicDistance();
  handleSerialInput();
  delay(500);
}

void handleSerialInput() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      processJSON(inputString);
      inputString = "";
    } else {
      inputString += c;
    }
  }
}

void processJSON(String jsonData) {
  StaticJsonDocument<200> doc;
  DeserializationError error = deserializeJson(doc, jsonData);

  if (error) {
    Serial.println("❌ JSON Parse Failed");
    return;
  }

  String status = doc["status"];

  if (status == "DETECTED") {
    objectDetected = true;
  } else if (status == "CLEAR") {
    objectDetected = false;
  }
}

void readUltrasonicDistance() {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);

  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  long duration = pulseIn(echoPin, HIGH);
  int distance = duration * 0.034 / 2; // cm

  Serial.print("📏 Distance: ");
  Serial.print(distance);
  Serial.println(" cm");

  if (!objectDetected) {
    digitalWrite(redLed, LOW);
    digitalWrite(yellowLed, LOW);
    digitalWrite(greenLed, LOW);
    gateServo.write(90);  // Open
    return;
  }

  if (distance > 300) {
    digitalWrite(redLed, LOW);
    digitalWrite(yellowLed, LOW);
    digitalWrite(greenLed, HIGH);
    gateServo.write(90);  // Open
  } else if (distance > 150 && distance <= 300) {
    digitalWrite(redLed, LOW);
    digitalWrite(yellowLed, HIGH);
    digitalWrite(greenLed, LOW);
    gateServo.write(0);  // Close gate
  } else if (distance > 90 && distance <= 150) {
    digitalWrite(redLed, HIGH);
    digitalWrite(yellowLed, LOW);
    digitalWrite(greenLed, LOW);
    gateServo.write(0);
  } else if (distance <= 90) {
    // Red LED Blink
    digitalWrite(redLed, HIGH);
    delay(200);
    digitalWrite(redLed, LOW);
    delay(200);
    gateServo.write(0);
  }
}
