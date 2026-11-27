# 第三部原生字型測試建置

## 目前整合版（2026-11-27）

請優先使用45組稿／71庫的明確整合profile；自動選入非姓名第01頁、全部已知共用綁定、無損18-byte中文字模及配套X003讀取補丁、16欄圖像：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --audio "PATH-TO-TRACK2" --out build/scenario3-next --profile integrated --image
```

71庫合計139,638翻譯位置，最大62,768 bytes。詳細結果、實際顯示樣本與尚未完成項目見[本輪整合](SCENARIO3-INTEGRATION-PACKED.md)。未選整合profile時，`--packed-font`可明確啟用相同配套；原生24-byte模式仍為程式預設。請勿將兩種格式的X5與X003混用。11月26日未改引擎的整合版可用提交e36c756重現。不要載入舊映像即時存檔。以下43組指令及保護整頁的敘述是歷史紀錄；若要精確重現當時版，需使用整合前提交72cc42e的工具與綁定資料，不要混用目前資料。

## 歷史流程

目前是內部驗證工具，尚未製作第三部正式 BPS 或發佈包。它只接受 `data/scenario3.json` 固定的英文 v24 來源，輸出必須位於 ignored `build/` 下且目錄尚未存在。

## 重現方式

編譯目前71庫內部原型（43組啟用譯文，另206筆待套用稿不選入）：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --out build/scenario3-next --translation advanced_items --translation ark_trials --translation aspia_city --translation aspia_council --translation battle_common --translation battle_route --translation border_snow_villages --translation bridge_routes --translation castle_assault --translation coastal_pursuit --translation common_messages --translation destonia_church --translation destonia_interiors --translation destonia_interiors_extra --translation dialogue_gaps --translation dormant_towns --translation dossier_labels --translation dossier_profiles --translation dream_extra --translation enemy_names --translation equipment_effects --translation field_interactions --translation final_ui --translation flagship --translation fleet_route --translation fortress_villages --translation guarder_fleet --translation item_names --translation maya_heritage --translation northern_route --translation opening --translation remaining_ui --translation remotest_after --translation remotest_inns --translation remotest_pre --translation republic_services --translation reserve_battles --translation route_closures --translation route_labels --translation special_moves --translation temple_battles --translation ui --translation volcano_ending --bank X5ASBRK3.BIN --bank X5ASCASL.BIN --bank X5ASPI_H.BIN --bank X5BARRIE.BIN --bank X5BEER.BIN --bank X5BEERIN.BIN --bank X5BEER_C.BIN --bank X5BEER_J.BIN --bank X5BTL304.BIN --bank X5BTL305.BIN --bank X5BTL309.BIN --bank X5BTL311.BIN --bank X5BTL313.BIN --bank X5BTL314.BIN --bank X5BTL317.BIN --bank X5BTL318.BIN --bank X5BTL320.BIN --bank X5BTL324.BIN --bank X5BTL325.BIN --bank X5BTL399.BIN --bank X5BTL91.BIN --bank X5BTL92.BIN --bank X5BTLA3.BIN --bank X5BTLA5.BIN --bank X5BTLAHL.BIN --bank X5BUBBLE.BIN --bank X5DLMAIN.BIN --bank X5DLMANT.BIN --bank X5DLMA_C.BIN --bank X5DLMA_J.BIN --bank X5DREAM.BIN --bank X5DST_C.BIN --bank X5DST_I.BIN --bank X5DST_J.BIN --bank X5DST_T.BIN --bank X5FED89.BIN --bank X5FEDEND.BIN --bank X5FNKA01.BIN --bank X5FNKA6.BIN --bank X5FUTTO.BIN --bank X5FUT_CJ.BIN --bank X5GL_C.BIN --bank X5GL_J.BIN --bank X5GUILD.BIN --bank X5HARBOR.BIN --bank X5HNEND2.BIN --bank X5HNSNOP.BIN --bank X5HOWLET.BIN --bank X5HOW_J.BIN --bank X5IWAOKA.BIN --bank X5JINMEI.BIN --bank X5LEMIN2.BIN --bank X5LEMO1C.BIN --bank X5LEMO2C.BIN --bank X5LEMO2J.BIN --bank X5LEMO3J.BIN --bank X5LEMOIN.BIN --bank X5LEMON.BIN --bank X5LEMONC.BIN --bank X5LEMO_C.BIN --bank X5LEMO_J.BIN --bank X5MAYA.BIN --bank X5MAYAIN.BIN --bank X5MAYA_J.BIN --bank X5NEOPRO.BIN --bank X5NISI.BIN --bank X5OHRAL.BIN --bank X5OHRA_J.BIN --bank X5OP201.BIN --bank X5SAMPLE.BIN --bank X5Z_AS.BIN
```

加上 `--image --audio "PATH-TO-TRACK2"` 可建立本機雙軌測試映像；不會修改來源、模擬器設定或既有存檔。只檢查全部 75 庫的編碼與容量：

```powershell
python tools/sf3_build_scenario3_prototype.py --source "PATH-TO-TRACK1" --out build/scenario3-capacity-next --translation advanced_items --translation ark_trials --translation aspia_city --translation aspia_council --translation battle_common --translation battle_route --translation border_snow_villages --translation bridge_routes --translation castle_assault --translation coastal_pursuit --translation common_messages --translation destonia_church --translation destonia_interiors --translation destonia_interiors_extra --translation dialogue_gaps --translation dormant_towns --translation dossier_labels --translation dossier_profiles --translation dream_extra --translation enemy_names --translation equipment_effects --translation field_interactions --translation final_ui --translation flagship --translation fleet_route --translation fortress_villages --translation guarder_fleet --translation item_names --translation maya_heritage --translation northern_route --translation opening --translation remaining_ui --translation remotest_after --translation remotest_inns --translation remotest_pre --translation republic_services --translation reserve_battles --translation route_closures --translation route_labels --translation special_moves --translation temple_battles --translation ui --translation volcano_ending --all-banks --report-only
```

省略 `--translation` 時只使用 `ui`。UI 依完整來源 key 套用於第 00 頁；開場譯文則綁定指定庫與位置，不以相同文字自動擴散至其他場景。玩家名稱所在的第 01 頁受保護。`remaining_ui`是個別位置綁定，不會擴大`ui`的共用字碼表；第00頁介面仍依明確綁定套用；`final_ui`的魔法／威力兩筆已明確綁至71個已安裝庫，不擴大共用283字模表。

目前43組一併選取，包含`destonia_interiors_extra`與兩筆明確綁定的`final_ui`。`translations/scenario3-pending/`及`data/scenario3-pending-bindings.json`未由目前編譯器讀取，不可混入啟用指令。相同來源 key 的譯文只保留一個代表位置，其他位置由綁定資料列出，因此單獨選取一批可能缺少其依賴的共用 key；上述完整指令已包含所需組合。

`battle_common` 的 125 筆新譯文各記錄一個代表位置；[明確位置綁定](../data/scenario3-bindings.json)補上 3 個重複訊息位置及 2 個沿用 UI key 的位置，合計 130 個核對位置、127 個不同 key，故須同時選取 `ui`。未選 `battle_common` 時綁定不生效，舊建置規則保持相同；每個位置都重新核對來源雜湊與控制碼，玩家可改名第01頁拒絕綁定。

## 第三部原始字形格式（以下為18-byte方案之前的紀錄）

第三部 X003 的原生繪字路徑把字碼分成兩段：32～255 使用每字 26 bytes（寬度加 12 行點陣）；256 以上使用每字 24 bytes（只有 12 行點陣），基礎寬度固定 14 pixels，樣式可能再加 1 pixel。銀行標頭偏移 `+12` 是高字碼字形表的指標，不是全部字形結尾。原盤沒有高字碼字形，才使該指標恰好與後續壓縮資料起點重合。

初次測試誤把該指標指向壓縮資料，且使用 26-byte 步幅，畫面出現雜訊。現已依第三部原有的 24-byte 格式修正，沒有修改引擎。檔案雜湊及反組譯定位證據見 [字型格式資料](../data/scenario3-native-font.json)。

共用 UI 的 283 個字形固定優先配置，局部劇情字形接在後面，避免加入新場景時改變 UI 字碼。原有 224 個低字碼字形、未選中的記錄及完整玩家可改名第01頁都逐項保留。每庫重新解碼必須與預期記錄完全相同，並限制在 64 KiB 內。

第三部的動態姓名表也與第一部不同，例如 DREAM 的 Synbios／Julian／Medion 分別在 `01:3A`／`01:41`／`01:4E`，對應姓名參數 `01`／`08`／`15`。目前保留原表與參數，不沿用第一部快取姓名位移或字碼補丁。

## 2026-11-20譯稿核對

本輪全7,622筆已知譯稿來源、控制碼、字模與編碼檢查通過，但沒有改變43組啟用資料或206筆待稿，重建指令與映像仍相同。SU／es／kk未定譯，不以刪記錄、補猜測文字或改庫當作完成；詳見[完整審核](SCENARIO3-TRANSLATION-FINAL-AUDIT.md)。下面的2026-11-17及11-13記錄保留原日期與範圍，並非本輪新增遊玩驗收。

## 2026-11-17待稿更新

本輪僅新增7筆待稿及六章／標題圖像稿，啟用43組、綁定、字型與遊戲映像完全不變，重建指令仍相同。206筆文字稿與圖像稿均未套用；COMPLETE與Reserve需遵守[位置限制](../data/scenario3-pending-label-scopes.json)。事典四標籤約42px、原值起點x32，必須留到最後調整版面，不能以一般204px行寬通過當作欄位無重疊證據。見[最新紀錄](SCENARIO3-SEMANTIC-CLOSEOUT.md)。

## 2026-11-13映像驗證範圍（歷史證據保留）

71庫映像共73,427位置，75庫報告模式74,275位置，所有容量及重新解碼通過。最大DLMANT為65,512bytes、餘24；38庫尚有53,109個完整共用類別proposal超出目前建置上限，保留在未套用檔，不改字強塞。

全碟1,184檔只改71個X5，其餘1,113檔相同；2,217個變動扇區EDC/ECC正確且在預期範圍。相較J版所有71庫均因兩個新UI更新，其中23庫亦擴大完整共用文字；不能宣稱那38庫位元組完全不變。原低字碼字型、完整第01頁、啟動區、引擎、正式編碼器、圖像、End、來源與音軌不變。

最終映像在獨立私人存檔目錄無舊即時存檔冷啟動23,700幀，RAM匹配DREAM 1,200幀→HNSNOP 6,600幀→BTL399 23,100幀。已目視抽驗開場、旗艦、首戰與同版檢查點的待命、沒有目標、治癒露滴／效果；這不是全部新增位置、兩個新UI、待套用稿、技能／事典、勝利後流程或繼承驗證。68庫無本版場景／選單樣本，已抽樣三庫也未整庫驗證。

199筆待套用稿只有key、location、zh；191筆屬第01頁，暫不改遊戲或存檔欄位，8筆為標籤。所有201筆新稿（含2筆啟用UI）來源、控制碼、字模、UTF-8及204px保守靜態行寬檢查通過，另有11個短項待辨識。依使用者指示，容量優化與最終文字／版面調整延後。詳見[本輪紀錄](SCENARIO3-TRANSLATION-PASS.md)、[容量資料](../data/scenario3-capacity.json)及[原型驗證](../data/scenario3-prototype-validation.json)。
