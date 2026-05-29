# -*- coding: utf-8 -*-
import json
import os
import sys
from collections import defaultdict
from difflib import SequenceMatcher
import re
from datetime import datetime
import subprocess

def find_duplicate_paragraphs(text, min_length=50):
    text = clean_content(text)
    paragraphs = split_paragraphs(text)
    
    duplicates = []
    seen = {}
    
    for i, para in enumerate(paragraphs):
        if len(para) < min_length:
            continue
        
        if para in seen:
            if len(seen[para]) == 1:
                duplicates.append({
                    'content': para,
                    'positions': [seen[para][0], i]
                })
            else:
                duplicates[-1]['positions'].append(i)
        else:
            seen[para] = [i]
    
    return duplicates
import re
from datetime import datetime
import subprocess

def clean_content(text):
    """清理文章内容，去除无关文本和格式化内容
    参数:
    text: 原始文章内容
    去除以下内容:
      - 微信公众号固定文本(点击蓝字关注等)
      - 文末的来源/编辑/邮箱信息
      - 多余的空行和格式字符
    返回:
      清理后的文本内容，包括:
      - 规范化空格和换行符
      - 保留文章的核心内容
    """
    # 去除微信文章常见的固定文本
    text = re.sub(r'点击上方["\"]蓝字["\"]\n关注我们吧！\n', '', text)
    text = re.sub(r'来源：.*?\n', '', text)
    text = re.sub(r'编辑：.*?\n', '', text)
    text = re.sub(r'邮箱：.*?\n', '', text)
    # 去除多余的空行
    text = re.sub(r'\n\s*\n', '\n', text)
    return text.strip()

def split_paragraphs(text):
    # 将文本分割成有意义的段落
    # 参数:
    # text: 要分割的文本内容
    # 处理规则:
    #   - 使用空行作为分隔符
    #   - 合并段落内的多行文本
    #   - 去除空白行
    #   - 保持原始顺序
    # 返回: 段落列表
    # 按换行符分割，去除空行和短行
    paragraphs = []
    current_paragraph = []
    
    for line in text.split('\n'):
        line = line.strip()
        if not line:  # 空行作为段落分隔符
            if current_paragraph:
                paragraphs.append(' '.join(current_paragraph))
                current_paragraph = []
        else:
            current_paragraph.append(line)
    
    # 添加最后一个段落
    if current_paragraph:
        paragraphs.append(' '.join(current_paragraph))
    
    return paragraphs

def find_duplicate_paragraphs(text, min_length=50):
    text = clean_content(text)
    paragraphs = split_paragraphs(text)
    
    duplicates = []
    seen = {}
    
    for i, para in enumerate(paragraphs):
        if len(para) < min_length:
            continue
        
        if para in seen:
            if len(seen[para]) == 1:
                duplicates.append({
                    'content': para,
                    'positions': [seen[para][0], i]
                })
            else:
                duplicates[-1]['positions'].append(i)
        else:
            seen[para] = [i]
    
    return duplicates

def find_similar_sentences(text, threshold=0.85, min_length=40):
    text = clean_content(text)
    sentences = re.split(r'([。！？\!]+)', text)
    sentences = [''.join(i) for i in zip(sentences[::2], sentences[1::2] + [''])]
    sentences = [s.strip() for s in sentences if len(s.strip()) >= min_length]
    
    similar_pairs = []
    
    for i in range(len(sentences)):
        for j in range(i + 1, len(sentences)):
            if abs(len(sentences[i]) - len(sentences[j])) / max(len(sentences[i]), len(sentences[j])) > 0.3:
                continue
            
            ratio = SequenceMatcher(None, sentences[i], sentences[j]).ratio()
            if ratio > threshold:
                similar_pairs.append({
                    'sentence1': sentences[i],
                    'sentence2': sentences[j],
                    'similarity': round(ratio, 2)
                })
    
    return similar_pairs
    text = clean_content(text)
    # 使用更精确的句子分割模式
    sentences = re.split(r'([。！？\!]+)', text)
    # 重新组合句子与标点
    sentences = [''.join(i) for i in zip(sentences[::2], sentences[1::2] + [''])]
    sentences = [s.strip() for s in sentences if
     len(s.strip()) >= min_length]
    
    similar_pairs = []
    
    for i in range(len(sentences)):
        for j in range(i + 1, len(sentences)):
            if abs(len(sentences[i]) - len(sentences[j])) / max(len(sentences[i]), len(sentences[j])) > 0.3:
                continue  # 长度差异过大的句子跳过比较
            
            ratio = SequenceMatcher(None, sentences[i], sentences[j]).ratio()
            if ratio > threshold:
                similar_pairs.append({
                    'sentence1': sentences[i],
                    'sentence2': sentences[j],
                    'similarity': round(ratio, 2)
                })
    
    return similar_pairs

def check_article_content(json_folder):
    problematic_articles = []
    total_count = 0
    processed_files = 0
    
    print("开始检查文章内容...")
    
    # 遍历所有子文件夹（按月份组织）
    for root, dirs, files in os.walk(json_folder):
        for filename in files:
            if not filename.endswith('.json'):
                continue
                
            file_path = os.path.join(root, filename)
            processed_files += 1
            print(f"\r正在处理第 {processed_files} 个文件: {os.path.relpath(file_path, json_folder)}", end='')
            
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    article = json.load(f)
                
                total_count += 1
                if 'content' not in article or 'url' not in article:
                    continue
                    
                content = article.get('content', '')
                duplicates = find_duplicate_paragraphs(content)
                similar = find_similar_sentences(content)
                
                if duplicates or similar:
                    article_info = {
                        'url': article['url'],
                        'title': article.get('title', '未知标题'),
                        'file': os.path.relpath(file_path, json_folder),
                        'publish_time': article.get('publish_time', '未知时间'),
                        'issues': []
                    }
                    
                    if duplicates:
                        article_info['issues'].append({
                            'type': '重复段落',
                            'count': len(duplicates),
                            'details': [{
                                'content': d['content'][:150] + '...' if len(d['content']) > 150 else d['content'],
                                'positions': d['positions']
                            } for d in duplicates]
                        })
                    
                    if similar:
                        article_info['issues'].append({
                            'type': '相似句子',
                            'count': len(similar),
                            'details': [{
                                'similarity': s['similarity'],
                                'sentence1': s['sentence1'][:100] + '...' if len(s['sentence1']) > 100 else s['sentence1'],
                                'sentence2': s['sentence2'][:100] + '...' if len(s['sentence2']) > 100 else s['sentence2']
                            } for s in similar[:3]]  # 只展示前3对相似句子
                        })
                    
                    problematic_articles.append(article_info)
                    
            except Exception as e:
                print(f"\n处理文件 {file_path} 时出错: {str(e)}")
                continue
    
    print("\n")  # 清除进度显示
    return problematic_articles, total_count

def save_report(articles, total_count, check_folder):
    # 获取文件夹名称并确保文件名不含空格
    folder_name = os.path.basename(check_folder).replace(' ', '_')
    
    # 在检查的文件夹中直接保存报告，使用 Quarto/Markdown (.qmd) 格式
    report_name = f'content_check_report_{folder_name}.qmd'
    report_path = os.path.join(check_folder, report_name)
    
    # 如果已存在同名文件，直接覆盖
    
    with open(report_path, 'w', encoding='utf-8') as f:
        # 写入 YAML 头信息
        f.write("---\n")
        f.write("title: 文章内容质量检查报告\n")
        f.write(f"date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("format: \n")
        f.write("  html: \n")
        f.write("    toc: true\n")
        f.write("    toc-depth: 3\n")
        f.write("---\n\n")
        
        f.write("# 文章内容质量检查报告\n\n")
        f.write("## 检查信息\n\n")
        f.write(f"- 检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"- 检查路径: {check_folder}\n")
        f.write("\n说明：本地路径可直接复制后在文件资源管理器中使用，便于快速定位文件\n")
        f.write(f"总文章数: {total_count}\n")
        f.write(f"问题文章数: {len(articles)}\n")
        if total_count > 0:
            f.write(f"问题比例: {len(articles)/total_count*100:.2f}%\n\n")
        
        f.write("\n## 统计信息\n\n")
        f.write(f"- 总文章数: {total_count}\n")
        f.write(f"- 问题文章数: {len(articles)}\n")
        if total_count > 0:
            f.write(f"- 问题比例: {len(articles)/total_count*100:.2f}%\n")
        
        f.write("\n## 待检查文章列表\n\n")
        
        for idx, article in enumerate(articles, 1):
            f.write(f"### {idx}. {article['title']}\n\n")
            f.write("| 项目 | 内容 |\n")
            f.write("|------|------|\n")
            f.write(f"| 发布时间 | {article['publish_time']} |\n")
            f.write(f"| 文章URL | [{article['url']}]({article['url']}) |\n")
            f.write(f"| 相对路径 | `{article['file']}` |\n")
            full_path = os.path.join(check_folder, article['file'])
            f.write(f"| 本地路径 | `{full_path}` |\n\n")
            
            for issue in article['issues']:
                f.write(f"\n【{issue['type']}】 - 发现{issue['count']}处\n")
                if issue['type'] == '重复段落':
                    for i, detail in enumerate(issue['details'], 1):
                        f.write(f"\n  {i}. 重复内容: {detail['content']}\n")
                        f.write(f"     出现位置: 第{', '.join(map(str, detail['positions']))}段\n")
                else:  # 相似句子
                    for i, detail in enumerate(issue['details'], 1):
                        f.write(f"\n  {i}. 相似度: {detail['similarity']}\n")
                        f.write(f"     句子1: {detail['sentence1']}\n")
                        f.write(f"     句子2: {detail['sentence2']}\n")
            
            f.write("\n" + "-" * 50 + "\n\n")
    
    return report_path

def main():
    # 让用户输入要检查的文件夹路径
    print("\n=== 文章内容查重工具 ===")
    print("说明：此工具用于检查JSON文件中content字段的重复内容")
    
    # 默认路径
    default_path = os.path.join("articles_content")
    
    # 获取用户输入
    print(f"\n默认检查路径: {default_path}")
    user_path = input("请输入要检查的文件夹路径（直接回车使用默认路径）：").strip()
    
    # 如果用户没有输入，使用默认路径
    check_folder = user_path if user_path else default_path
    
    # 验证路径是否存在
    if not os.path.exists(check_folder):
        print(f"\n错误：路径 {check_folder} 不存在！")
        return
        
    # 确认是文件夹
    if not os.path.isdir(check_folder):
        print(f"\n错误：{check_folder} 不是文件夹！")
        return
        
    print(f"\n开始检查路径: {check_folder} ...")
    
    problematic_articles, total_count = check_article_content(check_folder)
    
    if not problematic_articles:
        print("\n\n未发现问题文章！")
        return
        
    report_path = save_report(problematic_articles, total_count, check_folder)
    
    print("\n" + "="*50)
    print("\n检查完成！统计信息：")
    print(f"总文章数: {total_count}")
    print(f"发现问题文章数: {len(problematic_articles)}")
    if total_count > 0:
        print(f"问题比例: {len(problematic_articles)/total_count*100:.2f}%")
    
    print("\n报告位置：")
    print(f"{report_path}")
    
    # 使用默认关联程序打开文件
    try:
        if sys.platform == 'win32':
            os.system(f'start "" "{report_path}"')
        elif sys.platform == 'darwin':  # macOS
            os.system(f'open "{report_path}"')
        else:  # Linux
            os.system(f'xdg-open "{report_path}"')
        print("\n✓ 报告文件已打开")
    except Exception as e:
        print(f"\n! 无法自动打开文件，请手动查看报告")
        print(f"报告路径: {report_path}")

if __name__ == "__main__":
    main()
