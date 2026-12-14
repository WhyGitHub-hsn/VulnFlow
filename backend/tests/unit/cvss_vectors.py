"""CVSS 3.1 官方测试向量集（双端共用：pytest 与 Vitest 必须保持一致）。

来源：FIRST《CVSS v3.1 Examples》（https://www.first.org/cvss/v3.1/examples）
每条 = (完整向量串, 官方 Base Score)。覆盖 3.1–10.0 全分段与 Round 边界。
前端镜像文件：frontend/tests/fixtures/cvss-vectors.ts —— 修改时两端同步！
"""

# fmt: off
OFFICIAL_VECTORS: list[tuple[str, float]] = [
    # CVE-2014-3566 POODLE
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N", 3.1),
    # CVE-2013-0375 MySQL 存储型 SQL 注入
    ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:C/C:L/I:L/A:N", 6.4),
    # CVE-2009-0783 Tomcat XML Parser
    ("CVSS:3.1/AV:L/AC:L/PR:H/UI:N/S:U/C:L/I:L/A:L", 4.2),
    # CVE-2012-1516 VMware Guest-to-Host Escape
    ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:H/A:H", 9.9),
    # CVE-2012-0384 Cisco IOS 命令执行
    ("CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H", 7.2),
    # CVE-2015-1098 iWork DoS/RCE
    ("CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H", 7.8),
    # CVE-2014-0160 Heartbleed
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", 7.5),
    # CVE-2014-6271 Shellshock
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", 9.8),
    # CVE-2008-1447 DNS Kaminsky
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:H/A:N", 6.8),
    # CVE-2014-2005 Sophos 登录绕过
    ("CVSS:3.1/AV:P/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", 6.8),
    # CVE-2010-0467 Joomla 目录穿越
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:L/I:N/A:N", 5.8),
    # CVE-2012-1342 Cisco ACL 绕过
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:N/I:L/A:N", 5.8),
    # CVE-2013-6014 Juniper Proxy ARP DoS
    ("CVSS:3.1/AV:A/AC:L/PR:N/UI:N/S:C/C:H/I:N/A:H", 9.3),
    # CVE-2019-7551 Cantemo 存储型 XSS
    ("CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:H/I:H/A:H", 9.0),
    # CVE-2009-0658 Adobe Acrobat 缓冲区溢出
    ("CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H", 7.8),
    # CVE-2011-1265 Windows Bluetooth RCE
    ("CVSS:3.1/AV:A/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", 8.8),
    # CVE-2014-2019 iCloud 激活锁绕过
    ("CVSS:3.1/AV:P/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:N", 4.6),
    # CVE-2015-0970 SearchBlox CSRF
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H", 8.8),
    # CVE-2014-0224 CCS 注入
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N", 7.4),
    # CVE-2016-1645 Chrome PDFium RCE
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H", 8.8),
    # CVE-2016-0128 Badlock（Windows 变体）
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:H/I:H/A:N", 6.8),
    # CVE-2016-2118 Badlock（SAMBA 变体）
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:H/I:H/A:H", 7.5),
    # CVE-2017-5942 WP Mail 反射型 XSS
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1),
    # CVE-2012-5376 Chrome Sandbox Bypass
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:H/I:H/A:H", 9.6),
    # CVE-2018-18913 Opera DLL 劫持
    ("CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H", 7.8),
    # CVE-2016-5558 Oracle Outside In RCE
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:L/A:L", 8.6),
    # CVE-2016-5729 Lenovo SMM Exploit
    ("CVSS:3.1/AV:L/AC:L/PR:H/UI:N/S:C/C:H/I:H/A:H", 8.2),
    # CVE-2015-2890 UEFI Flash 未锁定
    ("CVSS:3.1/AV:L/AC:L/PR:H/UI:N/S:U/C:N/I:H/A:H", 6.0),
    # CVE-2018-3652 Intel DCI
    ("CVSS:3.1/AV:P/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 7.6),
    # CVE-2019-0884 脚本引擎内存破坏（IE）
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:H/I:H/A:H", 7.5),
    # CVE-2019-0884 脚本引擎内存破坏（Edge）
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N", 4.2),
    # 规范满分向量（Scope Changed 全高）
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0),
]
# fmt: on

ILLEGAL_VECTORS: list[str] = [
    "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",       # 缺 CVSS:3.1 前缀
    "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H",  # 缺 A 度量项
    "CVSS:3.1/AV:X/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",  # 非法值
    "CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",  # 版本必须是 3.1
    "CVSS:3.1/AV:N/AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",  # 重复度量项
    "",
]
