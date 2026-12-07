# LLM-Assisted Network Fault Diagnosis with Sandbox Validation

Code, test cases and results for the COE 540 course project (KFUPM, December 2026):

> H. R. Khan and M. Raneesh, "LLM-Assisted Network Fault Diagnosis with Sandbox Validation," Course Project Report, COE 540, King Fahd University of Petroleum & Minerals, Dec. 2026.

Repository: https://github.com/hamzakhanpvt/llm-network-diagnosis

A small emulated network (two hosts and two routers, built with [Kathará](https://www.kathara.org/)) is broken in a known way. Three methods then try to repair it from the same collected information:

| Method | What it does |
|---|---|
| `rules` | Compares the network with its intended configuration and fixes every difference |
| `llm` | Sends the information to Gemini and applies its repair directly |
| `validated` | Tests Gemini's repair on a separate copy of the faulty network (a sandbox) first; one retry after feedback |
| `checked` | Same as `validated` but without the sandbox (used to test what the sandbox adds) |

All repairs are limited to four actions: `set_link_up`, `set_ipv4`, `ensure_route` and `clear_netem`. No method can run arbitrary commands.

## Repository layout

| Path | Contents |
|---|---|
| `experiment.py` | Runs trials: injects faults, collects information, calls each method, measures recovery |
| `engine.py` | Data formats, the rule-based method, the recovery checks and the Gemini instructions |
| `runtime.py` | Starts and stops Kathará networks, applies actions, calls the Gemini service |
| `challenge.py` | Tests the validator alone with 14 hand-written repairs |
| `analyze.py` | Combines run folders into the tables used in the paper |
| `run_extension.sh` | One command per experiment (see below) |
| `topology.json`, `lab-template/` | The test network and its intended configuration |
| `test_*.py` | 62 offline tests (no Docker, no API key needed) |
| `pilot_archive/` | The original prototype |
| `results/` | Analysis tables and each run's settings (`run.json`) and summary (`summary.csv`) |
| `docs/` | Step-by-step VM setup guide and notes |

The full raw logs of every trial (every command, Gemini request and answer, and network snapshot) are attached to the repository's **Releases** page as `raw-runs.tar.gz`.

## Requirements

- Linux with Docker (we used an Ubuntu Server VM with 4 cores and 8 GB memory)
- Python 3.14 (tested with 3.14.4)
- Kathará 3.8.4 and the `kathara/base` image; each run records the exact image digest in `run.json`
- A Gemini API key, only for the `llm`, `validated` and `checked` methods

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-pinned.txt     # exact versions we used
```

## Quick checks

```bash
./run_extension.sh tests        # 62 offline tests, about 1 second
./run_extension.sh smoke        # live network check without Gemini, about 15 minutes
```

## Reproducing the experiments in the paper

Set the key in your shell only; never write it into a file:

```bash
read -rsp "Gemini API key: " GEMINI_API_KEY && export GEMINI_API_KEY && echo
export GEMINI_MODEL=gemini-3.5-flash-lite
```

| Paper section | Command | Seed |
|---|---|---|
| Main comparison, familiar cases (first run) | `python experiment.py run --cases healthy route-r1 ip-r2 interface-r1 delay-r1 loss-r1 --methods rules llm validated --count 100 --repeats 1 --repair-retries 1 --seed 540 --out runs/six-case-comparison` | 540 |
| Main comparison, held-out cases | `./run_extension.sh heldout` | 540 |
| Main comparison, two more runs of familiar cases | `./run_extension.sh repeats` | 541 |
| Repeated runs on the hardest cases | `./run_extension.sh compare` (the v1 part) | 541 |
| What does the sandbox add? | `./run_extension.sh ablation` | 542 |
| Revised instructions (v2) | `./run_extension.sh compare` (the v2 part) and `./run_extension.sh finish-v2` | 541, 543 |
| Validator on its own | `python challenge.py run --suite full --count 100 --seed 540 --out runs/validator-challenge-full` | 540 |
| Tables | `./run_extension.sh analyze` | – |

Every command writes a new date-stamped folder under `runs/` and never overwrites earlier results. Gemini's answers vary between calls, so repeated runs will not match ours exactly; the saved logs show exactly what happened in each of our trials.

Recovery test used everywhere: 100 pings in each direction between h1 and h2, 0.2 s apart, with 0% loss and a mean round-trip time of at most 50 ms, plus checks that every intended address and route is present, every interface is up, forwarding is on and no netem setting remains.

## Authors

- Hamza Raza Khan, g202529470@kfupm.edu.sa
- Muhammed Raneesh, g202616980@kfupm.edu.sa (original prototype and validator)

Course: COE 540 Computer Networks, King Fahd University of Petroleum & Minerals.
