"""
shop/record.py - 플레이 기록 / 랭킹 (⑤ 상점·기록 담당)

data/records.db (SQLite) 의 records 테이블에 저장한다.
"""
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.path.join(BASE_DIR, "data", "records.db")


def _connect():
    """DB에 연결하고, 테이블이 없으면 만든다."""
    os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            date    TEXT,
            name    TEXT,
            job     TEXT,
            level   INTEGER,
            floor   INTEGER,
            cleared INTEGER
        )
    """)
    return conn


def save_record(name, job, floor, cleared, level=1):
    """플레이 결과 한 줄 저장. DB 오류가 나도 게임은 멈추지 않는다."""
    try:
        conn = _connect()
        conn.execute(
            "INSERT INTO records (date, name, job, level, floor, cleared) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M"),
             str(name), str(job), level, floor, 1 if cleared else 0),
        )
        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        print(f"  (기록 저장 실패: {e})")


def get_ranking(limit=10):
    """클리어 > 도달층 > 레벨 순으로 정렬 (정렬을 SQL이 해 준다)"""
    try:
        conn = _connect()
        rows = conn.execute(
            "SELECT date, name, job, level, floor, cleared FROM records "
            "ORDER BY cleared DESC, floor DESC, level DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
    except sqlite3.Error:
        return []
    return [
        {"date": r[0], "name": r[1], "job": r[2],
         "level": r[3], "floor": r[4], "cleared": r[5] == 1}
        for r in rows
    ]


def show_ranking(limit=10):
    print("\n  🏆 명예의 전당 (TOP {})\n".format(limit))
    ranking = get_ranking(limit)
    if not ranking:
        print("  아직 기록이 없어요. 첫 번째 탈출자가 되어 보세요!")
        return
    print(f"  {'순위':<4}{'이름':<10}{'직업':<10}{'Lv':>4}{'층':>5}   결과     날짜")
    print("  " + "-" * 60)
    for i, r in enumerate(ranking, 1):
        result = "탈출 성공" if r["cleared"] else "실패"
        print(f"  {i:<5}{r['name']:<10}{r['job']:<10}{r['level']:>4}{r['floor']:>5}   "
              f"{result:<7}  {r['date']}")