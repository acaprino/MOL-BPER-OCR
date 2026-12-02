@echo off
setlocal
cd /d "%~dp0"

rem Usa il disco del repository (es. D:) per cache e file temporanei di uv/pip/PyInstaller,
rem evitando errori di spazio insufficiente su C:\Users\...\AppData durante la build.
if not exist "build\.uv-cache" mkdir "build\.uv-cache" >nul 2>&1
if not exist "build\.pip-cache" mkdir "build\.pip-cache" >nul 2>&1
if not exist "build\.tmp" mkdir "build\.tmp" >nul 2>&1
set "UV_CACHE_DIR=%CD%\build\.uv-cache"
set "PIP_CACHE_DIR=%CD%\build\.pip-cache"
set "TMP=%CD%\build\.tmp"
set "TEMP=%CD%\build\.tmp"

rem ============================================================
rem Build del pacchetto portable EdgeAgent solo offline (PyInstaller onedir)
rem Output: dist\EdgeAgent  (da zippare per la consegna)
rem Include: DINOv2 (riconoscimento pagine) + OCRia-nano + LiLT + detector
rem Nessuna chiave API, nessuna dipendenza cloud.
rem ============================================================

rem --- Assicura Python (3.13 o 3.12), installandolo se assente ---
set "PY_CMD="
py -3.13 -c "pass" >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3.13"
if defined PY_CMD goto have_python
py -3.12 -c "pass" >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3.12"
if defined PY_CMD goto have_python
python -c "pass" >nul 2>&1
if not errorlevel 1 set "PY_CMD=python"
if defined PY_CMD goto have_python

echo [INFO] Python non trovato: provo l'installazione automatica via winget...
winget install -e --id Python.Python.3.13 --silent --accept-package-agreements --accept-source-agreements
py -3.13 -c "pass" >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3.13"
if defined PY_CMD goto have_python

echo [ERRORE] Python non disponibile e installazione automatica fallita.
echo          Installa Python 3.12 o 3.13 da https://www.python.org/downloads/ e rilancia.
goto fail

:have_python
if exist ".venv\Scripts\python.exe" goto check_venv_deps

echo [INFO] Creo l'ambiente virtuale e installo le dipendenze...
%PY_CMD% -m venv .venv
if errorlevel 1 (
    echo [ERRORE] Creazione di .venv fallita.
    goto fail
)
call :install_requirements
if errorlevel 1 (
    echo [ERRORE] Installazione dipendenze fallita.
    goto fail
)
goto check_pyinstaller

:check_venv_deps
".venv\Scripts\python.exe" -c "import PyQt6, onnxruntime, rapidocr, transformers, tokenizers, safetensors, torch, torchvision, cv2, omegaconf, pyclipper, shapely" >nul 2>&1
if not errorlevel 1 goto check_pyinstaller

echo [INFO] Aggiorno le dipendenze offline nel .venv esistente...
call :install_requirements
if errorlevel 1 (
    echo [ERRORE] Aggiornamento dipendenze fallito.
    goto fail
)

:check_pyinstaller
".venv\Scripts\python.exe" -m PyInstaller --version >nul 2>&1
if not errorlevel 1 goto clean_dist

echo [INFO] Installo PyInstaller nel venv...
call :install_package "pyinstaller>=6.10,<7"
if errorlevel 1 (
    echo [ERRORE] Installazione di PyInstaller fallita.
    goto fail
)

:clean_dist
rem Pulizia della build precedente: evita residui nel pacchetto finale.
if not exist "dist\EdgeAgent\backup" goto remove_old_dist
".venv\Scripts\python.exe" -c "from pathlib import Path; import sys; p=Path(r'dist\EdgeAgent\backup'); sys.exit(p.resolve()!=p.absolute() or any(p.iterdir()))"
if errorlevel 1 (
    echo [ERRORE] Conserva la cartella dist\EdgeAgent in un altro percorso prima della build: backup contiene dati o non e' accessibile.
    goto fail
)

:remove_old_dist
if exist "dist\EdgeAgent" rmdir /s /q "dist\EdgeAgent" 2>nul
if exist "dist\EdgeAgent" (
    echo [ERRORE] dist\EdgeAgent e' in uso da un altro processo: chiudi EdgeAgent e rilancia.
    goto fail
)

echo [INFO] Build EdgeAgent solo offline in corso (alcuni minuti: include torch/transformers/onnxruntime)...
".venv\Scripts\python.exe" -m PyInstaller edge_agent.spec --noconfirm
if errorlevel 1 (
    echo [ERRORE] Build PyInstaller fallita.
    goto fail
)

echo [INFO] Copio config, .env locale e asset nella cartella portable...
copy /y "src\edge-agent\config.ini" "dist\EdgeAgent\config.ini" >nul
if errorlevel 1 (
    echo [ERRORE] Copia di config.ini fallita.
    goto fail
)
xcopy /e /i /y "src\edge-agent\assets" "dist\EdgeAgent\assets" >nul
if errorlevel 1 (
    echo [ERRORE] Copia di assets fallita.
    goto fail
)
copy /y "src\edge-agent\defaults\env.template" "dist\EdgeAgent\.env" >nul
if errorlevel 1 (
    echo [ERRORE] Copia di env.template fallita.
    goto fail
)

rem Modello DINOv2 (repo fissato + pesi verificati con SHA-256) nella torch-cache del
rem pacchetto: il riconoscimento delle pagine funziona senza rete dal primo avvio.
echo [INFO] Includo il modello DINOv2 nel pacchetto...
".venv\Scripts\python.exe" "tools\bundle_dinov2.py" "dist\EdgeAgent\torch-cache"
if errorlevel 1 (
    echo [ERRORE] Modello DINOv2 non incluso: serve la rete una volta, o la cache torch di questo PC.
    goto fail
)

rem Modelli offline OCRia-nano + LiLT + detector verificati con SHA-256.
echo [INFO] Includo i modelli offline OCRia-nano + LiLT nel pacchetto...
".venv\Scripts\python.exe" "tools\bundle_offline_models.py" "dist\EdgeAgent\models"
if errorlevel 1 (
    echo [ERRORE] Modelli offline non inclusi: esegui 'git lfs pull' e verifica models/ e PP-OCRv6_det_small.onnx.
    goto fail
)

echo [INFO] Creo lo zip finale (puo' richiedere alcuni minuti: include i pesi LiLT da ~1,1 GB)...
set "BUILD_DATE="
for /f "delims=" %%i in ('.venv\Scripts\python.exe -c "from datetime import date; print(date.today().isoformat())"') do set "BUILD_DATE=%%i"
if not defined BUILD_DATE set "BUILD_DATE=offline"
set "ZIP_PATH=dist\EdgeAgent_%BUILD_DATE%_OFFLINE.zip"
".venv\Scripts\python.exe" "tools\package_portable.py" "dist\EdgeAgent" "%ZIP_PATH%"
if errorlevel 1 (
    echo [ERRORE] Creazione zip fallita.
    goto fail
)

echo.
echo [OK] Pacchetto offline pronto: %ZIP_PATH%
echo      Funziona interamente senza rete (DINOv2 + OCRia-nano + LiLT) e non richiede alcuna chiave API.
set "RC=0"
goto finish

:install_requirements
call :ensure_installer
if errorlevel 1 exit /b 1
if "%INSTALLER%"=="uv" goto install_requirements_uv
".venv\Scripts\python.exe" -m pip install -r requirements.txt
exit /b %errorlevel%

:install_requirements_uv
uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt
exit /b %errorlevel%

:install_package
call :ensure_installer
if errorlevel 1 exit /b 1
if "%INSTALLER%"=="uv" goto install_package_uv
".venv\Scripts\python.exe" -m pip install "%~1"
exit /b %errorlevel%

:install_package_uv
uv pip install --python ".venv\Scripts\python.exe" "%~1"
exit /b %errorlevel%

:ensure_installer
set "INSTALLER="
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if not errorlevel 1 (
    set "INSTALLER=pip"
    exit /b 0
)
where uv >nul 2>&1
if not errorlevel 1 (
    echo [INFO] pip assente in .venv: uso uv per installare le dipendenze...
    set "INSTALLER=uv"
    exit /b 0
)
echo [INFO] pip assente in .venv: provo ensurepip...
".venv\Scripts\python.exe" -m ensurepip --upgrade
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if not errorlevel 1 (
    set "INSTALLER=pip"
    exit /b 0
)
echo [ERRORE] Ne' pip ne' uv disponibili per installare le dipendenze in .venv.
exit /b 1

:fail
set "RC=1"
echo.
echo [FALLITO] Build interrotta. Leggi il messaggio di errore qui sopra.

:finish
set "_CMD=%cmdcmdline:"=%"
echo "%_CMD%" | find /i "%~f0" >nul 2>&1
if not errorlevel 1 pause
endlocal & exit /b %RC%
