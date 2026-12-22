# Teacher calibration (BRIEF step 2), 2026-12-21

**Frozen on 2026-12-22**: `claude-opus-5-6` through `claude -p` (subscription), default effort, prompt v1
(`5bda393864f3`), 25 lines per call: the defaults of `scripts/teacher_annotate.py`. Keep them for the whole
project. Gemini 4 Carbon low is the second reader. Why: the runs below, labelled `claude-opus-5-5`, were very
probably read by Opus 5.6 (see [teacher-variance.md](teacher-variance.md)); Opus 5.6 called by its own id reads
the same way (CER nopunct 5.59 and 5.89 on these 150 POPP lines), while genuine Opus 5.5 reads about 3.5 points
worse. It had the best raw CER of every model tried on POPP, the fewest silent errors, was no worse than Gemini 4
Carbon in a blind human judgement, and has no API cost.

**Labels**: in this report and in the files it cites, "Opus 5.5 through Claude Code" (21 December) is very
probably Opus 5.6. File names and `model` fields are kept as they were written.

Teacher: `claude-opus-5-5` through `claude -p` (subscription), prompt v1 (`5bda393864f3`),
25 lines per call, CLI 2.1.353 (first 50 POPP lines: pilot, CLI 2.1.336). Full test sets,
no missing or empty line. RIMES was run in 3 parts and POPP in 2, in parallel, cut on batch
boundaries, so the calls are those of a sequential run.

CER / WER in %, all lines as published. Each level of the ladder adds one leniency.

| Set (conventions) | raw | typo | nocase | nopunct | noaccent |
|---|---|---|---|---|---|
| RIMES test, 778 lines (`rimes`) | **1.75 / 5.14** | 1.65 / 4.30 | 1.54 / 3.64 | 1.40 / 2.59 | 1.30 / 2.14 |
| POPP test, 479 lines (`popp`) | **12.11 / 37.49** | 8.95 / 23.35 | 8.25 / 20.35 | 6.43 / 16.60 | 6.26 / 15.99 |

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
| PyLaia + language model (both trained on RIMES) | 96.53 / 100.00 | 96.13 / 99.83 |
| PyLaia, whitened paper | 78.90 / 100.56 | 73.49 / 100.61 |
| PyLaia + language model, whitened paper | 74.65 / 100.06 | 72.23 / 99.86 |
| Qwen3-VL-8B zero-shot, bf16 | 55.62 / 127.23 | 28.23 / 60.37 |
| Qwen3-VL-8B + LoRA RIMES | 56.36 / 99.50 | 45.02 / 79.43 |
| **Teacher** | **12.11 / 37.49** | **6.43 / 16.60** |

None of these models was trained on POPP. Qwen's figures include repetition loops. Whitened paper: `scripts/whiten_lines.py`;
PyLaia learned on white paper and writes almost nothing on POPP's grey background.

## Error typology

Word errors at the `typo` level, before the dot rule below: 241 on RIMES (80 of them come
from the 9 lines above being aligned with the wrong text), 1,330 on POPP. Heuristic categories;
the RIMES substitutions were read one by one, the POPP ones sampled.

- **Abbreviation dots**: the main POPP difference, 422 word errors (32 %): `P` / `P.` (80), `ch` /
  `ch.` (67), `m` / `m.`, `Ep` / `Ep.`. This is mostly not a teacher error: on the images checked the dots
  are on the page, and the ground truth never writes any. The `popp` conventions now ignore
  the dot after a word of 1 to 5 letters from the `typo` level on (raw is untouched), which takes that
  level from 12.14 % to 8.95 %.
- **Digits**: the real weakness on POPP. 81.5 % of the 852 numbers are read exactly, but only 68.6 %
  of the 328 five-digit codes, either with one wrong digit (`22408` -> `22108`) or left out when the code
  shares its cell with a name. Many are struck through or overlap the next row. On RIMES: 99.4 % of 156.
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
  Fix the convention for dots and dashes by post-processing the labels, not through the prompt.
- Do not trust its numbers on tables without a check: almost one five-digit code in three is wrong or missing.
- Drop or fix the 9 RIMES lines, and look for the same shift in train and validation.

Cost: 1,207 new lines in under 4 minutes with 5 calls in parallel; API-equivalent $42.2,
about $35 per 1,000 lines (covered by the subscription).

## Can the teacher do better on POPP? Effort, prompt, batch and image size

First 150 lines of POPP **validation**, so that nothing is tuned on the test set. `numbers`: share of
the 261 numbers read exactly; `5-digit`: the same for the 92 five-digit codes. Time is the call
time per line, without parallelism.

| Prompt | Lines per call | Effort | CER raw | CER typo | CER nopunct | numbers | 5-digit | digit CER | s/line | output tokens/line | API $ / 150 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 | 25 | default | 11.08 | 7.43 | 5.61 | 82.8 % | 70.7 % | 12.87 | 0.8 | 116 | 5.13 |
| v1 | 25 | low | 10.97 | 7.48 | 5.56 | 80.8 % | 67.4 % | 13.50 | 0.9 | 116 | 5.13 |
| v1 | 25 | medium | 11.69 | 8.08 | 6.31 | 80.8 % | 67.4 % | 15.40 | 0.8 | 116 | 5.13 |
| v1 | 25 | high | 11.28 | 7.72 | 5.89 | 80.8 % | 68.5 % | 13.92 | 0.8 | 116 | 5.13 |
| v1 | 25 | xhigh | 11.24 | 7.74 | 5.87 | 81.2 % | 67.4 % | 13.71 | 1.4 | 177 | 5.31 |
| **v1** | 25 | **max** | 10.97 | 7.35 | 5.25 | **86.2 %** | **76.1 %** | **8.54** | 14.4 | 1,677 | 12.32 |
| v2 | 25 | default | 11.64 | 7.97 | 5.87 | 79.7 % | 64.1 % | 14.14 | 0.9 | 116 | 5.13 |
| v2 | 25 | low | 11.42 | 7.83 | 6.05 | 81.6 % | 69.6 % | 13.40 | 0.9 | 116 | 5.13 |
| v2 | 25 | medium | 11.31 | 7.63 | 5.68 | 81.6 % | 66.3 % | 13.82 | 0.9 | 116 | 5.13 |
| v2 | 25 | high | 11.59 | 7.99 | 6.01 | 82.4 % | 68.5 % | 12.13 | 0.9 | 126 | 5.16 |
| v2 | 25 | xhigh | 11.04 | 7.57 | 5.57 | 84.3 % | 73.9 % | 10.97 | 2.0 | 237 | 5.49 |
| v2 | 25 | max | 10.70 | 7.15 | 5.26 | 86.2 % | 76.1 % | 8.65 | 13.8 | 1,593 | 12.67 |
| v2 | 5 | default | 12.20 | 8.68 | 6.76 | 79.7 % | 65.2 % | 14.35 | 1.3 | 128 | 22.01 |
| v2, images x2 | 25 | default | 11.48 | 7.90 | 6.01 | 80.8 % | 67.4 % | 13.71 | 0.9 | 124 | 5.61 |

- **Effort changes nothing from low to high**: the output is the transcription alone (116 tokens per
  line), so the four v1 runs without thinking are repeats and give the noise, 5.6 to 6.3 % nopunct CER.
  xhigh thinks a little; only max really does.
- **max helps on digits only.** v1 max minus v1 default, paired bootstrap: digit CER -4.3 points
  [-8.3, -0.3]; raw CER -0.1 [-1.0, +0.7] and nopunct CER -0.4 [-1.2, +0.5], not significant. Part of the
  gain is codes the default run leaves out. It also writes more numbers that are not in the ground truth
  (27 against 13).
- **The digit-focused prompt (v2) does not help**: raw CER +0.6 points [+0.1, +1.1] against v1 at default
  effort, no difference at max.
- 5 lines per call is worse (nopunct CER +0.9 against v2 with 25, one run) and 4 times dearer; images
  enlarged twice change nothing.

These are single runs and many comparisons: only the differences well beyond the noise count.

### Claude Fable 5.2 instead of Opus 5.5

`claude-fable-5-2`, same 150 validation lines, prompt v1, 25 lines per call.

| Effort | CER raw | CER typo | CER nopunct | numbers | 5-digit | digit CER | s/line | output tokens/line | API $ / 150 lines |
|---|---|---|---|---|---|---|---|---|---|
| default | 13.29 | 9.73 | 7.73 | 75.5 % | 53.3 % | 16.56 | 1.0 | 116 | 10.14 |
| low | 13.00 | 9.55 | 7.71 | 75.5 % | 52.2 % | 16.14 | 1.0 | 116 | 10.21 |
| medium | 13.75 | 10.33 | 8.12 | 74.3 % | 46.7 % | 17.51 | 1.0 | 116 | 10.17 |
| high | 12.91 | 9.33 | 7.55 | 75.1 % | 50.0 % | 16.35 | 1.5 | 171 | 10.50 |
| xhigh | 13.17 | 9.53 | 7.73 | 74.7 % | 48.9 % | 16.67 | 1.8 | 198 | 10.71 |
| max | 13.33 | 9.82 | 8.24 | 73.2 % | 41.3 % | 20.15 | 22.0 | 2,055 | 27.09 |

Fable 5.2 is worse than Opus 5.5 at every effort level: raw CER +1.6 to +2.4 points, nopunct CER +1.7
to +3.0, every paired interval excluding zero (default: raw +2.2 [+1.1, +3.5], nopunct +2.1 [+1.0, +3.4]).
It is weaker on words as well as on numbers, costs about twice as much, and max effort does not
help it (nopunct +0.5 [-0.6, +1.6] against its own default). At max, 2 of the 6 calls hit the 900 s timeout and were
retried; the time and cost above leave out the failed attempts. Measured on POPP only, not on RIMES.

Fable swaps a word for another real word about twice as often as Opus (12.6 against 6.2 words of 4+
letters per run, mean of the five runs below max; difference [2.2, 11.2]; "real" = present in the POPP
train text): `Seine` -> `paris`, `bureau` -> `livreur`. It does not add more words. This is only part of the gap:
about three quarters of its misread words are not real words. Compared on lowercase text without accents.

### Claude Sonnet 5.5 and Haiku 5.5

Same lines, prompt v1, 25 lines per call, no failed call.

| Model | Effort | CER raw | CER typo | CER nopunct | numbers | 5-digit | digit CER | s/line | output tokens/line | API $ / 150 lines |
|---|---|---|---|---|---|---|---|---|---|---|
| Sonnet 5.5 | default | 17.74 | 14.24 | 11.44 | 71.3 % | 42.4 % | 22.26 | 0.7 | 117 | 2.57 |
| | low | 17.83 | 14.18 | 11.11 | 69.3 % | 41.3 % | 19.62 | 0.7 | 117 | 2.53 |
| | medium | 17.23 | 13.76 | 11.08 | 69.3 % | 38.0 % | 21.62 | 0.7 | 117 | 2.53 |
| | high | 17.90 | 14.36 | 11.73 | 68.6 % | 40.2 % | 20.25 | 0.9 | 154 | 2.64 |
| | xhigh | 16.78 | 13.36 | 11.08 | 71.3 % | 43.5 % | 20.99 | 1.3 | 201 | 2.68 |
| | max | 15.69 | 12.17 | 9.36 | 70.1 % | 40.2 % | 18.35 | 31.0 | 4,214 | 10.41 |
| Haiku 5.5 | default | 25.37 | 22.63 | 19.58 | 57.5 % | 27.2 % | 31.43 | 1.4 | 304 | 0.60 |
| | low | 25.69 | 22.86 | 18.74 | 57.9 % | 29.3 % | 32.17 | 1.3 | 286 | 0.50 |
| | medium | 25.06 | 22.32 | 18.97 | 57.5 % | 26.1 % | 32.91 | 1.4 | 331 | 0.63 |
| | high | 26.91 | 23.93 | 19.12 | 58.2 % | 25.0 % | 32.70 | 2.5 | 538 | 0.67 |
| | xhigh | 28.38 | 24.77 | 18.81 | 58.2 % | 28.3 % | 34.07 | 4.1 | 852 | 0.92 |
| | max | 25.30 | 21.66 | 17.57 | 55.9 % | 26.1 % | 31.75 | 10.9 | 2,485 | 1.86 |

Order at every effort level: Opus 5.5, Fable 5.2, Sonnet 5.5, Haiku 5.5. Against Opus at the same effort, raw CER
is +4.7 to +6.9 points for Sonnet and +13.4 to +17.1 for Haiku, every interval excluding zero. Max effort
helps Sonnet (raw CER -2.1 points [-3.1, -1.0] against its default), but it stays behind Opus at default
effort, for twice the API price and about 40 times the call time. Haiku gains nothing on the raw CER.

**Recommendation** (21 December): freeze `claude-opus-5-5`, prompt v1, 25 lines per call, default effort, which is what
the test sets above were annotated with. Superseded on the 22nd by `claude-opus-5-6` with the same settings
(see the top of this report). Use max only if the new collection is made of tables whose
numbers matter: for 5,000 lines, about 20 h of call time instead of 1 h 10 (divided by `--jobs`), and
2.4 times the tokens' price.

See also [teacher-doubt.md](teacher-doubt.md) (does the teacher flag its own errors?) and
[teacher-other-models.md](teacher-other-models.md) (Gemini and Mistral). Gemini 4 Carbon low came
second; a blind human judgement found no winner between the two, and Opus (very probably 5.6) was frozen,
as `claude-opus-5-6` (see [teacher-variance.md](teacher-variance.md)).
