@echo off
setlocal
cd /d "%~dp0\.."
echo === 1/3 Installing build tools ===
python -m pip install --upgrade pyinstaller demoparser2 pandas pyarrow polars numpy tqdm || goto fail

echo === 2/3 Building the app (PyInstaller) ===
python -m PyInstaller --noconfirm --clean --windowed --name CS2HighlightMaker --paths src --collect-all demoparser2 --collect-all pyarrow --collect-all polars --collect-all pandas --collect-all numpy --collect-all tqdm src\gui.py || goto fail

echo === 3/3 Building the installer (Inno Setup) ===
set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if "%ISCC%"=="" (
  echo.
  echo The app was built: dist\CS2HighlightMaker\CS2HighlightMaker.exe
  echo To make the installer, install Inno Setup 6 from https://jrsoftware.org/isdl.php and run this file again.
  goto end
)
"%ISCC%" packaging\installer.iss || goto fail
echo.
echo DONE. Installer: installer_output\CS2HighlightMaker_Setup.exe
goto end

:fail
echo.
echo BUILD FAILED - copy the messages above and send them to Claude.
:end
pause
