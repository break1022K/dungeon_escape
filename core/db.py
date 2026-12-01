"""
core/db.py - 게임 공용 SQLite 연결 (공통)

세이브(savegame), 랭킹(shop/record), 몬스터 처치 기록(monsters/monster_db)이
모두 같은 DB 파일 하나를 쓴다.  (파이썬 기본 내장 sqlite3 → 설치 필요 없음)

    기본 경로: data/dungeon.db
    환경 변수 DUNGEON_DB 로 경로 변경 가능 (테스트할 때 임시 파일로 바꾸기 등)

[사용법]
    from contextlib import closing
    from core import db

    with closing(db.connect(SCHEMA)) as conn, conn:   # 성공하면 commit, 실패하면 rollback
        conn.execute("INSERT ...")

    DB 오류는 except db.DB_ERRORS 로 한 번에 잡는다.
"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "dungeon.db")

# 파일/폴더 문제(OSError)와 SQL 문제(sqlite3.Error)
DB_ERRORS = (sqlite3.Error, OSError)


def db_path():
    """지금 사용할 DB 파일 경로 (호출할 때마다 환경 변수를 다시 읽는다)"""
    return os.environ.get("DUNGEON_DB") or DEFAULT_DB_PATH


def connect(schema=None):
    """DB 에 연결한다. schema(CREATE TABLE IF NOT EXISTS ...) 를 주면 먼저 실행한다.
    사용이 끝나면 꼭 닫을 것 → with closing(connect()) as conn: 권장"""
    path = db_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.row_factory = sqlite3.Row          # row["name"] 처럼 이름으로 꺼내기
        conn.execute("PRAGMA foreign_keys = ON")
        if schema:
            conn.executescript(schema)
    except sqlite3.Error:
        conn.close()
        raise
    return conn
