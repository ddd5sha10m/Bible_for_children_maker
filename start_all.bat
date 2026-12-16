@echo off
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

title Bible Story Finder
echo ============================================================
echo   Bible Story Finder - 聖經故事素材搜尋器
echo   工作目錄: %CD%
echo ============================================================
echo.

REM === Step 1: Detect Python 3 ===
set "PY_CMD="

where py >nul 2>&1
if errorlevel 1 goto :check_python_exe

py -3.11 --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3.11"
    goto :python_found
)

py -3 --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto :python_found
)

:check_python_exe
where python >nul 2>&1
if errorlevel 1 goto :python_missing

python --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto :python_found
)

:python_missing
echo [提示] 此電腦尚未安裝 Python 3。
where winget >nul 2>&1
if errorlevel 1 goto :python_manual

echo [步驟 1/4] 正在透過 winget 自動安裝 Python 3.11，請稍候...
winget install --id Python.Python.3.11 -e --source winget --accept-package-agreements --accept-source-agreements
echo.
echo [完成] Python 3.11 安裝完畢！請關閉此視窗後，重新執行 start_all.bat。
pause
exit /b 0

:python_manual
echo [錯誤] 找不到 Python 3，也無法使用 winget 自動安裝。
echo 請先至 https://www.python.org/downloads/windows/ 下載安裝 Python 3.11
echo 安裝時請務必勾選 Add Python to PATH，完成後再重新執行 start_all.bat。
pause
exit /b 1

:python_found
echo [步驟 1/4] 偵測到 Python: %PY_CMD%
%PY_CMD% --version

REM === Step 2: Create local virtual environment ===
if exist ".venv\Scripts\python.exe" goto :venv_ready

echo [步驟 2/4] 首次執行，正在建立本機虛擬環境 .venv ...
%PY_CMD% -m venv .venv
if errorlevel 1 (
    echo [錯誤] 建立虛擬環境失敗，請確認 Python 安裝是否完整。
    pause
    exit /b 1
)
goto :install_deps

:venv_ready
echo [步驟 2/4] 已找到現有虛擬環境 .venv

:install_deps
set "VENV_PY=.venv\Scripts\python.exe"
set "STAMP_FILE=.venv\.deps_installed_v1"

REM === Step 3: Install Python dependencies ===
if exist "%STAMP_FILE%" goto :deps_ready

echo [步驟 3/4] 正在安裝必要套件 PySide6 / Pillow / RapidFuzz，首次約需 1-3 分鐘...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [錯誤] 套件安裝失敗，請確認網路連線正常後重新執行 start_all.bat。
    pause
    exit /b 1
)
echo installed > "%STAMP_FILE%"
goto :launch_app

:deps_ready
echo [步驟 3/4] 套件已就緒，略過安裝。

:launch_app
REM === Step 4: Launch Bible Story Finder GUI ===
if not exist "app\connectors\freebibleimages.py" (
    echo [錯誤] 找不到 app\connectors\freebibleimages.py！
    echo 請確認從 Mac 複製或解壓縮過來時，app 資料夾內的子資料夾都有完整保留。
    pause
    exit /b 1
)
set "PYTHONPATH=%~dp0"
echo [步驟 4/4] 正在啟動 Bible Story Finder...
echo 小提示：程式開啟後，按 Ctrl+Shift+A 可開啟隱藏管理者模式。
echo.
"%VENV_PY%" main.py
if errorlevel 1 (
    echo.
    echo [錯誤] 程式執行過程中發生異常，請檢視上方錯誤訊息。
    pause
    exit /b 1
)

exit /b 0
