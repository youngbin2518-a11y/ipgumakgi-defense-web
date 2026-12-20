"""밸런스 봇 — 자유 RTS 컨트롤(소환 → 이동 → 홀드 길막 + 스톰 + 메딕)로 20라운드 도전."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

FRONT = {'zealot', 'ultralisk', 'darktemplar', 'pylon', 'bunker'}
SUPPORT = {'medic', 'hightemplar'}
MELEE_FRONT_PREF = ['ultralisk', 'zealot']
RANGED_ORDER = ['battlecruiser', 'kerrigan', 'rayner', 'guardian', 'archon', 'mutalisk', 'tank', 'reaver',
                'ghost', 'goliath', 'dragoon', 'vulture', 'hydralisk', 'marine', 'firebat', 'lurker']
RANGED_WANT = {'battlecruiser': 2, 'kerrigan': 2, 'rayner': 2, 'guardian': 2, 'archon': 3, 'mutalisk': 3,
               'tank': 3, 'reaver': 2, 'ghost': 2, 'goliath': 4, 'dragoon': 4, 'vulture': 2, 'hydralisk': 3,
               'marine': 4, 'firebat': 3, 'lurker': 2}


def slot_lists():
    front = [(26.42, 8.5), (27.5, 8.5), (28.58, 8.5),
             (26.42, 7.45), (27.5, 7.45), (28.58, 7.45),
             (26.42, 9.5), (27.5, 9.5), (28.58, 9.5)]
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


def bot(strategy='smart', verbose=False, max_lv=20, base=1):
    s = sim.Session('b', 'bot', base, 'tk', None)
    s.started = True
    rounds = []
    front, support, ranged = slot_lists()
    for lv in range(1, max_lv + 1):
        if strategy == 'smart':
            keys = [u['k'] for u in s.units]

            def occupied():
                return {(round(u['x'], 1), round(u['y'], 1)) for u in s.units}

            def free_slots(lst, cat):
                used = occupied()
                out = []
                for p in lst:
                    # 이미 같은 자리에 있는 유닛은 제외(그 유닛은 그 자리를 차지)
                    if (round(p[0], 1), round(p[1], 1)) in used:
                        continue
                    out.append(p)
                return out

            # 자리 정리: 유닛이 없거나 다른 자리에 있으면 옮긴다
            front_units = [u for u in s.units if u['k'] in FRONT]
            sup_units = [u for u in s.units if u['k'] in SUPPORT]
            rng_units = [u for u in s.units if u['k'] not in FRONT and u['k'] not in SUPPORT]

            def place_all():
                # 배정: 앞줄 → 서포트 → 원거리
                taken = set()
                moved = False
                def assign(units, slots):
                    nonlocal moved
                    for u in units:
                        # 이미 슬롯 위에 있으면 유지
                        cur = (round(u['x'], 1), round(u['y'], 1))
                        ok = any(abs(u['x'] - p[0]) < 0.28 and abs(u['y'] - p[1]) < 0.28 for p in slots)
                        if ok:
                            taken.add((round(u['x'], 1), round(u['y'], 1)))
                            continue
                        for p in slots:
                            kk = (round(p[0], 1), round(p[1], 1))
                            if kk in taken:
                                continue
                            taken.add(kk)
                            s.move([u['id']], p[0], p[1])
                            moved = True
                            break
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
                return True

            for step in range(160):
                keys = [u['k'] for u in s.units]
                rng_units = [u for u in s.units if u['k'] not in FRONT and u['k'] not in SUPPORT]
                nfront = len([u for u in s.units if u['k'] in FRONT])
                nmed = keys.count('medic')
                nht = keys.count('hightemplar')
                # 1) 앞줄 3기 우선
                if nfront < 3:
                    k = 'zealot'
                    if lv >= 6 and s.citizens >= 6:
                        k = 'ultralisk'
                    if s.citizens >= sim.ALLY_DEFS[k]['cost']:
                        fs = [p for p in front if not any(abs(u['x'] - p[0]) < 0.4 and abs(u['y'] - p[1]) < 0.4 for u in s.units)]
                        if fs and buy(k, fs[0]):
                            continue
                # 2) 메딕 (Level 3+) 2기
                if lv >= 3 and nmed < 2 and s.citizens >= sim.ALLY_DEFS['medic']['cost']:
                    fs = free_slots(support, 'sup')
                    if fs and buy('medic', fs[0]):
                        continue
                # 3) 하이 템플러 (Level 3+) 2기
                if lv >= 3 and nht < 2 and s.citizens >= sim.ALLY_DEFS['hightemplar']['cost']:
                    fs = free_slots(support, 'sup')
                    if fs and buy('hightemplar', fs[0]):
                        continue
                # 4) 원거리 유닛 (앞줄·서포트 다음 우선 — 초반은 마린·질럿으로 수를 채운다)
                fs = free_slots(ranged, 'rng')
                bought = False
                if fs:
                    for k in RANGED_ORDER:
                        D = sim.ALLY_DEFS[k]
                        if s.level < sim.TIER_LEVEL[D['tier']]:
                            continue
                        if keys.count(k) >= RANGED_WANT[k]:
                            continue
                        if s.citizens >= D['cost']:
                            if buy(k, fs[0]):
                                bought = True
                                break
                if bought:
                    continue
                # 5) 업그레이드 (남는 시민으로)
                up_bought = False
                if nfront >= 3 and len(rng_units) >= 2:
                    for kind in ['income', 'atk', 'def', 'hp', 'range', 'storm']:
                        U = sim.UPGRADES[kind]
                        if s.up[kind] >= U['max']:
                            continue
                        c = sim.up_cost(kind, s.up[kind])
                        if s.citizens < c:
                            continue
                        if kind == 'income' and s.up['income'] >= 2:
                            continue
                        if s.upgrade(kind) is None:
                            up_bought = True
                            break
                if up_bought:
                    continue
                break
            s.hold([u['id'] for u in s.units], True)
            # 자동 스톰 ON
            s.auto_storm = True
            if verbose:
                print(f'L{lv} prep done: ci={int(s.citizens)} up={s.up} units={len(s.units)} '
                      f"({', '.join(sorted(k for k in keys))})")

        r = s.begin_wave()
        steps = 0
        while s.phase == 'wave' and steps < 30 * 400:
            s.tick(1 / 30)
            steps += 1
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
