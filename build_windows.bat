@echo off
setlocal
echo ================================================
echo  Compilador Windows - Control Parental MVP
echo ================================================

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    echo Descargalo desde https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/3] Instalando dependencias (psutil, pyinstaller)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [ERROR] Fallo la instalacion de dependencias.
    pause
    exit /b 1
)

echo [2/3] Compilando ejecutable con PyInstaller...
pyinstaller --noconfirm --clean --onefile --windowed ^
    --name "ControlParentalMVP" ^
    --hidden-import tkinter ^
    --hidden-import tkinter.ttk ^
    --hidden-import psutil ^
    main.py

if errorlevel 1 (
    echo [ERROR] Fallo la compilacion con PyInstaller.
    pause
    exit /b 1
)

echo [3/3] Listo! Ejecutable generado en: dist\ControlParentalMVP.exe
echo.
echo Para generar el instalador Setup_ControlParentalMVP.exe:
echo   1. Instala Inno Setup (https://jrsoftware.org/isdl.php)
echo   2. Abre "installer.iss" con Inno Setup Compiler y pulsa Compile (Ctrl+F9)
echo   3. El instalador quedara en: installer_output\Setup_ControlParentalMVP.exe
echo.
pause
