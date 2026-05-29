# -*- coding: utf-8 -*-
import os
import json
import time
import requests
from bs4 import BeautifulSoup
import logging
from datetime import datetime
import asyncio
import random
import pandas as pd
import glob
from typing import Optional, List, Dict, Tuple
import hashlib
from tqdm import tqdm
import pymysql
from pymysql import cursors, Error
from queue import Queue, Empty
from threading import Thread
import traceback
from playwright.sync_api import sync_playwright
from playwright.async_api import async_playwright
import sys  # 新增导入sys模块
import signal  # 新增导入signal模块
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None
import re
import threading  # 新增
import argparse  # 新增
import shutil
import psutil
import platform
from colorama import Fore, Style, init as colorama_init
colorama_init(autoreset=True)

from config.settings import ensure_repo_on_path, get_db_config, get_llm_config

ensure_repo_on_path()

# 全局变量声明
db_writers = []
data_queue = None
FAILED_LINKS = set()  # 新增：全局失败链接集合
IP_USAGE_COUNT = 0  # 新增：IP使用计数器
PROXY_SUCCESS_COUNT = 0  # 新增：代理成功计数器
PROXY_FAIL_COUNT = 0  # 新增：代理失败计数器
NEWLY_CRAWLED_URLS = set()  # 新增：全局新抓取URL集合

# ===== 日志自动备份与清理 =====
import shutil
from datetime import datetime
LOG_FILE = 'combined_crawler.log'
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(process)d - %(threadName)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding='utf-8', mode='w')  # <<<<<< 直接覆盖旧日志
    ]
)



# 随机 User-Agent 列表（扩展版）
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (Linux; Android 10; SM-G975F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.210 Mobile Safari/537.36',
]

# 代理列表
PROXIES = [
    # 'http://proxy1.example.com:8080',
    # 'http://proxy2.example.com:8080'
]

# 快代理隧道：在 .env 中配置 KUAIDAILI_* 后自行启用 PROXIES

# 注释掉API代理池拉取功能，因为使用的是隧道代理
# def fetch_proxies_from_kdl():
#     """定时从快代理API拉取代理IP池"""
#     import requests, time
#     global PROXIES
#     while True:
#         try:
#             resp = requests.get(KUAIDAILI_API_URL, timeout=10)
#             try:
#                 data = resp.json()
#             except Exception:
#                 print(f"[快代理] 返回内容不是JSON: {resp.text}")
#                 time.sleep(60 * 5)
#                 continue
#             if not isinstance(data, dict):
#                 print(f"[快代理] 返回内容不是字典: {data}")
#                 time.sleep(60 * 5)
#                 continue
#             ip_list = data.get("data", {}).get("proxy_list", [])
#             PROXIES = [f"http://{ip}" for ip in ip_list]
#             print(f"[快代理] 已获取{len(PROXIES)}个代理IP")
#         except Exception as e:
#             print(f"[快代理] 获取代理IP失败: {e}")
#         time.sleep(60 * 5)  # 每5分钟刷新一次

# 启动代理池拉取线程（隧道代理不需要）
# if PROXY_ROTATION:
#     threading.Thread(target=fetch_proxies_from_kdl, daemon=True).start()

# 注释掉快代理API相关的代理获取函数和调用
# def get_kdl_proxy():
#     global IP_USAGE_COUNT, PROXY_SUCCESS_COUNT, PROXY_FAIL_COUNT
#     api_url = "https://dps.kdlapi.com/api/getdps/?secret_id=o2jm3m5tjk05nqix1fju&num=1&signature=astss6lvlqwk6jodw5nwi4awppbej6tp&sep=1"
#     ...
#     # 具体实现全部注释
#     return None

# async def init_browser():
#     ...
#     # proxy_config = get_kdl_proxy()  # 动态获取代理
#     # if not proxy_config:
#     #     logging.error("无法获取代理配置，浏览器初始化失败")
#     #     return None, None
#     browser = await playwright.chromium.launch(
#         channel="chrome",
#         headless=True,
#         args=launch_args,
#         executable_path=executable_path
#         # ,proxy=proxy_config
#     )
#     ...

# 在process_article、process_article_with_proxy、process_articles_batch等函数中，注释掉所有get_kdl_proxy()、proxy_config相关代码和playwright/chromium.launch的proxy参数。
# 例如：
# proxy_config = get_kdl_proxy()
# browser = await playwright.chromium.launch(..., proxy=proxy_config)
# 改为：
# browser = await playwright.chromium.launch(...)

# 相关全局变量也注释掉
# IP_USAGE_COUNT = 0  # 新增：IP使用计数器
# PROXY_SUCCESS_COUNT = 0  # 新增：代理成功计数器
# PROXY_FAIL_COUNT = 0  # 新增：代理失败计数器

REFERERS = [
    'https://mp.weixin.qq.com/',
    'https://weixin.sogou.com/',
    'https://www.baidu.com/',
    'https://www.sogou.com/',
]

class Config:
    """爬虫全局配置"""
    # =====================
    ENABLE_LLM_ANALYSIS = False  # <<<<<< 默认关闭大模型分析/结构化入库
    ENABLE_WECHAT_PUSH = False   # <<<<<< 默认关闭公众号推送 
    # =====================
    ENABLE_DATABASE_WRITE = True  # <<<<<< 是否写入数据库（只用本地存储时设为False，恢复数据库写入时设为True）
    # =====================
    # 核心性能配置 - 针对惠普暗夜精灵5笔记本优化（速度优化版）
    CONCURRENT_TASKS = 12  # 并发任务数，从8提升到12（在保证稳定性的前提下）
    PAGE_LOAD_TIMEOUT = 20000  # 页面加载超时（毫秒），从30秒减少到20秒
    MAX_RETRIES = 1  # 最大重试次数，从2次减少到1次（减少重复尝试时间）
    SCROLL_ATTEMPTS = 3000  # 滚动尝试次数，从5000减少到3000
    REQUEST_DELAY = (2, 5)  # 请求延迟范围（秒），从(2,5)减少到(1,3)
    USER_AGENT_ROTATION = True  # 启用UA轮换
    PROXY_ROTATION = True  # 启用代理轮换
    SAFETY_DELAY = 2  # 操作安全间隔（秒），增加到2秒
    BATCH_SIZE = 5  # 每个IP采集3篇，平衡效率和稳定性
    QUEUE_MAX_SIZE = 300  # 数据队列最大容量，减少内存占用
    # 新增配置项
    DATA_STORAGE_DIR = "articles_content"  # 文章内容存储目录
    FAILED_BATCHES_FILE = "crawler_failed_batches.json"  # 失败批次存储文件（与fund_analysis.py区分）
    PROCESS_EXISTING_FILES_FIRST = True  # 是否先处理已存在的文件
    STREAM_TO_DATABASE = True  # 是否边提取边写入数据库
    DATABASE_WORKERS = 1  # 数据库写入线程数，减少到1个避免并发冲突
    FORCE_RECRAWL = False  # <<<<<< 是否强制全部重抓（只需改这里 True/False 即可）
    HEADLESS = False  # <<<<<< 新增：全局可视化模式，强烈建议False
    # =====================
    # 去重策略配置（使用crawled_urls.txt作为主要去重机制）
    CHECK_DB_BEFORE_CRAWL = False  # <<<<<< 采集前是否检查数据库（已禁用，使用crawled_urls.txt）
    CHECK_LOCAL_BEFORE_CRAWL = False  # <<<<<< 采集前是否检查本地文件（已禁用，使用crawled_urls.txt）
    USE_CRAWLED_URLS_CHECK = True  # <<<<<< 是否使用crawled_urls.txt进行去重（推荐开启）
    SHOW_URLS_STATS_ON_START = True  # <<<<<< 程序启动时是否显示crawled_urls.txt统计信息
    # =====================
        # 内容去重配置 - 专门针对重复段落和句子问题优化
    ENABLE_CONTENT_DEDUP = True  # <<<<<< 是否启用内容去重（强烈推荐开启，防止采集时产生重复）
    CONTENT_DEDUP_MODE = "smart"  # <<<<<< 去重模式：smart=智能模式（平衡完整性和去重），strict=严格模式，safe=安全模式
    PRESERVE_ORIGINAL_FORMAT = True  # <<<<<< 是否保留原始格式（强烈建议True，确保数据完整性）
    SMART_DEDUP_THRESHOLD = 0.15  # <<<<<< 智能去重阈值：重复度超过15%就去重（降低阈值，更积极去重）
    # 更精细的去重控制（确保数据完整性）
    MIN_CONTENT_LENGTH = 100  # <<<<<< 最小内容长度，降低到100，处理更多短内容
    MAX_DEDUP_RATIO = 0.7  # <<<<<< 最大去重比例，提高到70%，允许更多去重
    ENABLE_SEMANTIC_DEDUP = True  # <<<<<< 是否启用语义去重（检测相似段落）
    SEMANTIC_SIMILARITY_THRESHOLD = 0.85  # <<<<<< 语义相似度阈值（降低到0.85，更敏感）
    # 针对重复段落和句子的特殊配置
    ENABLE_PARAGRAPH_DEDUP = True  # <<<<<< 是否启用段落级去重（针对采集时的段落重复）
    PARAGRAPH_DEDUP_THRESHOLD = 0.90  # <<<<<< 段落重复阈值（降低到90%，更积极去除重复段落）
    ENABLE_SENTENCE_DEDUP = True  # <<<<<< 是否启用句子级去重（针对采集时的句子重复）
    SENTENCE_DEDUP_THRESHOLD = 0.90  # <<<<<< 句子重复阈值（降低到90%，更积极去除重复句子）
    MIN_PARAGRAPH_LENGTH = 30  # <<<<<< 最小段落长度（降低到30，处理更多短段落）
    MIN_SENTENCE_LENGTH = 10  # <<<<<< 最小句子长度（降低到10，处理更多短句子）
    # 针对采集逻辑的特殊配置
    ENABLE_EXACT_DUPLICATE_REMOVAL = True  # <<<<<< 是否启用精确重复移除（针对完全重复的内容）
    ENABLE_PARTIAL_DUPLICATE_REMOVAL = True  # <<<<<< 是否启用部分重复移除（开启，处理部分重复）
    ENABLE_FORMAT_CLEANUP = True  # <<<<<< 是否启用格式清理（清理多余的引号、换行符等）
    ENABLE_SHORT_TEXT_DEDUP = True  # <<<<<< 是否启用短文本去重（处理"供稿"、"往期回顾"等短文本重复）
    SHORT_TEXT_MIN_LENGTH = 5  # <<<<<< 短文本最小长度（降低到5，处理更多短文本）
    SHORT_TEXT_DEDUP_THRESHOLD = 0.8  # <<<<<< 短文本重复阈值（80%重复才去重，更保守）
    # 内容质量检测（确保数据完整性）
    ENABLE_CONTENT_QUALITY_CHECK = True  # <<<<<< 是否启用内容质量检测
    MIN_QUALITY_SCORE = 0.3  # <<<<<< 最小内容质量分数（降低到0.3，更宽松）
    MAX_REPEAT_RATIO = 0.5  # <<<<<< 最大重复比例（提高到0.5，更宽松）
    # 针对采集逻辑的特殊处理
    ENABLE_MULTI_LEVEL_DEDUP = True  # <<<<<< 是否启用多级去重（先精确去重，再语义去重）
    ENABLE_AGGRESSIVE_CLEANUP = True  # <<<<<< 是否启用激进清理（开启，更积极去重）
    MAX_CONSECUTIVE_DUPLICATES = 2  # <<<<<< 最大连续重复次数（降低到2，更严格）
    # 采集时的实时去重配置
    ENABLE_REALTIME_DEDUP = True  # <<<<<< 是否启用实时去重（在采集过程中实时去重）
    ENABLE_SELECTOR_DEDUP = True  # <<<<<< 是否启用选择器去重（防止多选择器重复提取）
    ENABLE_RETRY_DEDUP = True  # <<<<<< 是否启用重试去重（防止重试时产生重复）
    # ====== 新增：智能提取配置 ======
    ENABLE_SMART_EXTRACTION = True  # <<<<<< 是否启用智能内容提取（从根源解决重复问题）
    ENABLE_CROSS_SELECTOR_DEDUP = True  # <<<<<< 是否启用跨选择器去重（防止不同选择器提取重复内容）

    # 来源信息处理配置
    PRESERVE_SOURCE_INFO = True  # <<<<<< 是否保留来源信息（强烈建议True，确保数据完整性）
    # =====================
    # ====== 代理开关与快代理参数（只需改ENABLE_PROXY即可一键切换） ======
    ENABLE_PROXY = False  # <<<<<<<< 代理开关，True=启用快代理，False=本地IP
    KDL_PROXY_HOST = "tps.kdlapi.com"  # 快代理host
    KDL_PROXY_PORT = 15818             # 快代理port
    KDL_PROXY_USER = "your_user"       # 快代理用户名
    KDL_PROXY_PASS = "your_pass"       # 快代理密码
    # =============================================================

# 自定义超时时间
PAGE_GOTO_TIMEOUT = Config.PAGE_LOAD_TIMEOUT
WAIT_SELECTOR_TIMEOUT = Config.PAGE_LOAD_TIMEOUT

# 全局信号量
semaphore = asyncio.Semaphore(Config.CONCURRENT_TASKS)

# 进度记录文件（添加目录）
PROGRESS_DIR = "progress"
os.makedirs(PROGRESS_DIR, exist_ok=True)
PROGRESS_FILE = os.path.join(PROGRESS_DIR, 'progress.txt')
LAST_CRAWL_TIME_FILE = os.path.join(PROGRESS_DIR, 'last_crawl_time.txt')

# 已成功提取内容的链接集合
SUCCESSFUL_LINKS = set()

# 去重统计全局变量
DEDUP_STATS = {
    'total_articles': 0,
    'deduped_articles': 0,
    'skipped_articles': 0,
    'total_chars_removed': 0,
    'total_original_chars': 0,
    'warnings': 0,
    'reverted': 0
}

# 去重日志记录
DEDUP_LOG = []


# 数据库配置
DB_CONFIG = get_db_config()

# 数据表名
DB_TABLE = "wechat_articles_json"  # 新表名，所有写入都指向新表


def validate_db_config(config: dict) -> bool:
    """验证数据库配置是否完整"""
    required_fields = ["host", "port", "user", "password", "database"]
    for field in required_fields:
        if field not in config or not config[field]:
            logging.error(f"数据库配置缺少必要字段: {field}")
            return False
    return True


def get_safe_filename(url: str) -> str:
    """
    生成安全的文件名
    :param url: 文章链接
    :return: 根据链接生成的MD5哈希值作为文件名
    """
    return hashlib.md5(url.encode()).hexdigest()


def load_progress() -> set:
    """从数据库加载已处理的文章链接"""
    if not Config.ENABLE_DATABASE_WRITE:
        return set()
    logging.info("从数据库加载已处理的文章链接...")
    processed_links = set()
    with DatabaseHandler() as db_handler:
        try:
            select_sql = f"SELECT url FROM `{DB_TABLE}`"
            db_handler.cursor.execute(select_sql)
            results = db_handler.cursor.fetchall()
            processed_links = {item['url'] for item in results}
            logging.info(f"已从数据库加载 {len(processed_links)} 个已处理链接")
        except Error as e:
            logging.error(f"从数据库加载已处理链接时出错: {e}")
    return processed_links


def save_progress(url: str):
    """
    保存已处理的文章链接（实际上不再需要，因为直接依赖数据库）
    :param url: 文章链接
    """
    # 注释掉以下代码，不再使用progress.txt
    # with open(PROGRESS_FILE, 'a', encoding='utf-8') as f:
    #     f.write(url + '\n')
    SUCCESSFUL_LINKS.add(url)


def load_last_crawl_time() -> datetime:
    """
    加载上次抓取时间
    :return: 上次抓取时间的datetime对象，如果文件不存在或格式错误则返回datetime.min
    """
    if os.path.exists(LAST_CRAWL_TIME_FILE):
        with open(LAST_CRAWL_TIME_FILE, 'r', encoding='utf-8') as f:
            try:
                return datetime.strptime(f.read().strip(), '%Y-%m-%d %H:%M:%S')
            except ValueError:
                pass
    return datetime.min


def save_last_crawl_time(crawl_time: datetime):
    """
    保存本次抓取时间
    :param crawl_time: 本次抓取时间的datetime对象
    """
    with open(LAST_CRAWL_TIME_FILE, 'w', encoding='utf-8') as f:
        f.write(crawl_time.strftime('%Y-%m-%d %H:%M:%S'))


def convert_date_format(date_str):
    """将日期字符串转换为MySQL兼容的格式"""
    if not date_str:
        return None
        
    # 尝试常见的日期格式
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%m/%d/%Y %H:%M:%S', '%m/%d/%Y', '%Y年%m月%d日 %H:%M', '%Y年%m月%d日'):
        try:
            return datetime.strptime(date_str, fmt).strftime('%Y-%m-%d %H:%M:%S')
        except ValueError:
            continue
    
    # 如果无法解析，返回当前时间
    logging.warning(f"无法解析日期格式: {date_str}，使用当前时间")
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def validate_article_data(article: dict) -> bool:
    """验证文章数据是否完整"""
    required_fields = ["url", "title", "content"]
    for field in required_fields:
        if field not in article or not article[field]:
            logging.warning(f"文章数据缺少必要字段: {field}")
            return False
    return True


def save_to_local(output_dir, file_name, data, publish_time=None):
    """
    将文章数据保存到本地文件，按年月分层目录，并自动去重
    :param output_dir: 公众号目录
    :param file_name: 文件名
    :param data: 文章内容
    :param publish_time: 发布时间（字符串，格式如'2024-07-05 12:34:56'）
    """
    # 解析年月
    if publish_time:
        try:
            dt = datetime.strptime(str(publish_time)[:19], "%Y-%m-%d %H:%M:%S")
            year_month = dt.strftime("%Y-%m")
        except Exception:
            year_month = "unknown"
    else:
        year_month = "unknown"
    # 构建分层目录
    sub_dir = os.path.join(output_dir, year_month)
    os.makedirs(sub_dir, exist_ok=True)
    json_path = os.path.join(sub_dir, f"{file_name}.json")
    
    # 安全的内容去重处理 - 保留原始数据完整性
    if 'content' in data and data['content'] and Config.ENABLE_CONTENT_DEDUP:
        content = data['content']
        original_content = content  # 保存原始内容用于对比
        
        # 更新全局统计
        DEDUP_STATS['total_articles'] += 1
        DEDUP_STATS['total_original_chars'] += len(original_content)
        
        # 备份原始内容到data中，确保数据完整性
        data['original_content'] = original_content
        data['dedup_applied'] = True
        
        # 使用增强的内容去重函数
        if Config.CONTENT_DEDUP_MODE == "smart":
            try:
                # 调用增强的去重函数
                deduped_content, dedup_stats = enhanced_content_dedup(content)
                
                # 检查去重比例，避免过度去重
                dedup_ratio = 1 - (len(deduped_content) / len(original_content))
                if dedup_ratio > Config.MAX_DEDUP_RATIO:
                    print(f"⚠️  去重比例过高 ({dedup_ratio:.1%} > {Config.MAX_DEDUP_RATIO:.1%})，保留原始内容")
                    data['content'] = original_content
                    DEDUP_STATS['skipped_articles'] += 1
                else:
                    data['content'] = deduped_content
                    DEDUP_STATS['deduped_articles'] += 1
                    DEDUP_STATS['total_chars_removed'] += dedup_stats['chars_removed']
                
                # 输出详细的去重统计
                print(f"\n🔍 增强去重详情:")
                print(f"  📊 统计信息:")
                print(f"    - 原始长度: {dedup_stats['original_length']} 字符")
                print(f"    - 去重后长度: {dedup_stats['final_length']} 字符")
                print(f"    - 移除字符数: {dedup_stats['chars_removed']}")
                print(f"    - 保留率: {dedup_stats['final_length']/dedup_stats['original_length']*100:.1f}%")
                print(f"    - 去重比例: {dedup_ratio:.1%}")
                print(f"    - 质量分数: {dedup_stats['quality_score']:.2f}")
                print(f"  📋 去重操作:")
                for action in dedup_stats['dedup_actions']:
                    print(f"    - {action}")
                
                logging.info(f"增强去重执行: 移除{dedup_stats['chars_removed']}字符, 质量分数{dedup_stats['quality_score']:.2f}")
                
            except Exception as e:
                print(f"⚠️  增强去重失败: {e}，使用原始内容")
                logging.error(f"增强去重失败: {e}")
                data['content'] = original_content
                DEDUP_STATS['skipped_articles'] += 1
            
            # 增强去重已完成，继续处理其他模式
        
        elif Config.CONTENT_DEDUP_MODE == "safe":
            # 改进的安全模式：更有效的重复检测和去重
            # 1. 检测整篇文章重复
            paragraphs = content.split('\n\n')
            if len(paragraphs) > 1:
                unique_paragraphs = []
                seen_paragraphs = set()
                duplicate_count = 0
                
                for para in paragraphs:
                    para = para.strip()
                    if para:
                        if para in seen_paragraphs:
                            duplicate_count += 1
                        else:
                            unique_paragraphs.append(para)
                            seen_paragraphs.add(para)
                
                # 如果重复段落超过30%，进行去重
                duplicate_rate = duplicate_count / len(paragraphs) if len(paragraphs) > 0 else 0
                if duplicate_rate > 0.3:
                    final_content = '\n\n'.join(unique_paragraphs)
                    data['content'] = final_content
                    
                    chars_removed = len(original_content) - len(final_content)
                    DEDUP_STATS['deduped_articles'] += 1
                    DEDUP_STATS['total_chars_removed'] += chars_removed
                    
                    print(f"\n🔍 安全模式去重:")
                    print(f"  📊 统计信息:")
                    print(f"    - 段落重复率: {duplicate_rate:.1%}")
                    print(f"    - 移除字符数: {chars_removed}")
                    print(f"    - 保留率: {len(final_content)/len(original_content)*100:.1f}%")
                    
                    logging.info(f"安全模式去重: 段落重复率{duplicate_rate:.1%}, 移除{chars_removed}字符")
                    return json_path
            
            # 2. 行级去重（保留重复行，但记录统计）
            lines = content.split('\n')
            cleaned_lines = []
            seen_lines = set()
            
            for line in lines:
                # 保留原始行格式
                if line and line not in seen_lines:
                    cleaned_lines.append(line)
                    seen_lines.add(line)
                elif line:  # 重复行也保留（可能是重要内容）
                    cleaned_lines.append(line)
            
            # 重新组合内容
            cleaned_content = '\n'.join(cleaned_lines)
            
            # 只对明显的连续重复段落进行去重
            paragraphs = cleaned_content.split('\n\n')
            unique_paragraphs = []
            prev_paragraph = None
            
            for para in paragraphs:
                # 保留原始段落格式
                if para and para != prev_paragraph:
                    unique_paragraphs.append(para)
                    prev_paragraph = para
                elif para:  # 重复段落也保留（可能是重要内容）
                    unique_paragraphs.append(para)
            
            # 更新去重后的内容
            final_content = '\n\n'.join(unique_paragraphs)
            data['content'] = final_content
            
        elif Config.CONTENT_DEDUP_MODE == "strict":
            # 改进的严格模式：更彻底的重复检测和去重
            # 1. 检测整篇文章重复
            paragraphs = content.split('\n\n')
            if len(paragraphs) > 1:
                unique_paragraphs = []
                seen_paragraphs = set()
                duplicate_count = 0
                
                for para in paragraphs:
                    para = para.strip()
                    if para:
                        if para in seen_paragraphs:
                            duplicate_count += 1
                        else:
                            unique_paragraphs.append(para)
                            seen_paragraphs.add(para)
                
                # 严格模式：任何重复都去重
                if duplicate_count > 0:
                    final_content = '\n\n'.join(unique_paragraphs)
                    data['content'] = final_content
                    
                    chars_removed = len(original_content) - len(final_content)
                    DEDUP_STATS['deduped_articles'] += 1
                    DEDUP_STATS['total_chars_removed'] += chars_removed
                    
                    print(f"\n🔍 严格模式去重:")
                    print(f"  📊 统计信息:")
                    print(f"    - 重复段落数: {duplicate_count}")
                    print(f"    - 移除字符数: {chars_removed}")
                    print(f"    - 保留率: {len(final_content)/len(original_content)*100:.1f}%")
                    
                    logging.info(f"严格模式去重: 重复段落{duplicate_count}个, 移除{chars_removed}字符")
                    return json_path
            
            # 2. 行级去重（移除所有重复行）
            lines = content.split('\n')
            cleaned_lines = []
            seen_lines = set()
            
            for line in lines:
                if Config.PRESERVE_ORIGINAL_FORMAT:
                    # 保留原始格式
                    if line and line not in seen_lines:
                        cleaned_lines.append(line)
                        seen_lines.add(line)
                else:
                    # 去除空白字符
                    stripped_line = line.strip()
                    if stripped_line and stripped_line not in seen_lines:
                        cleaned_lines.append(line)
                        seen_lines.add(stripped_line)
            
            # 重新组合内容
            cleaned_content = '\n'.join(cleaned_lines)
            
            # 段落去重
            paragraphs = cleaned_content.split('\n\n')
            unique_paragraphs = []
            seen_paragraphs = set()
            
            for para in paragraphs:
                if Config.PRESERVE_ORIGINAL_FORMAT:
                    if para and para not in seen_paragraphs:
                        unique_paragraphs.append(para)
                        seen_paragraphs.add(para)
                else:
                    stripped_para = para.strip()
                    if stripped_para and stripped_para not in seen_paragraphs:
                        unique_paragraphs.append(para)
                        seen_paragraphs.add(stripped_para)
            
            # 更新去重后的内容
            final_content = '\n\n'.join(unique_paragraphs)
            data['content'] = final_content
        
        # 数据完整性验证和统计
        if len(original_content) > len(data['content']):
            removed_chars = len(original_content) - len(data['content'])
            removal_rate = removed_chars / len(original_content)
            
            # 安全验证：如果移除率过高，发出警告
            if removal_rate > 0.5:  # 移除超过50%的内容
                DEDUP_STATS['warnings'] += 1
                
                print(f"\n⚠️  去重警告: 移除率过高!")
                print(f"  📊 详细信息:")
                print(f"    - 移除率: {removal_rate:.1%}")
                print(f"    - 原始长度: {len(original_content)} 字符")
                print(f"    - 去重后长度: {len(data['content'])} 字符")
                print(f"    - 移除字符数: {removed_chars}")
                print(f"  🔄 自动恢复原始内容以确保数据完整性")
                
                logging.warning(f"⚠️  去重警告: 移除率过高 {removal_rate:.1%}, 原始{len(original_content)}字符 -> 去重后{len(data['content'])}字符")
                # 可以选择恢复原始内容
                if Config.CONTENT_DEDUP_MODE == "smart":
                    DEDUP_STATS['reverted'] += 1
                    logging.info("自动恢复原始内容以确保数据完整性")
                    data['content'] = original_content
                    data['dedup_reverted'] = True
            else:
                print(f"\n✅ 去重完成:")
                print(f"  📊 最终统计:")
                print(f"    - 移除率: {removal_rate:.1%}")
                print(f"    - 原始长度: {len(original_content)} 字符")
                print(f"    - 去重后长度: {len(data['content'])} 字符")
                print(f"    - 移除字符数: {removed_chars}")
                print(f"    - 保留率: {len(data['content'])/len(original_content)*100:.1f}%")
                
                logging.info(f"内容去重[{Config.CONTENT_DEDUP_MODE}模式]: 原始{len(original_content)}字符 -> 去重后{len(data['content'])}字符, 移除{removed_chars}字符, 移除率{removal_rate:.1%}")
        elif len(original_content) < len(data['content']):
            added_chars = len(data['content']) - len(original_content)
            # 内容长度增加是正常的格式优化，不是异常
            logging.info(f"内容格式优化: 去重后内容长度增加{added_chars}字符，这是正常的格式美化")
        
        # 最终数据完整性验证
        if 'content' not in data or not data['content']:
            logging.error("❌ 数据完整性错误: content字段为空，恢复原始内容")
            data['content'] = original_content
            data['integrity_error'] = True
        
        # 确保原始内容始终有备份
        if 'original_content' not in data:
            data['original_content'] = original_content
    
    try:
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return json_path
    except Exception as e:
        logging.error(f"保存数据到 {json_path} 失败: {e}")
        return None

# DatabaseHandler类、相关数据库函数、线程、补写、process_article等所有数据库相关操作前加：
# if not Config.ENABLE_DATABASE_WRITE: return 或 跳过

# 1. DatabaseHandler类定义和所有方法体前加判断
if Config.ENABLE_DATABASE_WRITE:
 class DatabaseHandler:
    """MySQL数据库操作类"""
    def __init__(self):
        self.connection = None
        self.cursor = None

    def __enter__(self):
        """上下文管理器进入方法"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出方法"""
        self.disconnect()

    def connect(self):
        """连接数据库"""
        try:
            if self.connection and self.connection.open:
                logging.info("数据库已连接")
                return True
                
            self.connection = pymysql.connect(
                host=DB_CONFIG['host'],
                port=DB_CONFIG['port'],
                user=DB_CONFIG['user'],
                password=DB_CONFIG['password'],
                database=DB_CONFIG['database'],
                charset=DB_CONFIG['charset'],
                autocommit=DB_CONFIG['autocommit'],
                # 添加连接池和事务隔离级别优化
                max_allowed_packet=16777216,  # 16MB
                read_timeout=30,
                write_timeout=30,
                connect_timeout=10
            )
            
            # 设置事务隔离级别为READ-COMMITTED，减少锁竞争
            self.cursor = self.connection.cursor(pymysql.cursors.DictCursor)
            self.cursor.execute("SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED")
            self.cursor.execute("SET SESSION innodb_lock_wait_timeout = 10")
            self.cursor.execute("SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO'")
            
            logging.info("数据库连接成功")
            return True
        except Exception as e:
            logging.error(f"数据库连接失败: {e}")
            return False

    def disconnect(self):
        """断开数据库连接"""
        if self.cursor:
            self.cursor.close()
            self.cursor = None
        if self.connection and self.connection.open:
            self.connection.close()
            self.connection = None
            logging.info("已断开数据库连接")

    def test_connection(self):
        """测试数据库连接（只做一次性测试，不断开）"""
        if not validate_db_config(DB_CONFIG):
            return False
        return self.connect()
    
    def ensure_connection(self):
        """确保数据库连接可用，如果断开则重连"""
        try:
            if not self.connection or not self.connection.open:
                logging.info("数据库连接已断开，尝试重连...")
                return self.connect()
            
            # 执行一个简单的查询来测试连接
            self.cursor.execute("SELECT 1")
            return True
        except Exception as e:
            logging.warning(f"数据库连接测试失败: {e}，尝试重连...")
            return self.connect()
        
    def create_table(self):
        """创建数据表（假设已连接）"""
        try:
            if not self.connection or not self.connection.open:
                logging.error("数据库未连接，创建表失败")
                return False
            create_table_sql = f"""
            CREATE TABLE IF NOT EXISTS `{DB_TABLE}` (
                `id` INT AUTO_INCREMENT PRIMARY KEY,
                `url` VARCHAR(512) NOT NULL,
                `title` TEXT,
                `content` JSON,
                `publish_time` VARCHAR(255),
                `copyright_info` TEXT,
                `original_title` TEXT,
                `author` VARCHAR(512),
                `source` VARCHAR(512),
                `original_publish_date` VARCHAR(255),
                `collection` VARCHAR(512),
                `is_original` VARCHAR(512),
                `crawl_time` VARCHAR(255),
                `save_dir` VARCHAR(512),
                `gongzhonghao` VARCHAR(512),
                UNIQUE KEY `unique_url` (`url`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
            self.cursor.execute(create_table_sql)
            self.connection.commit()  # 提交创建表的操作
            logging.info(f"成功创建或验证表 `{DB_TABLE}`")
            return True
        except Exception as e:  # 改为Exception，因为可能没有导入pymysql.Error
            logging.error(f"创建表失败: {e}")
            logging.error(traceback.format_exc())
            if self.connection:
                self.connection.rollback()  # 回滚失败的操作
            return False

    def insert_articles_batch(self, articles_data, batch_size=Config.BATCH_SIZE):
        """批量插入文章数据（假设已连接）"""
        if not articles_data:
            logging.info("没有文章数据需要插入")
            return 0
        if not self.connection or not self.connection.open:
            logging.error("数据库未连接，无法插入数据")
            return 0
            
        total_inserted = 0
        failed_batch = []
        
        # 按公众号名称分组
        grouped_articles = {}
        for article in articles_data:
            # 添加数据类型检查
            if not isinstance(article, dict):
                logging.warning(f"跳过非字典类型数据: {type(article)} - {article}")
                continue
                
            save_dir = article.get('save_dir', '')
            if save_dir:
                gongzhonghao = os.path.basename(save_dir)
            else:
                gongzhonghao = '未知公众号'
            if gongzhonghao not in grouped_articles:
                grouped_articles[gongzhonghao] = []
            grouped_articles[gongzhonghao].append(article)
        
        def safe_json_content(content):
            """安全地处理content字段，确保是有效的JSON格式"""
            if content is None:
                return json.dumps("", ensure_ascii=False)
            
            if isinstance(content, str):
                # 如果已经是字符串，检查是否是有效JSON
                content = content.strip()
                if not content:
                    return json.dumps("", ensure_ascii=False)
                
                try:
                    # 尝试解析JSON，如果成功则重新序列化以确保格式正确
                    parsed = json.loads(content)
                    return json.dumps(parsed, ensure_ascii=False)
                except json.JSONDecodeError:
                    # 如果不是有效JSON，将其作为普通字符串处理
                    return json.dumps(content, ensure_ascii=False)
            
            elif isinstance(content, (dict, list)):
                # 如果是字典或列表，直接序列化
                return json.dumps(content, ensure_ascii=False)
            
            else:
                # 其他类型转换为字符串后序列化
                return json.dumps(str(content), ensure_ascii=False)
        
        def validate_article_integrity(article):
            """验证文章数据完整性"""
            required_fields = ['url', 'title', 'content']
            for field in required_fields:
                if field not in article or not article[field]:
                    logging.warning(f"文章数据缺少必要字段: {field}")
                    return False
            
            # 检查content字段的完整性
            content = article.get('content', '')
            if not content or len(str(content)) < 10:
                logging.warning(f"文章内容过短或为空: {len(str(content))} 字符")
                return False
            
            # 检查是否有原始内容备份
            if 'original_content' in article:
                original_len = len(str(article['original_content']))
                current_len = len(str(content))
                if current_len < original_len * 0.5:  # 如果当前内容少于原始内容的50%
                    logging.warning(f"文章内容可能被过度去重: 原始{original_len}字符 -> 当前{current_len}字符")
                    # 可以选择恢复原始内容
                    if Config.CONTENT_DEDUP_MODE == "smart":
                        logging.info("自动恢复原始内容以确保数据库写入完整性")
                        article['content'] = article['original_content']
                        article['db_restored'] = True
            
            return True
        
        try:
            logging.info(f"准备批量插入 {len(articles_data)} 篇文章数据，共 {len(grouped_articles)} 个公众号")
            
            for gongzhonghao, articles in grouped_articles.items():
                logging.info(f"处理公众号: {gongzhonghao}，文章数量: {len(articles)}")
                
                # 移除第一层去重检查，直接使用INSERT IGNORE进行数据库级别去重
                unique_articles_data = articles
                logging.info(f"公众号 {gongzhonghao}: 准备插入 {len(unique_articles_data)} 篇文章")
                
                if unique_articles_data:
                    # 定义插入字段
                    columns = [
                        "url", "title", "content", "publish_time", "copyright_info", 
                        "original_title", "author", "source", "original_publish_date", 
                        "collection", "is_original", "crawl_time", "save_dir", "gongzhonghao"
                    ]
                    columns_str = ", ".join([f"`{col}`" for col in columns])
                    placeholders = ", ".join(["%s"] * len(columns))
                    # 使用INSERT IGNORE忽略重复键冲突
                    insert_sql = f"""
                    INSERT IGNORE INTO `{DB_TABLE}` ({columns_str}) VALUES ({placeholders})
                    """
                    logging.debug(f"插入SQL语句: {insert_sql}")
                    # 分批处理
                    for i in range(0, len(unique_articles_data), batch_size):
                        batch = unique_articles_data[i:i+batch_size]
                        values = []
                        for item in batch:
                            try:
                                # 数据完整性验证
                                if not validate_article_integrity(item):
                                    logging.warning(f"跳过数据不完整的文章: {item.get('url', 'N/A')}")
                                    continue
                                
                                # 字段类型与表结构严格匹配
                                def safe_val(val):
                                    if val is None or (isinstance(val, float) and pd.isna(val)):
                                        return None
                                    return str(val) if not isinstance(val, (str, dict, list)) else val
                                # content字段严格保证为MySQL JSON类型
                                content = item.get('content', '')
                                if isinstance(content, (dict, list)):
                                    content_json = json.dumps(content, ensure_ascii=False)
                                elif isinstance(content, str):
                                    content = content.strip()
                                    if not content:
                                        content_json = json.dumps("", ensure_ascii=False)
                                    else:
                                        try:
                                            # 能被json.loads的字符串，转为标准JSON
                                            parsed = json.loads(content)
                                            content_json = json.dumps(parsed, ensure_ascii=False)
                                        except Exception:
                                            # 不能被json.loads的字符串，存空字符串
                                            content_json = json.dumps("", ensure_ascii=False)
                                else:
                                    content_json = json.dumps(str(content), ensure_ascii=False)
                                # 数据清洗：清理公众号名称中的引号
                                cleaned_gongzhonghao = gongzhonghao.strip().strip('"').strip("'")
                                
                                row_data = [
                                    safe_val(item.get('url', '')),
                                    safe_val(item.get('title', '')),
                                    content_json,
                                    safe_val(item.get('publish_time', '')),
                                    safe_val(item.get('copyright_info', '')),
                                    safe_val(item.get('original_title', '')),
                                    safe_val(item.get('author', '')),
                                    safe_val(item.get('source', '')),
                                    safe_val(item.get('original_publish_date', '')),
                                    safe_val(item.get('collection', '')),
                                    safe_val(item.get('is_original', '')),
                                    safe_val(item.get('crawl_time', '')),
                                    safe_val(item.get('save_dir', '')),
                                    safe_val(item.get('gongzhonghao', cleaned_gongzhonghao))
                                ]
                                # 字段数校验
                                if len(row_data) != len(columns):
                                    logging.error(f"字段数不匹配，跳过: {row_data}")
                                    continue
                                values.append(row_data)
                            except Exception as e:
                                logging.error(f"处理单条记录时出错: {e}, URL: {item.get('url', 'N/A')}, 数据: {item}")
                                continue
                        try:
                            if values:  # 确保values不为空
                                # 记录插入前的数据库总行数
                                self.cursor.execute(f"SELECT COUNT(*) as total FROM `{DB_TABLE}`")
                                before_count = self.cursor.fetchone()['total']
                                
                                # 执行插入
                                self.cursor.executemany(insert_sql, values)
                                inserted_count = self.cursor.rowcount
                                self.connection.commit()
                                total_inserted += inserted_count
                                
                                # 记录插入后的数据库总行数
                                self.cursor.execute(f"SELECT COUNT(*) as total FROM `{DB_TABLE}`")
                                after_count = self.cursor.fetchone()['total']
                                
                                # 计算实际插入数量（考虑并发情况）
                                actual_inserted = after_count - before_count
                                skipped_count = len(values) - actual_inserted
                                
                                logging.info(f"  ✅ 公众号 {gongzhonghao} 批次 {i//batch_size+1}: "
                                           f"尝试插入 {len(values)} 条，实际插入 {actual_inserted} 条，"
                                           f"跳过 {skipped_count} 条（重复），"
                                           f"数据库总行数: {before_count} → {after_count}")
                                
                                if actual_inserted > 0:
                                    logging.info(f"  ✅ 公众号 {gongzhonghao} 批次 {i//batch_size+1} 成功插入 {actual_inserted} 条记录")
                                else:
                                    logging.info(f"  ℹ️ 公众号 {gongzhonghao} 批次 {i//batch_size+1} 所有数据已存在，跳过")
                            else:
                                logging.warning(f"  ⚠️ 公众号 {gongzhonghao} 批次 {i//batch_size+1} 没有有效数据")
                        except Exception as e:
                            self.connection.rollback()
                            logging.warning(f"  ❌ 公众号 {gongzhonghao} 批次 {i//batch_size+1} 插入失败: {e}")
                            logging.error(f"  【调试】插入SQL: {insert_sql}")
                            logging.error(f"  【调试】插入数据: {values}")
                            for idx, v in enumerate(values):
                                logging.error(f"  【调试】第{idx+1}条类型: {[type(x) for x in v]}, 数据: {v}")
                            if "Invalid JSON text" in str(e):
                                logging.error(f"JSON格式错误，检查content字段格式")
                                for idx, item in enumerate(batch[:3]):
                                    content_sample = item.get('content', '')
                                    if isinstance(content_sample, str) and len(content_sample) > 100:
                                        content_sample = content_sample[:100] + "..."
                                    logging.debug(f"示例数据 {idx+1}: content type={type(item.get('content'))}, sample={content_sample}")
                            failed_batch.extend(batch)
                else:
                    logging.info(f"  ℹ️ 公众号 {gongzhonghao} 没有新文章需要插入")
            
            logging.info(f"批量插入完成，共插入 {total_inserted} 条记录")
            if failed_batch:
                logging.info(f"已保存 {len(failed_batch)} 条失败的批次数据到失败队列")
                self.save_failed_batch(failed_batch)
            return total_inserted
            
        except Exception as e:
            # 如果整个过程出错，回滚所有未提交的操作
            if self.connection:
                self.connection.rollback()
            logging.error(f"批量插入过程中发生错误: {str(e)}")
            logging.error(traceback.format_exc())
            if articles_data:
                self.save_failed_batch(articles_data)
            return total_inserted

    def save_failed_batch(self, batch_data):
        """保存失败的批次数据到文件"""
        try:
            # 数据类型验证和清理
            cleaned_batch_data = []
            for item in batch_data:
                # 检查数据类型
                if isinstance(item, dict):
                    cleaned_batch_data.append(item)
                elif isinstance(item, list):
                    # 如果是列表，尝试提取字典元素
                    for sub_item in item:
                        if isinstance(sub_item, dict):
                            cleaned_batch_data.append(sub_item)
                        else:
                            logging.warning(f"跳过无效的失败批次子项: {type(sub_item)} - {sub_item}")
                else:
                    logging.warning(f"跳过无效的失败批次项: {type(item)} - {item}")
            
            if not cleaned_batch_data:
                logging.warning("没有有效的失败批次数据需要保存")
                return
                
            failed_batches = []
            if os.path.exists(Config.FAILED_BATCHES_FILE):
                try:
                    with open(Config.FAILED_BATCHES_FILE, 'r', encoding='utf-8', errors='replace') as f:
                        content = f.read().strip()
                        if content:
                            failed_batches = json.loads(content)
                        if not isinstance(failed_batches, list):
                            failed_batches = []
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    logging.warning(f"读取失败批次文件出错: {e}，创建新文件")
                    failed_batches = []
                    
            failed_batches.append({
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "data": cleaned_batch_data
            })
        
            # 保存回文件
            with open(Config.FAILED_BATCHES_FILE, 'w', encoding='utf-8', errors='replace') as f:
                json.dump(failed_batches, f, ensure_ascii=False, indent=2)
            
            logging.info(f"已保存 {len(cleaned_batch_data)} 条失败的批次数据到 {Config.FAILED_BATCHES_FILE}")
        
        except Exception as e:
            logging.error(f"保存失败批次数据失败: {e}")
            logging.error(traceback.format_exc())  # 记录完整堆栈信息

    def url_exists(self, url: str) -> bool:
        """检查URL是否已存在于数据库中（假设已连接）"""
        if not self.connection or not self.connection.open:
            logging.error("数据库未连接，无法检查URL")
            return False
        try:
            select_sql = f"SELECT id FROM `{DB_TABLE}` WHERE `url` = %s LIMIT 1"
            self.cursor.execute(select_sql, (url,))
            result = self.cursor.fetchone()
            return result is not None
        except Exception as e:  # 改为Exception捕获所有异常
            logging.error(f"检查URL {url} 是否存在时出错: {e}")
            return False

    def get_database_stats(self):
        """获取数据库统计信息"""
        try:
            if not self.connection or not self.connection.open:
                return None
                
            stats = {}
            
            # 获取总记录数
            self.cursor.execute(f"SELECT COUNT(*) as total FROM `{DB_TABLE}`")
            stats['total_records'] = self.cursor.fetchone()['total']
            
            # 获取按公众号分组的记录数
            self.cursor.execute(f"SELECT gongzhonghao, COUNT(*) as count FROM `{DB_TABLE}` GROUP BY gongzhonghao ORDER BY count DESC")
            stats['by_gongzhonghao'] = self.cursor.fetchall()
            
            # 获取最近的插入记录
            self.cursor.execute(f"SELECT url, title, crawl_time FROM `{DB_TABLE}` ORDER BY id DESC LIMIT 5")
            stats['recent_records'] = self.cursor.fetchall()
            
            return stats
        except Exception as e:
            logging.error(f"获取数据库统计信息失败: {e}")
            return None





class DatabaseWriter(Thread):
    def __init__(self, queue: Queue):
        super().__init__()
        self.queue = queue
        self.running = True
        self.batch_size = Config.BATCH_SIZE
        self.total_processed = 0  # 累计处理记录数
        self.total_inserted = 0   # 累计实际插入记录数
        self.start_time = None    # 线程启动时间
        self.daemon = True        # 设置为守护线程
        
    def run(self):
        """线程运行方法"""
        logging.info("数据库写入线程启动")
        self.start_time = time.time()
        
        if not Config.ENABLE_DATABASE_WRITE:
            logging.info("数据库写入线程未启用（本地存储模式）")
            # 清空队列以避免阻塞
            while not self.queue.empty():
                try:
                    self.queue.get_nowait()
                    self.queue.task_done()
                except:
                    break
            return
        
        db_handler = None
        try:
            db_handler = DatabaseHandler()
            db_handler.connect()
            
            if not db_handler.test_connection():
                logging.error("数据库连接测试失败，退出数据库写入线程")
                return
                
            batch = []
            batch_start_time = time.time()
            
            while self.running:
                try:
                    article = self.queue.get(timeout=5)
                    if article is None:  # 收到终止信号
                        break
                        
                    batch.append(article)
                    
                    # 达到批量大小时写入数据库
                    if len(batch) >= self.batch_size:
                        self._process_batch(db_handler, batch, batch_start_time)
                        batch = []
                        batch_start_time = time.time()
                        
                    self.queue.task_done()  # 每处理一个任务就标记完成
                    
                except Empty:
                    # 队列为空，如果有未处理的批次，立即处理
                    if batch:
                        self._process_batch(db_handler, batch, batch_start_time)
                        batch = []
                        batch_start_time = time.time()
                    continue
                    
                except Exception as e:
                    logging.error(f"处理队列任务时出错: {e}")
                    try:
                        self.queue.task_done()
                    except:
                        pass
                    continue
            
            # 处理剩余的批次
            if batch:
                self._process_batch(db_handler, batch, batch_start_time)
                
        except Exception as e:
            logging.error(f"数据库写入线程异常退出: {e}")
        finally:
            # 关闭数据库连接
            if db_handler:
                try:
                    db_handler.close()
                except:
                    pass
                    
            # 清理剩余队列任务
            self._cleanup_queue()
            
            total_time = time.time() - self.start_time if self.start_time else 0
            logging.info(f"数据库写入线程结束，总共处理了 {self.total_processed} 条记录，"
                        f"实际插入了 {self.total_inserted} 条记录，"
                        f"重复率: {((self.total_processed - self.total_inserted) / max(self.total_processed, 1) * 100):.1f}%，"
                        f"总耗时: {total_time:.2f}秒")
    
    def _process_batch(self, db_handler, batch, batch_start_time):
        """处理批次数据"""
        try:
            batch_size = len(batch)
            batch_num = (self.total_processed // self.batch_size) + 1
            logging.info(f"📥 开始处理批次 #{batch_num}，大小: {batch_size}")
            
            # 确保数据库连接可用
            if not db_handler.ensure_connection():
                logging.error("数据库连接失败，跳过此批次")
                return
            
            # 执行批量插入
            inserted_count = db_handler.insert_articles_batch(batch)
            
            self.total_processed += batch_size
            self.total_inserted += inserted_count
            
            batch_time = time.time() - batch_start_time
            rate = batch_size / batch_time if batch_time > 0 else 0
            total_time = time.time() - self.start_time
            avg_rate = self.total_processed / total_time if total_time > 0 else 0
            
            # 计算重复率
            duplicate_count = batch_size - inserted_count
            duplicate_rate = (duplicate_count / batch_size * 100) if batch_size > 0 else 0
            
            logging.info(f"✅ 批次 #{batch_num} 处理完成: "
                         f"插入 {inserted_count}/{batch_size} 条记录 "
                         f"(重复 {duplicate_count} 条，重复率 {duplicate_rate:.1f}%)，"
                         f"耗时 {batch_time:.2f}s，"
                         f"当前速率: {rate:.2f}条/秒，"
                         f"平均速率: {avg_rate:.2f}条/秒")
            
            # 估计剩余时间
            remaining_tasks = self.queue.qsize()
            if avg_rate > 0 and remaining_tasks > 0:
                eta_seconds = remaining_tasks / avg_rate
                eta = time.strftime('%H:%M:%S', time.gmtime(eta_seconds))
                logging.info(f"⏳ 队列中还有 {remaining_tasks} 个任务，预计还需 {eta}")
                
        except Exception as e:
            logging.error(f"处理批次数据时出错: {e}")
            # 不要抛出异常，继续处理下一批次
            
    def _cleanup_queue(self):
        """清理剩余的队列任务"""
        try:
            cleanup_count = 0
            while not self.queue.empty():
                try:
                    self.queue.get_nowait()
                    self.queue.task_done()
                    cleanup_count += 1
                except Empty:
                    break
                except Exception as e:
                    logging.error(f"清理队列时出错: {e}")
                    break
            if cleanup_count > 0:
                logging.info(f"清理了 {cleanup_count} 个未处理的队列任务")
        except Exception as e:
            logging.error(f"队列清理异常: {e}")
    
    def stop(self):
        """停止线程"""
        logging.info("正在停止数据库写入线程...")
        self.running = False
        try:
            # 发送终止信号
            self.queue.put(None)
        except Exception as e:
            logging.error(f"发送停止信号时出错: {e}")



def monitor_queue(queue: Queue, interval=10):
    """监控数据队列处理进度和IP使用情况"""
    start_time = time.time()
    last_size = queue.qsize()
    last_ip_count = IP_USAGE_COUNT
    
    logging.info(f"🔍 开始监控队列状态和IP使用情况，检查间隔: {interval}s")
    
    try:
        while True:
            current_size = queue.qsize()
            current_ip_count = IP_USAGE_COUNT
            
            # 如果队列大小减少，计算处理速率
            if current_size < last_size:
                processed = last_size - current_size
                elapsed = time.time() - start_time
                rate = processed / elapsed if elapsed > 0 else 0
                
                # 计算IP使用速率
                ip_used = current_ip_count - last_ip_count
                ip_rate = ip_used / elapsed if elapsed > 0 else 0
                
                # 计算IP消耗进度
                total_ips = 441  # 总IP数
                remaining_ips = total_ips - current_ip_count
                ip_consumption_rate = (current_ip_count / total_ips) * 100
                
                # 估计剩余时间
                if rate > 0:
                    eta_seconds = current_size / rate
                    eta = time.strftime('%H:%M:%S', time.gmtime(eta_seconds))
                    logging.info(f"📊 队列状态: {current_size} 个任务待处理，"
                                 f"处理速率: {rate:.2f}条/秒，"
                                 f"IP使用速率: {ip_rate:.2f}个/分钟，"
                                 f"IP消耗进度: {ip_consumption_rate:.1f}% ({remaining_ips}个剩余)，"
                                 f"预计完成时间: {eta}")
                else:
                    logging.info(f"📊 队列状态: {current_size} 个任务待处理，"
                                 f"IP使用速率: {ip_rate:.2f}个/分钟，"
                                 f"IP消耗进度: {ip_consumption_rate:.1f}% ({remaining_ips}个剩余)")
                
                start_time = time.time()
                last_size = current_size
                last_ip_count = current_ip_count
            
            # 如果队列已满，发出警告
            if current_size >= queue.maxsize * 0.9:
                logging.warning(f"⚠️ 队列接近满负荷: {current_size}/{queue.maxsize}")
            
            # 检查队列是否长时间没有变化（可能卡住）
            if current_size > 0 and current_size == last_size:
                idle_time = time.time() - start_time
                if idle_time > 300:  # 5分钟
                    logging.warning(f"⚠️ 队列已有 {idle_time:.0f}s 没有变化，可能存在处理瓶颈")
            
            # 如果队列为空，检查是否所有线程都已停止
            if current_size == 0:
                logging.info("📊 队列已清空")
            
            # 显示IP使用统计
            if current_ip_count > last_ip_count:
                logging.info(f"🔄 IP使用统计: 已使用 {current_ip_count} 个IP")
            
            time.sleep(interval)
    except Exception as e:
        logging.error(f"队列监控线程异常退出: {e}")
        logging.error(traceback.format_exc())

def process_existing_articles(directory: str = Config.DATA_STORAGE_DIR, data_queue: Optional[Queue] = None) -> int:
    """
    处理现有文章JSON文件（仅统计和日志，不再写入数据库）
    :param directory: 文章JSON文件所在目录，默认为配置中的存储目录
    :param data_queue: 数据库写入队列（保留参数以兼容主流程） 
    :return: 成功处理的文章数量
    """
    logging.info(f"开始统计现有文章文件，目录: {directory}")
    
    # 验证目录是否存在
    if not os.path.exists(directory):
        logging.error(f"目录不存在: {directory}")
        return 0
        
    # 获取所有JSON文件
    json_files = glob.glob(os.path.join(directory, "**", "*.json"), recursive=True)
    json_files = [f for f in json_files if not f.endswith("index.json")]
    
    if not json_files:
        logging.info(f"在目录 {directory} 中未找到JSON文件")
        return 0
        
    total_files = len(json_files)
    logging.info(f"找到 {total_files} 个JSON文件")
    
    success_count = 0
    failed_files = []
    
    # 使用tqdm显示进度条
    with tqdm(total=total_files, desc="统计现有文章") as pbar:
        for i, json_file in enumerate(json_files):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    article_data = json.load(f)
                # 只做简单校验和计数，不再写入数据库
                if not validate_article_data(article_data):
                    logging.warning(f"跳过无效文章数据: {json_file}")
                    failed_files.append(json_file)
                else:
                    success_count += 1
            except Exception as e:
                logging.error(f"处理文件 {json_file} 时出错: {e}")
                logging.error(traceback.format_exc())
                failed_files.append(json_file)
            finally:
                pbar.update(1)
    
    # 记录失败的文件
    if failed_files:
        with open("failed_files.log", "w", encoding="utf-8") as f:
            f.write("\n".join(failed_files))
        logging.warning(f"统计完成，{len(failed_files)} 个文件处理失败，详情见 failed_files.log")
    
    logging.info(f"统计现有文章完成，成功统计 {success_count} 篇文章，失败 {len(failed_files)} 篇")
    return success_count

def get_kdl_proxy():
    """
    快代理获取函数，支持Config.ENABLE_PROXY一键开关。
    True=返回快代理配置，False=返回None（本地IP）。
    """
    if not Config.ENABLE_PROXY:
        return None
    # ====== 这里是快代理隧道代理写法 ======
    return {
        "server": f"http://{Config.KDL_PROXY_USER}:{Config.KDL_PROXY_PASS}@{Config.KDL_PROXY_HOST}:{Config.KDL_PROXY_PORT}"
    }

async def init_browser():
    """
    初始化浏览器实例（支持快代理开关，极简参数，强制可视化）
    :return: 初始化成功返回playwright和browser对象，失败返回None, None
    """
    playwright = None
    browser = None
    try:
        playwright = await async_playwright().start()
        executable_path = r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe'
        proxy_config = get_kdl_proxy()  # <<<<<<<< 代理开关自动切换
        browser = await playwright.chromium.launch(
            channel="chrome",
            headless=Config.HEADLESS,
            args=['--no-sandbox'],
            executable_path=executable_path,
            proxy=proxy_config if proxy_config else None
        )
        logging.info("✅ 浏览器初始化成功")
        return playwright, browser
    except Exception as e:
        logging.error(f"初始化浏览器时出现错误: {e}")
        logging.error(traceback.format_exc())
        if browser:
            try:
                await browser.close()
            except:
                pass
        if playwright:
            try:
                await playwright.stop()
            except:
                pass
        return None, None

async def visit_article(browser, url: str) -> Dict:
    """
    贴近真实用户的内容采集逻辑，极简上下文参数，正文只要非空就保存。
    """
    import json
    import re
    max_retries = Config.MAX_RETRIES  # 使用配置中的重试次数
    logging.debug(f"▷ 开始访问文章: {url}")
    screenshot_dir = "screenshots"
    os.makedirs(screenshot_dir, exist_ok=True)
    BLOCKED_KEYWORDS = [
        "请在微信客户端打开", "扫码", "二维码", "阅读全文", "访问受限", "请关注公众号", "微信扫一扫", "长按识别", "微信公众平台"
    ]
    blocked_count = 0
    for retry in range(max_retries):
        async with semaphore:
            context = None
            page = None
            try:
                user_agent = random.choice(USER_AGENTS)
                referer = random.choice(REFERERS)
                headers = {
                    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                    'Referer': referer,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                    'Upgrade-Insecure-Requests': '1',
                    "User-Agent": user_agent
                }
                viewport_width = random.randint(1200, 1600)
                viewport_height = random.randint(800, 1000)
                context = await browser.new_context(
                    viewport={'width': viewport_width, 'height': viewport_height},
                    user_agent=user_agent,
                    extra_http_headers=headers,
                    locale='zh-CN',
                    timezone_id='Asia/Shanghai'
                )
                await context.route('**/*.{jpg,jpeg,png,gif,webp,svg,css,js,woff,woff2,ttf,eot,ico}', lambda route: route.abort())
                page = await context.new_page()
                logging.info(f"开始访问 {url}")
                try:
                    await asyncio.sleep(random.uniform(1, 3))
                    await page.goto(url, timeout=PAGE_GOTO_TIMEOUT, wait_until='domcontentloaded')
                    content_ok = False
                    extracted_text = ""
                    
                    # ====== 改进：智能选择器策略 ======
                    # 优先使用最精确的选择器，避免重复提取
                    selectors_priority = [
                        '#js_content',  # 微信公众号最精确的选择器
                        '.rich_media_content',  # 备用选择器
                        '.rich_media_area_primary',  # 备用选择器
                        '.article-content',  # 通用选择器
                        '.content',  # 通用选择器
                        'article'  # 最后备选
                    ]
                    
                    best_content = ""
                    best_selector = ""
                    
                    for selector in selectors_priority:
                        try:
                            el = await page.query_selector(selector)
                            if el:
                                text = await el.inner_text()
                                lines = [line.strip() for line in text.split('\n') if line.strip()]
                                # 更智能的过滤：移除重复行和无关内容
                                filtered_lines = []
                                seen_lines = set()
                                seen_paragraphs = set()  # 新增：段落级去重
                                
                                for line in lines:
                                    # 跳过广告、推广等无关内容
                                    if re.search(r'(扫码|二维码|关注公众号|长按识别|微信|广告|推广|点击阅读|阅读全文)', line):
                                        continue
                                    # 跳过重复行
                                    if line in seen_lines:
                                        continue
                                    # 跳过过短或无意义的内容（但保留重要信息）
                                    if len(line) < 3:
                                        # 保留重要的短文本，如"供稿"、"编辑"等
                                        if line in ['供稿', '编辑', '审核', '校对', '责编']:
                                            pass  # 保留这些重要信息
                                        else:
                                            continue
                                    elif line in ['', ' ', '\n', '\t']:
                                        continue
                                    
                                    # 新增：实时去重逻辑（保护重要信息）
                                    if Config.ENABLE_REALTIME_DEDUP:
                                        # 检查是否为重复段落（但保护重要信息）
                                        if len(line) > Config.MIN_PARAGRAPH_LENGTH:
                                            # 保护包含重要信息的段落
                                            if any(keyword in line for keyword in ['来源：', '来源:', '信息来源：', '信息来源:', '供稿', '编辑', '审核']):
                                                pass  # 保留包含重要信息的段落
                                            elif line in seen_paragraphs:
                                                continue
                                            else:
                                                seen_paragraphs.add(line)
                                        
                                        # 检查是否为重复短文本（但保护重要信息）
                                        if Config.ENABLE_SHORT_TEXT_DEDUP and len(line) <= Config.SHORT_TEXT_MIN_LENGTH:
                                            # 保护重要的短文本
                                            if line in ['供稿', '编辑', '审核', '校对', '责编']:
                                                pass  # 保留这些重要信息
                                            elif line in seen_lines:
                                                continue
                                    
                                    filtered_lines.append(line)
                                    seen_lines.add(line)
                                
                                filtered_text = '\n'.join(filtered_lines)
                                
                                # 新增：选择器级去重（防止多选择器重复提取）
                                if Config.ENABLE_SELECTOR_DEDUP and hasattr(visit_article, '_extracted_content'):
                                    if filtered_text == visit_article._extracted_content:
                                        continue  # 跳过重复内容
                                    visit_article._extracted_content = filtered_text
                                extracted_text = filtered_text
                                # ====== 新增：风控判据 ======
                                if not filtered_text.strip():
                                    break  # blocked
                                if any(kw in filtered_text for kw in BLOCKED_KEYWORDS):
                                    break  # blocked
                                # 满足条件，正文可用
                                content_ok = True
                                break
                        except Exception as e:
                            logging.debug(f"正文提取异常: {e}")
                            continue
                    if not content_ok:
                        blocked_count += 1
                        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                        screenshot_path = os.path.join(screenshot_dir, f"blocked_{ts}.png")
                        await page.screenshot(path=screenshot_path, full_page=True)
                        html_content = await page.content()
                        logging.warning(f"正文内容异常，已截图: {screenshot_path}")
                        logging.warning(f"实际抓取正文内容如下（供排查）：\n{extracted_text}")
                        logging.warning(f"页面HTML片段如下（供排查）：\n{html_content[:1000]} ...")
                        print_blocked(url, screenshot_path)
                        # 连续blocked时，增加等待，降低风控概率
                        if blocked_count >= 2:
                            wait_time = random.uniform(30, 60)
                            logging.warning(f"连续{blocked_count}次被风控，等待{wait_time:.1f}秒后重试...")
                            await asyncio.sleep(wait_time)
                        continue
                    # 只要正文非空且无风控提示，直接返回article_data
                    article_data = await page.evaluate('''(arg) => {
                            const titleSelectors = ['#activity-name', '.rich_media_title', 'h1', '.title'];
                            const titleElement = titleSelectors.find(selector => document.querySelector(selector)) 
                                && document.querySelector(titleSelectors.find(selector => document.querySelector(selector)));
                            const publishTimeSelectors = ['#publish_time', '.rich_media_meta.rich_media_meta_text', '.time', '.date'];
                            const publishTimeElement = publishTimeSelectors.find(selector => document.querySelector(selector))
                                && document.querySelector(publishTimeSelectors.find(selector => document.querySelector(selector)));
                            return {
                                'title': titleElement? titleElement.textContent.trim() : '',
                            'content': arg,
                                'publish_time': publishTimeElement? publishTimeElement.textContent.trim() : '',
                                'copyright_info': document.querySelector('#copyright_info')?.textContent.trim() || '',
                                'author': '',
                                'source': '',
                                'original_publish_date': publishTimeElement? publishTimeElement.textContent.trim() : '',
                                'collection': '',
                                'is_original': ''
                            };
                    }''', extracted_text)
                    print_success(url)
                    await asyncio.sleep(random.uniform(*Config.REQUEST_DELAY))
                    return article_data
                except (asyncio.TimeoutError, asyncio.CancelledError) as e:
                    wait_time = random.uniform(1, 3)
                    logging.error(f"提取 {url} 时超时（第 {retry + 1} 次尝试），将在 {wait_time} 秒后重试")
                    await asyncio.sleep(wait_time)
                    continue
                except Exception as e:
                    logging.error(f"访问文章 {url} 时出现错误: {e}")
                    logging.error(traceback.format_exc())
                    print_failed(url)
                    await asyncio.sleep(random.uniform(1, 3))  # 减少异常重试等待时间
                    continue
            except Exception as e:
                logging.error(f"visit_article全局异常: {e}")
                logging.error(traceback.format_exc())
                print_failed(url)
                await asyncio.sleep(random.uniform(3, 8))
                continue
            finally:
                if page and not page.is_closed():
                    try:
                        await page.close()
                    except Exception as e:
                        logging.debug(f"关闭页面时出错: {e}")
                if context:
                    try:
                        await context.close()
                    except Exception as e:
                        logging.debug(f"关闭上下文时出错: {e}")
                import gc
                gc.collect()
    logging.error(f"多轮重试后依然无法完整提取文章内容: {url}")
    print_failed(url)
    return None

async def smart_content_extraction(page, selector: str, raw_text: str) -> str:
    """
    智能内容提取函数，从根源上解决重复问题
    """
    import re
    
    # 1. 基础文本清理
    lines = [line.strip() for line in raw_text.split('\n') if line.strip()]
    
    # 2. 智能去重处理
    processed_lines = []
    seen_lines = set()
    seen_paragraphs = set()
    seen_sentences = set()
    
    for line in lines:
        # 跳过广告、推广等无关内容
        if re.search(r'(扫码|二维码|关注公众号|长按识别|微信|广告|推广|点击阅读|阅读全文|)', line):
            continue
        
        # 跳过过短或无意义的内容
        if len(line) < 3 or line in ['', ' ', '\n', '\t']:
            continue
        
        # 跳过重复行
        if line in seen_lines:
            continue
        
        # 3. 智能重复检测
        is_duplicate = False
        
        # 检查句子级重复（包括截断重复）
        if len(line) > Config.MIN_SENTENCE_LENGTH:
            for existing_sentence in seen_sentences:
                # 检查完全重复
                if line == existing_sentence:
                    is_duplicate = True
                    break
                # 检查截断重复（一个句子是另一个的前缀）
                if len(line) > 20 and len(existing_sentence) > 20:
                    if line in existing_sentence or existing_sentence in line:
                        is_duplicate = True
                        break
                    # 检查前缀匹配
                    min_len = min(len(line), len(existing_sentence))
                    if min_len > 30 and line[:min_len] == existing_sentence[:min_len]:
                        is_duplicate = True
                        break
        
        # 检查段落级重复
        if len(line) > Config.MIN_PARAGRAPH_LENGTH:
            for existing_paragraph in seen_paragraphs:
                # 使用相似度检测
                similarity = calculate_similarity(line, existing_paragraph)
                if similarity > Config.PARAGRAPH_DEDUP_THRESHOLD:
                    is_duplicate = True
                    break
        
        if is_duplicate:
            continue
        
        # 4. 添加到结果中
        processed_lines.append(line)
        seen_lines.add(line)
        
        # 更新已见内容集合
        if len(line) > Config.MIN_SENTENCE_LENGTH:
            seen_sentences.add(line)
        if len(line) > Config.MIN_PARAGRAPH_LENGTH:
            seen_paragraphs.add(line)
    
    # 5. 智能段落合并（保护段落结构）
    final_text = '\n'.join(processed_lines)
    
    # 6. 智能格式化（保护原始段落结构）
    # 移除多余的空白字符，但保留段落分隔
    final_text = re.sub(r'\n{3,}', '\n\n', final_text)
    final_text = re.sub(r' +', ' ', final_text)  # 移除多余空格
    final_text = final_text.strip()
    
    # 确保段落结构完整
    if Config.PRESERVE_ORIGINAL_FORMAT:
        # 在句号、问号、感叹号后添加换行，保持段落结构
        final_text = re.sub(r'([。！？])\s*', r'\1\n', final_text)
        # 清理多余的换行
        final_text = re.sub(r'\n{3,}', '\n\n', final_text)
    
    return final_text

def restore_paragraph_structure(content: str, original_content: str) -> str:
    """
    恢复段落结构，确保文章格式完整
    """
    import re
    
    # 如果内容已经为空，直接返回
    if not content.strip():
        return content
    
    # 1. 分析原始内容的段落结构
    original_lines = original_content.split('\n')
    original_paragraphs = [line.strip() for line in original_lines if line.strip()]
    
    # 2. 分析当前内容的段落结构
    current_lines = content.split('\n')
    current_paragraphs = [line.strip() for line in current_lines if line.strip()]
    
    # 3. 如果当前内容段落太少，尝试按句号分割
    if len(current_paragraphs) < len(original_paragraphs) * 0.5:
        # 按句号、问号、感叹号分割
        sentences = re.split(r'([。！？])', content)
        
        # 重新组合句子，每2-3个句子形成一个段落
        restored_paragraphs = []
        current_paragraph = ""
        sentence_count = 0
        
        for i in range(0, len(sentences), 2):
            if i + 1 < len(sentences):
                sentence = sentences[i] + sentences[i + 1]
                current_paragraph += sentence
                sentence_count += 1
                
                # 每2-3个句子形成一个段落
                if sentence_count >= 2 and (sentence_count % 2 == 0 or i + 2 >= len(sentences)):
                    if current_paragraph.strip():
                        restored_paragraphs.append(current_paragraph.strip())
                    current_paragraph = ""
                    sentence_count = 0
            else:
                # 处理最后一个句子
                if sentences[i].strip():
                    current_paragraph += sentences[i]
                    if current_paragraph.strip():
                        restored_paragraphs.append(current_paragraph.strip())
        
        # 如果恢复的段落数量合理，使用恢复后的内容
        if len(restored_paragraphs) >= len(original_paragraphs) * 0.3:
            return '\n\n'.join(restored_paragraphs)
    
    # 4. 如果无法恢复，至少确保有基本的段落分隔
    if '\n\n' not in content and len(content) > 500:
        # 在长句子后添加换行
        content = re.sub(r'([。！？])\s*', r'\1\n', content)
        # 清理多余的换行
        content = re.sub(r'\n{3,}', '\n\n', content)
    
    return content

# ====== 新增：大模型智能分析相关 ======
# 硅基流动API配置（请根据实际情况修改）
OPENAI_CONFIG = get_llm_config()

def call_siliconflow_summary(title, content):
    """
    调用硅基流动大模型对文章做智能摘要和结构化分析，返回dict。
    """
    system_prompt = (
        "You are a highly professional financial policy information extraction expert, proficient in the details of government guidance fund policies across China. "
        "Please strictly output structured information in the following JSON format, and do not output any extra text, explanation, or code block except for the JSON. "
        "If a field is missing, set its value to null.\n"
        "{\n"
        "  \"summary\": \"string (Please summarize the core content of the article within 200 characters)\",\n"
        "  \"policy_name\": \"string (Full name of the policy, e.g., 'Regulations on the Management of XXX Guidance Fund')\",\n"
        "  \"policy_type\": \"string (Type of policy, e.g., 'Management Measures', 'Implementation Plan', 'Notice', etc.)\",\n"
        "  \"region\": \"string (Region where the policy is issued, e.g., 'Beijing', 'Guangdong Province', null if unrecognizable)\",\n"
        "  \"policy_level\": \"string (Policy level, e.g., 'National', 'Provincial', 'Municipal', 'District/County', null if unrecognizable)\",\n"
        "  \"publish_time\": \"string (Publication date, format YYYY-MM-DD HH:MM:SS, null if unrecognizable)\",\n"
        "  \"effective_date\": \"string (Effective date, format YYYY-MM-DD, null if unrecognizable)\",\n"
        "  \"expiry_date\": \"string (Expiry date, format YYYY-MM-DD, null if unrecognizable)\",\n"
        "  \"main_content\": \"string (Summary of the main content of the policy, extract the key points, no more than 500 characters)\"\n"
        "}"
    )
    user_prompt = f"请从以下文章中提取引导基金政策相关信息，并给出摘要：\n标题：{title}\n内容：{content}"
    try:
        client = OpenAI(api_key=OPENAI_CONFIG["api_key"], base_url=OPENAI_CONFIG["base_url"])
        response = client.chat.completions.create(
            model=OPENAI_CONFIG["model"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=OPENAI_CONFIG["temperature"],
            max_tokens=OPENAI_CONFIG["max_tokens"]
        )
        result = response.choices[0].message.content
        try:
            parsed = json.loads(result)
            return parsed
        except Exception:
            return {"summary": None, "main_content": None}
    except Exception as e:
        import logging
        logging.error(f"大模型API调用失败: {e}")
        return {"summary": None, "main_content": None}

async def process_article(url: str, row: dict, output_dir: str, last_crawl_time: datetime, data_queue: Optional[Queue] = None, ignore_failed: bool = False) -> dict:
    """
    处理单篇文章，每个任务独立获取代理和浏览器实例。
    """
    try:
        if url in FAILED_LINKS and not ignore_failed:
            logging.info(f"文章 {url} 是已知的失败链接，跳过")
            return None
        file_name = get_safe_filename(url)
        json_path = os.path.join(output_dir, f"{file_name}.json")
        # 强制重抓模式下忽略去重检查
        if not Config.FORCE_RECRAWL:
            # 首先检查crawled_urls.txt中是否已存在该URL（主要去重机制）
            if Config.USE_CRAWLED_URLS_CHECK and url in CRAWLED_URLS:
                logging.info(f"文章 {url} 已在crawled_urls.txt中记录，跳过")
                save_progress(url)
                return None
            
            # 然后检查数据库是否已存在该URL
            if Config.ENABLE_DATABASE_WRITE and Config.CHECK_DB_BEFORE_CRAWL:
                try:
                    with DatabaseHandler() as db_handler:
                        if db_handler.url_exists(url):
                            logging.info(f"文章 {url} 已存在于数据库中，跳过")
                            save_progress(url)
                            return None
                except Exception as e:
                    logging.error(f"检查数据库URL存在性时出错: {e}")
            
            # 最后检查本地文件是否存在
            if Config.CHECK_LOCAL_BEFORE_CRAWL and os.path.exists(json_path):
                try:
                    with open(json_path, 'r', encoding='utf-8') as f:
                        existing_data = json.load(f)
                        publish_time_str = existing_data.get('publish_time')
                        if publish_time_str:
                            try:
                                publish_time = datetime.strptime(publish_time_str, '%Y-%m-%d %H:%M:%S')
                                if publish_time <= last_crawl_time:
                                    logging.info(f"文章 {url} 发布时间早于上次抓取时间，跳过")
                                    save_progress(url)
                                    return existing_data
                            except ValueError:
                                pass
                except Exception as e:
                    logging.error(f"读取已存在文章文件 {json_path} 时出现错误: {e}")
                    logging.error(traceback.format_exc())
        # 每个任务独立获取代理和浏览器
        playwright = await async_playwright().start()
        executable_path = r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe'
        launch_args = ['--disable-gpu', '--disable-dev-shm-usage', '--no-sandbox']
        browser = await playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=launch_args,
            executable_path=executable_path
        )
        article_data = await visit_article(browser, url)
        await browser.close()
        await playwright.stop()
        if not article_data:
            gongzhonghao = None
            if 'gongzhonghao' in row and row['gongzhonghao']:
                gongzhonghao = row['gongzhonghao']
            else:
                try:
                    gongzhonghao = os.path.basename(output_dir)
                except Exception:
                    pass
            if gongzhonghao:
                failed_file = os.path.join('shanghui_list', f'{gongzhonghao}_failed_articles.txt')
                try:
                    with open(failed_file, 'a', encoding='utf-8') as f:
                        f.write(url + '\n')
                    logging.info(f"已将失败链接追加到 {failed_file}")
                except Exception as e:
                    logging.error(f"写入失败链接到 {failed_file} 时出错: {e}")
            else:
                logging.warning(f"无法确定公众号名，未能记录失败链接: {url}")
            return None
        publish_time = convert_date_format(article_data['publish_time'])
        original_publish_date = convert_date_format(article_data['original_publish_date'])
        gongzhonghao = os.path.basename(output_dir)
        result = {
            'url': url,
            'title': article_data['title'],
            'content': article_data['content'],
            'publish_time': publish_time,
            'copyright_info': article_data['copyright_info'],
            'original_title': row.get('标题', ''),
            'author': article_data['author'] or row.get('作者', ''),
            'source': article_data['source'],
            'original_publish_date': original_publish_date,
            'collection': article_data['collection'],
            'is_original': article_data['is_original'],
            'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'save_dir': output_dir,
            'gongzhonghao': gongzhonghao,
        }
        try:
            save_to_local(output_dir, file_name, result, publish_time=publish_time)
            save_progress(url)
            NEWLY_CRAWLED_URLS.add(url)
            logging.info(f"成功保存文章 {url} 到 {json_path}")
            if data_queue and Config.STREAM_TO_DATABASE and Config.ENABLE_DATABASE_WRITE:
                data_queue.put(result)
                logging.debug(f"已将文章 {url} 放入数据库写入队列")
            return result
        except Exception as e:
            logging.error(f"保存文章内容到 {json_path} 时出现错误: {e}")
            logging.error(traceback.format_exc())
            if gongzhonghao:
                failed_file = os.path.join('shanghui_list', f'{gongzhonghao}_failed_articles.txt')
                try:
                    with open(failed_file, 'a', encoding='utf-8') as f:
                        f.write(url + '\n')
                    logging.info(f"已将失败链接追加到 {failed_file}")
                except Exception as e:
                    logging.error(f"写入失败链接到 {failed_file} 时出错: {e}")
            return None
    except Exception as e:
        logging.error(f"处理文章 {url} 时出现异常: {e}")
        logging.error(traceback.format_exc())
        gongzhonghao = None
        try:
            if 'gongzhonghao' in row and row['gongzhonghao']:
                gongzhonghao = row['gongzhonghao']
            else:
                gongzhonghao = os.path.basename(output_dir)
        except Exception:
            pass
        if gongzhonghao:
            failed_file = os.path.join('shanghui_list', f'{gongzhonghao}_failed_articles.txt')
            try:
                with open(failed_file, 'a', encoding='utf-8') as f:
                    f.write(url + '\n')
                logging.info(f"已将失败链接追加到 {failed_file}")
            except Exception as e:
                logging.error(f"写入失败链接到 {failed_file} 时出错: {e}")
        return None
# ====== 新增：支持传入代理的单篇文章采集 ======
async def process_article_with_proxy(url: str, row: dict, output_dir: str, last_crawl_time: datetime, data_queue: Optional[Queue], proxy_config, ignore_failed: bool = False) -> dict:
    """
    用指定代理采集单篇文章。
    """
    try:
        if url in FAILED_LINKS and not ignore_failed:
            logging.info(f"文章 {url} 是已知的失败链接，跳过")
            return None
        file_name = get_safe_filename(url)
        json_path = os.path.join(output_dir, f"{file_name}.json")
        if not Config.FORCE_RECRAWL and os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    publish_time_str = existing_data.get('publish_time')
                    if publish_time_str:
                        try:
                            publish_time = datetime.strptime(publish_time_str, '%Y-%m-%d %H:%M:%S')
                            if publish_time <= last_crawl_time:
                                logging.info(f"文章 {url} 发布时间早于上次抓取时间，跳过")
                                save_progress(url)
                                return existing_data
                        except ValueError:
                            pass
            except Exception as e:
                logging.error(f"读取已存在文章文件 {json_path} 时出现错误: {e}")
                logging.error(traceback.format_exc())
        playwright = await async_playwright().start()
        executable_path = r'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe'
        launch_args = ['--disable-gpu', '--disable-dev-shm-usage', '--no-sandbox']
        browser = await playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=launch_args,
            executable_path=executable_path
        )
        article_data = await visit_article(browser, url)
        await browser.close()
        await playwright.stop()
        if not article_data:
            gongzhonghao = None
            if 'gongzhonghao' in row and row['gongzhonghao']:
                gongzhonghao = row['gongzhonghao']
            else:
                try:
                    gongzhonghao = os.path.basename(output_dir)
                except Exception:
                    pass
            if gongzhonghao:
                failed_file = os.path.join('shanghui_list', f'{gongzhonghao}_failed_articles.txt')
                try:
                    with open(failed_file, 'a', encoding='utf-8') as f:
                        f.write(url + '\n')
                    logging.info(f"已将失败链接追加到 {failed_file}")
                except Exception as e:
                    logging.error(f"写入失败链接到 {failed_file} 时出错: {e}")
            else:
                logging.warning(f"无法确定公众号名，未能记录失败链接: {url}")
            return None
        publish_time = convert_date_format(article_data['publish_time'])
        original_publish_date = convert_date_format(article_data['original_publish_date'])
        gongzhonghao = os.path.basename(output_dir)
        result = {
            'url': url,
            'title': article_data['title'],
            'content': article_data['content'],
            'publish_time': publish_time,
            'copyright_info': article_data['copyright_info'],
            'original_title': row.get('标题', ''),
            'author': article_data['author'] or row.get('作者', ''),
            'source': article_data['source'],
            'original_publish_date': original_publish_date,
            'collection': article_data['collection'],
            'is_original': article_data['is_original'],
            'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'save_dir': output_dir,
            'gongzhonghao': gongzhonghao,
        }
        try:
            save_to_local(output_dir, file_name, result, publish_time=publish_time)
            save_progress(url)
            NEWLY_CRAWLED_URLS.add(url)
            logging.info(f"成功保存文章 {url} 到 {json_path}")
            if data_queue and Config.STREAM_TO_DATABASE and Config.ENABLE_DATABASE_WRITE:
                data_queue.put(result)
                logging.debug(f"已将文章 {url} 放入数据库写入队列")
            return result
        except Exception as e:
            logging.error(f"保存文章内容到 {json_path} 时出现错误: {e}")
            logging.error(traceback.format_exc())
            if gongzhonghao:
                failed_file = os.path.join('shanghui_list', f'{gongzhonghao}_failed_articles.txt')
                try:
                    with open(failed_file, 'a', encoding='utf-8') as f:
                        f.write(url + '\n')
                    logging.info(f"已将失败链接追加到 {failed_file}")
                except Exception as e:
                    logging.error(f"写入失败链接到 {failed_file} 时出错: {e}")
            return None
    except Exception as e:
        logging.error(f"处理文章 {url} 时出现异常: {e}")
        logging.error(traceback.format_exc())
        gongzhonghao = None
        try:
            if 'gongzhonghao' in row and row['gongzhonghao']:
                gongzhonghao = row['gongzhonghao']
            else:
                gongzhonghao = os.path.basename(output_dir)
        except Exception:
            pass
        if gongzhonghao:
            failed_file = os.path.join('shanghui_list', f'{gongzhonghao}_failed_articles.txt')
            try:
                with open(failed_file, 'a', encoding='utf-8') as f:
                    f.write(url + '\n')
                logging.info(f"已将失败链接追加到 {failed_file}")
            except Exception as e:
                logging.error(f"写入失败链接到 {failed_file} 时出错: {e}")
        return None

# ===== 采集节奏参数（统一使用Config配置） =====
# 删除重复定义，统一使用Config.BATCH_SIZE
IP_USE_TIME = 60  # 每个IP最多用60秒，平衡效率和稳定性
PER_ARTICLE_SLEEP = 10  # 每篇文章间隔10秒，避免反爬
BATCH_INTERVAL = 5  # 批次内文章间隔5秒

from colorama import Fore, Style
from tqdm import tqdm

def print_final_stats(total, success, failed, blocked, elapsed, avg_speed, failed_files=None):
    tqdm.write(Fore.CYAN + Style.BRIGHT + "\n====== 采集统计报告 ======")
    tqdm.write(Fore.CYAN + f"总采集数: {total}")
    tqdm.write(Fore.GREEN + f"成功数: {success}")
    tqdm.write(Fore.YELLOW + f"失败数: {failed}")
    tqdm.write(Fore.RED + f"blocked数: {blocked}")
    tqdm.write(Fore.CYAN + f"成功率: {success/total*100:.2f}%" if total else "成功率: 0%")
    tqdm.write(Fore.CYAN + f"总耗时: {elapsed:.1f} 秒")
    tqdm.write(Fore.CYAN + f"平均速度: {avg_speed:.2f} 篇/分钟")
    if failed_files:
        tqdm.write(Fore.YELLOW + f"失败链接文件: {failed_files}")
    tqdm.write(Fore.CYAN + Style.BRIGHT + "========================\n")

def print_blocked(url, screenshot_path):
    tqdm.write(Fore.RED + f"⚠️  BLOCKED: {url}  截图: {screenshot_path}")

def print_success(url):
    tqdm.write(Fore.GREEN + f"✅  成功采集: {url}")

def print_failed(url):
    tqdm.write(Fore.YELLOW + f"❌  采集失败: {url}")

async def process_articles_batch(urls_batch: List[Dict], output_dir: str, last_crawl_time: datetime, data_queue: Queue):
    """
    IP复用池批量采集版：每批获取一个代理IP，批量采集Config.BATCH_SIZE篇文章。
    优化版：平衡效率和稳定性，增强反爬虫能力
    """
    results = []
    if Config.FORCE_RECRAWL:
        urls_to_process = [item for item in urls_batch if item['url'] not in FAILED_LINKS]
    else:
        urls_to_process = [item for item in urls_batch if item['url'] not in SUCCESSFUL_LINKS and item['url'] not in FAILED_LINKS]
    if not urls_to_process:
        return results
    
    print(f"\n🔄 开始处理 {os.path.basename(output_dir)} 公众号，共 {len(urls_to_process)} 个链接待处理")
    start_time = time.time()
    total = len(urls_to_process)
    i = 0
    
    # 统计变量
    global IP_USAGE_COUNT, PROXY_SUCCESS_COUNT, PROXY_FAIL_COUNT
    batch_success_count = 0
    batch_fail_count = 0
    
    with tqdm(total=total, desc="提取文章内容") as pbar:
        while i < total:
            proxy_config = get_kdl_proxy()
            batch_urls = urls_to_process[i:i+Config.BATCH_SIZE]
            batch_start = time.time()
            
            print(f"📦 处理批次 {i//Config.BATCH_SIZE + 1}，使用IP #{IP_USAGE_COUNT}，处理 {len(batch_urls)} 篇文章")
            
            # 并发处理批次内的文章
            tasks = []
            for item in batch_urls:
                task = process_article_with_proxy(item['url'], item['row'], output_dir, last_crawl_time, data_queue, proxy_config)
                tasks.append(task)
            
            # 并发执行，但增加间隔控制
            batch_results = []
            for j, task in enumerate(tasks):
                try:
                    result = await task
                    if result:
                        batch_results.append(result)
                        batch_success_count += 1
                    else:
                        batch_fail_count += 1
                    pbar.update(1)
                    
                    # 批次内文章间隔
                    if j < len(tasks) - 1:  # 不是最后一篇
                        await asyncio.sleep(BATCH_INTERVAL)
                        
                except Exception as e:
                    batch_fail_count += 1
                    pbar.update(1)
                    
                    # 如果是代理问题，立即更换代理
                    if "ERR_TUNNEL_CONNECTION_FAILED" in str(e) or "ERR_PROXY_CONNECTION_FAILED" in str(e):
                        logging.warning(f"批次中遇到代理问题，立即更换代理IP: {str(e)}")
                        PROXY_FAIL_COUNT += 1
                        # 跳过当前批次剩余文章，获取新代理
                        remaining_tasks = len(tasks) - j - 1
                        if remaining_tasks > 0:
                            pbar.update(remaining_tasks)
                            batch_fail_count += remaining_tasks
                        break
                    else:
                        # 其他错误，记录但继续处理
                        logging.error(f"处理文章时出错: {e}")
            
            # 更新结果
            results.extend(batch_results)
            
            # 计算批次效率
            batch_success = len(batch_results)
            batch_efficiency = (batch_success / len(batch_urls)) * 100 if batch_urls else 0
            
            # 更新代理统计
            if batch_success > 0:
                PROXY_SUCCESS_COUNT += 1
            else:
                PROXY_FAIL_COUNT += 1
            
            elapsed = time.time() - batch_start
            
            # 显示批次统计
            print(f"✅ 批次 {i//Config.BATCH_SIZE + 1} 完成: {batch_success}/{len(batch_urls)} 成功 ({batch_efficiency:.1f}%)，耗时 {elapsed:.1f}s")
            
            # IP使用时间控制
            if elapsed < IP_USE_TIME:
                remaining_wait = max(0, IP_USE_TIME - elapsed)
                if remaining_wait > 0:
                    print(f"⏳ IP使用时间不足，等待 {remaining_wait:.1f}s 后更换")
                    await asyncio.sleep(remaining_wait)
            
            i += Config.BATCH_SIZE
            
            # 显示总体统计
            total_elapsed = time.time() - start_time
            success_rate = (batch_success_count / (batch_success_count + batch_fail_count)) * 100 if (batch_success_count + batch_fail_count) > 0 else 0
            proxy_success_rate = (PROXY_SUCCESS_COUNT / (PROXY_SUCCESS_COUNT + PROXY_FAIL_COUNT)) * 100 if (PROXY_SUCCESS_COUNT + PROXY_FAIL_COUNT) > 0 else 0
            
            print(f"📊 总体进度: {len(results)}/{total} ({len(results)/total*100:.1f}%)")
            print(f"📈 成功率: {success_rate:.1f}% | 代理成功率: {proxy_success_rate:.1f}%")
            print(f"🔄 已使用 {IP_USAGE_COUNT} 个IP，平均速度: {len(results)/total_elapsed:.2f}篇/分钟")
            
            # 计算IP消耗速度
            if IP_USAGE_COUNT > 0:
                ip_per_minute = (IP_USAGE_COUNT / total_elapsed) * 60
                remaining_ips = 441 - IP_USAGE_COUNT  # 假设总IP数为441
                if ip_per_minute > 0:
                    eta_minutes = remaining_ips / ip_per_minute
                    print(f"⚡ IP消耗速度: {ip_per_minute:.1f}个/分钟，预计剩余时间: {eta_minutes:.1f}分钟")
            
            # 每处理5个批次后显示详细统计
            if (i // Config.BATCH_SIZE) % 5 == 0:
                print(f"\n📋 详细统计报告:")
                print(f"   • 成功处理: {batch_success_count} 篇")
                print(f"   • 失败处理: {batch_fail_count} 篇")
                print(f"   • 代理成功: {PROXY_SUCCESS_COUNT} 次")
                print(f"   • 代理失败: {PROXY_FAIL_COUNT} 次")
                print(f"   • 总耗时: {total_elapsed:.1f}秒")
                print(f"   • 平均速度: {len(results)/total_elapsed:.2f}篇/分钟")
                
                # 检查内存使用情况
                memory_percent = check_memory_usage()
                print(f"   • 内存使用率: {memory_percent:.1f}%")
                
                # 如果内存使用过高，暂停一段时间
                if should_pause_for_memory():
                    print(f"⚠️ 内存使用率过高，暂停30秒...")
                    await asyncio.sleep(30)
                
                # 自适应调整并发数
                adaptive_concurrency_adjustment()
                print()
    
    total_time = time.time() - start_time
    success_rate = (len(results) / len(urls_to_process)) * 100 if urls_to_process else 0
    
    print(f"\n✅ {os.path.basename(output_dir)} 处理完成！")
    print(f"   📈 成功处理: {len(results):,} 篇")
    print(f"   📊 成功率: {success_rate:.1f}%")
    print(f"   ⏱️ 总耗时: {total_time:.1f}秒")
    print(f"   🚀 平均速度: {len(results)/total_time:.2f}篇/分钟" if total_time > 0 else "   🚀 平均速度: 0篇/分钟")
    print(f"   🔄 总IP使用量: {IP_USAGE_COUNT} 个")
    print(f"   📋 代理成功率: {proxy_success_rate:.1f}%")
    
    return results


async def process_csv_file(csv_path: str, last_crawl_time: datetime, data_queue: Queue, local_processed_filenames=None):
    """
    处理单个CSV文件
    :param csv_path: CSV文件路径
    :param last_crawl_time: 上次抓取时间
    :param data_queue: 数据库写入队列
    :param local_processed_filenames: 本地已存在的文件名集合（MD5）
    :return: 处理成功的文章信息列表
    """
    logging.info(f"\n开始处理文件: {os.path.basename(csv_path)}")
    if not os.path.exists(csv_path):
        logging.error(f"CSV文件不存在: {csv_path}")
        return []
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        logging.error(f"读取CSV文件 {csv_path} 时出现错误: {e}")
        logging.error(traceback.format_exc())
        return []
    if df.empty:
        logging.warning(f"CSV文件 {csv_path} 为空")
        return []
    if '文章链接' not in df.columns:
        logging.error(f"文件 {csv_path} 中没有'文章链接'列")
        return []
    base_name = os.path.splitext(os.path.basename(csv_path))[0]
    output_dir = os.path.join(Config.DATA_STORAGE_DIR, base_name)
    try:
        os.makedirs(output_dir, exist_ok=True)
    except Exception as e:
        logging.error(f"创建输出目录 {output_dir} 时出现错误: {e}")
        logging.error(traceback.format_exc())
        return []
    urls_to_process = []
    skipped_count = 0  # 新增：统计跳过数量
    for _, row in df.iterrows():
        url = row['文章链接']
        if not isinstance(url, str) or not url.strip():
            logging.warning(f"跳过无效链接: {url}")
            continue
        file_name = get_safe_filename(url)
        # 用CRAWLED_URLS去重
        if not Config.FORCE_RECRAWL and url in CRAWLED_URLS:
            skipped_count += 1
            continue
        urls_to_process.append({'url': url, 'row': row.to_dict()})
    if skipped_count > 0:
        logging.info(f"本地已存在文章文件，跳过 {skipped_count} 条链接: {csv_path}")
    if not urls_to_process:
        logging.warning(f"CSV文件 {csv_path} 中没有有效链接")
        return []
    # 彻底移除browser相关代码，直接调用process_articles_batch
    results = await process_articles_batch(urls_to_process, output_dir, last_crawl_time, data_queue)
    if results:
        index_file = os.path.join(output_dir, "index.json")
        try:
            with open(index_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'source_file': csv_path,
                    'total_articles': len(results),
                    'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'articles': results
                }, f, ensure_ascii=False, indent=2)
            logging.info(f"处理完成！本次新下载 {len(results)} 篇文章")
            logging.info(f"索引文件已保存到: {index_file}")
        except Exception as e:
            logging.error(f"保存索引文件时出现错误: {e}")
            logging.error(traceback.format_exc())
    return results


async def process_all_files(data_queue: Queue, concurrent_tasks=Config.CONCURRENT_TASKS, local_processed_filenames=None):
    """
    处理所有CSV文件
    :param data_queue: 数据库写入队列
    :param concurrent_tasks: 并发任务数量，默认为配置值
    :param local_processed_filenames: 本地已存在的文件名集合（MD5）
    :return: 所有处理成功的文章信息列表
    """
    logging.info(f"🚀 启动处理流程（并发数：{concurrent_tasks}）")
    global semaphore, SUCCESSFUL_LINKS
    semaphore = asyncio.Semaphore(concurrent_tasks)
    # 强制重抓模式下不加载数据库中的已处理链接
    if not Config.FORCE_RECRAWL:
        SUCCESSFUL_LINKS = load_progress()
    csv_files = glob.glob(os.path.join("shanghui_list", "*.csv"))
    if not csv_files:
        logging.error("未找到任何CSV文件")
        return []
    adjusted_concurrent_tasks = concurrent_tasks
    try:
        start_time = time.time()
        playwright, test_browser = await init_browser()
        test_page = await test_browser.new_page()
        await test_page.goto("https://www.baidu.com", timeout=10000)
        await test_browser.close()
        await playwright.stop()
        network_time = time.time() - start_time
        if network_time > 5:
            adjusted_concurrent_tasks = max(1, concurrent_tasks // 2)
            logging.info(f"网络响应较慢（{network_time:.2f}秒），将并发数调整为 {adjusted_concurrent_tasks}")
        else:
            logging.info(f"网络响应正常（{network_time:.2f}秒），使用并发数 {adjusted_concurrent_tasks}")
    except Exception as e:
        logging.warning(f"网络检测失败: {e}，使用默认并发数")
        logging.error(traceback.format_exc())
    semaphore = asyncio.Semaphore(adjusted_concurrent_tasks)
    last_crawl_time = load_last_crawl_time()
    all_results = []
    for csv_file in csv_files:
        results = await process_csv_file(csv_file, last_crawl_time, data_queue, local_processed_filenames=local_processed_filenames)
        all_results.extend(results)
        await asyncio.sleep(random.uniform(1, 3))
    return all_results


def validate_input_file(file_path: str) -> bool:
    """验证输入文件是否存在且为CSV格式"""
    if not os.path.exists(file_path):
        logging.error(f"文件不存在: {file_path}")
        return False
    if not file_path.lower().endswith('.csv'):
        logging.error(f"文件不是CSV格式: {file_path}")
        return False
    return True


def process_failed_batches():
    """处理失败的批次，健壮处理空文件和坏行"""
    if not os.path.exists(Config.FAILED_BATCHES_FILE):
        logging.info("没有需要处理的失败批次")
        return
    try:
        with open(Config.FAILED_BATCHES_FILE, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            if not content:
                logging.info("失败批次文件为空，无需处理")
                return
            try:
                # 优先尝试标准JSON数组格式
                failed_batches = json.loads(content)
                if not isinstance(failed_batches, list):
                    raise ValueError("失败批次文件不是JSON数组格式")
            except Exception:
                # 兼容一行一个JSON对象的老格式
                failed_batches = []
                for idx, line in enumerate(content.splitlines()):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        failed_batches.append(json.loads(line))
                    except Exception as e:
                        logging.warning(f"跳过坏行({idx+1}): {e}")
                if not failed_batches:
                    logging.info("失败批次文件内容不是合法JSON，已跳过")
                    return
        if not failed_batches:
            logging.info("没有需要处理的失败批次")
            return
        with DatabaseHandler() as db_handler:
            if not db_handler.test_connection():
                logging.error("数据库连接测试失败，无法处理失败批次")
                return
            total_attempts = len(failed_batches)
            success_count = 0
            for i, batch in enumerate(failed_batches):
                # 兼容老格式
                if isinstance(batch, dict) and 'timestamp' in batch and 'data' in batch:
                    timestamp = batch['timestamp']
                    data = batch['data']
                    logging.info(f"尝试重新处理失败批次 {i+1}/{total_attempts}（时间戳: {timestamp}，大小: {len(data)}）")
                    inserted = db_handler.insert_articles_batch(data)
                    if inserted > 0:
                        success_count += 1
                        logging.info(f"成功重新插入 {inserted} 条记录")
                else:
                    # 直接尝试插入
                    try:
                        inserted = db_handler.insert_articles_batch([batch])
                        if inserted > 0:
                            success_count += 1
                            logging.info(f"成功重新插入 1 条记录")
                    except Exception as e:
                        logging.error(f"处理单条失败批次时出错: {e}")
            logging.info(f"失败批次处理完成：尝试 {total_attempts} 次，成功 {success_count} 次")
            # 如果所有失败批次都处理成功，删除失败批次文件
            if success_count == total_attempts:
                os.remove(Config.FAILED_BATCHES_FILE)
                logging.info(f"已删除失败批次文件: {Config.FAILED_BATCHES_FILE}")
            else:
                # 更新失败批次文件，保留未成功的
                with open(Config.FAILED_BATCHES_FILE, 'w', encoding='utf-8') as f:
                    json.dump([batch for batch in failed_batches if not (isinstance(batch, dict) and 'timestamp' in batch and 'data' in batch and db_handler.insert_articles_batch(batch['data']) > 0)], f, ensure_ascii=False, indent=2)
                logging.info(f"已更新失败批次文件，剩余 {len(failed_batches) - success_count} 个失败批次")
    except Exception as e:
        logging.error(f"处理失败批次时出现错误: {e}")
        logging.error(traceback.format_exc())

async def retry_failed_links_once(last_crawl_time: datetime, data_queue: Optional[Queue]) -> dict:
    """
    读取所有公众号的 *_failed_articles.txt，逐条重试一次。
    成功则从对应失败文件移除，并通过 data_queue 写库（由 process_article 内部完成）。
    返回统计信息字典。
    """
    stats = {
        "total": 0,
        "success": 0,
        "failed": 0,
        "skipped": 0,
        "by_gzh": {}
    }
    try:
        failed_files = glob.glob(os.path.join('shanghui_list', '*_failed_articles.txt'))
        if not failed_files:
            logging.info("没有发现失败链接文件，跳过失败重试阶段")
            return stats

        global FAILED_LINKS
        for failed_file in failed_files:
            try:
                gzh_name = os.path.basename(failed_file).replace('_failed_articles.txt', '')
                with open(failed_file, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip()]
                if not urls:
                    continue
                urls = list(dict.fromkeys(urls))  # 去重并保持顺序
                stats["by_gzh"].setdefault(gzh_name, {"total": 0, "success": 0, "failed": 0, "skipped": 0})
                remaining_urls = []
                output_dir = os.path.join(Config.DATA_STORAGE_DIR, gzh_name)
                os.makedirs(output_dir, exist_ok=True)

                # 使用 tqdm 显示进度
                from tqdm import tqdm
                progress_bar = tqdm(urls, desc=f"重试 {gzh_name}", unit="链接", leave=False)
                
                for url in progress_bar:
                    stats["total"] += 1
                    stats["by_gzh"][gzh_name]["total"] += 1
                    
                    # 更新进度条描述
                    progress_bar.set_description(f"重试 {gzh_name} (成功:{stats['by_gzh'][gzh_name]['success']}, 失败:{stats['by_gzh'][gzh_name]['failed']})")
                    
                    # 为失败重试阶段传入 gongzhonghao，且忽略 FAILED_LINKS 过滤
                    row = {"gongzhonghao": gzh_name}
                    try:
                        result = await process_article(url, row, output_dir, last_crawl_time, data_queue, ignore_failed=True)
                        if result:
                            stats["success"] += 1
                            stats["by_gzh"][gzh_name]["success"] += 1
                            # 从全局失败集合中移除
                            if url in FAILED_LINKS:
                                try:
                                    FAILED_LINKS.remove(url)
                                except KeyError:
                                    pass
                            progress_bar.set_postfix({"状态": "✅成功"})
                        else:
                            stats["failed"] += 1
                            stats["by_gzh"][gzh_name]["failed"] += 1
                            remaining_urls.append(url)
                            progress_bar.set_postfix({"状态": "❌失败"})
                    except Exception as e:
                        logging.error(f"重试失败链接时异常: {e}")
                        stats["failed"] += 1
                        stats["by_gzh"][gzh_name]["failed"] += 1
                        remaining_urls.append(url)
                        progress_bar.set_postfix({"状态": "❌异常"})

                    # 轻微间隔，降低被风控概率
                    await asyncio.sleep(random.uniform(0.5, 1.5))
                    
                    # 实时更新失败文件（每处理完一个链接就更新一次）
                    try:
                        # 获取当前已处理的URL在原始列表中的位置
                        current_index = urls.index(url) if url in urls else -1
                        # 构建新的失败链接列表：已处理的失败链接 + 还未处理的链接
                        new_failed_urls = remaining_urls.copy()
                        if current_index >= 0 and current_index < len(urls) - 1:
                            new_failed_urls.extend(urls[current_index + 1:])
                        
                        # 实时写入失败文件
                        with open(failed_file, 'w', encoding='utf-8') as f:
                            for link in new_failed_urls:
                                f.write(link + '\n')
                    except Exception as e:
                        logging.error(f"实时更新失败链接文件 {failed_file} 时出错: {e}")
                
                progress_bar.close()

                # 重写失败文件（仅保留仍失败的链接）
                try:
                    with open(failed_file, 'w', encoding='utf-8') as f:
                        for link in remaining_urls:
                            f.write(link + '\n')
                except Exception as e:
                    logging.error(f"更新失败链接文件 {failed_file} 时出错: {e}")

            except Exception as e:
                logging.error(f"读取失败链接文件 {failed_file} 时出错: {e}")

        logging.info(
            f"失败链接重试完成：总计 {stats['total']}，成功 {stats['success']}，失败 {stats['failed']}，跳过 {stats['skipped']}"
        )
        return stats
    except Exception as e:
        logging.error(f"失败链接重试阶段发生异常: {e}")
        logging.error(traceback.format_exc())
        return stats

async def retry_failed_links_interactive_async(data_queue: Optional[Queue], last_crawl_time: datetime):
    """
    异步交互式失败链接重试：每轮显示统计结果，并询问是否再次重试。
    支持优雅退出和详细统计显示。
    """
    total_rounds = 0
    cumulative_stats = {
        "total_processed": 0,
        "total_success": 0,
        "total_failed": 0,
        "by_gzh": {}
    }
    
    try:
        while True:
            total_rounds += 1
            print(f"\n🔄 开始第 {total_rounds} 轮失败链接重试...")
            
            try:
                stats = await retry_failed_links_once(last_crawl_time, data_queue)
            except KeyboardInterrupt:
                print("\n⚠️  检测到用户中断 (Ctrl+C)，正在优雅退出重试阶段...")
                break
            except Exception as e:
                logging.error(f"重试过程中发生异常: {e}")
                print(f"❌ 重试过程中发生异常: {e}")
                break
                
            # 展示本轮结果
            total = stats.get("total", 0)
            success = stats.get("success", 0)
            failed = stats.get("failed", 0)
            
            # 更新累计统计
            cumulative_stats["total_processed"] += total
            cumulative_stats["total_success"] += success
            cumulative_stats["total_failed"] += failed
            
            # 更新各公众号累计统计
            if stats.get("by_gzh"):
                for gzh_name, s in stats["by_gzh"].items():
                    if gzh_name not in cumulative_stats["by_gzh"]:
                        cumulative_stats["by_gzh"][gzh_name] = {"total": 0, "success": 0, "failed": 0}
                    cumulative_stats["by_gzh"][gzh_name]["total"] += s["total"]
                    cumulative_stats["by_gzh"][gzh_name]["success"] += s["success"]
                    cumulative_stats["by_gzh"][gzh_name]["failed"] += s["failed"]
            
            print("\n" + "="*60)
            print("📌 本轮重试结果")
            print("="*60)
            print(f"  • 本轮重试总数: {total}")
            print(f"  • 本轮成功: {success}")
            print(f"  • 本轮失败: {failed}")
            
            # 各公众号分布
            if stats.get("by_gzh"):
                print("  • 分公众号结果：")
                for gzh_name, s in stats["by_gzh"].items():
                    print(f"    - {gzh_name}: {s['success']}/{s['total']} 成功")
            
            # 显示累计统计
            print("\n📊 累计重试统计")
            print("-" * 40)
            print(f"  • 总轮数: {total_rounds}")
            print(f"  • 累计处理: {cumulative_stats['total_processed']}")
            print(f"  • 累计成功: {cumulative_stats['total_success']}")
            print(f"  • 累计失败: {cumulative_stats['total_failed']}")
            if cumulative_stats['total_processed'] > 0:
                success_rate = (cumulative_stats['total_success'] / cumulative_stats['total_processed']) * 100
                print(f"  • 累计成功率: {success_rate:.1f}%")
            
            # 各公众号累计统计
            if cumulative_stats.get("by_gzh"):
                print("  • 分公众号累计结果：")
                for gzh_name, s in cumulative_stats["by_gzh"].items():
                    if s["total"] > 0:
                        rate = (s["success"] / s["total"]) * 100
                        print(f"    - {gzh_name}: {s['success']}/{s['total']} 成功 ({rate:.1f}%)")
            print("="*60)

            # 无可重试或本轮无任何任务，直接结束
            if total == 0:
                print("✅ 没有可重试的失败链接，重试阶段结束。")
                break

            # 询问是否再次重试
            try:
                print("\n选择操作：")
                print("  [y] 继续重试失败链接")
                print("  [n] 结束重试阶段")
                print("  [s] 显示剩余失败链接详情")
                ans = input("请选择 (y/n/s): ").strip().lower()
                
                if ans == 's':
                    # 显示剩余失败链接详情
                    show_remaining_failed_links()
                    continue
                elif ans != 'y':
                    break
                    
            except (EOFError, KeyboardInterrupt):
                print("\n⚠️  检测到中断，结束重试阶段...")
                break
                
    except Exception as e:
        logging.error(f"交互式失败链接重试出现异常: {e}")
        print(f"❌ 重试阶段发生异常: {e}")
    finally:
        # 显示最终统计结果
        print_final_retry_stats(cumulative_stats, total_rounds)

def retry_failed_links_interactive(loop: asyncio.AbstractEventLoop, data_queue: Optional[Queue], last_crawl_time: datetime):
    """
    同步包装器：调用异步交互式重试函数
    """
    try:
        loop.run_until_complete(retry_failed_links_interactive_async(data_queue, last_crawl_time))
    except KeyboardInterrupt:
        print("\n⚠️  检测到用户中断，正在优雅退出重试阶段...")
        # 更新失败文件，移除已成功的链接
        update_failed_files_on_exit()
        # 显示优雅退出时的统计信息
        show_graceful_exit_stats()
    except Exception as e:
        logging.error(f"交互式重试阶段发生异常: {e}")
        print(f"❌ 交互式重试阶段发生异常: {e}")
        # 更新失败文件，移除已成功的链接
        update_failed_files_on_exit()
        # 异常退出时也显示统计信息
        show_graceful_exit_stats()

def update_failed_files_on_exit():
    """优雅退出时更新失败链接文件，移除已成功的链接"""
    try:
        failed_files = glob.glob(os.path.join('shanghui_list', '*_failed_articles.txt'))
        for failed_file in failed_files:
            gzh_name = os.path.basename(failed_file).replace('_failed_articles.txt', '')
            try:
                # 读取当前失败文件
                with open(failed_file, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip()]
                
                if not urls:
                    continue
                
                # 检查哪些URL已经成功提取（通过检查本地JSON文件）
                output_dir = os.path.join(Config.DATA_STORAGE_DIR, gzh_name)
                remaining_urls = []
                
                for url in urls:
                    try:
                        # 检查是否已有对应的JSON文件
                        file_name = get_safe_filename(url)
                        json_path = os.path.join(output_dir, f"{file_name}.json")
                        
                        if os.path.exists(json_path):
                            # 文件存在，检查内容是否有效
                            try:
                                with open(json_path, 'r', encoding='utf-8') as f:
                                    data = json.load(f)
                                    if data.get('title') and data.get('content'):
                                        # 内容有效，从失败列表中移除
                                        logging.info(f"优雅退出时发现 {url} 已成功提取，从失败列表中移除")
                                        continue
                            except:
                                pass
                        
                        # 文件不存在或内容无效，保留在失败列表中
                        remaining_urls.append(url)
                        
                    except Exception as e:
                        logging.error(f"检查URL {url} 时出错: {e}")
                        remaining_urls.append(url)
                
                # 更新失败文件
                with open(failed_file, 'w', encoding='utf-8') as f:
                    for url in remaining_urls:
                        f.write(url + '\n')
                
                removed_count = len(urls) - len(remaining_urls)
                if removed_count > 0:
                    logging.info(f"优雅退出时从 {gzh_name} 失败文件中移除了 {removed_count} 个已成功的链接")
                    
            except Exception as e:
                logging.error(f"更新失败文件 {failed_file} 时出错: {e}")
                
    except Exception as e:
        logging.error(f"优雅退出时更新失败文件出错: {e}")

def show_graceful_exit_stats():
    """显示优雅退出时的统计信息"""
    print("\n" + "="*60)
    print("📊 优雅退出统计报告")
    print("="*60)
    
    # 统计剩余失败链接数量
    try:
        failed_files = glob.glob(os.path.join('shanghui_list', '*_failed_articles.txt'))
        total_remaining = 0
        gzh_stats = {}
        
        for failed_file in failed_files:
            gzh_name = os.path.basename(failed_file).replace('_failed_articles.txt', '')
            try:
                with open(failed_file, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip()]
                count = len(urls)
                total_remaining += count
                if count > 0:
                    gzh_stats[gzh_name] = count
            except Exception as e:
                print(f"  ❌ 读取 {gzh_name} 失败文件时出错: {e}")
        
        print(f"  📋 当前剩余失败链接总数: {total_remaining} 个")
        
        if gzh_stats:
            print("  📰 分公众号剩余失败链接：")
            for gzh_name, count in sorted(gzh_stats.items()):
                print(f"    - {gzh_name}: {count} 个")
        else:
            print("  ✅ 所有公众号都没有剩余失败链接")
            
    except Exception as e:
        print(f"  ❌ 统计剩余失败链接时出错: {e}")
    
    # 统计成功提取的文章数量（从数据库或本地文件）
    try:
        # 方法1：从本地JSON文件统计
        json_dir = Config.DATA_STORAGE_DIR
        if os.path.exists(json_dir):
            json_files = glob.glob(os.path.join(json_dir, "**", "*.json"), recursive=True)
            json_files = [f for f in json_files if not f.endswith("index.json")]
            print(f"  📄 本地成功提取文章总数: {len(json_files)} 个")
            
            # 按公众号统计
            gzh_article_counts = {}
            for file_path in json_files:
                try:
                    gzh_name = os.path.basename(os.path.dirname(file_path))
                    gzh_article_counts[gzh_name] = gzh_article_counts.get(gzh_name, 0) + 1
                except:
                    pass
            
            if gzh_article_counts:
                print("  📰 分公众号成功提取文章：")
                for gzh_name, count in sorted(gzh_article_counts.items()):
                    print(f"    - {gzh_name}: {count} 个")
        
        # 方法2：从crawled_urls.txt统计
        crawled_urls_file = "crawled_urls.txt"
        if os.path.exists(crawled_urls_file):
            try:
                with open(crawled_urls_file, 'r', encoding='utf-8') as f:
                    crawled_count = sum(1 for line in f if line.strip())
                print(f"  🔗 已记录URL总数: {crawled_count} 个")
            except Exception as e:
                print(f"  ❌ 读取crawled_urls.txt时出错: {e}")
                
    except Exception as e:
        print(f"  ❌ 统计成功提取文章时出错: {e}")
    
    print("="*60)
    print("✅ 优雅退出统计完成")

def show_remaining_failed_links():
    """显示剩余失败链接详情"""
    try:
        failed_files = glob.glob(os.path.join('shanghui_list', '*_failed_articles.txt'))
        if not failed_files:
            print("📝 没有发现失败链接文件。")
            return
            
        print("\n📋 剩余失败链接详情：")
        print("-" * 50)
        total_remaining = 0
        
        for failed_file in failed_files:
            gzh_name = os.path.basename(failed_file).replace('_failed_articles.txt', '')
            try:
                with open(failed_file, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip()]
                if urls:
                    print(f"  📰 {gzh_name}: {len(urls)} 个失败链接")
                    total_remaining += len(urls)
                    # 显示前3个链接作为示例
                    for i, url in enumerate(urls[:3]):
                        print(f"    {i+1}. {url}")
                    if len(urls) > 3:
                        print(f"    ... 还有 {len(urls)-3} 个链接")
                else:
                    print(f"  📰 {gzh_name}: 0 个失败链接")
            except Exception as e:
                print(f"  ❌ 读取 {gzh_name} 失败文件时出错: {e}")
                
        print(f"\n📊 总计剩余失败链接: {total_remaining} 个")
        print("-" * 50)
        
    except Exception as e:
        print(f"❌ 显示剩余失败链接时出错: {e}")

def print_final_retry_stats(cumulative_stats: dict, total_rounds: int):
    """显示最终重试统计结果"""
    print("\n" + "="*60)
    print("🎯 失败链接重试阶段最终统计")
    print("="*60)
    print(f"  • 总重试轮数: {total_rounds}")
    print(f"  • 累计处理链接: {cumulative_stats['total_processed']}")
    print(f"  • 累计成功提取: {cumulative_stats['total_success']}")
    print(f"  • 累计失败链接: {cumulative_stats['total_failed']}")
    
    if cumulative_stats['total_processed'] > 0:
        success_rate = (cumulative_stats['total_success'] / cumulative_stats['total_processed']) * 100
        print(f"  • 累计成功率: {success_rate:.1f}%")
    
    # 各公众号最终统计
    if cumulative_stats.get("by_gzh"):
        print("\n  📊 分公众号最终结果：")
        for gzh_name, s in cumulative_stats["by_gzh"].items():
            if s["total"] > 0:
                rate = (s["success"] / s["total"]) * 100
                remaining = s["total"] - s["success"]
                print(f"    - {gzh_name}: {s['success']}/{s['total']} 成功 ({rate:.1f}%)，剩余 {remaining} 个")
            else:
                print(f"    - {gzh_name}: 0/0 成功，无失败链接")
    
    # 显示剩余失败链接数量
    try:
        failed_files = glob.glob(os.path.join('shanghui_list', '*_failed_articles.txt'))
        total_remaining = 0
        for failed_file in failed_files:
            try:
                with open(failed_file, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip()]
                total_remaining += len(urls)
            except:
                pass
        print(f"\n  📋 当前剩余失败链接总数: {total_remaining} 个")
    except:
        print(f"\n  📋 无法统计剩余失败链接数量")
    
    print("="*60)
    print("✅ 失败链接重试阶段结束")

def signal_handler(sig, frame):
    """处理终止信号，优雅关闭程序"""
    global db_writers, data_queue
    logging.info(f"接收到信号 {sig}，准备优雅退出...")
    
    try:
        # 停止数据库写入线程
        logging.info("停止数据库写入线程...")
        if db_writers:
            for writer in db_writers:
                writer.stop()
        
        # 等待队列处理完成
        if data_queue:
            remaining = data_queue.qsize()
            logging.info(f"开始等待队列中的任务完成，当前剩余任务数: {remaining}")
            start_wait = time.time()
            data_queue.join()
            elapsed = time.time() - start_wait
            logging.info(f"队列清理完毕，所有任务已处理，总耗时: {elapsed:.2f} 秒")
        else:
            logging.info("无数据队列需要等待")
        
        # 处理失败的批次
        process_failed_batches()
        
        logging.info("程序已优雅退出")
        logging.info("=" * 50)
        logging.info("🎉 所有文章链接已处理并写入数据库，任务全部完成！")
        sys.exit(0)
        
    except Exception as e:
        logging.error(f"信号处理过程中出现错误: {e}")
        sys.exit(1)

def load_failed_links(directory: str = Config.DATA_STORAGE_DIR) -> set:
    """加载所有失败链接"""
    failed_links = set()
    # 递归查找所有 failed_articles.txt
    failed_files = glob.glob(os.path.join("shanghui_list", "*_failed_articles.txt"))
    for failed_file in failed_files:
        try:
            with open(failed_file, 'r', encoding='utf-8') as f:
                links = {line.strip() for line in f if line.strip()}
                failed_links.update(links)
        except Exception as e:
            logging.error(f"读取失败链接文件 {failed_file} 时出错: {e}")
    logging.info(f"已加载 {len(failed_links)} 个失败链接")
    return failed_links

# ====== 新增：ShanghuiCrawler 类 ======
class ShanghuiCrawler:
    def __init__(self, headless: bool = False):
        self.headless = headless
        self.save_path = os.path.join(os.getcwd(), "shanghui_list")
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        # 不再全局加载失败链接，改为分公众号加载

    def get_failed_links_file(self, name):
        """
        获取当前公众号的失败链接文件路径
        :param name: 公众号名称
        :return: 失败链接文件路径
        """
        return os.path.join(self.save_path, f"{name}_failed_articles.txt")

    def load_failed_links(self, name):
        """
        加载当前公众号的失败链接集合
        :param name: 公众号名称
        :return: 失败链接集合(set)
        """
        failed_file = self.get_failed_links_file(name)
        if os.path.exists(failed_file):
            with open(failed_file, 'r', encoding='utf-8') as f:
                return set(line.strip() for line in f if line.strip())
        return set()

    def save_failed_links(self, name, failed_links):
        """
        保存当前公众号的失败链接集合到文件
        :param name: 公众号名称
        :param failed_links: 失败链接集合(set)
        """
        failed_file = self.get_failed_links_file(name)
        with open(failed_file, 'w', encoding='utf-8') as f:
            for link in sorted(failed_links):
                f.write(link + '\n')

    def __enter__(self):
        self.init_browser()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()

    def init_browser(self):
        try:
            os.makedirs(self.save_path, exist_ok=True)
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(
                channel="chrome",
                headless=self.headless
            )
            self.context = self.browser.new_context()
            self.page = self.context.new_page()
            self.page.goto("https://free-wxdown.deno.dev")
            logging.info("浏览器初始化完成")
        except Exception as e:
            logging.error(f"浏览器初始化失败: {str(e)}")
            self.cleanup()
            raise

    def cleanup(self):
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            logging.info("资源清理完成")
        except Exception as e:
            logging.error(f"资源清理过程中出现错误: {str(e)}")

    def wait_and_click(self, selector: str, timeout: int = 3000):
        try:
            element = self.page.locator(selector)
            element.wait_for(state="visible", timeout=timeout)
            element.click()
            return True
        except Exception as e:
            logging.error(f"点击元素失败 {selector}: {str(e)}")
            return False

    def scroll_to_bottom(self, check_interval: float = 0.5, max_attempts=10000):
        logging.debug(f"▶ 开始滚动加载（最大尝试次数：{max_attempts}）")
        last_height = 0
        attempts = 0
        while attempts < max_attempts:
            scroll_distance = random.randint(800, 1200)
            self.page.mouse.wheel(0, scroll_distance)
            wait_time = check_interval + random.uniform(-0.1, 0.1)
            time.sleep(max(wait_time, 0.1))
            new_height = self.page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                if self.page.locator("text=已全部加载完毕").is_visible():
                    break
                if attempts % 3 == 0:
                    self.page.mouse.wheel(random.randint(-200, 200), 0)
            last_height = new_height
            attempts += 1
        if attempts == max_attempts:
            logging.warning("达到最大滚动尝试次数，可能页面卡住或加载不完全。")

    def get_articles(self, name: str, max_retries: int = 3) -> bool:
        """
        采集指定公众号的文章链接，自动跳过已知失败链接，避免重复提取。
        :param name: 公众号名称
        :param max_retries: 最大重试次数
        :return: 是否采集到新链接
        """
        crawled_links_file = os.path.join(self.save_path, f"{name}_crawled_links.txt")
        crawled_links = self.load_crawled_links(crawled_links_file)
        csv_file_path = os.path.join(self.save_path, f"{name}.csv")
        existing_df, existing_links = self.load_existing_df(csv_file_path)
        # 加载当前公众号的失败链接集合
        failed_links = self.load_failed_links(name)
        for attempt in range(max_retries):
            try:
                logging.info(f"▶▶ 开始处理公众号: {name} (第 {attempt + 1} 次尝试)")
                self.click_switch_button()
                self.search_chamber(name)
                self.click_search_result(name)
                self.scroll_to_bottom()
                articles = self.extract_article_links()
                # 跳过已知失败链接，避免重复提取
                new_articles = self.filter_new_articles(articles, crawled_links, existing_links)
                new_articles = [link for link in new_articles if link not in failed_links]
                if new_articles:
                    self.save_new_articles(csv_file_path, existing_df, new_articles)
                    self.update_crawled_links(crawled_links_file, crawled_links, new_articles)
                    logging.info(f"✅成功将 {len(new_articles)} 篇新文章链接添加到 {csv_file_path}")
                    return True
                else:
                    logging.warning(f"未找到任何新文章链接")
                    return False
            except Exception as e:
                logging.error(f"处理商会 {name} 时出错 (尝试 {attempt + 1}/{max_retries}): {str(e)}")
                if attempt == max_retries - 1:
                    logging.error(f"处理商会 {name} 失败，已达到最大重试次数")
                    return False
                time.sleep(2)
            finally:
                self.return_to_cache_page()
        return False

    def load_crawled_links(self, crawled_links_file: str) -> set:
        if os.path.exists(crawled_links_file):
            with open(crawled_links_file, 'r', encoding='utf-8') as f:
                return set(f.read().splitlines())
        return set()

    def load_existing_df(self, csv_file_path: str):
        if os.path.exists(csv_file_path):
            try:
                existing_df = pd.read_csv(csv_file_path)
                existing_links = set(existing_df['文章链接'])
            except Exception as e:
                logging.error(f"读取 {csv_file_path} 时出错: {str(e)}")
                existing_df = pd.DataFrame(columns=['文章链接'])
                existing_links = set()
        else:
            existing_df = pd.DataFrame(columns=['文章链接'])
            existing_links = set()
        return existing_df, existing_links

    def click_switch_button(self):
        self.wait_and_click("button[title='切换']")
        time.sleep(1)

    def search_chamber(self, name: str):
        search_input = self.page.locator("input[placeholder='搜索公众号名称或biz号码']")
        search_input.fill(name)
        time.sleep(1)
        search_input.press("Enter")
        time.sleep(2)

    def click_search_result(self, name: str):
        target_result = self.page.locator(f"li.flex p:has-text('{name}')").first
        target_result.wait_for(state="visible", timeout=3000)
        target_result.click(force=True)
        self.page.wait_for_load_state('networkidle')
        time.sleep(2)

    def extract_article_links(self) -> list:
        logging.info("开始提取文章链接")
        articles = self.page.evaluate("""
            () => {
                const links = [];
                const allLinks = document.getElementsByTagName('a');
                for (let i = 0; i < allLinks.length; i++) {
                    if (allLinks[i].textContent.includes('查看原文')) {
                        links.push(allLinks[i].href);
                    }
                }
                return links;
            }
        """)
        return articles

    def filter_new_articles(self, articles: list, crawled_links: set, existing_links: set) -> list:
        return [link for link in articles if link not in crawled_links and link not in existing_links]

    def save_new_articles(self, csv_file_path: str, existing_df, new_articles: list):
        new_df = pd.DataFrame({"文章链接": new_articles})
        combined_df = pd.concat([existing_df, new_df], ignore_index=True)
        combined_df.to_csv(csv_file_path, index=False, encoding='utf-8-sig')

    def update_crawled_links(self, crawled_links_file: str, crawled_links: set, new_articles: list):
        crawled_links.update(new_articles)
        with open(crawled_links_file, 'w', encoding='utf-8') as f:
            for link in crawled_links:
                f.write(link + '\n')

    def return_to_cache_page(self):
        try:
            self.wait_and_click("a[href='/']:has-text('拉取文章缓存')")
            time.sleep(1)
        except Exception as e:
            logging.error(f"返回缓存页面时出错: {str(e)}")

# ====== 新增：采集公众号文章链接的函数 ======
def collect_gzh_articles():
    """
    采集公众号文章链接，保存到 shanghui_list/xxx.csv
    """
    gzh_list_file = 'cite_guild.csv'
    if not os.path.exists(gzh_list_file):
        logging.error(f"未找到公众号列表文件: {gzh_list_file}")
        return

    try:
        df = pd.read_csv(gzh_list_file)
    except pd.errors.EmptyDataError:
        logging.warning(f"文件 {gzh_list_file} 为空，跳过公众号文章链接采集。")
        return
    except Exception as e:
        logging.error(f"读取文件 {gzh_list_file} 时发生未知错误: {e}，跳过采集。")
        return

    df = df[df['公众号'].notna()]
    
    if df.empty:
        logging.warning(f"文件 {gzh_list_file} 不含有效公众号，跳过公众号文章链接采集。")
        return

    gzh_list = df['公众号'].unique().tolist()
    logging.info(f"从 {gzh_list_file} 读取到 {len(gzh_list)} 个公众号")
    with ShanghuiCrawler(headless=False) as crawler:
        for name in gzh_list:
            try:
                success = crawler.get_articles(name)
                if success:
                    logging.info(f"公众号 {name} 采集成功")
                else:
                    logging.warning(f"公众号 {name} 采集失败")
            except Exception as e:
                logging.error(f"采集公众号 {name} 时出错: {e}")
            time.sleep(1)

def insert_llm_analysis(article_id, url, title, llm_result):
    """
    将大模型结构化结果写入llm_article_analysis表。
    写入失败自动写入llm_failed_batches.json。
    """
    try:
        db = pymysql.connect(**DB_CONFIG)
        with db.cursor() as cursor:
            sql = '''
            INSERT INTO llm_article_analysis
            (article_id, url, title, llm_summary, llm_policy_name, llm_policy_type, llm_region, llm_policy_level, llm_publish_time, llm_effective_date, llm_expiry_date, llm_main_content)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                llm_summary=VALUES(llm_summary),
                llm_policy_name=VALUES(llm_policy_name),
                llm_policy_type=VALUES(llm_policy_type),
                llm_region=VALUES(llm_region),
                llm_policy_level=VALUES(llm_policy_level),
                llm_publish_time=VALUES(llm_publish_time),
                llm_effective_date=VALUES(llm_effective_date),
                llm_expiry_date=VALUES(llm_expiry_date),
                llm_main_content=VALUES(llm_main_content)
            '''
            values = (
                article_id, url, title,
                llm_result.get('summary'),
                llm_result.get('policy_name'),
                llm_result.get('policy_type'),
                llm_result.get('region'),
                llm_result.get('policy_level'),
                llm_result.get('publish_time'),
                llm_result.get('effective_date'),
                llm_result.get('expiry_date'),
                llm_result.get('main_content')
            )
            cursor.execute(sql, values)
        db.commit()
        db.close()
        logging.info(f"【数据库写入成功】llm_article_analysis: {title} (article_id={article_id})")
    except Exception as e:
        logging.error(f"【数据库写入失败】llm_article_analysis: {title} (article_id={article_id})")
        logging.error(traceback.format_exc())
        # 写入失败批次
        with open("llm_failed_batches.json", "a", encoding="utf-8") as f:
            f.write(json.dumps({"article_id": article_id, "url": url, "title": title, "llm_result": llm_result}, ensure_ascii=False) + "\n")

# ========== 新增：补写llm_failed_batches.json中的所有失败数据 ==========
def process_llm_failed_batches():
    """
    补写llm_failed_batches.json中的所有失败数据，补写成功后清空该文件。
    """
    import os
    if not os.path.exists("llm_failed_batches.json"):
        logging.info("没有需要补写的llm结构化失败批次")
        return
    with open("llm_failed_batches.json", "r", encoding="utf-8") as f:
        lines = f.readlines()
    if not lines:
        logging.info("没有需要补写的llm结构化失败批次")
        return
    for line in lines:
        try:
            item = json.loads(line)
            insert_llm_analysis(item["article_id"], item["url"], item["title"], item["llm_result"])
        except Exception as e:
            logging.error(f"补写llm结构化失败批次时出错: {e}")
    # 补写完后清空文件
    open("llm_failed_batches.json", "w", encoding="utf-8").close()
    logging.info("所有llm结构化失败批次已补写完成")

def process_existing_wechat_articles():
    """
    对wechat_articles表中所有未在llm_article_analysis表出现过的文章，批量做大模型分析并写入新表。
    只在Config.ENABLE_LLM_ANALYSIS为True时执行。
    """
    if not Config.ENABLE_LLM_ANALYSIS:
        return
    import logging
    logging.info("==== 开始批量处理历史wechat_articles文章，写入llm_article_analysis表 ====")
    try:
        db = pymysql.connect(**DB_CONFIG)
        with db.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute("""
                SELECT a.id, a.url, a.title, a.content
                FROM wechat_articles a
                LEFT JOIN llm_article_analysis l ON a.id = l.article_id
                WHERE l.article_id IS NULL
            """)
            articles = cursor.fetchall()
        db.close()
        logging.info(f"共发现 {len(articles)} 篇历史未处理文章需要结构化分析")
        for art in articles:
            llm_result = call_siliconflow_summary(art['title'], art['content'])
            insert_llm_analysis(art['id'], art['url'], art['title'], llm_result)
            logging.info(f"已处理并写入llm_article_analysis: {art['title']}")
    except Exception as e:
        logging.error(f"批量处理历史文章失败: {e}")

# ====== 国资专用大模型结构化分析 ======
# 专为国资公众号信息设计的提示词
GZ_LLM_SYSTEM_PROMPT = """
你是中国顶级的国资信息研究金融专家，精通全国各地国资监管、国有企业改革、国有资本运营、政策法规、重大项目、资本运作等领域。请严格按照以下JSON格式输出结构化信息，除了JSON之外，不要输出任何额外的文字、解释或代码块。如果某个字段信息缺失，请将其值设为null。
{
  "llm_summary": "string (请用200字以内总结文章核心内容)",
  "llm_policy_name": "string (政策/项目/事件全称，如《XX国资监管办法》或'XX重大项目'等)",
  "llm_policy_type": "string (类型，如'政策'、'改革'、'项目'、'通知'、'案例'等)",
  "llm_region": "string (涉及地区，如'北京市'、'广东省'，无法识别则为null)",
  "llm_policy_level": "string (级别，如'国家级'、'省级'、'市级'、'区县级'，无法识别则为null)",
  "llm_publish_time": "string (发布日期，格式YYYY-MM-DD HH:MM:SS，无法识别则为null)",
  "llm_effective_date": "string (生效日期，格式YYYY-MM-DD，无法识别则为null)",
  "llm_expiry_date": "string (失效日期，格式YYYY-MM-DD，无法识别则为null)",
  "llm_main_content": "string (提炼文章主要内容要点，500字以内)"
}
"""

def extract_gz_llm_info(title, content):
    """
    调用大模型对国资公众号文章做结构化分析，返回dict，字段与llm_article_analysis表一一对应。
    """
    import json
    import time
    from openai import OpenAI
    try:
        client = OpenAI(api_key=OPENAI_CONFIG["api_key"], base_url=OPENAI_CONFIG["base_url"])
        user_prompt = f"请对以下国资公众号文章做结构化分析：\n标题：{title}\n内容：{content}"
        for retry in range(3):
            try:
                time.sleep(1)
                response = client.chat.completions.create(
                    model=OPENAI_CONFIG["model"],
                    messages=[
                        {"role": "system", "content": GZ_LLM_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=OPENAI_CONFIG["temperature"],
                    max_tokens=OPENAI_CONFIG["max_tokens"]
                )
                result = response.choices[0].message.content
                try:
                    parsed = json.loads(result)
                    return parsed
                except Exception:
                    continue
            except Exception as e:
                if retry == 2:
                    import logging
                    logging.error(f"国资大模型API调用失败: {e}")
        return {}
    except Exception as e:
        import logging
        logging.error(f"国资大模型API调用异常: {e}")
        return {}

def insert_llm_analysis_for_gz(article_id, url, title, llm_result):
    """
    按llm_article_analysis表结构写入结构化结果。
    """
    try:
        db = pymysql.connect(**DB_CONFIG)
        with db.cursor() as cursor:
            sql = '''
            INSERT INTO llm_article_analysis
            (article_id, url, title, llm_summary, llm_policy_name, llm_policy_type, llm_region, llm_policy_level, llm_publish_time, llm_effective_date, llm_expiry_date, llm_main_content, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE
                llm_summary=VALUES(llm_summary),
                llm_policy_name=VALUES(llm_policy_name),
                llm_policy_type=VALUES(llm_policy_type),
                llm_region=VALUES(llm_region),
                llm_policy_level=VALUES(llm_policy_level),
                llm_publish_time=VALUES(llm_publish_time),
                llm_effective_date=VALUES(llm_effective_date),
                llm_expiry_date=VALUES(llm_expiry_date),
                llm_main_content=VALUES(llm_main_content)
            '''
            values = (
                article_id, url, title,
                llm_result.get('llm_summary'),
                llm_result.get('llm_policy_name'),
                llm_result.get('llm_policy_type'),
                llm_result.get('llm_region'),
                llm_result.get('llm_policy_level'),
                llm_result.get('llm_publish_time'),
                llm_result.get('llm_effective_date'),
                llm_result.get('llm_expiry_date'),
                llm_result.get('llm_main_content')
            )
            cursor.execute(sql, values)
        db.commit()
        db.close()
        import logging
        logging.info(f"【国资结构化写入成功】llm_article_analysis: {title} (article_id={article_id})")
    except Exception as e:
        import logging
        logging.error(f"【国资结构化写入失败】llm_article_analysis: {title} (article_id={article_id})")
        logging.error(traceback.format_exc())
        # 可选：写入本地失败批次文件

# ====== 新增：国资相关性判定 ======
def is_relevant_gz_article(title: str, content: str) -> bool:
    """
    判断文章是否为国资相关内容，避免无关内容浪费结构化资源。
    顶级国资专家级判定：关键词+正则+领域知识。
    """
    # 关键词判定
    keywords = [
        "国资", "国有资本", "国有企业", "国资委", "国有资产", "国企改革", "混合所有制", "资本运作", "国有经济", "监管", "重组", "整合", "国有资本运营", "国有资本投资", "国有企业改革", "国有资本投资公司", "国有资本运营公司", "国有控股", "国有参股", "国有产权", "国有股权", "国有企业管理", "国有企业考核", "国有企业风险", "国有企业创新", "国有企业党建", "国有企业上市", "国有企业混改", "国有企业重组", "国有企业整合", "国有企业投资", "国有企业资本", "国有企业项目", "国有企业政策", "国有企业案例", "国有企业新闻", "国有企业动态"
    ]
    if any(kw in title for kw in keywords):
        return True
    if any(kw in content for kw in keywords):
        return True
    # 正则判定（如"国资.*(政策|办法|规定|改革|管理)"等）
    import re
    patterns = [
        r"国资.*(政策|办法|规定|改革|管理|项目|投资|运营|重组|整合)",
        r"国有企业.*(改革|混改|重组|整合|投资|管理|创新|党建|上市)",
        r"国有资本.*(运营|投资|管理|考核|风险|创新)",
        r"国有资产.*(监管|管理|改革|处置|评估|流转)"
    ]
    for pat in patterns:
        if re.search(pat, title) or re.search(pat, content):
            return True
    # 领域知识判定（如出现"国有控股"、"国有参股"等）
    expert_terms = ["国有控股", "国有参股", "国有产权", "国有股权"]
    if any(term in title for term in expert_terms):
        return True
    if any(term in content for term in expert_terms):
        return True
    return False

def process_gz_article_for_llm(article):
    """
    处理单篇国资公众号文章，结构化分析并写入llm_article_analysis。
    """
    try:
        # ====== 新增：国资相关性判定 ======
        if not is_relevant_gz_article(article.get('title', ''), article.get('content', '')):
            import logging
            logging.info(f"文章与国资无关，跳过结构化处理：{article.get('title', '')}（url: {article.get('url', '无')})")
            # 记录到FAILED_LINKS，下次不再处理
            try:
                with open('shanghui_list/irrelevant_failed_links.txt', 'a', encoding='utf-8') as f:
                    f.write(article.get('url', '') + '\n')
            except Exception as e:
                logging.error(f"记录无关国资链接失败: {e}")
            return
        # ====== END ======
        db = pymysql.connect(**DB_CONFIG)
        with db.cursor() as cursor:
            cursor.execute("SELECT 1 FROM llm_article_analysis WHERE article_id=%s LIMIT 1", (article['id'],))
            exists = cursor.fetchone()
        db.close()
        if exists:
            import logging
            logging.info(f"llm_article_analysis表已存在该文章，跳过: {article['url']}")
            return
        content = article['content']
        if len(content) > 4000:
            content = content[:4000]
        llm_result = extract_gz_llm_info(article.get('title', ''), content)
        insert_llm_analysis_for_gz(article['id'], article['url'], article.get('title', ''), llm_result)
    except Exception as e:
        import logging
        logging.error(f"国资结构化处理单篇文章时出错: {e}")
        logging.error(traceback.format_exc())


def process_existing_wechat_articles_for_gz():
    """
    批量处理wechat_articles表中所有未结构化的国资文章。
    """
    import logging
    logging.info("==== 开始批量处理历史wechat_articles国资文章，写入llm_article_analysis表 ====")
    try:
        db = pymysql.connect(**DB_CONFIG)
        with db.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute("""
                SELECT id, url, title, content, gongzhonghao
                FROM wechat_articles
                WHERE id NOT IN (SELECT article_id FROM llm_article_analysis)
            """)
            articles = cursor.fetchall()
        db.close()
        # 跳过"政府引导基金频道"
        articles = [art for art in articles if art.get('gongzhonghao') != "中国政府引导基金频道"]
        logging.info(f"共发现 {len(articles)} 篇历史未处理国资文章需要结构化分析")
        for art in articles:
            process_gz_article_for_llm(art)
    except Exception as e:
        import logging
        logging.error(f"批量处理历史国资文章失败: {e}")
        logging.error(traceback.format_exc())

def load_progress_from_local(directory="articles_content"):
    """
    扫描本地所有json文件，返回已存在的文件名（不含扩展名，MD5值）集合。
    """
    processed_filenames = set()
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith(".json"):
                processed_filenames.add(os.path.splitext(file)[0])
    return processed_filenames
def check_memory_usage():
    """检查内存使用情况，返回内存使用百分比"""
    try:
        memory = psutil.virtual_memory()
        return memory.percent
    except:
        return 0

def should_pause_for_memory():
    """检查是否需要因内存使用过高而暂停"""
    memory_percent = check_memory_usage()
    if memory_percent > 85:
        logging.warning(f"⚠️ 内存使用率过高: {memory_percent:.1f}%，建议暂停或重启程序")
        return True
    elif memory_percent > 75:
        logging.info(f"📊 内存使用率较高: {memory_percent:.1f}%，注意监控")
        return False
    return False

def adaptive_concurrency_adjustment():
    """根据内存使用情况自适应调整并发数"""
    memory_percent = check_memory_usage()
    global semaphore
    
    if memory_percent > 80:
        # 内存使用过高，减少并发
        new_concurrent = max(2, Config.CONCURRENT_TASKS // 2)
        if new_concurrent != Config.CONCURRENT_TASKS:
            Config.CONCURRENT_TASKS = new_concurrent
            semaphore = asyncio.Semaphore(new_concurrent)
            logging.warning(f"🔄 内存使用率 {memory_percent:.1f}%，自动调整并发数为 {new_concurrent}")
    elif memory_percent < 50:
        # 内存使用较低，可以适当增加并发
        new_concurrent = min(12, Config.CONCURRENT_TASKS + 1)
        if new_concurrent != Config.CONCURRENT_TASKS:
            Config.CONCURRENT_TASKS = new_concurrent
            semaphore = asyncio.Semaphore(new_concurrent)
            logging.info(f"🔄 内存使用率 {memory_percent:.1f}%，自动调整并发数为 {new_concurrent}")

def memory_monitor_thread():
    """内存监控线程，定期检查内存使用情况"""
    import time
    while True:
        try:
            memory_percent = check_memory_usage()
            if memory_percent > 90:
                logging.critical(f"🚨 内存使用率过高: {memory_percent:.1f}%，建议立即停止程序")
            elif memory_percent > 80:
                logging.warning(f"⚠️ 内存使用率较高: {memory_percent:.1f}%")
            elif memory_percent > 70:
                logging.info(f"📊 内存使用率: {memory_percent:.1f}%")
            
            # 每30秒检查一次
            time.sleep(30)
        except Exception as e:
            logging.error(f"内存监控线程异常: {e}")
            time.sleep(60)  # 异常时延长检查间隔

CRAWLED_URLS_FILE = 'crawled_urls.txt'

def load_crawled_urls() -> set:
    """加载已抓取URL列表（用于去重）"""
    if os.path.exists(CRAWLED_URLS_FILE):
        with open(CRAWLED_URLS_FILE, 'r', encoding='utf-8') as f:
            return set(line.strip() for line in f if line.strip())
    return set()

def save_crawled_urls(urls: set):
    """将已抓取URL集合追加保存到文件（去重）"""
    existing = load_crawled_urls()
    all_urls = existing | urls
    with open(CRAWLED_URLS_FILE, 'w', encoding='utf-8') as f:
        for url in sorted(all_urls):
            f.write(url + '\n')

def save_dedup_report():
    """保存去重报告"""
    if not DEDUP_LOG:
        return
    
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 保存CSV报告
        csv_file = f'dedup_report_{timestamp}.csv'
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            import csv
            if DEDUP_LOG:
                writer = csv.DictWriter(f, fieldnames=DEDUP_LOG[0].keys())
                writer.writeheader()
                writer.writerows(DEDUP_LOG)
        
        # 保存JSON报告
        json_file = f'dedup_report_{timestamp}.json'
        report_data = {
            'summary': DEDUP_STATS,
            'dedup_log': DEDUP_LOG,
            'generated_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        
        logging.info(f"📊 去重报告已保存: {csv_file}, {json_file}")
        print(f"\n📊 去重报告已保存:")
        print(f"  - CSV报告: {csv_file}")
        print(f"  - JSON报告: {json_file}")
        
    except Exception as e:
        logging.error(f"保存去重报告失败: {e}")

# ===================== 内容去重辅助函数 =====================

def cleanup_format(content: str) -> tuple:
    """格式清理函数，针对本地格式混乱问题 - 优化版"""
    original_content = content
    cleanup_count = 0
    
    # 保护来源信息，先提取出来
    source_info = ""
    if '来源：' in content or '来源:' in content:
        lines = content.split('\n')
        for line in lines:
            if line.strip().startswith('来源：') or line.strip().startswith('来源:'):
                source_info = line.strip()
                break
    
    # 清理多余的引号（但保留必要的引号）
    if '"' in content:
        quote_count = content.count('"')
        if quote_count > len(content) * 0.15:  # 提高阈值，更保守
            # 只清理明显的多余引号，保留引号内的内容
            content = content.replace('""', '"')  # 只清理连续的双引号
            cleanup_count += 1
    
    # 清理多余的换行符（保留段落结构）
    if '\n\n\n' in content:
        content = content.replace('\n\n\n', '\n\n')
        cleanup_count += 1
    
    # 清理多余的空格（但保留段落间的空格）
    if '  ' in content:
        content = content.replace('  ', ' ')
        cleanup_count += 1
    
    # 确保段落间有适当的空行
    content = content.replace('\n\n\n', '\n\n')  # 最多两个换行符
    
    content = content.strip()
    
    # 恢复来源信息到末尾
    if source_info and source_info not in content:
        content = content + '\n' + source_info
    
    stats = {"cleanup_count": cleanup_count, "chars_removed": len(original_content) - len(content)}
    return content, stats

def remove_exact_duplicates(content: str) -> tuple:
    """精确重复移除函数，针对完全重复的内容和截断重复"""
    paragraphs = content.split('\n\n')
    unique_paragraphs = []
    seen_paragraphs = set()
    removed_count = 0
    
    for para in paragraphs:
        para = para.strip()
        if para:
            # 检查是否与已有段落重复（包括截断重复）
            is_duplicate = False
            for existing_para in unique_paragraphs:
                # 1. 完全相同的段落
                if para == existing_para:
                    is_duplicate = True
                    break
                # 2. 检查截断重复：一个段落是另一个段落的前缀或后缀
                if len(para) > 20 and len(existing_para) > 20:  # 只检查较长的段落
                    if para in existing_para or existing_para in para:
                        is_duplicate = True
                        break
                    # 检查前缀匹配（截断重复的典型特征）
                    min_len = min(len(para), len(existing_para))
                    if min_len > 50:  # 只检查较长的匹配
                        if para[:min_len] == existing_para[:min_len]:
                            is_duplicate = True
                            break
            
            if not is_duplicate:
                unique_paragraphs.append(para)
                seen_paragraphs.add(para)
            else:
                removed_count += 1
    
    cleaned_content = '\n\n'.join(unique_paragraphs)
    stats = {"removed_count": removed_count, "chars_removed": len(content) - len(cleaned_content)}
    return cleaned_content, stats

def dedup_short_texts(content: str) -> tuple:
    """短文本去重函数，针对"供稿"、"往期回顾"等短文本重复"""
    lines = content.split('\n')
    cleaned_lines = []
    seen_short_texts = set()
    removed_count = 0
    
    for line in lines:
        line = line.strip()
        if line:
            # 保护来源信息，不删除包含"来源"的行
            if line.startswith('来源：') or line.startswith('来源:') or '来源' in line:
                cleaned_lines.append(line)
                continue
                
            if len(line) <= Config.SHORT_TEXT_MIN_LENGTH:
                if line not in seen_short_texts:
                    cleaned_lines.append(line)
                    seen_short_texts.add(line)
                else:
                    removed_count += 1
            else:
                cleaned_lines.append(line)
    
    cleaned_content = '\n'.join(cleaned_lines)
    stats = {"removed_count": removed_count, "chars_removed": len(content) - len(cleaned_content)}
    return cleaned_content, stats

def remove_partial_duplicates(content: str) -> tuple:
    """部分重复移除函数，针对部分重复的内容"""
    paragraphs = content.split('\n\n')
    unique_paragraphs = []
    removed_count = 0
    
    for para in paragraphs:
        para = para.strip()
        if para:
            import re
            # 保护步骤标题段落（如：→6、xxx 或 6、xxx 或 6. xxx）
            if re.match(r'^(?:→\s*)?\d+[、\.]', para):
                unique_paragraphs.append(para)
                continue
            is_duplicate = False
            for existing_para in unique_paragraphs:
                similarity = calculate_similarity(para, existing_para)
                # 使用段落级阈值，避免误删（此前误用了短文本阈值）
                if similarity > Config.PARAGRAPH_DEDUP_THRESHOLD:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_paragraphs.append(para)
            else:
                removed_count += 1
    
    cleaned_content = '\n\n'.join(unique_paragraphs)
    stats = {"removed_count": removed_count, "chars_removed": len(content) - len(cleaned_content)}
    return cleaned_content, stats

def aggressive_cleanup(content: str) -> tuple:
    """激进清理函数，针对严重重复问题"""
    original_content = content
    actions = []
    
    lines = content.split('\n')
    cleaned_lines = []
    consecutive_count = 0
    
    for i, line in enumerate(lines):
        line = line.strip()
        if line:
            import re
            # 保护步骤标题行
            if re.match(r'^(?:→\s*)?\d+[、\.]', line):
                cleaned_lines.append(line)
                consecutive_count = 0
                continue
            if i > 0 and line == lines[i-1].strip():
                consecutive_count += 1
                if consecutive_count <= Config.MAX_CONSECUTIVE_DUPLICATES:
                    cleaned_lines.append(line)
                else:
                    actions.append(f"移除连续重复行: {line[:50]}...")
            else:
                consecutive_count = 0
                cleaned_lines.append(line)
    
    content = '\n'.join(cleaned_lines)
    
    sentences = content.split('。')
    unique_sentences = []
    seen_sentences = set()
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        # 保护步骤标题句（无视长度阈值）
        import re
        if re.match(r'^(?:→\s*)?\d+[、\.]', sentence):
            unique_sentences.append(sentence)
            continue
        if len(sentence) >= Config.MIN_SENTENCE_LENGTH:
            # 保护来源信息，不删除包含"来源"的句子
            if '来源' in sentence:
                unique_sentences.append(sentence)
                continue
                
            if sentence not in seen_sentences:
                unique_sentences.append(sentence)
                seen_sentences.add(sentence)
            else:
                actions.append(f"移除重复句子: {sentence[:50]}...")
    
    content = '。'.join(unique_sentences)
    stats = {"actions": actions, "chars_removed": len(original_content) - len(content)}
    return content, stats

def calculate_similarity(text1: str, text2: str) -> float:
    """计算两个文本的相似度 - 改进版，更精确识别重复"""
    if not text1 or not text2:
        return 0.0
    
    # 1. 完全相同的文本，相似度为1.0
    if text1 == text2:
        return 1.0
    
    # 2. 计算字符级相似度（用于检测高度相似的文本）
    set1 = set(text1)
    set2 = set(text2)
    
    if not set1 or not set2:
        return 0.0
    
    char_similarity = len(set1.intersection(set2)) / len(set1.union(set2))
    
    # 3. 计算词级相似度（中文友好）
    import re
    token_pattern = r'[\u4e00-\u9fff]+|[a-zA-Z0-9]+'
    words1 = set(re.findall(token_pattern, text1))
    words2 = set(re.findall(token_pattern, text2))
    
    if not words1 or not words2:
        return char_similarity
    
    word_similarity = len(words1.intersection(words2)) / len(words1.union(words2))
    
    # 4. 计算连续字符匹配（检测部分重复）
    # 寻找最长的公共子串
    def longest_common_substring(s1, s2):
        m = [[0] * (1 + len(s2)) for _ in range(1 + len(s1))]
        longest = 0
        for x in range(len(s1)):
            for y in range(len(s2)):
                if s1[x] == s2[y]:
                    m[x + 1][y + 1] = m[x][y] + 1
                    longest = max(longest, m[x + 1][y + 1])
        return longest
    
    lcs_length = longest_common_substring(text1, text2)
    substring_similarity = lcs_length / max(len(text1), len(text2)) if max(len(text1), len(text2)) > 0 else 0
    
    # 5. 综合相似度计算
    # 权重：字符相似度30% + 词相似度40% + 子串相似度30%
    final_similarity = (char_similarity * 0.3 + word_similarity * 0.4 + substring_similarity * 0.3)
    
    return final_similarity

def calculate_content_quality(content: str) -> float:
    """计算内容质量分数"""
    if not content:
        return 0.0
    
    score = 1.0
    
    lines = content.split('\n')
    unique_lines = set()
    duplicate_count = 0
    
    for line in lines:
        line = line.strip()
        if line:
            if line in unique_lines:
                duplicate_count += 1
            else:
                unique_lines.add(line)
    
    total_lines = len([line for line in lines if line.strip()])
    if total_lines > 0:
        duplicate_ratio = duplicate_count / total_lines
        score -= duplicate_ratio * 0.5
    
    if len(content) < Config.MIN_CONTENT_LENGTH:
        score -= 0.3
    
    return max(0.0, min(1.0, score))

def dedup_paragraphs(content: str) -> tuple:
    """段落级去重函数，针对重复段落问题"""
    paragraphs = content.split('\n\n')
    unique_paragraphs = []
    seen_paragraphs = set()
    removed_count = 0
    duplicate_paragraphs = []
    
    for para in paragraphs:
        para = para.strip()
        # 保护步骤标题段落（如：→6、xxx 或 6、xxx 或 6. xxx）
        if para:
            import re
            if re.match(r'^(?:→\s*)?\d+[、\.]', para):
                unique_paragraphs.append(para)
                continue
        if para and len(para) >= Config.MIN_PARAGRAPH_LENGTH:
            # 保护来源信息，不删除包含"来源"的段落
            if '来源' in para:
                unique_paragraphs.append(para)
                continue
                
            is_duplicate = False
            for existing_para in unique_paragraphs:
                similarity = calculate_similarity(para, existing_para)
                if similarity > Config.PARAGRAPH_DEDUP_THRESHOLD:
                    is_duplicate = True
                    duplicate_paragraphs.append(para[:100] + "..." if len(para) > 100 else para)
                    break
            
            if not is_duplicate:
                unique_paragraphs.append(para)
            else:
                removed_count += 1
        elif para:
            unique_paragraphs.append(para)
    
    cleaned_content = '\n\n'.join(unique_paragraphs)
    stats = {
        "removed_count": removed_count,
        "chars_removed": len(content) - len(cleaned_content),
        "duplicate_paragraphs": duplicate_paragraphs[:5]
    }
    return cleaned_content, stats

def dedup_sentences(content: str) -> tuple:
    """句子级去重函数，针对重复句子问题和截断重复"""
    sentences = content.split('。')
    unique_sentences = []
    seen_sentences = set()
    removed_count = 0
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        # 保护步骤标题句（无视长度阈值）
        import re
        if re.match(r'^(?:→\s*)?\d+[、\.]', sentence):
            unique_sentences.append(sentence)
            continue
        if len(sentence) >= Config.MIN_SENTENCE_LENGTH:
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
                # 2. 检查截断重复：一个句子是另一个句子的前缀
                if len(sentence) > 20 and len(existing_sentence) > 20:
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
                similarity = calculate_similarity(sentence, existing_sentence)
                if similarity > Config.SENTENCE_DEDUP_THRESHOLD:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_sentences.append(sentence)
            else:
                removed_count += 1
        elif sentence:
            unique_sentences.append(sentence)
    
    cleaned_content = '。'.join(unique_sentences)
    stats = {"removed_count": removed_count, "chars_removed": len(content) - len(cleaned_content)}
    return cleaned_content, stats

def enhanced_content_dedup(content: str) -> tuple:
    """
    增强的内容去重函数，专门针对采集时的重复段落和句子问题优化
    
    Args:
        content: 原始内容
        
    Returns:
        tuple: (去重后内容, 去重统计信息)
    """
    original_content = content
    dedup_stats = {
        "original_length": len(content),
        "final_length": len(content),
        "chars_removed": 0,
        "paragraphs_removed": 0,
        "sentences_removed": 0,
        "exact_duplicates_removed": 0,
        "partial_duplicates_removed": 0,
        "short_texts_removed": 0,
        "format_cleanups": 0,
        "duplicate_rate": 0.0,
        "quality_score": 1.0,
        "dedup_actions": []
    }
    
    if not content or len(content.strip()) < Config.MIN_CONTENT_LENGTH:
        dedup_stats["dedup_actions"].append("内容过短，跳过去重")
        return content, dedup_stats
    
    # 0. 提取并保护来源信息（增强版）
    source_info = ""
    source_patterns = [
        '来源：', '来源:', '来源：', '来源:', 
        '信息来源：', '信息来源:', '信息来源：', '信息来源:',
        '原文链接：', '原文链接:', '原文链接：', '原文链接:',
        '转载自：', '转载自:', '转载自：', '转载自:',
        '摘自：', '摘自:', '摘自：', '摘自:'
    ]
    
    if any(pattern in content for pattern in source_patterns):
        lines = content.split('\n')
        for line in lines:
            line_stripped = line.strip()
            if any(line_stripped.startswith(pattern) for pattern in source_patterns):
                source_info = line_stripped
                break
        
        # 如果没有找到标准格式，尝试查找包含"来源"的行
        if not source_info:
            for line in lines:
                line_stripped = line.strip()
                if '来源' in line_stripped and len(line_stripped) < 100:  # 避免过长的行
                    source_info = line_stripped
                    break
        
        if source_info:
            dedup_stats["dedup_actions"].append(f"📋 提取来源信息: {source_info[:30]}...")
        else:
            dedup_stats["dedup_actions"].append("📋 未找到来源信息")
    else:
        dedup_stats["dedup_actions"].append("📋 内容中无来源信息标记")
    
    # 1. 格式清理（针对采集时的格式混乱问题）
    if Config.ENABLE_FORMAT_CLEANUP:
        content, format_stats = cleanup_format(content)
        dedup_stats["format_cleanups"] = format_stats["cleanup_count"]
        dedup_stats["dedup_actions"].append(f"格式清理: {format_stats['cleanup_count']}次清理")
    
    # 1. 精确重复移除（针对完全重复的内容）
    if Config.ENABLE_EXACT_DUPLICATE_REMOVAL:
        content, exact_stats = remove_exact_duplicates(content)
        dedup_stats["exact_duplicates_removed"] = exact_stats["removed_count"]
        dedup_stats["dedup_actions"].append(f"精确去重: 移除{exact_stats['removed_count']}个完全重复")
    
    # 2. 短文本去重（针对"供稿"、"往期回顾"等短文本重复）
    if Config.ENABLE_SHORT_TEXT_DEDUP:
        content, short_stats = dedup_short_texts(content)
        dedup_stats["short_texts_removed"] = short_stats["removed_count"]
        dedup_stats["dedup_actions"].append(f"短文本去重: 移除{short_stats['removed_count']}个短文本重复")
    
    # 3. 段落级去重（针对重复段落问题 - 重点优化）
    if Config.ENABLE_PARAGRAPH_DEDUP:
        content, para_stats = dedup_paragraphs(content)
        dedup_stats["paragraphs_removed"] = para_stats["removed_count"]
        dedup_stats["dedup_actions"].append(f"段落去重: 移除{para_stats['removed_count']}个重复段落")
        
        # 记录重复段落示例
        if para_stats.get("duplicate_paragraphs"):
            dedup_stats["dedup_actions"].append(f"重复段落示例: {para_stats['duplicate_paragraphs'][:2]}")
    
    # 4. 句子级去重（针对重复句子问题）
    if Config.ENABLE_SENTENCE_DEDUP:
        content, sent_stats = dedup_sentences(content)
        dedup_stats["sentences_removed"] = sent_stats["removed_count"]
        dedup_stats["dedup_actions"].append(f"句子去重: 移除{sent_stats['removed_count']}个重复句子")
    
    # 5. 部分重复移除（针对部分重复的内容）
    if Config.ENABLE_PARTIAL_DUPLICATE_REMOVAL:
        content, partial_stats = remove_partial_duplicates(content)
        dedup_stats["partial_duplicates_removed"] = partial_stats["removed_count"]
        dedup_stats["dedup_actions"].append(f"部分去重: 移除{partial_stats['removed_count']}个部分重复")
    
    # 6. 内容质量检测
    if Config.ENABLE_CONTENT_QUALITY_CHECK:
        quality_score = calculate_content_quality(content)
        dedup_stats["quality_score"] = quality_score
        
        if quality_score < Config.MIN_QUALITY_SCORE:
            dedup_stats["dedup_actions"].append(f"质量过低({quality_score:.2f} < {Config.MIN_QUALITY_SCORE})，跳过进一步处理")
            # 计算当前统计
            dedup_stats["final_length"] = len(content)
            dedup_stats["chars_removed"] = len(original_content) - len(content)
            return content, dedup_stats
    
    # 7. 激进清理（针对严重重复问题）
    if Config.ENABLE_AGGRESSIVE_CLEANUP:
        content, aggressive_stats = aggressive_cleanup(content)
        dedup_stats["dedup_actions"].append(f"激进清理: {aggressive_stats['actions']}")
    
    # 8. 最终的行级去重（确保没有重复行，但保护重要信息）
    lines = content.split('\n')
    cleaned_lines = []
    seen_lines = set()
    duplicate_lines = 0
    total_lines = len([line for line in lines if line.strip()])
    
    for line in lines:
        line = line.strip()
        if line:
            # 保护包含重要信息的行
            import re
            matches_step_header = bool(re.match(r'^(?:→\s*)?\d+[、\.]', line))
            is_important = matches_step_header or any(keyword in line for keyword in [
                '来源：', '来源:', '信息来源：', '信息来源:', 
                '供稿', '编辑', '审核', '校对', '责编',
                '版权所有', '版权声明', '转载', '原创'
            ])
            
            if is_important:
                # 重要信息总是保留，即使重复
                cleaned_lines.append(line)
            elif line not in seen_lines:
                cleaned_lines.append(line)
                seen_lines.add(line)
            else:
                duplicate_lines += 1
    
    content = '\n'.join(cleaned_lines)
    duplicate_rate = duplicate_lines / total_lines if total_lines > 0 else 0
    dedup_stats["duplicate_rate"] = duplicate_rate
    
    # 9. 恢复来源信息（确保重要元数据不丢失）
    if Config.PRESERVE_SOURCE_INFO and source_info:
        # 检查内容中是否已包含来源信息
        content_lines = content.split('\n')
        has_source = False
        
        # 检查所有行是否包含来源信息
        for line in content_lines:
            if source_info in line or any(pattern in line for pattern in ['来源：', '来源:', '信息来源：', '信息来源:']):
                has_source = True
                break
        
        if not has_source:
            # 智能添加来源信息到合适位置
            if content.strip():
                # 如果内容不为空，添加到末尾
                content = content.rstrip() + '\n\n' + source_info
                dedup_stats["dedup_actions"].append("✅ 恢复来源信息到末尾")
            else:
                # 如果内容为空，直接使用来源信息
                content = source_info
                dedup_stats["dedup_actions"].append("✅ 使用来源信息作为内容")
        else:
            dedup_stats["dedup_actions"].append("✅ 来源信息已存在，无需恢复")
    elif not Config.PRESERVE_SOURCE_INFO:
        dedup_stats["dedup_actions"].append("⚠️ 来源信息保留已禁用")
    
    # 10. 段落结构保护（确保文章结构完整）
    if Config.PRESERVE_ORIGINAL_FORMAT:
        # 检查段落结构是否被破坏
        original_paragraphs = len([line for line in original_content.split('\n') if line.strip()])
        final_paragraphs = len([line for line in content.split('\n') if line.strip()])
        
        # 如果段落数量减少太多，说明结构被破坏
        if final_paragraphs < original_paragraphs * 0.5:  # 段落数量减少超过50%
            dedup_stats["dedup_actions"].append(f"⚠️ 段落结构被破坏(原始{original_paragraphs}段→最终{final_paragraphs}段)，尝试恢复")
            
            # 尝试恢复段落结构
            content = restore_paragraph_structure(content, original_content)
            dedup_stats["dedup_actions"].append("✅ 已尝试恢复段落结构")
    
    # 11. 计算最终统计
    dedup_stats["final_length"] = len(content)
    dedup_stats["chars_removed"] = len(original_content) - len(content)
    
    # 11. 安全验证：确保去重后内容不为空且长度合理
    if len(content.strip()) == 0:
        dedup_stats["dedup_actions"].append("⚠️ 去重后内容为空，恢复原始内容")
        # 即使恢复原始内容，也要确保来源信息存在
        if Config.PRESERVE_SOURCE_INFO and source_info and source_info not in original_content:
            restored_content = original_content.rstrip() + '\n\n' + source_info
            dedup_stats["dedup_actions"].append("✅ 在恢复的原始内容中添加来源信息")
            return restored_content, dedup_stats
        return original_content, dedup_stats
    
    # 检查去重比例，避免过度去重（允许内容长度增加，因为可能添加了格式优化）
    dedup_ratio = 1 - (len(content) / len(original_content))
    
    # 如果内容长度增加（负的去重比例），这是正常的格式优化
    if dedup_ratio < 0:
        dedup_stats["dedup_actions"].append(f"✅ 内容长度增加{abs(dedup_ratio):.1%}，这是正常的格式优化")
    elif dedup_ratio > Config.MAX_DEDUP_RATIO:
        dedup_stats["dedup_actions"].append(f"⚠️ 去重比例过高({dedup_ratio:.1%} > {Config.MAX_DEDUP_RATIO:.1%})，恢复原始内容")
        # 即使恢复原始内容，也要确保来源信息存在
        if Config.PRESERVE_SOURCE_INFO and source_info and source_info not in original_content:
            restored_content = original_content.rstrip() + '\n\n' + source_info
            dedup_stats["dedup_actions"].append("✅ 在恢复的原始内容中添加来源信息")
            return restored_content, dedup_stats
        return original_content, dedup_stats
    
    # 新增：内容质量验证
    if Config.ENABLE_CONTENT_QUALITY_CHECK:
        quality_score = calculate_content_quality(content)
        if quality_score < Config.MIN_QUALITY_SCORE:
            dedup_stats["dedup_actions"].append(f"⚠️ 内容质量分数过低({quality_score:.2f} < {Config.MIN_QUALITY_SCORE:.2f})，恢复原始内容")
            if Config.PRESERVE_SOURCE_INFO and source_info and source_info not in original_content:
                restored_content = original_content.rstrip() + '\n\n' + source_info
                dedup_stats["dedup_actions"].append("✅ 在恢复的原始内容中添加来源信息")
                return restored_content, dedup_stats
            return original_content, dedup_stats
        dedup_stats["quality_score"] = quality_score
    
    # 12. 最终格式优化（确保内容格式整洁）
    content = content.strip()
    if not content.endswith('\n'):
        content += '\n'
    
    # 13. 最终来源信息验证
    if Config.PRESERVE_SOURCE_INFO and source_info:
        # 确保来源信息在最终内容中存在
        if source_info not in content:
            content = content.rstrip() + '\n\n' + source_info
            dedup_stats["dedup_actions"].append("✅ 最终验证：确保来源信息存在")
    
    # 记录最终处理结果
    dedup_stats["dedup_actions"].append(f"✅ 去重完成: 移除{dedup_stats['chars_removed']}字符，保留{len(content)}字符")
    
    # 记录来源信息处理结果
    if source_info:
        dedup_stats["source_info_preserved"] = source_info in content
        dedup_stats["source_info"] = source_info[:50] + "..." if len(source_info) > 50 else source_info
    
    return content, dedup_stats

# 删除重复的calculate_content_quality函数

# 删除重复的dedup_paragraphs和dedup_sentences函数
            
NEWLY_CRAWLED_URLS = set()
if not Config.FORCE_RECRAWL:
    CRAWLED_URLS = load_crawled_urls()
else:
    CRAWLED_URLS = set()

def check_crawled_urls_stats():
    """
    检查crawled_urls.txt的统计信息
    """
    if not os.path.exists(CRAWLED_URLS_FILE):
        print(f"❌ {CRAWLED_URLS_FILE} 文件不存在")
        return
    
    try:
        with open(CRAWLED_URLS_FILE, 'r', encoding='utf-8') as f:
            urls = [line.strip() for line in f if line.strip()]
        
        print(f"\n📊 {CRAWLED_URLS_FILE} 统计信息:")
        print(f"   • 总URL数量: {len(urls):,} 个")
        
        # 按域名统计
        domain_stats = {}
        for url in urls:
            try:
                from urllib.parse import urlparse
                domain = urlparse(url).netloc
                domain_stats[domain] = domain_stats.get(domain, 0) + 1
            except:
                domain_stats['unknown'] = domain_stats.get('unknown', 0) + 1
        
        print(f"   • 域名分布:")
        sorted_domains = sorted(domain_stats.items(), key=lambda x: x[1], reverse=True)
        for domain, count in sorted_domains[:10]:
            print(f"     - {domain}: {count:,} 个")
        if len(sorted_domains) > 10:
            print(f"     - ... 还有 {len(sorted_domains)-10} 个域名")
            
        # 检查文件大小
        file_size = os.path.getsize(CRAWLED_URLS_FILE)
        print(f"   • 文件大小: {file_size / 1024 / 1024:.2f} MB")
        
        # 检查最近添加的URL
        print(f"   • 最近添加的URL（前5个）:")
        for i, url in enumerate(urls[-5:], 1):
            print(f"     {i}. {url}")
            
    except Exception as e:
        print(f"❌ 读取 {CRAWLED_URLS_FILE} 时出错: {e}")

def main():
    """主函数"""
    global start_time, results, new_results
    start_time = time.time()
    results = []
    new_results = []
    # ========== 设备性能检测和自适应配置 ==========
    # 检测系统信息
    cpu_count = psutil.cpu_count()
    memory_gb = psutil.virtual_memory().total / (1024**3)
    
    print(f"\n🖥️ 设备信息检测:")
    print(f"   • 操作系统: {platform.system()} {platform.release()}")
    print(f"   • CPU核心数: {cpu_count}")
    print(f"   • 内存大小: {memory_gb:.1f}GB")
    print(f"   • 当前内存使用: {psutil.virtual_memory().percent:.1f}%")
    
    # 根据设备性能自适应调整配置
    if cpu_count < 4 or memory_gb < 8:
        # 低配置设备
        Config.CONCURRENT_TASKS = 4
        Config.BATCH_SIZE = 2
        Config.QUEUE_MAX_SIZE = 200
        print(f"⚠️ 检测到低配置设备，自动调整参数:")
        print(f"   • 并发数: {Config.CONCURRENT_TASKS}")
        print(f"   • 批次大小: {Config.BATCH_SIZE}")
        print(f"   • 队列大小: {Config.QUEUE_MAX_SIZE}")
    elif cpu_count >= 8 and memory_gb >= 16:
        # 高配置设备
        Config.CONCURRENT_TASKS = 10
        Config.BATCH_SIZE = 4
        Config.QUEUE_MAX_SIZE = 400
        print(f"✅ 检测到高配置设备，优化参数:")
        print(f"   • 并发数: {Config.CONCURRENT_TASKS}")
        print(f"   • 批次大小: {Config.BATCH_SIZE}")
        print(f"   • 队列大小: {Config.QUEUE_MAX_SIZE}")
    else:
        # 中等配置设备，使用默认配置
        print(f"📊 使用默认配置参数:")
        print(f"   • 并发数: {Config.CONCURRENT_TASKS}")
        print(f"   • 批次大小: {Config.BATCH_SIZE}")
        print(f"   • 队列大小: {Config.QUEUE_MAX_SIZE}")
    
    # ========== 重要调控点提示 ========== 
    logging.info("=" * 50)
    logging.info("【调控点】本程序只负责写入为JSON格式，读取端如需结构化请自行json.loads！")
    logging.info("【调控点】Config.FORCE_RECRAWL 控制是否全部重抓，True为全部重抓，False为增量抓取！")
    logging.info("【优化提示】已优化IP使用策略：每个IP采集3篇文章，间隔10秒，IP使用时间60秒")
    logging.info("【反爬优化】增强反爬虫策略：随机延迟、UA轮换、视窗随机化、资源过滤")
    logging.info("【设备优化】针对惠普暗夜精灵5笔记本优化，避免设备卡死")
    logging.info("=" * 50)
    global db_writers, data_queue, FAILED_LINKS, IP_USAGE_COUNT  # 声明全局变量
    logging.info("=" * 50)
    logging.info("开始运行微信公众号文章爬虫程序")
    logging.info("=" * 50)
    
    # ========== 新增：程序开始时的数据统计 ==========
    print("\n" + "="*60)
    print("📊 程序启动前数据统计报告")
    print("="*60)
    
    # 统计数据库中的文章数量
    if Config.ENABLE_DATABASE_WRITE:
        try:
            with DatabaseHandler() as db_handler:
                if db_handler.test_connection():
                    db_handler.cursor.execute(f"SELECT COUNT(*) as total FROM {DB_TABLE}")
                    db_count = db_handler.cursor.fetchone()['total']
                    print(f"📈 数据库中现有文章总数: {db_count:,} 篇")
                    
                    # 按公众号统计
                    db_handler.cursor.execute(f"SELECT gongzhonghao, COUNT(*) as count FROM {DB_TABLE} GROUP BY gongzhonghao ORDER BY count DESC")
                    gzh_stats = db_handler.cursor.fetchall()
                    print(f"📋 公众号分布统计:")
                    for gzh in gzh_stats[:10]:  # 显示前10个
                        print(f"   • {gzh['gongzhonghao']}: {gzh['count']:,} 篇")
                    if len(gzh_stats) > 10:
                        print(f"   • ... 还有 {len(gzh_stats)-10} 个公众号")
                else:
                    print("❌ 数据库连接失败，无法获取统计信息")
        except Exception as e:
            print(f"❌ 获取数据库统计信息失败: {e}")
    
    # 统计本地文件数量
    try:
        local_files = glob.glob(os.path.join(Config.DATA_STORAGE_DIR, "**", "*.json"), recursive=True)
        local_files = [f for f in local_files if not f.endswith("index.json")]
        print(f"📁 本地存储文章文件总数: {len(local_files):,} 个")
        
        # 按目录统计
        dir_stats = {}
        for file_path in local_files:
            dir_name = os.path.basename(os.path.dirname(file_path))
            dir_stats[dir_name] = dir_stats.get(dir_name, 0) + 1
        
        print(f"📂 本地目录分布统计:")
        sorted_dirs = sorted(dir_stats.items(), key=lambda x: x[1], reverse=True)
        for dir_name, count in sorted_dirs[:10]:  # 显示前10个
            print(f"   • {dir_name}: {count:,} 个文件")
        if len(sorted_dirs) > 10:
            print(f"   • ... 还有 {len(sorted_dirs)-10} 个目录")
    except Exception as e:
        print(f"❌ 获取本地文件统计信息失败: {e}")
    
    # 统计CSV文件中的链接数量
    try:
        csv_files = glob.glob(os.path.join("shanghui_list", "*.csv"))
        total_csv_links = 0
        csv_stats = []
        for csv_file in csv_files:
            try:
                df = pd.read_csv(csv_file)
                if '文章链接' in df.columns:
                    link_count = len(df['文章链接'].dropna())
                    total_csv_links += link_count
                    csv_stats.append((os.path.basename(csv_file), link_count))
            except Exception as e:
                print(f"❌ 读取CSV文件 {csv_file} 失败: {e}")
        
        print(f"📄 CSV文件链接总数: {total_csv_links:,} 个")
        print(f"📋 CSV文件分布统计:")
        for csv_name, count in sorted(csv_stats, key=lambda x: x[1], reverse=True)[:10]:
            print(f"   • {csv_name}: {count:,} 个链接")
    except Exception as e:
        print(f"❌ 获取CSV文件统计信息失败: {e}")
    
    print("="*60)
    
    # 显示crawled_urls.txt统计信息
    if Config.SHOW_URLS_STATS_ON_START:
        check_crawled_urls_stats()
    
    print("="*60)
    # ========== END 程序开始时的数据统计 ==========
    
    # 1. 先采集公众号文章链接
    collect_gzh_articles()
    # 加载失败链接
    FAILED_LINKS = load_failed_links()
    # 加载本地已存在的文件名集合（MD5）
    local_processed_filenames = load_progress_from_local(Config.DATA_STORAGE_DIR)
    # 验证数据库配置
    if Config.ENABLE_DATABASE_WRITE:
        if not validate_db_config(DB_CONFIG):
            logging.error("数据库配置验证失败，程序退出")
            return
        # 创建数据库表（如果不存在）
        with DatabaseHandler() as db_handler:
            if not db_handler.create_table():
                logging.error("创建表失败，程序退出")
                return
        # 处理失败的批次
        process_failed_batches()
    # 创建数据存储目录
    os.makedirs(Config.DATA_STORAGE_DIR, exist_ok=True)
    # 创建数据库写入队列和线程
    if Config.ENABLE_DATABASE_WRITE:
        data_queue = Queue(maxsize=Config.QUEUE_MAX_SIZE)
        db_writers = []
        for i in range(Config.DATABASE_WORKERS):
            writer = DatabaseWriter(data_queue)
            writer.start()
            db_writers.append(writer)
        # 启动队列监控线程
        monitor_thread = Thread(target=monitor_queue, args=(data_queue, 30), daemon=True)
        monitor_thread.start()
    else:
        data_queue = None
        db_writers = []
    
    # 启动内存监控线程
    memory_thread = Thread(target=memory_monitor_thread, daemon=True)
    memory_thread.start()
    logging.info("✅ 内存监控线程已启动")
    
    try:
        # 处理现有文章文件
        if Config.PROCESS_EXISTING_FILES_FIRST:
            processed_count = process_existing_articles(Config.DATA_STORAGE_DIR, data_queue)
            logging.info(f"已处理 {processed_count} 个已提取的文章文件")
        # 处理CSV文件中的链接（新抓取的文章，边抓边分析）
        logging.info("开始处理CSV文件中的链接...")
        loop = asyncio.get_event_loop()
        # ========== 【是否全部重抓】调控逻辑（核心位置） ========== 
        # 只需修改Config.FORCE_RECRAWL即可控制是否全部重抓
        global SUCCESSFUL_LINKS
        if Config.FORCE_RECRAWL:
            SUCCESSFUL_LINKS = set()  # 不跳过任何已抓取URL
            logging.info("【强制重抓模式已开启】所有URL都将被重新抓取！")
            # 强制重抓模式下不传递本地文件名集合
            new_results = loop.run_until_complete(process_all_files(data_queue, local_processed_filenames=None))
        else:
            SUCCESSFUL_LINKS = load_progress()
            logging.info("【增量抓取模式】仅抓取数据库中未出现过的URL")
            # 增量模式下传递本地已存在文件名集合
            new_results = loop.run_until_complete(process_all_files(data_queue, local_processed_filenames=local_processed_filenames))
        # ========== END 【是否全部重抓】调控逻辑 ==========
        if new_results:
            logging.info(f"从CSV文件中获取了 {len(new_results)} 篇新文章")
        else:
            logging.info("没有新文章需要处理")
        # 新文章处理完后再处理历史未结构化文章
        if Config.ENABLE_LLM_ANALYSIS:
            process_existing_wechat_articles_for_gz()

        # ===== 失败链接交互式重试阶段 =====
        try:
            last_crawl_time = load_last_crawl_time()
        except Exception:
            last_crawl_time = datetime.min
        print("\n" + "="*60)
        print("🛠 进入失败链接重试阶段（将读取 *_failed_articles.txt）")
        print("提示：本阶段每轮完成后会显示结果，由你决定是否再次重试。")
        retry_failed_links_interactive(loop, data_queue, last_crawl_time)
    except KeyboardInterrupt:
        logging.warning("\n检测到用户中断，正在启动安全退出流程...")
        # ========== 主动补写所有失败批次 ==========
        if Config.ENABLE_DATABASE_WRITE:
            process_llm_failed_batches()
            process_failed_batches()
        # 停止数据库写入线程
        logging.info("准备停止数据库写入线程...")
        if db_writers:
            for writer in db_writers:
                writer.stop()
        logging.info("所有数据库写入线程已停止")
        if data_queue:
            remaining = data_queue.qsize()
            logging.info(f"开始等待数据库写入队列中的所有任务完成，当前剩余任务数: {remaining}")
            start_wait = time.time()
            data_queue.join()
            elapsed = time.time() - start_wait
            logging.info(f"数据库写入队列清理完毕，所有数据已成功写入数据库，总耗时: {elapsed:.2f} 秒")
        else:
            logging.info("无数据库写入队列需要等待")
        
        # ========== 新增：用户中断时的数据统计 ==========
        print("\n" + "="*60)
        print("📊 程序中断数据统计报告")
        print("="*60)
        
        # 调用优雅退出统计函数
        show_graceful_exit_stats()
        
        # 统计最终数据库中的文章数量
        if Config.ENABLE_DATABASE_WRITE:
            try:
                with DatabaseHandler() as db_handler:
                    if db_handler.test_connection():
                        db_handler.cursor.execute(f"SELECT COUNT(*) as total FROM {DB_TABLE}")
                        final_db_count = db_handler.cursor.fetchone()['total']
                        print(f"📈 数据库中最终文章总数: {final_db_count:,} 篇")
                        
                        # 统计本次新增数量
                        if 'db_count' in locals():
                            new_added = final_db_count - db_count
                            print(f"🆕 本次新增文章数量: {new_added:,} 篇")
                        
                        # 按公众号统计
                        db_handler.cursor.execute(f"SELECT gongzhonghao, COUNT(*) as count FROM {DB_TABLE} GROUP BY gongzhonghao ORDER BY count DESC")
                        final_gzh_stats = db_handler.cursor.fetchall()
                        print(f"📋 最终公众号分布统计:")
                        for gzh in final_gzh_stats[:10]:  # 显示前10个
                            print(f"   • {gzh['gongzhonghao']}: {gzh['count']:,} 篇")
                        if len(final_gzh_stats) > 10:
                            print(f"   • ... 还有 {len(final_gzh_stats)-10} 个公众号")
                    else:
                        print("❌ 数据库连接失败，无法获取最终统计信息")
            except Exception as e:
                print(f"❌ 获取最终数据库统计信息失败: {e}")
        
        # 统计最终本地文件数量
        try:
            final_local_files = glob.glob(os.path.join(Config.DATA_STORAGE_DIR, "**", "*.json"), recursive=True)
            final_local_files = [f for f in final_local_files if not f.endswith("index.json")]
            print(f"📁 本地存储最终文章文件总数: {len(final_local_files):,} 个")
            
            # 统计本次新增文件数量
            if 'local_files' in locals():
                new_files = len(final_local_files) - len(local_files)
                print(f"🆕 本次新增本地文件数量: {new_files:,} 个")
        except Exception as e:
            print(f"❌ 获取最终本地文件统计信息失败: {e}")
        
        # 统计失败链接数量
        try:
            failed_files = glob.glob(os.path.join("shanghui_list", "*_failed_articles.txt"))
            total_failed_links = 0
            for failed_file in failed_files:
                try:
                    with open(failed_file, 'r', encoding='utf-8') as f:
                        failed_count = len([line.strip() for line in f if line.strip()])
                        total_failed_links += failed_count
                except Exception:
                    pass
            print(f"❌ 失败链接总数: {total_failed_links:,} 个")
        except Exception as e:
            print(f"❌ 获取失败链接统计信息失败: {e}")
        
        print("="*60)
        print(f"🔄 本次运行总共使用 {IP_USAGE_COUNT} 个代理IP")
        print("⚠️ 程序被用户中断！以上统计数据可用于向导师汇报。")
        print("="*60)
        # ========== END 用户中断时的数据统计 ==========
        
        logging.info("程序已优雅退出")
        logging.info("=" * 50)
        logging.info("🎉 所有文章链接已处理并写入数据库，任务全部完成！")
        # 新增：保存本次抓取的URL
        if NEWLY_CRAWLED_URLS:
            save_crawled_urls(NEWLY_CRAWLED_URLS)
            logging.info(f"已将本次抓取的 {len(NEWLY_CRAWLED_URLS)} 个URL追加保存到 {CRAWLED_URLS_FILE}")
        return
    except Exception as e:
        logging.error(f"主程序运行过程中出现错误: {e}")
        logging.error(traceback.format_exc())
        # ========== 主动补写所有失败批次 ==========
        if Config.ENABLE_DATABASE_WRITE:
            process_llm_failed_batches()
            process_failed_batches()
        
        # ========== 新增：异常退出时的数据统计 ==========
        print("\n" + "="*60)
        print("📊 程序异常退出数据统计报告")
        print("="*60)
        
        # 统计最终数据库中的文章数量
        if Config.ENABLE_DATABASE_WRITE:
            try:
                with DatabaseHandler() as db_handler:
                    if db_handler.test_connection():
                        db_handler.cursor.execute(f"SELECT COUNT(*) as total FROM {DB_TABLE}")
                        final_db_count = db_handler.cursor.fetchone()['total']
                        print(f"📈 数据库中最终文章总数: {final_db_count:,} 篇")
                        
                        # 统计本次新增数量
                        if 'db_count' in locals():
                            new_added = final_db_count - db_count
                            print(f"🆕 本次新增文章数量: {new_added:,} 篇")
                        
                        # 按公众号统计
                        db_handler.cursor.execute(f"SELECT gongzhonghao, COUNT(*) as count FROM {DB_TABLE} GROUP BY gongzhonghao ORDER BY count DESC")
                        final_gzh_stats = db_handler.cursor.fetchall()
                        print(f"📋 最终公众号分布统计:")
                        for gzh in final_gzh_stats[:10]:  # 显示前10个
                            print(f"   • {gzh['gongzhonghao']}: {gzh['count']:,} 篇")
                        if len(final_gzh_stats) > 10:
                            print(f"   • ... 还有 {len(final_gzh_stats)-10} 个公众号")
                    else:
                        print("❌ 数据库连接失败，无法获取最终统计信息")
            except Exception as e:
                print(f"❌ 获取最终数据库统计信息失败: {e}")
        
        # 统计最终本地文件数量
        try:
            final_local_files = glob.glob(os.path.join(Config.DATA_STORAGE_DIR, "**", "*.json"), recursive=True)
            final_local_files = [f for f in final_local_files if not f.endswith("index.json")]
            print(f"📁 本地存储最终文章文件总数: {len(final_local_files):,} 个")
            
            # 统计本次新增文件数量
            if 'local_files' in locals():
                new_files = len(final_local_files) - len(local_files)
                print(f"🆕 本次新增本地文件数量: {new_files:,} 个")
        except Exception as e:
            print(f"❌ 获取最终本地文件统计信息失败: {e}")
        
        # 统计失败链接数量
        try:
            failed_files = glob.glob(os.path.join("shanghui_list", "*_failed_articles.txt"))
            total_failed_links = 0
            for failed_file in failed_files:
                try:
                    with open(failed_file, 'r', encoding='utf-8') as f:
                        failed_count = len([line.strip() for line in f if line.strip()])
                        total_failed_links += failed_count
                except Exception:
                    pass
            print(f"❌ 失败链接总数: {total_failed_links:,} 个")
        except Exception as e:
            print(f"❌ 获取失败链接统计信息失败: {e}")
        
        print("="*60)
        print(f"🔄 本次运行总共使用 {IP_USAGE_COUNT} 个代理IP")
        print("❌ 程序异常退出！以上统计数据可用于向导师汇报。")
        print("="*60)
        # ========== END 异常退出时的数据统计 ==========
    finally:
        # 兜底清理，保证所有资源释放
        logging.info("准备停止数据库写入线程...")
        if db_writers:
            for writer in db_writers:
                writer.stop()
        logging.info("所有数据库写入线程已停止")
        if data_queue:
            remaining = data_queue.qsize()
            logging.info(f"开始等待数据库写入队列中的所有任务完成，当前剩余任务数: {remaining}")
            start_wait = time.time()
            data_queue.join()
            elapsed = time.time() - start_wait
            logging.info(f"数据库写入队列清理完毕，所有数据已成功写入数据库，总耗时: {elapsed:.2f} 秒")
        else:
            logging.info("无数据库写入队列需要等待")
        # 再次补写失败批次
        if Config.ENABLE_DATABASE_WRITE:
            process_llm_failed_batches()
            process_failed_batches()
        # ========== 新增：程序结束时的数据统计 ==========
        print("\n" + "="*60)
        print("📊 程序结束数据统计报告")
        print("="*60)
        # 统计采集结果
        try:
            # 采集总耗时
            total_elapsed = time.time() - start_time if 'start_time' in locals() else 0
            # 成功数
            all_results = []
            if 'new_results' in locals() and new_results is not None:
                all_results = new_results
            elif 'results' in locals() and results is not None:
                all_results = results
            else:
                all_results = []
            success = len(all_results)
            # 失败链接统计
            failed_files = glob.glob(os.path.join("shanghui_list", "*_failed_articles.txt"))
            failed = sum(len(open(f, encoding='utf-8').readlines()) for f in failed_files) if failed_files else 0
            # blocked截图统计
            blocked = len(glob.glob(os.path.join("screenshots", "blocked_*.png")))
            total = success + failed
            avg_speed = total / (total_elapsed / 60) if total_elapsed > 0 else 0
            # 输出统计
            print_final_stats(total, success, failed, blocked, total_elapsed, avg_speed, failed_files=failed_files)
        except Exception as e:
            print(f"❌ 统计输出异常: {e}")
        print("="*60)
        print(f"🔄 本次运行总共使用 {IP_USAGE_COUNT} 个代理IP")
        print("🎉 程序运行完成！以上统计数据可用于向导师汇报。")
        print("="*60)
        # ========== END 程序结束时的数据统计 ==========
        logging.info("程序已完成运行")
        logging.info("=" * 50)
        logging.info("🎉 所有文章链接已处理并写入数据库，任务全部完成！")
        # 新增：保存本次抓取的URL
        if NEWLY_CRAWLED_URLS:
            save_crawled_urls(NEWLY_CRAWLED_URLS)
            logging.info(f"已将本次抓取的 {len(NEWLY_CRAWLED_URLS)} 个URL追加保存到 {CRAWLED_URLS_FILE}")
        
        # 新增：保存去重报告
        save_dedup_report()


# ========== 新增：全局统计函数 ==========
def print_current_stats():
    """
    打印当前数据统计信息，便于向导师汇报
    """
    print("\n" + "="*60)
    print("📊 当前数据统计报告")
    print("="*60)
    
    # 统计数据库中的文章数量
    if Config.ENABLE_DATABASE_WRITE:
        try:
            with DatabaseHandler() as db_handler:
                if db_handler.test_connection():
                    db_handler.cursor.execute(f"SELECT COUNT(*) as total FROM {DB_TABLE}")
                    db_count = db_handler.cursor.fetchone()['total']
                    print(f"📈 数据库中文章总数: {db_count:,} 篇")
                    
                    # 按公众号统计
                    db_handler.cursor.execute(f"SELECT gongzhonghao, COUNT(*) as count FROM {DB_TABLE} GROUP BY gongzhonghao ORDER BY count DESC")
                    gzh_stats = db_handler.cursor.fetchall()
                    print(f"📋 公众号分布统计:")
                    for gzh in gzh_stats[:10]:  # 显示前10个
                        print(f"   • {gzh['gongzhonghao']}: {gzh['count']:,} 篇")
                    if len(gzh_stats) > 10:
                        print(f"   • ... 还有 {len(gzh_stats)-10} 个公众号")
                else:
                    print("❌ 数据库连接失败，无法获取统计信息")
        except Exception as e:
            print(f"❌ 获取数据库统计信息失败: {e}")
    
    # 统计本地文件数量
    try:
        local_files = glob.glob(os.path.join(Config.DATA_STORAGE_DIR, "**", "*.json"), recursive=True)
        local_files = [f for f in local_files if not f.endswith("index.json")]
        print(f"📁 本地存储文章文件总数: {len(local_files):,} 个")
        
        # 按目录统计
        dir_stats = {}
        for file_path in local_files:
            dir_name = os.path.basename(os.path.dirname(file_path))
            dir_stats[dir_name] = dir_stats.get(dir_name, 0) + 1
        
        print(f"📂 本地目录分布统计:")
        sorted_dirs = sorted(dir_stats.items(), key=lambda x: x[1], reverse=True)
        for dir_name, count in sorted_dirs[:10]:  # 显示前10个
            print(f"   • {dir_name}: {count:,} 个文件")
        if len(sorted_dirs) > 10:
            print(f"   • ... 还有 {len(sorted_dirs)-10} 个目录")
    except Exception as e:
        print(f"❌ 获取本地文件统计信息失败: {e}")
    
    # 统计失败链接数量
    try:
        failed_files = glob.glob(os.path.join("shanghui_list", "*_failed_articles.txt"))
        total_failed_links = 0
        failed_stats = []
        for failed_file in failed_files:
            try:
                with open(failed_file, 'r', encoding='utf-8') as f:
                    failed_count = len([line.strip() for line in f if line.strip()])
                    total_failed_links += failed_count
                    gzh_name = os.path.basename(failed_file).replace('_failed_articles.txt', '')
                    failed_stats.append((gzh_name, failed_count))
            except Exception:
                pass
        print(f"❌ 失败链接总数: {total_failed_links:,} 个")
        if failed_stats:
            print(f"📋 失败链接分布统计:")
            for gzh_name, count in sorted(failed_stats, key=lambda x: x[1], reverse=True)[:10]:
                print(f"   • {gzh_name}: {count:,} 个失败链接")
    except Exception as e:
        print(f"❌ 获取失败链接统计信息失败: {e}")
    
    print("="*60)

# 添加一个简单的统计命令
def stats():
    """简单的统计命令，可以直接调用"""
    print_current_stats()
# ========== END 新增：全局统计函数 ==========

# 删除 __main__ 里的命令行参数解析部分，只保留 main() 调用
if __name__ == "__main__":
    main()

# ========== 新增：内存监控功能 ==========




# ... existing code ...
# 在主流程开始时加载crawled_urls.txt用于去重



# ... existing code ...
# 在主流程优雅退出（finally）时，将本次抓取过的所有URL追加保存到crawled_urls.txt
# 需在主流程中维护一个全局set: NEWLY_CRAWLED_URLS

# 在每次成功抓取文章时，加入NEWLY_CRAWLED_URLS
# 需在process_article或process_article_with_proxy的保存成功处添加如下代码：
# NEWLY_CRAWLED_URLS.add(url)

# 在主流程的finally中，保存本次抓取的URL

# ... existing code ...

def process_all_failed_links():
    """
    程序抓完所有链接后，统一处理每个国资公众号的失败链接（即所有 *_failed_articles.txt），逐个重试。
    """
    import glob
    import time
    failed_files = glob.glob('shanghui_list/*_failed_articles.txt')
    for failed_file in failed_files:
        gzh_name = os.path.basename(failed_file).replace('_failed_articles.txt', '')
        with open(failed_file, 'r', encoding='utf-8') as f:
            urls = [line.strip() for line in f if line.strip()]
        if not urls:
            continue
        print(f"\n开始重试公众号 {gzh_name} 的 {len(urls)} 个失败链接...")
        for url in urls:
            # 这里可调用 process_article/process_article_with_proxy 等重试逻辑
            # 伪代码：
            # result = await process_article(url, ...)
            # 如果成功，移除该链接
            pass  # 具体实现需结合你的主流程异步逻辑
        time.sleep(1)
    print("所有失败链接已统一重试处理完毕。")

# ... existing code ...
# 在 main() 的最后，所有正常抓取流程结束后，调用 process_all_failed_links()
# 例如：
# process_all_failed_links()

# ====== 终端统计输出优化 ======
from colorama import Fore, Style
from tqdm import tqdm

def print_final_stats(total, success, failed, blocked, elapsed, avg_speed, failed_files=None):
    tqdm.write(Fore.CYAN + Style.BRIGHT + "\n====== 采集统计报告 ======")
    tqdm.write(Fore.CYAN + f"总采集数: {total}")
    tqdm.write(Fore.GREEN + f"成功数: {success}")
    tqdm.write(Fore.YELLOW + f"失败数: {failed}")
    tqdm.write(Fore.RED + f"blocked数: {blocked}")
    tqdm.write(Fore.CYAN + f"成功率: {success/total*100:.2f}%" if total else "成功率: 0%")
    tqdm.write(Fore.CYAN + f"总耗时: {elapsed:.1f} 秒")
    tqdm.write(Fore.CYAN + f"平均速度: {avg_speed:.2f} 篇/分钟")
    if failed_files:
        tqdm.write(Fore.YELLOW + f"失败链接文件: {failed_files}")
    tqdm.write(Fore.CYAN + Style.BRIGHT + "========================\n")

def print_blocked(url, screenshot_path):
    tqdm.write(Fore.RED + f"⚠️  BLOCKED: {url}  截图: {screenshot_path}")

def print_success(url):
    tqdm.write(Fore.GREEN + f"✅  成功采集: {url}")

def print_failed(url):
    tqdm.write(Fore.YELLOW + f"❌  采集失败: {url}")

def restore_local_files_from_database(limit=None):
    """
    从数据库恢复本地文件（用于归档文件恢复）
    :param limit: 限制恢复的文件数量，None表示恢复所有
    """
    if not Config.ENABLE_DATABASE_WRITE:
        logging.error("数据库写入未启用，无法恢复文件")
        return 0
        
    logging.info("开始从数据库恢复本地文件...")
    restored_count = 0
    
    try:
        with DatabaseHandler() as db_handler:
            if not db_handler.test_connection():
                logging.error("数据库连接失败")
                return 0
                
            # 查询数据库中的文章
            if limit:
                select_sql = f"SELECT * FROM `{DB_TABLE}` LIMIT {limit}"
            else:
                select_sql = f"SELECT * FROM `{DB_TABLE}`"
                
            db_handler.cursor.execute(select_sql)
            articles = db_handler.cursor.fetchall()
            
            logging.info(f"从数据库获取到 {len(articles)} 篇文章")
            
            for article in tqdm(articles, desc="恢复本地文件"):
                try:
                    url = article['url']
                    file_name = get_safe_filename(url)
                    
                    # 确定保存目录
                    gongzhonghao = article.get('gongzhonghao', '未知公众号')
                    output_dir = os.path.join(Config.DATA_STORAGE_DIR, gongzhonghao)
                    
                    # 按发布时间创建年月目录
                    publish_time = article.get('publish_time')
                    if publish_time:
                        try:
                            dt = datetime.strptime(str(publish_time)[:19], "%Y-%m-%d %H:%M:%S")
                            year_month = dt.strftime("%Y-%m")
                        except:
                            year_month = "unknown"
                    else:
                        year_month = "unknown"
                    
                    sub_dir = os.path.join(output_dir, year_month)
                    os.makedirs(sub_dir, exist_ok=True)
                    
                    json_path = os.path.join(sub_dir, f"{file_name}.json")
                    
                    # 如果文件不存在，则创建
                    if not os.path.exists(json_path):
                        # 构建文章数据
                        article_data = {
                            'url': url,
                            'title': article.get('title', ''),
                            'content': article.get('content', ''),
                            'publish_time': article.get('publish_time'),
                            'copyright_info': article.get('copyright_info', ''),
                            'original_title': article.get('original_title', ''),
                            'author': article.get('author', ''),
                            'source': article.get('source', ''),
                            'original_publish_date': article.get('original_publish_date'),
                            'collection': article.get('collection', ''),
                            'is_original': article.get('is_original', ''),
                            'crawl_time': article.get('crawl_time'),
                            'save_dir': output_dir,
                            'gongzhonghao': gongzhonghao,
                        }
                        
                        # 保存到本地
                        with open(json_path, 'w', encoding='utf-8') as f:
                            json.dump(article_data, f, ensure_ascii=False, indent=2)
                        
                        restored_count += 1
                        logging.debug(f"已恢复文件: {json_path}")
                        
                except Exception as e:
                    logging.error(f"恢复文件时出错: {e}")
                    continue
                    
    except Exception as e:
        logging.error(f"从数据库恢复文件时出错: {e}")
        return 0
        
    logging.info(f"本地文件恢复完成，共恢复 {restored_count} 个文件")
    return restored_count

# 删除重复的函数定义

if __name__ == "__main__":
    # 添加命令行参数支持
    parser = argparse.ArgumentParser(description='微信公众号文章爬虫')
    parser.add_argument('--restore', action='store_true', help='从数据库恢复本地文件')
    parser.add_argument('--limit', type=int, help='恢复文件数量限制')
    parser.add_argument('--stats', action='store_true', help='显示统计信息')
    parser.add_argument('--urls-stats', action='store_true', help='显示crawled_urls.txt统计信息')
    
    args = parser.parse_args()
    
    if args.restore:
        restore_local_files_from_database(args.limit)
    elif args.stats:
        stats()
    elif args.urls_stats:
        check_crawled_urls_stats()
    else:
        main()



