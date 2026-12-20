import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

FRONT = {'zealot', 'pylon', 'bunker', 'ultralisk', 'darktemplar', 'firebat'}


def place_spots(v):
    L = sim.LAYOUTS[v]
    order = []
    for y, cols in [(5, [15, 14, 16]), (6, [15, 14, 16]), (4, [15, 14, 16]), (7, [14, 15, 16, 13, 17])]:
        for x in cols:
            order.append((x, y))
    for y in range(7, 15):
        for x in [15, 14, 16, 13, 17, 12, 18, 11, 19, 10, 20]:
            order.append((x, y))
    return [p for p in order if sim.placeable(L, p[0], p[1])]


def bot(strategy='smart', verbose=False, max_lv=20, base=1):
    s = sim.Session('b', 'bot', base, 'tk', None)
    s.started = True
    rounds = []
    for lv in range(1, max_lv + 1):
        if strategy == 'smart':
            spots = place_spots(s.vi)

            def front_spots():
                return [p for p in spots if s.unit_at(*p) is None and p[1] in (4, 5, 6)]

            def ranged_spots():
                return [p for p in spots if s.unit_at(*p) is None and p[1] >= 7]

            def buy_unit():
                fs = front_spots()
                rs = ranged_spots()
                nfront = len([u for u in s.units if u['k'] in FRONT])
                keys = [u['k'] for u in s.units]
                if len(fs) > 0 and (nfront < 3 or len(rs) == 0):
                    k = 'zealot'
                    if lv >= 6 and s.citizens >= 6:
                        k = 'ultralisk'
                    if s.citizens < sim.ALLY_DEFS[k]['cost']:
                        k = 'zealot'
                    if s.citizens < 1:
                        return False
                    return s.buy(k, *fs[0 if nfront < 3 else -1]) is None
                if len(rs) > 0 and s.citizens >= 1:
                    order = ['battlecruiser', 'kerrigan', 'rayner', 'guardian', 'archon', 'mutalisk', 'tank', 'reaver',
                             'ghost', 'hightemplar', 'lurker', 'goliath', 'dragoon', 'vulture', 'hydralisk', 'marine']
                    want = {'battlecruiser': 1, 'kerrigan': 2, 'rayner': 2, 'guardian': 2, 'archon': 3, 'mutalisk': 3,
                            'tank': 3, 'reaver': 2, 'ghost': 2, 'hightemplar': 3, 'lurker': 2, 'goliath': 3,
                            'dragoon': 4, 'vulture': 2, 'hydralisk': 2, 'marine': 2}
                    for k in order:
                        D = sim.ALLY_DEFS[k]
                        if s.level < sim.TIER_LEVEL[D['tier']]:
                            continue
                        if keys.count(k) >= want[k]:
                            continue
                        if s.citizens >= D['cost']:
                            return s.buy(k, *rs[0]) is None
                    for k in ['marine', 'zealot']:
                        if s.citizens >= sim.ALLY_DEFS[k]['cost']:
                            return s.buy(k, *rs[0]) is None
                return False

            def buy_up():
                cands = []
                for k in ['atk', 'def', 'hp', 'income', 'range', 'storm']:
                    U = sim.UPGRADES[k]
                    if s.up[k] >= U['max']:
                        continue
                    c = sim.up_cost(k, s.up[k])
                    if s.citizens >= c:
                        cands.append((c, k))
                if not cands:
                    return False
                pref = {'income': 0 if (s.up['income'] < 2 and lv >= 3) else 9, 'atk': s.up['atk'],
                        'def': s.up['def'] + 0.5, 'hp': s.up['hp'] + 1,
                        'range': s.up['range'] + 2.5 if lv >= 6 else 9,
                        'storm': s.up['storm'] + 2.5 if lv >= 5 else 9}
                cands.sort(key=lambda a: pref.get(a[1], 9))
                return s.upgrade(cands[0][1]) is None

            for _ in range(80):
                nfront = len([u for u in s.units if u['k'] in FRONT])
                if nfront < 3:
                    if not buy_unit():
                        break
                    continue
                if len(s.units) < 6 + lv * 2 and buy_unit():
                    continue
                if buy_up():
                    continue
                if buy_unit():
                    continue
                break
            if verbose:
                print(f"L{lv} prep: ci={int(s.citizens)} up={s.up} units={len(s.units)}")
        r = s.begin_wave()
        steps = 0
        while s.phase == 'wave' and steps < 30 * 900:
            s.tick(1 / 30)
            steps += 1
        rounds.append((lv, s.phase, int(s.core_hp), len(s.units), s.kills_round))
        if verbose:
            print(f"L{lv}: {s.phase} core={int(s.core_hp)} units={len(s.units)} kills_round={s.kills_round} t={round(s.t_round,1)}")
        if s.phase != 'prep':
            break
    return s, rounds


if __name__ == '__main__':
    base = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    s, rounds = bot('smart', verbose=True, base=base)
    print('smart result:', s.phase, 'cleared', s.cleared, 'level', s.level, 'kills', s.kills)
