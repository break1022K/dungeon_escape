"""
monsters/monster.py - 몬스터 (② 몬스터 담당)

Monster(Unit) ─┬ Goblin : 약하지만 재빠름 (30% 확률 2연타)
               ├ Orc    : HP 40% 이하에서 분노 (공격력 증가)
               ├ Ogre   : 3번째 공격마다 내려찍기 (2배)
               └ Boss   : 오크 대족장, HP 50% 이하에서 2페이즈

게임은 create_monsters(floor) 만 부르면 된다.

능력치와 층별 등장표는 DB(monsters/monster_db.py)에서 읽는다.
DB를 쓸 수 없으면 monster_db 의 기본값으로 동작한다.
"""
import random
import sqlite3

from core.unit import Unit
from core.ui import say, josa
from monsters import monster_db


# =========================================================
# 게임 밸런스 설정값 (숫자만 바꿔서 난이도 조절 가능)
# =========================================================
BOSS_FLOOR = 5          # 보스가 등장하는 층 (= 마지막 층)
FLOOR_SCALE = 0.15      # 층이 1 올라갈 때마다 몬스터 능력치 15%씩 증가


# =========================================================
# DB에서 능력치 / 등장표 읽기 (실패하면 기본값 사용)
# =========================================================
_DEFAULT_TYPES = {
    code: dict(name=name, hp=hp, atk=atk, defense=d, exp=exp, gold=gold, is_boss=b)
    for code, name, hp, atk, d, exp, gold, b in monster_db.DEFAULT_MONSTER_TYPES
}
_types_cache = None


def monster_types():
    """{code: 능력치 dict}. 처음 한 번만 DB에서 읽고 캐시한다."""
    global _types_cache
    if _types_cache is None:
        try:
            _types_cache = {**_DEFAULT_TYPES, **monster_db.load_monster_types()}
        except sqlite3.Error as e:
            print(f"  (몬스터 DB를 읽지 못해 기본값을 사용합니다: {e})")
            _types_cache = dict(_DEFAULT_TYPES)
    return _types_cache


def reload_monster_types():
    """DB 값을 바꾼 뒤 다시 읽어오고 싶을 때"""
    global _types_cache
    _types_cache = None
    return monster_types()


def _base_stats(code):
    t = monster_types()[code]
    return dict(hp=t["hp"], atk=t["atk"], defense=t["defense"], exp=t["exp"], gold=t["gold"])


def _spawn_table(floor):
    try:
        rows = monster_db.load_floor_spawns(floor)
    except sqlite3.Error:
        rows = []
    if not rows:   # DB 실패 or 데이터 없음 → 기본 등장표
        top = max(f for f, *_ in monster_db.DEFAULT_FLOOR_SPAWNS if f <= floor)
        rows = [dict(monster_code=c, weight=w, min_count=lo, max_count=hi)
                for f, c, w, lo, hi in monster_db.DEFAULT_FLOOR_SPAWNS if f == top]
    return rows


# =========================================================
# Monster : 모든 몬스터의 부모 클래스 (Unit 상속)
# =========================================================
class Monster(Unit):
    code = None          # DB monster_types.code
    is_boss = False

    def __init__(self, name, hp, atk, defense, exp, gold, floor=1):
        # 층수에 따라 능력치를 강하게 만든다 (1층 = 1.0배, 2층 = 1.15배 ...)
        scale = 1 + FLOOR_SCALE * (floor - 1)
        super().__init__(name, int(hp * scale), int(atk * scale), defense)

        self.exp = int(exp * scale)    # 처치 시 주는 경험치
        self.gold = int(gold * scale)  # 처치 시 주는 골드

    @staticmethod
    def roll(power):
        """공격력에 랜덤 ±2 흔들기 (최소 1)"""
        return max(1, power + random.randint(-2, 2))

    def attack(self, target):
        """기본 공격 (자식 클래스에서 오버라이딩해서 특수 공격을 만든다)
        반환값: 실제로 준 데미지(int). 방어력은 target.take_damage 가 계산."""
        say(f"👊 {self.name}의 공격!")
        return self.strike(target, self.roll(self.atk))

    def drop_reward(self):
        """처치 보상을 딕셔너리로 반환"""
        return {"exp": self.exp, "gold": self.gold}

    # ───────── 저장 / 불러오기 (이어하기용) ─────────
    def to_dict(self):
        """현재 상태를 dict 로 (JSON/DB 저장용)"""
        data = {"code": self.code, "name": self.name, "hp": self.hp, "max_hp": self.max_hp,
                "atk": self.atk, "defense": self.defense, "exp": self.exp, "gold": self.gold}
        for key in ("enraged", "turn_count", "phase"):   # 자식 클래스 전용 상태
            if hasattr(self, key):
                data[key] = getattr(self, key)
        return data

    @staticmethod
    def from_dict(data):
        """to_dict 로 만든 dict 에서 몬스터를 다시 만든다."""
        cls = MONSTER_CLASSES[data["code"]]
        m = cls(name=data["name"])
        m.max_hp = data["max_hp"]
        m.hp = data["hp"]
        for key in ("atk", "defense", "exp", "gold", "enraged", "turn_count", "phase"):
            if key in data:
                setattr(m, key, data[key])
        return m

    def __str__(self):
        return f"{self.name} (HP {self.hp}/{self.max_hp}, 공격력 {self.atk})"


# =========================================================
# Goblin : 약하지만 재빠름 → 30% 확률로 2연속 공격
# =========================================================
class Goblin(Monster):
    code = "goblin"

    def __init__(self, name=None, floor=1):
        super().__init__(name or monster_types()[self.code]["name"], floor=floor,
                         **_base_stats(self.code))

    def attack(self, target):
        damage = super().attack(target)          # 1타 (부모의 기본 공격 재사용)
        if random.random() < 0.3 and target.is_alive():
            say(f"🗡️  {josa(self.name, '이/가')} 재빠르게 한 번 더 찌른다!")
            damage += self.strike(target, self.roll(self.atk))
        return damage


# =========================================================
# Orc : 균형형 → HP가 40% 이하가 되면 분노해서 공격력 증가 (1번만)
# =========================================================
class Orc(Monster):
    code = "orc"

    def __init__(self, name=None, floor=1):
        super().__init__(name or monster_types()[self.code]["name"], floor=floor,
                         **_base_stats(self.code))
        self.enraged = False

    def attack(self, target):
        if not self.enraged and self.hp <= self.max_hp * 0.4:
            self.enraged = True
            self.atk += 4
            say(f"💢 {josa(self.name, '이/가')} 분노했다! 공격력이 {self.atk}(으)로 올랐다!")
        return super().attack(target)


# =========================================================
# Ogre : 느리지만 강력 → 3번째 공격마다 '내려찍기'(데미지 2배)
# =========================================================
class Ogre(Monster):
    code = "ogre"

    def __init__(self, name=None, floor=1):
        super().__init__(name or monster_types()[self.code]["name"], floor=floor,
                         **_base_stats(self.code))
        self.turn_count = 0

    def attack(self, target):
        self.turn_count += 1
        if self.turn_count % 3 == 0:            # 3, 6, 9번째 공격
            say(f"💥 {self.name}의 내려찍기!!")
            return self.strike(target, self.roll(self.atk * 2))
        damage = super().attack(target)
        if self.turn_count % 3 == 2:            # 내려찍기 예고 (플레이어가 숨기로 대비)
            say(f"⚠️  {josa(self.name, '이/가')} 몽둥이를 높이 치켜든다... (땅속에 숨을 때다!)")
        return damage


# =========================================================
# Boss : 오크 대족장 → HP 50% 이하에서 2페이즈 돌입
#   - 1페이즈: 기본 공격
#   - 2페이즈: 공격력 증가 + 40% 확률로 '전쟁 도끼 휘두르기'(1.5배)
# =========================================================
class Boss(Monster):
    code = "boss"
    is_boss = True

    def __init__(self, name=None, floor=BOSS_FLOOR):
        super().__init__(name or monster_types()[self.code]["name"], floor=floor,
                         **_base_stats(self.code))
        self.phase = 1

    def attack(self, target):
        if self.phase == 1 and self.hp <= self.max_hp * 0.5:
            self.phase = 2
            self.atk += 5
            say(f"🔥 {self.name}: \"하찮은 두더지 놈들이...! 진짜 힘을 보여주마!\"")
            say(f"🔥 {josa(self.name, '이/가')} 2페이즈에 돌입했다! (공격력 {self.atk})")

        if self.phase == 2 and random.random() < 0.4:
            say(f"🪓 {self.name}의 전쟁 도끼 휘두르기!")
            return self.strike(target, self.roll(int(self.atk * 1.5)))

        return super().attack(target)


# =========================================================
# create_monsters(floor) : 층수에 맞는 몬스터 리스트를 만들어 반환
# =========================================================
MONSTER_CLASSES = {cls.code: cls for cls in (Goblin, Orc, Ogre, Boss)}


def create_monsters(floor):
    if not isinstance(floor, int) or floor < 1:
        raise ValueError(f"층수는 1 이상의 정수여야 합니다: {floor}")

    if floor >= BOSS_FLOOR:
        return [Boss(floor=floor)]

    spawns = [s for s in _spawn_table(floor) if s["monster_code"] in MONSTER_CLASSES]
    if not spawns:
        raise ValueError(f"{floor}층에 등장할 몬스터 정보가 없습니다.")
    pool = [MONSTER_CLASSES[s["monster_code"]] for s in spawns]
    weights = [s["weight"] for s in spawns]
    count = random.randint(min(s["min_count"] for s in spawns),
                           max(s["max_count"] for s in spawns))

    monsters = []
    for i in range(count):
        monster = random.choices(pool, weights)[0](floor=floor)
        if count > 1:   # 여러 마리면 이름 뒤에 A, B, C
            monster.name = f"{monster.name} {chr(65 + i)}"
        monsters.append(monster)
    return monsters


# 단독 테스트용 (python -m monsters.monster)
if __name__ == "__main__":
    class Dummy(Unit):
        def attack(self, target):
            return 0

    dummy = Dummy("허수아비 두더지", 2000, 0)
    for f in range(1, BOSS_FLOOR + 1):
        print(f"\n===== {f}층 =====")
        for m in create_monsters(f):
            print(m)
            for _ in range(3):
                m.attack(dummy)
    print(f"\n남은 HP: {dummy.hp}")
