"""밸런스 봇 — 자유 RTS 컨트롤(소환 → 이동 → 홀드 길막 + 스톰 + 메딕 + 시즈 탱크 + 업글)로 20라운드 도전."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

FRONT = {'zealot', 'ultralisk', 'darktemplar', 'pylon', 'bunker'}
SUPPORT = {'medic', 'hightemplar'}
MELEE_FRONT = {'zealot', 'ultralisk', 'darktemplar'}
RANGED_EARLY = ['marine', 'firebat', 'goliath', 'dragoon', 'hydralisk', 'vulture', 'reaver', 'ghost', 'lurker']
RANGED_ORDER = ['battlecruiser', 'kerrigan', 'rayner', 'guardian', 'archon', 'mutalisk', 'tank', 'reaver',
                'ghost', 'goliath', 'dragoon', 'hydralisk', 'firebat', 'vulture', 'marine', 'lurker']
RANGED_WANT = {'battlecruiser': 2, 'kerrigan': 2, 'rayner': 2, 'guardian': 2, 'archon': 2, 'mutalisk': 2,
               'tank': 3, 'reaver': 2, 'ghost': 2, 'goliath': 4, 'dragoon': 4, 'vulture': 2, 'hydralisk': 3,
               'marine': 4, 'firebat': 3, 'lurker': 2}


def slot_lists():
    front = [(26.42, 8.5), (27.5, 8.5), (28.58, 8.5),
             (26.42, 9.5), (27.5, 9.5), (28.58, 9.5),
             (26.42, 7.45), (27.5, 7.45), (28.58, 7.45)]
    support = [(26.30, 12.75), (27.5, 12.75), (28.45, 12.75),
               (26.30, 13.6), (27.5, 13.6), (28.45, 13.6)]
    # 원거리 슬롯 — 입구(27.5, 8.5)에 가까운 순 (플랫폼 세로 구간)
    cand = []
    for row in (10.35, 11.35, 12.35, 14.45, 15.35):
        for x in (22.55, 23.5, 24.45, 25.4, 26.35, 27.5, 28.55):
            p = (x, row)
            if any(abs(p[0] - q[0]) < 0.7 and abs(p[1] - q[1]) < 0.7 for q in support):
                continue
            cand.append(p)
    cand.sort(key=lambda p: (p[0] - 27.5) ** 2 + (p[1] - 9.0) ** 2)
    return front, support, cand


def prep_ticks(s, sec):
    for _ in range(int(round(sec * 30))):
        if s.phase == 'prep':
            s.tick(1 / 30)


def bot(strategy='smart', verbose=False, max_lv=20, base=1, policy=None):
    s = sim.Session('b', 'bot', base, 'tk', None)
    s.started = True
    rounds = []
    front, support, ranged = slot_lists()
    # 0 = 유닛 구매 차례, 1 = 업그레이드 차례 (교대로 투자)
    flip = {'v': 1 if (policy or os.environ.get('IPG_BOT_POLICY', 'flip')) == 'flip' else 0}
    policy = policy or os.environ.get('IPG_BOT_POLICY', 'flip')
    for lv in range(1, max_lv + 1):
        if strategy == 'smart':
            def occupied():
                return {(round(u['x'], 1), round(u['y'], 1)) for u in s.units}

            front_units = [u for u in s.units if u['k'] in FRONT]
            sup_units = [u for u in s.units if u['k'] in SUPPORT]
            rng_units = [u for u in s.units if u['k'] not in FRONT and u['k'] not in SUPPORT]

            def place_all():
                # 배정: 앞줄 → 서포트 → 원거리
                taken = set()
                used_ids = set()

                def pick_slot(u, slots):
                    # 현재 자리가 비어 있으면 유지
                    for p in slots:
                        kk = (round(p[0], 1), round(p[1], 1))
                        if kk in taken:
                            continue
                        if abs(u['x'] - p[0]) < 0.28 and abs(u['y'] - p[1]) < 0.28:
                            taken.add(kk)
                            return None
                    for p in slots:
                        kk = (round(p[0], 1), round(p[1], 1))
                        if kk in taken:
                            continue
                        # 다른 유닛이 이미 그 자리 근처에 있으면 제외
                        if any(q['id'] != u['id'] and abs(q['x'] - p[0]) < 0.35 and abs(q['y'] - p[1]) < 0.35 for q in s.units):
                            continue
                        taken.add(kk)
                        return p
                    return None

                def assign(units, slots):
                    for u in units:
                        p = pick_slot(u, slots)
                        if p is not None and not u.get('siege'):
                            s.move([u['id']], p[0], p[1])

                assign(front_units, front)
                assign(sup_units, support)
                assign(rng_units, ranged)
            place_all()
            if verbose:
                print(f'L{lv} prep: ci={int(s.citizens)} up={s.up} units={len(s.units)}')
            # 이동 완료 대기 (최대 6초)
            for _ in range(12):
                prep_ticks(s, 0.5)
            s.hold([u['id'] for u in s.units], True)
            # 시즈 탱크는 자리 잡은 뒤 시즈 모드(공성 모드)로 고정 — 초장거리 광역 포격
            for u in s.units:
                if u['k'] == 'tank' and not u.get('siege'):
                    s.siege([u['id']], True)

            def buy(k, slot):
                err = s.buy(k)
                if err:
                    return False
                u = s.units[-1]
                s.move([u['id']], slot[0], slot[1])
                # 이동 완료까지 대기
                for _ in range(10):
                    prep_ticks(s, 0.4)
                    if not u['path']:
                        break
                s.hold([u['id']], True)
                if k == 'tank':
                    s.siege([u['id']], True)
                return True

            def free_slot(lst):
                for p in lst:
                    if any(abs(u['x'] - p[0]) < 0.40 and abs(u['y'] - p[1]) < 0.40 for u in s.units):
                        continue
                    return p
                return None

            front_target = 3 if lv <= 3 else (5 if lv <= 7 else (6 if lv <= 11 else 8))
            for step in range(250):
                keys = [u['k'] for u in s.units]
                rng_units = [u for u in s.units if u['k'] not in FRONT and u['k'] not in SUPPORT]
                nfront = len([u for u in s.units if u['k'] in FRONT])
                nmed = keys.count('medic')
                nht = keys.count('hightemplar')
                ntank = keys.count('tank')
                # 1) 앞줄 — 입구 3칸 + (Level 4+) 예비 2기
                if nfront < front_target:
                    k = 'zealot'
                    if lv >= 6 and s.citizens >= 6:
                        k = 'ultralisk'
                    if s.citizens >= sim.ALLY_DEFS[k]['cost']:
                        fs = free_slot(front[:3] if nfront < 3 else front[3:])
                        if fs and buy(k, fs):
                            continue
                # 2) 메딕 (Level 3+) 2기
                if lv >= 3 and nmed < 2 and s.citizens >= sim.ALLY_DEFS['medic']['cost']:
                    fs = free_slot(support)
                    if fs and buy('medic', fs):
                        continue
                # 3) 하이 템플러 (Level 3+) 2기
                if lv >= 3 and nht < 2 and s.citizens >= sim.ALLY_DEFS['hightemplar']['cost']:
                    fs = free_slot(support)
                    if fs and buy('hightemplar', fs):
                        continue
                # 4) 시즈 탱크 (Level 3+) 3기 — 시즈 모드 초장거리 광역 화력
                if lv >= 3 and ntank < RANGED_WANT['tank'] and s.citizens >= sim.ALLY_DEFS['tank']['cost']:
                    fs = free_slot(ranged)
                    if fs and buy('tank', fs):
                        continue
                # 5) 업그레이드 / 원거리 유닛 — 교대로 투자 (유닛 화력 + 업글 배수 성장)
                want_up = (lv >= 2 and nfront >= 3 and len(rng_units) >= 4 and flip['v'] == 1)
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
                        # 다음 업그레이드 비용이 가장 싼 것부터 (공·방·체력 균형 성장)
                        cands.sort(key=lambda a: (a[0], ['income', 'atk', 'def', 'hp', 'storm', 'range'].index(a[1])))
                        if s.upgrade(cands[0][1]) is None:
                            did = True
                            flip['v'] = 0
                if did:
                    continue
                fs = free_slot(ranged)
                bought = False
                if fs:
                    order = RANGED_EARLY if (lv < 4 and len(rng_units) < 4) else RANGED_ORDER
                    for k in order:
                        if k == 'tank' or k in FRONT or k in SUPPORT:
                            continue
                        D = sim.ALLY_DEFS[k]
                        if s.level < sim.TIER_LEVEL[D['tier']]:
                            continue
                        if keys.count(k) >= RANGED_WANT[k]:
                            continue
                        if s.citizens + 1e-9 >= D['cost']:
                            if buy(k, fs):
                                bought = True
                                flip['v'] = 1
                                break
                if bought:
                    continue
                break
            s.hold([u['id'] for u in s.units], True)
            for u in s.units:
                if u['k'] == 'tank' and not u.get('siege'):
                    s.siege([u['id']], True)
            # 자동 스톰 ON
            s.auto_storm = True
            if verbose:
                print(f'L{lv} prep done: ci={int(s.citizens)} up={s.up} units={len(s.units)} '
                      f"({', '.join(sorted(k for k in [u['k'] for u in s.units]))})")

        r = s.begin_wave()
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
            # 입구 3칸에 빈 자리가 생기면 예비 근접 유닛을 그 자리로 투입
            if steps % 12 == 0 and any(u['k'] in FRONT for u in s.units):
                for gp in front[:3]:
                    if any(abs(u['x'] - gp[0]) < 0.32 and abs(u['y'] - gp[1]) < 0.32 for u in s.units):
                        continue
                    cands = [u for u in s.units if u['k'] in MELEE_FRONT and not u.get('siege')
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
