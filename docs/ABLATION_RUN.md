# Ablation and extra runs (coordinator request, Dec 6)

New method `checked` = Gemini + the validator's quick check + rule-based differences
from the original fault as feedback + one retry, but NO sandbox. Feedback lines use the
same style as the sandbox issues (e.g. "r2 eth0: delay or loss setting remains").
It cannot see side effects that appear only after a repair (e.g. mask-h1's lost default route).

Comparing `checked` with `validated` on the same first Gemini answer shows what the sandbox adds.

Phases (each writes a new folder under runs/, nothing is overwritten):
  ./run_extension.sh tests       62 offline tests
  ./run_extension.sh ablation    5 key cases x llm/validated/checked x 2 repeats   ~4 h
  ./run_extension.sh finish-v2   5 key cases x llm/validated x 2 repeats, prompt v2 ~3 h
  ./run_extension.sh all-today   ablation, then finish-v2
  ./run_extension.sh analyze
Partial runs are kept: summary.csv is rewritten after every method.
