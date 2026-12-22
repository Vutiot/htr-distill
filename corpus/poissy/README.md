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

49 lines, 1,564 characters. CER in %, 95 % bootstrap interval over lines. The checker started from the readings of
Opus and Carbon, so errors shared by both may be missed and the teacher CERs are probably a little low.

| Reader | raw | nopunct |
|---|---|---|
| Opus 5.6, run 1 | 2.6 [1.1, 4.9] | 2.0 |
| Opus 5.6, run 2 | 2.7 [1.4, 4.5] | 2.1 |
| Gemini 4 Carbon low | 2.8 [1.2, 4.9] | 2.5 |
| pylaia-rimes, not trained on Poissy | 97.8 | 97.3 |
| same, paper whitened (`scripts/whiten_lines.py`) | 46.5 | 44.9 |
