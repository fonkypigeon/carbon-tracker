# 🌱 CarbonTracker

**Real-time PC power consumption & carbon footprint awareness app.**

A small desktop app that shows your estimated energy use and CO₂ footprint based on your CPU/GPU load — with a beautiful dark-theme dashboard in your browser.

---

## Features

- ⚡ **Live power estimation** — CPU × TDP + GPU watts + baseline
- 🌱 **Carbon footprint** — gCO₂/kWh based on your grid (France, Europe, USA, Monde)
- 📊 **Equivalences** — km in car/TGV, smartphone charges, tree absorption minutes
- 💬 **Motivational feedback** — dynamic message based on daily usage
- 🗂️ **Config stored locally** in `~/.carbon_app/config.json`
- 🖥️ **System tray icon** (optional, requires `pystray` + `Pillow`)
- 🔄 **Auto-refresh** every 5 seconds

---

## Quick Start

### Windows (.exe)

Download `CarbonTracker.exe` from [GitHub Actions artifacts](../../actions) and double-click it.
Your browser will open automatically at `http://127.0.0.1:7862`.

### Windows (Python fallback)

```bat
run.bat
```

### Linux / macOS

```bash
chmod +x run.sh
./run.sh
```

---

## First Launch

On first run, a **setup wizard** appears:

1. **Choose your PC type** — sets CPU TDP and baseline power
   - 💻 Laptop (15W TDP, 30W baseline)
   - 🖥️ Desktop standard (65W TDP, 80W baseline)
   - 🖥️ Desktop gaming (125W TDP, 100W baseline)
   - ⚡ Workstation (165W TDP, 150W baseline)

2. **Choose your grid** — sets gCO₂/kWh
   - 🇫🇷 France — 52 gCO₂/kWh
   - 🇪🇺 Europe — 295 gCO₂/kWh
   - 🇺🇸 USA — 386 gCO₂/kWh
   - 🌍 Monde — 475 gCO₂/kWh

Settings are saved to `~/.carbon_app/config.json`. You can change them anytime via the ⚙️ button.

---

## How Power is Estimated

```
Total Watts = (CPU% × CPU_TDP) + GPU_Watts + Baseline
```

- **GPU watts** — read from `nvidia-smi` if available, otherwise estimated from GPU utilization
- **Baseline** — accounts for RAM, storage, display, motherboard, fans
- **Carbon** — `Total Watts × hours × gCO₂/kWh`

> ⚠️ This is an **estimation**, not a hardware power meter. Real consumption varies.

---

## Building the .exe

Push to GitHub — the [Actions workflow](.github/workflows/build.yml) will automatically build `CarbonTracker.exe` using PyInstaller on `windows-latest`.

Download the artifact from the **Actions** tab after the workflow completes.

### Manual build (Windows)

```powershell
pip install pyinstaller flask psutil py-cpuinfo pystray Pillow
pyinstaller --onefile --windowed --name "CarbonTracker" --add-data "templates;templates" app.py
# Output: dist/CarbonTracker.exe
```

---

## Project Structure

```
carbon-app/
├── app.py                        # Flask backend + stats + carbon calc
├── templates/
│   └── index.html               # Single-page UI (dark theme)
├── requirements.txt
├── run.sh                        # Linux launch script
├── run.bat                       # Windows launch script
├── .github/
│   └── workflows/
│       └── build.yml            # GitHub Actions → Windows .exe
└── README.md
```

---

## Carbon Equivalences

| Equivalent | Basis |
|---|---|
| 🚗 km voiture | 210 gCO₂/km (voiture moyenne) |
| 🚄 km TGV | 4.57 gCO₂/km |
| 📱 charge smartphone | ~8 gCO₂/charge |
| 🌳 absorption arbre | 21 kg CO₂/an = 57.5 gCO₂/jour |

---

## License

MIT — Free to use, share, and modify.
