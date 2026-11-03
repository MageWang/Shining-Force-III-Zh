# Scenario 3 opening scope

This is an opening/early-script triage, not a classification of the full scenario. The source is the English v24 Scenario 3 Track 1 image (SHA-256 `5f843eedc1ff5b680c0a3437a75091db3d6f2216075aa94a910b71ba46701b5a`).

## Directly supported opening candidate

The S3 `X002.BIN` loading table was read from the source disc. The S3 parser in the vendored SF3 tools identifies its table at `0x57D0`; LoadList entry 1 (`DREAM`, row offset `0x57E0`) loads `X5DREAM.BIN`. Entry 2 (`COMPLETE`) also loads that bank. The final prototype CUE subsequently confirmed DREAM loaded in RAM at frame 1200, and selected opening dialogue was visually checked. This confirms the opening bank; it does not prove every later event or branch.

The first distinct dialogue block in `X5DREAM.BIN` is page 9, IDs `09:68–09:9F`: 56 source records, each globally unique by raw key in the inventory context, roughly 418 English words. The block covers the Gabriel/Fey opening exchange, prior-scenario history questions, and three hero description/naming prompts. These 56 records have now been drafted, reviewed, and integrated into the internal DREAM prototype; selected opening dialogue displays correctly. The full history branches and naming flow remain unverified. Public location data is in [scenario3-opening-scope.json](../data/scenario3-opening-scope.json); no long source text is included there.

## Nearby leads and limits

`X5SAMPLE.BIN` is not an opening just because of its name: the S3 loading table points to it in test-map rows, and its page 9 records are shared with other banks. The checked `X5OP201.BIN` page 8 material is equipment prompt text. The S3 LoadList's BTL301 entry loads `X5BTL399.BIN`, a possible next story/battle scope after the opening, but the event route has not been confirmed.

This pass did not establish the runtime location of a Julian–Gracia/Donhort conversation. `X5DREAM.BIN` contains shared hero-name dictionary records and the three hero naming/description records, but those do not identify who speaks in a separate scene. Do not extend the batch or assign Chinese names until the event sequence is traced. End text and hard-coded program strings remain outside this scope pending user confirmation.

## Page boundary checks

Page numbers are structural, not story labels. `X5DREAM.BIN` page 8 has shared skill text; page 9 mixes the distinct opening block with generic scene descriptions. `X5BTL304.BIN` page 9 includes shared battle messages, while page 10 has only part of the trial story. `X5OP201.BIN` page 8 contains equipment prompts. These observations are guardrails for later bank-by-bank review.

Private, source-derived extraction notes are kept under ignored `build/scenario3-opening/evidence.json`; no raw English script is included.
