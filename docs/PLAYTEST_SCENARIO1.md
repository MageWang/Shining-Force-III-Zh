# 第一部本機測試版（2026-11-01）

本頁保留早期 R2 圖片試作／測試包紀錄；目前第一部預設為 [B30-R3](SCENARIO1-HANDOFF.md)，其圖像與待確認範圍依發布清單另行管理。

可玩包位於 `dist/scenario1-test-20261101/`。請在既有 Saturn 模擬器載入 `SF3-Scenario1-ZH-Test-20261101.cue`，兩份 BIN 必須保持同目錄。包內附 `PLAYTEST.txt`、`test-manifest.json` 與 `checksums.sha256`，不附模擬器或 BIOS。

內容為 B30-R2 文字，加上六章圖片、章末「完」、讀取提示、標題副標、開始提示及結尾「完」。credit 職務與署名、210 筆保留項目及 FSS 標籤依使用者決定維持原文。固定公開 R2 補丁不變；本測試包是另行整合的版本。

## 已驗證與待試玩

- 已驗證：來源／音軌雜湊、BPS 套用往返、六個圖片資源的修改範圍、封裝複製與檔案校驗。
- 已實際執行封裝後 CUE：隔離存檔與韌體目錄，9,900 幀，無 callback 錯誤；中文對話、第一章圖片及開場場景正常。
- 圖片已有六章與十二個章末標籤的替代位置顯示測試；真正的第二至六章轉場、章末及結尾仍未驗證。
- 完整通關、一般存讀檔與跨部繼承尚未完成驗證。試玩時請記錄問題場景、選項與重現方式。

本輪證據位於 `build/scenario1/packaged-smoke-20261101/`：`frame-007200.png` 中文對話、`frame-008400.png` 第一章圖片、`frame-009899.png` 開場場景；這些檔案只留本機。

## 重建

輸出目錄必須尚未存在，來源為第一部指定英文 v24 Track 1／2。

```sh
python tools/sf3_graphics.py build --source "PATH/Track 1.bin" --audio "PATH/Track 2.bin" --out build/scenario1/new-playtest --screens chapters,loading,title,ending
python tools/package_sf1_test.py --source "PATH/Track 1.bin" --from-build build/scenario1/new-playtest --out dist/scenario1-new-test --prefix SF3-Scenario1-ZH-Test
```

封裝工具拒絕替代位置預覽版、缺音軌／驗證資料及雜湊不符的輸入。包內 CUE 的檔名可以不同；以下雜湊識別遊戲內容：

| 項目 | SHA-256 |
|---|---|
| 測試版 Track 1 | `3b42ad8b20c1e3fac1593440399f6e9f01ee692aafdf7c370830b7a3b9dcb282` |
| 測試版 BPS | `ef9da6984fe6b97fe77dcc7027aa35504d53b78462920ec3660f5f81717c9e44` |
| Track 2（原樣複製） | `6bed8e1f830b32833676b75bc3cec9c831b44e8f0789a37eb4c1a0efb9d25e1e` |

BIN／CUE、截圖及狀態檔不提交 Git；公開發布仍只提供補丁、工具與說明。
