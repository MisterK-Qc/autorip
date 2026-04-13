@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  AutoRip Standalone - Build exe
echo ============================================================
echo.

if not exist venv\Scripts\python.exe (
    echo ERREUR : venv introuvable. Lancez d'abord install.bat
    pause
    exit /b 1
)

if not exist main.py (
    echo ERREUR : main.py introuvable.
    echo Lancez ce script depuis le dossier standalone\
    pause
    exit /b 1
)

echo Recherche des DLLs natives...
venv\Scripts\python.exe build_helper.py

if %errorLevel% NEQ 0 (
    echo.
    echo ERREUR : La construction a echoue. Voir les messages ci-dessus.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Succes !  dist\AutoRip.exe
echo ============================================================
echo.
pause
endlocal
