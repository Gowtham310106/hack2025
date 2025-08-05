# yolov8_detect.py
from ultralytics import YOLO
import serial
import time
import cv2

# Load the YOLOv8 model
model = YOLO("yolov8n.pt")  # use 'n' version for speed

# Set up serial communication with Arduino
arduino = serial.Serial('COM3', 9600)  # change COM port as per system
time.sleep(2)

# Start video capture
cap = cv2.VideoCapture(0)

def send_signal(signal):
    print(f"Sending to Arduino: {signal}")
    arduino.write(signal.encode())

while True:
    ret, frame = cap.read()
    if not ret:
        break

    results = model.predict(source=frame, show=True, conf=0.4)

    for r in results:
        for c in r.boxes.cls:
            label = model.names[int(c)]

            if label in ["person", "car", "bus", "truck", "bicycle", "motorbike", "animal"]:
                send_signal("DETECTED")
                break
        else:
            send_signal("CLEAR")

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
arduino.close()
cv2.destroyAllWindows()
