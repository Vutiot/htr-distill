# Can the teacher say where it is unsure? 2026-12-21

A separate test from [teacher-calibration.md](teacher-calibration.md): prompt `v1-doubt` asks for the
transcription and the list of doubtful words of each line. First 150 lines of POPP validation, 25 lines
per call, through Claude Code. A *silent* error is a wrong word that was not flagged, so one that nobody
would go back to. Percentages are shares of the reference words, except flagged (share of the output words),
precision (flagged words that are wrong) and recall (errors that are flagged). Missing and extra words
count as errors, and a missing word is always silent. Words are compared at the `nopunct` level (no case, no
punctuation). Files: `popp_validation_doubt/`. The Opus runs (21 December) are labelled Opus 5.5 but were
very probably read by Opus 5.6 (see [teacher-variance.md](teacher-variance.md)).

| Model | Effort | CER raw | wrong words | **silent errors** | flagged | precision | recall | wrong names | silent, names |
|---|---|---|---|---|---|---|---|---|---|
| **Opus 5.5** | default | 11.57 | 16.0 | **5.3** | 24.9 | 42.3 | 67.0 | 10.1 | 3.0 |
| | high | 11.84 | 16.1 | 5.8 | 26.4 | 38.6 | 63.8 | 10.1 | 3.0 |
| | max | 11.09 | 15.6 | 8.2 | 15.9 | 44.3 | 47.1 | 9.7 | 4.5 |
| Fable 5.2 | default | 13.80 | 21.1 | 9.0 | 29.5 | 41.5 | 57.4 | 12.4 | 4.5 |
| | high | 13.00 | 20.9 | 8.6 | 28.6 | 42.9 | 58.7 | 12.7 | 6.0 |
| | max | 12.93 | 20.2 | 8.0 | 26.9 | 44.8 | 60.4 | 11.6 | 3.7 |

Paired differences in points, 95 % interval:

| | wrong words | silent errors | silent, names |
|---|---|---|---|
| Fable - Opus, default | +5.1 [+2.8, +7.6] | +3.7 [+2.1, +5.3] | +1.5 [-0.4, +3.7] |
| Fable - Opus, high | +4.8 [+2.5, +7.2] | +2.8 [+1.3, +4.3] | +3.0 [+0.7, +5.6] |
| Fable - Opus, max | +4.6 [+2.6, +6.6] | -0.2 [-2.0, +1.5] | -0.7 [-3.0, +1.2] |
| Opus max - default | -0.4 [-2.1, +1.4] | +3.0 [+1.4, +4.6] | +1.5 [-0.4, +3.6] |

- Opus at default effort leaves the fewest silent errors. Two errors in three are flagged.
- Max effort makes Opus surer of itself, not more accurate: it flags fewer words and misses more of its errors.
- Precision is about 40 %: more than half of the flagged words are right. At default effort Opus flags at
  least one word on 140 of the 150 lines, so the flags can point a reader at words, not select lines.
- The names are few (267 words): only the difference at high effort is beyond noise.
- The [Verso article](https://verso-genealogy.github.io/articles/en/models/) ranks Fable ahead of Opus on
  silent errors, on names in Russian records sent one per call. The order does not carry over to these lines.
