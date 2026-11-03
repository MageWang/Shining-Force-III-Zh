# 狀態

第一部最新版本：**B30-R3**，本階段交接完成；目前開始第三部。這不代表第一部已完整通關驗證或三部曲全部中文化。

## 已記錄的範圍

- `data/scenario1.json` 將來源定為 English v24，記錄來源 SHA-256：`e41ce410d792064cda2421d16a96a613a885f814a169cc5515eb0aff4cbed147`。
- Manifest 記錄目標輸出 SHA-256：`0787d0776b1e30ad08a1fba5270ce1532b0f39ca3671f12dca3939dd2c52362b`，補丁檔雜湊：`0fac6570a1e74fbd2f15c6fbf4de4ac8c3e88436fe471f5b735e69e79e197e91`。
- Manifest 標示 `source_inputs_embedded: false`、`fully_localized: false`。

## 已知限制與待驗證事項

- 六章及標題副標已整合至 R3，中文標題與開場通過最終 CUE 模擬器檢查；六次章節轉場仍待測。End 與程式硬編碼字依使用者指示[只列清單等待確認](PENDING-USER-REVIEW.md)。壓縮資源及其他文字仍待盤點。
- 完整遊玩流程、一般存檔行為及三部曲繼承尚未驗證。
- 仍有 173 個保留來源代碼、2 個 FSS 標籤及 6 個 PC 預留名稱。
- 玩家可編輯名稱仍使用 ASCII 儲存。
- 第一部階段收尾不代表三部曲已完成。

## 公開版本整理驗證（2026-10-30）

- 公開工具重建 82 個文字庫，逐庫 SHA-256 與 R2 相符；最終 Track 1 及 BPS 也完全一致。
- 使用公開 BPS 套用英文 v24，輸出 Track 1 雜湊相符；音軌原樣複製並驗證來源雜湊。
- 7 項合成測試通過，涵蓋 BPS 往返、損毀／錯誤來源拒絕、邊界檢查與公開內容規則。
- Git 內容檢查及乾淨匯出目錄的資料／上下文驗證通過；CI 已配置，遠端尚未執行。

目錄與各項任務紀錄見[儲存庫說明](REPOSITORY.md)。以上是工具及靜態驗證，未新增全遊戲或三部曲繼承驗證結果。

## 後續工作（2026-11-03）

第一部交接見 [SCENARIO1-HANDOFF.md](SCENARIO1-HANDOFF.md)，後續改從第三部開始。第三部已盤點 75 庫並準備 187 筆去重 UI 譯文，尚無中文可玩版；目前任務見 [SCENARIO3-PROGRESS.md](SCENARIO3-PROGRESS.md)。本機 repo 暫不上傳 GitHub。
