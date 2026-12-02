# 第一部圖像研究與試作工具

本頁保留早期 R2 圖片試作／測試包紀錄；目前第一部預設為 [B30-R3](SCENARIO1-HANDOFF.md)，其圖像與待確認範圍依發布清單另行管理。

工作清單及驗證狀態見 [GRAPHICS_WORKLIST.md](GRAPHICS_WORKLIST.md)。這是獨立於固定 B30-R2 的實驗流程，尚未作為正式版本發布。

## 本機抽出及預覽

僅需 Python 3.10 以上與標準函式庫。輸出必須位於本專案已排除的 `build/`，且目錄尚未存在。

```sh
python tools/sf3_graphics.py extract --source "PATH/Track 1.bin" --out build/graphics/extracted
```

工具驗證指定英文 v24 來源、R2 補丁與字型，再驗證六個圖像／程式資源的長度及雜湊。抽出檔、原圖與所有試作 PNG 只供本機使用。PNG 為 RGB 預覽，不能用來推定實際硬體的透明色；16 位元原始值（包含 bit 15）在讀寫往返中完整保留。

## 圖像配置

四份可替換 `.SPR` 資源是未壓縮、big-endian RGB555，紅色在最低五位元，綠色在中間五位元，藍色在其後五位元。開始提示圖像則以 word LZSS 壓縮，內嵌於兩份場景程式。此結論只適用於目前已驗證資源，不能推廣到任意 `.SPR` 或 `.BIN`。

| 資源 | 檔案內配置 |
|---|---|
| `NOWLOAD.SPR` | 192×32，每像素 2 bytes；試作修改上半部 16 列，保留網址 |
| `LOGO.SPR` | 320×224，每像素 2 bytes；試作保留原作字標、背景與版權，在部別／副標區加中文字樣 |
| `STTL1.SPR` | 十二份 48×48 章末標籤，接六張章節圖及一張空白卷軸；每張卷軸 288×96，共 442,368 bytes |
| `X1LOGO.BIN` | `0x2074` 起 1,968 bytes，解出 192×32 的開始提示圖 |
| `X1OPMOV.BIN` | `0x145C` 起 1,968 bytes，內容與前項相同；兩處一起替換 |
| `ENDLOGO.SPR` | 320×224；只修改右下 88×66 的結尾標籤面板，原作字標與其它像素不變 |

章節圖 i（從 1 起算）位於 `55296 + (i - 1) * 55296`，空白卷軸位於 `387072`。新章節圖取用來源檔中的空白卷軸，中文文字與排版只存於 `data/scenario1-graphics-experimental.json`；工具不內嵌遊戲背景。章名沿用專案字典的地名，仍須人工覆核。中文由既有已附授權的 BDF 字型產生。

開始提示只修改解壓圖像中間第 8 至 23 列；其它列不變。重壓內容必須放得進原 1,968-byte 預留區，剩餘以零補齊；原程式與指標資料不搬移。工具驗證原圖雜湊與重壓往返，拒絕資料超限、截斷、引用越界或輸出超限。格式研究參考 [SF3Tools 的壓縮格式實作](https://github.com/Synival/sf3tools/blob/main/CommonLib/Utils/Compression.cs)；專案使用獨立的配對索引壓縮搜尋實作。

## 產生測試補丁

```sh
python tools/sf3_graphics.py build --source "PATH/Track 1.bin" --audio "PATH/Track 2.bin" --out build/graphics/first-card --screens chapter1
python tools/sf3_graphics.py build --source "PATH/Track 1.bin" --audio "PATH/Track 2.bin" --out build/graphics/all-cards --screens chapters,loading,title
python tools/sf3_graphics.py build --source "PATH/Track 1.bin" --audio "PATH/Track 2.bin" --out build/localization/all-screens --screens chapters,loading,title,ending
```

`--screens` 可選 `chapter1`、`chapters`、`loading`、`title`、`ending`，以逗號分隔；`chapter1` 與 `chapters` 不可同時選擇。`chapters` 同時修改十二份章末「完」標籤；`title` 同時修改副標及兩份開始提示。省略音軌只產生 Track 1 與 BPS，不產生雙軌 CUE。

工具先產生雜湊相符的 R2，再以相同長度寫回指定資源，保留光碟目錄及原始 LBA；涉及區塊會重算 EDC/ECC。逐區塊檢查 R2 以外的改動只限選定圖像區塊，並實際套用新 BPS，確認結果與測試映像一致。來源 Track 1 在前後驗證相同雜湊；提供音軌時也驗證原音軌及副本。

`verification.json` 記錄改動資源、區塊、新 BPS／映像雜湊及未完成驗證的狀態。試作不會改寫 `data/scenario1.json` 或公開 R2 補丁。

## 替代位置測試

```sh
python tools/sf3_graphics.py build --source "PATH/Track 1.bin" --audio "PATH/Track 2.bin" --out build/graphics/second-card-preview --screens chapters --chapter-preview 2
```

`--chapter-preview` 接受 2 至 6，只供把某章圖片放入第一章位置，測試字形、尺寸與顯示效果。它會改變第一章圖片的內容；報告及 BPS metadata 明記此設定，不能拿來當正常遊玩的版本，也不能當作該章實際轉場已驗證。

`--end-preview` 搭配 `--screens chapters`，可將十二份章末標籤以原始 48×48 尺寸排成 6×2 圖，放入第一章的 288×96 位置。用來確認字形、遮罩及淡入淡出，不代表實際章末流程已驗證；不能與 `--chapter-preview` 同用。

`--ending-preview` 搭配 `--screens title,ending`，可將 320×224 結尾圖放入標題圖位置，保留開始操作作原尺寸顯示測試；報告與 BPS metadata 明記替代位置，不能當成實際結尾已驗證，也不能作正常版本。不能與章節預覽選項同用。

## 無視窗 Saturn 檢查

`libretro_probe.py` 可使用本機既有、可信任的 libretro 核心及韌體，透過標準 libretro API 執行遊戲，輸出 framebuffer 預覽與獨立狀態檔。它不需要更改模擬器設定，輸出與存檔目錄均位於 `build/`。

```sh
python tools/libretro_probe.py --core "PATH/mednafen_saturn_libretro.dll" --system "PATH/firmware" --game build/graphics/all-cards/SF3-Scenario1-ZH-Graphics-Test.cue --out build/graphics/boot-check --frames 600 --every 60
```

`--inputs` 可指定本機 JSON 陣列，每筆為 `{"start": 10, "end": 16, "buttons": ["start"]}`；幀數從零起算，end 不包含在按下區間。按鈕名稱為 RetroPad 的 `b/y/select/start/up/down/left/right/a/x/l/r`；以核心回報的 `descriptors` 對照 Saturn 按鈕，不能假定 RetroPad A 就是 Saturn A。`--load-state` 僅載入指定狀態，不改寫該檔；本次結束狀態另存於輸出目錄。

`probe.json` 記錄輸入時序、核心選項、畫面尺寸及 callback 錯誤。畫面必須另行實際檢視，工具不會因遊戲有輸出就自動宣告畫面正確。此工具未用於驗證完整遊玩、普通存檔或三部曲繼承。

`--reset-at N` 在指定幀重設隔離核心，方便檢查重新啟動。`--trace-io` 將遊戲路徑映射成 `trace://` URI，使用 libretro VFS v3 的唯讀回呼記錄光碟開啟與讀取偏移，寫入 `io-trace.json`。一般本機路徑可能被核心的直接 I/O 略過，因此追蹤模式使用 URI；來源檔不搬移、不改寫。追蹤介面拒絕寫入、刪除、改名及截斷操作；回呼介面與格式依 [libretro 官方標頭](https://github.com/libretro/libretro-common/blob/master/include/libretro.h)。

## 尚未解決

- 第二至六章的實際章節轉場、章末流程，以及其它章節讀取場合尚待驗證；使用者目前沒有對應存檔，已指定先完成工具與圖片測試。
- 六章圖片及十二份章末標籤的替代位置顯示測試完成。開始提示、閃爍、開始操作、讀取提示及第一章正常開場均已有畫面證據。
- 中文副標為工具驗證用排版；字體尺寸、外框及配色仍可調整。
- 以上限制未排除前，不將試作標記為已完成的圖像中文化版本。
