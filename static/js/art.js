/* =========================================================================
   art.js — 🛡️ 골라서 개인입구막기 · 우주 플랫폼(Space Platform) 타일셋 · 스프라이트
   - 리마스터(SCR) 고화질 유닛·건물 스프라이트(static/sprites/*.png) + 다프레임 시트
   - 기지 지형(32×24): '#' 우주 절벽 · 'G' 진입로 흙길 · 'P' 보라 플랫폼 · 'R' 바위 · 'C' 본부
   - 캔버스 기반 미니맵 (2×3 = 6개 독립 기지 + 우상단 유닛 선택·업글 구역)
   ========================================================================= */
'use strict';

const ART = (() => {
  const TILE = 32;
  const BW = 32, BH = 24;

  // ---- 유닛 · 건물 표시 메타 (서버 sim.py 와 동일 키) -------------------
  const ALLY = {
    marine:       { n: '마린',        cost: 1, tier: 1, spr: 'marine',        sc: 0.95, bld: 0 },
    zealot:       { n: '질럿',        cost: 1, tier: 1, spr: 'zealot',        sc: 1.05, bld: 0 },
    firebat:      { n: '파이어뱃',    cost: 2, tier: 1, spr: 'firebat',       sc: 1.00, bld: 0 },
    hydralisk:    { n: '히드라',      cost: 2, tier: 1, spr: 'hydralisk',     sc: 1.05, bld: 0 },
    vulture:      { n: '벌쳐',        cost: 2, tier: 1, spr: 'vulture',       sc: 1.05, bld: 0 },
    pylon:        { n: '수정 파일런', cost: 2, tier: 1, spr: 'bld_pylon',     sc: 2.30, bld: 1 },
    dragoon:      { n: '드라군',      cost: 3, tier: 2, spr: 'dragoon',       sc: 1.10, bld: 0 },
    goliath:      { n: '골리앗',      cost: 3, tier: 2, spr: 'goliath',       sc: 1.15, bld: 0 },
    hightemplar:  { n: '하이 템플러', cost: 4, tier: 2, spr: 'hightemplar',   sc: 1.05, bld: 0 },
    lurker:       { n: '러커',        cost: 4, tier: 2, spr: 'lurker',        sc: 1.15, bld: 0 },
    reaver:       { n: '리버',        cost: 4, tier: 2, spr: 'reaver',        sc: 1.20, bld: 0 },
    tank:         { n: '시즈 탱크',   cost: 5, tier: 2, spr: 'siegetank',     sc: 1.25, bld: 0 },
    ghost:        { n: '고스트',      cost: 4, tier: 2, spr: 'ghost',         sc: 1.05, bld: 0 },
    bunker:       { n: '벙커',        cost: 3, tier: 2, spr: 'bld_armory',    sc: 2.10, bld: 1 },
    archon:       { n: '아콘',        cost: 6, tier: 3, spr: 'archon',        sc: 1.20, bld: 0 },
    darktemplar:  { n: '다크 템플러', cost: 5, tier: 3, spr: 'darktemplar',   sc: 1.05, bld: 0 },
    ultralisk:    { n: '울트라리스크',cost: 6, tier: 3, spr: 'ultralisk',     sc: 1.20, bld: 0 },
    mutalisk:     { n: '뮤탈리스크',  cost: 6, tier: 3, spr: 'mutalisk',      sc: 1.05, bld: 0 },
    guardian:     { n: '가디언',      cost: 7, tier: 3, spr: 'guardian',      sc: 1.20, bld: 0 },
    kerrigan:     { n: '사라 케리건', cost: 7, tier: 3, spr: 'kerrigan',      sc: 1.15, bld: 0 },
    rayner:       { n: '짐 레이너',   cost: 8, tier: 3, spr: 'rayner',        sc: 1.20, bld: 0 },
    battlecruiser:{ n: '배틀크루저',  cost: 9, tier: 3, spr: 'battlecruiser', sc: 1.30, bld: 0 },
  };
  const ALLY_ORDER = ['marine', 'zealot', 'firebat', 'hydralisk', 'vulture', 'pylon',
    'dragoon', 'goliath', 'hightemplar', 'lurker', 'reaver', 'tank', 'ghost', 'bunker',
    'archon', 'darktemplar', 'ultralisk', 'mutalisk', 'guardian', 'kerrigan', 'rayner', 'battlecruiser'];
  const TIER_LEVEL = { 1: 1, 2: 3, 3: 6 };

  const ENEMY = {
    broodling:   { n: '공생충', spr: 'zergling', sc: 0.72, anim: 1 },
    zergling:    { n: '저글링', spr: 'zergling', sc: 0.86, anim: 1 },
    hydralisk:   { n: '히드라', spr: 'hydralisk', sc: 0.95 },
    marine:      { n: '해병', spr: 'marine', sc: 0.90 },
    firebat:     { n: '화염방사병', spr: 'firebat', sc: 0.95 },
    vulture:     { n: '벌쳐', spr: 'vulture', sc: 1.00 },
    zealot:      { n: '질럿', spr: 'zealot', sc: 1.00 },
    dragoon:     { n: '드라군', spr: 'dragoon', sc: 1.05 },
    goliath:     { n: '골리앗', spr: 'goliath', sc: 1.05, anim: 1 },
    tank:        { n: '시즈탱크', spr: 'siegetank', sc: 1.10 },
    ghost:       { n: '고스트', spr: 'ghost', sc: 0.95 },
    lurker:      { n: '러커', spr: 'lurker', sc: 1.05 },
    reaver:      { n: '리버', spr: 'reaver', sc: 1.10 },
    mutalisk:    { n: '뮤탈리스크', spr: 'mutalisk', sc: 1.00 },
    guardian:    { n: '가디언', spr: 'guardian', sc: 1.05 },
    scourge:     { n: '스커지', spr: 'scourge', sc: 0.85 },
    darktemplar: { n: '다크 템플러', spr: 'darktemplar', sc: 1.00, anim: 1 },
    archon:      { n: '아콘', spr: 'archon', sc: 1.10 },
    ultralisk:   { n: '울트라리스크', spr: 'ultralisk', sc: 1.15, anim: 1 },
    battlecruiser: { n: '배틀크루저', spr: 'battlecruiser', sc: 1.20 },
    torrasque:   { n: '토라스크', spr: 'torrasque', sc: 1.32, anim: 1, boss: 1 },
    kerrigan:    { n: '사라 케리건', spr: 'kerrigan', sc: 1.22, boss: 1 },
    rayner:      { n: '짐 레이너', spr: 'rayner', sc: 1.32, boss: 1 },
  };

  // ---- 스프라이트 로딩 ------------------------------------------------
  const SPR_KEYS = ['marine', 'firebat', 'ghost', 'vulture', 'goliath', 'tank', 'siegetank', 'rayner', 'kerrigan',
    'battlecruiser', 'zealot', 'dragoon', 'hightemplar', 'darktemplar', 'archon', 'hero_archon', 'reaver',
    'hydralisk', 'lurker', 'mutalisk', 'guardian', 'ultralisk', 'torrasque', 'zergling', 'scourge',
    'bld_pylon', 'bld_armory', 'bld_evo', 'bld_science'];
  const ANIM_SHEET = {
    zergling:    { src: 'zergling_anim.png',    n: 6,  fps: 12 },
    goliath:     { src: 'goliath_anim.png',     n: 10, fps: 10 },
    darktemplar: { src: 'darktemplar_anim.png', n: 6,  fps: 10 },
    ultralisk:   { src: 'ultralisk_anim.png',   n: 15, fps: 7 },
    torrasque:   { src: 'torrasque_anim.png',   n: 15, fps: 7 },
  };
  const sprUrl = (k) => {
    if (typeof SPRITE_DATA !== 'undefined') return SPRITE_DATA[k] || null;   // 번들에 없는 키는 요청하지 않음(404 방지)
    return '/static/sprites/' + k + '.png';
  };
  const SPR = {};
  const ANIM = {};      // key -> [canvas x n]
  const SHEET = {};     // key -> bool
  let loaded = 0;
  function preload() {
    SPR_KEYS.forEach((k) => {
      if (SPR[k]) return;
      const u = sprUrl(k);
      if (!u) { SPR[k] = null; loaded++; return; }
      const im = new Image();
      im.onload = () => { loaded++; if (ANIM_SHEET[k]) loadSheet(k); };
      im.onerror = () => { SPR[k] = null; loaded++; };
      im.src = u;
      SPR[k] = im;
    });
  }
  function loadSheet(key) {
    const S = ANIM_SHEET[key];
    if (!S || SHEET[key] != null) return;
    SHEET[key] = false;
    const im = new Image();
    im.onload = () => {
      const n = S.n || Math.max(1, Math.floor(im.naturalWidth / 128));
      const frs = [];
      for (let i = 0; i < n; i++) {
        const c = document.createElement('canvas'); c.width = 128; c.height = 128;
        const g = c.getContext('2d');
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
        g.drawImage(im, i * 128, 0, 128, 128, 0, 0, 128, 128);
        frs.push(c);
      }
      ANIM[key] = frs; SHEET[key] = true;
    };
    im.onerror = () => { SHEET[key] = false; };
    const u = sprUrl(S.src.replace('.png', ''));
    if (!u) { SHEET[key] = false; return; }
    im.src = u;
  }
  function ok(key) { const im = SPR[key]; return !!(im && im.complete && im.naturalWidth > 0); }
  function ready() { return loaded >= SPR_KEYS.length; }
  const SHEET_FACE = { goliath: 1, darktemplar: 1 };
  const SPR_BASE_FACE = { zergling: -1, marine: -1, zealot: -1, firebat: -1, reaver: -1, hydralisk: -1, dragoon: -1,
    vulture: -1, scourge: -1, mutalisk: -1, ghost: 1, darktemplar: -1, goliath: -1, siegetank: -1, tank: -1,
    hightemplar: -1, ultralisk: -1, torrasque: -1, archon: -1, guardian: -1, battlecruiser: -1,
    hero_archon: -1, lurker: -1, kerrigan: -1, rayner: -1 };
  function faceOf(key) { return SHEET[key] ? (SHEET_FACE[key] || -1) : (SPR_BASE_FACE[key] || -1); }
  function flipFor(key, faceRight) { return (faceOf(key) > 0) !== !!faceRight; }

  /** 유닛 스프라이트 그리기 — (cx,cy)=중앙(px), w,h=그릴 크기(px) */
  function drawSpr(ctx, key, cx, cy, w, h, flip, time, animOn) {
    if (animOn && SHEET[key] === true && ANIM[key]) {
      const S = ANIM_SHEET[key];
      const n = ANIM[key].length;
      const fi = Math.floor((time * (S.fps || 10)) + (cx * 0.013 + cy * 0.017)) % n;
      const f = ANIM[key][fi];
      ctx.save();
      if (flip) { ctx.translate(cx, cy); ctx.scale(-1, 1); ctx.drawImage(f, -w / 2, -h / 2, w, h); ctx.restore(); }
      else ctx.drawImage(f, cx - w / 2, cy - h / 2, w, h);
      return;
    }
    const im = SPR[key];
    if (!im || !im.complete || !im.naturalWidth) {
      // 폴백: 원형 마커
      ctx.fillStyle = flip === null ? '#8fd' : '#9cf';
      ctx.beginPath(); ctx.arc(cx, cy, Math.min(w, h) * 0.3, 0, 6.283); ctx.fill();
      return;
    }
    const pw = im.naturalWidth, ph = im.naturalHeight;
    // 128x128 정사각 스프라이트의 실제 유닛 영역 비율 유지
    const ar = pw / ph;
    let dw = w, dh = h;
    if (ar > 1) dh = w / ar; else dw = h * ar;
    if (flip) {
      ctx.save(); ctx.translate(cx, cy); ctx.scale(-1, 1);
      ctx.drawImage(im, -dw / 2, -dh / 2, dw, dh); ctx.restore();
    } else {
      ctx.drawImage(im, cx - dw / 2, cy - dh / 2, dw, dh);
    }
  }

  // ---- 지형 캐시 -------------------------------------------------------
  let curLay = null;
  let curStr = '';
  let terr = null;      // offscreen canvas BW*TILE x BH*TILE
  let grid = null;      // [y][x] chars
  function hash(x, y) {
    let h = (x * 374761393 + y * 668265263) ^ 0x5bf03635;
    h = (h ^ (h >> 13)) * 1274126177;
    return ((h ^ (h >> 16)) >>> 0) / 4294967295;
  }
  function setLayout(str) {
    if (!str || str === curStr) return;
    curStr = str;
    const rows = str.split('/');
    grid = rows.map(r => r.split(''));
    curLay = grid;
    buildTerrain();
  }
  function buildTerrain() {
    const c = document.createElement('canvas');
    c.width = BW * TILE; c.height = BH * TILE;
    const g = c.getContext('2d');
    const ch = (x, y) => (x < 0 || y < 0 || x >= BW || y >= BH) ? '#' : grid[y][x];
    // 1) 바탕 — 우주
    g.fillStyle = '#05070f';
    g.fillRect(0, 0, c.width, c.height);
    // 별
    for (let i = 0; i < 420; i++) {
      const sxp = hash(i, 7) * c.width, syp = hash(i, 13) * c.height;
      const a = 0.25 + hash(i, 29) * 0.6;
      g.fillStyle = 'rgba(190,205,255,' + a.toFixed(2) + ')';
      g.fillRect(sxp, syp, hash(i, 31) > 0.8 ? 2 : 1, hash(i, 37) > 0.8 ? 2 : 1);
    }
    // 2) 타일별 — 입구·가장자리·본부 앞은 보라 플랫폼, 안뜰 대부분은 흙바닥(원작 스샷처럼)
    const isPlat = (x, y) => {
      if (y <= 8 || y >= 19) return true;
      if (x <= 6 || x >= 25) return true;
      if (x >= 13 && x <= 17 && y <= 13) return true;
      return false;
    };
    const drawDirt = (x, y, px, py, r, light) => {
      const b = light ? 108 : 98, gg = light ? 80 : 72, bb = light ? 54 : 48;
      g.fillStyle = 'rgb(' + b + ',' + gg + ',' + bb + ')';
      g.fillRect(px, py, TILE, TILE);
      g.fillStyle = 'rgba(140,104,66,0.50)';
      for (let k = 0; k < 5; k++) {
        const ox = hash(x * 7 + k, y * 3 + 1) * TILE, oy = hash(x * 5 + 2, y * 9 + k) * TILE;
        g.fillRect(px + ox, py + oy, 2 + (k % 2) * 2, 2);
      }
      g.fillStyle = 'rgba(62,40,24,0.50)';
      for (let k = 0; k < 3; k++) {
        const ox = hash(x * 11 + k, y * 13 + 5) * TILE, oy = hash(x * 17 + 3, y * 19 + k) * TILE;
        g.fillRect(px + ox, py + oy, 5, 2);
      }
      // 배치 칸 격자 실눈금
      g.strokeStyle = 'rgba(30,20,12,0.35)'; g.lineWidth = 1;
      g.strokeRect(px + 0.5, py + 0.5, TILE - 1, TILE - 1);
    };
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        const t = grid[y][x];
        const px = x * TILE, py = y * TILE;
        const r = hash(x, y);
        if (t === 'G') {
          drawDirt(x, y, px, py, r, true);
          if (ch(x, y + 1) !== 'G' && ch(x, y + 1) !== 'P') {
            g.fillStyle = 'rgba(0,0,0,0.35)'; g.fillRect(px, py + TILE - 6, TILE, 6);
          }
        } else if (t === 'P' || t === 'C') {
          if (t === 'P' && !isPlat(x, y)) {
            drawDirt(x, y, px, py, r, false);
            continue;
          }
          // 보라빛 우주 플랫폼 패널
          const shade = 0.86 + r * 0.16;
          g.fillStyle = 'rgb(' + Math.round(76 * shade) + ',' + Math.round(62 * shade) + ',' + Math.round(126 * shade) + ')';
          g.fillRect(px, py, TILE, TILE);
          g.strokeStyle = 'rgba(26,18,54,0.85)'; g.lineWidth = 2;
          g.strokeRect(px + 1, py + 1, TILE - 2, TILE - 2);
          g.strokeStyle = 'rgba(162,144,232,0.34)'; g.lineWidth = 1;
          g.beginPath();
          g.moveTo(px + 4, py + 4); g.lineTo(px + TILE - 5, py + 4);
          g.moveTo(px + 4, py + 4); g.lineTo(px + 4, py + TILE - 5);
          g.stroke();
          g.fillStyle = 'rgba(54,42,104,0.65)';
          g.fillRect(px + 6, py + 6, 4, 4); g.fillRect(px + TILE - 10, py + TILE - 10, 4, 4);
          if (r > 0.86) {
            g.fillStyle = 'rgba(170,150,255,0.30)';
            g.fillRect(px + 10, py + TILE - 9, TILE - 20, 2);
          }
        }
      }
    }
    // 3) '#' 절벽: 우주 위에 플랫폼 벽면 베벨(내부와 맞닿은 변)
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        if (grid[y][x] !== '#') continue;
        const px = x * TILE, py = y * TILE;
        const isOpen = (xx, yy) => { const t = ch(xx, yy); return t !== '#'; };
        if (isOpen(x, y + 1)) { // 아래가 열림 → 위에서 내려다보는 벽면
          const gr = g.createLinearGradient(0, py + TILE - 18, 0, py + TILE);
          gr.addColorStop(0, '#1b1636'); gr.addColorStop(0.55, '#3d2f76'); gr.addColorStop(1, '#7b66cf');
          g.fillStyle = gr; g.fillRect(px, py + TILE - 18, TILE, 18);
          g.fillStyle = '#b3a1ff'; g.fillRect(px, py + TILE - 4, TILE, 3);
        }
        if (isOpen(x, y - 1)) { g.fillStyle = 'rgba(130,112,220,0.32)'; g.fillRect(px, py, TILE, 4); }
        if (isOpen(x - 1, y)) { g.fillStyle = 'rgba(120,102,206,0.30)'; g.fillRect(px, py, 4, TILE); }
        if (isOpen(x + 1, y)) { g.fillStyle = 'rgba(120,102,206,0.30)'; g.fillRect(px + TILE - 4, py, 4, TILE); }
      }
    }
    // 4) 바위 언덕 'R' — 회색 바위 덩어리
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        if (grid[y][x] !== 'R') continue;
        const px = x * TILE, py = y * TILE;
        const r = hash(x, y);
        g.fillStyle = '#2e2e38';
        g.fillRect(px, py, TILE, TILE);
        // 바위 3~4개
        for (let k = 0; k < 4; k++) {
          const ox = hash(x * 3 + k, y * 7 + 1) * TILE, oy = hash(x * 5 + k, y * 11 + 2) * TILE;
          const rr = 7 + hash(x + k, y + k * 3) * 8;
          const gr = g.createRadialGradient(px + ox - rr * 0.3, py + oy - rr * 0.35, 1, px + ox, py + oy, rr);
          gr.addColorStop(0, '#a9abb6'); gr.addColorStop(0.55, '#70727e'); gr.addColorStop(1, '#3a3b46');
          g.fillStyle = gr;
          g.beginPath(); g.ellipse(px + ox, py + oy, rr, rr * 0.82, r * 3.14, 0, 6.283); g.fill();
        }
        // 내부(플랫폼)와 맞닿은 면 밝게
        if (ch(x, y + 1) === 'P') { g.fillStyle = 'rgba(20,18,30,0.5)'; g.fillRect(px, py + TILE - 5, TILE, 5); }
      }
    }
    terr = c;
  }
  function terrainCanvas() { return terr; }
  function isPlaceable(x, y) { return grid && y >= 0 && y < BH && x >= 0 && x < BW && grid[y][x] === 'P'; }
  function isWalk(x, y) { if (!grid || x < 0 || y < 0 || x >= BW || y >= BH) return false; const c = grid[y][x]; return c === 'G' || c === 'P' || c === 'C'; }
  function coreRect() {
    let x0 = 99, y0 = 99, x1 = -1, y1 = -1;
    if (grid) for (let y = 0; y < BH; y++) for (let x = 0; x < BW; x++) if (grid[y][x] === 'C') {
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
    }
    if (x1 < 0) return { x: 15, y: 21, w: 4, h: 3 };
    return { x: (x0 + x1 + 1) / 2, y: (y0 + y1 + 1) / 2, w: x1 - x0 + 1, h: y1 - y0 + 1 };
  }

  // ---- 미니맵 (2×3 독립 기지 6개 + 우상단 유닛 선택·업글 구역) -----------
  const MINI = { w: 256, h: 192 };
  function drawMinimap(ctx, G, w, h) {
    const W = w || MINI.w, H = h || MINI.h;
    ctx.clearRect(0, 0, W, H);
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#070a16'); bg.addColorStop(1, '#0c1024');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    // 6개 기지 2열×3행 (왼쪽 70%)
    const bx0 = 6, by0 = 6, bw = 55, bh = 52, gap = 5;
    for (let b = 1; b <= 6; b++) {
      const col = (b - 1) % 2, row = Math.floor((b - 1) / 2);
      const x = bx0 + col * (bw + gap), y = by0 + row * (bh + gap);
      const mine = G && G.base === b;
      ctx.fillStyle = mine ? 'rgba(120,96,220,0.50)' : 'rgba(58,48,104,0.45)';
      ctx.fillRect(x, y, bw, bh);
      ctx.strokeStyle = mine ? '#ffe27a' : 'rgba(140,124,220,0.45)';
      ctx.lineWidth = mine ? 2 : 1;
      ctx.strokeRect(x + 0.5, y + 0.5, bw - 1, bh - 1);
      // 기지 내부 지형 축약 (흙길·입구·바위·본부)
      if (mine) {
        // 흙길(위)
        ctx.fillStyle = '#7a5638'; ctx.fillRect(x + 3, y + 2, bw - 6, 8);
        // 입구
        ctx.fillStyle = '#9c86ee'; ctx.fillRect(x + bw / 2 - 3, y + 10, 6, 6);
        // 안뜰
        ctx.fillStyle = 'rgba(124,102,214,0.85)'; ctx.fillRect(x + 6, y + 15, bw - 12, bh - 24);
        // 바위
        ctx.fillStyle = '#8b8d99';
        ctx.fillRect(x + bw * 0.58, y + 19, 12, 8);
        ctx.fillRect(x + 11, y + 23, 6, 4);
        // 본부
        ctx.fillStyle = '#6fe3ff'; ctx.fillRect(x + bw / 2 - 4, y + bh - 11, 8, 5);
        // 아군·적 점
        if (G.p) {
          for (const e of (G.p.en || [])) {
            if (e[2] >= 0 && e[2] < BW && e[3] >= 0 && e[3] < BH) {
              ctx.fillStyle = '#ff5a4d';
              ctx.fillRect(x + 3 + e[2] / BW * (bw - 6), y + 2 + e[3] / BH * (bh - 4), 2, 2);
            }
          }
          for (const u of (G.p.un || [])) {
            ctx.fillStyle = '#5ff0e0';
            ctx.fillRect(x + 3 + u[2] / BW * (bw - 6), y + 2 + u[3] / BH * (bh - 4), 2, 2);
          }
        }
        // 카메라 뷰포트 프레임
        if (G.cam) {
          ctx.strokeStyle = 'rgba(255,255,255,0.85)'; ctx.lineWidth = 1;
          const vx = x + 3 + (G.cam.x - G.cam.hw) / BW * (bw - 6);
          const vy = y + 2 + (G.cam.y - G.cam.hh) / BH * (bh - 4);
          const vw = (G.cam.hw * 2) / BW * (bw - 6), vh = (G.cam.hh * 2) / BH * (bh - 4);
          ctx.strokeRect(vx, vy, Math.min(vw, bw - 6), Math.min(vh, bh - 4));
        }
      } else {
        // 다른 기지(친구 자리) — 흐릿한 실루엣
        ctx.fillStyle = 'rgba(90,74,160,0.5)';
        ctx.fillRect(x + 6, y + 6, bw - 12, bh - 12);
      }
      ctx.fillStyle = mine ? '#ffe27a' : 'rgba(200,190,255,0.75)';
      ctx.font = 'bold 9px sans-serif';
      ctx.fillText((mine ? '★' : '') + b, x + 3, y + 11);
    }
    // 우상단: 유닛 선택 · 업글 구역
    const sx = bx0 + 2 * (bw + gap) + 4, sy = by0, sw = W - sx - 6, sh = 74;
    ctx.fillStyle = 'rgba(40,86,120,0.42)';
    ctx.fillRect(sx, sy, sw, sh);
    ctx.strokeStyle = 'rgba(120,214,255,0.75)'; ctx.lineWidth = 1;
    ctx.strokeRect(sx + 0.5, sy + 0.5, sw - 1, sh - 1);
    ctx.fillStyle = '#bfe9ff'; ctx.font = 'bold 9px sans-serif';
    ctx.fillText('유닛 선택', sx + 5, sy + 13);
    ctx.fillStyle = '#d8c8ff';
    ctx.fillText('업그레이드', sx + 5, sy + 39);
    // 작은 유닛 점 6개 (상점 진열 실루엣)
    for (let i = 0; i < 6; i++) {
      ctx.fillStyle = i < 3 ? 'rgba(120,220,255,0.8)' : 'rgba(190,160,255,0.8)';
      ctx.fillRect(sx + 5 + (i % 3) * 11, sy + 17 + Math.floor(i / 3) * 9, 7, 5);
      ctx.fillRect(sx + 5 + i * 13, sy + 44, 8, 5);
    }
    // 하단 표시 — 내 기지 번호 & Level
    ctx.fillStyle = 'rgba(220,230,255,0.85)'; ctx.font = 'bold 10px sans-serif';
    ctx.fillText('내 기지 ' + (G && G.base ? G.base : 1) + ' / 6', 8, H - 8);
    ctx.fillStyle = '#ffe27a';
    ctx.fillText('Level ' + (G && G.p ? G.p.lv : 1), W - 62, H - 8);
  }

  return {
    TILE, BW, BH, ALLY, ALLY_ORDER, ENEMY, TIER_LEVEL, MINI,
    preload, ready, ok, drawSpr, flipFor, faceOf,
    setLayout, terrainCanvas, isPlaceable, isWalk, coreRect, grid: () => grid,
    drawMinimap, hash,
  };
})();
