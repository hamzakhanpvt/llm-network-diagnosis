# Review of the uploaded pilot

These are six development examples on one fixed topology. They are not a held-out evaluation. The rules were written after these examples were available; their replay performance is a software check, not evidence of superiority over Gemini. No new API requests or live network runs were performed for this review.

| Injected condition | Gemini category | Exact category correct | Device/interface correct | Recorded API seconds | Rules replay category |
|---|---|---|---|---:|---|
| healthy | healthy | True | True | 7.787 | healthy |
| route | route | True | True | 3.783 | route |
| ip | route | False | True | 2.441 | ip |
| interface | interface | True | True | 1.953 | interface |
| delay | delay | True | True | 2.238 | delay |
| loss | loss | True | True | 2.075 | loss |

Gemini returned the expected fault category in 5/6 examples. It localized all six as expected, including none for the healthy case. The wrong-IP response used the wrong category even though its explanation recognized the wrong address. Keep category, location, and repair correctness as separate measures.

## Findings confirmed against raw evidence

- The wrong-IP observation retains R2's return route `10.10.1.0/24 via 10.10.12.1 dev eth0`. Gemini's claim that this route was missing is unsupported by the actual collected table.
- In the interface-down observation, R1 eth1 lacks the administrative UP flag and R1's static route to LAN2 is absent. Gemini's two-part recommendation (raise the interface and restore the route) is consistent with that evidence.
- The delay case reports mean ping RTTs of 217.543 ms and 297.746 ms despite a configured one-way delay of 100 ms. Record measured values; do not replace them with the nominal injected value. VM scheduling can contribute; this archive does not establish the cause of the additional latency.
- The loss case reports observed loss rates of 20% and 27%, with configured random loss of 20% on R1 eth1.
- The submitted post-repair files pass the offline intended-state checker, including addressing, routes, admin state, forwarding, no netem, zero measured loss, and average RTT below 50 ms. This is a check of saved observations, not a new recovery run.

## Limits

Original proposals are free text and were followed by manual reference repairs. Their recommendation success rate cannot be equated to observed manual recovery. The new structured-action experiment changes the prompt and output interface, so keep its results separate from this original pilot. API timings in this table are the original recorded request durations; they exclude collection and manual repair. Original failed API calls were not saved in the upload and cannot be reconstructed.

See `pilot-review.csv` for exact filenames and measurements. Original uploaded files are preserved in `pilot_archive/`.
