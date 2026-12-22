# Other teachers on POPP: Gemini and Mistral, direct and in their own CLI. 2026-12-21

Same first 150 lines of POPP validation as [teacher-calibration.md](teacher-calibration.md), prompt v1, 25 lines
per call unless stated. Three routes: `openrouter` (one request holding all the images), and two agent CLIs that open the
images one by one with their own instructions around the prompt: Antigravity 1.6.1 (Gemini, API key) and
Mistral Vibe 3.2.7 (Mistral, OpenRouter as endpoint). CER in %. Cost: OpenRouter's bill, Vibe's own count, or list
prices times tokens (Antigravity). Failed calls are not in the cost.

| Model | Route | Effort | lines | CER raw | CER typo | CER nopunct | numbers | 5-digit | cost $ |
|---|---|---|---|---|---|---|---|---|---|
| **Opus 5.5** (reference) | Claude Code | default | 150 | **11.08** | 7.43 | 5.61 | 82.8 % | 70.7 % | subscription |
| Opus 5.5 | openrouter | default (high) | 150 | 14.89 | 11.55 | 9.52 | 73.2 % | 43.5 % | 0.33 |
| **Gemini 4 Carbon** | openrouter | low | 150 | **12.28** | 8.66 | 6.45 | 77.8 % | 58.7 % | 0.72 |
| | openrouter | default (medium) | 150 | 12.55 | 8.79 | 6.09 | 80.5 % | 62.0 % | 0.87 |
| | openrouter, 5 per call | low | 150 | 12.89 | 9.42 | 6.67 | 78.9 % | 59.8 % | 0.77 |
| | Antigravity | low | 150 | 12.48 | 8.83 | 6.25 | 78.9 % | 60.9 % | 1.30 |
| | Antigravity | medium | 75 | 15.00 | 11.22 | 9.26 | 73.1 % | 51.2 % | 6.13 |
| Gemini Helium | openrouter | default (medium) | 150 | 14.76 | 11.02 | 7.38 | 80.1 % | 65.2 % | 2.60 |
| Gemini 4 Neon | openrouter | default | 100 | 15.34 | 11.60 | 8.23 | 70.9 % | 46.6 % | 3.37 |
| | Antigravity | medium | 75 | 17.92 | 14.24 | 12.67 | 59.2 % | 9.8 % | 2.32 |
| Mistral Large 4 | openrouter | default (high) | 150 | 28.33 | 24.59 | 18.33 | 60.2 % | 21.7 % | 0.29 |
| | Vibe | high | 150 | 25.20 | 21.52 | 17.66 | 59.8 % | 22.8 % | 0.39 |
| Mistral 5 Flash | openrouter | low | 150 | 24.42 | 21.61 | 19.19 | 59.8 % | 23.9 % | 0.03 |
| | openrouter | high | 150 | 24.50 | 21.48 | 18.39 | 53.6 % | 23.9 % | 0.07 |
| | openrouter | max | 150 | 25.20 | 21.95 | 18.28 | 56.3 % | 20.7 % | 0.10 |
| | Vibe | low | 150 | 25.20 | 22.08 | 19.58 | 58.6 % | 23.9 % | 0.05 |
| | Vibe | high | 125 | 24.45 | 21.39 | 18.83 | 60.9 % | 22.8 % | 0.06 |
| | Vibe | max | 125 | 25.11 | 21.75 | 18.71 | 60.6 % | 27.6 % | 0.04 |

Rows with fewer than 150 lines stopped at the spending cap (Gemini) or lost one batch to the time limit
(Mistral 5 Flash in Vibe), and cannot be read against the others: the
first 75 lines are harder. On those 75, Carbon low gets 13.5 (openrouter) and 13.8 (Antigravity) against
15.0 for Carbon medium and 17.9 for Neon in Antigravity; on the first 100, Neon gets 15.3 against 12.3.

Paired differences in raw CER, 95 % interval:

| | points |
|---|---|
| Carbon low, openrouter - Opus, Claude Code | +1.20 [+0.16, +2.28] |
| Carbon low, Antigravity - Opus, Claude Code | +1.40 [+0.43, +2.41] |
| Carbon low - Opus, both on openrouter | -2.61 [-3.86, -1.40] |
| Opus, openrouter - Claude Code | +3.81 [+2.52, +5.18] |
| Carbon low, Antigravity - openrouter | +0.20 [-0.57, +1.01] |
| Mistral Large 4, Vibe - openrouter | -3.12 [-4.55, -1.73] |
| Mistral 5 Flash low, Vibe - openrouter | +0.78 [-1.38, +3.37] |

- Opus 5.5 through Claude Code stays first. Carbon low is a close second, at about $0.70 for 150 lines.
- *Update 2026-12-22: no longer established. On 22 December, Opus through Claude Code reads like Opus through OpenRouter did on the 21st; see [teacher-variance.md](teacher-variance.md).* The route matters as much as the model: Opus loses 3.8 points when it gets the 25 images in one request, and
  Mistral Large 4 gains 3.1 in Vibe. Carbon and Mistral 5 Flash do not care. One image at a time is the likely
  reason but was not isolated: the instructions around the prompt change too.
- More thinking does not help Carbon or Mistral 5 Flash, and it costs: Carbon medium in Antigravity wrote 3,700
  tokens per line. Carbon high on openrouter was stopped after 25 lines: answers cut by the output limit.
- Both Mistral models make about twice as many errors as Carbon, near Haiku 5.5.
- `--max-cost` is checked between batches and does not count failed calls, so a run can pass it by far
  (Carbon medium: $6.13 for a cap of $2).
- Gemini Helium is not offered by Antigravity with an API key.

**Shortlist**: Opus 5.5 through Claude Code (default effort) and Gemini 4 Carbon low. Opus was frozen after the
blind judgement below, as `claude-opus-5-6`: the Claude Code runs of 21 December labelled Opus 5.5 were very
probably read by Opus 5.6 (see [teacher-variance.md](teacher-variance.md)). Carbon low is the second reader.

## Blind human judgement, Opus 5.5 (Claude Code) against Gemini 4 Carbon low

The 82 of these 150 lines where the two readings differ beyond case, punctuation and spacing were judged
blind against the image, the two readings in random order (`popp_validation_judgement/`, 2026-12-22):
Opus better on 36, Carbon on 28, neither on 18. Sign test on the 64 decided lines: p = 0.38, so no
winner. The judge agreed with the POPP ground truth on 40 of the 56 lines where both took a side; the ground
truth itself has errors on some of these lines (95 % CI of the agreement: 59 to 82 %). The ground truth
favours Opus on 47 lines, Carbon on 26, with 9 ties. Of the 16 disagreements, read again on the image by Claude
(not a palaeographer): the judge's choice holds up on 5 (lines 29, 58, 62, 65, 134, where distance to the ground
truth hinges on marginal codes or punctuation; on 62 the code itself is uncertain), the ground truth looks wrong
on 1 (54: the name reads like "Arnoult" or "Arnould", not "Armantz"), 4 are debatable (25, 39, 125, 145) and the
ground truth looks right on 6 (2, 18, 28, 49, 89, 102). The Opus readings judged here are those of 21 December, very probably Opus 5.6. Opus stays the teacher: it is not worse, it flags its
doubts, and it runs on the subscription.
