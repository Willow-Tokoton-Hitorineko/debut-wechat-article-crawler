import os
import json
import glob
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

json_dir = "articles_content"  # 本地 json 主目录（不提交 Git）
output_file = "crawled_urls.txt"  # 输出到仓库外或本地，已在 .gitignore

def normalize_url(raw_url: str) -> str:
    """将URL规范化，用于一致性去重与写入。"""
    try:
        if not isinstance(raw_url, str) or not raw_url.strip():
            return raw_url
        parsed = urlparse(raw_url.strip())
        scheme = parsed.scheme.lower() or 'http'
        netloc = parsed.netloc.lower()
        path = parsed.path or '/'
        # 过滤追踪/临时参数并排序
        query_pairs = parse_qsl(parsed.query, keep_blank_values=False)
        filtered = []
        drop_keys = {
            'utm_source','utm_medium','utm_campaign','utm_term','utm_content','spm','from','clicktime','ascene','scene',
            'key','pass_ticket','wx_header','token','timestamp','chksm','exportkey','forceh5','biz','mid','idx','sn','lang'
        }
        for k, v in query_pairs:
            if k in drop_keys or k.startswith('utm_'):
                continue
            filtered.append((k, v))
        filtered.sort(key=lambda kv: (kv[0], kv[1]))
        query = urlencode(filtered, doseq=True)
        fragment = ''
        normalized = urlunparse((scheme, netloc, path, '', query, fragment))
        if normalized.endswith('/') and path != '/':
            normalized = normalized.rstrip('/')
        return normalized
    except Exception:
        return raw_url

def load_existing_urls():
    """加载已存在的URL（读取即规范化）。"""
    existing_urls = set()
    if os.path.exists(output_file):
        try:
            with open(output_file, "r", encoding="utf-8") as f:
                for line in f:
                    url = line.strip()
                    if url:
                        existing_urls.add(normalize_url(url))
            print(f"从 {output_file} 加载了 {len(existing_urls)} 个已存在的规范化URL")
        except Exception as e:
            print(f"读取 {output_file} 失败: {e}")
    else:
        print(f"{output_file} 文件不存在，将创建新文件")
    return existing_urls

def scan_local_json_urls():
    """扫描本地JSON文件中的URL，返回规范化URL集合与重复映射。"""
    local_urls = set()
    duplicates_map = {}
    json_files = glob.glob(os.path.join(json_dir, "**", "*.json"), recursive=True)
    json_files = [f for f in json_files if not f.endswith("index.json")]  # 排除index.json
    
    print(f"开始扫描 {json_dir} 目录下的JSON文件...")
    processed_count = 0
    error_count = 0
    
    for file in json_files:
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
                url = data.get("url")
                if url:
                    norm = normalize_url(url)
                    local_urls.add(norm)
                    # 记录规范化URL对应的文件路径，用于重复文件检测
                    lst = duplicates_map.get(norm)
                    if lst is None:
                        duplicates_map[norm] = [file]
                    else:
                        lst.append(file)
                    processed_count += 1
                else:
                    print(f"警告: {file} 中没有找到url字段")
        except Exception as e:
            print(f"读取 {file} 失败: {e}")
            error_count += 1
    
    print(f"扫描完成: 处理了 {processed_count} 个文件，发现 {len(local_urls)} 个唯一规范化URL，错误 {error_count} 个文件")
    return local_urls, duplicates_map

def report_local_duplicates(duplicates_map):
    """输出本地重复采集报告（基于规范化URL出现多个文件）。"""
    duplicate_entries = {k: v for k, v in duplicates_map.items() if len(v) > 1}
    if not duplicate_entries:
        print("\n✅ 未发现基于规范化URL的本地重复采集文件。")
        return
    print("\n⚠️ 发现本地重复采集（同一规范化URL对应多个文件）:")
    total = 0
    for i, (norm_url, files) in enumerate(duplicate_entries.items(), 1):
        total += 1
        print(f"  {i}. {norm_url}")
        for p in files[:5]:
            print(f"     - {p}")
        if len(files) > 5:
            print(f"     - ... 还有 {len(files) - 5} 个文件")
    print(f"共发现 {total} 个规范化URL存在重复文件。")

def merge_and_save_urls(existing_urls, new_urls):
    """合并URL并保存（以规范化URL为准）。"""
    # 合并URL集合（均为规范化后的）
    all_urls = existing_urls | new_urls
    
    # 计算新增的URL
    added_urls = new_urls - existing_urls
    duplicate_urls = new_urls & existing_urls
    
    print(f"\n📊 补录统计:")
    print(f"   • 原有URL数量: {len(existing_urls)}")
    print(f"   • 本地发现URL数量: {len(new_urls)}")
    print(f"   • 新增URL数量: {len(added_urls)}")
    print(f"   • 重复URL数量: {len(duplicate_urls)}")
    print(f"   • 最终总URL数量: {len(all_urls)}")
    
    if added_urls:
        print(f"\n📝 新增的URL:")
        for i, url in enumerate(sorted(added_urls)[:10], 1):  # 只显示前10个
            print(f"   {i}. {url}")
        if len(added_urls) > 10:
            print(f"   ... 还有 {len(added_urls) - 10} 个URL")
    else:
        print(f"\n✅ 没有发现新的URL，所有URL都已存在于 {output_file} 中")
    
    # 保存到文件（按规范化URL写回）
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            for url in sorted(all_urls):
                f.write(url + "\n")
        print(f"\n💾 已将 {len(all_urls)} 个URL保存到 {output_file}")
        return True
    except Exception as e:
        print(f"❌ 保存文件失败: {e}")
        return False

def main():
    """主函数"""
    print("=" * 60)
    print("🔄 智能增量补录本地JSON文件URL到crawled_urls.txt")
    print("=" * 60)
    
    # 检查目录是否存在
    if not os.path.exists(json_dir):
        print(f"❌ 目录不存在: {json_dir}")
        return
    
    # 1. 加载已存在的URL
    existing_urls = load_existing_urls()
    
    # 2. 扫描本地JSON文件
    local_urls, duplicates_map = scan_local_json_urls()
    # 2.1 写入前重复文件检测报告
    report_local_duplicates(duplicates_map)
    
    if not local_urls:
        print("❌ 没有在本地JSON文件中找到任何URL")
        return
    
    # 3. 合并并保存（规范化写入）
    success = merge_and_save_urls(existing_urls, local_urls)
    
    if success:
        print("\n✅ 补录完成！")
        print(f"📁 文件位置: {os.path.abspath(output_file)}")
    else:
        print("\n❌ 补录失败！")

if __name__ == "__main__":
    main() 