# Multimodal Psychological Dataset for Engineering Students in Art Therapy Research

Analysis and data-processing scripts for the revised manuscript. The dataset comprises paired questionnaire records from 26 participants and session-level audiovisual recordings. These scripts concern questionnaire and textual analysis, not audiovisual anonymization or participant-level video alignment.

## Environment

Create a Python environment and install `pip install -r requirements.txt`. Direct dependency versions are pinned in `requirements.txt` to the local analysis environment. Python 3.11.9 was recorded during release preparation. Steps 04–11 were successfully executed together in public mode in the local environment using the revised tabular data, reproducing the statistical summaries and Figures 3–7. Steps 01–03 were tested individually; an end-to-end full-mode test and an independent clean-environment reproduction test have not yet been documented. No external translation service is required. Fonts and rendering may differ across platforms.

## Public-data reproduction (recommended)

The associated Science Data Bank record is https://doi.org/10.57760/sciencedb.34568. Public-data reproduction requires the approved revised version of the tabular dataset, not the earlier release. The availability of that revision must be confirmed before running the analysis. Place `metadata.csv` and `open_feedback.csv` in `dataset_draft/` beside the scripts, creating the directory if necessary. The required layout is:

```text
repository/
├── run_all.py
└── dataset_draft/
    ├── metadata.csv
    └── open_feedback.csv
```

Run:

```bash
python run_all.py --mode public
```

This runs steps 04–11. It does not require the original questionnaires. The default mode when running in PyCharm is public. Individual scripts may also be executed from the project root.

## Authorized full pipeline

Only authorized researchers with access to the curated original questionnaire exports and reviewed translation mapping may run this workflow. Place one `*测前卷*.xlsx` and one `*测后卷*.xlsx` in the project root, together with `feedback_translations.csv`. The inputs must contain the curated paired cohort with unique IDs 1–26; manual cohort reconciliation and the translation decisions precede this pipeline and are not automatically reconstructed by it.

```bash
python run_all.py --mode full
```

The pipeline stops on a failed script. It writes results to existing output paths and may overwrite earlier generated results. Keep an independent versioned backup. The raw exports, translation mapping and participant-level internal reports must not be committed to the public repository.

## Workflow

| Script | Purpose | Output directory |
|---|---|---|
| 01_data_validation.py | Validate input structure and pairing | validation_results |
| 02_questionnaire_scoring.py | Score the psychological and experience measures | scoring_results |
| 03_dataset_construction.py | Construct English-language dataset tables | dataset_draft, construction_results |
| 04_descriptive_statistics.py | Demographic and descriptive summaries | descriptive_results |
| 05_paired_statistical_analysis.py | Paired tests, Holm adjustment, effect sizes and Q–Q plots | paired_results |
| 06_bootstrap_analysis.py | Paired mean-difference percentile bootstrap intervals | bootstrap_results |
| 07_radar_visualization.py | Figure 3 and individual profiles | figures/figure3 |
| 08_stress_source_analysis.py | Figures 4 and 5 | figures/figure4, figures/figure5 |
| 09_text_preprocessing.py | English tokenization and stop-word filtering | text_preprocessing_results |
| 10_word_frequency_analysis.py | Counts, participant coverage and bootstrap intervals | word_frequency_results |
| 11_wordcloud_visualization.py | Figures 6 and 7 | figures/figure6, figures/figure7 |

## Analysis conventions

GAD-7 and PHQ-9 are summed; the adapted four-point WHO-5 is rescaled by multiplying the raw sum by 100/15. The PSS-based questionnaire reverse-scores D4, D5, D6, D7 and D9. TIPI scores use paired item means after reverse coding. The researcher-developed experience questionnaire uses five paired-item means. Adapted measures are not assumed psychometrically equivalent to their standard versions.

Paired differences are post minus pre. Two-sided paired t-tests are primary, with Wilcoxon sensitivity tests and separate Holm adjustments across four indicators for each family. Cohen's dz is the mean paired difference divided by its sample standard deviation. Bootstrap intervals use 10,000 participant-level resamples, seed 42, and the percentile method. Intervals are unadjusted. Text analysis uses the reviewed English translations and the explicit preprocessing rules in step 09. Word occurrence counts are distinct from participant coverage. The single-group design supports exploratory comparisons, not causal efficacy claims.

## Privacy and release checks

The `.gitignore` intentionally allows only reviewed scripts and documentation at the repository root. It does not remove files that Git already tracks. Inspect `git status` and `git ls-files` before committing. Do not publish raw questionnaires, translation mappings, participant-level intermediate reports, unreviewed free text, or audiovisual recordings through this code repository. Obtain approval for any data release and resolve outstanding demographic discrepancies first. Public reproduction is conditional on access to the approved revised tabular dataset. 

## License

The analysis code in this repository is licensed under the MIT License; see `LICENSE` for the copyright notice and full terms. This license applies to the code and its associated software documentation, not to the research dataset, original questionnaires, participant responses, or audiovisual recordings. Access to and reuse of research data remain subject to the applicable dataset terms, ethical requirements, and access restrictions.

