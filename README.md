# Exact Set Cover Benchmark (Python)

[![make.fun · u-luna-dev-exact-set-cover-benchmark-python-1efc1918](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![rank](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/hanaich/makefun-exact-set-cover/rank.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![reward](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/hanaich/makefun-exact-set-cover/reward.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)

Finds the exact minimum number of subsets covering the universe for
every instance in a batch (`-1` when some element is in no subset),
as fast as possible in pure Python 3.13 (standard library only).

## Approach

- Universes (≤ 40 elements) and subsets are Python-int bitmasks.
  Empty, duplicated and contained subsets are dropped up front.
- A greedy widest-gain cover gives an upper bound; subset-width and
  element-packing bounds give a lower bound.  The solver then probes
  cover existence at the lower bound, then one more, and so on.
- The probe branches on a scarcely-offered uncovered element, with
  exclusion ordering so each cover is reached by exactly one path,
  and forced subsets are taken in place.
- All subset gains are tallied at once with packed byte-per-subset
  integers summed through precomputed 8-element block tables.  If
  the largest `quota` gains cannot cover the uncovered count the
  node is pruned, and a reduced-cost cut derived from the slack in
  that bound discards branches that cannot be in any cover within
  quota.

## I/O

Reads the single batch file in `$MAKEFUN_INPUT_DIR` (default
`/input`) and writes one answer per line to the matching `.out`
file in `$MAKEFUN_OUTPUT_DIR` (default `/output`).

## License

MIT — see [LICENSE](LICENSE).
