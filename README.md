# Shining Force III 正體中文補丁

這是 **Shining Force III** 的正體中文補丁專案。公開內容以補丁、中文翻譯資料、建置工具與文件為限；不提供遊戲映像、BIOS、模擬器或英文原始文字。

## 狀態

進度整理日期：**2026-12-02**。本次合併本機第二部成果與遠端第一部 R3／第三部進度，遊戲版本維持既有標記。

第二部 **S2-P216** 已整合 6,881 個中文鍵與已知圖片，已盤點文字待寫／待整合皆為 0；85 庫符合 64 KiB，最緊餘 284 bytes。11 筆長說明已修訂並完成原介面代表邊界測試；9 筆動態長訊息、兩筆交換呼叫、其餘貼圖及完整流程／存讀檔仍待驗證。最新本機 CUE：`build/scenario2/S2-P216-final-v3/SF3-Scenario2-ZH-S2-P216.cue`。見[第二部工作清單](docs/SCENARIO2_WORKLIST.md)與[目前狀態](docs/STATUS.md)。

第一部最新可玩版為 **B30-R3**，R2 保留回溯；第二部已整合至 **S2-P216**，第三部維持遠端既有整合成果。第一部尚有全流程與存檔繼承待驗證，詳見[階段交接](docs/SCENARIO1-HANDOFF.md)。

第三部目前啟用 **7,560筆（93.95%）**，另有 **62筆待稿**。已整合140筆非姓名共用稿、事典四欄及16個章名／終章／標題圖像欄位；11月27日以無損字模封裝解除容量瓶頸，再補齊51,871個既有共用位置。71庫合計139,638個翻譯位置，最大62,768 bytes，未提高64KiB上限。最新證據及本機測試方式見[容量整合紀錄](docs/SCENARIO3-INTEGRATION-PACKED.md)。

仍有51個預設姓名及11個其它標籤未整合；已知的共用位置延期清單已清空。全部UI、章節、分支與一般存檔／三部曲繼承尚未驗證。SU／es／kk保留待查；End與程式內嵌字[待確認](docs/PENDING-USER-REVIEW.md)。工作限遊戲主體，開發日誌不再處理。93.95%是啟用資料比例，三部曲資料盤點見 `data/trilogy-progress.json`，這些數字均非全遊戲完成率。


## 第一部使用方式

最新補丁：[B30-R3 BPS](patches/scenario1/SF3-Scenario1-ZH-B30-R3.bps)。本機整合包位於 `research/output/scenario1-zh-battle30-r3-integrated/`，可執行其中的 `Play-SF3-ZH-B30-R3.cmd`；映像與啟動器不隨 Git 散布。

需要 Python 3.10 以上版本；工具僅使用 Python 標準函式庫。請自行取得合法可用的遊戲來源映像及音訊資料。來源映像必須是英文 v24，工具會依 SHA-256 檢查，不符合時不能套用。此專案不提供來源映像，也不表示第三方已授權其散布。

```sh
python tools/sf3_patch.py verify
python tools/sf3_patch.py apply --source PATH --audio PATH --out dist/scenario1
```

`build` 使用相同參數，可精確重建 R3。補丁直接套用英文 v24，不必先套 R2；舊版可加 `--release B30-R2` 套用或重建。第三部不能使用第一部補丁：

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
python tools/sf3_patch.py verify --release B30-R2
python tools/sf3_scenario2.py verify
python tools/check_public_tree.py
```

後者檢查 Git 暫存／追蹤檔案的實際內容；新增檔案後先 `git add` 再執行。GitHub Actions 使用合成資料測試工具與公開檔案，不使用或上傳遊戲映像。

原有 `SS/`、`research/`、`report/`、`milestone1/` 與本機建置輸出保留於工作目錄，但由 `.gitignore` 排除，不會出現在 clone 中。工具及原創文件的 MIT 授權範圍、字型與第三方內容聲明見 [NOTICE.md](NOTICE.md)。
