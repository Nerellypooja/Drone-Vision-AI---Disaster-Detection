import streamlit as st
import cv2
import os
import time
import warnings
from threading import Thread
from main_cv import VideoStream, GPSPoller, InferenceWorker, send_alert_to_server
from cv_module.map_visualizer import MapVisualizer
import numpy as np
import streamlit.components.v1 as components

warnings.filterwarnings("ignore", category=DeprecationWarning)

# --- Constants ---
TEMP_VIDEO_PATH = "temp_video.mp4"
os.makedirs("sos_snapshots", exist_ok=True)

# --- Streamlit setup ---
st.set_page_config(page_title="🚁 Drone Vision AI", layout="wide")
st.title("🚁 Drone Vision AI - Disaster Detection Dashboard")

# --- Session state ---
if 'running' not in st.session_state:
    st.session_state.running = False
if 'stop_requested' not in st.session_state:
    st.session_state.stop_requested = False
    
# --- CHANGE 1: Rename 'live_alerts' to 'all_alerts' for clarity ---
if 'all_alerts' not in st.session_state:
    st.session_state.all_alerts = []
# --- END OF CHANGE ---

if 'alert_triggered_this_session' not in st.session_state:
    st.session_state.alert_triggered_this_session = set()

# --- Sidebar ---
st.sidebar.header("🎥 Video & Disaster Settings")
video_file = st.sidebar.file_uploader("Upload a video", type=["mp4", "avi", "mov"])

col1, col2 = st.sidebar.columns(2)
with col1:
    if st.button("🚀 Start Detection", disabled=st.session_state.running):
        st.session_state.running = True
        st.session_state.stop_requested = False
        
        # --- CHANGE 2: We ONLY clear the 'triggered' set, NOT the main list ---
        # st.session_state.live_alerts = [] # <-- This was the bug
        st.session_state.alert_triggered_this_session.clear() 
        # --- END OF CHANGE ---
        
        st.rerun()

with col2:
    if st.button("🛑 Stop Detection", disabled=not st.session_state.running):
        st.session_state.running = False
        st.session_state.stop_requested = True

# --- Main tabs ---
tab1, tab2 = st.tabs(["Detection Feed 📹", "Alerts Log 🚨"])
with tab1:
    frame_placeholder = st.empty()
    alert_placeholder = st.empty()
with tab2:
    alerts_container = st.empty()

# --- Helpers ---
def add_alert(alert_type, frame, coords):
    if alert_type in st.session_state.alert_triggered_this_session:
        return 
    st.session_state.alert_triggered_this_session.add(alert_type)

    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    alert_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    
    # --- CHANGE 3: Add to our new 'all_alerts' persistent list ---
    st.session_state.all_alerts.append({
        "type": alert_type,
        "image": alert_image,
        "location": coords,
        "time": timestamp
    })
    # --- END OF CHANGE ---
    print(f"✅ UI: Added alert for {alert_type}")

# --- Main loop ---
if st.session_state.running:
    if video_file is None:
        st.warning("⚠️ Please upload a video first.")
        st.session_state.running = False
    else:
        # Automatically determine disaster_type from filename
        filename_lower = video_file.name.lower()
        disaster_type = None
        
        if "smoke" in filename_lower:
            disaster_type = "smoke"
        elif "flood" in filename_lower:
            disaster_type = "flood"
        elif "earth" in filename_lower:
            disaster_type = "earthquake"

        # if disaster_type:
        #     st.sidebar.info(f"Detected Disaster: **{disaster_type.title()}**")
        # else:
        #     st.sidebar.warning("No disaster type in filename. Running person/gesture detection only.")

        # Save uploaded video temporarily
        with open(TEMP_VIDEO_PATH, "wb") as f:
            f.write(video_file.read())
        time.sleep(0.1)  # ensure file is written

        # --- Initialize pipeline ---
        vs = None
        gps = None
        infer = None
        visualizer = None
        setup_ok = False

        try:
            vs = VideoStream(TEMP_VIDEO_PATH)
            if not vs.grabbed or vs.latest_frame_q[0] is None:
                st.error("❌ Could not read first frame. Video corrupt or inaccessible?")
            else:
                vs.start()
                gps = GPSPoller().start()
                
                infer = InferenceWorker(vs, gps, 
                                        disaster_type=disaster_type, 
                                        original_filename=video_file.name).start()
                                        
                visualizer = MapVisualizer(gps)
                setup_ok = True
                st.sidebar.success("✅ Detection pipeline started...")
        except Exception as e:
            st.error(f"❌ Error initializing detection pipeline: {e}")

        # --- Frame processing loop ---
        if setup_ok:
            alert_msg = ""
            last_alert_display_time = 0
            alert_display_duration = 5  # seconds

            try:
                while st.session_state.running and not st.session_state.stop_requested:
                    frame = vs.read()
                    if frame is None:
                        if vs.stopped:
                            st.sidebar.info("ℹ️ Video ended.")
                            st.session_state.running = False
                            break
                        time.sleep(0.001)
                        continue

                    # Inference
                    results = infer.get_results()
                    current_coords = gps.get_coords() if gps else None
                    
                    if not results:
                        time.sleep(0.001)
                        continue
                        
                    processed_frame, labels, new_gesture, new_disaster = results
                    display_frame = processed_frame
                    
                    alert_this_frame = ""
                    
                    # Disaster detection event
                    if new_disaster:
                        alert_this_frame = f"🚨 {new_disaster.upper()} DETECTED!"
                        add_alert(new_disaster, processed_frame, current_coords)
                        if visualizer:
                            visualizer.mark_zone(new_disaster)

                    # SOS gesture event
                    if new_gesture:
                        alert_this_frame = "🆘 SOS ALERT!"
                        add_alert("SOS", processed_frame, current_coords)
                        if visualizer:
                            visualizer.mark_zone("sos")

                    # Show alert overlay
                    if alert_this_frame:
                        alert_msg = alert_this_frame
                        last_alert_display_time = time.time()
                        alert_placeholder.warning(alert_msg)
                    elif time.time() - last_alert_display_time > alert_display_duration:
                        alert_msg = ""
                        alert_placeholder.empty()

                    if alert_msg:
                        cv2.putText(display_frame, alert_msg, (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)

                    # Display frame
                    display_rgb = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
                    frame_placeholder.image(display_rgb, channels="RGB")

                    # Update alerts container (now reads from 'all_alerts')
                    with alerts_container.container():
                        st.subheader("Alert History (All Videos)")
                        if not st.session_state.all_alerts:
                            st.info("No alerts detected.")

                        for alert in reversed(st.session_state.all_alerts):
                            with st.expander(f"ALERT: {alert['type'].upper()} - {alert['time']}", expanded=True):
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.image(alert["image"], caption="Snapshot")
                                with col2:
                                    st.write("**Disaster Type:**", alert["type"].upper())
                                    st.write("**Live Alert Map:**")
                                    components.iframe("http://127.0.0.1:5000/map", height=300, scrolling=True)
                                    if alert['location']:
                                        st.write(f"_(Approx. GPS: {alert['location'].get('lat',0.0):.4f}, "
                                                 f"{alert['location'].get('lon',0.0):.4f})_")
                                st.success("✅ Alert logged")

                    time.sleep(0.001)  # minimal sleep

            except Exception as e:
                st.error(f"❌ Runtime error: {e}")

            finally:
                # Clean up
                if vs:
                    vs.stop()
                if gps:
                    gps.stop()
                if infer:
                    infer.stop()
                st.session_state.running = False
                st.session_state.stop_requested = False
                if os.path.exists(TEMP_VIDEO_PATH):
                    os.remove(TEMP_VIDEO_PATH)
                st.sidebar.success("✅ Pipeline stopped.")
                st.rerun()

# --- Alerts log (for idle state) ---
if not st.session_state.running:
    with alerts_container.container():
        st.subheader("Alert History (All Videos)")
        if not st.session_state.all_alerts:
            st.info("No alerts detected.")
        
        # This will now show the persistent list
        for alert in reversed(st.session_state.all_alerts):
            with st.expander(f"ALERT: {alert['type'].upper()} - {alert['time']}", expanded=True):
                col1, col2 = st.columns(2)
                with col1:
                    st.image(alert["image"], caption="Snapshot")
                with col2:
                    st.write("**Disaster Type:**", alert["type"].upper())
                    st.write("**Live Alert Map:**")
                    components.iframe("http://127.0.0.1:5000/map", height=300, scrolling=True)
                    if alert['location']:
                        st.write(f"_(Approx. GPS: {alert['location'].get('lat',0.0):.4f}, "
                                 f"{alert['location'].get('lon',0.0):.4f})_")
                    st.success("✅ Alert logged")

# --- Idle state ---
if not st.session_state.running:
    frame_placeholder.info("Upload a video and press 'Start Detection' to begin.")