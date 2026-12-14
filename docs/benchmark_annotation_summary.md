# Agent IQ - Benchmark Annotation Report

## 1. Dataset Overview

- Total benchmark tasks: 371
- Total repositories: 12
- Benchmark datasets: 2
- Capability dimensions: 4
- Annotation status: Provisional
- Automated validation: Passed
- Original data preservation: passed

## 2. Dataset Sources

| Dataset | Tasks | Percentage |
|---|---:|---:|
| SWE-bench Lite | 300 | 80.86% |
| SWE-bench Verified | 71 | 19.14% |

## 3. Difficulty Distribution

| Difficulty | Tasks | Percentage |
|---|---:|---:|
| Easy | 124 | 33.42% |
| Medium | 123 | 33.15% |
| Hard | 124 | 33.42% |

### Difficulty Score Statistics

- Minimum: 1.0670
- Maximum: 75.3175
- Mean: 18.2799
- Median: 13.5905
- Standard deviation: 14.9747
- Easy upper bound: 9.2612
- Medium upper bound: 18.3879

## 4. Capability Distribution

| Capability | Tasks | Coverage |
|---|---:|---:|
| bug_localization | 371 | 100.00% |
| patch_correctness | 371 | 100.00% |
| multi_file_coordination | 71 | 19.14% |
| test_suite_reasoning | 207 | 55.80% |

## 5. Capability-Difficulty Matrix

| Capability | Easy | Medium | Hard |
|---|---:|---:|---:|
| bug_localization | 124 | 123 | 124 |
| patch_correctness | 124 | 123 | 124 |
| multi_file_coordination | 0 | 0 | 71 |
| test_suite_reasoning | 29 | 82 | 96 |

## 6. Source-Difficulty Distribution

| Dataset | Easy | Medium | Hard |
|---|---:|---:|---:|
| SWE-bench Lite | 124 | 123 | 53 |
| SWE-bench Verified | 0 | 0 | 71 |

## 7. Repository Distribution

| Repository | Tasks | Percentage |
|---|---:|---:|
| django/django | 146 | 39.35% |
| sympy/sympy | 85 | 22.91% |
| matplotlib/matplotlib | 27 | 7.28% |
| scikit-learn/scikit-learn | 25 | 6.74% |
| sphinx-doc/sphinx | 24 | 6.47% |
| pytest-dev/pytest | 19 | 5.12% |
| pylint-dev/pylint | 12 | 3.23% |
| pydata/xarray | 10 | 2.70% |
| astropy/astropy | 9 | 2.43% |
| psf/requests | 6 | 1.62% |
| mwaskom/seaborn | 5 | 1.35% |
| pallets/flask | 3 | 0.81% |

## 8. Coverage Gaps

- No easy tasks for multi_file_coordination.
- No medium tasks for multi_file_coordination.

## 9. Manual Annotation Review

- Selected review tasks: 20
- Recorded as reviewed: 0
- Remaining: 20

## 10. Methodology and Limitations

- Difficulty scores are heuristic estimates.
- Difficulty categories are relative to the task pool.
- Capability labels are provisional.
- Multi-file patches do not necessarily require multi-file coordination.
- Test counts do not independently establish test-suite reasoning ability.
- IRT difficulty and discrimination are not calibrated.
- Automated validation checks consistency, not scientific measurement validity.
- Actual agent evaluations are not yet completed.
- Runtime environments still require verification.
