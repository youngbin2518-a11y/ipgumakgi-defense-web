"""🛡️ 골라서 개인입구막기 — 헤드리스 크롬 UI·조작·실시간 검증 (로컬 서버 필요)

  IPG_DEBUG=1 PORT=8010 python3 app.py &
  python3 tests/test_ui.py [base_url]

검증 항목
  - 로비(원작 규칙 안내) → 입장 · 상단 HUD(Level/시민/처치/본부/유닛/배속/자동) · Level 패널 · 타이머 · 미니맵
  - 🛒 유닛 선택: 카드 클릭 → 초록 칸 하이라이트 → 클릭 배치(질럿3+파이어뱃) · 시민 차감 · 잠금 카드(Tier2/3)
  - ⬆ 업그레이드: 카드 클릭 구매(디버그 grant 후) · 레벨/비용 표시
  - ▶ ROUND 시작 → 적이 흙길로 내려와 입구에서 교전 · 3x 배속 · 돌파(보상 시민·복귀)
  - 유닛 선택(클릭·박스 드래그) · 우클릭 이동 · 적 일점사 · 판매 · 전체 선택(F)
  - 이어하기(세이브 복원) · 도움말 오버레이 · TOP10/접속자/돌파 소식(정보 탭)
  - 실시간: 채팅 양방향 · 접속자 2명 · 관전(조작 잠금·복귀)
  - 모바일 가로 844×390: 가로 UI · 카드 탭 → 칸 탭 배치 · 시작 버튼 탭
  - JS 오류 0 · 스크린샷 생성
"""
import json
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


def tile_pt(page, gx, gy):
    """타일 중심의 클라이언트 좌표"""
    return page.evaluate("""([gx, gy]) => { const cv=document.getElementById('game'); const r=cv.getBoundingClientRect(); const st=Renderer.state();
        const lx = (gx + 0.5 - Renderer.cam.x) * Renderer.cam.z + st.W/2;
        const ly = (gy + 0.5 - Renderer.cam.y) * Renderer.cam.z + st.H/2;
        return {x: r.left + lx, y: r.top + ly, lx, ly, w: r.width, h: r.height}; }""", [gx, gy])


def click_tile(page, gx, gy, button="left"):
    p = tile_pt(page, gx, gy)
    page.mouse.click(p["x"], p["y"], button=button)
    return p


def st(page):
    return page.evaluate("""() => ({
        ph: G.ph, base: G.base, n: G.p && G.p.n, lv: G.p && G.p.lv, pph: G.p && G.p.ph, ci: G.p && G.p.ci,
        k: G.p && G.p.k, hp: G.p && G.p.hp, sp: G.p && G.p.sp, au: G.p && G.p.au, up: G.p && Object.assign({}, G.p.up),
        un: G.p ? G.p.un.map(u => [u[0], u[1], u[2], u[3]]) : [], en: G.p ? G.p.en.length : 0, q: G.p ? G.p.q : 0,
        wk: G.p ? G.p.wk : 0, wt: G.p ? G.p.wt : 0, foc: G.p ? G.p.foc : 0,
        sel: G.sel.slice(), shopKey: G.shopKey, tab: G.tab,
        lay: !!(ART.grid && ART.grid()), sprites: ART.ready(), z: Renderer.state(), view: View.state(),
        shopCards: document.querySelectorAll('#shopGrid .card').length,
        lockedCards: document.querySelectorAll('#shopGrid .card.lock').length,
        selCards: document.querySelectorAll('#shopGrid .card.sel').length,
        upCards: document.querySelectorAll('#upList .upcard').length,
        online: (G.online || []).length, lb: (G.lb || []).length, ch: (G.ch || []).length,
        watch: G.watch, hasSpec: !!(G.spec && G.spec.p),
        toast: [...document.querySelectorAll('#toasts .toast')].map(t => t.textContent),
        hud: { lv: document.getElementById('lvNum').textContent, cit: document.getElementById('hudCit').textContent,
               kills: document.getElementById('hudKills').textContent, core: document.getElementById('hudCore').textContent,
               units: document.getElementById('hudUnits').textContent, timer: document.getElementById('timer').textContent,
               start: !document.getElementById('btnStart').classList.contains('hidden'),
               startLbl: document.getElementById('startLbl').textContent,
               lvPanel: document.getElementById('lvList').innerText.replace(/\\n/g, ' '),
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
        for kw in ("우주 플랫폼", "Space Platform", "독립 방어 기지", "입구 길막", "20 ROUND", "TOP10"):
            check(kw in sub, f"로비 부제 '{kw}'")
        help_txt = page.inner_text(".lobbyHelp")
        for kw in ("입구 막기(길막)", "3칸 폭", "유닛 22종", "Tier 1", "Tier 2", "Tier 3", "하이 템플러", "수정 파일런",
                   "시민은 저축", "전사한 병력은 라운드를 돌파하면 복귀", "드래그 앤 드롭", "일점사"):
            check(kw in help_txt, f"로비 도움말 '{kw}'")
        check(page.evaluate("() => document.querySelectorAll('#basePick button').length") == 6, "기지 선택 6개")
        check(page.evaluate("() => document.querySelectorAll('#basePick button.on').length") == 1, "기본 기지 선택")
        check(page.evaluate("() => document.getElementById('minimap').width") == 256, "미니맵 캔버스 256")

        print("2) 입장 · 상단 HUD · Level 패널 · 미니맵")
        page.fill("#nickInput", "영빈")
        page.click("#joinBtn")
        wait_joined(page)
        s = st(page)
        check(s["ph"] == "play" and s["pph"] == "prep" and s["lv"] == 1, "입장 → Level 1 정비 단계")
        check(s["ci"] == 5, "시작 시민 5")
        check(s["hp"] == 1000, "본부 HP 1000")
        check(s["sp"] == 1, "기본 배속 1x")
        check(s["lay"] and s["sprites"], "기지 레이아웃 적용 · 스프라이트 로드")
        check(s["shopCards"] == 22 and s["upCards"] == 6, "상점 카드 22 · 업그레이드 카드 6")
        check(s["lockedCards"] == 16, "Level 1 잠금 카드 16종(Tier2 8 + Tier3 8)")
        check(s["hud"]["start"] and s["hud"]["startLbl"] == "ROUND 1", "ROUND 1 시작 버튼")
        check("내 기지" in s["hud"]["lvPanel"] and "Lv 1" in s["hud"]["lvPanel"], "Level 패널(내 기지 · Lv 1)")
        check(s["z"]["vw"] > 30, f"데스크톱 기본 줌: {s['z']['vw']:.1f}타일 폭 (기지 전체 보임)")
        shot(page, "02_desktop_prep")

        print("3) 🛒 유닛 선택(골라서) → 초록 칸 배치")
        page.click('.card[data-k="zealot"]')
        page.wait_for_timeout(200)
        s = st(page)
        check(s["shopKey"] == "zealot" and s["selCards"] == 1, "질럿 카드 선택(배치 모드)")
        check("배치 중: 질럿" in s["hud"]["hint"], "배치 힌트 표시")
        click_tile(page, 14, 5)
        page.wait_for_timeout(350)
        click_tile(page, 15, 5)
        page.wait_for_timeout(350)
        click_tile(page, 16, 5)
        page.wait_for_timeout(350)
        page.click('.card[data-k="firebat"]')
        page.wait_for_timeout(150)
        click_tile(page, 15, 6)
        page.wait_for_timeout(450)
        s = st(page)
        keys = [u[1] for u in s["un"]]
        check(keys == ["zealot", "zealot", "zealot", "firebat"], f"배치 결과 {keys}")
        check(s["ci"] == 0, "시민 5 → 0 (질럿3 + 파이어뱃1)")
        check(s["hud"]["units"] == "4" and s["hud"]["cit"] == "0", "HUD 유닛 4 · 시민 0")
        # 잠긴 카드 클릭 배치 시도 → 거부 토스트
        page.click('.card[data-k="tank"]')
        page.wait_for_timeout(150)
        click_tile(page, 14, 7)
        page.wait_for_timeout(400)
        s = st(page)
        check(len(s["un"]) == 4, "잠금(Tier2) 유닛은 배치 거부")
        # 절벽 칸 배치 거부
        page.click('.card[data-k="marine"]')
        page.wait_for_timeout(120)
        click_tile(page, 1, 1)
        page.wait_for_timeout(350)
        s = st(page)
        check(len(s["un"]) == 4, "절벽 칸 배치 거부")
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        shot(page, "03_desktop_built")

        print("4) ⬆ 업그레이드 구매")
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

        print("5) ▶ ROUND 1 시작 → 교전 · 배속 · 돌파")
        page.click("#btnStart")
        page.wait_for_timeout(500)
        s = st(page)
        check(s["pph"] == "wave" and s["wt"] == 16, "ROUND 1 웨이브 시작 (저글링 16)")
        page.click("#spd3")
        page.wait_for_timeout(300)
        check(st(page)["sp"] == 3, "배속 3x")
        page.wait_for_timeout(2600)
        s = st(page)
        check(s["en"] > 0 and s["k"] >= 0, f"적 {s['en']}기 진입·교전")
        shot(page, "05_desktop_wave")
        # 유닛 선택(클릭)
        click_tile(page, 15, 5)
        page.wait_for_timeout(200)
        s = st(page)
        check(len(s["sel"]) == 1 and "질럿" in s["hud"]["selBar"] and "Kills:" in s["hud"]["selBar"], f"유닛 클릭 선택 · 선택 바: {s['hud']['selBar'][:40]}")
        # 적 일점사(우클릭)
        epos = page.evaluate("""() => { const e=G.p.en[0]; if(!e) return null; const cv=document.getElementById('game'); const r=cv.getBoundingClientRect(); const st=Renderer.state();
            return {x: r.left + (e[2]-Renderer.cam.x)*Renderer.cam.z + st.W/2, y: r.top + (e[3]-Renderer.cam.y)*Renderer.cam.z + st.H/2, id: e[0]}; }""")
        if epos:
            page.mouse.click(epos["x"], epos["y"], button="right")
            page.wait_for_timeout(350)
            check(st(page)["foc"] == epos["id"], f"적 우클릭 일점사 (eid {epos['id']})")
        wait_wave_end(page)
        s = st(page)
        check(s["pph"] == "prep" and s["lv"] == 2, "ROUND 1 돌파 → Level 2")
        check(s["k"] == 16, f"처치 16기 ({s['k']})")
        check(s["ci"] > 0, f"돌파 보상 시민 지급 (시민 {s['ci']})")
        check(s["hud"]["lv"] == "2" and s["hud"]["startLbl"] == "ROUND 2", "HUD Level 2 · ROUND 2 버튼")
        shot(page, "06_desktop_cleared")
        if not dbg:
            # 프로덕션: 라운드 돌파 보상 시민으로 업그레이드 구매 검증
            ci1 = s["ci"]
            page.click('.stab[data-tab="up"]')
            page.wait_for_timeout(200)
            page.click('.upcard[data-k="atk"]')
            page.wait_for_timeout(550)
            s = st(page)
            check(s["up"]["atk"] == 1, "돌파 보상 시민으로 공격력 Lv1 구매")
            check(s["ci"] == ci1 - 3, f"업그레이드 비용 차감 ({ci1}→{s['ci']})")
            page.click('.upcard[data-k="hp"]')
            page.wait_for_timeout(450)
            check(st(page)["up"]["hp"] == 0, "시민 부족(1 < 2) → 체력 강화 구매 거부")
            page.click('.stab[data-tab="shop"]')
            page.wait_for_timeout(200)

        print("6) 이동 · 판매 · 전체 선택 · 자동진행")
        # 전체 선택 F → 우클릭 이동
        page.keyboard.press("f")
        page.wait_for_timeout(200)
        s = st(page)
        check(len(s["sel"]) == 4, "F 전체 선택 4기")
        click_tile(page, 20, 8, button="right")
        page.wait_for_timeout(500)
        s = st(page)
        moved = [u for u in s["un"] if u[2] == 20 and u[3] == 8]
        check(len(moved) == 1, "우클릭 이동 — 한 기가 (20,8)로 이동")
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        click_tile(page, 20, 8)
        page.wait_for_timeout(250)
        sel = st(page)["sel"]
        ci0 = st(page)["ci"]
        page.click("#btnSell")
        page.wait_for_timeout(450)
        s = st(page)
        check(len(sel) == 1 and len(s["un"]) == 3 and s["ci"] == ci0 + 1, f"판매 → 유닛 3기 · 시민 +1 ({ci0}→{s['ci']})")
        page.keyboard.press("Escape")
        page.click("#btnAuto")
        page.wait_for_timeout(400)
        check(st(page)["au"] == 1, "자동진행 ON")
        page.click("#btnAuto")
        page.wait_for_timeout(300)
        check(st(page)["au"] == 0, "자동진행 OFF")

        print("7) 정보 탭(TOP10/접속자) · 도움말 · 채팅")
        page.click('.stab[data-tab="info"]')
        page.wait_for_timeout(400)
        s = st(page)
        check(s["online"] >= 1 and "영빈" in page.inner_text("#onlineBox"), "접속자 목록에 나")
        check("Level 1 돌파" in page.inner_text("#annBox") or "돌파" in page.inner_text("#annBox"), "돌파 소식 공지")
        page.click("#btnHelp")
        page.wait_for_timeout(250)
        check(page.evaluate("() => !document.getElementById('helpOverlay').classList.contains('hidden')"), "도움말 오버레이 열림")
        shot(page, "07_desktop_help")
        page.click("#helpClose")
        page.click("#btnChat")
        page.wait_for_timeout(250)
        check(page.evaluate("() => !document.getElementById('chatPanel').classList.contains('hidden')"), "채팅 패널 열림")
        page.fill("#chatInput", "골라서 입구막기 화이팅")
        page.keyboard.press("Enter")
        page.wait_for_timeout(600)
        check("골라서 입구막기 화이팅" in page.inner_text("#chatList"), "채팅 전송 → 목록 표시")
        shot(page, "08_desktop_chat_info")
        page.click("#chatClose")

        print("8) 세이브 → 새로고침 → 이어하기")
        page.wait_for_timeout(300)
        page.evaluate("() => Save.write(G, true)")
        sv = page.evaluate("() => Save.read()")
        check(sv and sv["lv"] == 2 and sv["base"] == 1, f"세이브 기록 lv {sv and sv['lv']}")
        page.reload(wait_until="load")
        page.wait_for_timeout(900)
        check(page.evaluate("() => !document.getElementById('continueBox').classList.contains('hidden')"), "이어하기 버튼 표시")
        page.click("#continueBtn")
        wait_joined(page)
        page.wait_for_timeout(500)
        s = st(page)
        check(s["lv"] == 2 and len(s["un"]) >= 3, f"이어하기 복원 Level {s['lv']} · 유닛 {len(s['un'])}기")
        check(s["up"]["atk"] == 1, "업그레이드 복원")
        shot(page, "09_desktop_continue")

        print("9) 실시간 — 친구 접속 · 채팅 · 관전")
        ctx2 = br.new_context(viewport={"width": 900, "height": 640}, device_scale_factor=1)
        pg2 = ctx2.new_page()
        hook(pg2, "friend")
        pg2.goto(BASE + "/", wait_until="load")
        pg2.wait_for_timeout(600)
        pg2.fill("#nickInput", "친구")
        pg2.evaluate("() => HUD.setBaseSel(3)")
        pg2.click("#joinBtn")
        wait_joined(pg2)
        s = st(pg2)
        check(s["base"] == 3, f"친구는 3번 기지 (base {s['base']})")
        pg2.wait_for_timeout(600)
        s1 = st(page)
        check(s1["online"] >= 2 and any(o.get("n") == "친구" for o in (page.evaluate("() => G.online") or [])), f"접속자 {s1['online']}명 · 친구 표시")
        pg2.click("#btnChat")
        pg2.wait_for_timeout(200)
        pg2.fill("#chatInput", "친구 왔다 ㅋㅋ")
        pg2.keyboard.press("Enter")
        page.wait_for_timeout(700)
        check("친구 왔다 ㅋㅋ" in page.inner_text("#chatList"), "친구 채팅 수신")
        # 관전: 나(영빈) 화면에서 친구 클릭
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
        shot(page, "10_desktop_spectate")
        page.click("#specBack")
        page.wait_for_timeout(400)
        check(st(page)["watch"] is None, "내 기지 복귀")
        ctx2.close()
        ctx.close()

        # ============================================== 모바일 가로 844×390
        print("10) 모바일 가로 844×390")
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
        check(s["base"] == 2, "기지 2 선택 반영")
        check(s["shopCards"] == 22, "모바일에서도 상점 카드 22")
        shot(mp, "11_mobile_prep")
        # 카드 탭 → 칸 탭 배치
        mp.evaluate("() => document.querySelector('.card[data-k=\"zealot\"]').scrollIntoView()")
        mp.tap('.card[data-k="zealot"]')
        mp.wait_for_timeout(250)
        check(st(mp)["shopKey"] == "zealot", "모바일 카드 탭 → 배치 모드")
        p = tile_pt(mp, 14, 5)
        mp.touchscreen.tap(p["x"], p["y"])
        mp.wait_for_timeout(500)
        s = st(mp)
        check(len([u for u in s["un"] if u[1] == "zealot"]) == 1, "모바일 탭 배치 성공")
        # 탭 선택 → 빈 칸 탭 이동
        mp.evaluate("() => { G.shopKey = null; }")
        p2 = tile_pt(mp, 14, 5)
        mp.touchscreen.tap(p2["x"], p2["y"])
        mp.wait_for_timeout(300)
        check(len(st(mp)["sel"]) == 1, "모바일 유닛 탭 선택")
        p3 = tile_pt(mp, 15, 5)
        mp.touchscreen.tap(p3["x"], p3["y"])
        mp.wait_for_timeout(450)
        s = st(mp)
        check(any(u[2] == 15 and u[3] == 5 for u in s["un"]), "모바일 빈 칸 탭 이동")
        mp.evaluate("() => { G.sel = []; }")
        # 시작 버튼 탭 → 웨이브
        mp.tap("#btnStart")
        mp.wait_for_timeout(700)
        check(st(mp)["pph"] == "wave", "모바일 ROUND 1 시작")
        mp.tap("#spd2")
        mp.wait_for_timeout(2500)
        shot(mp, "12_mobile_wave")
        s = st(mp)
        check(s["en"] > 0 and s["sp"] == 2, f"모바일 교전 (적 {s['en']}기 · 2x)")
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
