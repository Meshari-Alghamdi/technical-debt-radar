"""Dependency manifest parsing (offline — no network calls here)."""
from app.analyzer import deps


def test_parse_pinned_requirements(tmp_path):
    (tmp_path / "requirements.txt").write_text("flask==1.0.2\nrequests>=2.0\n# comment\nradon==6.0.1\n")
    found = deps.parse_requirements(tmp_path)
    assert [(d.name, d.version) for d in found] == [("flask", "1.0.2"), ("radon", "6.0.1")]
    assert all(d.ecosystem == "PyPI" for d in found)


def test_parse_maven_pom_with_property_versions(tmp_path):
    (tmp_path / "pom.xml").write_text("""<?xml version="1.0"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <properties><junit.version>4.12</junit.version></properties>
  <dependencies>
    <dependency><groupId>junit</groupId><artifactId>junit</artifactId><version>${junit.version}</version></dependency>
    <dependency><groupId>mysql</groupId><artifactId>mysql-connector-java</artifactId><version>8.0.33</version></dependency>
  </dependencies>
</project>""")
    found = deps.parse_maven(tmp_path)
    assert [(d.name, d.version) for d in found] == [("junit:junit", "4.12"), ("mysql:mysql-connector-java", "8.0.33")]
    assert all(d.ecosystem == "Maven" for d in found)


def test_parse_gradle_short_form(tmp_path):
    (tmp_path / "build.gradle").write_text("""
dependencies {
    implementation 'com.google.code.gson:gson:2.8.9'
    testImplementation("org.junit.jupiter:junit-jupiter:5.9.0")
}""")
    found = deps.parse_gradle(tmp_path)
    assert {d.name for d in found} == {"com.google.code.gson:gson", "org.junit.jupiter:junit-jupiter"}


def test_missing_manifest_returns_empty(tmp_path):
    assert deps.parse_requirements(tmp_path) == []
    assert deps.parse_maven(tmp_path) == []
    assert deps.parse_gradle(tmp_path) == []


def test_major_version_extraction():
    assert deps._major("3.1.2") == 3
    assert deps._major("10.0") == 10
    assert deps._major("weird") == 0


def test_network_failure_degrades_gracefully(tmp_path, monkeypatch):
    (tmp_path / "requirements.txt").write_text("flask==1.0.2\n")
    monkeypatch.setattr(deps, "_get_json", lambda *a, **k: None)   # simulate no internet
    found = deps.analyze(tmp_path)
    assert len(found) == 1
    assert found[0].checked is False
    assert found[0].vulns == []
