# Bible Story Finder｜正式 MVP 產品規格書（已定案）

## 專案基本資訊與鎖定決策

| 項目 | 定案規格 |
| --- | --- |
| 產品名稱 | Bible Story Finder（聖經故事素材搜尋器） |
| 產品類型 | Windows 桌面應用程式（Python 3.11+ / PySide6 / PyInstaller） |
| 目標使用者 | 兒童主日學老師 |
| 介面語言 | 極簡繁體中文 |
| 初始故事庫 | 50 個精選故事（舊約 25 個＋新約 25 個） |
| 搜尋方式 | 中文故事名稱、常見別名／俗稱、自動對應英文搜尋詞與情節分類 |
| 素材來源 | Openclipart、Wikimedia Commons、Openverse（Online 平行搜尋） |
| 授權策略 | 嚴格 CC0 / Public Domain Mark (PDM)，三層驗證 |
| 插畫風格 | 全部顯示，提供風格篩選（規則＋人工標記，第一版不使用 AI） |
| 下載方式 | 單張下載＋批次 ZIP（附 `LICENSES.txt` 與 `README.txt`） |
| 本機資料 | SQLite（收藏、搜尋紀錄、下載紀錄、故事與情節索引） |

## 第 9 節已定案產品細節

- **A. 圖片搜尋結果品質策略**：採用**品質優先**，優先呈現真正符合故事與情節的素材。
- **B. SVG 下載支援**：**允許下載 SVG**，UI 預覽時轉成 PNG 以確保安全。
- **C. 管理者模式**：**保留隱藏管理者模式**，供維護聖經故事、情節、英文搜尋詞、圖庫狀態與檢視授權驗證失敗項目。

## 開發里程碑

1. **Sprint 1（進行中）**：故事資料庫（50 個故事、敘事情節、中文別名與英文關鍵字、SQLite Schema 與核心搜尋引擎）
2. **Sprint 2**：圖庫 API 串接（Openverse、Wikimedia Commons、Openclipart）
3. **Sprint 3**：三層 CC0 / PDM 授權驗證引擎與 30 張人工抽查驗收
4. **Sprint 4**：PySide6 繁體中文 Windows GUI（搜尋、預覽、收藏、單張與批次 ZIP 下載）
5. **Sprint 5**：測試、Windows EXE 打包與兒童主日學老師使用測試
