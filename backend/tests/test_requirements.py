from app.services.requirements import extract_requirements


def test_extracts_numbered_requirements() -> None:
    requirements = extract_requirements("1. Users can log in.\n2. API must have tests.")
    assert [item.code for item in requirements] == ["R-001", "R-002"]
    assert requirements[0].statement == "Users can log in."
