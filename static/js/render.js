/* =========================================================================
   render.js — 🛡️ 골라서 개인입구막기 · 캔버스 렌더러
   - 카메라(타일 단위 중심 cam.x/cam.y, 줌 cam.z = 타일당 px) · fitBase
   - 기지 지형(캐시) · 배치/이동 하이라이트 · 유닛·건물 스프라이트 · 이펙트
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

  const DUR = { sh: 0.42, boom: 0.35, die: 0.55, adie: 0.6, place: 0.6, move: 0.35, boss: 1.5, wave: 1.2, clear: 1.4, psionic: 3.2, win: 3, lose: 3, sys: 1.2, restore: 1, sell: 0.8 };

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
    fitZ = Math.min(W / (ART.BW + 1.2), H / (ART.BH + 0.8));
    if (!cam._userZoom) cam.z = fitZ;
    clampCam();
  }
  function fitBase(keepZoom) {
    cam.x = ART.BW / 2; cam.y = ART.BH / 2;
    if (!keepZoom) { cam._userZoom = false; cam.z = fitZ; }
    clampCam();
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
    cam.z = Math.max(fitZ * 0.7, Math.min(64, cam.z * factor));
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
    if (z) { cam.z = Math.max(fitZ * 0.7, Math.min(64, z)); cam._userZoom = true; }
    clampCam();
  }
  function panTiles(dx, dy) { cam.x += dx; cam.y += dy; clampCam(); }
  /** 레이아웃 좌표(px) → 타일 */
  function layoutToTile(lx, ly) {
    const p = toTilePx(lx, ly);
    return { tx: p.tx, ty: p.ty, gx: Math.floor(p.tx), gy: Math.floor(p.ty) };
  }
  /** 클라이언트(화면) 좌표 → 타일 (View 회전 반영) */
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
    // 지형
    const ox = sX(0), oy = sY(0);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(terr, 0, 0, ART.BW * TILE, ART.BH * TILE, ox, oy, ART.BW * cam.z, ART.BH * cam.z);
    const p = G.p || {};
    const units = p.un || [];
    const enemies = p.en || [];
    const occ = {};
    for (const u of units) occ[u[2] + ',' + u[3]] = u;

    // 배치(상점 선택) 하이라이트
    const shopKey = G.shopKey;
    const pulse = 0.5 + 0.5 * Math.sin(now / 240);
    if (shopKey) {
      const x0 = Math.max(0, Math.floor(cam.x - W / 2 / cam.z)), x1 = Math.min(ART.BW - 1, Math.ceil(cam.x + W / 2 / cam.z));
      const y0 = Math.max(0, Math.floor(cam.y - H / 2 / cam.z)), y1 = Math.min(ART.BH - 1, Math.ceil(cam.y + H / 2 / cam.z));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        if (!ART.isPlaceable(x, y)) continue;
        const empty = !occ[x + ',' + y];
        ctx.fillStyle = empty ? 'rgba(110,255,170,' + (0.14 + 0.16 * pulse) + ')' : 'rgba(255,90,90,0.10)';
        ctx.fillRect(sX(x) + 2, sY(y) + 2, cam.z - 4, cam.z - 4);
        ctx.strokeStyle = empty ? 'rgba(130,255,190,' + (0.5 + 0.3 * pulse) + ')' : 'rgba(255,110,110,0.28)';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(sX(x) + 2.5, sY(y) + 2.5, cam.z - 5, cam.z - 5);
      }
    } else if (G.sel && G.sel.length) {
      // 선택 유닛 이동 가능 칸 (연한 청록 점)
      const x0 = Math.max(0, Math.floor(cam.x - W / 2 / cam.z)), x1 = Math.min(ART.BW - 1, Math.ceil(cam.x + W / 2 / cam.z));
      const y0 = Math.max(0, Math.floor(cam.y - H / 2 / cam.z)), y1 = Math.min(ART.BH - 1, Math.ceil(cam.y + H / 2 / cam.z));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        if (!ART.isPlaceable(x, y) || occ[x + ',' + y]) continue;
        ctx.fillStyle = 'rgba(110,230,255,' + (0.16 + 0.10 * pulse) + ')';
        ctx.beginPath(); ctx.arc(sX(x + 0.5), sY(y + 0.5), Math.max(2, cam.z * 0.09), 0, 6.283); ctx.fill();
      }
    }

    // 본부(코어) 건물
    const cr = ART.coreRect();
    const cxp = sX(cr.x), cyp = sY(cr.y);
    const csize = cam.z * (cr.w * 1.02);
    ctx.save();
    ctx.globalAlpha = 0.35;
    ctx.fillStyle = '#0a1230';
    ctx.beginPath(); ctx.ellipse(cxp, cyp + cam.z * 0.6, csize * 0.52, csize * 0.24, 0, 0, 6.283); ctx.fill();
    ctx.restore();
    ART.drawSpr(ctx, 'bld_science', cxp, cyp - cam.z * 0.15, csize, csize, false, now / 1000, false);
    // 본부 체력바
    if (p.mhp) {
      const bw = cam.z * 3.6, bh = Math.max(4, cam.z * 0.14);
      const bx = cxp - bw / 2, by = cyp + cr.h * cam.z * 0.48;
      ctx.fillStyle = 'rgba(0,0,0,0.65)'; ctx.fillRect(bx - 1, by - 1, bw + 2, bh + 2);
      const r = Math.max(0, Math.min(1, p.hp / p.mhp));
      ctx.fillStyle = r > 0.5 ? '#4dd8ff' : (r > 0.25 ? '#ffcc4d' : '#ff5a5a');
      ctx.fillRect(bx, by, bw * r, bh);
    }

    // 스톰(사이오닉 폭풍)
    if (p.stm) {
      for (const s of p.stm) {
        const x = sX(s[0]), y = sY(s[1]), r = s[2] * cam.z;
        const a = Math.max(0, Math.min(1, s[3] / 0.6));
        const gr = ctx.createRadialGradient(x, y, r * 0.1, x, y, r);
        gr.addColorStop(0, 'rgba(190,220,255,' + (0.55 * a) + ')');
        gr.addColorStop(0.6, 'rgba(90,120,255,' + (0.32 * a) + ')');
        gr.addColorStop(1, 'rgba(40,40,180,0)');
        ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill();
        // 번개 아크
        ctx.strokeStyle = 'rgba(210,235,255,' + (0.85 * a) + ')';
        ctx.lineWidth = Math.max(1, cam.z * 0.05);
        for (let k = 0; k < 3; k++) {
          const ang = now / 120 + k * 2.1 + s[0];
          ctx.beginPath();
          ctx.moveTo(x, y);
          let px = x, py = y;
          for (let j = 1; j <= 4; j++) {
            const rr = r * j / 4, aa = ang + Math.sin(now / 90 + j * 1.7 + k) * 0.5;
            px = x + Math.cos(aa) * rr; py = y + Math.sin(aa) * rr;
            ctx.lineTo(px, py);
          }
          ctx.stroke();
        }
      }
    }

    // ---- 적 (y 순 정렬)
    const enSorted = enemies.slice().sort((a, b) => a[3] - b[3]);
    for (const e of enSorted) {
      const M = ART.ENEMY[e[1]] || { spr: e[1], sc: 1 };
      const ex = sX(e[2]), ey = sY(e[3]);
      const size = cam.z * 1.55 * M.sc * (M.boss ? 1.12 : 1);
      ctx.fillStyle = 'rgba(0,0,0,0.34)';
      ctx.beginPath(); ctx.ellipse(ex, ey + size * 0.30, size * 0.26, size * 0.11, 0, 0, 6.283); ctx.fill();
      const flip = ART.flipFor(M.spr, true) ? true : false; // 적은 왼쪽(기지 안쪽)을 향해 내려온다
      ART.drawSpr(ctx, M.spr, ex, ey, size, size, flip, now / 1000, !!M.anim);
      // 체력바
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
    const selSet = {};
    for (const id of (G.sel || [])) selSet[id] = 1;
    const unSorted = units.slice().sort((a, b) => a[3] - b[3]);
    for (const u of unSorted) {
      const A = ART.ALLY[u[1]] || { spr: u[1], sc: 1, bld: 0 };
      const ux = sX(u[2] + 0.5), uy = sY(u[3] + 0.5);
      const size = cam.z * 1.55 * A.sc * (A.bld ? 0.78 : 1);
      const selected = !!selSet[u[0]];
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
      ctx.fillStyle = 'rgba(0,0,0,0.30)';
      ctx.beginPath(); ctx.ellipse(ux, uy + size * 0.30, size * 0.25, size * 0.10, 0, 0, 6.283); ctx.fill();
      ART.drawSpr(ctx, A.spr, ux, uy, size, size, ART.flipFor(A.spr, true), now / 1000, true);
      // 아군 체력/보호막 바
      const hpR = Math.max(0, u[4] / u[5]);
      const shR = u[7] > 0 ? Math.max(0, u[6] / u[7]) : 0;
      if (hpR < 0.999 || shR > 0 || selected) {
        const bw = Math.max(cam.z * 0.6, 14), bh = Math.max(3, cam.z * 0.085);
        const bx = ux - bw / 2, by = uy - size * 0.40;
        ctx.fillStyle = 'rgba(0,0,0,0.7)'; ctx.fillRect(bx - 1, by - 1, bw + 2, bh + 2);
        ctx.fillStyle = hpR > 0.5 ? '#57e36a' : (hpR > 0.25 ? '#ffd24d' : '#ff5a5a');
        ctx.fillRect(bx, by, bw * hpR, bh);
        if (shR > 0) { ctx.fillStyle = '#74c6ff'; ctx.fillRect(bx, by - bh - 1, bw * shR, bh * 0.72); }
      }
    }

    // ---- 이펙트 (서버 이벤트)
    const evs = G.ev || [];
    for (const ev of evs) drawEvent(ev, now);

    // ---- 호버 타일 · 배치 고스트
    if (G.hover && G.hover.gx >= 0) {
      const hx = sX(G.hover.gx), hy = sY(G.hover.gy);
      ctx.strokeStyle = 'rgba(255,255,255,0.55)'; ctx.lineWidth = 1.5;
      ctx.strokeRect(hx + 2.5, hy + 2.5, cam.z - 5, cam.z - 5);
      if (shopKey && ART.isPlaceable(G.hover.gx, G.hover.gy) && !occ[G.hover.gx + ',' + G.hover.gy]) {
        const A = ART.ALLY[shopKey] || { spr: shopKey, sc: 1, bld: 0 };
        const size = cam.z * 1.55 * A.sc * (A.bld ? 0.78 : 1);
        ctx.globalAlpha = 0.62;
        ART.drawSpr(ctx, A.spr, hx + cam.z / 2, hy + cam.z / 2, size, size, ART.flipFor(A.spr, true), now / 1000, false);
        ctx.globalAlpha = 1;
      }
    }
  }

  function drawEvent(ev, now) {
    const d = ev.d || DUR[ev.k] || 0.5;
    const age = Math.max(0, Math.min(1, 1 - (ev.ttl || 0) / d));
    const k = ev.k;
    if (k === 'sh') {
      const w = ev.w, enemyShot = !!ev.w2;
      const x0 = sX(ev.x0), y0 = sY(ev.y0), x1 = sX(ev.x1), y1 = sY(ev.y1);
      const col = enemyShot ? '#ff8a5a' : '#9fe8ff';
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
      } else if (w === 'shell') {
        // 포물선 탄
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
    } else if (k === 'boom') {
      const x = sX(ev.x), y = sY(ev.y), r = (ev.r || 1) * cam.z * (0.4 + 0.8 * age);
      ctx.strokeStyle = 'rgba(255,200,110,' + (0.85 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.08);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.stroke();
      ctx.fillStyle = 'rgba(255,160,60,' + (0.30 * (1 - age)) + ')';
      ctx.beginPath(); ctx.arc(x, y, r * 0.8, 0, 6.283); ctx.fill();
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
      ctx.strokeStyle = 'rgba(140,255,190,' + (0.9 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.06);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.3 + 0.35 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'move') {
      const x = sX(ev.x), y = sY(ev.y);
      ctx.strokeStyle = 'rgba(255,225,120,' + (0.85 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.05);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (0.25 + 0.2 * age), 0, 6.283); ctx.stroke();
    } else if (k === 'psionic') {
      const x = sX(ev.x), y = sY(ev.y);
      if (age < 0.35) {
        ctx.fillStyle = 'rgba(200,225,255,' + (0.55 * (1 - age / 0.35)) + ')';
        ctx.beginPath(); ctx.arc(x, y, cam.z * (ev.r || 2) * 0.9, 0, 6.283); ctx.fill();
      }
      ctx.strokeStyle = 'rgba(150,190,255,' + (0.6 * (1 - age)) + ')';
      ctx.lineWidth = Math.max(1.5, cam.z * 0.05);
      ctx.beginPath(); ctx.arc(x, y, cam.z * (ev.r || 2), 0, 6.283); ctx.stroke();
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

  // 미니맵 그리기 (프레임당 1회 제한)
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
