#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
增强型数据处理脚本
目标：在现有清洗基础上，导出研究就绪的数据与统计，便于论文撰写。
输出目录：academic_analysis_results
输出清单：
- funds_clean.(csv|parquet)、policies_clean.(csv|parquet)
- missingness_report.xlsx（缺失值报告）
- distributions.xlsx（分布与分位数：原始/去极值）
- region_mapping.csv（原始地区→标准省份 映射及频次）
- funds_with_policy_lags.(xlsx|parquet)（合并省级当年/滞后政策强度）
- crosstabs.xlsx（多维交叉表：类型×参与度、规模×参与度、地区层级×类型等）
- 数据增强处理与研究就绪包说明.md（说明文档）
"""

import os
import pandas as pd
import numpy as np

from academic_empirical_analysis import AcademicEmpiricalAnalyzer


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def winsorize_series(series: pd.Series, lower: float = 0.01, upper: float = 0.99) -> pd.Series:
    """按分位数上下限截断，降低极端值影响。"""
    s = pd.to_numeric(series, errors="coerce")
    lo = s.quantile(lower)
    hi = s.quantile(upper)
    return s.clip(lower=lo, upper=hi)


def numeric_percentiles(series: pd.Series, label: str) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").dropna()
    qs = [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
    data = {f"p{int(q*100):02d}": s.quantile(q) for q in qs}
    return pd.Series(data, name=label)


def build_missingness(df: pd.DataFrame, name: str) -> pd.DataFrame:
    total = len(df)
    rows = []
    for col in df.columns:
        miss = df[col].isna().sum()
        rows.append({
            "dataset": name,
            "column": col,
            "dtype": str(df[col].dtype),
            "missing_count": miss,
            "missing_pct": round(miss / total * 100, 2)
        })
    return pd.DataFrame(rows).sort_values(["missing_pct", "column"], ascending=[False, True])


def build_data_dictionary(df: pd.DataFrame, title: str) -> str:
    lines = [f"### {title}", "", "| 变量 | 类型 | 非缺失数 | 唯一值数 | 示例值 |", "|------|------|--------|--------|--------|"]
    for col in df.columns:
        series = df[col]
        dtype = str(series.dtype)
        nn = series.notna().sum()
        nunique = series.nunique(dropna=True)
        examples = series.dropna().astype(str).unique()[:3]
        ex = ", ".join(map(str, examples)) if len(examples) else ""
        lines.append(f"| {col} | {dtype} | {nn} | {nunique} | {ex} |")
    lines.append("")
    return "\n".join(lines)


def main():
    results_dir = "academic_analysis_results"
    ensure_dir(results_dir)

    # 运行加载与预处理（不输出 emoji，避免 Windows 控制台编码问题）
    analyzer = AcademicEmpiricalAnalyzer()
    analyzer.load_data()
    analyzer.preprocess_data()

    funds = analyzer.funds_df.copy()
    policies = analyzer.policies_df.copy()

    # 1) 导出清洗后的数据
    funds_out_csv = os.path.join(results_dir, "funds_clean.csv")
    policies_out_csv = os.path.join(results_dir, "policies_clean.csv")
    funds_out_parquet = os.path.join(results_dir, "funds_clean.parquet")
    policies_out_parquet = os.path.join(results_dir, "policies_clean.parquet")
    funds.to_csv(funds_out_csv, index=False, encoding="utf-8-sig")
    policies.to_csv(policies_out_csv, index=False, encoding="utf-8-sig")
    try:
        funds.to_parquet(funds_out_parquet, index=False)
        policies.to_parquet(policies_out_parquet, index=False)
    except Exception:
        pass

    # 2) 缺失值报告
    miss_funds = build_missingness(funds, "funds")
    miss_pols = build_missingness(policies, "policies")
    with pd.ExcelWriter(os.path.join(results_dir, "missingness_report.xlsx")) as writer:
        miss_funds.to_excel(writer, sheet_name="funds_missing", index=False)
        miss_pols.to_excel(writer, sheet_name="policies_missing", index=False)

    # 3) 分布统计（原始与去极值）
    dist_rows = []
    # funds: 规模与参与度
    for col in ["fund_size_standardized", "gov_participation"]:
        if col in funds.columns:
            dist_rows.append(numeric_percentiles(funds[col], f"funds_raw::{col}"))
            w = winsorize_series(funds[col])
            dist_rows.append(numeric_percentiles(w, f"funds_winsorized::{col}"))
    # policies: 强度
    if "policy_intensity" in policies.columns:
        dist_rows.append(numeric_percentiles(policies["policy_intensity"], "policies_raw::policy_intensity"))

    dist_df = pd.concat(dist_rows, axis=1).T
    dist_path = os.path.join(results_dir, "distributions.xlsx")
    with pd.ExcelWriter(dist_path) as writer:
        dist_df.to_excel(writer, sheet_name="percentiles", index=True)

    # 4) 地区映射（原始 region → 标准 province_clean）
    reg_map_funds = funds[["region", "province_clean"]].copy()
    reg_map_pols = policies[["region", "province_clean"]].copy()
    reg_map_funds["source"] = "funds"
    reg_map_pols["source"] = "policies"
    reg_map = pd.concat([reg_map_funds, reg_map_pols], axis=0, ignore_index=True)
    reg_map_counts = reg_map.groupby(["source", "region", "province_clean"], dropna=False).size().reset_index(name="count")
    reg_map_counts.to_csv(os.path.join(results_dir, "region_mapping.csv"), index=False, encoding="utf-8-sig")

    # 5) 省级政策强度：当年与滞后项，并合并到基金层
    pol_yearly = policies.groupby(["province_clean", "year"], dropna=False)["policy_intensity"].mean().reset_index(name="policy_intensity_year_mean")
    # 生成滞后 1、2 年
    pol_yearly = pol_yearly.sort_values(["province_clean", "year"])
    pol_yearly["policy_intensity_lag1"] = pol_yearly.groupby("province_clean")["policy_intensity_year_mean"].shift(1)
    pol_yearly["policy_intensity_lag2"] = pol_yearly.groupby("province_clean")["policy_intensity_year_mean"].shift(2)

    funds_with_lags = funds.merge(pol_yearly, on=["province_clean", "year"], how="left")
    lag_cols = [
        "fund_name", "province_clean", "year", "fund_size_standardized", "fund_size_category",
        "gov_participation", "gov_participation_type", "gov_participation_enhanced" if "gov_participation_enhanced" in funds.columns else None,
        "fund_type_category",
        "policy_intensity_year_mean", "policy_intensity_lag1", "policy_intensity_lag2"
    ]
    lag_cols = [c for c in lag_cols if c is not None and c in funds_with_lags.columns]
    funds_with_lags_out = funds_with_lags[lag_cols].copy()
    funds_with_lags_out.to_excel(os.path.join(results_dir, "funds_with_policy_lags.xlsx"), index=False)
    try:
        funds_with_lags_out.to_parquet(os.path.join(results_dir, "funds_with_policy_lags.parquet"), index=False)
    except Exception:
        pass

    # 6) 多维交叉表
    xlsx_path = os.path.join(results_dir, "crosstabs.xlsx")
    with pd.ExcelWriter(xlsx_path) as writer:
        # 基金类型 × 政府参与度类型（数量与行占比）
        if "fund_type_category" in funds.columns and "gov_participation_type" in funds.columns:
            ct = pd.crosstab(funds["fund_type_category"], funds["gov_participation_type"], dropna=False)
            ct.to_excel(writer, sheet_name="type_by_gov_count")
            ct_pct = ct.div(ct.sum(axis=1).replace(0, np.nan), axis=0).round(4)
            ct_pct.to_excel(writer, sheet_name="type_by_gov_rowpct")

        # 规模 × 政府参与度增强分类
        if "fund_size_category" in funds.columns and ("gov_participation_enhanced" in funds.columns):
            cs = pd.crosstab(funds["fund_size_category"], funds["gov_participation_enhanced"], dropna=False)
            cs.to_excel(writer, sheet_name="size_by_govE_count")
            cs_pct = cs.div(cs.sum(axis=1).replace(0, np.nan), axis=0).round(4)
            cs_pct.to_excel(writer, sheet_name="size_by_govE_rowpct")

        # 地区发展层级 × 基金类型
        if "regional_development_level" in funds.columns and "fund_type_category" in funds.columns:
            cr = pd.crosstab(funds["regional_development_level"], funds["fund_type_category"], dropna=False)
            cr.to_excel(writer, sheet_name="regionlvl_by_type_count")
            cr_pct = cr.div(cr.sum(axis=1).replace(0, np.nan), axis=0).round(4)
            cr_pct.to_excel(writer, sheet_name="regionlvl_by_type_rowpct")

    # 7) 变量字典（Markdown）
    dd_path = os.path.join(results_dir, "data_dictionary.md")
    md_parts = ["## 数据字典 (funds_clean)", build_data_dictionary(funds, "funds_clean"), "## 数据字典 (policies_clean)", build_data_dictionary(policies, "policies_clean")]
    with open(dd_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(md_parts))

    # 8) 说明文档（Markdown）
    guide_md = os.path.join(results_dir, "数据增强处理与研究就绪包说明.md")
    guide = []
    guide.append("## 研究就绪包说明")
    guide.append("")
    guide.append("本包在现有清洗基础上，补充缺失值、分布/去极值、地区映射、政策强度滞后项与多维交叉表，便于直接用于论文分析。")
    guide.append("")
    guide.append("### 文件清单")
    guide.append("- funds_clean.csv / .parquet：清洗后的基金数据")
    guide.append("- policies_clean.csv / .parquet：清洗后的政策数据")
    guide.append("- missingness_report.xlsx：缺失值数量与占比（funds / policies）")
    guide.append("- distributions.xlsx：关键数值变量的分位数（原始/去极值）")
    guide.append("- region_mapping.csv：原始地区到标准省份的映射频次")
    guide.append("- funds_with_policy_lags.(xlsx|parquet)：合并省级当年与滞后(1、2年)政策强度")
    guide.append("- crosstabs.xlsx：类型×参与度、规模×参与度增强、地区层级×类型等交叉表")
    guide.append("- data_dictionary.md：变量名、类型、非缺失数、唯一值与示例")
    guide.append("")
    guide.append("### 使用建议")
    guide.append("1. 描述性统计：优先参考 distributions.xlsx 与 crosstabs.xlsx 的行占比。")
    guide.append("2. 去极值口径：使用 funds_clean 中的规模变量先做 winsorize 后再作均值比较，以中位数作为稳健参照。")
    guide.append("3. 机制检验：利用 funds_with_policy_lags，比较 t、t-1、t-2 的政策强度与规模/参与度的关系（相关、分组均值、分位回归）。")
    guide.append("4. 地区口径：如做省级面板或地图，过滤 '国家级' 与 '未知'，保持省级一致口径。")
    guide.append("5. 复现实验：以 funds_clean/policies_clean 为基准样本，附加你自定义的口径（如更严的去极值、样本期等），并记录在方法部分。")
    with open(guide_md, "w", encoding="utf-8") as f:
        f.write("\n".join(guide))


if __name__ == "__main__":
    main()


