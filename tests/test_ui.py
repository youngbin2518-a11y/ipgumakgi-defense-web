"""🛡️ 골라서 개인입구막기 — 헤드리스 크롬 UI·조작·실시간 검증 (로컬/라이브 서버 필요)

  IPG_DEBUG=1 PORT=8010 python3 app.py &
  python3 tests/test_ui.py [base_url]

검증 항목 (원작 언덕 지형 · 자유 RTS 컨트롤 + 직접 위치 배치 + 타이머 생존 개편)
  - 로비(새 규역 안내) → 입장 · 상단 HUD · 카운트다운 타이머 · 미니맵 · 23종 상점 카드
  - 상점 카드 클릭 → 배치 대기(pendingBuild · 카드 강조 · 취소 버튼) → 보라색 플랫폼 클릭/탭으로 그 좌표에 직접 소환
  - 플랫폼 밖(바위·흙)·다른 유닛과 겹치는 위치 → 거부 토스트 · 대기 모드 유지 · Esc/재클릭/취소 버튼 해제
  - 건물(수정 파일런·벙커)도 고른 위치에 직접 건설 · 시민 차감 · 잠금 카드(Tier2/3)
  - 전체 선택(F) → 우클릭 이동(언덕 입구) → 홀드(H) · 드래그 박스 선택 · 클릭 선택
  - ▶ ROUND 시작 → 적이 흙 언덕에서 절벽을 끼고 내려와 입구에서 길막 교전 → 3x → 돌파
  - 적 우클릭 일점사 · 스톰 버튼/단축키(T)+바닥 클릭 직접 시전 · 자동 스톰 토글 · 메딕 소환
  - 정비(prep) 중 판매 = 시민 100% 전액 환불 (버튼 수치 정확)· 웨이브 중 60% · 업그레이드 · 자동진행 · 도움말 · 정보 탭(TOP10/접속자) · 채팅
  - 세이브(ipg_save_v2, 연속 좌표) → 새로고침 → 이어하기 · 친구 접속 · 관전
  - 모바일 가로 844×390: 가로 UI · 카드 탭 → 배치 대기 → 플랫폼 탭 직접 배치 · 유닛 탭 선택 · 빈 바닥 탭 이동 · 홀드 · 판매 100%/60% · 시작
  - JS 오류 0 · 스크린샷 생성
"""
import os
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "screenshots")
CHROME = "/workspace/tmp/cft/chrome-headless-shell-linux64/chrome-headless-shell"
LIBDIR = "/workspace/tmp/libs/root/usr/lib/x86_64-linux-gnu"
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/159 Mobile Safari/537.36"
os.makedirs(SHOT, exist_ok=True)

errors = []
FAILS = []


def check(cond, msg):
    if cond:
        print("  ✓", msg)
    else:
        print("  ✗ FAIL:", msg)
        FAILS.append(msg)


def hook(page, tag):
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"[{tag}] console.error: {m.text}") if m.type == "error" else None)


def shot(page, name, rotate=False):
    p = os.path.join(SHOT, name + ".png")
    page.screenshot(path=p)
    if rotate:
        Image.open(p).rotate(90, expand=True).save(p)
    print("   shot:", name)


def world_pt(page, wx, wy):
    """월드(타일 실수) 좌표의 클라이언트 좌표 (회전 없는 가로 화면 기준)"""
    return page.evaluate("""([wx, wy]) => { const cv=document.getElementById('game'); const r=cv.getBoundingClientRect(); const st=Renderer.state();
        const lx = (wx - Renderer.cam.x) * Renderer.cam.z + st.W/2;
        const ly = (wy - Renderer.cam.y) * Renderer.cam.z + st.H/2;
        return {x: r.left + lx, y: r.top + ly, lx, ly, w: r.width, h: r.height}; }""", [wx, wy])


def click_world(page, wx, wy, button="left"):
    p = world_pt(page, wx, wy)
    page.mouse.click(p["x"], p["y"], button=button)
    return p


def right_click_world(page, wx, wy):
    p = world_pt(page, wx, wy)
    page.mouse.click(p["x"], p["y"], button="right")
    return p


def place_card(page, k, wx, wy, wait=320):
    """상점 카드 클릭 → 배치 대기 → 보라 플랫폼 좌표 클릭으로 직접 배치"""
    page.click(f'.card[data-k="{k}"]')
    page.wait_for_timeout(180)
    click_world(page, wx, wy)
    page.wait_for_timeout(wait)


def st(page):
    return page.evaluate("""() => ({
        ph: G.ph, base: G.base, n: G.p && G.p.n, lv: G.p && G.p.lv, pph: G.p && G.p.ph, ci: G.p && G.p.ci,
        k: G.p && G.p.k, hp: G.p && G.p.hp, sp: G.p && G.p.sp, au: G.p && G.p.au, as: G.p && G.p.as,
        lim: G.p && G.p.lim, tr: G.p && G.p.tr, sx: G.p && G.p.sx, sy: G.p && G.p.sy,
        up: G.p && Object.assign({}, G.p.up),
        un: G.p ? G.p.un.map(u => ({id: u[0], k: u[1], x: u[2], y: u[3], hp: u[4], mhp: u[5], sh: u[6], msh: u[7], kills: u[8], en: u[9], men: u[10], hold: u[11], siege: u[13] ? 1 : 0})) : [],
        en: G.p ? G.p.en.map(e => ({id: e[0], k: e[1], x: e[2], y: e[3], hp: e[4]})) : [],
        q: G.p ? G.p.q : 0, wk: G.p ? G.p.wk : 0, wt: G.p ? G.p.wt : 0, foc: G.p ? G.p.foc : 0,
        stm: G.p ? G.p.stm.length : 0,
        sel: G.sel.slice(), stormMode: G.stormMode, tab: G.tab, watch: G.watch,
        pending: G.pendingBuild || null,
        cardSel: [...document.querySelectorAll('#shopGrid .card.sel')].map(c => c.dataset.k),
        cancelPlace: !document.getElementById('btnCancelPlace').classList.contains('hidden'),
        placeDeny: G.placeDeny || 0,
        hasSpec: !!(G.spec && G.spec.p),
        lay: !!(ART.grid && ART.grid()), sprites: ART.ready(), z: Renderer.state(), view: View.state(),
        shopCards: document.querySelectorAll('#shopGrid .card').length,
        lockedCards: document.querySelectorAll('#shopGrid .card.lock').length,
        upCards: document.querySelectorAll('#upList .upcard').length,
        online: (G.online || []).length, lb: (G.lb || []).length, ch: (G.ch || []).length,
        toast: [...document.querySelectorAll('#toasts .toast')].map(t => t.textContent),
        hud: { lv: document.getElementById('lvNum').textContent, cit: document.getElementById('hudCit').textContent,
               kills: document.getElementById('hudKills').textContent, core: document.getElementById('hudCore').textContent,
               units: document.getElementById('hudUnits').textContent, timer: document.getElementById('timer').textContent,
               start: !document.getElementById('btnStart').classList.contains('hidden'),
               startLbl: document.getElementById('startLbl').textContent,
               lvPanel: document.getElementById('lvList').innerText.replace(/\\n/g, ' '),
               autoStorm: document.getElementById('btnAutoStorm').textContent,
               autoStormOn: document.getElementById('btnAutoStorm').classList.contains('on'),
               holdOn: document.getElementById('btnHold').classList.contains('on'),
               stormOn: document.getElementById('btnStorm').classList.contains('on'),
               siegeOn: document.getElementById('btnSiege').classList.contains('on'),
               hint: document.getElementById('hintBar').classList.contains('show') ? document.getElementById('hintBar').textContent : '',
               btnSell: document.getElementById('btnSell').textContent, btnSellTitle: document.getElementById('btnSell').title,
               selBar: document.getElementById('selBar').classList.contains('hidden') ? '' : document.getElementById('selBar').innerText.replace(/\\n/g, ' ') },
    })""")


def wait_joined(page):
    page.wait_for_function("() => G.ph === 'play' && G.p && G.p.st && ART.grid() && ART.ready()", timeout=15000)
    page.wait_for_timeout(300)


def wait_wave_end(page, timeout=180000, lv0=None):
    if lv0 is None:
        lv0 = page.evaluate("() => G.p.lv")
    page.wait_for_function("(lv0) => (G.p.ph === 'prep' && G.p.lv > lv0) || G.p.ov || G.p.wn", arg=lv0, timeout=timeout)
    page.wait_for_timeout(300)


def main():
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBDIR
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu", "--mute-audio"], env=env)

        # ============================================== 데스크톱 1440×900
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        hook(page, "desktop")
        page.goto(BASE + "/", wait_until="load")
        page.wait_for_timeout(900)
        shot(page, "01_lobby")
        print("1) 로비")
        check("골라서 개인입구막기" in page.title(), "타이틀")
        sub = page.inner_text(".logoSub")
        for kw in ("원작 언덕 지형", "흙 언덕", "바위 절벽", "보라 우주 플랫폼", "자유 RTS 컨트롤", "스톰", "메딕", "시즈모드", "타이머 생존", "20 ROUND", "TOP10"):
            check(kw in sub, f"로비 부제 '{kw}'")
        help_txt = page.inner_text(".lobbyHelp")
        for kw in ("자유 RTS 컨트롤", "배치 대기", "보라색 플랫폼", "100%", "홀드(H)", "충돌 반경", "사이오닉 스톰(75)", "자동 스톰", "메딕", "유닛 23종",
                   "타이머 생존", "시민이 지급", "일점사", "바닥 클릭", "시즈 모드", "시즈모드", "매운맛"):
            check(kw in help_txt, f"로비 도움말 '{kw}'")
        check(page.evaluate("() => document.querySelectorAll('#basePick button').length") == 6, "기지 선택 6개")
        check(page.evaluate("() => document.getElementById('minimap').width") == 256, "미니맵 캔버스 256")

        print("2) 입장 · 상단 HUD · 타이머 · 미니맵")
        page.fill("#nickInput", "영빈")
        page.click("#joinBtn")
        wait_joined(page)
        s = st(page)
        check(s["ph"] == "play" and s["pph"] == "prep" and s["lv"] == 1, "입장 → Level 1 정비 단계")
        check(s["ci"] == 5 and s["hp"] == 1000 and s["sp"] == 1, "시작 시민 5 · 본부 HP 1000 · 1x")
        check(s["lay"] and s["sprites"], "원작 언덕 지형 적용 · 스프라이트 로드")
        check(s["shopCards"] == 23 and s["upCards"] == 6, f"상점 카드 23 · 업그레이드 카드 6 ({s['shopCards']}/{s['upCards']})")
        check(s["lockedCards"] == 17, f"Level 1 잠금 카드 17종(Tier2 9 + Tier3 8) — {s['lockedCards']}")
        check(s["hud"]["start"] and s["hud"]["startLbl"] == "ROUND 1", "ROUND 1 시작 버튼")
        check(s["hud"]["timer"] == "00:40", f"상단 중앙 제한 시간 카운트다운 00:40 ({s['hud']['timer']})")
        check(s["lim"] == 40 and s["as"] == 1 and s["hud"]["autoStormOn"], "제한 시간 40초 · 자동 스톰 기본 ON")
        check("내 기지" in s["hud"]["lvPanel"] and "Lv 1" in s["hud"]["lvPanel"], "Level 패널")
        check(abs(s["sx"] - 25.0) < 0.01 and abs(s["sy"] - 12.0) < 0.01, "소환 지점 = 내 플랫폼 (25, 12)")
        check(s["hud"]["hint"] != "" and "배치" in s["hud"]["hint"], "하단 힌트 표시 (직접 배치 안내)")
        # 60fps 측정 (rAF 간격)
        fps = page.evaluate("""() => new Promise(res => { let n=0, t0=performance.now(); function f(t){ n++; if (t - t0 < 800) requestAnimationFrame(f); else res(n/((t-t0)/1000)); } requestAnimationFrame(f); })""")
        check(fps > 40, f"렌더 루프 {fps:.1f} fps (헤드리스)")
        shot(page, "02_desktop_prep")

        print("3) 🛒 상점 카드 클릭 → 배치 대기(pendingBuild) → 보라 플랫폼 클릭으로 직접 배치")
        # 카드 클릭만으로는 소환되지 않고 배치 대기 모드 진입 (카드 강조 + 안내 문구 + 취소 버튼)
        page.click('.card[data-k="zealot"]')
        page.wait_for_timeout(320)
        s = st(page)
        check(len(s["un"]) == 0 and s["ci"] == 5, "카드 클릭 → 즉시 소환 안 됨 (유닛 0 · 시민 5 유지)")
        check(s["pending"] == "zealot" and s["cardSel"] == ["zealot"], f"배치 대기 pendingBuild=zealot · 카드 강조 ({s['cardSel']})")
        check(s["cancelPlace"], "배치 취소 버튼 표시")
        check("배치 대기" in s["hud"]["hint"] and "플랫폼" in s["hud"]["hint"] and "질럿" in s["hud"]["hint"], f"배치 대기 안내 문구: {s['hud']['hint'][:40]}")
        # 플랫폼 밖(바위 절벽·흙 언덕) 클릭 → 거부 토스트 · 유닛 수 유지 · 대기 모드 유지
        click_world(page, 14.5, 12.5)
        page.wait_for_timeout(350)
        s = st(page)
        check(len(s["un"]) == 0 and any("플랫폼" in t for t in s["toast"]), f"바위 위 클릭 → 거부 토스트 ({s['toast'][-1:]})")
        check(s["pending"] == "zealot" and s["placeDeny"] > 0, "거부 후에도 배치 대기 유지 · 배치 가능 영역 거부 표시")
        click_world(page, 5.5, 3.5)
        page.wait_for_timeout(320)
        s = st(page)
        check(len(s["un"]) == 0 and any("플랫폼" in t for t in s["toast"]), "흙 언덕 클릭 → 거부 토스트")
        # 해제 방법 3가지 — 같은 카드 재클릭 · Esc · 취소 버튼
        page.click('.card[data-k="zealot"]')
        page.wait_for_timeout(250)
        s = st(page)
        check(s["pending"] is None and not s["cancelPlace"] and s["cardSel"] == [] and len(s["un"]) == 0, "같은 카드 재클릭 → 배치 대기 해제")
        page.click('.card[data-k="zealot"]')
        page.wait_for_timeout(220)
        page.keyboard.press("Escape")
        page.wait_for_timeout(220)
        s = st(page)
        check(s["pending"] is None and not s["cancelPlace"] and len(s["un"]) == 0, "Esc → 배치 대기 해제")
        page.click('.card[data-k="zealot"]')
        page.wait_for_timeout(220)
        page.click("#btnCancelPlace")
        page.wait_for_timeout(220)
        s = st(page)
        check(s["pending"] is None and not s["cancelPlace"] and len(s["un"]) == 0, "취소 버튼 → 배치 대기 해제")
        # PC 고스트/링 프리뷰 — 배치 대기 중 커서를 플랫폼 위로 올리면 고스트 미리보기
        page.click('.card[data-k="zealot"]')
        page.wait_for_timeout(200)
        hp = world_pt(page, 26.0, 12.0)
        page.mouse.move(hp["x"], hp["y"])
        page.wait_for_timeout(300)
        hv = page.evaluate("() => ({ hover: G.hover && {x: G.hover.tx, y: G.hover.ty}, ok: IPG.placeCheckAt('zealot', 26.0, 12.0).ok, bad: IPG.placeCheckAt('zealot', 14.5, 12.5).ok, pending: G.pendingBuild })")
        check(hv["pending"] == "zealot" and hv["hover"] and abs(hv["hover"]["x"] - 26.0) < 0.3, f"고스트 프리뷰가 커서를 따라감 (hover {hv['hover']})")
        check(hv["ok"] and not hv["bad"], "배치 판정: 플랫폼 좌표 가능 · 바위 좌표 불가")
        shot(page, "03_desktop_pending_ghost")
        # 보라 플랫폼 위 원하는 좌표 클릭 → 그 자리에 직접 배치
        click_world(page, 26.0, 12.0)
        page.wait_for_timeout(380)
        s = st(page)
        z0 = s["un"][0] if s["un"] else None
        check(len(s["un"]) == 1 and z0 and z0["k"] == "zealot" and abs(z0["x"] - 26.0) < 0.15 and abs(z0["y"] - 12.0) < 0.15,
              f"보라 플랫폼 클릭 → 그 좌표에 직접 배치 ({z0 and (z0['x'], z0['y'])})")
        check(s["pending"] is None and not s["cancelPlace"] and s["cardSel"] == [], "배치 후 배치 대기 해제")
        check(s["ci"] == 4, "시민 5→4 차감")
        # 나머지 3기 — 각기 다른 플랫폼 좌표에 직접 배치 (불지옥 오프닝: 질럿 2 + 파이어뱃 1 + 마린 1)
        spots = [("zealot", 24.0, 12.0), ("firebat", 25.0, 13.5), ("marine", 25.0, 12.0)]
        for (k, wx, wy) in spots:
            place_card(page, k, wx, wy)
        page.wait_for_timeout(300)
        s = st(page)
        keys = [u["k"] for u in s["un"]]
        check(keys == ["zealot", "zealot", "firebat", "marine"], f"카드→좌표 배치 4회 → 유닛 {keys}")
        check(s["ci"] == 0, "시민 5 → 0")
        want = [(26.0, 12.0), (24.0, 12.0), (25.0, 13.5), (25.0, 12.0)]
        check(all(abs(u["x"] - w[0]) < 0.15 and abs(u["y"] - w[1]) < 0.15 for u, w in zip(s["un"], want)), "4기 모두 클릭한 좌표 그대로에 배치")
        shot(page, "03_desktop_placed")
        # 잠긴 카드 클릭 → 거부 토스트 (유닛 수 유지 · 배치 대기 진입 안 함)
        page.click('.card[data-k="tank"]')
        page.wait_for_timeout(350)
        s = st(page)
        check(len(s["un"]) == 4 and any("해금" in t for t in s["toast"]), "잠금 카드(Tier2) 클릭 → 거부 토스트")
        check(s["pending"] is None, "잠금 카드는 배치 대기로 들어가지 않음")

        print("4) 선택(F) → 우클릭 이동(입구) → 홀드(H)")
        page.keyboard.press("f")
        page.wait_for_timeout(200)
        s = st(page)
        check(len(s["sel"]) == 4, "F 전체 선택 4기")
        check("4기 선택됨" in s["hud"]["hint"], "선택 힌트 표시")
        right_click_world(page, 27.5, 8.8)
        page.wait_for_timeout(2600)
        s = st(page)
        moved = [u for u in s["un"] if 25.5 < u["x"] < 29.0 and 7.0 < u["y"] < 11.5]
        check(len(moved) >= 3, f"우클릭 이동 → 유닛이 언덕 입구(열 26~28, 행 7~11)로 이동 ({len(moved)}/4)")
        check(any(u["k"] == "zealot" and abs(u["y"] - 8.6) < 1.3 for u in s["un"]), "질럿이 입구 길목에 도달")
        # 정확한 입구 3칸 진형으로 개별 이동 (질럿 2기 + 파이어뱃 1기 전열 · 마린 1기 후열) → 불지옥 오프닝 공략
        zs = [u for u in s["un"] if u["k"] == "zealot"]
        fbs = [u for u in s["un"] if u["k"] == "firebat"]
        ms = [u for u in s["un"] if u["k"] == "marine"]
        for u, (x, y) in zip(zs, [(26.42, 8.5), (27.5, 8.5)]):
            page.evaluate("([id, x, y]) => Net.send({t:'move', ids:[id], x, y})", [u["id"], x, y])
        for u, (x, y) in zip(fbs, [(28.45, 8.5)]):
            page.evaluate("([id, x, y]) => Net.send({t:'move', ids:[id], x, y})", [u["id"], x, y])
        for u, (x, y) in zip(ms, [(27.5, 10.3)]):
            page.evaluate("([id, x, y]) => Net.send({t:'move', ids:[id], x, y})", [u["id"], x, y])
        page.wait_for_timeout(2600)
        s = st(page)
        zs2 = [u for u in s["un"] if u["k"] == "zealot"]
        ms2 = [u for u in s["un"] if u["k"] == "marine"]
        fb2 = [u for u in s["un"] if u["k"] == "firebat"]
        check(all(abs(u["x"] - x) < 0.25 and abs(u["y"] - y) < 0.25 for u, (x, y) in zip(zs2, [(26.42, 8.5), (27.5, 8.5)])),
              f"질럿 2기가 입구 왼쪽·가운데 칸에 정확히 진형 구성 ({[(u['x'], u['y']) for u in zs2]})")
        check(all(abs(u["x"] - 28.45) < 0.3 and abs(u["y"] - 8.5) < 0.3 for u in fb2),
              f"파이어뱃이 입구 오른쪽 칸 (28.45, 8.5) 에 자리 ({[(u['x'], u['y']) for u in fb2]})")
        check(all(abs(u["y"] - 10.3) < 0.3 for u in ms2), f"마린이 후열 ({[(u['x'], u['y']) for u in ms2]})")
        page.keyboard.press("h")
        page.wait_for_timeout(350)
        s = st(page)
        check(all(u["hold"] == 1 for u in s["un"]), "H → 전체 홀드 상태")
        check(s["hud"]["holdOn"] and any("홀드 ON" in t for t in s["toast"]), "홀드 버튼 ON 표시 · 토스트")
        shot(page, "03_desktop_choke_hold")
        # 클릭 선택 (한 기)
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        z0 = next(u for u in s["un"] if u["k"] == "zealot")
        click_world(page, z0["x"], z0["y"])
        page.wait_for_timeout(250)
        s2 = st(page)
        check(len(s2["sel"]) == 1 and "질럿" in s2["hud"]["selBar"] and "Kills:" in s2["hud"]["selBar"] and "홀드" in s2["hud"]["selBar"],
              f"유닛 클릭 선택 · 선택 바: {s2['hud']['selBar'][:50]}")
        # 드래그 박스 선택
        page.keyboard.press("Escape")
        p0 = world_pt(page, 25.3, 7.0)
        p1 = world_pt(page, 28.9, 11.2)
        page.mouse.move(p0["x"], p0["y"]); page.mouse.down()
        page.mouse.move((p0["x"] + p1["x"]) / 2, (p0["y"] + p1["y"]) / 2, steps=6)
        page.mouse.move(p1["x"], p1["y"], steps=6); page.mouse.up()
        page.wait_for_timeout(250)
        s2 = st(page)
        check(len(s2["sel"]) >= 4, f"좌드래그 박스 선택 → {len(s2['sel'])}기")
        page.keyboard.press("Escape")

        print("5) ⬆ 업그레이드 구매")
        page.click('.stab[data-tab="up"]')
        page.wait_for_timeout(200)
        check(st(page)["tab"] == "up", "업그레이드 탭 전환")
        page.click('.upcard[data-k="atk"]')
        page.wait_for_timeout(400)
        check(st(page)["up"]["atk"] == 0, "시민 0 → 업글 구매 거부")
        page.evaluate("() => Net.send({t:'grant', c: 60})")
        page.wait_for_timeout(500)
        dbg = st(page)["ci"] == 60
        if dbg:
            print("   (IPG_DEBUG=1: 디버그 시민 지급 사용)")
            check(True, "디버그 시민 +60")
            page.click('.upcard[data-k="atk"]')
            page.wait_for_timeout(450)
            page.click('.upcard[data-k="hp"]')
            page.wait_for_timeout(450)
            s = st(page)
            check(s["up"]["atk"] == 1 and s["up"]["hp"] == 1, "공격력 Lv1 · 체력 Lv1 구매")
            check(s["ci"] == 60 - 3 - 2, f"업그레이드 비용 차감 (60→{s['ci']})")
            page.click('.upcard[data-k="income"]')
            page.wait_for_timeout(350)
            shot(page, "04_desktop_upgrade")
            page.click('.stab[data-tab="shop"]')
        else:
            print("   (프로덕션 서버: IPG_DEBUG 비활성 → 디버그 grant 무시, 라운드 보상으로 업그레이드 구매 검증)")
            check(st(page)["ci"] == 0 and st(page)["up"]["atk"] == 0, "디버그 비활성: grant 거부(시민 0 · 업글 0 유지)")

        print("6) ▶ ROUND 1 시작 → 적 하강 · 입구 길막 교전 · 일점사 · 돌파")
        page.click("#btnStart")
        page.wait_for_timeout(500)
        s = st(page)
        check(s["pph"] == "wave" and s["wt"] == 36, "ROUND 1 웨이브 시작 (저글링 36 · 12기씩 떼거리)")
        check(s["sp"] == 1, "기본 배속 1x")
        page.click("#spd3")
        page.wait_for_timeout(300)
        check(st(page)["sp"] == 3, "배속 3x")
        page.wait_for_timeout(2400)
        s = st(page)
        check(len(s["en"]) > 0, f"적 {len(s['en'])}기 하강")
        check(s["hud"]["timer"] != "00:40" and s["tr"] > 0, f"타이머 카운트다운 진행 ({s['hud']['timer']})")
        shot(page, "05_desktop_wave")
        # 적 일점사 (선택 → 적 우클릭)
        page.keyboard.press("f")
        page.wait_for_timeout(200)
        e0 = page.evaluate("() => { const e = G.p.en[0]; return e ? {id: e[0], x: e[2], y: e[3]} : null; }")
        if e0:
            right_click_world(page, e0["x"], e0["y"])
            page.wait_for_timeout(350)
            s = st(page)
            check(s["foc"] == e0["id"], f"적 우클릭 일점사 (eid {e0['id']} · foc {s['foc']})")
        # 교전 중 유닛이 입구에 남아 있는지 확인 (길막)
        page.wait_for_timeout(1200)
        s = st(page)
        front = [u for u in s["un"] if u["y"] < 11.0]
        check(len(front) >= 2, f"홀드한 유닛이 입구에 버티며 교전 ({len(front)}기)")
        shot(page, "06_desktop_battle")
        wait_wave_end(page, lv0=1)   # R1 돌파는 빠를 수 있음(불지옥 오프닝으로 조기 전멸) — 시작 전 Level 1 을 기준으로 기다린다
        s = st(page)
        check(s["pph"] == "prep" and s["lv"] == 2, "ROUND 1 돌파 → Level 2")
        check(20 <= s["k"] <= 36, f"처치 {s['k']}/36기 — 질럿2+파이어뱃+마린 입구 3칸 봉쇄로 저글링 36기 떼거리 처치·돌파 (본부 {s['hp']})")
        check(s["ci"] > 0, f"돌파 보상 시민 지급 (시민 {s['ci']})")
        check(s["hud"]["lv"] == "2" and s["hud"]["startLbl"] == "ROUND 2", "HUD Level 2 · ROUND 2 버튼")
        shot(page, "07_desktop_cleared")
        if not dbg:
            ci1 = s["ci"]
            page.click('.stab[data-tab="up"]')
            page.wait_for_timeout(200)
            page.click('.upcard[data-k="atk"]')
            page.wait_for_timeout(550)
            s = st(page)
            check(s["up"]["atk"] == 1, "돌파 보상 시민으로 공격력 Lv1 구매")
            check(s["ci"] == ci1 - 3, f"업그레이드 비용 차감 ({ci1}→{s['ci']})")
            page.click('.stab[data-tab="shop"]')
            page.wait_for_timeout(200)

        print("7) 스톰(하이 템플러) · 메딕 · 자동 스톰 토글")
        if dbg:
            page.evaluate("() => Net.send({t:'debug_level', n: 3})")
            page.wait_for_timeout(400)
            page.evaluate("() => Net.send({t:'grant', c: 80})")
            page.wait_for_timeout(400)
            s = st(page)
            check(s["lv"] == 3, "디버그 Level 3 → Tier2 해금")
            place_card(page, "medic", 23.5, 15.5, wait=420)
            place_card(page, "hightemplar", 27.0, 12.5, wait=450)
            s = st(page)
            ht = next((u for u in s["un"] if u["k"] == "hightemplar"), None)
            med = next((u for u in s["un"] if u["k"] == "medic"), None)
            check(med is not None and abs(med["x"] - 23.5) < 0.15 and abs(med["y"] - 15.5) < 0.15, f"메딕을 고른 위치에 직접 배치 · 치료 지원 ({med and (med['x'], med['y'])})")
            check(ht is not None and abs(ht["x"] - 27.0) < 0.15 and abs(ht["y"] - 12.5) < 0.15 and 75 <= ht["en"] <= 90 and ht["men"] == 250, f"하이 템플러를 고른 위치에 직접 배치 (에너지 {ht and ht['en']}/250 — 시작 75 + 자연 회복)")
            # 건물(수정 파일런 · 벙커)을 원하는 위치에 직접 건설
            place_card(page, "pylon", 23.5, 14.0, wait=420)
            s = st(page)
            pyl = next((u for u in s["un"] if u["k"] == "pylon"), None)
            check(pyl is not None and abs(pyl["x"] - 23.5) < 0.15 and abs(pyl["y"] - 14.0) < 0.15, f"수정 파일런을 고른 위치 (23.5, 14.0) 에 직접 건설 ({pyl and (pyl['x'], pyl['y'])})")
            place_card(page, "bunker", 27.0, 14.5, wait=420)
            s = st(page)
            bnk = next((u for u in s["un"] if u["k"] == "bunker"), None)
            check(bnk is not None and abs(bnk["x"] - 27.0) < 0.15 and abs(bnk["y"] - 14.5) < 0.15, f"벙커를 고른 위치 (27.0, 14.5) 에 직접 건설 ({bnk and (bnk['x'], bnk['y'])})")
            # 시즈 탱크 — 시즈 모드(공성 모드) 토글 UI (G 단축키 · 💣 시즈모드 버튼)
            place_card(page, "tank", 28.4, 13.2, wait=480)
            s = st(page)
            tk = next((u for u in s["un"] if u["k"] == "tank"), None)
            check(tk is not None and abs(tk["x"] - 28.4) < 0.15 and abs(tk["y"] - 13.2) < 0.15 and tk["siege"] == 0,
                  f"시즈 탱크를 고른 위치 (28.4, 13.2) 에 직접 배치 — 기본은 일반 탱크 모드 ({tk and (tk['x'], tk['y'])})")
            page.evaluate("(id) => IPG.select([id])", tk["id"])
            page.wait_for_timeout(320)
            s = st(page)
            check("시즈 탱크" in s["hud"]["selBar"] and "일반 모드" in s["hud"]["selBar"], f"선택 바 — 일반 모드 표시: {s['hud']['selBar'][:72]}")
            check(not s["hud"]["siegeOn"], "일반 모드일 때 💣 시즈모드 버튼 OFF")
            page.keyboard.press("g")
            page.wait_for_timeout(550)
            s = st(page)
            tk2 = next(u for u in s["un"] if u["id"] == tk["id"])
            check(tk2["siege"] == 1, "G 단축키 → 시즈 모드 전환 (스냅샷 siege=1)")
            check(s["hud"]["siegeOn"], "💣 시즈모드 버튼 ON 표시")
            check(any("시즈 모드 ON" in t for t in s["toast"]), "시즈 모드 ON 토스트")
            check("시즈 모드" in s["hud"]["selBar"], f"선택 바 — 시즈 모드 표시: {s['hud']['selBar'][:72]}")
            shot(page, "16_desktop_siege")
            # 시즈 모드에서는 이동 불가 — 우클릭 이동 시도 → 서버 거부 토스트 · 좌표 유지
            right_click_world(page, 24.5, 12.0)
            page.wait_for_timeout(500)
            s = st(page)
            tk3 = next(u for u in s["un"] if u["id"] == tk["id"])
            check(any("시즈 모드" in t and "이동" in t for t in s["toast"]), f"시즈 모드 이동 거부 토스트 ({s['toast'][-1:]})")
            check(tk3["siege"] == 1 and abs(tk3["x"] - 28.4) < 0.2 and abs(tk3["y"] - 13.2) < 0.2,
                  f"시즈 모드 — 이동 불가 (좌표 유지 {tk3['x']}, {tk3['y']})")
            # 💣 시즈모드 버튼 클릭 → 시즈 모드 해제
            page.click("#btnSiege")
            page.wait_for_timeout(550)
            s = st(page)
            tk4 = next(u for u in s["un"] if u["id"] == tk["id"])
            check(tk4["siege"] == 0 and not s["hud"]["siegeOn"], "💣 시즈모드 버튼 클릭 → 시즈 모드 해제")
            # 다시 버튼으로 시즈 모드 ON (세이브/이어하기 검증용)
            page.click("#btnSiege")
            page.wait_for_timeout(550)
            s = st(page)
            tk5 = next(u for u in s["un"] if u["id"] == tk["id"])
            check(tk5["siege"] == 1 and s["hud"]["siegeOn"], "💣 시즈모드 버튼 클릭 → 시즈 모드 다시 ON")
            # 다른 유닛·건물과 겹치는 위치 → 거부 토스트 · 대기 유지
            n_before = len(s["un"])
            page.click('.card[data-k="marine"]')
            page.wait_for_timeout(200)
            click_world(page, 23.5, 14.0)
            page.wait_for_timeout(350)
            s = st(page)
            check(len(s["un"]) == n_before and any("겹치는" in t for t in s["toast"]), f"다른 유닛·건물과 겹치는 위치 → 거부 토스트 ({s['toast'][-1:]})")
            check(s["pending"] == "marine", "겹침 거부 후 배치 대기 유지")
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            check(st(page)["pending"] is None, "Esc → 배치 대기 해제")
            # 자동 스톰 토글 끄기
            page.click("#btnAutoStorm")
            page.wait_for_timeout(350)
            check(st(page)["as"] == 0 and "OFF" in st(page)["hud"]["autoStorm"], "자동 스톰 토글 OFF")
            # 하이 템플러 선택 → T → 스톰 조준 모드 → 바닥 클릭 시전
            en_before = next(u for u in st(page)["un"] if u["id"] == ht["id"])["en"]
            page.evaluate("(id) => IPG.select([id])", ht["id"])
            page.wait_for_timeout(200)
            page.keyboard.press("t")
            page.wait_for_timeout(250)
            s = st(page)
            check(s["stormMode"] and s["hud"]["stormOn"] and "스톰" in s["hud"]["hint"], "T → 스톰 시전 모드 · 힌트 · 버튼 ON")
            en_pre = next(u for u in s["un"] if u["id"] == ht["id"])["en"]
            click_world(page, 27.5, 8.6)
            page.wait_for_timeout(450)
            s = st(page)
            ht2 = next(u for u in s["un"] if u["id"] == ht["id"])
            check(not s["stormMode"] and ht2["en"] < en_pre - 65, f"바닥 클릭 → 스톰 시전 · 75 에너지 차감 ({en_pre} → {ht2['en']})")
            shot(page, "08_desktop_storm_cast")
            page.click("#btnAutoStorm")
            page.wait_for_timeout(300)
            check(st(page)["as"] == 1 and st(page)["hud"]["autoStormOn"], "자동 스톰 다시 ON")
        else:
            # 프로덕션: 하이 템플러 없이 스톰 버튼 → 거부 토스트
            page.click("#btnStorm")
            page.wait_for_timeout(300)
            check(not st(page)["stormMode"] and any("하이 템플러" in t for t in st(page)["toast"]), "하이 템플러 없이 스톰 버튼 → 거부 안내")
            page.click("#btnAutoStorm")
            page.wait_for_timeout(300)
            check(st(page)["as"] == 0, "자동 스톰 토글 OFF")
            page.click("#btnAutoStorm")
            page.wait_for_timeout(300)
            # 시즈 탱크 없이 💣 시즈모드 버튼 → 거부 안내
            page.click("#btnSiege")
            page.wait_for_timeout(300)
            check(any("시즈 탱크" in t for t in st(page)["toast"]), "시즈 탱크 없이 💣 시즈모드 버튼 → 거부 안내")

        print("8) 판매(정비 prep 100% 전액 환불) · 자동진행 · 정보 탭 · 도움말 · 채팅")
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        # 한 기 선택 후 판매 — 정비(prep) 시간에는 시민 100% 전액 환불
        page.keyboard.press("f")
        page.wait_for_timeout(250)
        s = st(page)
        n0 = len(s["un"]); ci0 = s["ci"]
        check(s["pph"] == "prep", "라운드 돌파 후 정비(prep) 단계")
        sold = s["un"][0]
        cost = page.evaluate("k => ART.ALLY[k].cost", sold["k"])
        page.evaluate("(id) => IPG.select([id])", sold["id"])
        page.wait_for_timeout(300)
        s_sel = st(page)
        check(("+" + str(cost)) in s_sel["hud"]["btnSell"] and "100%" in s_sel["hud"]["btnSellTitle"], f"정비 중 판매 버튼 수치 = 100% 환불액 '{s_sel['hud']['btnSell']}' (원가 {cost})")
        page.click("#btnSell")
        page.wait_for_timeout(450)
        s = st(page)
        check(len(s["un"]) == n0 - 1, f"판매 → 유닛 {n0}→{len(s['un'])}기")
        check(s["ci"] == ci0 + cost, f"정비 중 판매 → 시민 100% 전액 환불 (+{s['ci'] - ci0} / 원가 {cost})")
        page.keyboard.press("Escape")
        page.click('.stab[data-tab="info"]')
        page.wait_for_timeout(400)
        s = st(page)
        check(s["online"] >= 1 and "영빈" in page.inner_text("#onlineBox"), "접속자 목록에 나")
        check("돌파" in page.inner_text("#annBox"), "돌파 소식 공지")
        page.click("#btnHelp")
        page.wait_for_timeout(250)
        help2 = page.inner_text("#helpOverlay")
        check(page.evaluate("() => !document.getElementById('helpOverlay').classList.contains('hidden')"), "도움말 오버레이 열림")
        for kw in ("자유 RTS 컨트롤", "홀드", "사이오닉 스톰", "배치 대기", "보라색 플랫폼", "100%", "모바일", "시즈"):
            check(kw in help2, f"도움말 '{kw}'")
        shot(page, "09_desktop_help")
        page.click("#helpClose")
        page.click("#btnChat")
        page.wait_for_timeout(250)
        page.fill("#chatInput", "언덕 입구막기 화이팅")
        page.keyboard.press("Enter")
        page.wait_for_timeout(600)
        check("언덕 입구막기 화이팅" in page.inner_text("#chatList"), "채팅 전송 → 목록 표시")
        page.click("#chatClose")
        page.click('.stab[data-tab="shop"]')

        print("9) 세이브(v2) → 새로고침 → 이어하기")
        page.wait_for_timeout(300)
        page.evaluate("() => Save.write(G, true)")
        sv = page.evaluate("() => Save.read()")
        slv = st(page)["lv"]
        sn = len(st(page)["un"])
        check(sv and sv["lv"] == slv and sv["base"] == 1 and sv["v"] == 2, f"세이브 v2 기록 lv {sv and sv['lv']} v {sv and sv['v']}")
        check(sv and len(sv["un"]) == sn and any(abs(u[1] - round(u[1])) > 0.001 or abs(u[2] - round(u[2])) > 0.001 for u in sv["un"]),
              f"세이브에 연속 좌표 저장 {sv and sv['un'][0]}")
        key = page.evaluate("() => Object.keys(localStorage).filter(k => k.startsWith('ipg_save'))")
        check(key == ["ipg_save_v2"], f"localStorage 세이브 키 ipg_save_v2 ({key})")
        page.reload(wait_until="load")
        page.wait_for_timeout(900)
        check(page.evaluate("() => !document.getElementById('continueBox').classList.contains('hidden')"), "이어하기 버튼 표시")
        page.click("#continueBtn")
        wait_joined(page)
        page.wait_for_timeout(500)
        s = st(page)
        check(s["lv"] == slv and len(s["un"]) == sn, f"이어하기 복원 Level {s['lv']} · 유닛 {len(s['un'])}기")
        check(all(any(abs(u["x"] - ru[1]) < 0.2 and abs(u["y"] - ru[2]) < 0.2 for ru in sv["un"]) for u in s["un"]), "복원된 유닛이 저장된 연속 좌표 그대로")
        if dbg:
            check(s["up"]["atk"] == 1, "업그레이드 복원")
            tk_r = next((u for u in s["un"] if u["k"] == "tank"), None)
            check(tk_r is not None and tk_r["siege"] == 1, "세이브/이어하기 후 시즈 탱크 시즈 모드 유지")
            check(any(len(ru) >= 4 and ru[0] == "tank" and ru[3] == 1 for ru in sv["un"]), "세이브 유닛 행에 시즈 플래그 저장")
            check(s["hud"]["siegeOn"], "복원 후 시즈모드 버튼 ON 유지")
        shot(page, "10_desktop_continue")

        print("10) 실시간 — 친구 접속 · 채팅 · 관전")
        ctx2 = br.new_context(viewport={"width": 900, "height": 640}, device_scale_factor=1)
        pg2 = ctx2.new_page()
        hook(pg2, "friend")
        pg2.goto(BASE + "/", wait_until="load")
        pg2.wait_for_timeout(600)
        pg2.fill("#nickInput", "친구")
        pg2.evaluate("() => HUD.setBaseSel(3)")
        pg2.click("#joinBtn")
        wait_joined(pg2)
        check(st(pg2)["base"] == 3, f"친구는 3번 기지 (base {st(pg2)['base']})")
        pg2.wait_for_timeout(600)
        s1 = st(page)
        check(s1["online"] >= 2 and any(o.get("n") == "친구" for o in (page.evaluate("() => G.online") or [])), f"접속자 {s1['online']}명 · 친구 표시")
        pg2.click("#btnChat")
        pg2.wait_for_timeout(200)
        pg2.fill("#chatInput", "친구 왔다 ㅋㅋ")
        pg2.keyboard.press("Enter")
        page.wait_for_timeout(700)
        check("친구 왔다 ㅋㅋ" in page.inner_text("#chatList"), "친구 채팅 수신")
        page.click('.stab[data-tab="info"]')
        page.wait_for_timeout(500)
        page.evaluate("() => { const q=(G.online||[]).find(q=>!q.me); if(q) Net.send({t:'spectate', id:q.id}); }")
        page.wait_for_timeout(600)
        s = st(page)
        check(s["watch"] and s["hasSpec"], "친구 기지 관전 진입")
        check(page.evaluate("() => !document.getElementById('specBar').classList.contains('hidden')"), "관전 배너 표시")
        page.evaluate("() => Net.send({t:'speed', v:2})")
        page.wait_for_timeout(500)
        s = st(page)
        check(s["sp"] == 3 and any("관전" in t for t in s["toast"]), f"관전 중 조작 잠금(배속 유지 {s['sp']} · 거부 토스트)")
        shot(page, "11_desktop_spectate")
        page.click("#specBack")
        page.wait_for_timeout(400)
        check(st(page)["watch"] is None, "내 기지 복귀")
        ctx2.close()
        ctx.close()

        # ============================================== 모바일 가로 844×390
        print("11) 모바일 가로 844×390")
        mctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        mp = mctx.new_page()
        hook(mp, "mobile")
        mp.goto(BASE + "/", wait_until="load")
        mp.wait_for_timeout(800)
        mp.fill("#nickInput", "폰영빈")
        mp.evaluate("() => { const b=document.querySelector('#basePick button[data-b=\"2\"]'); b && b.click(); }")
        mp.tap("#joinBtn")
        wait_joined(mp)
        mp.wait_for_timeout(600)
        s = st(mp)
        check(s["view"]["land"] and not s["view"]["rotated"], f"모바일 가로 UI (land={s['view']['land']})")
        check(s["base"] == 2 and s["shopCards"] == 23, "기지 2 선택 · 상점 카드 23")
        for bid in ("btnStorm", "btnHold", "btnAll", "btnSiege"):
            check(mp.evaluate("(id) => { const r=document.getElementById(id).getBoundingClientRect(); return r.width>0 && r.right <= window.innerWidth+1 && r.bottom <= window.innerHeight+1 && r.left>=0; }", bid),
                  f"모바일 액션 버튼 #{bid} 화면 안에 표시")
        shot(mp, "12_mobile_prep")
        # 카드 탭 → 배치 대기(즉시 소환 안 됨) → 보라 플랫폼 탭 → 그 위치에 직접 배치
        mp.evaluate("() => document.querySelector('.card[data-k=\"zealot\"]').scrollIntoView()")
        mp.tap('.card[data-k="zealot"]')
        mp.wait_for_timeout(350)
        s = st(mp)
        check(len(s["un"]) == 0 and s["ci"] == 5 and s["pending"] == "zealot" and s["cardSel"] == ["zealot"] and s["cancelPlace"],
              f"모바일 카드 탭 → 배치 대기 (즉시 소환 안 됨 · 카드 강조 · 취소 버튼) pending={s['pending']}")
        check("배치 대기" in s["hud"]["hint"], "모바일 배치 대기 안내 문구")
        pm = world_pt(mp, 25.0, 13.0)
        mp.touchscreen.tap(pm["x"], pm["y"])
        mp.wait_for_timeout(420)
        s = st(mp)
        check(len(s["un"]) == 1 and s["un"][0]["k"] == "zealot" and abs(s["un"][0]["x"] - 25.0) < 0.2 and abs(s["un"][0]["y"] - 13.0) < 0.2 and s["ci"] == 4,
              f"모바일 보라 플랫폼 탭 → 그 위치에 직접 배치 ({s['un'] and (s['un'][0]['x'], s['un'][0]['y'])}) · 시민 4")
        check(s["pending"] is None and not s["cancelPlace"], "모바일 배치 후 배치 대기 해제")
        # 모바일에서도 같은 카드 재탭으로 배치 대기 해제
        mp.evaluate("() => document.querySelector('.card[data-k=\"firebat\"]').scrollIntoView()")
        mp.tap('.card[data-k="firebat"]')
        mp.wait_for_timeout(300)
        check(st(mp)["pending"] == "firebat", "모바일 파이어뱃 카드 탭 → 배치 대기")
        mp.tap('.card[data-k="firebat"]')
        mp.wait_for_timeout(300)
        s = st(mp)
        check(s["pending"] is None and len(s["un"]) == 1 and s["ci"] == 4, "모바일 같은 카드 재탭 → 배치 대기 해제 (유닛·시민 유지)")
        # 유닛 탭 선택 → 빈 바닥 탭 이동
        u0 = s["un"][0]
        p0 = world_pt(mp, u0["x"], u0["y"])
        mp.touchscreen.tap(p0["x"], p0["y"])
        mp.wait_for_timeout(300)
        check(len(st(mp)["sel"]) == 1, "모바일 유닛 탭 선택")
        p1 = world_pt(mp, 27.3, 8.8)
        mp.touchscreen.tap(p1["x"], p1["y"])
        mp.wait_for_timeout(2200)
        s = st(mp)
        check(abs(s["un"][0]["y"] - 8.8) < 1.2 and abs(s["un"][0]["x"] - 27.3) < 1.5, f"모바일 빈 바닥 탭 → 이동 ({s['un'][0]['x']}, {s['un'][0]['y']})")
        # 홀드 버튼
        mp.tap("#btnHold")
        mp.wait_for_timeout(450)
        s = st(mp)
        check(s["un"][0]["hold"] == 1 and s["hud"]["holdOn"], "모바일 ⛨ 홀드 버튼 → 홀드 상태")
        # 스톰 버튼 (하이 템플러 없으면 안내 토스트)
        mp.tap("#btnStorm")
        mp.wait_for_timeout(300)
        s = st(mp)
        check(not s["stormMode"], "모바일 ⚡ 스톰 버튼 — 하이 템플러 없으면 거부 안내")
        # 시즈모드 버튼 (시즈 탱크 없으면 안내 토스트)
        mp.tap("#btnSiege")
        mp.wait_for_timeout(300)
        s = st(mp)
        check(any("시즈 탱크" in t for t in s["toast"]), "모바일 💣 시즈모드 버튼 — 시즈 탱크 없으면 거부 안내")
        # 전체 선택 버튼
        mp.tap("#btnAll")
        mp.wait_for_timeout(250)
        check(len(st(mp)["sel"]) == 1, "모바일 전체 선택 버튼")
        # 모바일에서 건물/유닛을 고른 위치에 직접 배치 후 — 정비(prep) 판매 100% · 웨이브 중 60% 검증
        mp.evaluate("() => document.querySelector('.card[data-k=\"firebat\"]').scrollIntoView()")
        mp.tap('.card[data-k="firebat"]')
        mp.wait_for_timeout(250)
        pf = world_pt(mp, 24.5, 12.0)
        mp.touchscreen.tap(pf["x"], pf["y"])
        mp.wait_for_timeout(420)
        s = st(mp)
        fb = next((u for u in s["un"] if u["k"] == "firebat"), None)
        check(fb is not None and abs(fb["x"] - 24.5) < 0.2 and abs(fb["y"] - 12.0) < 0.2 and s["ci"] == 2,
              f"모바일 파이어뱃을 고른 위치 (24.5, 12.0) 에 직접 배치 ({fb and (fb['x'], fb['y'])}) · 시민 2")
        mp.evaluate("(id) => IPG.select([id])", fb["id"])
        mp.wait_for_timeout(320)
        s = st(mp)
        check(s["pph"] == "prep" and "+2" in s["hud"]["btnSell"] and "100%" in s["hud"]["btnSellTitle"],
              f"모바일 정비 중 판매 버튼 100% 환불액 '{s['hud']['btnSell']}'")
        # 시작 버튼 탭 → 웨이브
        mp.tap("#btnStart")
        mp.wait_for_timeout(700)
        check(st(mp)["pph"] == "wave", "모바일 ROUND 1 시작")
        mp.wait_for_timeout(320)
        s = st(mp)
        check("60%" in s["hud"]["btnSellTitle"] and "+1" in s["hud"]["btnSell"],
              f"모바일 웨이브 중 판매 버튼 60% 환급액 '{s['hud']['btnSell']}'")
        ci_before = s["ci"]
        mp.tap("#btnSell")
        mp.wait_for_timeout(420)
        s = st(mp)
        check(not any(u["k"] == "firebat" for u in s["un"]) and s["ci"] == ci_before + 1, f"모바일 웨이브 중 판매 → 60% 환급 (+{s['ci'] - ci_before})")
        mp.tap("#spd2")
        mp.wait_for_timeout(2500)
        shot(mp, "13_mobile_wave")
        s = st(mp)
        check(len(s["en"]) > 0 and s["sp"] == 2, f"모바일 교전 (적 {len(s['en'])}기 · 2x)")
        mctx.close()
        br.close()

    print()
    print("JS ERRORS:", errors)
    if errors:
        FAILS.append("JS 오류 %d건" % len(errors))
    if FAILS:
        print(f"FAILED {len(FAILS)}건:")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL UI TESTS PASSED")


if __name__ == "__main__":
    main()
