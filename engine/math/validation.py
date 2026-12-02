"""
VideoForge Math Validation

LaTeX validation with actionable error messages.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict, Any
import re


@dataclass
class ValidationError:
    """A validation error with location and suggestion."""
    code: str
    message: str
    position: int
    length: int
    suggestion: str = ""
    severity: str = "error"  # error, warning, info


@dataclass
class ValidationResult:
    """Result of LaTeX validation."""
    valid: bool
    errors: List[ValidationError] = None
    warnings: List[ValidationError] = None
    suggestions: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []
        if self.suggestions is None:
            self.suggestions = []

    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0


class LatexValidator:
    """Validates LaTeX mathematical expressions."""

    # Required packages for common commands
    COMMAND_PACKAGES = {
        # amsmath
        'align': 'amsmath', 'align*': 'amsmath', 'aligned': 'amsmath',
        'gather': 'amsmath', 'gather*': 'amsmath', 'gathered': 'amsmath',
        'multline': 'amsmath', 'multline*': 'amsmath',
        'split': 'amsmath', 'cases': 'amsmath',
        'pmatrix': 'amsmath', 'bmatrix': 'amsmath', 'Bmatrix': 'amsmath',
        'vmatrix': 'amsmath', 'Vmatrix': 'amsmath', 'matrix': 'amsmath',
        'subequations': 'amsmath', 'tag': 'amsmath', 'notag': 'amsmath',
        'label': 'amsmath', 'ref': 'amsmath', 'eqref': 'amsmath',
        'text': 'amsmath', 'intertext': 'amsmath', 'shortintertext': 'amsmath',
        'dfrac': 'amsmath', 'tfrac': 'amsmath', 'binom': 'amsmath',
        'genfrac': 'amsmath', 'frac': 'amsmath',
        'overset': 'amsmath', 'underset': 'amsmath',
        'boxed': 'amsmath', 'fbox': 'amsmath',
        'color': 'amsmath', 'textcolor': 'amsmath',
        # amssymb
        'mathbb': 'amssymb', 'mathcal': 'amssymb', 'mathfrak': 'amssymb',
        'mathscr': 'amssymb', 'boldsymbol': 'amssymb',
        'square': 'amssymb', 'triangle': 'amssymb',
        'blacksquare': 'amssymb', 'blacktriangle': 'amssymb',
        'lozenge': 'amssymb', 'circledast': 'amssymb',
        # mathtools
        'coloneqq': 'mathtools', 'eqcolon': 'mathtools',
        'coloneq': 'mathtools', 'eqqcolon': 'mathtools',
        'vdotswithin': 'mathtools', 'shortvdotswithin': 'mathtools',
        'mtFlushSpaceAbove': 'mathtools', 'mtFlushSpaceBelow': 'mathtools',
        # physics
        'SI': 'physics',
        'grad': 'physics', 'div': 'physics', 'curl': 'physics',
        'laplacian': 'physics', 'd': 'physics', 'dd': 'physics',
        'pdv': 'physics', 'fdv': 'physics', 'mdv': 'physics',
        'expval': 'physics', 'bra': 'physics', 'ket': 'physics',
        'braket': 'physics', 'expect': 'physics', 'var': 'physics',
        # siunitx
        'num': 'siunitx', 'si': 'siunitx', 'unit': 'siunitx',
        'qty': 'siunitx', 'complexqty': 'siunitx',
        'ang': 'siunitx', 'angle': 'siunitx',
        # tikz/pgfplots
        'tikz': 'tikz', 'begin{tikzpicture}': 'tikz',
        'node': 'tikz', 'draw': 'tikz', 'fill': 'tikz',
        'axis': 'pgfplots', 'addplot': 'pgfplots',
    }

    # Commands that require arguments
    COMMANDS_WITH_ARGS = {
        'frac': 2, 'sqrt': 1, 'binom': 2,
        'genfrac': 4, 'dfrac': 2, 'tfrac': 2,
        'overset': 2, 'underset': 2,
        'text': 1, 'mbox': 1, 'textbf': 1, 'textit': 1, 'mathtt': 1,
        'color': 2, 'textcolor': 2,
        'boxed': 1, 'fbox': 1,
        'label': 1, 'ref': 1, 'eqref': 1, 'cite': 1,
        'tag': 1, 'tag*': 1,
        'lim': 1, 'sup': 1, 'inf': 1, 'max': 1, 'min': 1,
        'sum': 1, 'prod': 1, 'int': 1, 'oint': 1,
        'bigcup': 1, 'bigcap': 1, 'bigoplus': 1, 'bigotimes': 1,
        'vec': 1, 'hat': 1, 'tilde': 1, 'bar': 1, 'dot': 1, 'ddot': 1,
        'overline': 1, 'underline': 1,
        'overbrace': 1, 'underbrace': 1,
        'widehat': 1, 'widetilde': 1,
        'overrightarrow': 1, 'overleftarrow': 1,
        'underrightarrow': 1, 'underleftarrow': 1,
        'mathbb': 1, 'mathcal': 1, 'mathfrak': 1, 'mathscr': 1,
        'boldsymbol': 1, 'mathbf': 1, 'mathit': 1, 'mathrm': 1,
        'mathsf': 1,
        'left': 1, 'right': 1,
        'big': 1, 'Big': 1, 'bigg': 1, 'Bigg': 1,
        'quad': 0, 'qquad': 0, 'thinspace': 0, 'medspace': 0,
        'thickspace': 0, 'negthinspace': 0,
        'substack': 1, 'sideset': 2,
        'stackrel': 2,
        'begin': 1, 'end': 1,
    }

    # Environments
    ENVIRONMENTS = {
        'equation', 'equation*', 'align', 'align*', 'aligned',
        'gather', 'gather*', 'gathered', 'multline', 'multline*',
        'split', 'cases', 'pmatrix', 'bmatrix', 'Bmatrix',
        'vmatrix', 'Vmatrix', 'matrix', 'smallmatrix',
        'array', 'tabular', 'subequations',
        'theorem', 'lemma', 'proof', 'definition', 'corollary',
        'tikzpicture', 'axis',
    }

    def __init__(self):
        self.errors: List[ValidationError] = []
        self.warnings: List[ValidationError] = []

    def validate(self, latex: str, check_packages: bool = True) -> ValidationResult:
        """Validate a LaTeX expression."""
        self.errors = []
        self.warnings = []

        # Check balanced delimiters
        self._check_balanced_delimiters(latex)

        # Check commands
        self._check_commands(latex)

        # Check environments
        self._check_environments(latex)

        # Check common issues
        self._check_common_issues(latex)

        # Check package requirements
        if check_packages:
            self._check_packages(latex)

        return ValidationResult(
            valid=len(self.errors) == 0,
            errors=self.errors,
            warnings=self.warnings,
        )

    def _check_balanced_delimiters(self, latex: str) -> None:
        """Check for balanced braces, brackets, parentheses."""
        stacks = {
            '{': ('}', 'brace'),
            '[': (']', 'bracket'),
            '(': (')', 'paren'),
        }

        open_chars = list(stacks.keys())
        close_chars = [v[0] for v in stacks.values()]

        stack = []
        for i, char in enumerate(latex):
            if char in open_chars:
                stack.append((char, i))
            elif char in close_chars:
                if not stack:
                    self.errors.append(ValidationError(
                        code="E_UNBALANCED_CLOSE",
                        message=f"Unmatched closing {stacks.get(stack[-1][0], ('', ''))[1] if stack else 'delimiter'}: {char}",
                        position=i, length=1,
                        suggestion=f"Remove this {char} or add matching opening delimiter",
                    ))
                else:
                    open_char, open_pos = stack.pop()
                    expected_close = stacks[open_char][0]
                    if char != expected_close:
                        self.errors.append(ValidationError(
                            code="E_MISMATCHED_DELIMITERS",
                            message=f"Mismatched delimiters: {open_char} at {open_pos} closed with {char} at {i}",
                            position=open_pos, length=i - open_pos + 1,
                            suggestion=f"Change {char} to {expected_close} or {open_char} to match",
                        ))

        # Check remaining open
        for open_char, open_pos in stack:
            expected = stacks[open_char][0]
            self.errors.append(ValidationError(
                code="E_UNBALANCED_OPEN",
                message=f"Unclosed {stacks[open_char][1]}: {open_char} at position {open_pos}",
                position=open_pos, length=1,
                suggestion=f"Add closing {expected}",
            ))

    def _check_commands(self, latex: str) -> None:
        """Check LaTeX commands for validity."""
        # Find all commands
        pattern = r'\\([a-zA-Z]+|[^a-zA-Z])'
        for match in re.finditer(pattern, latex):
            cmd = match.group(1)
            full_cmd = match.group(0)
            pos = match.start()
            length = match.end() - match.start()

            if cmd in self.COMMANDS_WITH_ARGS:
                expected_args = self.COMMANDS_WITH_ARGS[cmd]
                if expected_args > 0:
                    # Check if followed by required arguments
                    remaining = latex[match.end():]
                    if not self._has_required_args(remaining, expected_args):
                        self.errors.append(ValidationError(
                            code="E_MISSING_ARGS",
                            message=f"Command \\{cmd} requires {expected_args} argument(s)",
                            position=pos, length=length,
                            suggestion=f"Add {expected_args} argument(s) in braces after \\{cmd}",
                        ))

            # Check for unknown commands (basic check)
            if cmd not in self.COMMANDS_WITH_ARGS and len(cmd) > 1:
                # Could be a valid command not in our list
                # Just warn for very unusual commands
                if re.match(r'^[A-Z][a-z]+$', cmd):  # Capitalized - likely environment
                    pass
                elif cmd not in {'alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta', 'theta',
                                 'iota', 'kappa', 'lambda', 'mu', 'nu', 'xi', 'pi', 'rho', 'sigma',
                                 'tau', 'upsilon', 'phi', 'chi', 'psi', 'omega',
                                 'Gamma', 'Delta', 'Theta', 'Lambda', 'Xi', 'Pi', 'Sigma',
                                 'Upsilon', 'Phi', 'Psi', 'Omega',
                                 'sum', 'prod', 'int', 'oint', 'lim', 'sin', 'cos', 'tan',
                                 'log', 'ln', 'exp', 'max', 'min', 'sup', 'inf', 'det', 'dim',
                                 'partial', 'nabla', 'infty', 'pm', 'mp', 'times', 'div', 'cdot',
                                 'leq', 'geq', 'neq', 'equiv', 'approx', 'sim', 'cong', 'propto',
                                 'subset', 'supset', 'subseteq', 'supseteq', 'in', 'notin', 'ni',
                                 'emptyset', 'cup', 'cap', 'setminus', 'forall', 'exists', 'nexists',
                                 'land', 'lor', 'lnot', 'implies', 'iff', 'top', 'bot', 'vdash',
                                 'angle', 'perp', 'parallel', 'triangle', 'square', 'circle',
                                 'rangle', 'langle', 'lfloor', 'rfloor', 'lceil', 'rceil',
                                 'lbrace', 'rbrace', 'vert', 'Vert',
                                 'hat', 'tilde', 'bar', 'vec', 'dot', 'ddot', 'dddot',
                                 'prime', 'degree', 'checkmark', 'xmark',
                                 'mathrm', 'mathit', 'mathbf', 'mathtt', 'mathsf',
                                 'quad', 'qquad', 'thinspace', 'medspace', 'thickspace',
                                 'negthinspace', 'left', 'right', 'big', 'Big', 'bigg', 'Bigg',
                                 'begin', 'end', 'label', 'ref', 'eqref', 'cite',
                                 'tag', 'tag*', 'notag', 'nonumber',
                                 'quad', 'qquad', 'hspace', 'vspace',
                                 'mbox', 'text', 'textbf', 'textit', 'texttt',
                                 'color', 'textcolor', 'boxed', 'fbox',
                                 'frac', 'sqrt', 'binom', 'genfrac', 'dfrac', 'tfrac',
                                 'overset', 'underset', 'stackrel', 'overline', 'underline',
                                 'overbrace', 'underbrace', 'widehat', 'widetilde',
                                 'overrightarrow', 'overleftarrow', 'underrightarrow', 'underleftarrow',
                                 'mathbb', 'mathcal', 'mathfrak', 'mathscr', 'boldsymbol',
                                 'substack', 'sideset', 'limits', 'nolimits',
                                 'displaystyle', 'textstyle', 'scriptstyle', 'scriptscriptstyle',
                                 'pmod', 'bmod', 'mod', 'pod'}:
                    self.warnings.append(ValidationError(
                        code="W_UNKNOWN_COMMAND",
                        message=f"Potentially unknown command: \\{cmd}",
                        position=pos, length=length,
                        suggestion="Verify this command is defined in your packages",
                        severity="warning",
                    ))

    def _has_required_args(self, text: str, num_args: int) -> bool:
        """Check if text starts with required number of brace groups."""
        count = 0
        i = 0
        # Skip whitespace
        while i < len(text) and text[i].isspace():
            i += 1

        while count < num_args and i < len(text):
            if text[i] == '{':
                # Find matching }
                depth = 1
                j = i + 1
                while j < len(text) and depth > 0:
                    if text[j] == '{':
                        depth += 1
                    elif text[j] == '}':
                        depth -= 1
                    j += 1
                if depth == 0:
                    count += 1
                    i = j
                    # Skip whitespace
                    while i < len(text) and text[i].isspace():
                        i += 1
                else:
                    return False
            else:
                return False
        return count >= num_args

    def _check_environments(self, latex: str) -> None:
        """Check begin/end environments."""
        begins = list(re.finditer(r'\\begin\{([^}]+)\}', latex))
        ends = list(re.finditer(r'\\end\{([^}]+)\}', latex))

        if len(begins) != len(ends):
            self.errors.append(ValidationError(
                code="E_ENV_MISMATCH",
                message=f"Mismatched environments: {len(begins)} begin, {len(ends)} end",
                position=0, length=len(latex),
                suggestion="Ensure every \\begin has a matching \\end",
            ))

        for begin, end in zip(begins, ends):
            begin_env = begin.group(1)
            end_env = end.group(1)
            if begin_env != end_env:
                self.errors.append(ValidationError(
                    code="E_ENV_MISMATCH",
                    message=f"Environment mismatch: \\begin{{{begin_env}}} closed with \\end{{{end_env}}}",
                    position=begin.start(), length=end.end() - begin.start(),
                    suggestion=f"Change \\end{{{end_env}}} to \\end{{{begin_env}}}",
                ))

            if begin_env not in self.ENVIRONMENTS and '*' not in begin_env:
                self.warnings.append(ValidationError(
                    code="W_UNKNOWN_ENV",
                    message=f"Potentially unknown environment: {begin_env}",
                    position=begin.start(), length=len(begin.group(0)),
                    suggestion="Verify this environment is provided by your packages",
                    severity="warning",
                ))

    def _check_common_issues(self, latex: str) -> None:
        """Check for common LaTeX issues."""
        # Double spaces
        if '  ' in latex:
            self.warnings.append(ValidationError(
                code="W_DOUBLE_SPACE",
                message="Double space detected",
                position=latex.find('  '), length=2,
                suggestion="Use ~ for non-breaking space or explicit spacing commands",
                severity="warning",
            ))

        # Empty braces
        if '{}' in latex:
            self.warnings.append(ValidationError(
                code="W_EMPTY_BRACES",
                message="Empty braces {}",
                position=latex.find('{}'), length=2,
                suggestion="Remove empty braces or use \\null",
                severity="warning",
            ))

        # Text in math mode without \text
        # This is hard to detect reliably, skip

        # Missing $ for inline math (if we detect math commands outside)
        # Skip for now

        # Deprecated commands
        deprecated = {
            'rm': 'mathrm', 'bf': 'mathbf', 'it': 'mathit',
            'sf': 'mathsf', 'tt': 'mathtt', 'sc': 'textsc',
            'cal': 'mathcal', 'mit': 'mathit',
        }
        for old, new in deprecated.items():
            if f'\\{old}' in latex:
                self.warnings.append(ValidationError(
                    code="W_DEPRECATED",
                    message=f"Deprecated command \\{old}",
                    position=latex.find(f'\\{old}'), length=len(old)+1,
                    suggestion=f"Use \\{new} instead",
                    severity="warning",
                ))

    def _check_packages(self, latex: str) -> None:
        """Check for required packages."""
        required_packages = set()

        # Find all commands
        for cmd, pkg in self.COMMAND_PACKAGES.items():
            if cmd.startswith('begin{') or cmd.startswith('end{'):
                env = cmd[6:-1] if cmd.startswith('begin{') else cmd[4:-1]
                if f'\\begin{{{env}}}' in latex or f'\\end{{{env}}}' in latex:
                    required_packages.add(pkg)
            elif f'\\{cmd}' in latex:
                required_packages.add(pkg)

        if required_packages:
            self.warnings.append(ValidationError(
                code="W_REQUIRED_PACKAGES",
                message=f"Expression may require packages: {', '.join(sorted(required_packages))}",
                position=0, length=len(latex),
                suggestion=f"Add \\usepackage{{{', '.join(sorted(required_packages))}}} to preamble",
                severity="info",
            ))

    def validate_formula_set(self, formulas: List[str]) -> Dict[str, ValidationResult]:
        """Validate multiple formulas."""
        results = {}
        for i, formula in enumerate(formulas):
            results[f"formula_{i}"] = self.validate(formula)
        return results


# Global validator
_validator: Optional[LatexValidator] = None


def get_validator() -> LatexValidator:
    """Get global LaTeX validator."""
    global _validator
    if _validator is None:
        _validator = LatexValidator()
    return _validator


def validate_latex(latex: str, check_packages: bool = True) -> ValidationResult:
    """Convenience function to validate LaTeX."""
    return get_validator().validate(latex, check_packages)


__all__ = [
    "ValidationError", "ValidationResult", "LatexValidator",
    "get_validator", "validate_latex",
]
