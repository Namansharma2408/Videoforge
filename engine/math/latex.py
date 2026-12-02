"""
VideoForge LaTeX Rendering Pipeline

LaTeX compilation to SVG via dvisvgm with caching and validation.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import subprocess
import hashlib
import tempfile
import os
import shutil
import re
import json


@dataclass
class LatexConfig:
    """LaTeX compilation configuration."""
    preamble: str = ""
    packages: List[str] = field(default_factory=lambda: [
        # Keep the default toolchain portable. Optional packages such as
        # physics, siunitx, and TikZ are not installed in many minimal TeX
        # distributions and caused every formula render to fall back.
        "amsmath", "amssymb", "amsfonts", "xcolor",
    ])
    document_class: str = "standalone"
    document_options: str = "border=2pt,varwidth=20cm"
    compiler: str = "latex"  # latex, pdflatex, xelatex, lualatex
    dvisvgm_options: str = "--no-fonts --exact --bbox=min"
    timeout: int = 30


@dataclass
class LatexResult:
    """Result of LaTeX compilation."""
    success: bool
    svg_content: str = ""
    svg_path: Optional[Path] = None
    log: str = ""
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    compile_time: float = 0.0
    hash: str = ""


class LatexRenderer:
    """Renders LaTeX formulas to SVG."""

    def __init__(self, config: Optional[LatexConfig] = None, cache_dir: Optional[Path] = None):
        self.config = config or LatexConfig()
        self.cache_dir = cache_dir or Path("data/cache/latex")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache: Dict[str, LatexResult] = {}
        self._check_tools()

    def _check_tools(self) -> None:
        """Verify LaTeX and dvisvgm are available."""
        self.has_latex = shutil.which(self.config.compiler) is not None
        self.has_dvisvgm = shutil.which("dvisvgm") is not None

        if not self.has_latex:
            print(f"Warning: {self.config.compiler} not found. LaTeX rendering will fail.")
        if not self.has_dvisvgm:
            print("Warning: dvisvgm not found. LaTeX rendering will fail.")

    def _build_document(self, formula: str, display: bool = False) -> str:
        """Build complete LaTeX document."""
        packages = "\n".join(f"\\usepackage{{{pkg}}}" for pkg in self.config.packages)

        if display:
            math_env = f"\\[{formula}\\]"
        else:
            math_env = f"\\({formula}\\)"

        doc = f"""\\documentclass[{self.config.document_options}]{{{self.config.document_class}}}
{packages}
{self.config.preamble}
\\begin{{document}}
{math_env}
\\end{{document}}"""
        return doc

    def _compile(self, formula: str, work_dir: Path,
                 display: bool = False) -> LatexResult:
        """Compile LaTeX to SVG."""
        import time
        start_time = time.time()

        doc = self._build_document(formula, display)
        tex_file = work_dir / "formula.tex"
        tex_file.write_text(doc, encoding="utf-8")

        # Compile with latex
        try:
            result = subprocess.run(
                [self.config.compiler, "-interaction=nonstopmode", "-halt-on-error",
                 "-output-directory", str(work_dir), str(tex_file)],
                capture_output=True, text=True, timeout=self.config.timeout,
                cwd=work_dir
            )
            log = result.stdout + result.stderr

            if result.returncode != 0:
                errors = self._parse_errors(log)
                return LatexResult(
                    success=False, log=log, errors=errors,
                    compile_time=time.time() - start_time
                )

        except subprocess.TimeoutExpired:
            return LatexResult(
                success=False, log="", errors=["LaTeX compilation timeout"],
                compile_time=time.time() - start_time
            )
        except FileNotFoundError:
            return LatexResult(
                success=False, log="", errors=[f"{self.config.compiler} not found"],
                compile_time=time.time() - start_time
            )

        # Convert DVI to SVG
        dvi_file = work_dir / "formula.dvi"
        svg_file = work_dir / "formula.svg"

        try:
            result = subprocess.run(
                ["dvisvgm"] + self.config.dvisvgm_options.split() +
                ["-o", str(svg_file), str(dvi_file)],
                capture_output=True, text=True, timeout=self.config.timeout,
                cwd=work_dir
            )
            log += "\n" + result.stdout + result.stderr

            if result.returncode != 0:
                errors = self._parse_errors(log)
                return LatexResult(
                    success=False, log=log, errors=errors,
                    compile_time=time.time() - start_time
                )

        except subprocess.TimeoutExpired:
            return LatexResult(
                success=False, log=log, errors=["dvisvgm timeout"],
                compile_time=time.time() - start_time
            )
        except FileNotFoundError:
            return LatexResult(
                success=False, log=log, errors=["dvisvgm not found"],
                compile_time=time.time() - start_time
            )

        # Read SVG
        if svg_file.exists():
            svg_content = svg_file.read_text(encoding="utf-8")
            # Clean up SVG
            svg_content = self._clean_svg(svg_content)
        else:
            return LatexResult(
                success=False, log=log, errors=["SVG output not generated"],
                compile_time=time.time() - start_time
            )

        compile_time = time.time() - start_time
        content_hash = hashlib.sha256(formula.encode()).hexdigest()[:16]

        return LatexResult(
            success=True, svg_content=svg_content, svg_path=svg_file,
            log=log, compile_time=compile_time, hash=content_hash
        )

    def _parse_errors(self, log: str) -> List[str]:
        """Parse LaTeX errors from log."""
        errors = []
        lines = log.split('\n')
        for i, line in enumerate(lines):
            if line.startswith('!'):
                # Error line
                error = line[1:].strip()
                # Get context
                context = []
                for j in range(i+1, min(i+5, len(lines))):
                    if lines[j].strip() and not lines[j].startswith('!'):
                        context.append(lines[j].strip())
                    else:
                        break
                if context:
                    error += " - " + " ".join(context)
                errors.append(error)
        return errors[:5]  # Limit errors

    def _clean_svg(self, svg: str) -> str:
        """Clean and optimize SVG output."""
        # Remove XML declaration if present
        svg = re.sub(r'<\?xml[^>]*\?>', '', svg).strip()

        # Remove unnecessary metadata
        svg = re.sub(r'<metadata>.*?</metadata>', '', svg, flags=re.DOTALL)
        svg = re.sub(r'<title>.*?</title>', '', svg)
        svg = re.sub(r'<desc>.*?</desc>', '', svg)

        # Ensure viewBox
        if 'viewBox' not in svg and 'viewbox' not in svg:
            # Try to extract from width/height
            w_match = re.search(r'width="([^"]+)"', svg)
            h_match = re.search(r'height="([^"]+)"', svg)
            if w_match and h_match:
                try:
                    w = float(w_match.group(1).replace('pt', ''))
                    h = float(h_match.group(1).replace('pt', ''))
                    svg = svg.replace('<svg ', f'<svg viewBox="0 0 {w} {h}" ')
                except ValueError:
                    pass

        # Remove explicit width/height for responsive scaling
        svg = re.sub(r'\swidth="[^"]*"', '', svg)
        svg = re.sub(r'\sheight="[^"]*"', '', svg)

        # Clean up whitespace
        svg = re.sub(r'\s+', ' ', svg)
        svg = svg.strip()

        return svg

    def render(self, formula: str, display: bool = False,
               use_cache: bool = True) -> LatexResult:
        """Render a LaTeX formula to SVG."""
        # Generate cache key
        cache_key = hashlib.sha256(
            f"{formula}:{display}:{self.config.compiler}:{self.config.dvisvgm_options}".encode()
        ).hexdigest()

        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]

        # Check disk cache
        cache_file = self.cache_dir / f"{cache_key}.json"
        if use_cache and cache_file.exists():
            try:
                data = json.loads(cache_file.read_text(encoding="utf-8"))
                if data.get("success"):
                    svg_file = self.cache_dir / f"{cache_key}.svg"
                    if svg_file.exists():
                        data["svg_content"] = svg_file.read_text(encoding="utf-8")
                        return LatexResult(**data)
            except Exception:
                pass

        if not self.has_latex or not self.has_dvisvgm:
            return LatexResult(
                success=False, errors=["LaTeX tools not available"]
            )

        # Compile in temporary directory
        with tempfile.TemporaryDirectory(prefix="vf_latex_") as tmp:
            work_dir = Path(tmp)
            result = self._compile(formula, work_dir, display)

            # Cache successful results
            if use_cache and result.success:
                self._cache[cache_key] = result
                # Save to disk
                cache_data = {
                    "success": result.success,
                    "svg_content": result.svg_content,
                    "log": result.log,
                    "errors": result.errors,
                    "warnings": result.warnings,
                    "compile_time": result.compile_time,
                    "hash": result.hash,
                }
                cache_file.write_text(json.dumps(cache_data), encoding="utf-8")
                if result.svg_path and result.svg_path.exists():
                    shutil.copy2(result.svg_path, self.cache_dir / f"{cache_key}.svg")

        return result

    def render_inline(self, formula: str, **kwargs) -> LatexResult:
        """Render inline formula."""
        return self.render(formula, display=False, **kwargs)

    def render_display(self, formula: str, **kwargs) -> LatexResult:
        """Render display formula."""
        return self.render(formula, display=True, **kwargs)

    def validate(self, formula: str) -> Tuple[bool, List[str]]:
        """Quick validation of LaTeX syntax."""
        # Check for balanced braces, brackets, etc.
        errors = []

        # Balanced braces
        brace_count = 0
        for char in formula:
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count < 0:
                    errors.append("Unbalanced braces: extra closing brace")
                    break
        if brace_count > 0:
            errors.append(f"Unbalanced braces: {brace_count} unclosed")

        # Balanced brackets
        bracket_count = 0
        for char in formula:
            if char == '[':
                bracket_count += 1
            elif char == ']':
                bracket_count -= 1
                if bracket_count < 0:
                    errors.append("Unbalanced brackets: extra closing bracket")
                    break
        if bracket_count > 0:
            errors.append(f"Unbalanced brackets: {bracket_count} unclosed")

        # Balanced parentheses
        paren_count = 0
        for char in formula:
            if char == '(':
                paren_count += 1
            elif char == ')':
                paren_count -= 1
                if paren_count < 0:
                    errors.append("Unbalanced parentheses: extra closing paren")
                    break
        if paren_count > 0:
            errors.append(f"Unbalanced parentheses: {paren_count} unclosed")

        # Check for common LaTeX commands that need packages
        if '\\begin{' in formula and '\\end{' not in formula:
            errors.append("Unclosed environment")

        return len(errors) == 0, errors


# Global renderer instance
_renderer: Optional[LatexRenderer] = None


def get_latex_renderer() -> LatexRenderer:
    """Get global LaTeX renderer."""
    global _renderer
    if _renderer is None:
        _renderer = LatexRenderer()
    return _renderer


def render_latex(formula: str, display: bool = False, **kwargs) -> LatexResult:
    """Convenience function to render LaTeX."""
    return get_latex_renderer().render(formula, display, **kwargs)


def validate_latex(formula: str) -> Tuple[bool, List[str]]:
    """Convenience function to validate LaTeX."""
    return get_latex_renderer().validate(formula)


__all__ = [
    "LatexConfig", "LatexResult", "LatexRenderer",
    "get_latex_renderer", "render_latex", "validate_latex",
]
