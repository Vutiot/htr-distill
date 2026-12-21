# Quick literature check (21 Dec 2026)

Goal: check that no paper already answers *"can a small offline HTR model trained on a
frontier model's transcriptions read an unannotated fonds, and from how many lines?"*

Method: a few web searches (no systematic review). Conclusion: **no paper found that tests
exactly this setup** (frontier LLM/VLM teacher → small HTR student, PyLaia vs small VLM,
learning curve against teacher CER on a human-verified test set). The closest work is
listed below; to be re-checked before publishing.

## Closest work

| Work | What it does | Difference with this project |
|---|---|---|
| Teklia, [Qwen2.5-VL-7B DAI-CReTDHI](https://huggingface.co/Teklia/Qwen2.5-VL-7B-DAI-CReTDHI-RecordGold-ATR) (model card, 2025) | LoRA on French parish records: training on 30k *crowdsourced* (noisy) records before 8k gold ones beats gold only (9.2 vs 14.9 % CER). Also benchmarks Claude Opus 4.5 (20.2 % CER) and Gemini 3.0 Pro (16.3 %) zero-shot. | Noisy labels come from humans, not from a model. Useful prior: noisy labels at scale help. |
| [Resolution-Aware Knowledge Distillation for OCR with VLMs](https://assets-eu.researchsquare.com/files/rs-9689250/v1_covered_c933ea2e-f759-44ed-826b-cb8ae029682b.pdf) (Research Square preprint, 2026, not peer reviewed) | Qwen2.5-VL-7B teacher labels IAM for a small student; finds teacher label quality (driven by input resolution) is the bottleneck. | Open 7B teacher, modern English, no PyLaia baseline. To read in full. |
| [CHURRO](https://arxiv.org/abs/2509.19768) (EMNLP 2025) | 3B VLM for historical text recognition trained on 155 corpora; beats Gemini 2.5 Pro at 15× lower cost. | Trained on existing human transcriptions, not distilled. A candidate student or baseline. |
| [Unlocking the Archives](https://arxiv.org/abs/2411.03340) (2024) | Frontier LLMs transcribe historical English handwriting better than an older Transkribus PyLaia model, ~1,500× cheaper than humans. | LLM as final transcriber, not as teacher. |
| [Handwriting Recognition in Historical Documents with Multimodal LLM](https://arxiv.org/abs/2410.24034) (2024) | Gemini zero-shot worse than fine-tuned TrOCR / CRNN, especially outside English. | Zero-shot only. |
| [Reference-Based Post-OCR Processing with LLM](https://arxiv.org/abs/2410.13305) (2024) | LLM produces pseudo ground truth (by aligning OCR with reference texts) to train recognisers. | Needs an existing reference text. |
| [LLM Benchmarking for HTR on French Historical Death Records](https://www.researchgate.net/publication/416896159_LLM_Benchmarking_for_HTR_on_French_Historical_Death_Records) | Benchmark of multimodal LLMs on French civil registers. | Zero-shot benchmark; useful for choosing the new fonds and expected teacher CER. |
| [PyLaia + LMs](https://doi.org/10.1007/978-3-031-70549-6_23) (Tarride et al., ICDAR 2024) | Reference numbers for PyLaia on RIMES, POPP, Belfort. | Our PyLaia baseline. |

## Takeaways for the project

- The "student beats teacher with noisy labels" question looks open for HTR with a
  frontier-model teacher. The Teklia result (crowdsourced labels help) suggests the
  student may at least match a noisy teacher.
- Teacher quality depends on input resolution: keep lines at full resolution when sending
  them to Claude, and log the exact image size.
- CHURRO-3B is a natural extra zero-shot baseline (and possible student) if time allows.
