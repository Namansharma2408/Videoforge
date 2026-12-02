"""pair_scan: brute-force pair search over an array with i/j pointers, a running sum,
a check counter, the nested-loop code and a complexity card.

The pairs are scanned in nested-loop order until array[i] + array[j] == target.
Data:
  array, target; name ("nums"), target_label ("target")
  code: [lines], code_file, language ("python")
  counter_label: "CHECKS"
  complexity: {"label": "TIME", "big": "O(n²)", "notes": ["n = 10,000", "≈ 50,000,000 checks"]}
Moments: show (default start), start, found, count, complexity, notes, end.
"""
from manim import DOWN, LEFT, RIGHT, UP, FadeIn, FadeTransform, Flash, Indicate, Transform, VGroup, Wiggle

from engine.compose import kit as K


def play(s, P):
    nums, target = P["array"], P["target"]
    arr = K.ArrayV(nums, cell=1.1, size=44, name=P.get("name", "nums")).move_to([-3.6, 0.95, 0])
    tgt = VGroup(K.M(f"{P.get('target_label', 'target')} =", 26, "muted"), K.T(str(target), 38, "accent", "HEAVY"))
    tgt.arrange(RIGHT, buff=0.2).next_to(arr.cells, UP, buff=0.8).align_to(arr.cells, LEFT)
    win = K.window(P["code"], P.get("code_file", "brute_force.py"), 6.9, 26, language=P.get("language", "python"))
    win.move_to([3.95, 1.55, 0]).align_to([0, 2.95, 0], UP)

    s.at(s.m("show", s.m("start")))
    s.play(FadeIn(arr, shift=UP * 0.2), FadeIn(tgt), run_time=0.6)
    s.play(FadeIn(win, shift=LEFT * 0.3), run_time=0.5)

    pairs, hit = [], None
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            pairs.append((i, j))
            if nums[i] + nums[j] == target:
                hit = (i, j)
                break
        if hit:
            break
    if not hit:
        raise ValueError("pair_scan: no pair in the array adds up to target")

    pi, pj = K.pointer("i", "accent"), K.pointer("j", "warm")
    pi.next_to(arr.cells[0], UP, buff=0.12)
    pj.next_to(arr.cells[1], UP, buff=0.12)
    counter = K.T("0", 64, "text", "HEAVY")
    cnt = VGroup(K.T(P.get("counter_label", "CHECKS"), 20, "muted", "HEAVY"), counter).arrange(DOWN, buff=0.08)
    cnt.move_to([-0.95, -1.9, 0])
    sum_box = K.card(5.6, 1.45).move_to([-4.6, -1.9, 0])
    t_start = s.m("start")
    s.at(t_start)
    s.play(FadeIn(pi, shift=DOWN * 0.2), FadeIn(pj, shift=DOWN * 0.2), FadeIn(sum_box), FadeIn(cnt), run_time=0.5)

    t0, t1 = t_start + 1.6, s.m("found") + 0.2
    step = (t1 - t0) / len(pairs)
    cur = None
    for k, (i, j) in enumerate(pairs):
        s.at(t0 + k * step)
        ok = (i, j) == hit
        sm = VGroup(K.T(str(nums[i]), 44, "accent", "HEAVY"), K.T("+", 38, "muted"), K.T(str(nums[j]), 44, "warm", "HEAVY"),
                    K.T("=", 38, "muted"), K.T(str(nums[i] + nums[j]), 44, "good" if ok else "text", "HEAVY"))
        sm.arrange(RIGHT, buff=0.22).move_to(sum_box).shift(LEFT * 0.45)
        new = VGroup(sm, K.check_mark(ok, 0.27).next_to(sm, RIGHT, buff=0.35))
        anims = [pi.animate.move_to(K.ptr_to(pi, arr.cells[i])), pj.animate.move_to(K.ptr_to(pj, arr.cells[j])),
                 Transform(counter, K.T(str(k + 1), 64, "text", "HEAVY").move_to(counter)),
                 FadeIn(new) if cur is None else FadeTransform(cur, new)]
        for q in range(len(nums)):
            if ok and q in (i, j):
                anims.append(arr.mark(q, "good", "good_deep"))
            elif q == i:
                anims.append(arr.mark(q, "accent", "panel", 4))
            elif q == j:
                anims.append(arr.mark(q, "warm", "panel", 4))
            else:
                anims.append(arr.mark(q, "#3A3A44", "panel", 3))
        s.play(*anims, run_time=min(0.45, step * 0.6))
        cur = new
    s.play(Flash(cur[1], color=K.C["good"], flash_radius=0.45), run_time=0.5)

    if s.has("count"):
        s.at(s.m("count"))
        s.play(Indicate(counter, color=K.C["accent"], scale_factor=1.35), run_time=0.8)

    shown = [arr, tgt, win, pi, pj, cnt, sum_box, cur]
    cx = P.get("complexity")
    if cx:
        box = K.card(6.9, 3.05, stroke="accent").next_to(win, DOWN, buff=0.35)
        big = K.T(cx["big"], 76, "accent", "HEAVY")
        head = VGroup(K.T(cx.get("label", "TIME"), 20, "muted", "HEAVY"), big).arrange(DOWN, aligned_edge=LEFT, buff=0.05)
        notes = VGroup(*[K.T(n, 28, "text" if k == 0 else "warm", "BOLD") for k, n in enumerate(cx.get("notes", []))])
        notes.arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        grp = VGroup(head, notes).arrange(RIGHT, buff=0.55).move_to(box)
        s.at(s.m("complexity"))
        s.play(FadeIn(box, shift=UP * 0.2), FadeIn(head, scale=1.2), run_time=0.5)
        if len(notes):
            s.at(s.m("notes", s.m("complexity") + 2.4))
            s.play(FadeIn(notes, shift=LEFT * 0.2), run_time=0.5)
        if s.has("end"):
            s.at(s.m("end"))
            s.play(Wiggle(big, scale_value=1.15), run_time=0.8)
        shown += [box, grp]
    s.leave(*shown)
