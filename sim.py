"""
🛡️ 골라서 개인입구막기 — 서버 권위 시뮬레이션
   (원작 언덕 지형 · 자유 연속 좌표 RTS 컨트롤 + 라운드 타이머 생존)

원작 유즈맵 「골라서 개인입구막기」 / 「개인 입구 방어하기(개언막)」 구도를 따른다.
  · 위쪽·왼쪽 = 넓은 흙 언덕(적 스폰·행군 구역)
  · 중앙       = 거친 바위 언덕 절벽(통행 불가) — 적은 이 절벽을 끼고 돌아 내려온다
  · 오른쪽·아래 = 바위 절벽을 감싸는 L자형 보라색 우주 플랫폼 입구/방어선(바깥은 우주)
      · 플랫폼 위쪽 끝(열 26~28, 행 6~9)이 3칸 폭 '입구' — 여기가 승부처
      · 플랫폼 왼쪽 끝(열 12~15, 행 19~21)에 아군 본부(코어, HP 1000)
  · 유닛은 격자에 고정되지 않고 자유 좌표로 이동한다. 상점 카드를 누르면 배치 대기 모드가 되어
    원하는 보라색 플랫폼 좌표를 클릭/탭하면 시민을 내고 그 자리에 직접 소환된다
    (buy/build 명령에 (key, x, y) 좌표를 싣는다 — 좌표가 없으면 기존 소환 지점 폴백).
    건물(수정 파일런·벙커)도 같은 방식으로 원하는 위치에 고정 건설한다.
    드래그/우클릭 이동·홀드(H)로 몸으로 입구를 막는다.
  · 판매는 정비(prep) 시간에는 시민 100% 전액 환불, 웨이브 진행 중에는 상점가 60% 환급.
  · 하이 템플러는 에너지(0~250)로 사이오닉 스톰(75)을 직접(T+바닥) 또는 자동으로 시전,
    메딕은 사거리 내 부상한 아군을 지속 치료한다.
  · 시즈 탱크는 시즈 모드(G)로 전환할 수 있다: 이동 불가 · 사거리 10.5 · 고위력 광역 폭발(2.2) · 최소 사거리 1.5.
  · 각 라운드는 제한 시간(타이머)이 있고, 시간 종료까지 버텨내거나 적을 전멸시키면 돌파.

좌표계: 타일 단위의 연속 실수 좌표 (x, y). 타일 (tx, ty) = [tx, tx+1) × [ty, ty+1).
"""
import heapq
import math
import os
import random
import sqlite3
import threading
import time
import uuid

TILE = 32
BW, BH = 32, 24
WAVE_MAX = 20
TICK = 1.0 / 30
BASE_IN = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# 지형 (32×24) — 원작 스크린샷 구도
#   '#' 우주(통행 불가)      'G' 흙 언덕(통행 가능)     'P' 보라 우주 플랫폼(통행 가능)
#   'R' 바위 절벽(통행 불가) 'C' 아군 본부(코어 — 적의 공격 목표)
#
#   행 0~5   : 가로 전체(열 0~28) 흙 언덕 — 적 스폰 구역
#   행 6~9   : 열 0~10 흙 / 열 11~25 바위 절벽 / 열 26~28 보라 플랫폼 '입구'(3칸 폭)
#   행 10~16 : 열 0~10 흙 / 열 11~21 바위 절벽 / 열 22~28 보라 플랫폼
#   행 17~21 : 열 0~10 바위 / 열 11~28 보라 플랫폼(아래쪽 L 다리)
#   행 22~23 : 우주
#   열 29~31 : 우주
# ---------------------------------------------------------------------------
def make_layout():
    g = [['#'] * BW for _ in range(BH)]
    # 위쪽 흙 언덕 (행 0~5, 열 0~28)
    for y in range(0, 6):
        for x in range(0, 29):
            g[y][x] = 'G'
    # 행 6~9 : 왼쪽 흙 | 중앙 바위 절벽(+어깨) | 입구 3칸 플랫폼
    for y in range(6, 10):
        for x in range(0, 11):
            g[y][x] = 'G'
        for x in range(11, 26):
            g[y][x] = 'R'
        for x in range(26, 29):
            g[y][x] = 'P'
    # 행 10~16 : 왼쪽 흙 | 중앙 바위 절벽 | 오른쪽 세로 플랫폼
    for y in range(10, 17):
        for x in range(0, 11):
            g[y][x] = 'G'
        for x in range(11, 22):
            g[y][x] = 'R'
        for x in range(22, 29):
            g[y][x] = 'P'
    # 행 17~21 : 왼쪽 바위 | 아래쪽 가로 플랫폼
    for y in range(17, 22):
        for x in range(0, 11):
            g[y][x] = 'R'
        for x in range(11, 29):
            g[y][x] = 'P'
    # 본부(코어) 4×3 — 아래쪽 플랫폼 왼쪽 끝 (열 12~15, 행 19~21)
    for y in range(19, 22):
        for x in range(12, 16):
            g[y][x] = 'C'
    return [''.join(r) for r in g]


LAYOUT = make_layout()
LAYOUTS = [LAYOUT, LAYOUT, LAYOUT]          # 원작처럼 모든 기지가 같은 언덕 지형
LAYOUT_STRS = ['/'.join(L) for L in LAYOUTS]

CORE_RECT = (12.0, 19.0, 16.0, 22.0)        # 코어 AABB (타일 단위)
SUMMON = (25.0, 12.0)                       # 아군 소환 지점(플랫폼 세로 구간 위쪽)
SUMMON_R = 2.2


def walkable(layout, x, y):
    return 0 <= x < BW and 0 <= y < BH and layout[y][x] in 'GPC'


def ally_walkable(layout, x, y):
    return 0 <= x < BW and 0 <= y < BH and layout[y][x] in 'GP'


def placeable(layout, x, y):
    """아군이 설 수 있는 칸 (호환용 — 흙·플랫폼)."""
    return ally_walkable(layout, x, y)


def placeable_tile(layout, x, y):
    """직접 배치 가능 구역 — 보라 우주 플랫폼('P') 타일 위인지."""
    tx, ty = int(math.floor(x)), int(math.floor(y))
    return 0 <= tx < BW and 0 <= ty < BH and layout[ty][tx] == 'P'


DIRS8 = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]


def build_flow(layout):
    """코어('C') 로부터 8방향 다익스트라 — 모든 통행 타일의 '다음에 갈 타일'과 코어까지 거리."""
    flow, dist = {}, {}
    h = []
    for y in range(BH):
        for x in range(BW):
            if layout[y][x] == 'C':
                dist[(x, y)] = 0.0
                heapq.heappush(h, (0.0, x, y))
    while h:
        d, x, y = heapq.heappop(h)
        if d > dist.get((x, y), 1e9) + 1e-9:
            continue
        for dx, dy, c in DIRS8:
            nx, ny = x + dx, y + dy
            if not walkable(layout, nx, ny):
                continue
            if dx and dy and (not walkable(layout, x + dx, y) or not walkable(layout, x, y + dy)):
                continue                     # 모서리 끼어들기 금지
            nd = d + c
            if nd < dist.get((nx, ny), 1e9):
                dist[(nx, ny)] = nd
                flow[(nx, ny)] = (x, y)
                heapq.heappush(h, (nd, nx, ny))
    return flow, dist


FLOWS, DISTS = [], []
for _L in LAYOUTS:
    _f, _d = build_flow(_L)
    FLOWS.append(_f)
    DISTS.append(_d)

CORE_TILES = [[(x, y) for y in range(BH) for x in range(BW) if L[y][x] == 'C'] for L in LAYOUTS]

# 적 스폰 지점 — 위쪽 흙 언덕 가장자리 + 왼쪽 흙 언덕 위쪽
SPAWN_POINTS = ([(x, 0.45) for x in (3.5, 6.5, 9.5, 12.5, 15.5, 18.5, 21.5, 24.5, 26.5)]
                + [(0.45, y) for y in (2.5, 5.5, 8.5)])

BASE_HP = 1000

# ---------------------------------------------------------------------------
# 아군 유닛 · 건물 (상점 — 골라서 소환)
#   tier 1 = 처음부터 / tier 2 = Level 3 / tier 3 = Level 6 부터 해금
#   spd = 이동 속도(타일/초) · rad = 충돌 반지름(타일)
# ---------------------------------------------------------------------------
ALLY_DEFS = {
    # ---- Tier 1
    'marine':    dict(name='마린', cost=1, tier=1, hp=40, sh=0, dmg=7, cd=0.6, rng=4.5, kind='single', vis='bullet', spr='marine', sc=0.95, spd=1.9, rad=0.30,
                      desc='값싼 원거리 딜러 — 앞줄 질럿 뒤에서 사격 (단독 탱킹은 버거움)'),
    'zealot':    dict(name='질럿', cost=1, tier=1, hp=125, sh=85, dmg=14, cd=0.85, rng=1.25, kind='single', vis='melee', spr='zealot', sc=1.05, spd=2.3, rad=0.34,
                      desc='앞줄 근접 탱커 — 몸으로 입구를 막는다 (홀드 H)'),
    'firebat':   dict(name='파이어뱃', cost=2, tier=1, hp=60, sh=0, dmg=11, cd=0.5, rng=2.4, kind='flame', splash=2.4, vis='flame', spr='firebat', sc=1.0, spd=2.1, rad=0.32,
                      desc='화염 방사 광역 — 좁은 입구의 물량 학살'),
    'hydralisk': dict(name='히드라', cost=2, tier=1, hp=70, sh=0, dmg=11, cd=0.6, rng=5.5, kind='single', vis='spine', spr='hydralisk', sc=1.05, spd=2.0, rad=0.34,
                      desc='중거리 원거리 딜러'),
    'vulture':   dict(name='벌쳐', cost=2, tier=1, hp=55, sh=0, dmg=15, cd=0.6, rng=5.0, kind='single', vis='bullet', spr='vulture', sc=1.05, spd=3.0, rad=0.36,
                      desc='기동력 좋은 경차량 사격'),
    'pylon':     dict(name='수정 파일런', cost=2, tier=1, hp=280, sh=0, dmg=0, cd=1.0, rng=0, kind='wall', vis='', spr='bld_pylon', sc=2.3, spd=0.0, rad=0.46, bld=True,
                      desc='공격 없음 · 단단한 길막 건물 (지정 위치에 고정)'),
    # ---- Tier 2 (Level 3 해금)
    'dragoon':   dict(name='드라군', cost=3, tier=2, hp=110, sh=80, dmg=21, cd=0.9, rng=5.5, kind='single', vis='beam', spr='dragoon', sc=1.1, spd=1.9, rad=0.36,
                      desc='단단한 원거리 주력'),
    'goliath':   dict(name='골리앗', cost=3, tier=2, hp=125, sh=0, dmg=15, cd=0.45, rng=6.0, kind='single', vis='shell', spr='goliath', sc=1.15, spd=1.8, rad=0.38,
                      desc='고연사 기계 보병'),
    'medic':     dict(name='메딕', cost=2, tier=2, hp=60, sh=0, dmg=0, cd=1.0, rng=4.2, kind='heal', heal=16.0, vis='heal', spr='medic', sc=1.0, spd=2.1, rad=0.30,
                      desc='치료 지원 — 사거리 내 부상한 아군을 지속 회복'),
    'hightemplar': dict(name='하이 템플러', cost=4, tier=2, hp=60, sh=60, dmg=0, cd=0.8, rng=8.0, kind='storm', vis='storm', spr='hightemplar', sc=1.05, spd=1.7, rad=0.32,
                        storm_dmg=30, storm_r=2.0, storm_dur=3.0, storm_cost=75, cast_rng=8.0, men=250, regen=5.0,
                        desc='사이오닉 스톰 — T+바닥 직접 시전 / 자동 스톰 (에너지 75)'),
    'lurker':    dict(name='러커', cost=4, tier=2, hp=110, sh=0, dmg=22, cd=1.3, rng=6.0, kind='line', vis='spine', spr='lurker', sc=1.15, spd=1.5, rad=0.38,
                      desc='관통 가시 — 일직선 위 적들을 꿰뚫는다'),
    'reaver':    dict(name='리버', cost=4, tier=2, hp=125, sh=80, dmg=44, cd=2.2, rng=6.5, kind='splash', splash=1.7, vis='shell', spr='reaver', sc=1.2, spd=1.2, rad=0.42,
                      desc='스카라브 포격 — 넓은 범위 폭발'),
    'tank':      dict(name='시즈 탱크', cost=5, tier=2, hp=140, sh=0, dmg=30, cd=0.85, rng=5.8, kind='single', vis='shell', spr='siegetank', sc=1.25, spd=1.2, rad=0.42,
                      siege_dmg=95, siege_cd=2.4, siege_rng=10.5, siege_splash=2.2, siege_min=1.5,
                      desc='일반: 기동 단일 포격(사거리 5.8) · 시즈 모드(G): 이동 불가 · 사거리 10.5 · 고위력 광역(반경 2.2)'),
    'ghost':     dict(name='고스트', cost=4, tier=2, hp=70, sh=0, dmg=42, cd=1.3, rng=7.5, kind='single', vis='beam', spr='ghost', sc=1.05, spd=1.9, rad=0.30,
                      desc='장거리 저격 — 단일 고피해'),
    'bunker':    dict(name='벙커', cost=3, tier=2, hp=420, sh=0, dmg=10, cd=0.5, rng=5.0, kind='single', vis='bullet', spr='bld_armory', sc=2.1, spd=0.0, rad=0.46, bld=True,
                      desc='지정 위치에 고정되어 막으면서 사격하는 방어 건물'),
    # ---- Tier 3 (Level 6 해금)
    'archon':    dict(name='아콘', cost=6, tier=3, hp=200, sh=150, dmg=30, cd=1.05, rng=4.5, kind='splash', splash=1.5, vis='bolt', spr='archon', sc=1.2, spd=2.0, rad=0.40,
                      desc='광역 사이오닉 폭발'),
    'darktemplar': dict(name='다크 템플러', cost=5, tier=3, hp=90, sh=80, dmg=46, cd=0.9, rng=1.25, kind='single', vis='melee', spr='darktemplar', sc=1.05, spd=2.6, rad=0.32,
                        desc='초고화력 근접 암살자'),
    'ultralisk': dict(name='울트라리스크', cost=6, tier=3, hp=430, sh=0, dmg=34, cd=0.9, rng=1.35, kind='splash', splash=1.1, vis='melee', spr='ultralisk', sc=1.2, spd=2.2, rad=0.46,
                      desc='거대 근접 탱커 — 한 몸으로 입구를 막는 베기 광역'),
    'mutalisk':  dict(name='뮤탈리스크', cost=6, tier=3, hp=110, sh=0, dmg=15, cd=0.6, rng=6.0, kind='bounce', vis='bolt', spr='mutalisk', sc=1.05, spd=3.2, rad=0.34,
                      desc='3연속 튕기는 공격'),
    'guardian':  dict(name='가디언', cost=7, tier=3, hp=175, sh=0, dmg=38, cd=1.8, rng=9.0, kind='splash', splash=1.2, vis='shell', spr='guardian', sc=1.2, spd=1.4, rad=0.42,
                      desc='초장거리 폭격 비행체'),
    'kerrigan':  dict(name='사라 케리건', cost=7, tier=3, hp=260, sh=150, dmg=42, cd=0.7, rng=5.5, kind='splash', splash=1.0, vis='bolt', spr='kerrigan', sc=1.15, spd=2.4, rad=0.36,
                      desc='영웅 — 강력한 광역 사이오닉'),
    'rayner':    dict(name='짐 레이너', cost=8, tier=3, hp=320, sh=100, dmg=30, cd=0.45, rng=7.0, kind='single', vis='bullet', spr='rayner', sc=1.2, spd=2.2, rad=0.34,
                      desc='영웅 — 장거리 고연사'),
    'battlecruiser': dict(name='배틀크루저', cost=9, tier=3, hp=440, sh=200, dmg=34, cd=0.5, rng=7.5, kind='splash', splash=0.9, vis='beam', spr='battlecruiser', sc=1.3, spd=1.5, rad=0.48,
                          desc='최종 테란 함선 — 맷집·화력 모두 최상'),
}

# ---------------------------------------------------------------------------
# 적 유닛
# ---------------------------------------------------------------------------
ENEMY_DEFS = {
    'broodling':  dict(name='공생충', hp=30, sh=0, atk=6, cd=0.55, rng=1.15, spd=3.5, gold=0.05, spr='zergling', sc=0.72, rad=0.22, anim=True, vis='melee'),
    'zergling':   dict(name='저글링', hp=36, sh=0, atk=6, cd=0.65, rng=1.15, spd=3.2, gold=0.05, spr='zergling', sc=0.86, rad=0.26, anim=True, vis='melee'),
    'hydralisk':  dict(name='히드라', hp=65, sh=0, atk=9, cd=0.9, rng=3.0, spd=1.8, gold=0.10, spr='hydralisk', sc=0.95, rad=0.28, anim=False, vis='spine'),
    'marine':     dict(name='해병', hp=45, sh=0, atk=7, cd=0.6, rng=3.0, spd=2.1, gold=0.07, spr='marine', sc=0.9, rad=0.26, anim=False, vis='bullet'),
    'firebat':    dict(name='화염방사병', hp=70, sh=0, atk=9, cd=0.7, rng=2.0, spd=2.0, gold=0.10, spr='firebat', sc=0.95, rad=0.28, anim=False, vis='flame'),
    'vulture':    dict(name='벌쳐', hp=55, sh=0, atk=10, cd=0.65, rng=3.0, spd=2.9, gold=0.10, spr='vulture', sc=1.0, rad=0.30, anim=False, vis='bullet'),
    'zealot':     dict(name='질럿', hp=90, sh=50, atk=14, cd=0.85, rng=1.2, spd=2.2, gold=0.14, spr='zealot', sc=1.0, rad=0.30, anim=False, vis='melee'),
    'dragoon':    dict(name='드라군', hp=95, sh=60, atk=18, cd=1.1, rng=3.4, spd=1.8, gold=0.18, spr='dragoon', sc=1.05, rad=0.32, anim=False, vis='beam'),
    'goliath':    dict(name='골리앗', hp=110, sh=0, atk=15, cd=0.7, rng=3.6, spd=1.8, gold=0.18, spr='goliath', sc=1.05, rad=0.32, anim=True, vis='shell'),
    'tank':       dict(name='시즈탱크', hp=140, sh=0, atk=34, cd=1.9, rng=4.2, spd=1.3, gold=0.30, spr='siegetank', sc=1.1, rad=0.36, anim=False, vis='shell', splash=1.1),
    'ghost':      dict(name='고스트', hp=70, sh=0, atk=22, cd=1.15, rng=4.0, spd=1.9, gold=0.22, spr='ghost', sc=0.95, rad=0.26, anim=False, vis='beam'),
    'lurker':     dict(name='러커', hp=120, sh=0, atk=20, cd=1.3, rng=3.2, spd=1.5, gold=0.25, spr='lurker', sc=1.05, rad=0.34, anim=False, vis='spine'),
    'reaver':     dict(name='리버', hp=140, sh=0, atk=40, cd=2.1, rng=3.8, spd=1.2, gold=0.35, spr='reaver', sc=1.1, rad=0.38, anim=False, vis='shell', splash=1.4),
    'mutalisk':   dict(name='뮤탈리스크', hp=85, sh=0, atk=13, cd=0.8, rng=3.0, spd=3.0, gold=0.16, spr='mutalisk', sc=1.0, rad=0.30, anim=False, vis='bolt'),
    'guardian':   dict(name='가디언', hp=170, sh=0, atk=34, cd=1.9, rng=4.2, spd=1.2, gold=0.35, spr='guardian', sc=1.05, rad=0.38, anim=False, vis='shell', splash=1.1),
    'scourge':    dict(name='스커지', hp=24, sh=0, atk=26, cd=1.0, rng=1.2, spd=3.6, gold=0.08, spr='scourge', sc=0.85, rad=0.24, anim=False, vis='melee'),
    'darktemplar': dict(name='다크 템플러', hp=80, sh=60, atk=28, cd=1.0, rng=1.2, spd=2.5, gold=0.25, spr='darktemplar', sc=1.0, rad=0.30, anim=True, vis='melee'),
    'archon':     dict(name='아콘', hp=180, sh=100, atk=22, cd=0.95, rng=3.0, spd=1.8, gold=0.40, spr='archon', sc=1.1, rad=0.36, anim=False, vis='bolt', splash=0.9),
    'ultralisk':  dict(name='울트라리스크', hp=380, sh=0, atk=30, cd=1.0, rng=1.25, spd=1.9, gold=0.60, spr='ultralisk', sc=1.15, rad=0.42, anim=True, vis='melee'),
    'battlecruiser': dict(name='배틀크루저', hp=520, sh=0, atk=26, cd=0.8, rng=3.6, spd=1.2, gold=1.20, spr='battlecruiser', sc=1.2, rad=0.46, anim=False, vis='beam'),
    'torrasque':  dict(name='토라스크', hp=800, sh=0, atk=42, cd=1.0, rng=1.3, spd=1.8, gold=2.0, spr='torrasque', sc=1.3, rad=0.48, anim=True, vis='melee', boss=True),
    'kerrigan':   dict(name='사라 케리건', hp=1200, sh=0, atk=46, cd=0.85, rng=3.2, spd=1.9, gold=3.0, spr='kerrigan', sc=1.2, rad=0.42, anim=False, vis='bolt', boss=True, splash=1.0),
    'rayner':     dict(name='짐 레이너', hp=2400, sh=0, atk=55, cd=0.75, rng=3.8, spd=1.7, gold=5.0, spr='rayner', sc=1.3, rad=0.44, anim=False, vis='bullet', boss=True),
}

# 라운드 구성 — 그룹 (적 key, 마릿수, 버스트 간격(초), 시작 지연(초), [한 버스트 마릿수])
#   · 5번째 값 burst = 한 번에 몰려서 스폰되는 마릿수(기본 1) — 1~2기씩 찔끔 내려오지 않고 떼거지로 쏟아진다.
#   · limit = 라운드 제한 시간(초)
# 불지옥 밸런스: R1·R2부터 무더기로 몰려와 마린 4기 같은 얇은 화력은 순식간에 휩쓸린다.
WAVES = [
    dict(name='저글링 물량',      limit=40, g=[('zergling', 36, 1.5, 0, 12)]),
    dict(name='공생충 습격',      limit=40, g=[('broodling', 44, 1.3, 0, 11)]),
    dict(name='저글링·히드라',    limit=45, g=[('zergling', 22, 0.46, 0), ('hydralisk', 10, 0.85, 5)]),
    dict(name='질럿 돌격대',      limit=45, g=[('zealot', 14, 0.90, 0)]),
    dict(name='해병·화염방사',    limit=50, g=[('marine', 16, 0.55, 0), ('firebat', 12, 0.80, 4)]),
    dict(name='벌쳐 기습',        limit=50, g=[('vulture', 16, 0.65, 0), ('marine', 14, 0.55, 5)]),
    dict(name='히드라 사격대',    limit=55, g=[('hydralisk', 28, 0.50, 0)]),
    dict(name='드라군·질럿',      limit=55, g=[('dragoon', 16, 0.80, 0), ('zealot', 20, 0.75, 5)]),
    dict(name='골리앗·탱크',      limit=60, g=[('goliath', 20, 0.80, 0), ('tank', 11, 1.80, 6)]),
    dict(name='BOSS 토라스크',    limit=70, g=[('torrasque', 2, 4.0, 0), ('zergling', 36, 1.6, 3, 9)], boss=True),
    dict(name='저글링·러커',      limit=60, g=[('zergling', 56, 1.3, 0, 7), ('lurker', 11, 1.35, 8)]),
    dict(name='고스트 저격대',    limit=65, g=[('ghost', 20, 0.90, 0), ('marine', 30, 0.48, 3)]),
    dict(name='뮤탈·가디언',      limit=65, g=[('mutalisk', 24, 0.65, 0), ('guardian', 11, 1.70, 7)]),
    dict(name='다크 템플러',      limit=70, g=[('darktemplar', 20, 0.90, 0), ('zealot', 20, 0.75, 5)]),
    dict(name='아콘·드라군',      limit=75, g=[('archon', 12, 1.35, 0), ('dragoon', 18, 0.75, 5)]),
    dict(name='리버·스커지',      limit=75, g=[('reaver', 12, 1.70, 0), ('scourge', 38, 0.38, 4)]),
    dict(name='울트라·저글링',    limit=80, g=[('ultralisk', 13, 1.50, 0), ('zergling', 48, 1.3, 4, 8)]),
    dict(name='배틀크루저 함대',  limit=85, g=[('battlecruiser', 11, 1.80, 0), ('goliath', 18, 0.80, 5)]),
    dict(name='BOSS 사라 케리건', limit=95, g=[('kerrigan', 1, 5.0, 0), ('hydralisk', 28, 0.52, 3), ('ultralisk', 7, 2.1, 12)], boss=True),
    dict(name='FINAL 짐 레이너',  limit=100, g=[('rayner', 1, 6.0, 0), ('marine', 28, 0.46, 4), ('firebat', 18, 0.70, 8), ('battlecruiser', 6, 2.6, 14)], boss=True),
]


def wave_groups(n):
    """웨이브 그룹을 (key, count, gap, delay, burst) 로 정규화 (4요소 그룹은 burst=1)."""
    out = []
    for g in WAVES[n - 1]['g']:
        if len(g) >= 5:
            out.append((g[0], int(g[1]), float(g[2]), float(g[3]), max(1, int(g[4]))))
        else:
            out.append((g[0], int(g[1]), float(g[2]), float(g[3]), 1))
    return out


def wave_hp_mul(n):
    """라운드 체력 배율 (1 라운드 = ×1.0 · 20라운드 = ×16.35)."""
    k = max(0, n - 1)
    return 1.0 + 0.20 * k + 0.032 * k * k


def wave_atk_mul(n):
    """라운드 공격력 배율 (20라운드 = ×3.09)."""
    return 1.0 + 0.11 * max(0, n - 1)


def wave_grant(n, income_lv=0):
    """라운드 돌파 시 지급되는 시민 (저축 가능) — 타이트 경제: 3 + ⌊n/2⌋ (+보스 +2)."""
    w = WAVES[n - 1]
    g = 3 + (n // 2) + (2 if w.get('boss') else 0) + int(income_lv)
    return g


def wave_total(n):
    return sum(c for (_k, c, _gap, _d, _b) in wave_groups(n))


def wave_limit(n):
    return WAVES[n - 1].get('limit', 60)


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

MAX_ALIVE = 80               # 동시 생존 적 상한
ENEMY_ALLY_DMG_MUL = 0.62    # 적 → 아군 피해 보정 (불지옥: 적 물량·체력·공격력·기동 상향으로 압박, 보정은 유지)
ENEMY_CORE_DMG_MUL = 0.58    # 적 → 본부(코어) 피해 보정 (매운맛: 0.55 → 0.58)
START_CITIZENS = 5
PREP_NEXT = 9.0              # 자동진행 시 정비 시간
TIER_LEVEL = {1: 1, 2: 3, 3: 6}
STORM_ENERGY_START = 75.0    # 하이 템플러 소환 직후 에너지 (스톰 1회분)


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
    """클라이언트 세이브(v2 — 연속 좌표) → 서버 저장/복원용 정규화."""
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

        def rows(key):
            out = []
            for row in (save.get(key) or [])[:120]:
                if isinstance(row, (list, tuple)) and len(row) >= 3 and row[0] in ALLY_DEFS:
                    x = num(row[1], 0.5, BW - 0.5, 1.0)
                    y = num(row[2], 0.5, BH - 0.5, 1.0)
                    sg = 1 if (len(row) >= 4 and row[3] and row[0] == 'tank') else 0
                    out.append([row[0], round(x, 2), round(y, 2), sg])
            return out

        un = rows('un')
        dead = rows('dead')
        best = int(num(save.get('best', 0), 0, WAVE_MAX, 0))
        return dict(v=2, lv=lv, ci=round(ci, 1), k=k, hp=hp, up=ups, un=un, dead=dead, base=base, best=best)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 연속 좌표 충돌 헬퍼
# ---------------------------------------------------------------------------
def collide_world(layout, x, y, r):
    """원(반지름 r)을 통행 불가 타일('R','#','C')과 맵 밖에서 밀어낸다."""
    for _ in range(2):
        tx0 = int(math.floor(x - r))
        tx1 = int(math.floor(x + r))
        ty0 = int(math.floor(y - r))
        ty1 = int(math.floor(y + r))
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                if 0 <= tx < BW and 0 <= ty < BH and layout[ty][tx] in 'GPC':
                    continue
                cx = min(max(x, float(tx)), tx + 1.0)
                cy = min(max(y, float(ty)), ty + 1.0)
                dx = x - cx
                dy = y - cy
                d2 = dx * dx + dy * dy
                if d2 >= r * r:
                    continue
                if d2 > 1e-12:
                    d = math.sqrt(d2)
                    x = cx + dx / d * r
                    y = cy + dy / d * r
                else:
                    # 원 중심이 막힌 타일 안 — 가장 가까운 열린 공간 쪽으로 빼낸다
                    best = None
                    for (dx8, dy8, _c) in DIRS8:
                        nx2 = tx + 0.5 + dx8 * (0.5 + r)
                        ny2 = ty + 0.5 + dy8 * (0.5 + r)
                        if 0 <= int(nx2) < BW and 0 <= int(ny2) < BH and layout[int(ny2)][int(nx2)] in 'GPC':
                            dd = (nx2 - x) ** 2 + (ny2 - y) ** 2
                            if best is None or dd < best[0]:
                                best = (dd, nx2, ny2)
                    if best is not None:
                        x, y = best[1], best[2]
    return x, y


def circle_free(layout, x, y, r):
    """원이 통행 가능 타일 안에 온전히 들어가는지."""
    tx0 = int(math.floor(x - r))
    tx1 = int(math.floor(x + r))
    ty0 = int(math.floor(y - r))
    ty1 = int(math.floor(y + r))
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            if not (0 <= tx < BW and 0 <= ty < BH and layout[ty][tx] in 'GP'):
                return False
    return True


def nearest_walkable(layout, x, y, r=0.30, maxd=1.8):
    """가장 가까운 아군 통행 가능 좌표 (maxd 타일 안에서만 탐색, 없으면 None)."""
    x = max(r + 0.02, min(BW - r - 0.02, x))
    y = max(r + 0.02, min(BH - r - 0.02, y))
    if circle_free(layout, x, y, r):
        return x, y
    rings = int(maxd / 0.35) + 1
    for ring in range(1, rings + 1):
        rad = ring * 0.35
        for i in range(ring * 8):
            a = i * 2 * math.pi / (ring * 8)
            nx = x + math.cos(a) * rad
            ny = y + math.sin(a) * rad
            if circle_free(layout, nx, ny, r):
                return nx, ny
    return None


def find_path(layout, sx, sy, gx, gy):
    """아군 이동용 A* (8방향, 모서리 끼어들기 금지). 타일 중심 웨이포인트 목록 + 최종 목표."""
    def tile_of(px, py):
        return (max(0, min(BW - 1, int(math.floor(px)))), max(0, min(BH - 1, int(math.floor(py)))))

    def ok(x, y):
        return 0 <= x < BW and 0 <= y < BH and layout[y][x] in 'GP'

    s = tile_of(sx, sy)
    g = tile_of(gx, gy)
    if not ok(g[0], g[1]) or not ok(s[0], s[1]):
        return None
    if s == g:
        return [(gx, gy)]
    openh = [(math.hypot(g[0] - s[0], g[1] - s[1]), 0.0, s)]
    came = {}
    gs = {s: 0.0}
    while openh:
        _f, gc, cur = heapq.heappop(openh)
        if cur == g:
            break
        if gc > gs.get(cur, 1e9) + 1e-9:
            continue
        cx, cy = cur
        for dx, dy, c in DIRS8:
            nx, ny = cx + dx, cy + dy
            if not ok(nx, ny):
                continue
            if dx and dy and (not ok(cx + dx, cy) or not ok(cx, cy + dy)):
                continue
            ng = gc + c
            if ng < gs.get((nx, ny), 1e9):
                gs[(nx, ny)] = ng
                came[(nx, ny)] = cur
                heapq.heappush(openh, (ng + math.hypot(g[0] - nx, g[1] - ny), ng, (nx, ny)))
    if g not in came:
        return None
    tiles = []
    cur = g
    while cur != s:
        tiles.append(cur)
        cur = came[cur]
    tiles.reverse()
    path = [(t[0] + 0.5, t[1] + 0.5) for t in tiles]
    path[-1] = (gx, gy)
    return path


def core_dist(x, y):
    """점 → 코어 AABB 최단 거리 (타일)."""
    x0, y0, x1, y1 = CORE_RECT
    dx = max(x0 - x, 0.0, x - x1)
    dy = max(y0 - y, 0.0, y - y1)
    return math.hypot(dx, dy)


# ---------------------------------------------------------------------------
# TOP 10 랭킹 · 돌파 기록 (SQLite)
# ---------------------------------------------------------------------------
class Board:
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
# Session — 한 플레이어의 개인 언덕 기지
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
        self.auto_storm = True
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
        self.limit = wave_limit(self.level)
        self.clear_reason = ''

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
        if len(self.events) > 120:
            del self.events[:-120]
        return ev

    # ---- 세이브 ---------------------------------------------------------
    def save_dict(self):
        def urow(u):
            row = [u['k'], round(u['x'], 2), round(u['y'], 2)]
            if u.get('siege'):
                row.append(1)                 # 시즈 모드(공성 모드) 상태 저장
            return row
        return {
            'v': 2, 'lv': self.level, 'ci': round(self.citizens, 1), 'k': self.kills,
            'hp': int(self.core_hp), 'up': dict(self.up),
            'un': [urow(u) for u in self.units],
            'dead': [[d['k'], round(d['x'], 2), round(d['y'], 2)] for d in self.dead],
            'base': self.base, 'best': max(self.best_stage, self.cleared),
        }

    def load_save(self, norm):
        self.reset(norm['lv'])
        self.citizens = float(norm['ci'])
        self.kills = int(norm['k'])
        self.core_hp = int(norm['hp'])
        self.up = dict(norm['up'])
        for row in norm['un']:
            k, x, y = row[0], row[1], row[2]
            sg = bool(row[3]) if len(row) >= 4 else False
            D = ALLY_DEFS[k]
            r = D.get('rad', 0.32)
            u = self.mk_ally(k, x, y, full=True)
            if not self.spot_clear(x, y, r):
                sp = self.summon_spot(r)
                if sp is not None:
                    u['x'], u['y'] = sp
                else:
                    px, py = nearest_walkable(self.layout, x, y, r, maxd=8.0) or (SUMMON[0], SUMMON[1])
                    u['x'], u['y'] = px, py
            u['home'] = (u['x'], u['y'])
            if sg and k == 'tank':
                u['siege'] = True
                u['hold'] = True
            self.units.append(u)
        for (k, x, y) in norm['dead']:
            self.dead.append(dict(k=k, x=x, y=y))

    # ---- 유닛 헬퍼 ------------------------------------------------------
    def spot_clear(self, x, y, r):
        """이 위치에 반지름 r 원이 들어갈 수 있는지 (지형 + 다른 아군)."""
        if not circle_free(self.layout, x, y, r):
            return False
        for u in self.units:
            rr = r + u['r'] + 0.04
            if (u['x'] - x) ** 2 + (u['y'] - y) ** 2 < rr * rr:
                return False
        return True

    def summon_spot(self, r):
        sx, sy = SUMMON
        for ring in range(0, 14):
            n = max(1, ring * 8)
            rad = ring * 0.55
            for i in range(n):
                a = i * 2 * math.pi / n + ring * 0.7
                x = sx + math.cos(a) * rad
                y = sy + math.sin(a) * rad * 0.85
                if self.spot_clear(x, y, r):
                    return x, y
        return None

    def hp_scale(self):
        return 1.0 + 0.12 * self.up['hp']

    def atk_mul(self):
        return 1.0 + 0.15 * self.up['atk']

    def dmg_reduction(self):
        return min(0.48, 0.06 * self.up['def'])

    def range_bonus(self):
        return 0.35 * self.up['range']

    def mk_ally(self, key, x, y, full=True):
        D = ALLY_DEFS[key]
        sc = self.hp_scale()
        self.uid += 1
        mhp = max(1, int(round(D['hp'] * sc)))
        msh = int(round(D['sh'] * sc))
        men = int(D.get('men', 0))
        if men:
            en = float(STORM_ENERGY_START) if D['kind'] == 'storm' else 0.0
        else:
            en = 0.0
        return dict(id=self.uid, k=key, x=float(x), y=float(y), r=D.get('rad', 0.32),
                    hp=mhp if full else max(1, mhp), mhp=mhp, sh=msh, msh=msh, cd=0.3,
                    kills=0, aim=1, dir=1, en=en, men=men, hold=False, siege=False,
                    path=[], home=(float(x), float(y)), chasing=False, cds=0.0, hevt=0.0, mv=0)

    # ---- 명령 -----------------------------------------------------------
    def begin_wave(self):
        if self.phase != 'prep' or self.over or self.won:
            return '지금은 라운드를 시작할 수 없습니다'
        q = []
        for (k, count, gap, delay, burst) in wave_groups(self.level):
            for i in range(count):
                # burst 마릿수씩 한꺼번에(0.04초 간격) 몰려 나오고, 다음 버스트는 gap 초 뒤
                q.append((delay + (i // burst) * gap + (i % burst) * 0.04, k))
        q.sort(key=lambda a: a[0])
        self.queue = q
        self.wave_t = 0.0
        self.wave_total = len(q)
        self.wave_killed = 0
        self.spawn_i = 0
        self.phase = 'wave'
        self.t_round = 0.0
        self.limit = wave_limit(self.level)
        self.focus = 0
        self.clear_reason = ''
        self.emit({'k': 'wave', 'n': self.level, 'ttl': 1.2})
        return None

    def place_error(self, x, y, r):
        """직접 지정한 좌표 (x, y) 에 반지름 r 원을 배치할 수 없으면 사유 문자열, 가능하면 None."""
        if not placeable_tile(self.layout, x, y):
            return '보라색 플랫폼(배치 가능 구역) 위에만 배치할 수 있습니다'
        if not circle_free(self.layout, x, y, r):
            return '그 위치에는 배치할 수 없습니다 — 바위·우주·본부에 걸칩니다'
        if not self.spot_clear(x, y, r):
            return '다른 유닛과 겹치는 위치에는 배치할 수 없습니다'
        return None

    def buy(self, key, x=None, y=None):
        """상점에서 시민으로 유닛·건물을 골라 소환.
        (x, y) 가 주어지면 보라색 플랫폼('P')의 그 좌표에 직접 배치하고,
        생략하면 기존 소환 지점(SUMMON) 주변에 폴백 소환한다."""
        D = ALLY_DEFS.get(str(key))
        if D is None:
            return '알 수 없는 유닛입니다'
        if self.over or self.won:
            return '게임이 끝났습니다'
        if self.level < TIER_LEVEL[D['tier']]:
            return f"Level {TIER_LEVEL[D['tier']]} 부터 해금되는 유닛입니다"
        if self.citizens + 1e-9 < D['cost']:
            return f"시민이 부족합니다 (필요 {D['cost']} · 보유 {int(self.citizens)})"
        r = D.get('rad', 0.32)
        if x is not None and y is not None:
            try:
                px, py = float(x), float(y)
            except Exception:
                return '배치 위치가 올바르지 않습니다'
            err = self.place_error(px, py, r)
            if err:
                return err
            sp = (px, py)
        else:
            sp = self.summon_spot(r)
            if sp is None:
                return '소환 지점이 가득 찼습니다 — 유닛을 이동시켜 공간을 만드세요'
        self.citizens -= D['cost']
        u = self.mk_ally(key, sp[0], sp[1], full=True)
        self.units.append(u)
        self.emit({'k': 'place', 'x': round(sp[0], 2), 'y': round(sp[1], 2), 'key': key, 'ttl': 0.6})
        return None

    def build(self, key, x=None, y=None):
        """건물 건설 — buy 와 동일(원하는 좌표에 직접 배치)."""
        return self.buy(key, x, y)

    def move(self, ids, gx, gy):
        """선택 유닛을 자유 좌표 (gx, gy) 로 이동 (여러 기면 주변에 산개)."""
        if self.over or self.won:
            return '게임이 끝났습니다'
        if not ids:
            return None
        layout = self.layout
        id_set = set(ids)
        movers = [u for u in self.units if u['id'] in id_set and not ALLY_DEFS[u['k']].get('bld') and not u.get('siege')]
        if not movers:
            if any(u['id'] in id_set and u.get('siege') for u in self.units):
                return '시즈 모드에서는 이동할 수 없습니다 — 시즈 모드를 해제하세요 (G)'
            return '이동할 수 있는 유닛이 없습니다'
        tx, ty = nearest_walkable(layout, float(gx), float(gy), 0.30, maxd=1.7) or (None, None)
        if tx is None:
            return '그곳으로는 이동할 수 없습니다 (바위 절벽·우주·본부)'
        # 목표 주변에 산개 슬롯 (간격 0.85)
        slots = [(tx, ty)]
        ring = 1
        while len(slots) < len(movers) + 6 and ring < 12:
            rad = ring * 0.85
            n = ring * 6
            for i in range(n):
                a = i * 2 * math.pi / n
                sx = tx + math.cos(a) * rad
                sy = ty + math.sin(a) * rad
                if circle_free(layout, sx, sy, 0.30):
                    slots.append((sx, sy))
            ring += 1
        used = [False] * len(slots)
        moved = 0
        for u in movers:
            for si, (sx, sy) in enumerate(slots):
                if used[si]:
                    continue
                path = find_path(layout, u['x'], u['y'], sx, sy)
                if path is None:
                    continue
                used[si] = True
                u['path'] = path
                u['home'] = (sx, sy)
                u['hold'] = False
                u['chasing'] = False
                moved += 1
                break
        if not moved:
            return '그곳으로는 이동할 수 없습니다'
        self.emit({'k': 'move', 'x': round(tx, 2), 'y': round(ty, 2), 'ttl': 0.45})
        return None

    def hold(self, ids, on=None):
        """홀드 위치 — 제자리에 고정되어 이동·추격하지 않고 사거리 내 적만 공격."""
        if self.over or self.won:
            return '게임이 끝났습니다'
        id_set = set(ids or [])
        targets = [u for u in self.units if (not id_set or u['id'] in id_set)]
        if not targets:
            return '홀드할 유닛이 없습니다'
        if on is None:
            on = not all(u['hold'] for u in targets)
        on = bool(on)
        for u in targets:
            if not on and u.get('siege'):
                continue                      # 시즈 모드는 이동 불가로 고정 — 홀드 해제로 풀리지 않는다
            u['hold'] = on
            if on:
                u['path'] = []
                u['chasing'] = False
                u['home'] = (u['x'], u['y'])
        cx = sum(u['x'] for u in targets) / len(targets)
        cy = sum(u['y'] for u in targets) / len(targets)
        self.emit({'k': 'hold', 'x': round(cx, 2), 'y': round(cy, 2), 'on': 1 if on else 0, 'n': len(targets), 'ttl': 0.7})
        return None

    def siege(self, ids, on=None):
        """시즈 탱크 시즈 모드(공성 모드) 전환 — 이동 불가 · 초장거리(10.5) · 고위력 광역 포격(반경 2.2)."""
        if self.over or self.won:
            return '게임이 끝났습니다'
        id_set = set(ids or [])
        targets = [u for u in self.units if u['k'] == 'tank' and (not id_set or u['id'] in id_set)]
        if not targets:
            any_tank = any(u['k'] == 'tank' for u in self.units)
            if id_set and any_tank:
                return '선택한 유닛 중 시즈 탱크가 없습니다'
            return '시즈 탱크를 소환한 뒤 선택하세요 (Level 3 해금)'
        if on is None:
            on = not all(u.get('siege') for u in targets)
        on = bool(on)
        for u in targets:
            u['siege'] = on
            if on:
                u['path'] = []
                u['chasing'] = False
                u['hold'] = True           # 자리 고정
                u['aim'] = u.get('dir', 1)
            else:
                u['hold'] = False          # 다시 기동 가능
        cx = sum(u['x'] for u in targets) / len(targets)
        cy = sum(u['y'] for u in targets) / len(targets)
        self.emit({'k': 'siege', 'x': round(cx, 2), 'y': round(cy, 2), 'on': 1 if on else 0, 'n': len(targets), 'ttl': 0.8})
        return None

    def cast_storm_at(self, ids, gx, gy):
        """하이 템플러 사이오닉 스톰 직접 시전 (대상 지점)."""
        if self.over or self.won:
            return '게임이 끝났습니다'
        D = ALLY_DEFS['hightemplar']
        cost = D['storm_cost']
        rng = D['cast_rng'] + self.range_bonus()
        tx = num(gx, 0.0, float(BW), -1.0)
        ty = num(gy, 0.0, float(BH), -1.0)
        if tx < 0 or ty < 0:
            return '스톰 대상 위치가 올바르지 않습니다'
        id_set = set(ids or [])
        pool = [u for u in self.units if u['k'] == 'hightemplar' and (not id_set or u['id'] in id_set)]
        if not pool:
            return '스톰을 시전할 하이 템플러가 없습니다 — 하이 템플러를 선택하세요'
        ready = [u for u in pool if u['en'] + 1e-9 >= cost and u.get('cds', 0) <= 0]
        if not ready:
            return f"에너지가 부족합니다 (스톰 {cost} 필요 · 보유 {int(max(u['en'] for u in pool))})"
        in_range = [u for u in ready if math.hypot(u['x'] - tx, u['y'] - ty) <= rng]
        if not in_range:
            return '대상이 스톰 사거리 밖입니다'
        u = min(in_range, key=lambda q: (q['x'] - tx) ** 2 + (q['y'] - ty) ** 2)
        u['en'] -= cost
        u['cds'] = 0.5
        u['aim'] = 1 if tx >= u['x'] else -1
        self.launch_storm(u, D, tx, ty)
        return None

    def launch_storm(self, u, D, x, y):
        r = D['storm_r']
        self.storms.append(dict(x=x, y=y, r=r, ttl=D['storm_dur'], dps=D['storm_dmg'], owner=u['id']))
        self.emit({'k': 'psionic', 'x0': round(u['x'], 2), 'y0': round(u['y'], 2),
                   'x': round(x, 2), 'y': round(y, 2), 'r': r, 'ttl': D['storm_dur'] + 0.1})

    def sell_rate(self):
        """환불 비율 — 정비(prep) 시간에는 100% 전액, 웨이브 진행 중에는 60%."""
        return 1.0 if self.phase == 'prep' else 0.6

    def sell_refund(self, key):
        D = ALLY_DEFS.get(str(key))
        if D is None:
            return 0
        if self.phase == 'prep':
            return max(1, int(D['cost']))
        return max(1, int(D['cost'] * 0.6))

    def sell(self, uid):
        if self.over or self.won:
            return '게임이 끝났습니다'
        for i, u in enumerate(self.units):
            if u['id'] == uid:
                D = ALLY_DEFS[u['k']]
                back = self.sell_refund(u['k'])
                self.citizens += back
                self.units.pop(i)
                self.emit({'k': 'sell', 'x': round(u['x'], 2), 'y': round(u['y'], 2), 'v': back, 'ttl': 0.8})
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
        if kind == 'hp':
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
            if self.phase != 'wave':
                break

    def sub(self, dt):
        self.t += dt
        self.total_t += dt
        if self.events:
            for ev in self.events:
                ev['ttl'] -= dt
            self.events = [e for e in self.events if e['ttl'] > 0]
        if self.storms:
            for s in self.storms:
                s['ttl'] -= dt
            self.storms = [s for s in self.storms if s['ttl'] > 0]

        if self.phase == 'prep':
            if self.auto_start and not self.won and not self.over:
                self.prep -= dt
                if self.prep <= 0:
                    self.begin_wave()
            # 정비 중에도 이동·에너지 회복·치료는 진행된다
            if self.phase == 'prep' and not self.over and not self.won:
                self.ally_actions(dt)
            return
        if self.phase != 'wave':
            return

        self.t_round += dt
        self.wave_t = self.t_round

        # ---- 스폰
        while (self.queue and self.queue[0][0] <= self.wave_t and len(self.enemies) < MAX_ALIVE):
            _, key = self.queue.pop(0)
            self.spawn_enemy(key)

        # ---- 스톰 지속 피해 (방어 무시)
        if self.storms:
            st_mul = 1.0 + 0.25 * self.up['storm']
            for s in self.storms:
                dmg = s['dps'] * st_mul * dt
                r2 = s['r'] * s['r']
                for e in self.enemies:
                    if e['hp'] <= 0:
                        continue
                    dx = e['x'] - s['x']
                    dy = e['y'] - s['y']
                    if dx * dx + dy * dy <= r2:
                        self.hurt_enemy(e, dmg, s['owner'], ignore_armor=True)

        # ---- 아군 행동(이동·공격·스톰·치료)
        self.ally_actions(dt)

        # ---- 적 행동(이동·충돌·공격)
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
        if self.phase == 'wave':
            if self.t_round >= self.limit:
                # 제한 시간 종료 — 버텨냈으므로 돌파 (남은 적 퇴각)
                self.queue = []
                self.enemies = []
                self.wave_clear(reason='time')
            elif not self.queue and not self.enemies:
                self.wave_clear(reason='kill')

    def spawn_enemy(self, key):
        D = ENEMY_DEFS[key]
        self.eid += 1
        sx, sy = SPAWN_POINTS[self.spawn_i % len(SPAWN_POINTS)]
        self.spawn_i += 1
        # 약간 흩어져 등장
        sx = max(0.45, min(BW - 0.45, sx + random.uniform(-0.35, 0.35)))
        sy = max(0.45, min(BH - 0.45, sy + random.uniform(-0.25, 0.25)))
        n = self.level
        sc = wave_hp_mul(n)
        mhp = max(1, int(round(D['hp'] * sc)))
        msh = int(round(D['sh'] * sc))
        e = dict(id=self.eid, k=key, x=sx, y=sy, hp=mhp, mhp=mhp, sh=msh, msh=msh,
                 cd=0.4, atk=D['atk'] * wave_atk_mul(n), spd=D['spd'], boss=bool(D.get('boss')),
                 r=D.get('rad', 0.30), stuck=0.0, dir=1, mv=0)
        self.enemies.append(e)
        if D.get('boss'):
            self.emit({'k': 'boss', 'x': round(sx, 2), 'y': round(sy, 2), 'ttl': 1.5})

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

    # ---- 아군 행동 --------------------------------------------------------
    def ally_actions(self, dt):
        amul = self.atk_mul()
        rbon = self.range_bonus()
        distmap = self.dist
        focus = self.focus
        enemies = self.enemies
        layout = self.layout
        st_mul = 1.0 + 0.25 * self.up['storm']

        # 적 타일 거리(코어에 가까운 적 우선)
        e_tdist = {}
        for e in enemies:
            if e['hp'] > 0:
                e_tdist[e['id']] = distmap.get((int(math.floor(e['x'])), int(math.floor(e['y']))), 999.0)

        for u in self.units:
            D = ALLY_DEFS[u['k']]
            u['cd'] = max(-0.5, u['cd'] - dt)
            if u['cds'] > 0:
                u['cds'] = max(0.0, u['cds'] - dt)
            if D.get('men'):
                u['en'] = min(float(D['men']), u['en'] + D.get('regen', 5.0) * dt)
            kind = D['kind']
            has_target = False

            if kind == 'storm':
                if self.auto_storm and u['en'] >= D['storm_cost'] - 1e-6 and u['cds'] <= 0 and enemies:
                    self.try_auto_storm(u, D)
            elif kind == 'heal':
                self.medic_heal(u, D, dt)
            elif D['dmg'] > 0:
                siege = bool(u.get('siege'))
                atk_kind = kind
                atk_rng = D['rng']
                atk_cd = D['cd']
                atk_dmg = D['dmg']
                atk_vis = D['vis']
                atk_splash = D.get('splash', 0.0)
                min_rng = 0.0
                if siege:
                    # 시즈 모드(공성 모드): 이동 불가 · 초장거리 · 고위력 광역 · 느린 쿨다운 · 최소 사거리
                    atk_kind = 'splash'
                    atk_rng = D.get('siege_rng', D['rng'])
                    atk_cd = D.get('siege_cd', D['cd'])
                    atk_dmg = D.get('siege_dmg', D['dmg'])
                    atk_vis = 'siege'
                    atk_splash = D.get('siege_splash', 2.0)
                    min_rng = D.get('siege_min', 0.0)
                if enemies and u['cd'] <= 0:
                    rng = atk_rng + rbon
                    r2 = rng * rng
                    min2 = min_rng * min_rng
                    best = None
                    best_key = None
                    for e in enemies:
                        if e['hp'] <= 0:
                            continue
                        dx = e['x'] - u['x']
                        dy = e['y'] - u['y']
                        d2 = dx * dx + dy * dy
                        if d2 > r2:
                            continue
                        if min_rng > 0 and d2 < min2:
                            continue                  # 시즈 모드 최소 사거리 — 초근접 적은 사격 불가
                        k2 = (0 if e['id'] == focus else 1, e_tdist.get(e['id'], 999.0), d2)
                        if best_key is None or k2 < best_key:
                            best = e
                            best_key = k2
                    if best is not None:
                        has_target = True
                        u['cd'] = atk_cd
                        u['aim'] = 1 if best['x'] >= u['x'] else -1
                        dmg = atk_dmg * amul
                        x1, y1 = best['x'], best['y']
                        self.emit({'k': 'sh', 'w': atk_vis, 'x0': round(u['x'], 2), 'y0': round(u['y'], 2),
                                   'x1': round(x1, 2), 'y1': round(y1, 2), 'ttl': 0.42})
                        if atk_kind == 'single':
                            self.hurt_enemy(best, dmg, u['id'])
                        elif atk_kind == 'splash':
                            rad = atk_splash or 1.0
                            rr = rad * rad
                            for e in enemies:
                                if e['hp'] <= 0:
                                    continue
                                dx = e['x'] - x1
                                dy = e['y'] - y1
                                if dx * dx + dy * dy <= rr:
                                    self.hurt_enemy(e, dmg, u['id'])
                            self.emit({'k': 'sboom' if siege else 'boom', 'x': round(x1, 2), 'y': round(y1, 2),
                                       'r': rad, 'ttl': 0.55 if siege else 0.35})
                        elif kind == 'flame':
                            rad = D.get('splash', 2.3)
                            rr = rad * rad
                            for e in enemies:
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
                            for e in enemies:
                                if e['hp'] <= 0:
                                    continue
                                ex = e['x'] - u['x']
                                ey = e['y'] - u['y']
                                proj = ex * ux + ey * uy
                                if proj < -0.2 or proj > 5.0:
                                    continue
                                if abs(-ex * uy + ey * ux) <= 0.80:
                                    self.hurt_enemy(e, dmg, u['id'])
                        elif kind == 'bounce':
                            self.hurt_enemy(best, dmg, u['id'])
                            others = []
                            for e in enemies:
                                if e is best or e['hp'] <= 0:
                                    continue
                                dx = e['x'] - x1
                                dy = e['y'] - y1
                                d2 = dx * dx + dy * dy
                                if d2 <= 4.5:
                                    others.append((d2, e))
                            others.sort(key=lambda a: a[0])
                            for i, (_d2, e) in enumerate(others[:2]):
                                self.hurt_enemy(e, dmg * (0.55 if i == 0 else 0.30), u['id'])

            # ---- 이동 (건물 제외 — 시즈 모드 탱크는 고정)
            if not D.get('bld') and not u['hold'] and not u.get('siege'):
                if u['path']:
                    self.follow_path(u, D, dt)
                elif kind != 'storm' and kind != 'heal' and D['dmg'] > 0 and D['rng'] <= 2.3:
                    # 근접 유닛만: 홀드가 아니면 가까운 적에게 짧게 달려들고, 없으면 제자리 복귀
                    self.melee_idle(u, D, has_target, dt)
            u['mv'] = 1 if u['path'] else 0

        # 아군끼리 / 적과의 겹침 정리 (이동 중인 유닛이 밀려나지 않게 가벼운 분리)
        if len(self.units) > 1:
            self.separate_allies(layout)

    def try_auto_storm(self, u, D):
        rng = D['cast_rng'] + self.range_bonus()
        r2 = rng * rng
        r = D['storm_r']
        rr = r * r
        cands = [e for e in self.enemies if e['hp'] > 0 and (e['x'] - u['x']) ** 2 + (e['y'] - u['y']) ** 2 <= r2]
        if not cands:
            return
        best = None
        best_score = -1
        best_boss = False
        for c in cands:
            sc = 0
            boss_in = False
            for e in self.enemies:
                if e['hp'] <= 0:
                    continue
                if (e['x'] - c['x']) ** 2 + (e['y'] - c['y']) ** 2 <= rr:
                    sc += 1
                    if e['boss']:
                        boss_in = True
            if sc > best_score or (sc == best_score and boss_in and not best_boss):
                best_score = sc
                best = c
                best_boss = boss_in
        if best is None:
            return
        if best_score < 2 and not best_boss:
            return
        u['en'] -= D['storm_cost']
        u['cds'] = 0.6
        u['aim'] = 1 if best['x'] >= u['x'] else -1
        self.launch_storm(u, D, best['x'], best['y'])

    def medic_heal(self, u, D, dt):
        rng = D['rng']
        r2 = rng * rng
        best = None
        best_ratio = 1.0
        for q in self.units:
            if q['hp'] >= q['mhp']:
                continue
            dx = q['x'] - u['x']
            dy = q['y'] - u['y']
            if dx * dx + dy * dy > r2:
                continue
            ratio = q['hp'] / q['mhp']
            if ratio < best_ratio:
                best_ratio = ratio
                best = q
        if best is None:
            return
        best['hp'] = min(best['mhp'], best['hp'] + D['heal'] * dt)
        u['hevt'] -= dt
        if u['hevt'] <= 0:
            u['hevt'] = 0.28
            self.emit({'k': 'heal', 'x0': round(u['x'], 2), 'y0': round(u['y'], 2),
                       'x1': round(best['x'], 2), 'y1': round(best['y'], 2), 'ttl': 0.32})

    def follow_path(self, u, D, dt):
        path = u['path']
        if not path:
            return
        speed = D.get('spd', 2.0)
        step = speed * dt
        wx, wy = path[0]
        dx = wx - u['x']
        dy = wy - u['y']
        d = math.hypot(dx, dy)
        if d <= max(0.12, step):
            u['x'], u['y'] = wx, wy
            path.pop(0)
            if not path:
                u['home'] = (u['x'], u['y'])
                u['chasing'] = False
        else:
            u['x'] += dx / d * step
            u['y'] += dy / d * step
            u['dir'] = 1 if dx >= 0 else -1
        u['x'], u['y'] = collide_world(self.layout, u['x'], u['y'], u['r'])
        self.push_unit_out(u, include_enemies=True)

    def melee_idle(self, u, D, has_target, dt):
        """홀드 아닌 근접 유닛: 가까운 적에게 잠깐 달려들고, 없으면 홈으로 복귀."""
        if has_target and u['cd'] > 0.05:
            return
        hx, hy = u['home']
        cur_enemy = None
        if self.enemies:
            # 사거리 밖이라도 홈 근처의 적에게 접근
            rng = D['rng']
            best_d = (rng + 1.6) ** 2
            for e in self.enemies:
                if e['hp'] <= 0:
                    continue
                if (e['x'] - hx) ** 2 + (e['y'] - hy) ** 2 > 9.0:
                    continue
                d2 = (e['x'] - u['x']) ** 2 + (e['y'] - u['y']) ** 2
                if d2 < best_d:
                    best_d = d2
                    cur_enemy = e
        target = None
        if has_target and cur_enemy is None:
            return
        if cur_enemy is not None:
            ed = math.hypot(cur_enemy['x'] - u['x'], cur_enemy['y'] - u['y'])
            if ed > D['rng'] * 0.80:
                target = (cur_enemy['x'], cur_enemy['y'])
                u['chasing'] = True
        if target is None and u['chasing']:
            hd = math.hypot(hx - u['x'], hy - u['y'])
            if hd > 0.25:
                target = (hx, hy)
            else:
                u['chasing'] = False
        if target is None:
            return
        dx = target[0] - u['x']
        dy = target[1] - u['y']
        d = math.hypot(dx, dy)
        if d < 1e-4:
            return
        step = min(d, D.get('spd', 2.0) * dt)
        u['x'] += dx / d * step
        u['y'] += dy / d * step
        u['dir'] = 1 if dx >= 0 else -1
        u['x'], u['y'] = collide_world(self.layout, u['x'], u['y'], u['r'])
        self.push_unit_out(u, include_enemies=True)

    def push_unit_out(self, u, include_enemies=True):
        """이동한 아군이 다른 아군(과 적) 원과 겹치면 밖으로 밀려난다."""
        for q in self.units:
            if q is u:
                continue
            rr = u['r'] + q['r']
            dx = u['x'] - q['x']
            dy = u['y'] - q['y']
            d2 = dx * dx + dy * dy
            if d2 < rr * rr:
                d = math.sqrt(d2) or 1e-6
                u['x'] = q['x'] + dx / d * rr
                u['y'] = q['y'] + dy / d * rr
        if include_enemies and self.enemies:
            for e in self.enemies:
                if e['hp'] <= 0:
                    continue
                rr = u['r'] + e['r']
                dx = u['x'] - e['x']
                dy = u['y'] - e['y']
                d2 = dx * dx + dy * dy
                if d2 < rr * rr:
                    d = math.sqrt(d2) or 1e-6
                    u['x'] = e['x'] + dx / d * rr
                    u['y'] = e['y'] + dy / d * rr

    def separate_allies(self, layout):
        units = self.units
        n = len(units)
        for i in range(n):
            a = units[i]
            for j in range(i + 1, n):
                b = units[j]
                rr = a['r'] + b['r']
                dx = b['x'] - a['x']
                dy = b['y'] - a['y']
                d2 = dx * dx + dy * dy
                if d2 >= rr * rr or d2 < 1e-12:
                    continue
                d = math.sqrt(d2)
                push = (rr - d) * 0.5
                ux = dx / d
                uy = dy / d
                sa, sb = bool(a.get('siege')), bool(b.get('siege'))
                if sa and sb:
                    continue
                if sa:                        # 시즈 모드 탱크는 고정 — 상대만 밀려난다
                    b['x'] += ux * push * 2
                    b['y'] += uy * push * 2
                    b['x'], b['y'] = collide_world(layout, b['x'], b['y'], b['r'])
                elif sb:
                    a['x'] -= ux * push * 2
                    a['y'] -= uy * push * 2
                    a['x'], a['y'] = collide_world(layout, a['x'], a['y'], a['r'])
                else:
                    a['x'] -= ux * push
                    a['y'] -= uy * push
                    b['x'] += ux * push
                    b['y'] += uy * push
                    a['x'], a['y'] = collide_world(layout, a['x'], a['y'], a['r'])
                    b['x'], b['y'] = collide_world(layout, b['x'], b['y'], b['r'])

    # ---- 적 행동 ----------------------------------------------------------
    def enemy_actions(self, dt):
        if not self.enemies:
            return
        layout = self.layout
        flow = self.flow
        red = self.dmg_reduction()
        units = self.units

        # 적 공간 그리드 (겹침 분리용)
        egrid = {}
        for e in self.enemies:
            if e['hp'] <= 0:
                continue
            k = (int(math.floor(e['x'])), int(math.floor(e['y'])))
            egrid.setdefault(k, []).append(e)

        for e in self.enemies:
            if e['hp'] <= 0:
                continue
            D = ENEMY_DEFS[e['k']]
            e['cd'] -= dt
            rng = D['rng']
            # 1) 코어 사거리?
            if core_dist(e['x'], e['y']) <= rng + 0.15:
                if e['cd'] <= 0:
                    e['cd'] = D['cd']
                    self.hit_core(e, D)
                e['mv'] = 0
                continue
            # 2) 유량장 방향
            tx, ty = int(math.floor(e['x'])), int(math.floor(e['y']))
            nxt = flow.get((tx, ty))
            vx = vy = 0.0
            if nxt is not None:
                ax, ay = nxt[0] + 0.5, nxt[1] + 0.5
                dx = ax - e['x']
                dy = ay - e['y']
                dl = math.hypot(dx, dy)
                if dl > 1e-6:
                    vx, vy = dx / dl, dy / dl
            # 3) 앞을 막고 있는 아군 / 사거리 내 아군
            contact = None
            near_u = None
            cd2 = 1e9
            nd = rng + 0.35
            for u in units:
                dx = u['x'] - e['x']
                dy = u['y'] - e['y']
                d2 = dx * dx + dy * dy
                if d2 < nd * nd:
                    nd = math.sqrt(d2)
                    near_u = u
                rr = e['r'] + u['r'] + 0.22
                if d2 < rr * rr:
                    if vx or vy:
                        dot = dx * vx + dy * vy
                        if dot > 0.10 * math.sqrt(d2):
                            if d2 < cd2:
                                cd2 = d2
                                contact = u
                    elif d2 < cd2:
                        cd2 = d2
                        contact = u
            if contact is not None:
                ddx = contact['x'] - e['x']
                ddy = contact['y'] - e['y']
                if e['cd'] <= 0 and math.hypot(ddx, ddy) <= rng + 0.40:
                    e['cd'] = D['cd']
                    self.hit_ally(contact, e, D, red)
                    self.emit({'k': 'sh', 'w': D['vis'], 'x0': round(e['x'], 2), 'y0': round(e['y'], 2),
                               'x1': round(contact['x'], 2), 'y1': round(contact['y'], 2), 'w2': 1, 'ttl': 0.42})
                e['mv'] = 0
                e['stuck'] = 0.0
                continue
            if near_u is not None and e['stuck'] >= 0.22:
                if e['cd'] <= 0:
                    e['cd'] = D['cd']
                    self.hit_ally(near_u, e, D, red)
                    self.emit({'k': 'sh', 'w': D['vis'], 'x0': round(e['x'], 2), 'y0': round(e['y'], 2),
                               'x1': round(near_u['x'], 2), 'y1': round(near_u['y'], 2), 'w2': 1, 'ttl': 0.42})
                e['mv'] = 0
                continue
            # 4) 이동 + 충돌
            step = e['spd'] * dt
            nx = e['x'] + vx * step
            ny = e['y'] + vy * step
            for u in units:
                rr = e['r'] + u['r'] + 0.01
                ddx = nx - u['x']
                ddy = ny - u['y']
                d2 = ddx * ddx + ddy * ddy
                if d2 < rr * rr:
                    d = math.sqrt(d2) or 1e-6
                    nx = u['x'] + ddx / d * rr
                    ny = u['y'] + ddy / d * rr
            # 적끼리 겹침 분리
            gx, gy = int(math.floor(nx)), int(math.floor(ny))
            for yy in range(gy - 1, gy + 2):
                for xx in range(gx - 1, gx + 2):
                    lst = egrid.get((xx, yy))
                    if not lst:
                        continue
                    for o in lst:
                        if o is e or o['hp'] <= 0:
                            continue
                        rr = e['r'] + o['r']
                        ddx = nx - o['x']
                        ddy = ny - o['y']
                        d2 = ddx * ddx + ddy * ddy
                        if d2 < rr * rr and d2 > 1e-12:
                            d = math.sqrt(d2)
                            push = (rr - d) * 0.45
                            nx += ddx / d * push
                            ny += ddy / d * push
            nx, ny = collide_world(layout, nx, ny, e['r'])
            prog = math.hypot(nx - e['x'], ny - e['y'])
            if prog < step * 0.35:
                e['stuck'] = min(2.0, e['stuck'] + dt)
            else:
                e['stuck'] = 0.0
            e['x'], e['y'] = nx, ny
            if vx or vy:
                e['dir'] = 1 if vx >= 0 else -1
            e['mv'] = 1 if prog > step * 0.35 else 0

    def hit_ally(self, u, e, D, red):
        dmg = e['atk'] * ENEMY_ALLY_DMG_MUL * (1.0 - red)
        if D.get('splash'):
            rad = D['splash']
            for q in self.units:
                if q is not u:
                    if abs(q['x'] - u['x']) <= rad and abs(q['y'] - u['y']) <= rad:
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
        self.dead.append(dict(k=u['k'], x=round(u['x'], 2), y=round(u['y'], 2)))
        self.emit({'k': 'adie', 'x': round(u['x'], 2), 'y': round(u['y'], 2), 'ttl': 0.6})

    def hit_core(self, e, D):
        self.core_hp -= e['atk'] * ENEMY_CORE_DMG_MUL
        if self.core_hp < 0:
            self.core_hp = 0

    # ---- 라운드 돌파 ----------------------------------------------------
    def wave_clear(self, reason='kill'):
        self.phase = 'prep'
        self.clear_reason = reason
        g = wave_grant(self.level, self.up['income'])
        self.citizens += g
        self.cleared = max(self.cleared, self.level)
        self.best_stage = max(self.best_stage, self.level)
        # 전사한 병력 복귀
        for d in self.dead:
            k = d['k']
            D = ALLY_DEFS[k]
            r = D.get('rad', 0.32)
            x, y = d['x'], d['y']
            px, py = nearest_walkable(self.layout, x, y, r, maxd=8.0) or (SUMMON[0], SUMMON[1])
            u = self.mk_ally(k, px, py, full=True)
            if not self.spot_clear(px, py, r):
                sp = self.summon_spot(r)
                if sp is not None:
                    u['x'], u['y'] = sp
            u['home'] = (u['x'], u['y'])
            self.units.append(u)
        self.dead = []
        self.storms = []
        self.focus = 0
        self.emit({'k': 'clear', 'n': self.level, 'g': g, 'r': reason, 'ttl': 1.4})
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
        self.t_round = 0.0
        self.limit = wave_limit(self.level)

    # ---- 스냅샷 ---------------------------------------------------------
    def net(self):
        return {
            'i': self.id, 'n': self.nick, 'c': self.color, 'b': self.base,
            'lv': self.level, 'ph': self.phase, 'ci': int(self.citizens + 1e-6), 'cix': round(self.citizens, 1),
            'k': self.kills, 'kr': self.kills_round, 'hp': int(round(self.core_hp)), 'mhp': self.core_max,
            'up': dict(self.up), 'sp': self.speed, 'au': 1 if self.auto_start else 0,
            'as': 1 if self.auto_storm else 0,
            'st': 1 if self.started else 0, 'ov': 1 if self.over else 0, 'wn': 1 if self.won else 0,
            'bs': min(WAVE_MAX, max(self.best_stage, self.cleared)),
            'tr': round(self.t_round, 1), 'tt': round(self.total_t, 1), 'lim': round(self.limit, 1),
            'sx': SUMMON[0], 'sy': SUMMON[1], 'sr': self.sell_rate(),
            'un': [[u['id'], u['k'], round(u['x'], 2), round(u['y'], 2), int(round(u['hp'])), u['mhp'],
                    int(round(u['sh'])), u['msh'], u['kills'], int(u['en']), u['men'],
                    1 if u['hold'] else 0,
                    (u.get('aim', 1) if u.get('siege') else u.get('dir', 1)),
                    1 if u.get('siege') else 0] for u in self.units],
            'en': [[e['id'], e['k'], round(e['x'], 2), round(e['y'], 2), int(round(e['hp'])), e['mhp'],
                    int(round(e['sh'])), e['msh'], e.get('dir', 1)] for e in self.enemies],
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
            # race 필드로 기지 번호(1~6)를 받는다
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
                s.emit({"k": "sys", "m": f"Level {s.level} 시작 — 시민을 모아 유닛을 소환하세요", "ttl": 1.2})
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

            def ids_of(m):
                ids = m.get("ids")
                if not isinstance(ids, list) or not ids:
                    raw = intv(m.get("id", -1), 0, 99999, -1)
                    ids = [raw]
                return [intv(i, 0, 999999, 0) for i in ids if intv(i, 0, 999999, 0) > 0]

            if t in ("buy", "build"):
                key = msg.get("k", msg.get("key", msg.get("kind")))
                if msg.get("x") is None or msg.get("y") is None:
                    return s.buy(str(key))
                return s.buy(str(key), num(msg.get("x"), 0.0, float(BW), -1.0), num(msg.get("y"), 0.0, float(BH), -1.0))
            if t == "move":
                return s.move(ids_of(msg), num(msg.get("x"), 0, float(BW), -1.0), num(msg.get("y"), 0, float(BH), -1.0))
            if t == "hold":
                on = msg.get("on")
                return s.hold(ids_of(msg) if (isinstance(msg.get("ids"), list) and msg.get("ids")) else [],
                              None if on is None else bool(on))
            if t == "siege":
                on = msg.get("on")
                return s.siege(ids_of(msg) if (isinstance(msg.get("ids"), list) and msg.get("ids")) else [],
                               None if on is None else bool(on))
            if t == "storm":
                return s.cast_storm_at(ids_of(msg) if (isinstance(msg.get("ids"), list) and msg.get("ids")) else [],
                                       num(msg.get("x"), 0, float(BW), -1.0), num(msg.get("y"), 0, float(BH), -1.0))
            if t == "autostorm":
                s.auto_storm = bool(msg.get("on"))
                return None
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
                  'grant': wave_grant(s.level, s.up['income']), 'limit': w.get('limit', 60)}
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
            "wv": [{'n': WW['name'], 'g': [[k, c] for (k, c, _g, _d, _b) in wave_groups(i + 1)], 'boss': 1 if WW.get('boss') else 0,
                    'limit': WW.get('limit', 60)} for i, WW in enumerate(WAVES)],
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
