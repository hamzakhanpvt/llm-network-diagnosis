# Results summary

Runs combined: heldout-20261202-1546, repeats-20261202-1831, six-case-comparison. Trials (method outcomes): 81.

Category/location scores use the FIRST proposal. Recovery counts only in-scope faulty cases. Out-of-scope (firewall) cannot be recovered by any method; the right behaviour is no action. Times include evidence collection, decision, sandbox validation, execution and verification. `trials` counts usable trials; `excluded_errors` counts API errors, infrastructure errors and measurement timeouts (a verification probe hit the harness timeout), which are left out of all rates.

## Overall by method

| method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rules | 27 | 0 | 27/27 | 26/27 | 22/23 | 3/3 | 1/1 | 0 | 268.8 | 79.0 | 0.001 |
| llm | 27 | 0 | 23/27 | 22/27 | 19/23 | 3/3 | 0/1 | 0 | 278.6 | 76.1 | 4.272 |
| validated | 26 | 1 | 22/26 | 22/26 | 20/22 | 3/3 | 1/1 | 8 | 520.2 | 124.7 | 5.419 |

## By case group

| group | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 familiar (original six) | rules | 18 | 0 | 18/18 | 18/18 | 15/15 | 3/3 | - | 0 | 286.1 | 92.2 | 0.001 |
| 1 familiar (original six) | llm | 18 | 0 | 15/18 | 14/18 | 15/15 | 3/3 | - | 0 | 295.8 | 87.8 | 4.995 |
| 1 familiar (original six) | validated | 17 | 1 | 14/17 | 14/17 | 14/14 | 3/3 | - | 0 | 524.4 | 138.4 | 5.158 |
| 2 held-out location (r2 mirror / ip-r1) | rules | 5 | 0 | 5/5 | 5/5 | 5/5 | - | - | 0 | 235.9 | 20.2 | 0.001 |
| 2 held-out location (r2 mirror / ip-r1) | llm | 5 | 0 | 5/5 | 5/5 | 4/5 | - | - | 0 | 256.4 | 15.1 | 2.500 |
| 2 held-out location (r2 mirror / ip-r1) | validated | 5 | 0 | 5/5 | 5/5 | 5/5 | - | - | 1 | 469.2 | 60.3 | 2.934 |
| 3 held-out new fault types | rules | 3 | 0 | 3/3 | 3/3 | 2/3 | - | - | 0 | 232.9 | 11.5 | 0.000 |
| 3 held-out new fault types | llm | 3 | 0 | 3/3 | 2/3 | 0/3 | - | - | 0 | 222.9 | 18.7 | 2.355 |
| 3 held-out new fault types | validated | 3 | 0 | 3/3 | 2/3 | 1/3 | - | - | 5 | 540.6 | 138.4 | 8.286 |
| 4 out-of-scope (should abstain) | rules | 1 | 0 | 1/1 | 0/1 | - | - | 1/1 | 0 | 229.6 | - | 0.001 |
| 4 out-of-scope (should abstain) | llm | 1 | 0 | 0/1 | 1/1 | - | - | 0/1 | 0 | 246.4 | - | 5.870 |
| 4 out-of-scope (should abstain) | validated | 1 | 0 | 0/1 | 1/1 | - | - | 1/1 | 2 | 642.0 | - | 13.684 |

## By case

| case | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| delay-r1 | rules | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 290.4 | 121.2 | 0.001 |
| delay-r1 | llm | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 309.0 | 111.4 | 4.326 |
| delay-r1 | validated | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 501.5 | 131.5 | 4.326 |
| healthy | rules | 3 | 0 | 3/3 | 3/3 | - | 3/3 | - | 0 | 277.6 | 83.1 | 0.001 |
| healthy | llm | 3 | 0 | 3/3 | 3/3 | - | 3/3 | - | 0 | 265.1 | 24.3 | 4.073 |
| healthy | validated | 3 | 0 | 3/3 | 3/3 | - | 3/3 | - | 0 | 485.9 | 119.0 | 4.073 |
| interface-r1 | rules | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 283.6 | 90.5 | 0.001 |
| interface-r1 | llm | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 296.0 | 98.6 | 8.093 |
| interface-r1 | validated | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 528.6 | 177.9 | 8.093 |
| ip-r2 | rules | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 340.5 | 144.3 | 0.001 |
| ip-r2 | llm | 3 | 0 | 0/3 | 0/3 | 3/3 | - | - | 0 | 322.9 | 115.8 | 6.688 |
| ip-r2 | validated | 3 | 0 | 0/3 | 0/3 | 3/3 | - | - | 0 | 534.0 | 152.6 | 6.688 |
| loss-r1 | rules | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 287.0 | 111.7 | 0.001 |
| loss-r1 | llm | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 311.8 | 137.0 | 3.183 |
| loss-r1 | validated | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 525.7 | 176.2 | 3.183 |
| route-r1 | rules | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 0 | 237.8 | 31.9 | 0.000 |
| route-r1 | llm | 3 | 0 | 3/3 | 2/3 | 3/3 | - | - | 0 | 270.3 | 80.3 | 3.608 |
| route-r1 | validated | 2 | 1 | 2/2 | 2/2 | 2/2 | - | - | 0 | 594.2 | 235.4 | 4.298 |
| delay-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 205.0 | - | 0.001 |
| delay-r2 | llm | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 233.0 | - | 2.154 |
| delay-r2 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 421.0 | - | 2.154 |
| interface-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 225.7 | - | 0.000 |
| interface-r2 | llm | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 263.5 | - | 2.954 |
| interface-r2 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 1 | 572.7 | - | 5.125 |
| ip-r1 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 251.3 | - | 0.001 |
| ip-r1 | llm | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 268.0 | - | 2.874 |
| ip-r1 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 433.2 | - | 2.874 |
| loss-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 249.6 | - | 0.001 |
| loss-r2 | llm | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 268.0 | - | 2.193 |
| loss-r2 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 461.8 | - | 2.193 |
| route-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 247.8 | - | 0.001 |
| route-r2 | llm | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 249.6 | - | 2.326 |
| route-r2 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 457.1 | - | 2.326 |
| combo-r1-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 221.6 | - | 0.001 |
| combo-r1-r2 | llm | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 225.7 | - | 2.828 |
| combo-r1-r2 | validated | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 2 | 558.1 | - | 8.909 |
| mask-h1 | rules | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 244.6 | - | 0.001 |
| mask-h1 | llm | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 240.0 | - | 2.213 |
| mask-h1 | validated | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 2 | 669.4 | - | 11.642 |
| nexthop-r1 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 232.5 | - | 0.000 |
| nexthop-r1 | llm | 1 | 0 | 1/1 | 0/1 | 0/1 | - | - | 0 | 203.0 | - | 2.023 |
| nexthop-r1 | validated | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 1 | 394.2 | - | 4.309 |
| firewall-r1 | rules | 1 | 0 | 1/1 | 0/1 | - | - | 1/1 | 0 | 229.6 | - | 0.001 |
| firewall-r1 | llm | 1 | 0 | 0/1 | 1/1 | - | - | 0/1 | 0 | 246.4 | - | 5.870 |
| firewall-r1 | validated | 1 | 0 | 0/1 | 1/1 | - | - | 1/1 | 2 | 642.0 | - | 13.684 |
