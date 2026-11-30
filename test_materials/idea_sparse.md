# Idea (SYNTHETIC TEST FIXTURE — all numbers below are invented for a pipeline test, not real results)

## Title
RoLoRA: Rank-Stabilized Low-Rank Adaptation by Orthogonal Gradient Projection

## Problem
Low-rank adaptation (LoRA) fine-tuning is cheap but unstable at high ranks:
adapter updates drift into directions already covered by the frozen base
weights, wasting capacity and sometimes degrading the base model on
unrelated tasks. We want a drop-in LoRA variant that keeps updates
near-orthogonal to the frozen weight subspace.

## Method
RoLoRA adds one projection step per optimizer update. Let W0 be a frozen
weight matrix and BA the low-rank update. Before applying the update we
project B onto the orthogonal complement of the top-k left singular vectors
of W0 (k = 8), i.e. B' = (I - U_k U_k^T) B. The projection costs one thin
SVD per layer, computed once and cached. Everything else (optimizer,
learning-rate schedule, rank r = 16, alpha = 32) matches standard LoRA.

## Why it might work
If most of the useful task signal lives outside the dominant base subspace,
the projection removes redundant directions without removing signal, so the
same rank budget covers more novel directions. If the signal lives inside
the dominant subspace, the method should match LoRA, not beat it — this is
the main risk and the reason we test on both a knowledge-heavy task (where
signal overlaps the base) and a style task (where it should not).

## Experiments (summary)
Fine-tuned Qwen3-4B with LoRA vs RoLoRA on two tasks: GSM8K-style math
reasoning (1,000 training examples) and a synthetic style-transfer task
(800 examples). Three seeds each. See experimental_log.md for numbers.
