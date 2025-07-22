from ultralytics import YOLO
import cv2
import threading
from flask import Flask, render_template, request
from playsound import playsound
import time

# Load YOLO model
model = YOLO("yolov8n.pt")

# Video file path (replace with your video file name or path)
VIDEO_PATH = "videos/cowvid.mp4"  # make sure this path is correct

# Manual controls
pump_on = False
sound_on = False

app = Flask(__name__)

@app.route('/')
def control_page():
    return render_template("control.html", pump=pump_on, sound=sound_on)

@app.route('/control', methods=['POST'])
def manual_control():
    global pump_on, sound_on
    if 'pump' in request.form:
        pump_on = not pump_on
    if 'sound' in request.form:
        sound_on = not sound_on
    return render_template("control.html", pump=pump_on, sound=sound_on)

def detect_animals():
    global pump_on, sound_on
    cap = cv2.VideoCapture(VIDEO_PATH)
    while True:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # Restart video when done
            continue
        results = model.predict(frame, conf=0.5)

        for r in results:
            for box in r.boxes:
                cls = int(box.cls[0])
                name = r.names[cls]
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                width = x2 - x1
                distance = 1000 / width if width > 0 else 9999

                if name in ["cow", "elephant"]:
                    print(f"[ALERT] {name} detected at - {distance:.2f} cm")

                    if distance < 10:
                        if name == "cow":
                            threading.Thread(target=playsound, args=("animal_sounds/cow.mp3",)).start()
                        elif name == "elephant":
                            threading.Thread(target=playsound, args=("animal_sounds/elephant.mp3",)).start()
                        print("Pump activated due to animal proximity")
                        time.sleep(3)

                    if pump_on:
                        print("Manual Pump ON")

                    if sound_on:
                        threading.Thread(target=playsound, args=("animal_sounds/cow.mp3",)).start()

# Start detection thread
detect_thread = threading.Thread(target=detect_animals)
detect_thread.daemon = True
detect_thread.start()

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000)
