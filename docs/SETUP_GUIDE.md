# Stage 2: rules, structured repairs, and sandbox validation

This package extends the working pilot you uploaded. It includes your original code and all submitted results in `pilot_archive/`, plus an evidence-based review in `PILOT_REVIEW.md` and `pilot-review.csv`. Your existing VM project folder does not need to be overwritten.

## What is implemented

| Method | Decision and repair |
|---|---|
| rules | Fixed rules inspect actual observations and produce structured actions |
| llm | Gemini's first structured proposal is executed in the disposable main lab after common scope/parameter checks |
| validated | The same first proposal is checked against requirements and tested in a separate faulty lab before main-lab application; one feedback correction is allowed by default |

The first Gemini request is made once and shared between the two LLM arms for a paired comparison. Both arms use the same model, prompt, action vocabulary, intended topology, and original observations. The validator does not receive the injected fault label to judge correctness. The experiment harness uses the scenario definition only to reproduce the same faulty state and later score predictions.

Allowed repairs are `set_link_up`, `set_ipv4`, `ensure_route`, and `clear_netem`. There is no arbitrary shell execution, hidden reset-to-healthy operation, or automatic conversion of a diagnosis label into a known repair. An interface-up action only raises the interface: restoring a missing route requires an explicit second action.

## 1. Copy to your VM using port 2223

Download `network-diagnosis-stage2.zip` to Windows Downloads. In Windows PowerShell:

```powershell
scp -P 2223 "$env:USERPROFILE\Downloads\network-diagnosis-stage2.zip" user@127.0.0.1:~/
ssh -p 2223 user@127.0.0.1
```

Inside Ubuntu:

```bash
cd ~
unzip network-diagnosis-stage2.zip
cd ~/network-diagnosis-stage2
source ~/network-diagnosis-setup/.venv/bin/activate
python -m pip install -r requirements.txt
```

Reuse the environment that already runs your pilot. Do not reinstall Ubuntu, Docker, or the image. The new runner uses `python -m kathara` and the working `-- /bin/sh -c` argument separation. Its router startup files retain the forwarding fix, with forwarding configured through lab.conf.

## 2. Run the offline checks first

```bash
python -m unittest -v test_stage2
python experiment.py replay
```

The tests run without Docker or an API key. Replay classifies the actual saved evidence. Expect the wrong-IP file to be classified as `ip, r2, eth1`. There are 25 tests in this version.

These are development tests on known examples. Do not report them as an independent benchmark accuracy result. Some tests use mocked labs and API boundaries; those results do not demonstrate actual live sandbox isolation or Gemini reliability.

## 3. Stop the old pilot to save memory

This command affects only the original pilot:

```bash
cd ~/network-diagnosis-setup
python pilot.py stop
cd ~/network-diagnosis-stage2
```

The new runner creates its own separate lab directories and unique Kathara LAB_NAME values, leaving the original lab files and results unchanged. It pins the currently installed image to its immutable repository digest (or local image ID) in each run's template, rather than silently pulling a newer image.

## 4. Test the new live pipeline without Gemini

```bash
python experiment.py smoke --cases route-r1 --count 20 --out runs/smoke-route
```

This starts a healthy lab, verifies it, injects the routing fault, and checks that a no-change proposal is rejected by the separate sandbox. It then checks that the rule repair is accepted, that sandbox testing leaves the main lab unchanged, and that applying the repair to the main lab restores the required state. The labs are stopped at completion.

Checkpoint: the final line for the case should say PASS. This may take several minutes because it deploys independent lab copies and collects real probes. A slow VM can take substantially longer than the nominal ping interval suggests.

Then exercise the other cases without API usage:

```bash
python experiment.py smoke \
  --cases healthy ip-r2 interface-r1 delay-r1 loss-r1 \
  --count 20 --out runs/smoke-other-cases
```

The output directories must be new for each run. For example, use `runs/smoke-route-2` for a second attempt. Existing runs are not overwritten.

No live Docker test was possible in the preparation workspace. These VM smoke checks are required before you trust automatic repair or launch a batch. If the seed option in the loss injection is rejected by your installed tc/kernel combination, keep the error and command log; do not silently compare differently configured loss cases.

## 5. Configure the same Gemini model used in the pilot

Inside Ubuntu, enter the key without displaying it:

```bash
read -rsp "Gemini API key: " GEMINI_API_KEY
echo
export GEMINI_API_KEY
export GEMINI_MODEL="gemini-3.5-flash-lite"
```

Use this model only while it remains available to your account. If you deliberately choose another model, use that same model for both LLM methods and record the change. The program never automatically falls back to a different model.

Transport retries and repair retries are separate. A request returning 503 can be retried up to three transport attempts by default; every attempt and elapsed time is recorded. A proposal rejected by validation can receive one corrective feedback request by default. SDK-internal retries are disabled to avoid hidden double retry loops. API error text is not recorded because some proxies embed sensitive request details; the error class and status code are saved.

## 6. Run one paired three-method case

```bash
python experiment.py run \
  --cases route-r1 \
  --methods rules llm validated \
  --count 20 --repeats 1 --repair-retries 1 \
  --out runs/paired-route
```

The initial Gemini proposal is shared across the LLM methods. The method execution order is shuffled using a recorded seed. Before each method acts, the main network is recreated and its configuration fingerprint is compared with the common original input. Before sandbox testing, the sandbox is independently recreated with the same fault and checked against that fingerprint. Network counters, MAC addresses, timestamps, and random sample outcomes are excluded from fingerprint equality.

For a validation-without-feedback comparison, set `--repair-retries 0` in a separate run. With the default of one corrective request, the treatment measures validation plus feedback.

Do not expect validation to improve every case. If the first repair is already correct, both LLM arms may recover, with extra time spent on validation. A failed proposal may remain rejected after the fixed feedback budget. Keep those failures.

## 7. Available scenarios

```bash
python experiment.py cases
```

| IDs | Fault |
|---|---|
| healthy | No injected fault |
| route-r1, route-r2 | Missing router static route |
| ip-r1, ip-r2 | Wrong router LAN IPv4 address |
| interface-r1, interface-r2 | Router transit interface administratively down |
| delay-r1, delay-r2 | 100 ms outgoing transit-interface delay |
| loss-r1, loss-r2 | 20% outgoing transit-interface random loss |

There are 11 configurations on one fixed topology. Repeats are repeated trials, not new independent configurations. Loss injection uses a recorded netem seed for comparable setup, but finite probe results can still differ across copies. Configuration equality is enforced; identical packet-level traces are not guaranteed.

After the smoke checks and single paired case pass, run the six familiar conditions:

```bash
python experiment.py run \
  --cases healthy route-r1 ip-r2 interface-r1 delay-r1 loss-r1 \
  --methods rules llm validated \
  --count 100 --repeats 1 --repair-retries 1 \
  --out runs/six-case-comparison
```

This can take a long time on a VirtualBox VM. Start with one case, as above. There is one initial API request per case/replicate plus up to one corrective generation for the validated method, excluding transport retries. Check your own account quota and usage before choosing more repeats. No dollar cost estimate is assumed.

The new runner changes the pilot prompt to request explicit executable actions and spell out action semantics. Keep new-run results separate from the original free-text/manual-repair pilot. For stronger final conclusions, add held-out address plans, fault locations, severities, and additional topologies, then freeze rules, prompt, and thresholds before evaluation. The included suite is a course-project starting evaluation, not a publication-ready generalization study.

## 8. Requirements checked after repair

Validation requires all of the following:

- Every intended interface exists and is administratively up, with a compatible operational state.
- The exact intended global IPv4 address on each interface; no extra global IPv4 address remains.
- IPv4 forwarding enabled on both routers.
- Intended static/default routes and connected routes; no unexpected routes.
- No configured netem impairment remains.
- Bidirectional measured connectivity, zero packet loss, and average RTT at or below 50 ms by default.
- At least the requested ping sample size in both directions.

This is a strict intended-state contract. It intentionally rejects alternative configurations that achieve reachability while violating the supplied address or routing plan. It does not prove correctness for production workloads, throughput, policy routing, IPv6, firewall rules, or arbitrary routing protocols.

The rules use link state first, address mismatches second, configured impairment third, and missing static/default routes last. They explicitly add missing routes after raising a down interface. The same raw observations and intended plan are available to Gemini. Full tc settings make delay and loss easy to identify; this is not a hidden-impairment diagnosis benchmark.

The default 50 ms average-RTT threshold is well above the roughly 2-3 ms averages in your saved healthy examples. If your VM's healthy smoke check fails due to scheduling delays, inspect the measured results and choose a threshold during development, then keep it fixed. Both `smoke` and `run` accept `--max-rtt`; run also accepts `--max-loss`. Do not tune thresholds after seeing final evaluation failures just to turn them into successes.

## 9. Results and timing

Each run includes:

| File/folder | Contents |
|---|---|
| run.json | Settings, image identity, source hashes, Python version, requested model |
| trials/CASE-repN/case.json | Hidden scoring/replay definition; never sent to Gemini |
| trials/CASE-repN/common/input.json | Common observed faulty or healthy state |
| trials/CASE-repN/first-api/ | Shared initial prompt, raw response, model version, usage and errors |
| trials/CASE-repN/rules/ | Rule proposal, execution, and post-repair observations |
| trials/CASE-repN/llm/ | First-proposal execution and post-repair observations |
| trials/CASE-repN/validated/ | Semantic checks, sandbox before/after, feedback, final outcome |
| commands-main.jsonl, commands-sandbox.jsonl | Lab command outputs and durations |
| summary.csv, summary.json | One row per method/case/replicate, including errors |

The CSV reports first/final category and location correctness separately, observed final requirements, actual fault recovery, healthy action proposals/application, transport attempts, token usage, and timing. The sum reported as total_seconds is input collection + decision + validation + execution + post-verification. Validation includes sandbox deployment and cleanup. Main-lab recreation is harness setup and excluded. With the shared first response, initial API latency is attributed to both logical arms; it was physically requested once. Do not sum logical per-arm token counts to infer actual billing; count unique first-api and feedback call logs instead.

API and infrastructure errors remain in the output. Report their counts separately from conditional diagnosis accuracy; do not silently discard them or label every provider outage a reasoning mistake. A rejected proposal leaves the main state unchanged and still gets a measured final check. Accepted proposals can still fail the independent main post-check, which is recorded as a failed outcome.

The records contain validation decisions and measured outcomes. They do NOT independently establish false-rejection or harmful-repair-prevention rates: a semantically rejected candidate is not applied simply to measure its counterfactual effect. Such claims require an additional controlled candidate-adjudication experiment. Nor do six successful smoke cases establish high reliability.

Rebuild a summary for an interrupted run:

```bash
python experiment.py summary runs/paired-route
```

If interrupted before cleanup completes, stop only that run's labs:

```bash
python -m kathara lclean -d runs/paired-route/runtime/main
python -m kathara lclean -d runs/paired-route/runtime/sandbox
```

Do not use broad Docker prune/wipe commands. To retry, choose a new output directory.

## 10. Export the completed run

In Ubuntu:

```bash
cd ~/network-diagnosis-stage2
tar -czf ~/network-diagnosis-stage2-results.tar.gz runs PILOT_REVIEW.md pilot-review.csv
```

In Windows PowerShell:

```powershell
scp -P 2223 user@127.0.0.1:~/network-diagnosis-stage2-results.tar.gz "$env:USERPROFILE\Downloads\"
```

The runner reads your API key from the environment and does not save it. Avoid adding keys to source files or archive contents.

## Validation performed while preparing this package

- Replayed all 11 uploaded evidence files and reviewed the six actual Gemini response records.
- Passed 25 offline tests covering real pilot parsing, wrong-IP classification, interface-plus-route repair, failed/no-op repairs, incomplete evidence, performance limits, action scope, malicious parameters, prompt label exclusion, paired proposals, feedback, API failures, summary generation, and command argument boundaries.
- Verified Python syntax and conversion of the structured proposal through Google Gen AI SDK 3.6.1, without making an API call.
- Did not execute Docker, Kathara deployment, or new Gemini requests here. Your VM smoke check remains required.

## References

- Kathara exec: https://www.kathara.org/man-pages/kathara-exec.1.html
- Kathara lab configuration: https://www.kathara.org/man-pages/kathara-lab.conf.5.html
- Google Gen AI SDK: https://googleapis.github.io/python-genai/
- NetConfEval: https://github.com/RedHatResearch/conext24-NetConfEval
