"""
VideoForge Math Transforms

Equation animation transforms: morphing, highlighting, step-by-step reveals.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
import re
import copy


class TransformType(str, Enum):
    REVEAL = "reveal"                    # Reveal left to right
    HIGHLIGHT = "highlight"              # Highlight a term
    TRANSFORM = "transform"              # Transform one expression to another
    MOVE_TERM = "move_term"              # Move term from one side to another
    SUBSTITUTE = "substitute"            # Show substitution
    COLOR_CHANGE = "color_change"        # Change color of corresponding terms
    DRAW_ARROW = "draw_arrow"            # Draw arrow between expressions
    ALIGN = "align"                      # Align equations
    EXPAND = "expand"                    # Expand expression
    FACTOR = "factor"                    # Factor expression
    CANCEL = "cancel"                    # Cancel terms
    SUBSTITUTE_VALUE = "substitute_value"  # Substitute numeric value


@dataclass
class TransformStep:
    """A single transformation step."""
    type: TransformType
    # Source expression (LaTeX)
    source: str
    # Target expression (LaTeX)
    target: str
    # Specific terms to highlight/transform (LaTeX fragments)
    terms: List[str] = field(default_factory=list)
    # Colors for highlighting
    highlight_color: str = "accent"
    # Animation duration (seconds)
    duration: float = 1.0
    # Easing function
    easing: str = "ease_in_out"
    # Delay before starting
    delay: float = 0.0
    # Additional parameters
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MathAnimation:
    """Complete animation sequence for a mathematical derivation."""
    steps: List[TransformStep]
    initial_expression: str
    final_expression: str
    total_duration: float = 0.0

    def __post_init__(self):
        self.total_duration = sum(s.duration + s.delay for s in self.steps)


class ExpressionParser:
    """Parses LaTeX expressions into structured components."""

    # Pattern for LaTeX terms (simplified)
    TERM_PATTERN = re.compile(
        r'('
        r'[a-zA-Z]+'                    # Variables/functions
        r'|\\?[a-zA-Z]+'                # LaTeX commands
        r'|\d+\.?\d*'                   # Numbers
        r'|[+\-*/=<>≤≥≠±∓]'             # Operators
        r'|[()\[\]{}]'                  # Brackets
        r'|\\frac\{[^}]*\}\{[^}]*\}'    # Fractions
        r'|\\sqrt\{[^}]*\}'             # Square roots
        r'|\\sum_[^{}]*\{[^}]*\}'       # Summations
        r'|\\int_[^{}]*\{[^}]*\}'       # Integrals
        r')'
    )

    @classmethod
    def tokenize(cls, latex: str) -> List[str]:
        """Tokenize LaTeX into terms."""
        # This is a simplified tokenizer
        # A full implementation would use a proper LaTeX parser
        tokens = []
        i = 0
        while i < len(latex):
            char = latex[i]
            if char.isspace():
                i += 1
                continue
            if char == '\\':
                # LaTeX command
                j = i + 1
                while j < len(latex) and latex[j].isalpha():
                    j += 1
                tokens.append(latex[i:j])
                i = j
            elif char.isdigit() or char == '.':
                # Number
                j = i
                while j < len(latex) and (latex[j].isdigit() or latex[j] == '.'):
                    j += 1
                tokens.append(latex[i:j])
                i = j
            elif char.isalpha():
                # Variable/function
                j = i
                while j < len(latex) and latex[j].isalpha():
                    j += 1
                tokens.append(latex[i:j])
                i = j
            elif char in '+-*/=<>≤≥≠±∓()[]{}':
                tokens.append(char)
                i += 1
            else:
                tokens.append(char)
                i += 1
        return tokens

    @classmethod
    def find_common_structure(cls, latex1: str, latex2: str) -> List[Tuple[str, str]]:
        """Find common subexpressions between two expressions."""
        tokens1 = cls.tokenize(latex1)
        tokens2 = cls.tokenize(latex2)

        # Simple longest common subsequence
        matches = []
        # This is a placeholder for a more sophisticated diff algorithm
        return matches


class TransformEngine:
    """Generates and executes mathematical transforms."""

    def __init__(self):
        self.parser = ExpressionParser()

    def create_reveal_animation(self, latex: str,
                                direction: str = "left_to_right",
                                char_duration: float = 0.05) -> MathAnimation:
        """Create character-by-character reveal animation."""
        steps = []
        # Split into characters/groups for reveal
        chars = list(latex)
        current = ""

        for i, char in enumerate(chars):
            current += char
            steps.append(TransformStep(
                type=TransformType.REVEAL,
                source=current[:-1] if i > 0 else "",
                target=current,
                terms=[char],
                duration=char_duration,
                delay=0.0,
            ))

        return MathAnimation(
            steps=steps,
            initial_expression="",
            final_expression=latex,
        )

    def create_highlight_animation(self, latex: str,
                                   terms: List[str],
                                   color: str = "accent") -> MathAnimation:
        """Create highlight animation for specific terms."""
        steps = []
        for term in terms:
            steps.append(TransformStep(
                type=TransformType.HIGHLIGHT,
                source=latex,
                target=latex,
                terms=[term],
                highlight_color=color,
                duration=0.5,
                delay=0.2,
            ))
        return MathAnimation(
            steps=steps,
            initial_expression=latex,
            final_expression=latex,
        )

    def create_transform_animation(self, source: str, target: str,
                                   matching_terms: List[Tuple[str, str]] = None) -> MathAnimation:
        """Create morph animation from source to target."""
        steps = [TransformStep(
            type=TransformType.TRANSFORM,
            source=source,
            target=target,
            terms=[m[0] for m in matching_terms] if matching_terms else [],
            duration=1.5,
        )]
        return MathAnimation(
            steps=steps,
            initial_expression=source,
            final_expression=target,
        )

    def create_move_term_animation(self, equation: str,
                                   term: str,
                                   from_side: str,
                                   to_side: str) -> MathAnimation:
        """Animate moving a term across equals sign."""
        # Parse equation
        if '=' not in equation:
            return MathAnimation(steps=[], initial_expression=equation, final_expression=equation)

        left, right = equation.split('=', 1)
        left = left.strip()
        right = right.strip()

        if from_side == "left" and term in left:
            new_left = left.replace(term, '').strip()
            new_right = (right + ' + ' + term).strip() if right else term
        elif from_side == "right" and term in right:
            new_right = right.replace(term, '').strip()
            new_left = (left + ' + ' + term).strip() if left else term
        else:
            return MathAnimation(steps=[], initial_expression=equation, final_expression=equation)

        new_equation = f"{new_left} = {new_right}"

        steps = [TransformStep(
            type=TransformType.MOVE_TERM,
            source=equation,
            target=new_equation,
            terms=[term],
            duration=1.0,
            params={"from_side": from_side, "to_side": to_side},
        )]

        return MathAnimation(
            steps=steps,
            initial_expression=equation,
            final_expression=new_equation,
        )

    def create_substitution_animation(self, expression: str,
                                      variable: str,
                                      value: str) -> MathAnimation:
        """Animate substituting a value for a variable."""
        new_expr = expression.replace(variable, f'({value})')

        steps = [
            TransformStep(
                type=TransformType.SUBSTITUTE,
                source=expression,
                target=f"{expression} \\quad\\text{{where}}\\quad {variable}={value}",
                terms=[variable],
                duration=0.8,
            ),
            TransformStep(
                type=TransformType.TRANSFORM,
                source=f"{expression} \\quad\\text{{where}}\\quad {variable}={value}",
                target=new_expr,
                terms=[variable, value],
                duration=1.0,
                delay=0.3,
            ),
        ]

        return MathAnimation(
            steps=steps,
            initial_expression=expression,
            final_expression=new_expr,
        )

    def create_color_change_animation(self, latex: str,
                                      term_colors: Dict[str, str]) -> MathAnimation:
        """Animate color changes for corresponding terms."""
        steps = []
        for term, color in term_colors.items():
            steps.append(TransformStep(
                type=TransformType.COLOR_CHANGE,
                source=latex,
                target=latex,
                terms=[term],
                highlight_color=color,
                duration=0.5,
                delay=0.1,
            ))
        return MathAnimation(
            steps=steps,
            initial_expression=latex,
            final_expression=latex,
        )

    def create_arrow_animation(self, source: str, target: str,
                               label: str = "") -> MathAnimation:
        """Draw arrow between two expressions."""
        steps = [TransformStep(
            type=TransformType.DRAW_ARROW,
            source=source,
            target=target,
            terms=[label] if label else [],
            duration=0.8,
            params={"label": label},
        )]
        return MathAnimation(
            steps=steps,
            initial_expression=source,
            final_expression=target,
        )

    def create_step_by_step_derivation(self, steps_latex: List[str],
                                       highlight_changes: bool = True) -> MathAnimation:
        """Create animation for step-by-step derivation."""
        if len(steps_latex) < 2:
            return MathAnimation(steps=[], initial_expression="", final_expression="")

        all_steps = []
        for i in range(len(steps_latex) - 1):
            source = steps_latex[i]
            target = steps_latex[i + 1]

            step = TransformStep(
                type=TransformType.TRANSFORM,
                source=source,
                target=target,
                duration=1.5,
            )

            if highlight_changes:
                # Find differing terms
                src_tokens = self.parser.tokenize(source)
                tgt_tokens = self.parser.tokenize(target)
                # Simple diff - terms that changed
                changed = []
                for j, (s, t) in enumerate(zip(src_tokens, tgt_tokens)):
                    if s != t:
                        changed.append(t)
                step.terms = changed

            all_steps.append(step)

        return MathAnimation(
            steps=all_steps,
            initial_expression=steps_latex[0],
            final_expression=steps_latex[-1],
        )

    def create_expand_animation(self, factored: str, expanded: str) -> MathAnimation:
        """Animate expanding an expression."""
        return self.create_transform_animation(factored, expanded)

    def create_factor_animation(self, expanded: str, factored: str) -> MathAnimation:
        """Animate factoring an expression."""
        return self.create_transform_animation(expanded, factored)

    def create_cancel_animation(self, expression: str,
                                cancelled_terms: List[str]) -> MathAnimation:
        """Animate cancelling terms."""
        # Show cancelled terms with strikethrough
        steps = []
        for term in cancelled_terms:
            steps.append(TransformStep(
                type=TransformType.CANCEL,
                source=expression,
                target=expression.replace(term, r'\cancel{' + term + '}'),
                terms=[term],
                duration=0.8,
                params={"cancelled": True},
            ))

        # Final clean expression
        clean = expression
        for term in cancelled_terms:
            clean = clean.replace(term, '').replace('+ -', '- ').replace('  ', ' ')

        steps.append(TransformStep(
            type=TransformType.TRANSFORM,
            source=steps[-1].target if steps else expression,
            target=clean.strip(),
            duration=0.5,
        ))

        return MathAnimation(
            steps=steps,
            initial_expression=expression,
            final_expression=clean.strip(),
        )


# Global transform engine
_transform_engine: Optional[TransformEngine] = None


def get_transform_engine() -> TransformEngine:
    """Get global transform engine."""
    global _transform_engine
    if _transform_engine is None:
        _transform_engine = TransformEngine()
    return _transform_engine


__all__ = [
    "TransformType", "TransformStep", "MathAnimation",
    "ExpressionParser", "TransformEngine",
    "get_transform_engine",
]