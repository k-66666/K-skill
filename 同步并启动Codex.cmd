@echo off
chcp 65001 >nul
cd /d "%~dp0"
where git >nul 2>&1 || (echo Git is not installed.& pause & exit /b 1)
git pull --ff-only || (echo Pull failed. Please resolve local changes/conflict before launching.& pause & exit /b 1)
if exist "..\.agents\skills" (
  xcopy /E /I /Y ".agents\skills\*" "..\.agents\skills\" >nul
)
if exist "..\data" (
  xcopy /E /I /Y "data\*" "..\data\" >nul
)
where codex >nul 2>&1
if errorlevel 1 (
 echo Synced to local workspace and parent folder. Codex CLI not found; please open this folder with Codex Desktop or Antigravity.
 pause
 exit /b 0
)
codex
