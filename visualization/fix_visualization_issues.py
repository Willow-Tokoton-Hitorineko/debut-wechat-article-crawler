# -*- coding: utf-8 -*-
"""
修复可视化图片质量问题
解决饼图字体重叠、图片不清晰等问题
"""

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# 改进的字体设置
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.size'] = 12
plt.rcParams['figure.dpi'] = 300

def fix_pie_chart_issues():
    """修复饼图问题"""
    # 示例数据
    data = pd.Series({
        '政府主导': 45,
        '政府参与': 30,
        '纯市场化': 25
    })
    
    # 改进的饼图
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # 设置颜色
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1']
    
    # 绘制饼图
    wedges, texts, autotexts = plt.pie(
        data.values,
        labels=data.index,
        autopct='%1.1f%%',
        startangle=90,
        colors=colors,
        textprops={'fontsize': 14, 'fontweight': 'bold'}
    )
    
    # 优化标签
    for text in texts:
        text.set_fontsize(14)
        text.set_fontweight('bold')
    
    for autotext in autotexts:
        autotext.set_fontsize(12)
        autotext.set_fontweight('bold')
        autotext.set_color('white')
    
    plt.title('政府参与度分布（改进版）', fontsize=18, fontweight='bold', pad=30)
    
    # 将图例放在右侧，避免重叠
    plt.legend(
        wedges, 
        data.index,
        title="参与度类型",
        loc="center left",
        bbox_to_anchor=(1, 0, 0.5, 1),
        fontsize=12
    )
    
    plt.tight_layout()
    plt.savefig('improved_pie_chart.png', dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

def fix_bar_chart_issues():
    """修复柱状图问题"""
    # 示例数据
    data = pd.Series({
        '北京市': 120,
        '上海市': 95,
        '广东省': 88,
        '江苏省': 76,
        '浙江省': 65,
        '山东省': 58,
        '四川省': 45,
        '湖北省': 42,
        '河南省': 38,
        '湖南省': 35
    })
    
    # 改进的柱状图
    fig, ax = plt.subplots(figsize=(14, 8))
    
    bars = plt.bar(range(len(data)), data.values, 
                   color=plt.cm.Set3(np.linspace(0, 1, len(data))))
    
    # 添加数值标签
    for i, (bar, value) in enumerate(zip(bars, data.values)):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(data.values)*0.01,
                f'{int(value)}', ha='center', va='bottom', fontsize=12, fontweight='bold')
    
    plt.title('政策发布地区分布（改进版）', fontsize=18, fontweight='bold', pad=20)
    plt.xlabel('地区', fontsize=14, fontweight='bold')
    plt.ylabel('政策数量', fontsize=14, fontweight='bold')
    
    # 设置x轴标签
    plt.xticks(range(len(data)), data.index, rotation=45, ha='right', fontsize=12)
    
    # 添加网格
    plt.grid(True, alpha=0.3, axis='y')
    
    plt.tight_layout()
    plt.savefig('improved_bar_chart.png', dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

def fix_line_chart_issues():
    """修复折线图问题"""
    # 示例数据
    years = list(range(2016, 2024))
    policy_counts = [45, 52, 68, 89, 112, 134, 156, 178]
    
    # 改进的折线图
    fig, ax = plt.subplots(figsize=(12, 8))
    
    plt.plot(years, policy_counts, 'o-', linewidth=3, markersize=8, color='tab:blue')
    
    # 添加数值标签
    for i, (x, y) in enumerate(zip(years, policy_counts)):
        plt.text(x, y + max(policy_counts)*0.02, f'{y}', 
                ha='center', va='bottom', fontsize=12, fontweight='bold')
    
    plt.title('政策发布年度趋势（改进版）', fontsize=18, fontweight='bold', pad=20)
    plt.xlabel('年份', fontsize=14, fontweight='bold')
    plt.ylabel('政策数量', fontsize=14, fontweight='bold')
    
    # 添加网格
    plt.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('improved_line_chart.png', dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

if __name__ == "__main__":
    print("🔧 开始修复可视化问题...")
    
    fix_pie_chart_issues()
    fix_bar_chart_issues()
    fix_line_chart_issues()
    
    print("✅ 可视化问题修复完成！")
    print("\n📊 主要改进:")
    print("   1. 增大字体大小，提高可读性")
    print("   2. 调整图例位置，避免重叠")
    print("   3. 增加图片尺寸和分辨率")
    print("   4. 优化颜色搭配")
    print("   5. 添加数值标签")
    print("   6. 改进标题和轴标签样式") 