import cv2
import time
import json
import serial
import threading
from collections import defaultdict
from ultralytics import YOLO

# Load YOLOv8 model
print("🔄 Loading YOLO model...")
model = YOLO("yolov8l.pt")
print("✅ YOLO model loaded")

# Connect to Arduino
try:
    arduino = serial.Serial('COM3', 9600, timeout=1)
    time.sleep(2)
    print("✅ Arduino connected")
    arduino_connected = True
except Exception as e:
    print(f"❌ Arduino not connected: {e}")
    arduino_connected = False

# Config
VIDEO_SOURCE = 0  # 0 for webcam
focal_length = 800  # Adjust for your camera

# Real-world object heights (cm)
object_heights = {
    "person": 170,
    "car": 150,
    "truck": 250,
    "bus": 280,
    "motorcycle": 120,
    "bicycle": 120,
    "train": 400  # Added train detection
}
target_classes = set(object_heights.keys())

# Tracking variables
detection_history = defaultdict(list)
last_clear_sent = 0
current_detections = []
detection_lock = threading.Lock()

# ROI Setup
def define_roi(frame):
    """Define Region of Interest for railway track"""
    h, w = frame.shape[:2]
    x1 = int(w * 0.2)
    y1 = int(h * 0.3)
    x2 = int(w * 0.8)
    y2 = int(h * 0.9)
    return (x1, y1, x2, y2)

def is_in_roi(bbox, roi, min_overlap=0.3):
    """Check if bounding box overlaps with ROI by minimum percentage"""
    x1, y1, x2, y2 = bbox
    rx1, ry1, rx2, ry2 = roi

    # Calculate overlap
    overlap_x = max(0, min(x2, rx2) - max(x1, rx1))
    overlap_y = max(0, min(y2, ry2) - max(y1, ry1))
    overlap_area = overlap_x * overlap_y
    box_area = (x2 - x1) * (y2 - y1)

    return (overlap_area / box_area) > min_overlap if box_area > 0 else False

def calculate_distance(bbox_height, name):
    """Calculate distance based on object height in pixels"""
    if bbox_height <= 0:
        return 9999
    real_height = object_heights.get(name, 150)
    distance = (real_height * focal_length) / bbox_height
    return min(distance, 10000)  # Cap at 10 meters

def filter_detections(detections, confidence_threshold=0.6):
    """Filter detections based on confidence and stability"""
    filtered = []
    current_time = time.time()
    
    for detection in detections:
        name = detection['name']
        confidence = detection.get('confidence', 0.5)
        
        # Skip low confidence detections
        if confidence < confidence_threshold:
            continue
            
        # Add to history for stability checking
        detection_history[name].append(current_time)
        
        # Keep only recent detections (last 2 seconds)
        detection_history[name] = [t for t in detection_history[name] if current_time - t < 2.0]
        
        # Only consider stable detections (seen multiple times in recent history)
        if len(detection_history[name]) >= 2:
            filtered.append(detection)
    
    return filtered

def send_to_arduino(status, name, distance, confidence=0.0):
    """Send detection data to Arduino with error handling"""
    global last_clear_sent
    
    current_time = time.time()
    
    # Avoid spam sending CLEAR messages
    if status == "CLEAR" and current_time - last_clear_sent < 1.0:
        return
    
    if status == "CLEAR":
        last_clear_sent = current_time
    
    if not arduino_connected:
        print(f"[SIM] {status} - {name} at {distance:.1f}cm (conf: {confidence:.2f})")
        return
    
    try:
        data = {
            "status": status,
            "object": name,
            "distance": round(distance, 1),
            "confidence": round(confidence, 2),
            "timestamp": int(current_time)
        }
        message = json.dumps(data) + '\n'
        arduino.write(message.encode())
        arduino.flush()  # Ensure data is sent immediately
        print(f"📤 Sent: {status} - {name} at {distance:.1f}cm (conf: {confidence:.2f})")
    except Exception as e:
        print(f"❌ Arduino error: {e}")

def draw_overlay(frame, detections, roi):
    """Draw detection overlay on frame"""
    h, w = frame.shape[:2]
    
    # Draw ROI
    x1, y1, x2, y2 = roi
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
    cv2.putText(frame, "RAILWAY TRACK ZONE", (x1, y1 - 10), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

    # Draw detection count
    cv2.putText(frame, f"Detections: {len(detections)}", (10, 30), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    # Draw timestamp
    cv2.putText(frame, f"Time: {time.strftime('%H:%M:%S')}", (10, h - 10), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    # Draw objects
    for i, d in enumerate(detections):
        x1, y1, x2, y2 = d["bbox"]
        name = d['name']
        distance = d['distance']
        confidence = d.get('confidence', 0.0)
        
        # Color based on distance and danger level
        if distance < 100:
            color = (0, 0, 255)  # Red - Critical
            danger_level = "CRITICAL"
        elif distance < 200:
            color = (0, 165, 255)  # Orange - Warning
            danger_level = "WARNING"
        else:
            color = (0, 255, 0)  # Green - Safe
            danger_level = "SAFE"
        
        # Draw bounding box
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        
        # Draw labels
        label = f"{name.upper()} ({confidence:.2f})"
        distance_label = f"{distance:.0f}cm - {danger_level}"
        
        # Label background
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
        cv2.rectangle(frame, (x1, y1 - 40), (x1 + label_size[0] + 10, y1), color, -1)
        
        # Label text
        cv2.putText(frame, label, (x1 + 5, y1 - 25), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, distance_label, (x1 + 5, y1 - 5), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    
    return frame

def process_detections():
    """Background thread to process detection queue"""
    global current_detections, last_clear_sent
    
    while True:
        try:
            with detection_lock:
                detections = current_detections.copy()
            
            current_time = time.time()
            
            if detections:
                # Send detection for closest/most critical object
                closest = min(detections, key=lambda x: x['distance'])
                send_to_arduino("DETECTED", closest['name'], 
                              closest['distance'], closest.get('confidence', 0.0))
            else:
                # Send clear signal if no detections for 2 seconds
                if current_time - last_clear_sent > 2.0:
                    send_to_arduino("CLEAR", "none", 0)
            
            time.sleep(0.5)  # Process every 500ms
            
        except Exception as e:
            print(f"❌ Detection processing error: {e}")
            time.sleep(1)

def detect_railway_objects():
    """Main detection function"""
    global current_detections
    
    # Start detection processing thread
    detection_thread = threading.Thread(target=process_detections, daemon=True)
    detection_thread.start()
    
    # Initialize video capture
    cap = cv2.VideoCapture(VIDEO_SOURCE)
    if not cap.isOpened():
        print("❌ Could not access camera/video")
        return

    # Set camera properties for better performance
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)

    print("🚦 Railway Object Detection Started")
    print("Controls: 'Q' to quit, 'R' to reset ROI, 'S' to save frame")

    roi = None
    frame_count = 0
    fps_start_time = time.time()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("❌ Failed to read frame")
                break

            frame_count += 1
            
            # Define ROI on first frame
            if roi is None:
                roi = define_roi(frame)
                print(f"📍 ROI defined: {roi}")

            # Run YOLO detection every 3rd frame for performance
            if frame_count % 3 == 0:
                results = model.predict(frame, conf=0.4, verbose=False)
                detections = []

                for r in results:
                    if r.boxes is not None:
                        for box in r.boxes:
                            cls = int(box.cls[0])
                            name = r.names[cls]
                            confidence = float(box.conf[0])
                            
                            # Only process target classes
                            if name not in target_classes:
                                continue

                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            bbox_height = y2 - y1
                            
                            # Skip very small detections (likely noise)
                            if bbox_height < 20:
                                continue
                                
                            distance = calculate_distance(bbox_height, name)

                            # Check if object is in ROI
                            if is_in_roi((x1, y1, x2, y2), roi):
                                detections.append({
                                    "name": name,
                                    "distance": distance,
                                    "bbox": [x1, y1, x2, y2],
                                    "confidence": confidence
                                })

                # Filter and update current detections
                filtered_detections = filter_detections(detections)
                
                with detection_lock:
                    current_detections = filtered_detections

            # Draw overlay (use current detections)
            with detection_lock:
                display_detections = current_detections.copy()
            
            frame = draw_overlay(frame, display_detections, roi)
            
            # Show FPS
            if frame_count % 30 == 0:
                fps = 30 / (time.time() - fps_start_time)
                fps_start_time = time.time()
                print(f"📊 FPS: {fps:.1f}")

            # Display frame
            cv2.imshow("🚨 Railway Detection System", frame)

            # Handle key presses
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('r'):
                roi = define_roi(frame)
                print(f"📍 ROI reset: {roi}")
            elif key == ord('s'):
                filename = f"railway_detection_{int(time.time())}.jpg"
                cv2.imwrite(filename, frame)
                print(f"💾 Frame saved as {filename}")

    except KeyboardInterrupt:
        print("⚠️  Interrupted by user")
    except Exception as e:
        print(f"❌ Detection error: {e}")
    finally:
        # Cleanup
        cap.release()
        cv2.destroyAllWindows()
        
        if arduino_connected:
            send_to_arduino("CLEAR", "shutdown", 0)
            time.sleep(1)
            arduino.close()
            print("🔌 Arduino disconnected")

        print("✅ System shutdown complete")

if __name__ == "__main__":
    try:
        detect_railway_objects()
    except KeyboardInterrupt:
        print("⚠️  Interrupted by user")
    except Exception as e:
        print(f"❌ Error: {e}")