@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import streamlit, av, docx, reportlab, dotenv, pydantic, faster_whisper; from packaging.version import Version; assert Version(streamlit.__version__) >= Version('1.67')" >nul 2>&1
if not errorlevel 1 goto launch
:setup
echo Preparing ACI. First setup requires Python 3.12 and an internet connection.
py -3.12 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-lock.txt
if errorlevel 1 goto failed
:launch
".venv\Scripts\python.exe" -m streamlit run app/main.py --server.address 127.0.0.1
if not errorlevel 1 exit /b 0
:failed
echo Check the error above. See README.md for manual installation commands.
pause
exit /b 1
