@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
where git >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Please install Git for Windows first: https://git-scm.com/download/win
  pause
  exit /b 1
)
if not exist ".git" (
 git init -b main || goto failed
)
set "REPO=https://github.com/k-66666/AI-X-Writing-Skills.git"
echo Default repository: %REPO%
set /p "CUSTOM=Enter your PRIVATE GitHub repo URL (press Enter to use default): "
if not "%CUSTOM%"=="" set "REPO=%CUSTOM%"
git remote get-url origin >nul 2>&1
if errorlevel 1 (
  git remote add origin "%REPO%" || goto failed
) else (
  echo Existing origin:
  git remote -v
  echo If incorrect, please change using git remote set-url origin YOUR_URL.
)
git add -A || goto failed
git diff --cached --quiet
if errorlevel 1 (
 git -c user.name="AI X Skills Initializer" -c user.email="noreply@users.noreply.github.com" commit -m "Initialize private AI X Skills workspace" || goto failed
)
git push -u origin main || goto failed
echo.
echo SUCCESS: repository uploaded. Check GitHub Actions settings next.
pause
exit /b 0
:failed
echo.
echo Setup failed. Check that the repo exists, is PRIVATE, is EMPTY and your GitHub login has write access.
pause
exit /b 1
