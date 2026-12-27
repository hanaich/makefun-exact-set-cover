"""Exact minimum set cover for one batch of instances.

A universe has at most 40 elements, so it fits in one Python int used
as a bitmask, and each subset ("sheet") is another such mask.  The
solver keeps only sheets that can matter (non-empty, not duplicated,
not contained in a wider sheet), brackets the answer between a greedy
cover from above and size/packing bounds from below, and then probes
whether a cover with the lower-bound number of sheets exists, then
one more, and so on.

The probe is a depth-first search over the still-uncovered mask.
Branching picks a scarcely-offered uncovered element; the branch
taking its i-th sheet also bans the earlier ones, so every cover is
reached by exactly one path.  Two devices keep the tree small:

* Every sheet's gain (how many uncovered elements it would newly
  cover) is tallied for all sheets at once.  Each element owns a
  packed integer with one byte per sheet, set where the sheet holds
  the element; summing the packed integers of the uncovered
  elements -- through precomputed tables over blocks of eight
  elements -- yields a bytes object whose j-th byte is sheet j's
  gain.  If the largest `quota` gains cannot add up to the number of
  uncovered elements, the node is dead.
* That same tally gives a reduced-cost cut: with slack = (sum of the
  largest `quota` gains) - (uncovered count), any sheet whose gain
  is below (smallest of those largest gains) - slack cannot belong
  to a cover within quota, so such branches are never taken.
"""

import os


def _solve_one(universe_size, raw_sheets):
    full = (1 << universe_size) - 1
    union = 0
    for sheet in raw_sheets:
        union |= sheet
    if union != full:
        return -1

    # Widest first; drop empties, duplicates and contained sheets.
    sheets = []
    for sheet in sorted(set(raw_sheets), key=int.bit_count, reverse=True):
        if sheet and not any(sheet & ~kept == 0 for kept in sheets):
            sheets.append(sheet)
    if sheets[0] == full:
        return 1
    count = len(sheets)
    widths = [sheet.bit_count() for sheet in sheets]
    widest = widths[0]

    # carriers[e]: bitmask over sheet indices holding element e.
    # neighbours[e]: every element sharing a sheet with e.
    # stamps[e]: packed byte-per-sheet tally contribution of e.
    carriers = [0] * universe_size
    neighbours = [0] * universe_size
    stamps = [0] * universe_size
    for index, sheet in enumerate(sheets):
        stamp = 1 << (8 * index)
        rest = sheet
        while rest:
            low = rest & -rest
            elem = low.bit_length() - 1
            carriers[elem] |= 1 << index
            neighbours[elem] |= sheet
            stamps[elem] |= stamp
            rest ^= low

    # Ledger tables: for each block of eight elements, the packed
    # tally of every sub-mask of the block, built by doubling.
    ledger = []
    for start in range(0, universe_size, 8):
        table = [0]
        for bit in range(min(8, universe_size - start)):
            stamp = stamps[start + bit]
            table += [entry + stamp for entry in table]
        ledger.append(table)
    while len(ledger) < 5:
        ledger.append([0])
    block0, block1, block2, block3, block4 = ledger

    def tally(uncovered):
        """Bytes whose j-th entry is sheet j's gain on `uncovered`."""
        packed = (block0[uncovered & 255]
                  + block1[(uncovered >> 8) & 255]
                  + block2[(uncovered >> 16) & 255]
                  + block3[(uncovered >> 24) & 255]
                  + block4[(uncovered >> 32) & 255])
        return packed.to_bytes(count, "little")

    # Ceiling: greedy widest-gain cover, read off the tally.
    uncovered = full
    ceiling = 0
    while uncovered:
        gains = tally(uncovered)
        uncovered &= ~sheets[gains.index(max(gains))]
        ceiling += 1

    # Floor: widest sheets must add up to the universe, and a packing
    # of elements no two sharing a sheet needs one sheet apiece.
    floor = 0
    running = 0
    for width in widths:
        running += width
        floor += 1
        if running >= universe_size:
            break
    degrees = [carriers[e].bit_count() for e in range(universe_size)]
    scarcest = sorted(range(universe_size), key=degrees.__getitem__)
    for order in (scarcest, scarcest[::-1]):
        blocked = 0
        packed = 0
        for elem in order:
            if not blocked >> elem & 1:
                packed += 1
                blocked |= neighbours[elem]
        if packed > floor:
            floor = packed
    if floor >= ceiling:
        return ceiling

    def probe(uncovered, live, quota):
        """True when `uncovered` fits in `quota` of the `live` sheets."""
        while True:
            if not uncovered:
                return True
            if quota == 0:
                return False
            need = uncovered.bit_count()
            if need > quota * widest:
                return False
            gains = tally(uncovered)
            cut = 0
            if quota < count:
                # Sum of the largest `quota` gains, counted by value.
                remaining = quota
                total = 0
                smallest_top = 0
                value = widest if widest < need else need
                while remaining and value:
                    hits = gains.count(value)
                    if hits:
                        take = hits if hits < remaining else remaining
                        total += take * value
                        remaining -= take
                        smallest_top = value
                    value -= 1
                if total < need:
                    return False
                # Sheets gaining less than this cannot be in a cover
                # within quota (see module docstring).
                cut = smallest_top - (total - need)
            if quota == 1:
                rest = live
                while rest:
                    low = rest & -rest
                    if uncovered & ~sheets[low.bit_length() - 1] == 0:
                        return True
                    rest ^= low
                return False
            # Branch element: among the first few uncovered elements
            # in scarcest-first order, the one with fewest live
            # carriers right now.
            branch = 0
            branch_width = 65
            seen = 0
            for elem in scarcest:
                if uncovered >> elem & 1:
                    offered = carriers[elem] & live
                    width = offered.bit_count()
                    if width < branch_width:
                        branch_width = width
                        branch = offered
                    seen += 1
                    if seen >= 4 or branch_width <= 1:
                        break
            if not branch:
                return False
            if branch & (branch - 1) == 0:
                # Forced sheet: take it and keep looping in place.
                index = branch.bit_length() - 1
                uncovered &= ~sheets[index]
                live &= ~branch
                quota -= 1
                continue
            break
        choices = []
        rest = branch
        while rest:
            low = rest & -rest
            choices.append(low.bit_length() - 1)
            rest ^= low
        if cut > 1:
            choices = [index for index in choices if gains[index] >= cut]
            if not choices:
                return False
        choices.sort(key=gains.__getitem__, reverse=True)
        banned = 0
        for index in choices:
            bit = 1 << index
            if probe(uncovered & ~sheets[index],
                     live & ~bit & ~banned, quota - 1):
                return True
            banned |= bit
        return False

    every_sheet = (1 << count) - 1
    for target in range(floor, ceiling):
        if probe(full, every_sheet, target):
            return target
    return ceiling


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as handle:
        numbers = list(map(int, handle.read().split()))
    pos = 1
    answers = []
    for _ in range(numbers[0]):
        universe_size = numbers[pos]
        sheet_count = numbers[pos + 1]
        pos += 2
        raw_sheets = []
        for _ in range(sheet_count):
            width = numbers[pos]
            sheet = 0
            for elem in numbers[pos + 1:pos + 1 + width]:
                sheet |= 1 << elem
            pos += 1 + width
            raw_sheets.append(sheet)
        answers.append(str(_solve_one(universe_size, raw_sheets)))
    os.makedirs(out_dir, exist_ok=True)
    stem = name.rsplit(".", 1)[0]
    with open(os.path.join(out_dir, stem + ".out"), "w") as handle:
        handle.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
