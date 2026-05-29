#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试中国政府引导基金频道数据处理器
"""

import os
import sys
import json
from pathlib import Path

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from govfund_data_processor import GovFundDataProcessor

def test_processor():
    """测试处理器基本功能"""
    print("🧪 测试中国政府引导基金频道数据处理器...")
    
    try:
        # 创建处理器实例
        processor = GovFundDataProcessor()
        
        print("✅ 处理器创建成功")
        print(f"📁 数据目录: {processor.data_dir}")
        print(f"📁 输出目录: {processor.output_dir}")
        
        # 测试配置
        print(f"🔧 去重配置:")
        print(f"   • 内容去重模式: {processor.dedup_config['CONTENT_DEDUP_MODE']}")
        print(f"   • 智能去重阈值: {processor.dedup_config['SMART_DEDUP_THRESHOLD']}")
        print(f"   • 最小内容长度: {processor.dedup_config['MIN_CONTENT_LENGTH']}")
        print(f"   • 政府引导基金关键词数量: {len(processor.dedup_config['GOV_FUND_KEYWORDS'])}")
        
        # 检查数据目录是否存在
        if os.path.exists(processor.data_dir):
            print(f"✅ 数据目录存在: {processor.data_dir}")
            
            # 尝试加载少量数据进行测试
            print("🔗 尝试加载测试数据...")
            test_files = 0
            for month_dir in os.listdir(processor.data_dir):
                month_path = os.path.join(processor.data_dir, month_dir)
                if os.path.isdir(month_path) and month_dir.startswith('2025'):
                    # 只测试2025年的数据
                    for filename in os.listdir(month_path)[:2]:  # 只取前2个文件
                        if filename.endswith('.json'):
                            file_path = os.path.join(month_path, filename)
                            try:
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    data = json.load(f)
                                test_files += 1
                                if test_files >= 3:  # 只测试3个文件
                                    break
                            except Exception as e:
                                print(f"❌ 读取测试文件失败: {e}")
                    if test_files >= 3:
                        break
            
            print(f"✅ 成功加载 {test_files} 个测试文件")
            
        else:
            print(f"⚠️ 数据目录不存在: {processor.data_dir}")
            print("💡 请确保数据目录路径正确")
        
        print("\n🎯 测试完成！处理器已准备就绪")
        print("💡 运行 processor.run_complete_analysis() 开始完整分析")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_processor()
