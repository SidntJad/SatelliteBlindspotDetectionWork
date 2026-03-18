import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkintermapview
from skyfield.api import load, EarthSatellite
import math
import os
import csv
from datetime import datetime, timedelta

class SatelliteMasterFinal:
    def __init__(self, root):
        self.root = root
        self.root.title("Satellite Dashboard - Stability Patch")
        self.root.geometry("1450x900")
        self.root.configure(bg="#0a0a0a")

        self.ts = load.timescale()
        self.all_sats = []
        self.selected_vars = {} 
        self.active_elements = [] 
        self.heatmap_data = {}
        self.heatmap_polygons = []
        self.csv_logs = []
        self.is_playing = False
        self.grid_res = 2.5

        # UI LAYOUT
        self.left_panel = tk.Frame(root, bg="#1a1a1a", width=280)
        self.left_panel.pack(side="left", fill="y", padx=2, pady=2)
        tk.Label(self.left_panel, text="SELECT SATELLITES", fg="#00FF00", bg="#1a1a1a", font=("Arial", 10, "bold")).pack(pady=10)
        
        self.canvas = tk.Canvas(self.left_panel, bg="#1a1a1a", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.left_panel, orient="vertical", command=self.canvas.yview)
        self.scroll_frame = tk.Frame(self.canvas, bg="#1a1a1a")
        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.scroll_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

        self.map_widget = tkintermapview.TkinterMapView(root)
        self.map_widget.pack(side="top", fill="both", expand=True)
        self.map_widget.set_tile_server("https://mt0.google.com/vt/lyrs=s&x={x}&y={y}&z={z}") 

        self.controls = tk.Frame(root, bg="#111", pady=10)
        self.controls.pack(side="bottom", fill="x")

        row1 = tk.Frame(self.controls, bg="#111")
        row1.pack(fill="x", padx=20)
        self.play_btn = tk.Button(row1, text="▶ START", command=self.toggle_play, bg="#27ae60", fg="white", font=("Arial", 10, "bold"), width=10)
        self.play_btn.pack(side="left", padx=5)
        self.time_label = tk.Label(row1, text="00/00/00 00:00", font=("Courier", 14, "bold"), fg="#00FF00", bg="#111")
        self.time_label.pack(side="left", padx=15)
        self.slider = tk.Scale(row1, from_=0, to=30*24*60, orient="horizontal", bg="#111", fg="white", highlightthickness=0, showvalue=False, command=self.manual_update)
        self.slider.pack(side="left", fill="x", expand=True, padx=10)

        row2 = tk.Frame(self.controls, bg="#111")
        row2.pack(fill="x", padx=20, pady=5)
        self.group_select = ttk.Combobox(row2, values=["gps", "starlink", "isro"], state="readonly", width=10)
        self.group_select.current(0)
        self.group_select.pack(side="left", padx=5)
        tk.Button(row2, text="LOAD GROUP", command=self.load_group_file).pack(side="left", padx=5)

        tk.Label(row2, text=" | BOX LAT/LON:", fg="white", bg="#111").pack(side="left", padx=5)
        self.lat_box = tk.Entry(row2, width=8); self.lat_box.insert(0, "10,40")
        self.lon_box = tk.Entry(row2, width=8); self.lon_box.insert(0, "60,90")
        self.lat_box.pack(side="left"); self.lon_box.pack(side="left")
        tk.Button(row2, text="SET BOX", command=self.draw_box).pack(side="left", padx=5)
        
        tk.Button(row2, text="SAVE CSV", command=self.export_csv, bg="#2980b9", fg="white").pack(side="right", padx=10)
        tk.Button(row2, text="RESET HEAT", command=self.clear_heat, bg="#444", fg="white").pack(side="right")

        self.box_polygon = None
        self.load_group_file()

    def clamp_lat(self, lat):
        """Prevents math domain errors by keeping latitude away from poles."""
        return max(min(lat, 85.0), -85.0)

    def load_group_file(self):
        group = self.group_select.get()
        fname = f"{group}_data.txt"
        if not os.path.exists(fname):
            messagebox.showerror("Error", f"File {fname} not found.")
            return
        for w in self.scroll_frame.winfo_children(): w.destroy()
        self.all_sats, self.selected_vars = [], {}
        with open(fname, "r", encoding='utf-8') as f:
            lines = [l.strip() for l in f.readlines() if l.strip()]
        for i in range(0, len(lines)-2, 3):
            try:
                name = lines[i]
                sat = EarthSatellite(lines[i+1], lines[i+2], name, self.ts)
                self.all_sats.append(sat)
                var = tk.BooleanVar(value=False)
                self.selected_vars[name] = var
                tk.Checkbutton(self.scroll_frame, text=name, variable=var, bg="#1a1a1a", fg="white", selectcolor="#000").pack(anchor="w")
            except: continue

    def draw_box(self):
        if self.box_polygon: self.box_polygon.delete()
        try:
            l = [float(x) for x in self.lat_box.get().split(',')]
            n = [float(x) for x in self.lon_box.get().split(',')]
            self.box_polygon = self.map_widget.set_polygon([(l[0], n[0]), (l[1], n[0]), (l[1], n[1]), (l[0], n[1])], outline_color="red", border_width=2)
        except: pass

    def clear_heat(self):
        self.heatmap_data = {}
        for p in self.heatmap_polygons: p.delete()
        self.heatmap_polygons = []

    def toggle_play(self):
        self.is_playing = not self.is_playing
        self.play_btn.config(text="⏸ PAUSE" if self.is_playing else "▶ START", bg="#e74c3c" if self.is_playing else "#27ae60")
        if self.is_playing: self.animate()

    def animate(self):
        if not self.is_playing: return
        v = self.slider.get()
        if v < (30*24*60):
            self.slider.set(v + 15)
            self.update_view(v + 15) # Fixed function name call
            self.root.after(40, self.animate)

    def manual_update(self, val):
        if not self.is_playing: self.update_view(int(val))

    def update_view(self, mins):
        start = datetime.now() - timedelta(days=30)
        curr = start + timedelta(minutes=mins)
        self.time_label.config(text=curr.strftime("%d/%m/%y %H:%M"))
        t_sky = self.ts.from_datetime(curr.astimezone())

        for el in self.active_elements: el.delete()
        self.active_elements = []

        try:
            l_b = [float(x) for x in self.lat_box.get().split(',')]
            n_b = [float(x) for x in self.lon_box.get().split(',')]
        except: l_b = n_b = [0, 0]

        for sat in self.all_sats:
            if self.selected_vars[sat.name].get():
                sub = sat.at(t_sky).subpoint()
                lat, lon, alt = self.clamp_lat(sub.latitude.degrees), sub.longitude.degrees, sub.elevation.km

                # 1. HEATMAP & CSV
                if (l_b[0] <= lat <= l_b[1]) and (n_b[0] <= lon <= n_b[1]):
                    lx, nx = math.floor(lat/self.grid_res), math.floor(lon/self.grid_res)
                    self.heatmap_data[(lx, nx)] = self.heatmap_data.get((lx, nx), 0) + 1
                    log = [curr.strftime("%Y-%m-%d %H:%M"), sat.name, round(lat, 2), round(lon, 2)]
                    if not self.csv_logs or self.csv_logs[-1][1] != sat.name: self.csv_logs.append(log)

                # 2. FOOTPRINT (Clamped)
                rad = math.degrees(math.acos(6371.0 / (6371.0 + alt)))
                f_pts = [(self.clamp_lat(lat + rad*math.cos(math.radians(a))), lon + rad*math.sin(math.radians(a))) for a in range(0, 361, 45)]
                self.active_elements.append(self.map_widget.set_polygon(f_pts, fill_color="#00FFFF", outline_color="white", border_width=1))

                # 3. PATH (Clamped)
                path_pts = []
                for h in range(-4, 1):
                    th = self.ts.from_datetime((curr + timedelta(hours=h)).astimezone())
                    sh = sat.at(th).subpoint()
                    path_pts.append((self.clamp_lat(sh.latitude.degrees), sh.longitude.degrees))
                self.active_elements.append(self.map_widget.set_path(path_pts, color="yellow", width=2))

                # 4. MARKER
                self.active_elements.append(self.map_widget.set_marker(lat, lon, text=sat.name))

        if mins % 120 == 0: self.draw_heatmap()

    def draw_heatmap(self):
        for p in self.heatmap_polygons: p.delete()
        self.heatmap_polygons = []
        for (li, ni), count in self.heatmap_data.items():
            clat, clon = li*self.grid_res, ni*self.grid_res
            clr = "#440154" if count < 10 else "#fde725"
            p = self.map_widget.set_polygon([(clat, clon), (clat+self.grid_res, clon), (clat+self.grid_res, clon+self.grid_res), (clat, clon+self.grid_res)], fill_color=clr, outline_color=None)
            self.heatmap_polygons.append(p)

    def export_csv(self):
        f = filedialog.asksaveasfilename(defaultextension=".csv")
        if f:
            with open(f, "w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(["Time", "Satellite", "Lat", "Lon"])
                writer.writerows(self.csv_logs)
            messagebox.showinfo("Exported", f"Saved {len(self.csv_logs)} entries.")

if __name__ == "__main__":
    root = tk.Tk()
    app = SatelliteMasterFinal(root)
    root.mainloop()