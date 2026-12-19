# Futoshiki Blitz Solver

[![make.fun · u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/usb-star001/futoshiki-blitz-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/usb-star001/futoshiki-blitz-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

A fast Python 3.13 solver for Futoshiki: Latin-square grids (rows and
columns hold 1..N once) with inequality clues, N from 4 to 8, batches of
up to 32 puzzles per file. `main.py` reads the one file in `/input` and
writes the solved grids to `/output` (directory names overridable with
`MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` for local testing).

## Design

- Each cell's candidates are a bitmask (values 1..N in bits 0..7), with
  256-entry tables for population count, bit lists, and min/max value.
- Propagation runs off a work stack of changed cells: a singleton's value
  leaves its row/column peers, and each inequality `a < b` trims `b` to
  values above `min(a)` and `a` to values below `max(b)`. Seeding the
  stack with every inequality endpoint makes those trims reach the same
  fixpoint as longest-path chain bounds.
- When the stack drains, dirty rows/columns get a hidden-singles pass
  (seen-once/seen-twice bit folds; a value with no cell fails the branch),
  then naked pairs and naked triples.
- Search branches on the fewest-values cell, ties broken by the most
  unsolved peers (inequality neighbours add degree), and tries the most
  constraining value first (the value appearing in the most unsolved
  peers fails fastest when wrong). Domains are copied per branch; output
  is deterministic.

The design was picked from a 32-variant sweep (propagation depth x search
ordering x representation) and refined over six further rounds; a
candidate-mask (SWAR-style) representation was implemented and measured
slower at these grid sizes, so the final solver keeps plain domain masks.

## Audit numbers (local, Python 3.12)

- Correctness: 3/3 kit examples token-exact; 67/67 generated
  unique-solution puzzles (N=4..8, 19 of them N=8, minimal-clue) match
  the generating solution and pass an independent constraint check;
  edge cases (fully given grid, K=0, maximum K, T=1, T=32) pass.
  Two runs byte-identical; runs clean as an unprivileged user with a
  read-only parent directory.
- Hard suite (33 generated N=7..8 minimal-clue puzzles): 3670 µs per
  puzzle, 0.067x a bitmask+queue+MRV baseline (55033 µs/puzzle) and
  0.463x the best leaderboard-pattern variant from the sweep
  (7934 µs/puzzle) — the fastest design measured.
- Kit examples end-to-end (subprocess CPU, trimmed mean over 7 runs,
  net of a do-nothing entry): 50664 µs locally; the live dev rank-3 bar
  at decision time was 23000 µs on make.fun's Python 3.13 graders.
  In-process solve time for the 41 kit puzzles was 18.6 ms.
