# Idea (sparse)

> **SYNTHETIC TEST FIXTURE — every patient, number and result in this file
> is invented for pipeline testing. It is not real clinical data and must
> never be cited as evidence.**

## Title

SPLEN-PSVD: A Non-Invasive Spleen-Stiffness Score for the Diagnosis of
Porto-Sinusoidal Vascular Disease

## Problem

Porto-sinusoidal vascular disease (PSVD), defined by the VALDIG consortium
in 2019, is a vascular liver disorder that causes portal hypertension
without cirrhosis or advanced fibrosis. Diagnosis still requires a liver
biopsy showing specific histological lesions (obliterative portal
venopathy, nodular regenerative hyperplasia, incomplete septal fibrosis)
plus exclusion of cirrhosis — so diagnosis is delayed, often by years,
and many patients are mislabelled as cryptogenic cirrhosis. Non-invasive
tools validated in cirrhosis (liver stiffness measurement, FIB-4, APRI)
perform poorly in PSVD, because the liver itself is barely fibrotic: the
pathology is sinusoidal and portal-venous, not hepatocellular.

## Idea

In PSVD the spleen is stiff because portal pressure is high, while the
liver is soft because there is little fibrosis. That dissociation —
high spleen stiffness, low liver stiffness — should be diagnostic. We
combine spleen stiffness measurement (SSM) and liver stiffness
measurement (LSM), both by vibration-controlled transient elastography,
with platelet count and spleen diameter into a single logistic-regression
score, SPLEN-PSVD, and test whether it separates biopsy-confirmed PSVD
from compensated cirrhosis with portal hypertension better than any
single test.

## Method

Retrospective two-centre cohort, 2018–2025. Cases: biopsy-confirmed PSVD
(VALDIG criteria, n = 68). Controls: compensated cirrhosis with portal
hypertension, matched on age and variceal status (n = 74). All had SSM
and LSM by FibroScan, full blood count, spleen diameter on ultrasound,
and liver biopsy within 6 months of elastography. Score built by logistic
regression (SSM, LSM, platelets, spleen diameter); internal validation by
bootstrap (1,000 resamples) and a temporal split (2018–2023 training,
2024–2025 test). Primary endpoint: AUROC for PSVD vs cirrhosis.

## Expected contribution

The first PSVD-specific non-invasive diagnostic score. If the dissociation
holds, SPLEN-PSVD would let clinicians identify PSVD without a biopsy in
a large fraction of patients, shorten the diagnostic delay, and avoid
misclassification as cirrhosis (which changes prognosis, surveillance and
transplant listing).
