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
