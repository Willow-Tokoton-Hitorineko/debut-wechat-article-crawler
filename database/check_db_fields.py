# -*- coding: utf-8 -*-
"""
检查数据库字段结构
"""

import pandas as pd
import pymysql
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

DB_CONFIG = get_db_config()

def check_db_structure():
    conn = pymysql.connect(**DB_CONFIG)
    
    # 检查政策表结构
    print("=== 政策表字段结构 ===")
    df_policy = pd.read_sql("SELECT * FROM fund_policies LIMIT 1", conn)
    print("字段名:", list(df_policy.columns))
    print("字段类型:")
    for col in df_policy.columns:
        print(f"  {col}: {df_policy[col].dtype}")
    
    print("\n=== 基金表字段结构 ===")
    df_fund = pd.read_sql("SELECT * FROM fund_information LIMIT 1", conn)
    print("字段名:", list(df_fund.columns))
    print("字段类型:")
    for col in df_fund.columns:
        print(f"  {col}: {df_fund[col].dtype}")
    
    # 检查数据样本
    print("\n=== 政策表数据样本 ===")
    sample_policy = pd.read_sql("SELECT * FROM fund_policies LIMIT 3", conn)
    print(sample_policy)
    
    print("\n=== 基金表数据样本 ===")
    sample_fund = pd.read_sql("SELECT * FROM fund_information LIMIT 3", conn)
    print(sample_fund)
    
    conn.close()

if __name__ == "__main__":
    check_db_structure() 