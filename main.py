#!/usr/bin/env python3
"""WiFi Movement Flow - Python version.

Run:
    python main.py              # GUI (Kivy if installed, else Tkinter)
    python main.py --demo       # simulated movement, no hardware
    python main.py --console    # terminal only, auto WiFi+BLE scan
    python main.py --demo --once  # one scan, print result (for testing)

Android APK: build with Buildozer using the included buildozer.spec
(see README_BN.md). This same main.py is the Android entry point.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wifi_movement.motion import MotionEstimator
from wifi_movement.scanner import DemoScanner, scan_ble, scan_wifi

ON_ANDROID = "ANDROID_ARGUMENT" in os.environ or os.path.exists(
    "/system/build.prop")


class Engine:
    """Background auto-scanner shared by every UI."""

    def __init__(self, demo: bool = False, use_ble: bool = True):
        self.demo = demo
        self.use_ble = use_ble
        self.estimator = MotionEstimator()
        self.demo_scanner = DemoScanner()
        self.state = {"motion": 0.0, "presence": False, "packets": 0,
                      "aps": 0, "x": 0.5, "y": 0.5, "strongest": None}
        self.readings = []
        self.running = False
        self.status = "শুরু হচ্ছে…"

    def scan_once(self):
        if self.demo:
            readings = self.demo_scanner.scan()
            self.status = "Demo mode (simulated)"
        elif ON_ANDROID:
            from wifi_movement.android_scanner import scan_wifi_android
            readings = scan_wifi_android()
            self.status = ("Android WiFi scan" if readings else
                           "Scan খালি — Location ON + permission দাও")
        else:
            readings = scan_wifi()
            if self.use_ble:
                readings += scan_ble(timeout=2.0)
            self.status = ("Auto scan চলছে" if readings else
                           "WiFi পাওয়া যায়নি — Demo mode চালাও")
        self.readings = readings
        self.state = self.estimator.update(readings)
        return self.state

    def start(self, interval: float = 2.0):
        self.running = True

        def loop():
            while self.running:
                try:
                    self.scan_once()
                except Exception as exc:          # never crash the UI
                    self.status = f"Scan error: {exc}"
                time.sleep(0.7 if self.demo else interval)

        threading.Thread(target=loop, daemon=True).start()

    def stop(self):
        self.running = False


# ------------------------------------------------------------------ console
def run_console(engine: Engine, once: bool = False):
    print("WiFi Movement Flow (Python) — Ctrl+C থামাতে")
    print("সতর্কতা: এটা RSSI fluctuation, আসল CSI নয়।")
    try:
        while True:
            s = engine.scan_once()
            bar = "#" * int(s["motion"] / 5)
            print(f"Motion {s['motion']:5.1f}% [{bar:<20}] "
                  f"Presence={'আছে' if s['presence'] else 'খালি'} "
                  f"AP/BLE={s['aps']} packets={s['packets']} "
                  f"| {engine.status}")
            for r in sorted(engine.readings, key=lambda r: -r.rssi)[:6]:
                print(f"   {r.kind.upper():4} {r.name[:28]:28} "
                      f"{r.rssi:6.1f} dBm  {r.address}")
            if once:
                return
            time.sleep(0.7 if engine.demo else 2.0)
    except KeyboardInterrupt:
        print("\nবন্ধ।")


# ------------------------------------------------------------------ Tkinter
def run_tkinter(engine: Engine):
    import tkinter as tk

    root = tk.Tk()
    root.title("WiFi Movement Flow (Python)")
    root.geometry("760x560")
    canvas = tk.Canvas(root, bg="#0b1220", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    label = tk.Label(root, font=("Sans", 13), bg="#0b1220", fg="white")
    label.pack(fill="x")
    engine.start()
    trail, phase = [], [0.0]

    def draw():
        phase[0] += 0.12
        w, h = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        s = engine.state
        # room
        canvas.create_rectangle(30, 30, w - 30, h - 30,
                                outline="#2dd4bf", width=2)
        rx, ry = 90, 90                                  # router
        canvas.create_oval(rx - 14, ry - 14, rx + 14, ry + 14,
                           fill="#f59e0b", outline="")
        canvas.create_text(rx, ry + 28, text="WiFi", fill="white")
        for i in range(3):                               # waves
            r = ((phase[0] * 40 + i * 45) % 135) + 18
            canvas.create_oval(rx - r, ry - r, rx + r, ry + r,
                               outline="#164e63")
        px, py = 30 + s["x"] * (w - 60), 30 + s["y"] * (h - 60)
        trail.append((px, py))
        del trail[:-28]
        for i in range(1, len(trail)):
            canvas.create_line(*trail[i - 1], *trail[i], fill="#38bdf8")
        for i in range(14):                              # flow particles
            t = (phase[0] * 0.25 + i / 14.0) % 1.0
            fx, fy = rx + (px - rx) * t, ry + (py - ry) * t
            canvas.create_oval(fx - 3, fy - 3, fx + 3, fy + 3,
                               fill="#2dd4bf", outline="")
        canvas.create_oval(px - 16, py - 16, px + 16, py + 16,
                           fill="#e11d48" if s["presence"] else "#64748b",
                           outline="white", width=2)
        canvas.create_text(px, py - 28, text="মানুষ", fill="white")
        label.config(
            text=f"Motion {s['motion']:.0f}%  |  "
                 f"{'মানুষ আছে' if s['presence'] else 'খালি'}  |  "
                 f"AP/BLE {s['aps']}  |  packets {s['packets']}  |  "
                 f"{engine.status}")
        root.after(90, draw)

    draw()
    root.mainloop()
    engine.stop()


# --------------------------------------------------------------------- Kivy
def run_kivy(engine: Engine):
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.graphics import Color, Ellipse, Line, Rectangle
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.slider import Slider
    from kivy.uix.widget import Widget

    class FlowView(Widget):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.phase = 0.0
            self.trail = []
            Clock.schedule_interval(self.redraw, 1 / 20)

        def redraw(self, _dt):
            self.phase += 0.12
            s, w, h = engine.state, self.width, self.height
            self.canvas.clear()
            with self.canvas:
                Color(0.04, 0.07, 0.13, 1)
                Rectangle(pos=self.pos, size=self.size)
                Color(0.18, 0.83, 0.75, 1)
                Line(rectangle=(self.x + 20, self.y + 20, w - 40, h - 40),
                     width=2)
                rx, ry = self.x + 80, self.y + h - 80
                Color(0.96, 0.62, 0.04, 1)
                Ellipse(pos=(rx - 14, ry - 14), size=(28, 28))
                for i in range(3):
                    r = ((self.phase * 40 + i * 45) % 135) + 18
                    Color(0.1, 0.4, 0.5, 0.7)
                    Line(circle=(rx, ry, r), width=1.5)
                px = self.x + 20 + s["x"] * (w - 40)
                py = self.y + 20 + (1 - s["y"]) * (h - 40)
                self.trail.append((px, py))
                del self.trail[:-28]
                if len(self.trail) > 1:
                    Color(0.22, 0.74, 0.97, 1)
                    Line(points=[c for p in self.trail for c in p], width=2)
                Color(0.18, 0.83, 0.75, 1)
                for i in range(14):
                    t = (self.phase * 0.25 + i / 14.0) % 1.0
                    fx, fy = rx + (px - rx) * t, ry + (py - ry) * t
                    Ellipse(pos=(fx - 3, fy - 3), size=(6, 6))
                Color(0.88, 0.11, 0.28, 1) if s["presence"] else \
                    Color(0.39, 0.45, 0.55, 1)
                Ellipse(pos=(px - 16, py - 16), size=(32, 32))

    class MovementApp(App):
        def build(self):
            if ON_ANDROID:
                from wifi_movement.android_scanner import request_permissions
                request_permissions()
            engine.start()
            layout = BoxLayout(orientation="vertical")
            self.info = Label(size_hint=(1, 0.14), font_size="16sp")
            layout.add_widget(FlowView(size_hint=(1, 0.72)))
            layout.add_widget(self.info)
            row = BoxLayout(size_hint=(1, 0.14))
            demo_btn = Button(text="Demo ON/OFF")
            demo_btn.bind(on_press=lambda *_:
                          setattr(engine, "demo", not engine.demo))
            row.add_widget(demo_btn)
            slider = Slider(min=0.5, max=3.0, value=1.0)
            slider.bind(value=lambda _w, v:
                        setattr(engine.estimator, "sensitivity", v))
            row.add_widget(slider)
            layout.add_widget(row)
            Clock.schedule_interval(self.refresh, 0.5)
            return layout

        def refresh(self, _dt):
            s = engine.state
            self.info.text = (
                f"Motion {s['motion']:.0f}% | "
                f"{'Presence: YES' if s['presence'] else 'Presence: empty'}"
                f" | AP/BLE {s['aps']} | packets {s['packets']}\n"
                f"{engine.status}")

    MovementApp().run()
    engine.stop()


def main():
    ap = argparse.ArgumentParser(description="WiFi Movement Flow (Python)")
    ap.add_argument("--demo", action="store_true",
                    help="simulated movement, no hardware needed")
    ap.add_argument("--console", action="store_true", help="terminal UI")
    ap.add_argument("--once", action="store_true",
                    help="single scan then exit")
    ap.add_argument("--no-ble", action="store_true",
                    help="skip Bluetooth LE scan")
    args = ap.parse_args()
    engine = Engine(demo=args.demo, use_ble=not args.no_ble)

    if args.console or args.once:
        run_console(engine, once=args.once)
        return
    try:
        import kivy  # noqa: F401
        run_kivy(engine)
    except ImportError:
        try:
            run_tkinter(engine)
        except Exception:
            run_console(engine)


if __name__ == "__main__":
    main()
