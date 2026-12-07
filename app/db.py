"""SQLite 持久化：录文（卷）与人工钉定。"""
import os
import sqlite3

from .lcs import MAX_LEN

SCHEMA = """
CREATE TABLE IF NOT EXISTS volumes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    left_text   TEXT NOT NULL,
    right_text  TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS pins (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    volume_id   INTEGER NOT NULL REFERENCES volumes(id) ON DELETE CASCADE,
    left_idx    INTEGER NOT NULL,
    right_idx   INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(volume_id, left_idx),
    UNIQUE(volume_id, right_idx)
);
"""


def get_db(path):
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def init_db(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = get_db(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def create_volume(conn, title, left_text, right_text):
    if len(left_text) > MAX_LEN or len(right_text) > MAX_LEN:
        raise ValueError(f"每份录文至多 {MAX_LEN} 字")
    cur = conn.execute(
        "INSERT INTO volumes (title, left_text, right_text) VALUES (?, ?, ?)",
        (title, left_text, right_text))
    conn.commit()
    return cur.lastrowid


def get_volume(conn, volume_id):
    row = conn.execute("SELECT * FROM volumes WHERE id = ?",
                       (volume_id,)).fetchone()
    return row


def list_volumes(conn):
    return conn.execute(
        "SELECT v.*, (SELECT COUNT(*) FROM pins p WHERE p.volume_id = v.id)"
        " AS pin_count FROM volumes v ORDER BY v.id DESC").fetchall()


def get_pins(conn, volume_id):
    rows = conn.execute(
        "SELECT left_idx, right_idx FROM pins WHERE volume_id = ?"
        " ORDER BY left_idx", (volume_id,)).fetchall()
    return [(r['left_idx'], r['right_idx']) for r in rows]


def add_pin(conn, volume_id, left_idx, right_idx):
    """入账钉定。返回 (ok, payload)。失败时 payload 为中文原因。"""
    vol = get_volume(conn, volume_id)
    if vol is None:
        return False, "卷不存在"
    a, b = vol['left_text'], vol['right_text']
    if not (0 <= left_idx < len(a) and 0 <= right_idx < len(b)):
        return False, "字位超出录文范围，钉定未入账"
    if a[left_idx] != b[right_idx]:
        return False, (f"两字不同：左「{a[left_idx]}」≠ "
                       f"右「{b[right_idx]}」，钉定未入账")
    existing = get_pins(conn, volume_id)
    for li, ri in existing:
        if li == left_idx:
            return False, (f"左侧第 {li + 1} 字「{a[li]}」已与右侧第 "
                           f"{ri + 1} 字钉定，不能一字两钉，当前结果保留不变")
        if ri == right_idx:
            return False, (f"右侧第 {ri + 1} 字「{b[ri]}」已与左侧第 "
                           f"{li + 1} 字钉定，不能一字两钉，当前结果保留不变")
    for li, ri in existing:
        if (li < left_idx and ri > right_idx) or \
           (li > left_idx and ri < right_idx):
            return False, (f"与已有钉定（左 {li + 1} ↔ 右 {ri + 1}）"
                           "顺序交叉：字对必须按两侧字序同时递增，"
                           "钉定未入账，当前结果保留不变")
    try:
        conn.execute(
            "INSERT INTO pins (volume_id, left_idx, right_idx) VALUES (?, ?, ?)",
            (volume_id, left_idx, right_idx))
        conn.commit()
    except sqlite3.IntegrityError as exc:
        return False, f"钉定未入账（数据库约束）：{exc}"
    return True, {'left_idx': left_idx, 'right_idx': right_idx}


def delete_pin(conn, volume_id, left_idx, right_idx):
    cur = conn.execute(
        "DELETE FROM pins WHERE volume_id = ? AND left_idx = ? AND right_idx = ?",
        (volume_id, left_idx, right_idx))
    conn.commit()
    return cur.rowcount > 0
