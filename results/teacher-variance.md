# Teacher run-to-run variance, and the "review only doubtful disagreements" rule, 2026-12-22

POPP validation, first 150 lines, prompt `v1-doubt` (the teacher also lists the words it is unsure of).
Opus 5.5 through `claude -p` at the CLI's default effort, Gemini 4 Carbon low through OpenRouter. Words are
compared at the `nopunct` level. Script: `scripts/teacher_variance.py`; numbers in
`popp_validation_doubt/variance.json`.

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
(`claude-opus-5-5`). Changed: output tokens per line (116 on the 21st at default, low and high; 134 to 190 on
the 22nd). The two new runs make the same mistakes as each other ("Cocquart Fanny", "Cuisinier"),
so this is a change in what is served, not noise. Not yet known: whether it comes from the model behind the
API or from how Claude Code passes the images. Running Opus through OpenRouter on the same 50 lines would tell.

**Consequence for the frozen teacher**: until this is understood, check every annotation run against a
few lines with ground truth before using it, and record the date of each run.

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
