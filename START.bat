@echo off
title uDraw Studio PS3 Export Server Launcher
cd /d "%~dp0"

:: 1. Request Administrator privileges (needed for UDP 53, TCP 443, and Firewall rules)
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Requesting Administrator privileges...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

:: 2. Check Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python 3 is not installed or not in PATH.
    echo Download Python from https://www.python.org/downloads/ and check "Add Python to PATH".
    pause
    exit /b 1
)

:: 3. Install cryptography if missing
python -c "import cryptography" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing required Python package ^(cryptography^)...
    python -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to install cryptography. Check your internet connection.
        pause
        exit /b 1
    )
)

:: 4. Ensure Windows Firewall allows PS3 traffic on UDP 53 and TCP 443
netsh advfirewall firewall show rule name="uDraw PS3 DNS (UDP 53)" >nul 2>&1
if %errorlevel% neq 0 (
    netsh advfirewall firewall add rule name="uDraw PS3 DNS (UDP 53)" dir=in action=allow protocol=UDP localport=53 profile=any >nul
)
netsh advfirewall firewall show rule name="uDraw PS3 HTTPS (TCP 443)" >nul 2>&1
if %errorlevel% neq 0 (
    netsh advfirewall firewall add rule name="uDraw PS3 HTTPS (TCP 443)" dir=in action=allow protocol=TCP localport=443 profile=any >nul
)

:: 5. Launch the GUI (no console clutter)
start "" pythonw udraw_gui.py
exit /b 0
