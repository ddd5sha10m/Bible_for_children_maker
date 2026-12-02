@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM 切換 UTF-8 編碼避免繁體中文亂碼，並強制切回本腳本所在資料夾（避免以系統管理員執行時停在 System32）
chcp 65001 >nul
cd /d "%~dp0"

title Bible Story Finder｜聖經故事素材搜尋器 啟動程式
echo ============================================================
echo   Bible Story Finder｜聖經故事素材搜尋器
echo   工作目錄：%CD%
echo ============================================================
echo.

REM 1. 尋找本機 Python（優先 Python 3.11，其次任何 Python 3）
set "PY_CMD="
where py >nul 2>&1
if %errorlevel%==0 (
    py -3.11 --version >nul 2>&1
    if !errorlevel!==0 (
        set "PY_CMD=py -3.11"
    ) else (
        py -3 --version >nul 2>&1
        if !errorlevel!==0 set "PY_CMD=py -3"
    )
)

if not defined PY_CMD (
    where python >nul 2>&1
    if !errorlevel!==0 (
        python --version >nul 2>&1
        if !errorlevel!==0 set "PY_CMD=python"
    )
)

REM 若 Windows 尚未安裝 Python，嘗試透過 winget 自動安裝 Python 3.11
if not defined PY_CMD (
    echo [提示] 此電腦尚未安裝 Python 3。
    where winget >nul 2>&1
    if !errorlevel!==0 (
        echo [步驟 1/4] 正在透過 winget 自動安裝 Python 3.11，請稍候...
        winget install --id Python.Python.3.11 -e --source winget --accept-package-agreements --accept-source-agreements
        echo.
        echo [完成] Python 3.11 安裝完畢！請關閉此視窗後，重新執行 start_all.bat。
        pause
        exit /b 0
    ) else (
        echo [錯誤] 找不到 Python 3，也無法使用 winget 自動安裝。
        echo 請先至 https://www.python.org/downloads/windows/ 下載安裝 Python 3.11（安裝時請勾選 Add Python to PATH），再重新執行本程式。
        pause
        exit /b 1
    )
)

echo [步驟 1/4] 偵測到 Python：%PY_CMD%
%PY_CMD% --version

REM 2. 建立獨立虛擬環境 .venv（避免影響系統其他套件）
if not exist ".venv\Scripts\python.exe" (
    echo [步驟 2/4] 首次執行，正在建立本機虛擬環境 (.venv)...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [錯誤] 建立虛擬環境失敗，請確認 Python 安裝是否完整。
        pause
        exit /b 1
    )
) else (
    echo [步驟 2/4] 已找到現有虛擬環境 (.venv)。
)

set "VENV_PY=.venv\Scripts\python.exe"
set "STAMP_FILE=.venv\.deps_installed_v1"

REM 3. 安裝相依套件（首次或套件未完成時自動安裝，之後啟動直接略過）
if not exist "%STAMP_FILE%" (
    echo [步驟 3/4] 正在安裝必要套件（PySide6、Pillow、RapidFuzz 等），首次約需 1–3 分鐘...
    "%VENV_PY%" -m pip install --upgrade pip
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [錯誤] 套件安裝失敗，請確認網路連線正常後重新執行 start_all.bat。
        pause
        exit /b 1
    )
    echo installed > "%STAMP_FILE%"
) else (
    echo [步驟 3/4] 套件已就緒，略過安裝。
)

REM 4. 啟動 Bible Story Finder 繁體中文桌面介面
echo [步驟 4/4] 正在啟動 Bible Story Finder...
echo （小提示：程式開啟後，按 Ctrl+Shift+A 可開啟隱藏管理者模式）
echo.
"%VENV_PY%" main.py
if errorlevel 1 (
    echo.
    echo [錯誤] 程式執行過程中發生異常，請檢視上方錯誤訊息。
    pause
    exit /b 1
)

exit /b 0
