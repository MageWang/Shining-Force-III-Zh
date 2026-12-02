# Scenario 1 階段交接

**狀態：階段收尾，轉入 Scenario 3。** 這代表目前的 Scenario 1 工作階段交接完成，不代表遊戲已完整翻譯或完成全程驗證。

## 最新可遊玩版本

本機整合版 **SF3 Scenario 1 繁體中文 B30-R3** 位於 `research/output/scenario1-zh-battle30-r3-integrated/`。R3 整合 R2 的 82 個 X5 文字銀行與 30 場攻略戰鬥，並加入六章標題橫幅及標題畫面的「第一部／阿斯皮亞巨神」。沒有新增劇情翻譯。舊 R2 輸出保留不變。

英文 v24 來源 SHA-256：`e41ce410d792064cda2421d16a96a613a885f814a169cc5515eb0aff4cbed147`。R3 成品 SHA-256 為 `0787d0776b1e30ad08a1fba5270ce1532b0f39ca3671f12dca3939dd2c52362b`，BPS 為直接套用英文 v24 的單一整合補丁（6,407,760 bytes），無需先套 R2。詳細以 `data/scenario1.json` 與該輸出目錄的 `release-verification.json` 為準。

## 啟動與存檔

使用 `Play-SF3-ZH-B30-R3.cmd` 啟動。首次啟動時，啟動器會匯入 R2 的 per-game Libretro 存檔；若 R3 已有任何同名前綴存檔，就不會覆寫或補齊。啟動器不匯入即時存檔（savestate）。開始前請正常存檔並關閉 RetroArch，讓最新遊戲存檔寫入磁碟。直接開啟 cue 檔會使用模擬器本身的設定，不會複製或匯入 R2 存檔。

## 已知驗證範圍與待確認項目

- 標題畫面已驗證冷開機 6,000 幀；六章資源預覽已逐章確認，但未驗證六章完整切換流程。
- 尚未驗證完整通關、一般存檔續玩或三部曲存檔繼承。
- R3 維持 R2 的文字內容；後續校閱時發現兩句記憶體不足提示有重複用詞，另列第一部維護事項，本輪不回寫第一部。
- 結尾 `ENDLOGO` 與 `STTL` 開頭 55,296 bytes（End 圖樣）仍待使用者確認；程式內嵌標籤亦待確認。新版本請求不構成這些項目的核准。
- 其餘來源、版本、輸出及限制的權威紀錄見 `data/scenario1.json`、`release-verification.json` 與 `INTEGRATION.md`。

## 後續

Scenario 1 目前封存於此階段交接；最新本機可玩版本為 R3。後續工作轉入 Scenario 3。本頁保留原階段交接紀錄；後續公開儲存庫同步以[狀態頁](STATUS.md)為準，遊戲映像與啟動器仍維持本機資料。
