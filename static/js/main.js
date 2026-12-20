/* =========================================================================
   main.js — 🛡️ 골라서 개인입구막기 클라이언트 상태·입력·네트워크
   ========================================================================= */
'use strict';

const G = {
  ph: 'lobby', me: null, p: null, base: 1, vi: 0, prep: 0, nx: null, ev: [], evs: 0,
  ann: [], lb: [], online: [], ch: [], chs: 0, sm: 20, wv: [], watch: null, spec: null,
  shopKey: null, sel: [], hover: null, hoverUnit: 0, box: null, tab: 'shop',
  lastEvI: 0, joinedOnce: false, errs: [], lastSnapAt: 0,
};

const SHOP_DESC = {
  marine: '기본 소총병 · 값싸게 줄서서 사격', zealot: '앞줄 근접 탱커 — 입구를 몸으로 막는다',
  firebat: '화염 광역 — 저글링·공생충 학살', hydralisk: '중거리 원거리 딜러', vulture: '기동력 좋은 경차량 사격',
  pylon: '공격 없음 · 단단한 길막 벽 (HP 280)', dragoon: '단단한 원거리 주력', goliath: '고연사 기계 보병',
  hightemplar: '사이오닉 스톰 — 방어 무시 광역 지속피해', lurker: '관통 가시 — 일직선 광역',
  reaver: '스카라브 포격 — 넓은 범위 폭발', tank: '최장 사거리 포격 (8칸)', ghost: '장거리 저격 — 단일 고피해',
  bunker: '입구를 막으면서 사격하는 방어 건물', archon: '광역 사이오닉 폭발', darktemplar: '초고화력 근접 암살자',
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

let cv = null, miniEl = null, selBoxEl = null;
let myToken = '';
let nickName = '';
let pendingBase = 1;
let lastErrAt = 0;

// ---------------------------------------------------------------------------
function send(obj) { Net.send(obj); }
function buyUnitAt(k, gx, gy) {
  const A = ART.ALLY[k];
  if (!A) return;
  send({ t: 'buy', k: k, x: gx, y: gy });
  if (A.cost <= 0) return;
  if (G.p && (G.p.ci || 0) < A.cost) HUD.toast('시민이 부족합니다 (필요 ' + A.cost + ' · 보유 ' + (G.p.ci || 0) + ')', 'err');
  SFX.play('build');
}
function unitAt(gx, gy) {
  if (!G.p || !G.p.un) return null;
  for (const u of G.p.un) if (u[2] === gx && u[3] === gy) return u;
  return null;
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
function deselect() { G.sel = []; G.hoverUnit = 0; }
function setShopKey(k) {
  G.shopKey = (G.shopKey === k) ? null : k;
  if (G.shopKey) deselect();
  updateHint();
}
function updateHint() {
  const hb = document.getElementById('hintBar');
  if (!hb) return;
  if (G.shopKey) {
    const A = ART.ALLY[G.shopKey];
    hb.textContent = '배치 중: ' + A.n + ' (👤' + A.cost + ') — 초록 칸을 탭/클릭하세요 · Esc 해제';
    hb.classList.add('show');
  } else if (G.sel && G.sel.length) {
    hb.textContent = G.sel.length === 1 ? '유닛 선택됨 — 빈 칸 탭/우클릭으로 이동 · 적을 누르면 일점사' : (G.sel.length + '기 선택됨 — 빈 칸으로 함께 이동');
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
    // 새 채팅 배지 (패널 닫혀 있을 때)
    if (G.chs !== (window.__prevChs == null ? G.chs : window.__prevChs)) {
      const prev = window.__prevChs || 0;
      let nNew = 0;
      for (const c of (G.ch || [])) if (c[0] > prev && c[1] !== G.me) nNew++;
      if (nNew > 0 && !HUD.isChatOpen()) { unread += nNew; HUD.chatBadge(unread); }
      if (HUD.isChatOpen()) { window.__prevChs = G.chs; unread = 0; HUD.chatBadge(0); }
    }
    window.__prevChs = G.chs;
    processEvents();
    // 관전 중이면 관전 대상 상태를 그림
    if (snap.spec && snap.spec.p) {
      G.spec = snap.spec;
    }
    if (G.ph === 'play' && !G.joinedOnce) {
      G.joinedOnce = true;
      HUD.showLobby(false);
      setTimeout(() => { try { View.enterLandscape(); } catch (e) { } Renderer.resize(); Renderer.fitBase(); }, 30);
    }
    if (G.ph === 'lobby') {
      HUD.showLobby(true);
    } else {
      HUD.showLobby(false);
    }
    // 선택 정리: 사라진 유닛 제거
    if (G.sel.length && G.p && G.p.un) {
      const ids = {};
      for (const u of G.p.un) ids[u[0]] = 1;
      const before = G.sel.length;
      G.sel = G.sel.filter(id => ids[id]);
      if (G.sel.length !== before) updateHint();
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

const seenBoss = {};
function processEvents() {
  const evs = G.ev || [];
  for (const ev of evs) {
    if (ev.i <= G.lastEvI) continue;
    G.lastEvI = ev.i;
    switch (ev.k) {
      case 'wave':
        HUD.banner('ROUND ' + ev.n + ' 시작!', '입구를 막아라!');
        SFX.play('wave');
        break;
      case 'clear': {
        const w = (G.wv && G.wv[ev.n - 1]) || null;
        HUD.banner('ROUND ' + ev.n + ' 돌파!', '시민 +' + ev.g + ' 지급 · 다음 라운드 준비', 'win', 1600);
        SFX.play('clear');
        Save.setBest(ev.n);
        break;
      }
      case 'win':
        HUD.banner('🏆 최종 라운드 클리어!', '기지를 지켜냈습니다!', 'win', 3000);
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
      case 'die': SFX.play('die'); break;
      case 'boom': SFX.play('tank', { v: 0.6 }); break;
      case 'adie': SFX.play('leak', { v: 0.5 }); break;
      case 'psionic': SFX.play('scan', { v: 0.8 }); break;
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
let drag = null;     // {mode:'pan'|'unit'|'box', sx,sy, x,y, moved, unitId, ...}
let pinch = null;
let lastTapAt = 0;

function canvasLocal(cx, cy) { return View.canvasPoint(cv, cx, cy); }

function onPointerDown(e) {
  if (e.target !== cv) return;
  try { cv.setPointerCapture(e.pointerId); } catch (err) { }
  const lp = canvasLocal(e.clientX, e.clientY);
  ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY, lx: lp.x, ly: lp.y, type: e.pointerType, button: e.button });
  if (ptrs.size === 2) {
    // 핀치 시작
    const arr = Array.from(ptrs.values());
    const dx = arr[0].x - arr[1].x, dy = arr[0].y - arr[1].y;
    pinch = { d: Math.hypot(dx, dy) || 1, z: Renderer.cam.z, cx: (arr[0].x + arr[1].x) / 2, cy: (arr[0].y + arr[1].y) / 2 };
    drag = null;
    return;
  }
  if (e.button === 2) { // 우클릭 — contextmenu 에서 처리
    return;
  }
  const st = Renderer.state();
  const t = Renderer.layoutToTile(lp.x, lp.y);
  const tile = { gx: Math.floor(t.tx), gy: Math.floor(t.ty) };
  if (e.pointerType === 'mouse' && e.button === 0 && e.shiftKey) {
    drag = { mode: 'pan', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, moved: false };
    return;
  }
  // 1) 상점 배치 모드: 탭으로 배치
  if (G.shopKey) {
    drag = { mode: 'tap-buy', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, tile, moved: false };
    return;
  }
  const u = unitAt(tile.gx, tile.gy);
  const en = enemyNear(t.tx, t.ty, 0.55);
  if (u) {
    drag = { mode: 'unit-tap', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, tile, unitId: u[0], moved: false, wasSel: G.sel.indexOf(u[0]) >= 0 };
    return;
  }
  if (en) {
    drag = { mode: 'enemy-tap', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, enemyId: en[0], moved: false };
    return;
  }
  // 빈 바닥: PC 좌클릭 드래그 = 박스 선택 / 그 외 = 카메라 팬(또는 이동 탭)
  if (e.pointerType === 'mouse' && e.button === 0) {
    drag = { mode: 'box', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, cur: lp, moved: false };
  } else {
    drag = { mode: 'pan', sx: e.clientX, sy: e.clientY, lx: lp.x, ly: lp.y, moved: false };
  }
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
      Renderer.panTiles(-dmx / (window.devicePixelRatio ? 1 : 1) / st.z, -dmy / st.z);
    }
    pinch.cx = mx; pinch.cy = my;
    return;
  }
  if (!drag) {
    // 호버 갱신 (마우스)
    if (e.pointerType === 'mouse') {
      const lp = canvasLocal(e.clientX, e.clientY);
      const t = Renderer.layoutToTile(lp.x, lp.y);
      const gx = Math.floor(t.tx), gy = Math.floor(t.ty);
      G.hover = { gx, gy };
      const u = unitAt(gx, gy);
      G.hoverUnit = u ? u[0] : 0;
    }
    return;
  }
  const lp = canvasLocal(e.clientX, e.clientY);
  const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
  if (!drag.moved && Math.hypot(dx, dy) > (drag.mode === 'pan' ? 9 : 7)) { drag.moved = true; drag.mx = e.clientX; drag.my = e.clientY; }
  if (drag.mode === 'pan' && drag.moved) {
    const st = Renderer.state();
    Renderer.panTiles(-(lp.x - drag.lx) / st.z, -(lp.y - drag.ly) / st.z);
  } else if (drag.mode === 'box' && drag.moved) {
    drag.x0 = drag.lx; drag.y0 = drag.ly; drag.x1 = lp.x; drag.y1 = lp.y;
    drawSelBox();
  } else if ((drag.mode === 'unit-tap') && drag.moved) {
    G.dragUnit = { id: drag.unitId, x: lp.x, y: lp.y };
  }
}

function onPointerUp(e) {
  ptrs.delete(e.pointerId);
  if (ptrs.size < 2) pinch = null;
  if (!drag) return;
  const d = drag; drag = null;
  hideSelBox();
  const lp = canvasLocal(e.clientX, e.clientY);
  const t = Renderer.layoutToTile(lp.x, lp.y);
  const gx = Math.floor(t.tx), gy = Math.floor(t.ty);
  if (d.mode === 'tap-buy') {
    if (d.moved) return;
    if (!ART.isPlaceable(gx, gy)) { HUD.toast('입구·안뜰의 보라 플랫폼 칸에만 배치할 수 있습니다', 'err'); SFX.play('err'); return; }
    if (unitAt(gx, gy)) { HUD.toast('이미 유닛이 있는 칸입니다', 'err'); SFX.play('err'); return; }
    buyUnitAt(G.shopKey, gx, gy);
    return;
  }
  if (d.mode === 'unit-tap') {
    if (d.moved) {
      G.dragUnit = null;
      // 드래그 앤 드롭 이동
      if (!ART.isPlaceable(gx, gy) || unitAt(gx, gy)) { HUD.toast('그 칸으로는 이동할 수 없습니다', 'err'); SFX.play('err'); return; }
      const ids = G.sel.indexOf(d.unitId) >= 0 ? G.sel.slice() : [d.unitId];
      if (G.sel.indexOf(d.unitId) < 0) G.sel = [d.unitId];
      send({ t: 'move', ids, x: gx, y: gy });
      updateHint();
      return;
    }
    // 탭: 선택 토글
    if (e.shiftKey || e.ctrlKey || e.metaKey) {
      const i = G.sel.indexOf(d.unitId);
      if (i >= 0) G.sel.splice(i, 1); else G.sel.push(d.unitId);
    } else if (d.wasSel && G.sel.length > 1) {
      G.sel = [d.unitId];
    } else {
      G.sel = [d.unitId];
    }
    SFX.playUnit((G.p.un.find(u => u[0] === d.unitId) || [0, 'marine'])[1]);
    updateHint();
    return;
  }
  if (d.mode === 'enemy-tap') {
    if (d.moved) return;
    if (G.sel && G.sel.length) {
      send({ t: 'focus', eid: d.enemyId });
      HUD.toast('🎯 일점사 — 선택 유닛이 그 적을 우선 공격합니다', 'good');
    } else {
      HUD.toast('적을 일점사하려면 먼저 아군 유닛을 선택하세요');
    }
    return;
  }
  if (d.mode === 'box') {
    if (d.moved) {
      // 박스 선택 (레이아웃 좌표 사각형 안의 아군)
      const st = Renderer.state();
      const x0 = Math.min(d.x0, d.x1), x1 = Math.max(d.x0, d.x1), y0 = Math.min(d.y0, d.y1), y1 = Math.max(d.y0, d.y1);
      const sel = [];
      for (const u of (G.p.un || [])) {
        const ux = (u[2] + 0.5 - Renderer.cam.x) * Renderer.cam.z + st.W / 2;
        const uy = (u[3] + 0.5 - Renderer.cam.y) * Renderer.cam.z + st.H / 2;
        if (ux >= x0 && ux <= x1 && uy >= y0 && uy <= y1) sel.push(u[0]);
      }
      G.sel = sel;
      if (sel.length) SFX.playUnit((G.p.un.find(u => u[0] === sel[0]) || [0, 'marine'])[1]);
      updateHint();
    } else {
      // 빈 바닥 클릭: 선택 유닛이 있으면 그 칸으로 이동
      if (G.sel && G.sel.length) {
        if (!ART.isPlaceable(gx, gy)) { HUD.toast('그 칸으로는 이동할 수 없습니다', 'err'); return; }
        send({ t: 'move', ids: G.sel.slice(), x: gx, y: gy });
      } else {
        deselect(); updateHint();
      }
    }
    return;
  }
  if (d.mode === 'pan') {
    if (!d.moved) {
      // 탭: 선택 유닛이 있으면 그 칸으로 이동
      if (G.sel && G.sel.length) {
        if (ART.isPlaceable(gx, gy) && !unitAt(gx, gy)) {
          send({ t: 'move', ids: G.sel.slice(), x: gx, y: gy });
        } else if (!ART.isPlaceable(gx, gy)) {
          SFX.play('err');
        }
      }
    }
    return;
  }
}

function onContextMenu(e) {
  if (e.target !== cv) return;
  e.preventDefault();
  const lp = canvasLocal(e.clientX, e.clientY);
  const t = Renderer.layoutToTile(lp.x, lp.y);
  const gx = Math.floor(t.tx), gy = Math.floor(t.ty);
  if (G.shopKey) { G.shopKey = null; updateHint(); return; }
  const u = unitAt(gx, gy);
  if (u) {
    G.sel = [u[0]]; updateHint();
    return;
  }
  const en = enemyNear(t.tx, t.ty, 0.55);
  if (en && G.sel.length) { send({ t: 'focus', eid: en[0] }); HUD.toast('🎯 일점사 지정', 'good'); return; }
  if (G.sel.length) {
    if (!ART.isPlaceable(gx, gy)) { HUD.toast('그 칸으로는 이동할 수 없습니다', 'err'); return; }
    send({ t: 'move', ids: G.sel.slice(), x: gx, y: gy });
  }
}

function onWheel(e) {
  if (e.target !== cv) return;
  e.preventDefault();
  const lp = canvasLocal(e.clientX, e.clientY);
  const factor = e.deltaY < 0 ? 1.1 : 0.9;
  Renderer.zoomAt(lp.x, lp.y, factor);
}

function drawSelBox() {
  if (!drag || drag.mode !== 'box' || !drag.moved || !selBoxEl) return;
  const x0 = Math.min(drag.x0, drag.x1), x1 = Math.max(drag.x0, drag.x1), y0 = Math.min(drag.y0, drag.y1), y1 = Math.max(drag.y0, drag.y1);
  selBoxEl.style.display = 'block';
  selBoxEl.style.left = x0 + 'px'; selBoxEl.style.top = y0 + 'px';
  selBoxEl.style.width = (x1 - x0) + 'px'; selBoxEl.style.height = (y1 - y0) + 'px';
}
function hideSelBox() { if (selBoxEl) selBoxEl.style.display = 'none'; }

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
  if (k === 'f' || k === 'F') {
    G.sel = (G.p && G.p.un || []).map(u => u[0]);
    updateHint(); return;
  }
  if (k === 'Escape') { G.shopKey = null; deselect(); updateHint(); return; }
  if (k === 'Delete' || k === 'Backspace') {
    if (G.sel.length && G.p && G.p.ph !== 'over' && !G.p.ov && !G.p.wn) {
      for (const id of G.sel.slice()) send({ t: 'sell', id });
      deselect(); updateHint();
    }
    return;
  }
  const st = Renderer.state();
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
  const W = miniEl.width, H = miniEl.height;
  // 우상단 상점 구역 박스
  if (x >= 138 && y <= 86 && G.ph === 'play') { HUD.setTab('shop'); HUD.toast('🛒 유닛 선택 구역'); return; }
  // 2열×3행 기지 박스
  const bx0 = 6, by0 = 6, bw = 55, bh = 52, gap = 5;
  for (let b = 1; b <= 6; b++) {
    const col = (b - 1) % 2, row = Math.floor((b - 1) / 2);
    const x0 = bx0 + col * (bw + gap), y0 = by0 + row * (bh + gap);
    if (x >= x0 && x <= x0 + bw && y >= y0 && y <= y0 + bh) {
      if (b === (G.base || 1)) {
        // 내 기지 클릭 → 그 위치로 카메라 이동 (기지 내 좌표 비율)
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
    if (G.dragUnit) drawDragGhost(vm);
  }
}
function drawDragGhost(vm) {
  const ctx = cv.getContext('2d');
  const lp = G.dragUnit;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const unit = (G.p.un || []).find(u => u[0] === lp.id);
  if (!unit) return;
  ctx.save();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = 'rgba(255,226,122,0.85)';
  ctx.beginPath(); ctx.arc(lp.x, lp.y - 14, 6, 0, 6.283); ctx.fill();
  ctx.strokeStyle = '#ffe27a'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(lp.x, lp.y - 8); ctx.lineTo(lp.x, lp.y + 16); ctx.stroke();
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 초기화
// ---------------------------------------------------------------------------
function init() {
  cv = document.getElementById('game');
  miniEl = document.getElementById('minimap');
  ART.preload();
  Renderer.init(cv, miniEl);
  // 박스 선택 오버레이 div
  selBoxEl = document.createElement('div');
  selBoxEl.id = 'selBox';
  selBoxEl.style.cssText = 'position:absolute;display:none;border:1px solid #ffe27a;background:rgba(255,226,122,0.12);pointer-events:none;z-index:3;';
  document.getElementById('stage').appendChild(selBoxEl);

  HUD.init({
    shopDesc: SHOP_DESC, upOrder: UP_ORDER, upInfo: UP_INFO,
    onTab: (tab) => { G.tab = tab; HUD.setTab(tab); },
    onShop: (k) => { if (G.ph !== 'play' || !G.p) return; setShopKey(k); },
    onUp: (kind) => { if (G.ph !== 'play') return; send({ t: 'up', kind }); },
    onSpeed: (v) => send({ t: 'speed', v }),
    onAuto: () => { if (G.p) send({ t: 'auto', on: !G.p.au }); },
    onStart: () => send({ t: 'start' }),
    onSell: () => {
      if (!G.sel.length) return;
      for (const id of G.sel.slice()) send({ t: 'sell', id });
      deselect(); updateHint();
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

  // 저장된 닉네임/기지
  try {
    nickName = localStorage.getItem('ipg_nick') || '';
    pendingBase = parseInt(localStorage.getItem('ipg_base') || '1', 10) || 1;
  } catch (e) { pendingBase = 1; }
  const ni = document.getElementById('nickInput');
  if (ni) ni.value = nickName;
  HUD.setBaseSel(pendingBase);

  // 세이브 있으면 이어하기 버튼 표시
  const sv = Save.read();
  HUD.setContinue(!!sv);
  // View 초기화
  View.init(() => { Renderer.resize(); });
  const phone = View.phoneLike();
  if (phone) document.getElementById('btnLand').classList.remove('hidden');
  HUD.setSoundBtn(SFX.muted());
  HUD.setBgmBtn(SFX.bgm());

  // 이벤트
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

  // 네트워크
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
  // joined 메시지를 못 받는 폴링 환경에서도 진행되도록: 스냅샷이 오면 처리
}

let unread = 0;
window.addEventListener('DOMContentLoaded', init);

// 디버그/테스트용 노출
window.G = G;
window.IPG = {
  join: doJoin, send, select: (ids) => { G.sel = ids.slice(); updateHint(); },
  shop: (k) => setShopKey(k), buy: buyUnitAt, model: viewModel,
};
