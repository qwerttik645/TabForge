@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -c "import sys; assert (3,11)<=sys.version_info[:2]<=(3,13)" || goto python_error
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
set "PY=.venv\Scripts\python.exe"
%PY% -m pip install -r backend\requirements.txt || goto fail
%PY% scripts\model.py || goto fail
%PY% -c "from tests.benchmark import make; import shutil; shutil.copyfile(make('practice')[0],'frontend/practice.wav'); from backend.pitch import model; model()" || goto fail
echo TabForge установлен. Для запуска откройте start.bat
exit /b 0
:python_error
echo Требуется Python 3.11–3.13 в PATH.
pause
exit /b 1
:fail
echo Установка прервана. Проверьте подключение к PyPI и текст ошибки выше.
pause
exit /b 1
