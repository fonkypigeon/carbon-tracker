"""
CarbonTracker — Real-time power & carbon footprint awareness app
Flask backend + psutil stats + carbon calculations
"""

import os
import sys
import json
import time
import platform
import subprocess
import threading
import webbrowser
from pathlib import Path
from datetime import date, datetime

from flask import Flask, jsonify, render_template, request

# ─── Config paths ────────────────────────────────────────────────────────────
CONFIG_DIR = Path.home() / ".carbon_app"
CONFIG_FILE = CONFIG_DIR / "config.json"
USAGE_FILE = CONFIG_DIR / "usage.json"

# ─── PC Profiles ─────────────────────────────────────────────────────────────
PROFILES = {
    "laptop":          {"label": "💻 Laptop",           "cpu_tdp": 15,  "baseline": 30},
    "desktop":         {"label": "🖥️ Desktop standard", "cpu_tdp": 65,  "baseline": 80},
    "desktop_gaming":  {"label": "🖥️ Desktop gaming",   "cpu_tdp": 125, "baseline": 100},
    "workstation":     {"label": "⚡ Workstation",       "cpu_tdp": 165, "baseline": 150},
}

# ─── Carbon intensity (gCO2/kWh) ─────────────────────────────────────────────
REGIONS = {
    "france":  {"label": "🇫🇷 France",  "gco2_kwh": 52},
    "europe":  {"label": "🇪🇺 Europe",  "gco2_kwh": 295},
    "usa":     {"label": "🇺🇸 USA",     "gco2_kwh": 386},
    "world":   {"label": "🌍 Monde",    "gco2_kwh": 475},
}

# ─── Global state ─────────────────────────────────────────────────────────────
app = Flask(__name__)
_session_start = time.time()
_energy_accumulator = 0.0   # Wh accumulated this session
_last_tick = time.time()
_lock = threading.Lock()


# ─── Config helpers ───────────────────────────────────────────────────────────
def load_config():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text())
        except Exception:
            pass
    return {}


def save_config(cfg: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))


# ─── Daily usage persistence ──────────────────────────────────────────────────
def load_usage():
    today = str(date.today())
    if USAGE_FILE.exists():
        try:
            data = json.loads(USAGE_FILE.read_text())
            if data.get("date") == today:
                return data
        except Exception:
            pass
    return {"date": today, "wh": 0.0}


def save_usage(wh: float):
    today = str(date.today())
    data = load_usage()
    if data["date"] != today:
        data = {"date": today, "wh": 0.0}
    data["wh"] = wh
    USAGE_FILE.write_text(json.dumps(data))


# ─── Hardware stats ───────────────────────────────────────────────────────────
def get_cpu_info():
    try:
        import psutil
        cpu_percent = psutil.cpu_percent(interval=0.1)
    except Exception:
        cpu_percent = 0.0

    cpu_model = platform.processor() or "Unknown CPU"
    # Try cpuinfo for a nicer name
    try:
        import cpuinfo
        info = cpuinfo.get_cpu_info()
        cpu_model = info.get("brand_raw", cpu_model)
    except Exception:
        pass

    cpu_temp = None
    try:
        import psutil
        temps = psutil.sensors_temperatures()
        for key in ("coretemp", "cpu_thermal", "k10temp", "acpitz"):
            if key in temps and temps[key]:
                cpu_temp = temps[key][0].current
                break
    except Exception:
        pass

    return {"percent": cpu_percent, "model": cpu_model, "temp_c": cpu_temp}


def get_ram_info():
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {
            "total_gb": round(vm.total / 1e9, 1),
            "used_gb": round(vm.used / 1e9, 1),
            "percent": vm.percent,
        }
    except Exception:
        return {"total_gb": 0, "used_gb": 0, "percent": 0}


def get_gpu_info():
    # Try nvidia-smi first
    try:
        result = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=name,power.draw,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3
        )
        if result.returncode == 0:
            parts = result.stdout.strip().split(",")
            if len(parts) >= 3:
                name = parts[0].strip()
                try:
                    power_w = float(parts[1].strip())
                except Exception:
                    power_w = None
                try:
                    util_pct = float(parts[2].strip())
                except Exception:
                    util_pct = None
                return {"name": name, "power_w": power_w, "util_pct": util_pct, "source": "nvidia-smi"}
    except Exception:
        pass

    # Try WMI on Windows
    if platform.system() == "Windows":
        try:
            import wmi
            w = wmi.WMI()
            gpus = w.Win32_VideoController()
            if gpus:
                return {"name": gpus[0].Name, "power_w": None, "util_pct": None, "source": "wmi"}
        except Exception:
            pass

    return {"name": "Unknown GPU", "power_w": None, "util_pct": None, "source": "none"}


# ─── Power estimation ─────────────────────────────────────────────────────────
def estimate_power(cpu_percent: float, gpu_info: dict, profile: dict) -> dict:
    cpu_tdp = profile["cpu_tdp"]
    baseline = profile["baseline"]

    cpu_watts = cpu_percent / 100.0 * cpu_tdp

    if gpu_info.get("power_w") is not None:
        gpu_watts = gpu_info["power_w"]
    elif gpu_info.get("util_pct") is not None:
        # Rough estimate: assume 150W TDP for unknown NVIDIA GPU
        gpu_watts = gpu_info["util_pct"] / 100.0 * 150
    else:
        gpu_watts = 0.0

    total_watts = cpu_watts + gpu_watts + baseline
    return {
        "cpu_w": round(cpu_watts, 1),
        "gpu_w": round(gpu_watts, 1),
        "baseline_w": baseline,
        "total_w": round(total_watts, 1),
    }


# ─── Carbon calc ──────────────────────────────────────────────────────────────
def calc_carbon(kwh: float, gco2_kwh: int) -> dict:
    kg_co2 = kwh * gco2_kwh / 1000.0

    # Equivalents
    car_km = kg_co2 / 0.21          # avg car 210gCO2/km
    tgv_km = kg_co2 / 0.00457       # TGV 4.57gCO2/km
    phone_charges = kg_co2 / 0.008  # 8g CO2 per charge
    tree_minutes = (kg_co2 / 0.0000399)  # 57.5g/day = 0.04g/min ≈ 1 arbre 21kg/an

    msg = ""
    if kg_co2 < 0.1:
        msg = "🌟 Excellent ! Vous êtes dans le top des utilisateurs éco-responsables"
    elif kg_co2 < 0.5:
        msg = "👍 Bien ! Votre empreinte est raisonnable"
    elif kg_co2 < 1.0:
        msg = "⚠️ Attention, votre consommation commence à peser"
    else:
        msg = "🔴 Impact élevé — pensez à éteindre votre PC quand vous ne l'utilisez pas"

    return {
        "kg_co2": round(kg_co2, 4),
        "car_km": round(car_km, 2),
        "tgv_km": round(tgv_km, 2),
        "phone_charges": round(phone_charges, 1),
        "tree_minutes": round(tree_minutes, 1),
        "message": msg,
    }


# ─── Energy accumulator thread ────────────────────────────────────────────────
def energy_accumulator_loop():
    global _energy_accumulator, _last_tick
    # Load today's persisted usage
    usage = load_usage()
    with _lock:
        _energy_accumulator = usage["wh"]

    while True:
        time.sleep(5)
        cfg = load_config()
        profile_key = cfg.get("profile", "desktop")
        profile = PROFILES.get(profile_key, PROFILES["desktop"])

        cpu = get_cpu_info()
        gpu = get_gpu_info()
        power = estimate_power(cpu["percent"], gpu, profile)

        now = time.time()
        with _lock:
            elapsed_h = (now - _last_tick) / 3600.0
            _energy_accumulator += power["total_w"] * elapsed_h
            _last_tick = now

        save_usage(_energy_accumulator)


# ─── Flask routes ─────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/config", methods=["GET"])
def api_get_config():
    cfg = load_config()
    return jsonify({
        "config": cfg,
        "profiles": {k: v for k, v in PROFILES.items()},
        "regions": {k: v for k, v in REGIONS.items()},
        "configured": bool(cfg.get("profile") and cfg.get("region")),
    })


@app.route("/api/config", methods=["POST"])
def api_set_config():
    data = request.json or {}
    cfg = load_config()
    if "profile" in data:
        cfg["profile"] = data["profile"]
    if "region" in data:
        cfg["region"] = data["region"]
    save_config(cfg)
    return jsonify({"ok": True, "config": cfg})


@app.route("/api/stats")
def api_stats():
    cfg = load_config()
    profile_key = cfg.get("profile", "desktop")
    region_key = cfg.get("region", "world")
    profile = PROFILES.get(profile_key, PROFILES["desktop"])
    region = REGIONS.get(region_key, REGIONS["world"])

    cpu = get_cpu_info()
    ram = get_ram_info()
    gpu = get_gpu_info()
    power = estimate_power(cpu["percent"], gpu, profile)

    with _lock:
        today_wh = _energy_accumulator
    today_kwh = today_wh / 1000.0

    carbon = calc_carbon(today_kwh, region["gco2_kwh"])

    return jsonify({
        "cpu": cpu,
        "ram": ram,
        "gpu": gpu,
        "power": power,
        "today_kwh": round(today_kwh, 4),
        "carbon": carbon,
        "region": region,
        "profile": profile,
        "profile_key": profile_key,
        "region_key": region_key,
        "timestamp": datetime.now().isoformat(),
    })


@app.route("/api/reset_today", methods=["POST"])
def api_reset_today():
    global _energy_accumulator
    with _lock:
        _energy_accumulator = 0.0
    save_usage(0.0)
    return jsonify({"ok": True})


# ─── Open browser helper ──────────────────────────────────────────────────────
def open_browser_delayed(url: str, delay: float = 1.5):
    def _open():
        time.sleep(delay)
        webbrowser.open(url)
    threading.Thread(target=_open, daemon=True).start()


# ─── System tray (optional) ───────────────────────────────────────────────────
def try_start_tray(url: str):
    try:
        import pystray
        from PIL import Image, ImageDraw

        def make_icon():
            img = Image.new("RGB", (64, 64), color=(20, 20, 20))
            draw = ImageDraw.Draw(img)
            draw.ellipse([8, 8, 56, 56], fill=(34, 197, 94))
            draw.text((18, 18), "🌱", fill=(255, 255, 255))
            return img

        def on_open(icon, item):
            webbrowser.open(url)

        def on_quit(icon, item):
            icon.stop()
            os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem("Open CarbonTracker", on_open, default=True),
            pystray.MenuItem("Quit", on_quit),
        )
        icon = pystray.Icon("CarbonTracker", make_icon(), "CarbonTracker", menu)
        icon.run()
    except Exception:
        # pystray not available or failed — just keep running
        pass


# ─── Main ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    PORT = 7862
    URL = f"http://127.0.0.1:{PORT}"

    # Start energy accumulator in background
    t = threading.Thread(target=energy_accumulator_loop, daemon=True)
    t.start()

    # Open browser after short delay
    open_browser_delayed(URL)

    # Try system tray in separate thread
    tray_thread = threading.Thread(target=try_start_tray, args=(URL,), daemon=True)
    tray_thread.start()

    print(f"🌱 CarbonTracker running at {URL}")
    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
