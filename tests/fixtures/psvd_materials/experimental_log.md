# Experimental log

> **SYNTHETIC TEST FIXTURE — every patient, number and result in this file
> is invented for pipeline testing. It is not real clinical data and must
> never be cited as evidence.**

## Cohort

Retrospective two-centre cohort, 2018–2025. n = 142: 68 biopsy-confirmed
PSVD (VALDIG criteria), 74 compensated cirrhosis with portal hypertension
(matched on age ±5 years and variceal status). Median age 54 years (IQR
46–63); 58% male. PSVD aetiological associations: immunological disease
31% (common variable immunodeficiency 12%, autoimmune disease 19%),
drug exposure 18% (azathioprine 9%, oxaliplatin 6%, didanosine 3%),
prothrombotic state 12%, no identified association 39%. All patients had
SSM and LSM by FibroScan, platelet count, spleen diameter on ultrasound,
and liver biopsy within 6 months of elastography. SSM failure rate 8%
(11/142, mostly obesity); those patients were excluded from the primary
analysis (sensitivity analysis with imputation in §4).

## 1. Main results (primary endpoint: AUROC for PSVD vs cirrhosis)

| Score / test | AUROC (95% CI) | Sensitivity | Specificity |
|---|---:|---:|---:|
| SPLEN-PSVD (full score) | 0.89 (0.83–0.94) | 0.85 | 0.82 |
| SSM alone | 0.81 (0.74–0.88) | 0.79 | 0.74 |
| LSM alone | 0.62 (0.53–0.71) | 0.66 | 0.55 |
| FIB-4 | 0.58 (0.48–0.67) | 0.61 | 0.53 |
| APRI | 0.55 (0.46–0.65) | 0.58 | 0.51 |

SPLEN-PSVD at the Youden cutoff (score ≥ 0.42): sensitivity 0.85,
specificity 0.82, PPV 0.81, NPV 0.86. Median SSM 46 kPa in PSVD vs
31 kPa in cirrhosis (p < 0.001); median LSM 7.8 kPa in PSVD vs
19.4 kPa in cirrhosis (p < 0.001). The SSM/LSM ratio was 5.9 in PSVD
vs 1.6 in cirrhosis.

## 2. Validation

Bootstrap (1,000 resamples): optimism-corrected AUROC 0.87.
Temporal split (train 2018–2023, n = 98; test 2024–2025, n = 44):
test AUROC 0.86 (0.74–0.95), sensitivity 0.82, specificity 0.80.
Calibration: slope 0.94, intercept 0.03 (well calibrated). No centre
effect (AUROC 0.90 centre A, 0.87 centre B).

## 3. Ablation (AUROC, full cohort)

| Variant | AUROC |
|---|---:|
| Full SPLEN-PSVD | 0.89 |
| Without SSM | 0.71 |
| Without LSM | 0.85 |
| Without platelets | 0.85 |
| Without spleen diameter | 0.87 |
| SSM/LSM ratio alone | 0.83 |

SSM is the single most informative component; dropping it costs 0.18
AUROC. SSM cutoff 40 kPa alone: sensitivity 0.76, specificity 0.78.

## 4. Subgroups and sensitivity analyses

- PSVD with immunological disease (n = 21): AUROC 0.91; without (n = 47):
  AUROC 0.88.
- PSVD with varices (n = 41): AUROC 0.90; without varices (n = 27):
  AUROC 0.86.
- SSM failures imputed (median SSM): AUROC 0.87 (vs 0.89 primary).
- Excluding patients on non-selective beta-blockers (n = 38): AUROC 0.88.
- Platelet count < 100 × 10⁹/L present in 63% of PSVD vs 71% of
  cirrhosis — platelets alone do not separate the groups.

## 5. Failure cases

- 6/68 PSVD patients scored below the cutoff (false negatives): 4 had
  SSM 28–35 kPa (below the 40 kPa single-test cutoff) and mild portal
  hypertension; 2 had concurrent steatosis raising LSM and shrinking
  the SSM/LSM dissociation.
- 13/74 cirrhosis controls scored above the cutoff (false positives):
  9 had SSM > 50 kPa with early (Child-Pugh A) cirrhosis and marked
  splenomegaly; 4 had portal-vein thrombosis raising SSM.
- Inter-operator SSM variability: ICC 0.82 (acceptable but lower than
  LSM's 0.91).

## 6. Limitations

Retrospective design; no external validation cohort; SSM failure 8%;
biopsy as reference standard is imperfect (sampling error in nodular
regenerative hyperplasia); spectrum bias (tertiary centres, high
pre-test probability); no data on cost-effectiveness or on the score's
performance in PSVD without portal hypertension.
