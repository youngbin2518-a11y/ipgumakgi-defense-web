/* =========================================================================
   save.js — 개인 진행 상태를 브라우저(localStorage)에 저장/복원 (v2 — 자유 좌표)
   라운드 돌파 · 유닛(연속 좌표) 소환/이동/판매 · 업그레이드 · 주기적 · pagehide 마다 저장.
   ========================================================================= */
'use strict';

const Save = (() => {
  const KEY = 'ipg_save_v2';
  const BEST = 'ipg_best_v2';
  let lastWrite = 0;
  let pending = null;

  function read() {
    try {
      const raw = localStorage.getItem(KEY);
      if (!raw) return null;
      const s = JSON.parse(raw);
      if (!s || typeof s.lv !== 'number' || s.lv < 1) return null;
      return s;
    } catch (e) { return null; }
  }

  function best() {
    const s = read();
    const b = parseInt(localStorage.getItem(BEST) || '0', 10) || 0;
    return Math.max(b, s ? (s.best || 0) : 0);
  }
  function setBest(v) {
    const b = Math.max(best(), v | 0);
    try { localStorage.setItem(BEST, String(b)); } catch (e) { }
    return b;
  }

  /** 현재 게임 상태 → 세이브 객체 */
  function snapshot(G) {
    const me = G && G.p;
    if (!me || !me.st) return null;
    const un = (me.un || []).map(u => {
      const row = [u[1], Math.round(u[2] * 100) / 100, Math.round(u[3] * 100) / 100];
      if (u[1] === 'tank' && u[13]) row.push(1);      // 시즈 모드(공성 모드) 상태 저장
      return row;
    });
    return {
      v: 2, lv: me.lv, ci: me.cix != null ? me.cix : me.ci, k: me.k, hp: me.hp,
      up: Object.assign({}, me.up || {}), un, dead: [], base: G.base || me.b || 1,
      best: Math.max(me.bs || 0, me.lv || 0), ts: Date.now(),
    };
  }

  function write(G, force) {
    const now = Date.now();
    if (!force && now - lastWrite < 2500) return;
    const s = snapshot(G);
    if (!s) return;
    pending = s;
    lastWrite = now;
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { }
  }

  function clear() {
    try { localStorage.removeItem(KEY); } catch (e) { }
    pending = null;
  }
  function flush() {
    if (pending) { try { localStorage.setItem(KEY, JSON.stringify(pending)); } catch (e) { } }
  }

  /** 서버 백업(선택) — 실패해도 로컬 세이브가 원본이다 */
  function backup(token) {
    const s = read();
    if (!s) return;
    try {
      fetch('/api/solo/save', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, save: s }), keepalive: true,
      }).catch(() => { });
    } catch (e) { }
  }

  function init(G) {
    window.addEventListener('pagehide', () => { write(G, true); flush(); });
    document.addEventListener('visibilitychange', () => { if (document.hidden) { write(G, true); flush(); } });
    window.addEventListener('beforeunload', () => { write(G, true); flush(); });
    setInterval(() => { if (G && G.ph === 'play' && G.p && G.p.st) write(G, false); }, 4000);
  }

  return { read, best, setBest, snapshot, write, clear, init, backup };
})();
