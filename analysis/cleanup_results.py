#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import shutil
from datetime import datetime


def main():
    results_dir = os.path.join(os.getcwd(), "academic_analysis_results")
    if not os.path.isdir(results_dir):
        return

    # 允许保留的文件（仅正常数据处理产物）
    allowed_basenames = set([
        "funds_clean.csv",
        "policies_clean.csv",
        "missingness_report.xlsx",
        "distributions.xlsx",
        "crosstabs.xlsx",
        "region_mapping.csv",
        "funds_with_policy_lags.xlsx",
        "data_dictionary.md",
        "数据增强处理与研究就绪包说明.md",
        "数据处理与描述性统计摘要.md",
        "Descriptive_Statistics.md",
        "descriptive_statistics.xlsx",
        "综合实证分析表格.md",
    ])

    # 允许保留的目录前缀（研究就绪子目录）
    allowed_dir_prefixes = [
        "research_ready_",
    ]

    # 创建归档目录
    archive_dir = os.path.join(results_dir, f"archive_nondata_{datetime.now().strftime('%Y-%m-%d')}")
    os.makedirs(archive_dir, exist_ok=True)

    for name in os.listdir(results_dir):
        path = os.path.join(results_dir, name)

        # 跳过归档目录自身
        if os.path.abspath(path) == os.path.abspath(archive_dir):
            continue

        # 研究就绪子目录保留
        if os.path.isdir(path) and any(name.startswith(p) for p in allowed_dir_prefixes):
            continue

        # 仅保留白名单文件
        if os.path.isfile(path):
            if name in allowed_basenames:
                continue
            # 其余文件移动到归档
            shutil.move(path, os.path.join(archive_dir, name))
        else:
            # 其他目录一并归档
            shutil.move(path, os.path.join(archive_dir, name))

    # 写一个说明
    readme_path = os.path.join(archive_dir, "README.txt")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("本目录为非数据处理产物（报告/图表/模型输出等）的归档，避免干扰后续分析。\n")


if __name__ == "__main__":
    main()


