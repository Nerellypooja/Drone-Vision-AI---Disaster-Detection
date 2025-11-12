# import cv2
# import numpy as np
# import os

# class MapVisualizer:
#     def __init__(self, width=500, height=500, grid_size=20):
#         self.width = width
#         self.height = height
#         self.grid_size = grid_size
#         self.map = np.ones((height, width, 3), dtype=np.uint8) * 255
#         self.x = width // 2
#         self.y = height // 2
#         self.history = [(self.x, self.y)]

#         self.colors = {
#             "sos": (255, 0, 0),        # 🔵 Blue for SOS
#             "danger": (0, 0, 255),     # 🔴 Red for Fire/Person
#             "safe": (0, 255, 0),       # 🟢 Safe zone (optional)
#             "drone": (255, 0, 255),    # 🟣 Purple for drone
#         }

#     def update_position(self, dx, dy):
#         self.x = np.clip(self.x + dx * self.grid_size, 0, self.width - 1)
#         self.y = np.clip(self.y + dy * self.grid_size, 0, self.height - 1)
#         self.history.append((self.x, self.y))

#     def mark_zone(self, label):
#         color = self.colors.get(label, (128, 128, 128))  # Default gray
#         cv2.rectangle(self.map, (self.x - 10, self.y - 10), (self.x + 10, self.y + 10), color, -1)
#         cv2.putText(self.map, label.upper(), (self.x + 12, self.y),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

#     def show_map(self):
#         map_copy = self.map.copy()

#         # Draw path history (drone trail)
#         for pt in self.history:
#             cv2.circle(map_copy, pt, 2, (200, 200, 200), -1)

#         # Draw current drone position
#         cv2.circle(map_copy, (self.x, self.y), 6, self.colors["drone"], -1)
#         cv2.putText(map_copy, "DRONE", (self.x + 10, self.y - 8),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1, cv2.LINE_AA)

#         # Draw grid lines
#         for x in range(0, self.width, self.grid_size):
#             cv2.line(map_copy, (x, 0), (x, self.height), (230, 230, 230), 1)
#         for y in range(0, self.height, self.grid_size):
#             cv2.line(map_copy, (0, y), (self.width, y), (230, 230, 230), 1)

#         # Show the updated map
#         cv2.imshow("📍 Drone Zone Map", map_copy)

#     def save_map(self, filename="received_alerts/maps/final_map.png"):
#         os.makedirs(os.path.dirname(filename), exist_ok=True)
#         cv2.imwrite(filename, self.map)












# import cv2
# import numpy as np
# import os

# class MapVisualizer:
#     # 1. MODIFIED: __init__ now accepts the 'gps_poller' from main_cv.py
#     def __init__(self, gps_poller, width=500, height=500, grid_size=20):
#         self.width = width
#         self.height = height
#         self.grid_size = grid_size
#         self.map = np.ones((height, width, 3), dtype=np.uint8) * 255
        
#         # --- NEW LOGIC TO LINK GPS ---
#         self.gps = gps_poller
#         # Get the starting coordinates to calculate relative movement
#         self.start_coords = self.gps.get_coords().copy()
#         # -----------------------------
        
#         # This is your original code, it's correct
#         self.x = width // 2
#         self.y = height // 2
#         self.history = [(self.x, self.y)]

#         # Your original colors, with the disaster labels added
#         self.colors = {
#             "sos": (255, 0, 0),        # 🔵 Blue for SOS
#             "danger": (0, 0, 255),     # 🔴 Red for Fire/Person
#             "safe": (0, 255, 0),       # 🟢 Safe zone (optional)
#             "drone": (255, 0, 255),    # 🟣 Purple for drone
#             "flood": (255, 100, 0),    # 🔵 Blue for Flood
#             "earthquake": (0, 70, 140),# 🟤 Brown for Quake
#             "smoke": (150, 150, 150)   # 🔘 Gray for Smoke
#         }

#     # 2. REPLACED: update_position() is replaced with this new helper
#     def coords_to_pixels(self, coords):
#         """Converts absolute GPS coordinates to relative (x, y) pixels on the map."""
#         # Calculate the *difference* in GPS from the start
#         lat_diff = coords["lat"] - self.start_coords["lat"]
#         lon_diff = coords["lon"] - self.start_coords["lon"]
        
#         # This scale converts tiny lat/lon changes into pixel movement
#         # (You can make this number bigger or smaller to change the "speed" on the map)
#         scale = 500000
        
#         # Start from the center and add the difference
#         # Y-axis is inverted in images (latitude increases "up", pixels increase "down")
#         new_x = (self.width // 2) + int(lon_diff * scale) 
#         new_y = (self.height // 2) - int(lat_diff * scale) # Subtract for correct map movement
        
#         # Keep the drone on the map
#         new_x = np.clip(new_x, 0, self.width - 1)
#         new_y = np.clip(new_y, 0, self.height - 1)
        
#         return new_x, new_y

#     # 3. MODIFIED: mark_zone uses your logic but with the new color keys
#     def mark_zone(self, label):
#         # Map labels from detector (like 'fire') to your color names
#         if label == "fire" or label == "person":
#             label_key = "danger"
#         elif label == "flood":
#             label_key = "flood"
#         elif label == "earthquake":
#             label_key = "earthquake"
#         elif label == "smoke":
#             label_key = "smoke"
#         elif label == "sos":
#             label_key = "sos"
#         else:
#             return # Don't draw unknown labels

#         color = self.colors.get(label_key, (128, 128, 128))
        
#         # This is your original code, it's correct
#         cv2.rectangle(self.map, (self.x - 10, self.y - 10), (self.x + 10, self.y + 10), color, 2)
#         cv2.putText(self.map, label.upper(), (self.x + 12, self.y),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

#     # 4. MODIFIED: show_map now updates the drone's position first
#     def show_map(self):
#         map_copy = self.map.copy()

#         # --- NEW LOGIC TO UPDATE POSITION ---
#         # Get the *latest* GPS coords from the poller
#         current_coords = self.gps.get_coords()
#         # Convert them to (x, y) pixels
#         self.x, self.y = self.coords_to_pixels(current_coords)
        
#         # Add to history only if the position has changed
#         if self.history[-1] != (self.x, self.y):
#             self.history.append((self.x, self.y))
#         # ------------------------------------

#         # Your original drawing code will now work perfectly
#         # Draw path history (drone trail)
#         for pt in self.history:
#             cv2.circle(map_copy, pt, 2, (200, 200, 200), -1)

#         # Draw current drone position
#         cv2.circle(map_copy, (self.x, self.y), 6, self.colors["drone"], -1)
#         cv2.putText(map_copy, "DRONE", (self.x + 10, self.y - 8),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1, cv2.LINE_AA)

#         # Draw grid lines
#         for x in range(0, self.width, self.grid_size):
#             cv2.line(map_copy, (x, 0), (x, self.height), (230, 230, 230), 1)
#         for y in range(0, self.height, self.grid_size):
#             cv2.line(map_copy, (0, y), (self.width, y), (230, 230, 230), 1)

#         # Show the updated map
#         cv2.imshow("📍 Drone Zone Map", map_copy)

#     # 5. NO CHANGE: Your save_map function is correct
#     def save_map(self, filename="received_alerts/maps/final_map.png"):
#         os.makedirs(os.path.dirname(filename), exist_ok=True)
#         cv2.imwrite(filename, self.map)


# import cv2
# import numpy as np
# import os

# class MapVisualizer:
#     """
#     Creates and updates a visual representation of the drone's path and alert 
#     zones on a 2D map, translating GPS coordinates into relative pixel movements.
#     """
#     # 1. MODIFIED: __init__ now accepts the 'gps_poller' from main_cv.py
#     def __init__(self, gps_poller, width=500, height=500, grid_size=20):
#         self.width = width
#         self.height = height
#         self.grid_size = grid_size
#         # Initialize map as a white canvas
#         self.map = np.ones((height, width, 3), dtype=np.uint8) * 255
        
#         # --- LOGIC TO LINK GPS ---
#         self.gps = gps_poller
#         # Get the starting coordinates to calculate relative movement
#         self.start_coords = self.gps.get_coords().copy()
#         # -----------------------------
        
#         # Start drone position at the center of the map
#         self.x = width // 2
#         self.y = height // 2
#         # History stores the path taken by the drone
#         self.history = [(self.x, self.y)]

#         # Define colors for different detection labels
#         self.colors = {
#             "sos": (255, 0, 0),        # Blue for SOS/Help Signal
#             "danger": (0, 0, 255),     # Red for Fire/Person in distress
#             "safe": (0, 255, 0),       # Green for Safe zone (unused)
#             "drone": (255, 0, 255),    # Purple for drone marker
#             "flood": (255, 100, 0),    # Light Blue for Flood
#             "earthquake": (0, 70, 140),# Dark Brown/Blue for Quake
#             "smoke": (150, 150, 150)   # Gray for Smoke
#         }

#     # 2. REPLACED: coords_to_pixels() handles GPS to screen coordinate translation
#     def coords_to_pixels(self, coords):
#         """
#         Converts absolute GPS coordinates to relative (x, y) pixels on the map.
#         The conversion uses a start coordinate as the map center.
#         """
#         # Calculate the *difference* in GPS from the start
#         lat_diff = coords["lat"] - self.start_coords["lat"]
#         lon_diff = coords["lon"] - self.start_coords["lon"]
        
#         # This scale converts tiny lat/lon changes into pixel movement.
#         # REDUCED SCALE (100,000) for slower, more controlled movement.
#         scale = 100000 
        
#         # Start from the center and add the difference
#         new_x = (self.width // 2) + int(lon_diff * scale) 
#         # Subtract for correct map movement (higher latitude = higher Y pixel)
#         new_y = (self.height // 2) - int(lat_diff * scale) 
        
#         # Keep the drone marker within the map boundaries
#         new_x = np.clip(new_x, 0, self.width - 1)
#         new_y = np.clip(new_y, 0, self.height - 1)
        
#         return new_x, new_y

#     # 3. MODIFIED: mark_zone uses your logic but with the new color keys
#     def mark_zone(self, label):
#         """Marks a detected alert zone on the current drone position."""
#         # Determine the appropriate color key based on the object detector label
#         if label == "fire" or label == "person":
#             label_key = "danger"
#         elif label == "flood":
#             label_key = "flood"
#         elif label == "earthquake":
#             label_key = "earthquake"
#         elif label == "smoke":
#             label_key = "smoke"
#         elif label == "sos":
#             label_key = "sos"
#         else:
#             return # Don't draw unknown labels

#         color = self.colors.get(label_key, (128, 128, 128))
        
#         # Draw a colored box and label at the current drone location
#         cv2.rectangle(self.map, (self.x - 10, self.y - 10), (self.x + 10, self.y + 10), color, 2)
#         cv2.putText(self.map, label.upper(), (self.x + 12, self.y),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

#     # 4. MODIFIED: show_map now updates the drone's position and draws the trail with lines
#     def show_map(self):
#         """Draws the grid, path history, and current drone position, then displays the map."""
#         map_copy = self.map.copy()

#         # --- UPDATE POSITION LOGIC ---
#         # Get the *latest* GPS coords from the poller
#         current_coords = self.gps.get_coords()
#         # Convert them to (x, y) pixels
#         new_x, new_y = self.coords_to_pixels(current_coords)
        
#         # Update current position variables
#         if (new_x != self.x) or (new_y != self.y):
#             self.x, self.y = new_x, new_y
#             # Add to history only if the position has changed
#             self.history.append((self.x, self.y))
#         # ------------------------------------

#         # Draw path history (drone trail) using straight lines
#         if len(self.history) > 1:
#             for i in range(1, len(self.history)):
#                 pt1 = self.history[i-1]
#                 pt2 = self.history[i]
#                 # Draw a thin gray line connecting the previous point to the current point
#                 cv2.line(map_copy, pt1, pt2, (150, 150, 150), 1)

#         # Draw current drone position
#         cv2.circle(map_copy, (self.x, self.y), 6, self.colors["drone"], -1)
#         cv2.putText(map_copy, "DRONE", (self.x + 10, self.y - 8),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1, cv2.LINE_AA)

#         # Draw grid lines for context
#         for x in range(0, self.width, self.grid_size):
#             cv2.line(map_copy, (x, 0), (x, self.height), (230, 230, 230), 1)
#         for y in range(0, self.height, self.grid_size):
#             cv2.line(map_copy, (0, y), (self.width, y), (230, 230, 230), 1)

#         # Show the updated map (for local execution)
#         cv2.imshow("📍 Drone Zone Map", map_copy)

#     # 5. NO CHANGE: Your save_map function is correct
#     def save_map(self, filename="received_alerts/maps/final_map.png"):
#         """Saves the current state of the map to a file."""
#         os.makedirs(os.path.dirname(filename), exist_ok=True)
#         cv2.imwrite(filename, self.map)
import cv2
import numpy as np
import os

class MapVisualizer:
    """
    Visualizes the drone path and alert zones on a 2D map for Streamlit display.
    """
    def __init__(self, gps_poller, width=500, height=500, grid_size=20):
        self.width = width
        self.height = height
        self.grid_size = grid_size
        self.map = np.ones((height, width, 3), dtype=np.uint8) * 255
        
        self.gps = gps_poller
        self.start_coords = self.gps.get_coords().copy()  # starting point
        self.x = width // 2
        self.y = height // 2
        self.history = [(self.x, self.y)]

        self.colors = {
            "sos": (255, 0, 0),
            "danger": (0, 0, 255),
            "drone": (255, 0, 255),
            "flood": (255, 100, 0),
            "earthquake": (0, 70, 140),
            "smoke": (150, 150, 150)
        }

    def coords_to_pixels(self, coords):
        lat_diff = coords["lat"] - self.start_coords["lat"]
        lon_diff = coords["lon"] - self.start_coords["lon"]
        scale = 100000
        new_x = np.clip((self.width // 2) + int(lon_diff * scale), 0, self.width - 1)
        new_y = np.clip((self.height // 2) - int(lat_diff * scale), 0, self.height - 1)
        return new_x, new_y

    def mark_zone(self, label):
        key_map = {"fire":"danger","person":"danger","flood":"flood",
                   "earthquake":"earthquake","smoke":"smoke","sos":"sos"}
        key = key_map.get(label)
        if not key: return
        color = self.colors[key]
        cv2.rectangle(self.map, (self.x-10,self.y-10),(self.x+10,self.y+10), color, 2)
        cv2.putText(self.map, label.upper(), (self.x+12,self.y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

    def show_map(self):
        """Return map as RGB array for Streamlit"""
        map_copy = self.map.copy()
        coords = self.gps.get_coords()
        new_x, new_y = self.coords_to_pixels(coords)
        if (new_x, new_y) != (self.x, self.y):
            self.x, self.y = new_x, new_y
            self.history.append((self.x, self.y))

        for i in range(1, len(self.history)):
            cv2.line(map_copy, self.history[i-1], self.history[i], (150,150,150), 1)

        cv2.circle(map_copy, (self.x, self.y), 6, self.colors["drone"], -1)
        cv2.putText(map_copy, "DRONE", (self.x+10,self.y-8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0,0,0), 1, cv2.LINE_AA)

        for x in range(0, self.width, self.grid_size):
            cv2.line(map_copy,(x,0),(x,self.height),(230,230,230),1)
        for y in range(0, self.height, self.grid_size):
            cv2.line(map_copy,(0,y),(self.width,y),(230,230,230),1)

        return cv2.cvtColor(map_copy, cv2.COLOR_BGR2RGB)

    def save_map(self, filename="received_alerts/maps/final_map.png"):
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        cv2.imwrite(filename, self.map)
