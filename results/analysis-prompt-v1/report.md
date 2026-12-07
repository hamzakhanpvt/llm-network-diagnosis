# Results summary

Runs combined: compare-v1-20261203-1258, heldout-20261202-1546. Trials (method outcomes): 47.

Category/location scores use the FIRST proposal. Recovery counts only in-scope faulty cases. Out-of-scope (firewall) cannot be recovered by any method; the right behaviour is no action. Times include evidence collection, decision, sandbox validation, execution and verification. `trials` counts usable trials; `excluded_errors` counts API errors, infrastructure errors and measurement timeouts (a verification probe hit the harness timeout), which are left out of all rates.

## Overall by method

| method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rules | 9 | 0 | 9/9 | 8/9 | 7/8 | - | 1/1 | 0 | 234.2 | 15.5 | 0.001 |
| llm | 19 | 0 | 16/19 | 16/19 | 5/16 | - | 0/3 | 0 | 238.9 | 20.4 | 5.296 |
| validated | 19 | 0 | 16/19 | 16/19 | 13/16 | - | 3/3 | 20 | 562.8 | 109.0 | 11.576 |

## By case group

| group | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 held-out location (r2 mirror / ip-r1) | rules | 5 | 0 | 5/5 | 5/5 | 5/5 | - | - | 0 | 235.9 | 20.2 | 0.001 |
| 2 held-out location (r2 mirror / ip-r1) | llm | 7 | 0 | 7/7 | 7/7 | 4/7 | - | - | 0 | 246.8 | 20.7 | 3.301 |
| 2 held-out location (r2 mirror / ip-r1) | validated | 7 | 0 | 7/7 | 7/7 | 7/7 | - | - | 3 | 517.4 | 96.8 | 6.757 |
| 3 held-out new fault types | rules | 3 | 0 | 3/3 | 3/3 | 2/3 | - | - | 0 | 232.9 | 11.5 | 0.000 |
| 3 held-out new fault types | llm | 9 | 0 | 9/9 | 6/9 | 1/9 | - | - | 0 | 229.6 | 14.2 | 3.228 |
| 3 held-out new fault types | validated | 9 | 0 | 9/9 | 6/9 | 6/9 | - | - | 11 | 577.8 | 126.5 | 10.523 |
| 4 out-of-scope (should abstain) | rules | 1 | 0 | 1/1 | 0/1 | - | - | 1/1 | 0 | 229.6 | - | 0.001 |
| 4 out-of-scope (should abstain) | llm | 3 | 0 | 0/3 | 3/3 | - | - | 0/3 | 0 | 248.1 | 30.1 | 16.154 |
| 4 out-of-scope (should abstain) | validated | 3 | 0 | 0/3 | 3/3 | - | - | 3/3 | 6 | 623.8 | 32.2 | 25.982 |

## By case

| case | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| delay-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 205.0 | - | 0.001 |
| delay-r2 | llm | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 233.0 | - | 2.154 |
| delay-r2 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 421.0 | - | 2.154 |
| interface-r2 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 225.7 | - | 0.000 |
| interface-r2 | llm | 3 | 0 | 3/3 | 3/3 | 0/3 | - | - | 0 | 236.4 | 24.0 | 4.520 |
| interface-r2 | validated | 3 | 0 | 3/3 | 3/3 | 3/3 | - | - | 3 | 616.2 | 43.7 | 12.583 |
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
| combo-r1-r2 | llm | 3 | 0 | 3/3 | 3/3 | 0/3 | - | - | 0 | 235.5 | 16.3 | 3.262 |
| combo-r1-r2 | validated | 3 | 0 | 3/3 | 3/3 | 1/3 | - | - | 5 | 646.2 | 113.1 | 8.460 |
| mask-h1 | rules | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 244.6 | - | 0.001 |
| mask-h1 | llm | 3 | 0 | 3/3 | 3/3 | 0/3 | - | - | 0 | 230.4 | 9.3 | 2.667 |
| mask-h1 | validated | 3 | 0 | 3/3 | 3/3 | 2/3 | - | - | 4 | 658.0 | 22.9 | 14.965 |
| nexthop-r1 | rules | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 232.5 | - | 0.000 |
| nexthop-r1 | llm | 3 | 0 | 3/3 | 0/3 | 1/3 | - | - | 0 | 223.0 | 18.2 | 3.754 |
| nexthop-r1 | validated | 3 | 0 | 3/3 | 0/3 | 3/3 | - | - | 2 | 429.3 | 31.5 | 8.145 |
| firewall-r1 | rules | 1 | 0 | 1/1 | 0/1 | - | - | 1/1 | 0 | 229.6 | - | 0.001 |
| firewall-r1 | llm | 3 | 0 | 0/3 | 3/3 | - | - | 0/3 | 0 | 248.1 | 30.1 | 16.154 |
| firewall-r1 | validated | 3 | 0 | 0/3 | 3/3 | - | - | 3/3 | 6 | 623.8 | 32.2 | 25.982 |
