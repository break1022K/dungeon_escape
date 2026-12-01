# 🐾 Dungeon Escape - 두더지 원정대

오크 대족장에게 붙잡힌 두더지가 5층 던전을 파고 내려가 탈출하는 턴제 RPG입니다.

## 실행 방법

```bash
cd dungeon_escape
python main.py
```

Python 3.8 이상, 외부 라이브러리 필요 없음.

| 환경 변수 | 설명 |
|---|---|
| `DUNGEON_TEXT_DELAY` | 메시지 사이 대기 시간(초). 기본 0.35, `0` 이면 즉시 출력 |
| `DUNGEON_NO_CLEAR` | 값이 있으면 화면을 지우지 않음 (디버깅용) |
| `DUNGEON_DB` | DB 파일 경로. 기본 `data/dungeon.db` (테스트용 DB를 따로 쓰고 싶을 때) |

## 게임 방법

- **직업**: 발톱 전사(튼튼함) / 흙마법사(MP·지진) / 앞니 투척수(앞니 4개)
- **전투 행동**: 발톱 할퀴기 · 앞니 던지기(1.5배) · 땅속 숨기(다음 공격 회피) · 특수 기술 · 가방 · 도망
- 층의 몬스터를 모두 쓰러뜨리면 다음 층으로. 내려갈 때 앞니 재생, HP 30%·MP 50% 회복
- 5층 보스 **오크 대족장**을 쓰러뜨리면 탈출 성공. 결과(처치 수 포함)는 명예의 전당 랭킹에 저장
- 캠프의 상점에서 물약·직업 전용 무기 구매. **불사조 깃털**은 쓰러질 때 자동 부활
- 캠프에서 **💾 저장하기**(슬롯 3개), 메인 메뉴에서 **💾 불러오기**(세이브 삭제도 여기서)
- 쓰러뜨린 몬스터는 상태 보기·엔딩에 표시되고, 명예의 전당 아래 **📖 몬스터 도감**에 누적된다

## 데이터 저장 (SQLite)

세이브·랭킹·처치 기록은 모두 `data/dungeon.db` 하나에 저장된다. 파이썬 내장 `sqlite3`를 쓰므로 설치할 것이 없고,
DB 파일은 처음 실행할 때 자동으로 만들어진다. (각자 PC의 플레이 데이터라 git에는 올리지 않음)

| 테이블 | 모듈 | 내용 |
|---|---|---|
| `saves`, `save_items`, `save_kills` | `savegame/save_db.py` | 세이브 슬롯 3개 (능력치·층·가방·이번 모험 처치 수) |
| `records` | `shop/record.py` | 명예의 전당 랭킹. 예전 `data/records.txt` 기록은 처음 한 번 자동으로 옮겨 온다 |
| `monster_kills` | `monsters/monster_db.py` | 몬스터 처치 기록 (몬스터 도감) |

DB 연결은 `core/db.py`의 `connect()` 하나로 통일한다. 몬스터 능력치·층별 등장표는 DB가 아니라 `monsters/monster.py` 코드가 기준이다.
랭킹 테스트용 더미 데이터는 `python seed_dummy.py`로 넣을 수 있다.

## 폴더 구조

```
dungeon_escape/
├── main.py                  # ④ 실행 시작점 (python main.py)
├── README.md                # 팀 전체: 팀원/역할, 실행 방법
│
├── core/                    # 공통 (강사 제공, 수정 시 팀 합의)
│   ├── __init__.py
│   ├── unit.py              # Unit 부모 클래스
│   ├── exceptions.py        # 사용자 정의 예외 모음 (GameError 상속)
│   ├── ui.py                # 화면/입력 도우미 (say, ask_number, josa ...)
│   └── db.py                # 공용 SQLite 연결 (data/dungeon.db)
│
├── characters/              # ① 캐릭터 담당
│   ├── __init__.py
│   └── player.py            # 발톱 전사, 흙마법사, 앞니 투척수
│
├── monsters/                # ② 몬스터 담당
│   ├── __init__.py
│   ├── monster.py           # Goblin, Orc, Ogre, Boss, create_monsters(floor)
│   └── monster_db.py        # 몬스터 처치 기록 DB (도감)
│
├── items/                   # ③ 아이템·인벤토리 담당
│   ├── __init__.py
│   ├── item.py              # Item, Potion, ManaPotion, Revive, Weapon
│   └── inventory.py         # Inventory
│
├── game/                    # ④ 게임 진행·전투 담당
│   ├── __init__.py
│   ├── game.py              # Game (메뉴, 층 이동, 통합)
│   └── battle.py            # Battle (턴제 전투 루프)
│
├── shop/                    # ⑤ 상점·기록 담당 (5인 팀만)
│   ├── __init__.py
│   ├── shop.py              # Shop
│   └── record.py            # 플레이 기록, 랭킹 (DB)
│
├── savegame/                # 세이브 파일
│   ├── __init__.py
│   └── save_db.py           # save_game, load_game, list_saves, delete_save
│
├── seed_dummy.py            # 랭킹 더미 데이터 넣기 (테스트용)
│
└── data/                    # ⑤ (5인 팀만)
    ├── records.txt          # 예전 랭킹 파일 (DB로 자동 이전, 더 이상 쓰지 않음)
    └── dungeon.db           # 게임 DB (실행 시 자동 생성, git 제외)
```