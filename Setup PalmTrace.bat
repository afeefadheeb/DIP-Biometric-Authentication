@echo off
setlocal
cd /d "%~dp0"
if not exist "requirements.txt" goto notextracted

rem A .venv copied from another computer does not work, so rebuild it.
if exist ".venv" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1 || rmdir /s /q ".venv"
)
if exist ".venv\Scripts\python.exe" goto install

set "PY="
for %%V in (3.12 3.11 3.10) do if not defined PY py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
if not defined PY python -c "import sys; sys.exit(not (3,10) <= sys.version_info[:2] <= (3,12))" >nul 2>&1 && set "PY=python"
if not defined PY goto nopython
%PY% -m venv .venv
if errorlevel 1 goto fail

:install
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" scripts\setup.py
if errorlevel 1 goto fail
echo Setup complete. Open Start PalmTrace.bat.
pause
exit /b 0

:notextracted
echo Project files are missing. Extract the whole ZIP, then run this file again.
pause
exit /b 1
:nopython
echo Python 3.10, 3.11 or 3.12 was not found. Install 64-bit Python 3.12 from python.org.
pause
exit /b 1
:fail
echo Setup failed. Read the error above. Internet access is required.
pause
exit /b 1
