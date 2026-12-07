"""灌入演示用古籍录文（含重字与漏字），幂等执行。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import db as dbmod  # noqa: E402
from app.lcs import validate_pins  # noqa: E402

DB_PATH = os.environ.get('DUIREAD_DB', '/data/duidui.db')

SEEDS = [
    {
        'title': '演示卷一：道经片段（重字＋漏字）',
        # 乙本（右）漏一“非”字，且“道”“可”等字重复，制造疑字
        'left_text': '道可道非常道名可名非常名无名天地之始有名万物之母',
        'right_text': '道可道常道名可名常名无名天地之始有名万物之母',
        'pins': [],
    },
    {
        'title': '演示卷二：短段重字对读',
        'left_text': '甲乙丙甲乙乙甲',
        'right_text': '乙甲乙丙甲乙',
        'pins': [(2, 3)],  # 丙↔丙 钉定
    },
]


def main():
    dbmod.init_db(DB_PATH)
    conn = dbmod.get_db(DB_PATH)
    try:
        existing = {r['title'] for r in conn.execute(
            'SELECT title FROM volumes').fetchall()}
        for seed in SEEDS:
            if seed['title'] in existing:
                continue
            vid = dbmod.create_volume(
                conn, seed['title'], seed['left_text'], seed['right_text'])
            if seed['pins']:
                validate_pins(seed['left_text'], seed['right_text'],
                               seed['pins'])
                for li, ri in seed['pins']:
                    ok, reason = dbmod.add_pin(conn, vid, li, ri)
                    if not ok:
                        print(f'种子钉定失败: {reason}', file=sys.stderr)
            print(f'已创建卷 {vid}: {seed["title"]}')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
