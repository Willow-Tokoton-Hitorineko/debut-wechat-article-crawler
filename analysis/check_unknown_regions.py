#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查未知地区数据
"""

import pandas as pd
import pymysql
from region_standardization import RegionStandardizer
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

def check_unknown_regions():
    """检查未知地区数据"""
    
    db_config = get_db_config()
    
    try:
        conn = pymysql.connect(**db_config)
        standardizer = RegionStandardizer()
        
        # 检查基金数据中的未知地区
        funds_query = """
        SELECT region, COUNT(*) as count 
        FROM fund_information 
        WHERE region IS NOT NULL AND region != ''
        GROUP BY region 
        ORDER BY count DESC
        """
        
        funds_df = pd.read_sql(funds_query, conn)
        
        print("检查基金数据中的地区分类情况:")
        print("="*60)
        
        # 统计分类结果
        classification_results = {}
        unknown_regions = []
        
        for _, row in funds_df.iterrows():
            region = row['region']
            count = row['count']
            standardized = standardizer.standardize_region(region)
            
            if standardized not in classification_results:
                classification_results[standardized] = []
            
            classification_results[standardized].append({
                'original': region,
                'count': count
            })
            
            if standardized == '未知':
                unknown_regions.append({
                    'region': region,
                    'count': count
                })
        
        # 显示分类结果
        print("地区分类结果:")
        for province, regions in classification_results.items():
            total_count = sum(r['count'] for r in regions)
            print(f"  {province}: {total_count}个基金")
            if province == '未知':
                print("    未知地区详情:")
                for r in regions[:10]:  # 只显示前10个
                    print(f"      - {r['original']}: {r['count']}个")
                if len(regions) > 10:
                    print(f"      ... 还有{len(regions)-10}个未知地区")
        
        print(f"\n未知地区总数: {len(unknown_regions)}个")
        print(f"未知地区基金总数: {sum(r['count'] for r in unknown_regions)}个")
        
        # 显示所有未知地区
        print("\n所有未知地区列表:")
        for i, r in enumerate(unknown_regions):
            print(f"{i+1:3d}. {r['region']} ({r['count']}个基金)")
        
        # 检查政策数据中的未知地区
        policies_query = """
        SELECT region, COUNT(*) as count 
        FROM fund_policies 
        WHERE region IS NOT NULL AND region != ''
        GROUP BY region 
        ORDER BY count DESC
        """
        
        policies_df = pd.read_sql(policies_query, conn)
        
        print("\n" + "="*60)
        print("检查政策数据中的地区分类情况:")
        
        policy_classification_results = {}
        policy_unknown_regions = []
        
        for _, row in policies_df.iterrows():
            region = row['region']
            count = row['count']
            standardized = standardizer.standardize_region(region)
            
            if standardized not in policy_classification_results:
                policy_classification_results[standardized] = []
            
            policy_classification_results[standardized].append({
                'original': region,
                'count': count
            })
            
            if standardized == '未知':
                policy_unknown_regions.append({
                    'region': region,
                    'count': count
                })
        
        print("政策地区分类结果:")
        for province, regions in policy_classification_results.items():
            total_count = sum(r['count'] for r in regions)
            print(f"  {province}: {total_count}个政策")
            if province == '未知':
                print("    未知地区详情:")
                for r in regions[:10]:  # 只显示前10个
                    print(f"      - {r['original']}: {r['count']}个")
                if len(regions) > 10:
                    print(f"      ... 还有{len(regions)-10}个未知地区")
        
        print(f"\n政策数据中未知地区总数: {len(policy_unknown_regions)}个")
        print(f"政策数据中未知地区政策总数: {sum(r['count'] for r in policy_unknown_regions)}个")
        
        conn.close()
        
        return unknown_regions, policy_unknown_regions
        
    except Exception as e:
        print(f"错误: {e}")
        return [], []

if __name__ == "__main__":
    check_unknown_regions() 