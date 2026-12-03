"""Copy-paste detection across files."""
from app.analyzer import duplication

BLOCK = """
    subtotal = order.total
    tax_base = subtotal
    if region == "SA":
        tax = round(tax_base * 0.15, 2)
    else:
        tax = 0.0
    total = round(subtotal + tax + shipping, 2)
    receipt = {"subtotal": subtotal, "tax": tax, "total": total}
"""


def test_identical_block_in_three_files_is_reported_once():
    files = {
        "a.py": "def a():\n" + BLOCK,
        "b.py": "def b():\n" + BLOCK,
        "c.py": "def c():\n" + BLOCK,
    }
    blocks = duplication.analyze(files)
    assert len(blocks) == 1                              # one group, one recommendation
    assert len(blocks[0].also_in) == 2                   # the two other copies
    assert blocks[0].lines >= duplication.WINDOW


def test_unique_files_produce_no_duplicates():
    files = {
        "a.py": "def a():\n    return 1\n" * 3,
        "b.py": "\n".join(f"x{i} = {i} * 2 + compute({i})" for i in range(20)),
    }
    assert duplication.analyze(files) == []


def test_whitespace_and_comments_do_not_hide_a_duplicate():
    noisy = "\n".join(ln + "   # note" for ln in BLOCK.splitlines())
    files = {"a.py": BLOCK, "b.py": noisy.replace("    ", "\t")}
    assert len(duplication.analyze(files)) == 1


def test_imports_and_braces_alone_are_not_duplicates():
    java_boilerplate = "package x;\nimport a.b;\nimport a.c;\nimport a.d;\nimport a.e;\nimport a.f;\nimport a.g;\n{\n}\n"
    files = {"A.java": java_boilerplate, "B.java": java_boilerplate}
    assert duplication.analyze(files) == []


def test_blocks_shorter_than_window_are_ignored():
    short = "x = 1\ny = 2\nz = x + y\n"
    assert duplication.analyze({"a.py": short, "b.py": short}) == []
