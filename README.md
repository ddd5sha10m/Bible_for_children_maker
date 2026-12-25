# Sunday School Toolkit｜兒童主日學聖經故事素材與雙軌數位備課工具

## 一、程式整體目的與設計理念

**Sunday School Toolkit**（原名 *Bible Story Finder*）是一套專為教會兒童主日學同工打造的單機桌面備課工具，旨在解決老師每週備課時必須分別查聖經資料、找合法插畫、設計遊戲、編排教案與製作簡報的繁瑣流程。

整體設計圍繞四大核心理念：

1. **為非專業背景、家庭主婦與長者同工友善設計**：全繁體中文直覺操作，下拉選單採「點擊才觸發（`NoWheelComboBox`）」防滾輪誤觸設計；國小組的自然與社會連結全面改寫為廚房、天氣、家庭相處等淺白生活口語，老師不必背誦學術名詞，看過就能自然帶孩子聊天。
2. **數位教材優先、大幅節省教會預算**：減少購買黏土、美勞材料包與大量影印學習單的支出，以投影繪本圖片、免費兒歌／YouTube 跳舞敬拜歌單、口語思辨與零道具互動遊戲為核心。
3. **雙軌分齡、兼顧幼兒自制力與國小素養**：
   - **幼稚園組（3–6 歲）**：核心精神為「全人發展、生活化、遊戲化（做中學、玩中學）」，採無硬性計時的彈性流程，內建專屬「休息與調整」階段與自制力培養提醒（排隊輪流、聽指令停頓、深呼吸收心）。
   - **國小組（7–12 歲）**：核心精神為「自發、互動、共好（核心素養）」，結合系統性故事脈絡、閱讀理解提問、生活化自然／社會小發現與靜心價值內化。
   - **幼小混齡（幼稚園＋國小）**：自動整合雙組重點，引導大帶小一起敬拜、聽故事與互助共好。
4. **嚴格開源授權把關**：整合合法開源圖庫與原站外連模式，下載時自動產出 `LICENSES.txt` 授權來源紀錄，讓教會安心使用、不誤觸版權風險。

---

## 二、核心功能與內建資源說明

專案目前內建 **50 篇精選聖經故事、203 個分鏡情節、137 個互動升級版幼兒活動（涵蓋 9 大活動類型，全數具備 8 項兒童參與指標中至少 3 項）與 50 篇（共 100 份）雙軌數位教案**，並通過 38 項自動化單元測試驗證。

### 1. 聖經故事與主題庫（導覽列：`1. 找故事與插畫`）
- **50 篇核心故事**：涵蓋舊約 25 篇、新約 25 篇，每篇均包含聖經出處、簡化核心信息、記憶句、分齡引導、神學教學注意事項與細分情節（共 203 個場景）。
- **直覺中文搜尋與多故事主題瀏覽**：支援故事名、俗稱別名（如「耶穌變出食物」）或教學主題（如「勇敢」「分享」「饒恕」）搜尋；點選主題可一次列出對應的多篇故事，方便課程統籌規劃系列主題。

### 2. 兒童繪本插畫搜尋、收藏與下載
- **五大合法／外連預覽素材來源**：整合 **FreeBibleimages**（完整對應 50/50 篇兒童繪本故事組）、**耶穌基督後期聖徒教會《經文故事》繪本（粵語版，外連預覽模式）**、**Sweet Publishing**（CC BY-SA 3.0）、**Openverse**（限定插畫類別）與 **Wikimedia Commons**（`Openclipart` 維持停用）。
- **彈性取得與合規紀錄**：
  - 支援直接下載的圖片可單張下載或批次打包成 ZIP，並自動附帶 `LICENSES.txt` 與 `README.txt` 授權紀錄。
  - 需遵守原網站版權條款或至原網站瀏覽的繪本組（FreeBibleimages、經文故事繪本）一律以「外連預覽卡片」呈現，不提供直接批次下載，改由老師一鍵開啟原網址瀏覽使用。
- **一鍵加入教案與本機收藏（`我的收藏`）**：可直接點「＋加入教案」放進教學簡報，或存入本機 SQLite 收藏庫供日後重複使用。

### 3. 雙軌數位教案產生器與活動管理（導覽列：`2. 教案產生器與匯出`、`3. 活動管理與編輯`）
- **年齡比例自動對應課程**：於步驟 1 點選「年齡比例」即可即時切換整份教案內容與 PDF 版面：
  - `幼稚園組（3–6歲混齡）`／`幼稚園組（3–4歲較多）`／`幼稚園組（5–6歲較多）` → 幼稚園感官遊戲與自制力彈性教案。
  - `國小組（7–12歲）` → 國小核心素養、閱讀理解與生活化自然／社會小發現教案。
  - `幼小混齡（幼稚園＋國小）` → 大小共好雙軌教案。
- **防誤觸操作與內建敬拜歌單**：所有下拉選單均停用滑鼠滾輪誤觸（必須點擊才展開），並內建「🎵 開啟兒童跳舞敬拜歌單（YouTube）」一鍵開啟鈕。
- **137 個短時程互動活動庫與即時並排預覽**：涵蓋 9 大活動類型（含 85 個感統探索活動與 52 個主日學敬拜／肢體／故事互動／繪本／角色扮演／手作／親子／討論活動，均為 8–15 分鐘）；所有活動皆依 **8 項幼兒參與指標**（即時回饋、可預測中帶有驚喜、身體參與、有選擇權、有故事與角色、成功率適中、社交互動、正向情緒與安全感）升級設計。系統依備課時間、教師人數與動靜偏好推薦暖身、主要與備用活動，切換選單時即時並排顯示完整玩法、材料與安全提醒。
- **草稿／已發布審核與活動管理（`3. 活動管理與編輯`）**：支援依分類、關鍵字與狀態（全部／已發布／草稿／已封存）篩選，新增、修改、刪除活動並即時同步寫回核心 JSON，亦可單筆「核准發布」季度草稿。
- **歷史教案累積**：支援將教案「儲存教案草稿」至本機 SQLite 資料庫，並可隨時「開啟舊教案」或「複製」改編。

### 4. 一鍵雙 PDF 匯出（PySide6 原生 HTML 轉 PDF）
底部固定操作列提供兩項繁體中文原生 PDF 匯出（免安裝 Word／PowerPoint）：
- **匯出教師版教案 PDF**：依所選組別自動排版（幼稚園組含簡明故事、彈性四階段與自制力提醒；國小組含故事脈絡、閱讀提問、生活化自然×社會小發現與探究活動；均附敬拜歌單網址）。
- **匯出教學簡報 PDF（橫式投影片）**：自動整合已加入教案的故事插畫、核心金句頁與活動／生活小發現投影片，直接接投影機即可上課。

### 5. 隨附離線數位手冊與教會列印護貝工具書（`docs/`）
- **`docs/TEACHER_INTRO_GUIDE.md`**：給教會老師與同工的淺白精簡介紹與共創回饋指南（無工程術語，適合直接分享討論）。
- **`docs/DUAL_TRACK_LESSONS_50.html`（及 `.md`）**：離線互動版 50 篇雙軌數位教案全集，免開主程式即可用瀏覽器／平板檢索、切換組別並一鍵開啟跳舞敬拜歌單。
- **`docs/CHURCH_LAMINATION_GUIDE.html`（及 `.md`）**：教會列印護貝版實體工具書，收錄全套 50 故事 × 主題 × 52 活動關聯圖與活動步驟詳述。

### 6. 隱藏管理者模式（快捷鍵 `Ctrl+Shift+A`）
供主日學課程統籌者檢視與維護資料庫內的故事與素材狀態，一般教學介面保持簡潔不干擾。

---

## 三、完整使用步驟

### 步驟 A：Windows 電腦啟動方式
1. 將整個 `Bible_for_children_maker` 資料夾完整複製到 Windows 電腦（建議路徑與資料夾名稱不含空格或 `(1)` 等括號，並確認 `app/` 底下包含 `connectors`、`core`、`database`、`services`、`ui` 五個子資料夾；複製前可略過 `.venv/` 與 `data/cache/`）。
2. 首次使用時，對 **`start_all.bat`** 按右鍵 → 選擇 **「以系統管理員身分執行」**，系統會自動檢查／安裝 Python 3.11、建立 `.venv`、安裝必要套件並啟動桌面介面。
3. 後續直接雙擊 `start_all.bat` 即可快速開啟；若需打包獨立執行檔，可另行執行 `build_windows_exe.bat`。

### 步驟 B：老師每週備課 5 步驟
1. **找故事**：在「1. 找故事與插畫」輸入本週聖經故事或點選主題分類，查看故事重點與分鏡情節。
2. **挑插畫**：搜尋開源兒童繪本素材；可直接下載的圖片點「＋加入教案」（或單張／批次 ZIP 下載），原站繪本組則點網址前往原站複製或下載。
3. **選年齡比例產生教案**：切到「2. 教案產生器與匯出」，選擇故事並點選「年齡比例」（幼稚園組、國小組或幼小混齡），系統立即帶入對應課程內容。
4. **即時預覽與微調**：檢視對應組別數位課程重點與並排活動預覽，並依本班狀況微調流程文字。
5. **儲存與匯出上課**：點底部「儲存教案草稿」，再點「匯出教師版教案 PDF」或「匯出教學簡報 PDF」即可上課；暖身時點「🎵 開啟兒童跳舞敬拜歌單」播放音樂帶動唱。

---

## 四、macOS 開發與維護指令

```bash
# 執行全部 38 項單元測試
python3 -m unittest discover -s tests -v

# 季度資料擴充 CLI（建立 → 驗證 → 草稿匯入 → 備份並核准發布）
python3 scripts/quarter_pack_tool.py init 2027_Q2 --title "2027 Q2 使徒行傳" --dates "2027-04-04 ~ 2027-06-27"
python3 scripts/quarter_pack_tool.py validate 2027_Q2
python3 scripts/quarter_pack_tool.py import 2027_Q2
python3 scripts/quarter_pack_tool.py approve 2027_Q2

# 重新產出 50 篇雙軌數位教案（HTML + Markdown）
python3 scripts/generate_dual_track_lessons.py

# 重新產出教會列印護貝手冊
python3 scripts/generate_church_guide.py

# CLI 快速測試故事、主題與連網授權驗證
python3 main.py --query "耶穌變出食物"
python3 main.py --theme "勇敢"
python3 main.py --query "五餅二魚" --search-images --verify-licenses
```

---

## 五、專案目錄結構

```text
Bible_for_children_maker/
├── start_all.bat                     # Windows 一鍵環境建置與啟動檔
├── build_windows_exe.bat             # Windows 選用 PyInstaller EXE 打包腳本
├── BibleStoryFinder.spec             # PyInstaller 打包設定檔
├── main.py                           # 主程式入口（無參數啟動 PySide6 GUI；支援 CLI）
├── requirements.txt                  # Python 相依套件清單
├── README.md                         # 完整專案功能與架構說明（本檔）
├── app/
│   ├── config.py                     # 路徑與授權策略設定（相容 PyInstaller）
│   ├── ui/                           # 桌面介面（主視窗、首頁、搜尋、結果、預覽、教案頁、活動管理、收藏、管理者）
│   ├── core/                         # 故事引擎、搜尋引擎、授權引擎、活動推薦、雙軌教案組裝、PDF 匯出
│   ├── connectors/                   # FreeBibleimages、經文故事繪本、Sweet Publishing、Openverse、Wikimedia
│   ├── services/                     # 單張／ZIP 下載（含 LICENSES.txt）、收藏、本機快取
│   └── database/                     # 原生 sqlite3 資料庫遷移、草稿／發布狀態模型與存取層
├── data/
│   ├── core/                         # 【常駐核心資料】穩定不動的基礎教案庫（預設 approved）
│   │   ├── stories.json              # 50 篇核心聖經故事（舊約 25＋新約 25）
│   │   ├── scenes.json               # 203 個分鏡情節（含金句、教學重點、生活應用）
│   │   ├── activities.json           # 137 個互動升級版幼兒活動（9 大類型，全含 8 項參與指標）
│   │   ├── dual_track_lessons.json   # 50 篇幼稚園×國小雙軌數位教案
│   │   └── preschool_sensory_lesson_database_100_zh-TW.json  # 幼兒感統教案主資料庫（v1.3.0）
│   ├── quarters/                     # 【季度教材包】每季獨立資料夾，預設以 draft 匯入
│   │   ├── _template/                # 標準空白範本（供 quarter_pack_tool.py init 複製）
│   │   └── 2027_Q1/                  # 2027 第一季教材包範例（manifest.json + curriculum.json）
│   ├── staging/                      # 【外部抓取暫存區】爬蟲／人工審查暫存，不自動載入
│   ├── backups/                      # 核准發布前自動產生的 SQLite 備份（已加入 .gitignore）
│   └── bible_story_finder.db         # 本機 SQLite 資料庫
├── docs/                             # 離線互動教案手冊、列印護貝工具書與規格文件
├── scripts/
│   ├── quarter_pack_tool.py          # 每季資料擴充 CLI（init / validate / import / approve）
│   ├── generate_dual_track_lessons.py
│   └── generate_church_guide.py
├── assets/                           # 介面樣式（main.qss）與圖示資源
└── tests/                            # 7 支測試套件，共 38 項單元測試
```

---

## 六、每季資料擴充與維護指南（給後續維護者）

為了讓教會每季依總會新教材安全更新內容、且**在確認發布前完全不影響既有正式教案**，本專案採用「**常駐核心（`data/core/`）＋季度教材包（`data/quarters/`）＋草稿審核狀態（`draft` / `approved` / `archived`）**」三層架構。

### 1. 資料分層原則（不要直接覆蓋核心檔）
- **`data/core/`（常駐核心）**：存放通用 50 篇聖經故事與 137 個經典活動，啟動時預設為 `approved`（已發布）。非全年度通用修正，請勿直接改動這裡。
- **`data/quarters/<YYYY_QN>/`（季度教材包）**：每一季建立一個獨立資料夾（如 `2027_Q2/`）。所有季度內容預設為 `draft`（草稿），匯入 SQLite 後**不會出現在一般老師的搜尋結果或教案推薦中**，直到統籌者核准發布。
- **`data/staging/`（暫存區）**：未來若從外部網站抓取新圖片、影片或文字草稿，先放此處人工確認版權與內容，整理完再放進對應季度包。

### 2. 每季新增教材的標準 5 步驟

#### 步驟 1：建立新季度資料夾（自動複製範本）
```bash
python3 scripts/quarter_pack_tool.py init 2027_Q2 \
  --title "2027 Q2 使徒行傳" \
  --dates "2027-04-04 ~ 2027-06-27"
```
此指令會從 `data/quarters/_template/` 複製出 `manifest.json`、`stories.json`、`scenes.json` 與 `activities.json`，並自動設定 `default_status: "draft"`。

#### 步驟 2：填入本季故事、分鏡或活動資料
依實際需要編輯對應檔案（若本季只需新增活動，其他檔案維持空陣列 `[]` 即可）：
- **ID 命名建議加上季度前綴**，避免與核心庫重複：
  - 故事：`q27q2_st_01` / 分鏡：`q27q2_sc_01` / 活動：`q27q2_act_01`
- **活動欄位規範**：
  - `activity_type` 必須為以下 9 種之一：`worship`、`movement`、`story_interaction`、`picture_book`、`role_play`、`craft`、`parent_child`、`discussion`、`sensory`。
  - `duration_minutes` 建議介於 `8`–`15` 分鐘，且必須填寫 `steps` 與 `safety_notes`。
  - `engagement_indicators` 建議從以下 8 項兒童參與指標中挑選至少 **3 項**並在步驟中具體呈現：`即時回饋`、`可預測中帶有驚喜`、`身體參與`、`有選擇權`、`有故事與角色`、`成功率適中`、`社交互動`、`正向情緒與安全感`。

#### 步驟 3：執行自動格式與關聯驗證
```bash
python3 scripts/quarter_pack_tool.py validate 2027_Q2
```
工具會自動檢查：JSON 語法、ID 是否與核心庫重複、`story_id` 參照是否有效、`activity_type` 是否合法、活動時長與安全提醒是否齊備，以及互動指標是否符合規範。

#### 步驟 4：以「草稿」狀態匯入 SQLite 並在桌面程式預覽
```bash
python3 scripts/quarter_pack_tool.py import 2027_Q2
# 若修改 JSON 後想重新覆寫同季草稿，可加 --replace
python3 scripts/quarter_pack_tool.py import 2027_Q2 --replace
```
匯入後開啟桌面程式 → 進入 **`3. 活動管理與編輯`** → 將上方狀態篩選切為 **`草稿`**，即可逐筆檢查玩法、調整內容，確認無誤前不會干擾現有老師備課。

#### 步驟 5：確認無誤後核准發布（自動先備份資料庫）
- **單筆發布**：在桌面程式 `3. 活動管理與編輯` 點選該活動 → 按 **`核准發布`**。
- **整季批次發布（推薦）**：
```bash
python3 scripts/quarter_pack_tool.py approve 2027_Q2
```
執行 `approve` 前，工具會自動將目前的 `data/bible_story_finder.db` 備份至 `data/backups/bible_story_finder_<時間戳>.db`，再將該季所有 `draft` 轉為 `approved` 正式上線。

### 3. 擴充新圖庫／影片來源（給開發者）
1. 在 `app/connectors/` 新增繼承 `BaseConnector` 的類別（可參考 `church_scripture_stories.py`）。
2. 若來源網站受版權保護、僅適合老師連回原站瀏覽，請務必設定 `is_downloadable=False` 與 `license_status="unverified"`，系統會自動以「外連預覽卡片」呈現、不開放批次下載。
3. 於 `app/database/db.py`（`DEFAULT_SOURCES`）、`app/ui/main_window.py`、`main.py` 註冊新來源，並在 `tests/` 補上離線 mock 單元測試後執行 `python3 -m unittest discover -s tests -v` 確認全數通過。

### 4. 建議的 Git 季度更新流程
```bash
git checkout main
git checkout -b data/2027-q2-update
# 完成 init / 編輯 / validate / 單元測試後提交
git add data/quarters/2027_Q2
git commit -m "data: 新增 2027 Q2 季度教材包（草稿）"
# 審核通過後再合併回 main
```
