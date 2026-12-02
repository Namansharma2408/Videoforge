"""hashmap_walk: step-by-step dry run of a one-pass array scan with a lookup table.

For each step: move pointer i -> compute `need` -> look it up in the table -> store or hit.
Data:
  array, target; name ("nums"), target_label ("target")
  table: {"title": "seen", "subtitle": "hash map", "columns": ["value", "index"]}
  labels: {"i": "i", "num": "num", "need": "need"}
  steps: [{"index": 0, "need": {"expr": "9 − 4", "value": "5"}, "query": "5 in seen?",
           "hit": null | <index found in the table>, "store": [key, value]}]
  result: "[2, 3]"; result_label: "return"
  compare: [{"label": "Brute force", "value": "8 checks", "color": "accent"}, ...]
Moments: start, sN.move, sN.need, sN.check, sN.store (N = step position), found, compare.
"""
from manim import (DOWN, LEFT, RIGHT, UP, Create, FadeIn, FadeOut, Flash, LaggedStart, SurroundingRectangle,
                   VGroup)

from engine.compose import kit as K


def play(s, P):
    nums, target = P["array"], P["target"]
    lb = {"i": "i", "num": "num", "need": "need", **P.get("labels", {})}
    tb = P.get("table", {})
    arr = K.ArrayV(nums, cell=1.1, size=44, name=P.get("name", "nums")).move_to([-3.3, 1.15, 0])
    tgt = VGroup(K.M(f"{P.get('target_label', 'target')} =", 26, "muted"), K.T(str(target), 38, "accent", "HEAVY"))
    tgt.arrange(RIGHT, buff=0.2).next_to(arr.cells, UP, buff=0.8).align_to(arr.cells, LEFT)
    mp = K.TableV(tb.get("title", "seen"), tb.get("subtitle", "hash map"), tuple(tb.get("columns", ("value", "index"))),
                  rows=len(nums)).move_to([4.75, 0, 0]).align_to([0, 3.05, 0], UP)
    work = K.card(7.9, 2.9).move_to([-3.3, -2.15, 0])
    wl = K.T("CURRENT STEP", 20, "muted", "HEAVY").next_to(work.get_corner(LEFT + UP), DOWN + RIGHT, buff=0.3)
    s.at(s.m("start"))
    s.play(FadeIn(arr, shift=UP * 0.2), FadeIn(tgt), run_time=0.6)
    s.play(FadeIn(mp, shift=LEFT * 0.3), FadeIn(work), FadeIn(wl), run_time=0.5)
    empty = mp.make_empty()
    s.play(FadeIn(empty), run_time=0.3)

    pi = K.pointer(lb["i"], "accent")
    x0 = work.get_left()[0] + 0.45
    ys = [work.get_center()[1] + 0.45, work.get_center()[1] - 0.15, work.get_center()[1] - 0.85]
    slots = [None, None, None]
    rows, keys = [], []

    def put(slot, mob):
        mob.move_to([0, ys[slot], 0]).align_to([x0, 0, 0], LEFT)
        a = [FadeIn(mob, shift=UP * 0.12)]
        if slots[slot] is not None:
            a.append(FadeOut(slots[slot], shift=UP * 0.12))
        slots[slot] = mob
        return a

    hit = None
    for k, st in enumerate(P["steps"]):
        i = st["index"]
        s.at(s.m(f"s{k}.move"))
        anims = []
        if k == 0:
            pi.next_to(arr.cells[i], UP, buff=0.12)
            anims.append(FadeIn(pi, shift=DOWN * 0.2))
        else:
            prev = P["steps"][k - 1]["index"]
            anims += [pi.animate.move_to(K.ptr_to(pi, arr.cells[i])),
                      arr.cells[prev].animate.set_stroke("#55555E", 3).set_fill("#101013", 1),
                      arr.vals[prev].animate.set_opacity(0.55)]
        anims.append(arr.mark(i, "accent", "panel", 5))
        l0 = VGroup(K.M(f"{lb['i']} = {i}", 32, "muted"), K.M(f"{lb['num']} =", 32, "muted"),
                    K.T(str(nums[i]), 40, "text", "HEAVY")).arrange(RIGHT, buff=0.3)
        l0[1:].shift(RIGHT * 0.3)
        anims += put(0, l0)
        for j in (1, 2):
            if slots[j] is not None:
                anims.append(FadeOut(slots[j]))
                slots[j] = None
        s.play(*anims, run_time=0.45)

        nd = st["need"]
        s.at(s.m(f"s{k}.need"))
        l1 = VGroup(K.M(f"{lb['need']} =", 32, "warm"), K.M(nd["expr"], 32, "text"), K.M("=", 32, "muted"),
                    K.T(str(nd["value"]), 44, "warm", "HEAVY")).arrange(RIGHT, buff=0.25)
        s.play(*put(1, l1), run_time=0.4)

        s.at(s.m(f"s{k}.check"))
        found = st.get("hit") is not None
        q = K.M(st.get("query", f"{nd['value']} in {tb.get('title', 'seen')}?"), 32, "text")
        s.play(*put(2, q), run_time=0.3)
        verdict = VGroup(K.check_mark(found, 0.22), K.T(f"yes, index {st['hit']}" if found else "no", 30,
                                                       "good" if found else "accent", "HEAVY")).arrange(RIGHT, buff=0.2)
        verdict.next_to(q, RIGHT, buff=0.4)
        slots[2] = VGroup(q, verdict)
        probe = SurroundingRectangle(mp.box, color=K.C["warm"], buff=0.06, corner_radius=0.2, stroke_width=4)
        s.play(Create(probe), run_time=0.35)
        if found:
            row = rows[keys.index(str(nd["value"]))]
            s.play(FadeIn(verdict, scale=1.3), row[0].animate.set_stroke(K.C["good"], 4).set_fill(K.C["good_deep"], 1),
                   FadeOut(probe), run_time=0.45)
            hit = (st["hit"], i)
            break
        s.play(FadeIn(verdict, scale=1.3), FadeOut(probe), run_time=0.35)

        key, val = st["store"]
        s.at(s.m(f"s{k}.store"))
        row = mp.make_row(len(rows), key, val)
        fly = K.T(str(key), 44, "text", "HEAVY").move_to(arr.vals[i])
        extra = [FadeOut(empty)] if k == 0 else []
        s.play(fly.animate.move_to(row[1]).set_opacity(0.0), FadeIn(row, shift=LEFT * 0.4), *extra, run_time=0.55)
        s.remove(fly)
        rows.append(row)
        keys.append(str(key))

    shown = [arr, tgt, mp, *rows]
    if hit:
        a, b = hit
        res = VGroup(K.T(P.get("result_label", "return"), 34, "muted"), K.M(P["result"], 52, "good")).arrange(RIGHT, buff=0.3)
        rbox = K.card(res.width + 0.8, 1.1, stroke="good", fill="good_deep")
        rg = VGroup(rbox, res.move_to(rbox)).move_to(work)
        s.at(s.m("found"))
        s.play(arr.mark(a, "good", "good_deep"), arr.mark(b, "good", "good_deep"),
               arr.vals[a].animate.set_opacity(1).set_color(K.C["good"]), arr.vals[b].animate.set_color(K.C["good"]),
               FadeOut(pi), run_time=0.5)
        s.play(FadeOut(VGroup(*[x for x in slots if x is not None]), work, wl), run_time=0.3)
        s.play(FadeIn(rg, scale=0.8), run_time=0.45)
        s.play(Flash(rbox, color=K.C["good"], flash_radius=1.6, line_length=0.35), run_time=0.6)
        rest = list(range(b + 1, len(nums)))
        if rest:
            s.play(*[arr.cells[k].animate.set_opacity(0.35) for k in rest],
                   *[arr.vals[k].animate.set_opacity(0.35) for k in rest], run_time=0.5)
        shown.append(rg)
        if P.get("compare") and s.has("compare"):
            cmp = VGroup(*[VGroup(K.T(c["label"], 26, "muted"), K.T(c["value"], 34, c.get("color", "text"), "HEAVY"))
                           .arrange(DOWN, buff=0.1) for c in P["compare"]]).arrange(RIGHT, buff=1.2)
            s.at(s.m("compare"))
            s.play(rg.animate.shift(UP * 0.35), run_time=0.3)
            cmp.next_to(rg, DOWN, buff=0.35)
            s.play(LaggedStart(*[FadeIn(c, shift=UP * 0.2) for c in cmp], lag_ratio=0.6), run_time=1.2)
            shown.append(cmp)
    else:
        shown += [pi, work, wl, *[x for x in slots if x is not None]]
    s.leave(*shown)
