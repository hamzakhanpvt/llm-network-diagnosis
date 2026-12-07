# Results summary

Runs combined: model2-20261202-2200. Trials (method outcomes): 18.

Category/location scores use the FIRST proposal. Recovery counts only in-scope faulty cases. Out-of-scope (firewall) cannot be recovered by any method; the right behaviour is no action. Times include evidence collection, decision, sandbox validation, execution and verification. `trials` counts usable trials; `excluded_errors` counts API errors, infrastructure errors and measurement timeouts (a verification probe hit the harness timeout), which are left out of all rates.

## Overall by method

| method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llm | 0 | 9 | - | - | - | - | - | 0 | - | - | - |
| validated | 0 | 9 | - | - | - | - | - | 0 | - | - | - |

## By case group

| group | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 held-out location (r2 mirror / ip-r1) | llm | 0 | 5 | - | - | - | - | - | 0 | - | - | - |
| 2 held-out location (r2 mirror / ip-r1) | validated | 0 | 5 | - | - | - | - | - | 0 | - | - | - |
| 3 held-out new fault types | llm | 0 | 3 | - | - | - | - | - | 0 | - | - | - |
| 3 held-out new fault types | validated | 0 | 3 | - | - | - | - | - | 0 | - | - | - |
| 4 out-of-scope (should abstain) | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| 4 out-of-scope (should abstain) | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |

## By case

| case | method | trials | excluded_errors | category_correct | location_correct | faults_recovered | healthy_unchanged | out_of_scope_no_action | validation_rejections | mean_total_s | sd_total_s | mean_decision_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| delay-r2 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| delay-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| interface-r2 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| interface-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| ip-r1 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| ip-r1 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| loss-r2 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| loss-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| route-r2 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| route-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| combo-r1-r2 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| combo-r1-r2 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| mask-h1 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| mask-h1 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| nexthop-r1 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| nexthop-r1 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| firewall-r1 | llm | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
| firewall-r1 | validated | 0 | 1 | - | - | - | - | - | 0 | - | - | - |
