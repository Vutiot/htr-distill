# Small models trained on the teacher's readings of Poissy

Run on 2026-12-23 on one RTX 4090. Test set: 202 lines checked by hand, 1,213 words. WER and CER in %, without case and
punctuation, with 95 % bootstrap intervals over lines.

![Words wrong against training lines](poissy-curve.png)

| Training lines | Qwen3-VL-8B WER | Qwen CER | PyLaia WER | PyLaia CER |
|---:|---|---|---|---|
| 0 | 41.3 [36.1, 46.3] | 22.6 | 81.4 [78.1, 84.6] | 47.8 |
| 200 | 28.0 [24.1, 32.1] | 13.0 | 67.2 [63.8, 70.7] | 29.0 |
| 1,000 | 21.6 [18.2, 25.2] | 10.0 | 54.6 [51.2, 58.0] | 20.8 |
| 5,000 | 16.8 [14.0, 20.0] | 7.0 | 36.9 [33.3, 40.6] | 12.3 |
| Opus 5.6 (the teacher) | 4.8 [3.4, 6.4] | 1.6 | | |

- **Training data**: Opus 5.6's readings, never checked. A few lines are the library's credit line and were dropped, so the
  real sizes are 199, 998 and 4,991.
- **0 lines**: Qwen as downloaded; PyLaia trained on RIMES (Teklia's model).
- **Images**: Qwen reads the colour images. PyLaia reads whitened ones, as it learned on white paper. Whitening does not help
  Qwen: 43.6 [38.3, 48.9] without training.
- **PyLaia has no language model here.** Many of its wrong words miss by a letter or two, so one could help.

## Limits

- One training run per size: the intervals cover the choice of test lines, not the luck of a run.
- Opus's readings were the starting point of the check, so the test may lean slightly towards the teacher and its students.
- Test and training pages are different, but the same person may have written both.
- PyLaia stops on the 49 hand-checked pilot lines; Qwen runs a fixed number of epochs (12, 6 and 3).
- The building account is one hand: 40 of the 202 test lines. Qwen at 5,000 lines gets 18.0 there and 16.5 on the letters; PyLaia 31.2
  and 38.5.

Predictions: `poissy_test/`. Training logs: `poissy_students_runs/`. To run it again: [docs/runbook.md](../docs/runbook.md),
section C. Weights (712 MB) are not in the repository.
