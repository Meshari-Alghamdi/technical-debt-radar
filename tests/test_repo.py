"""Source discovery and language detection."""
from app.analyzer import repo


def test_finds_python_and_java_but_skips_build_dirs(tmp_path):
    (tmp_path / "a.py").write_text("x = 1")
    (tmp_path / "B.java").write_text("class B {}")
    (tmp_path / "notes.txt").write_text("ignored")
    (tmp_path / "node_modules").mkdir(); (tmp_path / "node_modules" / "z.py").write_text("x")
    (tmp_path / "target").mkdir();       (tmp_path / "target" / "Z.java").write_text("x")
    found = [p.name for p in repo.source_files(tmp_path)]
    assert found == ["B.java", "a.py"]


def test_language_detection():
    assert repo.language_of("x/y.py") == "python"
    assert repo.language_of("x/Y.java") == "java"
    assert repo.language_of("x/y.txt") == "unknown"


def test_dominant_language_is_the_majority():
    assert repo.dominant_language(["a.py", "b.py", "C.java"]) == "python"
    assert repo.dominant_language(["A.java", "B.java", "c.py"]) == "java"


def test_local_folder_workspace_is_not_deleted_on_cleanup(tmp_path):
    ws = repo.acquire(str(tmp_path))
    assert ws.root == tmp_path.resolve() and ws.cleanup is False
    ws.remove()
    assert tmp_path.exists()


def test_missing_folder_raises():
    import pytest
    with pytest.raises(FileNotFoundError):
        repo.acquire("/definitely/not/here")


def test_python_line_counter_skips_blank_and_comment_lines():
    assert repo.count_code_lines("x = 1\n\n# c\ny = 2\n") == 2
