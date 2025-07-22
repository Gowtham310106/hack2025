#!/usr/bin/env python3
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
