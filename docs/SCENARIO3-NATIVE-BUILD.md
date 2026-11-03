# 第三部原生字型測試建置

目前是內部驗證工具，尚未製作第三部正式 BPS 或發佈包。它只接受 `data/scenario3.json` 固定的英文 v24 來源，輸出必須位於 ignored `build/` 下且目錄尚未存在。

## 重現方式

編譯目前 DREAM、旗艦劇情與首戰共用文字的三庫原型：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --out build/scenario3-next --translation ui --translation opening --translation dream_extra --translation flagship --translation battle_common --bank X5DREAM.BIN --bank X5HNSNOP.BIN --bank X5BTL399.BIN
```

加上 `--image --audio "PATH-TO-TRACK2"` 可建立本機雙軌測試映像；不會修改來源、模擬器設定或既有存檔。只檢查全部 75 庫的編碼與容量：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --out build/scenario3-capacity-next --translation ui --translation opening --translation dream_extra --translation flagship --translation battle_common --all-banks --report-only
```

省略 `--translation` 時只使用 `ui`。UI 依完整來源 key 套用於第 00 頁；開場譯文則綁定指定庫與位置，不以相同文字自動擴散至其他場景。玩家名稱所在的第 01 頁受保護。

`battle_common` 的 125 筆新譯文各記錄一個代表位置；[明確位置綁定](../data/scenario3-bindings.json)補上 3 個重複訊息位置及 2 個沿用 UI key 的位置，合計 130 個核對位置、127 個不同 key，故須同時選取 `ui`。未選 `battle_common` 時綁定不生效，舊建置規則保持相同；每個位置都重新核對來源雜湊與控制碼，名稱頁拒絕綁定。

## 第三部字形格式

第三部 X003 的原生繪字路徑把字碼分成兩段：32～255 使用每字 26 bytes（寬度加 12 行點陣）；256 以上使用每字 24 bytes（只有 12 行點陣），基礎寬度固定 14 pixels，樣式可能再加 1 pixel。銀行標頭偏移 `+12` 是高字碼字形表的指標，不是全部字形結尾。原盤沒有高字碼字形，才使該指標恰好與後續壓縮資料起點重合。

初次測試誤把該指標指向壓縮資料，且使用 26-byte 步幅，畫面出現雜訊。現已依第三部原有的 24-byte 格式修正，沒有修改引擎。檔案雜湊及反組譯定位證據見 [字型格式資料](../data/scenario3-native-font.json)。

共用 UI 的 283 個字形固定優先配置，局部劇情字形接在後面，避免加入新場景時改變 UI 字碼。原有 224 個低字碼字形、未選中的記錄及完整名稱頁都逐項保留。每庫重新解碼必須與預期記錄完全相同，並限制在 64 KiB 內。

第三部的動態姓名表也與第一部不同，例如 DREAM 的 Synbios／Julian／Medion 分別在 `01:3A`／`01:41`／`01:4E`，對應姓名參數 `01`／`08`／`15`。目前保留原表與參數，不沿用第一部快取姓名位移或字碼補丁。

## 驗證範圍

目前三庫內部原型只改 `X5DREAM.BIN`、`X5HNSNOP.BIN`、`X5BTL399.BIN`。全碟 1,184 檔中，其餘 1,181 檔相同；啟動區、引擎、圖像、End、音軌與來源不變。88 個變動扇區的 EDC/ECC 已驗證。實際顯示驗證仍以逐項證據為限，不能據此推定全部選單、歷史分支、名稱輸入或存檔繼承皆正常。

容量檢查完成 75 庫，最大為 `X5HNSNOP.BIN` 的 61,988 bytes，距 65,536 尚有 3,548 bytes；這是目前少量譯文的結果，後續擴譯仍須重跑。結果見 [容量資料](../data/scenario3-capacity.json)與[原型驗證](../data/scenario3-prototype-validation.json)。
