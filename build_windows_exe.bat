@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

title Bible Story Finder - Windows EXE Builder
echo ============================================================
echo   正在使用 PyInstaller 打包 Windows 獨立執行檔
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [錯誤] 找不到 .venv\Scripts\python.exe，請先執行一次 start_all.bat 完成環境安裝。
    pause
    exit /b 1
)

set "VENV_PY=.venv\Scripts\python.exe"

echo [步驟 1/2] 執行單元測試確認功能正常...
"%VENV_PY%" -m unittest discover -s tests -v
if errorlevel 1 (
    echo [錯誤] 單元測試未通過，已中止打包。
    pause
    exit /b 1
)

echo.
echo [步驟 2/2] 正在建置 dist\BibleStoryFinder\BibleStoryFinder.exe ...
"%VENV_PY%" -m PyInstaller --noconfirm --clean BibleStoryFinder.spec
if errorlevel 1 (
    echo [錯誤] PyInstaller 打包失敗，請檢視上方錯誤訊息。
    pause
    exit /b 1
)

echo.
echo [完成] Windows 執行檔已產生於：
echo   %CD%\dist\BibleStoryFinder\BibleStoryFinder.exe
echo 可將整個 dist\BibleStoryFinder 資料夾壓縮後提供給其他主日學老師使用。
pause
exit /b 0
