import pymysql
import json
from config.settings import ensure_repo_on_path, get_db_config

ensure_repo_on_path()

DB_CONFIG = get_db_config()

def fix_json_field(content):
    # 尝试修复content字段为合法JSON
    if content is None:
        return json.dumps("")
    if isinstance(content, (dict, list)):
        return json.dumps(content, ensure_ascii=False)
    if isinstance(content, str):
        try:
            # 能被json.loads的字符串
            parsed = json.loads(content)
            return json.dumps(parsed, ensure_ascii=False)
        except Exception:
            return json.dumps(content, ensure_ascii=False)
    return json.dumps(str(content), ensure_ascii=False)

def fix_str_field(val):
    # 去除json.dumps带来的多余引号
    if val is None:
        return None
    if isinstance(val, str) and val.startswith('"') and val.endswith('"'):
        try:
            # 如果是json.dumps过的内容
            return json.loads(val)
        except Exception:
            return val.strip('"')
    return val

def main():
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)
    cursor.execute("SELECT id, content, title, author, source FROM wechat_articles_json")
    rows = cursor.fetchall()
    for row in rows:
        id = row['id']
        # 修复content字段
        fixed_content = fix_json_field(row['content'])
        # 修复title/author/source字段
        fixed_title = fix_str_field(row['title'])
        fixed_author = fix_str_field(row['author'])
        fixed_source = fix_str_field(row['source'])
        # 只在有变化时更新
        if (fixed_content != row['content'] or
            fixed_title != row['title'] or
            fixed_author != row['author'] or
            fixed_source != row['source']):
            cursor.execute(
                "UPDATE wechat_articles_json SET content=%s, title=%s, author=%s, source=%s WHERE id=%s",
                (fixed_content, fixed_title, fixed_author, fixed_source, id)
            )
    db.commit()
    db.close()
    print("修复完成！")

if __name__ == '__main__':
    main()