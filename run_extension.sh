#!/bin/bash
# Extension experiments for the network-diagnosis project.
# Usage: ./run_extension.sh <phase>
#   tests          offline tests (no Docker, no API)                         ~1 s
#   smoke          live lab check on route-r1, no API                       ~15 min
#   delaycheck     healthy vs 100 ms netem RTT check, no API                 ~5 min
#   smoke-heldout  rules-only live check of the 4 new faults, no API         ~1 h
#   heldout        9 held-out cases x 3 methods, 1 repeat (~18 Gemini calls) ~4 h
#   repeats        original 6 cases x 3 methods, 2 more repeats (~24 calls)  ~5.5 h
#   model2         held-out cases, LLM arms only, with a 2nd Gemini model     ~3 h
#                  (set GEMINI_MODEL2, e.g. a larger Flash model; ~18 calls)
#   refined        week-12 refinement: v2 prompt, LLM arms, 5 failed held-out
#                  cases + 2 regression checks (~20 calls)                  ~2 h
#   model2-retry   5 key held-out cases, LLM arms, GEMINI_MODEL2, max 2 tries per
#                  request to protect the 20/day quota (~10-15 calls)        ~1.5 h
#   compare        FINAL: v1 vs v2 prompt, 5 key held-out cases, 2 more repeats
#                  each, LLM arms (~40-60 calls)                             ~4.5 h
#   ablation       coordinator request: what does the sandbox add? 5 key held-out
#                  cases x (llm, validated, checked = quick check + rule feedback,
#                  no sandbox), 2 more repeats, prompt v1 (~20-30 calls)    ~4 h
#   finish-v2      complete the v2 prompt comparison: 5 key cases, LLM arms,
#                  2 repeats (~20-30 calls)                                 ~3 h
#   analyze        combine all runs into analysis/report.md                  ~1 s
# Each phase writes a NEW folder under runs/ (date-stamped), never overwriting earlier results.
set -euo pipefail
cd "$(dirname "$0")"
PHASE=${1:-}
STAMP=$(date +%Y%m%d-%H%M)
need_api() {
  [ -n "${GEMINI_API_KEY:-}${GOOGLE_API_KEY:-}" ] || { echo "Set GEMINI_API_KEY first"; exit 1; }
  [ -n "${GEMINI_MODEL:-}" ] || { echo "Set GEMINI_MODEL first (e.g. gemini-3.5-flash-lite)"; exit 1; }
}
case "$PHASE" in
  tests)
    python -m unittest test_stage2 test_challenge test_heldout test_ablation ;;
  smoke)
    python experiment.py smoke --cases route-r1 --count 20 --out runs/smoke-$STAMP ;;
  delaycheck)
    python experiment.py delaycheck --count 20 --out runs/delaycheck-$STAMP ;;
  smoke-heldout)
    # A FAIL here can be a real finding (e.g. the rules' mask-h1 repair may lose h1's default route).
    python experiment.py smoke --cases nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 --count 20 \
      --out runs/smoke-heldout-$STAMP || echo "Some held-out smoke cases failed; read smoke-failures.json"
    ;;
  heldout)
    need_api
    python experiment.py run \
      --cases route-r2 ip-r1 interface-r2 delay-r2 loss-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 \
      --methods rules llm validated --count 100 --repeats 1 --repair-retries 1 --seed 540 \
      --out runs/heldout-$STAMP ;;
  repeats)
    need_api
    # seed 541 gives new loss seeds and a new order; together with six-case-comparison this makes 3 repeats.
    python experiment.py run \
      --cases healthy route-r1 ip-r2 interface-r1 delay-r1 loss-r1 \
      --methods rules llm validated --count 100 --repeats 2 --repair-retries 1 --seed 541 \
      --out runs/repeats-$STAMP ;;
  model2)
    [ -n "${GEMINI_MODEL2:-}" ] || { echo "Set GEMINI_MODEL2 (the second model ID) first"; exit 1; }
    GEMINI_MODEL="$GEMINI_MODEL2" need_api
    GEMINI_MODEL="$GEMINI_MODEL2" python experiment.py run \
      --cases route-r2 ip-r1 interface-r2 delay-r2 loss-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 \
      --methods llm validated --count 100 --repeats 1 --repair-retries 1 --seed 540 \
      --out runs/model2-$STAMP ;;
  refined)
    need_api
    NETDIAG_PROMPT=v2 python experiment.py run \
      --cases interface-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 healthy route-r1 \
      --methods llm validated --count 100 --repeats 1 --repair-retries 1 --seed 540 --api-attempts 5 \
      --out runs/refined-v2-$STAMP ;;
  model2-retry)
    [ -n "${GEMINI_MODEL2:-}" ] || { echo "Set GEMINI_MODEL2 (the second model ID) first"; exit 1; }
    GEMINI_MODEL="$GEMINI_MODEL2" need_api
    GEMINI_MODEL="$GEMINI_MODEL2" python experiment.py run \
      --cases interface-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 \
      --methods llm validated --count 100 --repeats 1 --repair-retries 1 --seed 540 --api-attempts 2 \
      --out runs/model2-$STAMP ;;
  compare)
    need_api
    KEY="interface-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1"
    NETDIAG_PROMPT=v1 python experiment.py run --cases $KEY --methods llm validated --count 100 \
      --repeats 2 --repair-retries 1 --seed 541 --api-attempts 5 --out runs/compare-v1-$STAMP
    NETDIAG_PROMPT=v2 python experiment.py run --cases $KEY --methods llm validated --count 100 \
      --repeats 2 --repair-retries 1 --seed 541 --api-attempts 5 --out runs/compare-v2-$(date +%Y%m%d-%H%M) ;;
  ablation)
    need_api
    # Replicate 1 of all five cases runs first, then replicate 2, so a stopped run still covers every case.
    NETDIAG_PROMPT=v1 python experiment.py run \
      --cases interface-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 \
      --methods llm validated checked --count 100 --repeats 2 --repair-retries 1 --seed 542 \
      --api-attempts 5 --out runs/ablation-$STAMP ;;
  finish-v2)
    need_api
    NETDIAG_PROMPT=v2 python experiment.py run \
      --cases interface-r2 nexthop-r1 mask-h1 combo-r1-r2 firewall-r1 \
      --methods llm validated --count 100 --repeats 2 --repair-retries 1 --seed 543 \
      --api-attempts 5 --out runs/finish-v2-$STAMP ;;
  all-today)
    # ablation first (most important), then finish-v2 if time allows. Stop with Ctrl+C at any point.
    "$0" ablation || echo "ablation stopped early; partial results are kept"
    "$0" finish-v2 || echo "finish-v2 stopped early; partial results are kept" ;;
  analyze)
    RUNS=$(ls -d runs/six-case-comparison runs/heldout-* runs/repeats-* 2>/dev/null || true)
    python analyze.py $RUNS --out analysis
    M2=$(ls -d runs/model2-* 2>/dev/null || true)
    if [ -n "$M2" ]; then python analyze.py $M2 --out analysis-model2; fi
    R2=$(ls -d runs/refined-v2-* 2>/dev/null || true)
    if [ -n "$R2" ]; then python analyze.py $R2 --out analysis-refined; fi
    V1=$(ls -d runs/heldout-* runs/compare-v1-* 2>/dev/null || true)
    V2=$(ls -d runs/refined-v2-* runs/compare-v2-* 2>/dev/null || true)
    if ls -d runs/compare-v1-* >/dev/null 2>&1; then python analyze.py $V1 --out analysis-prompt-v1; fi
    if ls -d runs/compare-v2-* >/dev/null 2>&1; then python analyze.py $V2 --out analysis-prompt-v2; fi
    AB=$(ls -d runs/ablation-* 2>/dev/null || true)
    if [ -n "$AB" ]; then python analyze.py $AB --out analysis-ablation; fi
    FV=$(ls -d runs/finish-v2-* 2>/dev/null || true)
    if [ -n "$FV" ]; then python analyze.py $FV --out analysis-finish-v2; fi
    exit 0 ;;
  analyze-old)
    RUNS=$(ls -d runs/six-case-comparison runs/heldout-* runs/repeats-* 2>/dev/null || true)
    python analyze.py $RUNS --out analysis ;;
  *)
    sed -n 2,20p "$0"; exit 1 ;;
esac
