# Experimental log (SYNTHETIC TEST FIXTURE — all numbers invented for a pipeline test)

## Setup
- Base model: Qwen3-4B, bf16, single GPU.
- Methods: LoRA (r=16, alpha=32) vs RoLoRA (r=16, alpha=32, k=8 projection).
- Optimizer: AdamW, lr 2e-4, cosine schedule, 3 epochs, batch 16, 3 seeds (0, 1, 2).
- Tasks: MATH-S (1,000 train / 200 test, math reasoning) and STYLE-S (800 train / 200 test, style transfer).

## Results

### MATH-S accuracy (%)
| method | seed 0 | seed 1 | seed 2 | mean |
|---|---|---|---|---|
| LoRA | 61.5 | 62.0 | 60.8 | 61.4 |
| RoLoRA | 62.1 | 62.4 | 61.9 | 62.1 |

### STYLE-S accuracy (%)
| method | seed 0 | seed 1 | seed 2 | mean |
|---|---|---|---|---|
| LoRA | 70.2 | 71.0 | 69.5 | 70.2 |
| RoLoRA | 74.8 | 75.3 | 74.1 | 74.7 |

### Training time (minutes, 3 epochs)
| method | mean |
|---|---|
| LoRA | 41 |
| RoLoRA | 44 |

## Observations
- RoLoRA beats LoRA by +4.5 points on STYLE-S and +0.7 on MATH-S, matching
  the hypothesis that the gain concentrates where task signal is outside
  the dominant base subspace.
- Projection overhead is small: +3 minutes (+7%) per run; the thin SVD is
  cached after the first step.
- Ablation (k in {0, 4, 8, 16}) on STYLE-S seed 0: k=0 gives 70.2 (plain
  LoRA), k=4 gives 73.0, k=8 gives 74.8, k=16 gives 73.9. k=8 is best.
- Failure case: on a small memorization probe (50 factual QA pairs),
  RoLoRA scores 31.0 vs LoRA 38.0, consistent with the projection removing
  directions the base model uses for factual recall.
