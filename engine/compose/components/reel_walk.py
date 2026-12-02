"""reel_walk (9:16): a fast dry run of a one-pass scan with a lookup table, one narration line per step.

Each step line (id "s0", "s1", ...) is split into four beats: move the pointer, compute need,
check the table, store (or hit). Same step data as hashmap_walk, so a spec can reuse it.
Data:
  array, target; name ("nums"), target_label ("target")
  table: {"title": "seen", "subtitle": "hash map", "columns": ["value", "index"]}
  labels: {"i": "i", "num": "num", "need": "need"}
  steps: [{"index": 0, "need": {"expr": "9 − 4", "value": "5"}, "hit": null | <index>, "store": [key, value]}]
  result: "[2, 3]"; result_label: "return"
Moments: start, sN (line of step N), found.
"""
from manim import DOWN, LEFT, RIGHT, UP, FadeIn, FadeOut, Flash, VGroup

from engine.compose import kit as K


def play(s, P):
    nums, target = P["array"], P["target"]
    lb = {"i": "i", "num": "num", "need": "need", **P.get("labels", {})}
    tb = P.get("table", {})
    arr = K.ArrayV(nums, cell=1.25, size=48, name=None)
    if arr.width > 8.2:
        arr.scale_to_fit_width(8.2)
    arr.move_to([0, 3.6, 0])
    tgt = VGroup(K.M(f"{P.get('target_label', 'target')} =", 30, "muted"), K.T(str(target), 44, "accent", "HEAVY"))
    tgt.arrange(RIGHT, buff=0.2).move_to([0, 5.65, 0])
    work = K.card(8.4, 2.5).move_to([0, 1.05, 0])
    n_rows = sum(1 for st in P["steps"] if st.get("store"))
    mp = K.TableV(tb.get("title", "seen"), tb.get("subtitle", "hash map"), tuple(tb.get("columns", ("value", "index"))),
                  width=6.4, rows=max(1, n_rows), row_h=0.64)
    mp.move_to([0, 0, 0]).align_to([0, -0.5, 0], UP)
    s.at(s.m("start"))
    s.play(FadeIn(tgt), FadeIn(arr, shift=UP * 0.2), run_time=0.45)
    s.play(FadeIn(work), FadeIn(mp, shift=UP * 0.2), run_time=0.4)

    pi = K.pointer(lb["i"], "accent")
    x0 = work.get_left()[0] + 0.45
    ys = [work.get_center()[1] + 0.7, work.get_center()[1], work.get_center()[1] - 0.7]
    slots = [None, None, None]
    rows, keys = [], []

    def put(slot, mob):
        if mob.width > 7.5:
            mob.scale_to_fit_width(7.5)
        mob.move_to([0, ys[slot], 0]).align_to([x0, 0, 0], LEFT)
        a = [FadeIn(mob, shift=UP * 0.1)]
        if slots[slot] is not None:
            a.append(FadeOut(slots[slot], shift=UP * 0.1))
        slots[slot] = mob
        return a

    hit = None
    for k, st in enumerate(P["steps"]):
        i, lid = st["index"], f"s{k}"
        t0 = s.m(lid)
        beat = max(0.55, (s.end_of(lid) - t0) / 4) if lid in P["line_ends"] else 0.8
        s.at(t0)
        anims = []
        if k == 0:
            pi.next_to(arr.cells[i], UP, buff=0.1)
            anims.append(FadeIn(pi, shift=DOWN * 0.2))
        else:
            prev = P["steps"][k - 1]["index"]
            anims += [pi.animate.move_to(K.ptr_to(pi, arr.cells[i])),
                      arr.cells[prev].animate.set_stroke("#55555E", 3).set_fill("#101013", 1),
                      arr.vals[prev].animate.set_opacity(0.55)]
        anims.append(arr.mark(i, "accent", "panel", 5))
        anims += put(0, VGroup(K.M(f"{lb['num']} =", 34, "muted"), K.T(str(nums[i]), 46, "text", "HEAVY")).arrange(RIGHT, buff=0.25))
        for j in (1, 2):
            if slots[j] is not None:
                anims.append(FadeOut(slots[j]))
                slots[j] = None
        s.play(*anims, run_time=0.35)

        nd = st["need"]
        s.at(t0 + beat)
        l1 = VGroup(K.M(f"{lb['need']} =", 34, "warm"), K.M(nd["expr"], 34, "text"), K.M("=", 34, "muted"),
                    K.T(str(nd["value"]), 46, "warm", "HEAVY")).arrange(RIGHT, buff=0.22)
        s.play(*put(1, l1), run_time=0.3)

        s.at(t0 + 2 * beat)
        found = st.get("hit") is not None
        verdict = VGroup(K.check_mark(found, 0.24),
                         K.T((f"{nd['value']} seen at index {st['hit']}" if found else f"{nd['value']} not seen"), 34,
                             "good" if found else "accent", "HEAVY")).arrange(RIGHT, buff=0.22)
        anims = put(2, verdict)
        if found:
            row = rows[keys.index(str(nd["value"]))]
            anims.append(row[0].animate.set_stroke(K.C["good"], 4).set_fill(K.C["good_deep"], 1))
        s.play(*anims, run_time=0.35)
        if found:
            hit = (st["hit"], i)
            break

        key, val = st["store"]
        s.at(t0 + 3 * beat)
        row = mp.make_row(len(rows), key, val)
        fly = K.T(str(key), 46, "text", "HEAVY").move_to(arr.vals[i])
        s.play(fly.animate.move_to(row[1]).set_opacity(0.0), FadeIn(row, shift=UP * 0.2), run_time=0.45)
        s.remove(fly)
        rows.append(row)
        keys.append(str(key))

    shown = [arr, tgt, mp, *rows, work, *[x for x in slots if x is not None]]
    if hit:
        a, b = hit
        res = VGroup(K.T(P.get("result_label", "return"), 36, "muted"), K.M(P["result"], 58, "good")).arrange(RIGHT, buff=0.3)
        rbox = K.card(res.width + 0.9, 1.25, stroke="good", fill="good_deep")
        rg = VGroup(rbox, res.move_to(rbox)).move_to(work)
        s.at(s.m("found", s.renderer.time + 0.2))
        s.play(arr.mark(a, "good", "good_deep"), arr.mark(b, "good", "good_deep"),
               arr.vals[a].animate.set_opacity(1).set_color(K.C["good"]), arr.vals[b].animate.set_color(K.C["good"]),
               FadeOut(pi), FadeOut(VGroup(work, *[x for x in slots if x is not None])), run_time=0.4)
        s.play(FadeIn(rg, scale=0.8), run_time=0.35)
        s.play(Flash(rbox, color=K.C["good"], flash_radius=1.6, line_length=0.35), run_time=0.5)
        shown = [arr, tgt, mp, *rows, rg]
    else:
        shown.append(pi)
    s.leave(*shown)
