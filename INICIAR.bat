@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Instala Python desde python.org marcando "Add python to PATH"
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Preparando por primera vez, espera un momento...
  python -m venv ".venv"
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install -q -r "%~dp0requirements.txt"
if errorlevel 1 goto error
if not exist "%~dp0herramientas\platform-tools\adb.exe" (
  echo Descargando adb ^(solo la primera vez^)...
  powershell -NoProfile -Command "try { $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -Uri 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile \"$env:TEMP\platform-tools.zip\" -ErrorAction Stop; Expand-Archive -Force -LiteralPath \"$env:TEMP\platform-tools.zip\" -DestinationPath '%~dp0herramientas' -ErrorAction Stop } catch { exit 1 }"
  if errorlevel 1 echo No se pudo descargar adb; funcionara solo el modo anclaje USB
)
".venv\Scripts\python.exe" "%~dp0servidor.py"
goto fin
:error
echo Algo salio mal al preparar el programa. Revisa tu internet y vuelve a intentar.
:fin
pause
