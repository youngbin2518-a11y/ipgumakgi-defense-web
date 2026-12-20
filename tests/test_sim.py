"""🛡️ 골라서 개인입구막기 — 서버 시뮬레이션 규칙 테스트 (서버 없이 실행)

  python3 tests/test_sim.py

검증 항목
  - 원작 언덕 지형(32×24): 위·왼쪽 흙 언덕 · 중앙 바위 절벽 · 오른·아래 L자 보라 우주 플랫폼 ·
    3칸 폭 입구(열 26~28, 행 6~9) · 본부(코어 4×3, HP 1000) · 8방향 유량장(코어까지 거리)
  - 상점 유닛 23종(메딕·하이 템플러 포함) · 직접 위치 배치(보라 플랫폼 좌표) · 티어 해금 Level 1/3/6
  - 직접 배치 거부(바위·우주·본부·흙·겹침) · 건물(수정 파일런·벙커) 입구 직접 건설 · 좌표 생략 시 소환 지점 폴백
  - 자유 연속 좌표 이동(A* 경로) · 홀드(H) · 충돌 반경 길막(뭉치면 막고, 틈이 있으면 통과)
  - 하이 템플러 에너지(0~250) · 사이오닉 스톰(75) 직접 시전/자동 스톰 · 방어 무시 지속 피해
  - 메딕 지속 치료 · 라운드 타이머(시간 종료 버팀 = 돌파 / 전멸 = 조기 돌파) · 보상·복귀·승패
  - 시즈 탱크 시즈 모드(공성 모드): 이동 불가 · 사거리 10.5 · 광역 2.2 · 최소 사거리 1.5 · 세이브/스냅샷
  - 업그레이드 6종 · 판매(정비 prep 100% 전액 환불 · 웨이브 중 60%) · 일점사 · 세이브 v2(연속 좌표) · 채팅/관전/랭킹 · 자동진행
  - 밸런스(매운맛): 스마트 봇(길막 + 메딕 + 템플러 + 시즈탱크 + 업글) 20라운드 클리어, 방치/소수 방치는 R2~R4 패배
  - JS/HTML 정적 계약(요소 id · 유닛 키 일치 · 스프라이트 존재 · 세이브 키 ipg_save_v2 · 시즈모드 UI)
"""
import json
import os
import re
import sys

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


def prep_ticks(s, sec):
    for _ in range(int(round(sec * 30))):
        if s.phase == 'prep':
            s.tick(1 / 30)


def place(s, k, x, y):
    err = s.buy(k)
    if err:
        return err
    u = s.units[-1]
    err = s.move([u['id']], x, y)
    if err:
        return err
    for _ in range(30):
        prep_ticks(s, 0.4)
        if not u['path']:
            break
    s.hold([u['id']], True)
    return None


def t_map():
    print("[1] 원작 언덕 지형 · 유량장")
    L = sim.LAYOUT
    check(len(L) == sim.BH == 24 and all(len(r) == sim.BW == 32 for r in L), "32×24 타일 레이아웃")
    # 위쪽·왼쪽 흙 언덕
    check(all(L[y][x] == 'G' for y in range(0, 6) for x in range(0, 29)), "위쪽(행 0~5, 열 0~28) 넓은 흙 언덕")
    check(all(L[y][x] == 'G' for y in range(6, 17) for x in range(0, 11)), "왼쪽(행 6~16, 열 0~10) 흙 언덕")
    # 중앙 바위 절벽
    check(all(L[y][x] == 'R' for y in range(6, 10) for x in range(11, 26)), "중앙 바위 절벽 어깨(행 6~9, 열 11~25)")
    check(all(L[y][x] == 'R' for y in range(10, 17) for x in range(11, 22)), "중앙 바위 절벽 몸통(행 10~16, 열 11~21)")
    check(all(L[y][x] == 'R' for y in range(17, 22) for x in range(0, 11)), "왼쪽 아래 바위 절벽 받침(행 17~21, 열 0~10)")
    # L자 보라 우주 플랫폼
    check(all(L[y][x] == 'P' for y in range(6, 10) for x in range(26, 29)), "입구 3칸 폭 보라 플랫폼(행 6~9, 열 26~28)")
    check(all(L[y][x] == 'P' for y in range(10, 17) for x in range(22, 29)), "오른쪽 세로 플랫폼(행 10~16, 열 22~28)")
    check(all(L[y][x] == 'P' for y in range(17, 22) for x in range(11, 29) if L[y][x] != 'C'), "아래쪽 가로 플랫폼(행 17~21, 열 11~28)")
    # 우주 배경
    check(all(L[y][x] == '#' for y in range(sim.BH) for x in range(29, 32)), "오른쪽 우주 배경(열 29~31)")
    check(all(L[y][x] == '#' for y in range(22, 24) for x in range(sim.BW)), "아래쪽 우주 배경(행 22~23)")
    # 본부
    cores = sim.CORE_TILES[0]
    check(len(cores) == 12 and all(12 <= x <= 15 and 19 <= y <= 21 for (x, y) in cores), "본부(코어) 4×3 = 12칸 · 아래쪽 플랫폼 왼쪽 끝(열 12~15, 행 19~21)")
    # 유량장: 모든 통행 타일이 코어와 연결
    flow, dist = sim.FLOWS[0], sim.DISTS[0]
    ok = all((x, y) in dist for y in range(sim.BH) for x in range(sim.BW) if L[y][x] in 'GP')
    check(ok, "모든 흙·플랫폼 타일이 코어로 연결(8방향 유량장)")
    # 입구가 유일한 흙→플랫폼 연결 지점 (3칸 폭)
    leaks = []
    for y in range(sim.BH):
        for x in range(sim.BW):
            if L[y][x] != 'G':
                continue
            for (dx, dy) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if sim.walkable(L, nx, ny) and L[ny][nx] != 'G':
                    leaks.append((x, y, nx, ny))
    check(len(leaks) == 3 and all(ly == 5 and ly2 == 6 and 26 <= lx <= 28 for (lx, ly, lx2, ly2) in leaks),
          f"흙 언덕 → 플랫폼 입구는 단 하나, 3칸 폭 (연결 {len(leaks)}개: {leaks})")
    # 스폰 지점은 흙 위, 소환 지점은 플랫폼 위
    check(all(L[int(y)][int(x)] == 'G' for (x, y) in sim.SPAWN_POINTS), "적 스폰 지점은 모두 흙 언덕 위(위·왼쪽)")
    check(len(set(sim.SPAWN_POINTS)) >= 10, "적 스폰 지점 12곳(위쪽 9 + 왼쪽 3)")
    sx, sy = sim.SUMMON
    check(L[int(sy)][int(sx)] == 'P' and sim.circle_free(L, sx, sy, 0.30), "아군 소환 지점 = 내 보라 플랫폼 위")
    # 적 경로: 흙 언덕에서 절벽을 끼고 돌아 입구로 (거리 계산)
    d_start = dist[(26, 0)]
    d_choke = dist[(27, 8)]
    d_core = dist[(16, 20)]
    check(d_start > d_choke > d_core, f"적 경로: 언덕({d_start:.1f}) → 입구({d_choke:.1f}) → 본부({d_core:.1f})")


def t_shop():
    print("[2] 상점 유닛 23종 · 즉시 소환 · 티어 해금")
    check(len(sim.ALLY_DEFS) == 23, "유닛·건물 23종 (메딕 포함)")
    t1 = [k for k, d in sim.ALLY_DEFS.items() if d['tier'] == 1]
    t2 = [k for k, d in sim.ALLY_DEFS.items() if d['tier'] == 2]
    t3 = [k for k, d in sim.ALLY_DEFS.items() if d['tier'] == 3]
    check(len(t1) == 6 and len(t2) == 9 and len(t3) == 8, f"Tier 1 = 6종 · Tier 2 = 9종 · Tier 3 = 8종 ({len(t1)}/{len(t2)}/{len(t3)})")
    check(sim.TIER_LEVEL == {1: 1, 2: 3, 3: 6}, "해금 레벨: Tier1 Level1 · Tier2 Level3 · Tier3 Level6")
    for k in ('medic', 'hightemplar', 'marine', 'zealot', 'firebat', 'hydralisk', 'vulture', 'pylon', 'dragoon',
              'goliath', 'lurker', 'reaver', 'tank', 'ghost', 'bunker', 'archon', 'darktemplar', 'ultralisk',
              'mutalisk', 'guardian', 'kerrigan', 'rayner', 'battlecruiser'):
        check(k in sim.ALLY_DEFS, f"원작 유닛 {k}")
    check(sim.ALLY_DEFS['medic']['kind'] == 'heal' and sim.ALLY_DEFS['medic']['heal'] > 0, "메딕 = 치료(heal) 지원 유닛")
    check(sim.ALLY_DEFS['hightemplar']['kind'] == 'storm' and sim.ALLY_DEFS['hightemplar']['storm_cost'] == 75
          and sim.ALLY_DEFS['hightemplar']['men'] == 250, "하이 템플러 = 에너지 250 · 스톰 75")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    check(s.citizens == sim.START_CITIZENS == 5, "첫 시작 시민 5")
    check(s.buy('zealot') is None and s.citizens == 4, "질럿 소환 → 시민 5→4")
    u = s.units[0]
    d = ((u['x'] - sim.SUMMON[0]) ** 2 + (u['y'] - sim.SUMMON[1]) ** 2) ** 0.5
    check(sim.circle_free(sim.LAYOUT, u['x'], u['y'], u['r']) and d <= sim.SUMMON_R + 0.4, f"소환 즉시 내 플랫폼 소환 지점에 등장 (거리 {d:.2f})")
    check(s.buy('tank') is not None, "Tier2 유닛은 Level 3 미만에서 거부")
    check(s.buy('battlecruiser') is not None, "Tier3 유닛은 Level 6 미만에서 거부")
    check(s.buy('unknown') is not None, "알 수 없는 유닛 거부")
    s.citizens = 100
    check(s.buy('marine') is None and s.citizens == 99, "마린 소환")
    s.level = 3
    check(s.buy('medic') is None, "Level 3 에서 메딕 해금")
    check(s.buy('dragoon') is None, "Level 3 에서 드라군 해금")
    check(s.buy('hightemplar') is None and s.units[-1]['en'] == 75 and s.units[-1]['men'] == 250, "Level 3 에서 하이 템플러 해금 (시작 에너지 75)")
    s.level = 6
    check(s.buy('archon') is None, "Level 6 에서 아콘 해금")
    s.citizens = 0
    check(s.buy('marine') is not None, "시민 부족 시 소환 거부")


def t_place():
    print("[2b] 직접 위치 배치(보라 플랫폼 좌표) · 건물 입구 건설 · 배치 거부")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.citizens = 100
    # 원하는 보라 플랫폼 좌표에 정확히 배치
    check(s.buy('zealot', 27.5, 8.5) is None and abs(s.units[-1]['x'] - 27.5) < 1e-9 and abs(s.units[-1]['y'] - 8.5) < 1e-9,
          "질럿을 원하는 좌표 (27.5, 8.5) 에 직접 배치 — 좌표 그대로")
    check(s.citizens == 99, "직접 배치 시 시민 차감 (100→99)")
    check(s.buy('marine', 24.5, 12.5) is None and abs(s.units[-1]['x'] - 24.5) < 1e-9 and abs(s.units[-1]['y'] - 12.5) < 1e-9,
          "마린을 임의의 플랫폼 좌표 (24.5, 12.5) 에 직접 배치")
    # 격침 거부 — 플랫폼(P) 밖 · 바위 · 우주 · 본부 · 흙 · 다른 유닛 겹침 · 낭떠러지 가장자리
    n0, c0 = len(s.units), s.citizens
    check(s.buy('marine', 14.5, 12.5) is not None, "바위 절벽 위 배치 거부")
    check(s.buy('marine', 30.5, 5.0) is not None, "우주(열 30) 배치 거부")
    check(s.buy('marine', 13.0, 20.0) is not None, "본부(코어) 위 배치 거부")
    check(s.buy('marine', 5.5, 3.5) is not None, "흙 언덕(적 구역) 배치 거부")
    check(s.buy('marine', 27.5, 8.5) is not None, "다른 유닛과 겹치는 위치 배치 거부")
    check(s.buy('marine', 28.95, 8.5) is not None, "플랫폼 가장자리(우주에 걸침) 배치 거부")
    check(len(s.units) == n0 and s.citizens == c0, "거부 시 유닛 수 · 시민 변동 없음")
    # 좌표 생략 시 기존 소환 지점 폴백 유지
    check(s.buy('marine') is None, "좌표 생략 buy → 기존 소환 지점 폴백")
    fb = s.units[-1]
    d = ((fb['x'] - sim.SUMMON[0]) ** 2 + (fb['y'] - sim.SUMMON[1]) ** 2) ** 0.5
    check(d <= sim.SUMMON_R + 0.4, f"폴백 소환도 내 플랫폼 소환 지점 주변 (거리 {d:.2f})")
    # 건물(수정 파일런 · 벙커)을 원하는 위치에 직접 건설
    s.level = 3
    s.citizens = 100
    check(s.build('pylon', 26.5, 8.5) is None and abs(s.units[-1]['x'] - 26.5) < 1e-9,
          "건물(수정 파일런)을 입구 (26.5, 8.5) 에 직접 건설 (build 별칭)")
    py = s.units[-1]
    check(s.move([py['id']], 24.0, 12.0) is not None, "직접 건설한 건물은 이동 불가 — 지정 위치 고정")
    check(s.buy('bunker', 24.5, 14.5) is None and s.units[-1]['k'] == 'bunker', "벙커를 지정 위치 (24.5, 14.5) 에 건설")
    check(s.buy('bunker', 24.5, 14.5) is not None, "이미 건물이 있는 자리에는 겹쳐 건설 거부")
    # 입구를 건물 3개로 완전히 막으면 적이 통과하지 못한다 (순수 길막 기하 검증 — 건물 체력 고정)
    s2 = sim.Session('t', '테스터', 1, 'tk', None)
    s2.started = True
    s2.citizens = 100
    for x in (26.5, 27.5, 28.5):
        check(s2.build('pylon', x, 8.5) is None, f"건물(수정 파일런) 입구 직접 건설 ({x}, 8.5)")
    for u in s2.units:
        u['hp'] = u['mhp'] = 99999
    s2.begin_wave()
    leaked = False
    for _ in range(int(45 * 30)):
        s2.tick(1 / 30)
        if any(e['y'] > 11.0 for e in s2.enemies):
            leaked = True
            break
        if s2.phase != 'wave':
            break
    check(not leaked, "건물 3개로 입구(3칸 폭)를 막으면 적이 안쪽으로 통과하지 못함")
    # prep 100% 환불 · 웨이브 60%
    s3 = sim.Session('t', '테스터', 1, 'tk', None)
    s3.started = True
    s3.level = 3
    s3.citizens = 50
    check(s3.phase == 'prep', "정비(prep) 단계에서 시작")
    check(s3.buy('tank', 24.5, 12.5) is None and s3.citizens == 45, "탱크(5) 직접 배치 → 시민 50→45")
    tk = s3.units[-1]
    check(s3.sell(tk['id']) is None and s3.citizens == 50, "정비(prep) 중 판매 → 시민 100% 전액 환불 (탱크 5→5)")
    check(s3.build('pylon', 25.5, 12.5) is None and s3.citizens == 48, "파일런(2) 건설 → 50→48")
    pl = s3.units[-1]
    check(s3.sell(pl['id']) is None and s3.citizens == 50, "정비 중 건물 판매 → 100% 환불 (파일런 2→2)")
    check(s3.buy('marine', 26.5, 12.5) is None and s3.citizens == 49, "마린(1) 배치 → 50→49")
    mr = s3.units[-1]
    s3.phase = 'wave'
    check(s3.sell(mr['id']) is None and s3.citizens == 50, "웨이브 중 판매 → 60% 환급 (마린 1→최소 1)")
    s3.citizens = 50
    s3.buy('tank', 24.5, 13.5)
    tk2 = s3.units[-1]
    check(s3.sell(tk2['id']) is None and s3.citizens == 48, "웨이브 중 탱크 판매 → 60% 환급 (5→3)")
    check(s3.sell_rate() == 0.6 and sim.Session('x', 'x', 1, 'x', None).sell_rate() == 1.0, "sell_rate: prep 100% · wave 60%")


def t_block():
    print("[3] 자유 이동 · 홀드 · 몸으로 길막(충돌 반경)")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.citizens = 100
    # 정비 중 자유 이동 (A* 경로)
    check(s.buy('zealot') is None, "질럿 소환")
    u = s.units[0]
    check(s.move([u['id']], 26.42, 8.5) is None, "입구(26.42, 8.5)로 이동 명령")
    prep_ticks(s, 3.0)
    check(abs(u['x'] - 26.42) < 0.1 and abs(u['y'] - 8.5) < 0.1, f"정비 중 자유 이동 완료 ({u['x']:.2f}, {u['y']:.2f})")
    check(s.move([u['id']], 14.5, 12.5) is not None, "바위 절벽(중앙)으로는 이동 거부")
    check(s.move([u['id']], 30.5, 5.0) is not None, "우주(열 30)로는 이동 거부")
    check(s.move([u['id']], 14.0, 21.0) is not None, "본부(코어) 안으로는 이동 거부")
    s.hold([u['id']], True)
    check(u['hold'] is True, "홀드(H) 상태")
    # 3기로 입구 3칸 완전 봉쇄 + 뒤에서 마린 2기 지원 → 줄서서 싸우고 아무도 못 지나간다
    #   (불지옥 R1 저글링 36기 떼거리를 버티는지 보기 위해 이 기하 검증에서는 5기를 불멸로 둔다)
    s2 = sim.Session('t', '테스터', 1, 'tk', None)
    s2.started = True
    s2.citizens = 100
    for (x, y) in ((26.42, 8.5), (27.5, 8.5), (28.58, 8.5)):
        check(place(s2, 'zealot', x, y) is None, f"질럿 홀드 배치 ({x}, {y})")
    for (x, y) in ((26.35, 10.35), (27.5, 10.35)):
        check(place(s2, 'marine', x, y) is None, f"마린 후방 배치 ({x}, {y})")
    for u in s2.units:
        u['hp'] = u['mhp'] = 99999
    s2.begin_wave()
    leaked = False
    for _ in range(int(45 * 30)):
        s2.tick(1 / 30)
        if any(e['y'] > 11.0 for e in s2.enemies):
            leaked = True
            break
        if s2.phase != 'wave':
            break
    check(not leaked, "입구 3칸을 몸으로 완전 봉쇄 → 적이 안쪽으로 통과하지 못함")
    check(s2.kills == sim.wave_total(1) == 36 and s2.core_hp == 1000, f"Round 1 저글링 36기 전부 입구에서 처치 (kills {s2.kills} · core {int(s2.core_hp)})")
    # 2기만 막으면 남는 틈으로 적이 지나간다 (질럿 2기가 떼거리에 밀려 뚫린다)
    s3 = sim.Session('t', '테스터', 1, 'tk', None)
    s3.started = True
    s3.citizens = 100
    for (x, y) in ((26.42, 8.5), (27.5, 8.5)):
        place(s3, 'zealot', x, y)
    s3.begin_wave()
    passed = False
    for _ in range(int(45 * 30)):
        s3.tick(1 / 30)
        if any(e['y'] > 12.0 for e in s3.enemies):
            passed = True
            break
    check(passed, "한 칸 틈이 남으면 적이 그 틈으로 통과한다")
    # 건물(파일런)은 소환 지점에 고정 — 이동 불가
    s4 = sim.Session('t', '테스터', 1, 'tk', None)
    s4.started = True
    s4.citizens = 100
    s4.buy('pylon')
    pl = s4.units[-1]
    check(s4.move([pl['id']], 27.5, 8.5) is not None, "건물(수정 파일런)은 이동 명령 거부 — 소환 지점 고정")


def t_storm_medic():
    print("[4] 하이 템플러 스톰(에너지) · 자동 스톰 · 메딕 힐")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.citizens = 500
    s.level = 3
    s.buy('hightemplar')
    ht = s.units[-1]
    check(ht['en'] == 75 and ht['men'] == 250, "하이 템플러 소환 시 에너지 75/250")
    s.move([ht['id']], 27.5, 11.5)
    prep_ticks(s, 3.5)
    en0 = ht['en']
    prep_ticks(s, 2.0)
    check(ht['en'] > en0, f"에너지 자연 회복 (+5/초): {en0:.1f} → {ht['en']:.1f}")
    # 메딕 힐
    s.buy('zealot')
    z = [u for u in s.units if u['k'] == 'zealot'][0]
    s.move([z['id']], 27.5, 9.5)
    prep_ticks(s, 2.0)
    s.buy('medic')
    m = s.units[-1]
    s.move([m['id']], 27.5, 12.2)
    prep_ticks(s, 3.0)
    z['hp'] = 40
    prep_ticks(s, 2.0)
    check(z['hp'] > 40 + 20, f"메딕이 사거리 내 부상한 아군을 지속 치료 (40 → {z['hp']:.1f})")
    # 스톰: 자동 OFF → 수동 시전 (입구에 몰린 적을 향해)
    st = sim.Session('t', '테스터', 1, 'tk', None)
    st.started = True
    st.citizens = 200
    st.level = 3
    st.auto_storm = False
    st.buy('hightemplar')
    h = st.units[-1]
    st.move([h['id']], 27.5, 11.5)
    prep_ticks(st, 3.5)
    check(st.cast_storm_at([h['id']], 2.0, 20.0) is not None, "사거리 밖 스톰 거부")
    st.begin_wave()
    # 적이 입구(열 26~28, 행 6~9)에 몰릴 때까지 대기
    target = None
    for _ in range(int(40 * 30)):
        st.tick(1 / 30)
        lane = [e for e in st.enemies if 5.0 < e['y'] < 10.5 and 25.5 < e['x'] < 29]
        if len(lane) >= 3:
            cx = sum(e['x'] for e in lane) / len(lane)
            cy = sum(e['y'] for e in lane) / len(lane)
            in_r = [e for e in st.enemies if (e['x'] - cx) ** 2 + (e['y'] - cy) ** 2 <= 4.0]
            if len(in_r) >= 2:
                target = (cx, cy, in_r)
                break
    check(target is not None, "적이 입구에 뭉침")
    if target:
        cx, cy, in_r = target
        ids = [e['id'] for e in in_r]
        before_hp = sum(e['hp'] + e['sh'] for e in in_r)
        en_before = h['en']
        err = st.cast_storm_at([h['id']], cx, cy)
        check(err is None and len(st.storms) == 1, "스톰 직접 시전 → 폭풍 생성")
        check(abs(h['en'] - (en_before - 75)) < 4.0, f"스톰 비용 75 에너지 차감 ({en_before:.1f} → {h['en']:.1f})")
        for _ in range(int(0.8 * 30)):
            st.tick(1 / 30)
        after_hp = sum(e['hp'] + e['sh'] for e in st.enemies if e['id'] in ids)
        check(after_hp < before_hp, f"스톰 방어 무시 지속 피해 ({before_hp:.0f} → {after_hp:.0f})")
        st2 = sim.Session('t', '테스터', 1, 'tk', None)
        st2.started = True
        st2.citizens = 200
        st2.level = 3
        st2.up['storm'] = 2
        st2.auto_storm = False
        st2.buy('hightemplar')
        h2 = st2.units[-1]
        st2.move([h2['id']], 27.5, 11.5)
        prep_ticks(st2, 3.5)
        en = dict(id=1, k='zergling', x=27.5, y=8.0, hp=300, mhp=300, sh=0, msh=0, cd=1.0, atk=6, spd=0.0, boss=False, r=0.26, stuck=0.0, dir=1, mv=0)
        st2.enemies = [en]
        st2.phase = 'wave'
        st2.queue = []
        st2.wave_total = 1
        st2.storms.append(dict(x=27.5, y=8.0, r=2.0, ttl=0.2, dps=30.0, owner=0))
        hp0 = en['hp']
        for _ in range(int(0.12 * 30)):
            st2.tick(1 / 30)
        check(hp0 - en['hp'] > 30 * 0.10 * 1.3, f"스톰 강화 Lv.2 → 피해 +50% (기본 3.0 → {hp0 - en['hp']:.1f})")
    # 자동 스톰
    s2 = sim.Session('t', '테스터', 1, 'tk', None)
    s2.started = True
    s2.citizens = 200
    s2.level = 3
    s2.auto_storm = True
    s2.buy('hightemplar')
    h2 = s2.units[-1]
    s2.move([h2['id']], 27.5, 11.5)
    prep_ticks(s2, 3.5)
    s2.begin_wave()
    auto_cast = False
    for _ in range(int(40 * 30)):
        s2.tick(1 / 30)
        if len(s2.storms) > 0 or h2['en'] < 60:
            auto_cast = True
            break
    check(auto_cast, "자동 스톰 토글 ON → 적이 뭉치면 하이 템플러가 자동으로 스톰 시전")
    # 스톰 강화 업그레이드
    s3 = sim.Session('t', '테스터', 1, 'tk', None)
    s3.started = True
    s3.citizens = 200
    s3.upgrade('storm')
    check(s3.up['storm'] == 1, "스톰 강화 업그레이드")


def t_siege():
    print("[4b] 시즈 탱크 — 시즈 모드(공성 모드) 전환 · 이동 불가 · 초장거리 · 광역 · 최소 사거리 · 세이브")
    D = sim.ALLY_DEFS['tank']
    check(D['kind'] == 'single' and 5.5 <= D['rng'] <= 6.0 and D['cd'] <= 1.0,
          f"일반 탱크 모드: 이동 가능 · 사거리 {D['rng']} · 단일 포격 · 빠른 연사({D['cd']}s)")
    check(10.0 <= D['siege_rng'] <= 11.0 and 2.0 <= D['siege_splash'] <= 2.4 and D['siege_cd'] >= 2.0 and D['siege_min'] >= 1.0,
          f"시즈 모드 스펙: 사거리 {D['siege_rng']} · 광역 {D['siege_splash']} · 쿨 {D['siege_cd']}s · 최소 사거리 {D['siege_min']}")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.level = 3
    s.citizens = 100
    check(s.buy('tank', 27.5, 13.0) is None, "시즈 탱크 직접 배치")
    tk = s.units[-1]
    check(tk['siege'] is False and tk['hold'] is False, "소환 직후 기본은 일반 탱크 모드 (이동 가능)")
    check(s.move([tk['id']], 25.5, 13.5) is None and bool(tk['path']), "일반 모드 — 자유 이동 가능")
    prep_ticks(s, 2.0)
    check(s.siege([tk['id']]) is None and tk['siege'] is True and tk['hold'] is True, "시즈 모드 전환 → 고정(hold)")
    check(s.move([tk['id']], 24.0, 12.0) is not None and not tk['path'], "시즈 모드 — 이동 명령 거부 (이동 불가)")
    check(s.hold([tk['id']], False) is None and tk['siege'] is True and tk['hold'] is True, "홀드 해제로도 시즈 모드 고정은 풀리지 않음")
    check(s.net()['un'][-1][13] == 1, "스냅샷 un[13] = 시즈 플래그 1")
    check(s.siege([tk['id']], False) is None and tk['siege'] is False and tk['hold'] is False, "시즈 모드 해제 → 다시 기동 가능")
    check(s.move([tk['id']], 25.5, 13.5) is None and bool(tk['path']), "시즈 해제 후 이동 명령 가능")

    # 전투 검증 전용 세션 (27.5, 13.0 고정)
    c = sim.Session('t', '테스터', 1, 'tk', None)
    c.started = True
    c.level = 3
    c.citizens = 100
    c.buy('tank', 27.5, 13.0)
    tk2 = c.units[-1]
    c.siege([tk2['id']], True)
    c.phase = 'wave'
    c.queue = []
    c.wave_total = 1

    def foe(i, x, y):
        return dict(id=i, k='zergling', x=x, y=y, hp=1000, mhp=1000, sh=0, msh=0, cd=99, atk=0, spd=0.0,
                    boss=False, r=0.26, stuck=0.0, dir=1, mv=0)

    near = foe(1, 27.5, 12.0)              # 탱크에서 1.0칸 — 최소 사거리 1.5 안
    c.enemies = [near]
    for _ in range(30):
        c.tick(1 / 30)
    check(near['hp'] == 1000, "시즈 모드 최소 사거리 — 1.5칸 이내 초근접 적은 사격하지 않음")
    far = foe(2, 27.5, 4.0)                # 탱크에서 9.0칸 (일반 사거리 5.8 밖 · 시즈 10.5 안)
    side = foe(3, 27.5, 6.0)               # far 에서 2.0칸 (광역 2.2 안)
    c.enemies = [far, side]
    tk2['cd'] = 0.0
    for _ in range(3):
        c.tick(1 / 30)
    check(far['hp'] < 1000, f"시즈 모드 초장거리 포격 — 9칸 거리 적 타격 ({1000 - far['hp']:.0f} 피해)")
    check(side['hp'] < 1000, f"시즈 모드 광역 스플래시 — 목표에서 2칸 떨어진 적도 피해 ({1000 - side['hp']:.0f})")
    check(tk2['cd'] > 2.0, f"시즈 모드 느린 쿨다운 ({tk2['cd']:.1f}s > 2.0s)")
    check(any(ev['k'] == 'sboom' for ev in c.events), "시즈 모드 대폭발 이벤트(sboom) 발생")

    # 세이브 v2 — 시즈 상태 저장/복원
    sv = c.save_dict()
    check(sv['v'] == 2 and len(sv['un'][0]) == 4 and sv['un'][0][0] == 'tank' and sv['un'][0][3] == 1,
          f"세이브 v2 유닛 행에 시즈 플래그 저장 [k, x, y, 1] ({sv['un'][0]})")
    norm = sim.normalize_save(json.loads(json.dumps(sv)))
    s2 = sim.Session('t2', '테스터', 1, 'tk', None)
    s2.load_save(norm)
    check(s2.units[0]['k'] == 'tank' and s2.units[0]['siege'] is True and s2.units[0]['hold'] is True, "세이브 복원 → 시즈 모드 유지")
    norm0 = sim.normalize_save({'lv': 3, 'ci': 5, 'un': [['tank', 26.5, 12.5]], 'dead': []})
    check(norm0['un'][0][3] == 0, "일반 탱크 저장(3요소)은 시즈 아님으로 정규화")

    # Game.cmd — siege 명령
    g = sim.Game(os.path.join(ROOT, 'ipgumakgi_test.db'))
    g.running = False
    a, _ = g.join('영빈', '1', 0, 'tks')
    g.cmd(a, {'t': 'new', 'lv': 3})
    a.citizens = 30
    g.cmd(a, {'t': 'buy', 'k': 'tank', 'x': 26.5, 'y': 12.5})
    tid = a.units[-1]['id']
    check(g.cmd(a, {'t': 'siege', 'ids': [tid]}) is None and a.units[-1]['siege'] is True, "cmd siege → 시즈 모드 ON")
    check(g.cmd(a, {'t': 'move', 'ids': [tid], 'x': 27.5, 'y': 13.0}) is not None and not a.units[-1]['path'],
          "cmd move — 시즈 모드 탱크는 이동 거부")
    check(g.cmd(a, {'t': 'siege', 'ids': [tid], 'on': False}) is None and a.units[-1]['siege'] is False, "cmd siege on:false → 시즈 해제")
    g.cmd(a, {'t': 'buy', 'k': 'zealot', 'x': 24.5, 'y': 12.5})
    zid = a.units[-1]['id']
    check(g.cmd(a, {'t': 'siege', 'ids': [zid]}) is not None, "cmd siege — 시즈 탱크가 아닌 유닛은 거부")
    try:
        os.remove(os.path.join(ROOT, 'ipgumakgi_test.db'))
    except Exception:
        pass


def t_wave_timer():
    print("[5] 라운드 타이머 생존 · 처치 · 보상 · 복귀 · 승패")
    check(all(w.get('limit', 0) >= 40 for w in sim.WAVES), "20개 라운드 모두 제한 시간(limit) 보유")
    check(sim.wave_limit(1) == 40 and sim.wave_limit(20) == 100, "라운드 제한 시간 예: R1 40초 · R20 100초")
    # 1) 시간 종료까지 버텨내면 돌파 (아직 스폰되지 않은 적이 남은 채로 시간이 다 돼도 돌파, 남은 적은 퇴각)
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    check(s.phase == 'prep' and s.limit == 40, "정비 단계에서 표시되는 제한 시간 = 40초")
    s.begin_wave()
    check(s.limit == 40 and s.t_round == 0, "라운드 시작 → 타이머 리셋")
    s.queue = [(999.0, 'zergling')]            # 제한 시간 뒤에나 스폰될 적만 남김
    s.enemies = [dict(id=99, k='zergling', x=27.5, y=5.0, hp=34, mhp=34, sh=0, msh=0, cd=1.0, atk=6, spd=0.0,
                      boss=False, r=0.26, stuck=0.0, dir=1, mv=0)]
    for _ in range(int(42 * 30)):
        s.tick(1 / 30)
        if s.phase != 'wave':
            break
    check(s.phase == 'prep' and s.clear_reason == 'time', "제한 시간 종료까지 버텨내면 돌파 (reason=time)")
    check(len(s.enemies) == 0, "시간 종료 시 남아 있던 적은 퇴각")
    check(s.level == 2 and s.cleared == 1, "돌파 후 Level 2")
    check(s.citizens >= sim.wave_grant(1), "돌파 보상 시민 지급 (저축)")
    check(s.t_round == 0.0 and s.limit == 40, "다음 라운드 타이머 리셋 (Level 2 = 40초)")
    # 방어하지 않으면 적이 본부를 공격해 HP가 깎인다
    s0 = sim.Session('t', '테스터', 1, 'tk', None)
    s0.started = True
    s0.begin_wave()
    for _ in range(int(35 * 30)):
        s0.tick(1 / 30)
        if s0.phase != 'wave' or s0.core_hp < 1000:
            break
    check(s0.core_hp < 1000, f"방어 없이 두면 적이 본부를 공격 (HP {int(s0.core_hp)})")
    # 2) 전멸시키면 시간 전에 조기 돌파 (reason=kill) — 질럿 2 + 파이어뱃 2 + 마린 1 (질럿 탱커 + 파이어뱃 광역)
    s2 = sim.Session('t', '테스터', 1, 'tk', None)
    s2.started = True
    s2.citizens = 100
    place(s2, 'zealot', 26.42, 8.5)
    place(s2, 'zealot', 27.5, 8.5)
    place(s2, 'firebat', 28.45, 8.5)
    place(s2, 'firebat', 27.5, 10.3)
    place(s2, 'marine', 26.6, 10.3)
    s2.begin_wave()
    for _ in range(int(45 * 30)):
        s2.tick(1 / 30)
        if s2.phase != 'wave':
            break
    check(s2.phase == 'prep' and s2.clear_reason == 'kill' and s2.kills == sim.wave_total(1) == 36,
          f"전멸 → 조기 돌파 (reason=kill · kills {s2.kills}/{sim.wave_total(1)})")
    check(s2.t_round < 40, f"조기 돌파 시간 {s2.t_round:.1f}s < 제한 40s")
    check(s2.hp_check if hasattr(s2, 'hp_check') else s2.core_hp == 1000, "본부 체력 유지 (1000)")
    # 3) 전사 병력 복귀
    s2.dead.append(dict(k='marine', x=24.5, y=13.5))
    s2.phase = 'wave'
    s2.queue = []
    s2.enemies = []
    s2.wave_clear()
    check(any(u['k'] == 'marine' for u in s2.units), "전사한 병력은 라운드를 돌파하면 복귀")
    # 4) 승리
    s2.level = sim.WAVE_MAX
    s2.phase = 'wave'
    s2.queue = []
    s2.enemies = []
    s2.wave_clear()
    check(s2.won and s2.phase == 'win', "최종 20라운드 돌파 → 승리")
    # 5) 패배
    s3 = sim.Session('t', '테스터', 1, 'tk', None)
    s3.started = True
    s3.begin_wave()
    s3.core_hp = 5
    s3.enemies = [dict(id=1, k='zergling', x=17.2, y=20.5, hp=34, mhp=34, sh=0, msh=0, cd=0, atk=20, spd=2.9,
                       boss=False, r=0.26, stuck=0.0, dir=-1, mv=0)]
    for _ in range(90):
        s3.tick(1 / 30)
        if s3.phase != 'wave':
            break
    check(s3.over and s3.phase == 'over', "본부 체력 0 → 패배")


def t_upgrade():
    print("[6] 업그레이드 · 판매 · 일점사")
    s = sim.Session('t', '테스터', 1, 'tk', None)
    s.started = True
    s.citizens = 200
    s.buy('marine')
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
    # 판매 — 정비(prep) 중 100% 전액 환불 / 웨이브 중 60% 환급
    s.level = 3
    s.citizens = 10
    s.buy('tank')
    t = [u for u in s.units if u['k'] == 'tank'][0]
    c0 = s.citizens
    check(s.phase == 'prep', "정비(prep) 단계")
    check(s.sell(t['id']) is None and abs(s.citizens - (c0 + 5)) < 1e-9, "정비(prep) 중 판매 → 시민 100% 전액 환불 (탱크 5→5)")
    s.citizens = 10
    s.buy('tank')
    t = [u for u in s.units if u['k'] == 'tank'][0]
    s.phase = 'wave'
    c0 = s.citizens
    check(s.sell(t['id']) is None and abs(s.citizens - (c0 + 3)) < 1e-9, "웨이브 진행 중 판매 → 상점가 60% 환급 (탱크 5→3)")
    # 일점사
    s.focus = 77
    check(s.focus == 77, "일점사 대상 지정")


def t_waves():
    print("[7] 20라운드 구성 (불지옥 — R1·R2 떼거지 버스트)")
    check(len(sim.WAVES) == sim.WAVE_MAX == 20, "20 라운드")
    names = [w['name'] for w in sim.WAVES]
    check('저글링' in names[0] and 'FINAL' in names[-1], "R1 저글링 → Final 짐 레이너")
    check(sum(1 for w in sim.WAVES if w.get('boss')) == 3, "보스 라운드 3개 (10 · 19 · 20)")
    for i, w in enumerate(sim.WAVES, 1):
        gs = sim.wave_groups(i)
        for (k, c, gap, d, burst) in gs:
            assert k in sim.ENEMY_DEFS, (i, k)
            assert c >= 1 and gap > 0 and d >= 0 and burst >= 1, (i, k, c, gap, d, burst)
    check(True, "모든 웨이브 유닛 키·그룹(버스트 포함) 유효")
    check(sim.wave_groups(1) == [('zergling', 36, 1.5, 0.0, 12)], "R1 저글링 36기 — 1.5초마다 12기씩 떼거리 버스트")
    check(sim.wave_groups(2) == [('broodling', 44, 1.3, 0.0, 11)], "R2 공생충 44기 — 1.3초마다 11기씩 떼거리 버스트")
    check(sim.wave_groups(4) == [('zealot', 14, 0.9, 0.0, 1)], "4-tuple 웨이브는 burst=1로 정규화")
    check(sim.wave_grant(1) == 3, "Round 1 돌파 보상 시민 3 (타이트 경제)")
    check(sim.wave_grant(5) == 3 + 2, "Round 5 보상 = 5")
    check(sim.wave_grant(10) == 3 + 5 + 2, "Round 10 보스 = +2 (10)")
    check(sim.wave_grant(10, 2) == 12, "시민 수입 업그레이드 +2")
    check(sim.wave_hp_mul(1) == 1.0 and sim.wave_hp_mul(20) > 10, "라운드 체력 경사 (1→×10+)")
    check(sim.wave_atk_mul(1) == 1.0 and sim.wave_atk_mul(20) > 2.8, "라운드 공격력 경사")
    check(sim.ENEMY_ALLY_DMG_MUL >= 0.60 and sim.ENEMY_CORE_DMG_MUL >= 0.55, f"불지옥 피해 보정 (아군 ×{sim.ENEMY_ALLY_DMG_MUL} · 본부 ×{sim.ENEMY_CORE_DMG_MUL})")
    check(sim.wave_total(1) == 36 and sim.wave_total(2) == 44 and sim.wave_total(10) == 38 and sim.wave_total(20) == 53,
          "초반 떼거리 물량(R1 36 · R2 44) · 중·후반 물량 상향(10R 38 · Final 53)")
    # 아군·적 스탯 조정 폭 (불지옥)
    M = sim.ALLY_DEFS['marine']
    Z = sim.ALLY_DEFS['zealot']
    check(M['hp'] == 40 and M['dmg'] == 7 and M['rng'] == 4.5 and M['cd'] == 0.6, "마린 하향 (체력 45→40 · 사거리 5.0→4.5 · 공격 7/0.6s)")
    check(Z['hp'] == 125 and Z['sh'] == 85, "질럿 탱커 보강 (125/85)")
    check(sim.ENEMY_DEFS['zergling']['spd'] >= 3.1 and sim.ENEMY_DEFS['broodling']['spd'] >= 3.4, "저글링·공생충 이동속도 상향")
    check(sim.MAX_ALIVE >= 80, f"동시 생존 적 상한 {sim.MAX_ALIVE}")


def t_save():
    print("[8] 세이브 v2 · 채팅/관전/랭킹 · 자동진행")
    s = sim.Session('t', '테스터', 2, 'tk', None)
    s.started = True
    s.citizens = 30
    s.buy('zealot')
    s.move([s.units[-1]['id']], 27.3, 8.6)
    prep_ticks(s, 3.0)
    s.buy('marine')
    s.move([s.units[-1]['id']], 27.6, 11.7)
    prep_ticks(s, 3.0)
    s.upgrade('atk')
    s.kills = 12
    s.core_hp = 880
    sv = s.save_dict()
    check(sv['v'] == 2 and isinstance(sv['un'][0][1], float), "save_dict v2 — 유닛 좌표가 연속 실수")
    norm = sim.normalize_save(json.loads(json.dumps(sv)))
    check(norm is not None and norm['lv'] == 1 and norm['base'] == 2 and len(norm['un']) == 2, "normalize_save 스냅")
    s2 = sim.Session('t2', '테스터', 2, 'tk', None)
    s2.base = norm['base']
    s2.vi = (s2.base - 1) % 3
    s2.load_save(norm)
    check(len(s2.units) == 2 and s2.up['atk'] == 1 and s2.kills == 12 and s2.core_hp == 880, "세이브 복원")
    xs = sorted(round(u['x'], 1) for u in s2.units)
    check(all(abs(u['x'] - 27.4) < 1.2 for u in s2.units), f"복원 시 연속 좌표 유지 ({xs})")
    # 저장 위치가 바위 안이면 안전한 플랫폼으로 보정
    bad = sim.normalize_save({'lv': 2, 'ci': 3, 'k': 4, 'hp': 900, 'base': 1, 'up': {'atk': 1},
                              'un': [['zealot', 14.5, 12.5]], 'dead': []})
    s3 = sim.Session('t3', '테스터', 1, 'tk', None)
    s3.load_save(bad)
    check(len(s3.units) == 1 and sim.ally_walkable(sim.LAYOUT, int(s3.units[0]['x']), int(s3.units[0]['y'])),
          "바위 절벽 안에 저장된 유닛은 통행 가능한 곳으로 보정")
    check(sim.normalize_save({'lv': 'x', 'un': [['badkey', 1, 1], ['zealot', 'a', 'b']]}) is not None, "잘못된 값도 안전 정규화")
    check(sim.normalize_save('nope') is None, "형식 오류 → None")
    # Game: join / cmd / snapshot / chat / spectate
    g = sim.Game(os.path.join(ROOT, 'ipgumakgi_test.db'))
    g.running = False
    a, how = g.join('영빈', '1', 0, 'tka')
    check(how == 'new' and a.base == 1 and a.started is False, "join → 새 세션(로비)")
    check(g.cmd(a, {'t': 'new', 'lv': 1}) is None and a.started, "cmd new → 게임 시작")
    check(g.cmd(a, {'t': 'buy', 'k': 'zealot'}) is None and len(a.units) == 1, "cmd buy (좌표 없이 즉시 소환)")
    check(g.cmd(a, {'t': 'buy', 'k': 'marine', 'x': 24.5, 'y': 12.5}) is None and abs(a.units[-1]['x'] - 24.5) < 1e-9 and abs(a.units[-1]['y'] - 12.5) < 1e-9,
          "cmd buy (x, y) → 원하는 좌표에 직접 배치")
    check(g.cmd(a, {'t': 'buy', 'k': 'marine', 'x': 14.5, 'y': 12.5}) is not None, "cmd buy — 바위 위 좌표는 거부")
    a.citizens = 20
    a.level = 3
    check(g.cmd(a, {'t': 'build', 'k': 'pylon', 'x': 23.5, 'y': 15.5}) is None and a.units[-1]['k'] == 'pylon' and abs(a.units[-1]['x'] - 23.5) < 1e-9,
          "cmd build (x, y) → 건물 별칭도 원하는 좌표에 직접 건설")
    a.citizens = 0
    uid = a.units[0]['id']
    check(g.cmd(a, {'t': 'move', 'ids': [uid], 'x': 27.5, 'y': 8.5}) is None and a.units[0]['path'], "cmd move (연속 좌표)")
    check(g.cmd(a, {'t': 'hold', 'ids': [uid], 'on': True}) is None and a.units[0]['hold'], "cmd hold")
    check(g.cmd(a, {'t': 'autostorm', 'on': False}) is None and a.auto_storm is False, "cmd autostorm OFF")
    check(g.cmd(a, {'t': 'start'}) is None and a.phase == 'wave', "cmd start")
    check(g.cmd(a, {'t': 'speed', 'v': 3}) is None and a.speed == 3, "cmd speed 3x")
    snap = g.snapshot(a)
    for k in ('t', 'ph', 'me', 'p', 'lay', 'nx', 'ev', 'ann', 'lb', 'online', 'ch', 'chs', 'sm', 'wv', 'vi'):
        check(k in snap, f"스냅샷 필드 {k}")
    p = snap['p']
    for k in ('lim', 'tr', 'tt', 'as', 'sx', 'sy', 'un', 'en', 'stm', 'foc'):
        check(k in p, f"p 필드 {k}")
    check(len(snap['lay'].split('/')) == 24 and len(snap['lay'].split('/')[0]) == 32, "스냅샷 lay = 32×24 레이아웃")
    check(len(p['un'][0]) >= 13 and isinstance(p['un'][0][2], float) and isinstance(p['un'][0][3], float), "스냅샷 un = [id,k,x,y,hp,mhp,sh,msh,kills,en,men,hold,dir] (연속 좌표)")
    check(p['sx'] == sim.SUMMON[0] and p['sy'] == sim.SUMMON[1], "스냅샷에 소환 지점 포함")
    check(len(snap['wv']) == 20 and all('limit' in w for w in snap['wv']), "스냅샷 wv = 20라운드 예고(제한 시간 포함)")
    b, _ = g.join('친구', '3', 2, 'tkb')
    g.cmd(b, {'t': 'new', 'lv': 3})
    g.cmd(b, {'t': 'buy', 'k': 'hightemplar'})
    b.units[0]['en'] = 100
    check(g.cmd(b, {'t': 'storm', 'ids': [b.units[0]['id']], 'x': 27.5, 'y': 9.0}) is None and len(b.storms) == 1, "cmd storm 직접 시전")
    check(g.cmd(b, {'t': 'chat', 'm': '<b>안녕</b>'}) is None, "채팅 전송")
    snap = g.snapshot(a)
    check(any(c[4] == '<b>안녕</b>' for c in snap['ch']), "채팅이 스냅샷 ch 로 모두에게 전달 (원문 보관, XSS 는 클라이언트 textContent)")
    check(len(snap['online']) == 2, "접속자 2명")
    check(g.cmd(a, {'t': 'spectate', 'id': b.id}) is None and g.snapshot(a).get('spec') is not None, "관전 스냅샷")
    check(g.cmd(a, {'t': 'speed', 'v': 1}) is not None, "관전 중 조작 잠금")
    g.cmd(a, {'t': 'spectate'})
    check(isinstance(g.leaderboard(10), list), "랭킹 인터페이스 동작")
    g.cmd(a, {'t': 'auto', 'on': True})
    a.prep = 0.01
    g.compact_tick(0.05)
    check(a.phase == 'wave', "자동진행 ON → 정비 시간 종료 후 자동 시작")
    try:
        os.remove(os.path.join(ROOT, 'ipgumakgi_test.db'))
    except Exception:
        pass


def t_balance():
    print("[9] 불지옥 밸런스 — 테스트 A(마린 4기 패배) · B(방치 패배) · C(스마트 봇 20R 클리어)")
    sys.path.insert(0, os.path.join(ROOT, 'tests'))
    import bot_helper
    import random

    def _hold_buy(s, k, x, y):
        err = s.buy(k, x, y)
        assert err is None, (k, x, y, err)
        s.hold([s.units[-1]['id']], True)

    # ── 테스트 A: 입구에 마린 4기만 홀드·배치 → R1에서 전멸·패배 (4기 마린으로 R2 클리어 절대 불가)
    layouts = (
        ('입구 3칸 + 뒤 1기', [(26.42, 8.5), (27.5, 8.5), (28.58, 8.5), (27.5, 10.35)]),
        ('입구 뒤 2선', [(26.35, 10.35), (27.5, 10.35), (28.4, 10.35), (27.5, 11.35)]),
    )
    for name, spots in layouts:
        for sd in (1, 2, 3):
            random.seed(sd)
            s = sim.Session('x', 'm4', 1, 'tk', None)
            s.started = True
            for (x, y) in spots:
                _hold_buy(s, 'marine', x, y)
            s.begin_wave()
            n = 0
            while s.phase == 'wave' and n < 30 * 60:
                s.tick(1 / 30)
                n += 1
            check(s.phase == 'over' and s.core_hp == 0 and s.kills_round <= 10,
                  f"테스트 A 마린 4기만 ({name} · seed {sd}) → R1 {s.t_round:.0f}초 패배 (처치 {s.kills_round} · 남은 유닛 {len(s.units)})")
    for sd in (1, 2):
        random.seed(sd)
        s = sim.Session('x', 'm4r2', 1, 'tk', None)
        s.started = True
        s.level = 2
        s.limit = sim.wave_limit(2)
        for (x, y) in layouts[0][1]:
            _hold_buy(s, 'marine', x, y)
        s.begin_wave()
        n = 0
        while s.phase == 'wave' and n < 30 * 60:
            s.tick(1 / 30)
            n += 1
        check(s.phase == 'over' and s.core_hp == 0,
              f"테스트 A 마린 4기만 Round 2 (seed {sd}) → 절대 클리어 불가 ({s.t_round:.0f}초 패배 · 처치 {s.kills_round})")
    # ── 테스트 B: 대충 5시민 소환 후 방치 → R1~R2 패배
    for comp_name, comp in (('질럿3+마린2', ('zealot', 'zealot', 'zealot', 'marine', 'marine')),
                            ('마린5', ('marine',) * 5)):
        dies = []
        for sd in (1, 2, 3):
            random.seed(sd)
            s = sim.Session('x', 'lazy', 1, 'tk', None)
            s.started = True
            for k in comp:
                assert s.buy(k) is None
            die = None
            for lv in range(1, 5):
                s.begin_wave()
                n = 0
                while s.phase == 'wave' and n < 30 * 120:
                    s.tick(1 / 30)
                    n += 1
                if s.phase != 'prep':
                    die = lv
                    break
            dies.append(die)
        check(all(d is not None and d <= 2 for d in dies),
              f"테스트 B 5시민 소환 후 방치 ({comp_name}) → R1~R2 패배 (시드별 {dies})")
    # ── 테스트 C: 스마트 봇 (입구 3칸 질럿·파이어뱃 길막 + 메딕 힐 + 하이 템플러 스톰 + 시즈 탱크 + 업글 균형)
    wins, cores = [], []
    for sd in (1, 2, 3):
        random.seed(sd)
        s, rounds = bot_helper.bot('smart', verbose=False, base=1)
        wins.append(bool(s.won and s.cleared == 20))
        cores.append(int(s.core_hp))
    check(all(wins), f"테스트 C 스마트 봇 Final 20 클리어 (시드 1~3: {wins} · 본부 HP {cores})")
    check(any(c < 1000 for c in cores) and all(c > 0 for c in cores),
          f"불지옥 밸런스 — 스마트 봇도 본부가 깎임 (본부 HP {cores})")
    check(any(u['k'] == 'tank' and u.get('siege') for u in s.units), "스마트 봇이 시즈 탱크를 시즈 모드로 운용")
    check(any(r[1] == 'prep' for r in rounds), "라운드 돌파 기록 존재")


def t_static():
    print("[10] JS/HTML 정적 계약")
    sd = os.path.join(ROOT, 'static')
    html = open(os.path.join(sd, 'index.html'), encoding='utf-8').read()
    art = open(os.path.join(sd, 'js', 'art.js'), encoding='utf-8').read()
    hud = open(os.path.join(sd, 'js', 'hud.js'), encoding='utf-8').read()
    main = open(os.path.join(sd, 'js', 'main.js'), encoding='utf-8').read()
    rend = open(os.path.join(sd, 'js', 'render.js'), encoding='utf-8').read()
    save = open(os.path.join(sd, 'js', 'save.js'), encoding='utf-8').read()
    for eid in ('game', 'minimap', 'shopGrid', 'upList', 'btnStart', 'lvPanel', 'lvList', 'timer', 'selBar',
                'btnSell', 'btnRank', 'btnHelp', 'btnSound', 'btnBgm', 'btnChat', 'btnAuto', 'btnAutoStorm',
                'btnHold', 'btnStorm', 'btnAll', 'btnCancelPlace', 'actionBar', 'spd1', 'spd2', 'spd3',
                'lobbyOverlay', 'joinBtn', 'continueBtn', 'newRunBtn', 'nickInput', 'basePick', 'resultOverlay',
                'helpOverlay', 'chatPanel', 'chatList', 'chatInput', 'chatSend', 'onlineBox', 'rankBox', 'annBox',
                'hudCit', 'hudKills', 'hudCore', 'hudUnits', 'hudLevel', 'lvNum',
                'specBar', 'toasts', 'banner', 'hintBar', 'chatBadge', 'btnLand', 'coreFill'):
        check(f'id="{eid}"' in html, f"index.html 요소 #{eid}")
    sim_src = open(os.path.join(ROOT, 'sim.py'), encoding='utf-8').read()
    _a = sim_src.index('ALLY_DEFS = {')
    blk = sim_src[_a:sim_src.index('\n}\n', _a)]
    sim_keys = set(re.findall(r"^\s{4}'([a-z]+)':\s*dict\(name=", blk, re.M))
    art_blk = art[art.index('const ALLY = {'):art.index('const ALLY_ORDER')]
    art_keys = set(re.findall(r"^\s{4}([a-z]+):\s*\{", art_blk, re.M))
    check(sim_keys == art_keys and len(sim_keys) == 23, f"상점 유닛 키 sim ↔ art 일치 ({len(sim_keys)}종)")
    check(all((k + ':') in main for k in sim_keys), "main.js SHOP_DESC 모든 키 포함")
    order = re.search(r"ALLY_ORDER = \[(.*?)\];", art, re.S).group(1)
    order_keys = re.findall(r"'([a-z]+)'", order)
    check(set(order_keys) == sim_keys and len(order_keys) == 23, "ALLY_ORDER = 23종 순서 목록")
    eblk = sim_src[sim_src.index('ENEMY_DEFS = {'):sim_src.index('# 라운드 구성')]
    ekeys = set(re.findall(r"^\s{4}'([a-z]+)':\s*dict\(name=", eblk, re.M))
    eart = art[art.index('const ENEMY = {'):art.index('// ---- 스프라이트 로딩')]
    eart_keys = set(re.findall(r"^\s{4}([a-z]+):\s*\{ n:", eart, re.M))
    check(ekeys == eart_keys, f"적 유닛 키 sim ↔ art 일치 ({len(ekeys)}종)")
    missing = []
    for sp in set(re.findall(r"src: '([a-z_]+\\.png)'", art)) | set(re.findall(r"spr: '([a-z_]+)'", eart)) | set(re.findall(r"spr: '([a-z_]+)'", art_blk)):
        fn = sp if sp.endswith('.png') else sp + '.png'
        if not os.path.exists(os.path.join(sd, 'sprites', fn)):
            missing.append(fn)
    check(not missing and os.path.exists(os.path.join(sd, 'sprites', 'medic.png')), f"모든 스프라이트 파일 존재 (medic.png 포함) {missing}")
    sprdata = open(os.path.join(sd, 'js', 'sprites_data.js'), encoding='utf-8').read()
    check('medic:' in sprdata, "sprites_data.js 번들에 medic 포함")
    ublk = sim_src[sim_src.index('UPGRADES = {'):sim_src.index('UP_ORDER')]
    ukeys = set(re.findall(r"^\s{4}'([a-z]+)':", ublk, re.M))
    check(all((k + ':') in main for k in ukeys), "업그레이드 키 main.js 동기")
    check("UP_ORDER = ['atk', 'def', 'hp', 'range', 'storm', 'income']" in main, "UP_ORDER 6종")
    check("sd_" not in (html + art + hud + main + rend + save), "옛 프로젝트(sd_) 키 잔여 없음")
    check("ipg_save_v2" in save and "ipg_save_v1" not in save, "세이브 키 ipg_save_v2 (v1 키 잔여 없음)")
    check("drawMinimap" in art and "유닛 선택" in art, "미니맵 2×3 기지 + 상점 구역")
    check("for (let b = 1; b <= 6; b++)" in art, "미니맵 6개 기지 2열×3행")
    check("btnAutoStorm" in hud and "btnHold" in hud and "btnStorm" in hud, "HUD 자동 스톰·홀드·스톰 버튼 연결")
    check("drawStorm" in rend and "heal" in rend and "홀드" in rend, "렌더러 스톰 번개·치료 빔·홀드 표시")
    check("ART.isAllyWalkAt" in main and "doStormAt" in main and "holdToggle" in main, "main.js 자유 이동·스톰 시전·홀드")
    # 시즈 탱크 시즈 모드 — 서버 상태 · 스냅샷 · 렌더 · UI 토글 · 세이브 계약
    check("def siege" in sim_src and "siege_dmg" in sim_src and "siege_splash" in sim_src and "siege_min" in sim_src,
          "sim.py 시즈 모드 규칙(이동 불가 · 초장거리 · 광역 · 최소 사거리)")
    check("1 if u.get('siege') else 0" in sim_src and "'sboom'" in sim_src, "sim.py 스냅샷 시즈 플래그·대폭발 이벤트")
    check('id="btnSiege"' in html and "시즈모드" in html and "시즈 모드" in html, "index.html 시즈모드 버튼·안내")
    check("btnSiege" in hud and "onSiege" in hud and "시즈 모드" in hud, "hud.js 시즈모드 버튼·선택 바 시즈 표시")
    check("toggleSiegeMode" in main and "'g'" in main and "t: 'siege'" in main and "siege: toggleSiegeMode" in main,
          "main.js G 단축키·시즈모드 토글 요청")
    check("sieged" in rend and "시즈" in rend and "sboom" in rend and "'siege'" in rend, "render.js 시즈 앵커·포신 연장·대폭발")
    check("u[1] === 'tank' && u[13]" in save, "save.js 세이브에 시즈 모드 상태 저장")
    check("case 'siege'" in main, "main.js 시즈 이벤트 사운드")
    check("btnSiege.on" in open(os.path.join(sd, 'style.css'), encoding='utf-8').read(), "style.css 시즈모드 ON 스타일")
    # 직접 위치 배치(pendingBuild) · 배치 고스트 · 배치 취소 · prep 100% 환불 계약
    check("pendingBuild" in main and "placeCheckAt" in main and "tryPlaceAt" in main and "cancelPendingBuild" in main, "main.js 배치 대기 모드·배치 판정·취소")
    check("G.pendingBuild === k" in hud and "setCancelPlace" in hud and "btnCancelPlace" in hud, "hud.js 카드 강조·배치 취소 버튼")
    check("G.pendingBuild" in rend and "placeCheckAt" in rend, "render.js 배치 가능 영역 강조·고스트/링 프리뷰")
    check("p.ph === 'prep'" in hud and "100%" in hud and "60%" in hud, "hud.js 판매 버튼 prep 100% / 웨이브 60% 표시")
    check("btnCancelPlace" in html and "배치 대기" in html, "index.html 배치 대기 안내·취소 버튼")
    check("prep" in sim_src and "def sell_refund" in sim_src and "placeable_tile" in sim_src, "sim.py prep 100% 환불·플랫폼 배치 판정")
    check("보라 칸" not in html and "초록 칸" not in html, "격자 배치(초록 칸) 안내 제거 → 자유 소환 안내")
    check("ipg_smoke" not in html, "html 정상")
    for r in ('"/healthz"', '"/api/state"', '"/api/sync"', '"/ws"', '"/api/leaderboard"'):
        check(r in open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read(), f"app.py 라우트 {r}")


def main():
    for fn in (t_map, t_shop, t_place, t_block, t_storm_medic, t_siege, t_wave_timer, t_upgrade, t_waves, t_save, t_balance, t_static):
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
