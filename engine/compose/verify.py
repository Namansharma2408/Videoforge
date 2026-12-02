"""Check that every solution shown on screen is real, compilable code with the outputs the video claims.

Python: the spec's `solution.code` is executed and every terminal_run output is compared.
C++ / Java: each `code_show` item is compiled exactly as shown (LeetCode style: the headers
`#include <bits/stdc++.h>` + `using namespace std;` / `import java.util.*;` are implied, like on
LeetCode) with warnings as errors, then run on the same terminal_run tests through a generated
driver. Outputs are printed in Python repr style so they compare against the same `out` strings.

Argument types are inferred from the JSON test values (list of ints -> vector<int> / int[], ...);
a code_show item can override them with `arg_types: ["vector<int>&", "int"]`.
Results are cached by source hash in data/cache/compose_verify, so re-renders cost nothing.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

CACHE = Path("data/cache/compose_verify")
LABEL = {"cpp": "C++", "java": "Java", "python": "Python"}
SHOWN = {"cpp": "g++ C++17", "java": "javac Java 17"}   # how the side card names the check
COMPILER = {"cpp": "g++ -std=c++17 -Wall -Wextra -Werror", "java": "javac -Xlint:all -Werror"}


class VerifyError(ValueError):
    pass


def tests_of(spec) -> list[dict]:
    """Tests with args: the solution's own `tests` plus every terminal_run test shown on screen."""
    own = spec.solution.tests if spec.solution else []
    return [t for t in own if "args" in t] + [t for seg in spec.segments if seg.kind == "terminal_run"
                                              for t in seg.model_extra["tests"] if "args" in t]


# ------------------------------------------------------------------ python
def python(spec, log=print) -> None:
    sol = spec.solution
    if sol is None:
        return
    from typing import List, Optional  # noqa: F401  (names LeetCode signatures use)
    ns: dict = {"List": List, "Optional": Optional}
    exec("\n".join(sol.code + sol.harness), ns)  # noqa: S102  (the spec author's own solution code)
    fn = getattr(ns["Solution"](), sol.entry)
    for t in tests_of(spec):
        args = json.loads(json.dumps(t["args"]))
        result = fn(*args)
        got = repr(args[t["in_place_arg"]] if "in_place_arg" in t else result)
        t.setdefault("call", f"{sol.entry}({', '.join(repr(a) for a in t['args'])})")
        t.setdefault("out", got)
        if t["out"] != got:
            raise VerifyError(f"test {t.get('id', t['call'])}: spec says {t['out']} but the solution returns {got}")
        log(f"  verified python {t['call']} -> {got}")


# ------------------------------------------------------------------ type inference + literals
def infer(v, lang: str) -> str:
    if isinstance(v, bool):
        return "bool" if lang == "cpp" else "boolean"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "double"
    if isinstance(v, str):
        return "string" if lang == "cpp" else "String"
    if isinstance(v, list):
        inner = infer(v[0], lang) if v else "int"
        return f"vector<{inner}>" if lang == "cpp" else f"{inner}[]"
    raise VerifyError(f"cannot infer a {LABEL[lang]} type for test value {v!r}; set arg_types on the code_show item")


def _q(s: str) -> str:
    return json.dumps(s)  # a JSON string literal is a valid C++/Java string literal for normal text


def literal(v, typ: str, lang: str) -> str:
    t = typ.replace("&", "").replace("const ", "").strip()
    if t in ("bool", "boolean"):
        return "true" if v else "false"
    if t in ("string", "String"):
        return _q(v)
    if t == "char":
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if t in ("long long", "long"):
        return f"{v}LL" if lang == "cpp" else f"{v}L"
    if t in ("int", "double", "float"):
        return repr(v) if isinstance(v, float) else str(v)
    if lang == "cpp" and t.startswith("vector<"):
        inner = t[7:-1]
        return "{" + ", ".join(literal(x, inner, lang) for x in v) + "}"
    if lang == "java" and t.endswith("[]"):
        inner = t[:-2]
        return f"new {t}{{" + ", ".join(literal(x, inner, lang) for x in v) + "}"
    if lang == "java" and t.startswith("List<"):
        inner = {"Integer": "int", "Long": "long", "Double": "double", "Boolean": "boolean",
                 "Character": "char"}.get(t[5:-1], t[5:-1])
        return "new ArrayList<>(Arrays.asList(" + ", ".join(literal(x, inner, lang) for x in v) + "))"
    raise VerifyError(f"unsupported {LABEL[lang]} argument type {typ!r}")


# ------------------------------------------------------------------ drivers
CPP_SHOW = r"""
inline std::string vf_show(int v) { return std::to_string(v); }
inline std::string vf_show(long long v) { return std::to_string(v); }
inline std::string vf_show(bool v) { return v ? "True" : "False"; }
inline std::string vf_show(double v) {
    std::ostringstream output;
    output << v;
    auto text = output.str();
    if (std::isfinite(v) && text.find_first_of(".eE") == std::string::npos) text += ".0";
    return text;
}
inline std::string vf_show(const std::string& v) { return "'" + v + "'"; }
inline std::string vf_show(char v) { return std::string("'") + v + "'"; }
template <class T> std::string vf_show(const std::vector<T>& v) {
    std::string s = "[";
    for (size_t i = 0; i < v.size(); i++) s += (i ? ", " : "") + vf_show(v[i]);
    return s + "]";
}
"""

JAVA_SHOW = r"""
    static String show(Object o) {
        if (o == null) return "None";
        if (o instanceof Boolean) return ((Boolean) o) ? "True" : "False";
        if (o instanceof String) return "'" + o + "'";
        if (o instanceof Character) return "'" + o + "'";
        if (o instanceof int[]) { int[] a = (int[]) o; List<Object> l = new ArrayList<>(); for (int x : a) l.add(x); return show(l); }
        if (o instanceof long[]) { long[] a = (long[]) o; List<Object> l = new ArrayList<>(); for (long x : a) l.add(x); return show(l); }
        if (o instanceof double[]) { double[] a = (double[]) o; List<Object> l = new ArrayList<>(); for (double x : a) l.add(x); return show(l); }
        if (o instanceof boolean[]) { boolean[] a = (boolean[]) o; List<Object> l = new ArrayList<>(); for (boolean x : a) l.add(x); return show(l); }
        if (o instanceof char[]) { char[] a = (char[]) o; List<Object> l = new ArrayList<>(); for (char x : a) l.add(x); return show(l); }
        if (o instanceof Object[]) return show(Arrays.asList((Object[]) o));
        if (o instanceof List<?>) {
            StringBuilder s = new StringBuilder("[");
            List<?> l = (List<?>) o;
            for (int i = 0; i < l.size(); i++) s.append(i > 0 ? ", " : "").append(show(l.get(i)));
            return s.append("]").toString();
        }
        return String.valueOf(o);
    }
"""


def _arg_types(item: dict, tests: list[dict], lang: str) -> list[str]:
    if item.get("arg_types"):
        return item["arg_types"]
    return [infer(a, lang) for a in tests[0]["args"]]


def cpp_source(item: dict, entry: str, tests: list[dict]) -> str:
    types = _arg_types(item, tests, "cpp")
    calls = []
    for t in tests:
        decl = " ".join(f"{ty.replace('&', '').replace('const ', '').strip()} a{k} = {literal(v, ty, 'cpp')};"
                        for k, (v, ty) in enumerate(zip(t["args"], types)))
        args = ", ".join(f"a{k}" for k in range(len(types)))
        call = f"sol.{entry}({args})"
        if "in_place_arg" in t:
            decl += f" {call};"
            call = f"a{t['in_place_arg']}"
        calls.append(f"    {{ Solution sol; {decl} std::cout << vf_show({call}) << \"\\n\"; }}")
    return ("#include <bits/stdc++.h>\nusing namespace std;\n\n" + "\n".join(item["code"] + item.get("harness", [])) + "\n" + CPP_SHOW
            + "\nint main() {\n" + "\n".join(calls) + "\n    return 0;\n}\n")


def java_source(item: dict, entry: str, tests: list[dict]) -> str:
    types = _arg_types(item, tests, "java")
    calls = []
    for t in tests:
        decl = " ".join(f"{ty} a{k} = {literal(v, ty, 'java')};" for k, (v, ty) in enumerate(zip(t["args"], types)))
        args = ", ".join(f"a{k}" for k in range(len(types)))
        call = f"sol.{entry}({args})"
        if "in_place_arg" in t:
            decl += f" {call};"
            call = f"a{t['in_place_arg']}"
        calls.append(f"        {{ Solution sol = new Solution(); {decl} System.out.println(show({call})); }}")
    return ("import java.util.*;\n\n" + "\n".join(item["code"] + item.get("harness", [])) + "\n\npublic class Main {\n" + JAVA_SHOW
            + "\n    public static void main(String[] args) {\n" + "\n".join(calls) + "\n    }\n}\n")


def _run(cmd: list[str], cwd: Path, what: str, timeout=60) -> str:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise VerifyError(f"{what} timed out") from None
    if r.returncode != 0:
        raise VerifyError(f"{what} failed:\n{(r.stderr or r.stdout).strip()[:3000]}")
    return r.stdout


def compile_and_run(lang: str, source: str) -> list[str]:
    tool = {"cpp": "g++", "java": "javac"}[lang]
    if not shutil.which(tool):
        raise VerifyError(f"{tool} is not installed, so the {LABEL[lang]} code cannot be verified")
    with tempfile.TemporaryDirectory(prefix=f"vf_{lang}_") as d:
        d = Path(d)
        if lang == "cpp":
            (d / "main.cpp").write_text(source)
            _run(COMPILER["cpp"].split() + ["-O1", "main.cpp", "-o", "main"], d, "C++ compile")
            out = _run(["./main"], d, "C++ run", 10)
        else:
            (d / "Main.java").write_text(source)
            _run(COMPILER["java"].split() + ["Main.java"], d, "Java compile")
            out = _run(["java", "-cp", ".", "Main"], d, "Java run", 20)
    return out.splitlines()


# ------------------------------------------------------------------ code_show items
def ports(spec, log=print) -> dict[int, dict]:
    """Compile + run every code_show item. Returns {segment index: {item index: check text}}."""
    tests = tests_of(spec)
    entry = spec.solution.entry if spec.solution else None
    checks: dict[int, dict] = {}
    for si, seg in enumerate(spec.segments):
        if seg.kind != "code_show":
            continue
        for ii, item in enumerate(seg.model_extra["codes"]):
            lang = item["language"]
            if lang not in ("cpp", "java") or item.get("verify") is False:
                continue
            ent = item.get("entry") or entry
            if not ent or not tests:
                raise VerifyError(f"code_show {LABEL[lang]}: needs solution.entry and terminal_run tests with args to verify")
            src = (cpp_source if lang == "cpp" else java_source)(item, ent, tests)
            want = [t["out"] for t in tests]
            key = hashlib.sha1(json.dumps([lang, src, want, COMPILER[lang]]).encode()).hexdigest()
            hit = CACHE / f"{key}.ok"
            cached = hit.exists()
            if not cached:
                got = compile_and_run(lang, src)
                for t, g in zip(tests, got + [""] * len(tests)):
                    if g != t["out"]:
                        raise VerifyError(f"{LABEL[lang]} code: test {t.get('id')} printed {g!r}, the video shows {t['out']!r}")
                CACHE.mkdir(parents=True, exist_ok=True)
                hit.write_text(src)
            log(f"  verified {LABEL[lang]}: compiles ({COMPILER[lang]}), {len(tests)}/{len(tests)} tests"
                + (" (cached)" if cached else ""))
            checks.setdefault(si, {})[ii] = {"compiler": SHOWN[lang], "passed": len(tests)}
    return checks


def all_code(spec, log=print) -> dict[int, dict]:
    python(spec, log)
    return ports(spec, log)
