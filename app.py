from ultralytics import YOLO
import cv2
import threading
import time
import os
import logging
from datetime import datetime
from flask import Flask, render_template, request, jsonify
import pygame

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('animal_detection.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class AnimalDetectionSystem:
    def __init__(self):
        # Initialize pygame mixer
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            logger.info("Pygame mixer initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize pygame mixer: {e}")
        
        # Load YOLO model
        try:
            self.model = YOLO("yolov8n.pt")
            logger.info("YOLO model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise
        
        # Configuration
        self.VIDEO_PATH = "videos/cowvid.mp4"
        self.SOUND_DIR = "animal_sounds"
        self.CONFIDENCE_THRESHOLD = 0.5
        self.PROXIMITY_THRESHOLD = 10  # cm
        self.COOLDOWN_TIME = 3  # seconds
        
        # State variables
        self.pump_on = False
        self.sound_on = False
        self.system_running = True
        self.detection_active = True
        
        # Detection statistics
        self.detection_count = 0
        self.last_detection_time = None
        self.detection_history = []
        
        # Thread safety
        self.state_lock = threading.Lock()
        self.detection_lock = threading.Lock()
        
        # Verify required directories and files
        self._verify_setup()
    
    def _verify_setup(self):
        """Verify that all required files and directories exist"""
        # Check video file
        if not os.path.exists(self.VIDEO_PATH):
            logger.warning(f"Video file not found: {self.VIDEO_PATH}")
        
        # Check and create sound directory
        if not os.path.exists(self.SOUND_DIR):
            logger.warning(f"Sound directory not found: {self.SOUND_DIR}")
            os.makedirs(self.SOUND_DIR, exist_ok=True)
            logger.info(f"Created sound directory: {self.SOUND_DIR}")
        
        # Check for sound files
        required_sounds = ["cow.mp3", "elephant.mp3"]
        for sound_file in required_sounds:
            sound_path = os.path.join(self.SOUND_DIR, sound_file)
            if not os.path.exists(sound_path):
                logger.warning(f"Sound file not found: {sound_path}")
    
    def play_sound(self, sound_file, volume=0.7):
        """Play sound with error handling and volume control"""
        if not self.sound_on and "manual" not in sound_file.lower():
            logger.info("Sound is disabled, skipping playback")
            return False
            
        try:
            sound_path = os.path.join(self.SOUND_DIR, sound_file)
            if not os.path.exists(sound_path):
                logger.error(f"Sound file not found: {sound_path}")
                # Try to create a placeholder sound or use system beep
                logger.info("Attempting to use system alert sound")
                try:
                    import winsound
                    winsound.Beep(1000, 500)  # 1000Hz for 500ms
                    return True
                except:
                    logger.error("No sound system available")
                return False
            
            pygame.mixer.music.set_volume(volume)
            pygame.mixer.music.load(sound_path)
            pygame.mixer.music.play()
            
            logger.info(f"Started playing sound: {sound_file}")
            
            # Wait for sound to finish playing
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)
                if not self.system_running:
                    pygame.mixer.music.stop()
                    break
            
            logger.info(f"Successfully played sound: {sound_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error playing sound {sound_file}: {e}")
            # Fallback to system beep
            try:
                import winsound
                winsound.Beep(800, 300)
                return True
            except:
                pass
            return False
    
    def calculate_distance(self, box_width):
        """Calculate approximate distance based on bounding box width"""
        if box_width > 0:
            # Simple distance estimation (adjust based on your camera setup)
            estimated_distance = max(1000 / box_width, 1)
            return min(estimated_distance, 9999)  # Cap at reasonable maximum
        return 9999
    
    def log_detection(self, animal_name, distance, action_taken):
        """Log detection event with timestamp"""
        detection_event = {
            'timestamp': datetime.now().isoformat(),
            'animal': animal_name,
            'distance': distance,
            'action': action_taken
        }
        
        with self.detection_lock:
            self.detection_history.append(detection_event)
            # Keep only last 100 detections
            if len(self.detection_history) > 100:
                self.detection_history.pop(0)
            
            self.detection_count += 1
            self.last_detection_time = datetime.now()
        
        logger.info(f"Detection logged: {animal_name} at {distance:.2f}cm - {action_taken}")
    
    def detect_animals(self):
        """Main animal detection loop"""
        logger.info("Starting animal detection...")
        
        try:
            cap = cv2.VideoCapture(self.VIDEO_PATH)
            if not cap.isOpened():
                logger.error(f"Failed to open video: {self.VIDEO_PATH}")
                return
            
            # Set video properties for better performance (handle different OpenCV versions)
            try:
                cap.set(cv2.CAP_PROP_BUFFER_SIZE, 1)
            except AttributeError:
                # Fallback for older OpenCV versions
                pass
            
            frame_count = 0
            last_action_time = 0
            
            while self.system_running:
                ret, frame = cap.read()
                if not ret:
                    # Restart video from beginning
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    logger.info("Video restarted from beginning")
                    continue
                
                frame_count += 1
                current_time = time.time()
                
                # Skip frames for performance (process every 5th frame)
                if frame_count % 5 != 0:
                    continue
                
                if not self.detection_active:
                    time.sleep(0.1)
                    continue
                
                try:
                    # Run YOLO detection
                    results = self.model.predict(frame, conf=self.CONFIDENCE_THRESHOLD, verbose=False)
                    
                    for r in results:
                        for box in r.boxes:
                            cls = int(box.cls[0])
                            animal_name = r.names[cls].lower()
                            confidence = float(box.conf[0])
                            
                            # Get bounding box coordinates
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            box_width = x2 - x1
                            distance = self.calculate_distance(box_width)
                            
                            # Check if it's an animal we're monitoring
                            if animal_name in ["cow", "elephant", "person", "dog", "cat"]:
                                logger.info(f"Detected {animal_name} (conf: {confidence:.2f}) at ~{distance:.2f}cm")
                                
                                action_taken = "Monitoring"
                                
                                # Automatic response for close proximity
                                if distance < self.PROXIMITY_THRESHOLD and (current_time - last_action_time) > self.COOLDOWN_TIME:
                                    sound_file = self._get_sound_file(animal_name)
                                    if sound_file:
                                        threading.Thread(
                                            target=self.play_sound, 
                                            args=(sound_file,), 
                                            daemon=True
                                        ).start()
                                        action_taken = f"Auto-deterrent activated ({sound_file})"
                                    
                                    # Simulate pump activation
                                    logger.info("🚨 PUMP ACTIVATED - Animal too close!")
                                    action_taken += " + Pump activated"
                                    last_action_time = current_time
                                
                                # Manual controls
                                with self.state_lock:
                                    if self.pump_on:
                                        logger.info("💧 Manual Pump ON")
                                        action_taken += " + Manual pump"
                                    
                                    if self.sound_on:
                                        logger.info(f"🔊 Manual sound activated for {animal_name}")
                                        sound_file = self._get_sound_file(animal_name)
                                        if sound_file:
                                            threading.Thread(
                                                target=self.play_sound, 
                                                args=(sound_file,), 
                                                daemon=True
                                            ).start()
                                            action_taken += " + Manual sound"
                                        else:
                                            # Use system beep as fallback
                                            try:
                                                import winsound
                                                winsound.Beep(1500, 200)
                                                action_taken += " + System beep"
                                            except:
                                                logger.error("No sound available")
                                
                                # Log the detection
                                self.log_detection(animal_name, distance, action_taken)
                
                except Exception as e:
                    logger.error(f"Error during detection: {e}")
                    continue
                
                # Small delay to prevent excessive CPU usage
                time.sleep(0.1)
        
        except Exception as e:
            logger.error(f"Critical error in detection loop: {e}")
        finally:
            cap.release()
            logger.info("Detection loop ended")
    
    def _get_sound_file(self, animal_name):
        """Get appropriate sound file for detected animal"""
        sound_map = {
            "cow": "cow.mp3",
            "elephant": "elephant.mp3",
            "person": "cow.mp3",  # Default sound for people
            "dog": "cow.mp3",     # Default sound for dogs
            "cat": "cow.mp3"      # Default sound for cats
        }
        return sound_map.get(animal_name.lower())
    
    def get_system_status(self):
        """Get current system status"""
        with self.state_lock:
            with self.detection_lock:
                return {
                    'pump_on': self.pump_on,
                    'sound_on': self.sound_on,
                    'detection_active': self.detection_active,
                    'total_detections': self.detection_count,
                    'last_detection': self.last_detection_time.isoformat() if self.last_detection_time else None,
                    'recent_detections': self.detection_history[-10:]  # Last 10 detections
                }
    
    def toggle_pump(self):
        """Toggle pump state"""
        with self.state_lock:
            self.pump_on = not self.pump_on
            logger.info(f"Pump {'activated' if self.pump_on else 'deactivated'} manually")
            return self.pump_on
    
    def toggle_sound(self):
        """Toggle sound state"""
        with self.state_lock:
            self.sound_on = not self.sound_on
            logger.info(f"Sound {'activated' if self.sound_on else 'deactivated'} manually")
            return self.sound_on
    
    def toggle_detection(self):
        """Toggle detection system on/off"""
        self.detection_active = not self.detection_active
        logger.info(f"Detection system {'activated' if self.detection_active else 'deactivated'}")
        return self.detection_active
    
    def shutdown(self):
        """Gracefully shutdown the system"""
        logger.info("Shutting down animal detection system...")
        self.system_running = False
        pygame.mixer.quit()

# Initialize the detection system
detection_system = AnimalDetectionSystem()

# Flask application
app = Flask(__name__)

@app.route('/')
def control_page():
    """Main control page"""
    status = detection_system.get_system_status()
    return render_template("control.html", **status)

@app.route('/control', methods=['POST'])
def manual_control():
    """Handle manual control actions"""
    try:
        if 'pump' in request.form:
            detection_system.toggle_pump()
        
        if 'sound' in request.form:
            detection_system.toggle_sound()
        
        if 'detection' in request.form:
            detection_system.toggle_detection()
        
        status = detection_system.get_system_status()
        return render_template("control.html", **status)
    
    except Exception as e:
        logger.error(f"Error in manual control: {e}")
        return render_template("control.html", error=str(e))

@app.route('/api/status')
def api_status():
    """API endpoint for system status"""
    return jsonify(detection_system.get_system_status())

@app.route('/api/test-sound/<animal>')
def test_sound(animal):
    """Test sound for specific animal"""
    sound_file = detection_system._get_sound_file(animal)
    if sound_file:
        threading.Thread(
            target=detection_system.play_sound, 
            args=(sound_file,), 
            daemon=True
        ).start()
        return jsonify({"status": "success", "message": f"Playing {animal} sound"})
    else:
        return jsonify({"status": "error", "message": f"No sound file for {animal}"})

@app.route('/shutdown', methods=['POST'])
def shutdown():
    """Shutdown the system"""
    detection_system.shutdown()
    return jsonify({"status": "success", "message": "System shutting down..."})

@app.errorhandler(Exception)
def handle_error(error):
    """Global error handler"""
    logger.error(f"Unhandled error: {error}")
    return render_template("control.html", error="An unexpected error occurred"), 500

def main():
    """Main application entry point"""
    try:
        # Start detection thread
        detect_thread = threading.Thread(target=detection_system.detect_animals, daemon=True)
        detect_thread.start()
        logger.info("Detection thread started")
        
        # Start Flask app
        logger.info("Starting Flask application on http://0.0.0.0:5000")
        app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
    
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
    finally:
        detection_system.shutdown()

if __name__ == '__main__':
    main()