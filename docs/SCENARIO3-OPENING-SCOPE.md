# Scenario 3 opening scope

This is an opening/early-script triage, not a classification of the full scenario. The source is the English v24 Scenario 3 Track 1 image (SHA-256 `5f843eedc1ff5b680c0a3437a75091db3d6f2216075aa94a910b71ba46701b5a`).

## Directly supported opening candidate

The S3 `X002.BIN` loading table was read from the source disc. The S3 parser in the vendored SF3 tools identifies its table at `0x57D0`; LoadList entry 1 (`DREAM`, row offset `0x57E0`) loads `X5DREAM.BIN`. Entry 2 (`COMPLETE`) also loads that bank. The final prototype CUE subsequently confirmed DREAM loaded in RAM at frame 1200, and selected opening dialogue was visually checked. This confirms the opening bank; it does not prove every later event or branch.

The first distinct dialogue block in `X5DREAM.BIN` is page 9, IDs `09:68–09:9F`: 56 source records, each globally unique by raw key in the inventory context, roughly 418 English words. The block covers the Gabriel/Fey opening exchange, prior-scenario history questions, and three hero description/naming prompts. These 56 records have now been drafted, reviewed, and integrated into the internal DREAM prototype; selected opening dialogue displays correctly. The full history branches and naming flow remain unverified. Public location data is in [scenario3-opening-scope.json](../data/scenario3-opening-scope.json); no long source text is included there.

## Nearby leads and limits

`X5SAMPLE.BIN` is not an opening just because of its name: the S3 loading table points to it in test-map rows, and its page 9 records are shared with other banks. The checked `X5OP201.BIN` page 8 material is equipment prompt text. The S3 LoadList's BTL301 entry loads `X5BTL399.BIN`. Subsequent RAM-hash tracing confirmed the route DREAM → HNSNOP flagship dialogue → BTL399 flagship deck battle start. BTL399 contains common battle text; the scene dialogue is in HNSNOP. The battle has not been completed or its aftermath route verified.

The initial pass did not locate the early Julian–Gracia/Donhort scene; subsequent runtime tracing located it in HNSNOP. Its 103 records at `09:66–09:CC` have now been reviewed and compiled. Source default names and all dynamic-name arguments remain intact. End artwork and hard-coded program strings remain outside this scope pending user confirmation.

## Page boundary checks

Page numbers are structural, not story labels. `X5DREAM.BIN` page 8 has shared skill text; page 9 mixes the distinct opening block with generic scene descriptions. `X5BTL304.BIN` page 9 includes shared battle messages, while page 10 has only part of the trial story. `X5OP201.BIN` page 8 contains equipment prompts. These observations are guardrails for later bank-by-bank review.

Private, source-derived extraction notes are kept under ignored `build/scenario3-opening/evidence.json`; no raw English script is included.

## Expanded DREAM coverage

A longer opening run reached the untranslated farewell at `09:A8`, beyond the initial 56-record batch. The additional 45 records at `09:A0–09:CC` are now reviewed and compiled, covering naming confirmation, farewell, load prompts, and completion dialogue. All these branches have not been exercised. `09:CD` is a short fragment and remains unchanged pending semantic/runtime classification. The combined DREAM story/prompt selection is 101 records; shared field descriptions earlier on page 9 remain outside this batch.
