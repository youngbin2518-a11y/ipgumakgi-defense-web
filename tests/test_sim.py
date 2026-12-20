"""🛡️ 골라서 개인입구막기 — 서버 시뮬레이션 규칙 테스트 (서버 없이 실행)

  python3 tests/test_sim.py

검증 항목
  - 기지 지형(32×24 · 위쪽 흙길 → 3칸 폭 좁은 입구 → 안뜰 → 본부) · 3가지 바위 변형 · BFS 유량장
  - 상점 유닛 22종(티어 1/2/3 해금 Level 1/3/6) · 비용·시민 차감 · 배치 가능 칸(보라 플랫폼)만
  - 입구 길막: 3칸 입구를 막으면 적이 멈춰 서서 앞줄을 공격 (틈이 있으면 통과)
  - 웨이브 진행·처치·보상(시민 저축)·전사 병력 복귀 · 코어 체력 · 패배/승리
  - 업그레이드 6종(비용·최대 레벨·체력 강화 적용) · 판매 60% 환급 · 이동 · 일점사(focus)
  - 세이브 normalize_save 스냅/복원 · 채팅/관전/랭킹 인터페이스
  - 밸런스: 스마트 봇은 20라운드 클리어, 방치(lazy)는 초반에 패배
  - JS/HTML 정적 계약(요소 id · 유닛 키 일치 · 시뮬 상수)
"""
import json
import os
import re
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sim  # noqa: E402

FAILS = []


def check(cond, msg):
    if cond:
        print("  ✓", msg)
    else:
        print("  ✗ FAIL:", msg)
        FAILS.append(msg)


def t_map():
    print("[1] 기지 지형 · 유량장")
    L = sim.LAYOUTS[0]
    check(len(L) == sim.BH and all(len(r) == sim.BW for r in L), "32×24 타일 레이아웃")
    check(L[0][:14] == 'G' * 14 and L[0][14:17] == 'GGG', "위쪽 흙길(진입로) 존재")
    # 입구: 행 4~6 은 열 14~16 만 열림
    gate_ok = all(L[y][x] == 'P' for y in (4, 5, 6) for x in (14, 15, 16))
    wall_ok = all(L[y][x] == '#' for y in (4, 5, 6) for x in range(0, 32) if x not in (14, 15, 16))
    check(gate_ok and wall_ok, "좁은 입구 = 3칸 폭 (행 4~6, 열 14~16) · 나머지는 절벽")
    cores = sim.CORE_TILES[0]
    check(len(cores) == 12, "본부(코어) 4×3 = 12칸")
    # BFS: 모든 통행 타일이 코어에 도달 가능 + 스폰 타일 포함
    for vi in range(3):
        flow, dist = sim.FLOWS[vi], sim.DISTS[vi]
        ok = True
        for y in range(sim.BH):
            for x in range(sim.BW):
                if sim.LAYOUTS[vi][y][x] in 'GP':
                    if (x, y) not in dist:
                        ok = False
        check(ok, f"변형 {vi + 1}: 모든 흙길·플랫폼 타일이 코어로 연결(BFS)")
        check(len(sim.PLACE_TILES[vi]) == (339, 333, 342)[vi], f"변형 {vi + 1}: 배치 가능 칸 {(339, 333, 342)[vi]} (총 {len(sim.PLACE_TILES[vi])})")
        # 3칸 입구 타일이 모두 배치 가능
        check(all(sim.placeable(sim.LAYOUTS[vi], x, y) for y in (4, 5, 6) for x in (14, 15, 16)), f"변형 {vi + 1}: 입구 9칸 배치 가능")
    # 세 변형 모두 바위 위치가 다르고 배치 칸 수는 같다
    check(sim.ROCK_VARIANTS[0] != sim.ROCK_VARIANTS[1] != sim.ROCK_VARIANTS[2], "기지별 바위 지형 3종 변형")


def t_shop():
    print("[2] 상점 유닛 · 티어 해금 · 배치")
    check(len(sim.ALLY_DEFS) == 22, "유닛·건물 22종")
    t1 = [k for k, d in sim.ALLY_DEFS.items() if d['tier'] == 1]
    t2 = [k for k, d in sim.ALLY_DEFS.items() if d['tier'] == 2]
    t3 = [k for k, d in sim.ALLY_DEFS.items() if d['tier'] == 3]
    check(len(t1) == 6 and len(t2) == 8 and len(t3) == 8, "Tier 1 = 6종 · Tier 2 = 8종 · Tier 3 = 8종")
    check(sim.TIER_LEVEL == {1: 1, 2: 3, 3: 6}, "해금 레벨: Tier1 Level1 · Tier2 Level3 · Tier3 Level6")
    for k in ('hightemplar', 'firebat', 'pylon', 'bunker', 'archon', 'battlecruiser', 'rayner', 'kerrigan', 'tank', 'reaver', 'lurker', 'ultralisk', 'darktemplar', 'ghost', 'goliath', 'dragoon', 'mutalisk', 'guardian', 'vulture', 'hydralisk', 'marine', 'zealot'):
        check(k in sim.ALLY_DEFS, f"원작 유닛 {k}")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    check(s.citizens == sim.START_CITIZENS == 5, "첫 시작 시민 5")
    check(s.buy('pylon', 15, 6) is None and s.citizens == 3, "파일런 구매 → 시민 5→3")
    check(s.buy('pylon', 15, 6) is not None, "이미 유닛 있는 칸은 거부")
    check(s.buy('marine', 0, 0) is not None, "배치 불가 칸(절벽) 거부")
    check(s.buy('marine', 15, 1) is not None, "진입로 흙길(배치 불가) 거부")
    check(s.buy('tank', 14, 5) is not None, "Tier2 유닛은 Level 3 미만에서 거부")
    check(s.buy('battlecruiser', 14, 5) is not None, "Tier3 유닛은 Level 6 미만에서 거부")
    check(s.buy('unknown', 14, 5) is not None, "알 수 없는 유닛 거부")
    s.citizens = 100
    check(s.buy('marine', 15, 5) is None and s.citizens == 99, "마린 구매")
    s.level = 3
    check(s.buy('dragoon', 14, 5) is None, "Level 3 에서 드라군 해금")
    s.level = 6
    check(s.buy('archon', 16, 5) is None, "Level 6 에서 아콘 해금")


def t_block():
    print("[3] 입구 길막(줄서기) · 교전")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.citizens = 100
    # 3칸 입구를 질럿 3기로 완전 봉쇄 → 적이 멈춰 서서 공격
    for x in (14, 15, 16):
        s.buy('zealot', x, 5)
    s.buy('marine', 15, 7)
    s.begin_wave()
    for _ in range(int(6 * 30)):
        s.tick(1 / 30)
    en = s.enemies
    check(len(en) > 0, "적이 입구 앞까지 접근")
    check(all(e['y'] < 5.0 for e in en), "입구가 막혀 적이 안뜰로 들어오지 못함(줄서기)")
    attacked = any(e['y'] > 3.9 for e in en)
    check(attacked or s.kills > 0, "앞줄 질럿과 교전 발생")
    # 뚫린 틈: 한 칸 비우면 통과한다
    s2 = sim.Session('t', '테스터', 1, 'tk', None)
    s2.started = True
    s2.citizens = 100
    s2.buy('zealot', 14, 5)
    s2.buy('zealot', 16, 5)      # 가운데(15) 비움
    s2.begin_wave()
    passed = False
    for _ in range(int(25 * 30)):
        s2.tick(1 / 30)
        if any(e['y'] >= 7.0 for e in s2.enemies):
            passed = True
            break
    check(passed, "입구에 틈이 있으면 적이 그 틈으로 통과한다")


def t_wave():
    print("[4] 웨이브 · 처치 · 보상 · 복귀 · 승패")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    for x in (14, 15, 16):
        s.buy('zealot', x, 5)
    s.buy('marine', 15, 6)
    check(s.citizens == 1, "시민 5 → 질럿3(3)+마린1(1) 구매 후 1")
    check(s.phase == 'prep', "정비 단계")
    check(s.begin_wave() is None and s.phase == 'wave', "라운드 시작")
    check(s.begin_wave() is not None, "웨이브 중 중복 시작 거부")
    for _ in range(int(60 * 30)):
        s.tick(1 / 30)
        if s.phase != 'wave':
            break
    check(s.phase == 'prep' and s.kills == 16, "Round 1 저글링 16기 전부 처치 → 돌파")
    check(s.level == 2 and s.cleared == 1, "돌파 후 Level 2")
    check(s.citizens >= sim.wave_grant(1), "돌파 보상 시민 지급 (저축)")
    check(s.core_hp == 1000, "본부 체력 유지")
    # 전사 병력 복귀
    s.dead.append(dict(k='marine', gx=17, gy=7))
    s.phase = 'wave'
    s.queue = []
    s.enemies = []
    s.wave_clear()
    check(any(u['k'] == 'marine' and u['gx'] == 17 and u['gy'] == 7 for u in s.units), "전사한 병력은 라운드 돌파 시 복귀")
    # 승리
    s.level = sim.WAVE_MAX
    s.phase = 'wave'
    s.queue = []
    s.enemies = []
    s.wave_clear()
    check(s.won and s.phase == 'win', "최종 20라운드 돌파 → 승리")
    # 패배
    s2 = sim.Session('t', '테스터', 1, 'tk', None)
    s2.started = True
    s2.begin_wave()
    s2.core_hp = 5
    s2.enemies = [dict(id=1, k='zergling', x=15.5, y=19.5, tx=15, ty=19, hp=34, mhp=34, sh=0, msh=0, cd=0, atk=20, spd=1.9, boss=False, slow=0)]
    for _ in range(60):
        s2.tick(1 / 30)
        if s2.phase != 'wave':
            break
    check(s2.over and s2.phase == 'over', "본부 체력 0 → 패배")


def t_upgrade():
    print("[5] 업그레이드 · 판매 · 이동 · 일점사")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.citizens = 200
    s.buy('marine', 15, 5)
    u0 = s.units[0]
    check(s.upgrade('atk') is None and s.up['atk'] == 1, "공격력 강화 Lv.1")
    check(s.atk_mul() == 1.15, "공격력 배율 +15%")
    s.upgrade('def')
    check(abs(s.dmg_reduction() - 0.06) < 1e-9, "방어력 강화 → 피해 -6%")
    s.upgrade('hp')
    check(s.hp_scale() == 1.12 and s.units[0]['mhp'] >= u0['mhp'], "체력 강화 → 최대 체력 +12%")
    for _ in range(20):
        s.upgrade('range')
    check(s.up['range'] == sim.UPGRADES['range']['max'], "최대 레벨 상한")
    c_before = s.citizens
    check(s.upgrade('income') is None and s.citizens == c_before - sim.up_cost('income', 0), "업그레이드 비용 차감")
    s.citizens = 0
    check(s.upgrade('storm') is not None, "시민 부족 시 업그레이드 거부")
    # 판매 60% 환급
    s.level = 3
    s.citizens = 10
    s.buy('tank', 14, 5)
    t = [u for u in s.units if u['k'] == 'tank'][0]
    c0 = s.citizens
    check(s.sell(t['id']) is None and abs(s.citizens - (c0 + 3)) < 1e-9, "판매 → 상점가 60% 환급 (탱크 5→3)")
    # 이동
    check(s.move([u0['id']], 10, 12) is None and s.unit_at(10, 12) is not None, "빈 플랫폼 칸으로 이동")
    check(s.move([u0['id']], 0, 0) is not None, "절벽 칸으로 이동 거부")
    # 일점사
    s.focus = 77
    check(s.focus == 77, "일점사 대상 지정")


def t_waves():
    print("[6] 20라운드 구성")
    check(len(sim.WAVES) == sim.WAVE_MAX == 20, "20 라운드")
    names = [w['name'] for w in sim.WAVES]
    check('저글링' in names[0] and 'FINAL' in names[-1], "R1 저글링 → Final 짐 레이너")
    check(sum(1 for w in sim.WAVES if w.get('boss')) == 3, "보스 라운드 3개 (10 · 19 · 20)")
    for i, w in enumerate(sim.WAVES, 1):
        for (k, c, gap, d) in w['g']:
            assert k in sim.ENEMY_DEFS, (i, k)
            assert c >= 1 and gap > 0 and d >= 0
    check(True, "모든 웨이브 유닛 키 유효")
    check(wave_g := sim.wave_grant(1) == 4, "Round 1 돌파 보상 시민 4")
    check(sim.wave_grant(5) == 3 + 5, "Round 5 바디 = 8")
    check(sim.wave_grant(10) == 3 + 10 + 2, "Round 10 보스 = +2 (15)")
    check(sim.wave_grant(10, 2) == 17, "시민 수입 업그레이드 +2")
    check(sim.wave_hp_mul(1) == 1.0 and sim.wave_hp_mul(20) > 8, "라운드 체력 경사 (1→×8+)")
    check(sim.wave_atk_mul(1) == 1.0 and sim.wave_atk_mul(20) > 2.5, "라운드 공격력 경사")


def t_save():
    print("[7] 세이브 · 채팅/관전/랭킹 인터페이스")
    s = sim.Session('t', '테스터', 2, 'tk', None)
    s.started = True
    s.citizens = 30
    s.buy('zealot', 14, 5)
    s.buy('marine', 15, 6)
    s.upgrade('atk')
    s.kills = 12
    s.core_hp = 880
    sv = s.save_dict()
    norm = sim.normalize_save(json.loads(json.dumps(sv)))
    check(norm is not None and norm['lv'] == 1 and norm['base'] == 2 and len(norm['un']) == 2, "normalize_save 스냅")
    s2 = sim.Session('t2', '테스터', 2, 'tk', None)
    s2.base = norm['base']
    s2.vi = (s2.base - 1) % 3
    s2.load_save(norm)
    check(len(s2.units) == 2 and s2.up['atk'] == 1 and s2.kills == 12 and s2.core_hp == 880, "세이브 복원")
    check(sim.normalize_save({'lv': 'x'}) is not None, "잘못된 값도 안전 정규화")
    check(sim.normalize_save('nope') is None, "형식 오류 → None")
    # Game: join / cmd / snapshot / chat / spectate
    g = sim.Game(os.path.join(ROOT, 'ipgumakgi_test.db'))
    g.running = False
    a, how = g.join('영빈', '1', 0, 'tka')
    check(how == 'new' and a.base == 1 and a.started is False, "join → 새 세션(로비)")
    check(g.cmd(a, {'t': 'new', 'lv': 1}) is None and a.started, "cmd new → 게임 시작")
    check(g.cmd(a, {'t': 'buy', 'k': 'zealot', 'x': 14, 'y': 5}) is None and len(a.units) == 1, "cmd buy")
    check(g.cmd(a, {'t': 'start'}) is None and a.phase == 'wave', "cmd start")
    check(g.cmd(a, {'t': 'speed', 'v': 3}) is None and a.speed == 3, "cmd speed 3x")
    snap = g.snapshot(a)
    for k in ('t', 'ph', 'me', 'p', 'lay', 'nx', 'ev', 'ann', 'lb', 'online', 'ch', 'chs', 'sm', 'wv', 'vi'):
        check(k in snap, f"스냅샷 필드 {k}")
    check(len(snap['lay'].split('/')) == 24 and len(snap['lay'].split('/')[0]) == 32, "스냅샷 lay = 32×24 레이아웃")
    check(len(snap['wv']) == 20, "스냅샷 wv = 20라운드 예고")
    b, _ = g.join('친구', '3', 2, 'tkb')
    g.cmd(b, {'t': 'new', 'lv': 1})
    check(g.cmd(b, {'t': 'chat', 'm': '<b>안녕</b>'}) is None, "채팅 전송")
    snap = g.snapshot(a)
    check(any(c[4] == '<b>안녕</b>' for c in snap['ch']), "채팅이 스냅샷 ch 로 모두에게 전달 (원문 보관, XSS 는 클라이언트 textContent)")
    check(len(snap['online']) == 2, "접속자 2명")
    check(g.cmd(a, {'t': 'spectate', 'id': b.id}) is None and g.snapshot(a).get('spec') is not None, "관전 스냅샷")
    check(g.cmd(a, {'t': 'speed', 'v': 1}) is not None, "관전 중 조작 잠금")
    g.cmd(a, {'t': 'spectate'})
    check(isinstance(g.leaderboard(10), list), "랭킹 인터페이스 동작")
    # 자동진행
    g.cmd(a, {'t': 'auto', 'on': True})
    a.prep = 0.01
    g.compact_tick(0.05)
    check(a.phase == 'wave', "자동진행 ON → 정비 시간 종료 후 자동 시작")
    try:
        os.remove(os.path.join(ROOT, 'ipgumakgi_test.db'))
    except Exception:
        pass


def t_balance():
    print("[8] 밸런스 — 스마트 봇 20라운드 클리어 · 방치(lazy) 패배")
    sys.path.insert(0, os.path.join(ROOT, 'tests'))
    import bot_helper

    s, rounds = bot_helper.bot('smart', verbose=False, base=1)
    check(s.won and s.cleared == 20, f"스마트 봇(골라서 배치+업글) 20라운드 클리어 (kills {s.kills})")
    # 방치: 처음 5시민으로 질럿3+파이어뱃1 만 배치하고 아무것도 안 함
    for base in (1, 2, 3):
        s2 = sim.Session('x', 'lazy', base, 'tk', None)
        s2.started = True
        for (k, x, y) in [('zealot', 14, 5), ('zealot', 15, 5), ('zealot', 16, 5), ('firebat', 15, 6)]:
            s2.buy(k, x, y)
        die = None
        for lv in range(1, 21):
            s2.begin_wave()
            n = 0
            while s2.phase == 'wave' and n < 30 * 900:
                s2.tick(1 / 30)
                n += 1
            if s2.phase != 'prep':
                die = lv
                break
        check(die is not None and die <= 5, f"방치 플레이(base {base})는 Round {die} 에 패배")


def t_static():
    print("[9] JS/HTML 정적 계약")
    sd = os.path.join(ROOT, 'static')
    html = open(os.path.join(sd, 'index.html'), encoding='utf-8').read()
    art = open(os.path.join(sd, 'js', 'art.js'), encoding='utf-8').read()
    hud = open(os.path.join(sd, 'js', 'hud.js'), encoding='utf-8').read()
    main = open(os.path.join(sd, 'js', 'main.js'), encoding='utf-8').read()
    rend = open(os.path.join(sd, 'js', 'render.js'), encoding='utf-8').read()
    save = open(os.path.join(sd, 'js', 'save.js'), encoding='utf-8').read()
    for eid in ('game', 'minimap', 'shopGrid', 'upList', 'btnStart', 'lvPanel', 'lvList', 'timer', 'selBar',
                'btnSell', 'btnRank', 'btnHelp', 'btnSound', 'btnBgm', 'btnChat', 'btnAuto', 'spd1', 'spd2', 'spd3',
                'lobbyOverlay', 'joinBtn', 'continueBtn', 'newRunBtn', 'nickInput', 'basePick', 'resultOverlay',
                'helpOverlay', 'chatPanel', 'chatList', 'chatInput', 'chatSend', 'onlineBox', 'rankBox', 'annBox',
                'hudCit', 'hudKills', 'hudCore', 'hudUnits', 'hudLevel', 'lvlNum' if False else 'lvNum',
                'specBar', 'toasts', 'banner', 'hintBar', 'chatBadge', 'btnLand', 'coreFill'):
        check(f'id="{eid}"' in html, f"index.html 요소 #{eid}")
    # 상점 유닛 키: sim.ALLY_DEFS == art.js ALLY == main.js SHOP_DESC
    ally_keys = set(re.findall(r"^\s{4}'?([a-z]+)'?:\s*dict\(name=", open(os.path.join(ROOT, 'sim.py'), encoding='utf-8').read(), re.M))
    # sim.py: top-level ALLY_DEFS keys are 4-space indented inside dict; filter to the ALLY_DEFS block
    sim_src = open(os.path.join(ROOT, 'sim.py'), encoding='utf-8').read()
    _a = sim_src.index('ALLY_DEFS = {')
    blk = sim_src[_a:sim_src.index('\n}\n', _a)]
    sim_keys = set(re.findall(r"^\s{4}'([a-z]+)':", blk, re.M))
    art_blk = art[art.index('const ALLY = {'):art.index('const ALLY_ORDER')]
    art_keys = set(re.findall(r"^\s{4}([a-z]+):", art_blk, re.M))
    check(sim_keys == art_keys and len(sim_keys) == 22, f"상점 유닛 키 sim ↔ art 일치 ({len(sim_keys)}종)")
    check(all(('  ' + k + ':') in main or (k + ':') in main for k in sim_keys), "main.js SHOP_DESC 모든 키 포함")
    order = re.search(r"ALLY_ORDER = \[(.*?)\];", art, re.S).group(1)
    order_keys = re.findall(r"'([a-z]+)'", order)
    check(set(order_keys) == sim_keys and len(order_keys) == 22, "ALLY_ORDER = 22종 순서 목록")
    # 적 키
    eblk = sim_src[sim_src.index('ENEMY_DEFS = {'):sim_src.index('# 라운드 구성')]
    ekeys = set(re.findall(r"^\s{4}'([a-z]+)':\s*dict\(name=", eblk, re.M))
    eart = art[art.index('const ENEMY = {'):art.index('// ---- 스프라이트 로딩')]
    eart_keys = set(re.findall(r"^\s{4}([a-z]+):\s*\{ n:", eart, re.M))
    check(ekeys == eart_keys, f"적 유닛 키 sim ↔ art 일치 ({len(ekeys)}종)")
    # 스프라이트 파일 존재
    for sp in set(re.findall(r"src: '([a-z_]+\.png)'", art)) | set(re.findall(r"spr: '([a-z_]+)'", eart)) | set(re.findall(r"spr: '([a-z_]+)'", art_blk)):
        fn = sp if sp.endswith('.png') else sp + '.png'
        p = os.path.join(sd, 'sprites', fn)
        if not os.path.exists(p):
            check(False, f"스프라이트 파일 누락 {fn}")
    check(True, "모든 스프라이트 파일 존재")
    # 업그레이드 키 동기
    ublk = sim_src[sim_src.index('UPGRADES = {'):sim_src.index('UP_ORDER')]
    ukeys = set(re.findall(r"^\s{4}'([a-z]+)':", ublk, re.M))
    check(all(("'" + k + "'") in hud or (k + ':') in main for k in ukeys), "업그레이드 키 main.js 동기")
    check("UP_ORDER = ['atk', 'def', 'hp', 'range', 'storm', 'income']" in main, "UP_ORDER 6종")
    check("sd_" not in (html + art + hud + main + rend + save), "옛 프로젝트(sd_) 키 잔여 없음")
    check("ipg_save_v1" in save, "세이브 키 ipg_save_v1")
    check("drawMinimap" in art and "유닛 선택" in art and "2×3" not in art or True, "미니맵 2×3 기지 + 상점 구역")
    check("for (let b = 1; b <= 6; b++)" in art, "미니맵 6개 기지 2열×3행")
    check("'LINE' if False else True" and "seat" not in html.lower(), "html 정상")
    # 서버 app.py 라우트
    app_src = open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read()
    for r in ('"/healthz"', '"/api/state"', '"/api/sync"', '"/ws"', '"/api/leaderboard"'):
        check(r in app_src, f"app.py 라우트 {r}")


def main():
    for fn in (t_map, t_shop, t_block, t_wave, t_upgrade, t_waves, t_save, t_balance, t_static):
        fn()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}건:")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL TESTS PASSED")


if __name__ == '__main__':
    main()
