# Poissy town hall papers, 1869-1888

The new, unannotated corpus of step 3. Letters, minutes, bills and a long building account kept by the painter
Ernest Meissonier, mayor of Poissy. Many hands.

- **Source**: INHA digital library, item 2735, "Documents relatifs à la ville de Poissy dont Meissonier était maire
  (1869-1888)", call number BCMN Ms 424. 399 images, IIIF manifest:
  <https://bibliotheque-numerique.inha.fr/iiif/2735/manifest>. Page `NNN` is canvas `NNN` counted from 0. The server
  refuses fast downloads: one image every 2 seconds works.
- **Segmentation**: kraken 7.3, default baseline model (`kraken -i page.jpg page.json segment -bl`), then
  `scripts/extract_lines.py`. Lines shorter than 8 % of the image width are dropped (folio numbers, stamps, amounts
  in the margin), and so is the library's credit line.
- **Pilot** (`pilot/`): 50 lines, one per page, from the first 50 handwritten pages of a random page order
  (`page-order.txt`, seed 1869). Four draws were replaced by another line of the same page: two printed
  lines, one credit line, one modern pencil note by an archivist. `gt.jsonl` holds the
  text checked by hand for 49 lines; the 50th is illegible.
- The building account (roughly pages 026 to 153) is one hand and about a third of the pages, so more than a third of the
  lines. Keep this in mind when drawing the training and test sets.

## Test and training sets

`scripts/draw_splits.py` (seed 1869) draws both from the 11,724 lines of the 307 pages that are left after
`excluded-pages.txt`:

- **Test** (`test/`, `test-ids.txt`): 207 lines from 46 pages, 40 of them from the building account. 220 were drawn;
  13 were dropped after looking at the images, before any reading (`test-rejected.txt`: printed letterheads,
  pencil notes by the archivists, signatures, bad cuts).
- **Training** (`train-ids.txt`): 5,000 lines from 260 other pages, 20 % from the building account. The first 200 and
  1,000 ids are the smaller training sizes. These lines were not looked at one by one: some are printed or pencil notes.
- Pages are separate, hands are not: the same person may have written a test page and a training page. The test
  measures reading more of the same fonds, not reading an unknown hand.

To rebuild the training images:

```bash
python scripts/download_pages.py --exclude corpus/poissy/excluded-pages.txt --out data/poissy_pages
mkdir -p data/poissy_seg && tar xzf corpus/poissy/segmentation.tar.gz -C data/poissy_seg
python scripts/extract_lines.py --pages data/poissy_pages --seg data/poissy_seg/seg \
    --ids corpus/poissy/train-ids.txt --out data/poissy_train
```

## Pilot results

49 lines, 1,564 characters, in %, with 95 % bootstrap intervals over lines. The main figure is the WER without case
or punctuation (`nopunct` level); the raw CER is there for comparison with published results. The checker started from
the readings of Opus and Carbon, so errors shared by both may be missed and the teacher rates are probably a little low.

| Reader | WER nopunct | CER nopunct | CER raw |
|---|---|---|---|
| Opus 5.6, run 1 | 4.3 [1.6, 7.6] | 1.8 [0.5, 3.9] | 2.4 [1.0, 4.7] |
| Opus 5.6, run 2 | 5.9 [2.7, 9.6] | 1.9 [0.8, 3.5] | 2.6 [1.3, 4.3] |
| Gemini 4 Carbon low | 6.6 [2.9, 11.0] | 2.3 [0.8, 4.3] | 2.6 [1.1, 4.7] |
| pylaia-rimes, not trained on Poissy (whitened) | 78.7 [71.5, 86.0] | 44.9 [38.8, 51.4] | 46.5 [40.6, 52.9] |

Whitened: `scripts/whiten_lines.py` turns the paper white, as in RIMES. On the original images this PyLaia writes almost
nothing (raw CER 97.8).

## Test results

202 lines, 1,213 words, 6,159 characters, in %, same metrics as the pilot.

| Reader | WER nopunct | CER nopunct |
|---|---|---|
| Opus 5.6 | 4.8 [3.4, 6.4] | 1.6 [1.1, 2.2] |
| Gemini 4 Carbon low | 5.7 [4.1, 7.6] | 2.6 [1.7, 3.7] |

The gap between the two is within the noise (paired bootstrap, p = 0.33). Opus makes more errors on the building account
(WER 7.8, 40 lines) than on the letters and minutes (4.0, 162 lines).

How `test/gt.jsonl` was made:

- The checker chose between the two readings, shown without names, or typed another text. Case, hyphens, punctuation and
  spaces were not checked, so do not report raw CER on this set.
- 5 of the 207 lines have a `status` and are not scored: one illegible, four whose image cuts a word (`cut`).
- With the answers exactly as typed (206 lines, before dropping the four cut lines and fixing the slip below), the WER
  would be 5.8 for Opus and 6.6 for Carbon.
- When a price is struck out and corrected in red, the text holds the corrected value.
- One slip was fixed afterwards against the image: `poissy_212_025`, "Juin 1843 qui exige que la lecture".
- On the 135 scored lines where both readings agree, no error was found. On POPP about 5 % of the agreed words were
  wrong, so some shared errors were probably missed and both rates are probably a little low.

```bash
python -m htr_distill.evaluate corpus/poissy/test/gt.jsonl results/poissy_test/teacher-opus-5-6-v1-b25.jsonl
```
