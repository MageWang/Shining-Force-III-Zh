# Scenario 3 inventory

Scenario 3 is the next project target after the Scenario 1 release. This document records the initial source inventory. Subsequent work has produced 7,416 active translation keys (plus 199 separately reviewed pending drafts) and an internal 71-bank Chinese prototype. Runtime tracing confirms DREAM → HNSNOP → BTL399; display coverage is recorded separately in the progress evidence. There is no formal Scenario 3 release. See the [current assessment](SCENARIO3-ASSESSMENT.md).

## Verified source and parsing

The supported local input is the English v24 Scenario 3 MODE1/2352 Track 1 image with SHA-256 `5f843eedc1ff5b680c0a3437a75091db3d6f2216075aa94a910b71ba46701b5a`. Track 2 SHA-256 is `f5b6d03d99bb85f42066a4691df5b43cc4e64f792e434e38d68ebf15f10ea047`. The image identifies as `SHINING_FORCE_3_3`.

All 75 X5 `.BIN` banks decoded successfully: 189,125 records total, 153,443 on pages 0–7 and 35,682 on pages 8 and above. These are structural page counts only; page 8 and above does not mean story text. The first bank alphabetically, `X5ASBRK3.BIN`, has 2,625 records (2,048 page 0–7 records and 577 page 8+ records). Every bank's filename, ISO location, byte size, SHA-256, structural counts, and four header pointer values are recorded in [scenario3.json](../data/scenario3.json).

Re-encoding checks passed for `X5DREAM.BIN` and `X5BTL304.BIN`; each rebuilt bank decoded back to the original words and remained below 65,536 bytes. The checked font slice is 5,824 bytes (224 slots). This only establishes these representative banks against the current codec; it does not establish Scenario 3 engine/font compatibility. Header pointer offsets are recorded per bank because they must be checked against Scenario 3 engine code rather than assumed from Scenario 1.

Known page observations show why page categories must remain bank-specific: `X5DREAM.BIN` page 8 has FrostBlade/MetalJacket shared skills and page 9 mixes generic field descriptions and the opening block; `X5BTL304.BIN` page 8 has shared skills, page 9 shared battle messages, and page 10 distinct trial story; `X5OP201.BIN` page 8 has equipment prompts. Broader script mapping remains pending. These observations and the initial per-bank classification labels are recorded in metadata. DREAM was subsequently confirmed through the S3 loading table, a runtime RAM bank match, and opening screenshots; SAMPLE's table entries identify test maps. See the [opening scope](SCENARIO3-OPENING-SCOPE.md) for evidence. The battle filename list is also recorded in metadata.

## Reuse boundary and private context

Exact raw source-key comparison against the reconstructed local Scenario 1 source found 1,502 shared 16-character keys (5,550 unique Scenario 1 keys and 8,047 unique Scenario 3 keys). This is a count for triage only; it does not imply the surrounding dialogue or translation is reusable. No Scenario 1 story translation was copied.

The original decoded Scenario 3 bank context is exported only under ignored `build/scenario3-inventory/context.json`. It contains source words and must stay local. Recreate the inventory with `python tools/sf3_inspect_scenario3.py --source <English-v24-Scenario3-Track1.bin> --out build/scenario3-inventory-new`; the source hash is pinned in the tool. The command creates a new output directory and writes public metadata without English script text.
