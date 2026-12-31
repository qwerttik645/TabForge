@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto install
if not exist "models\nmp.onnx" goto install
if not exist "frontend\practice.wav" goto install
.venv\Scripts\python.exe -m scripts.serve
if errorlevel 1 goto fail
exit /b 0
:install
echo Сначала запустите setup.bat
pause
exit /b 1
:fail
echo Не удалось запустить TabForge. Проверьте порт 8765 и установку зависимостей.
pause
exit /b 1
