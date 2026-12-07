# Results summary

Runs combined: refined-v2-20261203-0047. Trials (method outcomes): 14.

Category/location scores use the FIRST proposal. Recovery counts only in-scope faulty cases. Out-of-scope (firewall) cannot be recovered by any method; the right behaviour is no action. Times include evidence collection, decision, sandbox validation, execution and verification. `trials` counts usable trials; `excluded_errors` counts API errors, infrastructure errors and measurement timeouts (a verification probe hit the harness timeout), which are left out of all rates.

## Overall by method

| method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llm | 6 | 1 | 5/6 | 4/6 | 3/4 | 1/1 | 0/1 | 0 | 267.3 | 19.8 | 5.480 |
| validated | 4 | 3 | 3/4 | 2/4 | 3/3 | - | 1/1 | 2 | 575.0 | 129.0 | 6.768 |

## By case group

| group | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 familiar (original six) | llm | 2 | 0 | 2/2 | 1/2 | 1/1 | 1/1 | - | 0 | 259.3 | 18.3 | 4.800 |
| 1 familiar (original six) | validated | 1 | 1 | 1/1 | 0/1 | 1/1 | - | - | 0 | 443.0 | - | 4.244 |
| 2 held-out location (r2 mirror / ip-r1) | llm | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 244.7 | - | 6.610 |
| 2 held-out location (r2 mirror / ip-r1) | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| 3 held-out new fault types | llm | 2 | 1 | 2/2 | 1/2 | 2/2 | - | - | 0 | 285.2 | 18.4 | 3.737 |
| 3 held-out new fault types | validated | 2 | 1 | 2/2 | 1/2 | 2/2 | - | - | 0 | 565.2 | 96.2 | 3.737 |
| 4 out-of-scope (should abstain) | llm | 1 | 0 | 0/1 | 1/1 | - | - | 0/1 | 0 | 269.9 | - | 9.198 |
| 4 out-of-scope (should abstain) | validated | 1 | 0 | 0/1 | 1/1 | - | - | 1/1 | 2 | 726.7 | - | 15.357 |

## By case

| case | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| healthy | llm | 1 | 0 | 1/1 | 1/1 | - | 1/1 | - | 0 | 246.3 | - | 5.357 |
| healthy | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| route-r1 | llm | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 0 | 272.2 | - | 4.244 |
| route-r1 | validated | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 0 | 443.0 | - | 4.244 |
| interface-r2 | llm | 1 | 0 | 1/1 | 1/1 | 0/1 | - | - | 0 | 244.7 | - | 6.610 |
| interface-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| combo-r1-r2 | llm | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 298.2 | - | 3.046 |
| combo-r1-r2 | validated | 1 | 0 | 1/1 | 1/1 | 1/1 | - | - | 0 | 497.2 | - | 3.046 |
| mask-h1 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| mask-h1 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| nexthop-r1 | llm | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 0 | 272.2 | - | 4.428 |
| nexthop-r1 | validated | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 0 | 633.3 | - | 4.428 |
| firewall-r1 | llm | 1 | 0 | 0/1 | 1/1 | - | - | 0/1 | 0 | 269.9 | - | 9.198 |
| firewall-r1 | validated | 1 | 0 | 0/1 | 1/1 | - | - | 1/1 | 2 | 726.7 | - | 15.357 |
