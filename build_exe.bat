@echo off

echo [0/4] Checking Python 3.13 (64-bit)...
py -3.13 --version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Python 3.13 64-bit not found via py launcher.
  echo Install it from: https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
py -3.13 --version

echo [1/4] Installing requirements...
py -3.13 -m pip install -r requirements.txt

echo [2/4] Cleaning previous build...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul

echo [3/4] Building executable (onedir mode)...
py -3.13 -m PyInstaller --noconfirm market_pos.spec

if not exist "dist\market_pos\market_pos.exe" (
  echo.
  echo WARNING: exe not created in dist\market_pos folder. Check errors above.
  pause
  exit /b 1
)

echo [4/4] Done! Executable folder is in dist\market_pos
echo IMPORTANT: copy the WHOLE dist\market_pos folder to the shop computer, not just the exe file.
pause
