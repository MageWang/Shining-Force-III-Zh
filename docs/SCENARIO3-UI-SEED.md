# Scenario 3 UI seed

This is a conservative translation-data seed from **only page 00 of the local Scenario 3 `X5DREAM.BIN` bank**. It is not a complete UI translation and does not establish broader Scenario 3 page layout. Page 01 player names and every other page or bank were excluded.

## Selection rules

The seed reuses only a public Scenario 1 B30-R2 Chinese row whose source key exactly matches `SHA256(0x00 + source_words_as_bytes)[:16]`. The comparison flattened all 34 manifest-listed Scenario 1 translation files and rejected key conflicts. Rows marked `preserve` were excluded. Each candidate was also required to contain CJK text, preserve the exact source control-token sequence (including atomic `08`, `09`, and `11` arguments), and use glyphs present in at least one B30-R2 hash-verified bundled BDF font. Public rows contain only `key`, `location`, and `zh`; no source English or raw words.

Two keys have explicit Chinese wording overrides in [the review edits](../data/scenario3-ui-edits.json). The generator applies them only after an exact Scenario 1 key match, then checks the same control sequence and supported glyph rules as every other row. This data file contains only keys, Chinese replacements, and Chinese review notes.

The run found 256 page-00 records and 226 distinct source keys. It selected **187 unique translated keys covering 212 source locations**. The public file has one row per key, using that key's first page-00 location; the private context retains every matched location for review. It skipped 16 preserve locations, 28 unmatched locations, and 0 control-sequence mismatches; no matched rows failed the CJK or glyph checks. All public keys and locations are unique. See [the run summary](../data/scenario3-ui-seed.json) for pinned source and font hashes, edit-file hash, and full counts. Private English source context remains under ignored `build/scenario3-ui-reviewed/` for review.

## Limits

The seed was subsequently compiled with 101 DREAM records and 103 flagship records into an internal three-bank prototype (DREAM, HNSNOP, BTL399). Selected opening dialogue has been visually checked in Beetle Saturn; detailed runtime coverage is recorded separately. This does not establish complete UI coverage, installation in all banks, or compatibility of Scenario 1 cached names/engine offsets with Scenario 3. See the [current assessment](SCENARIO3-ASSESSMENT.md) and [native build notes](SCENARIO3-NATIVE-BUILD.md). There is no formal Scenario 3 release yet.

Regenerate the private candidate with:

```powershell
python tools/sf3_prepare_scenario3_ui.py --source "SS/SF3/sf3/Shining Force III - Scenario 3 - Bulzome Rising (English v24) (Track 1).bin" --out build/scenario3-ui-next
```

The source image hash is pinned in `data/scenario3.json`; the tool also checks the pinned `X5DREAM.BIN` hash. It creates a new output directory under ignored `build/` and does not overwrite the curated translation or public summary automatically.
