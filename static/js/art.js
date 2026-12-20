/* =========================================================================
   art.js — 🛡️ 골라서 개인입구막기 · 원작 언덕 지형(흙 언덕 + 바위 절벽 + 보라 우주 플랫폼) · 스프라이트
   - 리마스터(SCR) 고화질 유닛·건물 스프라이트(static/sprites/*.png) + 다프레임 시트
   - 지형(32×24): '#' 우주 · 'G' 흙 언덕 · 'R' 바위 절벽 · 'P' 보라 우주 플랫폼 · 'C' 본부(코어)
   - 캔버스 기반 미니맵 (2×3 = 6개 독립 기지 + 우상단 유닛 선택·업글 구역)
   ========================================================================= */
'use strict';

const ART = (() => {
  const TILE = 32;
  const BW = 32, BH = 24;
  const SUMMON_R = 2.2;

  // ---- 유닛 · 건물 표시 메타 (서버 sim.py 와 동일 키) -------------------
  // rad = 서버 sim.py 의 충돌 반지름(타일)과 동일 — 배치 가능 판정·고스트 미리보기용
  const ALLY = {
    marine:       { n: '마린',        cost: 1, tier: 1, spr: 'marine',        sc: 0.95, bld: 0, rad: 0.30 },
    zealot:       { n: '질럿',        cost: 1, tier: 1, spr: 'zealot',        sc: 1.05, bld: 0, rad: 0.34 },
    firebat:      { n: '파이어뱃',    cost: 2, tier: 1, spr: 'firebat',       sc: 1.00, bld: 0, rad: 0.32 },
    hydralisk:    { n: '히드라',      cost: 2, tier: 1, spr: 'hydralisk',     sc: 1.05, bld: 0, rad: 0.34 },
    vulture:      { n: '벌쳐',        cost: 2, tier: 1, spr: 'vulture',       sc: 1.05, bld: 0, rad: 0.36 },
    pylon:        { n: '수정 파일런', cost: 2, tier: 1, spr: 'bld_pylon',     sc: 2.30, bld: 1, rad: 0.46 },
    dragoon:      { n: '드라군',      cost: 3, tier: 2, spr: 'dragoon',       sc: 1.10, bld: 0, rad: 0.36 },
    goliath:      { n: '골리앗',      cost: 3, tier: 2, spr: 'goliath',       sc: 1.15, bld: 0, rad: 0.38 },
    medic:        { n: '메딕',        cost: 2, tier: 2, spr: 'medic',         sc: 1.00, bld: 0, rad: 0.30 },
    hightemplar:  { n: '하이 템플러', cost: 4, tier: 2, spr: 'hightemplar',   sc: 1.05, bld: 0, rad: 0.32 },
    lurker:       { n: '러커',        cost: 4, tier: 2, spr: 'lurker',        sc: 1.15, bld: 0, rad: 0.38 },
    reaver:       { n: '리버',        cost: 4, tier: 2, spr: 'reaver',        sc: 1.20, bld: 0, rad: 0.42 },
    tank:         { n: '시즈 탱크',   cost: 5, tier: 2, spr: 'siegetank',     sc: 1.25, bld: 0, rad: 0.42 },
    ghost:        { n: '고스트',      cost: 4, tier: 2, spr: 'ghost',         sc: 1.05, bld: 0, rad: 0.30 },
    bunker:       { n: '벙커',        cost: 3, tier: 2, spr: 'bld_armory',    sc: 2.10, bld: 1, rad: 0.46 },
    archon:       { n: '아콘',        cost: 6, tier: 3, spr: 'archon',        sc: 1.20, bld: 0, rad: 0.40 },
    darktemplar:  { n: '다크 템플러', cost: 5, tier: 3, spr: 'darktemplar',   sc: 1.05, bld: 0, rad: 0.32 },
    ultralisk:    { n: '울트라리스크',cost: 6, tier: 3, spr: 'ultralisk',     sc: 1.20, bld: 0, rad: 0.46 },
    mutalisk:     { n: '뮤탈리스크',  cost: 6, tier: 3, spr: 'mutalisk',      sc: 1.05, bld: 0, rad: 0.34 },
    guardian:     { n: '가디언',      cost: 7, tier: 3, spr: 'guardian',      sc: 1.20, bld: 0, rad: 0.42 },
    kerrigan:     { n: '사라 케리건', cost: 7, tier: 3, spr: 'kerrigan',      sc: 1.15, bld: 0, rad: 0.36 },
    rayner:       { n: '짐 레이너',   cost: 8, tier: 3, spr: 'rayner',        sc: 1.20, bld: 0, rad: 0.34 },
    battlecruiser:{ n: '배틀크루저',  cost: 9, tier: 3, spr: 'battlecruiser', sc: 1.30, bld: 0, rad: 0.48 },
  };
  const ALLY_ORDER = ['marine', 'zealot', 'firebat', 'hydralisk', 'vulture', 'pylon',
    'dragoon', 'goliath', 'medic', 'hightemplar', 'lurker', 'reaver', 'tank', 'ghost', 'bunker',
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
    'hydralisk', 'lurker', 'mutalisk', 'guardian', 'ultralisk', 'torrasque', 'zergling', 'scourge', 'medic',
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
      ctx.fillStyle = flip === null ? '#8fd' : '#9cf';
      ctx.beginPath(); ctx.arc(cx, cy, Math.min(w, h) * 0.3, 0, 6.283); ctx.fill();
      return;
    }
    const pw = im.naturalWidth, ph = im.naturalHeight;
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
  function chAt(x, y) { return (x < 0 || y < 0 || x >= BW || y >= BH) ? '#' : grid[y][x]; }

  function buildTerrain() {
    const c = document.createElement('canvas');
    c.width = BW * TILE; c.height = BH * TILE;
    const g = c.getContext('2d');
    const ch = chAt;
    const rnd = hash;

    // 0) 우주 바탕 — 검은 남색 + 별 + 옅은 성운
    const bg = g.createLinearGradient(0, 0, c.width, c.height);
    bg.addColorStop(0, '#04060e'); bg.addColorStop(0.5, '#070a18'); bg.addColorStop(1, '#050712');
    g.fillStyle = bg; g.fillRect(0, 0, c.width, c.height);
    for (let i = 0; i < 20; i++) {
      const nx = rnd(i, 3) * c.width, ny = rnd(i, 11) * c.height, nr = 60 + rnd(i, 23) * 150;
      const gr = g.createRadialGradient(nx, ny, 0, nx, ny, nr);
      const hue = rnd(i, 41) > 0.5 ? '80,70,170' : '40,70,140';
      gr.addColorStop(0, 'rgba(' + hue + ',0.10)'); gr.addColorStop(1, 'rgba(' + hue + ',0)');
      g.fillStyle = gr; g.fillRect(nx - nr, ny - nr, nr * 2, nr * 2);
    }
    for (let i = 0; i < 640; i++) {
      const sxp = rnd(i, 7) * c.width, syp = rnd(i, 13) * c.height;
      const a = 0.22 + rnd(i, 29) * 0.66;
      g.fillStyle = 'rgba(200,212,255,' + a.toFixed(2) + ')';
      const big = rnd(i, 31) > 0.86;
      g.fillRect(sxp, syp, big ? 2 : 1, big ? 2 : 1);
    }

    // 1) 흙 언덕 'G' — 거친 갈색 흙 (원작 스샷의 언덕 바닥)
    const drawDirt = (x, y, px, py) => {
      const r = rnd(x, y), r2 = rnd(x + 7, y + 3);
      const b0 = 96 + Math.round(r * 18), g0 = 76 + Math.round(r * 14), r0 = 54 + Math.round(r * 12);
      g.fillStyle = 'rgb(' + b0 + ',' + g0 + ',' + r0 + ')';
      g.fillRect(px, py, TILE, TILE);
      // 밝고 어두운 얼룩
      for (let k = 0; k < 5; k++) {
        const ox = rnd(x * 7 + k, y * 3 + 1) * TILE, oy = rnd(x * 5 + 2, y * 9 + k) * TILE;
        const rr = 3 + rnd(x + k, y + k * 3) * 6;
        g.fillStyle = (k % 2 === 0) ? 'rgba(126,98,66,0.34)' : 'rgba(62,44,26,0.32)';
        g.beginPath(); g.ellipse(px + ox, py + oy, rr, rr * 0.62, r * 3.1 + k, 0, 6.283); g.fill();
      }
      // 잔돌·모래
      for (let k = 0; k < 7; k++) {
        const ox = rnd(x * 11 + k, y * 13 + 5) * TILE, oy = rnd(x * 17 + 3, y * 19 + k) * TILE;
        g.fillStyle = (k % 3 === 0) ? 'rgba(158,132,98,0.55)' : 'rgba(48,34,20,0.55)';
        g.fillRect(px + ox, py + oy, 1 + (k % 3), 1 + ((k + 1) % 2));
      }
      if (r2 > 0.72) { // 작은 돌멩이
        const ox = 6 + rnd(x * 3 + 5, y * 5 + 9) * 18, oy = 6 + rnd(x * 9 + 2, y * 7 + 4) * 18;
        const gr = g.createRadialGradient(px + ox - 1.5, py + oy - 1.5, 0.5, px + ox, py + oy, 4.6);
        gr.addColorStop(0, '#a99a84'); gr.addColorStop(0.6, '#6c5f4d'); gr.addColorStop(1, 'rgba(40,30,20,0.15)');
        g.fillStyle = gr;
        g.beginPath(); g.ellipse(px + ox, py + oy, 3.6 + rnd(x, y + 5) * 2, 2.4 + rnd(x + 2, y) * 1.6, r * 3, 0, 6.283); g.fill();
      }
    };

    // 2) 보라 우주 플랫폼 'P' / 'C' — 메탈릭 퍼플 패널 (대각선 패턴 + 리벳)
    const drawPlat = (x, y, px, py) => {
      const r = rnd(x, y);
      const sh = 0.86 + r * 0.22;
      g.fillStyle = 'rgb(' + Math.round(86 * sh) + ',' + Math.round(72 * sh) + ',' + Math.round(118 * sh) + ')';
      g.fillRect(px, py, TILE, TILE);
      // 타일 안쪽 판넬 (살짝 어두운 테두리)
      g.fillStyle = 'rgba(42,34,72,0.55)';
      g.fillRect(px, py, TILE, 2); g.fillRect(px, py, 2, TILE);
      g.fillStyle = 'rgba(176,156,236,0.24)';
      g.fillRect(px + 2, py + 2, TILE - 4, 1.5); g.fillRect(px + 2, py + 2, 1.5, TILE - 4);
      // 대각선 브이(V) 패턴 — 원작 우주 플랫폼 타일 감성
      g.strokeStyle = 'rgba(158,138,222,0.34)'; g.lineWidth = 1.6;
      g.beginPath();
      g.moveTo(px + 3, py + TILE - 3); g.lineTo(px + TILE / 2, py + TILE * 0.34); g.lineTo(px + TILE - 3, py + TILE - 3);
      g.stroke();
      g.strokeStyle = 'rgba(34,26,62,0.55)'; g.lineWidth = 1.4;
      g.beginPath();
      g.moveTo(px + 3, py + TILE * 0.68); g.lineTo(px + TILE / 2, py + TILE - 2); g.lineTo(px + TILE - 3, py + TILE * 0.68);
      g.stroke();
      // 리벳
      g.fillStyle = 'rgba(196,178,248,0.42)';
      g.fillRect(px + 5, py + 5, 2, 2); g.fillRect(px + TILE - 7, py + 5, 2, 2);
      g.fillRect(px + 5, py + TILE - 7, 2, 2); g.fillRect(px + TILE - 7, py + TILE - 7, 2, 2);
    };

    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        const t = grid[y][x];
        const px = x * TILE, py = y * TILE;
        if (t === 'G') drawDirt(x, y, px, py);
        else if (t === 'P' || t === 'C') drawPlat(x, y, px, py);
      }
    }

    // 3) 바위 절벽 'R' — 거친 회갈색 암반 (원작 스샷의 바위 언덕 질감)
    //   (a) 암반 바탕 + 얼룩
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        if (grid[y][x] !== 'R') continue;
        const px = x * TILE, py = y * TILE;
        g.fillStyle = '#3b352d';
        g.fillRect(px, py, TILE, TILE);
        for (let k = 0; k < 6; k++) {
          const ox = rnd(x * 7 + k, y * 5 + 3) * TILE, oy = rnd(x * 3 + k, y * 11 + 7) * TILE;
          g.fillStyle = (k % 2 === 0) ? 'rgba(104,94,80,0.42)' : 'rgba(34,30,24,0.42)';
          g.beginPath(); g.ellipse(px + ox, py + oy, 4 + rnd(x + k, y * 3) * 8, 2.5 + rnd(x * 2, y + k) * 5, rnd(x, y + k) * 3.14, 0, 6.283); g.fill();
        }
      }
    }
    //   (b) 바위 덩어리 — 타일 경계를 넘나들며 겹쳐 자연스러운 암반 덩어리를 이룬다
    const rockLight = (tx, ty) => {
      let l = 1.0;
      if (ch(tx, ty - 1) !== 'R') l += 0.10;            // 북쪽 가장자리 = 빛을 받음
      if (ch(tx, ty + 1) !== 'R') l -= 0.14;            // 남쪽 가장자리 = 그늘
      if (ch(tx - 1, ty) !== 'R') l += 0.04;
      if (ch(tx + 1, ty) !== 'R') l -= 0.05;
      return l;
    };
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        if (grid[y][x] !== 'R') continue;
        const px = x * TILE, py = y * TILE;
        const L = rockLight(x, y);
        const nb = 2 + (rnd(x, y + 17) > 0.55 ? 1 : 0);
        for (let k = 0; k < nb; k++) {
          // 타일 밖으로 살짝 삐져나오는 각진 바위 덩어리 (원작 스샷의 거친 암반)
          const ox = -4 + rnd(x * 3 + k * 7, y * 7 + 1) * (TILE + 8);
          const oy = -4 + rnd(x * 5 + k * 3, y * 11 + 2) * (TILE + 8);
          const rr = 10 + rnd(x + k, y + k * 3) * 9;
          const cxp = px + ox, cyp = py + oy;
          const seed = x * 37 + y * 53 + k * 11;
          const nv = 6 + (rnd(seed, 3) > 0.5 ? 1 : 0);
          const pts = [];
          for (let v = 0; v < nv; v++) {
            const a = v * 2 * Math.PI / nv + rnd(seed, v + 1) * 0.55;
            const rd = rr * (0.68 + rnd(seed + 5, v + 9) * 0.42);
            pts.push([cxp + Math.cos(a) * rd, cyp + Math.sin(a) * rd * 0.82]);
          }
          // 암반 c01 — 위·왼쪽에서 빛을 받는 회갈색 (원작 스샷 톤)
          const c0 = Math.round(150 * L), c1 = Math.round(104 * L), c2 = Math.round(74 * L);
          const gr = g.createLinearGradient(cxp - rr * 0.7, cyp - rr * 0.8, cxp + rr * 0.6, cyp + rr * 0.9);
          gr.addColorStop(0, 'rgb(' + (c0 + 8) + ',' + (c0 - 4) + ',' + (c0 - 18) + ')');
          gr.addColorStop(0.45, 'rgb(' + c1 + ',' + (c1 - 8) + ',' + (c1 - 19) + ')');
          gr.addColorStop(1, 'rgb(' + c2 + ',' + (c2 - 7) + ',' + (c2 - 14) + ')');
          g.fillStyle = gr;
          g.beginPath();
          g.moveTo(pts[0][0], pts[0][1]);
          for (let v = 1; v < pts.length; v++) g.lineTo(pts[v][0], pts[v][1]);
          g.closePath(); g.fill();
          // 아래·오르쪽 — 그림자 조각
          g.fillStyle = 'rgba(24,20,15,0.30)';
          g.beginPath();
          g.moveTo(pts[0][0], pts[0][1]);
          for (let v = 0; v < 3; v++) g.lineTo(pts[v][0], pts[v][1]);
          g.lineTo(cxp, cyp); g.closePath(); g.fill();
          // 밝은 윗면 하이라이트 (작은 각진 면)
          g.fillStyle = 'rgba(214,200,174,' + (0.16 * L) + ')';
          g.beginPath();
          g.moveTo(cxp - rr * 0.42, cyp - rr * 0.30);
          g.lineTo(cxp + rr * 0.10, cyp - rr * 0.52);
          g.lineTo(cxp + rr * 0.32, cyp - rr * 0.18);
          g.lineTo(cxp - rr * 0.18, cyp - rr * 0.04);
          g.closePath(); g.fill();
          // 바위 테두리 음영
          g.strokeStyle = 'rgba(26,22,17,0.62)'; g.lineWidth = 1.3;
          g.beginPath();
          g.moveTo(pts[0][0], pts[0][1]);
          for (let v = 1; v < pts.length; v++) g.lineTo(pts[v][0], pts[v][1]);
          g.closePath(); g.stroke();
        }
      }
    }
    //   (c) 암반 틈새 어두운 균열 몇 가닥
    for (let i = 0; i < 26; i++) {
      const cx = rnd(i, 91) * c.width, cy = rnd(i, 57) * c.height;
      if (ch(Math.floor(cx / TILE), Math.floor(cy / TILE)) !== 'R') continue;
      g.strokeStyle = 'rgba(22,19,14,0.42)'; g.lineWidth = 1.6;
      g.beginPath(); g.moveTo(cx, cy);
      let lx = cx, ly = cy;
      for (let j = 0; j < 3; j++) { lx += (rnd(i + j, 33) - 0.5) * 26; ly += (rnd(i + j, 47) - 0.5) * 20; g.lineTo(lx, ly); }
      g.stroke();
    }
    // 절벽 테두리 — 아래가 통행 가능이면 낭떠러지 면 + 그림자, 위가 통행 가능이면 밝은 윗선
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        if (grid[y][x] !== 'R') continue;
        const px = x * TILE, py = y * TILE;
        const below = ch(x, y + 1), above = ch(x, y - 1), left = ch(x - 1, y), right = ch(x + 1, y);
        if (below === 'G' || below === 'P' || below === 'C') {
          const gr = g.createLinearGradient(0, py + TILE - 13, 0, py + TILE);
          gr.addColorStop(0, 'rgba(30,26,20,0)'); gr.addColorStop(0.45, 'rgba(46,40,32,0.92)'); gr.addColorStop(1, 'rgba(18,15,11,1)');
          g.fillStyle = gr; g.fillRect(px, py + TILE - 13, TILE, 13);
          g.strokeStyle = 'rgba(96,86,70,0.55)'; g.lineWidth = 1;
          g.beginPath(); g.moveTo(px, py + TILE - 9); g.lineTo(px + TILE, py + TILE - 9); g.stroke();
          // 절벽 그림자 (아래 통행 타일 위로)
          const sg = g.createLinearGradient(0, py + TILE, 0, py + TILE + 9);
          sg.addColorStop(0, 'rgba(0,0,0,0.42)'); sg.addColorStop(1, 'rgba(0,0,0,0)');
          g.fillStyle = sg; g.fillRect(px, py + TILE, TILE, 9);
        }
        if (above === 'G' || above === 'P' || above === 'C') {
          g.fillStyle = 'rgba(214,204,184,0.30)'; g.fillRect(px, py, TILE, 3);
        }
        if (left === 'G' || left === 'P' || left === 'C') { g.fillStyle = 'rgba(14,12,9,0.30)'; g.fillRect(px, py, 4, TILE); }
        if (right === 'G' || right === 'P' || right === 'C') { g.fillStyle = 'rgba(14,12,9,0.30)'; g.fillRect(px + TILE - 4, py, 4, TILE); }
      }
    }

    // 4) 플랫폼 외곽 — 우주와 맞닿은 가장자리에 밝은 테두리 + 떠 있는 단면(두께)
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        const t = grid[y][x];
        if (t !== 'P' && t !== 'C') continue;
        const px = x * TILE, py = y * TILE;
        const below = ch(x, y + 1), above = ch(x, y - 1), left = ch(x - 1, y), right = ch(x + 1, y);
        if (below === '#') {
          g.fillStyle = 'rgba(206,190,255,0.55)'; g.fillRect(px, py + TILE - 3, TILE, 2.5);
          const gr = g.createLinearGradient(0, py + TILE, 0, py + TILE + 8);
          gr.addColorStop(0, '#7b68bd'); gr.addColorStop(0.5, '#3a3068'); gr.addColorStop(1, '#15112e');
          g.fillStyle = gr; g.fillRect(px, py + TILE, TILE, 8);
          g.strokeStyle = 'rgba(16,12,34,0.8)'; g.lineWidth = 1;
          for (let k = 0; k <= TILE; k += 8) { g.beginPath(); g.moveTo(px + k, py + TILE); g.lineTo(px + k, py + TILE + 8); g.stroke(); }
        }
        if (right === '#') {
          g.fillStyle = 'rgba(206,190,255,0.55)'; g.fillRect(px + TILE - 3, py, 2.5, TILE);
          const gr = g.createLinearGradient(px + TILE, 0, px + TILE + 7, 0);
          gr.addColorStop(0, '#6b5aa8'); gr.addColorStop(0.55, '#332a5e'); gr.addColorStop(1, '#120f28');
          g.fillStyle = gr; g.fillRect(px + TILE, py, 7, TILE);
        }
        if (above === '#') { g.fillStyle = 'rgba(206,190,255,0.45)'; g.fillRect(px, py, TILE, 2.5); }
        if (left === '#') { g.fillStyle = 'rgba(206,190,255,0.45)'; g.fillRect(px, py, 2.5, TILE); }
        // 흙·바위와 맞닿은 안쪽 변 — 살짝 어두운 연결선
        if (below === 'R' || below === 'G') { g.fillStyle = 'rgba(20,16,34,0.35)'; g.fillRect(px, py + TILE - 3, TILE, 3); }
        if (above === 'R' || above === 'G') { g.fillStyle = 'rgba(20,16,34,0.30)'; g.fillRect(px, py, TILE, 3); }
        if (left === 'R' || left === 'G') { g.fillStyle = 'rgba(20,16,34,0.30)'; g.fillRect(px, py, 3, TILE); }
        if (right === 'R' || right === 'G') { g.fillStyle = 'rgba(20,16,34,0.30)'; g.fillRect(px + TILE - 3, py, 3, TILE); }
      }
    }
    // 5) 흙 언덕이 우주와 맞닿은 곳 — 흙 절벽 단면
    for (let y = 0; y < BH; y++) {
      for (let x = 0; x < BW; x++) {
        if (grid[y][x] !== 'G') continue;
        const px = x * TILE, py = y * TILE;
        const below = ch(x, y + 1), right = ch(x + 1, y);
        if (below === '#') {
          const gr = g.createLinearGradient(0, py + TILE, 0, py + TILE + 9);
          gr.addColorStop(0, '#5a4630'); gr.addColorStop(0.5, '#30241a'); gr.addColorStop(1, '#100b08');
          g.fillStyle = gr; g.fillRect(px, py + TILE, TILE, 9);
          g.fillStyle = 'rgba(170,138,96,0.55)'; g.fillRect(px, py + TILE - 2, TILE, 2);
        }
        if (right === '#') {
          const gr = g.createLinearGradient(px + TILE, 0, px + TILE + 8, 0);
          gr.addColorStop(0, '#4c3a28'); gr.addColorStop(1, '#0e0906');
          g.fillStyle = gr; g.fillRect(px + TILE, py, 8, TILE);
          g.fillStyle = 'rgba(170,138,96,0.5)'; g.fillRect(px + TILE - 2, py, 2, TILE);
        }
      }
    }

    terr = c;
  }
  function terrainCanvas() { return terr; }
  function isPlaceable(x, y) { return grid && y >= 0 && y < BH && x >= 0 && x < BW && grid[y][x] === 'P'; }
  function isAllyWalk(x, y) { if (!grid || x < 0 || y < 0 || x >= BW || y >= BH) return false; const c = grid[y][x]; return c === 'G' || c === 'P'; }
  function isWalk(x, y) { if (!grid || x < 0 || y < 0 || x >= BW || y >= BH) return false; const c = grid[y][x]; return c === 'G' || c === 'P' || c === 'C'; }
  function isAllyWalkAt(tx, ty) { return isAllyWalk(Math.floor(tx), Math.floor(ty)); }
  function coreRect() {
    let x0 = 99, y0 = 99, x1 = -1, y1 = -1;
    if (grid) for (let y = 0; y < BH; y++) for (let x = 0; x < BW; x++) if (grid[y][x] === 'C') {
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
    }
    if (x1 < 0) return { x: 14, y: 20.5, w: 4, h: 3 };
    return { x: (x0 + x1 + 1) / 2, y: (y0 + y1 + 1) / 2, w: x1 - x0 + 1, h: y1 - y0 + 1 };
  }

  // ---- 미니맵 (2×3 독립 기지 6개 + 우상단 유닛 선택·업글 구역) -----------
  const MINI = { w: 256, h: 192 };
  const MINI_COL = { G: '#6c5438', R: '#7d766a', P: '#7c66bb', C: '#5fe0ff', '#': '#0a0d1c' };
  function drawMiniLayout(ctx, x, y, bw, bh, detailed) {
    if (detailed && grid) {
      const cw = (bw - 4) / BW, chh = (bh - 4) / BH;
      for (let ty = 0; ty < BH; ty++) {
        for (let tx = 0; tx < BW; tx++) {
          const t = grid[ty][tx];
          if (t === '#') continue;
          ctx.fillStyle = MINI_COL[t] || '#444';
          ctx.fillRect(x + 2 + tx * cw, y + 2 + ty * chh, Math.ceil(cw), Math.ceil(chh));
        }
      }
    } else {
      // 다른 기지 실루엣 — 위·왼쪽 흙 / 가운데 바위 / 오른·아래 L 플랫폼
      ctx.fillStyle = 'rgba(108,84,56,0.55)'; ctx.fillRect(x + 2, y + 2, bw - 4, bh * 0.34);
      ctx.fillRect(x + 2, y + 2, bw * 0.36, bh * 0.66);
      ctx.fillStyle = 'rgba(125,118,106,0.5)'; ctx.fillRect(x + bw * 0.36, y + bh * 0.30, bw * 0.34, bh * 0.40);
      ctx.fillStyle = 'rgba(124,102,187,0.55)';
      ctx.fillRect(x + bw * 0.72, y + bh * 0.30, bw * 0.26, bh * 0.68);
      ctx.fillRect(x + bw * 0.36, y + bh * 0.72, bw * 0.62, bh * 0.26);
    }
  }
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
      ctx.fillStyle = mine ? 'rgba(34,30,70,0.9)' : 'rgba(30,26,58,0.7)';
      ctx.fillRect(x, y, bw, bh);
      drawMiniLayout(ctx, x, y, bw, bh, mine);
      ctx.strokeStyle = mine ? '#ffe27a' : 'rgba(140,124,220,0.45)';
      ctx.lineWidth = mine ? 2 : 1;
      ctx.strokeRect(x + 0.5, y + 0.5, bw - 1, bh - 1);
      if (mine && G.p) {
        for (const e of (G.p.en || [])) {
          if (e[2] >= 0 && e[2] < BW && e[3] >= 0 && e[3] < BH) {
            ctx.fillStyle = '#ff5a4d';
            ctx.fillRect(x + 2 + e[2] / BW * (bw - 4) - 1, y + 2 + e[3] / BH * (bh - 4) - 1, 2.4, 2.4);
          }
        }
        for (const u of (G.p.un || [])) {
          ctx.fillStyle = u[11] ? '#ffe27a' : '#5ff0e0';
          ctx.fillRect(x + 2 + u[2] / BW * (bw - 4) - 1, y + 2 + u[3] / BH * (bh - 4) - 1, 2.4, 2.4);
        }
        if (G.cam) {
          ctx.strokeStyle = 'rgba(255,255,255,0.85)'; ctx.lineWidth = 1;
          const vx = x + 2 + (G.cam.x - G.cam.hw) / BW * (bw - 4);
          const vy = y + 2 + (G.cam.y - G.cam.hh) / BH * (bh - 4);
          const vw = (G.cam.hw * 2) / BW * (bw - 4), vh = (G.cam.hh * 2) / BH * (bh - 4);
          ctx.strokeRect(vx, vy, Math.min(vw, bw - 4), Math.min(vh, bh - 4));
        }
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
    TILE, BW, BH, ALLY, ALLY_ORDER, ENEMY, TIER_LEVEL, MINI, SUMMON_R,
    preload, ready, ok, drawSpr, flipFor, faceOf,
    setLayout, terrainCanvas, isPlaceable, isAllyWalk, isWalk, isAllyWalkAt, coreRect, grid: () => grid,
    drawMinimap, hash,
  };
})();
