"""🛡️ 골라서 개인입구막기 — 헤드리스 크롬 UI·조작·실시간 검증 (로컬/라이브 서버 필요)

  IPG_DEBUG=1 PORT=8010 python3 app.py &
  python3 tests/test_ui.py [base_url]

검증 항목 (원작 언덕 지형 · 자유 RTS 컨트롤 + 타이머 생존 개편)
  - 로비(새 규칙 안내) → 입장 · 상단 HUD · 카운트다운 타이머 · 미니맵 · 23종 상점 카드
  - 상점 카드 클릭 = 즉시 소환(내 플랫폼 소환 지점) · 시민 차감 · 잠금 카드(Tier2/3)
  - 전체 선택(F) → 우클릭 이동(언덕 입구) → 홀드(H) · 드래그 박스 선택 · 클릭 선택
  - ▶ ROUND 시작 → 적이 흙 언덕에서 절벽을 끼고 내려와 입구에서 길막 교전 → 3x → 돌파
  - 적 우클릭 일점사 · 스톰 버튼/단축키(T)+바닥 클릭 직접 시전 · 자동 스톰 토글 · 메딕 소환
  - 판매 · 업그레이드 · 자동진행 · 도움말 · 정보 탭(TOP10/접속자) · 채팅
  - 세이브(ipg_save_v2, 연속 좌표) → 새로고침 → 이어하기 · 친구 접속 · 관전
  - 모바일 가로 844×390: 가로 UI · 카드 탭 소환 · 유닛 탭 선택 · 빈 바닥 탭 이동 · 홀드 · 시작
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


def st(page):
    return page.evaluate("""() => ({
        ph: G.ph, base: G.base, n: G.p && G.p.n, lv: G.p && G.p.lv, pph: G.p && G.p.ph, ci: G.p && G.p.ci,
        k: G.p && G.p.k, hp: G.p && G.p.hp, sp: G.p && G.p.sp, au: G.p && G.p.au, as: G.p && G.p.as,
        lim: G.p && G.p.lim, tr: G.p && G.p.tr, sx: G.p && G.p.sx, sy: G.p && G.p.sy,
        up: G.p && Object.assign({}, G.p.up),
        un: G.p ? G.p.un.map(u => ({id: u[0], k: u[1], x: u[2], y: u[3], hp: u[4], mhp: u[5], sh: u[6], msh: u[7], kills: u[8], en: u[9], men: u[10], hold: u[11]})) : [],
        en: G.p ? G.p.en.map(e => ({id: e[0], k: e[1], x: e[2], y: e[3], hp: e[4]})) : [],
        q: G.p ? G.p.q : 0, wk: G.p ? G.p.wk : 0, wt: G.p ? G.p.wt : 0, foc: G.p ? G.p.foc : 0,
        stm: G.p ? G.p.stm.length : 0,
        sel: G.sel.slice(), stormMode: G.stormMode, tab: G.tab, watch: G.watch,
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
               hint: document.getElementById('hintBar').classList.contains('show') ? document.getElementById('hintBar').textContent : '',
               selBar: document.getElementById('selBar').classList.contains('hidden') ? '' : document.getElementById('selBar').innerText.replace(/\\n/g, ' ') },
    })""")


def wait_joined(page):
    page.wait_for_function("() => G.ph === 'play' && G.p && G.p.st && ART.grid() && ART.ready()", timeout=15000)
    page.wait_for_timeout(300)


def wait_wave_end(page, timeout=180000):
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
        for kw in ("원작 언덕 지형", "흙 언덕", "바위 절벽", "보라 우주 플랫폼", "자유 RTS 컨트롤", "스톰", "메딕", "타이머 생존", "20 ROUND", "TOP10"):
            check(kw in sub, f"로비 부제 '{kw}'")
        help_txt = page.inner_text(".lobbyHelp")
        for kw in ("자유 RTS 컨트롤", "소환 지점", "홀드(H)", "충돌 반경", "사이오닉 스톰(75)", "자동 스톰", "메딕", "유닛 23종",
                   "타이머 생존", "시민이 지급", "일점사", "T** + 바닥" if False else "바닥 클릭"):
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
        check(s["hud"]["hint"] != "" and "소환" in s["hud"]["hint"], "하단 힌트 표시")
        # 60fps 측정 (rAF 간격)
        fps = page.evaluate("""() => new Promise(res => { let n=0, t0=performance.now(); function f(t){ n++; if (t - t0 < 800) requestAnimationFrame(f); else res(n/((t-t0)/1000)); } requestAnimationFrame(f); })""")
        check(fps > 40, f"렌더 루프 {fps:.1f} fps (헤드리스)")
        shot(page, "02_desktop_prep")

        print("3) 🛒 상점 카드 클릭 = 즉시 소환 (격자 배치 없음)")
        for _ in range(3):
            page.click('.card[data-k="zealot"]')
            page.wait_for_timeout(220)
        for _ in range(2):
            page.click('.card[data-k="marine"]')
            page.wait_for_timeout(220)
        page.wait_for_timeout(300)
        s = st(page)
        keys = [u["k"] for u in s["un"]]
        check(keys == ["zealot", "zealot", "zealot", "marine", "marine"], f"카드 클릭 5회 → 즉시 소환 {keys}")
        check(s["ci"] == 0, "시민 5 → 0")
        check(all(((u["x"] - 25.0) ** 2 + (u["y"] - 12.0) ** 2) ** 0.5 < 2.8 for u in s["un"]), "모두 내 플랫폼 소환 지점 주변에 등장")
        # 잠긴 카드 클릭 → 거부 토스트 (유닛 수 유지)
        page.click('.card[data-k="tank"]')
        page.wait_for_timeout(350)
        s = st(page)
        check(len(s["un"]) == 5 and any("해금" in t for t in s["toast"]), "잠금 카드(Tier2) 클릭 → 거부 토스트")

        print("4) 선택(F) → 우클릭 이동(입구) → 홀드(H)")
        page.keyboard.press("f")
        page.wait_for_timeout(200)
        s = st(page)
        check(len(s["sel"]) == 5, "F 전체 선택 5기")
        check("5기 선택됨" in s["hud"]["hint"], "선택 힌트 표시")
        right_click_world(page, 27.5, 8.8)
        page.wait_for_timeout(2600)
        s = st(page)
        moved = [u for u in s["un"] if 25.5 < u["x"] < 29.0 and 7.0 < u["y"] < 11.5]
        check(len(moved) >= 4, f"우클릭 이동 → 유닛이 언덕 입구(열 26~28, 행 7~11)로 이동 ({len(moved)}/5)")
        check(any(u["k"] == "zealot" and abs(u["y"] - 8.6) < 1.3 for u in s["un"]), "질럿이 입구 길목에 도달")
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
        check(s["pph"] == "wave" and s["wt"] == 16, "ROUND 1 웨이브 시작 (저글링 16)")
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
        wait_wave_end(page)
        s = st(page)
        check(s["pph"] == "prep" and s["lv"] == 2, "ROUND 1 돌파 → Level 2")
        check(s["k"] == 16, f"처치 16기 ({s['k']})")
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
            page.click('.card[data-k="medic"]')
            page.wait_for_timeout(350)
            page.click('.card[data-k="hightemplar"]')
            page.wait_for_timeout(450)
            s = st(page)
            ht = next((u for u in s["un"] if u["k"] == "hightemplar"), None)
            med = next((u for u in s["un"] if u["k"] == "medic"), None)
            check(med is not None, "메딕 소환 (치료 지원)")
            check(ht is not None and 75 <= ht["en"] <= 90 and ht["men"] == 250, f"하이 템플러 소환 (에너지 {ht and ht['en']}/250 — 시작 75 + 자연 회복)")
            # 자동 스톰 토글 끄기
            page.click("#btnAutoStorm")
            page.wait_for_timeout(350)
            check(st(page)["as"] == 0 and "OFF" in st(page)["hud"]["autoStorm"], "자동 스톰 토글 OFF")
            # 하이 템플러 선택 → T → 스톰 조준 모드 → 바닥 클릭 시전
            page.evaluate("(id) => IPG.select([id])", ht["id"])
            page.wait_for_timeout(200)
            page.keyboard.press("t")
            page.wait_for_timeout(250)
            s = st(page)
            check(s["stormMode"] and s["hud"]["stormOn"] and "스톰" in s["hud"]["hint"], "T → 스톰 시전 모드 · 힌트 · 버튼 ON")
            click_world(page, 27.5, 8.6)
            page.wait_for_timeout(450)
            s = st(page)
            ht2 = next(u for u in s["un"] if u["id"] == ht["id"])
            check(not s["stormMode"] and ht2["en"] < 30, f"바닥 클릭 → 스톰 시전 · 75 에너지 차감 ({ht['en']} → {ht2['en']})")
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

        print("8) 판매 · 자동진행 · 정보 탭 · 도움말 · 채팅")
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        # 한 기 선택 후 판매
        page.keyboard.press("f")
        page.wait_for_timeout(250)
        s = st(page)
        n0 = len(s["un"]); ci0 = s["ci"]
        sold = s["un"][0]
        page.evaluate("(id) => IPG.select([id])", sold["id"])
        page.wait_for_timeout(200)
        page.click("#btnSell")
        page.wait_for_timeout(450)
        s = st(page)
        check(len(s["un"]) == n0 - 1, f"판매 → 유닛 {n0}→{len(s['un'])}기")
        check(s["ci"] > ci0, f"판매 환급 시민 +{s['ci'] - ci0}")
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
        for kw in ("자유 RTS 컨트롤", "홀드", "사이오닉 스톰", "소환 지점", "모바일"):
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
        for bid in ("btnStorm", "btnHold", "btnAll"):
            check(mp.evaluate("(id) => { const r=document.getElementById(id).getBoundingClientRect(); return r.width>0 && r.right <= window.innerWidth+1 && r.bottom <= window.innerHeight+1 && r.left>=0; }", bid),
                  f"모바일 액션 버튼 #{bid} 화면 안에 표시")
        shot(mp, "12_mobile_prep")
        # 카드 탭 → 즉시 소환
        mp.evaluate("() => document.querySelector('.card[data-k=\"zealot\"]').scrollIntoView()")
        mp.tap('.card[data-k="zealot"]')
        mp.wait_for_timeout(350)
        s = st(mp)
        check(len(s["un"]) == 1 and s["un"][0]["k"] == "zealot" and s["ci"] == 4, "모바일 카드 탭 → 즉시 소환 (시민 4)")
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
        # 전체 선택 버튼
        mp.tap("#btnAll")
        mp.wait_for_timeout(250)
        check(len(st(mp)["sel"]) == 1, "모바일 전체 선택 버튼")
        # 시작 버튼 탭 → 웨이브
        mp.tap("#btnStart")
        mp.wait_for_timeout(700)
        check(st(mp)["pph"] == "wave", "모바일 ROUND 1 시작")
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
