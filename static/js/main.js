/* =========================================================================
   main.js — 🛡️ 골라서 개인입구막기 클라이언트 상태·입력·네트워크
   자유 RTS 컨트롤: 좌클릭/드래그 선택 · 우클릭/탭 이동·일점사 · H 홀드 · T 스톰
   직접 배치: 상점 카드 클릭 → pendingBuild(배치 대기) → 보라색 플랫폼 클릭/탭으로 소환
   ========================================================================= */
'use strict';

const G = {
  ph: 'lobby', me: null, p: null, base: 1, vi: 0, prep: 0, nx: null, ev: [], evs: 0,
  ann: [], lb: [], online: [], ch: [], chs: 0, sm: 20, wv: [], watch: null, spec: null,
  sel: [], hover: null, hoverUnit: 0, tab: 'shop', stormMode: false,
  pendingBuild: null, placeDeny: 0,
  lastEvI: 0, joinedOnce: false, lastSnapAt: 0,
};

const SHOP_DESC = {
  marine: '값싼 원거리 딜러 — 앞줄 질럿 뒤에서 사격 (단독 탱킹은 버거움)', zealot: '앞줄 근접 탱커 — 몸으로 입구를 막는다 (홀드 H)',
  firebat: '화염 광역 — 좁은 입구의 물량 학살', hydralisk: '중거리 원거리 딜러', vulture: '기동력 좋은 경차량 사격',
  pylon: '공격 없음 · 단단한 길막 건물 (지정 위치에 고정)', dragoon: '단단한 원거리 주력', goliath: '고연사 기계 보병',
  medic: '치료 지원 — 사거리 내 부상한 아군을 지속 회복',
  hightemplar: '사이오닉 스톰 — T+바닥 직접 시전 / 자동 스톰 (에너지 75)', lurker: '관통 가시 — 일직선 광역',
  reaver: '스카라브 포격 — 넓은 범위 폭발', tank: '일반: 기동 단일 포격(5.8) · 시즈모드(G): 이동 불가 · 사거리 10.5 · 고위력 광역(2.2)', ghost: '장거리 저격 — 단일 고피해',
  bunker: '지정 위치에 고정되어 막으면서 사격하는 방어 건물', archon: '광역 사이오닉 폭발', darktemplar: '초고화력 근접 암살자',
  ultralisk: '거대 근접 탱커 — 베기 광역', mutalisk: '3연속 튕기는 공격', guardian: '초장거리 폭격 비행체 (9칸)',
  kerrigan: '영웅 — 강력한 광역 사이오닉', rayner: '영웅 — 장거리 고연사', battlecruiser: '최종 테란 함선 — 맷집·화력 최상',
};
const UP_ORDER = ['atk', 'def', 'hp', 'range', 'storm', 'income'];
const UP_INFO = {
  atk:    { name: '공격력 강화', desc: '모든 아군 유닛 공격력 +15% / Lv', max: 8, base: 3, inc: 2 },
  def:    { name: '방어력 강화', desc: '아군이 받는 피해 -6% / Lv (최대 48%)', max: 8, base: 3, inc: 2 },
  hp:     { name: '체력 강화', desc: '아군 최대 체력·보호막 +12% / Lv', max: 8, base: 2, inc: 2 },
  range:  { name: '사거리 강화', desc: '모든 아군 사거리 +0.35 / Lv', max: 4, base: 4, inc: 2 },
  storm:  { name: '스톰 강화', desc: '하이 템플러 스톰 피해 +25% / Lv', max: 5, base: 4, inc: 2 },
  income: { name: '시민 수입', desc: '라운드를 돌파할 때마다 시민 +1 / Lv', max: 4, base: 5, inc: 3 },
};
const STORM_COST = 75;

let cv = null, miniEl = null, selBoxEl = null;
let myToken = '';
let nickName = '';
let pendingBase = 1;
let lastErrAt = 0;

// ---------------------------------------------------------------------------
function send(obj) { Net.send(obj); }

/** 배치 대기 모드 해제 (Esc · 우클릭 · 같은 카드 재클릭 · 취소 버튼) */
function cancelPendingBuild(silent) {
  if (!G.pendingBuild) return;
  G.pendingBuild = null;
  try { HUD.setCancelPlace(false); } catch (e) { }
  updateHint();
  if (!silent) SFX.play('coin', { v: 0.2 });
}

/** 상점 카드 클릭/탭 = 배치 대기 모드 진입 (카드 강조 → 보라색 플랫폼 클릭/탭으로 직접 배치) */
function buyUnit(k) {
  const A = ART.ALLY[k];
  if (!A) return;
  if (!G.p || G.ph !== 'play') return;
  if ((G.p.lv || 1) < ART.TIER_LEVEL[A.tier]) { HUD.toast('Level ' + ART.TIER_LEVEL[A.tier] + ' 부터 해금되는 유닛입니다', 'err'); SFX.play('err'); return; }
  if ((G.p.ci || 0) < A.cost) { HUD.toast('시민이 부족합니다 (필요 ' + A.cost + ' · 보유 ' + (G.p.ci || 0) + ')', 'err'); SFX.play('err'); return; }
  if (G.pendingBuild === k) { cancelPendingBuild(); return; }      // 같은 카드 재클릭 = 취소
  if (G.stormMode) { G.stormMode = false; HUD.setStormBtn(false); }
  G.pendingBuild = k;
  try { HUD.setCancelPlace(true); } catch (e) { }
  updateHint();
  SFX.play('coin', { v: 0.35 });
  HUD.toast('🎯 ' + A.n + ' 배치 대기 — 보라색 플랫폼을 클릭/탭하세요 (Esc·재클릭 취소)', 'good');
}

function placeRadius(k) {
  const A = ART.ALLY[k] || { sc: 1 };
  return A.rad || Math.min(0.5, 0.22 + 0.20 * (A.sc || 1));
}

/** 클라이언트 사전 검사 — 서버 sim.py 의 place_error(보라 플랫폼 'P' + circle_free + 다른 유닛 겹침)와 동일 규칙 */
function placeCheckAt(k, tx, ty) {
  const A = ART.ALLY[k];
  if (!A) return { ok: false, msg: '알 수 없는 유닛입니다' };
  const grid = ART.grid();
  const gx = Math.floor(tx), gy = Math.floor(ty);
  if (!grid || gx < 0 || gy < 0 || gx >= ART.BW || gy >= ART.BH || grid[gy][gx] !== 'P')
    return { ok: false, msg: '보라색 플랫폼(배치 가능 구역) 위에만 배치할 수 있습니다' };
  const r = placeRadius(k);
  const tx0 = Math.floor(tx - r), tx1 = Math.floor(tx + r), ty0 = Math.floor(ty - r), ty1 = Math.floor(ty + r);
  for (let y = ty0; y <= ty1; y++) {
    for (let x = tx0; x <= tx1; x++) {
      const c = (y >= 0 && y < ART.BH && x >= 0 && x < ART.BW) ? grid[y][x] : '#';
      if (c !== 'G' && c !== 'P') return { ok: false, msg: '그 위치에는 배치할 수 없습니다 — 바위·우주·본부에 걸칩니다' };
    }
  }
  for (const u of ((G.p && G.p.un) || [])) {
    const rr = r + placeRadius(u[1]) + 0.04;
    const dx = u[2] - tx, dy = u[3] - ty;
    if (dx * dx + dy * dy < rr * rr) return { ok: false, msg: '다른 유닛과 겹치는 위치에는 배치할 수 없습니다' };
  }
  return { ok: true };
}

/** 보라색 플랫폼 위의 (tx, ty) 에 배치 시도 — 성공 시 buy(좌표) 전송 후 대기 모드 종료 */
function tryPlaceAt(tx, ty) {
  const k = G.pendingBuild;
  if (!k) return false;
  const A = ART.ALLY[k];
  if (!A || !G.p || G.ph !== 'play') return true;
  if (G.p.ov || G.p.wn) { cancelPendingBuild(true); return true; }
  const chk = placeCheckAt(k, tx, ty);
  if (!chk.ok) {
    G.placeDeny = Date.now();
    HUD.toast(chk.msg, 'err');
    SFX.play('err');
    return true;
  }
  if ((G.p.ci || 0) < A.cost) {
    HUD.toast('시민이 부족합니다 (필요 ' + A.cost + ' · 보유 ' + (G.p.ci || 0) + ')', 'err');
    SFX.play('err');
    return true;
  }
  send({ t: 'buy', k: k, x: Math.round(tx * 100) / 100, y: Math.round(ty * 100) / 100 });
  SFX.play('build');
  G.pendingBuild = null;
  try { HUD.setCancelPlace(false); } catch (e) { }
  updateHint();
  return true;
}

function allyHitRadius(k) {
  const A = ART.ALLY[k] || { sc: 1 };
  return 0.30 * (A.sc || 1) + 0.18;
}
function unitAtPoint(tx, ty) {
  if (!G.p || !G.p.un) return null;
  let best = null, bd = 1e9;
  for (const u of G.p.un) {
    const dx = u[2] - tx, dy = u[3] - ty;
    const d2 = dx * dx + dy * dy;
    const r = allyHitRadius(u[1]);
    if (d2 <= r * r && d2 < bd) { bd = d2; best = u; }
  }
  return best;
}
function enemyNear(tx, ty, r) {
  if (!G.p || !G.p.en) return null;
  let best = null, bd = r * r;
  for (const e of G.p.en) {
    const dx = e[2] - tx, dy = e[3] - ty;
    const d2 = dx * dx + dy * dy;
    if (d2 < bd) { bd = d2; best = e; }
  }
  return best;
}
function deselect() { G.sel = []; G.hoverUnit = 0; updateHint(); }
function selectAll() {
  if (!G.p || !G.p.un || !G.p.un.length) return;
  G.sel = G.p.un.map(u => u[0]);
  SFX.playUnit((G.p.un[0] || [0, 'marine'])[1]);
  updateHint();
}
function updateHint() {
  const hb = document.getElementById('hintBar');
  if (!hb) return;
  if (G.pendingBuild) {
    const A = ART.ALLY[G.pendingBuild] || { n: G.pendingBuild };
    const touch = View.phoneLike();
    hb.textContent = '🎯 ' + A.n + ' 배치 대기 — 보라색 플랫폼을 ' + (touch ? '탭' : '클릭') + '해 배치 · ' +
      (touch ? '카드 재탭·취소 버튼' : 'Esc·우클릭·카드 재클릭') + '로 취소';
    hb.classList.add('show');
  } else if (G.stormMode) {
    hb.textContent = '⚡ 스톰 시전 — 바닥을 클릭/탭하세요 (에너지 75) · Esc 취소';
    hb.classList.add('show');
  } else if (G.sel && G.sel.length) {
    const touch = View.phoneLike();
    const hasTank = (G.p.un || []).some(u => u[1] === 'tank' && (G.sel.indexOf(u[0]) >= 0));
    hb.textContent = (G.sel.length === 1 ? '유닛 선택됨' : (G.sel.length + '기 선택됨')) +
      (touch ? ' — 빈 바닥 탭 이동 · 적 탭 일점사 · ⚡스톰 · ⛨홀드' + (hasTank ? ' · 💣시즈' : '')
        : ' — 우클릭 이동 · 적 일점사 · H 홀드' + (hasTank ? ' · G 시즈' : '') + ' · T 스톰 · Del 판매');
    hb.classList.add('show');
  } else if (G.ph === 'play' && G.p) {
    const touch = View.phoneLike();
    hb.textContent = touch ? '상점 카드 선택 → 보라색 플랫폼 탭 배치 · 유닛 탭 선택 · 빈 바닥 탭 이동 · ⛨ 홀드로 입구 막기'
      : '상점 카드 클릭 → 보라색 플랫폼 클릭으로 직접 배치 · 드래그 선택 · 우클릭 이동 · 홀드(H)로 몸으로 입구 막기';
    hb.classList.add('show');
  } else {
    hb.classList.remove('show');
  }
}

// ---------------------------------------------------------------------------
function onSnap(snap) {
  if (!snap) return;
  G.lastSnapAt = Date.now();
  if (snap.err && snap.err.length) {
    for (const m of snap.err) HUD.toast(m, 'err');
    SFX.play('err');
  }
  if (snap.t === 's' || snap.t === 'spec') {
    G.ph = snap.ph;
    G.me = snap.me;
    G.p = snap.p;
    G.base = snap.base || (snap.p && snap.p.b) || 1;
    G.vi = snap.vi || 0;
    if (snap.lay) ART.setLayout(snap.lay);
    G.prep = snap.prep || 0;
    G.nx = snap.nx || null;
    G.ev = snap.ev || [];
    G.evs = snap.evs || 0;
    G.ann = snap.ann || G.ann;
    G.lb = snap.lb || G.lb;
    G.online = snap.online || G.online;
    G.ch = snap.ch || G.ch;
    G.chs = snap.chs != null ? snap.chs : G.chs;
    G.sm = snap.sm || 20;
    G.wv = snap.wv || G.wv;
    G.watch = snap.watch || null;
    G.spec = snap.spec || null;
    if (G.chs !== (window.__prevChs == null ? G.chs : window.__prevChs)) {
      const prev = window.__prevChs || 0;
      let nNew = 0;
      for (const c of (G.ch || [])) if (c[0] > prev && c[1] !== G.me) nNew++;
      if (nNew > 0 && !HUD.isChatOpen()) { unread += nNew; HUD.chatBadge(unread); }
      if (HUD.isChatOpen()) { window.__prevChs = G.chs; unread = 0; HUD.chatBadge(0); }
    }
    window.__prevChs = G.chs;
    processEvents();
    if (snap.spec && snap.spec.p) G.spec = snap.spec;
    if (G.ph === 'play' && !G.joinedOnce) {
      G.joinedOnce = true;
      HUD.showLobby(false);
      setTimeout(() => { try { View.enterLandscape(); } catch (e) { } Renderer.resize(); Renderer.fitBase(); }, 30);
    }
    if (G.ph === 'lobby') HUD.showLobby(true);
    else HUD.showLobby(false);
    // 선택 정리: 사라진 유닛 제거
    if (G.sel.length && G.p && G.p.un) {
      const ids = {};
      for (const u of G.p.un) ids[u[0]] = 1;
      const before = G.sel.length;
      G.sel = G.sel.filter(id => ids[id]);
      if (G.sel.length !== before) updateHint();
    }
    if (G.ph === 'play') updateHint();
    // 게임 종료 · 관전 전환 시 배치 대기 해제
    if (G.pendingBuild && (G.watch || G.ph !== 'play' || (G.p && (G.p.ov || G.p.wn)))) cancelPendingBuild(true);
    // 스톰 모드: 시전 가능한 템플러가 없으면 해제
    if (G.stormMode) {
      const pool = (G.p.un || []).filter(u => u[1] === 'hightemplar' && (!G.sel.length || G.sel.indexOf(u[0]) >= 0));
      if (!pool.length) { G.stormMode = false; HUD.setStormBtn(false); updateHint(); }
    }
    HUD.render(viewModel());
  }
}

/** 렌더/HUD 공용 뷰 모델 (관전 중이면 상대 기지 표시) */
function viewModel() {
  if (G.watch && G.spec && G.spec.p) {
    return Object.assign({}, G, {
      p: G.spec.p, base: G.spec.p.b || G.base, ph: 'play', nx: null, ev: G.spec.ev || [],
      isSpec: true,
    });
  }
  return G;
}

function processEvents() {
  const evs = G.ev || [];
  for (const ev of evs) {
    if (ev.i <= G.lastEvI) continue;
    G.lastEvI = ev.i;
    switch (ev.k) {
      case 'wave':
        HUD.banner('ROUND ' + ev.n + ' 시작!', '제한 시간을 버텨내거나 전멸시켜라!');
        SFX.play('wave');
        break;
      case 'clear': {
        HUD.banner('ROUND ' + ev.n + ' 돌파!', (ev.r === 'time' ? '시간을 버텨냈습니다 · ' : '전멸! · ') + '시민 +' + ev.g + ' 지급', 'win', 1600);
        SFX.play('clear');
        Save.setBest(ev.n);
        break;
      }
      case 'win':
        HUD.banner('🏆 최종 라운드 클리어!', '언덕을 지켜냈습니다!', 'win', 3000);
        SFX.play('win'); Save.setBest(20);
        break;
      case 'lose':
        HUD.banner('💀 기지 본부 함락', '같은 라운드에 다시 도전해 보세요', 'lose', 3000);
        SFX.play('lose');
        break;
      case 'boss':
        HUD.banner('☠ BOSS 등장!', '보스 라운드 — 일점사·스톰을 집중하세요', 'lose', 1600);
        SFX.play('boss');
        break;
      case 'upg': SFX.play('upgrade'); break;
      case 'sell': SFX.play('sell'); break;
      case 'place': SFX.play('build'); break;
      case 'hold': SFX.play('coin', { v: 0.6 }); break;
      case 'siege': SFX.play(ev.on ? 'tank' : 'build', { v: 0.45 }); break;
      case 'heal': SFX.play('coin', { v: 0.14 }); break;
      case 'die': SFX.play('die'); break;
      case 'boom': SFX.play('tank', { v: 0.6 }); break;
      case 'adie': SFX.play('leak', { v: 0.5 }); break;
      case 'psionic': SFX.play('scan', { v: 0.9 }); break;
      case 'sh': {
        const w = ev.w;
        if (w === 'melee') SFX.play('hit', { v: 0.8 });
        else if (w === 'flame') SFX.play('tentacle', { v: 0.9 });
        else if (w === 'shell') SFX.play('tank', { v: 0.5 });
        else if (w === 'beam' || w === 'bolt' || w === 'bullet') SFX.play('cannon', { v: 0.5 });
        else if (w === 'spine') SFX.play('spine', { v: 0.8 });
        break;
      }
      case 'restore': HUD.toast('세이브 복원 — Level ' + ev.n, 'good'); break;
      case 'sys': HUD.toast(ev.m || ''); break;
    }
  }
}

// ---------------------------------------------------------------------------
// 입력 처리
// ---------------------------------------------------------------------------
const ptrs = new Map();
let drag = null;     // {mode:'pan'|'box'|'tap'|'enemy-tap'|'storm-tap', ...}
let pinch = null;
let unread = 0;

function canvasLocal(cx, cy) { return View.canvasPoint(cv, cx, cy); }
function worldAt(cx, cy) {
  const lp = canvasLocal(cx, cy);
  const st = Renderer.state();
  const tx = (lp.x - st.W / 2) / st.z + st.x;
  const ty = (lp.y - st.H / 2) / st.z + st.y;
  return { tx, ty, lx: lp.x, ly: lp.y, st };
}

function doMoveTo(tx, ty) {
  if (!G.sel.length) return;
  if (!ART.isAllyWalkAt(tx, ty)) { HUD.toast('그곳으로는 이동할 수 없습니다 (바위·우주·본부)', 'err'); SFX.play('err'); return; }
  send({ t: 'move', ids: G.sel.slice(), x: Math.round(tx * 100) / 100, y: Math.round(ty * 100) / 100 });
  SFX.play('coin', { v: 0.4 });
}
function doFocus(eid) {
  if (!G.sel.length) { HUD.toast('적을 일점사하려면 먼저 아군 유닛을 선택하세요'); return; }
  send({ t: 'focus', eid: eid });
  HUD.toast('🎯 일점사 — 선택 유닛이 그 적을 우선 공격합니다', 'good');
  SFX.play('scan', { v: 0.4 });
}
function doStormAt(tx, ty) {
  const ids = G.sel.slice();
  send({ t: 'storm', ids: ids, x: Math.round(tx * 100) / 100, y: Math.round(ty * 100) / 100 });
  G.stormMode = false;
  HUD.setStormBtn(false);
  updateHint();
  SFX.play('scan', { v: 0.8 });
}

function onPointerDown(e) {
  if (e.target !== cv) return;
  try { cv.setPointerCapture(e.pointerId); } catch (err) { }
  const lp = canvasLocal(e.clientX, e.clientY);
  ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY, lx: lp.x, ly: lp.y, type: e.pointerType, button: e.button });
  if (ptrs.size === 2) {
    const arr = Array.from(ptrs.values());
    const dx = arr[0].x - arr[1].x, dy = arr[0].y - arr[1].y;
    pinch = { d: Math.hypot(dx, dy) || 1, z: Renderer.cam.z, cx: (arr[0].x + arr[1].x) / 2, cy: (arr[0].y + arr[1].y) / 2 };
    drag = null;
    return;
  }
  if (e.button === 2) return;      // 우클릭은 contextmenu 에서 처리
  const w = worldAt(e.clientX, e.clientY);
  const isMouse = e.pointerType === 'mouse';
  if (G.pendingBuild) {
    drag = { mode: 'place', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, tx: w.tx, ty: w.ty, isMouse, moved: false };
    return;
  }
  if (G.stormMode) {
    drag = { mode: 'storm-tap', sx: e.clientX, sy: e.clientY, tx: w.tx, ty: w.ty, isMouse, moved: false };
    return;
  }
  if (isMouse) {
    // PC 좌클릭 = 클릭 선택 / 좌드래그 = 박스 선택
    drag = { mode: 'box', sx: e.clientX, sy: e.clientY, lx0: lp.x, ly0: lp.y, lx1: lp.x, ly1: lp.y, moved: false, shift: e.shiftKey };
    return;
  }
  // 터치
  const u = unitAtPoint(w.tx, w.ty);
  const en = enemyNear(w.tx, w.ty, 0.62);
  if (u) {
    drag = { mode: 'unit-touch', sx: e.clientX, sy: e.clientY, lx0: lp.x, ly0: lp.y, lx1: lp.x, ly1: lp.y, unitId: u[0], moved: false };
    return;
  }
  if (en) {
    drag = { mode: 'enemy-touch', sx: e.clientX, sy: e.clientY, tx: w.tx, ty: w.ty, enemyId: en[0], moved: false };
    return;
  }
  drag = { mode: 'pan', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, tx: w.tx, ty: w.ty, moved: false };
}

function onPointerMove(e) {
  if (e.target !== cv && !drag && !pinch) return;
  if (ptrs.has(e.pointerId)) {
    const p = ptrs.get(e.pointerId);
    p.x = e.clientX; p.y = e.clientY;
    const lp = canvasLocal(e.clientX, e.clientY);
    p.lx = lp.x; p.ly = lp.y;
  }
  if (pinch && ptrs.size === 2) {
    const arr = Array.from(ptrs.values());
    const dx = arr[0].x - arr[1].x, dy = arr[0].y - arr[1].y;
    const d = Math.hypot(dx, dy) || 1;
    const mx = (arr[0].x + arr[1].x) / 2, my = (arr[0].y + arr[1].y) / 2;
    const mid = canvasLocal(mx, my);
    Renderer.zoomAt(mid.x, mid.y, d / pinch.d);
    pinch.d = d;
    const dmx = mx - pinch.cx, dmy = my - pinch.cy;
    if (Math.abs(dmx) + Math.abs(dmy) > 1) {
      const st = Renderer.state();
      Renderer.panTiles(-dmx / st.z, -dmy / st.z);
    }
    pinch.cx = mx; pinch.cy = my;
    return;
  }
  if (!drag) {
    const w = worldAt(e.clientX, e.clientY);
    G.hover = { tx: w.tx, ty: w.ty, gx: Math.floor(w.tx), gy: Math.floor(w.ty) };
    if (e.pointerType === 'mouse') {
      const u = unitAtPoint(w.tx, w.ty);
      G.hoverUnit = u ? u[0] : 0;
    }
    return;
  }
  const lp = canvasLocal(e.clientX, e.clientY);
  const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
  const thresh = (drag.mode === 'pan' || drag.mode === 'place') ? 9 : 7;
  if (!drag.moved && Math.hypot(dx, dy) > thresh) drag.moved = true;
  if ((drag.mode === 'pan' || drag.mode === 'place') && drag.moved) {
    const st = Renderer.state();
    Renderer.panTiles(-(lp.x - drag.lx) / st.z, -(lp.y - drag.ly) / st.z);
    drag.lx = lp.x; drag.ly = lp.y;
  } else if ((drag.mode === 'box' || drag.mode === 'unit-touch') && drag.moved) {
    drag.lx1 = lp.x; drag.ly1 = lp.y;
    drawSelBox();
  } else if (drag.mode === 'enemy-touch' && drag.moved) {
    // 적 위에서 끌면 팬으로 전환
    drag = { mode: 'pan', sx: drag.sx, sy: drag.sy, lx: lp.x, ly: lp.y, moved: true };
  } else if (drag.mode === 'storm-tap' || drag.mode === 'enemy-touch' || drag.mode === 'place') {
    const w = worldAt(e.clientX, e.clientY);
    G.hover = { tx: w.tx, ty: w.ty, gx: Math.floor(w.tx), gy: Math.floor(w.ty) };
  }
}

function boxSelectWorld(d) {
  const st = Renderer.state();
  const x0 = Math.min(d.lx0, d.lx1), x1 = Math.max(d.lx0, d.lx1);
  const y0 = Math.min(d.ly0, d.ly1), y1 = Math.max(d.ly0, d.ly1);
  const wx0 = (x0 - st.W / 2) / st.z + st.x, wx1 = (x1 - st.W / 2) / st.z + st.x;
  const wy0 = (y0 - st.H / 2) / st.z + st.y, wy1 = (y1 - st.H / 2) / st.z + st.y;
  const sel = [];
  for (const u of ((G.p && G.p.un) || [])) {
    if (u[2] >= wx0 && u[2] <= wx1 && u[3] >= wy0 && u[3] <= wy1) sel.push(u[0]);
  }
  if (sel.length) {
    if (d.shift) {
      for (const id of sel) if (G.sel.indexOf(id) < 0) G.sel.push(id);
    } else {
      G.sel = sel;
    }
    SFX.playUnit((G.p.un.find(u => u[0] === (d.shift ? sel[0] : G.sel[0])) || [0, 'marine'])[1]);
  } else if (!d.shift) {
    G.sel = [];
  }
  updateHint();
}

function onPointerUp(e) {
  ptrs.delete(e.pointerId);
  if (ptrs.size < 2) pinch = null;
  if (!drag) return;
  const d = drag; drag = null;
  hideSelBox();
  const w = worldAt(e.clientX, e.clientY);

  if (d.mode === 'place') {
    const w = worldAt(e.clientX, e.clientY);
    G.hover = { tx: w.tx, ty: w.ty, gx: Math.floor(w.tx), gy: Math.floor(w.ty) };
    if (!d.moved) tryPlaceAt(w.tx, w.ty);     // 보라 플랫폼 클릭/탭 → 그 좌표에 직접 배치
    return;
  }
  if (d.mode === 'storm-tap') {
    G.hover = { tx: w.tx, ty: w.ty, gx: Math.floor(w.tx), gy: Math.floor(w.ty) };
    if (!d.moved) doStormAt(w.tx, w.ty);
    return;
  }
  if (d.mode === 'unit-touch') {
    if (d.moved) { boxSelectWorld(d); return; }
    // 탭 선택
    if (G.sel.indexOf(d.unitId) >= 0 && G.sel.length > 1) G.sel = [d.unitId];
    else if (G.sel.indexOf(d.unitId) < 0) G.sel = [d.unitId];
    SFX.playUnit((G.p.un.find(u => u[0] === d.unitId) || [0, 'marine'])[1]);
    updateHint();
    return;
  }
  if (d.mode === 'enemy-touch') {
    if (d.moved) return;
    doFocus(d.enemyId);
    return;
  }
  if (d.mode === 'pan') {
    if (!d.moved) {
      // 빈 바닥 탭: 선택 유닛이 있으면 이동, 없으면 선택 해제
      if (G.sel.length) doMoveTo(w.tx, w.ty);
      else deselect();
    }
    return;
  }
  if (d.mode === 'box') {
    if (d.moved) { boxSelectWorld(d); return; }
    // PC 클릭 선택
    const u = unitAtPoint(w.tx, w.ty);
    const en = enemyNear(w.tx, w.ty, 0.62);
    if (u) {
      if (d.shift) {
        const i = G.sel.indexOf(u[0]);
        if (i >= 0) G.sel.splice(i, 1); else G.sel.push(u[0]);
      } else {
        G.sel = [u[0]];
      }
      SFX.playUnit(u[1]);
      updateHint();
    } else if (en) {
      if (d.shift) {
        if (G.sel.indexOf(en[0]) < 0) G.sel.push(en[0]);
      } else {
        G.sel = [en[0]];
      }
      HUD.toast('적 ' + (ART.ENEMY[en[1]] ? ART.ENEMY[en[1]].n : '') + ' — 우클릭으로 일점사');
    } else if (!d.shift) {
      G.sel = [];
      updateHint();
    }
    return;
  }
}

function onContextMenu(e) {
  if (e.target !== cv) return;
  e.preventDefault();
  if (G.pendingBuild) { cancelPendingBuild(); return; }
  if (G.stormMode) { G.stormMode = false; HUD.setStormBtn(false); updateHint(); return; }
  const w = worldAt(e.clientX, e.clientY);
  const en = enemyNear(w.tx, w.ty, 0.62);
  if (en && G.sel.length) { doFocus(en[0]); return; }
  const u = unitAtPoint(w.tx, w.ty);
  if (u && !G.sel.length) { G.sel = [u[0]]; SFX.playUnit(u[1]); updateHint(); return; }
  if (G.sel.length) doMoveTo(w.tx, w.ty);
}

function onWheel(e) {
  if (e.target !== cv) return;
  e.preventDefault();
  const lp = canvasLocal(e.clientX, e.clientY);
  const factor = e.deltaY < 0 ? 1.1 : 0.9;
  Renderer.zoomAt(lp.x, lp.y, factor);
}

function drawSelBox() {
  if (!drag || !selBoxEl || !drag.moved) return;
  const x0 = Math.min(drag.lx0, drag.lx1), x1 = Math.max(drag.lx0, drag.lx1);
  const y0 = Math.min(drag.ly0, drag.ly1), y1 = Math.max(drag.ly0, drag.ly1);
  selBoxEl.style.display = 'block';
  selBoxEl.style.left = x0 + 'px'; selBoxEl.style.top = y0 + 'px';
  selBoxEl.style.width = (x1 - x0) + 'px'; selBoxEl.style.height = (y1 - y0) + 'px';
}
function hideSelBox() { if (selBoxEl) selBoxEl.style.display = 'none'; }

function holdToggle() {
  if (G.ph !== 'play' || !G.p) return;
  const un = G.p.un || [];
  if (!un.length) return;
  const targets = G.sel.length ? un.filter(u => G.sel.indexOf(u[0]) >= 0) : un;
  if (!targets.length) return;
  const allHeld = targets.every(u => u[11]);
  const on = !allHeld;
  send({ t: 'hold', ids: targets.map(u => u[0]), on: on });
  HUD.toast(on ? '⛨ 홀드 ON — 제자리에서 사거리 내 적만 공격' : '홀드 해제 — 자유롭게 움직입니다', 'good');
}

function toggleStormMode() {
  if (G.ph !== 'play' || !G.p) return;
  if (G.stormMode) { G.stormMode = false; HUD.setStormBtn(false); updateHint(); return; }
  if (G.pendingBuild) cancelPendingBuild(true);
  const un = G.p.un || [];
  const pool = un.filter(u => u[1] === 'hightemplar' && (!G.sel.length || G.sel.indexOf(u[0]) >= 0));
  if (!pool.length) {
    const anyHT = un.some(u => u[1] === 'hightemplar');
    HUD.toast(anyHT ? '선택한 유닛 중 하이 템플러가 없습니다' : '하이 템플러를 소환한 뒤 선택하세요 (Level 3 해금)', 'err');
    SFX.play('err');
    return;
  }
  if (!pool.some(u => u[9] >= STORM_COST)) {
    HUD.toast('에너지가 부족합니다 (스톰 ' + STORM_COST + ' 필요)', 'err');
    SFX.play('err');
    return;
  }
  G.stormMode = true;
  HUD.setStormBtn(true);
  updateHint();
  SFX.play('scan', { v: 0.5 });
}

/** 시즈 탱크 시즈 모드(공성 모드) 전환 — 선택한 탱크(없으면 전체 탱크) 토글 */
function toggleSiegeMode() {
  if (G.ph !== 'play' || !G.p) return;
  const un = G.p.un || [];
  if (!un.length) return;
  const selT = (G.sel.length ? un.filter(u => G.sel.indexOf(u[0]) >= 0) : un).filter(u => u[1] === 'tank');
  if (!selT.length) {
    const anyTank = un.some(u => u[1] === 'tank');
    HUD.toast(anyTank ? '선택한 유닛 중 시즈 탱크가 없습니다' : '시즈 탱크를 소환한 뒤 선택하세요 (Level 3 해금)', 'err');
    SFX.play('err');
    return;
  }
  const on = !selT.every(u => u[13]);
  send({ t: 'siege', ids: selT.map(u => u[0]), on: on });
  HUD.toast(on ? '💣 시즈 모드 ON — 이동 불가 · 사거리 10.5 · 고위력 광역 포격' : '시즈 모드 해제 — 다시 기동합니다', 'good');
}

function onKey(e) {
  const tag = (e.target && e.target.tagName) || '';
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = e.key;
  if (k === 'Enter') {
    if (G.p && G.p.ph === 'prep' && G.ph === 'play' && !G.p.ov && !G.p.wn) { e.preventDefault(); send({ t: 'start' }); }
    return;
  }
  if (k === '1') { send({ t: 'speed', v: 1 }); return; }
  if (k === '2') { send({ t: 'speed', v: 2 }); return; }
  if (k === '3') { send({ t: 'speed', v: 3 }); return; }
  if (k === 'q' || k === 'Q') { HUD.setTab('shop'); return; }
  if (k === 'f' || k === 'F') { selectAll(); return; }
  if (k === 'h' || k === 'H') { holdToggle(); return; }
  if (k === 'g' || k === 'G') { toggleSiegeMode(); return; }
  if (k === 't' || k === 'T') { toggleStormMode(); return; }
  if (k === 'Escape') {
    if (G.pendingBuild) { cancelPendingBuild(); return; }
    if (G.stormMode) { G.stormMode = false; HUD.setStormBtn(false); }
    G.sel = []; updateHint(); return;
  }
  if (k === 'Delete' || k === 'Backspace') {
    if (G.sel.length && G.p && G.p.ph !== 'over' && !G.p.ov && !G.p.wn) {
      for (const id of G.sel.slice()) send({ t: 'sell', id });
      G.sel = []; updateHint();
    }
    return;
  }
  const step = 1.2;
  if (k === 'ArrowLeft' || k === 'a' || k === 'A') { Renderer.panTiles(-step, 0); e.preventDefault(); }
  else if (k === 'ArrowRight' || k === 'd' || k === 'D') { Renderer.panTiles(step, 0); e.preventDefault(); }
  else if (k === 'ArrowUp' || k === 'w' || k === 'W') { Renderer.panTiles(0, -step); e.preventDefault(); }
  else if (k === 'ArrowDown' || k === 's' || k === 'S') { Renderer.panTiles(0, step); e.preventDefault(); }
}

function onMiniClick(e) {
  if (!miniEl) return;
  const r = miniEl.getBoundingClientRect();
  const x = (e.clientX - r.left) / r.width * miniEl.width;
  const y = (e.clientY - r.top) / r.height * miniEl.height;
  if (x >= 138 && y <= 86 && G.ph === 'play') { HUD.setTab('shop'); HUD.toast('🛒 유닛 선택 구역'); return; }
  const bx0 = 6, by0 = 6, bw = 55, bh = 52, gap = 5;
  for (let b = 1; b <= 6; b++) {
    const col = (b - 1) % 2, row = Math.floor((b - 1) / 2);
    const x0 = bx0 + col * (bw + gap), y0 = by0 + row * (bh + gap);
    if (x >= x0 && x <= x0 + bw && y >= y0 && y <= y0 + bh) {
      if (b === (G.base || 1)) {
        const tx = (x - x0) / bw * ART.BW, ty = (y - y0) / bh * ART.BH;
        Renderer.centerOn(Math.max(4, Math.min(ART.BW - 4, tx)), Math.max(4, Math.min(ART.BH - 3, ty)));
      } else {
        HUD.toast('기지 ' + b + ' — 친구가 각자 맡는 다른 방어 기지입니다 (나는 기지 ' + (G.base || 1) + ')');
      }
      return;
    }
  }
}

// ---------------------------------------------------------------------------
// 렌더 루프
// ---------------------------------------------------------------------------
function frame(now) {
  requestAnimationFrame(frame);
  const vm = viewModel();
  if (vm && vm.ph === 'play' && ART.grid()) {
    Renderer.draw(vm, now);
    Renderer.drawMini(vm, now);
  }
}

// ---------------------------------------------------------------------------
// 초기화
// ---------------------------------------------------------------------------
function init() {
  cv = document.getElementById('game');
  miniEl = document.getElementById('minimap');
  ART.preload();
  Renderer.init(cv, miniEl);
  selBoxEl = document.createElement('div');
  selBoxEl.id = 'selBox';
  selBoxEl.style.cssText = 'position:absolute;display:none;border:1px solid #ffe27a;background:rgba(255,226,122,0.12);pointer-events:none;z-index:3;';
  document.getElementById('stage').appendChild(selBoxEl);

  HUD.init({
    shopDesc: SHOP_DESC, upOrder: UP_ORDER, upInfo: UP_INFO,
    onTab: (tab) => { G.tab = tab; HUD.setTab(tab); },
    onShop: (k) => { if (G.ph !== 'play' || !G.p) return; buyUnit(k); },
    onCancelPlace: () => cancelPendingBuild(),
    onUp: (kind) => { if (G.ph !== 'play') return; send({ t: 'up', kind }); },
    onSpeed: (v) => send({ t: 'speed', v }),
    onAuto: () => { if (G.p) send({ t: 'auto', on: !G.p.au }); },
    onAutoStorm: () => { if (G.p) send({ t: 'autostorm', on: !G.p.as }); },
    onStart: () => send({ t: 'start' }),
    onHold: () => holdToggle(),
    onStorm: () => toggleStormMode(),
    onSiege: () => toggleSiegeMode(),
    onAll: () => selectAll(),
    onSell: () => {
      if (!G.sel.length) return;
      for (const id of G.sel.slice()) send({ t: 'sell', id });
      G.sel = []; updateHint();
    },
    onFocusClear: () => { send({ t: 'focus', eid: 0 }); HUD.toast('일점사 해제'); },
    onSpecBack: () => send({ t: 'spectate' }),
    onRank: () => { if (G.ph !== 'play') { HUD.toast('입장하면 📊 정보 탭에서 TOP 10 랭킹을 볼 수 있어요'); return; } HUD.setTab('info'); HUD.toast('📊 정보 탭 — TOP 10 랭킹 · 접속자 · 돌파 소식'); },
    onHelp: () => document.getElementById('helpOverlay').classList.toggle('hidden'),
    onSound: () => { const m = SFX.toggle(); HUD.setSoundBtn(m); },
    onBgm: () => { const on = SFX.toggleBgm(); HUD.setBgmBtn(on); },
    onChatToggle: (force) => { const on = HUD.toggleChat(force); if (on) { HUD.chatBadge(0); unread = 0; } },
    onChatSend: (text) => { const t = String(text || '').trim(); if (!t) return false; SFX.play('chat'); return Net.sendChat(t); },
    onLand: () => { View.toggleLand(); },
    onJoin: (nick, base) => doJoin(nick, base, false),
    onContinue: (nick) => doJoin(nick, Save.read() ? Save.read().base : 1, true),
    onNewRun: (nick) => { Save.clear(); doJoin(nick, HUD.getBaseSel(), false); },
    onBasePick: (b) => { pendingBase = b; },
    onRetry: () => { HUD.hideResult(); const sv = Save.read(); if (sv) { send({ t: 'restore', save: sv }); } else { send({ t: 'restore', save: Save.snapshot(G) }); } },
    onRestart: () => { HUD.hideResult(); Save.clear(); send({ t: 'new', lv: 1 }); },
    onLobby: () => { HUD.hideResult(); G.ph = 'lobby'; HUD.showLobby(true); },
    onSpectate: (id, n) => { send({ t: 'spectate', id }); HUD.toast('👁 ' + n + ' 기지 관전'); },
  });

  try {
    nickName = localStorage.getItem('ipg_nick') || '';
    pendingBase = parseInt(localStorage.getItem('ipg_base') || '1', 10) || 1;
  } catch (e) { pendingBase = 1; }
  const ni = document.getElementById('nickInput');
  if (ni) ni.value = nickName;
  HUD.setBaseSel(pendingBase);
  const sv = Save.read();
  HUD.setContinue(!!sv);
  View.init(() => { Renderer.resize(); });
  const phone = View.phoneLike();
  if (phone) document.getElementById('btnLand').classList.remove('hidden');
  HUD.setSoundBtn(SFX.muted());
  HUD.setBgmBtn(SFX.bgm());

  cv.addEventListener('pointerdown', onPointerDown);
  cv.addEventListener('pointermove', onPointerMove);
  cv.addEventListener('pointerup', onPointerUp);
  cv.addEventListener('pointercancel', onPointerUp);
  cv.addEventListener('pointerleave', () => { G.hover = null; G.hoverUnit = 0; });
  cv.addEventListener('contextmenu', onContextMenu);
  cv.addEventListener('wheel', onWheel, { passive: false });
  miniEl.addEventListener('click', onMiniClick);
  window.addEventListener('keydown', onKey);
  window.addEventListener('resize', () => { Renderer.resize(); });
  document.addEventListener('gesturestart', (e) => e.preventDefault());
  window.addEventListener('contextmenu', (e) => { if (e.target === cv) e.preventDefault(); });

  Net.onSnapshot = onSnap;
  Net.onErr = (m) => { const now = Date.now(); if (now - lastErrAt > 300) { lastErrAt = now; HUD.toast(m, 'err'); SFX.play('err'); } };
  Net.onStatus = () => { };
  Net.onJoined = (msg) => {
    myToken = msg.token || Net.token;
    G.joinedOnce = false;
    if (msg.resume) {
      G.joinedOnce = true;
      HUD.showLobby(false);
      setTimeout(() => { try { View.enterLandscape(); } catch (e) { } Renderer.resize(); }, 40);
    } else {
      Net.send({ t: 'new', lv: 1 });
    }
  };
  Save.init(G);
  requestAnimationFrame(frame);
}

function doJoin(nick, base, resume) {
  const nm = String(nick || '').trim().slice(0, 12) || '플레이어';
  nickName = nm;
  pendingBase = Math.max(1, Math.min(6, base || 1));
  try { localStorage.setItem('ipg_nick', nm); localStorage.setItem('ipg_base', String(pendingBase)); } catch (e) { }
  SFX.ensure();
  SFX.play('start');
  const sv = resume ? Save.read() : null;
  if (sv && sv.base) pendingBase = sv.base;
  Net.best = Save.best();
  Net.resume = sv || null;
  Net.connect({ nick: nm, race: String(pendingBase), color: pendingBase - 1 }, { resume: sv, best: Save.best() });
  HUD.setContinue(false);
}

window.addEventListener('DOMContentLoaded', init);

// 디버그/테스트용 노출
window.G = G;
window.IPG = {
  join: doJoin, send, select: (ids) => { G.sel = ids.slice(); updateHint(); },
  buy: buyUnit, cancelPlace: cancelPendingBuild, hold: holdToggle, storm: toggleStormMode, siege: toggleSiegeMode, all: selectAll, model: viewModel,
  unitAtPoint, worldAt, placeCheckAt, tryPlaceAt,
};
