"""Cyclomatic complexity for Python (radon) and Java (own parser) must agree on the definition."""
from app.analyzer import complexity, java

SIMPLE_PY = "def f(x):\n    return x + 1\n"

BRANCHY_PY = "def f(a, b, c):\n" + "".join(f"    if a == {i}:\n        return {i}\n" for i in range(12)) + "    return 0\n"

SIMPLE_JAVA = """
public class A {
    public int f(int x) { return x + 1; }
}
"""

BRANCHY_JAVA = """
public class A {
    public int f(int a) {
        if (a == 1 || a == 2) return 1;      // if + ||
        if (a == 3 && a > 0) return 2;       // if + &&
        for (int i = 0; i < a; i++) {        // for
            while (i > 100) { i--; }         // while
        }
        switch (a) {
            case 4: return 4;                // case
            case 5: return 5;                // case
            case 6: return 6;                // case
            case 7: return 7;                // case
            default: break;
        }
        try { a++; } catch (Exception e) {}  // catch
        return a > 0 ? 1 : 0;                // ternary
    }
}
"""


def test_python_simple_function_is_under_threshold():
    assert complexity.analyze(SIMPLE_PY) == []


def test_python_branchy_function_is_flagged_with_correct_value():
    found = complexity.analyze(BRANCHY_PY)
    assert len(found) == 1
    assert found[0].name == "f"
    assert found[0].complexity == 13            # 1 + 12 ifs


def test_python_syntax_error_does_not_crash():
    assert complexity.analyze("def broken(:\n") == []


def test_java_simple_method_is_under_threshold():
    assert java.analyze(SIMPLE_JAVA) == []


def test_java_counts_every_decision_point_type():
    found = java.analyze(BRANCHY_JAVA)
    assert len(found) == 1
    assert found[0].name == "f"
    # 1 + if,||,if,&&,for,while,case×4,catch,ternary = 1 + 12
    assert found[0].complexity == 13


def test_java_ignores_keywords_inside_strings_and_comments():
    src = """
    public class A {
        public void f() {
            String s = "if (x) { case 1: } while (true)";   // if for while case
            /* if if if if if if if if if if if if */
        }
    }
    """
    assert java.analyze(src) == []


def test_java_does_not_treat_control_blocks_as_methods():
    src = """
    public class A {
        public void f(int a) {
            if (a > 0) {
                for (int i = 0; i < 3; i++) {}
            }
        }
    }
    """
    # only one real method; the nested `if (...) {` must not be reported as a method named "if"
    java.THRESHOLD = 0
    try:
        names = [m.name for m in java.analyze(src)]
    finally:
        java.THRESHOLD = complexity.THRESHOLD
    assert names == ["f"]


def test_java_line_counter_skips_comments_and_lone_braces():
    src = "package a;\n// comment\npublic class A {\n    int x = 1;\n}\n"
    assert java.count_code_lines(src) == 3      # package, class line, field
