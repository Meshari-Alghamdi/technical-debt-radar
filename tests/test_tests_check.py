"""Test-presence heuristic for Python and Java naming conventions."""
from app.analyzer import tests_check


def test_python_module_with_matching_test_file_is_tested():
    files = {"shop/tax.py": "def tax(): pass", "tests/test_tax.py": "from shop.tax import tax"}
    assert tests_check.analyze(files) == {"shop/tax.py": True}


def test_python_module_imported_by_any_test_is_tested():
    files = {"shop/utils.py": "def f(): pass", "tests/test_other.py": "from shop.utils import f"}
    assert tests_check.analyze(files)["shop/utils.py"] is True


def test_python_module_with_no_test_is_untested():
    files = {"shop/checkout.py": "def go(): pass", "tests/test_tax.py": "import shop.tax"}
    assert tests_check.analyze(files)["shop/checkout.py"] is False


def test_java_class_with_suffix_test_file_is_tested():
    files = {"dao/UserDAO.java": "class UserDAO {}", "test/UserDAOTest.java": "class UserDAOTest {}"}
    assert tests_check.analyze(files)["dao/UserDAO.java"] is True


def test_java_class_referenced_inside_a_test_is_tested():
    files = {"model/Room.java": "class Room {}", "test/AllTests.java": "new Room();"}
    assert tests_check.analyze(files)["model/Room.java"] is True


def test_init_and_test_files_are_never_listed_as_sources():
    files = {"pkg/__init__.py": "", "tests/test_x.py": "", "pkg/x.py": "x=1"}
    result = tests_check.analyze(files)
    assert set(result) == {"pkg/x.py"}
