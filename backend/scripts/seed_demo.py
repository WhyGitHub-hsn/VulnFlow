"""演示数据种子：首次部署后一键灌入演示项目/测试人员/工单，正式使用前自行删除。

用法（compose 环境，容器内已自带本脚本）：
    docker compose exec app python scripts/seed_demo.py

- 4 个项目、4 名测试人员（key 明文仅打印一次）、20 张工单
- 工单时间打散到近 14 天，让看板趋势/时间筛选有真实感
- 幂等：检测到任一同名项目即整体跳过；删除演示数据直接在界面操作
  （删除项目即从统计中移除；数据库中的工单记录随 pgdata 卷保留）
"""

import sys
from datetime import timedelta

from app.core.cvss import calculate
from app.core.security import (
    encrypt_key,
    generate_key_plaintext,
    mask_key,
    sha256_hex,
)
from app.db import SessionLocal
from app.models import (
    PROJECT_DELETED,
    AdminUser,
    ApiKey,
    KeyProjectGrant,
    Project,
    Ticket,
    utcnow,
)
from app.services.numbering import allocate_seq

EXPIRES_DAYS = 14

PROJECTS = [
    ("某政务系统渗透测试", "2026 Q4 验收项目"),
    ("电商平台安全评估", "大促前安全检查"),
    ("内部 OA 系统测试", "采购前安全评估"),
    ("APP 接口安全测试", "Android/iOS 客户端"),
]

CRIT_1 = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"  # 9.8
CRIT_2 = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H"  # 10.0
HIGH_1 = "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H"
HIGH_2 = "CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:U/C:H/I:H/A:H"
HIGH_3 = "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:H/I:L/A:N"
MED_1 = "CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:L/I:L/A:N"
MED_2 = "CVSS:3.1/AV:N/AC:H/PR:L/UI:N/S:U/C:L/I:L/A:L"
MED_3 = "CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:U/C:L/I:L/A:N"
LOW_1 = "CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N"
LOW_2 = "CVSS:3.1/AV:L/AC:H/PR:H/UI:R/S:U/C:L/I:L/A:L"

STEPS = "<p>1. 访问目标</p><p>2. 发送构造请求</p><p>3. 观察响应确认漏洞</p>"

# (测试人员, 项目名, 标题, 目标, 向量, 时间偏移)
TICKETS = [
    ("张三", "某政务系统渗透测试", "后台管理接口存在未授权访问", "http://gov-demo.example.com/admin/api/users", CRIT_1, (6, 0)),
    ("张三", "某政务系统渗透测试", "敏感信息泄露：.env 配置文件可直读", "http://gov-demo.example.com", HIGH_1, (3, 0)),
    ("张三", "某政务系统渗透测试", "存储型 XSS（留言板富文本）", "http://gov-demo.example.com", HIGH_3, (1, 0)),
    ("张三", "某政务系统渗透测试", "CSRF：绑定邮箱无 Token 校验", "http://gov-demo.example.com", MED_1, (4, 0)),
    ("张三", "某政务系统渗透测试", "Reflected XSS（站内搜索参数未过滤）", "http://gov-demo.example.com", LOW_1, (8, 0)),
    ("李四", "某政务系统渗透测试", "目录遍历读取任意文件", "http://gov-demo.example.com", HIGH_2, (1, 6)),
    ("李四", "电商平台安全评估", "SQL 注入（商品搜索接口）", "https://mall.example.com/api/search?q=", CRIT_2, (0, 5)),
    ("李四", "电商平台安全评估", "优惠券接口存在水平越权", "https://mall.example.com/api/coupon/10086", HIGH_1, (0, 9)),
    ("李四", "电商平台安全评估", "短信验证码无频率限制可爆破", "https://mall.example.com", MED_2, (2, 0)),
    ("王五", "电商平台安全评估", "支付金额前端可篡改（0 元购）", "https://mall.example.com/api/order/create", CRIT_1, (2, 4)),
    ("王五", "电商平台安全评估", "接口返回明文手机号（未脱敏）", "https://mall.example.com", MED_3, (4, 1)),
    ("王五", "电商平台安全评估", "小程序 WebSocket 未校验 Origin", "https://mall.example.com", LOW_1, (8, 0)),
    ("王五", "内部 OA 系统测试", "弱口令：admin/admin123 可登录", "http://oa-inner.example.com/login", HIGH_2, (0, 2)),
    ("王五", "内部 OA 系统测试", "文件上传未校验类型可传 webshell", "http://oa-inner.example.com/attachment/upload", CRIT_1, (10, 0)),
    ("赵六", "内部 OA 系统测试", "Session 不失效（登出后仍可用）", "http://oa-inner.example.com", MED_2, (6, 2)),
    ("赵六", "内部 OA 系统测试", "报错页面泄露堆栈与版本信息", "http://oa-inner.example.com", LOW_2, (12, 0)),
    ("李四", "APP 接口安全测试", "APP 签名算法硬编码可伪造请求", "app://com.demo.mall/api/v1/sign", CRIT_2, (10, 3)),
    ("李四", "APP 接口安全测试", "接口未校验设备唯一性可批量注册", "https://api-mall.example.com/v1/register", HIGH_3, (13, 0)),
    ("张三", "APP 接口安全测试", "本地日志泄露用户 Token", "app://com.demo.mall", MED_3, (5, 0)),
    ("张三", "APP 接口安全测试", "WebView 未禁用 file 协议", "app://com.demo.mall", LOW_1, (9, 0)),
]

# 测试人员 → 授权项目（按下标）
GRANTS = {
    "张三": [0, 1, 2, 3],
    "李四": [0, 1, 2, 3],
    "王五": [1, 2],
    "赵六": [2],
}


def main() -> int:
    db = SessionLocal()
    try:
        admin = db.query(AdminUser).first()
        if admin is None:
            print("错误：数据库中还没有管理员账号，请先启动服务完成初始化")
            return 1

        existing = []
        for name, _ in PROJECTS:
            found = (
                db.query(Project)
                .filter(Project.name == name, Project.status != PROJECT_DELETED)
                .first()
            )
            if found is not None:
                existing.append(found.name)
        if existing:
            print(f"检测到同名项目已存在（{', '.join(existing)}），跳过演示数据灌入。")
            return 0

        # 项目
        projects = []
        for name, remark in PROJECTS:
            p = Project(name=name, remark=remark)
            db.add(p)
            db.flush()
            projects.append(p)
        db.flush()

        # 测试人员 key 与授权
        keys: dict[str, ApiKey] = {}
        plaintexts: dict[str, str] = {}
        for tester, idxs in GRANTS.items():
            plaintext = generate_key_plaintext()
            key = ApiKey(
                display_name=tester,
                key_hash=sha256_hex(plaintext),
                key_masked=mask_key(plaintext),
                key_encrypted=encrypt_key(plaintext),
                issued_by=admin.id,
                expires_at=utcnow() + timedelta(days=EXPIRES_DAYS),
            )
            db.add(key)
            db.flush()
            for i in idxs:
                db.add(KeyProjectGrant(key_id=key.id, project_id=projects[i].id, granted_by=admin.id))
            keys[tester] = key
            plaintexts[tester] = plaintext

        # 工单（时间打散到近 14 天）
        now = utcnow()
        by_name = {p.name: p for p in projects}
        sev_count: dict[str, int] = {}
        for tester, proj_name, title, target, vector, (days, hours) in TICKETS:
            score, severity = calculate(vector)
            project = by_name[proj_name]
            ticket = Ticket(
                project_id=project.id,
                seq=allocate_seq(db, project.id),
                created_by_key_id=keys[tester].id,
                target=target,
                title=title,
                cvss_vector=vector,
                cvss_score=score,
                severity=severity,
                description=f"演练数据：{title}。验证过程与截图详见复现步骤。",
                location=target,
                payload="演练数据占位 payload",
                steps_html=STEPS,
            )
            offset = timedelta(days=days, hours=hours)
            ticket.created_at = now - offset
            ticket.updated_at = now - offset
            db.add(ticket)
            sev_count[severity] = sev_count.get(severity, 0) + 1

        db.commit()

        print("演示数据灌入完成：")
        print(f"  项目 {len(projects)} 个；工单 {len(TICKETS)} 张（{sev_count}）")
        print("  测试人员 key（明文仅本次展示，可直接用于登录体验）：")
        for tester in sorted(plaintexts):
            print(f"    {tester}: {plaintexts[tester]}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
