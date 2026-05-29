# -*- coding: utf-8 -*-
"""
检查数据库表结构
"""

import pymysql
import pandas as pd
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

DB_CONFIG = get_db_config()

def check_table_structure():
    """检查表结构"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        
        # 检查政策表结构
        print("=== 政策表结构 ===")
        df_policy = pd.read_sql("SELECT * FROM fund_policies LIMIT 1", conn)
        print("政策表字段:")
        for col in df_policy.columns:
            print(f"  - {col}")
        
        print("\n=== 基金表结构 ===")
        df_fund = pd.read_sql("SELECT * FROM fund_information LIMIT 1", conn)
        print("基金表字段:")
        for col in df_fund.columns:
            print(f"  - {col}")
        
        # 显示一些样本数据
        print("\n=== 政策表样本数据 ===")
        sample_policy = pd.read_sql("SELECT * FROM fund_policies LIMIT 3", conn)
        print(sample_policy.to_string())
        
        print("\n=== 基金表样本数据 ===")
        sample_fund = pd.read_sql("SELECT * FROM fund_information LIMIT 3", conn)
        print(sample_fund.to_string())
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")

if __name__ == "__main__":
    check_table_structure() 