/* =========================================================================
   hud.js — DOM HUD · 상점(유닛 선택) · 업그레이드 · 선택 유닛 바 · Level 패널
            · TOP10/접속자/돌파 소식 · 실시간 채팅 · 로비/결과/도움말 오버레이
   ========================================================================= */
'use strict';

const HUD = (() => {
  const $ = (id) => document.getElementById(id);
  const spriteURL = (k) => (typeof SPRITE_DATA !== 'undefined') ? (SPRITE_DATA[k] || '') : ('/static/sprites/' + k + '.png');
  const BASE_COL = ['#ff6b6b', '#5b8cff', '#37d6c9', '#c06bff', '#ff9f43', '#57e36a'];
  let H = {};                 // 핸들러
  let built = false;
  let lastChatSeq = -1;
  let lastTexts = {};
  let bannerTimer = null;
  let resultShown = false;
  let onlineSig = '', lbSig = '', annSig = '', lvSig = '', onSig = '';
  const shopEls = {};
  const upEls = {};
  let selBase = 1;

  function T(id, v) {
    const s = String(v);
    if (lastTexts[id] === s) return;
    lastTexts[id] = s;
    const el = $(id);
    if (el) el.textContent = s;
  }

  function init(handlers) {
    H = handlers || {};
    // 상점 카드
    const grid = $('shopGrid');
    grid.innerHTML = '';
    for (const k of ART.ALLY_ORDER) {
      const A = ART.ALLY[k];
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'card t' + A.tier;
      b.dataset.k = k;
      b.innerHTML =
        '<img alt="" draggable="false">' +
        '<div class="cname"></div><div class="ccost"></div><div class="cdesc"></div>';
      const iu = spriteURL(A.spr);
      if (iu) b.querySelector('img').src = iu; else b.querySelector('img').style.display = 'none';
      b.querySelector('.cname').textContent = A.n;
      b.querySelector('.ccost').textContent = '👤 ' + A.cost + ' · ' + (A.bld ? '건물' : '유닛');
      b.querySelector('.cdesc').textContent = (H.shopDesc && H.shopDesc[k]) || '';
      b.addEventListener('click', () => { if (H.onShop) H.onShop(k); });
      grid.appendChild(b);
      shopEls[k] = b;
    }
    // 업그레이드 카드
    const ul = $('upList');
    ul.innerHTML = '';
    (H.upOrder || []).forEach((kind) => {
      const U = H.upInfo[kind];
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'upcard';
      b.dataset.k = kind;
      b.innerHTML = '<div class="uTop"><span class="uname"></span><span class="ulv"></span></div>' +
        '<div class="udesc"></div><div class="ucost"></div><div class="upDots"></div>';
      b.querySelector('.uname').textContent = U.name;
      b.querySelector('.udesc').textContent = U.desc;
      const dots = b.querySelector('.upDots');
      for (let i = 0; i < U.max; i++) dots.appendChild(document.createElement('i'));
      b.addEventListener('click', () => { if (H.onUp) H.onUp(kind); });
      ul.appendChild(b);
      upEls[kind] = b;
    });
    // 기지 선택 버튼
    const bp = $('basePick');
    if (bp) {
      bp.innerHTML = '';
      for (let b = 1; b <= 6; b++) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.dataset.b = b;
        btn.textContent = '기지 ' + b;
        btn.addEventListener('click', () => { selBase = b; syncBasePick(); if (H.onBasePick) H.onBasePick(b); });
        bp.appendChild(btn);
      }
      syncBasePick();
    }
    // 탭
    document.querySelectorAll('.stab').forEach((el) => {
      el.addEventListener('click', () => { if (H.onTab) H.onTab(el.dataset.tab); });
    });
    // 상단 버튼
    $('spd1').addEventListener('click', () => H.onSpeed && H.onSpeed(1));
    $('spd2').addEventListener('click', () => H.onSpeed && H.onSpeed(2));
    $('spd3').addEventListener('click', () => H.onSpeed && H.onSpeed(3));
    $('btnAuto').addEventListener('click', () => H.onAuto && H.onAuto());
    $('btnAutoStorm').addEventListener('click', () => H.onAutoStorm && H.onAutoStorm());
    $('btnHold').addEventListener('click', () => H.onHold && H.onHold());
    $('btnStorm').addEventListener('click', () => H.onStorm && H.onStorm());
    $('btnSiege').addEventListener('click', () => H.onSiege && H.onSiege());
    $('btnAll').addEventListener('click', () => H.onAll && H.onAll());
    $('btnRank').addEventListener('click', () => H.onRank && H.onRank());
    $('btnHelp').addEventListener('click', () => H.onHelp && H.onHelp());
    $('btnSound').addEventListener('click', () => H.onSound && H.onSound());
    $('btnBgm').addEventListener('click', () => H.onBgm && H.onBgm());
    $('btnChat').addEventListener('click', () => H.onChatToggle && H.onChatToggle());
    $('btnLand').addEventListener('click', () => H.onLand && H.onLand());
    $('btnStart').addEventListener('click', () => H.onStart && H.onStart());
    $('btnSell').addEventListener('click', () => H.onSell && H.onSell());
    $('btnCancelPlace').addEventListener('click', () => H.onCancelPlace && H.onCancelPlace());
    $('btnFocus').addEventListener('click', () => H.onFocusClear && H.onFocusClear());
    $('specBack').addEventListener('click', () => H.onSpecBack && H.onSpecBack());
    $('chatClose').addEventListener('click', () => H.onChatToggle && H.onChatToggle(false));
    $('chatSend').addEventListener('click', sendChat);
    $('chatInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); sendChat(); e.stopPropagation(); }
      e.stopPropagation();
    });
    $('joinBtn').addEventListener('click', () => H.onJoin && H.onJoin($('nickInput').value, selBase));
    $('continueBtn').addEventListener('click', () => H.onContinue && H.onContinue($('nickInput').value));
    $('newRunBtn').addEventListener('click', () => H.onNewRun && H.onNewRun($('nickInput').value));
    $('lobbyRankBtn').addEventListener('click', () => H.onRank && H.onRank());
    $('retryBtn').addEventListener('click', () => H.onRetry && H.onRetry());
    $('restartBtn').addEventListener('click', () => H.onRestart && H.onRestart());
    $('lobbyBtn').addEventListener('click', () => H.onLobby && H.onLobby());
    $('helpClose').addEventListener('click', () => $('helpOverlay').classList.add('hidden'));
    $('rankClose') && $('rankClose').addEventListener('click', () => { const r = $('rankPanel'); if (r) r.classList.add('hidden'); });
    $('nickInput').addEventListener('focus', () => { try { View.setHold(true); } catch (e) { } });
    $('nickInput').addEventListener('blur', () => { try { View.setHold(false); } catch (e) { } });
    $('chatInput').addEventListener('focus', () => { try { View.setHold(true); } catch (e) { } });
    $('chatInput').addEventListener('blur', () => { try { View.setHold(false); } catch (e) { } });
    built = true;
  }

  function syncBasePick() {
    document.querySelectorAll('#basePick button').forEach(b => b.classList.toggle('on', +b.dataset.b === selBase));
  }
  function sendChat() {
    const inp = $('chatInput');
    if (!inp) return;
    const v = inp.value;
    if (H.onChatSend && H.onChatSend(v)) { inp.value = ''; }
  }
  function setTab(tab) {
    document.querySelectorAll('.stab').forEach(el => el.classList.toggle('on', el.dataset.tab === tab));
    $('tabShop').classList.toggle('hidden', tab !== 'shop');
    $('tabUp').classList.toggle('hidden', tab !== 'up');
    $('tabInfo').classList.toggle('hidden', tab !== 'info');
  }
  function toast(msg, cls) {
    const box = $('toasts');
    if (!box) return;
    const d = document.createElement('div');
    d.className = 'toast' + (cls ? ' ' + cls : '');
    d.textContent = msg;
    box.appendChild(d);
    while (box.children.length > 4) box.removeChild(box.firstChild);
    setTimeout(() => { if (d.parentNode) d.parentNode.removeChild(d); }, 2600);
  }
  function banner(title, sub, cls, ms) {
    const b = $('banner');
    if (!b) return;
    b.textContent = title;
    if (sub) { const s = document.createElement('small'); s.textContent = sub; b.appendChild(s); }
    b.className = 'show' + (cls ? ' ' + cls : '');
    if (bannerTimer) clearTimeout(bannerTimer);
    bannerTimer = setTimeout(() => { b.className = cls || ''; }, ms || 1800);
  }
  function showLobby(on) {
    $('lobbyOverlay').classList.toggle('hidden', !on);
    try { View.setLobby(!!on); } catch (e) { }
  }
  function setContinue(has) {
    $('continueBox').classList.toggle('hidden', !has);
    $('joinBtn').classList.toggle('hidden', !!has);
  }
  function hideResult() { $('resultOverlay').classList.add('hidden'); resultShown = false; }
  function showResult(G) {
    if (resultShown) return;
    resultShown = true;
    const p = G.p || {};
    const win = !!p.wn;
    $('resultTitle').textContent = win ? '🏆 최종 라운드 클리어!' : '💀 기지 본부 함락';
    $('resultSub').textContent = win ? '모든 20라운드를 막아냈습니다 — 진정한 언덕 수호자!' : ('Level ' + (p.lv || 1) + '에서 기지가 무너졌습니다');
    $('resultStats').innerHTML = '';
    const rows = [
      ['도달 라운드', 'Level ' + (p.lv || 1) + ' / 20'],
      ['클리어 라운드', (p.bs || 0) + ' 라운드'],
      ['처치한 적', (p.k || 0) + '기'],
      ['남은 시민', (p.ci != null ? p.ci : 0)],
      ['최종 유닛·건물', (p.un || []).length + '기'],
      ['기지 번호', (G.base || 1) + '번'],
    ];
    for (const [k, v] of rows) {
      const d = document.createElement('div');
      const a = document.createElement('span'); a.textContent = k;
      const b = document.createElement('b'); b.textContent = v;
      d.appendChild(a); d.appendChild(b); $('resultStats').appendChild(d);
    }
    const lb = G.lb || [];
    const me = lb.find(q => q.me);
    $('resultRank').textContent = me ? ('TOP 10 랭킹 ' + me.r + '위 — ' + me.n) : '';
    $('resultOverlay').classList.remove('hidden');
  }

  // ---- 스냅샷 반영 ----------------------------------------------------
  function render(G) {
    if (!built) return;
    const p = G.p;
    if (!p) return;
    T('lvNum', p.lv);
    T('lvName', (G.nx ? G.nx.name : '') || '');
    T('hudCit', p.ci);
    T('hudKills', p.k);
    T('hudCore', p.hp);
    T('hudUnits', (p.un || []).length);
    const cf = $('coreFill');
    if (cf) cf.style.width = Math.max(0, Math.min(100, (p.mhp ? p.hp / p.mhp : 1) * 100)) + '%';
    // 배속 · 자동 · 자동 스톰
    ['spd1', 'spd2', 'spd3'].forEach((id, i) => $(id).classList.toggle('on', (p.sp || 1) === i + 1));
    T('btnAuto', '자동 ' + (p.au ? 'ON' : 'OFF'));
    $('btnAuto').classList.toggle('on', !!p.au);
    T('btnAutoStorm', '자동 스톰 ' + (p.as ? 'ON' : 'OFF'));
    $('btnAutoStorm').classList.toggle('on', !!p.as);
    // 선택 상태에 따른 홀드 버튼 표시
    const un = p.un || [];
    const selU = (G.sel || []).length ? un.filter(u => G.sel.indexOf(u[0]) >= 0) : un;
    $('btnHold').classList.toggle('on', selU.length > 0 && selU.every(u => u[11]));
    // 시즈모드 버튼 — 선택한(없으면 전체) 시즈 탱크가 모두 시즈 모드일 때 ON
    const selTanks = selU.filter(u => u[1] === 'tank');
    $('btnSiege').classList.toggle('on', selTanks.length > 0 && selTanks.every(u => u[13]));
    $('btnSiege').classList.toggle('dim', selTanks.length === 0);
    // 타이머 (라운드 제한 시간 카운트다운 — 원작 스샷의 01:27)
    const lim = p.lim != null ? p.lim : 60;
    const remain = p.ph === 'wave' ? Math.max(0, Math.ceil(lim - (p.tr || 0))) : Math.round(lim);
    T('timer', String(Math.floor(remain / 60)).padStart(2, '0') + ':' + String(remain % 60).padStart(2, '0'));
    const tmEl = $('timer');
    if (tmEl) tmEl.classList.toggle('urgent', p.ph === 'wave' && remain <= 10);
    const wv = (G.wv && G.wv[p.lv - 1]) || null;
    if (p.ph === 'wave') {
      T('waveName', 'Level ' + p.lv + ' · ' + (wv ? wv.n : ''));
      const alive = (p.en || []).length;
      T('waveSub', '— 적 ' + (alive + p.q) + '기 남음 (처치 ' + p.wk + '/' + p.wt + ')');
    } else if (p.ph === 'prep' && G.nx) {
      T('waveName', '다음 Level ' + G.nx.n + ' · ' + G.nx.name);
      T('waveSub', '— 적 ' + G.nx.total + '기' + (G.nx.boss ? ' ☠ 보스' : '') + ' · 제한 ' + Math.round(G.nx.limit || lim) + '초 · 돌파 보상 시민 +' + G.nx.grant + (p.au ? ' · ' + Math.ceil(G.prep) + '초 후 자동 시작' : ''));
    } else {
      T('waveName', p.wn ? '모든 라운드 클리어!' : (p.ov ? '기지 함락' : 'Level ' + p.lv));
      T('waveSub', '');
    }
    // 시작 버튼
    const canStart = G.ph === 'play' && p.ph === 'prep' && p.st && !p.ov && !p.wn;
    $('btnStart').classList.toggle('hidden', !canStart);
    if (canStart) T('startLbl', 'ROUND ' + p.lv);
    // Level 패널 (기지별 레벨 — 원작 스샷의 좌상단 목록)
    renderLvPanel(G);
    // 상점 카드 상태
    renderShop(G);
    renderUps(G);
    renderSel(G);
    renderInfo(G);
    renderChat(G);
    // 결과
    if (G.ph === 'play' && (p.ov || p.wn)) showResult(G);
    if (G.ph === 'play' && !p.ov && !p.wn) { if (resultShown) hideResult(); }
    // 관전 배너
    const sb = $('specBar');
    if (G.watch && G.spec) { sb.classList.remove('hidden'); T('specText', '👁 관전 중: ' + (G.spec.p ? G.spec.p.n : '') + ' 기지'); }
    else sb.classList.add('hidden');
  }

  function renderLvPanel(G) {
    const p = G.p;
    const rows = [];
    const on = G.online || [];
    const mine = on.find(q => q.me);
    const list = [];
    // 내 기지 + 접속자(최대 6기지)
    const usedBase = {};
    if (p) { list.push({ base: G.base || p.b || 1, n: p.n, lv: p.lv, me: 1 }); usedBase[G.base || p.b || 1] = 1; }
    for (const q of on) {
      if (q.me) continue;
      if (list.length >= 6) break;
      let b = q.base || 1;
      let tries = 0;
      while (usedBase[b] && tries < 6) { b = b % 6 + 1; tries++; }
      usedBase[b] = 1;
      list.push({ base: b, n: q.n, lv: q.s, id: q.id, me: 0 });
    }
    list.sort((a, b) => a.base - b.base);
    const sig = JSON.stringify(list);
    if (lvSig === sig) return;
    lvSig = sig;
    const el = $('lvList');
    el.innerHTML = '';
    for (const q of list) {
      const d = document.createElement('div');
      if (q.me) d.className = 'me';
      const ic = document.createElement('i'); ic.style.background = BASE_COL[(q.base - 1) % 6];
      const nm = document.createElement('span'); nm.textContent = q.base + ' ' + (q.me ? '내 기지' : q.n);
      const lv = document.createElement('span'); lv.className = 'lvb'; lv.textContent = 'Lv ' + q.lv;
      d.appendChild(ic); d.appendChild(nm); d.appendChild(lv);
      el.appendChild(d);
    }
  }

  function renderShop(G) {
    const p = G.p; if (!p) return;
    const lv = p.lv || 1;
    const ci = p.ci != null ? p.ci : 0;
    for (const k of ART.ALLY_ORDER) {
      const A = ART.ALLY[k];
      const el = shopEls[k];
      if (!el) continue;
      const lock = lv < ART.TIER_LEVEL[A.tier];
      const afford = ci >= A.cost;
      const sel = G.pendingBuild === k;
      el.classList.toggle('lock', lock);
      el.classList.toggle('dead', !lock && !afford);
      el.classList.toggle('sel', sel);
      const tag = el.querySelector('.lockTag');
      if (lock) {
        if (!tag) { const t = document.createElement('div'); t.className = 'lockTag'; el.appendChild(t); }
        el.querySelector('.lockTag').textContent = 'Level ' + ART.TIER_LEVEL[A.tier] + ' 해금';
      } else if (tag) { tag.remove(); }
    }
  }

  function renderUps(G) {
    const p = G.p; if (!p) return;
    const ci = p.ci != null ? p.ci : 0;
    const up = p.up || {};
    for (const kind of (H.upOrder || [])) {
      const U = H.upInfo[kind];
      const el = upEls[kind];
      if (!el) continue;
      const lv = up[kind] || 0;
      const maxed = lv >= U.max;
      const cost = U.base + U.inc * lv;
      el.querySelector('.ulv').textContent = 'Lv.' + lv + '/' + U.max;
      el.querySelector('.ucost').textContent = maxed ? 'MAX' : ('👤 ' + cost + ' 올리기');
      el.classList.toggle('maxed', maxed);
      el.classList.toggle('dead', !maxed && ci < cost);
      const dots = el.querySelectorAll('.upDots i');
      dots.forEach((d, i) => d.classList.toggle('on', i < lv));
    }
  }

  function renderSel(G) {
    const bar = $('selBar');
    const p = G.p; if (!p) { bar.classList.add('hidden'); return; }
    const un = p.un || [];
    const selIds = G.sel || [];
    const chosen = un.filter(u => selIds.indexOf(u[0]) >= 0);
    if (!chosen.length) { bar.classList.add('hidden'); return; }
    bar.classList.remove('hidden');
    if (chosen.length === 1) {
      const u = chosen[0];
      const A = ART.ALLY[u[1]] || { n: u[1] };
      T('selName', A.n);
      let st = '체력 ' + u[4] + '/' + u[5] + (u[7] ? ' · 보호막 ' + u[6] + '/' + u[7] : '');
      if (u[10] > 0) st += ' · 에너지 ' + u[9] + '/' + u[10];
      if (u[1] === 'tank') st += (u[13] ? ' · 💣 시즈 모드 (이동 불가 · 사거리 10.5 · 광역 2.2)' : ' · 일반 모드 (사거리 5.8 · G 시즈모드)');
      if (u[11]) st += ' · ⛨ 홀드';
      T('selStat', st);
      T('selKills', 'Kills: ' + u[8]);
      const prep = p.ph === 'prep';
      const back = prep ? (A.cost || 1) : Math.max(1, Math.floor((A.cost || 1) * 0.6));
      $('btnSell').textContent = '판매 (👤 +' + back + ')';
      $('btnSell').title = prep ? '정비(prep) 시간 — 시민 100% 전액 환불' : '웨이브 진행 중 — 상점가 60% 환급';
      $('btnFocus').classList.toggle('hidden', !(G.p && G.p.foc));
    } else {
      const held = chosen.filter(u => u[11]).length;
      T('selName', chosen.length + '기 선택');
      T('selStat', (held ? '⛨ 홀드 ' + held + '기 · ' : '') + '우클릭/빈 바닥 탭 = 함께 이동 · H 홀드 · Delete = 전부 판매');
      T('selKills', '');
      $('btnSell').textContent = '전부 판매';
      $('btnFocus').classList.toggle('hidden', !(G.p && G.p.foc));
    }
  }

  function renderInfo(G) {
    const p = G.p; if (!p) return;
    const wv = (G.wv && G.wv[p.lv - 1]) || null;
    const nx = G.nx;
    let html = '';
    if (p.ph === 'prep' && nx) {
      html = '<b>' + nx.name + '</b> × ' + nx.total + '기' + (nx.boss ? ' ☠ <b>보스</b>' : '') + ' · 돌파 보상 👤 +' + nx.grant;
    } else if (p.ph === 'wave' && wv) {
      html = '<b>' + wv.n + '</b> 진행 중 — 남은 적 ' + (((p.en || []).length) + p.q) + '기';
    } else {
      html = (p.wn ? '🏆 최종 라운드 클리어!' : (p.ov ? '💀 기지 본부 함락' : '—'));
    }
    if (G.nx) {
      const w = G.nx;
      html += '<br>보스 라운드: Level 10 · 19 · Final 20';
    }
    const el = $('infoNext');
    if (el && el.dataset.h !== html) { el.dataset.h = html; el.innerHTML = html; }
    // 접속자
    const on = G.online || [];
    const sig = JSON.stringify(on);
    if (onSig !== sig) {
      onSig = sig;
      const box = $('onlineBox');
      if (box) {
        box.innerHTML = '';
        if (!on.length) { const e = document.createElement('div'); e.className = 'spEmpty'; e.textContent = '접속자가 없습니다'; box.appendChild(e); }
        for (const q of on) {
          const d = document.createElement('div');
          d.className = 'clk' + (q.me ? ' spMe' : '');
          const i = document.createElement('i'); i.style.cssText = 'display:inline-block;width:8px;height:8px;border-radius:2px;background:' + BASE_COL[(q.base - 1) % 6];
          const n = document.createElement('span'); n.className = 'spName'; n.textContent = q.n + (q.me ? ' (나)' : '');
          const t = document.createElement('span'); t.className = 'spTag';
          t.textContent = (q.wn ? '🏆완주' : (q.ov ? '💀' : ('Lv ' + q.s + ' · 기지 ' + (q.base || 1))));
          d.appendChild(i); d.appendChild(n); d.appendChild(t);
          if (!q.me && H.onSpectate) d.addEventListener('click', () => H.onSpectate(q.id, q.n));
          box.appendChild(d);
        }
      }
      T('chatOnline', on.length);
    }
    // 랭킹
    const lb = G.lb || [];
    const lsig = JSON.stringify(lb);
    if (lbSig !== lsig) {
      lbSig = lsig;
      const ol = $('rankBox');
      if (ol) {
        ol.innerHTML = '';
        if (!lb.length) { const li = document.createElement('li'); li.className = 'spEmpty'; li.textContent = '아직 기록이 없습니다'; ol.appendChild(li); }
        for (const q of lb) {
          const li = document.createElement('li');
          if (q.me) li.className = 'spMe';
          const r = document.createElement('span'); r.className = 'spNum'; r.textContent = q.r + '.';
          const n = document.createElement('span'); n.className = 'spName'; n.textContent = q.n + (q.live ? ' ●' : '');
          const t = document.createElement('span'); t.className = 'spTag'; t.textContent = 'Lv ' + q.b + ' · 💀' + q.k;
          li.appendChild(r); li.appendChild(n); li.appendChild(t);
          ol.appendChild(li);
        }
      }
    }
    // 돌파 소식
    const ann = G.ann || [];
    const asig = JSON.stringify(ann.map(a => a.i));
    if (annSig !== asig) {
      annSig = asig;
      const ab = $('annBox');
      if (ab) {
        ab.innerHTML = '';
        if (!ann.length) { const e = document.createElement('div'); e.className = 'spEmpty'; e.textContent = '돌파 소식이 여기에 표시됩니다'; ab.appendChild(e); }
        for (const a of ann.slice().reverse()) {
          const d = document.createElement('div'); d.textContent = a.msg; ab.appendChild(d);
        }
      }
    }
  }

  function renderChat(G) {
    const ch = G.ch || [];
    const chs = G.chs || 0;
    if (chs === lastChatSeq) return;
    lastChatSeq = chs;
    const list = $('chatList');
    if (!list) return;
    list.innerHTML = '';
    if (!ch.length) { const e = document.createElement('div'); e.className = 'chatEmpty'; e.textContent = '아직 채팅이 없습니다 — 친구에게 한마디!'; list.appendChild(e); return; }
    for (const c of ch) {
      const d = document.createElement('div');
      d.className = 'chLine';
      const n = document.createElement('span'); n.className = 'cn'; n.style.color = BASE_COL[(c[3] || 0) % 6]; n.textContent = c[2] + ':';
      const t = document.createElement('span'); t.textContent = c[4];
      d.appendChild(n); d.appendChild(t);
      list.appendChild(d);
    }
    list.scrollTop = list.scrollHeight;
  }

  function chatBadge(n) {
    const b = $('chatBadge');
    if (!b) return;
    if (n > 0) { b.textContent = n; b.classList.remove('hidden'); }
    else b.classList.add('hidden');
  }
  function toggleChat(on) {
    const p = $('chatPanel');
    const show = on === undefined ? p.classList.contains('hidden') : !!on;
    p.classList.toggle('hidden', !show);
    if (show) { try { const l = $('chatList'); l.scrollTop = l.scrollHeight; } catch (e) { } }
    return show;
  }
  function isChatOpen() { return !$('chatPanel').classList.contains('hidden'); }

  function setSoundBtn(muted) { T('btnSound', muted ? '🔇' : '🔊'); }
  function setBgmBtn(on) { const b = $('btnBgm'); b.classList.toggle('on', !!on); }
  function setStormBtn(on) { const b = $('btnStorm'); if (b) b.classList.toggle('on', !!on); }
  function setCancelPlace(on) { const b = $('btnCancelPlace'); if (b) b.classList.toggle('hidden', !on); }
  function setBaseSel(b) { selBase = b; syncBasePick(); }
  function getBaseSel() { return selBase; }

  return {
    init, render, setTab, toast, banner, showLobby, setContinue, hideResult, showResult,
    chatBadge, toggleChat, isChatOpen, setSoundBtn, setBgmBtn, setStormBtn, setCancelPlace, setBaseSel, getBaseSel,
  };
})();
