"""CVSS 3.1 权威计算（T027 / research D-06）。

依据：FIRST《CVSS v3.1 Specification Document》§7（公式）与 §7.4 表 16（权重）。
注意 v3.1 与 v3.0 的三处差异：AV:L=0.55；PR:H 在 Scope Changed 时=0.5；
Base Score 在 Scope Changed 时乘 1.08。
实现路线：按官方规范自实现（D-06 备选分支），正确性由 32 条 FIRST 官方
示例向量（tests/unit/cvss_vectors.py，源自 first.org/cvss/v3.1/examples）全量锚定，
前端 TS 镜像实现共用同一向量集。
"""

import math

WEIGHTS_AV = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}
WEIGHTS_AC = {"L": 0.77, "H": 0.44}
WEIGHTS_PR = {
    "U": {"N": 0.85, "L": 0.62, "H": 0.27},
    "C": {"N": 0.85, "L": 0.68, "H": 0.5},
}
WEIGHTS_UI = {"N": 0.85, "R": 0.62}
WEIGHTS_CIA = {"H": 0.56, "L": 0.22, "N": 0.0}

METRIC_ORDER = ("AV", "AC", "PR", "UI", "S", "C", "I", "A")
VALID_VALUES = {
    "AV": {"N", "A", "L", "P"},
    "AC": {"L", "H"},
    "PR": {"N", "L", "H"},
    "UI": {"N", "R"},
    "S": {"U", "C"},
    "C": {"H", "L", "N"},
    "I": {"H", "L", "N"},
    "A": {"H", "L", "N"},
}

SEVERITY_LOW = "low"
SEVERITY_MEDIUM = "medium"
SEVERITY_HIGH = "high"
SEVERITY_CRITICAL = "critical"


def roundup(x: float) -> float:
    """官方附录 A 伪代码：先放大取整，再做整数运算。"""
    int_input = round(x * 100000)
    if int_input % 10000 == 0:
        return int_input / 100000
    return (math.floor(int_input / 10000) + 1) / 10


def parse_vector(vector: str) -> dict[str, str]:
    """解析向量串；非法即抛 ValueError（FR-021/024）。"""
    if not isinstance(vector, str) or not vector.startswith("CVSS:3.1/"):
        raise ValueError("CVSS 向量无效：必须以 CVSS:3.1/ 开头")
    parts = vector.split("/")[1:]
    if len(parts) != len(METRIC_ORDER):
        raise ValueError(f"CVSS 向量无效：需要完整的 {len(METRIC_ORDER)} 个度量项")
    metrics: dict[str, str] = {}
    for part in parts:
        if ":" not in part:
            raise ValueError(f"CVSS 向量无效：度量项格式错误「{part}」")
        key, value = part.split(":", 1)
        if key not in VALID_VALUES:
            raise ValueError(f"CVSS 向量无效：未知度量项「{key}」")
        if value not in VALID_VALUES[key]:
            raise ValueError(f"CVSS 向量无效：{key} 的取值「{value}」非法")
        if key in metrics:
            raise ValueError(f"CVSS 向量无效：度量项 {key} 重复")
        metrics[key] = value
    missing = [k for k in METRIC_ORDER if k not in metrics]
    if missing:
        raise ValueError(f"CVSS 向量无效：缺少 {('、'.join(missing))} 度量项")
    return metrics


def severity_of(score: float) -> str:
    """FR-022：0.0–3.9 低 / 4.0–6.9 中 / 7.0–8.9 高 / 9.0–10.0 严重。"""
    if score >= 9.0:
        return SEVERITY_CRITICAL
    if score >= 7.0:
        return SEVERITY_HIGH
    if score >= 4.0:
        return SEVERITY_MEDIUM
    return SEVERITY_LOW


def calculate(vector: str) -> tuple[float, str]:
    """返回 (score, severity)；分数为官方 Roundup 后的 1 位小数值。"""
    m = parse_vector(vector)
    scope_changed = m["S"] == "C"

    iss = 1 - (
        (1 - WEIGHTS_CIA[m["C"]]) * (1 - WEIGHTS_CIA[m["I"]]) * (1 - WEIGHTS_CIA[m["A"]])
    )
    if scope_changed:
        impact = 7.52 * (iss - 0.029) - 3.25 * math.pow(iss - 0.02, 15)
    else:
        impact = 6.42 * iss

    exploitability = (
        8.22
        * WEIGHTS_AV[m["AV"]]
        * WEIGHTS_AC[m["AC"]]
        * WEIGHTS_PR["C" if scope_changed else "U"][m["PR"]]
        * WEIGHTS_UI[m["UI"]]
    )

    if impact <= 0:
        score = 0.0
    else:
        raw = min((1.08 if scope_changed else 1) * (impact + exploitability), 10)
        score = roundup(raw)

    return score, severity_of(score)
