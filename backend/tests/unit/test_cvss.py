"""T024：CVSS 3.1 计算单元测试——FIRST 官方向量全量锚定。"""

import pytest

from app.core.cvss import calculate, parse_vector, severity_of, roundup
from tests.unit.cvss_vectors import ILLEGAL_VECTORS, OFFICIAL_VECTORS


def test_official_vectors_exact():
    for vector, expected in OFFICIAL_VECTORS:
        score, _sev = calculate(vector)
        assert abs(score - expected) < 1e-9, f"{vector}: 期望 {expected}，实际 {score}"


def test_severity_boundaries():
    # 每条向量都来自官方 Examples 文档（分数在向量集内已验证）
    cases = {
        "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H": "critical",  # 9.8 Shellshock
        "CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:H/I:H/A:H": "critical",  # 9.0 CVE-2019-7551
        "CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:H/I:H/A:H": "high",      # 7.5 CVE-2016-2118
        "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:H/A:N": "medium",    # 6.8 Kaminsky（近 7.0 边界）
        "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N": "medium",    # 6.1 CVE-2017-5942
        "CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N": "medium",    # 4.2 CVE-2019-0884 Edge（近 4.0 边界）
        "CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N": "low",       # 3.1 POODLE
    }
    for vector, expected in cases.items():
        score, severity = calculate(vector)
        assert severity == expected, f"{vector}: score={score} severity={severity}"


def test_zero_impact_vector_scores_zero():
    score, severity = calculate("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N")
    assert score == 0.0
    assert severity == "low"


@pytest.mark.parametrize("vector", ILLEGAL_VECTORS)
def test_illegal_vectors_rejected(vector):
    with pytest.raises(ValueError):
        parse_vector(vector)


def test_roundup_matches_appendix_a():
    assert roundup(4.00) == 4.0
    assert roundup(4.02) == 4.1
    assert roundup(9.76) == 9.8


def test_severity_mapping_function():
    assert severity_of(0.0) == "low"
    assert severity_of(3.9) == "low"
    assert severity_of(4.0) == "medium"
    assert severity_of(6.9) == "medium"
    assert severity_of(7.0) == "high"
    assert severity_of(8.9) == "high"
    assert severity_of(9.0) == "critical"
    assert severity_of(10.0) == "critical"
