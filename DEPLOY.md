# 배포 기록 — 🛡️ 골라서 개인입구막기 (ipgumakgi-defense-web)

- 저장소: https://github.com/youngbin2518-a11y/ipgumakgi-defense-web (public · 2026-12-20 생성)
- Render: 무료 Free 웹 서비스 (Singapore · `gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:$PORT app:app` · health `/healthz` · `IPG_DEBUG` 미설정 · 서비스 `srv-dcjiug0m7kps73addfmg`)
- 라이브 URL: https://ipgumakgi-defense-web.onrender.com (2026-12-20 확인 · `ipgumakgi-defense.onrender.com` 은 `x-render-routing: no-server` 404 이므로 쓰지 않는다)

## 배포 절차 (이 환경의 고정 흐름)

1. GitHub 저장소 생성은 브라우저(GitHub 웹, signed-in)에서 한다 — `gh` 토큰에는 저장소 생성·새 저장소 쓰기 권한이 없다(403 `Resource not accessible by integration`).
2. 파일 업로드는 GitHub 웹 업로더를 **대상 디렉터리 URL** 로 연다:
   - 루트: `https://github.com/<owner>/<repo>/upload/main`
   - 하위 폴더: `https://github.com/<owner>/<repo>/upload/main/static/js` 처럼 경로를 붙이면 그 폴더로 업로드된다. (같은 페이지에서 여러 파일을 올리면 목록에 쌓이고, 마지막에 `Commit changes` 한 번)
3. Render 대시보드에서 **Manual Deploy → Deploy latest commit**.
4. 배포 후 `/healthz` 200 확인 + 로컬 `tests/test_ui.py https://<live>` 로 라이브 실플레이 검증.

## 2026-12-20 5차 배포 (불지옥 밸런스 재조정 — R1·R2 떼거리 버스트 · 마린 하향)

- 사용자 피드백: "밸런스 너무 이지하다~ 저글링을 그냥 마린 4기로 그냥 다 잡네! 스테이지 2까지!" → 초반부터 긴장감 있는 불지옥 밸런스로 재조정.
- 기능 요약:
  - **떼거리(버스트) 스폰**: 웨이브 그룹 5-튜플 `(유닛, 마릿수, 버스트 간격, 시작 지연, 버스트 수)` + `wave_groups(n)`/`wave_total(n)` (4-튜플은 burst=1 정규화). `begin_wave` 가 `delay + (i//burst)*gap + (i%burst)*0.04` 로 스폰.
  - **R1·R2 불지옥**: R1 저글링 36기(1.5초마다 12기씩 버스트) · R2 공생충 44기(1.3초마다 11기씩 버스트). 저글링 HP 36 · 공격 6 · 0.65초 · 이동 3.2 (이전 34·6·0.65·2.9) / 공생충 HP 30 · 공격 6 · 0.55초 · 이동 3.5 (이전 22·4·0.6·3.3).
  - **아군 조정**: 마린 HP 40 · 공격 7 · 0.6초 · 사거리 4.5 (이전 45·7·0.55·5.0 — 단독 탱킹+딜링 불가), 질럿 HP 125 + 보호막 85 (이전 95+60 — 탱커 보강), 파이어뱃 HP 60 · 공격 11 · 0.5초 · 사거리 2.4 · 광역 2.4 (이전 55·12·0.5·2.3·2.3).
  - **전 라운드 재조정**: R8 드라군 16+질럿 20 · R9 골리앗 20+탱크 11 · R10 저글링 36(9기씩 1.6초 버스트) · R11 저글링 56(7기씩 1.3초 버스트)+러커 11 · R12 고스트 20+해병 30 · R13 뮤탈 24+가디언 11 · R14 DT 20+질럿 20 · R16 리버 12+스커지 38 · R17 울트라 13+저글링 48(8기씩 1.3초 버스트) · R18 BC 11+골리앗 18 · R19 케리건+히드라 28+울트라 7 · R20 레이너+해병 28+화염 18+BC 6. 체력 경사 `1+0.20k+0.032k²`(Final ×16.35) · 공격력 `1+0.11k`(×3.09) · 적→아군 ×0.62 · 적→본부 ×0.55→**×0.58** · 동시 생존 상한 70→**80** · 시민 보상 `3+⌊Level/2⌋(+보스2)` 유지.
  - **상점 설명·로비/도움말 갱신**: 마린 "값싼 원거리 딜러 — 앞줄 질럿 뒤에서 사격 (단독 탱킹은 버거움)" · 불지옥 난이도 안내(R1 저글링 36기·R2 공생충 44기 떼거리, 질럿+파이어뱃+마린 조합, 방치·마린만은 R1~R2 패배).
  - **밸런스 봇 재작성**(`tests/bot_helper.py`): 입구 3칸 질럿2+파이어뱃1 길막 → 파이어뱃 2기(Level 5+ 1기 판매 전환) · 메딕·하이 템플러·시즈 탱크(시즈 모드)·울트라·원거리·업글 균형, 막힌 유닛은 임시 자리로 비켜 세워 정렬.
- 커밋: `1d1fd32`(sim.py·README.md) → `08c214b`(static/index.html) → `2d6a3fa`(static/js/main.js) → `041dc61`(tests/bot_helper·test_sim·test_ui.py) → `1324c7d`(test_ui.py R1 오프닝 진형·조기 돌파 대기 수정).
- Render Manual Deploy `dep-dcjrfudbedkc738l3cig` (Source `041dc61` · 2026-12-20 20:11:53 KST · 32.3s · Live) → `dep-dcjrobrncjis73avo470` (Source `1324c7d` · 2026-12-20 20:29:51 KST · 31.4s · Live).
- 라이브 확인: `/healthz` 200 · `index.html`·`main.js` sha256 == 로컬 SAME · `/api/sync` 스냅샷 `wv[0]=[["zergling",36]]`·`wv[1]=[["broodling",44]]`·`nx total 36 grant 3` · R1 시작 후 `wt=36, q=36`.
- 라이브 실플레이 검증 (`python3 tests/test_ui.py https://ipgumakgi-defense-web.onrender.com`, 프로덕션): **ALL UI TESTS PASSED · 146 checks · JS ERRORS: []** · R1 저글링 36기 시작 → 질럿2+파이어뱃+마린 입구 3칸 봉쇄로 36/36 전멸 조기 돌파(본부 1000) → 돌파 보상 시민 4 → 공격력 Lv1 구매 → 정비 100% 판매 → 세이브/이어하기 → 친구 관전 → 모바일 가로 844×390 통과.
- 로컬 검증: `tests/test_sim.py` 전원 통과 (테스트 A: 마린 4기만 입구 홀드 → 시드 1~3 R1 27초 패배·R2 20초 패배, 10/10 시드 R1 패배 · 테스트 B: 5시민 질럿3+마린2/마린5 소환 방치 → R1~R2 패배 · 테스트 C: 스마트 봇 시드 1~3 Final 20 클리어, 본부 346/1000/564 · 시즈 모드 운용 · R1 36기 버스트 웨이브 그룹/스탯 계약) · `tests/test_ui.py` 로컬(IPG_DEBUG=1) 170 checks · JS 오류 0.
- 시드 검증(10 시드): 스마트 봇 10/10 Final 20 클리어 · 본부 HP 283~1000(6/10 시드 1000 미만, 평균 778 — R8·R11·R17 등에서 깎임) · 처치 ~760 · 마린 4기만 입구 홀드 0/10(R1 처치 4~6·27초 패배 · R2 20초 패배) · 마린 5기 0/10 · 질럿2+파이어뱃+마린 R1 10/10 클리어(처치 32~36·본부 658~1000) · 질럿3+마린2 R1 9/10 시간 생존(처치 17~23·본부 0~439) · AFK 질럿3+마린2 R1~R2 패배(10/10) · AFK 마린5 R1 패배(10/10).
- 스크린샷: `01~13` 라이브 실행 갱신.

## 2026-12-20 4차 배포 (시즈 탱크 시즈 모드 · 매운맛 밸런스)

- 기능 요약:
  - **시즈 탱크 — 시즈 모드(공성 모드)**: 일반 모드(이동 가능 · 사거리 5.8 · 단일 포격 · 쿨 0.85s) ↔ **G 키 / 하단 `💣 시즈모드` 버튼**으로 시즈 모드 전환(선택 탱크, 선택 없으면 전체 탱크). 시즈 모드는 **이동 불가(고정)**, 사거리 **10.5칸**, **고위력 광역 스플래시(반경 2.2 · 95 피해)**, 느린 쿨다운 2.4s, **최소 사거리 1.5칸**(초근접 적 사격 불가). 스냅샷 `un[13]` 시즈 플래그, 세이브 `ipg_save_v2` 유닛 행 `[key, x, y, 1]` 저장/복원, `cmd siege`(ids/on).
  - 시각 연출: 고정 앵커 발판(주황 링 + 4개 아웃리거 + 경고 링) · 길게 연장된 주포·포구 불꽃 · 유닛 위 `시즈` 라벨 · 주황 잔상 포탄(`sh` w=`siege`) · 이중 충격파 대폭발(`sboom`), 토스트/선택 바/버튼 ON·OFF 스타일.
  - **매운맛 밸런스**: `ENEMY_ALLY_DMG_MUL` 0.55→**0.62**, `ENEMY_CORE_DMG_MUL` 0.5→**0.55**, 체력 경사 `1+0.20k+0.03k²`→`1+0.20k+0.032k²`(Final ×19.6), 공격력 `1+0.10k`→`1+0.11k`(×3.09), 시민 보상 `3+Level(+보스2)`→**`3+⌊Level/2⌋(+보스2)`**(R1 3 · R10 10 · R20 15, 총 166 vs 이전 276), 20라운드 물량 상향(R1 16→20 · R2 22→28 · R3 18+8→22+10 · R4 11→14 … R11 44+8→52+10 … R17 10+36→12+44 · R18 8+13→10+16 · R19 22+5→26+6 · R20 22+14+4→26+16+5).
  - 로비/도움말/상점 설명 갱신 · 선택 바 레이아웃 수정(가운데 정렬 → 액션 바 왼쪽 고정, `💣 시즈모드` 버튼과 겹침 해소, 모바일 가로 포함).
- 커밋: `f367698`(sim.py·README.md) → `7f36ce7`(static/index.html·style.css) → `639a8b5`(static/js/hud·main·render·save.js) → `7771605`(tests/bot_helper·test_sim·test_ui.py) → `960ce1a`(style.css 선택 바 위치) → `4ab2882`(hud.js·main.js 선택 바 문구·힌트).
- Render Manual Deploy `dep-dcjm48u1egvs73c51kvg` (Source `7771605` · 2026-12-20 14:05:39 KST 시작 · 31.9s · Live) → `dep-dcjm8id9el5s73a5eco0` (Source `4ab2882` · 2026-12-20 14:14:49 KST 시작 · Live).
- 라이브 확인: `/healthz` 200 · `/`·`style.css`·`hud.js`·`main.js`·`render.js`·`save.js` sha256 == 로컬 전부 SAME · HTML에 `btnSiege`·`시즈모드` 존재.
- 라이브 실플레이 검증 (`python3 tests/test_ui.py https://ipgumakgi-defense-web.onrender.com`, 프로덕션 `IPG_DEBUG` 꺼짐): **ALL UI TESTS PASSED · 145 checks · JS ERRORS: []** · 로비/도움말 시즈 안내 · R1 저글링 20기 시작 → 3질럿+2마린 입구 길막으로 20기 전멸 → 돌파 보상 시민 +3(총 4) → 공격력 Lv1 구매 → 시민 0 → 정비 중 판매 100% 환불 → 세이브 v2/이어하기 → 친구 접속·관전 → 모바일 가로 844×390 `💣 시즈모드` 버튼 화면 안 표시·시즈 탱크 없이 거부 안내 전부 통과(스크린샷 01~13 라이브 갱신).
- 라이브 서버 명령 검증(`/api/sync`): 시작 시민 5 · Level 1 · 다음 라운드 미리보기 `wv[0] = [['zergling', 20]]`, `wv[1] = [['broodling', 28]]` · Level 1 탱크 구매 거부 · 시즈 명령 거부 안내(`시즈 탱크를 소환한 뒤 선택하세요 (Level 3 해금)`) 확인.
- 로컬 검증: `tests/test_sim.py` 실패 0 (t_siege: 전환·이동 불가·9칸 초장거리 타격·광역 2.0칸 추가 피해·최소 사거리 1.5·쿨 2.0s+·sboom·스냅샷 un[13]·세이브/복원·cmd siege · 매운맛 밸런스: 스마트 봇 Final 20 클리어[본부 1000 미만·시즈 모드 운용] · 방치·1티어 소수 입구 방치 모두 Round 3 패배[3개 기지]) · `tests/test_ui.py` 로컬(IPG_DEBUG=1) 169 checks 통과(G 단축키/💣 시즈모드 버튼 토글·이동 거부·해제·세이브/이어하기 시즈 유지·모바일 버튼·겹침 해소 포함, JS 오류 0).
- 밸런스 시드 검증(25개 시드): 스마트 봇 25/25 Final 20 클리어 · 본부 HP 262~918(평균 658, Round 4 질럿 14기에서 크게 깎임) · 처치 ~686 · 방치(질럿3+마린2 소환 방치)와 1티어 소수 입구 방치 모두 Round 3 패배.
- 스크린샷: `01~13`(라이브 실행 · 14:16 갱신) · `04_desktop_upgrade`·`08_desktop_storm_cast`·`16_desktop_siege`(로컬 디버그 — 시즈 탱크 시즈 모드 UI) · `17_desktop_siege_ready`·`18_desktop_siege_fire`·`19_desktop_siege_battle`(로컬 시즈 모드 연출: 앵커·연장 포신·대폭발).

## 2026-12-20 3차 배포 (직접 위치 배치 · 정비 판매 100% 환불)

- 기능 요약:
  - **유닛·건물 직접 위치 배치**: 상점 카드 클릭/탭 → 배치 대기(`pendingBuild`, 카드 강조·안내 문구·`✕ 배치 취소` 버튼) → 보라색 플랫폼(`P`)의 원하는 좌표를 클릭/탭하면 그 자리에 소환·건설(`수정 파일런`·`벙커` 포함). PC는 커서를 따라가는 반투명 고스트/링 프리뷰 + 배치 가능 영역 강조, 플랫폼 밖·바위·우주·본부·다른 유닛과 겹치면 거부 토스트 + 영역 붉은 깜박임. `Esc`·우클릭·같은 카드 재클릭·취소 버튼으로 해제.
  - `sim.py` `buy`/`build` 명령이 `(k, x, y)` 좌표를 받아 보라 플랫폼 + `circle_free` + `spot_clear`를 검증해 생성(좌표 생략 시 기존 소환 지점 `(25, 12)` 폴백 유지).
  - **정비(prep) 판매 시민 100% 전액 환불**, 웨이브 중 60% 유지 · 선택 바 `판매 (👤 +N)` 버튼 수치가 현재 페이즈에 맞게 표시 · 스냅샷 `p.sr`(환불 비율).
- 커밋: `d402a72`(sim.py·README.md) → `12e638b`(static/index.html·style.css) → `0110a14`(static/js/art·hud·main·render.js) → `ff82f67`(tests/test_sim.py·test_ui.py).
- Render Manual Deploy `dep-dcjl9pks728c738pmbeg` (Source `ff82f67` · 2026-12-20 13:09:10 KST 시작 · Live).
- 라이브 확인: `/healthz` 200 · `/`·`style.css`·`art.js`·`hud.js`·`main.js`·`render.js` sha256 == 로컬 전부 SAME · 새 HTML에 `btnCancelPlace`·배치 대기 안내 존재.
- 라이브 실플레이 검증 (`python3 tests/test_ui.py https://ipgumakgi-defense-web.onrender.com`, 프로덕션 `IPG_DEBUG` 꺼짐): **ALL UI TESTS PASSED · 137 checks · JS ERRORS: []** · 카드 클릭 → 배치 대기(즉시 소환 안 됨·카드 강조·취소 버튼) → 바위/흙 거부 토스트 → 재클릭/Esc/취소 버튼 해제 → 고스트 프리뷰 → 보라 플랫폼 클릭 좌표 그대로 배치 → 3칸 진형·홀드 → R1 16기 전멸 돌파 → 정비 중 판매 100% 환불(+원가 전액) → 세이브/이어하기 → 친구 접속·관전 → 모바일 가로 카드 탭 배치 대기·플랫폼 탭 직접 배치·정비 100%/웨이브 60% 판매 전부 통과.
- 라이브 서버 명령 검증(`/api/sync`): `build pylon (23.5, 14.0)` → 정확히 배치·시민 5→3 · 바위 `(14.5, 12.5)` 거부 토스트 · `buy marine (24.5, 12.5)` 배치 · prep 판매 +2(100%) · wave 판매 +1(60%).
- 로컬 검증: `tests/test_sim.py` 실패 0 (직접 좌표 배치·건물 입구 3개 길막·거부 6종·prep 100%/wave 60% 환불·스마트 봇 20라운드 클리어) · `tests/test_ui.py` 로컬(IPG_DEBUG=1) 148 checks 통과(디버그 메딕·하이 템플러·파일런·벙커 직접 건설·겹침 거부 포함).
- 스크린샷: `01~13`(라이브 실행 · `03_desktop_pending_ghost`·`03_desktop_placed` 신규) · `04_desktop_upgrade`·`08_desktop_storm_cast`(로컬 디버그).

## 2026-12-20 2차 배포 (원작 언덕 지형 · 자유 RTS 컨트롤 · 스톰/메딕 · 타이머 생존 개편)

- 기능 요약: 원작 스샷 구도 지형(위·왼쪽 흙 언덕 · 중앙 바위 절벽 · 오른·아래 L자 보라 우주 플랫폼 · 3칸 폭 입구(열 26~28, 행 6~9) · 본부 4×3 HP 1000) · **격자 배치 폐기 → 자유 연속 좌표 RTS**(카드 클릭 즉시 소환 · A* 이동 · 좌클릭/드래그 박스 선택 · 우클릭/탭 이동·일점사 · 원형 충돌 길막) · **홀드(H / ⛨ 버튼)** · **하이 템플러 에너지(0~250) + 사이오닉 스톰 75**(T+바닥 직접 시전 / 자동 스톰 토글, 강렬한 푸른 번개) · **메딕 추가(23종, 지속 치료)** · **라운드 타이머 생존**(R1 40s→R20 100s, 카운트다운 `01:27` 스타일, 시간 종료 버팀 또는 전멸 시 돌파) · 세이브 **`ipg_save_v2`**(연속 좌표) · 20라운드 · 6업그레이드 · 실시간 접속자·관전·채팅·TOP10.
- 커밋: `7022779`(sim.py·app.py·README.md) → `de05794`(static/index.html·style.css) → `6d7a08b`(static/js/art·render·main·hud·save·sprites_data.js — 메딕 스프라이트 번들 32종) → `460190c`(tests/test_sim.py·test_ui.py·bot_helper.py).
- Render Manual Deploy `dep-dcjjpnlbedkc73ft2mi0` (Source `460190c` · 2026-12-20 11:26:38 KST 시작 · Live).
- 라이브 확인: `/healthz` 200 · `static/js/*`·`index.html`·`style.css` sha256 == 로컬 13개 파일 전부 SAME · 새 HTML에 `btnAutoStorm`/`btnHold`/`자유 RTS 컨트롤` 존재.
- 라이브 실플레이 검증 (`python3 tests/test_ui.py https://ipgumakgi-defense-web.onrender.com`, 프로덕션 `IPG_DEBUG` 꺼짐 상태): **ALL UI TESTS PASSED · JS ERRORS: []** · 렌더 61.2 fps · 카드 클릭 즉시 소환 → 입구 이동 → 홀드 → R1 16기 전멸 돌파 → 보상 시민 업글 → 판매 → 정보·도움말·채팅 → 세이브 `ipg_save_v2` 이어하기(연속 좌표 그대로) → 친구 접속·관전 → 모바일 가로 844×390 카드 탭 소환·유닛 탭 선택·바닥 탭 이동·홀드·전체·스타트 전부 통과.
- 로컬 검증: `tests/test_sim.py` 실패 0 (지형·길막/틈·스톰·메딕·타이머·세이브 v2·스마트 봇 20라운드 클리어 core 1000 / 방치 R4 패배) · `tests/test_ui.py` 로컬(IPG_DEBUG=1) 통과 · 스마트 봇: 20라운드 클리어(처치 573, 본부 1000) · 방치: Round 4 패배(3개 기지).
- 스크린샷: `screenshots/01~13`(라이브 실행) · `04_desktop_upgrade`·`08_desktop_storm_cast`·`14_desktop_showcase_storm`·`15_mobile_showcase_storm`(로컬 디버그/쇼케이스 — 메딕·하이 템플러·스톰).

## 2026-12-20 1차 배포

- 기능 요약: 우주 플랫폼 타일셋 독립 기지(32×24 · 위쪽 흙길 → 3칸 폭 입구 → 안뜰 → 본부) · 상점 유닛·건물 22종(티어 1/2/3) · 업그레이드 6종 · 20 라운드(보스 10·19·20) · 시민 저축 · 길막/줄서기/스톰/광역/관통/튕김 전투 · 실시간TOP10·채팅·접속자·관전 · 세이브 `ipg_save_v1` · 모바일 가로 + PC.
- 로컬 검증: `tests/test_sim.py` 실패 0 · `tests/test_ui.py` 통과(JS 오류 0) · 스마트 봇 20라운드 클리어/방치 Round 3 패배 · 60fps.

- Render 서비스 `srv-dcjiug0m7kps73addfmg` (Oregon · Python 3 · Free $0/month · Start `gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:$PORT app:app` · Health Check Path `/healthz` · `IPG_DEBUG` 없음)
- 커밋: `70a0b3d`(Procfile) → First Deploy `dep-dcjiug8m7kps73addgi0` (37.8s, Live) → `8e62a1b` art.js ready() 폴백 수정 → Manual Deploy `dep-dcjj0t2fngtc73e0r9n0` (31s, Live) → `d48c1bc` 번들 없는 스프라이트 요청 생략(404 제거) → Manual Deploy `dep-dcjj2mgm7kps73ads64g` (10:37:30 KST, Live).
- 라이브 확인: `/healthz` 200 · `/static/js/*` sha256 == 로컬 · `sprites_data.js` 2,821,532B · `art.js` 20,583B · `hud.js` 21,267B.
- 라이브 실플레이 검증 (`python3 tests/test_ui.py https://ipgumakgi-defense-web.onrender.com`): **ALL UI TESTS PASSED · JS ERRORS: []** (프로덕션에서는 `IPG_DEBUG` 가 꺼져 있어 디버그 `grant` 를 쓰지 않고, 라운드 돌파 보상 시민으로 업그레이드 구매를 검증 — 테스트가 자동 분기).
- 스크린샷(`screenshots/01~12`)은 라이브 실행으로 갱신, `13~17` 은 로컬 쇼케이스(디버그 시민으로 고티어 유닛·스톰·업그레이드 화면).
- 참고: 파일 업로드는 GitHub 웹 업로더의 디렉터리 URL(`/upload/main/<path>`) + 순차 업로드(같은 페이지에서 파일이 끝난 뒤 다음 파일을 올려야 목록에 쌓임), 3.4MB 번들 교체는 업로드가 멈춰서 대신 31종 번들(2.8MB)로 유지하고 나머지 3종(tank·hero_archon·bld_evo — 미사용)은 요청을 생략하도록 `art.js` 를 수정했다.
