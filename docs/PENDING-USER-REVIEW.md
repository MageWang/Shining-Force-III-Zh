# 等待使用者確認的項目

依 2026-11-03 指示，本頁兩類項目只列清單，確認前不修改；章名與標題副標繼續處理。

## 一、結尾的 End

| 位置 | 內容 | 目前處理 |
| --- | --- | --- |
| `ENDLOGO.SPR` | 結尾大圖右下的 End | 保留原樣，待確認是否改為「終」或「完」 |
| `STTL1.SPR` 開頭 55,296 bytes | 12 份相同的 48×48 End 小圖 | 保留整段；只修改後面的六章章名 |

第二處原本標記為未知布局；本輪已解碼並核對每 4,608 bytes 重複一次，共 12 份。兩個來源是否都會在正常結尾顯示，仍待遊戲內確認。

## 二、程式內直接寫入的文字

以下是目前抽查到的候選，**不代表都會顯示給玩家**。offset 為檔案內十六進位位元組偏移。建議譯文只供決定是否處理，尚未套用。

| 檔案 | 英文候選 | 中文草議 | 備註 |
| --- | --- | --- | --- |
| `X013.BIN` | MAGIC、ITEM | 魔法、道具 | `0x69A0`、`0x69A8` |
| `X014.BIN` | Skill | 技能 | `0x4610` |
| `X018.BIN` | Name、Team、Class、Level、Skill | 姓名、隊伍、職業、等級、技能 | `0x37C` 起，間隔 8 bytes；用途待確認 |
| `X018.BIN` | MUSIC、JINGLE、S.E.、VOICE | 音樂、短曲、音效、語音 | `0x964` 起，間隔 8 bytes；疑似音訊測試介面 |
| `X046.BIN` | Effect、level、Position、Clip、Disp Bg、Effect End | 效果、等級、位置、裁切、顯示背景、效果結束 | `0x4F8` 起的診斷／效果標籤候選 |
| `X046.BIN` | ITEM、MAGIC、ATTACK、GUARD、DAMAGE、TAIKI | 道具、魔法、攻擊、防禦、傷害、待機 | `0xB5C` 起；可能為動作／動畫選項 |
| `X046.BIN` | HANGEKI、ATTACK2、Attack、Hangeki、Damage Rcv 等 | 反擊、攻擊2、攻擊、反擊、受傷等 | `0x1C08`、`0x20A8` 附近另有動作標籤；未追查玩家可見性 |
| `X049.BIN` | Start | 開始 | `0x284`；可能與影片播放／診斷程式有關 |

`X018` 的 `$Name`／`$MUSIC` 已核對邊界：`$` 是前一個位址常數的末 byte，字串實際從 Name／MUSIC 開始。`BAL_5.MPD` 的 mono 只是二進位候選，不列為可確認介面。

`X1ENDING.BIN` 的 Sound Direction、Sound Effects、All Music、Battle BGs、Game Design 等屬**製作名單欄位**，另列待確認；不把人名、公司名稱或這些欄位當成一般選單自動翻譯。

這不是所有程式字串的完整清冊。後續若發現新候選，先補入本頁，不直接改寫。等待確認期間，既有 R2 的兩處翻頁按鍵修正維持原狀。

## 三、第三部追加清單（2026-11-26）

上方歷史程式offset來自第一部，不能套到第三部。本輪以第三部英文v24原盤重新核對下列候選；只列清單，沒有翻譯或寫回。完整41組程式標籤候選、46處位元組位置與檔案雜湊見[第三部資源盤點資料](../data/scenario3-resource-scope-review.json)的held_program_candidates；此為選列，非全部程式字串。

| 第三部檔案 | 候選與代表位置（檔案內十六進位offset） | 待確認事項 |
| --- | --- | --- |
| X003.BIN | Cfg／12P／Snd／Lod／Sav／Itm／Prm／Flg／Scn | 縮寫有可讀意義；用途與正常遊戲可見性未確認，不能當亂碼排除 |
| X014.BIN | Skill（0x5298）、No Wait、Sousa On／Off | 診斷或操作標籤候選，未追完整繪字呼叫 |
| X018.BIN | Name／Team／Class／Level／Skill（0x3B4起）；MUSIC／JINGLE／VOICE（0xA68起）；All Item Honjin（0xD80） | 新的欄位／音訊／物品相關候選，不能只憑字面當一般選單 |
| X032.BIN | Cleared（0x534）、UNKNOWN（0x53C）、BROKEN FILE（0xE60）、COMPLETE（0x3924）、Secret File（0x393C）、DEBUG ON（0x62F0） | 可能涉及存檔／診斷與識別資料；須先查用途及繼承相容性，不能與X5顯示名混為一談 |
| X046.BIN | Voice OFF（0x54）、ITEM／MAGIC／ATTACK／GUARD／DAMAGE／TAIKI等（0x554起）；HANGEKI／ATTACK2等 | 動作或測試標籤候選，部分重複出現 |
| X049.BIN | Start（0x1F4） | 播放或診斷候選，玩家可見性未確認 |
| X1ENDING.BIN | Sound Director／Sound Effects／Music、Battle Stages／Battle Characters／Battle Scene、Game Design等 | 製作名單欄位及人名仍保留，不自動翻譯 |

第三部ENDLOGO.SPR右下End及STTL1.SPR開頭55,296bytes的12份End小圖亦已唯讀核對，繼續待確認；沒有沿用第一部圖檔雜湊或直接替換。第三部NOWLOAD.SPR為英文補完署名，保留原樣。影片、圖像與候選範圍的證據及限制見[本輪盤點](SCENARIO3-RESOURCE-SCOPE.md)。
