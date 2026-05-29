#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库写入问题诊断脚本
用于分析数据库写入问题和数据一致性
"""

import os
import json
import logging
from datetime import datetime
import pymysql
from pymysql.cursors import DictCursor
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

# 数据库配置
DB_CONFIG = get_db_config()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('database_diagnosis.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

DB_TABLE = "wechat_articles_json"

class DatabaseDiagnosis:
    def __init__(self):
        self.connection = None
        self.cursor = None
        
    def connect(self):
        """连接数据库"""
        try:
            self.connection = pymysql.connect(**DB_CONFIG)
            self.cursor = self.connection.cursor(DictCursor)
            logging.info("数据库连接成功")
            return True
        except Exception as e:
            logging.error(f"数据库连接失败: {e}")
            return False
            
    def disconnect(self):
        """断开数据库连接"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
            
    def get_database_stats(self):
        """获取数据库统计信息"""
        try:
            # 总记录数
            self.cursor.execute(f"SELECT COUNT(*) as total FROM `{DB_TABLE}`")
            total_records = self.cursor.fetchone()['total']
            
            # 按公众号分组的记录数
            self.cursor.execute(f"SELECT gongzhonghao, COUNT(*) as count FROM `{DB_TABLE}` GROUP BY gongzhonghao ORDER BY count DESC")
            by_gongzhonghao = self.cursor.fetchall()
            
            # 重复URL统计
            self.cursor.execute(f"SELECT url, COUNT(*) as count FROM `{DB_TABLE}` GROUP BY url HAVING count > 1")
            duplicate_urls = self.cursor.fetchall()
            
            # 最近的记录
            self.cursor.execute(f"SELECT id, url, title, crawl_time FROM `{DB_TABLE}` ORDER BY id DESC LIMIT 10")
            recent_records = self.cursor.fetchall()
            
            return {
                'total_records': total_records,
                'by_gongzhonghao': by_gongzhonghao,
                'duplicate_urls': duplicate_urls,
                'recent_records': recent_records
            }
        except Exception as e:
            logging.error(f"获取数据库统计信息失败: {e}")
            return None
            
    def analyze_local_files(self, directory="articles_content"):
        """分析本地文件"""
        try:
            local_files = []
            total_files = 0
            
            if os.path.exists(directory):
                for root, dirs, files in os.walk(directory):
                    for file in files:
                        if file.endswith('.json'):
                            file_path = os.path.join(root, file)
                            try:
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    data = json.load(f)
                                    if isinstance(data, dict) and 'url' in data:
                                        local_files.append({
                                            'file': file_path,
                                            'url': data.get('url', ''),
                                            'title': data.get('title', ''),
                                            'gongzhonghao': os.path.basename(root)
                                        })
                                        total_files += 1
                            except Exception as e:
                                logging.warning(f"读取文件失败 {file_path}: {e}")
                                
            return {
                'total_files': total_files,
                'local_files': local_files
            }
        except Exception as e:
            logging.error(f"分析本地文件失败: {e}")
            return None
            
    def check_data_consistency(self):
        """检查数据一致性"""
        try:
            # 获取数据库中的URL
            self.cursor.execute(f"SELECT url FROM `{DB_TABLE}`")
            db_urls = {row['url'] for row in self.cursor.fetchall()}
            
            # 获取本地文件中的URL
            local_data = self.analyze_local_files()
            if not local_data:
                return None
                
            local_urls = {file['url'] for file in local_data['local_files'] if file['url']}
            
            # 分析差异
            only_in_local = local_urls - db_urls
            only_in_db = db_urls - local_urls
            common_urls = local_urls & db_urls
            
            return {
                'local_total': len(local_urls),
                'db_total': len(db_urls),
                'only_in_local': len(only_in_local),
                'only_in_db': len(only_in_db),
                'common_urls': len(common_urls),
                'local_urls_sample': list(only_in_local)[:10],
                'db_urls_sample': list(only_in_db)[:10]
            }
        except Exception as e:
            logging.error(f"检查数据一致性失败: {e}")
            return None
            
    def analyze_duplicates(self):
        """分析重复数据"""
        try:
            # 检查URL重复
            self.cursor.execute(f"SELECT url, COUNT(*) as count FROM `{DB_TABLE}` GROUP BY url HAVING count > 1")
            duplicate_urls = self.cursor.fetchall()
            
            # 检查内容重复（基于标题）
            self.cursor.execute(f"SELECT title, COUNT(*) as count FROM `{DB_TABLE}` GROUP BY title HAVING count > 1")
            duplicate_titles = self.cursor.fetchall()
            
            return {
                'duplicate_urls': duplicate_urls,
                'duplicate_titles': duplicate_titles
            }
        except Exception as e:
            logging.error(f"分析重复数据失败: {e}")
            return None
            
    def generate_report(self):
        """生成诊断报告"""
        logging.info("开始数据库诊断...")
        
        if not self.connect():
            return
            
        try:
            # 1. 数据库统计
            db_stats = self.get_database_stats()
            if db_stats:
                logging.info("=== 数据库统计 ===")
                logging.info(f"总记录数: {db_stats['total_records']}")
                logging.info("按公众号分组:")
                for item in db_stats['by_gongzhonghao']:
                    logging.info(f"  {item['gongzhonghao']}: {item['count']} 条")
                    
                if db_stats['duplicate_urls']:
                    logging.warning(f"发现 {len(db_stats['duplicate_urls'])} 个重复URL")
                    for item in db_stats['duplicate_urls'][:5]:
                        logging.warning(f"  URL: {item['url']}, 重复次数: {item['count']}")
                        
            # 2. 本地文件分析
            local_stats = self.analyze_local_files()
            if local_stats:
                logging.info("=== 本地文件统计 ===")
                logging.info(f"本地文件总数: {local_stats['total_files']}")
                
            # 3. 数据一致性检查
            consistency = self.check_data_consistency()
            if consistency:
                logging.info("=== 数据一致性检查 ===")
                logging.info(f"本地URL数: {consistency['local_total']}")
                logging.info(f"数据库URL数: {consistency['db_total']}")
                logging.info(f"仅在本地: {consistency['only_in_local']}")
                logging.info(f"仅在数据库: {consistency['only_in_db']}")
                logging.info(f"共同URL数: {consistency['common_urls']}")
                
                if consistency['only_in_local'] > 0:
                    logging.warning("发现仅在本地存在的URL:")
                    for url in consistency['local_urls_sample']:
                        logging.warning(f"  {url}")
                        
            # 4. 重复数据分析
            duplicates = self.analyze_duplicates()
            if duplicates:
                logging.info("=== 重复数据分析 ===")
                logging.info(f"重复URL数: {len(duplicates['duplicate_urls'])}")
                logging.info(f"重复标题数: {len(duplicates['duplicate_titles'])}")
                
        finally:
            self.disconnect()
            
if __name__ == "__main__":
    diagnosis = DatabaseDiagnosis()
    diagnosis.generate_report() 