"""밸런스 봇 (불지옥 매운맛) — 입구 3칸 질럿·파이어뱃 길막 + 메딕 힐 + 하이 템플러 스톰 +
시즈 탱크 시즈 모드 + 업그레이드 균형 투자로 20라운드 도전.

  bot('smart')  : 공략 플레이 봇 (Final 20 클리어 검증용)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

FRONT_MELEE = {'zealot', 'ultralisk', 'darktemplar'}
FRONT_FB = {'firebat'}
FRONT = FRONT_MELEE | FRONT_FB | {'pylon', 'bunker'}
SUPPORT = {'medic', 'hightemplar'}
MELEE_FRONT = FRONT_MELEE
RANGED_ORDER = ['battlecruiser', 'kerrigan', 'rayner', 'guardian', 'archon', 'mutalisk', 'tank', 'reaver',
                'ghost', 'goliath', 'dragoon', 'hydralisk', 'firebat', 'vulture', 'marine', 'lurker']
RANGED_WANT = {'battlecruiser': 2, 'kerrigan': 2, 'rayner': 2, 'guardian': 2, 'archon': 2, 'mutalisk': 2,
               'tank': 3, 'reaver': 2, 'ghost': 2, 'goliath': 4, 'dragoon': 4, 'vulture': 2, 'hydralisk': 3,
               'marine': 4, 'firebat': 3, 'lurker': 2}

# 입구 3칸 봉쇄 줄(행 8.5) — 질럿 · 질럿 · 파이어뱃
WALL = [(26.42, 8.5), (27.5, 8.5), (28.58, 8.5)]
# 2번째 줄(행 9.55) — 예비 블로커 · 화염 파이어뱃 (입구가 비면 바로 투입)
BACK = [(26.42, 9.55), (27.5, 9.55), (28.58, 9.55)]
# 메딕 자리 — 입구 3칸(행 8.5)을 모두 치료 가능(≤ 3.7)한 뒤쪽
MEDIC_SLOTS = [(26.30, 12.15), (27.50, 12.15), (28.45, 12.15), (26.30, 13.2), (27.50, 13.2)]
# 하이 템플러 자리 — 스톰 사거리(8) 안
HT_SLOTS = [(26.30, 13.55), (27.50, 13.55), (28.45, 13.55), (26.30, 14.5), (27.50, 14.5)]
# 임시 대기 자리 (통행로를 막는 유닛을 잠시 비켜 세우는 곳)
STAGING = [(22.55, 15.35), (23.5, 15.35), (24.45, 15.35), (22.55, 16.35), (23.5, 16.35),
           (24.45, 16.35), (25.4, 16.35), (22.55, 17.35), (23.5, 17.35), (24.45, 17.35), (25.4, 17.35)]


def ranged_slot_list():
    """원거리·시즈 탱크 슬롯 — 입구에 가까운 순(입구 바로 뒤 행 10.35부터)."""
    taken = MEDIC_SLOTS + HT_SLOTS
    cand = []
    for row in (10.35, 11.35, 12.35, 14.45, 15.35, 16.35):
        for x in (22.55, 23.5, 24.45, 25.4, 26.35, 27.5, 28.55):
            p = (x, row)
            if any(abs(p[0] - q[0]) < 0.65 and abs(p[1] - q[1]) < 0.65 for q in taken):
                continue
            cand.append(p)
    cand.sort(key=lambda p: (p[0] - 27.5) ** 2 + (p[1] - 8.5) ** 2)
    return cand


RANGED_SLOTS = ranged_slot_list()

SLOTPOS = {}
for _i, _p in enumerate(WALL):
    SLOTPOS['w%d' % _i] = _p
for _i, _p in enumerate(BACK):
    SLOTPOS['b%d' % _i] = _p
for _i, _p in enumerate(MEDIC_SLOTS):
    SLOTPOS['m%d' % _i] = _p
for _i, _p in enumerate(HT_SLOTS):
    SLOTPOS['h%d' % _i] = _p
for _i, _p in enumerate(RANGED_SLOTS):
    SLOTPOS['r%d' % _i] = _p
R_NAMES = ['r%d' % i for i in range(len(RANGED_SLOTS))]
M_NAMES = ['m%d' % i for i in range(len(MEDIC_SLOTS))]
H_NAMES = ['h%d' % i for i in range(len(HT_SLOTS))]
B_NAMES = ['b%d' % i for i in range(len(BACK))]


def prep_ticks(s, sec):
    for _ in range(int(round(sec * 30))):
        if s.phase == 'prep':
            s.tick(1 / 30)


def plan_slots(s):
    """모든 유닛을 역할별 슬롯에 배정 — 반환: [(unit, (x, y)), ...] (앞줄 → 서포트 → 원거리 순)."""
    melee = [u for u in s.units if u['k'] in FRONT_MELEE]
    fbs = [u for u in s.units if u['k'] in FRONT_FB]
    meds = [u for u in s.units if u['k'] == 'medic']
    hts = [u for u in s.units if u['k'] == 'hightemplar']
    rngs = [u for u in s.units if u['k'] not in FRONT and u['k'] not in SUPPORT]
    used = set()
    plan = []

    def claim(u, names):
        for nm in names:
            if nm in used:
                continue
            used.add(nm)
            plan.append((u, SLOTPOS[nm]))
            return True
        return False

    rnames = R_NAMES
    # 1) 입구 왼쪽·가운데 칸은 근접 탱커(질럿/울트라), 오른쪽 칸은 파이어뱃
    for u in melee[:2]:
        claim(u, ['w0', 'w1'])
    if fbs:
        claim(fbs[0], ['w2'])
    for u in melee[2:]:
        if not claim(u, ['b0', 'b1', 'b2'] + rnames + ['w2']):
            break
    for u in fbs[1:]:
        if not claim(u, B_NAMES + rnames):
            break
    # 2) 메딕 → 3) 하이 템플러 → 4) 원거리·탱크
    for u in meds:
        if not claim(u, M_NAMES + rnames):
            break
    for u in hts:
        if not claim(u, H_NAMES + rnames):
            break
    for u in rngs:
        if not claim(u, rnames):
            break
    return plan


def _near(u, p, tol=0.16):
    return abs(u['x'] - p[0]) <= tol and abs(u['y'] - p[1]) <= tol


def _move_wait(s, u, p, max_steps=14):
    """유닛 하나를 목표 좌표로 이동시키고 도착(또는 정체)까지 대기."""
    if _near(u, p):
        return True
    if s.move([u['id']], p[0], p[1]) is not None:
        return False
    last = (u['x'], u['y'])
    still = 0
    for _ in range(max_steps):
        prep_ticks(s, 0.15)
        if not u['path']:
            return True
        d = abs(u['x'] - last[0]) + abs(u['y'] - last[1])
        if d < 0.02:
            still += 1
            if still >= 3:
                return False
        else:
            still = 0
        last = (u['x'], u['y'])
    return _near(u, p, 0.30)


def _staging_spot(s, u):
    for p in STAGING:
        if all((q is u) or (abs(q['x'] - p[0]) > 0.42 or abs(q['y'] - p[1]) > 0.42) for q in s.units):
            return p
    return None


def _blocker(s, u):
    """막힌 유닛 u 근처(다음 웨이포인트/진행 방향)에 서 있는 다른 아군."""
    if u['path']:
        wx, wy = u['path'][0]
    else:
        wx, wy = u['x'], u['y']
    best, bd = None, 0.95 * 0.95
    for q in s.units:
        if q is u:
            continue
        d2 = (q['x'] - wx) ** 2 + (q['y'] - wy) ** 2
        if d2 < bd:
            bd, best = d2, q
    if best is None:
        for q in s.units:
            if q is u:
                continue
            d2 = (q['x'] - u['x']) ** 2 + (q['y'] - u['y']) ** 2
            if d2 < 0.9 * 0.9:
                bd, best = d2, q
    return best


def place_all(s, verbose=False):
    """정비(prep) 중 모든 유닛을 배정 슬롯으로 이동시키고 홀드 (앞줄부터 차례로, 막히면 비켜 세우기)."""
    plan = plan_slots(s)
    target = {u['id']: p for u, p in plan}
    # 시즈 모드 탱크는 이동 불가 — 자리를 옮겨야 하면 해제
    for u, p in plan:
        if u.get('siege') and not _near(u, p, 0.18):
            s.siege([u['id']], False)
    work = list(plan)
    for _pass in range(4):
        if not work:
            break
        retry = []
        moved_aside = set()
        for u, p in work:
            if u not in s.units or _near(u, p):
                continue
            if _move_wait(s, u, p):
                continue
            # 막혔으면 블로커를 임시 자리로 비킨 뒤 다시 시도
            b = _blocker(s, u)
            if b is not None and b['id'] not in moved_aside:
                sp = _staging_spot(s, b)
                if sp is not None:
                    moved_aside.add(b['id'])
                    _move_wait(s, b, sp, max_steps=10)
                    if _move_wait(s, u, p):
                        if b['id'] in target:
                            retry.append((b, target[b['id']]))
                        continue
                    if b['id'] in target:
                        retry.append((b, target[b['id']]))
            retry.append((u, p))
        work = retry
    prep_ticks(s, 0.2)
    s.hold([u['id'] for u in s.units], True)
    # 시즈 탱크는 자리 잡은 뒤 시즈 모드(공성 모드)로 고정 — 초장거리 광역 포격
    for u in s.units:
        if u['k'] == 'tank' and not u.get('siege'):
            s.siege([u['id']], True)


def buy_to(s, k, slot):
    """슬롯 좌표에 직접 배치(가능하면) — 겹치면 폴백 소환 후 이동."""
    err = s.buy(k, slot[0], slot[1])
    if err:
        err = s.buy(k)
        if err:
            return False
        u = s.units[-1]
        _move_wait(s, u, slot, max_steps=12)
    u = s.units[-1]
    s.hold([u['id']], True)
    if k == 'tank':
        s.siege([u['id']], True)
    return True


def slot_for_new(s, kind):
    """새로 살 유닛이 들어갈 슬롯 — 현재 배정 계획을 참고."""
    plan = plan_slots(s)
    taken = {(round(p[0], 1), round(p[1], 1)) for _u, p in plan}
    if kind in FRONT_MELEE:
        cands = ['w0', 'w1', 'w2'] + B_NAMES + R_NAMES
    elif kind in FRONT_FB:
        cands = ['w2'] + B_NAMES + R_NAMES
    elif kind == 'medic':
        cands = M_NAMES + R_NAMES
    elif kind == 'hightemplar':
        cands = H_NAMES + R_NAMES
    else:
        cands = R_NAMES
    for nm in cands:
        p = SLOTPOS[nm]
        if (round(p[0], 1), round(p[1], 1)) in taken:
            continue
        if any(_near(u, p, 0.36) for u in s.units):
            continue
        return p
    return None


def bot(strategy='smart', verbose=False, max_lv=20, base=1, policy=None):
    s = sim.Session('b', 'bot', base, 'tk', None)
    s.started = True
    rounds = []
    policy = policy or os.environ.get('IPG_BOT_POLICY', 'flip')
    # 0 = 유닛 구매 차례, 1 = 업그레이드 차례 (교대로 투자)
    flip = {'v': 1 if policy == 'flip' else 0}
    for lv in range(1, max_lv + 1):
        if strategy == 'smart':
            if verbose:
                print(f'L{lv} prep: ci={int(s.citizens)} up={s.up} units={len(s.units)}')
            # 이전 라운드에서 흐트러진 유닛(전사 후 복귀 등)을 슬롯으로 정렬
            place_all(s)

            def count(kind):
                return sum(1 for u in s.units if u['k'] == kind)

            def buy_front():
                nmelee = sum(1 for u in s.units if u['k'] in FRONT_MELEE)
                nfb = count('firebat')
                if lv >= 6 and s.citizens >= sim.ALLY_DEFS['ultralisk']['cost'] and nmelee >= 4:
                    k = 'ultralisk'
                elif nfb < (2 if lv <= 4 else 1) and nmelee >= 2:
                    k = 'firebat'            # 입구 오른쪽 칸 파이어뱃 (광역)
                else:
                    k = 'zealot'
                if s.citizens + 1e-9 < sim.ALLY_DEFS[k]['cost']:
                    if k != 'zealot' and s.citizens >= 1:
                        k = 'zealot'
                    elif k == 'ultralisk' and s.citizens >= 1:
                        k = 'zealot'
                    else:
                        return False
                p = slot_for_new(s, k)
                if p is None:
                    return False
                return buy_to(s, k, p)

            for step in range(300):
                keys = [u['k'] for u in s.units]
                rng_units = [u for u in s.units if u['k'] not in FRONT and u['k'] not in SUPPORT]
                nfront = len([u for u in s.units if u['k'] in FRONT])
                nmed = keys.count('medic')
                nht = keys.count('hightemplar')
                ntank = keys.count('tank')
                # Level 5+ 부터는 파이어뱃을 입구 오른쪽 칸에 1기만 남기고 전액 환불로 탱커로 전환
                if lv >= 5 and count('firebat') > 1:
                    extra = [u for u in s.units if u['k'] == 'firebat' and not _near(u, WALL[2], 0.25)]
                    if extra:
                        s.sell(extra[0]['id'])
                        continue
                front_target = 3 if lv == 1 else (5 if lv <= 3 else (6 if lv <= 7 else (7 if lv <= 11 else 8)))
                # 1) 앞줄 — 입구 3칸(질럿·질럿·파이어뱃) + 예비 탱커
                if nfront < front_target:
                    if buy_front():
                        continue
                # 2) 메딕 (Level 3+) 2기 → 후반 3기
                want_med = 2 if lv < 10 else 3
                if lv >= 3 and nmed < want_med and s.citizens >= sim.ALLY_DEFS['medic']['cost']:
                    p = slot_for_new(s, 'medic')
                    if p is not None and buy_to(s, 'medic', p):
                        continue
                # 3) 업그레이드 — 균형 투자 (공격력·방어력·체력 중심, 유닛과 교대로)
                want_up = (lv >= 2 and nfront >= 3 and len(rng_units) >= 2 and flip['v'] == 1)
                if policy == 'units' and len(s.units) < 40 and len(rng_units) < 30:
                    want_up = False
                did = False
                if want_up:
                    cands = []
                    core_low = min(s.up['atk'], s.up['def'], s.up['hp']) < 4
                    pool = ['income', 'atk', 'def', 'hp'] if core_low else ['income', 'atk', 'def', 'hp', 'storm', 'range']
                    for kind in pool:
                        U = sim.UPGRADES[kind]
                        if s.up[kind] >= U['max']:
                            continue
                        if kind == 'income' and s.up['income'] >= 1:
                            continue
                        c = sim.up_cost(kind, s.up[kind])
                        if s.citizens + 1e-9 < c:
                            continue
                        cands.append((c, kind))
                    if cands:
                        cands.sort(key=lambda a: (a[0], ['income', 'atk', 'def', 'hp', 'storm', 'range'].index(a[1])))
                        if s.upgrade(cands[0][1]) is None:
                            did = True
                            flip['v'] = 0
                if did:
                    continue
                # 4) 하이 템플러 (Level 3+) 2기
                if lv >= 4 and nht < 2 and s.citizens >= sim.ALLY_DEFS['hightemplar']['cost']:
                    p = slot_for_new(s, 'hightemplar')
                    if p is not None and buy_to(s, 'hightemplar', p):
                        continue
                # 5) 시즈 탱크 (Level 3+) 3기 — 시즈 모드 초장거리 광역 화력
                if lv >= 4 and ntank < RANGED_WANT['tank'] and s.citizens >= sim.ALLY_DEFS['tank']['cost']:
                    p = slot_for_new(s, 'tank')
                    if p is not None and buy_to(s, 'tank', p):
                        continue
                # 6) 원거리·고티어 유닛 — 업그레이드와 교대로
                bought = False
                if slot_for_new(s, 'marine') is not None:
                    order = RANGED_ORDER if lv >= 4 else ['marine', 'hydralisk']
                    for k in order:
                        if k == 'tank' or k in FRONT or k in SUPPORT:
                            continue
                        D = sim.ALLY_DEFS[k]
                        if s.level < sim.TIER_LEVEL[D['tier']]:
                            continue
                        if keys.count(k) >= RANGED_WANT[k]:
                            continue
                        if s.citizens + 1e-9 >= D['cost']:
                            slot = slot_for_new(s, k)
                            if slot is not None and buy_to(s, k, slot):
                                bought = True
                                flip['v'] = 1
                                break
                if bought:
                    continue
                break
            place_all(s)
            s.auto_storm = True
            if verbose:
                print(f'L{lv} prep done: ci={int(s.citizens)} up={s.up} units={len(s.units)} '
                      f"({', '.join(sorted(k for k in [u['k'] for u in s.units]))})")

        s.begin_wave()
        steps = 0
        boss_focus = 0
        while s.phase == 'wave' and steps < 30 * 400:
            s.tick(1 / 30)
            steps += 1
            # 보스가 나오면 일점사 대상 지정
            if steps % 6 == 0 and boss_focus not in s.enemies:
                bosses = [e for e in s.enemies if e.get('boss')][0:1]
                if bosses:
                    boss_focus = bosses[0]['id']
                    s.focus = boss_focus
            # 입구 3칸에 빈 자리가 생기면 예비 근접·화염 유닛을 그 자리로 투입
            if steps % 12 == 0 and any(u['k'] in FRONT for u in s.units):
                for gp in WALL:
                    if any(abs(u['x'] - gp[0]) < 0.32 and abs(u['y'] - gp[1]) < 0.32 for u in s.units):
                        continue
                    cands = [u for u in s.units if u['k'] in (MELEE_FRONT | FRONT_FB) and not u.get('siege')
                             and (abs(u['x'] - gp[0]) > 0.45 or abs(u['y'] - gp[1]) > 0.45)]
                    if not cands:
                        continue
                    u = min(cands, key=lambda q: (q['x'] - gp[0]) ** 2 + (q['y'] - gp[1]) ** 2)
                    s.move([u['id']], gp[0], gp[1])
                    break
        rounds.append((lv, s.phase, int(s.core_hp), len(s.units), s.kills_round))
        if verbose:
            print(f"L{lv}: {s.phase} core={int(s.core_hp)} units={len(s.units)} kills_round={s.kills_round} "
                  f"t={round(s.t_round,1)} reason={s.clear_reason}")
        if s.phase != 'prep':
            break
    return s, rounds


if __name__ == '__main__':
    base = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    s, rounds = bot('smart', verbose=True, base=base)
    print('smart result:', s.phase, 'cleared', s.cleared, 'level', s.level, 'kills', s.kills)
