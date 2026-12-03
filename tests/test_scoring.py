"""The debt formula. If these break, every number in the report is wrong."""
from app.analyzer import scoring
from app.analyzer.complexity import ComplexFunction
from app.analyzer.deps import Dependency
from app.analyzer.duplication import DuplicateBlock


def test_complexity_debt_is_one_hour_per_five_points_over_limit():
    finding = scoring.complexity_findings("a.py", [ComplexFunction("f", 1, 20)])[0]
    assert finding.debt_hours == 2.0            # (20 - 10) / 5
    assert finding.category == "complexity"
    assert "f" in finding.title


def test_complexity_exactly_at_limit_would_be_zero_debt():
    finding = scoring.complexity_findings("a.py", [ComplexFunction("f", 1, 10)])[0]
    assert finding.debt_hours == 0.0


def test_duplication_debt_is_half_hour_per_copy():
    block = DuplicateBlock("a.py", 1, 8, also_in=["b.py:5", "c.py:9"])   # 3 copies total
    finding = scoring.duplication_findings([block])[0]
    assert finding.debt_hours == 1.5
    assert "b.py:5" in finding.detail and "c.py:9" in finding.detail


def test_dependency_vulnerability_costs_two_hours_each():
    dep = Dependency("requests", "2.19.1", latest="2.32.0", vulns=["CVE-1", "CVE-2"])
    finding = scoring.dependency_findings([dep])[0]
    assert finding.debt_hours == 4.0
    assert "CVE-1" in finding.detail


def test_dependency_outdated_costs_one_hour_per_major():
    dep = Dependency("flask", "1.0.2", latest="3.1.0", majors_behind=2)
    finding = scoring.dependency_findings([dep])[0]
    assert finding.debt_hours == 2.0


def test_dependency_up_to_date_produces_no_finding():
    dep = Dependency("flask", "3.1.0", latest="3.1.0", majors_behind=0)
    assert scoring.dependency_findings([dep]) == []


def test_testing_debt_is_one_hour_per_100_lines():
    finding = scoring.testing_findings("big.py", 250)[0]
    assert finding.debt_hours == 2.5


def test_tiny_files_are_ignored_for_testing_debt():
    assert scoring.testing_findings("tiny.py", 15) == []


def test_leverage_ranks_cheap_high_impact_fixes_first():
    cheap_big = scoring.Finding("x", "a", None, "", "", fix_hours=1.0, debt_hours=4.0)
    costly_small = scoring.Finding("x", "b", None, "", "", fix_hours=4.0, debt_hours=1.0)
    assert cheap_big.leverage > costly_small.leverage


def test_grade_uses_debt_density_not_total():
    # 10 hours on a tiny project is terrible; 10 hours on a huge one is fine
    assert scoring.grade(10, 100) == "F"
    assert scoring.grade(10, 10_000) == "A"


def test_grade_boundaries():
    assert scoring.grade(4.9, 1000) == "A"
    assert scoring.grade(5.0, 1000) == "B"
    assert scoring.grade(12.0, 1000) == "C"
    assert scoring.grade(25.0, 1000) == "D"
    assert scoring.grade(45.0, 1000) == "F"
