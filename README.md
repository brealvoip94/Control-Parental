# Control Parental MVP (Python + Kit Instalador Windows)

Prototipo funcional inspirado en HT Parental Controls: bloqueo y límite diario de aplicaciones, bloqueo web básico por archivo `hosts`, horarios de uso, registro de actividad en SQLite y panel de administración protegido con contraseña.

## Ejecutar en modo código fuente

```bash
pip install -r requirements.txt
python main.py
```

- **Contraseña maestra inicial:** `admin123` (cámbiala en la pestaña **Configuración**).
- **Modo simulación (sin cerrar apps ni editar `hosts`):** `python main.py --dry-run`
- **Solo motor de vigilancia (sin ventana):** `python main.py --monitor`

## Cómo generar el instalador `Setup_ControlParentalMVP.exe` en Windows

### Opción A: Localmente en tu PC con Windows
1. Haz doble clic en **`build_windows.bat`**. Instalará `pyinstaller` y `psutil`, y generará `dist\ControlParentalMVP.exe`.
2. Instala **Inno Setup 6** desde https://jrsoftware.org/isdl.php.
3. Abre **`installer.iss`** con Inno Setup Compiler y pulsa **Compile (`Ctrl+F9`)**.
4. Obtendrás el instalador listo en `installer_output\Setup_ControlParentalMVP.exe` (pide permisos de Administrador, crea accesos directos, ofrece arranque automático con Windows y desinstalador).

### Opción B: Automáticamente en GitHub Actions (sin instalar nada en tu PC)
1. Sube esta carpeta a un repositorio de GitHub.
2. Ve a la pestaña **Actions** y ejecuta **Compilar instalador Windows**.
3. Descarga el artefacto `Setup_ControlParentalMVP.exe`.

## Estructura del proyecto

- `main.py`: punto de entrada (`--gui`, `--monitor`, `--dry-run`).
- `database.py`: base de datos SQLite, hash PBKDF2-SHA256, reglas y reportes.
- `enforcer.py`: vigilancia de procesos, límites horarios/diarios y edición reversible de `hosts`.
- `gui.py`: interfaz gráfica en `tkinter` protegida con contraseña.
- `build_windows.bat`: compilador automático del `.exe` con PyInstaller.
- `installer.iss`: script de Inno Setup en español.
- `.github/workflows/build-windows.yml`: compilación automática en la nube (`windows-latest`).
