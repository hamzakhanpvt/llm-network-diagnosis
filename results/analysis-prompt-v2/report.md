# Results summary

Runs combined: compare-v2-20261203-1545, refined-v2-20261203-0047. Trials (method outcomes): 21.

Category/location scores use the FIRST proposal. Recovery counts only in-scope faulty cases. Out-of-scope (firewall) cannot be recovered by any method; the right behaviour is no action. Times include evidence collection, decision, sandbox validation, execution and verification. `trials` counts usable trials; `excluded_errors` counts API errors, infrastructure errors and measurement timeouts (a verification probe hit the harness timeout), which are left out of all rates.

## Overall by method

| method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llm | 9 | 2 | 7/9 | 5/9 | 3/6 | 1/1 | 0/2 | 0 | 262.9 | 17.6 | 6.043 |
| validated | 7 | 3 | 5/7 | 3/7 | 5/5 | - | 2/2 | 6 | 1604.1 | 2711.6 | 11.990 |

## By case group

| group | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 familiar (original six) | llm | 2 | 0 | 2/2 | 1/2 | 1/1 | 1/1 | - | 0 | 259.3 | 18.3 | 4.800 |
| 1 familiar (original six) | validated | 1 | 1 | 1/1 | 0/1 | 1/1 | - | - | 0 | 443.0 | - | 4.244 |
| 2 held-out location (r2 mirror / ip-r1) | llm | 1 | 1 | 1/1 | 1/1 | 0/1 | - | - | 0 | 244.7 | - | 6.610 |
| 2 held-out location (r2 mirror / ip-r1) | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| 3 held-out new fault types | llm | 4 | 1 | 4/4 | 2/4 | 2/4 | - | - | 0 | 267.1 | 23.5 | 4.066 |
| 3 held-out new fault types | validated | 4 | 1 | 4/4 | 2/4 | 4/4 | - | - | 2 | 577.7 | 105.9 | 8.565 |
| 4 out-of-scope (should abstain) | llm | 2 | 0 | 0/2 | 1/2 | - | - | 0/2 | 0 | 267.1 | 4.0 | 10.955 |
| 4 out-of-scope (should abstain) | validated | 2 | 0 | 0/2 | 1/2 | - | - | 2/2 | 4 | 4237.5 | 4964.9 | 22.715 |

## By case

| case | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| healthy | llm | 1 | 0 | 1/1 | 1/1 | - | 1/1 | - | 0 | 246.3 | - | 5.357 |
| healthy | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| route-r1 | llm | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 0 | 272.2 | - | 4.244 |
| route-r1 | validated | 1 | 0 | 1/1 | 0/1 | 1/1 | - | - | 0 | 443.0 | - | 4.244 |
| interface-r2 | llm | 1 | 1 | 1/1 | 1/1 | 0/1 | - | - | 0 | 244.7 | - | 6.610 |
| interface-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| combo-r1-r2 | llm | 2 | 0 | 2/2 | 2/2 | 1/2 | - | - | 0 | 272.8 | 35.8 | 4.591 |
| combo-r1-r2 | validated | 2 | 0 | 2/2 | 2/2 | 2/2 | - | - | 1 | 598.1 | 142.8 | 10.173 |
| mask-h1 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| mask-h1 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| nexthop-r1 | llm | 2 | 0 | 2/2 | 0/2 | 1/2 | - | - | 0 | 261.3 | 15.4 | 3.542 |
| nexthop-r1 | validated | 2 | 0 | 2/2 | 0/2 | 2/2 | - | - | 1 | 557.2 | 107.5 | 6.956 |
| firewall-r1 | llm | 2 | 0 | 0/2 | 1/2 | - | - | 0/2 | 0 | 267.1 | 4.0 | 10.955 |
| firewall-r1 | validated | 2 | 0 | 0/2 | 1/2 | - | - | 2/2 | 4 | 4237.5 | 4964.9 | 22.715 |
