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

## Pilot results

49 lines, 1,564 characters, in %, with 95 % bootstrap intervals over lines. The main figure is the WER without case
or punctuation (`nopunct` level); the raw CER is there for comparison with published results. The checker started from
the readings of Opus and Carbon, so errors shared by both may be missed and the teacher rates are probably a little low.

| Reader | WER nopunct | CER nopunct | CER raw |
|---|---|---|---|
| Opus 5.6, run 1 | 4.3 [1.6, 7.6] | 1.8 [0.5, 3.9] | 2.4 [1.0, 4.7] |
| Opus 5.6, run 2 | 5.9 [2.7, 9.6] | 1.9 [0.8, 3.5] | 2.6 [1.3, 4.3] |
| Gemini 4 Carbon low | 6.6 [2.9, 11.0] | 2.3 [0.8, 4.3] | 2.6 [1.1, 4.7] |
| pylaia-rimes, not trained on Poissy | 100.0 | 97.3 | 97.8 |
| same, paper whitened (`scripts/whiten_lines.py`) | 78.7 [71.5, 86.0] | 44.9 [38.8, 51.4] | 46.5 [40.6, 52.9] |
