"""
monsters/monster_db.py - 몬스터 DB 저장/불러오기 (② 몬스터 담당)

SQLite(파이썬 기본 내장, 설치 필요 없음)를 사용한다.
DB 파일: data/dungeon.db  (환경 변수 DUNGEON_DB 로 경로 변경 가능)

[테이블]
    monster_types  : 몬스터 종류별 기본 능력치 (도감/밸런스 데이터)
    floor_spawns   : 층마다 등장하는 몬스터와 등장 가중치, 마릿수
    monster_kills  : 플레이어가 쓰러뜨린 몬스터 기록 (이어하기/도감용)

[사용법]
    from monsters import monster_db
    monster_db.init_db()                                  # 테이블 없으면 생성 + 기본 데이터 입력
    monster_db.save_kill("두더지", monster, floor=2)       # 처치 기록 저장
    monster_db.load_kills("두더지")                         # 처치 기록 불러오기
    monster_db.kill_summary("두더지")                       # {"고블린": 3, ...}

    python -m monsters.monster_db            # 테이블 생성 + 현황 출력
    python -m monsters.monster_db --dummy    # 더미 처치 기록 넣고 확인 (로컬 테스트용)
"""
import os
import random
import sqlite3
from contextlib import closing
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "dungeon.db")


def db_path():
    return os.environ.get("DUNGEON_DB") or DEFAULT_DB_PATH


# =========================================================
# 기본 데이터 (DB가 처음 만들어질 때 입력됨)
# =========================================================
DEFAULT_MONSTER_TYPES = [
    # code,    name,          hp,  atk, defense, exp, gold, is_boss
    ("goblin", "고블린",       30,  12, 1,  25,  12, 0),
    ("orc",    "오크",         50,  15, 3,  40,  22, 0),
    ("ogre",   "오우거",       80,  18, 4,  60,  35, 0),
    ("boss",   "오크 대족장", 160,  16, 4, 150, 100, 1),
]

DEFAULT_FLOOR_SPAWNS = [
    # floor, monster_code, weight, min_count, max_count
    (1, "goblin", 1, 1, 2),
    (2, "goblin", 2, 2, 3),
    (2, "orc",    1, 2, 3),
    (3, "goblin", 1, 2, 3),
    (3, "orc",    2, 2, 3),
    (4, "orc",    1, 2, 3),
    (4, "ogre",   1, 2, 3),
    (5, "boss",   1, 1, 1),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS monster_types (
    code      TEXT PRIMARY KEY,
    name      TEXT    NOT NULL,
    hp        INTEGER NOT NULL CHECK (hp > 0),
    atk       INTEGER NOT NULL,
    defense   INTEGER NOT NULL DEFAULT 0,
    exp       INTEGER NOT NULL DEFAULT 0,
    gold      INTEGER NOT NULL DEFAULT 0,
    is_boss   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS floor_spawns (
    floor         INTEGER NOT NULL,
    monster_code  TEXT    NOT NULL REFERENCES monster_types(code),
    weight        INTEGER NOT NULL DEFAULT 1 CHECK (weight > 0),
    min_count     INTEGER NOT NULL DEFAULT 1,
    max_count     INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (floor, monster_code)
);

CREATE TABLE IF NOT EXISTS monster_kills (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    player_name   TEXT    NOT NULL,
    monster_code  TEXT    NOT NULL,
    monster_name  TEXT    NOT NULL,
    floor         INTEGER NOT NULL,
    exp           INTEGER NOT NULL DEFAULT 0,
    gold          INTEGER NOT NULL DEFAULT 0,
    killed_at     TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_monster_kills_player ON monster_kills(player_name);
"""


# =========================================================
# 연결 / 초기화
# =========================================================
def connect():
    """DB 연결. data 폴더가 없으면 만든다."""
    path = db_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """테이블이 없으면 만들고, 기본 몬스터/층 데이터가 없으면 넣는다.
    여러 번 불러도 안전하다 (이미 있는 데이터는 건드리지 않음)."""
    with closing(connect()) as conn, conn:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT OR IGNORE INTO monster_types "
            "(code, name, hp, atk, defense, exp, gold, is_boss) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            DEFAULT_MONSTER_TYPES)
        conn.executemany(
            "INSERT OR IGNORE INTO floor_spawns "
            "(floor, monster_code, weight, min_count, max_count) VALUES (?, ?, ?, ?, ?)",
            DEFAULT_FLOOR_SPAWNS)


# =========================================================
# 몬스터 종류 / 층 등장표 불러오기
# =========================================================
def load_monster_types():
    """{code: {name, hp, atk, defense, exp, gold, is_boss}}"""
    init_db()
    with closing(connect()) as conn:
        rows = conn.execute("SELECT * FROM monster_types").fetchall()
    return {r["code"]: {k: r[k] for k in r.keys() if k != "code"} for r in rows}


def load_floor_spawns(floor):
    """해당 층의 등장표 [{monster_code, weight, min_count, max_count}, ...]
    정확한 층이 없으면 그보다 낮은 층 중 가장 높은 층의 등장표를 쓴다."""
    init_db()
    with closing(connect()) as conn:
        row = conn.execute("SELECT MAX(floor) FROM floor_spawns WHERE floor <= ?",
                           (floor,)).fetchone()
        if row[0] is None:
            return []
        rows = conn.execute(
            "SELECT monster_code, weight, min_count, max_count FROM floor_spawns "
            "WHERE floor = ? ORDER BY monster_code", (row[0],)).fetchall()
    return [dict(r) for r in rows]


# =========================================================
# 처치 기록 저장 / 불러오기
# =========================================================
def save_kill(player_name, monster, floor):
    """쓰러뜨린 몬스터 1마리를 기록한다. 저장에 실패해도 게임은 멈추지 않는다."""
    try:
        init_db()
        with closing(connect()) as conn, conn:
            conn.execute(
                "INSERT INTO monster_kills "
                "(player_name, monster_code, monster_name, floor, exp, gold, killed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(player_name), getattr(monster, "code", type(monster).__name__.lower()),
                 monster.name, int(floor), getattr(monster, "exp", 0), getattr(monster, "gold", 0),
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        return True
    except sqlite3.Error as e:
        print(f"  (몬스터 처치 기록 저장 실패: {e})")
        return False


def load_kills(player_name=None):
    """처치 기록 리스트 (최근 순). player_name 이 없으면 전체."""
    init_db()
    sql = "SELECT * FROM monster_kills"
    params = ()
    if player_name is not None:
        sql += " WHERE player_name = ?"
        params = (str(player_name),)
    with closing(connect()) as conn:
        rows = conn.execute(sql + " ORDER BY id DESC", params).fetchall()
    return [dict(r) for r in rows]


def kill_summary(player_name):
    """플레이어의 몬스터 종류별 처치 수 {"고블린": 3, "오크": 1, ...}"""
    init_db()
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT t.name, COUNT(*) AS cnt FROM monster_kills k "
            "JOIN monster_types t ON t.code = k.monster_code "
            "WHERE k.player_name = ? GROUP BY t.code ORDER BY cnt DESC, t.name",
            (str(player_name),)).fetchall()
    return {r["name"]: r["cnt"] for r in rows}


def delete_kills(player_name):
    """플레이어의 처치 기록 삭제 (새로 시작할 때 등). 지운 개수 반환."""
    init_db()
    with closing(connect()) as conn, conn:
        cur = conn.execute("DELETE FROM monster_kills WHERE player_name = ?", (str(player_name),))
    return cur.rowcount


# =========================================================
# 로컬 테스트용 더미 데이터
# =========================================================
DUMMY_PLAYERS = ["테스트두더지", "삽질왕", "앞니요정"]


def insert_dummy_data(n=20, seed=None):
    """더미 처치 기록 n개를 넣는다. 넣은 개수 반환."""
    from monsters.monster import create_monsters, BOSS_FLOOR   # 순환 import 방지
    rng = random.Random(seed)
    count = 0
    for _ in range(n):
        player = rng.choice(DUMMY_PLAYERS)
        floor = rng.randint(1, BOSS_FLOOR)
        monster = rng.choice(create_monsters(floor))
        if save_kill(player, monster, floor):
            count += 1
    return count


def print_status():
    print(f"DB 파일: {db_path()}\n")
    print("[monster_types]")
    for code, t in load_monster_types().items():
        print(f"  {code:<7} {t['name']:<8} HP {t['hp']:>3}  공격 {t['atk']:>2}  "
              f"방어 {t['defense']}  EXP {t['exp']:>3}  {t['gold']:>3}G"
              f"{'  👑' if t['is_boss'] else ''}")
    print("\n[floor_spawns]")
    for f in range(1, 6):
        spawns = load_floor_spawns(f)
        text = ", ".join(f"{s['monster_code']}x{s['weight']}" for s in spawns)
        if spawns:
            print(f"  {f}층: {text}  ({spawns[0]['min_count']}~{spawns[0]['max_count']}마리)")
    print("\n[monster_kills] 플레이어별 처치 수")
    players = sorted({k["player_name"] for k in load_kills()})
    if not players:
        print("  (기록 없음)")
    for p in players:
        print(f"  {p}: {kill_summary(p)}")


if __name__ == "__main__":
    import sys
    init_db()
    if "--dummy" in sys.argv:
        print(f"더미 처치 기록 {insert_dummy_data(20)}개 입력\n")
    print_status()
