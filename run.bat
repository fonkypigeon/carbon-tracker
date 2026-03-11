@echo off
REM CarbonTracker — Windows launch script (fallback without .exe)
echo 🌱 CarbonTracker — Lancement...

cd /d "%~dp0"

REM Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python non trouvé. Installez Python 3.11+ depuis https://python.org
    pause
    exit /b 1
)

REM Create venv if needed
if not exist ".venv\" (
    echo 📦 Création de l'environnement virtuel...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo 📥 Installation des dépendances...
pip install -q -r requirements.txt

echo 🌱 Démarrage de CarbonTracker sur http://127.0.0.1:7862 ...
python app.py

pause
