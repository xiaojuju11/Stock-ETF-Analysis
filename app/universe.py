"""Versioned research sample. Sector peers, not historical constituent claims."""

import pandas as pd

GROUPS = {
    "银行": (
        "中证银行",
        "512800 银行ETF",
        "600036 招商银行",
        "601398 工商银行",
        "601939 建设银行",
    ),
    "新能源": (
        "中证新能源",
        "516160 新能源ETF",
        "002594 比亚迪",
        "300750 宁德时代",
        "601012 隆基绿能",
    ),
    "半导体": (
        "中证全指半导体产品与设备",
        "512480 半导体ETF",
        "688981 中芯国际",
        "002371 北方华创",
        "688012 中微公司",
    ),
    "白酒": (
        "中证酒",
        "512690 酒ETF",
        "600519 贵州茅台",
        "000858 五粮液",
        "000568 泸州老窖",
    ),
    "医药": (
        "沪深300医药卫生",
        "512010 医药ETF",
        "600276 恒瑞医药",
        "603259 药明康德",
        "300760 迈瑞医疗",
    ),
}


def universe():
    rows = []
    for sector, (index, *members) in GROUPS.items():
        for i, member in enumerate(members):
            code, name = member.split()
            rows.append(
                (code, name, sector, "股票" if i else "ETF", index, members[0][:6])
            )
    rows.append(("000300", "沪深300", "市场", "指数", "沪深300", ""))
    return pd.DataFrame(
        rows, columns=["code", "name", "sector", "kind", "track", "peer"]
    )


META = universe()


def build_meta(groups):
    rows = []
    for sector, (index, *members) in groups.items():
        for i, member in enumerate(members):
            code, name = member.split(maxsplit=1)
            rows.append(
                (code, name, sector, "股票" if i else "ETF", index, members[0][:6])
            )
    rows.append(("000300", "沪深300", "市场", "指数", "沪深300", ""))
    return pd.DataFrame(
        rows, columns=["code", "name", "sector", "kind", "track", "peer"]
    )


def _check_code_name(code, name, label):
    code = str(code or "").strip()
    name = str(name or "").strip()
    if len(code) != 6 or not code.isdigit():
        raise ValueError(f"{label}代码必须是 6 位数字")
    if not name or len(name) > 20 or any(ch.isspace() for ch in name):
        raise ValueError(f"{label}名称需为 1–20 个非空白字符")
    return code, name


def validate_custom_group(sector, track, etf_code, etf_name, stocks, existing_groups):
    sector = str(sector or "").strip()
    track = str(track or "").strip()
    if not sector or len(sector) > 12 or sector == "市场":
        raise ValueError("行业名称需为 1–12 个字符，且不能为“市场”")
    if sector in existing_groups:
        raise ValueError(f"行业“{sector}”已存在")
    if not track or len(track) > 40:
        raise ValueError("跟踪指数说明需为 1–40 个字符")
    if len(stocks) != 3:
        raise ValueError("每个行业必须配置恰好 3 只代表性个股")
    members = []
    seen_codes = {"000300"}
    code, name = _check_code_name(etf_code, etf_name, "行业 ETF ")
    if code in seen_codes:
        raise ValueError(f"代码 {code} 与市场指数冲突")
    seen_codes.add(code)
    members.append(f"{code} {name}")
    for idx, (s_code, s_name) in enumerate(stocks, start=1):
        c, nm = _check_code_name(s_code, s_name, f"代表股 #{idx} ")
        if c in seen_codes:
            raise ValueError(f"组内存在重复代码 {c}")
        seen_codes.add(c)
        members.append(f"{c} {nm}")
    # Reject cross-sector duplicate codes so pivot/merge keys stay unique
    existing_codes = {
        m.split(maxsplit=1)[0]
        for items in existing_groups.values()
        for m in items[1:]
    }
    for m in members:
        c = m.split(maxsplit=1)[0]
        if c in existing_codes:
            raise ValueError(f"代码 {c} 已存在于其他行业组中")
    return sector, (track, *members)
