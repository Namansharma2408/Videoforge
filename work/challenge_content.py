"""Editorial content for the Coding Cinema challenge series.

The package scripts carry the words, but they are written for the screen, not
for a voice. These tables hold the parts that need a human decision:

``SPOKEN_CODE``
    Every code span in the scripts with the way it should be read out loud.
``RESULTS``
    The literal output of each challenge with the way it should be spoken.
``POINTS``
    The three short lines shown on the reveal card.

Everything else is converted mechanically by ``build_challenge_specs.py``.
"""

from __future__ import annotations

# ----------------------------------------------------------------------
# How each code span should be read aloud.
# ----------------------------------------------------------------------
SPOKEN_CODE: dict[str, str] = {
    # NumPy videos
    "(3, 1)": "three by one",
    "(4,)": "four",
    "(3, 4)": "three by four",
    "b = a[1:3].copy()": "b equals a copy of the slice from one to three",
    "a[0:2]": "a from zero to two",
    "a[[0, 2]]": "a with the index list zero and two",
    "axis=0": "axis zero",
    "axis=1": "axis one",
    "numbers[(numbers > 10) & (numbers < 40)]": "numbers where numbers is greater than ten and less than forty",
    "[20 30]": "twenty and thirty",
    # Python videos
    "b = a": "b equals a",
    "b = a.copy()": "b equals a dot copy",
    "def add_item(item, items=None):": "a default value of items equal to none",
    "items = []": "items equals an empty list",
    "items is None": "items is none",
    "lambda i=i: i": "a lambda with a default value",
    "[0, 1, 2]": "zero, one, two",
    "10 < 20 == 20": "ten less than twenty equals twenty",
    "10 < 20": "ten less than twenty",
    "20 == 20": "twenty equals twenty",
    "(5,)": "five with a trailing comma",
    "matrix = [[0] * 3 for _ in range(3)]": "a new list for every row",
    "list.copy()": "list dot copy",
    "copy.deepcopy(a)": "copy dot deep copy of a",
    "a == (a // b) * b + (a % b)": "a equals a divided by b times b, plus the remainder",
    "//": "floor division",
    "list.sort()": "list dot sort",
    "sorted(numbers)": "sorted of numbers",
    "value is None": "value is none",
    "True == 1 == 1.0": "true equals one equals one point zero",
    "sequence[start:stop:step]": "sequence, start, stop, step",
    "[1:5:2]": "one to five by two",
    "[-2:]": "minus two to the end",
    "itertools.zip_longest()": "itertools dot zip longest",
    "zip()": "zip",
    "list()": "list",
    "all()": "all",
    "any()": "any",
    "if number == 10 or number == 20:": "if number equals ten or number equals twenty",
    "if number in (10, 20):": "if number is in ten or twenty",
    "(number == 10) or 20": "number equals ten, or twenty",
    "for number in numbers.copy():": "loop over a copy of the numbers",
    "numbers = [n for n in numbers if n % 2 != 0]": "a new list that keeps only the odd numbers",
    "return result": "return the result",
    "if n < 0: return": "if the number is below zero, return",
    '("orange") or ("apple" in fruits)': "the word orange, or apple in fruits",
    'if "orange" in fruits or "apple" in fruits:': "if orange in fruits, or apple in fruits",
    'if any(fruit in fruits for fruit in ("orange", "apple"))': "if any fruit is orange or apple",
    # Single words and symbols
    "and": "and",
    "or": "or",
    "&": "the ampersand",
    "==": "equals",
    "is": "is",
    "if": "if",
    "else": "else",
    "break": "break",
    "try": "try",
    "finally": "finally",
    "return": "return",
    "None": "none",
    "True": "true",
    "False": "false",
    "0": "zero",
    "1": "one",
    "1.0": "one point zero",
    "20": "twenty",
    "-1": "minus one",
    "i": "i",
    "a": "a",
    "b": "b",
}

# ----------------------------------------------------------------------
# The literal result of each challenge and how it should be spoken.
# ``result`` keeps the exact printed text for the reveal card.
# ----------------------------------------------------------------------
RESULTS: dict[str, dict[str, str]] = {
    "N01": {
        "result": "[[11 21 31 41] [12 22 32 42] [13 23 33 43]], shape (3, 4)",
        "speech": "The result is a three by four array. The first row is eleven, twenty one, "
                  "thirty one, forty one, and every row adds one to every value.",
    },
    "N02": {
        "result": "[10 999 30 40]",
        "speech": "The result is ten, nine hundred and ninety nine, thirty, forty.",
    },
    "N03": {
        "result": "original [10 20 30 40], new [999 30]",
        "speech": "The original array is unchanged: ten, twenty, thirty, forty. The new array is "
                  "nine hundred and ninety nine, thirty.",
    },
    "N04": {
        "result": "[5 7 9] and [6 15]",
        "speech": "The result is five, seven, nine. And then six, fifteen.",
    },
    "N05": {
        "result": "ValueError: truth value of an array is ambiguous",
        "speech": "The result is a value error. The truth value of an array with more than one "
                  "element is ambiguous.",
    },
    "P01": {
        "result": "[10, 20, 30, 40]",
        "speech": "The result is ten, twenty, thirty, forty.",
    },
    "P02": {
        "result": "[1], then [1, 2], then [1, 2, 3]",
        "speech": "The result is one. Then one and two. Then one, two, three.",
    },
    "P03": {
        "result": "[2, 2, 2]",
        "speech": "The result is two, two, two.",
    },
    "P04": {
        "result": "100, then 20, then Python",
        "speech": "The result is one hundred. Then twenty. Then the word Python.",
    },
    "P05": {
        "result": "True, True, True",
        "speech": "The result is true, true, true.",
    },
    "P06": {
        "result": "<class 'int'> and <class 'tuple'>",
        "speech": "The first one prints the type integer. The second prints the type tuple.",
    },
    "P07": {
        "result": "[[99, 0, 0], [99, 0, 0], [99, 0, 0]]",
        "speech": "The result is three rows of ninety nine, zero, zero.",
    },
    "P08": {
        "result": "[[1, 2, 99], [3, 4]]",
        "speech": "The result is one, two, ninety nine. And three, four.",
    },
    "P09": {
        "result": "-3, then 2",
        "speech": "The result is minus three. Then two.",
    },
    "P10": {
        "result": "False, True, False, True",
        "speech": "The result is false, true, false, true.",
    },
    "P11": {
        "result": "0, 1, 2, then Finished",
        "speech": "The result is zero, one, two. And then the word Finished.",
    },
    "P12": {
        "result": "[(1, 'A'), (2, 'B')]",
        "speech": "The result is the pair one and A. Then the pair two and B.",
    },
    "P13": {
        "result": "[0, 1, 4, 9], then []",
        "speech": "The result is zero, one, four, nine. The second time it is empty.",
    },
    "P14": {
        "result": "None, then [1, 2, 3, 4]",
        "speech": "The result is none. Then one, two, three, four.",
    },
    "P15": {
        "result": "True, then False",
        "speech": "The result is true. Then false.",
    },
    "P16": {
        "result": "{True: 'AI'}, length 1",
        "speech": "The result is a dictionary with one entry, the value AI. Its length is one.",
    },
    "P17": {
        "result": "the values 1 and 2, length 2",
        "speech": "The result is a set with the values one and two. Its length is two.",
    },
    "P18": {
        "result": "NOHTYP, then YH, then ON",
        "speech": "The result is the reversed word. Then Y H. Then O N.",
    },
    "P19": {
        "result": "True, False, False, True",
        "speech": "The result is true, false, false, true.",
    },
    "P20": {
        "result": "FINALLY",
        "speech": "The result is the word FINALLY.",
    },
    "P21": {
        "result": "Matched, every time",
        "speech": "The result is Matched, every single time.",
    },
    "P22": {
        "result": "[4, 8]",
        "speech": "The result is four and eight.",
    },
    "P23": {
        "result": "None",
        "speech": "The result is none.",
    },
    "P24": {
        "result": "Found, every time",
        "speech": "The result is Found, every single time.",
    },
    "P25": {
        "result": "RecursionError: maximum recursion depth exceeded",
        "speech": "The result is a recursion error. The maximum recursion depth is exceeded.",
    },
}

# ----------------------------------------------------------------------
# The three lines shown on the reveal card.
# ----------------------------------------------------------------------
POINTS: dict[str, list[str]] = {
    "N01": [
        "Expected result: [[11 21 31 41] [12 22 32 42] [13 23 33 43]]",
        "Shape after adding: (3, 4)",
        "Takeaway: shapes broadcast from the right",
    ],
    "N02": [
        "Expected result: [10 999 30 40]",
        "A basic slice is a view, not a copy",
        "Takeaway: use .copy() for independent data",
    ],
    "N03": [
        "Expected result: original [10 20 30 40], new [999 30]",
        "Index list indexing returns a copy",
        "Takeaway: a[0:2] is a view, a[[0, 2]] is a copy",
    ],
    "N04": [
        "Expected result: [5 7 9] and [6 15]",
        "axis 0 sums down the rows",
        "Takeaway: the named axis is the one that disappears",
    ],
    "N05": [
        "The bug: ValueError, ambiguous truth value",
        "Python's and cannot compare whole arrays",
        "Takeaway: use & with parentheses",
    ],
    "P01": [
        "Expected result: [10, 20, 30, 40]",
        "b = a points at the same list",
        "Takeaway: use b = a.copy()",
    ],
    "P02": [
        "Expected result: [1], [1, 2], [1, 2, 3]",
        "The default list is made once",
        "Takeaway: default to None, build inside",
    ],
    "P03": [
        "Expected result: [2, 2, 2]",
        "The lambdas read i after the loop ends",
        "Takeaway: capture the value: lambda i=i: i",
    ],
    "P04": [
        "Expected result: 100, then 20, then Python",
        "and and or return an operand",
        "Takeaway: they short-circuit, they do not return booleans",
    ],
    "P05": [
        "Expected result: True, True, True",
        "Python chains comparisons",
        "Takeaway: 10 < 20 == 20 means both are true",
    ],
    "P06": [
        "Expected result: <class 'int'> and <class 'tuple'>",
        "Parentheses only group an expression",
        "Takeaway: the comma makes a tuple: (5,)",
    ],
    "P07": [
        "Expected result: [[99, 0, 0], [99, 0, 0], [99, 0, 0]]",
        "All three rows share one list",
        "Takeaway: build each row in a list comprehension",
    ],
    "P08": [
        "Expected result: [[1, 2, 99], [3, 4]]",
        "copy() is a shallow copy",
        "Takeaway: nested lists need copy.deepcopy(a)",
    ],
    "P09": [
        "Expected result: -3, then 2",
        "Floor division rounds down",
        "Takeaway: -7 // 3 is -3, -7 % 3 is 2",
    ],
    "P10": [
        "Expected result: False, True, False, True",
        "Empty and zero are falsy",
        "Takeaway: a non-empty string is truthy",
    ],
    "P11": [
        "Expected result: 0, 1, 2, then Finished",
        "else runs when the loop ends normally",
        "Takeaway: loop else means no break happened",
    ],
    "P12": [
        "Expected result: [(1, 'A'), (2, 'B')]",
        "zip stops at the shortest input",
        "Takeaway: use itertools.zip_longest() to keep going",
    ],
    "P13": [
        "Expected result: [0, 1, 4, 9], then []",
        "The first list() consumes the generator",
        "Takeaway: build a new generator for a second pass",
    ],
    "P14": [
        "Expected result: None, then [1, 2, 3, 4]",
        "sort() sorts in place and returns None",
        "Takeaway: use sorted(numbers) for a new list",
    ],
    "P15": [
        "Expected result: True, then False",
        "== compares values, is compares objects",
        "Takeaway: use is for identity, like value is None",
    ],
    "P16": [
        "Expected result: {True: 'AI'}, length 1",
        "True, 1 and 1.0 share one key",
        "Takeaway: the last value wins in that entry",
    ],
    "P17": [
        "Expected result: the values 1 and 2, length 2",
        "Equal values collapse into one element",
        "Takeaway: never rely on set display order",
    ],
    "P18": [
        "Expected result: NOHTYP, then YH, then ON",
        "A slice is sequence[start:stop:step]",
        "Takeaway: the stop index is excluded",
    ],
    "P19": [
        "Expected result: True, False, False, True",
        "all() needs no counterexample",
        "Takeaway: all() is every item, any() is at least one",
    ],
    "P20": [
        "Expected result: FINALLY",
        "finally runs while leaving try",
        "Takeaway: a return in finally overrides the earlier one",
    ],
    "P21": [
        "The bug: parsed as (number == 10) or 20",
        "The bare 20 is always truthy",
        "Takeaway: if number in (10, 20):",
    ],
    "P22": [
        "The bug: [4, 8]",
        "Removing shifts later items left",
        "Takeaway: loop over numbers.copy()",
    ],
    "P23": [
        "The bug: prints None",
        "The function never returns the result",
        "Takeaway: add return result",
    ],
    "P24": [
        "The bug: parsed as (\"orange\") or (\"apple\" in fruits)",
        "Any non-empty string is truthy",
        "Takeaway: if \"orange\" in fruits or \"apple\" in fruits:",
    ],
    "P25": [
        "The bug: RecursionError, maximum recursion depth exceeded",
        "The function has no base case",
        "Takeaway: add if n < 0: return",
    ],
}

# ----------------------------------------------------------------------
# Sentences that still run long after the code spans are spoken. Each entry
# replaces one sentence with a shorter version.
# ----------------------------------------------------------------------
SENTENCE_FIXES: dict[str, list[tuple[str, str]]] = {
    "P02": [
        (
            "Use a default value of items equal to none and create items equals an empty list "
            "inside the function when items is none.",
            "Use a default value of items equal to none. Create items equals an empty list "
            "inside the function when items is none.",
        ),
    ],
}

# ----------------------------------------------------------------------
# Line edits. These trim a line that repeats what was just said, add a line
# that helps the viewer, or reword a hook so the captions stay readable.
# ----------------------------------------------------------------------
NARRATION_FIXES: dict[str, list[tuple[str, str]]] = {
    "N03": [
        (" Mutating the selected result does not mutate the original.", ""),
    ],
    "P16": [
        (" The first inserted key object remains represented while its value is updated.", ""),
    ],
    "P11": [
        (" A loop's else runs when the loop finishes normally.",
         " The loop body still runs on every turn. A loop's else runs when the loop finishes normally."),
    ],
    "P14": [
        ("List dot sort sorts the list in place and returns none.",
         "List dot sort sorts the list in place and returns none. The list itself is changed by the call."),
    ],
    "P02": [
        ("This function looks harmless, but its default list remembers previous calls.",
         "This looks harmless, but the default list keeps every call you made before."),
    ],
    "P23": [
        ("The function calculates the square. Why does the answer print None?",
         "The function works out the square. So why does it print none at the end?"),
        ("The square is calculated, but it is never handed back, so the answer prints none.",
         "The square is calculated, but it is never handed back. The value never leaves the "
         "function, so the answer prints none."),
    ],
    "P10": [
        ("Which of these values are truthy? Don't guess based on the text.",
         "Which of these values are truthy? Do not guess from the words you see."),
    ],
}

# ----------------------------------------------------------------------
# Narration fixes. The scripts repeat the fix line twice in the bug videos;
# these entries replace the whole reveal body with the clean version.
# ----------------------------------------------------------------------
REVEAL_OVERRIDES: dict[str, str] = {
    "N05": (
        "The issue: Python's scalar and tries to turn each Boolean array into one truth value. "
        "An array with more than one element has no single truth value, so NumPy raises a value error. "
        "A correct fix: use the ampersand for element-wise logic, and put each comparison in "
        "parentheses. The fix returns twenty and thirty. "
        "How many did you get right? Comment your answer, and follow Coding Cinema for the next coding challenge."
    ),
    "P21": (
        "The issue: the expression is parsed as number equals ten, or twenty. "
        "Twenty is a plain truthy value, so the whole condition is always true and every number matches. "
        "A correct fix: check both values with or, or use the in keyword with a tuple of ten and twenty. "
        "How many did you get right? Comment your answer, and follow Coding Cinema for the next coding challenge."
    ),
    "P22": (
        "The issue: removing an item shifts the later items left, while the loop moves on to the next "
        "position. Some values are skipped, and the list ends up with four and eight. "
        "A correct fix: loop over a copy of the list, or build a new list that keeps only the odd numbers. "
        "How many did you get right? Comment your answer, and follow Coding Cinema for the next coding challenge."
    ),
    "P23": (
        "The issue: a Python function returns none by default when it reaches the end without a return "
        "statement. The square is calculated, but it is never handed back, so the answer prints none. "
        "A correct fix: add return result inside the function. "
        "How many did you get right? Comment your answer, and follow Coding Cinema for the next coding challenge."
    ),
    "P24": (
        "The issue: the condition is parsed as the word orange, or apple in fruits. "
        "Any non-empty string is truthy, so the check is always true and it always finds something. "
        "A correct fix: test each fruit with the in keyword, or use any with a generator over both names. "
        "How many did you get right? Comment your answer, and follow Coding Cinema for the next coding challenge."
    ),
    "P25": (
        "The issue: the function calls itself with a smaller number and has no base case, so nothing "
        "ever tells it to stop. It prints past zero and then Python raises a recursion error. "
        "A correct fix: stop when the number drops below zero, or use a base case that matches the "
        "countdown you want. "
        "How many did you get right? Comment your answer, and follow Coding Cinema for the next coding challenge."
    ),
}
