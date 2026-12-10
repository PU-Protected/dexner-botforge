@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [CHYBA] Python nie je v PATH.
    echo Nainstaluj Python 3.10+ a pridaj ho do PATH.
    pause
    exit /b 1
)

python -c "import PyInstaller" >nul 2>nul
if errorlevel 1 (
    echo [CHYBA] Chyba PyInstaller.
    echo Spusti: python -m pip install -r requirements.txt pyinstaller
    pause
    exit /b 1
)

echo [1/2] Cistim stary build...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo [2/2] Buildim exe...
python -m PyInstaller --noconfirm --clean DexnerBotForge.spec
if errorlevel 1 (
    echo.
    echo [CHYBA] Build zlyhal. Pozri vystup vyssie.
    pause
    exit /b 1
)

echo.
echo HOTOVO: %CD%\dist\DexnerBotForge.exe
echo.
echo Admin kluc patri do: %%APPDATA%%\DexnerBotForge\firebase_admin_key.json
echo (nie do .exe - kvoli bezpecnosti)
pause
