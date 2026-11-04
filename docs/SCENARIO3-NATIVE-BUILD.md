# 第三部原生字型測試建置

目前是內部驗證工具，尚未製作第三部正式 BPS 或發佈包。它只接受 `data/scenario3.json` 固定的英文 v24 來源，輸出必須位於 ignored `build/` 下且目錄尚未存在。

## 重現方式

編譯目前 27 庫內部原型（含本輪增加的 881 個 key）：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --out build/scenario3-next --translation ui --translation opening --translation dream_extra --translation flagship --translation battle_common --translation fleet_route --translation destonia_church --translation destonia_interiors --translation castle_assault --translation coastal_pursuit --translation border_snow_villages --translation battle_route --translation fortress_villages --translation republic_services --bank X5DREAM.BIN --bank X5HNSNOP.BIN --bank X5BTL399.BIN --bank X5FNKA01.BIN --bank X5HNEND2.BIN --bank X5HARBOR.BIN --bank X5DST_C.BIN --bank X5DST_T.BIN --bank X5DST_I.BIN --bank X5DST_J.BIN --bank X5BTL304.BIN --bank X5BTL305.BIN --bank X5BTL309.BIN --bank X5FUTTO.BIN --bank X5HOWLET.BIN --bank X5HOW_J.BIN --bank X5BARRIE.BIN --bank X5BEER.BIN --bank X5BEERIN.BIN --bank X5BEER_C.BIN --bank X5BEER_J.BIN --bank X5BTL311.BIN --bank X5BTL313.BIN --bank X5BTL314.BIN --bank X5FUT_CJ.BIN --bank X5OHRAL.BIN --bank X5OHRA_J.BIN
```

加上 `--image --audio "PATH-TO-TRACK2"` 可建立本機雙軌測試映像；不會修改來源、模擬器設定或既有存檔。只檢查全部 75 庫的編碼與容量：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --out build/scenario3-capacity-next --translation ui --translation opening --translation dream_extra --translation flagship --translation battle_common --translation fleet_route --translation destonia_church --translation destonia_interiors --translation castle_assault --translation coastal_pursuit --translation border_snow_villages --translation battle_route --translation fortress_villages --translation republic_services --all-banks --report-only
```

省略 `--translation` 時只使用 `ui`。UI 依完整來源 key 套用於第 00 頁；開場譯文則綁定指定庫與位置，不以相同文字自動擴散至其他場景。玩家名稱所在的第 01 頁受保護。

本輪新增三組與原有十一組一併選取。相同來源 key 的譯文只保留一個代表位置，其他位置由綁定資料列出，因此單獨選取一批可能缺少其依賴的共用 key；上述完整指令已包含所需組合。

`battle_common` 的 125 筆新譯文各記錄一個代表位置；[明確位置綁定](../data/scenario3-bindings.json)補上 3 個重複訊息位置及 2 個沿用 UI key 的位置，合計 130 個核對位置、127 個不同 key，故須同時選取 `ui`。未選 `battle_common` 時綁定不生效，舊建置規則保持相同；每個位置都重新核對來源雜湊與控制碼，名稱頁拒絕綁定。

## 第三部字形格式

第三部 X003 的原生繪字路徑把字碼分成兩段：32～255 使用每字 26 bytes（寬度加 12 行點陣）；256 以上使用每字 24 bytes（只有 12 行點陣），基礎寬度固定 14 pixels，樣式可能再加 1 pixel。銀行標頭偏移 `+12` 是高字碼字形表的指標，不是全部字形結尾。原盤沒有高字碼字形，才使該指標恰好與後續壓縮資料起點重合。

初次測試誤把該指標指向壓縮資料，且使用 26-byte 步幅，畫面出現雜訊。現已依第三部原有的 24-byte 格式修正，沒有修改引擎。檔案雜湊及反組譯定位證據見 [字型格式資料](../data/scenario3-native-font.json)。

共用 UI 的 283 個字形固定優先配置，局部劇情字形接在後面，避免加入新場景時改變 UI 字碼。原有 224 個低字碼字形、未選中的記錄及完整名稱頁都逐項保留。每庫重新解碼必須與預期記錄完全相同，並限制在 64 KiB 內。

第三部的動態姓名表也與第一部不同，例如 DREAM 的 Synbios／Julian／Medion 分別在 `01:3A`／`01:41`／`01:4E`，對應姓名參數 `01`／`08`／`15`。目前保留原表與參數，不沿用第一部快取姓名位移或字碼補丁。

## 驗證範圍

目前 27 庫內部原型只改 27 個 X5。全碟 1,184 檔中，其餘 1,157 檔相同；啟動區、引擎、圖像、End、音軌與來源不變。787 個變動扇區的 EDC/ECC 已驗證。新映像啟動抽查 6,000 幀，既有開場中文可讀；新增十一庫及前兩輪十三庫仍未逐場遊玩驗證。

75 庫容量檢查通過，最大 `X5BARRIE.BIN` 為 65,324 bytes，距 65,536 尚有 212 bytes。BARRIE 以自然同義字減少八個字形，完整保留本批劇情；本輪未新增延期。舊 DST_I 的24筆容量延期稿仍不計進度。後續擴譯須逐庫檢查容量，詳見[本輪範圍](SCENARIO3-PLUS10.md)、[容量資料](../data/scenario3-capacity.json)及[原型驗證](../data/scenario3-prototype-validation.json)。
