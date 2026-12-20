/* =========================================================================
   render.js — 🛡️ 골라서 개인입구막기 · 캔버스 렌더러 (자유 연속 좌표)
   - 카메라(타일 단위 중심 cam.x/cam.y, 줌 cam.z = 타일당 px) · fitBase
   - 지형(흙 언덕·바위 절벽·보라 우주 플랫폼) · 소환 지점 · 본부 · 유닛(연속 좌표)
   - 스톰(푸른 번개) · 메딕 치료 빔 · 홀드 표시 · 에너지 바 · 이펙트
   - 미니맵 캔버스 (2×3 기지 + 우상단 유닛 선택·업글 구역)
   ========================================================================= */
'use strict';

const Renderer = (() => {
  let cv = null, ctx = null;
  let W = 800, H = 600, dpr = 1;
  const cam = { x: 16, y: 12, z: 30 };
  let fitZ = 30;
  let mini = null, mctx = null;
  const TILE = 32;
  let lastMini = 0;

  const DUR = { sh: 0.42, boom: 0.35, sboom: 0.55, die: 0.55, adie: 0.6, place: 0.6, move: 0.45, boss: 1.5, wave: 1.2, clear: 1.4, psionic: 3.2, win: 3, lose: 3, sys: 1.2, restore: 1, sell: 0.8, heal: 0.32, hold: 0.7, siege: 0.8 };

  function init(canvasEl, miniEl) {
    cv = canvasEl;
    ctx = cv.getContext('2d');
    mini = miniEl || document.getElementById('minimap');
    if (mini) mctx = mini.getContext('2d');
    resize();
  }
  function resize() {
    if (!cv) return;
    const r = cv.getBoundingClientRect();
    W = Math.max(200, Math.round(r.width || 800));
    H = Math.max(160, Math.round(r.height || 600));
    dpr = Math.min(2, window.devicePixelRatio || 1);
    if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) {
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    }
    const padB = W < 800 ? 24 : 22;
    fitZ = Math.min(W / (ART.BW + 1.0), Math.max(120, H - padB) / (ART.BH + 0.2));
    if (!cam._userZoom) { cam.z = fitZ; cam.x = ART.BW / 2; cam.y = ART.BH / 2 + 0.45; }
    clampCam();
  }
  function fitBase() {
    cam.x = ART.BW / 2; cam.y = ART.BH / 2 + 0.45;
    cam._userZoom = false; cam.z = fitZ; clampCam();
  }
  function clampCam() {
    const hw = W / 2 / cam.z, hh = H / 2 / cam.z;
    if (hw >= ART.BW / 2 + 1) cam.x = ART.BW / 2;
    else cam.x = Math.max(hw - 0.5, Math.min(ART.BW - hw + 0.5, cam.x));
    if (hh >= ART.BH / 2 + 1) cam.y = ART.BH / 2;
    else cam.y = Math.max(hh - 0.5, Math.min(ART.BH - hh + 0.5, cam.y));
  }
  function zoomAt(px, py, factor) {
    const before = toTilePx(px, py);
    cam.z = Math.max(fitZ * 0.7, Math.min(72, cam.z * factor));
    cam._userZoom = true;
    const after = toTilePx(px, py);
    cam.x += before.tx - after.tx;
    cam.y += before.ty - after.ty;
    clampCam();
  }
  function toTilePx(px, py) {
    return { tx: (px - W / 2) / cam.z + cam.x, ty: (py - H / 2) / cam.z + cam.y, px, py };
  }
  function centerOn(tx, ty, z) {
    cam.x = tx; cam.y = ty;
    if (z) { cam.z = Math.max(fitZ * 0.7, Math.min(72, z)); cam._userZoom = true; }
    clampCam();
  }
  function panTiles(dx, dy) { cam.x += dx; cam.y += dy; clampCam(); }
  /** 레이아웃 좌표(px) → 월드(타일 실수) */
  function layoutToTile(lx, ly) {
    const p = toTilePx(lx, ly);
    return { tx: p.tx, ty: p.ty, gx: Math.floor(p.tx), gy: Math.floor(p.ty) };
  }
  /** 클라이언트(화면) 좌표 → 월드(타일 실수) (View 회전 반영) */
  function clientToTile(cx, cy) {
    if (!cv) return { tx: 0, ty: 0, gx: -1, gy: -1 };
    const p = View.canvasPoint(cv, cx, cy);
    return layoutToTile(p.x, p.y);
  }
  const sX = (tx) => (tx - cam.x) * cam.z + W / 2;
  const sY = (ty) => (ty - cam.y) * cam.z + H / 2;
  function state() { return { x: cam.x, y: cam.y, z: cam.z, fitZ, W, H, vw: W / cam.z, vh: H / cam.z }; }

  // -----------------------------------------------------------------------
  function draw(G, now) {
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#05070f';
    ctx.fillRect(0, 0, W, H);
    const terr = ART.terrainCanvas();
    if (!terr) return;
    const ox = sX(0), oy = sY(0);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(terr, 0, 0, ART.BW * TILE, ART.BH * TILE, ox, oy, ART.BW * cam.z, ART.BH * cam.z);

    const p = G.p || {};
    const units = p.un || [];
    const enemies = p.en || [];

    // ---- 소환 지점 (내 플랫폼) 표시
    if (p.sx != null) {
      const sx = sX(p.sx), sy = sY(p.sy), rr = ART.SUMMON_R * cam.z;
      const pulse = 0.5 + 0.5 * Math.sin(now / 420);
      ctx.save();
      ctx.strokeStyle = 'rgba(140,235,255,' + (0.38 + 0.25 * pulse) + ')';
      ctx.lineWidth = Math.max(1.2, cam.z * 0.045);
      ctx.setLineDash([Math.max(4, cam.z * 0.22), Math.max(3, cam.z * 0.16)]);
      ctx.beginPath(); ctx.ellipse(sx, sy, rr, rr * 0.82, 0, 0, 6.283); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = 'rgba(110,220,255,' + (0.05 + 0.05 * pulse) + ')';
      ctx.beginPath(); ctx.ellipse(sx, sy, rr, rr * 0.82, 0, 0, 6.283); ctx.fill();
      ctx.fillStyle = 'rgba(170,240,255,0.78)';
      ctx.font = 'bold ' + Math.max(8, Math.round(cam.z * 0.28)) + 'px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('소환', sx, sy - rr * 0.82 - cam.z * 0.12);
      ctx.textAlign = 'left';
      ctx.restore();
    }

    // ---- 본부(코어) 건물 — 플랫폼 왼쪽 끝
    const cr = ART.coreRect();
    const cxp = sX(cr.x), cyp = sY(cr.y);
    const csize = cam.z * (cr.w * 1.22);
    ctx.save();
    ctx.fillStyle = 'rgba(0,0,0,0.36)';
    ctx.beginPath(); ctx.ellipse(cxp, cyp + cr.h * cam.z * 0.30, csize * 0.46, csize * 0.20, 0, 0, 6.283); ctx.fill();
    ctx.restore();
    ART.drawSpr(ctx, 'bld_armory', cxp, cyp - cam.z * 0.18, csize, csize, false, now / 1000, false);
    if (p.mhp) {
      const bw = cam.z * 4.2, bh = Math.max(4, cam.z * 0.16);
      const bx = cxp - bw / 2, by = cyp - cr.h * cam.z * 0.50 - cam.z * 0.55;
      ctx.fillStyle = 'rgba(0,0,0,0.65)'; ctx.fillRect(bx - 1, by - 1, bw + 2, bh + 2);
      const r = Math.max(0, Math.min(1, p.hp / p.mhp));
      ctx.fillStyle = r > 0.5 ? '#4dd8ff' : (r > 0.25 ? '#ffcc4d' : '#ff5a5a');
      ctx.fillRect(bx, by, bw * r, bh);
      ctx.fillStyle = '#dff4ff';
      ctx.font = 'bold ' + Math.max(9, Math.round(cam.z * 0.30)) + 'px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('본부 ' + p.hp + '/' + p.mhp, cxp, by - 4);
      ctx.textAlign = 'left';
    }

    // ---- 선택 유닛 표시용 셋
    const selSet = {};
    for (const id of (G.sel || [])) selSet[id] = 1;

    // ---- 스톰 (사이오닉 폭풍) 바닥 빛무리 — 유닛 아래 레이어
    if (p.stm) {
      for (const s of p.stm) drawStormGround(sX(s[0]), sY(s[1]), s[2] * cam.z, Math.max(0, Math.min(1, s[3] / 0.5)), now, s[0]);
    }

    // ---- 적 (y 순 정렬)
    const enSorted = enemies.slice().sort((a, b) => a[3] - b[3]);
    for (const e of enSorted) {
      const M = ART.ENEMY[e[1]] || { spr: e[1], sc: 1 };
      const ex = sX(e[2]), ey = sY(e[3]);
      const size = cam.z * 1.55 * M.sc * (M.boss ? 1.12 : 1);
      ctx.fillStyle = 'rgba(0,0,0,0.34)';
      ctx.beginPath(); ctx.ellipse(ex, ey + size * 0.30, size * 0.26, size * 0.11, 0, 0, 6.283); ctx.fill();
      const faceRight = (e[8] || -1) > 0;
      const flip = ART.flipFor(M.spr, faceRight);
      ART.drawSpr(ctx, M.spr, ex, ey, size, size, flip, now / 1000, !!M.anim);
      const hpR = Math.max(0, e[4] / e[5]);
      if (hpR < 1 || M.boss || e[6] > 0) {
        const bw = cam.z * (M.boss ? 1.8 : 0.62), bh = Math.max(2.5, cam.z * (M.boss ? 0.13 : 0.075));
        const bx = ex - bw / 2, by = ey - size * 0.42;
        ctx.fillStyle = 'rgba(0,0,0,0.7)'; ctx.fillRect(bx - 1, by - 1, bw + 2, bh + 2);
        ctx.fillStyle = M.boss ? '#ff8a3d' : '#ff5d5d';
        ctx.fillRect(bx, by, bw * hpR, bh);
        if (e[7] > 0) {
          const shR = Math.max(0, e[6] / e[7]);
          ctx.fillStyle = '#7fd0ff'; ctx.fillRect(bx, by - bh - 1, bw * shR, bh * 0.7);
        }
        if (M.boss) {
          ctx.fillStyle = '#ffd9a0'; ctx.font = 'bold ' + Math.max(10, Math.round(cam.z * 0.34)) + 'px sans-serif';
          ctx.textAlign = 'center'; ctx.fillText(M.n, ex, by - bh - 5); ctx.textAlign = 'left';
        }
      }
    }

    // ---- 아군 (y 순 정렬)
    const unSorted = units.slice().sort((a, b) => a[3] - b[3]);
    for (const u of unSorted) {
      const A = ART.ALLY[u[1]] || { spr: u[1], sc: 1, bld: 0 };
      const ux = sX(u[2]), uy = sY(u[3]);
      const size = cam.z * 1.55 * A.sc * (A.bld ? 0.78 : 1);
      const selected = !!selSet[u[0]];
      const sieged = !!u[13] && u[1] === 'tank';
      // 시즈 모드(공성 모드) — 고정 앵커 발판(4개 아웃리거 + 경고 링)
      if (sieged) {
        const fy = uy + cam.z * 0.42;
        const pulse = 0.5 + 0.5 * Math.sin(now / 180 + u[0] * 1.7);
        ctx.save();
        ctx.fillStyle = 'rgba(255,150,60,0.18)';
        ctx.beginPath(); ctx.ellipse(ux, fy, cam.z * 1.02, cam.z * 0.46, 0, 0, 6.283); ctx.fill();
        ctx.strokeStyle = 'rgba(255,170,70,' + (0.8 + 0.2 * pulse) + ')';
        ctx.lineWidth = Math.max(1.8, cam.z * 0.075);
        ctx.beginPath(); ctx.ellipse(ux, fy, cam.z * 0.98, cam.z * 0.44, 0, 0, 6.283); ctx.stroke();
        for (const [dx, dy] of [[-1, -0.5], [1, -0.5], [-1, 0.5], [1, 0.5]]) {
          const ax = ux + dx * cam.z * 0.90, ay = fy + dy * cam.z * 0.38;
          ctx.fillStyle = '#2a3148';
          ctx.strokeStyle = '#ffb04d';
          ctx.lineWidth = Math.max(1.2, cam.z * 0.05);
          const bw = cam.z * 0.24, bh = cam.z * 0.15;
          ctx.beginPath(); ctx.rect(ax - bw / 2, ay - bh / 2, bw, bh); ctx.fill(); ctx.stroke();
        }
        ctx.setLineDash([Math.max(3, cam.z * 0.18), Math.max(2, cam.z * 0.13)]);
        ctx.strokeStyle = 'rgba(255,225,140,' + (0.65 + 0.30 * pulse) + ')';
        ctx.lineWidth = Math.max(1.4, cam.z * 0.055);
        ctx.beginPath(); ctx.ellipse(ux, fy, cam.z * 0.80, cam.z * 0.35, 0, 0, 6.283); ctx.stroke();
        ctx.setLineDash([]);
        ctx.restore();
      }
      // 발밑 링
      ctx.beginPath();
      ctx.ellipse(ux, uy + cam.z * 0.30, cam.z * 0.36, cam.z * 0.16, 0, 0, 6.283);
      ctx.fillStyle = selected ? 'rgba(255,220,90,0.38)' : 'rgba(60,210,255,0.16)';
      ctx.fill();
      if (selected) {
        ctx.strokeStyle = '#ffe27a'; ctx.lineWidth = Math.max(1.5, cam.z * 0.055);
        ctx.stroke();
      }
      if (G.hoverUnit === u[0]) {
        ctx.strokeStyle = 'rgba(255,255,255,0.85)'; ctx.lineWidth = 1.5; ctx.stroke();
      }
      // 홀드 표시 — 발밑에 금색 다이아몬드
      if (u[11]) {
        const hy = uy + cam.z * 0.30, hr = Math.max(2.6, cam.z * 0.085);
        ctx.fillStyle = '#ffd452';
        ctx.beginPath(); ctx.moveTo(ux, hy - hr); ctx.lineTo(ux + hr, hy); ctx.lineTo(ux, hy + hr); ctx.lineTo(ux - hr, hy); ctx.closePath(); ctx.fill();
        ctx.strokeStyle = 'rgba(60,40,0,0.8)'; ctx.lineWidth = 1; ctx.stroke();
      }
      ctx.fillStyle = 'rgba(0,0,0,0.30)';
      ctx.beginPath(); ctx.ellipse(ux, uy + size * 0.30, size * 0.25, size * 0.10, 0, 0, 6.283); ctx.fill();
      const faceRight = (u[12] || 1) > 0;
      ART.drawSpr(ctx, A.spr, ux, uy, size, size, ART.flipFor(A.spr, faceRight), now / 1000, !A.bld);
      // 시즈 모드 — 길게 연장된 주포 + 포구 불꽃
      if (sieged) {
        const dirX = faceRight ? 1 : -1;
        const bx0 = ux - dirX * cam.z * 0.10, by0 = uy - cam.z * 0.16;
        const bx1 = ux + dirX * cam.z * 0.95, by1 = uy - cam.z * 0.26;
        ctx.save();
        ctx.lineCap = 'round';
        ctx.strokeStyle = '#1b2136'; ctx.lineWidth = Math.max(4, cam.z * 0.16);
        ctx.beginPath(); ctx.moveTo(bx0, by0); ctx.lineTo(bx1, by1); ctx.stroke();
        ctx.strokeStyle = '#9fb2d6'; ctx.lineWidth = Math.max(2, cam.z * 0.075);
        ctx.beginPath(); ctx.moveTo(bx0, by0); ctx.lineTo(bx1, by1); ctx.stroke();
        const fl = 0.5 + 0.5 * Math.sin(now / 90 + u[0]);
        ctx.fillStyle = 'rgba(255,190,80,' + (0.55 + 0.35 * fl) + ')';
        ctx.beginPath(); ctx.arc(bx1, by1, Math.max(2.2, cam.z * 0.095), 0, 6.283); ctx.fill();
        ctx.restore();
        // 스프라이트 위에 앵커 링 외곽선을 살짝 덧그려 고정 상태를 뚜렷하게
        ctx.save();
        ctx.strokeStyle = 'rgba(255,185,90,0.55)';
        ctx.lineWidth = Math.max(1.4, cam.z * 0.055);
        ctx.setLineDash([Math.max(3, cam.z * 0.18), Math.max(2, cam.z * 0.13)]);
        ctx.beginPath(); ctx.ellipse(ux, uy + cam.z * 0.42, cam.z * 0.86, cam.z * 0.38, 0, 0, 6.283); ctx.stroke();
        ctx.setLineDash([]);
        ctx.restore();
      }
      // 체력/보호막 바
      const hpR = Math.max(0, u[4] / u[5]);
      const shR = u[7] > 0 ? Math.max(0, u[6] / u[7]) : 0;
      const bw = Math.max(cam.z * 0.62, 14), bh = Math.max(3, cam.z * 0.085);
      if (hpR < 0.999 || shR > 0 || selected) {
        const bx = ux - bw / 2, by = uy - size * 0.40;
        ctx.fillStyle = 'rgba(0,0,0,0.7)'; ctx.fillRect(bx - 1, by - 1, bw + 2, bh + 2);
        ctx.fillStyle = hpR > 0.5 ? '#57e36a' : (hpR > 0.25 ? '#ffd24d' : '#ff5a5a');
        ctx.fillRect(bx, by, bw * hpR, bh);
        if (shR > 0) { ctx.fillStyle = '#74c6ff'; ctx.fillRect(bx, by - bh - 1, bw * shR, bh * 0.72); }
      }
      // 하이 템플러 에너지 바 (파란색) — 75 이상이면 밝게
      if (u[10] > 0) {
        const enR = Math.max(0, Math.min(1, u[9] / u[10]));
        const bx = ux - bw / 2, by = uy + size * 0.42;
        ctx.fillStyle = 'rgba(0,0,0,0.65)'; ctx.fillRect(bx - 1, by - 1, bw + 2, bh + 1);
        ctx.fillStyle = u[9] >= 75 ? '#6fe0ff' : '#2c6fa8';
        ctx.fillRect(bx, by, bw * enR, Math.max(2.4, bh * 0.72));
        if (u[9] >= 75 && !u[11]) {
          ctx.strokeStyle = 'rgba(140,230,255,0.7)'; ctx.lineWidth = 1;
          ctx.strokeRect(bx - 2, by - 2, bw + 4, bh + 3);
        }
      }
      // 시즈 모드 배지 — 유닛 위 주황 라벨
      if (sieged) {
        ctx.save();
        ctx.font = 'bold ' + Math.max(8, Math.round(cam.z * 0.26)) + 'px sans-serif';
        ctx.textAlign = 'center';
        const ly = uy - size * 0.52 - (hpR < 0.999 || shR > 0 || selected ? bh + 3 : 0);
        ctx.fillStyle = 'rgba(30,14,0,0.75)';
        ctx.fillText('시즈', ux + 1, ly + 1);
        ctx.fillStyle = '#ffcf7a';
        ctx.fillText('시즈', ux, ly);
        ctx.textAlign = 'left';
        ctx.restore();
      }
    }

    // ---- 스톰 번개 — 유닛 위 레이어 (원작 스샷처럼 강렬한 푸른 번개)
    if (p.stm) {
      for (const s of p.stm) drawStormBolts(sX(s[0]), sY(s[1]), s[2] * cam.z, Math.max(0, Math.min(1, s[3] / 0.5)), now, s[0]);
    }

    // ---- 이펙트 (서버 이벤트)
    const evs = G.ev || [];
    for (const ev of evs) drawEvent(ev, now);

    // ---- 배치 대기: 배치 가능 영역(보라색 플랫폼 'P' 타일) 강조 — 거부 시 잠깐 붉게
    if (G.pendingBuild) {
      const grid = ART.grid();
      const pulse = 0.5 + 0.5 * Math.sin(now / 260);
      const denyMs = G.placeDeny ? (Date.now() - G.placeDeny) : 9999;
      const deny = denyMs < 420;
      ctx.save();
      for (let y = 0; y < ART.BH; y++) {
        for (let x = 0; x < ART.BW; x++) {
          if (grid[y][x] !== 'P') continue;
          ctx.fillStyle = deny ? ('rgba(255,90,90,' + (0.22 + 0.14 * pulse) + ')')
            : ('rgba(150,120,255,' + (0.10 + 0.09 * pulse) + ')');
          ctx.fillRect(sX(x), sY(y), cam.z + 0.6, cam.z + 0.6);
        }
      }
      // 배치 가능 구역 외곽선 (P ↔ 비-P 경계)
      ctx.strokeStyle = deny ? 'rgba(255,120,120,0.95)' : ('rgba(196,176,255,' + (0.45 + 0.40 * pulse) + ')');
      ctx.lineWidth = Math.max(1.2, cam.z * 0.05);
      ctx.beginPath();
      for (let y = 0; y < ART.BH; y++) {
        for (let x = 0; x < ART.BW; x++) {
          if (grid[y][x] !== 'P') continue;
          const px = sX(x), py = sY(y), z = cam.z;
          if (x === 0 || grid[y][x - 1] !== 'P') { ctx.moveTo(px, py); ctx.lineTo(px, py + z); }
          if (x === ART.BW - 1 || grid[y][x + 1] !== 'P') { ctx.moveTo(px + z, py); ctx.lineTo(px + z, py + z); }
          if (y === 0 || grid[y - 1][x] !== 'P') { ctx.moveTo(px, py); ctx.lineTo(px + z, py); }
          if (y === ART.BH - 1 || grid[y + 1][x] !== 'P') { ctx.moveTo(px, py + z); ctx.lineTo(px + z, py + z); }
        }
      }
      ctx.stroke();
      ctx.restore();
    }

    // ---- 배치 대기 고스트/링 프리뷰 (PC: 마우스 커서를 따라가는 반투명 미리보기)
    if (G.pendingBuild && G.hover && G.hover.tx != null) {
      const A = ART.ALLY[G.pendingBuild] || { n: G.pendingBuild, spr: G.pendingBuild, sc: 1, bld: 0, rad: 0.32 };
      const gx = G.hover.tx, gy = G.hover.ty;
      let ok = true;
      try { ok = (typeof window.placeCheckAt === 'function') ? window.placeCheckAt(G.pendingBuild, gx, gy).ok : true; } catch (e) { ok = true; }
      const hx = sX(gx), hy = sY(gy);
      const rr = (A.rad || 0.32) * cam.z;
      const size = cam.z * 1.55 * (A.sc || 1) * (A.bld ? 0.78 : 1);
      ctx.save();
      ctx.globalAlpha = 0.58;
      ART.drawSpr(ctx, A.spr, hx, hy, size, size, ART.flipFor(A.spr, true), now / 1000, !A.bld);
      ctx.globalAlpha = 1;
      ctx.strokeStyle = ok ? 'rgba(130,255,185,0.95)' : 'rgba(255,100,100,0.95)';
      ctx.fillStyle = ok ? 'rgba(110,255,170,0.16)' : 'rgba(255,90,90,0.20)';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.055);
      ctx.setLineDash([Math.max(4, cam.z * 0.20), Math.max(3, cam.z * 0.14)]);
      ctx.beginPath(); ctx.arc(hx, hy, rr, 0, 6.283); ctx.fill(); ctx.stroke();
      ctx.setLineDash([]);
      // 발밑 링 (선택 링과 같은 모양) + 배치 이름
      ctx.beginPath(); ctx.ellipse(hx, hy + cam.z * 0.30, cam.z * 0.36, cam.z * 0.16, 0, 0, 6.283); ctx.stroke();
      ctx.font = 'bold ' + Math.max(9, Math.round(cam.z * 0.30)) + 'px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillStyle = ok ? '#9dffc4' : '#ff9d9d';
      ctx.fillText((ok ? '' : '✕ ') + (A.n || ''), hx, hy - size * 0.52);
      ctx.textAlign = 'left';
      ctx.restore();
    }

    // ---- 스톰 시전 조준 미리보기
    if (G.stormMode && G.hover && G.hover.tx != null) {
      const hx = sX(G.hover.tx), hy = sY(G.hover.ty), rr = 2.0 * cam.z;
      ctx.save();
      ctx.strokeStyle = 'rgba(130,210,255,0.9)'; ctx.lineWidth = Math.max(1.5, cam.z * 0.05);
      ctx.setLineDash([6, 4]);
      ctx.beginPath(); ctx.arc(hx, hy, rr, 0, 6.283); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = 'rgba(90,160,255,0.16)';
      ctx.beginPath(); ctx.arc(hx, hy, rr, 0, 6.283); ctx.fill();
      ctx.restore();
    }
    // ---- 호버 유닛 강조 링
    if (G.hover && G.hover.tx != null && !G.stormMode && !G.pendingBuild) {
      const hx = sX(G.hover.tx), hy = sY(G.hover.ty);
      if (G.hoverUnit) {
        ctx.strokeStyle = 'rgba(255,255,255,0.75)'; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(hx, hy, cam.z * 0.48, 0, 6.283); ctx.stroke();
      }
    }
  }

  // ---- 스톰: 강렬한 푸른 번개 (원작 스샷 느낌) — 바닥 빛무리(아래 레이어) + 번개 줄기(위 레이어)
  function drawStormGround(x, y, r, a, now, seed) {
    if (r <= 0) return;
    const pulse = 0.75 + 0.25 * Math.sin(now / 55 + seed * 3.1);
    ctx.save();
    const gr = ctx.createRadialGradient(x, y, r * 0.05, x, y, r);
    gr.addColorStop(0, 'rgba(205,244,255,' + (0.78 * a * pulse) + ')');
    gr.addColorStop(0.42, 'rgba(50,128,255,' + (0.64 * a) + ')');
    gr.addColorStop(0.82, 'rgba(22,60,214,' + (0.40 * a) + ')');
    gr.addColorStop(1, 'rgba(14,26,120,0)');
    ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill();
    ctx.strokeStyle = 'rgba(170,220,255,' + (0.7 * a) + ')';
    ctx.lineWidth = Math.max(1, cam.z * 0.05);
    ctx.beginPath(); ctx.arc(x, y, r * 0.96, 0, 6.283); ctx.stroke();
    ctx.restore();
  }
  function drawStormBolts(x, y, r, a, now, seed) {
    if (r <= 0) return;
    const pulse = 0.72 + 0.28 * Math.sin(now / 45 + seed * 3.1);
    ctx.save();
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    // 번개 줄기 여러 갈래 — 시간에 따라 바짝 요동친다 (원작 스샷의 푸른 섬광)
    const nBolt = 9;
    for (let b = 0; b < nBolt; b++) {
      const t = now / 55 + b * 1.7 + seed * 5;
      const ang = t * 0.9 + b * 2.399;
      const len = r * (0.55 + 0.44 * Math.abs(Math.sin(t * 1.3 + b)));
      const sx0 = x + Math.cos(ang * 1.7) * r * 0.55 * Math.sin(t * 0.7 + b);
      const sy0 = y + Math.sin(ang * 1.3) * r * 0.55 * Math.cos(t * 0.9 + b);
      const ex = x + Math.cos(ang) * len, ey = y + Math.sin(ang) * len;
      const segs = 6;
      const pts = [[sx0, sy0]];
      for (let j = 1; j <= segs; j++) {
        const f = j / segs;
        const jx = (Math.sin(t * 3.1 + j * 2.9 + b) * 0.5) * r * 0.26 * (1 - f * 0.25);
        const jy = (Math.cos(t * 2.7 + j * 2.1 + b) * 0.5) * r * 0.26 * (1 - f * 0.25);
        pts.push([sx0 + (ex - sx0) * f + jx, sy0 + (ey - sy0) * f + jy]);
      }
      // 바깥 글로우 (넓고 푸르게)
      ctx.strokeStyle = 'rgba(56,126,255,' + (0.62 * a * pulse) + ')';
      ctx.lineWidth = Math.max(4, cam.z * 0.23);
      ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
      for (let j = 1; j < pts.length; j++) ctx.lineTo(pts[j][0], pts[j][1]);
      ctx.stroke();
      // 중간 하늘색
      ctx.strokeStyle = 'rgba(150,220,255,' + (0.9 * a) + ')';
      ctx.lineWidth = Math.max(2.2, cam.z * 0.11);
      ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
      for (let j = 1; j < pts.length; j++) ctx.lineTo(pts[j][0], pts[j][1]);
      ctx.stroke();
      // 흰-하늘색 심
      ctx.strokeStyle = 'rgba(245,253,255,' + (0.98 * a) + ')';
      ctx.lineWidth = Math.max(1.4, cam.z * 0.06);
      ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
      for (let j = 1; j < pts.length; j++) ctx.lineTo(pts[j][0], pts[j][1]);
      ctx.stroke();
    }
    // 짧은 지면 방전 호 — 폭풍 반경 안에서 이리저리 튐
    for (let i = 0; i < 5; i++) {
      const tt = now / 90 + i * 2.3 + seed;
      const a1 = tt * 1.7 + i, a2 = a1 + 0.9 + (Math.sin(tt * 2.2 + i) + 1) * 0.5;
      const r1 = r * (0.35 + 0.55 * ((Math.sin(tt * 1.3 + i) + 1) / 2));
      const r2 = r * (0.35 + 0.55 * ((Math.cos(tt * 1.1 + i) + 1) / 2));
      const p0x = x + Math.cos(a1) * r1, p0y = y + Math.sin(a1) * r1 * 0.9;
      const p1x = x + Math.cos(a2) * r2, p1y = y + Math.sin(a2) * r2 * 0.9;
      const mx = (p0x + p1x) / 2 + Math.sin(tt * 3.1 + i) * r * 0.16, my = (p0y + p1y) / 2 + Math.cos(tt * 2.7 + i) * r * 0.16;
      ctx.strokeStyle = 'rgba(190,235,255,' + (0.85 * a) + ')';
      ctx.lineWidth = Math.max(1.8, cam.z * 0.09);
      ctx.beginPath(); ctx.moveTo(p0x, p0y); ctx.lineTo(mx, my); ctx.lineTo(p1x, p1y); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,' + (0.9 * a) + ')';
      ctx.lineWidth = Math.max(1, cam.z * 0.04);
      ctx.beginPath(); ctx.moveTo(p0x, p0y); ctx.lineTo(mx, my); ctx.lineTo(p1x, p1y); ctx.stroke();
    }
    // 튀는 불꽃 입자
    for (let i = 0; i < 18; i++) {
      const tt = now / 130 + i * 2.1 + seed;
      const rr = r * (0.15 + 0.8 * ((Math.sin(tt * 1.7 + i) + 1) / 2));
      const aa = tt + i * 1.3;
      const px = x + Math.cos(aa) * rr, py = y + Math.sin(aa * 1.3) * rr * 0.85;
      ctx.fillStyle = 'rgba(225,248,255,' + (0.9 * a * (0.4 + 0.6 * Math.abs(Math.sin(tt * 2.3 + i)))) + ')';
      ctx.beginPath(); ctx.arc(px, py, Math.max(1.4, cam.z * 0.055), 0, 6.283); ctx.fill();
    }
    // 중심 섬광 (밝은 백색-하늘색)
    const cg = ctx.createRadialGradient(x, y, 0, x, y, r * 0.44);
    cg.addColorStop(0, 'rgba(255,255,255,' + (0.88 * a * pulse) + ')');
    cg.addColorStop(0.4, 'rgba(170,228,255,' + (0.58 * a) + ')');
    cg.addColorStop(1, 'rgba(70,130,255,0)');
    ctx.fillStyle = cg; ctx.beginPath(); ctx.arc(x, y, r * 0.44, 0, 6.283); ctx.fill();
    ctx.restore();
  }

  function drawEvent(ev, now) {
    const d = DUR[ev.k] || 0.5;
    const age = Math.max(0, Math.min(1, 1 - (ev.ttl || 0) / d));
    const k = ev.k;
    if (k === 'sh') {
      const w = ev.w, enemyShot = !!ev.w2;
      const x0 = sX(ev.x0), y0 = sY(ev.y0), x1 = sX(ev.x1), y1 = sY(ev.y1);
      if (w === 'melee') {
        if (age < 0.75) {
          ctx.strokeStyle = enemyShot ? 'rgba(255,140,100,0.85)' : 'rgba(220,255,255,0.9)';
          ctx.lineWidth = Math.max(1.5, cam.z * 0.07);
          ctx.beginPath();
          const ang = Math.atan2(y1 - y0, x1 - x0);
          ctx.arc(x1, y1, cam.z * 0.42, ang - 0.8 + age, ang + 0.8 + age);
          ctx.stroke();
        }
      } else if (w === 'flame') {
        const ang = Math.atan2(y1 - y0, x1 - x0);
        const L = cam.z * 2.1, spread = 0.55;
        const gr = ctx.createRadialGradient(x0, y0, 2, x0, y0, L);
        gr.addColorStop(0, 'rgba(255,240,150,' + (0.85 * (1 - age)) + ')');
        gr.addColorStop(0.5, 'rgba(255,140,40,' + (0.6 * (1 - age)) + ')');
        gr.addColorStop(1, 'rgba(255,60,0,0)');
        ctx.fillStyle = gr;
        ctx.beginPath(); ctx.moveTo(x0, y0);
        ctx.arc(x0, y0, L, ang - spread, ang + spread); ctx.closePath(); ctx.fill();
      } else if (w === 'beam') {
        ctx.strokeStyle = enemyShot ? 'rgba(255,150,90,' + (0.85 * (1 - age)) + ')' : 'rgba(140,240,255,' + (0.9 * (1 - age)) + ')';
        ctx.lineWidth = Math.max(1.5, cam.z * 0.09 * (1 - age * 0.6));
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
      } else if (w === 'siege') {
        // 시즈 모드 고위력 포탄 — 주황 글로우 + 잔상 + 밝은 심
        const t = Math.min(1, age * 1.5);
        const px = x0 + (x1 - x0) * t, py = y0 + (y1 - y0) * t - Math.sin(t * Math.PI) * cam.z * 0.7;
        const tx = x0 + (x1 - x0) * Math.max(0, t - 0.30), ty = y0 + (y1 - y0) * Math.max(0, t - 0.30);
        ctx.strokeStyle = 'rgba(255,150,60,' + (0.55 * (1 - age)) + ')';
        ctx.lineWidth = Math.max(2.5, cam.z * 0.15 * (1 - age * 0.4));
        ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(px, py); ctx.stroke();
        ctx.fillStyle = 'rgba(255,140,50,' + (0.75 * (1 - age * 0.3)) + ')';
        ctx.beginPath(); ctx.arc(px, py, Math.max(4.5, cam.z * 0.20), 0, 6.283); ctx.fill();
        ctx.fillStyle = 'rgba(255,240,195,' + (0.95 * (1 - age * 0.3)) + ')';
        ctx.beginPath(); ctx.arc(px, py, Math.max(2.2, cam.z * 0.11), 0, 6.283); ctx.fill();
      } else if (w === 'shell') {
        const t = Math.min(1, age * 1.35);
        const px = x0 + (x1 - x0) * t, py = y0 + (y1 - y0) * t - Math.sin(t * Math.PI) * cam.z * 0.9;
        ctx.fillStyle = enemyShot ? '#ffb066' : '#ffe0a0';
        ctx.beginPath(); ctx.arc(px, py, Math.max(1.8, cam.z * 0.075), 0, 6.283); ctx.fill();
      } else if (w === 'spine') {
        const t = Math.min(1, age * 1.4);
        const px = x0 + (x1 - x0) * t, py = y0 + (y1 - y0) * t;
        if (age < 0.9) {
          ctx.strokeStyle = enemyShot ? 'rgba(255,130,90,0.85)' : 'rgba(150,255,140,0.9)';
          ctx.lineWidth = Math.max(1.2, cam.z * 0.055);
          ctx.beginPath(); ctx.moveTo(px - (x1 - x0) * 0.14, py - (y1 - y0) * 0.14); ctx.lineTo(px, py); ctx.stroke();
        }
      } else if (w === 'bolt') {
        const t = Math.min(1, age * 1.3);
        const px = x0 + (x1 - x0) * t, py = y0 + (y1 - y0) * t;
        ctx.fillStyle = enemyShot ? 'rgba(255,150,90,0.9)' : 'rgba(190,170,255,0.95)';
        ctx.beginPath(); ctx.arc(px, py, Math.max(2, cam.z * 0.10), 0, 6.283); ctx.fill();
        ctx.strokeStyle = enemyShot ? 'rgba(255,150,90,0.4)' : 'rgba(170,150,255,0.45)';
        ctx.lineWidth = Math.max(1, cam.z * 0.04);
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(px, py); ctx.stroke();
      } else { // bullet
        const t = Math.min(1, age * 1.6);
        const px = x0 + (x1 - x0) * t, py = y0 + (y1 - y0) * t;
        ctx.strokeStyle = enemyShot ? 'rgba(255,170,90,0.8)' : 'rgba(255,245,170,0.85)';
        ctx.lineWidth = Math.max(1, cam.z * 0.045);
        ctx.beginPath();
        ctx.moveTo(px - (x1 - x0) * 0.12, py - (y1 - y0) * 0.12); ctx.lineTo(px, py); ctx.stroke();
      }
    } else if (k === 'heal') {
      // 메딕 치료 빔 — 초록-흰 빛줄기
      const x0 = sX(ev.x0), y0 = sY(ev.y0), x1 = sX(ev.x1), y1 = sY(ev.y1);
      const a = 1 - age;
      ctx.strokeStyle = 'rgba(120,255,170,' + (0.85 * a) + ')';
      ctx.lineWidth = Math.max(1.6, cam.z * 0.07);
      ctx.beginPath(); ctx.moveTo(x0, y0 - cam.z * 0.2); ctx.lineTo(x1, y1 - cam.z * 0.2); ctx.stroke();
      ctx.fillStyle = 'rgba(220,255,235,' + (0.9 * a) + ')';
      ctx.beginPath(); ctx.arc(x1, y1 - cam.z * 0.2, cam.z * (0.10 + 0.12 * age), 0, 6.283); ctx.fill();
      // 작은 십자가
      const cs = cam.z * 0.10;
      ctx.fillStyle = 'rgba(170,255,200,' + (0.85 * a) + ')';
      ctx.fillRect(x1 - cs, y1 - cam.z * 0.65 - age * cam.z * 0.5 - cs, cs * 2, cs * 0.7);
      ctx.fillRect(x1 - cs * 0.35, y1 - cam.z * 0.65 - age * cam.z * 0.5 - cs * 1.5, cs * 0.7, cs * 2);
    } else if (k === 'hold') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = 'rgba(255,212,82,' + (0.85 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.05);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.5 + 0.7 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'siege') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = (ev.on ? 'rgba(255,170,70,' : 'rgba(150,220,255,') + (0.9 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.6, cam.z * 0.06);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.45 + 0.8 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'boom') {
      const x = sX(ev.x), y = sY(ev.y), r = (ev.r || 1) * cam.z * (0.4 + 0.8 * age);
      ctx.strokeStyle = 'rgba(255,200,110,' + (0.85 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.08);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.stroke();
      ctx.fillStyle = 'rgba(255,160,60,' + (0.30 * (1 - age)) + ')';
      ctx.beginPath(); ctx.arc(x, y, r * 0.8, 0, 6.283); ctx.fill();
    } else if (k === 'sboom') {
      // 시즈 모드 대폭발 — 이중 충격파 + 화염구 + 파편 불똥
      const x = sX(ev.x), y = sY(ev.y);
      const r = (ev.r || 2.2) * cam.z;
      const e = 1 - age;
      ctx.strokeStyle = 'rgba(255,220,150,' + (0.9 * e) + ')';
      ctx.lineWidth = Math.max(2, cam.z * 0.12);
      ctx.beginPath(); ctx.arc(x, y, r * (0.35 + 0.75 * age), 0, 6.283); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,130,50,' + (0.7 * e) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.07);
      ctx.beginPath(); ctx.arc(x, y, r * (0.2 + 0.6 * age), 0, 6.283); ctx.stroke();
      const gr = ctx.createRadialGradient(x, y, 1, x, y, r * (0.55 + 0.25 * age));
      gr.addColorStop(0, 'rgba(255,250,220,' + (0.9 * e) + ')');
      gr.addColorStop(0.35, 'rgba(255,180,70,' + (0.75 * e) + ')');
      gr.addColorStop(0.7, 'rgba(255,90,30,' + (0.42 * e) + ')');
      gr.addColorStop(1, 'rgba(120,30,10,0)');
      ctx.fillStyle = gr;
      ctx.beginPath(); ctx.arc(x, y, r * (0.55 + 0.25 * age), 0, 6.283); ctx.fill();
      for (let i = 0; i < 8; i++) {
        const aa = i * 0.785 + age * 1.2;
        const rr = r * (0.35 + 0.7 * age) * (0.75 + 0.25 * Math.sin(i * 2.3));
        ctx.fillStyle = 'rgba(255,210,120,' + (0.8 * e) + ')';
        ctx.beginPath(); ctx.arc(x + Math.cos(aa) * rr, y + Math.sin(aa) * rr * 0.8, Math.max(1.5, cam.z * 0.06), 0, 6.283); ctx.fill();
      }
    } else if (k === 'die') {
      const x = sX(ev.x), y = sY(ev.y);
      const r = cam.z * (0.18 + 0.4 * age);
      ctx.fillStyle = 'rgba(255,120,80,' + (0.55 * (1 - age)) + ')';
      ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill();
      ctx.fillStyle = 'rgba(80,30,20,' + (0.35 * (1 - age)) + ')';
      ctx.beginPath(); ctx.arc(x, y - r * 0.4, r * 0.6, 0, 6.283); ctx.fill();
    } else if (k === 'adie') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = 'rgba(255,90,90,' + (0.9 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.07);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.2 + 0.55 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'place') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = 'rgba(140,235,255,' + (0.9 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.06);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.3 + 0.45 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'move') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = 'rgba(255,225,120,' + (0.9 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.055);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.22 + 0.35 * age), 0, 6.283); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x - cam.z * 0.16, y); ctx.lineTo(x + cam.z * 0.16, y); ctx.moveTo(x, y - cam.z * 0.16); ctx.lineTo(x, y + cam.z * 0.16); ctx.stroke();
    } else if (k === 'psionic') {
      const x = sX(ev.x), y = sY(ev.y);
      if (age < 0.4) {
        const rr = cam.z * (ev.r || 2);
        ctx.strokeStyle = 'rgba(200,235,255,' + (0.9 * (1 - age / 0.4)) + ')';
        ctx.lineWidth = Math.max(2, cam.z * 0.08);
        ctx.beginPath(); ctx.arc(x, y, rr * (0.5 + age), 0, 6.283); ctx.stroke();
      }
    } else if (k === 'boss') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = 'rgba(255,120,60,' + (0.8 * (1 - age)) + ')';
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.5 + 1.4 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'sell') {
      const x = sX(ev.x), y = sY(ev.y);
      if (age < 0.7) {
        ctx.fillStyle = 'rgba(255,230,120,' + (0.95 * (1 - age)) + ')';
        ctx.font = 'bold ' + Math.max(11, Math.round(cam.z * 0.36)) + 'px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('+' + (ev.v || 0), x, y - cam.z * 0.3 - age * cam.z * 0.8);
        ctx.textAlign = 'left';
      }
    }
  }

  // 미니맵 그리기 (프레임당 8회 제한)
  function drawMini(G, now) {
    if (!mctx) return;
    if (now - lastMini < 120) { updateCamInfo(G); return; }
    lastMini = now;
    updateCamInfo(G);
    const cw = mini.width, ch = mini.height;
    mctx.setTransform(1, 0, 0, 1, 0, 0);
    mctx.clearRect(0, 0, cw, ch);
    ART.drawMinimap(mctx, G, cw, ch);
  }
  function updateCamInfo(G) {
    if (!G) return;
    G.cam = { x: cam.x, y: cam.y, hw: W / 2 / cam.z, hh: H / 2 / cam.z };
  }

  return {
    init, resize, draw, drawMini, fitBase, centerOn, panTiles, zoomAt, clampCam,
    clientToTile, layoutToTile, state, cam, get W() { return W; }, get H() { return H; },
    set userZoom(v) { cam._userZoom = v; },
  };
})();
