"""
savegame/save_db.py - 세이브 파일 저장 / 불러오기 (SQLite)

공용 DB(data/dungeon.db, core/db.py) 에 저장한다.

[테이블]
    saves       : 슬롯 하나당 한 줄. 캐릭터 능력치·층·골드·장착 무기
    save_items  : 슬롯별 가방 내용 (칸 순서, 아이템 ID, 개수)
    save_kills  : 슬롯별 이번 모험의 몬스터 처치 수 (몬스터 코드, 마릿수)

[게임이 쓰는 함수]
    save_game(slot, player, floor, kills)  : 저장 (같은 슬롯이면 덮어쓰기)
    load_game(slot)                        : (player, floor, kills) 반환. 없으면 SaveNotFoundError
    list_saves()                           : 슬롯 요약 목록 (메뉴 표시용)
    delete_save(slot)                      : 슬롯 삭제
"""
from collections import Counter
from contextlib import closing
from datetime import datetime

from characters import JOBS
from core import db
from core.exceptions import GameError
from items import Inventory, create_item, find_item_id

MAX_SLOTS = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS saves (
    slot        INTEGER PRIMARY KEY CHECK (slot BETWEEN 1 AND 3),
    name        TEXT    NOT NULL,
    job_class   TEXT    NOT NULL,      -- Warrior / Mage / Archer
    floor       INTEGER NOT NULL,
    level       INTEGER NOT NULL,
    exp         INTEGER NOT NULL,
    hp          INTEGER NOT NULL,
    max_hp      INTEGER NOT NULL,
    mp          INTEGER NOT NULL,
    max_mp      INTEGER NOT NULL,
    base_atk    INTEGER NOT NULL,      -- 무기 보너스를 뺀 공격력
    defense     INTEGER NOT NULL,
    teeth       INTEGER NOT NULL,
    max_teeth   INTEGER NOT NULL,
    gold        INTEGER NOT NULL,
    weapon_id   TEXT,                  -- 장착 무기 (없으면 NULL)
    saved_at    TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS save_items (
    slot        INTEGER NOT NULL REFERENCES saves(slot) ON DELETE CASCADE,
    position    INTEGER NOT NULL,      -- 가방 칸 순서 (0부터)
    item_id     TEXT    NOT NULL,
    count       INTEGER NOT NULL CHECK (count > 0),
    PRIMARY KEY (slot, position)
);
CREATE TABLE IF NOT EXISTS save_kills (
    slot          INTEGER NOT NULL REFERENCES saves(slot) ON DELETE CASCADE,
    monster_code  TEXT    NOT NULL,    -- goblin / orc / ogre / boss
    count         INTEGER NOT NULL CHECK (count > 0),
    PRIMARY KEY (slot, monster_code)
);
"""


class SaveError(GameError):
    """저장 / 불러오기에 실패했을 때"""


class SaveNotFoundError(SaveError):
    """빈 슬롯을 불러오려 할 때"""


# ───────────────────────── 내부 도우미 ─────────────────────────
def _connect():
    try:
        return db.connect(SCHEMA)
    except db.DB_ERRORS as e:
        raise SaveError(f"세이브 DB를 열 수 없어요: {e}") from e


def _check_slot(slot):
    if not isinstance(slot, int) or not 1 <= slot <= MAX_SLOTS:
        raise SaveError(f"슬롯은 1~{MAX_SLOTS}번만 있어요.")


def _job_class_by_name(class_name):
    for cls in JOBS.values():
        if cls.__name__ == class_name:
            return cls
    raise SaveError(f"알 수 없는 직업 '{class_name}' 이에요. 세이브 파일이 손상되었어요.")


# ───────────────────────── 저장 ─────────────────────────
def save_game(slot, player, floor, kills=None):
    """player, 현재 층, 처치 수({몬스터코드: 마릿수})를 slot 번에 저장한다.
    같은 슬롯이면 덮어쓴다."""
    _check_slot(slot)
    weapon = player.weapon
    weapon_id = find_item_id(weapon) if weapon else None
    base_atk = player.atk - (weapon.atk_bonus if weapon else 0)

    items = []
    for position, (item, count) in enumerate(player.inventory):
        item_id = find_item_id(item)
        if item_id is None:
            raise SaveError(f"{item.name}은(는) 저장할 수 없는 아이템이에요.")
        items.append((slot, position, item_id, count))
    kill_rows = [(slot, code, n) for code, n in (kills or {}).items() if n > 0]

    row = (slot, player.name, type(player).__name__, floor, player.level, player.exp,
           player.hp, player.max_hp, player.mp, player.max_mp, base_atk, player.defense,
           player.teeth, player.max_teeth, player.gold, weapon_id,
           datetime.now().strftime("%Y-%m-%d %H:%M"))

    try:
        with closing(_connect()) as conn, conn:      # with conn: 성공 시 commit, 실패 시 rollback
            conn.execute("DELETE FROM saves WHERE slot = ?", (slot,))   # 아이템·처치 수도 CASCADE 삭제
            conn.execute(f"INSERT INTO saves VALUES ({','.join('?' * len(row))})", row)
            conn.executemany("INSERT INTO save_items VALUES (?, ?, ?, ?)", items)
            conn.executemany("INSERT INTO save_kills VALUES (?, ?, ?)", kill_rows)
    except db.DB_ERRORS as e:
        raise SaveError(f"저장에 실패했어요: {e}") from e


# ───────────────────────── 불러오기 ─────────────────────────
def load_game(slot):
    """slot 번 세이브를 읽어 (player, floor, kills) 를 돌려준다.
    kills 는 Counter({몬스터코드: 마릿수})"""
    _check_slot(slot)
    try:
        with closing(_connect()) as conn:
            s = conn.execute("SELECT * FROM saves WHERE slot = ?", (slot,)).fetchone()
            item_rows = conn.execute(
                "SELECT item_id, count FROM save_items WHERE slot = ? ORDER BY position",
                (slot,)).fetchall()
            kill_rows = conn.execute(
                "SELECT monster_code, count FROM save_kills WHERE slot = ?", (slot,)).fetchall()
    except db.DB_ERRORS as e:
        raise SaveError(f"불러오기에 실패했어요: {e}") from e
    if s is None:
        raise SaveNotFoundError(f"{slot}번 슬롯은 비어 있어요.")

    try:
        player = _job_class_by_name(s["job_class"])(s["name"])
        player.restore_progress(s["level"], s["exp"])
        # 최대치를 먼저 넣어야 현재치가 잘리지 않는다 (setter 가 최대치로 제한)
        player.max_hp, player.max_mp, player.max_teeth = s["max_hp"], s["max_mp"], s["max_teeth"]
        player.hp, player.mp, player.teeth = s["hp"], s["mp"], s["teeth"]
        player.atk, player.defense = s["base_atk"], s["defense"]
        player.gold = s["gold"]

        player.inventory = Inventory()          # 시작 아이템 대신 저장된 가방으로
        for row in item_rows:
            item = create_item(row["item_id"])
            if item.stackable:
                player.inventory.add(item, row["count"])
            else:
                for _ in range(row["count"]):
                    player.inventory.add(create_item(row["item_id"]))

        if s["weapon_id"]:
            weapon = create_item(s["weapon_id"])
            player.atk += weapon.atk_bonus      # equip() 은 생존 검사를 하므로 직접 장착
            player.weapon = weapon
    except (GameError, ValueError, TypeError) as e:
        raise SaveError(f"세이브 파일이 손상되었어요: {e}") from e

    kills = Counter({r["monster_code"]: r["count"] for r in kill_rows})
    return player, s["floor"], kills


# ───────────────────────── 목록 / 삭제 ─────────────────────────
def list_saves():
    """{슬롯번호: 요약 dict} 반환. 빈 슬롯은 들어 있지 않다."""
    try:
        with closing(_connect()) as conn:
            rows = conn.execute(
                "SELECT slot, name, job_class, floor, level, gold, saved_at FROM saves"
            ).fetchall()
    except (SaveError, *db.DB_ERRORS):
        return {}
    result = {}
    for r in rows:
        cls = next((c for c in JOBS.values() if c.__name__ == r["job_class"]), None)
        info = dict(r)
        info["job"] = cls.job if cls else r["job_class"]
        result[r["slot"]] = info
    return result


def delete_save(slot):
    _check_slot(slot)
    try:
        with closing(_connect()) as conn, conn:
            conn.execute("DELETE FROM saves WHERE slot = ?", (slot,))
    except db.DB_ERRORS as e:
        raise SaveError(f"삭제에 실패했어요: {e}") from e
