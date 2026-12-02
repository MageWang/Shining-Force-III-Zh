# Shining Force III 繁體中文補丁

這是 **Shining Force III** 的繁體中文補丁專案。第一部以 B30-R2 為基準；第二部已整合盤點文字與已知圖片，持續驗證原介面及遊玩流程。公開內容以補丁、中文翻譯資料、建置工具與文件為限；不提供遊戲映像、BIOS、模擬器或英文原始文字。

## 狀態

進度整理日期：**2026-12-02**。遊戲測試版仍為 S2-P216（2026-11-17）；本次同步第一部測試工具、第二部翻譯／圖片工具與累積覆核紀錄，最新待辦見[狀態頁](docs/STATUS.md)。

第一部公開基準為 **B30-R2**，第二部目前為 **S2-P216 局部原型**。`P07`、`P08` 等是原型工作批次編號；第二部已盤點文字與容量整合完成，圖片及原流程驗證仍在進行。專案仍在驗證中，並非已完整驗證的三部曲翻譯。已知限制與工作狀態見[狀態頁](docs/STATUS.md)。

第一部的圖像中文化已另開[工作清單](docs/GRAPHICS_WORKLIST.md)與[試作工具](docs/GRAPHICS.md)：六章圖片、章末「完」、讀取提示、標題副標及開始按鈕提示已有本機試作，尚未併入 B30-R2。第一章正常開場、開始操作與閃爍，以及其餘圖片的替代位置顯示已測試；後續章節實際轉場待取得對應存檔後驗證。

[後續中文化進度](docs/LOCALIZATION_WORKLIST.md)記錄結尾圖片、753 檔非 X5 掃描與 210 筆保留項目覆核。結尾「完」已納入最新本機整合試作；片尾 credit 職務依使用者決定保留原文，先前草稿不套入遊戲。

2026-11-01 已建好第一部本機可玩測試包：`dist/scenario1-test-20261101/`。載入其中的 `SF3-Scenario1-ZH-Test-20261101.cue` 即可試玩，兩份 BIN 請保持同目錄。這份測試包整合上述圖片，已從封裝後的 CUE 開機至第一章開場；完整通關與普通存檔仍待試玩確認。重建與版本識別見[第一部測試版說明](docs/PLAYTEST_SCENARIO1.md)。

第二部普通測試版已更新為 **S2-P216，6,881 鍵**，整合章節、章末、讀取、標題、開始及結尾圖片。本輪修訂 11 筆長說明，原裝備欄／物品提示的代表邊界測試通過；50 項測試、85 庫容量、兩次重現建置及普通版開場／第一場戰鬥片段通過，最緊庫餘 284 bytes。最新 CUE：`build/scenario2/S2-P216-final-v3/SF3-Scenario2-ZH-S2-P216.cue`。已盤點文字待寫與待整合皆為 0；尚有 9 筆動態長訊息、原交換呼叫、其它貼圖格式、實際章節轉場及完整流程／一般存讀檔／繼承待驗證。詳見[工作清單](docs/SCENARIO2_WORKLIST.md)及[圖片與介面校對](docs/SCENARIO2_GRAPHICS_UI.md)。

## 使用方式

需要 Python 3.10 以上版本；工具僅使用 Python 標準函式庫。請自行取得合法可用的遊戲來源映像及音訊資料。來源映像必須是英文 v24，工具會依 SHA-256 檢查，不符合時不能套用。此專案不提供來源映像，也不表示第三方已授權其散布。

```sh
python tools/sf3_patch.py verify
python tools/sf3_patch.py apply --source PATH --audio PATH --out dist/scenario1
```

`build` 使用相同參數，可產生可重現的 R2 建置輸出：

```sh
python tools/sf3_patch.py build --source PATH --audio PATH --out dist/scenario1
```

若要建立本機翻譯編輯上下文（會含本機來源文字），請使用：

```sh
python tools/sf3_patch.py context --source PATH --out build/context.json
```

`--source` 指原始英文 v24 的 MODE1/2352 Track 1 BIN；`--audio` 指同一版的原始 Track 2 BIN。路徑含空格時請加雙引號。輸出資料夾必須尚未存在；省略音軌時只產生 Track 1，不建立雙軌 CUE。提供音軌後，完成的 CUE 可交給 Saturn 模擬器開啟。

本機上下文只可輸出至已排除的 `build/`；不得提交。工具不修改來源映像、模擬器設定或存檔。

## 專案內容

- `patches/`：補丁檔
- `data/scenario1.json`：版本、雜湊與限制資訊
- `translations/`：繁體中文翻譯資料
- `assets/fonts/`：字型資產與授權資訊
- `tools/`：建置與檢查工具

翻譯資料保留文字鍵、中文內容、位置及 `preserve` 控制欄位；英文原文由使用者在本機產生上下文，不隨翻譯資料散布。

詳見[貢獻指南](docs/CONTRIBUTING.md)、[發布紀錄](docs/RELEASES.md)、[儲存庫結構](docs/REPOSITORY.md)及[注意事項](NOTICE.md)。

## 本機檢查

```sh
python -m unittest discover -s tests -v
python tools/sf3_patch.py verify
python tools/sf3_scenario2.py verify
python tools/check_public_tree.py
```

後者檢查 Git 暫存／追蹤檔案的實際內容；新增檔案後先 `git add` 再執行。GitHub Actions 使用合成資料測試工具與公開檔案，不使用或上傳遊戲映像。

原有 `SS/`、`research/`、`report/`、`milestone1/` 與本機建置輸出保留於工作目錄，但由 `.gitignore` 排除，不會出現在 clone 中。工具及原創文件的 MIT 授權範圍、字型與第三方內容聲明見 [NOTICE.md](NOTICE.md)。
