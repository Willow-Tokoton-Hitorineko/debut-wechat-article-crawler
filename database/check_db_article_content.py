import pymysql
from prettytable import PrettyTable
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

DB_CONFIG = get_db_config()

MIN_CONTENT_LEN = 200  # 小于此长度视为异常

def check_gz_articles(cursor):
    cursor.execute("""
        SELECT id, url, title, LENGTH(content) AS content_length, gongzhonghao
        FROM wechat_articles
        WHERE gongzhonghao LIKE %s
    """, ("%国资%",))
    rows = cursor.fetchall()
    print(f"共检测到 {len(rows)} 篇国资类公众号文章\n")
    table = PrettyTable(["公众号", "ID", "标题", "内容长度", "URL", "异常"])
    abnormal_count = {}
    abnormal_urls = []
    for row in rows:
        is_abnormal = row['content_length'] < MIN_CONTENT_LEN
        if is_abnormal:
            abnormal_count[row['gongzhonghao']] = abnormal_count.get(row['gongzhonghao'], 0) + 1
            abnormal_urls.append(row['url'])
        table.add_row([
            row['gongzhonghao'],
            row['id'],
            row['title'][:20] + ("..." if len(row['title']) > 20 else ""),
            row['content_length'],
            row['url'],
            "内容过短" if is_abnormal else ""
        ])
    print(table)
    print("\n各公众号内容异常（过短）文章数：")
    for gzh, count in abnormal_count.items():
        print(f"{gzh}: {count} 篇")
    # 保存异常文章URL到文件
    if abnormal_urls:
        with open("abnormal_gz_articles.txt", "w", encoding="utf-8") as f:
            for url in abnormal_urls:
                f.write(url + "\n")
        print(f"\n已将 {len(abnormal_urls)} 个异常文章URL保存到 abnormal_gz_articles.txt")
    else:
        print("\n未发现内容异常的国资文章，无需导出URL。")

def check_govfund_articles(cursor):
    cursor.execute("""
        SELECT id, url, title, LENGTH(content) AS content_length
        FROM wechat_articles
        WHERE gongzhonghao = %s
    """, ("中国政府引导基金频道",))
    rows = cursor.fetchall()
    print(f"\n共检测到 {len(rows)} 篇中国政府引导基金频道文章\n")
    table = PrettyTable(["ID", "标题", "内容长度", "URL", "异常"])
    abnormal_urls = []
    for row in rows:
        is_abnormal = row['content_length'] < MIN_CONTENT_LEN
        if is_abnormal:
            abnormal_urls.append(row['url'])
        table.add_row([
            row['id'],
            row['title'][:20] + ("..." if len(row['title']) > 20 else ""),
            row['content_length'],
            row['url'],
            "内容过短" if is_abnormal else ""
        ])
    print(table)
    # 保存异常文章URL到文件
    if abnormal_urls:
        with open("abnormal_govfund_articles.txt", "w", encoding="utf-8") as f:
            for url in abnormal_urls:
                f.write(url + "\n")
        print(f"\n已将 {len(abnormal_urls)} 个异常文章URL保存到 abnormal_govfund_articles.txt")
    else:
        print("\n未发现内容异常的中国政府引导基金频道文章，无需导出URL。")

def main():
    conn = pymysql.connect(**DB_CONFIG)
    with conn.cursor(pymysql.cursors.DictCursor) as cursor:
        check_gz_articles(cursor)
        check_govfund_articles(cursor)

if __name__ == "__main__":
    main()