@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================================
echo  AutoRip Standalone - Installation
echo ============================================================
echo.

:: ----------------------------------------------------------------
:: 1. Droits administrateur
:: ----------------------------------------------------------------
net session >nul 2>&1
if %errorLevel% NEQ 0 (
    echo ERREUR : Lancez ce script en tant qu'administrateur.
    echo Clic droit sur install.bat puis "Executer en tant qu'administrateur".
    pause
    exit /b 1
)

:: ----------------------------------------------------------------
:: 2. Python 3.11+
:: ----------------------------------------------------------------
echo [1/4] Verification de Python...
python --version >nul 2>&1
if %errorLevel% NEQ 0 (
    echo ERREUR : Python est introuvable dans le PATH.
    echo Telechargez Python 3.11+ sur https://www.python.org/downloads/
    echo Cochez "Add Python to PATH" lors de l'installation.
    start https://www.python.org/downloads/
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
for /f "tokens=1,2 delims=." %%a in ("%PYVER%") do (
    set PYMAJOR=%%a
    set PYMINOR=%%b
)

if %PYMAJOR% LSS 3 (
    echo ERREUR : Python 3.11+ requis. Version detectee : %PYVER%
    pause
    exit /b 1
)
if %PYMAJOR% EQU 3 if %PYMINOR% LSS 11 (
    echo ERREUR : Python 3.11+ requis. Version detectee : %PYVER%
    pause
    exit /b 1
)
echo     OK - Python %PYVER%
echo.

:: ----------------------------------------------------------------
:: 3. Environnement virtuel
:: ----------------------------------------------------------------
echo [2/4] Creation du venv Python...
if not exist venv\ (
    python -m venv venv
    if %errorLevel% NEQ 0 (
        echo ERREUR : Impossible de creer le venv.
        pause
        exit /b 1
    )
    echo     OK - venv cree.
) else (
    echo     OK - venv deja existant, reutilisation.
)
echo.

:: ----------------------------------------------------------------
:: 4. Dependances Python
:: ----------------------------------------------------------------
echo [3/4] Installation des dependances...
venv\Scripts\python.exe -m pip install --upgrade pip --quiet
if %errorLevel% NEQ 0 (
    echo ERREUR : Mise a jour de pip echouee.
    pause
    exit /b 1
)

venv\Scripts\python.exe -m pip install -r requirements_win.txt
if %errorLevel% NEQ 0 (
    echo ERREUR : Installation des dependances echouee.
    pause
    exit /b 1
)
echo     OK - dependances installees.
echo.

:: ----------------------------------------------------------------
:: 5. Verification des modules cles
:: ----------------------------------------------------------------
echo [4/4] Verification des modules...

venv\Scripts\python.exe -c "import soundfile" >nul 2>&1
if %errorLevel% NEQ 0 (
    echo ERREUR : soundfile non disponible.
    pause
    exit /b 1
)
echo     OK - soundfile (encodeur FLAC/OGG/WAV)

venv\Scripts\python.exe -c "import lameenc" >nul 2>&1
if %errorLevel% NEQ 0 (
    echo AVERTISSEMENT : lameenc non disponible - encodage MP3 desactive.
) else (
    echo     OK - lameenc (encodeur MP3)
)

echo     OK - disc ID calcule en pur Python (pas de DLL externe requise)

venv\Scripts\python.exe -c "import flask" >nul 2>&1
if %errorLevel% NEQ 0 (
    echo ERREUR : flask non disponible.
    pause
    exit /b 1
)
echo     OK - flask (interface web)

venv\Scripts\python.exe -c "import pystray" >nul 2>&1
if %errorLevel% NEQ 0 (
    echo AVERTISSEMENT : pystray non disponible - icone barre systeme desactivee.
) else (
    echo     OK - pystray (icone barre systeme)
)
echo.

:: ----------------------------------------------------------------
:: Fin
:: ----------------------------------------------------------------
echo ============================================================
echo  Installation terminee avec succes !
echo ============================================================
echo.
echo Pour lancer AutoRip :
echo   venv\Scripts\pythonw.exe main.py
echo.
echo Interface de configuration :
echo   http://localhost:5000/config
echo.
echo Pour construire un exe portable :
echo   build_exe.bat
echo.
pause
endlocal
