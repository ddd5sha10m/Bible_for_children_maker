# Bible Story Finder｜聖經故事素材搜尋器

讓每一位兒童主日學老師，不論年齡、電腦操作能力或英文程度，只要輸入想教的聖經故事，就能快速找到免費、合法（CC0 / Public Domain）且適合兒童教學的插畫素材。

## 目前進度：Sprint 1（故事資料庫與核心引擎）

- **專案架構**：已完成模組化目錄結構（`ui`、`core`、`connectors`、`services`、`database`、`data`、`tests`）。
- **50 個精選聖經故事（`data/stories.json`）**：舊約 25 個＋新約 25 個，包含繁體中文名稱、常見別名／俗稱、經文範圍、教學摘要、分類與英文搜尋關鍵字。
- **故事情節資料庫（`data/scenes.json`）**：每個故事皆包含 4–5 個依聖經敘事順序排列的情節（共 203 個情節），並附對應經文與英文搜尋詞。
- **故事搜尋引擎（`app/core/story_engine.py`）**：支援繁體中文精確搜尋、別名對應、口語模糊比對（「你是不是想搜尋這個故事？」）、輸入即時建議與管理者編輯功能。
- **SQLite 資料庫（`app/database/`）**：已完成所有資料表結構（`stories`、`story_scenes`、`images`、`story_scene_images`、`sources`、`favorites`、`search_history`、`downloads`）與 JSON 自動匯入機制。
- **已鎖定第 9 節產品決策**：
  - 搜尋結果策略：**品質優先**（依故事與情節關聯度排序）。
  - 檔案格式：**允許下載 SVG**（預覽時轉 PNG 顯示，確保安全）。
  - 維護機制：**保留隱藏管理者模式**（供維護故事、情節、搜尋詞與圖庫狀態）。

## 環境與快速驗證

建議開發與打包環境為 **Python 3.11+**（程式同時相容 Python 3.9+）。

```bash
# 安裝套件（建議使用虛擬環境）
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 執行單元測試（可使用 pytest 或內建 unittest）
python3 -m unittest discover -s tests -v

# 透過 CLI 快速試用 Sprint 1 故事搜尋引擎
python3 main.py --query "耶穌變出食物"
```

## 專案結構

```text
Bible_for_children_maker/
├── main.py                  # 程式進入點（目前提供 Sprint 1 CLI 測試模式，Sprint 4 接上 PySide6 GUI）
├── docs/MVP_SPEC.md         # 定案 MVP 產品規格書
├── app/
│   ├── config.py            # 路徑與產品策略設定（品質優先、SVG、管理者模式）
│   ├── ui/                  # PySide6 繁體中文桌面介面（Sprint 4）
│   ├── core/                # 故事引擎、搜尋引擎、圖片標準化、嚴格授權引擎
│   ├── connectors/          # Openverse、Wikimedia Commons、Openclipart 串接介面
│   ├── services/            # 下載（含 ZIP + LICENSES.txt）、收藏、縮圖快取服務
│   └── database/            # SQLite Schema、資料模型、Repository 層
├── data/
│   ├── stories.json         # 50 個精選聖經故事
│   └── scenes.json          # 203 個依敘事排序的故事情節
├── assets/
│   ├── icons/
│   └── styles/
└── tests/                   # 單元測試（覆蓋 AC-001 ~ AC-003 與授權政策）
```

## 後續里程碑

- **Sprint 2**：完成 Openverse、Wikimedia Commons、Openclipart API 串接與平行搜尋。
- **Sprint 3**：完成三層 CC0 / PDM 授權驗證引擎與 30 張人工抽查機制。
- **Sprint 4**：完成 PySide6 繁體中文桌面介面、預覽、收藏、單張與批次 ZIP 下載。
- **Sprint 5**：Windows EXE（PyInstaller）打包與兒童主日學老師實際操作測試。
