@echo off
cd /d "%~dp0"
where python >nul 2>&1 && (python src\gui.py & goto end)
where py >nul 2>&1 && (py src\gui.py & goto end)
echo Python was not found. Open "Anaconda Prompt" and run:  python src\gui.py
:end
pause
