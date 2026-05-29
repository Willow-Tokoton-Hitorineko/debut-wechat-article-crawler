#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全面数据验证脚本
检查所有分类和输出结果的准确性
"""

import pandas as pd
import pymysql
from region_standardization import RegionStandardizer
import numpy as np
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

def comprehensive_data_validation():
    """全面数据验证"""
    
    print("🔍 开始全面数据验证...")
    print("="*80)
    
    db_config = get_db_config()
    
    try:
        conn = pymysql.connect(**db_config)
        standardizer = RegionStandardizer()
        
        # 1. 检查省份标准化
        print("1️⃣ 省份标准化验证")
        print("-" * 40)
        
        # 检查基金数据中的地区分类
        funds_query = """
        SELECT region, COUNT(*) as count 
        FROM fund_information 
        WHERE region IS NOT NULL AND region != ''
        GROUP BY region 
        ORDER BY count DESC
        """
        
        funds_df = pd.read_sql(funds_query, conn)
        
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
        
        print(f"✅ 基金数据省份分类结果:")
        for province, regions in classification_results.items():
            total_count = sum(r['count'] for r in regions)
            print(f"   {province}: {total_count}个基金")
        
        print(f"❌ 未知地区数量: {len(unknown_regions)}")
        if len(unknown_regions) > 0:
            print("   未知地区列表:")
            for r in unknown_regions:
                print(f"     - {r['region']}: {r['count']}个")
        
        # 检查政策数据中的地区分类
        policies_query = """
        SELECT region, COUNT(*) as count 
        FROM fund_policies 
        WHERE region IS NOT NULL AND region != ''
        GROUP BY region 
        ORDER BY count DESC
        """
        
        policies_df = pd.read_sql(policies_query, conn)
        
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
        
        print(f"\n✅ 政策数据省份分类结果:")
        for province, regions in policy_classification_results.items():
            total_count = sum(r['count'] for r in regions)
            print(f"   {province}: {total_count}个政策")
        
        print(f"❌ 政策数据未知地区数量: {len(policy_unknown_regions)}")
        if len(policy_unknown_regions) > 0:
            print("   未知地区列表:")
            for r in policy_unknown_regions:
                print(f"     - {r['region']}: {r['count']}个")
        
        # 2. 检查基金类型分类
        print("\n2️⃣ 基金类型分类验证")
        print("-" * 40)
        
        # 加载完整的基金数据
        full_funds_query = """
        SELECT fund_name, fund_type, content, fund_size, region
        FROM fund_information 
        WHERE fund_name IS NOT NULL AND fund_name != ''
        """
        
        full_funds_df = pd.read_sql(full_funds_query, conn)
        
        # 重新应用基金类型分类逻辑
        def classify_fund_type_enhanced(fund_name, fund_type, content=None):
            """基金类型分类逻辑"""
            if pd.isna(fund_name):
                return '其他基金'
            
            fund_name_str = str(fund_name).lower()
            fund_type_str = str(fund_type).lower() if pd.notna(fund_type) else ''
            content_str = str(content).lower() if pd.notna(content) else ''
            
            all_text = f"{fund_name_str} {fund_type_str} {content_str}"
            
            # 创业投资基金关键词
            venture_keywords = [
                '创业', 'vc', '风险投资', '天使投资', '种子投资', '早期投资', '创新', '科技', 
                'startup', '初创', '孵化', '加速器', '创新投资', '科技投资', '高新技术'
            ]
            
            # 产业投资基金关键词
            industry_keywords = [
                '产业', '行业', '制造业', '工业', '产业升级', '产业投资', '产业基金', 
                '制造业基金', '工业基金', '产业引导', '产业扶持', '产业振兴'
            ]
            
            # 基础设施基金关键词
            infrastructure_keywords = [
                '基础设施', '基建', '公共设施', '市政', '交通', '能源', '水利', '环保',
                '城市建设', '城市发展', '基础设施投资', '基建投资', '公共投资'
            ]
            
            # 战略新兴产业基金关键词
            strategic_keywords = [
                '战略', '新兴', '高科技', '人工智能', '大数据', '芯片', '新材料', '新能源',
                '生物医药', '信息技术', '数字经济', '智能制造', '绿色低碳', '战略新兴产业'
            ]
            
            # 政府引导基金关键词
            gov_guide_keywords = [
                '引导基金', '政府引导', '政策引导', '政府投资基金', '政府投资', '引导投资'
            ]
            
            # 计算各类型匹配度
            venture_score = sum(3 for keyword in venture_keywords if keyword in all_text)
            industry_score = sum(3 for keyword in industry_keywords if keyword in all_text)
            infrastructure_score = sum(3 for keyword in infrastructure_keywords if keyword in all_text)
            strategic_score = sum(3 for keyword in strategic_keywords if keyword in all_text)
            gov_guide_score = sum(2 for keyword in gov_guide_keywords if keyword in all_text)
            
            # 特殊规则：如果包含引导基金关键词，优先考虑政府引导基金
            if gov_guide_score > 0:
                if venture_score > industry_score and venture_score > infrastructure_score and venture_score > strategic_score:
                    return '创业投资基金'
                elif industry_score > venture_score and industry_score > infrastructure_score and industry_score > strategic_score:
                    return '产业投资基金'
                elif infrastructure_score > venture_score and infrastructure_score > industry_score and infrastructure_score > strategic_score:
                    return '基础设施基金'
                elif strategic_score > venture_score and strategic_score > industry_score and strategic_score > infrastructure_score:
                    return '战略新兴产业基金'
                else:
                    return '政府引导基金'
            
            # 如果没有引导基金特征，按最高分分类
            scores = {
                '创业投资基金': venture_score,
                '产业投资基金': industry_score,
                '基础设施基金': infrastructure_score,
                '战略新兴产业基金': strategic_score
            }
            
            max_score = max(scores.values())
            if max_score > 0:
                return max(scores, key=scores.get)
            
            # 如果都没有匹配，尝试基于基金名称的模糊匹配
            if any(word in fund_name_str for word in ['基金', '投资', '资本']):
                return '综合投资基金'
            
            return '其他基金'
        
        # 应用分类
        full_funds_df['fund_type_category'] = full_funds_df.apply(
            lambda x: classify_fund_type_enhanced(x['fund_name'], x['fund_type'], x.get('content', '')), axis=1
        )
        
        # 检查基金类型分布
        fund_type_distribution = full_funds_df['fund_type_category'].value_counts()
        print("✅ 基金类型分布:")
        for fund_type, count in fund_type_distribution.items():
            percentage = count / len(full_funds_df) * 100
            print(f"   {fund_type}: {count}个 ({percentage:.1f}%)")
        
        # 检查是否有"其他基金"类别
        if '其他基金' in fund_type_distribution:
            other_count = fund_type_distribution['其他基金']
            other_percentage = other_count / len(full_funds_df) * 100
            print(f"⚠️  其他基金类别: {other_count}个 ({other_percentage:.1f}%)")
            if other_percentage > 10:
                print("   ❌ 其他基金比例过高，需要优化分类逻辑")
            else:
                print("   ✅ 其他基金比例合理")
        
        # 3. 检查政府参与度分类
        print("\n3️⃣ 政府参与度分类验证")
        print("-" * 40)
        
        def calculate_gov_participation_corrected(fund_name, fund_type, content=None):
            """政府参与度计算逻辑"""
            if pd.isna(fund_name):
                return 0
            
            fund_name_str = str(fund_name).lower()
            fund_type_str = str(fund_type).lower() if pd.notna(fund_type) else ''
            content_str = str(content).lower() if pd.notna(content) else ''
            
            gov_score = 0
            
            # 1. 基金名称中的政府关键词
            gov_keywords = ['政府', '国资', '国有', '财政', '发改委', '国资委', '政府引导', '政府出资', '政府投资']
            gov_score += sum(2 for keyword in gov_keywords if keyword in fund_name_str)
            
            # 2. 基金类型中的政府特征
            if '政府' in fund_type_str or '引导' in fund_type_str:
                gov_score += 3
            
            # 3. 内容描述中的政府特征
            if content_str:
                gov_score += sum(1 for keyword in gov_keywords if keyword in content_str)
            
            # 4. 引导基金特征
            if '引导' in fund_name_str or '引导' in fund_type_str:
                gov_score += 5
            
            # 5. 政府背景管理公司
            if '国资' in fund_name_str or '国有' in fund_name_str:
                gov_score += 2
            
            return min(gov_score, 10)
        
        def classify_gov_participation_type_corrected(gov_score):
            """政府参与度分类逻辑"""
            if gov_score >= 8:
                return '政府主导型'
            elif gov_score >= 5:
                return '政府参与型'
            elif gov_score >= 3:
                return '政府引导型'
            else:
                return '纯市场化型'
        
        # 应用政府参与度分类
        full_funds_df['gov_participation'] = full_funds_df.apply(
            lambda x: calculate_gov_participation_corrected(x['fund_name'], x['fund_type'], x.get('content', '')), axis=1
        )
        
        full_funds_df['gov_participation_type'] = full_funds_df['gov_participation'].apply(classify_gov_participation_type_corrected)
        
        # 检查政府参与度分布
        gov_participation_distribution = full_funds_df['gov_participation_type'].value_counts()
        print("✅ 政府参与度分布:")
        for gov_type, count in gov_participation_distribution.items():
            percentage = count / len(full_funds_df) * 100
            print(f"   {gov_type}: {count}个 ({percentage:.1f}%)")
        
        # 4. 检查基金规模分类
        print("\n4️⃣ 基金规模分类验证")
        print("-" * 40)
        
        def standardize_fund_size(size_str):
            """标准化基金规模"""
            if pd.isna(size_str) or size_str == '':
                return np.nan
            size_str = str(size_str).strip()
            if '万元' in size_str:
                return float(re.findall(r'[\d.]+', size_str)[0])
            elif '亿元' in size_str:
                return float(re.findall(r'[\d.]+', size_str)[0]) * 10000
            elif '万' in size_str:
                return float(re.findall(r'[\d.]+', size_str)[0])
            elif '亿' in size_str:
                return float(re.findall(r'[\d.]+', size_str)[0]) * 10000
            else:
                try:
                    return float(size_str)
                except:
                    return np.nan
        
        import re
        full_funds_df['fund_size_standardized'] = full_funds_df['fund_size'].apply(standardize_fund_size)
        
        # 基金规模分类标准
        fund_size_standards = {
            '大型基金': {'range': [50000, float('inf')], 'label': '≥5亿元'},
            '中型基金': {'range': [10000, 50000], 'label': '1-5亿元'},
            '中小型基金': {'range': [5000, 10000], 'label': '5000万-1亿元'},
            '小型基金': {'range': [1000, 5000], 'label': '1000万-5000万'},
            '微型基金': {'range': [0, 1000], 'label': '<1000万'}
        }
        
        def classify_fund_size(size):
            if pd.isna(size):
                return '未知'
            for size_category, standards in fund_size_standards.items():
                if standards['range'][0] <= size < standards['range'][1]:
                    return size_category
            return '未知'
        
        full_funds_df['fund_size_category'] = full_funds_df['fund_size_standardized'].apply(classify_fund_size)
        
        # 检查基金规模分布
        fund_size_distribution = full_funds_df['fund_size_category'].value_counts()
        print("✅ 基金规模分布:")
        for size_category, count in fund_size_distribution.items():
            percentage = count / len(full_funds_df) * 100
            print(f"   {size_category}: {count}个 ({percentage:.1f}%)")
        
        # 5. 数据质量检查
        print("\n5️⃣ 数据质量检查")
        print("-" * 40)
        
        # 检查缺失值
        missing_data = full_funds_df.isnull().sum()
        print("✅ 缺失值统计:")
        for column, missing_count in missing_data.items():
            if missing_count > 0:
                percentage = missing_count / len(full_funds_df) * 100
                print(f"   {column}: {missing_count}个 ({percentage:.1f}%)")
        
        # 检查数据一致性
        print("\n✅ 数据一致性检查:")
        
        # 检查省份标准化一致性
        def standardize_region_with_national(fund_name, region):
            """处理地区数据，国家级基金归类为全国"""
            if pd.isna(region) or region == '' or region == 'null':
                # 检查基金名称是否包含国家级关键词
                if pd.notna(fund_name):
                    fund_name_str = str(fund_name).lower()
                    national_keywords = [
                        '国家', 'national', '中央', '国务院', '发改委', '财政部', 
                        '全国', '中国', '中银', '国开', '农发', '政企合作', '成渝',
                        '保险保障', '金融稳定', '社会保障', '服务贸易', '交通强国',
                        '基础设施', '母基金', '保障基金'
                    ]
                    if any(keyword in fund_name_str for keyword in national_keywords):
                        return '全国'
            # 如果仍然无法识别，且原始地区为空，则归类为全国
            if pd.isna(region) or region == '' or region == 'null':
                return '全国'
            return standardizer.standardize_region(region)
        
        full_funds_df['province_clean'] = full_funds_df.apply(
            lambda x: standardize_region_with_national(x['fund_name'], x['region']), axis=1
        )
        
        unknown_provinces = full_funds_df[full_funds_df['province_clean'] == '未知']
        if len(unknown_provinces) > 0:
            print(f"   ❌ 仍有{len(unknown_provinces)}个基金省份未标准化")
        else:
            print("   ✅ 所有基金省份都已正确标准化")
        
        # 检查基金类型分类合理性
        other_funds = full_funds_df[full_funds_df['fund_type_category'] == '其他基金']
        if len(other_funds) > 0:
            print(f"   ⚠️  仍有{len(other_funds)}个基金归类为'其他基金'")
        else:
            print("   ✅ 所有基金都已正确分类")
        
        # 6. 输出结果验证
        print("\n6️⃣ 输出结果验证")
        print("-" * 40)
        
        # 验证关键统计指标
        total_funds = len(full_funds_df)
        gov_dominant_funds = len(full_funds_df[full_funds_df['gov_participation_type'] == '政府主导型'])
        gov_participate_funds = len(full_funds_df[full_funds_df['gov_participation_type'] == '政府参与型'])
        market_funds = len(full_funds_df[full_funds_df['gov_participation_type'] == '纯市场化型'])
        
        gov_participation_rate = (gov_dominant_funds + gov_participate_funds) / total_funds * 100
        gov_dominant_rate = gov_dominant_funds / total_funds * 100
        
        print("✅ 关键统计指标:")
        print(f"   总基金数: {total_funds}")
        print(f"   政府主导型: {gov_dominant_funds}个 ({gov_dominant_rate:.1f}%)")
        print(f"   政府参与型: {gov_participate_funds}个")
        print(f"   纯市场化型: {market_funds}个")
        print(f"   政府参与度比例: {gov_participation_rate:.1f}%")
        
        # 验证基金类型分布
        venture_funds = len(full_funds_df[full_funds_df['fund_type_category'] == '创业投资基金'])
        venture_ratio = venture_funds / total_funds * 100
        
        print(f"   创业投资基金: {venture_funds}个 ({venture_ratio:.1f}%)")
        
        # 验证省份分布
        valid_provinces = full_funds_df[full_funds_df['province_clean'] != '未知']['province_clean'].nunique()
        print(f"   有效省份数: {valid_provinces}")
        
        # 7. 最终验证结果
        print("\n7️⃣ 最终验证结果")
        print("-" * 40)
        
        issues_found = []
        
        if len(unknown_regions) > 0:
            issues_found.append(f"基金数据中有{len(unknown_regions)}个未知地区")
        
        if len(policy_unknown_regions) > 0:
            issues_found.append(f"政策数据中有{len(policy_unknown_regions)}个未知地区")
        
        if '其他基金' in fund_type_distribution and fund_type_distribution['其他基金'] / len(full_funds_df) > 0.1:
            issues_found.append("其他基金比例过高")
        
        if len(unknown_provinces) > 0:
            issues_found.append(f"仍有{len(unknown_provinces)}个基金省份未标准化")
        
        if len(issues_found) == 0:
            print("🎉 所有数据验证通过！没有发现问题。")
            print("✅ 数据质量优秀，可以用于学术研究。")
        else:
            print("⚠️  发现以下问题需要解决:")
            for issue in issues_found:
                print(f"   - {issue}")
        
        conn.close()
        
        return {
            'unknown_regions': unknown_regions,
            'policy_unknown_regions': policy_unknown_regions,
            'fund_type_distribution': fund_type_distribution,
            'gov_participation_distribution': gov_participation_distribution,
            'fund_size_distribution': fund_size_distribution,
            'issues_found': issues_found
        }
        
    except Exception as e:
        print(f"❌ 验证过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    comprehensive_data_validation() 