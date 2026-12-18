@echo off
chcp 65001 >nul
cd /d "%~dp0"
set /p VER=<VERSION

echo [GLACIS v%VER%] Dang dong goi GLACIS.exe...
python -m pip show pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo [GLACIS] Dang cai PyInstaller...
    python -m pip install pyinstaller
)

:: Ban 1 file: GLACIS.spec chi bat ONEFILE roi dung chung cau hinh trong GLACIS_dir.spec
python -m PyInstaller --noconfirm --clean GLACIS.spec

if %errorlevel% equ 0 (
    echo.
    echo [GLACIS v%VER%] Hoan tat! File nam tai: dist\GLACIS.exe
) else (
    echo.
    echo [GLACIS v%VER%] Dong goi that bai!
)
pause
