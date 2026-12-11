@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -c "import streamlit, mediapipe, cv2" >nul 2>&1
if errorlevel 1 (
  echo Setup is missing or incomplete. Run Setup PalmTrace.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\setup.py
if errorlevel 1 (
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app.py
pause
