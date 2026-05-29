# -*- coding: utf-8 -*-
"""
改进版可视化脚本 - 解决图片质量问题
"""

import pandas as pd
import pymysql
import os
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from datetime import datetime
import warnings
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()
warnings.filterwarnings('ignore')

# 改进的中文字体设置
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.size'] = 12  # 基础字体大小
plt.rcParams['figure.dpi'] = 300  # 提高分辨率

# 数据库配置
DB_CONFIG = get_db_config()

# 输出目录
OUTPUT_DIR = "improved_visualization_results"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(os.path.join(OUTPUT_DIR, 'visuals'), exist_ok=True)

def load_data():
    """加载数据"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        df_policy = pd.read_sql("SELECT * FROM fund_policies", conn)
        df_fund = pd.read_sql("SELECT * FROM fund_information", conn)
        conn.close()
        print(f"✅ 数据加载完成 - 政策表: {len(df_policy)}条, 基金表: {len(df_fund)}条")
        return df_policy, df_fund
    except Exception as e:
        print(f"❌ 数据加载失败: {e}")
        return None, None

def clean_data(df_policy, df_fund):
    """数据清洗和预处理"""
    # 时间字段标准化
    df_policy['publish_time'] = pd.to_datetime(df_policy['publish_time'], errors='coerce')
    df_fund['publish_time'] = pd.to_datetime(df_fund['publish_time'], errors='coerce')
    
    # 地区标准化
    df_policy['province'] = df_policy['region'].fillna('未知')
    df_fund['province'] = df_fund['region'].fillna('未知')
    
    # 基金规模标准化（万元）
    def standardize_size(size_str):
        if pd.isnull(size_str):
            return None
        import re
        match = re.search(r'([\d\.]+)\s*(亿元|万|元)?', str(size_str))
        if not match:
            return None
        num, unit = match.groups()
        num = float(num)
        if unit == '亿元':
            return num * 10000
        elif unit == '万' or unit is None:
            return num
        elif unit == '元':
            return num / 10000
        return num
    
    df_fund['fund_size_std'] = df_fund['fund_size'].apply(standardize_size)
    
    # 政策强度指标
    df_policy['policy_intensity'] = df_policy['policy_type'].apply(
        lambda x: '高强度' if '基金' in str(x) or '资金' in str(x) else 
                 ('中强度' if '优惠' in str(x) or '支持' in str(x) else '低强度'))
    
    # 政府参与度指标
    df_fund['gov_participation'] = df_fund['management_company'].apply(
        lambda x: '政府主导' if '政府' in str(x) or '国资' in str(x) else 
                 ('政府参与' if '国有' in str(x) else '纯市场化'))
    
    return df_policy, df_fund

def improved_pie_chart(data, title, filename, figsize=(12, 8)):
    """改进的饼图绘制函数"""
    plt.figure(figsize=figsize)
    
    # 只显示前8个类别，其余合并为"其他"
    if len(data) > 8:
        top_data = data.head(7)
        other_sum = data.iloc[7:].sum()
        plot_data = pd.concat([top_data, pd.Series({'其他': other_sum})])
    else:
        plot_data = data
    
    # 设置颜色
    colors = plt.cm.Set3(np.linspace(0, 1, len(plot_data)))
    
    # 绘制饼图
    wedges, texts, autotexts = plt.pie(
        plot_data.values, 
        labels=plot_data.index,
        autopct='%1.1f%%',
        startangle=90,
        colors=colors,
        textprops={'fontsize': 11, 'fontweight': 'bold'}
    )
    
    # 优化标签显示
    for text in texts:
        text.set_fontsize(11)
        text.set_fontweight('bold')
    
    for autotext in autotexts:
        autotext.set_fontsize(10)
        autotext.set_fontweight('bold')
        autotext.set_color('white')
    
    plt.title(title, fontsize=16, fontweight='bold', pad=20)
    
    # 添加图例，避免与标签重叠
    plt.legend(
        wedges, 
        plot_data.index,
        title="类别",
        loc="center left",
        bbox_to_anchor=(1, 0, 0.5, 1),
        fontsize=10
    )
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', filename), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

def improved_bar_chart(data, title, filename, figsize=(12, 8), rotation=45):
    """改进的柱状图绘制函数"""
    plt.figure(figsize=figsize)
    
    # 限制显示数量
    if len(data) > 15:
        plot_data = data.head(14)
        plot_data['其他'] = data.iloc[14:].sum()
    else:
        plot_data = data
    
    # 绘制柱状图
    bars = plt.bar(range(len(plot_data)), plot_data.values, 
                   color=plt.cm.Set3(np.linspace(0, 1, len(plot_data))))
    
    # 添加数值标签
    for i, (bar, value) in enumerate(zip(bars, plot_data.values)):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(plot_data.values)*0.01,
                f'{int(value)}', ha='center', va='bottom', fontsize=10, fontweight='bold')
    
    plt.title(title, fontsize=16, fontweight='bold', pad=20)
    plt.xlabel('类别', fontsize=12, fontweight='bold')
    plt.ylabel('数量', fontsize=12, fontweight='bold')
    
    # 设置x轴标签
    plt.xticks(range(len(plot_data)), plot_data.index, rotation=rotation, ha='right')
    
    # 添加网格
    plt.grid(True, alpha=0.3, axis='y')
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', filename), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

def improved_line_chart(data, title, filename, figsize=(12, 8)):
    """改进的折线图绘制函数"""
    plt.figure(figsize=figsize)
    
    # 绘制折线图
    plt.plot(data.index, data.values, 'o-', linewidth=2, markersize=6, color='tab:blue')
    
    # 添加数值标签
    for i, (x, y) in enumerate(zip(data.index, data.values)):
        plt.text(x, y + max(data.values)*0.02, f'{int(y)}', 
                ha='center', va='bottom', fontsize=10, fontweight='bold')
    
    plt.title(title, fontsize=16, fontweight='bold', pad=20)
    plt.xlabel('年份', fontsize=12, fontweight='bold')
    plt.ylabel('数量', fontsize=12, fontweight='bold')
    
    # 添加网格
    plt.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', filename), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

def improved_heatmap(data, title, filename, figsize=(12, 8)):
    """改进的热力图绘制函数"""
    plt.figure(figsize=figsize)
    
    # 限制行列数量
    if data.shape[0] > 20:
        data = data.head(19)
    if data.shape[1] > 20:
        data = data.iloc[:, :19]
    
    # 绘制热力图
    sns.heatmap(data, annot=True, fmt='d', cmap='YlGnBu', 
                cbar=True, annot_kws={"size": 10, "fontweight": "bold"})
    
    plt.title(title, fontsize=16, fontweight='bold', pad=20)
    plt.xlabel('列', fontsize=12, fontweight='bold')
    plt.ylabel('行', fontsize=12, fontweight='bold')
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', filename), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

def create_improved_visualizations(df_policy, df_fund):
    """创建改进的可视化图表"""
    print("\n🎨 开始生成改进的可视化图表...")
    
    # 1. 政策类型分布（改进饼图）
    print("   📊 生成政策类型分布饼图...")
    policy_types = df_policy['policy_type'].value_counts()
    improved_pie_chart(policy_types, '政策类型分布', 'improved_policy_types.png')
    
    # 2. 政府参与度分布（改进饼图）
    print("   🏛️ 生成政府参与度分布饼图...")
    gov_participation = df_fund['gov_participation'].value_counts()
    improved_pie_chart(gov_participation, '政府参与度分布', 'improved_gov_participation.png')
    
    # 3. 地区分布（改进柱状图）
    print("   🌍 生成地区分布柱状图...")
    policy_regions = df_policy['province'].value_counts()
    improved_bar_chart(policy_regions, '政策发布地区分布', 'improved_policy_regions.png', 
                      figsize=(14, 8), rotation=45)
    
    fund_regions = df_fund['province'].value_counts()
    improved_bar_chart(fund_regions, '基金设立地区分布', 'improved_fund_regions.png', 
                      figsize=(14, 8), rotation=45)
    
    # 4. 年度趋势（改进折线图）
    print("   📈 生成年度趋势折线图...")
    df_policy['year'] = df_policy['publish_time'].dt.year
    df_fund['year'] = df_fund['publish_time'].dt.year
    
    policy_yearly = df_policy['year'].value_counts().sort_index()
    improved_line_chart(policy_yearly, '政策发布年度趋势', 'improved_policy_yearly.png')
    
    fund_yearly = df_fund['year'].value_counts().sort_index()
    improved_line_chart(fund_yearly, '基金设立年度趋势', 'improved_fund_yearly.png')
    
    # 5. 政策强度分布（改进柱状图）
    print("   ⚡ 生成政策强度分布柱状图...")
    policy_intensity = df_policy['policy_intensity'].value_counts()
    improved_bar_chart(policy_intensity, '政策强度分布', 'improved_policy_intensity.png')
    
    # 6. 基金规模分析（改进箱线图）
    print("   💰 生成基金规模分析图...")
    plt.figure(figsize=(12, 8))
    df_fund['fund_size_std'].dropna().plot(kind='box', figsize=(12, 8))
    plt.title('基金规模分布箱线图', fontsize=16, fontweight='bold', pad=20)
    plt.ylabel('基金规模（万元）', fontsize=12, fontweight='bold')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', 'improved_fund_size_boxplot.png'), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    # 7. 政策类型年度演化（改进堆叠面积图）
    print("   📊 生成政策类型年度演化图...")
    policy_type_year = pd.crosstab(df_policy['year'], df_policy['policy_type'])
    
    # 限制类型数量
    if len(policy_type_year.columns) > 8:
        top_types = policy_type_year.sum().sort_values(ascending=False).head(7).index
        policy_type_year = policy_type_year[top_types]
        policy_type_year['其他'] = policy_type_year.sum(axis=1) - policy_type_year.sum(axis=1)
    
    plt.figure(figsize=(14, 8))
    policy_type_year.plot(kind='area', stacked=True, alpha=0.8, colormap='tab20')
    plt.title('政策类型年度演化趋势', fontsize=16, fontweight='bold', pad=20)
    plt.xlabel('年份', fontsize=12, fontweight='bold')
    plt.ylabel('政策数量', fontsize=12, fontweight='bold')
    plt.legend(title='政策类型', bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=10)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', 'improved_policy_type_evolution.png'), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    # 8. 政策与基金对比（改进双折线图）
    print("   🔄 生成政策与基金对比图...")
    plt.figure(figsize=(14, 8))
    plt.plot(policy_yearly.index, policy_yearly.values, 'o-', label='政策发布', 
             linewidth=2, markersize=6, color='tab:blue')
    plt.plot(fund_yearly.index, fund_yearly.values, 's-', label='基金设立', 
             linewidth=2, markersize=6, color='tab:red')
    plt.title('政策发布与基金设立年度对比', fontsize=16, fontweight='bold', pad=20)
    plt.xlabel('年份', fontsize=12, fontweight='bold')
    plt.ylabel('数量', fontsize=12, fontweight='bold')
    plt.legend(fontsize=12)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'visuals', 'improved_policy_fund_comparison.png'), 
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"✅ 已生成 {len(os.listdir(os.path.join(OUTPUT_DIR, 'visuals')))} 个改进的可视化图表")

def main():
    """主函数"""
    print("🚀 开始改进版可视化分析...")
    print("="*60)
    
    # 1. 数据加载
    df_policy, df_fund = load_data()
    if df_policy is None or df_fund is None:
        return
    
    # 2. 数据清洗
    df_policy, df_fund = clean_data(df_policy, df_fund)
    
    # 3. 创建改进的可视化图表
    create_improved_visualizations(df_policy, df_fund)
    
    print("\n" + "="*60)
    print("🎉 改进版可视化分析完成！")
    print("="*60)
    
    print("\n📊 改进内容:")
    print("   1. 优化字体大小和权重，提高可读性")
    print("   2. 改进图例位置，避免与标签重叠")
    print("   3. 增加图片尺寸，提供更好的显示效果")
    print("   4. 优化颜色搭配，提高视觉美感")
    print("   5. 添加数值标签，增强信息传达")
    print("   6. 限制显示类别数量，避免图表过于复杂")
    print("   7. 提高图片分辨率，确保清晰度")

if __name__ == "__main__":
    main() 