import tkinter as tk
from tkinter import ttk
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from skyfield.api import load, EarthSatellite
from datetime import datetime, timedelta
import os

class GPS3DCommandCenter:
    def __init__(self, root):
        self.root = root
        self.root.title("GPS Orbital Command - 3D Earth Work")
        self.root.geometry("1500x950")
        self.root.configure(bg="#050505")

        self.ts = load.timescale()
        self.all_sats = []
        self.selected_vars = {}
        self.is_playing = False
        self.zoom_level = 30000 # Default zoom
        self.start_time = datetime.now() - timedelta(days=30)

        # --- LEFT PANEL (Selection) ---
        self.left_panel = tk.Frame(root, bg="#111", width=250)
        self.left_panel.pack(side="left", fill="y", padx=5)
        tk.Label(self.left_panel, text="GPS CONSTELLATION", fg="#00FFFF", bg="#111").pack(pady=10)

        # --- CENTER PANEL (3D Space) ---
        self.fig = plt.Figure(figsize=(8, 8), facecolor='black')
        self.ax = self.fig.add_subplot(111, projection='3d')
        self.ax.set_facecolor('black') # THE BACKGROUND WORK
        self.ax.set_axis_off()
        self.canvas_3d = FigureCanvasTkAgg(self.fig, master=root)
        self.canvas_3d.get_tk_widget().pack(side="right", fill="both", expand=True)

        # --- BOTTOM BAR (Controls & Play Button) ---
        self.bottom_bar = tk.Frame(root, bg="#1a1a1a", height=100)
        self.bottom_bar.pack(side="bottom", fill="x")

        # PLAY BUTTON
        self.play_btn = tk.Button(self.bottom_bar, text="▶ START REVOLUTION", 
                                 command=self.toggle_play, bg="#27ae60", fg="white", width=20)
        self.play_btn.pack(side="left", padx=20, pady=15)

        # ZOOM BUTTONS
        tk.Button(self.bottom_bar, text="[+] ZOOM IN", command=lambda: self.adjust_zoom(-2000)).pack(side="left", padx=5)
        tk.Button(self.bottom_bar, text="[-] ZOOM OUT", command=lambda: self.adjust_zoom(2000)).pack(side="left", padx=5)

        # 30-DAY SLIDER
        self.slider = tk.Scale(self.bottom_bar, from_=0, to=43200, orient="horizontal", 
                               bg="#1a1a1a", fg="#00FF00", length=700, command=self.manual_update)
        self.slider.pack(side="left", padx=20, fill="x", expand=True)

        self.init_earth()
        self.load_gps_data()
        self.animate()

    def init_earth(self):
        # Creates a shaded Earth globe
        u, v = np.mgrid[0:2*np.pi:40j, 0:np.pi:20j]
        x = 6371 * np.cos(u) * np.sin(v)
        y = 6371 * np.sin(u) * np.sin(v)
        z = 6371 * np.cos(v)
        # Shaded Earth surface (Blue/Green look)
        self.ax.plot_surface(x, y, z, color='#112244', alpha=0.8, edgecolors='#1e3d59', lw=0.5)
        self.update_axes()

    def adjust_zoom(self, delta):
        self.zoom_level = max(8000, min(self.zoom_level + delta, 60000))
        self.update_axes()
        self.canvas_3d.draw_idle()

    def update_axes(self):
        self.ax.set_xlim(-self.zoom_level, self.zoom_level)
        self.ax.set_ylim(-self.zoom_level, self.zoom_level)
        self.ax.set_zlim(-self.zoom_level, self.zoom_level)

    def load_gps_data(self):
        # Reads your gps_data.txt file
        if os.path.exists("gps_data.txt"):
            with open("gps_data.txt", "r") as f:
                lines = [l.strip() for l in f.readlines() if l.strip()]
            for i in range(0, len(lines)-2, 3):
                name = lines[i]
                sat = EarthSatellite(lines[i+1], lines[i+2], name, self.ts)
                self.all_sats.append(sat)
                var = tk.BooleanVar(value=True)
                self.selected_vars[name] = var
                tk.Checkbutton(self.left_panel, text=name[:15], variable=var, bg="#111", fg="white").pack(anchor="w")

    def toggle_play(self):
        self.is_playing = not self.is_playing
        self.play_btn.config(text="⏸ PAUSE" if self.is_playing else "▶ START REVOLUTION",
                             bg="#e74c3c" if self.is_playing else "#27ae60")

    def manual_update(self, val):
        if not self.is_playing: self.render_frame(int(val))

    def animate(self):
        if self.is_playing:
            val = self.slider.get()
            if val < 43200:
                self.slider.set(val + 15)
                self.render_frame(val + 15)
        self.root.after(50, self.animate)

    def render_frame(self, mins):
        t_target = self.start_time + timedelta(minutes=mins)
        t_sky = self.ts.from_datetime(t_target.astimezone())
        
        # Clear dynamic markers
        for art in list(self.ax.collections[1:]) + list(self.ax.texts):
            art.remove()

        for sat in self.all_sats:
            if self.selected_vars[sat.name].get():
                sub = sat.at(t_sky).subpoint()
                R = 6371 + sub.elevation.km
                phi, theta = np.radians(sub.latitude.degrees), np.radians(sub.longitude.degrees)
                x = R * np.cos(phi) * np.cos(theta)
                y = R * np.cos(phi) * np.sin(theta)
                z = R * np.sin(phi)
                
                self.ax.scatter(x, y, z, color='yellow', s=20)
                self.ax.text(x, y, z, sat.name.split('(')[0], color='white', fontsize=7)
        
        self.canvas_3d.draw_idle()

if __name__ == "__main__":
    root = tk.Tk()
    app = GPS3DCommandCenter(root)
    root.mainloop()