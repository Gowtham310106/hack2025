#!/usr/bin/env python3
"""
Setup script for Animal Detection System
This script will help you set up the required directories and files.
"""

import os
import sys
import urllib.request
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def create_directories():
    """Create necessary directories"""
    directories = ['animal_sounds', 'videos', 'templates']
    
    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory)
            logger.info(f"Created directory: {directory}")
        else:
            logger.info(f"Directory already exists: {directory}")

def create_placeholder_sounds():
    """Create placeholder sound files or download them"""
    sounds_dir = 'animal_sounds'
    
    # For now, we'll create simple text files as placeholders
    # In a real setup, you'd want to download actual sound files
    sound_files = {
        'cow.mp3': 'Placeholder for cow sound - replace with actual MP3 file',
        'elephant.mp3': 'Placeholder for elephant sound - replace with actual MP3 file'
    }
    
    for filename, content in sound_files.items():
        filepath = os.path.join(sounds_dir, filename)
        if not os.path.exists(filepath):
            # Create a text placeholder file
            placeholder_path = filepath.replace('.mp3', '_placeholder.txt')
            with open(placeholder_path, 'w') as f:
                f.write(content)
            logger.info(f"Created placeholder: {placeholder_path}")
            logger.warning(f"Please replace {placeholder_path} with actual {filename}")
        else:
            logger.info(f"Sound file already exists: {filepath}")

def create_sample_template():
    """Create a basic HTML template if it doesn't exist"""
    template_path = os.path.join('templates', 'control.html')
    
    if not os.path.exists(template_path):
        # Use the enhanced template from our artifacts
        basic_template = '''<!DOCTYPE html>
<html>
<head>
    <title>Animal Control Panel</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        .button { padding: 10px 20px; margin: 10px; font-size: 16px; cursor: pointer; }
        .on { background-color: #4CAF50; color: white; }
        .off { background-color: #f44336; color: white; }
    </style>
</head>
<body>
    <h2>Manual Control Panel</h2>
    <form method="post" action="/control">
        <button name="pump" type="submit" class="button {{ 'off' if pump_on else 'on' }}">
            {{ 'Turn Pump OFF' if pump_on else 'Turn Pump ON' }}
        </button>
        <button name="sound" type="submit" class="button {{ 'off' if sound_on else 'on' }}">
            {{ 'Turn Sound OFF' if sound_on else 'Turn Sound ON' }}
        </button>
    </form>
    
    {% if total_detections %}
    <div>
        <h3>Statistics</h3>
        <p>Total Detections: {{ total_detections }}</p>
        <p>Detection Active: {{ detection_active }}</p>
    </div>
    {% endif %}
</body>
</html>'''
        
        with open(template_path, 'w') as f:
            f.write(basic_template)
        logger.info(f"Created basic template: {template_path}")
    else:
        logger.info(f"Template already exists: {template_path}")

def check_video_file():
    """Check if video file exists"""
    video_path = os.path.join('videos', 'cowvid.mp4')
    
    if not os.path.exists(video_path):
        logger.warning(f"Video file not found: {video_path}")
        logger.info("Please place your cowvid.mp4 file in the videos/ directory")
        
        # Create a placeholder info file
        info_path = os.path.join('videos', 'README.txt')
        with open(info_path, 'w') as f:
            f.write("""Place your video files here.

Expected file: cowvid.mp4

The video should contain footage of animals (cows, elephants, etc.) 
that you want to detect and deter.

Supported formats: MP4, AVI, MOV
Recommended resolution: 640x480 or higher
""")
        logger.info(f"Created info file: {info_path}")
    else:
        logger.info(f"Video file found: {video_path}")

def install_requirements():
    """Check and suggest package installations"""
    required_packages = [
        'ultralytics',
        'opencv-python', 
        'flask',
        'pygame',
        'torch'  # for YOLOv8
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            logger.info(f"✓ {package} is installed")
        except ImportError:
            missing_packages.append(package)
            logger.warning(f"✗ {package} is not installed")
    
    if missing_packages:
        logger.info("\nTo install missing packages, run:")
        logger.info(f"pip install {' '.join(missing_packages)}")
    else:
        logger.info("All required packages are installed!")

def create_simple_app():
    """Create a simplified version of the app for testing"""
    simple_app = '''#!/usr/bin/env python3
"""
Simplified Animal Detection App - For Testing
"""

from flask import Flask, render_template, request
import os
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Simple state variables
pump_on = False
sound_on = False
detection_active = True
total_detections = 0

@app.route('/')
def control_page():
    return render_template("control.html", 
                         pump_on=pump_on, 
                         sound_on=sound_on,
                         detection_active=detection_active,
                         total_detections=total_detections)

@app.route('/control', methods=['POST'])
def manual_control():
    global pump_on, sound_on
    
    if 'pump' in request.form:
        pump_on = not pump_on
        logger.info(f"Pump {'ON' if pump_on else 'OFF'}")
    
    if 'sound' in request.form:
        sound_on = not sound_on
        logger.info(f"Sound {'ON' if sound_on else 'OFF'}")
        
        # Test system beep when sound is activated
        if sound_on:
            try:
                import winsound
                winsound.Beep(1000, 300)
                logger.info("Played test beep")
            except:
                logger.info("Sound activated (no audio available)")
    
    return render_template("control.html", 
                         pump_on=pump_on, 
                         sound_on=sound_on,
                         detection_active=detection_active,
                         total_detections=total_detections)

if __name__ == '__main__':
    logger.info("Starting simplified test application...")
    logger.info("Open http://localhost:5000 in your browser")
    app.run(host="0.0.0.0", port=5000, debug=True)
'''
    
    simple_app_path = 'simple_app.py'
    if not os.path.exists(simple_app_path):
        with open(simple_app_path, 'w') as f:
            f.write(simple_app)
        logger.info(f"Created simplified app: {simple_app_path}")
        logger.info("You can test with: python simple_app.py")

def main():
    """Main setup function"""
    logger.info("Setting up Animal Detection System...")
    
    try:
        create_directories()
        create_placeholder_sounds()
        create_sample_template()
        check_video_file()
        create_simple_app()
        install_requirements()
        
        logger.info("\n" + "="*50)
        logger.info("Setup completed!")
        logger.info("\nNext steps:")
        logger.info("1. Install missing packages if any")
        logger.info("2. Place your cowvid.mp4 in the videos/ directory")
        logger.info("3. Add actual sound files (.mp3) to animal_sounds/")
        logger.info("4. Test with: python simple_app.py")
        logger.info("5. Run full app with: python app.py")
        
    except Exception as e:
        logger.error(f"Setup failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()