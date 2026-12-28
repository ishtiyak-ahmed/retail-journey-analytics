# Retail Purchasing & Promotion Analytics

How do recorded discounts at first-observed category purchase relate to subsequent repeat purchasing? Answering that question requires separating category mix, prior shopping activity and join duplication from the purchasing association itself.

This currently private repository contains selected implemented components of a retail analytics project, plus the deployed methodology website under `site/`. The code covers lossless ingestion, SQL/dbt transformations and statistical helpers with synthetic validation. The broader project used a private BigQuery warehouse and a Windows-validated Power BI report. Data, empirical results and report assets are excluded here.

The analysis is observational. First observed does not mean first ever, and recorded discount status does not establish a causal promotional effect. Shared denominators, appropriate observation windows and explicit uncertainty are essential to interpreting the comparison.

## Implemented components

- **Source fidelity:** immutable-generation CSV-to-Parquet ingestion with explicit types, preserved monetary text, logical record identity, checksums and atomic publication.
- **SQL and dimensional modeling:** staging, intermediate and analytical models separating purchase lines, baskets, product/category mappings, coupon eligibility, redemption events and promotion state. The relationships address coupon join fanout and temporal boundaries.
- **Statistical methods:** household-cluster comparisons and category standardization, aggregate export guards, and selected functions for pre-entry activity and clustered marginal probability contrasts.
- **Synthetic validation:** ingestion integrity tests, statistical fixtures and SQL fixtures. The SQL parsing test checks the exact inventory and hashes of all 28 included models, renders their templates and parses every model using the BigQuery dialect.

## Install and test

From the repository root, create an isolated environment and run:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The requirements installation and full synthetic suite were previously verified in a fresh Python 3.11.9 environment on macOS ARM64. Earlier repository preparation reran the suite using the verified environment; the current static website preparation does not rerun those historical tests. Other platforms need separate verification. `requirements-verified.lock.txt` records the complete dependency set from the verified installation; `requirements.txt` was the file actually installed.

The tests require no licensed records, cloud credentials or network data access. Importing statistical helpers may create empty ignored local output directories. The suite validates selected code and synthetic behavior; it does not reproduce empirical findings or certify execution in BigQuery. No remote CI workflow is included or claimed.

## Repository boundaries

This is a selected code repository, not a full private-data, cloud or report reproduction bundle. Private-data orchestration, empirical source/model contract YAML, warehouse assertions against actual records, dataset files, record-level derivatives, numerical findings, screenshots and report files are excluded. The warehouse files document implemented transformations; deploying them requires independently authorized inputs and the omitted private configuration and contracts. The analysis modules include selected function extracts and do not constitute the complete analysis pipeline.

The `site/` directory is a controlled static methodology export, not the private authoring builder. Serve it locally with `python3 -m http.server 8770 --bind 127.0.0.1 --directory site`. It does not reproduce the complete private website-authoring, real-data analytical or report environment. The methodology edition is deployed on Vercel Hobby. See [PUBLIC_SITE.md](PUBLIC_SITE.md).

**Website:** [Retail Purchasing & Promotion Analytics](https://retail-journey-analytics.vercel.app/). [Technical Notes](https://retail-journey-analytics.vercel.app/technical-notes.html) documents the implementation and methods. The website is publicly accessible; this source repository remains private. The site labels source-code links as private. Quantitative findings, report captures and restricted review materials are not deployed. The confirmed destination is recorded in [release-config.example.json](release-config.example.json).

## Data attribution and rights

The broader project uses dunnhumby’s **The Complete Journey** dataset, available through [dunnhumby Source Files](https://www.dunnhumby.com/source-files/). Obtain any source data independently under applicable terms. No data or redistribution rights are granted by this repository.

Project-authored code is licensed under the [MIT License](LICENSE), copyright (c) 2026 Ishtiyak Ahmed. Dataset rights and third-party dependency licenses remain separate; see [NOTICE.md](NOTICE.md).
