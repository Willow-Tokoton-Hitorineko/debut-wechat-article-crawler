#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中国政府引导基金频道数据处理器
结合学术分析逻辑和智能去重功能，确保数据完整性的同时清理重复内容
"""

import os
import json
import re
import hashlib
import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Set, Tuple, Optional
from datetime import datetime
from pathlib import Path
import difflib
from collections import defaultdict, Counter
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import warnings

# 配置
warnings.filterwarnings('ignore')
import matplotlib
matplotlib.use('Agg')
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

class GovFundDataProcessor:
    """中国政府引导基金频道数据处理器"""
    
    def __init__(self, data_dir: str = "articles_content/中国政府引导基金频道"):
        self.data_dir = data_dir
        self.output_dir = "govfund_analysis_results"
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 初始化日志
        self.setup_logging()
        
        # 数据存储
        self.raw_data = []
        self.processed_data = []
        self.dedup_stats = defaultdict(int)
        
        # 去重配置 - 基于数据特征自适应调整
        self.dedup_config = self.initialize_dedup_config()
        
        # 学术分析指标
        self.academic_metrics = {}
        
    def setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(f'{self.output_dir}/govfund_processing.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
        
    def initialize_dedup_config(self) -> Dict:
        """基于数据特征初始化去重配置"""
        return {
            # 内容去重配置 - 保守策略，确保数据完整性
            'ENABLE_CONTENT_DEDUP': True,
            'CONTENT_DEDUP_MODE': "safe",  # 安全模式
            'SMART_DEDUP_THRESHOLD': 0.25,  # 智能去重阈值25%
            
            # 更精细的去重控制
            'MIN_CONTENT_LENGTH': 100,  # 最小内容长度
            'MAX_DEDUP_RATIO': 0.4,  # 最大去重比例40%
            'ENABLE_SEMANTIC_DEDUP': False,  # 关闭语义去重，避免误删
            
            # 针对重复段落和句子的特殊配置
            'ENABLE_PARAGRAPH_DEDUP': True,  # 启用段落级去重
            'PARAGRAPH_DEDUP_THRESHOLD': 0.95,  # 段落重复阈值95%
            'ENABLE_SENTENCE_DEDUP': True,  # 启用句子级去重
            'SENTENCE_DEDUP_THRESHOLD': 0.90,  # 句子重复阈值90%
            'MIN_PARAGRAPH_LENGTH': 40,  # 最小段落长度
            'MIN_SENTENCE_LENGTH': 15,  # 最小句子长度
            
            # 针对采集逻辑的特殊配置
            'ENABLE_EXACT_DUPLICATE_REMOVAL': True,
            'ENABLE_PARTIAL_DUPLICATE_REMOVAL': True,
            'ENABLE_FORMAT_CLEANUP': True,
            'ENABLE_SHORT_TEXT_DEDUP': True,
            'SHORT_TEXT_MIN_LENGTH': 8,
            'SHORT_TEXT_DEDUP_THRESHOLD': 0.90,
            
            # 内容质量检测
            'ENABLE_CONTENT_QUALITY_CHECK': True,
            'MIN_QUALITY_SCORE': 0.4,
            'MAX_REPEAT_RATIO': 0.3,
            
            # 数据完整性保护
            'ENABLE_INTEGRITY_CHECK': True,
            'MIN_CONTENT_RETENTION_RATIO': 0.75,  # 最少保留75%的内容
            'ENABLE_SEMANTIC_PRESERVATION': True,
            'ENABLE_KEYWORD_PRESERVATION': True,
            'ENABLE_STRUCTURE_PRESERVATION': True,
            
            # 针对政府引导基金的特殊配置
            'GOV_FUND_KEYWORDS': [
                '政府引导基金', '政府投资基金', '引导基金', '政府出资', '政府主导',
                '政府参与', '政府支持', '政府合作', '政府政策', '政府背景',
                '国有', '国资', '财政', '发改委', '国资委', '政府基金'
            ],
            'PRESERVE_GOV_FUND_CONTENT': True,  # 优先保护政府引导基金相关内容
        }
        
    def load_data(self) -> int:
        """加载所有数据文件"""
        self.logger.info(f"🔗 正在加载数据目录: {self.data_dir}")
        
        if not os.path.exists(self.data_dir):
            self.logger.error(f"❌ 数据目录不存在: {self.data_dir}")
            return 0
            
        total_files = 0
        total_size = 0
        
        # 遍历所有月份目录
        for month_dir in os.listdir(self.data_dir):
            month_path = os.path.join(self.data_dir, month_dir)
            if os.path.isdir(month_path) and re.match(r'\d{4}-\d{2}', month_dir):
                self.logger.info(f"📁 处理月份目录: {month_dir}")
                
                # 遍历该月份下的所有JSON文件
                for filename in os.listdir(month_path):
                    if filename.endswith('.json'):
                        file_path = os.path.join(month_path, filename)
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                data = json.load(f)
                                
                            # 添加文件路径信息
                            data['file_path'] = file_path
                            data['month_dir'] = month_dir
                            
                            self.raw_data.append(data)
                            total_files += 1
                            
                            # 统计文件大小
                            file_size = os.path.getsize(file_path)
                            total_size += file_size
                            
                        except Exception as e:
                            self.logger.error(f"❌ 读取文件失败 {file_path}: {e}")
        
        self.logger.info(f"✅ 数据加载完成:")
        self.logger.info(f"   • 总文件数: {total_files}")
        self.logger.info(f"   • 总数据大小: {total_size / 1024 / 1024:.2f} MB")
        self.logger.info(f"   • 时间跨度: {min([d.get('month_dir', '') for d in self.raw_data])} - {max([d.get('month_dir', '') for d in self.raw_data])}")
        
        return total_files
        
    def analyze_data_characteristics(self) -> Dict:
        """分析数据特征，为去重配置提供依据"""
        self.logger.info("🔍 分析数据特征...")
        
        characteristics = {
            'total_articles': len(self.raw_data),
            'content_lengths': [],
            'duplicate_patterns': defaultdict(int),
            'common_phrases': Counter(),
            'quality_issues': defaultdict(int),
            'gov_fund_indicators': defaultdict(int)
        }
        
        # 分析内容长度
        for article in self.raw_data:
            content = article.get('content', '')
            if content:
                characteristics['content_lengths'].append(len(content))
                
                # 检测重复模式
                lines = content.split('\n')
                for i, line in enumerate(lines):
                    if len(line.strip()) > 10:  # 忽略过短的行
                        # 检测重复行
                        for j in range(i + 1, min(i + 5, len(lines))):
                            if lines[j].strip() == line.strip() and len(line.strip()) > 20:
                                characteristics['duplicate_patterns']['repeated_lines'] += 1
                                break
                        
                        # 检测短文本重复
                        if len(line.strip()) < 50:
                            characteristics['common_phrases'][line.strip()] += 1
                
                # 检测质量问题
                if '点击上方' in content and '关注我们' in content:
                    characteristics['quality_issues']['header_footer'] += 1
                if content.count('来源：') > 1:
                    characteristics['quality_issues']['multiple_sources'] += 1
                if content.count('编辑：') > 1:
                    characteristics['quality_issues']['multiple_editors'] += 1
                
                # 检测政府引导基金指标
                for keyword in self.dedup_config['GOV_FUND_KEYWORDS']:
                    if keyword in content:
                        characteristics['gov_fund_indicators'][keyword] += 1
        
        # 计算统计信息
        if characteristics['content_lengths']:
            characteristics['content_length_stats'] = {
                'mean': np.mean(characteristics['content_lengths']),
                'median': np.median(characteristics['content_lengths']),
                'min': np.min(characteristics['content_lengths']),
                'max': np.max(characteristics['content_lengths']),
                'std': np.std(characteristics['content_lengths'])
            }
        
        # 识别最常见的重复短语
        characteristics['top_repeated_phrases'] = characteristics['common_phrases'].most_common(20)
        
        self.logger.info(f"📊 数据特征分析完成:")
        mean_len = characteristics.get('content_length_stats', {}).get('mean', 0)
        self.logger.info(f"   • 平均内容长度: {mean_len:.0f} 字符")
        self.logger.info(f"   • 重复行数量: {characteristics['duplicate_patterns']['repeated_lines']}")
        self.logger.info(f"   • 头部尾部重复: {characteristics['quality_issues']['header_footer']}")
        self.logger.info(f"   • 政府引导基金关键词出现次数: {sum(characteristics['gov_fund_indicators'].values())}")
        
        return characteristics
        
    def adapt_dedup_config(self, characteristics: Dict):
        """基于数据特征自适应调整去重配置"""
        self.logger.info("🔧 自适应调整去重配置...")
        
        # 基于内容长度调整
        avg_length = characteristics['content_length_stats']['mean']
        if avg_length < 1000:
            self.dedup_config['MIN_CONTENT_LENGTH'] = 80
            self.dedup_config['MIN_PARAGRAPH_LENGTH'] = 30
            self.dedup_config['MIN_SENTENCE_LENGTH'] = 10
        elif avg_length > 5000:
            self.dedup_config['MIN_CONTENT_LENGTH'] = 150
            self.dedup_config['MIN_PARAGRAPH_LENGTH'] = 60
            self.dedup_config['MIN_SENTENCE_LENGTH'] = 20
        
        # 基于重复模式调整
        if characteristics['duplicate_patterns']['repeated_lines'] > len(self.raw_data) * 0.3:
            self.dedup_config['ENABLE_LINE_DEDUP'] = True
            self.dedup_config['LINE_DEDUP_THRESHOLD'] = 0.85
        else:
            self.dedup_config['ENABLE_LINE_DEDUP'] = False
        
        # 基于政府引导基金内容调整
        gov_fund_ratio = sum(characteristics['gov_fund_indicators'].values()) / len(self.raw_data)
        if gov_fund_ratio > 0.5:
            self.dedup_config['PRESERVE_GOV_FUND_CONTENT'] = True
            self.dedup_config['MIN_CONTENT_RETENTION_RATIO'] = 0.8  # 提高保留比例
        else:
            self.dedup_config['PRESERVE_GOV_FUND_CONTENT'] = False
            self.dedup_config['MIN_CONTENT_RETENTION_RATIO'] = 0.7
        
        self.logger.info(f"✅ 去重配置已调整:")
        self.logger.info(f"   • 最小内容长度: {self.dedup_config['MIN_CONTENT_LENGTH']}")
        self.logger.info(f"   • 最小段落长度: {self.dedup_config['MIN_PARAGRAPH_LENGTH']}")
        self.logger.info(f"   • 内容保留比例: {self.dedup_config['MIN_CONTENT_RETENTION_RATIO']}")
        
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        if not text1 or not text2:
            return 0.0
        
        # 使用difflib计算相似度
        similarity = difflib.SequenceMatcher(None, text1, text2).ratio()
        return similarity
        
    def calculate_content_quality(self, content: str) -> float:
        """计算内容质量分数"""
        if not content:
            return 0.0
        
        score = 0.0
        total_length = len(content)
        
        # 基础分数
        if total_length > 100:
            score += 0.3
        if total_length > 500:
            score += 0.2
        if total_length > 1000:
            score += 0.2
        
        # 内容多样性
        unique_chars = len(set(content))
        char_diversity = unique_chars / total_length
        score += char_diversity * 0.2
        
        # 段落结构
        paragraphs = [p.strip() for p in content.split('\n') if p.strip()]
        if len(paragraphs) > 3:
            score += 0.1
        
        # 政府引导基金关键词加分
        gov_keywords = self.dedup_config['GOV_FUND_KEYWORDS']
        keyword_count = sum(1 for keyword in gov_keywords if keyword in content)
        score += min(keyword_count * 0.05, 0.2)
        
        return min(score, 1.0)
        
    def check_content_integrity(self, original_content: str, deduped_content: str) -> Tuple[bool, Dict]:
        """检查内容完整性"""
        if not original_content or not deduped_content:
            return False, {'error': '内容为空'}
        
        # 计算保留比例
        retention_ratio = len(deduped_content) / len(original_content)
        
        # 检查关键词保留
        gov_keywords = self.dedup_config['GOV_FUND_KEYWORDS']
        original_keywords = sum(1 for keyword in gov_keywords if keyword in original_content)
        deduped_keywords = sum(1 for keyword in gov_keywords if keyword in deduped_content)
        keyword_retention = 1.0 if original_keywords == 0 else (deduped_keywords / original_keywords)
        
        # 检查结构完整性（以“空行分段”的段落为单位，更贴合段落去重逻辑）
        original_paragraphs = len([p for p in re.split(r'\n\s*\n', original_content) if p.strip()])
        deduped_paragraphs = len([p for p in re.split(r'\n\s*\n', deduped_content) if p.strip()])
        structure_retention = 1.0 if original_paragraphs == 0 else (deduped_paragraphs / original_paragraphs)
        
        # 完整性评估
        integrity_score = (retention_ratio * 0.4 + 
                          keyword_retention * 0.4 + 
                          structure_retention * 0.2)
        
        is_integrity_maintained = (
            retention_ratio >= self.dedup_config['MIN_CONTENT_RETENTION_RATIO'] and
            keyword_retention >= 0.8 and
            structure_retention >= 0.6
        )
        
        integrity_report = {
            'retention_ratio': retention_ratio,
            'keyword_retention': keyword_retention,
            'structure_retention': structure_retention,
            'integrity_score': integrity_score,
            'is_maintained': is_integrity_maintained
        }
        
        return is_integrity_maintained, integrity_report
        
    def remove_exact_duplicates(self, content: str) -> Tuple[str, Dict]:
        """移除精确重复内容"""
        if not content:
            return content, {'removed_lines': 0, 'removed_chars': 0}
        
        lines = content.split('\n')
        original_lines = len(lines)
        original_length = len(content)
        
        # 移除完全重复的行
        seen_lines = set()
        unique_lines = []
        
        for line in lines:
            line_stripped = line.strip()
            if line_stripped and line_stripped not in seen_lines:
                seen_lines.add(line_stripped)
                unique_lines.append(line)
            elif not line_stripped:
                unique_lines.append(line)  # 保留空行
        
        deduped_content = '\n'.join(unique_lines)
        removed_lines = original_lines - len(unique_lines)
        removed_chars = original_length - len(deduped_content)
        
        stats = {
            'removed_lines': removed_lines,
            'removed_chars': removed_chars,
            'removal_ratio': removed_chars / max(original_length, 1)
        }
        
        return deduped_content, stats
        
    def dedup_short_texts(self, content: str) -> Tuple[str, Dict]:
        """去重短文本重复"""
        if not content:
            return content, {'removed_short_texts': 0, 'removed_chars': 0}
        
        lines = content.split('\n')
        original_length = len(content)
        
        # 定义短文本模式
        short_text_patterns = [
            r'^供稿$', r'^往期回顾$', r'^相关阅读$', r'^更多资讯$',
            r'^点击查看$', r'^详情请见$', r'^来源：.*$', r'^编辑：.*$',
            r'^作者：.*$', r'^发布时间：.*$', r'^阅读量：.*$',
            r'^初审：.*$', r'^终审：.*$', r'^编辑/.*$', r'^初审/.*$', r'^终审/.*$',
            r'^\d{4}$', r'^\d{4}-\d{2}$', r'^\d{4}-\d{2}-\d{2}$',  # 日期格式
            r'^★$', r'^●$', r'^◆$', r'^■$', r'^□$',  # 特殊符号
        ]
        
        # 移除匹配短文本模式的行
        filtered_lines = []
        removed_count = 0
        
        for line in lines:
            line_stripped = line.strip()
            should_remove = False
            
            # 检查是否匹配短文本模式
            for pattern in short_text_patterns:
                if re.match(pattern, line_stripped):
                    should_remove = True
                    removed_count += 1
                    break
            
            # 检查重复的短文本
            if not should_remove and len(line_stripped) < self.dedup_config['SHORT_TEXT_MIN_LENGTH']:
                if line_stripped in [l.strip() for l in filtered_lines if l.strip()]:
                    should_remove = True
                    removed_count += 1
            
            if not should_remove:
                filtered_lines.append(line)
        
        deduped_content = '\n'.join(filtered_lines)
        removed_chars = original_length - len(deduped_content)
        
        stats = {
            'removed_short_texts': removed_count,
            'removed_chars': removed_chars,
            'removal_ratio': removed_chars / max(original_length, 1)
        }
        
        return deduped_content, stats
        
    def dedup_paragraphs(self, content: str) -> Tuple[str, Dict]:
        """去重重复段落"""
        if not content:
            return content, {'removed_paragraphs': 0, 'removed_chars': 0}
        
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        original_length = len(content)
        original_paragraphs = len(paragraphs)
        
        # 移除重复段落
        seen_paragraphs = set()
        unique_paragraphs = []
        
        for paragraph in paragraphs:
            if len(paragraph) >= self.dedup_config['MIN_PARAGRAPH_LENGTH']:
                # 计算相似度
                is_duplicate = False
                for seen_para in seen_paragraphs:
                    similarity = self.calculate_similarity(paragraph, seen_para)
                    if similarity >= self.dedup_config['PARAGRAPH_DEDUP_THRESHOLD']:
                        is_duplicate = True
                        break
                
                if not is_duplicate:
                    seen_paragraphs.add(paragraph)
                    unique_paragraphs.append(paragraph)
            else:
                # 保留短段落
                unique_paragraphs.append(paragraph)
        
        deduped_content = '\n\n'.join(unique_paragraphs)
        removed_paragraphs = original_paragraphs - len(unique_paragraphs)
        removed_chars = original_length - len(deduped_content)
        
        stats = {
            'removed_paragraphs': removed_paragraphs,
            'removed_chars': removed_chars,
            'removal_ratio': removed_chars / max(original_length, 1)
        }
        
        return deduped_content, stats
        
    def cleanup_format(self, content: str) -> Tuple[str, Dict]:
        """清理格式问题"""
        if not content:
            return content, {'cleaned_chars': 0}
        
        original_length = len(content)
        
        # 清理多余的换行符
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        # 清理多余的空格
        content = re.sub(r' +', ' ', content)
        
        # 清理行首行尾空格
        lines = content.split('\n')
        cleaned_lines = [line.strip() for line in lines]
        content = '\n'.join(cleaned_lines)
        
        # 清理空行
        content = re.sub(r'\n\s*\n', '\n', content)
        
        cleaned_chars = original_length - len(content)
        
        stats = {
            'cleaned_chars': cleaned_chars,
            'cleaning_ratio': cleaned_chars / max(original_length, 1)
        }
        
        return content, stats
        
    def enhanced_content_dedup(self, content: str) -> Tuple[str, Dict]:
        """增强内容去重"""
        if not content:
            return content, {'total_removed_chars': 0, 'dedup_steps': []}
        
        original_content = content
        total_removed_chars = 0
        dedup_steps = []
        
        # 步骤1: 精确重复移除
        if self.dedup_config['ENABLE_EXACT_DUPLICATE_REMOVAL']:
            content, stats = self.remove_exact_duplicates(content)
            total_removed_chars += stats['removed_chars']
            dedup_steps.append(('exact_duplicates', stats))
        
        # 步骤2: 短文本去重
        if self.dedup_config['ENABLE_SHORT_TEXT_DEDUP']:
            content, stats = self.dedup_short_texts(content)
            total_removed_chars += stats['removed_chars']
            dedup_steps.append(('short_texts', stats))
        
        # 步骤3: 段落去重
        if self.dedup_config['ENABLE_PARAGRAPH_DEDUP']:
            content, stats = self.dedup_paragraphs(content)
            total_removed_chars += stats['removed_chars']
            dedup_steps.append(('paragraphs', stats))
        
        # 步骤4: 句子去重
        if self.dedup_config['ENABLE_SENTENCE_DEDUP']:
            content, stats = self.dedup_sentences(content)
            total_removed_chars += stats['removed_chars']
            dedup_steps.append(('sentences', stats))
        
        # 步骤5: 格式清理
        if self.dedup_config['ENABLE_FORMAT_CLEANUP']:
            content, stats = self.cleanup_format(content)
            total_removed_chars += stats['cleaned_chars']
            dedup_steps.append(('format_cleanup', stats))
        
        # 检查内容完整性
        if self.dedup_config['ENABLE_INTEGRITY_CHECK']:
            is_integrity_maintained, integrity_report = self.check_content_integrity(original_content, content)
            if not is_integrity_maintained:
                self.logger.warning(f"⚠️ 内容完整性检查失败: {integrity_report}")
                # 如果完整性检查失败，回退到原始内容
                content = original_content
                total_removed_chars = 0
                dedup_steps = []
        
        stats = {
            'total_removed_chars': total_removed_chars,
            'dedup_steps': dedup_steps,
            'final_retention_ratio': len(content) / len(original_content)
        }
        
        return content, stats
        
    def dedup_sentences(self, content: str) -> Tuple[str, Dict]:
        """去重重复句子"""
        if not content:
            return content, {'removed_sentences': 0, 'removed_chars': 0}
        
        # 分句（按句号、问号、感叹号分割）
        sentences = re.split(r'[。！？]', content)
        original_length = len(content)
        original_sentences = len(sentences)
        
        # 移除重复句子
        seen_sentences = set()
        unique_sentences = []
        
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) >= self.dedup_config['MIN_SENTENCE_LENGTH']:
                # 计算相似度
                is_duplicate = False
                for seen_sent in seen_sentences:
                    similarity = self.calculate_similarity(sentence, seen_sent)
                    if similarity >= self.dedup_config['SENTENCE_DEDUP_THRESHOLD']:
                        is_duplicate = True
                        break
                
                if not is_duplicate:
                    seen_sentences.add(sentence)
                    unique_sentences.append(sentence)
            else:
                # 保留短句子
                unique_sentences.append(sentence)
        
        # 重建内容：使用“。”连接句子，并尽量保留原文最后的句末标点
        deduped_content_base = '。'.join([s for s in unique_sentences if s])
        last_punct_match = re.search(r'[。！？](?=[^。！？]*$)', content)
        if last_punct_match:
            last_punct = last_punct_match.group(0)
            deduped_content = deduped_content_base + last_punct
        else:
            deduped_content = deduped_content_base
        removed_sentences = original_sentences - len(unique_sentences)
        removed_chars = original_length - len(deduped_content)
        
        stats = {
            'removed_sentences': removed_sentences,
            'removed_chars': removed_chars,
            'removal_ratio': removed_chars / max(original_length, 1)
        }
        
        return deduped_content, stats
        
    def process_article(self, article: Dict) -> Dict:
        """处理单篇文章"""
        processed_article = article.copy()
        original_content = article.get('content', '')
        
        if not original_content:
            return processed_article
        
        # 计算原始质量分数
        original_quality = self.calculate_content_quality(original_content)
        
        # 执行去重
        deduped_content, dedup_stats = self.enhanced_content_dedup(original_content)
        
        # 计算去重后质量分数
        deduped_quality = self.calculate_content_quality(deduped_content)
        
        # 更新文章内容
        processed_article['content'] = deduped_content
        processed_article['original_content_length'] = len(original_content)
        processed_article['deduped_content_length'] = len(deduped_content)
        processed_article['original_quality_score'] = original_quality
        processed_article['deduped_quality_score'] = deduped_quality
        processed_article['dedup_stats'] = dedup_stats
        
        # 统计去重效果
        self.dedup_stats['total_articles_processed'] += 1
        self.dedup_stats['total_chars_removed'] += dedup_stats['total_removed_chars']
        
        return processed_article
        
    def process_all_data(self) -> List[Dict]:
        """处理所有数据"""
        self.logger.info("🚀 开始处理所有数据...")
        
        processed_count = 0
        total_count = len(self.raw_data)
        
        for i, article in enumerate(self.raw_data):
            try:
                processed_article = self.process_article(article)
                self.processed_data.append(processed_article)
                processed_count += 1
                
                if (i + 1) % 100 == 0:
                    self.logger.info(f"📊 处理进度: {i + 1}/{total_count} ({((i + 1) / total_count * 100):.1f}%)")
                    
            except Exception as e:
                self.logger.error(f"❌ 处理文章失败: {e}")
                # 保留原始文章
                self.processed_data.append(article)
        
        self.logger.info(f"✅ 数据处理完成: {processed_count}/{total_count}")
        return self.processed_data
        
    def generate_academic_analysis(self) -> Dict:
        """生成学术分析"""
        self.logger.info("📊 生成学术分析...")
        
        if not self.processed_data:
            self.logger.error("❌ 没有处理后的数据")
            return {}
        
        # 转换为DataFrame进行分析
        df = pd.DataFrame(self.processed_data)
        
        # 1. 基础统计
        basic_stats = {
            'total_articles': len(df),
            'total_original_chars': df['original_content_length'].sum(),
            'total_deduped_chars': df['deduped_content_length'].sum(),
            'avg_original_length': df['original_content_length'].mean(),
            'avg_deduped_length': df['deduped_content_length'].mean(),
            'total_chars_removed': df['original_content_length'].sum() - df['deduped_content_length'].sum()
        }
        
        # 2. 去重效果分析
        dedup_effectiveness = {
            'avg_removal_ratio': (basic_stats['total_chars_removed'] / basic_stats['total_original_chars']) * 100,
            'articles_with_dedup': len(df[df['deduped_content_length'] < df['original_content_length']]),
            'avg_quality_improvement': (df['deduped_quality_score'] - df['original_quality_score']).mean()
        }
        
        # 3. 时间序列分析
        df['publish_time'] = pd.to_datetime(df['publish_time'], errors='coerce')
        df['year'] = df['publish_time'].dt.year
        df['month'] = df['publish_time'].dt.month
        
        yearly_stats = df.groupby('year').agg({
            'original_content_length': ['count', 'mean'],
            'deduped_content_length': 'mean',
            'deduped_quality_score': 'mean'
        }).round(2)
        
        # 4. 政府引导基金关键词分析
        gov_fund_analysis = {}
        for keyword in self.dedup_config['GOV_FUND_KEYWORDS']:
            keyword_count = df['content'].str.contains(keyword, na=False).sum()
            gov_fund_analysis[keyword] = {
                'count': keyword_count,
                'percentage': (keyword_count / len(df)) * 100
            }
        
        # 5. 内容质量分布
        quality_distribution = {
            'high_quality': len(df[df['deduped_quality_score'] >= 0.7]),
            'medium_quality': len(df[(df['deduped_quality_score'] >= 0.4) & (df['deduped_quality_score'] < 0.7)]),
            'low_quality': len(df[df['deduped_quality_score'] < 0.4])
        }
        
        academic_analysis = {
            'basic_stats': basic_stats,
            'dedup_effectiveness': dedup_effectiveness,
            'yearly_stats': yearly_stats,
            'gov_fund_analysis': gov_fund_analysis,
            'quality_distribution': quality_distribution
        }
        
        self.academic_metrics = academic_analysis
        return academic_analysis
        
    def create_visualizations(self):
        """创建可视化图表"""
        self.logger.info("📊 创建可视化图表...")
        
        if not self.academic_metrics:
            self.logger.error("❌ 没有学术分析数据")
            return
        
        # 设置图表样式
        plt.style.use('seaborn-v0_8' if 'seaborn-v0_8' in plt.style.available else 'seaborn')
        
        # 创建图表
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(20, 16))
        
        # 1. 去重效果对比
        basic_stats = self.academic_metrics['basic_stats']
        dedup_effectiveness = self.academic_metrics['dedup_effectiveness']
        
        ax1.bar(['原始内容', '去重后内容'], 
                [basic_stats['avg_original_length'], basic_stats['avg_deduped_length']],
                color=['#FF6B6B', '#4ECDC4'])
        ax1.set_title('平均内容长度对比', fontsize=16, fontweight='bold')
        ax1.set_ylabel('字符数')
        ax1.text(0, basic_stats['avg_original_length'] + 100, 
                f'移除: {dedup_effectiveness["avg_removal_ratio"]:.1f}%', 
                ha='center', fontweight='bold')
        
        # 2. 质量分数分布
        quality_dist = self.academic_metrics['quality_distribution']
        ax2.pie(quality_dist.values(), labels=quality_dist.keys(), autopct='%1.1f%%',
                colors=['#4ECDC4', '#45B7D1', '#FF6B6B'])
        ax2.set_title('内容质量分布', fontsize=16, fontweight='bold')
        
        # 3. 年度趋势
        yearly_stats = self.academic_metrics['yearly_stats']
        years = yearly_stats.index
        original_lengths = yearly_stats[('original_content_length', 'mean')]
        deduped_lengths = yearly_stats[('deduped_content_length', 'mean')]
        
        ax3.plot(years, original_lengths, marker='o', linewidth=2, label='原始长度', color='#FF6B6B')
        ax3.plot(years, deduped_lengths, marker='s', linewidth=2, label='去重后长度', color='#4ECDC4')
        ax3.set_title('年度内容长度趋势', fontsize=16, fontweight='bold')
        ax3.set_xlabel('年份')
        ax3.set_ylabel('平均字符数')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        # 4. 政府引导基金关键词分布
        gov_fund_data = self.academic_metrics['gov_fund_analysis']
        top_keywords = sorted(gov_fund_data.items(), key=lambda x: x[1]['count'], reverse=True)[:10]
        
        keywords = [item[0] for item in top_keywords]
        counts = [item[1]['count'] for item in top_keywords]
        
        ax4.barh(range(len(keywords)), counts, color='#96CEB4')
        ax4.set_yticks(range(len(keywords)))
        ax4.set_yticklabels(keywords)
        ax4.set_title('政府引导基金关键词分布（Top 10）', fontsize=16, fontweight='bold')
        ax4.set_xlabel('出现次数')
        
        plt.tight_layout()
        plt.savefig(f'{self.output_dir}/govfund_analysis_charts.png', dpi=300, bbox_inches='tight')
        plt.close()
        
        self.logger.info("✅ 可视化图表已生成")
        
    def save_results(self):
        """保存处理结果"""
        self.logger.info("💾 保存处理结果...")
        
        # 1. 保存处理后的数据（统一保存在根输出目录下）
        output_file = f'{self.output_dir}/processed_govfund_data.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.processed_data, f, ensure_ascii=False, indent=2)
        
        # 2. 保存学术分析结果
        analysis_file = f'{self.output_dir}/academic_analysis_results.json'
        with open(analysis_file, 'w', encoding='utf-8') as f:
            json.dump(self.academic_metrics, f, ensure_ascii=False, indent=2)
        
        # 3. 保存去重统计
        stats_file = f'{self.output_dir}/dedup_statistics.json'
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(dict(self.dedup_stats), f, ensure_ascii=False, indent=2)
        
        # 4. 生成Excel报告
        self.generate_excel_report()
        
        self.logger.info(f"✅ 结果已保存到: {self.output_dir}")
        
    def generate_excel_report(self):
        """生成Excel报告"""
        self.logger.info("📊 生成Excel报告...")
        
        # 创建Excel写入器（统一保存在根输出目录下）
        excel_file = f'{self.output_dir}/govfund_analysis_report.xlsx'
        
        with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
            # 1. 处理后的数据
            df = pd.DataFrame(self.processed_data)
            df.to_excel(writer, sheet_name='处理后的数据', index=False)
            
            # 2. 基础统计
            basic_stats = pd.DataFrame([self.academic_metrics['basic_stats']])
            basic_stats.to_excel(writer, sheet_name='基础统计', index=False)
            
            # 3. 去重效果
            dedup_effectiveness = pd.DataFrame([self.academic_metrics['dedup_effectiveness']])
            dedup_effectiveness.to_excel(writer, sheet_name='去重效果', index=False)
            
            # 4. 年度统计
            yearly_stats = self.academic_metrics['yearly_stats']
            yearly_stats.to_excel(writer, sheet_name='年度统计')
            
            # 5. 政府引导基金分析
            gov_fund_data = []
            for keyword, data in self.academic_metrics['gov_fund_analysis'].items():
                gov_fund_data.append({
                    '关键词': keyword,
                    '出现次数': data['count'],
                    '占比(%)': data['percentage']
                })
            gov_fund_df = pd.DataFrame(gov_fund_data)
            gov_fund_df.to_excel(writer, sheet_name='政府引导基金分析', index=False)
            
            # 6. 质量分布
            quality_dist = pd.DataFrame([self.academic_metrics['quality_distribution']])
            quality_dist.to_excel(writer, sheet_name='质量分布', index=False)
        
        self.logger.info(f"✅ Excel报告已生成: {excel_file}")
        
    def print_summary(self):
        """打印处理摘要"""
        if not self.academic_metrics:
            print("❌ 没有可用的分析结果")
            return
        
        print("\n" + "="*80)
        print("🎯 中国政府引导基金频道数据处理摘要")
        print("="*80)
        
        # 基础统计
        basic_stats = self.academic_metrics['basic_stats']
        print(f"📊 基础统计:")
        print(f"   • 总文章数: {basic_stats['total_articles']:,}")
        print(f"   • 原始总字符数: {basic_stats['total_original_chars']:,}")
        print(f"   • 去重后总字符数: {basic_stats['total_deduped_chars']:,}")
        print(f"   • 平均原始长度: {basic_stats['avg_original_length']:.0f} 字符")
        print(f"   • 平均去重后长度: {basic_stats['avg_deduped_length']:.0f} 字符")
        
        # 去重效果
        dedup_effectiveness = self.academic_metrics['dedup_effectiveness']
        print(f"\n🔧 去重效果:")
        print(f"   • 平均移除比例: {dedup_effectiveness['avg_removal_ratio']:.1f}%")
        print(f"   • 有去重效果的文章: {dedup_effectiveness['articles_with_dedup']:,}")
        print(f"   • 平均质量提升: {dedup_effectiveness['avg_quality_improvement']:.3f}")
        
        # 政府引导基金分析
        gov_fund_analysis = self.academic_metrics['gov_fund_analysis']
        top_keywords = sorted(gov_fund_analysis.items(), key=lambda x: x[1]['count'], reverse=True)[:5]
        print(f"\n🏛️ 政府引导基金关键词分析 (Top 5):")
        for keyword, data in top_keywords:
            print(f"   • {keyword}: {data['count']} 次 ({data['percentage']:.1f}%)")
        
        # 质量分布
        quality_dist = self.academic_metrics['quality_distribution']
        print(f"\n📈 内容质量分布:")
        print(f"   • 高质量: {quality_dist['high_quality']:,} 篇")
        print(f"   • 中等质量: {quality_dist['medium_quality']:,} 篇")
        print(f"   • 低质量: {quality_dist['low_quality']:,} 篇")
        
        print(f"\n📁 结果文件位置: {self.output_dir}")
        print("="*80)
        
    def run_complete_analysis(self):
        """运行完整分析流程"""
        self.logger.info("🚀 开始完整分析流程...")
        
        try:
            # 1. 加载数据
            total_files = self.load_data()
            if total_files == 0:
                self.logger.error("❌ 没有找到数据文件")
                return False
            
            # 2. 分析数据特征
            characteristics = self.analyze_data_characteristics()
            
            # 3. 自适应调整去重配置
            self.adapt_dedup_config(characteristics)
            
            # 4. 处理所有数据
            self.process_all_data()
            
            # 5. 生成学术分析
            academic_analysis = self.generate_academic_analysis()
            
            # 6. 创建可视化
            self.create_visualizations()
            
            # 7. 保存结果
            self.save_results()
            
            # 8. 打印摘要
            self.print_summary()
            
            self.logger.info("✅ 完整分析流程完成")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ 分析流程失败: {e}")
            import traceback
            traceback.print_exc()
            return False


def main():
    """主函数"""
    print("🚀 中国政府引导基金频道数据处理器")
    print("="*60)
    
    try:
        # 创建处理器实例
        processor = GovFundDataProcessor()
        
        # 运行完整分析
        success = processor.run_complete_analysis()
        
        if success:
            print("\n✅ 数据处理完成！")
            print(f"📁 结果文件位置: {processor.output_dir}")
        else:
            print("\n❌ 数据处理失败！")
            
    except Exception as e:
        print(f"❌ 程序执行失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()