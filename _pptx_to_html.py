#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convert a .pptx deck into a single self-contained HTML file.

Uses PowerPoint COM automation (Windows + Microsoft PowerPoint required) to
export each slide as a PNG, then base64-embeds the images. This preserves
backgrounds, fonts, effects, groups, and master/layout content exactly.

Layout:
- All slides are stacked vertically and scrollable (so every page is always visible).
- A "▶ 全屏播放" button opens a fullscreen slideshow overlay with prev/next,
  keyboard navigation (←/→/Space), page counter, and Esc/✕ to exit.
"""
import base64
import os
import sys
import tempfile
import time

import win32com.client


def convert(src, out, width=1280, height=720):
    src = os.path.abspath(src)
    out = os.path.abspath(out)
    app = win32com.client.Dispatch("PowerPoint.Application")
    presentation = None
    tmpdir = tempfile.mkdtemp(prefix="pptx_export_")
    try:
        presentation = app.Presentations.Open(src, WithWindow=False)
        count = presentation.Slides.Count
        print(f"Exporting {count} slides at {width}x{height} ...")

        slides_b64 = []
        for i in range(1, count + 1):
            png_path = os.path.join(tmpdir, f"slide{i:03d}.png")
            presentation.Slides(i).Export(png_path, "PNG", width, height)
            with open(png_path, "rb") as f:
                slides_b64.append(base64.b64encode(f.read()).decode("ascii"))
            print(f"  slide {i}/{count} -> {os.path.getsize(png_path)} bytes")

        _build_html(out, slides_b64, width, height)
        print(f"\nDone: {out} ({os.path.getsize(out) // 1024} KB)")
        return count
    finally:
        if presentation is not None:
            try:
                presentation.Close()
            except Exception:
                pass
        try:
            app.Quit()
        except Exception:
            pass
        time.sleep(0.5)
        for fn in os.listdir(tmpdir):
            try:
                os.remove(os.path.join(tmpdir, fn))
            except Exception:
                pass
        try:
            os.rmdir(tmpdir)
        except Exception:
            pass


def _build_html(out_path, slide_b64_list, width, height):
    total = len(slide_b64_list)
    ratio = height / width * 100  # percent for padding-bottom aspect trick

    slides_html = "\n".join(
        f'<figure class="slide">'
        f'<figcaption>第 {i + 1} 页 / 共 {total} 页</figcaption>'
        f'<div class="frame" style="padding-bottom:{ratio:.4f}%">'
        f'<img src="data:image/png;base64,{b64}" alt="slide {i + 1}">'
        f'</div>'
        f'</figure>'
        for i, b64 in enumerate(slide_b64_list)
    )

    # JS array of data URIs for the fullscreen player
    array_items = ",\n".join(f'"data:image/png;base64,{b64}"' for b64 in slide_b64_list)
    slides_js = f"[\n{array_items}\n]"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FORMPILOT 幻灯片</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  height: 100%;
  background: #1e1e2e;
  color: #fff;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
}}
#wrap {{
  max-width: 1100px;
  margin: 0 auto;
  padding: 24px 12px 80px;
}}
.topbar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 18px;
}}
.topbar h1 {{
  font-size: 20px;
  font-weight: 600;
  color: #cdd3ff;
}}
#playBtn {{
  background: #4f6df5;
  color: #fff;
  border: 0;
  border-radius: 8px;
  padding: 10px 18px;
  font-size: 15px;
  cursor: pointer;
  white-space: nowrap;
}}
#playBtn:hover {{ background: #5c7cfa; }}
.slide {{
  margin: 0 auto 28px;
  background: #000;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: 0 12px 36px rgba(0,0,0,0.45);
}}
.slide figcaption {{
  padding: 8px 12px;
  font-size: 13px;
  color: #aab0d8;
  background: rgba(255,255,255,0.06);
  border-bottom: 1px solid rgba(255,255,255,0.08);
}}
.frame {{
  position: relative;
  width: 100%;
  height: 0;
}}
.frame img {{
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}}
/* fullscreen player */
#player {{
  position: fixed;
  inset: 0;
  background: #000;
  z-index: 9999;
  display: none;
  align-items: center;
  justify-content: center;
}}
#player.open {{ display: flex; }}
#playerImg {{
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}}
#player button {{
  position: absolute;
  background: rgba(255,255,255,0.12);
  color: #fff;
  border: 0;
  border-radius: 50%;
  width: 56px;
  height: 56px;
  font-size: 26px;
  line-height: 1;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}}
#player button:hover {{ background: rgba(255,255,255,0.25); }}
#prevBtn {{ left: 18px; top: 50%; transform: translateY(-50%); }}
#nextBtn {{ right: 18px; top: 50%; transform: translateY(-50%); }}
#exitBtn {{ top: 18px; right: 18px; width: 44px; height: 44px; font-size: 20px; }}
#pinfo {{
  position: absolute;
  bottom: 22px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 15px;
  color: #cdd3ff;
  background: rgba(0,0,0,0.4);
  padding: 6px 14px;
  border-radius: 999px;
}}
</style>
</head>
<body>
<div id="wrap">
  <div class="topbar">
    <h1>FORMPILOT 幻灯片（共 {total} 页）</h1>
    <button id="playBtn">▶ 全屏播放</button>
  </div>
  {slides_html}
</div>

<div id="player">
  <img id="playerImg" alt="">
  <button id="prevBtn" title="上一页">‹</button>
  <button id="nextBtn" title="下一页">›</button>
  <button id="exitBtn" title="退出">✕</button>
  <div id="pinfo">1 / {total}</div>
</div>

<script>
const SLIDES = {slides_js};
const total = SLIDES.length;
let p = 0;
const player = document.getElementById('player');
const playerImg = document.getElementById('playerImg');
const pinfo = document.getElementById('pinfo');
const prevBtn = document.getElementById('prevBtn');
const nextBtn = document.getElementById('nextBtn');

function show(i) {{
  p = Math.max(0, Math.min(total - 1, i));
  playerImg.src = SLIDES[p];
  pinfo.textContent = (p + 1) + ' / ' + total;
  prevBtn.style.visibility = p === 0 ? 'hidden' : 'visible';
  nextBtn.style.visibility = p === total - 1 ? 'hidden' : 'visible';
}}
function openPlayer() {{
  player.classList.add('open');
  show(0);
  if (player.requestFullscreen) {{
    player.requestFullscreen().catch(function() {{}});
  }}
}}
function closePlayer() {{
  player.classList.remove('open');
  if (document.fullscreenElement) {{
    document.exitFullscreen().catch(function() {{}});
  }}
}}
document.getElementById('playBtn').onclick = openPlayer;
prevBtn.onclick = function() {{ show(p - 1); }};
nextBtn.onclick = function() {{ show(p + 1); }};
document.getElementById('exitBtn').onclick = closePlayer;
document.addEventListener('keydown', function(e) {{
  if (!player.classList.contains('open')) return;
  if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{ show(p + 1); e.preventDefault(); }}
  else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{ show(p - 1); e.preventDefault(); }}
  else if (e.key === 'Home') {{ show(0); }}
  else if (e.key === 'End') {{ show(total - 1); }}
  else if (e.key === 'Escape') {{ closePlayer(); }}
}});
document.addEventListener('fullscreenchange', function() {{
  if (!document.fullscreenElement && player.classList.contains('open')) {{
    player.classList.remove('open');
  }}
}});
</script>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python pptx_to_html.py <input.pptx> <output.html>")
        sys.exit(1)
    convert(sys.argv[1], sys.argv[2])
