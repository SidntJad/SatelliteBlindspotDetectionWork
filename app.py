import tkinter as tk
from tkinter import ttk, filedialog
import tkintermapview
import requests
from skyfield.api import load, EarthSatellite
import math
import csv
from datetime import datetime, timedelta

class AdvancedSatelliteApp:
    def __init__(self, root):
        self.root = root
        self.root.title("GPS 30-Day Analyzer")
        self.root.geometry("1200x950")

        # --- DATA & STATE ---
        self.ts = load.timescale()
        self.is_playing = False
        self.auto_center = tk.BooleanVar(value=True) 
        self.logs = []
        self.satellites = []
        
        # Graphic References
        self.active_markers = {}
        self.active_footprints = {}
        self.active_paths = {}
        self.heatmap_cells = {}
        self.heatmap_polygons = []
        self.fence_polygon = None

        # --- UI LAYOUT ---
        self.map_widget = tkintermapview.TkinterMapView(root)
        self.map_widget.pack(side="top", fill="both", expand=True)
        self.map_widget.set_zoom(3)

        # Control Panel
        self.controls = tk.Frame(root, bg="#1c1c1c", pady=15)
        self.controls.pack(side="bottom", fill="x")

        # Time Display Label (Replacing raw seconds)
        self.time_display = tk.Label(self.controls, text="Select Start Time", 
                                     font=("Courier", 14, "bold"), fg="#00ff00", bg="#1c1c1c")
        self.time_display.pack()

        # SLIDER: 30 days expressed as 43,200 minutes (1 step = 1 minute)
        self.max_minutes = 30 * 24 * 60
        self.slider = tk.Scale(self.controls, from_=0, to=self.max_minutes, orient="horizontal", 
                              length=1100, bg="#1c1c1c", fg="white", highlightthickness=0,
                              showvalue=False, command=self.manual_update)
        self.slider.pack(pady=5)

        # Top row: Satellite Selection & Box
        top_row = tk.Frame(self.controls, bg="#1c1c1c")
        top_row.pack()
        
        self.sat_dropdown = ttk.Combobox(top_row, state="readonly", width=25)
        self.sat_dropdown.pack(side="left", padx=10)
        
        tk.Label(top_row, text="Box (Lat/Lon):", fg="white", bg="#1c1c1c").pack(side="left")
        self.lat_min = tk.Entry(top_row, width=4); self.lat_min.insert(0, "30")
        self.lat_max = tk.Entry(top_row, width=4); self.lat_max.insert(0, "60")
        self.lat_min.pack(side="left"); self.lat_max.pack(side="left")
        
        self.lon_min = tk.Entry(top_row, width=4); self.lon_min.insert(0, "-10")
        self.lon_max = tk.Entry(top_row, width=4); self.lon_max.insert(0, "30")
        self.lon_min.pack(side="left"); self.lon_max.pack(side="left")

        tk.Button(top_row, text="Update Box", command=self.draw_fence).pack(side="left", padx=10)
        tk.Checkbutton(top_row, text="Auto-Center", variable=self.auto_center, fg="white", bg="#1c1c1c", selectcolor="black").pack(side="left")

        # Bottom row: Play & CSV
        btn_frame = tk.Frame(self.controls, bg="#1c1c1c")
        btn_frame.pack(pady=10)
        self.play_btn = tk.Button(btn_frame, text="▶ START TIME-LAPSE", command=self.toggle_play, bg="#27ae60", fg="white", width=20)
        self.play_btn.pack(side="left", padx=5)
        tk.Button(btn_frame, text="💾 DOWNLOAD LOG", command=self.download_csv, bg="#3498db", fg="white").pack(side="left")

        self.load_all_gps()
        self.draw_fence()

    def load_all_gps(self):
        url = "https://celestrak.org/NORAD/elements/gp.php?GROUP=gps-ops&FORMAT=tle"
        data = requests.get(url).text.splitlines()
        names = ["ALL SATELLITES"]
        for i in range(0, len(data), 3):
            sat = EarthSatellite(data[i+1], data[i+2], data[i].strip(), self.ts)
            self.satellites.append(sat)
            names.append(data[i].strip())
        self.sat_dropdown['values'] = names
        self.sat_dropdown.current(0)

    def draw_fence(self):
        if self.fence_polygon: self.fence_polygon.delete()
        l1, l2, n1, n2 = float(self.lat_min.get()), float(self.lat_max.get()), float(self.lon_min.get()), float(self.lon_max.get())
        self.fence_polygon = self.map_widget.set_polygon([(l1, n1), (l2, n1), (l2, n2), (l1, n2)], outline_color="red", border_width=2)

    def toggle_play(self):
        self.is_playing = not self.is_playing
        self.play_btn.config(text="⏸ PAUSE" if self.is_playing else "▶ START TIME-LAPSE", bg="#e74c3c" if self.is_playing else "#27ae60")
        if self.is_playing: self.animate()

    def animate(self):
        if not self.is_playing: return
        val = self.slider.get()
        if val < self.max_minutes:
            self.slider.set(val + 10) # Advance 10 minutes per frame
            self.update_display(val + 10)
            self.root.after(50, self.animate)

    def manual_update(self, val):
        if not self.is_playing: self.update_display(int(val))

    def update_display(self, minutes_offset):
        # Time Logic: 30 days ago starting from Today
        start_date = datetime.now() - timedelta(days=30)
        curr_time = start_date + timedelta(minutes=minutes_offset)
        
        # Update the UI Label to DD/MM/YY HH:MM
        self.time_display.config(text=curr_time.strftime("%d/%m/%y %H:%M UTC"))

        t_sky = self.ts.from_datetime(curr_time.astimezone())
        sel_name = self.sat_dropdown.get()
        targets = self.satellites if sel_name == "ALL SATELLITES" else [s for s in self.satellites if s.name == sel_name]

        # Clear Graphics
        for m in self.active_markers.values(): m.delete()
        for f in self.active_footprints.values(): f.delete()
        for p in self.active_paths.values(): p.delete()
        self.active_markers, self.active_footprints, self.active_paths = {}, {}, {}

        l1, l2, n1, n2 = float(self.lat_min.get()), float(self.lat_max.get()), float(self.lon_min.get()), float(self.lon_max.get())

        for sat in targets:
            # 1. Calculate Path (6-hour tail for visibility)
            path_pts = []
            for i in range(-6, 1):
                t_hist = self.ts.from_datetime((curr_time + timedelta(hours=i)).astimezone())
                s_hist = sat.at(t_hist).subpoint()
                path_pts.append((max(min(s_hist.latitude.degrees, 85), -85), s_hist.longitude.degrees))
            
            # Draw Path (Yellow Line)
            self.active_paths[sat.name] = self.map_widget.set_path(path_pts, color="yellow", width=2)

            # 2. Current Position & Footprint
            sub = sat.at(t_sky).subpoint()
            lat, lon, alt = sub.latitude.degrees, sub.longitude.degrees, sub.elevation.km
            
            # Draw Footprint (Cyan/Light Blue)
            radius_deg = math.degrees(math.acos(6371.0 / (6371.0 + alt)))
            f_pts = [(max(min(lat + (radius_deg * math.cos(math.radians(a))), 85), -85), 
                      lon + (radius_deg * math.sin(math.radians(a)))) for a in range(0, 361, 45)]
            self.active_footprints[sat.name] = self.map_widget.set_polygon(f_pts, fill_color="#00ffff", outline_color="white", border_width=1)

            # Draw Marker
            self.active_markers[sat.name] = self.map_widget.set_marker(lat, lon, text=sat.name)

            # 3. Detection & CSV Logging
            if (l1 <= lat <= l2) and (n1 <= lon <= n2):
                ts_str = curr_time.strftime("%d/%m/%y %H:%M")
                if not self.logs or not any(x for x in self.logs if x[0] == ts_str and x[1] == sat.name):
                    self.logs.append((ts_str, sat.name, "IN BOX"))

            if self.auto_center.get() and sel_name != "ALL SATELLITES":
                self.map_widget.set_position(lat, lon)

    def download_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if path:
            with open(path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Date/Time", "Satellite", "Status"])
                writer.writerows(self.logs)

if __name__ == "__main__":
    root = tk.Tk()
    app = AdvancedSatelliteApp(root)
    root.mainloop()