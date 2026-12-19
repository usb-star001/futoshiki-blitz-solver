import os
import sys

sys.setrecursionlimit(10000)

# Domain masks hold values 1..8 in bits 0..7, so 256-entry tables cover
# every mask a domain can take.
POP = [bin(i).count("1") for i in range(256)]
BITS = [tuple(1 << b for b in range(8) if i >> b & 1) for i in range(256)]
MINV = [(i & -i).bit_length() if i else 0 for i in range(256)]
MAXV = [i.bit_length() for i in range(256)]
DIGITS = ("", "1", "2", "3", "4", "5", "6", "7", "8")

_STRUCT = {}


def struct_for(n):
    """Per-size geometry: peers, units, and 64-bit masks over cells."""
    got = _STRUCT.get(n)
    if got is not None:
        return got
    peers = []
    units = []
    for r in range(n):
        units.append(tuple(r * n + c for c in range(n)))
    for c in range(n):
        units.append(tuple(r * n + c for r in range(n)))
    for r in range(n):
        for c in range(n):
            ps = [r * n + cc for cc in range(n) if cc != c]
            ps += [rr * n + c for rr in range(n) if rr != r]
            peers.append(tuple(ps))
    cell_units = [(i // n, n + i % n) for i in range(n * n)]
    peer_mask = []
    for ps in peers:
        m = 0
        for p in ps:
            m |= 1 << p
        peer_mask.append(m)
    unit_masks = []
    for unit in units:
        m = 0
        for i in unit:
            m |= 1 << i
        unit_masks.append(m)
    got = (peers, units, cell_units, peer_mask, unit_masks)
    _STRUCT[n] = got
    return got


def propagate(dom, stack, unsolved, ctx):
    """Drain the work stack, then hidden singles and naked subsets.

    ctx bundles the per-puzzle tables: (full, peers, units, cell_units,
    unit_masks, smaller_of, larger_of). Returns (ok, unsolved_mask).
    """
    full, peers, units, cell_units, unit_masks, smaller_of, larger_of = ctx
    nunits = len(units)
    dirty_flags = bytearray(nunits)
    dirty_list = []
    in_stack = bytearray(len(dom))
    for i in stack:
        in_stack[i] = 1
        for u in cell_units[i]:
            if not dirty_flags[u]:
                dirty_flags[u] = 1
                dirty_list.append(u)
    while True:
        while stack:
            i = stack.pop()
            in_stack[i] = 0
            d = dom[i]
            if d == 0:
                return False, unsolved
            if d & (d - 1) == 0:
                unsolved &= ~(1 << i)
                for p in peers[i]:
                    if dom[p] & d:
                        nd = dom[p] & ~d
                        if nd == 0:
                            return False, unsolved
                        dom[p] = nd
                        if nd & (nd - 1) == 0:
                            unsolved &= ~(1 << p)
                        if not in_stack[p]:
                            in_stack[p] = 1
                            stack.append(p)
                        for u in cell_units[p]:
                            if not dirty_flags[u]:
                                dirty_flags[u] = 1
                                dirty_list.append(u)
            keep_above = full ^ ((1 << MINV[d]) - 1)
            for j in smaller_of[i]:
                nd = dom[j] & keep_above
                if nd != dom[j]:
                    if nd == 0:
                        return False, unsolved
                    dom[j] = nd
                    if nd & (nd - 1) == 0:
                        unsolved &= ~(1 << j)
                    if not in_stack[j]:
                        in_stack[j] = 1
                        stack.append(j)
                    for u in cell_units[j]:
                        if not dirty_flags[u]:
                            dirty_flags[u] = 1
                            dirty_list.append(u)
            keep_below = (1 << (MAXV[d] - 1)) - 1
            for j in larger_of[i]:
                nd = dom[j] & keep_below
                if nd != dom[j]:
                    if nd == 0:
                        return False, unsolved
                    dom[j] = nd
                    if nd & (nd - 1) == 0:
                        unsolved &= ~(1 << j)
                    if not in_stack[j]:
                        in_stack[j] = 1
                        stack.append(j)
                    for u in cell_units[j]:
                        if not dirty_flags[u]:
                            dirty_flags[u] = 1
                            dirty_list.append(u)
        if not dirty_list:
            return True, unsolved
        todo = dirty_list
        dirty_list = []
        for u in todo:
            dirty_flags[u] = 0
        # Hidden singles: fold each unit's domains into seen-once/twice.
        for u in todo:
            if unit_masks[u] & unsolved == 0:
                continue
            unit = units[u]
            once = 0
            twice = 0
            for i in unit:
                d = dom[i]
                twice |= once & d
                once |= d
            if once != full:
                return False, unsolved
            hidden = once & ~twice
            if hidden:
                for i in unit:
                    hit = dom[i] & hidden
                    if hit and dom[i] != hit:
                        if hit & (hit - 1):
                            return False, unsolved
                        dom[i] = hit
                        unsolved &= ~(1 << i)
                        if not in_stack[i]:
                            in_stack[i] = 1
                            stack.append(i)
                        for uu in cell_units[i]:
                            if not dirty_flags[uu]:
                                dirty_flags[uu] = 1
                                dirty_list.append(uu)
        if stack:
            continue
        if unsolved == 0:
            return True, unsolved
        # Naked pairs and triples on the units that changed.
        progressed = False
        for u in todo:
            if (unit_masks[u] & unsolved).bit_count() < 3:
                continue
            unit = units[u]
            seen_pair = []
            for i in unit:
                d = dom[i]
                if POP[d] == 2:
                    other = -1
                    for pd, pi in seen_pair:
                        if pd == d:
                            other = pi
                            break
                    if other >= 0:
                        for j in unit:
                            if j != i and j != other and dom[j] & d:
                                nd = dom[j] & ~d
                                if nd == 0:
                                    return False, unsolved
                                dom[j] = nd
                                if nd & (nd - 1) == 0:
                                    unsolved &= ~(1 << j)
                                if not in_stack[j]:
                                    in_stack[j] = 1
                                    stack.append(j)
                                progressed = True
                                for uu in cell_units[j]:
                                    if not dirty_flags[uu]:
                                        dirty_flags[uu] = 1
                                        dirty_list.append(uu)
                    else:
                        seen_pair.append((d, i))
            small = [i for i in unit if POP[dom[i]] <= 3]
            m = len(small)
            if m >= 3 and (unit_masks[u] & unsolved).bit_count() >= 4:
                for x in range(m):
                    for y in range(x + 1, m):
                        u2 = dom[small[x]] | dom[small[y]]
                        if POP[u2] > 3:
                            continue
                        for z in range(y + 1, m):
                            union = u2 | dom[small[z]]
                            if POP[union] == 3:
                                for j in unit:
                                    if (j != small[x] and j != small[y]
                                            and j != small[z] and dom[j] & union):
                                        nd = dom[j] & ~union
                                        if nd == 0:
                                            return False, unsolved
                                        dom[j] = nd
                                        if nd & (nd - 1) == 0:
                                            unsolved &= ~(1 << j)
                                        if not in_stack[j]:
                                            in_stack[j] = 1
                                            stack.append(j)
                                        progressed = True
                                        for uu in cell_units[j]:
                                            if not dirty_flags[uu]:
                                                dirty_flags[uu] = 1
                                                dirty_list.append(uu)
        if stack:
            continue
        if not progressed:
            return True, unsolved


def search(dom, unsolved, ctx, peer_mask, ineq_deg):
    # Branch on the fewest-values cell; ties go to the cell touching the
    # most unsolved peers (inequality neighbours count extra via ineq_deg).
    best = -1
    best_pop = 99
    best_deg = -1
    for i, d in enumerate(dom):
        pc = POP[d]
        if pc > 1:
            if pc < best_pop:
                best_pop = pc
                best = i
                best_deg = (peer_mask[i] & unsolved).bit_count() + ineq_deg[i]
            elif pc == best_pop:
                deg = (peer_mask[i] & unsolved).bit_count() + ineq_deg[i]
                if deg > best_deg:
                    best_deg = deg
                    best = i
    if best < 0:
        return dom
    # Try the most constraining value first: the one appearing in the
    # most unsolved peers' domains fails fastest when it is wrong.
    pm = peer_mask[best] & unsolved
    bits = BITS[dom[best]]
    if len(bits) == 2:
        hits0 = 0
        hits1 = 0
        mm = pm
        while mm:
            bb = mm & -mm
            mm ^= bb
            pd = dom[bb.bit_length() - 1]
            if pd & bits[0]:
                hits0 += 1
            if pd & bits[1]:
                hits1 += 1
        ordered = (bits[0], bits[1]) if hits0 >= hits1 else (bits[1], bits[0])
    else:
        scored = []
        for bit in bits:
            hits = 0
            mm = pm
            while mm:
                bb = mm & -mm
                mm ^= bb
                if dom[bb.bit_length() - 1] & bit:
                    hits += 1
            scored.append((hits, bit))
        scored.sort(reverse=True)
        ordered = [bit for _, bit in scored]
    for bit in ordered:
        nxt = dom[:]
        nxt[best] = bit
        ok, nuns = propagate(nxt, [best], unsolved & ~(1 << best), ctx)
        if ok:
            got = search(nxt, nuns, ctx, peer_mask, ineq_deg)
            if got is not None:
                return got
    return None


def solve_puzzle(n, givens, edges):
    full = (1 << n) - 1
    peers, units, cell_units, peer_mask, unit_masks = struct_for(n)
    smaller_of = [[] for _ in range(n * n)]
    larger_of = [[] for _ in range(n * n)]
    ineq_deg = [0] * (n * n)
    for a, b in edges:
        smaller_of[a].append(b)
        larger_of[b].append(a)
        ineq_deg[a] += 1
        ineq_deg[b] += 1
    # Seed domains from the givens. Inequality bounds (longest chains of
    # cells that must be smaller/larger) need no separate pass: seeding the
    # work stack with every inequality endpoint lets the arc trims in
    # propagate() reach the same fixpoint, since each trim raises a
    # neighbour's minimum or lowers its maximum exactly as the chain
    # bounds would.
    dom = [full] * (n * n)
    unsolved = (1 << (n * n)) - 1
    in_stack = bytearray(n * n)
    stack = []
    for i, g in enumerate(givens):
        if g:
            dom[i] = 1 << (g - 1)
            unsolved &= ~(1 << i)
            in_stack[i] = 1
            stack.append(i)
    for a, b in edges:
        if not in_stack[a]:
            in_stack[a] = 1
            stack.append(a)
        if not in_stack[b]:
            in_stack[b] = 1
            stack.append(b)
    ctx = (full, peers, units, cell_units, unit_masks, smaller_of, larger_of)
    ok, unsolved = propagate(dom, stack, unsolved, ctx)
    if not ok:
        return None
    return search(dom, unsolved, ctx, peer_mask, ineq_deg)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(os.listdir(in_dir))
    in_name = None
    for name in names:
        if name.endswith(".in"):
            in_name = name
            break
    if in_name is None:
        in_name = names[0]
    with open(os.path.join(in_dir, in_name), "rb") as fh:
        data = fh.read()
    ints = list(map(int, data.split()))
    out_lines = []
    t = ints[0] if ints else 0
    pos = 1
    for _ in range(t):
        n = ints[pos]
        k = ints[pos + 1]
        pos += 2
        givens = ints[pos:pos + n * n]
        pos += n * n
        edges = []
        for _ in range(k):
            r1 = ints[pos]
            c1 = ints[pos + 1]
            r2 = ints[pos + 2]
            c2 = ints[pos + 3]
            pos += 4
            edges.append((r1 * n + c1, r2 * n + c2))
        solved = solve_puzzle(n, givens, edges)
        for r in range(n):
            base = r * n
            out_lines.append(" ".join(DIGITS[solved[base + c].bit_length()]
                                      for c in range(n)))
    os.makedirs(out_dir, exist_ok=True)
    out_name = in_name[:-3] + ".out" if in_name.endswith(".in") else in_name + ".out"
    with open(os.path.join(out_dir, out_name), "w") as fh:
        fh.write("\n".join(out_lines))
        if out_lines:
            fh.write("\n")


if __name__ == "__main__":
    main()
