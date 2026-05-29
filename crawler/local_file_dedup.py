#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地文件智能去重工具
基于combined_crawler.py的去重逻辑，专门处理本地文件中的重复段落、长句等问题
确保数据完整性为前提，实现智能去重
"""

import os
import json
import re
import hashlib
import logging
from typing import Dict, List, Set, Tuple, Optional, Any
from datetime import datetime
from pathlib import Path
import difflib
from collections import defaultdict
import argparse

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('local_dedup.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class DedupConfig:
    """去重配置类，基于combined_crawler.py的配置，确保数据完整性为前提"""
    
    # 内容去重配置 - 平衡策略，在保证数据完整性的同时提高去重效率
    ENABLE_CONTENT_DEDUP = True
    CONTENT_DEDUP_MODE = "balanced"  # 平衡模式，在安全和效率之间取得平衡
    PRESERVE_ORIGINAL_FORMAT = True
    SMART_DEDUP_THRESHOLD = 0.45  # 提高智能去重阈值到45%，更有效地处理重复内容
    
    def process_file(self, file_path: str) -> Dict[str, Any]:
        """处理单个文件的方法"""
        try:
            # 1. 读取并解析JSON文件
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 2. 提取原始内容和其他字段
            title = data.get('title', '')
            content = data.get('content', '')
            original_content = data.get('original_content', content)  # 如果没有original_content字段，使用content
            
            # 3. 数据完整性检查
            if not self._check_data_integrity(data):
                logger.warning(f"数据完整性检查未通过: {file_path}")
                return data
            
            # 4. 内容去重处理
            if self.ENABLE_CONTENT_DEDUP:
                processed_content = self._dedup_content(content)
                if processed_content != content:
                    data['original_content'] = content  # 保存原始内容
                    data['content'] = processed_content  # 更新去重后的内容
                    data['dedup_applied'] = True
                
            # 5. 保护关键信息
            self._preserve_key_information(data)
            
            return data
            
        except Exception as e:
            logger.error(f"处理文件时出错 {file_path}: {str(e)}")
            return None

    def _check_data_integrity(self, data: Dict[str, Any]) -> bool:
        """检查数据完整性"""
        # 检查必要字段是否存在
        required_fields = ['title', 'content']
        for field in required_fields:
            if field not in data:
                return False
            
        # 检查内容长度
        if len(data['content']) < self.MIN_CONTENT_LENGTH:
            return False
            
        return True

    def _dedup_content(self, content: str) -> str:
        """内容去重处理"""
        if not content:
            return content
            
        # 1. 按段落分割内容
        paragraphs = content.split('\n\n')
        processed_paragraphs = []
        seen_paragraphs = set()
        
        # 2. 处理每个段落
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
                
            # 检查段落是否过短
            if len(para) < self.MIN_PARAGRAPH_LENGTH:
                processed_paragraphs.append(para)
                continue
                
            # 检查是否是短文本模式
            if self.ENABLE_SHORT_TEXT_DEDUP:
                is_short_text = any(re.match(pattern, para) for pattern in self.SHORT_TEXT_PATTERNS)
                if is_short_text:
                    if para not in seen_paragraphs:
                        processed_paragraphs.append(para)
                        seen_paragraphs.add(para)
                    continue
            
            # 3. 段落去重
            if self.ENABLE_PARAGRAPH_DEDUP:
                is_duplicate = False
                for seen_para in seen_paragraphs:
                    similarity = self._calculate_similarity(para, seen_para)
                    if similarity > self.PARAGRAPH_DEDUP_THRESHOLD:
                        is_duplicate = True
                        break
                
                if not is_duplicate:
                    processed_paragraphs.append(para)
                    seen_paragraphs.add(para)
            else:
                processed_paragraphs.append(para)
        
        # 4. 合并处理后的段落
        return '\n\n'.join(processed_paragraphs)

    def _preserve_key_information(self, data: Dict[str, Any]) -> None:
        """保护关键信息"""
        # 确保保留原始发布时间
        if 'publish_time' in data:
            data['original_publish_date'] = data['publish_time']
        
        # 确保保留来源信息
        if self.PRESERVE_SOURCE_INFO:
            source_fields = ['source', 'author', 'gongzhonghao']
            for field in source_fields:
                if field in data:
                    data[f'original_{field}'] = data[field]

    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """计算两个文本的相似度"""
        if not text1 or not text2:
            return 0.0
        return difflib.SequenceMatcher(None, text1, text2).ratio()
    
    # 更精细的去重控制 - 平衡策略
    MIN_CONTENT_LENGTH = 100  # 降低最小内容长度，但仍保持合理水平
    MAX_DEDUP_RATIO = 0.45  # 提高最大去重比例到45%，更有效处理重复
    ENABLE_SEMANTIC_DEDUP = True  # 开启语义去重，但设置严格阈值
    SEMANTIC_SIMILARITY_THRESHOLD = 0.95  # 降低语义相似度阈值到95%，但仍保持较高标准
    
    # 针对重复段落和句子的特殊配置 - 智能处理重复内容
    ENABLE_PARAGRAPH_DEDUP = True  # 开启段落去重，通过严格的阈值控制
    PARAGRAPH_DEDUP_THRESHOLD = 0.90  # 降低段落重复阈值到90%，保持相对严格
    ENABLE_SENTENCE_DEDUP = True  # 启用句子去重
    SENTENCE_DEDUP_THRESHOLD = 0.85  # 降低句子重复阈值，更有效处理截断重复
    MIN_PARAGRAPH_LENGTH = 30  # 降低最小段落长度，适应新闻类文章特点
    MIN_SENTENCE_LENGTH = 10  # 降低最小句子长度，但保持基本语义完整性
    
    # 针对采集逻辑的特殊配置 - 处理明确和部分重复
    ENABLE_EXACT_DUPLICATE_REMOVAL = True
    ENABLE_PARTIAL_DUPLICATE_REMOVAL = True  # 启用部分重复移除，处理截断重复
    ENABLE_FORMAT_CLEANUP = True
    ENABLE_SHORT_TEXT_DEDUP = True
    SHORT_TEXT_MIN_LENGTH = 8  # 提高短文本最小长度
    SHORT_TEXT_DEDUP_THRESHOLD = 0.95  # 短文本重复阈值设为95%，处理部分重复
    
    # 内容质量检测 - 超严格标准
    ENABLE_CONTENT_QUALITY_CHECK = True
    MIN_QUALITY_SCORE = 0.5  # 提高最小质量分数，确保内容质量
    MAX_REPEAT_RATIO = 0.2  # 降低最大重复比例到20%，更严格
    
    # 多级去重配置 - 保守策略
    ENABLE_MULTI_LEVEL_DEDUP = True
    ENABLE_AGGRESSIVE_CLEANUP = False  # 关闭激进清理，避免误删
    MAX_CONSECUTIVE_DUPLICATES = 3  # 提高最大连续重复次数到3，更宽松
    
    # 来源信息处理
    PRESERVE_SOURCE_INFO = True
    
    # 文件处理配置
    BACKUP_ORIGINAL_FILES = True  # 必须备份原始文件
    BACKUP_DIR = "backup_before_dedup"
    PROCESS_SUBDIRECTORIES = True
    FILE_EXTENSIONS = ['.json']
    MAX_FILE_SIZE_MB = 100
    
    # 安全去重配置 - 只处理明确的重复
    ENABLE_EXTREME_DEDUP = False  # 关闭极端去重，避免过度删除
    ENABLE_PATTERN_BASED_DEDUP = True
    ENABLE_LINE_BY_LINE_DEDUP = True
    ENABLE_BLOCK_DEDUP = True
    
    # 针对明确重复的短文本模式 - 只处理完全相同的文本
    SHORT_TEXT_PATTERNS = [
        r'^供稿$', r'^往期回顾$', r'^相关阅读$', r'^更多资讯$',
        r'^点击查看$', r'^详情请见$', r'^来源：.*$', r'^编辑：.*$',
        r'^作者：.*$', r'^发布时间：.*$', r'^阅读量：.*$',
        r'^初审：.*$', r'^终审：.*$', r'^编辑/.*$', r'^初审/.*$', r'^终审/.*$',
        r'^\d{4}$', r'^\d{4}-\d{2}$', r'^\d{4}-\d{2}-\d{2}$',  # 日期格式
        r'^★$', r'^●$', r'^◆$', r'^■$', r'^□$',  # 特殊符号
    ]
    
    # 数据完整性保护配置
    ENABLE_INTEGRITY_CHECK = True  # 启用完整性检查
    MIN_CONTENT_RETENTION_RATIO = 0.7  # 最少保留70%的内容，更严格
    ENABLE_SEMANTIC_PRESERVATION = True  # 启用语义保护
    ENABLE_KEYWORD_PRESERVATION = True  # 启用关键词保护
    ENABLE_STRUCTURE_PRESERVATION = True  # 启用结构保护
    ENABLE_ORIGINAL_ORDER_PRESERVATION = True  # 启用原始顺序保护

class LocalFileDeduplicator:
    """本地文件去重器"""
    
    def __init__(self, config: DedupConfig):
        self.config = config
        self.stats = {
            'total_files': 0,
            'processed_files': 0,
            'skipped_files': 0,
            'error_files': 0,
            'total_articles': 0,
            'deduped_articles': 0,
            'total_content_length_before': 0,
            'total_content_length_after': 0,
            'dedup_ratio': 0.0
        }
        self.dedup_report = []
        
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """计算两个文本的相似度"""
        if not text1 or not text2:
            return 0.0
        
        # 使用difflib计算相似度
        similarity = difflib.SequenceMatcher(None, text1, text2).ratio()
        return similarity
    
    def calculate_content_quality(self, content: str) -> Tuple[float, Dict]:
        """增强的内容质量评分系统"""
        if not content:
            return 0.0, {'error': 'empty_content'}
        
        scores = {}
        
        # 1. 基础文本质量评分
        # 计算重复比例
        lines = content.split('\n')
        unique_lines = set(lines)
        repeat_ratio = 1 - (len(unique_lines) / len(lines)) if lines else 0
        scores['uniqueness'] = 1 - repeat_ratio
        
        # 计算内容长度分数
        length_score = min(len(content) / 1000, 1.0)
        scores['length'] = length_score
        
        # 2. 结构完整性评分
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        structure_score = min(len(paragraphs) / 5, 1.0)  # 假设理想段落数为5
        scores['structure'] = structure_score
        
        # 3. 信息密度评分
        # 计算关键信息密度
        info_patterns = [
            (r'\d+(?:\.\d+)?%', 'percentage'),  # 百分比
            (r'\d+(?:\.\d+)?(?:万|亿|元)', 'amount'),  # 金额
            (r'\d{4}[-年]\d{1,2}[-月]\d{1,2}[日]?', 'date'),  # 日期
            (r'[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*', 'proper_noun'),  # 英文专有名词
            (r'[\u4e00-\u9fa5]{2,4}(?:公司|集团|企业)', 'org_name')  # 机构名
        ]
        
        info_counts = {}
        for pattern, info_type in info_patterns:
            info_counts[info_type] = len(re.findall(pattern, content))
        
        # 计算信息密度分数
        total_words = len(content)
        info_density = sum(info_counts.values()) / (total_words / 100)  # 每100字的信息点数
        info_score = min(info_density / 2, 1.0)  # 假设每100字2个信息点为理想值
        scores['info_density'] = info_score
        
        # 4. 语言规范性评分
        # 检查标点符号使用
        punctuation_errors = len(re.findall(r'[，。！？]{2,}', content))  # 连续标点
        grammar_score = max(0, 1 - (punctuation_errors / 100))
        scores['grammar'] = grammar_score
        
        # 5. 格式规范性评分
        format_issues = [
            len(re.findall(r'\n{3,}', content)),  # 过多空行
            len(re.findall(r'[ \t]+$', content, re.M)),  # 行尾空格
            len(re.findall(r'^\s+', content, re.M))  # 不规范缩进
        ]
        format_score = max(0, 1 - sum(format_issues) / 100)
        scores['format'] = format_score
        
        # 计算加权总分
        weights = {
            'uniqueness': 0.25,
            'length': 0.15,
            'structure': 0.20,
            'info_density': 0.20,
            'grammar': 0.10,
            'format': 0.10
        }
        
        final_score = sum(score * weights[metric] for metric, score in scores.items())
        
        # 返回总分和详细评分
        return final_score, {
            'scores': scores,
            'info_counts': info_counts,
            'weights': weights,
            'final_score': final_score
        }
    
    def check_content_integrity(self, original_content: str, deduped_content: str) -> Tuple[bool, Dict]:
        """增强的内容完整性检查"""
        if not self.config.ENABLE_INTEGRITY_CHECK:
            return True, {'status': 'disabled'}
        
        original_length = len(original_content)
        deduped_length = len(deduped_content)
        
        # 1. 基础完整性检查
        # 检查内容保留比例
        retention_ratio = deduped_length / original_length if original_length > 0 else 0
        if retention_ratio < self.config.MIN_CONTENT_RETENTION_RATIO:
            return False, {
                'status': 'failed',
                'reason': 'content_retention_too_low',
                'retention_ratio': retention_ratio,
                'min_required': self.config.MIN_CONTENT_RETENTION_RATIO
            }
        
        # 2. 关键信息保护检查
        # 提取并检查关键信息（如日期、数字、专有名词等）
        original_dates = re.findall(r'\d{4}[-年]\d{1,2}[-月]\d{1,2}[日]?', original_content)
        deduped_dates = re.findall(r'\d{4}[-年]\d{1,2}[-月]\d{1,2}[日]?', deduped_content)
        if len(original_dates) > len(deduped_dates):
            return False, {
                'status': 'failed',
                'reason': 'critical_dates_lost',
                'missing_dates': set(original_dates) - set(deduped_dates)
            }
            
        # 3. 数值信息保护
        original_numbers = re.findall(r'(?<!\d)[1-9](?:\d{0,2}(?:,\d{3})*|\d*)(?:\.\d+)?(?!\d)(?:\s*[万亿元%])?', original_content)
        deduped_numbers = re.findall(r'(?<!\d)[1-9](?:\d{0,2}(?:,\d{3})*|\d*)(?:\.\d+)?(?!\d)(?:\s*[万亿元%])?', deduped_content)
        if len(original_numbers) > len(deduped_numbers):
            return False, {
                'status': 'failed',
                'reason': 'critical_numbers_lost',
                'missing_numbers': set(original_numbers) - set(deduped_numbers)
            }
            
        # 4. 专有名词保护
        name_patterns = [
            r'[（(](.*?)[)）]',  # 括号内的内容
            r'《(.*?)》',        # 书名号内的内容
            r'[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*', # 英文专有名词
            r'[\u4e00-\u9fa5]{2,4}(?:公司|集团|企业|银行|中心|研究院)'  # 中文机构名
        ]
        
        for pattern in name_patterns:
            original_names = re.findall(pattern, original_content)
            deduped_names = re.findall(pattern, deduped_content)
            if len(original_names) > len(deduped_names):
                return False, {
                    'status': 'failed',
                    'reason': 'entity_names_lost',
                    'missing_names': set(original_names) - set(deduped_names)
                }
                
        # 5. 段落结构保护
        if self.config.ENABLE_STRUCTURE_PRESERVATION:
            original_paragraphs = [p.strip() for p in original_content.split('\n\n') if p.strip()]
            deduped_paragraphs = [p.strip() for p in deduped_content.split('\n\n') if p.strip()]
            
            # 检查段落减少是否过多
            if len(original_paragraphs) > 0 and len(deduped_paragraphs) / len(original_paragraphs) < 0.7:
                return False, {
                    'status': 'failed',
                    'reason': 'structure_damaged',
                    'original_paragraphs': len(original_paragraphs),
                    'deduped_paragraphs': len(deduped_paragraphs)
                }
        
        # 6. 语义连贯性检查
        if self.config.ENABLE_SEMANTIC_PRESERVATION:
            # 将文本分割成句子
            original_sentences = [s.strip() for s in re.split(r'[。！？]', original_content) if s.strip()]
            deduped_sentences = [s.strip() for s in re.split(r'[。！？]', deduped_content) if s.strip()]
            
            # 检查关键连接词的保留
            connection_words = ['因此', '所以', '但是', '然而', '此外', '另外', '总之', '综上']
            for word in connection_words:
                original_count = sum(1 for s in original_sentences if word in s)
                deduped_count = sum(1 for s in deduped_sentences if word in s)
                if original_count > deduped_count:
                    return False, {
                        'status': 'failed',
                        'reason': 'semantic_coherence_damaged',
                        'missing_connection': word
                    }
        
        # 7. 关键词保护 - 扩展并优化关键词检测
        if self.config.ENABLE_KEYWORD_PRESERVATION:
            key_patterns = [
                # 时间相关
                r'\d{4}年\d{1,2}月\d{1,2}日',  # 标准日期
                r'\d{4}-\d{1,2}-\d{1,2}',      # 横线日期
                r'[一二三四五六七八九十]+月',    # 中文月份
                r'[一二三四五六七八九十]+日',    # 中文日期
                r'上午|下午|晚上?\d{1,2}[时点]',  # 具体时间
                
                # 机构名称
                r'[^\s]{2,20}(?:集团|公司|企业|研究院|中心|部门|局|处|司|科|办公室)',
                r'[^\s]{2,10}(?:银行|证券|基金|保险)',
                
                # 数据指标
                r'\d+(?:\.\d+)?%',           # 百分比
                r'\d+(?:\.\d+)?(?:万|亿|兆)',  # 金额单位
                r'增长|下降|提高|降低|达到',      # 变化趋势
                
                # 业务关键词
                r'投资|建设|发展|项目|规划|战略',
                r'国资|国企|控股|改革|创新|转型',
                r'科技|研发|专利|技术|成果',
                
                # 特殊标记
                r'重要提示|特别说明|注意事项',
                r'供稿|编辑|审核|校对|终审'
            ]
            
            missing_keywords = []
            for pattern in key_patterns:
                original_matches = re.findall(pattern, original_content)
                deduped_matches = re.findall(pattern, deduped_content)
                
                # 如果原始内容有关键词，但去重后没有，标记为缺失
                if original_matches and not deduped_matches:
                    missing_keywords.append(pattern)
            
            if missing_keywords:
                return False, {
                    'status': 'failed',
                    'reason': 'missing_keywords',
                    'missing_keywords': missing_keywords
                }
        
        # 检查结构完整性
        if self.config.ENABLE_STRUCTURE_PRESERVATION:
            # 检查段落数量是否合理
            original_paragraphs = len([p for p in original_content.split('\n\n') if p.strip()])
            deduped_paragraphs = len([p for p in deduped_content.split('\n\n') if p.strip()])
            
            # 如果段落数量减少超过80%，可能有问题（更宽松的阈值）
            if original_paragraphs > 0 and deduped_paragraphs / original_paragraphs < 0.2:
                return False, {
                    'status': 'failed',
                    'reason': 'structure_damaged',
                    'original_paragraphs': original_paragraphs,
                    'deduped_paragraphs': deduped_paragraphs
                }
        
        return True, {
            'status': 'passed',
            'retention_ratio': retention_ratio,
            'original_length': original_length,
            'deduped_length': deduped_length
        }
    
    def remove_exact_duplicates(self, content: str) -> Tuple[str, Dict]:
        """移除精确重复的内容"""
        if not self.config.ENABLE_EXACT_DUPLICATE_REMOVAL:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        lines = content.split('\n')
        original_count = len(lines)
        
        # 移除空行和重复行
        seen_lines = set()
        unique_lines = []
        
        for line in lines:
            line = line.strip()
            if line and line not in seen_lines:
                unique_lines.append(line)
                seen_lines.add(line)
        
        deduped_content = '\n'.join(unique_lines)
        removed_count = original_count - len(unique_lines)
        removed_ratio = removed_count / original_count if original_count > 0 else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def dedup_short_texts(self, content: str) -> Tuple[str, Dict]:
        """去重短文本（如"供稿"、"往期回顾"等）- 只删除完全相同的重复"""
        if not self.config.ENABLE_SHORT_TEXT_DEDUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        lines = content.split('\n')
        original_count = len(lines)
        
        # 使用配置中的短文本模式
        short_text_patterns = self.config.SHORT_TEXT_PATTERNS
        
        filtered_lines = []
        seen_short_texts = set()
        
        for line in lines:
            line = line.strip()
            if not line:
                filtered_lines.append('')  # 保留空行
                continue
                
            # 检查是否为短文本
            is_short_text = False
            for pattern in short_text_patterns:
                if re.match(pattern, line):
                    is_short_text = True
                    break
            
            # 检查长度
            if len(line) <= self.config.SHORT_TEXT_MIN_LENGTH:
                is_short_text = True
            
            if is_short_text:
                # 只删除完全相同的短文本，保留第一次出现的
                if line not in seen_short_texts:
                    filtered_lines.append(line)
                    seen_short_texts.add(line)
                # 如果已经出现过，则跳过（删除重复）
            else:
                # 非短文本直接保留
                filtered_lines.append(line)
        
        deduped_content = '\n'.join(filtered_lines)
        removed_count = original_count - len(filtered_lines)
        removed_ratio = removed_count / original_count if original_count > 0 else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def dedup_exact_duplicates_only(self, content: str) -> Tuple[str, Dict]:
        """只删除完全相同的重复内容"""
        lines = content.split('\n')
        original_count = len(lines)
        
        # 只删除连续重复的行，保留第一次出现的
        unique_lines = []
        last_line = None
        consecutive_count = 0
        
        for line in lines:
            line_stripped = line.strip()
            if line_stripped:  # 非空行
                if line_stripped == last_line:
                    consecutive_count += 1
                    # 只删除连续重复超过2次的行
                    if consecutive_count <= 2:
                        unique_lines.append(line)
                else:
                    unique_lines.append(line)
                    last_line = line_stripped
                    consecutive_count = 1
            else:  # 空行直接保留
                unique_lines.append(line)
                last_line = None
                consecutive_count = 0
        
        deduped_content = '\n'.join(unique_lines)
        removed_count = original_count - len(unique_lines)
        removed_ratio = removed_count / original_count if original_count > 0 else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def remove_partial_duplicates(self, content: str) -> Tuple[str, Dict]:
        """部分重复移除函数，针对部分重复的内容"""
        if not self.config.ENABLE_PARTIAL_DUPLICATE_REMOVAL:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        paragraphs = content.split('\n\n')
        unique_paragraphs = []
        removed_count = 0
        
        for para in paragraphs:
            para = para.strip()
            if para:
                is_duplicate = False
                for existing_para in unique_paragraphs:
                    similarity = self.calculate_similarity(para, existing_para)
                    if similarity > self.config.SHORT_TEXT_DEDUP_THRESHOLD:
                        is_duplicate = True
                        break
                
                if not is_duplicate:
                    unique_paragraphs.append(para)
                else:
                    removed_count += 1
        
        deduped_content = '\n\n'.join(unique_paragraphs)
        removed_ratio = removed_count / len(paragraphs) if paragraphs else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def dedup_paragraphs(self, content: str) -> Tuple[str, Dict]:
        """段落级去重 - 只删除几乎完全相同的段落"""
        if not self.config.ENABLE_PARAGRAPH_DEDUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        paragraphs = content.split('\n\n')
        original_count = len(paragraphs)
        
        # 过滤空段落
        paragraphs = [p.strip() for p in paragraphs if p.strip()]
        
        # 段落去重 - 只删除几乎完全相同的段落
        seen_paragraphs = set()
        unique_paragraphs = []
        
        for paragraph in paragraphs:
            if len(paragraph) < self.config.MIN_PARAGRAPH_LENGTH:
                # 短段落直接保留
                unique_paragraphs.append(paragraph)
                continue
            
            # 检查是否与已有段落几乎完全相同（99%相似度）
            is_duplicate = False
            for seen_para in seen_paragraphs:
                similarity = self.calculate_similarity(paragraph, seen_para)
                if similarity >= self.config.PARAGRAPH_DEDUP_THRESHOLD:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_paragraphs.append(paragraph)
                seen_paragraphs.add(paragraph)
            else:
                # 如果是重复段落，但仍然保留一个实例
                unique_paragraphs.append(paragraph)
        
        deduped_content = '\n\n'.join(unique_paragraphs)
        removed_count = original_count - len(unique_paragraphs)
        removed_ratio = removed_count / original_count if original_count > 0 else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def dedup_sentences(self, content: str) -> Tuple[str, Dict]:
        """句子级去重 - 专门处理截断重复和部分重复"""
        if not self.config.ENABLE_SENTENCE_DEDUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        # 按句号分割句子
        sentences = re.split(r'[。！？]', content)
        original_count = len(sentences)
        
        # 过滤空句子
        sentences = [s.strip() for s in sentences if s.strip()]
        
        # 句子去重 - 处理截断重复和部分重复
        unique_sentences = []
        removed_count = 0
        
        for sentence in sentences:
            if len(sentence) < self.config.MIN_SENTENCE_LENGTH:
                # 短句子直接保留
                unique_sentences.append(sentence)
                continue
            
            # 保护来源信息，不删除包含"来源"的句子
            if '来源' in sentence:
                unique_sentences.append(sentence)
                continue
            
            is_duplicate = False
            for existing_sentence in unique_sentences:
                # 1. 完全相同的句子
                if sentence == existing_sentence:
                    is_duplicate = True
                    break
                
                # 2. 检查截断重复：一个句子是另一个句子的前缀或后缀
                if len(sentence) > 20 and len(existing_sentence) > 20:
                    # 检查包含关系（截断重复的典型特征）
                    if sentence in existing_sentence or existing_sentence in sentence:
                        is_duplicate = True
                        break
                    
                    # 检查前缀匹配（截断重复的典型特征）
                    min_len = min(len(sentence), len(existing_sentence))
                    if min_len > 30:  # 只检查较长的匹配
                        if sentence[:min_len] == existing_sentence[:min_len]:
                            is_duplicate = True
                            break
                
                # 3. 高相似度检查（针对轻微差异的重复）
                similarity = self.calculate_similarity(sentence, existing_sentence)
                if similarity >= self.config.SENTENCE_DEDUP_THRESHOLD:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_sentences.append(sentence)
            else:
                removed_count += 1
        
        deduped_content = '。'.join(unique_sentences) + '。'
        removed_ratio = removed_count / original_count if original_count > 0 else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def aggressive_cleanup(self, content: str) -> Tuple[str, Dict]:
        """激进清理（处理连续重复等）"""
        if not self.config.ENABLE_AGGRESSIVE_CLEANUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        lines = content.split('\n')
        original_count = len(lines)
        
        # 移除连续重复的行
        cleaned_lines = []
        consecutive_count = 0
        last_line = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            if line == last_line:
                consecutive_count += 1
                if consecutive_count <= self.config.MAX_CONSECUTIVE_DUPLICATES:
                    cleaned_lines.append(line)
            else:
                consecutive_count = 0
                cleaned_lines.append(line)
                last_line = line
        
        deduped_content = '\n'.join(cleaned_lines)
        removed_count = original_count - len(cleaned_lines)
        removed_ratio = removed_count / original_count if original_count > 0 else 0.0
        
        return deduped_content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def cleanup_format(self, content: str) -> Tuple[str, Dict]:
        """格式清理"""
        if not self.config.ENABLE_FORMAT_CLEANUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        original_length = len(content)
        
        # 移除多余的空白字符
        content = re.sub(r'\n{3,}', '\n\n', content)
        content = re.sub(r' +', ' ', content)
        content = content.strip()
        
        # 确保段落结构完整
        if self.config.PRESERVE_ORIGINAL_FORMAT:
            content = re.sub(r'([。！？])\s*', r'\1\n', content)
            content = re.sub(r'\n{3,}', '\n\n', content)
        
        cleaned_length = len(content)
        removed_ratio = (original_length - cleaned_length) / original_length if original_length > 0 else 0.0
        
        return content, {
            'removed_count': original_length - cleaned_length,
            'removed_ratio': removed_ratio
        }
    
    def extreme_dedup(self, content: str) -> Tuple[str, Dict]:
        """极端去重模式，针对大量重复内容"""
        if not self.config.ENABLE_EXTREME_DEDUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        original_length = len(content)
        
        # 1. 移除完全重复的段落块
        paragraphs = content.split('\n\n')
        seen_paragraphs = set()
        unique_paragraphs = []
        
        for para in paragraphs:
            para = para.strip()
            if para and para not in seen_paragraphs:
                unique_paragraphs.append(para)
                seen_paragraphs.add(para)
        
        content = '\n\n'.join(unique_paragraphs)
        
        # 2. 移除重复的行
        lines = content.split('\n')
        seen_lines = set()
        unique_lines = []
        
        for line in lines:
            line = line.strip()
            if line and line not in seen_lines:
                unique_lines.append(line)
                seen_lines.add(line)
        
        content = '\n'.join(unique_lines)
        
        # 3. 移除重复的句子
        sentences = re.split(r'[。！？]', content)
        seen_sentences = set()
        unique_sentences = []
        
        for sent in sentences:
            sent = sent.strip()
            if sent and len(sent) > 5 and sent not in seen_sentences:
                unique_sentences.append(sent)
                seen_sentences.add(sent)
        
        content = '。'.join(unique_sentences) + '。'
        
        removed_count = original_length - len(content)
        removed_ratio = removed_count / original_length if original_length > 0 else 0.0
        
        return content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def extreme_dedup(self, content: str) -> Tuple[str, Dict]:
        """极端去重模式，针对大量重复内容"""
        if not self.config.ENABLE_EXTREME_DEDUP:
            return content, {'removed_count': 0, 'removed_ratio': 0.0}
        
        original_length = len(content)
        
        # 1. 移除完全重复的段落块
        paragraphs = content.split('\n\n')
        seen_paragraphs = set()
        unique_paragraphs = []
        
        for para in paragraphs:
            para = para.strip()
            if para and para not in seen_paragraphs:
                unique_paragraphs.append(para)
                seen_paragraphs.add(para)
        
        content = '\n\n'.join(unique_paragraphs)
        
        # 2. 移除重复的行
        lines = content.split('\n')
        seen_lines = set()
        unique_lines = []
        
        for line in lines:
            line = line.strip()
            if line and line not in seen_lines:
                unique_lines.append(line)
                seen_lines.add(line)
        
        content = '\n'.join(unique_lines)
        
        # 3. 移除重复的句子
        sentences = re.split(r'[。！？]', content)
        seen_sentences = set()
        unique_sentences = []
        
        for sent in sentences:
            sent = sent.strip()
            if sent and len(sent) > 5 and sent not in seen_sentences:
                unique_sentences.append(sent)
                seen_sentences.add(sent)
        
        content = '。'.join(unique_sentences) + '。'
        
        removed_count = original_length - len(content)
        removed_ratio = removed_count / original_length if original_length > 0 else 0.0
        
        return content, {
            'removed_count': removed_count,
            'removed_ratio': removed_ratio
        }
    
    def enhanced_content_dedup(self, content: str) -> Tuple[str, Dict]:
        """增强内容去重（多级去重）- 确保数据完整性，处理截断重复"""
        if not self.config.ENABLE_CONTENT_DEDUP:
            return content, {'total_removed': 0, 'total_ratio': 0.0, 'steps': {}}
        
        original_length = len(content)
        total_removed = 0
        steps_report = {}
        
        # 1. 格式清理
        content, step_report = self.cleanup_format(content)
        steps_report['format_cleanup'] = step_report
        total_removed += step_report['removed_count']
        
        # 2. 精确重复移除（只删除完全相同的行）
        content, step_report = self.dedup_exact_duplicates_only(content)
        steps_report['exact_duplicates'] = step_report
        total_removed += step_report['removed_count']
        
        # 3. 短文本去重（只删除完全相同的短文本）
        content, step_report = self.dedup_short_texts(content)
        steps_report['short_texts'] = step_report
        total_removed += step_report['removed_count']
        
        # 4. 部分重复移除（处理截断重复）
        if self.config.ENABLE_PARTIAL_DUPLICATE_REMOVAL:
            content, step_report = self.remove_partial_duplicates(content)
            steps_report['partial_duplicates'] = step_report
            total_removed += step_report['removed_count']
        
        # 5. 段落去重（只删除几乎完全相同的段落）
        if self.config.ENABLE_PARAGRAPH_DEDUP:
            content, step_report = self.dedup_paragraphs(content)
            steps_report['paragraphs'] = step_report
            total_removed += step_report['removed_count']
        
        # 6. 句子去重（处理截断重复和部分重复）
        if self.config.ENABLE_SENTENCE_DEDUP:
            content, step_report = self.dedup_sentences(content)
            steps_report['sentences'] = step_report
            total_removed += step_report['removed_count']
        
        # 7. 最终格式清理
        content, step_report = self.cleanup_format(content)
        steps_report['final_cleanup'] = step_report
        total_removed += step_report['removed_count']
        
        total_ratio = total_removed / original_length if original_length > 0 else 0.0
        
        return content, {
            'total_removed': total_removed,
            'total_ratio': total_ratio,
            'steps': steps_report
        }
    
    def process_json_file(self, file_path: str) -> Dict:
        """处理单个JSON文件"""
        try:
            # 检查文件大小
            file_size = os.path.getsize(file_path) / (1024 * 1024)  # MB
            if file_size > self.config.MAX_FILE_SIZE_MB:
                logger.warning(f"文件过大，跳过: {file_path} ({file_size:.2f}MB)")
                return {'status': 'skipped', 'reason': 'file_too_large', 'size_mb': file_size}
            
            # 读取文件
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 检查是否为文章数据
            if not isinstance(data, dict) or 'content' not in data:
                logger.warning(f"不是有效的文章数据文件: {file_path}")
                return {'status': 'skipped', 'reason': 'invalid_article_format'}
            
            original_content = data.get('content', '')
            if not original_content:
                logger.warning(f"文章内容为空: {file_path}")
                return {'status': 'skipped', 'reason': 'empty_content'}
            
            # 备份原始文件
            if self.config.BACKUP_ORIGINAL_FILES:
                self.backup_file(file_path)
            
            # 执行去重
            deduped_content, dedup_report = self.enhanced_content_dedup(original_content)
            
            # 检查内容完整性
            integrity_ok, integrity_report = self.check_content_integrity(original_content, deduped_content)
            if not integrity_ok:
                logger.warning(f"内容完整性检查失败，跳过: {file_path} (原因: {integrity_report['reason']})")
                return {'status': 'skipped', 'reason': 'integrity_check_failed', 'integrity_report': integrity_report}
            
            # 检查去重效果
            if len(deduped_content) < self.config.MIN_CONTENT_LENGTH:
                logger.warning(f"去重后内容过短，跳过: {file_path}")
                return {'status': 'skipped', 'reason': 'content_too_short_after_dedup'}
            
            # 计算质量分数
            quality_score = self.calculate_content_quality(deduped_content)
            if quality_score < self.config.MIN_QUALITY_SCORE:
                logger.warning(f"去重后质量分数过低，跳过: {file_path}")
                return {'status': 'skipped', 'reason': 'low_quality_after_dedup', 'quality_score': quality_score}
            
            # 更新数据
            data['content'] = deduped_content
            data['dedup_info'] = {
                'dedup_timestamp': datetime.now().isoformat(),
                'original_length': len(original_content),
                'deduped_length': len(deduped_content),
                'removed_ratio': dedup_report['total_ratio'],
                'quality_score': quality_score,
                'integrity_check': integrity_report,
                'dedup_report': dedup_report
            }
            
            # 写回文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return {
                'status': 'success',
                'original_length': len(original_content),
                'deduped_length': len(deduped_content),
                'removed_ratio': dedup_report['total_ratio'],
                'quality_score': quality_score,
                'integrity_check': integrity_report,
                'dedup_report': dedup_report
            }
            
        except Exception as e:
            logger.error(f"处理文件失败 {file_path}: {str(e)}")
            return {'status': 'error', 'error': str(e)}
    
    def backup_file(self, file_path: str):
        """备份文件"""
        try:
            backup_dir = Path(self.config.BACKUP_DIR)
            backup_dir.mkdir(exist_ok=True)
            
            # 创建相对路径的备份目录结构
            relative_path = Path(file_path).relative_to(Path.cwd())
            backup_path = backup_dir / relative_path
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 复制文件
            import shutil
            shutil.copy2(file_path, backup_path)
            logger.info(f"已备份文件: {file_path} -> {backup_path}")
            
        except Exception as e:
            logger.error(f"备份文件失败 {file_path}: {str(e)}")
    
    def process_directory(self, directory: str):
        """处理目录中的所有文件"""
        directory_path = Path(directory)
        if not directory_path.exists():
            logger.error(f"目录不存在: {directory}")
            return
        
        # 收集所有需要处理的文件
        files_to_process = []
        for ext in self.config.FILE_EXTENSIONS:
            if self.config.PROCESS_SUBDIRECTORIES:
                files_to_process.extend(directory_path.rglob(f"*{ext}"))
            else:
                files_to_process.extend(directory_path.glob(f"*{ext}"))
        
        self.stats['total_files'] = len(files_to_process)
        logger.info(f"找到 {len(files_to_process)} 个文件需要处理")
        
        # 处理文件
        for file_path in files_to_process:
            logger.info(f"处理文件: {file_path}")
            
            result = self.process_json_file(str(file_path))
            
            if result['status'] == 'success':
                self.stats['processed_files'] += 1
                self.stats['total_content_length_before'] += result['original_length']
                self.stats['total_content_length_after'] += result['deduped_length']
                self.dedup_report.append({
                    'file': str(file_path),
                    'result': result
                })
                logger.info(f"成功处理: {file_path} (去重比例: {result['removed_ratio']:.2%})")
                
            elif result['status'] == 'skipped':
                self.stats['skipped_files'] += 1
                logger.info(f"跳过文件: {file_path} (原因: {result['reason']})")
                
            else:  # error
                self.stats['error_files'] += 1
                logger.error(f"处理失败: {file_path} (错误: {result['error']})")
        
        # 计算统计信息
        if self.stats['total_content_length_before'] > 0:
            self.stats['dedup_ratio'] = (
                self.stats['total_content_length_before'] - self.stats['total_content_length_after']
            ) / self.stats['total_content_length_before']
    
    def save_dedup_report(self, output_file: str = "dedup_report.json"):
        """保存去重报告"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'config': {
                'content_dedup_mode': self.config.CONTENT_DEDUP_MODE,
                'smart_dedup_threshold': self.config.SMART_DEDUP_THRESHOLD,
                'enable_paragraph_dedup': self.config.ENABLE_PARAGRAPH_DEDUP,
                'enable_sentence_dedup': self.config.ENABLE_SENTENCE_DEDUP,
                'enable_aggressive_cleanup': self.config.ENABLE_AGGRESSIVE_CLEANUP,
                'enable_extreme_dedup': self.config.ENABLE_EXTREME_DEDUP
            },
            'stats': self.stats,
            'detailed_report': self.dedup_report
        }
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        logger.info(f"去重报告已保存: {output_file}")
    
    def print_summary(self):
        """打印处理摘要"""
        print("\n" + "="*60)
        print("本地文件去重处理摘要")
        print("="*60)
        print(f"总文件数: {self.stats['total_files']}")
        print(f"成功处理: {self.stats['processed_files']}")
        print(f"跳过文件: {self.stats['skipped_files']}")
        print(f"错误文件: {self.stats['error_files']}")
        print(f"总去重比例: {self.stats['dedup_ratio']:.2%}")
        print(f"原始内容长度: {self.stats['total_content_length_before']:,} 字符")
        print(f"去重后长度: {self.stats['total_content_length_after']:,} 字符")
        print(f"减少字符数: {self.stats['total_content_length_before'] - self.stats['total_content_length_after']:,} 字符")
        print("="*60)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='本地文件智能去重工具')
    parser.add_argument('directory', help='要处理的目录路径')
    parser.add_argument('--mode', choices=['smart', 'strict', 'safe'], default='smart',
                       help='去重模式 (默认: smart)')
    parser.add_argument('--backup', action='store_true', default=True,
                       help='是否备份原始文件 (默认: True)')
    parser.add_argument('--no-backup', dest='backup', action='store_false',
                       help='不备份原始文件')
    parser.add_argument('--subdirs', action='store_true', default=True,
                       help='是否处理子目录 (默认: True)')
    parser.add_argument('--no-subdirs', dest='subdirs', action='store_false',
                       help='不处理子目录')
    parser.add_argument('--report', default='dedup_report.json',
                       help='去重报告文件名 (默认: dedup_report.json)')
    
    args = parser.parse_args()
    
    # 创建配置
    config = DedupConfig()
    config.CONTENT_DEDUP_MODE = args.mode
    config.BACKUP_ORIGINAL_FILES = args.backup
    config.PROCESS_SUBDIRECTORIES = args.subdirs
    
    # 创建去重器
    deduplicator = LocalFileDeduplicator(config)
    
    # 开始处理
    logger.info(f"开始处理目录: {args.directory}")
    logger.info(f"去重模式: {config.CONTENT_DEDUP_MODE}")
    logger.info(f"备份原始文件: {config.BACKUP_ORIGINAL_FILES}")
    logger.info(f"处理子目录: {config.PROCESS_SUBDIRECTORIES}")
    
    try:
        deduplicator.process_directory(args.directory)
        deduplicator.save_dedup_report(args.report)
        deduplicator.print_summary()
        
        logger.info("去重处理完成！")
        
    except KeyboardInterrupt:
        logger.info("用户中断处理")
    except Exception as e:
        logger.error(f"处理过程中发生错误: {str(e)}")
        raise

if __name__ == "__main__":
    main() 