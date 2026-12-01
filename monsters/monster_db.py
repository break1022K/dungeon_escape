"""
monsters/monster_db.py - 몬스터 처치 기록 DB (② 몬스터 담당)

공용 DB(data/dungeon.db, core/db.py) 의 monster_kills 테이블에
쓰러뜨린 몬스터를 한 마리씩 기록한다. → 명예의 전당의 '몬스터 도감'(누적 처치 수)

※ 몬스터 능력치·층별 등장표는 DB가 아니라 monsters/monster.py 코드가 기준이다.
  (밸런스는 코드 숫자만 고치면 모든 팀원에게 똑같이 반영된다)

[사용법]
    from monsters import monster_db
    monster_db.save_kill("두더지", monster, floor=2)   # 처치 1마리 기록 (게임이 전투 후 호출)
    monster_db.kill_totals()                           # {"goblin": 12, "orc": 5, ...} 전체 누적
    monster_db.kill_summary("두더지")                   # 그 이름으로 플레이한 누적 처치 수
    monster_db.load_kills("두더지")                     # 처치 기록 목록 (최근 순)

    python -m monsters.monster_db            # 현황 출력
"""
from contextlib import closing
from datetime import datetime

from core import db

SCHEMA = """
CREATE TABLE IF NOT EXISTS monster_kills (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    player_name   TEXT    NOT NULL,
    monster_code  TEXT    NOT NULL,    -- goblin / orc / ogre / boss
    monster_name  TEXT    NOT NULL,    -- 화면에 보였던 이름 (예: 오크 B)
    floor         INTEGER NOT NULL,
    exp           INTEGER NOT NULL DEFAULT 0,
    gold          INTEGER NOT NULL DEFAULT 0,
    killed_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_monster_kills_player ON monster_kills(player_name);
CREATE INDEX IF NOT EXISTS idx_monster_kills_code   ON monster_kills(monster_code);
"""


def save_kill(player_name, monster, floor):
    """쓰러뜨린 몬스터 1마리를 기록한다. 저장에 실패해도 게임은 멈추지 않는다."""
    try:
        with closing(db.connect(SCHEMA)) as conn, conn:
            conn.execute(
                "INSERT INTO monster_kills "
                "(player_name, monster_code, monster_name, floor, exp, gold, killed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(player_name), getattr(monster, "code", None) or type(monster).__name__.lower(),
                 monster.name, int(floor), getattr(monster, "exp", 0), getattr(monster, "gold", 0),
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        return True
    except db.DB_ERRORS as e:
        print(f"  (몬스터 처치 기록 저장 실패: {e})")
        return False


def _counts(where="", params=()):
    try:
        with closing(db.connect(SCHEMA)) as conn:
            rows = conn.execute(
                f"SELECT monster_code, COUNT(*) AS cnt FROM monster_kills {where} "
                "GROUP BY monster_code ORDER BY cnt DESC", params).fetchall()
    except db.DB_ERRORS:
        return {}
    return {r["monster_code"]: r["cnt"] for r in rows}


def kill_totals():
    """모든 플레이의 몬스터 종류별 누적 처치 수 {"goblin": 12, ...}"""
    return _counts()


def kill_summary(player_name):
    """그 이름으로 플레이한 몬스터 종류별 누적 처치 수 {"goblin": 3, ...}"""
    return _counts("WHERE player_name = ?", (str(player_name),))


def load_kills(player_name=None):
    """처치 기록 리스트 (최근 순). player_name 이 없으면 전체."""
    sql, params = "SELECT * FROM monster_kills", ()
    if player_name is not None:
        sql += " WHERE player_name = ?"
        params = (str(player_name),)
    try:
        with closing(db.connect(SCHEMA)) as conn:
            rows = conn.execute(sql + " ORDER BY id DESC", params).fetchall()
    except db.DB_ERRORS:
        return []
    return [dict(r) for r in rows]


def print_status():
    from monsters.monster import MONSTER_NAMES      # 순환 import 방지
    print(f"DB 파일: {db.db_path()}\n")
    print("[monster_kills] 몬스터별 누적 처치 수")
    totals = kill_totals()
    if not totals:
        print("  (기록 없음)")
    for code, cnt in totals.items():
        print(f"  {MONSTER_NAMES.get(code, code)}: {cnt}마리")


if __name__ == "__main__":
    print_status()
