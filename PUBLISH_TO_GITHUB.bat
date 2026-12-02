@echo off
setlocal
REM Usage: PUBLISH_TO_GITHUB.bat https://github.com/YOUR_USER/YOUR_REPO.git
if "%~1"=="" (
  echo Usage: PUBLISH_TO_GITHUB.bat https://github.com/YOUR_USER/YOUR_REPO.git
  exit /b 1
)
cd /d "%~dp0"
git init
git branch -M main
git add .
git commit -m "CS2 Highlight Maker v1.0.0-alpha"
git remote remove origin 2>nul
git remote add origin %1
git push -u origin main
where gh >nul 2>nul
if %errorlevel%==0 (
  gh release create v1.0.0-alpha --prerelease "installer_output\CS2HighlightMaker_Setup.exe" --title "CS2 Highlight Maker v1.0.0-alpha (alpha test)" --notes "Alpha test release, more changes coming soon. Windows installer. Requires CS Demo Manager (the app can download it). See README."
) else (
  echo.
  echo GitHub CLI not found. Upload installer_output\CS2HighlightMaker_Setup.exe manually:
  echo Repo page ^> Releases ^> Draft a new release ^> tag v1.0.0-alpha, tick 'pre-release' ^> attach the file ^> Publish.
)
pause
