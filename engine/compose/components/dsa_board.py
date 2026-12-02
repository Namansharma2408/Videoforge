"""Responsive algorithm boards with narration-timed rows and optional array swaps."""
from manim import DOWN, PI, ArcBetweenPoints, FadeIn, FadeOut, MoveAlongPath, VGroup

from engine.compose import kit as K


def _board(frame, vertical):
    width = 7.1 if vertical else 13.0
    title = K.wrap(frame["title"], 56 if vertical else 60, width, weight="HEAVY")
    content = VGroup(title)
    arrays = []
    for row in frame.get("rows", []):
        values = row["values"]
        cell = min(1.05 if vertical else 1.25, (width - 0.14 * (len(values) - 1)) / len(values))
        array = K.ArrayV(values, cell=cell, size=40 if vertical else 48)
        for index, (box, value) in enumerate(zip(array.cells, array.vals)):
            if index in row.get("fixed", []):
                box.set_stroke(K.col("good"), 3).set_fill(K.col("good_deep"), 1)
                value.set_color(K.col("good"))
            if str(index) in row.get("marks", {}):
                color = row["marks"][str(index)].get("color", "accent")
                box.set_stroke(K.col(color), 5)
        # Put pointer names below the index labels, so vertically stacked rows stay readable.
        pointers = VGroup()
        for index, mark in row.get("marks", {}).items():
            pointer = K.M(mark["label"], 23, mark.get("color", "accent"))
            pointer.next_to(array.idx[int(index)], DOWN, buff=0.11)
            pointers.add(pointer)
        label = K.T(row["label"], 24, "muted", "HEAVY")
        group = VGroup(label, VGroup(array, pointers)).arrange(DOWN, buff=0.21)
        content.add(group)
        arrays.append(array)
    for note in frame.get("notes", []):
        content.add(K.wrap(note, 34 if vertical else 33, width, weight="MEDIUM", color="warm"))
    content.arrange(DOWN, buff=0.46 if vertical else 0.28)
    if content.height > (9.0 if vertical else 6.65):
        content.scale_to_fit_height(9.0 if vertical else 6.65)
    content.move_to([0, 1.0 if vertical else -0.1, 0])
    return content, arrays


def play(scene, plan):
    board = None
    arrays = []
    vertical = plan["format"] == "reel_9x16"
    for frame in plan["frames"]:
        scene.at(scene.m(frame["line"]))
        next_board, next_arrays = _board(frame, vertical)
        if board is None:
            scene.play(FadeIn(next_board, shift=DOWN * 0.12), run_time=0.35)
        else:
            if "swap" in frame:
                first, second = frame["swap"]
                a, b = arrays[0].vals[first], arrays[0].vals[second]
                start, end = a.get_center(), b.get_center()
                scene.play(MoveAlongPath(a, ArcBetweenPoints(start, end, angle=PI / 4)),
                           MoveAlongPath(b, ArcBetweenPoints(end, start, angle=PI / 4)), run_time=0.5)
            scene.play(FadeOut(board), FadeIn(next_board), run_time=0.25)
        board, arrays = next_board, next_arrays
    scene.leave(board)
