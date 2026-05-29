#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查缺失地区数据的基金
"""

import pandas as pd
import pymysql
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

def check_missing_regions():
    """检查缺失地区数据的基金"""
    
    db_config = get_db_config()
    
    try:
        conn = pymysql.connect(**db_config)
        
        # 检查region字段为空的基金
        missing_region_query = """
        SELECT fund_name, fund_type, content, region, publish_time
        FROM fund_information 
        WHERE region IS NULL OR region = '' OR region = 'null'
        LIMIT 20
        """
        
        missing_df = pd.read_sql(missing_region_query, conn)
        
        print("检查缺失地区数据的基金:")
        print("="*60)
        print(f"缺失地区数据的基金总数: {len(missing_df)}")
        
        if len(missing_df) > 0:
            print("\n前20个缺失地区数据的基金:")
            for i, row in missing_df.iterrows():
                print(f"{i+1:2d}. {row['fund_name']}")
                print(f"    类型: {row['fund_type']}")
                print(f"    地区: {row['region']}")
                print(f"    时间: {row['publish_time']}")
                print()
        
        # 检查是否有其他字段包含地区信息
        print("检查其他字段是否包含地区信息:")
        print("-"*40)
        
        # 检查content字段中是否包含地区信息
        content_region_query = """
        SELECT fund_name, content, region
        FROM fund_information 
        WHERE (region IS NULL OR region = '' OR region = 'null')
        AND content IS NOT NULL AND content != ''
        LIMIT 10
        """
        
        content_df = pd.read_sql(content_region_query, conn)
        
        print("检查content字段中的地区信息:")
        for i, row in content_df.iterrows():
            content = str(row['content'])
            # 查找常见的地区关键词
            region_keywords = ['省', '市', '区', '县', '北京', '上海', '广东', '江苏', '浙江', '山东']
            found_regions = []
            for keyword in region_keywords:
                if keyword in content:
                    found_regions.append(keyword)
            
            if found_regions:
                print(f"{i+1}. {row['fund_name']}")
                print(f"   原始地区: {row['region']}")
                print(f"   内容中的地区信息: {', '.join(found_regions)}")
                print()
        
        # 检查title字段中是否包含地区信息
        title_region_query = """
        SELECT fund_name, title, region
        FROM fund_information 
        WHERE (region IS NULL OR region = '' OR region = 'null')
        AND title IS NOT NULL AND title != ''
        LIMIT 10
        """
        
        title_df = pd.read_sql(title_region_query, conn)
        
        print("检查title字段中的地区信息:")
        for i, row in title_df.iterrows():
            title = str(row['title'])
            # 查找常见的地区关键词
            region_keywords = ['省', '市', '区', '县', '北京', '上海', '广东', '江苏', '浙江', '山东']
            found_regions = []
            for keyword in region_keywords:
                if keyword in title:
                    found_regions.append(keyword)
            
            if found_regions:
                print(f"{i+1}. {row['fund_name']}")
                print(f"   原始地区: {row['region']}")
                print(f"   标题中的地区信息: {', '.join(found_regions)}")
                print()
        
        conn.close()
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_missing_regions() 