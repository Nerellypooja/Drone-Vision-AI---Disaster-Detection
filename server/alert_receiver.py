import os
import base64
import datetime
import json
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# 🗂️ Setup directories
RECEIVED_DIR = "received_alerts"
STATIC_DIR = "static"
ALERTS_JSON = os.path.join(STATIC_DIR, "alert_data.json")
os.makedirs(RECEIVED_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

# 🌍 Store alert list and latest drone coordinates
alerts = []
latest_coords = {"lat": 0.0, "lon": 0.0}


@app.route("/alert", methods=["POST"])
def receive_alert():
    data = request.get_json()
    
    # Determine type of alert (gesture or object detection)
    gesture = data.get("gesture")  # from fire SOS alerts
    detection_type = data.get("type")  # from flood/person detection
    coords = data.get("gps") or data.get("coordinates", {"lat": 0.0, "lon": 0.0})
    timestamp = data.get("timestamp", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))

    alert = {
        "timestamp": timestamp,
        "coords": coords,
    }

    # Fire gesture-based SOS
    if gesture:
        image_data = data.get("image", "")
        image_filename = f"sos_{timestamp}.png"
        image_path = os.path.join(RECEIVED_DIR, image_filename)
        if image_data:
            with open(image_path, "wb") as f:
                f.write(base64.b64decode(image_data))
        alert["gesture"] = gesture
        alert["image_path"] = image_path.replace("\\", "/")
        print(f"🔥 SOS Gesture Alert: {gesture}")

    # Flood/person detection alert
    elif detection_type:
        alert["type"] = detection_type
        alert["count"] = data.get("count", 0)
        alert["bboxes"] = data.get("bboxes", [])
        print(f"🌊 Detection Alert: {detection_type} x {alert['count']}")

    else:
        return jsonify({"status": "error", "message": "Unknown alert format"}), 400

    alerts.append(alert)

    with open(ALERTS_JSON, "w") as f:
        json.dump(alerts[-50:], f, indent=2)

    return jsonify({"status": "success", "message": "Alert received", "data": alert})

# 📤 All alerts JSON
@app.route("/alerts", methods=["GET"])
def get_alerts():
    return jsonify(alerts)

# 📍 Update drone’s current location
@app.route("/update_location", methods=["POST"])
def update_location():
    global latest_coords
    data = request.get_json()
    latest_coords = {"lat": data.get("lat", 0.0), "lon": data.get("lng", 0.0)}
    print(f"📡 Updated live location: {latest_coords}")
    return jsonify({"status": "updated"})

# 📄 Serve alert_data.json
@app.route("/alert_data.json")
def serve_alert_data():
    return send_from_directory(STATIC_DIR, "alert_data.json")

# 🗺️ Map frontend
@app.route("/map")
def map_view():
    return render_template("map.html")

# 🚀 Run the Flask app
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

