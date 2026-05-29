#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查地区数据分布
"""

import pandas as pd
import pymysql
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

def check_region_data():
    """检查地区数据分布"""
    
    db_config = get_db_config()
    
    try:
        conn = pymysql.connect(**db_config)
        
        # 检查基金数据中的地区分布
        funds_query = """
        SELECT region, COUNT(*) as count 
        FROM fund_information 
        WHERE region IS NOT NULL AND region != ''
        GROUP BY region 
        ORDER BY count DESC 
        LIMIT 30
        """
        
        funds_df = pd.read_sql(funds_query, conn)
        print("基金数据中的地区分布（前30名）:")
        print(funds_df)
        print(f"\n总共有 {len(funds_df)} 个不同的地区")
        
        # 检查政策数据中的地区分布
        policies_query = """
        SELECT region, COUNT(*) as count 
        FROM fund_policies 
        WHERE region IS NOT NULL AND region != ''
        GROUP BY region 
        ORDER BY count DESC 
        LIMIT 30
        """
        
        policies_df = pd.read_sql(policies_query, conn)
        print("\n政策数据中的地区分布（前30名）:")
        print(policies_df)
        print(f"\n总共有 {len(policies_df)} 个不同的地区")
        
        # 检查所有地区数据
        all_regions_query = """
        SELECT DISTINCT region 
        FROM (
            SELECT region FROM fund_information WHERE region IS NOT NULL AND region != ''
            UNION
            SELECT region FROM fund_policies WHERE region IS NOT NULL AND region != ''
        ) as all_regions
        ORDER BY region
        """
        
        all_regions_df = pd.read_sql(all_regions_query, conn)
        print(f"\n所有地区列表（共{len(all_regions_df)}个）:")
        for i, region in enumerate(all_regions_df['region']):
            print(f"{i+1:3d}. {region}")
        
        conn.close()
        
    except Exception as e:
        print(f"错误: {e}")

if __name__ == "__main__":
    check_region_data() 