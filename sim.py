"""
🛡️ 골라서 개인입구막기 — 서버 권위 시뮬레이션 (스타크래프트1 우주 플랫폼 타일셋)

원작 유즈맵 「골라서 개인입구막기」 / 「개인 입구 방어하기(개언막)」 규칙을 웹으로 옮겼다.
  · 우주 플랫폼(Space Platform) 타일셋의 독립 방어 기지 — 위쪽 진입로(흙길)에서 적이 내려와
    좁은 입구(3칸 폭 보라 플랫폼 길목)를 지나 기지 안뜰 → 본부(코어)로 들어온다.
  · 플레이어는 매 라운드 받는 '시민'을 모아 상점(유닛 선택 구역)에서 유닛·건물을 골라(골라서)
    입구를 막고(길막), 업그레이드 구역에서 강화하며 최종 라운드(20)까지 버틴다.
  · 전사한 병력은 라운드를 돌파하면 복귀. 시민은 저축(적립) 가능.
  · 전장 격자: 타일 1칸 = 유닛 1기. 적은 코어까지의 BFS 유량장(flow field)을 따라 행군하고,
    앞 타일이 아군으로 막혀 있으면 멈춰 서서 공격한다(줄서기 대열).

좌표계: 타일 단위 (gx, gy). 유닛 중심 = (gx + 0.5, gy + 0.5).
"""
import math
import os
import random
import sqlite3
import threading
import time
import uuid
from collections import deque

TILE = 32
WAVE_MAX = 20
TICK = 1.0 / 30
BASE_IN = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# 기지 지형 (32×24) — 우주 플랫폼 타일셋
#   '#' 우주 절벽(우주 공간 + 플랫폼 벽면, 통행 불가)
#   'G' 진입로 흙길(바깥 — 적 스폰·행군 전용, 배치 불가)
#   'P' 기지 안뜰/입구 플랫폼 바닥(적 통행 가능 · 아군 배치 가능)
#   'R' 바위 언덕(통행 불가)   'C' 기지 본부(코어, 통행 불가)
# 위쪽(행 0~3) 흙길 → 좁은 입구(행 4~6, 열 14~16 = 3칸 폭) → 안뜰(행 7~22, 열 4~27)
# → 아래쪽 본부(행 20~22, 열 13~16)
# ---------------------------------------------------------------------------
BW, BH = 32, 24
ROCK_VARIANTS = [
    [(19, 9, 24, 13), (6, 11, 8, 12), (20, 16, 22, 17)],      # 1·4번 기지 — 오른쪽 큰 바위
    [(5, 9, 10, 13), (19, 11, 21, 12), (19, 16, 24, 17)],      # 2·5번 기지 — 왼쪽 큰 바위
    [(11, 9, 13, 11), (19, 9, 24, 12), (6, 16, 8, 17)],        # 3·6번 기지 — 중앙 상단 바위
]


def make_layout(variant=0):
    g = [['#'] * BW for _ in range(BH)]
    for y in range(0, 4):
        for x in range(BW):
            g[y][x] = 'G'
    for y in range(4, 7):
        for x in range(14, 17):
            g[y][x] = 'P'
    for y in range(7, 23):
        for x in range(4, 28):
            g[y][x] = 'P'
    for y in range(20, 23):
        for x in range(13, 17):
            g[y][x] = 'C'
    for (x0, y0, x1, y1) in ROCK_VARIANTS[variant % len(ROCK_VARIANTS)]:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if g[y][x] == 'P':
                    g[y][x] = 'R'
    return [''.join(r) for r in g]


LAYOUTS = [make_layout(i) for i in range(3)]
LAYOUT_STRS = ['/'.join(L) for L in LAYOUTS]


def walkable(layout, x, y):
    return 0 <= x < BW and 0 <= y < BH and layout[y][x] in 'GPC'


def placeable(layout, x, y):
    return 0 <= x < BW and 0 <= y < BH and layout[y][x] == 'P'


def build_flow(layout):
    """코어('C') 로부터의 BFS — 모든 통행 타일의 '다음에 갈 타일'과 코어까지 거리."""
    flow, dist = {}, {}
    dq = deque()
    for y in range(BH):
        for x in range(BW):
            if layout[y][x] == 'C':
                dist[(x, y)] = 0
                dq.append((x, y))
    while dq:
        x, y = dq.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if walkable(layout, nx, ny) and (nx, ny) not in dist:
                dist[(nx, ny)] = dist[(x, y)] + 1
                flow[(nx, ny)] = (x, y)
                dq.append((nx, ny))
    return flow, dist


FLOWS, DISTS = [], []
for _L in LAYOUTS:
    _f, _d = build_flow(_L)
    FLOWS.append(_f)
    DISTS.append(_d)

CORE_TILES = [[(x, y) for y in range(BH) for x in range(BW) if L[y][x] == 'C'] for L in LAYOUTS]
SPAWN_X = [13.5, 14.5, 15.5, 16.5, 14.5, 13.5, 16.5, 15.5]
PLACE_TILES = [[(x, y) for y in range(BH) for x in range(BW) if L[y][x] == 'P'] for L in LAYOUTS]

BASE_HP = 1000

# ---------------------------------------------------------------------------
# 아군 유닛 · 건물 (골라서 배치하는 상점 목록)
#   tier 1 = 처음부터 / tier 2 = Level 3 / tier 3 = Level 6 부터 해금
# ---------------------------------------------------------------------------
ALLY_DEFS = {
    # ---- Tier 1
    'marine':    dict(name='마린', cost=1, tier=1, hp=45, sh=0, dmg=7, cd=0.55, rng=5.0, kind='single', vis='bullet', spr='marine', sc=0.95,
                      desc='기본 소총병. 값싸게 줄서서 사격'),
    'zealot':    dict(name='질럿', cost=1, tier=1, hp=95, sh=60, dmg=14, cd=0.85, rng=1.25, kind='single', vis='melee', spr='zealot', sc=1.05,
                      desc='앞줄 근접 탱커 — 입구를 몸으로 막는다'),
    'firebat':   dict(name='파이어뱃', cost=2, tier=1, hp=55, sh=0, dmg=12, cd=0.5, rng=2.3, kind='flame', splash=2.3, vis='flame', spr='firebat', sc=1.0,
                      desc='화염 방사 광역 — 저글링·공생충 물량 학살'),
    'hydralisk': dict(name='히드라', cost=2, tier=1, hp=70, sh=0, dmg=11, cd=0.6, rng=5.5, kind='single', vis='spine', spr='hydralisk', sc=1.05,
                      desc='중거리 원거리 딜러'),
    'vulture':   dict(name='벌쳐', cost=2, tier=1, hp=55, sh=0, dmg=15, cd=0.6, rng=5.0, kind='single', vis='bullet', spr='vulture', sc=1.05,
                      desc='기동력 좋은 경차량 사격'),
    'pylon':     dict(name='수정 파일런', cost=2, tier=1, hp=280, sh=0, dmg=0, cd=1.0, rng=0, kind='wall', vis='', spr='bld_pylon', sc=2.3, bld=True,
                      desc='공격은 없지만 단단한 길막 벽 — 좁은 입구를 틀어막는다'),
    # ---- Tier 2 (Level 3 해금)
    'dragoon':   dict(name='드라군', cost=3, tier=2, hp=110, sh=80, dmg=21, cd=0.9, rng=5.5, kind='single', vis='beam', spr='dragoon', sc=1.1,
                      desc='단단한 원거리 주력'),
    'goliath':   dict(name='골리앗', cost=3, tier=2, hp=125, sh=0, dmg=15, cd=0.45, rng=6.0, kind='single', vis='shell', spr='goliath', sc=1.15,
                      desc='고연사 기계 보병'),
    'hightemplar': dict(name='하이 템플러', cost=4, tier=2, hp=60, sh=60, dmg=0, cd=0.8, rng=7.0, kind='storm', vis='storm', spr='hightemplar', sc=1.05,
                        storm_dmg=30, storm_cd=5.0, storm_r=2.0, storm_dur=3.0,
                        desc='사이오닉 스톰 — 방어 무시 광역 지속 피해'),
    'lurker':    dict(name='러커', cost=4, tier=2, hp=110, sh=0, dmg=22, cd=1.3, rng=6.0, kind='line', vis='spine', spr='lurker', sc=1.15,
                      desc='관통 가시 — 일직선 위 적들을 꿰뚫는다'),
    'reaver':    dict(name='리버', cost=4, tier=2, hp=125, sh=80, dmg=44, cd=2.2, rng=6.5, kind='splash', splash=1.7, vis='shell', spr='reaver', sc=1.2,
                      desc='스카라브 포격 — 넓은 범위 폭발'),
    'tank':      dict(name='시즈 탱크', cost=5, tier=2, hp=140, sh=0, dmg=52, cd=2.1, rng=8.0, kind='splash', splash=1.25, vis='shell', spr='siegetank', sc=1.25,
                      desc='최장 사거리 포격 — 뒤에서 안전하게 쏜다'),
    'ghost':     dict(name='고스트', cost=4, tier=2, hp=70, sh=0, dmg=42, cd=1.3, rng=7.5, kind='single', vis='beam', spr='ghost', sc=1.05,
                      desc='장거리 저격 — 단일 고피해'),
    'bunker':    dict(name='벙커', cost=3, tier=2, hp=420, sh=0, dmg=10, cd=0.5, rng=5.0, kind='single', vis='bullet', spr='bld_armory', sc=2.1, bld=True,
                      desc='입구를 막으면서 사격까지 하는 방어 건물'),
    # ---- Tier 3 (Level 6 해금)
    'archon':    dict(name='아콘', cost=6, tier=3, hp=200, sh=150, dmg=30, cd=1.05, rng=4.5, kind='splash', splash=1.5, vis='bolt', spr='archon', sc=1.2,
                      desc='광역 사이오닉 폭발'),
    'darktemplar': dict(name='다크 템플러', cost=5, tier=3, hp=90, sh=80, dmg=46, cd=0.9, rng=1.25, kind='single', vis='melee', spr='darktemplar', sc=1.05,
                        desc='초고화력 근접 암살자'),
    'ultralisk': dict(name='울트라리스크', cost=6, tier=3, hp=430, sh=0, dmg=34, cd=0.9, rng=1.35, kind='splash', splash=1.1, vis='melee', spr='ultralisk', sc=1.2,
                      desc='거대 근접 탱커 — 베기 광역'),
    'mutalisk':  dict(name='뮤탈리스크', cost=6, tier=3, hp=110, sh=0, dmg=15, cd=0.6, rng=6.0, kind='bounce', vis='bolt', spr='mutalisk', sc=1.05,
                      desc='3연속 튕기는 공격'),
    'guardian':  dict(name='가디언', cost=7, tier=3, hp=175, sh=0, dmg=38, cd=1.8, rng=9.0, kind='splash', splash=1.2, vis='shell', spr='guardian', sc=1.2,
                      desc='초장거리 폭격 비행체'),
    'kerrigan':  dict(name='사라 케리건', cost=7, tier=3, hp=260, sh=150, dmg=42, cd=0.7, rng=5.5, kind='splash', splash=1.0, vis='bolt', spr='kerrigan', sc=1.15,
                      desc='영웅 — 강력한 광역 사이오닉'),
    'rayner':    dict(name='짐 레이너', cost=8, tier=3, hp=320, sh=100, dmg=30, cd=0.45, rng=7.0, kind='single', vis='bullet', spr='rayner', sc=1.2,
                      desc='영웅 — 장거리 고연사'),
    'battlecruiser': dict(name='배틀크루저', cost=9, tier=3, hp=440, sh=200, dmg=34, cd=0.5, rng=7.5, kind='splash', splash=0.9, vis='beam', spr='battlecruiser', sc=1.3,
                          desc='최종 테란 함선 — 맷집·화력 모두 최상'),
}

# ---------------------------------------------------------------------------
# 적 유닛
# ---------------------------------------------------------------------------
ENEMY_DEFS = {
    'broodling':  dict(name='공생충', hp=22, sh=0, atk=4, cd=0.6, rng=1.15, spd=2.2, gold=0.05, spr='zergling', sc=0.72, anim=True, vis='melee'),
    'zergling':   dict(name='저글링', hp=34, sh=0, atk=6, cd=0.65, rng=1.15, spd=1.9, gold=0.05, spr='zergling', sc=0.86, anim=True, vis='melee'),
    'hydralisk':  dict(name='히드라', hp=65, sh=0, atk=9, cd=0.9, rng=3.0, spd=1.15, gold=0.10, spr='hydralisk', sc=0.95, anim=False, vis='spine'),
    'marine':     dict(name='해병', hp=45, sh=0, atk=7, cd=0.6, rng=3.0, spd=1.35, gold=0.07, spr='marine', sc=0.9, anim=False, vis='bullet'),
    'firebat':    dict(name='화염방사병', hp=70, sh=0, atk=9, cd=0.7, rng=2.0, spd=1.3, gold=0.10, spr='firebat', sc=0.95, anim=False, vis='flame'),
    'vulture':    dict(name='벌쳐', hp=55, sh=0, atk=10, cd=0.65, rng=3.0, spd=1.9, gold=0.10, spr='vulture', sc=1.0, anim=False, vis='bullet'),
    'zealot':     dict(name='질럿', hp=90, sh=50, atk=14, cd=0.85, rng=1.2, spd=1.45, gold=0.14, spr='zealot', sc=1.0, anim=False, vis='melee'),
    'dragoon':    dict(name='드라군', hp=95, sh=60, atk=18, cd=1.1, rng=3.4, spd=1.15, gold=0.18, spr='dragoon', sc=1.05, anim=False, vis='beam'),
    'goliath':    dict(name='골리앗', hp=110, sh=0, atk=15, cd=0.7, rng=3.6, spd=1.15, gold=0.18, spr='goliath', sc=1.05, anim=True, vis='shell'),
    'tank':       dict(name='시즈탱크', hp=140, sh=0, atk=34, cd=1.9, rng=4.2, spd=0.85, gold=0.30, spr='siegetank', sc=1.1, anim=False, vis='shell', splash=1.1),
    'ghost':      dict(name='고스트', hp=70, sh=0, atk=22, cd=1.15, rng=4.0, spd=1.25, gold=0.22, spr='ghost', sc=0.95, anim=False, vis='beam'),
    'lurker':     dict(name='러커', hp=120, sh=0, atk=20, cd=1.3, rng=3.2, spd=1.0, gold=0.25, spr='lurker', sc=1.05, anim=False, vis='spine'),
    'reaver':     dict(name='리버', hp=140, sh=0, atk=40, cd=2.1, rng=3.8, spd=0.8, gold=0.35, spr='reaver', sc=1.1, anim=False, vis='shell', splash=1.4),
    'mutalisk':   dict(name='뮤탈리스크', hp=85, sh=0, atk=13, cd=0.8, rng=3.0, spd=2.0, gold=0.16, spr='mutalisk', sc=1.0, anim=False, vis='bolt'),
    'guardian':   dict(name='가디언', hp=170, sh=0, atk=34, cd=1.9, rng=4.2, spd=0.8, gold=0.35, spr='guardian', sc=1.05, anim=False, vis='shell', splash=1.1),
    'scourge':    dict(name='스커지', hp=24, sh=0, atk=26, cd=1.0, rng=1.2, spd=2.5, gold=0.08, spr='scourge', sc=0.85, anim=False, vis='melee'),
    'darktemplar': dict(name='다크 템플러', hp=80, sh=60, atk=28, cd=1.0, rng=1.2, spd=1.65, gold=0.25, spr='darktemplar', sc=1.0, anim=True, vis='melee'),
    'archon':     dict(name='아콘', hp=180, sh=100, atk=22, cd=0.95, rng=3.0, spd=1.2, gold=0.40, spr='archon', sc=1.1, anim=False, vis='bolt', splash=0.9),
    'ultralisk':  dict(name='울트라리스크', hp=380, sh=0, atk=30, cd=1.0, rng=1.25, spd=1.25, gold=0.60, spr='ultralisk', sc=1.15, anim=True, vis='melee'),
    'battlecruiser': dict(name='배틀크루저', hp=520, sh=0, atk=26, cd=0.8, rng=3.6, spd=0.8, gold=1.20, spr='battlecruiser', sc=1.2, anim=False, vis='beam'),
    'torrasque':  dict(name='토라스크', hp=800, sh=0, atk=42, cd=1.0, rng=1.3, spd=1.2, gold=2.0, spr='torrasque', sc=1.3, anim=True, vis='melee', boss=True),
    'kerrigan':   dict(name='사라 케리건', hp=1200, sh=0, atk=46, cd=0.85, rng=3.2, spd=1.25, gold=3.0, spr='kerrigan', sc=1.2, anim=False, vis='bolt', boss=True, splash=1.0),
    'rayner':     dict(name='짐 레이너', hp=2400, sh=0, atk=55, cd=0.75, rng=3.8, spd=1.15, gold=5.0, spr='rayner', sc=1.3, anim=False, vis='bullet', boss=True),
}

# 라운드 구성 — (적 key, 마릿수, 스폰 간격(초), 시작 지연(초))
WAVES = [
    dict(name='저글링 물량',      g=[('zergling', 16, 0.55, 0)]),
    dict(name='공생충 습격',      g=[('broodling', 22, 0.42, 0)]),
    dict(name='저글링·히드라',    g=[('zergling', 18, 0.50, 0), ('hydralisk', 8, 0.9, 6)]),
    dict(name='질럿 돌격대',      g=[('zealot', 11, 1.0, 0)]),
    dict(name='해병·화염방사',    g=[('marine', 14, 0.6, 0), ('firebat', 10, 0.9, 5)]),
    dict(name='벌쳐 기습',        g=[('vulture', 14, 0.7, 0), ('marine', 12, 0.6, 6)]),
    dict(name='히드라 사격대',    g=[('hydralisk', 24, 0.55, 0)]),
    dict(name='드라군·질럿',      g=[('dragoon', 15, 0.85, 0), ('zealot', 15, 0.8, 5)]),
    dict(name='골리앗·탱크',      g=[('goliath', 15, 0.85, 0), ('tank', 8, 1.9, 6)]),
    dict(name='BOSS 토라스크',    g=[('torrasque', 2, 4.0, 0), ('zergling', 26, 0.45, 3)], boss=True),
    dict(name='저글링·러커',      g=[('zergling', 44, 0.35, 0), ('lurker', 8, 1.4, 8)]),
    dict(name='고스트 저격대',    g=[('ghost', 15, 0.95, 0), ('marine', 22, 0.5, 3)]),
    dict(name='뮤탈·가디언',      g=[('mutalisk', 18, 0.7, 0), ('guardian', 8, 1.8, 7)]),
    dict(name='다크 템플러',      g=[('darktemplar', 15, 0.95, 0), ('zealot', 15, 0.8, 5)]),
    dict(name='아콘·드라군',      g=[('archon', 10, 1.4, 0), ('dragoon', 15, 0.8, 5)]),
    dict(name='리버·스커지',      g=[('reaver', 9, 1.8, 0), ('scourge', 28, 0.42, 4)]),
    dict(name='울트라·저글링',    g=[('ultralisk', 10, 1.6, 0), ('zergling', 36, 0.4, 4)]),
    dict(name='배틀크루저 함대',  g=[('battlecruiser', 8, 1.9, 0), ('goliath', 13, 0.85, 5)]),
    dict(name='BOSS 사라 케리건', g=[('kerrigan', 1, 5.0, 0), ('hydralisk', 22, 0.55, 3), ('ultralisk', 5, 2.2, 12)], boss=True),
    dict(name='FINAL 짐 레이너',  g=[('rayner', 1, 6.0, 0), ('marine', 22, 0.5, 4), ('firebat', 14, 0.75, 8), ('battlecruiser', 4, 2.8, 14)], boss=True),
]


def wave_hp_mul(n):
    """라운드 체력 배율 (1 라운드 = ×1.0)."""
    k = max(0, n - 1)
    return 1.0 + 0.20 * k + 0.030 * k * k


def wave_atk_mul(n):
    return 1.0 + 0.10 * max(0, n - 1)


def wave_grant(n, income_lv=0):
    """라운드 돌파 시 지급되는 시민 (저축 가능)."""
    w = WAVES[n - 1]
    g = 3 + n + (2 if w.get('boss') else 0) + int(income_lv)
    return g


def wave_total(n):
    return sum(c for (_k, c, _gap, _d) in WAVES[n - 1]['g'])


# 업그레이드 (상점과 함께 '골라서' 성장시키는 구역)
UPGRADES = {
    'atk':    dict(name='공격력 강화',   desc='모든 아군 유닛 공격력 +15% / Lv',      max=8, base=3, inc=2),
    'def':    dict(name='방어력 강화',   desc='아군이 받는 피해 -6% / Lv (최대 48%)', max=8, base=3, inc=2),
    'hp':     dict(name='체력 강화',     desc='아군 최대 체력·보호막 +12% / Lv',     max=8, base=2, inc=2),
    'range':  dict(name='사거리 강화',   desc='모든 아군 사거리 +0.35 / Lv',          max=4, base=4, inc=2),
    'storm':  dict(name='스톰 강화',     desc='하이 템플러 스톰 피해 +25% / Lv',     max=5, base=4, inc=2),
    'income': dict(name='시민 수입',     desc='라운드를 돌파할 때마다 시민 +1 / Lv',  max=4, base=5, inc=3),
}
UP_ORDER = ['atk', 'def', 'hp', 'range', 'storm', 'income']

MAX_ALIVE = 70          # 동시 생존 적 상한
TILE_CAP = 2            # 한 타일(칸)에 설 수 있는 적 수 — 좁은 길목에서 줄서는 대열
ENEMY_ALLY_DMG_MUL = 0.55   # 적 → 아군 피해 보정 (라운드 20개 밸런스)
ENEMY_CORE_DMG_MUL = 0.5    # 적 → 본부(코어) 피해 보정
START_CITIZENS = 5
PREP_NEXT = 9.0         # 자동진행 시 정비 시간
TIER_LEVEL = {1: 1, 2: 3, 3: 6}


def up_cost(kind, lv):
    u = UPGRADES[kind]
    return u['base'] + u['inc'] * lv


def num(v, lo, hi, d=0):
    try:
        f = float(v)
        if f != f:
            return d
        return max(lo, min(hi, f))
    except Exception:
        return d


def intv(v, lo, hi, d=0):
    try:
        return int(num(v, lo, hi, d))
    except Exception:
        return d


def normalize_save(save):
    """클라이언트 세이브 → 서버 저장/복원용 정규화."""
    if not isinstance(save, dict):
        return None
    try:
        lv = int(num(save.get('lv', 1), 1, WAVE_MAX, 1))
        ci = num(save.get('ci', 0), 0, 99999, 0)
        k = int(num(save.get('k', 0), 0, 9999999, 0))
        hp = int(num(save.get('hp', BASE_HP), 1, BASE_HP, BASE_HP))
        base = intv(save.get('base', 1), 1, 6, 1)
        up = save.get('up') if isinstance(save.get('up'), dict) else {}
        ups = {}
        for kk in UP_ORDER:
            ups[kk] = int(num(up.get(kk, 0), 0, UPGRADES[kk]['max'], 0))
        un = []
        for row in (save.get('un') or [])[:120]:
            if isinstance(row, (list, tuple)) and len(row) >= 3 and row[0] in ALLY_DEFS:
                un.append([row[0], intv(row[1], 0, BW - 1, 0), intv(row[2], 0, BH - 1, 0)])
        dead = []
        for row in (save.get('dead') or [])[:120]:
            if isinstance(row, (list, tuple)) and len(row) >= 3 and row[0] in ALLY_DEFS:
                dead.append([row[0], intv(row[1], 0, BW - 1, 0), intv(row[2], 0, BH - 1, 0)])
        best = int(num(save.get('best', 0), 0, WAVE_MAX, 0))
        return dict(lv=lv, ci=round(ci, 1), k=k, hp=hp, up=ups, un=un, dead=dead, base=base, best=best)
    except Exception:
        return None


class Board:
    """TOP 10 랭킹 · 돌파 기록 (SQLite)."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.conn = None
        self._connect()

    def _connect(self):
        try:
            self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=5)
            self.conn.execute("PRAGMA journal_mode=WAL")
        except Exception:
            self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS players ("
            " token TEXT PRIMARY KEY, nick TEXT NOT NULL, best INTEGER DEFAULT 0,"
            " stage INTEGER DEFAULT 0, kills INTEGER DEFAULT 0, updated REAL)")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS clears ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT, nick TEXT, stage INTEGER, ts REAL)")
        self.conn.commit()

    def upsert(self, token, nick, best, stage, kills):
        with self.lock:
            try:
                row = self.conn.execute("SELECT best, kills FROM players WHERE token=?", (token,)).fetchone()
                if row:
                    nb = max(int(row[0] or 0), int(best))
                    nk = max(int(row[1] or 0), int(kills))
                    self.conn.execute(
                        "UPDATE players SET nick=?, best=?, stage=?, kills=?, updated=? WHERE token=?",
                        (nick, nb, int(stage), nk, time.time(), token))
                else:
                    self.conn.execute(
                        "INSERT INTO players (token, nick, best, stage, kills, updated) VALUES (?,?,?,?,?,?)",
                        (token, nick, int(best), int(stage), int(kills), time.time()))
                self.conn.commit()
            except Exception:
                pass

    def record_clear(self, token, nick, stage):
        with self.lock:
            try:
                self.conn.execute("INSERT INTO clears (token, nick, stage, ts) VALUES (?,?,?,?)",
                                  (token, nick, int(stage), time.time()))
                self.conn.commit()
            except Exception:
                pass

    def top(self, n=10):
        with self.lock:
            try:
                cur = self.conn.execute(
                    "SELECT nick, best, stage, kills FROM players WHERE best > 0 "
                    "ORDER BY best DESC, stage DESC, kills DESC LIMIT ?", (n,))
                return [dict(n=r[0], b=int(r[1] or 0), s=int(r[2] or 0), k=int(r[3] or 0)) for r in cur.fetchall()]
            except Exception:
                return []

    def best_of(self, token):
        with self.lock:
            try:
                r = self.conn.execute("SELECT best FROM players WHERE token=?", (token,)).fetchone()
                return int(r[0] or 0) if r else 0
            except Exception:
                return 0


# ---------------------------------------------------------------------------
# Session — 한 플레이어의 개인 기지
# ---------------------------------------------------------------------------
class Session:
    def __init__(self, sid, nick, base, token, board):
        self.id = sid
        self.nick = (nick or '플레이어')[:12]
        self.base = max(1, min(6, int(base)))
        self.vi = (self.base - 1) % len(LAYOUTS)
        self.token = token
        self.board = board
        self.color = (self.base - 1) % 6
        self.conn = None
        self.last_seen = time.time()
        self.started = False
        self.over = False
        self.won = False
        self.best_stage = 0
        self.cleared = 0
        self.watch_id = None
        self.watch_nick = None
        self.speed = 1
        self.auto_start = False
        self.events = []
        self.ev_seq = 0
        self.ev_id = 0
        self.reset(1)

    # ---- 초기화 ---------------------------------------------------------
    def reset(self, level=1):
        self.level = max(1, min(WAVE_MAX, int(level)))
        self.phase = 'prep'
        self.citizens = float(START_CITIZENS)
        self.kills = 0
        self.core_hp = BASE_HP
        self.core_max = BASE_HP
        self.up = {k: 0 for k in UP_ORDER}
        self.units = []
        self.dead = []
        self.enemies = []
        self.storms = []
        self.queue = []
        self.wave_t = 0.0
        self.t = 0.0
        self.prep = PREP_NEXT
        self.uid = 0
        self.eid = 0
        self.focus = 0
        self.events = []
        self.ev_seq = 0
        self.t_round = 0.0
        self.total_t = 0.0
        self.kills_round = 0
        self.spawn_i = 0
        self.wave_killed = 0
        self.wave_total = 0

    @property
    def layout(self):
        return LAYOUTS[self.vi]

    @property
    def flow(self):
        return FLOWS[self.vi]

    @property
    def dist(self):
        return DISTS[self.vi]

    def emit(self, ev):
        self.ev_id += 1
        self.ev_seq += 1
        ev['i'] = self.ev_id
        ev['ttl'] = ev.get('ttl', 0.5)
        self.events.append(ev)
        if len(self.events) > 90:
            del self.events[:-90]
        return ev

    # ---- 세이브 ---------------------------------------------------------
    def save_dict(self):
        return {
            'v': 1, 'lv': self.level, 'ci': round(self.citizens, 1), 'k': self.kills,
            'hp': int(self.core_hp), 'up': dict(self.up),
            'un': [[u['k'], u['gx'], u['gy']] for u in self.units],
            'dead': [[d['k'], d['gx'], d['gy']] for d in self.dead],
            'base': self.base, 'best': max(self.best_stage, self.cleared),
        }

    def load_save(self, norm):
        self.reset(norm['lv'])
        self.citizens = float(norm['ci'])
        self.kills = int(norm['k'])
        self.core_hp = int(norm['hp'])
        self.up = dict(norm['up'])
        for (k, gx, gy) in norm['un']:
            if placeable(self.layout, gx, gy) and self.unit_at(gx, gy) is None:
                self.units.append(self.mk_ally(k, gx, gy, full=True))
        for (k, gx, gy) in norm['dead']:
            self.dead.append(dict(k=k, gx=gx, gy=gy))

    # ---- 유닛 헬퍼 ------------------------------------------------------
    def unit_at(self, gx, gy):
        for u in self.units:
            if u['gx'] == gx and u['gy'] == gy:
                return u
        return None

    def hp_scale(self):
        return 1.0 + 0.12 * self.up['hp']

    def atk_mul(self):
        return 1.0 + 0.15 * self.up['atk']

    def dmg_reduction(self):
        return min(0.48, 0.06 * self.up['def'])

    def range_bonus(self):
        return 0.35 * self.up['range']

    def mk_ally(self, key, gx, gy, full=True):
        D = ALLY_DEFS[key]
        sc = self.hp_scale()
        self.uid += 1
        mhp = max(1, int(round(D['hp'] * sc)))
        msh = int(round(D['sh'] * sc))
        return dict(id=self.uid, k=key, gx=gx, gy=gy, x=gx + 0.5, y=gy + 0.5,
                    hp=mhp if full else max(1, mhp), mhp=mhp, sh=msh, msh=msh, cd=0.3,
                    kills=0, cd2=1.2, aim=1)

    def ally_def(self, u):
        return ALLY_DEFS[u['k']]

    def enemy_def(self, e):
        return ENEMY_DEFS[e['k']]

    # ---- 명령 -----------------------------------------------------------
    def begin_wave(self):
        if self.phase != 'prep' or self.over or self.won:
            return '지금은 라운드를 시작할 수 없습니다'
        w = WAVES[self.level - 1]
        q = []
        for (k, count, gap, delay) in w['g']:
            for i in range(count):
                q.append((delay + i * gap, k))
        q.sort(key=lambda a: a[0])
        self.queue = q
        self.wave_t = 0.0
        self.wave_total = len(q)
        self.wave_killed = 0
        self.spawn_i = 0
        self.phase = 'wave'
        self.t_round = 0.0
        self.focus = 0
        self.emit({'k': 'wave', 'n': self.level, 'ttl': 1.2})
        return None

    def buy(self, key, gx, gy):
        D = ALLY_DEFS.get(str(key))
        if D is None:
            return '알 수 없는 유닛입니다'
        if self.over or self.won:
            return '게임이 끝났습니다'
        if self.level < TIER_LEVEL[D['tier']]:
            return f"Level {TIER_LEVEL[D['tier']]} 부터 해금되는 유닛입니다"
        if not placeable(self.layout, gx, gy):
            return '기지 아이템은 입구·안뜰의 보라 플랫폼 칸에만 배치할 수 있습니다'
        if self.unit_at(gx, gy) is not None:
            return '이미 유닛이 있는 칸입니다'
        if self.citizens + 1e-9 < D['cost']:
            return f"시민이 부족합니다 (필요 {D['cost']} · 보유 {int(self.citizens)})"
        self.citizens -= D['cost']
        u = self.mk_ally(key, gx, gy, full=True)
        self.units.append(u)
        self.emit({'k': 'place', 'x': gx + 0.5, 'y': gy + 0.5, 'key': key, 'ttl': 0.6})
        return None

    def move(self, ids, gx, gy):
        if self.over or self.won:
            return '게임이 끝났습니다'
        if not ids:
            return None
        if not placeable(self.layout, gx, gy):
            return '그 칸으로는 이동할 수 없습니다'
        moved = []
        targets = [(gx, gy)]
        u0 = None
        for u in self.units:
            if u['id'] == ids[0]:
                u0 = u
                break
        # 여러 기 선택 이동: 대상 칸 주변 빈 칸을 순서대로
        for uid in ids:
            u = None
            for q in self.units:
                if q['id'] == uid:
                    u = q
                    break
            if u is None:
                continue
            slot = None
            for (tx, ty) in targets:
                if placeable(self.layout, tx, ty) and self.unit_at(tx, ty) is None:
                    slot = (tx, ty)
                    break
            if slot is None:
                # 대상 근처 빈 칸 탐색
                cand = sorted(PLACE_TILES[self.vi],
                              key=lambda p: abs(p[0] - gx) + abs(p[1] - gy))
                for p in cand:
                    if self.unit_at(p[0], p[1]) is None:
                        slot = p
                        break
            if slot is None:
                break
            u['gx'], u['gy'] = slot[0], slot[1]
            u['x'], u['y'] = slot[0] + 0.5, slot[1] + 0.5
            moved.append(u['id'])
            targets.append(slot)
        if moved:
            self.emit({'k': 'move', 'x': gx + 0.5, 'y': gy + 0.5, 'ttl': 0.35})
        return None

    def sell(self, uid):
        if self.over or self.won:
            return '게임이 끝났습니다'
        for i, u in enumerate(self.units):
            if u['id'] == uid:
                D = ALLY_DEFS[u['k']]
                back = max(1, int(D['cost'] * 0.6))
                self.citizens += back
                self.units.pop(i)
                self.emit({'k': 'sell', 'x': u['x'], 'y': u['y'], 'v': back, 'ttl': 0.8})
                return None
        return '유닛을 찾을 수 없습니다'

    def upgrade(self, kind):
        if self.over or self.won:
            return '게임이 끝났습니다'
        if kind not in UPGRADES:
            return '알 수 없는 업그레이드입니다'
        U = UPGRADES[kind]
        lv = self.up[kind]
        if lv >= U['max']:
            return f"{U['name']}은(는) 이미 최고 레벨입니다"
        c = up_cost(kind, lv)
        if self.citizens + 1e-9 < c:
            return f"시민이 부족합니다 (필요 {c} · 보유 {int(self.citizens)})"
        self.citizens -= c
        self.up[kind] = lv + 1
        if kind in ('hp',):
            for u in self.units:
                D = ALLY_DEFS[u['k']]
                sc = self.hp_scale()
                u['mhp'] = max(1, int(round(D['hp'] * sc)))
                u['msh'] = int(round(D['sh'] * sc))
                u['hp'] = min(u['mhp'], int(u['hp'] * 1.12) + 1)
                u['sh'] = min(u['msh'], u['sh'] + 1)
        self.emit({'k': 'upg', 'u': kind, 'ttl': 0.6})
        return None

    # ---- 틱 -------------------------------------------------------------
    def tick(self, dt):
        if not self.started or self.phase in ('over', 'win'):
            return
        total = dt * self.speed
        n = max(1, int(math.ceil(total / 0.05)))
        sub = total / n
        for _ in range(n):
            self.sub(sub)

    def sub(self, dt):
        self.t += dt
        self.total_t += dt
        # 이벤트 TTL
        for ev in self.events:
            ev['ttl'] -= dt
        if self.events and self.events[0]['ttl'] <= 0:
            self.events = [e for e in self.events if e['ttl'] > 0]
        # 스톰 TTL
        if self.storms:
            for s in self.storms:
                s['ttl'] -= dt
            self.storms = [s for s in self.storms if s['ttl'] > 0]

        if self.phase == 'prep':
            if self.auto_start and not self.won and not self.over:
                self.prep -= dt
                if self.prep <= 0:
                    self.begin_wave()
            return
        if self.phase != 'wave':
            return

        self.t_round += dt
        self.wave_t = self.t_round

        # ---- 스폰
        flow = self.flow
        while (self.queue and self.queue[0][0] <= self.wave_t and len(self.enemies) < MAX_ALIVE):
            _, key = self.queue.pop(0)
            self.spawn_enemy(key)

        # ---- 스톰 지속 피해
        if self.storms:
            st_mul = 1.0 + 0.25 * self.up['storm']
            for s in self.storms:
                dmg = s['dps'] * st_mul * dt
                r2 = s['r'] * s['r']
                for e in self.enemies:
                    dx = e['x'] - s['x']
                    dy = e['y'] - s['y']
                    if dx * dx + dy * dy <= r2 and e['hp'] > 0:
                        self.hurt_enemy(e, dmg, s['owner'], ignore_armor=True)

        # ---- 아군 공격
        self.ally_attacks(dt)

        # ---- 적 행동
        self.enemy_actions(dt)

        # ---- 정리 & 라운드 종료 판정
        if any(e['hp'] <= 0 for e in self.enemies):
            self.enemies = [e for e in self.enemies if e['hp'] > 0]
        if self.core_hp <= 0 and self.phase == 'wave':
            self.core_hp = 0
            self.phase = 'over'
            self.over = True
            self.emit({'k': 'lose', 'ttl': 3.0})
            return
        if self.phase == 'wave' and not self.queue and not self.enemies:
            self.wave_clear()

    def spawn_enemy(self, key):
        D = ENEMY_DEFS[key]
        self.eid += 1
        sx = SPAWN_X[self.spawn_i % len(SPAWN_X)]
        self.spawn_i += 1
        n = self.level
        sc = wave_hp_mul(n)
        mhp = max(1, int(round(D['hp'] * sc)))
        msh = int(round(D['sh'] * sc))
        e = dict(id=self.eid, k=key, x=sx, y=0.45, tx=int(sx), ty=0, hp=mhp, mhp=mhp, sh=msh, msh=msh,
                 cd=0.4, atk=D['atk'] * wave_atk_mul(n), spd=D['spd'], boss=bool(D.get('boss')), slow=0.0)
        self.enemies.append(e)
        if D.get('boss'):
            self.emit({'k': 'boss', 'x': sx, 'y': 0.5, 'ttl': 1.5})

    def hurt_enemy(self, e, dmg, owner_id=0, ignore_armor=False):
        if e['hp'] <= 0:
            return
        if e['sh'] > 0:
            if e['sh'] >= dmg:
                e['sh'] -= dmg
                return
            dmg -= e['sh']
            e['sh'] = 0
        e['hp'] -= dmg
        if e['hp'] <= 0:
            e['hp'] = 0
            D = ENEMY_DEFS[e['k']]
            self.kills += 1
            self.kills_round += 1
            self.wave_killed += 1
            self.citizens += D['gold']
            if owner_id:
                for u in self.units:
                    if u['id'] == owner_id:
                        u['kills'] += 1
                        break
            self.emit({'k': 'die', 'x': round(e['x'], 2), 'y': round(e['y'], 2), 'key': e['k'], 'ttl': 0.55})

    def enemy_tile(self, e):
        return (int(e['x']), int(e['y']))

    def ally_at_map(self):
        m = {}
        for u in self.units:
            m[(u['gx'], u['gy'])] = u
        return m

    def enemy_counts(self):
        cnt = {}
        for e in self.enemies:
            t = (int(e['x']), int(e['y']))
            cnt[t] = cnt.get(t, 0) + 1
        return cnt

    def ally_attacks(self, dt):
        if not self.enemies:
            return
        flow = self.flow
        dist = self.dist
        amul = self.atk_mul()
        rbon = self.range_bonus()
        # 적 코어까지 거리 (아군 우선 타겟팅: 코어에 가까운 적부터)
        e_dist = {}
        for e in self.enemies:
            e_dist[e['id']] = dist.get((int(e['x']), int(e['y'])), 999)
        focus = self.focus
        for u in self.units:
            D = ALLY_DEFS[u['k']]
            u['cd'] -= dt
            if D['kind'] == 'storm':
                u['cd2'] -= dt
                if u['cd2'] <= 0:
                    self.cast_storm(u, D)
                continue
            if D['kind'] == 'wall' or D['dmg'] <= 0:
                continue
            if u['cd'] > 0:
                continue
            rng = D['rng'] + rbon
            r2 = rng * rng
            best = None
            best_key = None
            for e in self.enemies:
                if e['hp'] <= 0:
                    continue
                dx = e['x'] - u['x']
                dy = e['y'] - u['y']
                d2 = dx * dx + dy * dy
                if d2 > r2:
                    continue
                # 우선순위: 일점사 대상 → 코어에 가까운 적(ed) → 가까운 적(d2)
                k2 = (0 if e['id'] == focus else 1, e_dist[e['id']], d2)
                if best_key is None or k2 < best_key:
                    best = e
                    best_key = k2
            target = best
            if target is None:
                continue
            u['cd'] = D['cd']
            u['aim'] = 1 if target['x'] >= u['x'] else -1
            dmg = D['dmg'] * amul
            kind = D['kind']
            x1, y1 = target['x'], target['y']
            self.emit({'k': 'sh', 'w': D['vis'], 'x0': round(u['x'], 2), 'y0': round(u['y'], 2),
                       'x1': round(x1, 2), 'y1': round(y1, 2), 'ttl': 0.42})
            if kind == 'single':
                self.hurt_enemy(target, dmg, u['id'])
            elif kind == 'splash':
                rad = D.get('splash', 1.0)
                rr = rad * rad
                for e in self.enemies:
                    if e['hp'] <= 0:
                        continue
                    dx = e['x'] - x1
                    dy = e['y'] - y1
                    if dx * dx + dy * dy <= rr:
                        self.hurt_enemy(e, dmg, u['id'])
                self.emit({'k': 'boom', 'x': round(x1, 2), 'y': round(y1, 2), 'r': rad, 'ttl': 0.35})
            elif kind == 'flame':
                rad = D.get('splash', 2.3)
                rr = rad * rad
                for e in self.enemies:
                    if e['hp'] <= 0:
                        continue
                    dx = e['x'] - u['x']
                    dy = e['y'] - u['y']
                    if dx * dx + dy * dy <= rr:
                        self.hurt_enemy(e, dmg, u['id'])
            elif kind == 'line':
                dx = x1 - u['x']
                dy = y1 - u['y']
                dl = math.hypot(dx, dy) or 1.0
                ux, uy = dx / dl, dy / dl
                L = 5.0
                for e in self.enemies:
                    if e['hp'] <= 0:
                        continue
                    ex = e['x'] - u['x']
                    ey = e['y'] - u['y']
                    proj = ex * ux + ey * uy
                    if proj < -0.2 or proj > L:
                        continue
                    perp = abs(-ex * uy + ey * ux)
                    if perp <= 0.75:
                        self.hurt_enemy(e, dmg, u['id'])
            elif kind == 'bounce':
                self.hurt_enemy(target, dmg, u['id'])
                others = []
                for e in self.enemies:
                    if e is target or e['hp'] <= 0:
                        continue
                    dx = e['x'] - x1
                    dy = e['y'] - y1
                    d2 = dx * dx + dy * dy
                    if d2 <= 4.5:
                        others.append((d2, e))
                others.sort(key=lambda a: a[0])
                for i, (_d2, e) in enumerate(others[:2]):
                    self.hurt_enemy(e, dmg * (0.55 if i == 0 else 0.3), u['id'])

    def cast_storm(self, u, D):
        rng = D['rng'] + self.range_bonus()
        r = D['storm_r']
        r2 = rng * rng
        cands = [e for e in self.enemies if e['hp'] > 0 and (e['x'] - u['x']) ** 2 + (e['y'] - u['y']) ** 2 <= r2]
        if not cands:
            return
        best = None
        best_score = -1
        rr = r * r
        for c in cands:
            sc = 0
            for e in self.enemies:
                if e['hp'] <= 0:
                    continue
                if (e['x'] - c['x']) ** 2 + (e['y'] - c['y']) ** 2 <= rr:
                    sc += 1
            if sc > best_score:
                best_score = sc
                best = c
        if best is None:
            return
        u['cd2'] = D['storm_cd']
        u['aim'] = 1 if best['x'] >= u['x'] else -1
        self.storms.append(dict(x=best['x'], y=best['y'], r=r, ttl=D['storm_dur'], dps=D['storm_dmg'], owner=u['id']))
        self.emit({'k': 'psionic', 'x0': round(u['x'], 2), 'y0': round(u['y'], 2),
                   'x': round(best['x'], 2), 'y': round(best['y'], 2), 'r': r, 'ttl': D['storm_dur'] + 0.1})

    def enemy_actions(self, dt):
        if not self.enemies:
            return
        layout = self.layout
        flow = self.flow
        ally_map = self.ally_at_map()
        counts = self.enemy_counts()
        red = self.dmg_reduction()
        core_tiles = CORE_TILES[self.vi]

        for e in self.enemies:
            if e['hp'] <= 0:
                continue
            D = ENEMY_DEFS[e['k']]
            e['cd'] -= dt
            rng = D['rng']
            r2 = rng * rng
            # 1) 사거리 안의 아군 (가장 가까운)
            target = None
            bd = r2
            for u in self.units:
                dx = u['x'] - e['x']
                dy = u['y'] - e['y']
                d2 = dx * dx + dy * dy
                if d2 <= bd:
                    bd = d2
                    target = u
            if target is not None:
                if e['cd'] <= 0:
                    e['cd'] = D['cd']
                    self.hit_ally(target, e, D, red)
                    self.emit({'k': 'sh', 'w': D['vis'], 'x0': round(e['x'], 2), 'y0': round(e['y'], 2),
                               'x1': round(target['x'], 2), 'y1': round(target['y'], 2), 'w2': 1, 'ttl': 0.42})
                continue
            tx, ty = int(e['x']), int(e['y'])
            if not (0 <= tx < BW and 0 <= ty < BH):
                # 범위 밖(스폰 직후 등) → 아래로
                e['y'] = min(BH - 1.0, e['y'] + D['spd'] * dt)
                continue
            nxt = flow.get((tx, ty))
            if nxt is None:
                # 코어 타일 위 또는 갈 곳 없음 → 코어 타일이면 코어 공격
                if layout[ty][tx] == 'C':
                    self.hit_core(e, D)
                continue
            nx, ny = nxt
            nch = layout[ny][nx]
            if nch == 'C':
                # 코어 앞 — 코어 타일 중심까지 붙어서 공격
                cx, cy = nx + 0.5, ny + 0.5
                self.step_toward(e, cx, cy, D['spd'], dt, stop_d=0.85)
                if (e['x'] - cx) ** 2 + (e['y'] - cy) ** 2 <= (rng + 0.75) ** 2:
                    if e['cd'] <= 0:
                        e['cd'] = D['cd']
                        self.hit_core(e, D)
                continue
            if (nx, ny) in ally_map:
                # 다음 칸이 아군으로 막힘 — 다가가서 공격 (사거리 안이면 위 1) 에서 이미 처리)
                self.step_toward(e, ally_map[(nx, ny)]['x'], ally_map[(nx, ny)]['y'], D['spd'], dt, stop_d=rng * 0.9)
                continue
            # 줄서기: 다음 칸 정원(TILE_CAP)이 차 있으면 대기
            here = (tx, ty)
            if counts.get((nx, ny), 0) >= TILE_CAP and counts.get(here, 0) > 0 and (tx, ty) != (nx, ny):
                # 이미 그 칸에 들어가려는 게 아니라면 대기
                if not (tx == nx and ty == ny):
                    continue
            self.step_toward(e, nx + 0.5, ny + 0.5, D['spd'], dt, stop_d=0.04)
            # 타일 갱신
            ntx, nty = int(e['x']), int(e['y'])
            if (ntx, nty) != here:
                counts[here] = max(0, counts.get(here, 0) - 1)
                counts[(ntx, nty)] = counts.get((ntx, nty), 0) + 1

    def step_toward(self, e, tx, ty, spd, dt, stop_d=0.05):
        dx = tx - e['x']
        dy = ty - e['y']
        d = math.hypot(dx, dy)
        if d <= stop_d:
            return
        st = spd * dt
        if st >= d - stop_d:
            st = max(0.0, d - stop_d)
        e['x'] += dx / d * st
        e['y'] += dy / d * st

    def hit_ally(self, u, e, D, red):
        dmg = e['atk'] * ENEMY_ALLY_DMG_MUL * (1.0 - red)
        if D.get('splash'):
            for q in self.units:
                if abs(q['x'] - u['x']) <= D['splash'] and abs(q['y'] - u['y']) <= D['splash']:
                    if q is not u:
                        self.damage_ally(q, dmg * 0.5)
        self.damage_ally(u, dmg)

    def damage_ally(self, u, dmg):
        if u['sh'] > 0:
            if u['sh'] >= dmg:
                u['sh'] -= dmg
                return
            dmg -= u['sh']
            u['sh'] = 0
        u['hp'] -= dmg
        if u['hp'] <= 0:
            self.kill_ally(u)

    def kill_ally(self, u):
        try:
            self.units.remove(u)
        except ValueError:
            return
        self.dead.append(dict(k=u['k'], gx=u['gx'], gy=u['gy']))
        self.emit({'k': 'adie', 'x': round(u['x'], 2), 'y': round(u['y'], 2), 'ttl': 0.6})

    def hit_core(self, e, D):
        self.core_hp -= e['atk'] * ENEMY_CORE_DMG_MUL
        if self.core_hp < 0:
            self.core_hp = 0

    # ---- 라운드 돌파 ----------------------------------------------------
    def wave_clear(self):
        self.phase = 'prep'
        g = wave_grant(self.level, self.up['income'])
        self.citizens += g
        self.cleared = max(self.cleared, self.level)
        self.best_stage = max(self.best_stage, self.level)
        # 전사한 병력 복귀
        revived = 0
        for d in self.dead:
            k, gx, gy = d['k'], d['gx'], d['gy']
            if placeable(self.layout, gx, gy) and self.unit_at(gx, gy) is None:
                self.units.append(self.mk_ally(k, gx, gy, full=True))
                revived += 1
            else:
                # 빈 칸 찾기
                placed = False
                for (px, py) in sorted(PLACE_TILES[self.vi], key=lambda p: abs(p[0] - gx) + abs(p[1] - gy)):
                    if self.unit_at(px, py) is None:
                        self.units.append(self.mk_ally(k, px, py, full=True))
                        placed = True
                        break
        self.dead = []
        # 약간 회복(보호막 이상 재생 없음) — 코어는 유지
        self.storms = []
        self.focus = 0
        self.emit({'k': 'clear', 'n': self.level, 'g': g, 'ttl': 1.4})
        # 랭킹 기록
        try:
            if self.board:
                self.board.upsert(self.token, self.nick, self.cleared, self.level, self.kills)
                self.board.record_clear(self.token, self.nick, self.level)
        except Exception:
            pass
        if self.level >= WAVE_MAX:
            self.phase = 'win'
            self.won = True
            self.emit({'k': 'win', 'ttl': 3.0})
            return
        self.level += 1
        self.prep = PREP_NEXT

    # ---- 스냅샷 ---------------------------------------------------------
    def net(self):
        return {
            'i': self.id, 'n': self.nick, 'c': self.color, 'b': self.base,
            'lv': self.level, 'ph': self.phase, 'ci': int(self.citizens + 1e-6), 'cix': round(self.citizens, 1),
            'k': self.kills, 'kr': self.kills_round, 'hp': int(round(self.core_hp)), 'mhp': self.core_max,
            'up': dict(self.up), 'sp': self.speed, 'au': 1 if self.auto_start else 0,
            'st': 1 if self.started else 0, 'ov': 1 if self.over else 0, 'wn': 1 if self.won else 0,
            'bs': min(WAVE_MAX, max(self.best_stage, self.cleared)),
            'tr': round(self.t_round, 1), 'tt': round(self.total_t, 1),
            'un': [[u['id'], u['k'], u['gx'], u['gy'], int(round(u['hp'])), u['mhp'], int(round(u['sh'])), u['msh'], u['kills']] for u in self.units],
            'en': [[e['id'], e['k'], round(e['x'], 2), round(e['y'], 2), int(round(e['hp'])), e['mhp'], int(round(e['sh'])), e['msh']] for e in self.enemies],
            'stm': [[round(s['x'], 2), round(s['y'], 2), s['r'], round(max(0.0, s['ttl']), 2)] for s in self.storms],
            'q': len(self.queue), 'wt': self.wave_total, 'wk': self.wave_killed,
            'foc': self.focus,
        }


# ---------------------------------------------------------------------------
# Game — 세션·랭킹·채팅·관전 관리
# ---------------------------------------------------------------------------
class Game:
    def __init__(self, board_path=None):
        self.lock = threading.RLock()
        self.sessions = {}
        self.tokens = {}
        self.conns = {}
        self.board = Board(board_path or os.path.join(BASE_IN, 'ipgumakgi.db'))
        self.ann = []
        self.ann_seq = 0
        self.running = True
        self.time = 0.0
        self.chat = []
        self.chat_seq = 0

    def emit_ann(self, nick, stage, kind="clear"):
        self.ann_seq += 1
        if kind == "final":
            msg = f"🏆 {nick}님이 최종 라운드({WAVE_MAX}) 클리어!"
        elif kind == "spectate":
            msg = nick
        else:
            msg = f"{nick}님이 Round {stage} 돌파!"
        self.ann.append({"i": self.ann_seq, "n": nick, "s": stage, "t": time.time(), "msg": msg, "kind": kind})
        if len(self.ann) > 40:
            del self.ann[:20]

    def join(self, nick, race, color, token, conn=None, resume=None, best=0):
        with self.lock:
            sid = self.tokens.get(token)
            s = self.sessions.get(sid) if sid else None
            if s:
                s.last_seen = time.time()
                s.conn = conn
                if nick:
                    s.nick = nick[:12]
                if best:
                    s.best_stage = max(s.best_stage, intv(best, 0, WAVE_MAX, 0))
                return s, "resume"
            # race 필드로 기지 번호(1~6)를 받는다 (구 인터페이스 호환)
            base = intv(race, 1, 6, 1) if str(race).strip().isdigit() else intv(color, 0, 5, 0) + 1
            s = Session(uuid.uuid4().hex[:8], nick, base, token, self.board)
            s.conn = conn
            s.best_stage = max(intv(best, 0, WAVE_MAX, 0), self.board.best_of(token))
            self.sessions[s.id] = s
            self.tokens[token] = s.id
            if resume:
                norm = normalize_save(resume)
                if norm:
                    s.base = norm['base']
                    s.vi = (s.base - 1) % len(LAYOUTS)
                    s.color = (s.base - 1) % 6
                    s.load_save(norm)
                    s.started = True
                    s.prep = PREP_NEXT
                    s.emit({"k": "restore", "n": s.level, "ttl": 1.0})
            return s, "new"

    def session_of(self, token):
        sid = self.tokens.get(token)
        return self.sessions.get(sid) if sid else None

    def new_run(self, s, level=1, save=None):
        with self.lock:
            if save:
                s.load_save(save)
                s.started = True
                s.prep = PREP_NEXT
                s.emit({"k": "restore", "n": s.level, "ttl": 1.0})
            else:
                keep_best = max(s.best_stage, s.cleared)
                keep_base = s.base
                s.reset(level)
                s.base = keep_base
                s.vi = (keep_base - 1) % len(LAYOUTS)
                s.best_stage = keep_best
                s.started = True
                s.emit({"k": "sys", "m": f"Level {s.level} 시작 — 시민을 모아 유닛을 고르세요", "ttl": 1.2})
            self.board.upsert(s.token, s.nick, max(s.best_stage, s.cleared), s.level, s.kills)

    def cmd(self, s, msg):
        t = msg.get("t")
        with self.lock:
            s.last_seen = time.time()
            if t == "ping":
                return None
            if t == "spectate":
                wid = msg.get("id")
                if not wid:
                    s.watch_id = None
                    s.watch_nick = None
                    return None
                tgt = self.sessions.get(str(wid))
                if tgt is None and msg.get("nick"):
                    for q in self.sessions.values():
                        if q.nick == str(msg.get("nick")):
                            tgt = q
                            break
                if tgt is None or tgt.id == s.id:
                    return "관전할 수 없는 플레이어입니다"
                s.watch_id = tgt.id
                s.watch_nick = tgt.nick
                return None
            if t == "chat":
                raw = msg.get("m")
                text = ("" if raw is None else str(raw)).replace("\x00", "").strip()[:120]
                if text:
                    self.chat_seq += 1
                    self.chat.append({"i": self.chat_seq, "s": s.id, "n": s.nick, "c": s.color,
                                      "m": text, "t": round(time.time(), 1)})
                    if len(self.chat) > 60:
                        del self.chat[:-60]
                return None
            if s.watch_id:
                return "관전 중에는 조작할 수 없습니다 — 내 기지로 돌아가세요"
            # ---- 테스트 전용 (IPG_DEBUG=1)
            if t == "grant" and os.environ.get("IPG_DEBUG") == "1":
                s.citizens += num(msg.get("c", 0), 0, 99999, 0)
                return None
            if t == "debug_level" and os.environ.get("IPG_DEBUG") == "1":
                n = intv(msg.get("n"), 1, WAVE_MAX, 1)
                keep_best = max(s.best_stage, s.cleared)
                keep_base = s.base
                keep_ci = s.citizens
                keep_up = dict(s.up)
                s.reset(n)
                s.base = keep_base
                s.vi = (keep_base - 1) % len(LAYOUTS)
                s.best_stage = keep_best
                s.citizens = keep_ci
                s.up = keep_up
                s.started = True
                s.prep = PREP_NEXT
                return None
            if t == "new":
                self.new_run(s, intv(msg.get("lv"), 1, WAVE_MAX, 1))
                return None
            if t == "restore":
                norm = normalize_save(msg.get("save"))
                if not norm:
                    return "저장 데이터를 읽을 수 없습니다"
                s.base = norm['base']
                s.vi = (s.base - 1) % len(LAYOUTS)
                self.new_run(s, norm['lv'], norm)
                return None
            if t == "base":
                b = intv(msg.get("b"), 1, 6, 1)
                if s.started and (s.units or s.level > 1 or s.kills > 0):
                    return "게임 중에는 기지를 바꿀 수 없습니다"
                s.base = b
                s.vi = (b - 1) % len(LAYOUTS)
                s.color = (b - 1) % 6
                return None
            if t == "giveup":
                if s.started and not s.over and not s.won:
                    s.phase = 'over'
                    s.over = True
                    s.emit({"k": "lose", "ttl": 3.0})
                return None
            if not s.started:
                self.new_run(s, 1)
            if s.over:
                return "게임이 끝났습니다 — 다시 시작하세요"
            if s.won:
                return "이미 최종 라운드를 클리어했습니다 — 다시 시작하세요"
            if t == "buy":
                return s.buy(str(msg.get("k")), intv(msg.get("x"), -1, BW - 1, -1), intv(msg.get("y"), -1, BH - 1, -1))
            if t == "move":
                ids = msg.get("ids")
                if not isinstance(ids, list) or not ids:
                    raw = intv(msg.get("id", -1), 0, 99999, -1)
                    ids = [raw]
                ids = [intv(i, 0, 999999, 0) for i in ids if intv(i, 0, 999999, 0) > 0]
                return s.move(ids, intv(msg.get("x"), -1, BW - 1, -1), intv(msg.get("y"), -1, BH - 1, -1))
            if t == "focus" or t == "attack":
                s.focus = intv(msg.get("eid", msg.get("mid", 0)), 0, 10 ** 9, 0)
                return None
            if t == "sell":
                return s.sell(intv(msg.get("id", -1), 1, 10 ** 9, -1))
            if t == "start":
                return s.begin_wave()
            if t == "auto":
                s.auto_start = bool(msg.get("on"))
                if s.auto_start and s.phase == 'prep':
                    s.prep = PREP_NEXT
                return None
            if t == "up":
                return s.upgrade(str(msg.get("kind")))
            if t == "speed":
                v = intv(msg.get("v"), 1, 3, 1)
                s.speed = v
                return None
        return "알 수 없는 명령"

    def leaderboard(self, n=10, me=None):
        rows = self.board.top(n * 3)
        merged = []
        with self.lock:
            for s in self.sessions.values():
                best = min(WAVE_MAX, max(s.best_stage, s.cleared))
                if best > 0:
                    merged.append(dict(n=s.nick, b=best, s=max(1, min(WAVE_MAX, s.level)), k=s.kills,
                                       live=True, me=(s.token == me)))
        for r in rows:
            match = None
            for c in merged:
                if c["n"] == r["n"]:
                    match = c
                    break
            rb = min(WAVE_MAX, int(r["b"]))
            if match:
                match["b"] = max(match["b"], rb)
            else:
                merged.append(dict(n=r["n"], b=rb, s=max(1, min(WAVE_MAX, r["s"])), k=r["k"], live=False, me=False))
        merged.sort(key=lambda q: (-q["b"], -q["s"], -q["k"]))
        out = merged[:n]
        for i, q in enumerate(out):
            q["r"] = i + 1
        return out

    def online_list(self, me=None, maxn=12, timeout=45.0):
        now = time.time()
        rows = []
        for sess in self.sessions.values():
            if now - sess.last_seen > timeout:
                continue
            rows.append(dict(id=sess.id, n=sess.nick, s=max(1, min(WAVE_MAX, sess.level)),
                             b=min(WAVE_MAX, max(sess.best_stage, sess.cleared)),
                             on=1 if sess.started else 0, al=0 if sess.over else 1,
                             ov=1 if sess.over else 0, wn=1 if sess.won else 0,
                             base=sess.base,
                             me=1 if (me and sess.token == me) else 0,
                             t=round(now - sess.last_seen, 1)))
        rows.sort(key=lambda q: (-q["on"], -q["s"], q["n"]))
        return rows[:maxn]

    def _zone_snapshot(self, s):
        w = WAVES[min(WAVE_MAX, s.level) - 1]
        nx = None
        if s.phase == 'prep' and not s.over and not s.won:
            nx = {'n': s.level, 'name': w['name'], 'total': wave_total(s.level), 'boss': 1 if w.get('boss') else 0,
                  'grant': wave_grant(s.level, s.up['income'])}
        return {
            "t": "s",
            "ph": "over" if s.over else ("play" if s.started else "lobby"),
            "me": s.id,
            "p": s.net(),
            "vi": s.vi,
            "lay": LAYOUT_STRS[s.vi],
            "base": s.base,
            "prep": round(max(0.0, s.prep), 1) if (s.phase == 'prep' and s.auto_start) else 0,
            "nx": nx,
            "ev": s.events[-70:],
            "evs": s.ev_seq,
            "ann": self.ann[-8:],
            "lb": self.leaderboard(10, s.token),
            "online": self.online_list(s.token),
            "ch": [[c["i"], c["s"], c["n"], c["c"], c["m"], c["t"]] for c in self.chat[-40:]],
            "chs": self.chat_seq,
            "sm": WAVE_MAX,
            "tm": round(self.time, 1),
            "wv": [{'n': WW['name'], 'g': [[k, c] for (k, c, _g, _d) in WW['g']], 'boss': 1 if WW.get('boss') else 0} for WW in WAVES],
        }

    def snapshot(self, s):
        with self.lock:
            snap = self._zone_snapshot(s)
            if getattr(s, "watch_id", None):
                tgt = self.sessions.get(s.watch_id)
                if tgt is not None:
                    sp = self._zone_snapshot(tgt)
                    sp["t"] = "spec"
                    sp["watch"] = {"id": tgt.id, "n": tgt.nick}
                    for k in ("ann", "lb", "online", "ch", "chs", "lay", "nx", "wv"):
                        sp.pop(k, None)
                    sp["lay"] = LAYOUT_STRS[tgt.vi]
                    snap["spec"] = sp
                else:
                    snap["specGone"] = 1
            snap["watch"] = s.watch_id
            return snap

    def compact_tick(self, dt):
        with self.lock:
            self.time += dt
            for s in list(self.sessions.values()):
                if getattr(s, "watch_id", None):
                    continue
                try:
                    s.tick(dt)
                except Exception as e:  # pragma: no cover
                    print("session tick error", e)


GAME = Game()


def run_loop():
    last = time.time()
    while GAME.running:
        now = time.time()
        dt = min(0.1, now - last)
        last = now
        try:
            GAME.compact_tick(dt)
        except Exception as e:  # pragma: no cover
            print("sim error", e)
        time.sleep(TICK)


def start_thread():
    th = threading.Thread(target=run_loop, daemon=True)
    th.start()
    return th
