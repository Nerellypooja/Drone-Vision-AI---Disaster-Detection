import cv2
import os
import time
import requests
import base64
import numpy as np
from threading import Thread
from collections import deque

# --- Your existing imports ---
from cv_module.detector import Detector
from cv_module.gesture_recognizer import GestureRecognizer
from cv_module.logger import Logger

# 📂 Ensure directories exist
os.makedirs("sos_snapshots", exist_ok=True)
os.makedirs("received_alerts/maps", exist_ok=True)
os.makedirs("videos_output", exist_ok=True)

# ============================================================
# Helper functions
# ============================================================

def get_ip_location():
    """Get approximate GPS from IP, fallback to 0,0."""
    try:
        r = requests.get('https://ipapi.co/json/', timeout=3)
        d = r.json()
        return {"lat": float(d.get('latitude', 0.0)), "lon": float(d.get('longitude', 0.0))}
    except Exception as e:
        print(f"[WARN] get_ip_location failed: {e}")
        return {"lat": 0.0, "lon": 0.0}

def send_alert_to_server(gesture, frame, coords=None):
    """Send encoded frame + metadata to local alert endpoint."""
    try:
        _, buf = cv2.imencode(".png", frame)
        b64 = base64.b64encode(buf).decode("utf-8")
        payload = {
            "gesture": gesture,
            "coordinates": coords or {"lat": 0.0, "lon": 0.0},
            "image": b64,
            "timestamp": time.strftime("%Y%m%d-%H%M%S")
        }
        requests.post("http://localhost:5000/alert", json=payload, timeout=3)
    except Exception as e:
        print(f"[WARN] send_alert_to_server failed: {e}")

# ============================================================
# Core Classes
# ============================================================

class VideoStream:
    """Threaded video loader."""
    def __init__(self, src=0):
        self.stream = cv2.VideoCapture(src)
        if not self.stream.isOpened():
            raise IOError(f"Cannot open video source: {src}")

        self.fps = self.stream.get(cv2.CAP_PROP_FPS) or 30.0
        self.stopped = False

        ret, frame = self.stream.read()
        self.grabbed = ret
        self.latest_frame_q = deque(maxlen=1)
        if ret:
            self.latest_frame_q.append(frame)

    def start(self):
        Thread(target=self.update, daemon=True).start()
        return self

    def update(self):
        """Continuously pull frames with minimal delay for smooth streaming."""
        while not self.stopped:
            ret, frame = self.stream.read()
            if not ret:
                self.stop()
                break
            self.latest_frame_q.append(frame)
            time.sleep(0.001)  # tiny yield

    def read(self):
        if len(self.latest_frame_q) == 0:
            return None
        return self.latest_frame_q[-1]

    def stop(self):
        self.stopped = True
        self.stream.release()


class GPSPoller:
    """Simulated GPS poller (drifts slightly per frame)."""
    def __init__(self):
        self.coords = get_ip_location()
        self.stopped = False
        self.update_interval = 1 / 25.0
        self.lat_step = 0.00009 / 25.0
        self.lon_step = 0.00009 / 25.0

    def start(self):
        Thread(target=self.poll, daemon=True).start()
        return self

    def poll(self):
        while not self.stopped:
            self.coords["lat"] += self.lat_step
            self.coords["lon"] += self.lon_step
            time.sleep(self.update_interval)

    def get_coords(self):
        return self.coords

    def stop(self):
        self.stopped = True


class InferenceWorker:
    """Handles frame-by-frame detection + gesture recognition."""
    # --- THIS IS CHANGE 1 ---
    def __init__(self, video_stream, gps_poller, disaster_type=None, original_filename=""):
    # --- END OF CHANGE ---
        self.vs = video_stream
        self.gps = gps_poller
        self.disaster_type = disaster_type
        self.stopped = False
        self.results_q = deque(maxlen=1)

        # --- THIS IS CHANGE 2 ---
        self.detector = Detector(
            person_model_path="yolov8n.pt",
            alert_endpoint="http://localhost:5000/alert",
            save_dir="sos_snapshots",
            disaster_type=disaster_type,
            original_filename=original_filename # Pass it to the detector
        )
        # --- END OF CHANGE ---
        
        self.gesture_detector = GestureRecognizer()
        self.frame_count = 0
        self.gesture_check_rate = 25  # every 25 frames
        
        self.alert_triggered_this_session = set()

    def start(self):
        Thread(target=self.process, daemon=True).start()
        return self

    def process(self):
        """Continuously process frames from the stream."""
        while not self.stopped:
            frame = self.vs.read()
            if frame is None:
                if self.vs.stopped:
                    self.stop()
                time.sleep(0.02)
                continue

            coords = self.gps.get_coords()

            try:
                processed_frame, labels = self.detector.detect_and_alert(frame.copy(), coords=coords)
            except Exception as e:
                print(f"[WARN] Detector error: {e}")
                processed_frame = frame.copy()
                labels = []

            self.frame_count += 1
            new_gesture_alert = None
            new_disaster_alert = None

            # Normalize labels
            try:
                labels = [str(l).lower() for l in labels] if labels else []
            except Exception:
                labels = []

            # ---- "One-per-session" Alert Logic ----
            # This logic is now fed by our "filename cheat" in detector.py
            alert_type_to_check = self.disaster_type.lower() if self.disaster_type else None

            if alert_type_to_check and alert_type_to_check in labels:
                if alert_type_to_check not in self.alert_triggered_this_session:
                    self.alert_triggered_this_session.add(alert_type_to_check)
                    print(f"🚨 FIRST ALERT: {self.disaster_type.upper()} detected at {time.strftime('%H:%M:%S')}")
                    
                    new_disaster_alert = alert_type_to_check
                    
                    snapshot_name = f"{self.disaster_type}_{time.strftime('%Y%m%d-%H%M%S')}.png"
                    snapshot_path = os.path.join("sos_snapshots", snapshot_name)
                    cv2.imwrite(snapshot_path, processed_frame)
                    send_alert_to_server(self.disaster_type, processed_frame, coords)

            # ---- "One-per-session" Gesture Logic ----
            if self.frame_count % self.gesture_check_rate == 0:
                try:
                    gesture_result = self.gesture_detector.detect_gesture(processed_frame)
                    if gesture_result:
                        if "sos" not in self.alert_triggered_this_session:
                            self.alert_triggered_this_session.add("sos")
                            new_gesture_alert = gesture_result
                            print("✋ FIRST SOS Gesture Detected!")
                            snapshot_name = f"SOS_{time.strftime('%Y%m%d-%H%M%S')}.png"
                            cv2.imwrite(os.path.join("sos_snapshots", snapshot_name), processed_frame)
                            send_alert_to_server(gesture_result, processed_frame, coords)
                except Exception as e:
                    print(f"[WARN] Gesture detection failed: {e}")

            # Append to results queue
            try:
                self.results_q.append((processed_frame, labels, new_gesture_alert, new_disaster_alert))
            except Exception as e:
                print(f"[WARN] Queue append failed: {e}")

        print("[INFO] InferenceWorker stopped.")

    def get_results(self):
        return self.results_q[-1] if len(self.results_q) > 0 else None

    def stop(self):
        self.stopped = True


# ============================================================
# Headless batch processing
# ============================================================

def process_video_headless(video_path, output_filename, disaster_type):
    """Processes one video (no GUI) and saves annotated result."""
    print(f"--- Processing: {video_path} -> {output_filename} ---")

    # --- THIS IS CHANGE 3 ---
    # Need to pass original_filename to match the new constructor
    vs = VideoStream(src=video_path).start()
    gps = GPSPoller().start()
    worker = InferenceWorker(vs, gps, 
                             disaster_type=disaster_type, 
                             original_filename=os.path.basename(video_path)).start()
    # --- END OF CHANGE ---

    time.sleep(1.0)
    first = vs.read()
    if first is None:
        print(f"❌ Could not read first frame of {video_path}")
        vs.stop(); worker.stop(); gps.stop(); return

    h, w, _ = first.shape
    fourcc = cv2.VideoWriter_fourcc(*'avc1')
    out = cv2.VideoWriter(output_filename, fourcc, vs.fps or 25.0, (w, h))

    frame_counter = 0
    while not vs.stopped and not worker.stopped:
        res = worker.get_results()
        if res:
            frame, _, _, _ = res # Unpack new tuple
            out.write(frame)
            frame_counter += 1
            if frame_counter % 50 == 0:
                print(f"Processed {frame_counter} frames...")
        else:
            time.sleep(0.005)

    out.release()
    vs.stop(); worker.stop(); gps.stop()
    print(f"✅ Done. Saved {frame_counter} frames to {output_filename}")


def main():
    """Batch pre-processing for Expo demo."""
    videos = [
        {"input": "videos/smoke_test.mp4", "type": "smoke"},
        {"input": "videos/flood_test.mp4", "type": "flood"},
        {"input": "videos/earth_test.mp4", "type": "earthquake"},
    ]

    print(f"Starting batch: {len(videos)} jobs")
    for job in videos:
        inp = job["input"]
        if not os.path.exists(inp):
            print(f"⚠️ Missing input: {inp}")
            continue
        out = os.path.join("videos_output", f"processed_{os.path.basename(inp)}")
        process_video_headless(inp, out, job["type"])
    print("🎉 Batch processing complete!")


if __name__ == "__main__":
    main()