"""
shop/record.py - 플레이 기록 / 랭킹 (⑤ 상점·기록 담당)

공용 DB(data/dungeon.db, core/db.py) 의 records 테이블에 저장한다.

예전에 쓰던 data/records.txt (날짜|이름|직업|레벨|도달층|클리어) 기록은
records 테이블이 비어 있을 때 한 번 자동으로 옮겨 온다.
"""
import os
from contextlib import closing
from datetime import datetime

from core import db

LEGACY_TXT = os.path.join(db.BASE_DIR, "data", "records.txt")

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    date    TEXT    NOT NULL,
    name    TEXT    NOT NULL,
    job     TEXT    NOT NULL,
    level   INTEGER NOT NULL,
    floor   INTEGER NOT NULL,
    cleared INTEGER NOT NULL,          -- 1 = 탈출 성공, 0 = 실패
    kills   INTEGER NOT NULL DEFAULT 0 -- 쓰러뜨린 몬스터 수
);
"""


def _read_legacy_txt():
    """records.txt 의 기록을 (date, name, job, level, floor, cleared) 튜플로. 깨진 줄은 건너뛴다."""
    rows = []
    try:
        with open(LEGACY_TXT, encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split("|")
                if len(parts) != 6:
                    continue
                try:
                    rows.append((parts[0], parts[1], parts[2],
                                 int(parts[3]), int(parts[4]), 1 if parts[5] == "1" else 0))
                except ValueError:
                    continue
    except OSError:
        pass
    return rows


def _connect():
    """DB에 연결하고, 테이블이 비어 있으면 records.txt 기록을 옮겨 온다."""
    conn = db.connect(SCHEMA)
    try:
        if conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0:
            legacy = _read_legacy_txt()
            if legacy:
                with conn:
                    conn.executemany(
                        "INSERT INTO records (date, name, job, level, floor, cleared) "
                        "VALUES (?, ?, ?, ?, ?, ?)", legacy)
    except db.DB_ERRORS:
        conn.close()
        raise
    return conn


def save_record(name, job, floor, cleared, level=1, kills=0):
    """플레이 결과 한 줄 저장. DB 오류가 나도 게임은 멈추지 않는다."""
    try:
        with closing(_connect()) as conn, conn:
            conn.execute(
                "INSERT INTO records (date, name, job, level, floor, cleared, kills) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (datetime.now().strftime("%Y-%m-%d %H:%M"),
                 str(name), str(job), int(level), int(floor), 1 if cleared else 0, int(kills)),
            )
    except db.DB_ERRORS as e:
        print(f"  (기록 저장 실패: {e})")


def get_ranking(limit=10):
    """클리어 > 도달층 > 레벨 > 처치 수 순으로 정렬 (정렬을 SQL이 해 준다)"""
    try:
        with closing(_connect()) as conn:
            rows = conn.execute(
                "SELECT date, name, job, level, floor, cleared, kills FROM records "
                "ORDER BY cleared DESC, floor DESC, level DESC, kills DESC, id ASC LIMIT ?",
                (limit,),
            ).fetchall()
    except db.DB_ERRORS:
        return []
    return [
        {"date": r["date"], "name": r["name"], "job": r["job"], "level": r["level"],
         "floor": r["floor"], "cleared": r["cleared"] == 1, "kills": r["kills"]}
        for r in rows
    ]


def show_ranking(limit=10):
    print("\n  🏆 명예의 전당 (TOP {})\n".format(limit))
    ranking = get_ranking(limit)
    if not ranking:
        print("  아직 기록이 없어요. 첫 번째 탈출자가 되어 보세요!")
        return
    print(f"  {'순위':<4}{'이름':<10}{'직업':<10}{'Lv':>4}{'층':>5}{'처치':>5}   결과     날짜")
    print("  " + "-" * 66)
    for i, r in enumerate(ranking, 1):
        result = "탈출 성공" if r["cleared"] else "실패"
        print(f"  {i:<5}{r['name']:<10}{r['job']:<10}{r['level']:>4}{r['floor']:>5}{r['kills']:>6}   "
              f"{result:<7}  {r['date']}")
