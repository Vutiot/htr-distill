# Teacher run-to-run variance, and the "review only doubtful disagreements" rule, 2026-12-22

POPP validation, first 150 lines. Claude models through `claude -p` at the CLI's default effort, Gemini 4
Carbon low through OpenRouter. Words are compared at the `nopunct` level. Script: `scripts/teacher_variance.py`;
numbers in `popp_validation_doubt/variance.json` (Opus run of the 21st against the two Carbon runs).

**Outcome**: the teacher is frozen as **Opus 5.6** (`claude-opus-5-6`) through Claude Code, default effort,
prompt v1, 25 lines per call, the defaults of `scripts/teacher_annotate.py`; Gemini 4 Carbon low is the second
reader. The runs labelled "Opus 5.5 through Claude Code" on 21 December were very probably read by Opus 5.6:
their file names and `model` fields say `claude-opus-5-5`, and are kept as they are.

The outputs of the Opus 5.5 runs made on 22 December (`popp_validation_doubt/opus-5-5-default-run{2,3}.*`
and `popp_validation/recheck-2026-12-22/`) were removed from the branch; they are in commit `134c2cc`.
Their numbers are kept below.

> **Fun fact.** The author was beta-testing Opus 5.6 at the time. That is probably why the Claude Code runs
> labelled Opus 5.5 on 21 December read like Opus 5.6: comparing the runs with each other showed it before
> anyone knew the reason. Probable, not proven.

## Opus 5.5 got worse between 21 and 22 December

| Run | Date | CER raw | CER nopunct |
|---|---|---:|---:|
| Opus, run 1 | 2026-12-21 | 11.57 | 5.96 |
| Opus, run 2 | 2026-12-22 | 14.05 | 9.14 |
| Opus, run 3 | 2026-12-22 | 14.22 | 9.12 |
| Carbon low, run 1 | 2026-12-22 | 11.80 | 6.05 |
| Carbon low, run 2 | 2026-12-22 | 12.46 | 5.68 |

The same drop shows with the frozen setup (prompt v1, 25 lines per call), on the first 50 lines
(`popp_validation/recheck-2026-12-22/`), CER nopunct:

| Effort | 2026-12-21 | 2026-12-22 |
|---|---:|---:|
| default | 5.40 | 8.89 |
| low | 5.83 | 10.47 |
| high | 5.78 | 9.54 |

On 21 December a dozen Opus runs (prompts v1 and v2, every effort) all fell between 5.2 and 6.3 nopunct
on 150 lines. On 22 December, every one of five runs is between 8.9 and 10.5. Unchanged between the two
days: the images (files dated 21 December, sizes as in `gt.jsonl`), the prompts (same hashes), Claude Code
2.1.353, user settings (not loaded: `--setting-sources ""`), and the model Claude Code reports serving
(`claude-opus-5-5`; `teacher_annotate.py` already compared it with the requested name and warns on a
mismatch, but did not record it). Changed: output tokens per line (116 on the 21st at default, low and high; 134 to 190 on
the 22nd). The two new runs make the same mistakes as each other ("Cocquart Fanny", "Cuisinier"),
so this is a change in what is served, not noise.

The new Claude Code runs look like the Opus 5.5 run made **through OpenRouter on 21 December**
(`popp_validation_openrouter/opus-5-5-default.first150.jsonl`, prompt v1): CER nopunct 9.52 against 9.12 and
9.14, and the same mistakes (validation_00017 "Cocquart Fanny 96 Paris … 15358" in all three, where the
Claude Code runs of the 21st read "Cocquart Maurice 96 Seine … 16352"). Character distance between runs,
nopunct, in % of the first run's characters:

| Pair | Distance | Identical lines |
|---|---:|---:|
| Claude Code 21st, v1 – Claude Code 21st, v1-doubt | 1.7 | 100 / 150 |
| Claude Code 21st – OpenRouter 21st | 8.2–8.3 | 37–39 |
| Claude Code 21st – Claude Code 22nd | 7.5–7.7 | 39–42 |
| OpenRouter 21st – Claude Code 22nd | 5.6–5.9 | 51–57 |
| Claude Code 22nd, run 2 – run 3 | 4.3 | 59 |

So on 22 December Claude Code gives what the API gave on the 21st. The 3.8-point gain credited to the
Claude Code harness in [teacher-other-models.md](teacher-other-models.md) (Opus, OpenRouter − Claude Code:
+3.81 raw CER) is **no longer established**: on the 21st, Claude Code may have been served or fed something
different. The cause is unknown.

## Opus 5.6 reads like "Opus 5.5 through Claude Code" did on 21 December

Same setup (prompt v1, 25 lines per call, default effort, `claude -p` on the subscription), 22 December.
The CLI prints `unrecognized_model` for `claude-opus-5-6` but the answer reports `claude-opus-5-6` as served.

| Run | Lines | CER raw | CER nopunct | Numbers exact | 5-digit exact | Output tokens/line |
|---|---:|---:|---:|---:|---:|---:|
| Opus 5.5, Claude Code, 21/12 | 150 | 11.08 | 5.61 | 82.8 % | 70.7 % | 116 |
| Opus 5.5, OpenRouter, 21/12 | 150 | 14.89 | 9.52 | 73.2 % | 43.5 % | – |
| Opus 5.5, Claude Code, 22/12, v1-doubt run 2 | 150 | 14.05 | 9.14 | 74.3 % | 47.8 % | 190 |
| Opus 5.5, Claude Code, 22/12, v1-doubt run 3 | 150 | 14.22 | 9.12 | 72.8 % | 45.7 % | 193 |
| **Opus 5.6**, Claude Code, 22/12, run 1 | 150 | 11.13 | 5.59 | 80.5 % | 66.3 % | 116 |
| **Opus 5.6**, Claude Code, 22/12, run 2 | 150 | 11.44 | 5.89 | 80.1 % | 66.3 % | 116 |
| Carbon low, OpenRouter, 21/12 | 150 | 12.28 | 6.45 | 77.8 % | 58.7 % | – |
| Carbon low, OpenRouter, 22/12, v1-doubt run 1 | 150 | 11.80 | 6.05 | 81.2 % | 65.2 % | – |
| Carbon low, OpenRouter, 22/12, v1-doubt run 2 | 150 | 12.46 | 5.68 | 82.0 % | 66.3 % | – |

First 50 lines, prompt v1:

| Run | CER raw | CER nopunct | Numbers exact | 5-digit exact |
|---|---:|---:|---:|---:|
| Opus 5.5, Claude Code, 21/12 | 11.64 | 5.40 | 80.9 % | 75.0 % |
| Opus 5.5, Claude Code, 22/12, check 1 | 14.29 | 8.89 | 70.8 % | 46.4 % |
| Opus 5.5, Claude Code, 22/12, check 2 (about 12:00 UTC) | 16.46 | 11.34 | 67.4 % | 39.3 % |
| Opus 5.6, run 1 / run 2 | 11.86 / 11.97 | 5.73 / 5.78 | 78.7 / 77.5 % | 71.4 / 67.9 % |
| Carbon low, 21/12 | 13.10 | 5.78 | 78.7 % | 64.3 % |

Distance between readings (nopunct, % of characters; identical lines out of 150):

| Pair | Distance | Identical lines |
|---|---:|---:|
| Opus 5.6 run 1 – run 2 | 1.2 | 109 |
| Opus 5.5 Claude Code 21/12 (default, low) – Opus 5.6 runs | 1.2–1.6 | 103–110 |
| Opus 5.5 Claude Code 21/12, default – low | 1.5 | 107 |
| Opus 5.6 runs – Opus 5.5 OpenRouter 21/12 or Claude Code 22/12 | 7.4–8.2 | 36–39 |

The runs labelled "Opus 5.5 through Claude Code" on 21 December are as close to Opus 5.6 as two runs of
one model, with the same speed (0.8 s/line) and the same 116 output tokens per line; genuine Opus 5.5
(through the API on the 21st, through Claude Code on the 22nd) forms another group. The likeliest
explanation is that on 21 December Claude Code was served Opus 5.6, or a model that reads like it, under the
`claude-opus-5-5` name. This is an inference from the outputs: the reported model name was not recorded on the 21st.
Opus 5.6 and Carbon low are then close: on 150 lines Opus 5.6 is 0.3 to 1.2 points better in raw CER and level
to slightly better in nopunct CER.

**Consequence**: the frozen teacher is Opus 5.6, called by its exact id; `teacher_annotate.py` warns if
Claude Code reports another model. Record the date of each annotation run.

## Opus 5.6: run-to-run variance (22 December)

Three runs with prompt v1 (`popp_validation/teacher-opus-5-6-v1-b25-run{1,2,3}`) and two with `v1-doubt`
(`popp_validation_doubt/opus-5-6-default-run{1,2}`), 150 lines each, subscription.

| Run | CER raw | CER nopunct | Numbers exact | 5-digit exact |
|---|---:|---:|---:|---:|
| v1, run 1 | 11.13 | 5.59 | 80.5 % | 66.3 % |
| v1, run 2 | 11.44 | 5.89 | 80.1 % | 66.3 % |
| v1, run 3 | 11.19 | 5.74 | 80.5 % | 66.3 % |
| v1-doubt, run 1 | 11.60 | 6.14 | | |
| v1-doubt, run 2 | 11.55 | 6.14 | | |
| v1-doubt, 21/12 (labelled Opus 5.5) | 11.57 | 5.96 | | |

| Pair | Lines that change | Words that change |
|---|---:|---:|
| Opus 5.6, v1, any two of the three runs | 25–28 % | 3.8–5.0 % |
| Opus 5.6, v1-doubt, run 1 – run 2 | 31.3 % | 4.6 % |
| Opus 5.6 v1-doubt runs – the 21/12 v1-doubt run | 29–31 % | 4.2–4.4 % |
| Carbon low, run 1 – run 2 | 30.7 % | 4.3 % |
| Opus 5.6 (any v1-doubt run) – Carbon low | 53–59 % | 9.5–10.1 % |

The raw CER moves by 0.3 point between runs, the nopunct CER by 0.3, the share of exact numbers by 0.4.
Opus 5.6 and Carbon low are equally stable. The 21 December run labelled Opus 5.5 is as close to the Opus 5.6
runs as they are to each other.

Doubtful words, Opus 5.6 `v1-doubt` (same measures as [teacher-doubt.md](teacher-doubt.md)): silent errors
5.7 % and 5.5 % of the words, recall 66 % and 65 %, precision 42 % and 41 %, against 5.3 %, 67 % and 42 %
for the 21 December run. The rule below gives the same answer with the Opus 5.6 runs: it saves 6 to 12 % of
the disputed words (7 to 14 words) and misses 2 to 7 more errors.

## Variance between runs of the same model

Share of lines and of words that change between two runs (nopunct):

| Pair | Lines | Words |
|---|---:|---:|
| Carbon low run 1 – run 2 (same day) | 30.7 % | 4.3 % |
| Opus, two efforts on 21 December (v1, low – medium, low – high, medium – high, default – low) | 24–31 % | 3.4–4.4 % |
| Opus run 2 – run 3 (22 December) | 60.7 % | 11.0 % |
| Opus run 1 (21st) – runs 2, 3 (22nd) | 72–74 % | 17–18 % |
| Opus run 1 – Carbon low runs | 55–56 % | 9.8 % |

On a normal day both models change about a third of the lines and 4 % of the words from one run to the
next: a quarter of the Opus–Carbon disagreement, which is about 10 % of the words, is noise that a
second run of the same model would produce too. The CER does not move much (Carbon 5.68 and 6.05).

## Review only the disagreements that someone flags as doubtful

Opus is the annotation; a word is *disputed* when Carbon's line has no matching word. Rule: send a
disputed word to human review only if Opus flagged it, or Carbon flagged the word it put in its place.

| Pair | Opus word errors | Disputed words | of which errors | Kept by the rule | of which errors | Words saved | Errors no longer reviewed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opus run 1 – Carbon run 1 | 173 | 121 | 77 | 111 | 73 | 10 (8 %) | 4 |
| Opus run 1 – Carbon run 2 | 173 | 121 | 74 | 105 | 71 | 16 (13 %) | 3 |
| Opus runs 2, 3 – Carbon runs 1, 2 (22nd) | 234–238 | 180–190 | 145–157 | 143–155 | 118–128 | 33–39 (18–21 %) | 27–29 |

With the normal Opus run, the rule saves 8 to 13 % of the disputed words and misses 3 or 4 more errors;
a quarter of the words it drops are errors. Both models flag too much for the rule to bite: Carbon flags
words on 122 of 150 lines, Opus on 130. With the degraded Opus runs it saves a fifth of the review but
drops an error with three words in four. Not worth it: review every disputed word.

Missing words (in the ground truth, absent from Opus's line: 21 per run on the 21st) cannot be found by
reviewing Opus's words.

## Cost

Carbon low, `v1-doubt`: about $0.49 per 150 lines and run, $1 for the two (plus a few cents for a first
attempt stopped to lower the cap). Opus runs: subscription.
