import os
import csv 
import math
import time
import random
import urllib.request
import ssl 
ssl.create_default_context = ssl._create_unverified_context
from kivy.network.urlrequest import UrlRequest
from datetime import datetime
from kivy.app import App
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.graphics import Color, Line, Ellipse, Rectangle
from kivy.clock import Clock
from kivy.utils import platform
from kivy_garden.mapview import MapView,  MapSource, MapMarker
from kivy_garden.mapview.downloader import Downloader

try:
    from plyer import compass, gps, vibrator
    PLAYER_AVAILABLE = True
except ImportError:
    PLAYER_AVAILABLE = False

def destination_point(lat, lon, bearing_deg, dist_m):
    # """vartman GPS aur disha(bearing) se target ki nyi GPS location nikalta hai"""
    R = 6371000.0
    bearing_deg = math.radians(bearing_deg)
    lat1 = math.radians(lat)
    lon1 = math.radians(lon)

    lat2 = math.asin(
        math.sin(lat1)*math.cos(dist_m/R) +
        math.cos(lat1)*math.sin(dist_m/R)*math.cos(bearing_deg)
    )
    lon2 = lon1 + math.atan2(
        math.sin(bearing_deg)*math.sin(dist_m/R)*math.cos(lat1),
        math.cos(dist_m/R) - math.sin(lat1)*math.sin(lat2)
    )
    return math.degrees(lat2), math.degrees(lon2)

def triangulate_intersection(lat1, lon1, brng1, lat2, lon2, brng2):
    lat_avg = math.radians((lat1+lat2)/2.0)
    m_per_deg_lat = 111132.0
    m_per_deg_lon = 111320.0*math.cos(lat_avg)

    x1, y1 = 0.0, 0.0
    x2 = (lon2 - lon1) * m_per_deg_lon
    y2 = (lat2 - lat1) * m_per_deg_lat

    rad1, rad2 = math.radians(brng1), math.radians(brng2)
    dx1, dy1 = math.sin(rad1), math.cos(rad1)
    dx2, dy2 = math.sin(rad2), math.cos(rad2)

    denom = dx1 * dx2 - dy1 * dx2
    if abs(denom) < 1e-4:
        return None
    t = ((x2 - x1) * dy2 - (y2- y1) * dx2) / denom
    if t <= 0:
        return None

    ix = x1 = t * dx1
    iy = y1 = t * dy1
    return lat1 + (iy / m_per_deg_lat), lon1 + (ix / m_per_deg_lon)

class HybridRadarLayer(Widget):
    """"Acoustic (500m) + 60GHz mmWave Vital Sign (10m Close-Range) two layer demostration"""
    def __init__(self, map_view,**kwargs):
        super().__init__(**kwargs)
        self.map_view = map_view
        self.sweep_angle = 0.0
        self.heading = 0.0
        self.night_mode = False
        self.acoustic_targets = [] # [bearing degree,dist_ratio,alpha, sound_type, frequency]
        self.mmwave_targets = []   # [real_angle, dist_m, bmp, alpha]
        self.patrol_trail = []
        self.locked_rays = []

    def on_touch_down(self, touch):
        return False

    def add_acoustic_target(self, angle, dist_ratio, sound_type, freq):
        self.acoustic_targets.append([angle, dist_ratio, 1.0, sound_type, freq])

    def add_mmwave_target(self, rel_angle, dist_m, bmp):
        self.mmwave_targets.append([rel_angle, dist_m, bmp, 1.01])

    def draw_radar(self, *args):
        self.canvas.clear()
        cx, cy = self.width / 2, self.height / 2 
        radius = min(self.width, self.height) * 0.36

        with self.canvas:

            # semi transparent radar background
            if self.night_mode:
                Color(1, 1, 1, 0)
                Rectangle(pos=self.pos, size=self.size)

                # Patrol Trail
            if len(self.patrol_trail) > 1 :
                Color(0.1, 0.85, 1.0, 0.85) 
                trail_pts = []
                for p_lat, p_lon in self.patrol_trail :
                    px, py = self.map_view.get_window_xy_from(p_lat, p_lon, self.map_view.zoom)
                    trail_pts.extend([px, py])
                Line(points=trail_pts, width=2.2)

                # Locked Triangulation Rays
            Color(1.0, 0.65, 0.0, 0.85)
            for r_lat, r_lon, r_brang in self.locked_rays :
                sx, sy = self.map_view.get_window_xy_from(r_lat, r_lon, self.map_view.zoom)
                end_lat, end_lon = destination_point(r_lat, r_lon, r_brang, 800)
                ex, ey = self.map_view.get_window_xy_from(end_lat, end_lon, self.map_view.zoom)
                Line(points=[sx, sy, ex, ey], width=1.8, dash_length=8, dash_offset=4)

               # outer ring acoustic 500m + inner ring 60GHz mmWave zone 10m

            Color(0.24, 0.85, 0.45, 0.55)
            Line(circle=(cx, cy, radius), width=2.2)

            Color(0.15, 0.85, 0.45, 0.55)
            for i in range(2, 4):
                Line(circle=(cx, cy, radius * (i/4.0)), width=1.1)

              # innermost ring: 60GHz mmWave Close-Range vital Zone (Cyan Color)

                Color(0.0, 0.9, 1.0, 0.85)
                Line(circle=(cx, cy, radius * 0.25), width=1.6)

              # cross hair line

                Color(0.15, 0.85, 0.45, 0.45)
                for deg in range(0, 360, 45):
                    rad = math.radians(deg - self.heading - 90)
                    ex = cx + radius * math.cos(rad)
                    ey = cy + radius * math.sin(rad)
                    Line(points=[cx, cy, ex, ey], width=1.0)

              # radar sweep beam(circular moving)

                for i in range(32):
                    t_rad = math.radians(self.sweep_angle - i - 90)
                    alpha = 0.45 * (1.0 - i / 32.0)
                    Color(0.24, 1.0, 0.51, alpha)
                    ex = cx + radius * math.cos(t_rad)
                    ey = cy + radius * math.sin(t_rad)
                    Line(points=[cx, cy, ex, ey], width=2.4)

                # dur k acoustic target (lal = chainsaw, yellow =  axe,vechile)

                for t in self.acoustic_targets[:]:
                    b_deg, dist_r, alpha, s_type, freq= t
                    t[2] -= 0.003
                    if t[2] <= 0:
                        self.acoustic_targets.remove(t)
                        continue

                    rel_rad = math.radians(b_deg - self.heading - 90) 
                    tx = (radius * dist_r) * math.cos(rel_rad)
                    ty = (radius * dist_r) * math.sin(rel_rad)


                    if s_type == "CHAINSAW":
                        Color(1.0, 0.15, 0.15, alpha)
                    else:
                        Color(1.0, 0.85, 0.1, alpha)

                    Line(circle=(tx, ty, 18), width=1.8)
                    Ellipse(pos=(tx - 8, ty - 8), size=(16, 16))

               # paas k 60GHz mmWave Heartbeat/Vital Sign target(Pulsing Cyan/Magenta Blip)
                pulse_offset = math.sin(time.time() * 8.0) * 4.0  # dhakan jaise pulse animation k liye
                for m in self.mmwave_targets[:] :
                    rel_ang, dist_m, bmp, alpha = m
                    m[3] -= 0.0025
                    if m[3] <= 0 :
                        self.mmwave_targets.remove(m)
                        continue

                    # 0 se 10 meter ki andar k 25% ring k andar ka map karna

                    inner_r = (min(dist_m, 10.0) / 10.0) * (radius * 0.25)
                    rad = math.radians(rel_ang - 90)
                    mx = cx + inner_r * math.cos(rad)
                    my = cy + inner_r * math.sin(rad)

                    Color(0.0, 0.95, 1.0, alpha * 0.7)
                    Line(circle=(mx, my, 14 + pulse_offset), width=2.0)
                    Color(1.0, 0.2, 0.8, alpha)     # Magenta Heartbeat Core
                    Ellipse(pos=(mx - 7, my - 7), size=(14, 14))

class MainHybridScreen(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.lat, self.lon = 21.2514, 81.6296
        self.last_detection = None
        self.log_file = "forest_hybrid_evidence.csv"
        self.init_csv_logger()
        opener = urllib.request.build_opener()
        opener.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64, X64)')]
        urllib.request.install_opener(opener)


        self.day_source = "osm"
        self.sat_source = MapSource(
            url="https://arcgisonline.com{z}/{y}/{x}",
            cache_key="esri_sat_final",
            image_ext="jpg",
            attribution="Esri"
            
        )
        self.markers = []
        self.map_view = MapView(
            zoom=15, 
            lat=self.lat,
            lon=self.lon,
            map_source=self.day_source,
            size_hint=(1, 1)
        ) 
        self.add_widget(self.map_view)

        with self.map_view.canvas.after:
            self.night_overlay_color = Color(0.0, 0.06, 0.02, 0.0)
            self.night_overlay_rect = Rectangle(pos=self.map_view.pos, size=self.map_view.size)
        self.map_view.bind(pos=self._update_map_overlay, size=self._update_map_overlay)


        self.radar_layer = HybridRadarLayer(self.map_view)
        self.radar_layer.patrol_trail.append((self.lat, self.lon))
        self.add_widget(self.radar_layer)

        self.hud_label = Label(
            text="HYBRID ACOUSTIC + 60GHz RADAR READY..." ,
            size_hint=(0.96, 0.14),
            pos_hint={"center_x": 0.5, "top": 0.99},
            halign="center",
            valign="middle",
            font_size="12.5sp",
            bold=True,
            color=(0.24, 1.0, 0.51, 1)

        )   
        self.hud_label.bind(size=self.hud_label.setter('text_size'))
        self.add_widget(self.hud_label)

        btn_grid = GridLayout(cols=3, spacing=6, size_hint=(0.96, 0.13), pos_hint={"center_x": 0.5, "y": 0.01})

        self.btn_chainsaw = Button(text="SIM: CHAINSAW", background_color=(0.75, 0.12, 0.12, 0.9), font_size="11sp", bold=True)
        self.btn_chainsaw.bind(on_press=lambda x: self.trigger_acoustic("CHAINSAW"))

        self.btn_mmwave = Button(text="SIM: 60GHz BIO", background_color=(0.05, 0.55, 0.75, 0.9), font_size="11sp", bold=True)
        self.btn_mmwave.bind(on_press=self.trigger_mmwave_vital)

        self.btn_lock = Button(text="LOCK TRINGULATION", background_color=(0.85, 0.4, 0.05, 0.9), font_size="11sp", bold=True)
        self.btn_lock.bind(on_press=self.lock_triangulation_point)

        self.btn_center = Button(text="RE-CENTER GPS", background_color=(0.08, 0.45, 0.25, 0.9), font_size="11sp", bold=True)
        self.btn_center.bind(on_press=self.recenter_gps)

        self.btn_night = Button(text="NIGHT / CACHE", background_color=(0.1, 0.25, 0.45, 0.9), font_size="11sp", bold=True)
        self.btn_night.bind(on_press=self.toggle_night_mode)

        self.btn_clear = Button(text="CHEAR PINS", background_color=(0.25, 0.25, 0.25, 0.9), font_size="11sp", bold=True)
        self.btn_clear.bind(on_press=self.clear_all_markers)

        for b in [self.btn_chainsaw, self.btn_mmwave, self.btn_lock, self.btn_center, self.btn_night, self.btn_clear]:
            btn_grid.add_widget(b)

        self.add_widget(btn_grid)

        if platform == 'android' and PLAYER_AVAILABLE:
            try:
                compass.enable()
                gps.configure(on_location=self.on_gps_location)
                gps.start(minTime=2000, minDistance=2)
            except Exception:
                pass

        Clock.schedule_interval(self.update_loop, 1.0 / 60.0)

    def init_csv_logger(self):
        if not os.path.exists(self.log_file):
            with open(self.log_file, mode="w", newline="", encoding="utf-8") as f :
                writer = csv.writer(f)
                writer.writerow(["Date_Time", "Sensor_Type", "Officer_Lat", "Officer_Lon", "Details", "Bearing_Deg", "Dist_M", "Target_Lat", "Target_Lon"])


    def log_evidence(self, sensor, details, bearing, dist_m, t_lat, t_lon):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S") 
        with open(self.log_file, mode="a", newline="",encoding="utf-8") as f :
            writer = csv.writer(f)
            writer.writerow([now_str, sensor, f"{self.lat:.6f}", f"{self.lon:.6f}", details,int(bearing), round(dist_m, 1), f"{t_lat:.6f}", f"{t_lon:.6f}"])

    def trigger_silent_vibration(self):
        if platform == 'android' and PLYER_AVAILABLE:
            try:
                vibrator.vibrate(time=0.6)
            except Exception:
                pass

    def on_gps_location(self, **kwargs):
        new_lat = kwargs.get('lat', self.lat)
        new_lon = kwargs.get('lon', self.lon)
        if math.hypot(new_lat - self.lat, new_lon - self.lon) > 0.00003:
            self.lat, self.lon = new_lat, new_lon
            self.radar_layer.patrol_trail.append((self.lat,self.lon))
            self.map_view.center_on(self.lat, self.lon)

    def trigger_acoustic(self, sound_type):
        bearing = random.randint(0, 359)
        dist_ratio = random.uniform(0.35, 0.9)
        dist_m = dist_ratio * 500.0
        freq = random.randint(350, 1300)

        self.radar_layer.add_acoustic_target(bearing, dist_ratio, sound_type, freq)
        t_lat, t_lon = destination_point(self.lat, self.lon, bearing, dist_m)
        marker = MapMarker(lat=t_lat, lon=t_lon)
        self.map_view.add_marker(marker)
        self.markers.append(marker)
        self.log_evidence("4-MIC_ACOUSTIC", f"{sound_type} ({freq}Hz)", bearing, dist_m, t_lat, t_lon)
        self.trigger_silent_vibration()
        self.last_detection = ("ACOUSTIC", f"{sound_type} | {bearing}\ u00b0 | ~{int(dist_m)}m ({freq}Hz)" , bearing)

    def trigger_mmwave_vital(self,instance):
        rel_angle = random.randint(-45, 45)
        dist_m = round(random.uniform(1.5, 8.5), 1)
        bpm = random.randint(68, 125)
        abs_bearing = (self.radar_layer.heading + rel_angle) % 360

        self.radar_layer.add_mmwave_target(rel_angle, dist_m, bpm)
        t_lat, t_lon = destination_point(self.lat, self.lon, abs_bearing, dist_m)
        marker = MapMarker(lat=t_lat, lon=t_lon)
        self.map_view.add_marker(marker)
        self.markers.append(marker)

        self.log_evidence("60GHz_MMWAVE", f"VITAL_SIGN_{bpm}BMP", abs_bearing, dist_m, t_lat, t_lon)
        self.trigger_silent_vibration()
        self.last_detection = ("MMWAVE", f"HIDDEN LIFE DETECTED | {dist_m}m AHEAD | HEARTBEAT: {bpm} BPM", abs_bearing)

    def lock_triangulation_point(self, instance):
        if not self.last_detection:
            return
        _, _, bearing = self.last_detection
        self.radar_layer.locked_rays.append((self.lat, self.lon, bearing))

        if platform != 'android' :
            self.lat += 0.0008
            self.lon += 0.0005
            self.radar_layer.patrol_trail.append((self.lat, self.lon))
            self.map_view.center_on(self.lat, self.lon)

        if len(self.radar_layer.locked_rays)   >= 2:
            lat1, lon1, b1 = self.radar_layer.locked_rays[-2]
            lat2, lon2, b2 = self.radar_layer.locked_rays[-1]
            exact_pos = triangulate_intersection(lat1,lon1, b1, lat2, lon2, b2)
            if exact_pos:
                ex_lat, ex_lon = exact_pos
                pin = MapMarker(lat=ex_lat, lon=ex_lon)
                self.map_view.add_marker(pin)
                self.markers.append(pin)
                self.log_evidence("TRIANGULATED", "EXACT_CROSS_PIN", b2, 0, ex_lat, ex_lon)
                self.last_detection = ("EXACT", "TRIANGUALTED EXACT LOCATION LOCKED ON MAP", b2)

    def recenter_gps(self, instance) :
        self.map_view.center_on(self.lat, self.lon)
        self.map_view.zoom = 16

    def _update_map_overlay(self, *args):
        self.night_overlay_rect.pos = self.map_view.pos
        self.night_overlay_rect.size = self.map_view.size   

    def toggle_night_mode(self, instance):
        self.radar_layer.night_mode = not self.radar_layer.night_mode
        if self.radar_layer.night_mode:
            self.map_view.map_source = self.sat_source
            self.night_overlay_color.rgba = (0.0, 0.05, 0.01, 0.65)
            instance.text = "DAY MODE"
        else:
            self.map_view.map_source = self.day_source
            self.night_overlay_color.rgba = (0.0, 0.0, 0.0, 0.0)
            instance.text = "NIGHT / CACHE "

    def clear_all_markers(self, instance) :
        for m in self.markers:
            self.map_view.remove_marker(m)
        self.radar_layer.locked_rays.clear()
        self.radar_layer.acoustic_targets.clear()
        self.radar_layer.mmwave_targets.clear()
        self.last_detection = None

    def update_loop(self, dt):
        if platform == 'android'and PLAYER_AVAILABLE :
            try:
                val = compass.orientation
                if val is not None:
                    self.radar_layer.heading = val % 360
            except Exception:
                pass
        else:
            self.radar_layer.heading =  (self.radar_layer.heading + 0.15) % 360

        now_str = datetime.now().strftime("%d  %b %Y | %I:%M:%S %p" )
        heading = self.radar_layer.heading
        dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        dir_txt = dirs[round(heading / 45) % 8] 

        if self.last_detection:
            mode, info_txt, _ = self.last_detection
            self.hud_label.color = (0.0, 0.95, 1.0, 1) if mode == "MMWAVE" else(1.0, 0.3, 0.3, 1) 
            self.hud_label.text = (
                f"{now_str} | GPS: {self.lat:4f}, {self.lon:.4f} | {int(heading)}\u00b0 {dir_txt}\n"
                f"\u26a0 {info_txt}"
            )  
        else:
            self.hud_label.color = (0.24, 1.0, 0.51, 1)
            self.hud_label.text = (
                f"{now_str} | GPS: {self.lat:.4f}, {self.lon:.4f} | {int(heading)}\u00b0 {dir_txt}\n"
                f"DUAL RADR ACTIVE: 4_MIC ( 500m) + 60GHz VITAL (10m)"
            )
        self.radar_layer.draw_radar()
        self.radar_layer.sweep_angle = (self.radar_layer.sweep_angle + 2.5) % 360

class HybridForestRadarApp(App):
    def build(self):
        return MainHybridScreen()

if __name__ == "__main__" :
    HybridForestRadarApp().run()              

        

                                
            



        
