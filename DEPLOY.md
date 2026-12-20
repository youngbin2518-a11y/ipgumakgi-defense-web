# 배포 기록 — 🛡️ 골라서 개인입구막기 (ipgumakgi-defense-web)

- 저장소: https://github.com/youngbin2518-a11y/ipgumakgi-defense-web (public · 2026-12-20 생성)
- Render: 무료 Free 웹 서비스 (Singapore · `gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:$PORT app:app` · health `/healthz` · `IPG_DEBUG` 미설정)
- 라이브 URL: https://ipgumakgi-defense.onrender.com

## 배포 절차 (이 환경의 고정 흐름)

1. GitHub 저장소 생성은 브라우저(GitHub 웹, signed-in)에서 한다 — `gh` 토큰에는 저장소 생성·새 저장소 쓰기 권한이 없다(403 `Resource not accessible by integration`).
2. 파일 업로드는 GitHub 웹 업로더를 **대상 디렉터리 URL** 로 연다:
   - 루트: `https://github.com/<owner>/<repo>/upload/main`
   - 하위 폴더: `https://github.com/<owner>/<repo>/upload/main/static/js` 처럼 경로를 붙이면 그 폴더로 업로드된다. (같은 페이지에서 여러 파일을 올리면 목록에 쌓이고, 마지막에 `Commit changes` 한 번)
3. Render 대시보드에서 **Manual Deploy → Deploy latest commit**.
4. 배포 후 `/healthz` 200 확인 + 로컬 `tests/test_ui.py https://<live>` 로 라이브 실플레이 검증.

## 2026-12-20 1차 배포

- 기능 요약: 우주 플랫폼 타일셋 독립 기지(32×24 · 위쪽 흙길 → 3칸 폭 입구 → 안뜰 → 본부) · 상점 유닛·건물 22종(티어 1/2/3) · 업그레이드 6종 · 20 라운드(보스 10·19·20) · 시민 저축 · 길막/줄서기/스톰/광역/관통/튕김 전투 · 실시간TOP10·채팅·접속자·관전 · 세이브 `ipg_save_v1` · 모바일 가로 + PC.
- 로컬 검증: `tests/test_sim.py` 실패 0 · `tests/test_ui.py` 통과(JS 오류 0) · 스마트 봇 20라운드 클리어/방치 Round 3 패배 · 60fps.

- Render 서비스 `srv-dcjiug0m7kps73addfmg` (Oregon · Python 3 · Free $0/month · Start `gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:$PORT app:app` · Health Check Path `/healthz` · `IPG_DEBUG` 없음)
- 커밋: `70a0b3d`(Procfile) → First Deploy `dep-dcjiug8m7kps73addgi0` (37.8s, Live) → `8e62a1b` art.js ready() 폴백 수정 → Manual Deploy `dep-dcjj0t2fngtc73e0r9n0` (31s, Live) → `d48c1bc` 번들 없는 스프라이트 요청 생략(404 제거) → Manual Deploy `dep-dcjj2mgm7kps73ads64g` (10:37:30 KST, Live).
- 라이브 확인: `/healthz` 200 · `/static/js/*` sha256 == 로컬 · `sprites_data.js` 2,821,532B · `art.js` 20,583B · `hud.js` 21,267B.
- 라이브 실플레이 검증 (`python3 tests/test_ui.py https://ipgumakgi-defense-web.onrender.com`): **ALL UI TESTS PASSED · JS ERRORS: []** (프로덕션에서는 `IPG_DEBUG` 가 꺼져 있어 디버그 `grant` 를 쓰지 않고, 라운드 돌파 보상 시민으로 업그레이드 구매를 검증 — 테스트가 자동 분기).
- 스크린샷(`screenshots/01~12`)은 라이브 실행으로 갱신, `13~17` 은 로컬 쇼케이스(디버그 시민으로 고티어 유닛·스톰·업그레이드 화면).
- 참고: 파일 업로드는 GitHub 웹 업로더의 디렉터리 URL(`/upload/main/<path>`) + 순차 업로드(같은 페이지에서 파일이 끝난 뒤 다음 파일을 올려야 목록에 쌓임), 3.4MB 번들 교체는 업로드가 멈춰서 대신 31종 번들(2.8MB)로 유지하고 나머지 3종(tank·hero_archon·bld_evo — 미사용)은 요청을 생략하도록 `art.js` 를 수정했다.
