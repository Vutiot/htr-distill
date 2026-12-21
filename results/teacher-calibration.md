# Teacher calibration (BRIEF step 2), 2026-12-21

Teacher: `claude-opus-5-5` through `claude -p` (subscription), prompt v1 (`5bda393864f3`),
25 lines per call, CLI 2.1.353 (first 50 POPP lines: pilot, CLI 2.1.336). Full test sets,
no missing or empty line. RIMES was run in 3 parts and POPP in 2, in parallel, cut on batch
boundaries, so the calls are those of a sequential run.

CER / WER in %, all lines as published. Each level of the ladder adds one leniency.

| Set (conventions) | raw | typo | nocase | nopunct | noaccent |
|---|---|---|---|---|---|
| RIMES test, 778 lines (`rimes`) | **1.75 / 5.14** | 1.65 / 4.30 | 1.54 / 3.64 | 1.40 / 2.59 | 1.30 / 2.14 |
| POPP test, 479 lines (`popp`) | **12.11 / 37.49** | 12.14 / 37.29 | 11.43 / 35.04 | 6.43 / 16.60 | 6.26 / 15.99 |

95 % CI of the raw CER: RIMES [1.01, 2.59], POPP [11.29, 12.97]. The 50-line POPP pilot
(16.56 % raw) was harder than the full set.

## RIMES: 9 test lines have the wrong ground truth

`test_00355`-`00359`, `00431`-`00432` and `00766`-`00767` carry the text of a neighbouring
line. PyLaia, the fine-tuned Qwen and the teacher all read the same thing on them, and the
images agree with the models. These 9 lines make up 60 % of the teacher's character errors
(415 of 694). Without them (769 lines; found by looking at the teacher's worst lines, so
there may be others):

| Model, RIMES test | raw, all lines | raw, 769 lines | nopunct, 769 lines |
|---|---|---|---|
| PyLaia (Teklia) | 4.32 / 15.25 | 3.18 / 13.99 | 2.74 / 10.93 |
| PyLaia + language model | 3.37 / 10.55 | 2.22 / 9.23 | 1.77 / 6.36 |
| Qwen3-VL-8B zero-shot, bf16 | 4.58 / 12.56 | 3.44 / 11.25 | 2.78 / 7.24 |
| Qwen3-VL-8B + LoRA RIMES | 2.05 / 5.50 | 0.89 / 4.12 | 0.60 / 2.31 |
| **Teacher** | **1.75 / 5.14** | **0.58 / 3.76** | **0.24 / 1.20** |

Paired bootstrap on the raw CER, all lines, teacher minus: PyLaia -2.57 points
[-2.89, -2.26], PyLaia + LM -1.62 [-1.89, -1.35], Qwen zero-shot -2.83 [-3.45, -2.29],
Qwen + LoRA -0.30 [-0.45, -0.16].

RIMES has long been public: contamination of the teacher cannot be ruled out.

## POPP

| Model, POPP test, 479 lines | raw | nopunct |
|---|---|---|
| PyLaia (Teklia, trained on RIMES) | 95.29 / 99.97 | 94.73 / 99.75 |
| Qwen3-VL-8B zero-shot, bf16 | 55.62 / 127.23 | 28.23 / 60.37 |
| Qwen3-VL-8B + LoRA RIMES | 56.36 / 99.50 | 45.02 / 79.43 |
| **Teacher** | **12.11 / 37.49** | **6.43 / 16.60** |

None of these models was trained on POPP. Qwen's figures include repetition loops.

## Error typology

Word errors at the `typo` level: 241 on RIMES (80 of them come from the 9 lines above being
aligned with the wrong text), 1,330 on POPP. Heuristic categories; the RIMES substitutions
were read one by one, the POPP ones sampled.

- **Added abbreviation dots**: the main POPP error, 422 (32 %): `P` -> `P.` (80), `ch` ->
  `ch.` (67), `m` -> `m.`, `Ep` -> `Ep.`. The ground truth omits them. Removing all dots on both
  sides takes the CER from 12.14 % to 8.84 %. Almost absent on RIMES (7).
- **Digits**: the real weakness on POPP. Two-digit birth years 417/445 right, five-digit codes
  only 213/279 (76 %), typically one wrong digit (`22408` -> `22108`, `18377` -> `18317`).
  Employer codes the ground truth marks with `?` or `!`: 5/55. On RIMES 118/128, and the
  10 misses are mostly spacing (`84200` / `84 200`).
- **Proper nouns**: on POPP, rare names and places are read as something else (`Monthey (Suisse)`
  -> `Poubley (Seine)`, `Foug (Suisse)` -> `Lyon (Rhône)`, `Donzy (Vienne)` -> `Donzy (Nièvre)`),
  sometimes a plausible place rather than an unreadable one. At least 66 by the heuristic,
  which skips line-initial surnames. Negligible on RIMES (`AIRZUS` -> `AiRBUS`).
- **Expanded abbreviations**: rare, 25 on POPP (2 %) and mostly variants of `d°`; real
  expansions are a handful (`ch` -> `Caissier`). None on RIMES.
- **Modernised words**: no systematic bias on RIMES. About ten words move towards correct
  French (`l'obligence` -> `l'obligeance`, `oublis` -> `oubli`, `d'un compagnie` -> `d'une`), but
  at least as many move away from it (`permets` -> `permet`, `salutations` -> `salutation`).
  Accents: 13 dropped, 7 added, 7 moved. No lexicon was used, so there is no correction rate.
- **Other conventions on POPP**: 79 dashes written for ruled or empty cells; thousands
  separators (`16.352`).

## What it means for the next steps

- The teacher beats every baseline on both sets. On RIMES it is near the noise of the labels.
- On POPP about half of the raw CER is convention (12.1 % -> 6.4 % without case and punctuation).
  Teacher labels need a fixed convention (dots, dashes) applied by post-processing before
  training, since the prompt stays as it is.
- Do not trust its numbers on tables without a check: about one five-digit code in four is wrong.
- Drop or fix the 9 RIMES lines, and look for the same shift in train and validation.

Cost: 1,207 new lines in under 4 minutes with 5 calls in parallel; API-equivalent $42.2,
about $35 per 1,000 lines (covered by the subscription).
