# Bible Story Finder｜聖經故事素材搜尋器

讓每一位兒童主日學老師，不論年齡、電腦操作能力或英文程度，只要輸入想教的聖經故事，就能快速找到免費、合法（CC0 / Public Domain）且適合兒童教學的插畫素材。

## MVP 開發進度：Sprint 1–5 全數完成

- **Sprint 1（故事與情節資料庫）**：50 個精選聖經故事（舊約 25＋新約 25）、203 個依聖經敘事排列的情節，每個情節皆附**兒主金句（`key_verse`）**、**品格／真理教學重點（`teaching_points`）**與**生活應用（`life_application`）**，支援繁體中文名稱、別名／俗稱與教學主題搜尋。
- **Sprint 2（圖庫 API 串接）**：完成 `Openverse`（限定插畫／數位藝術）與 `Wikimedia Commons`（`extmetadata`）平行容錯搜尋與品質優先排序（`Openclipart` 依決策暫停使用）。
- **Sprint 3（嚴格三層授權引擎）**：僅允許 `CC0` / `PDM`，實作原始頁面 HTML 交叉驗證、`unverified` 禁止程式內下載保護、多關鍵字（含英文聖經章節與主角人名）自動備援，並產出 30 張隨機抽查表（`docs/sprint3_license_audit_30.md`）。
- **Sprint 4（PySide6 繁體中文桌面介面）**：完成首頁搜尋、即時建議、主題標籤、情節卡片、三欄圖片預覽（支援 SVG 安全轉點陣圖）、單張／批次 ZIP 下載（附 `LICENSES.txt` 與 `README.txt`）、本機 SQLite 收藏與隱藏管理者模式（`Ctrl+Shift+A`）。
- **Sprint 5（Windows 一鍵啟動與驗收）**：提供 `start_all.bat`（將資料夾從 Mac 複製到 Windows 後，以系統管理員執行即可自動建環境並啟動）、選用 `build_windows_exe.bat`＋`BibleStoryFinder.spec` 與兒主老師驗收手冊（`docs/USER_ACCEPTANCE_TEST.md`）。

## Windows 快速啟動（建議方式）

1. 將整個 `Bible_for_children_maker` 資料夾複製到 Windows 電腦（複製前可略過 `.venv/` 與 `data/cache/`）。
2. 對 **`start_all.bat`** 按右鍵 → **「以系統管理員身分執行」**。
3. 首次執行會自動檢查／安裝 Python 3.11、建立 `.venv`、安裝必要套件並開啟桌面介面；後續直接雙擊即可秒開。

## macOS 開發與測試指令

```bash
# 執行全部 23 項單元測試
python3 -m unittest discover -s tests -v

# CLI 快速測試故事、主題與連網授權驗證
python3 main.py --query "耶穌變出食物"
python3 main.py --theme "勇敢"
python3 main.py --query "五餅二魚" --search-images --verify-licenses

# 重新產出 30 張授權抽查表
python3 scripts/audit_30_licenses.py
```

## 專案目錄結構

```text
Bible_for_children_maker/
├── start_all.bat                 # Windows 一鍵環境建置與啟動檔（右鍵系統管理員執行）
├── build_windows_exe.bat         # Windows 端選用 PyInstaller EXE 打包腳本
├── BibleStoryFinder.spec         # PyInstaller 打包設定檔
├── main.py                       # 主程式進入點（無參數啟動 PySide6 GUI；支援 CLI 參數）
├── docs/
│   ├── MVP_SPEC.md               # 定案 MVP 規格書摘要
│   ├── sprint2_verification_report.md
│   ├── sprint3_license_audit_30.md
│   └── USER_ACCEPTANCE_TEST.md   # Windows 部署與兒主老師驗收指南
├── app/                          # ui / core / connectors / services / database / config
├── data/
│   ├── stories.json              # 50 個精選故事（含英文聖經章節與主角關鍵字）
│   └── scenes.json               # 203 個情節（含金句、教學重點、生活應用）
├── assets/styles/main.qss        # 繁體中文桌面介面樣式表
├── scripts/                      # API 實測與 30 張授權抽查腳本
└── tests/                        # 23 項單元測試（覆蓋 AC-001 ~ AC-011）
```
