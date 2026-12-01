"""
seed_dummy.py - 랭킹 테스트용 더미데이터 넣기

    python seed_dummy.py
"""
from shop import record

DUMMY = [
    # (이름, 직업, 도달층, 클리어 여부, 레벨)
    ("두더지킹",   "발톱 전사",   5, True,  7),
    ("흙장인",     "흙마법사",    5, True,  6),
    ("앞니요정",   "앞니 투척수", 4, False, 5),
    ("굴파기달인", "발톱 전사",   3, False, 4),
    ("초보두더지", "흙마법사",    1, False, 1),
    ("이빨빠짐",   "앞니 투척수", 2, False, 2),
]

for name, job, floor, cleared, level in DUMMY:
    record.save_record(name, job, floor, cleared, level)
    print(f"저장: {name}")

print(f"\n더미데이터 {len(DUMMY)}개 저장 완료!\n")
record.show_ranking()