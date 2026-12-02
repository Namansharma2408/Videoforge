from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .base import ShotRenderer

ROOT = Path(__file__).resolve().parents[3]


class ManimRenderer(ShotRenderer):
    engine = "manim"

    def validate(self, shot: dict[str, Any]) -> list[str]:
        if shot.get("template") != "matrix_multiplication":
            return [f"unsupported Manim template: {shot.get('template')}"]
        exe = ROOT / ".venv/bin/manim"
        return [] if exe.exists() or shutil.which("manim") else ["Manim executable not found"]

    def prepare(self, shot: dict[str, Any], work: Path, width: int, height: int, fps: int) -> dict[str, Any]:
        work.mkdir(parents=True, exist_ok=True)
        data = shot.get("params", {})
        a = data.get("a", [[1, 2], [3, 4]])
        b = data.get("b", [[5, 6], [7, 8]])
        result = [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]
        (work / "verified_values.json").write_text(__import__("json").dumps({"a": a, "b": b, "product": result}, indent=2), encoding="utf-8")
        source = r'''from manim import *
class DocumentaryMatrix(Scene):
    def construct(self):
        self.camera.background_color = "#090B0E"
        a=[[1,2],[3,4]]; b=[[5,6],[7,8]]; c=[[19,22],[43,50]]
        accent="#DC5145"; warm="#F0C36B"; ink="#F1EEE7"
        def grid(vals, center, tone="#172126"):
            group=VGroup(); boxes=[]
            for i,row in enumerate(vals):
                rowboxes=[]
                for j,val in enumerate(row):
                    box=Square(side_length=.76,stroke_color="#536063",stroke_width=1.2,fill_color=tone,fill_opacity=.9)
                    box.move_to(center+RIGHT*j*.84+DOWN*i*.84)
                    number=Text(str(val),font_size=31,color=ink,weight=MEDIUM).move_to(box)
                    group.add(box,number); rowboxes.append(box)
                boxes.append(rowboxes)
            return group,boxes
        title=Text("One output cell",font_size=28,color=ink,weight=MEDIUM).to_edge(UP,buff=.50).to_edge(LEFT,buff=.72)
        ga,ab=grid(a,LEFT*3.45+UP*.05); gb,bb=grid(b,LEFT*.35+UP*.05); gc,cb=grid(c,RIGHT*3.05+UP*.05,"#18201F")
        mul=Text("×",font_size=36,color=accent).move_to(LEFT*1.91+UP*.05); eq=Text("=",font_size=36,color=accent).move_to(RIGHT*1.33+UP*.05)
        self.play(FadeIn(title,shift=DOWN*.08),FadeIn(ga),FadeIn(gb),FadeIn(mul),FadeIn(eq),run_time=1.0)
        self.wait(.5)
        # The selected row and column are the operands for the highlighted output.
        self.play(*[ab[0][j].animate.set_fill(accent,.8).set_stroke(accent,2) for j in range(2)],
                  *[bb[i][0].animate.set_fill(warm,.8).set_stroke(warm,2) for i in range(2)],run_time=.65)
        formula=Text("   +   ".join(f"{a[0][k]} × {b[k][0]}" for k in range(len(b))),font_size=27,color=ink).move_to(DOWN*1.80)
        self.play(Write(formula),run_time=.8)
        self.play(FadeIn(gc),run_time=.65)
        self.play(Indicate(cb[0][0],color=accent,scale_factor=1.18),run_time=.7)
        answer=Text(f"= {c[0][0]}",font_size=30,color=warm,weight=MEDIUM).next_to(formula,RIGHT,buff=.18)
        self.play(Write(answer),run_time=.45)
        self.wait(.75)
        self.play(FadeOut(formula),FadeOut(answer),
                  *[ab[0][j].animate.set_fill("#172126",.9).set_stroke("#536063",1.2) for j in range(2)],
                  *[bb[i][0].animate.set_fill("#172126",.9).set_stroke("#536063",1.2) for i in range(2)],run_time=.5)
        product_label=Text("computed product",font_size=19,color="#99A5A3").next_to(gc,DOWN,buff=.38)
        self.play(FadeIn(product_label),run_time=.35)
        self.wait(max(.5, __DURATION__ - 5.25))
'''
        # Render values are injected only as JSON-literal data into this trusted template.
        source = source.replace('a=[[1,2],[3,4]]; b=[[5,6],[7,8]]; c=[[19,22],[43,50]]',
                                f'a={a!r}; b={b!r}; c={result!r}')
        if data.get("cinematic"):
            source = source.replace('self.camera.background_color = "#090B0E"',
                                    'self.camera.background_color = "#17232B"')
            source = source.replace('self.play(FadeIn(title,shift=DOWN*.08),FadeIn(ga)',
                                    'self.add(title)\n        self.play(FadeIn(ga)')
        duration = float(shot["target_seconds"]) + 1 / fps
        source = source.replace('__DURATION__', str(duration))
        scene = work / "scene.py"
        scene.write_text(source, encoding="utf-8")
        return {"shot": shot, "work": work, "scene": scene, "width": width, "height": height, "fps": fps,
                "duration": float(shot["target_seconds"]), "output": work / "shot.mp4"}

    def render(self, job: dict[str, Any]) -> Path:
        errors = self.validate(job["shot"])
        if errors:
            raise RuntimeError("Manim shot validation failed: " + "; ".join(errors))
        local_exe = ROOT / ".venv/bin/manim"
        exe = str(local_exe) if local_exe.exists() else "manim"
        media = job["work"] / "media"
        cmd = [exe, "render", "--disable_caching", "--media_dir", str(media), "-r", f"{job['width']},{job['height']}",
               "--fps", str(job["fps"]), "-o", "shot", str(job["scene"]), "DocumentaryMatrix"]
        with (job["work"] / "manim.log").open("w") as log:
            subprocess.run(cmd, cwd=job["work"], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
        candidates = list(media.rglob("shot.mp4"))
        if not candidates:
            raise RuntimeError(f"Manim completed without shot.mp4; see {job['work'] / 'manim.log'}")
        shutil.copy2(candidates[0], job["output"])
        return job["output"]
