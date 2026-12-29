"""HarmonyOS Next Design 风格的后台主题片段。

本模块只包含表现层资源：内联 SVG 图标、CSS 与少量 DOM 动效增强。
页面仍由 Flask 直接返回，不依赖前端构建链、CDN、外部字体或图片。
"""

from __future__ import annotations


ICON_SPRITE = r"""
<svg class="h-sprite" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <defs>
    <symbol id="h-planet" viewBox="0 0 24 24"><circle cx="12" cy="12" r="5.2"/><ellipse cx="12" cy="12" rx="10.5" ry="3.6" transform="rotate(-24 12 12)"/><circle cx="19.4" cy="5.2" r="1.2" fill="currentColor" stroke="none"/></symbol>
    <symbol id="h-dashboard" viewBox="0 0 24 24"><rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="4.5" rx="2"/><rect x="3" y="13.5" width="4.5" height="7.5" rx="2"/><rect x="10.5" y="10.5" width="10.5" height="10.5" rx="2"/></symbol>
    <symbol id="h-bell" viewBox="0 0 24 24"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></symbol>
    <symbol id="h-stream" viewBox="0 0 24 24"><path d="M4 6h16M4 12h11M4 18h7"/><circle cx="19" cy="18" r="2"/></symbol>
    <symbol id="h-radar" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="m12 12 6.4-6.4"/><circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none"/></symbol>
    <symbol id="h-users" viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.2"/><path d="M3 20v-1.5A5.5 5.5 0 0 1 8.5 13h1A5.5 5.5 0 0 1 15 18.5V20"/><path d="M16 5.2a3.2 3.2 0 0 1 0 6.1M17.5 13.2A5.5 5.5 0 0 1 21 18.5V20"/></symbol>
    <symbol id="h-brain" viewBox="0 0 24 24"><path d="M12 5.5A3.5 3.5 0 0 0 5.8 3.6 4 4 0 0 0 3 9.2a4.5 4.5 0 0 0 .8 8.3A3.6 3.6 0 0 0 12 18.5V5.5Z"/><path d="M12 5.5A3.5 3.5 0 0 1 18.2 3.6 4 4 0 0 1 21 9.2a4.5 4.5 0 0 1-.8 8.3A3.6 3.6 0 0 1 12 18.5"/><path d="M8 9.5c1.2 0 2 .8 2 2M16 9.5c-1.2 0-2 .8-2 2M8.5 15.5c.8-.7 1.7-1 2.5-1M15.5 15.5c-.8-.7-1.7-1-2.5-1"/></symbol>
    <symbol id="h-settings" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21h-4v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3.1 14H3v-4h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.5V3h4v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1h.1v4h-.1a1.7 1.7 0 0 0-1.5 1Z"/></symbol>
    <symbol id="h-moon" viewBox="0 0 24 24"><path d="M20.5 14.2A8.7 8.7 0 0 1 9.8 3.5 8.8 8.8 0 1 0 20.5 14.2Z"/></symbol>
    <symbol id="h-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></symbol>
    <symbol id="h-restart" viewBox="0 0 24 24"><path d="M20 7v5h-5"/><path d="M19 12a7 7 0 1 0-2 5"/></symbol>
    <symbol id="h-refresh" viewBox="0 0 24 24"><path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 21v-5h5M3 12A9 9 0 0 1 18.5 5.8L21 8"/><path d="M21 3v5h-5"/></symbol>
    <symbol id="h-inbox" viewBox="0 0 24 24"><path d="M4 4h16l2 11v5H2v-5L4 4Z"/><path d="M2 15h6l2 3h4l2-3h6"/></symbol>
    <symbol id="h-alert" viewBox="0 0 24 24"><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/></symbol>
    <symbol id="h-send" viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4 20-7Z"/><path d="M22 2 11 13"/></symbol>
    <symbol id="h-layers" viewBox="0 0 24 24"><path d="m12 3 10 5-10 5L2 8l10-5Z"/><path d="m2 12 10 5 10-5M2 16l10 5 10-5"/></symbol>
    <symbol id="h-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></symbol>
    <symbol id="h-check" viewBox="0 0 24 24"><path d="m20 6-11 11-5-5"/></symbol>
    <symbol id="h-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></symbol>
    <symbol id="h-chevron" viewBox="0 0 24 24"><path d="m9 18 6-6-6-6"/></symbol>
    <symbol id="h-close" viewBox="0 0 24 24"><path d="m18 6-12 12M6 6l12 12"/></symbol>
    <symbol id="h-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></symbol>
    <symbol id="h-arrow" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></symbol>
    <symbol id="h-sparkles" viewBox="0 0 24 24"><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="m19 17 .7 2.3L22 20l-2.3.7L19 23l-.7-2.3L16 20l2.3-.7L19 17Z"/></symbol>
    <symbol id="h-activity" viewBox="0 0 24 24"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></symbol>
    <symbol id="h-shield" viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/></symbol>
    <symbol id="h-file" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6Z"/><path d="M14 2v6h6M8 13h8M8 17h6"/></symbol>
  </defs>
</svg>
"""


ORBIT_BACKDROP = r"""
<div class="orbit-backdrop" aria-hidden="true">
  <div class="orbit-haze orbit-haze-a"></div>
  <div class="orbit-haze orbit-haze-b"></div>
  <div class="orbit-line orbit-line-a"></div>
  <div class="orbit-line orbit-line-b"></div>
  <div class="orbit-line orbit-line-c"></div>
  <span class="star" style="--x:8%;--y:18%;--d:0s"></span>
  <span class="star" style="--x:16%;--y:72%;--d:-1.2s"></span>
  <span class="star" style="--x:28%;--y:12%;--d:-2.8s"></span>
  <span class="star" style="--x:43%;--y:84%;--d:-.6s"></span>
  <span class="star" style="--x:61%;--y:16%;--d:-3.4s"></span>
  <span class="star" style="--x:76%;--y:68%;--d:-1.8s"></span>
  <span class="star" style="--x:88%;--y:24%;--d:-2.2s"></span>
  <span class="star" style="--x:94%;--y:82%;--d:-.9s"></span>
</div>
"""


HARMONY_CSS = r"""
/* ── HarmonyOS Next Design · 液态玻璃 / 弹性阻尼 / 行星轨道 ── */
.pulse-glow{display:none}
.view{animation:none}
:root{
  color-scheme:dark;
  --bg:#050b0a;
  --bg-soft:#081310;
  --surface:rgba(14,35,29,.58);
  --surface-2:rgba(20,48,40,.72);
  --surface-3:rgba(27,61,51,.86);
  --surface-solid:#0e241e;
  --glass-border:rgba(197,255,231,.14);
  --glass-border-strong:rgba(197,255,231,.24);
  --glass-highlight:rgba(255,255,255,.08);
  --text:#edf8f3;
  --text-2:#d1e7de;
  --muted:#8fae9f;
  --muted-2:#6f9182;
  --accent:#5ee0b5;
  --accent-2:#0aa47c;
  --accent-3:#baf7df;
  --accent-ink:#04251b;
  --warning:#f4c95d;
  --danger:#ff8178;
  --info:#8bb8ff;
  --shadow:0 24px 70px rgba(0,0,0,.34),0 2px 10px rgba(0,0,0,.22);
  --shadow-soft:0 12px 34px rgba(0,0,0,.2);
  --inner-highlight:inset 0 1px 0 var(--glass-highlight);
  --radius-xs:10px;
  --radius-sm:14px;
  --radius:20px;
  --radius-lg:28px;
  --radius-xl:34px;
  --spring:cubic-bezier(.22,1.2,.36,1);
  --smooth:cubic-bezier(.16,1,.3,1);
  --ease:cubic-bezier(.4,0,.2,1);
  --pulse:6s;
  --font:"HarmonyOS Sans SC","Source Han Sans CN","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  --mono:"JetBrains Mono","SFMono-Regular",Consolas,monospace;
}
html[data-theme="light"]{
  color-scheme:light;
  --bg:#eef5f1;
  --bg-soft:#e6f0eb;
  --surface:rgba(255,255,255,.62);
  --surface-2:rgba(255,255,255,.78);
  --surface-3:rgba(255,255,255,.92);
  --surface-solid:#ffffff;
  --glass-border:rgba(20,74,58,.12);
  --glass-border-strong:rgba(10,124,94,.24);
  --glass-highlight:rgba(255,255,255,.9);
  --text:#14251f;
  --text-2:#29473b;
  --muted:#627d71;
  --muted-2:#7d958a;
  --accent:#078b68;
  --accent-2:#0aa47c;
  --accent-3:#d8fff0;
  --accent-ink:#ffffff;
  --warning:#a96800;
  --danger:#d84b43;
  --info:#376fc4;
  --shadow:0 24px 60px rgba(32,73,59,.12),0 2px 8px rgba(32,73,59,.06);
  --shadow-soft:0 12px 30px rgba(32,73,59,.1);
  --inner-highlight:inset 0 1px 0 rgba(255,255,255,.9);
}
*{box-sizing:border-box}
html,body{height:100%}
body{
  margin:0;font-family:var(--font);background:var(--bg);color:var(--text);
  line-height:1.6;overflow:hidden;-webkit-font-smoothing:antialiased;
  transition:background .45s var(--smooth),color .45s var(--smooth);
}
button,input,select,textarea{font:inherit}
button{color:inherit}
a{color:inherit}
.h-sprite{position:absolute;width:0;height:0;overflow:hidden}
.h-icon{display:inline-block;width:1em;height:1em;flex:0 0 auto;vertical-align:-.14em;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
[data-icon]{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto}
.skip-link{position:fixed;left:16px;top:-60px;z-index:10000;padding:10px 16px;border-radius:12px;background:var(--accent);color:var(--accent-ink);text-decoration:none;transition:top .2s var(--spring)}
.skip-link:focus{top:16px}

/* 轨道背景 */
.orbit-backdrop{position:fixed;inset:0;z-index:0;overflow:hidden;pointer-events:none;view-transition-name:orbital-backdrop}
.orbit-backdrop::after{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.018) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.018) 1px,transparent 1px);background-size:56px 56px;mask-image:radial-gradient(circle at 50% 40%,#000 0,transparent 72%)}
html[data-theme="light"] .orbit-backdrop::after{background-image:linear-gradient(rgba(16,74,56,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(16,74,56,.035) 1px,transparent 1px)}
.orbit-haze{position:absolute;border-radius:50%;filter:blur(70px);opacity:.5;animation:hazeFloat 18s var(--smooth) infinite alternate}
.orbit-haze-a{width:46vw;height:46vw;left:-12vw;top:-18vw;background:radial-gradient(circle,rgba(94,224,181,.24),transparent 68%)}
.orbit-haze-b{width:40vw;height:40vw;right:-10vw;bottom:-16vw;background:radial-gradient(circle,rgba(10,164,124,.18),transparent 70%);animation-delay:-8s}
html[data-theme="light"] .orbit-haze{opacity:.36}
.orbit-line{position:absolute;left:50%;top:50%;border:1px solid rgba(94,224,181,.1);border-radius:50%;transform:translate(-50%,-50%) rotate(-18deg)}
.orbit-line-a{width:78vw;height:34vw;animation:orbitDrift 28s linear infinite}
.orbit-line-b{width:58vw;height:58vw;border-color:rgba(94,224,181,.06);animation:orbitDrift 36s linear infinite reverse}
.orbit-line-c{width:110vw;height:48vw;border-style:dashed;border-color:rgba(94,224,181,.055);animation:orbitDrift 44s linear infinite}
html[data-theme="light"] .orbit-line{border-color:rgba(7,139,104,.1)}
.star{position:absolute;left:var(--x);top:var(--y);width:3px;height:3px;border-radius:50%;background:var(--accent);box-shadow:0 0 12px var(--accent);opacity:.35;animation:starTwinkle 4.8s var(--ease) var(--d) infinite}
@keyframes hazeFloat{from{transform:translate3d(-2%,-1%,0) scale(.96)}to{transform:translate3d(3%,2%,0) scale(1.08)}}
@keyframes orbitDrift{to{transform:translate(-50%,-50%) rotate(342deg)}}
@keyframes starTwinkle{0%,100%{opacity:.18;transform:scale(.8)}50%{opacity:.7;transform:scale(1.25)}}

/* 外壳 */
.app{position:relative;z-index:1;display:flex;flex:1;min-height:0;height:100dvh;padding:16px;gap:16px;overflow:hidden}
.drawer{
  width:236px;flex:0 0 236px;display:flex;flex-direction:column;min-height:0;
  background:linear-gradient(155deg,var(--surface-2),var(--surface));
  border:1px solid var(--glass-border);border-radius:var(--radius-xl);
  box-shadow:var(--shadow),var(--inner-highlight);backdrop-filter:blur(30px) saturate(150%);
  -webkit-backdrop-filter:blur(30px) saturate(150%);overflow:hidden;
  view-transition-name:app-drawer;
}
.drawer::before,.main::before,.panel::before,.table-wrap::before,.cfg-section::before,.rv-panel::before{
  content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;
  background:linear-gradient(135deg,rgba(255,255,255,.1),transparent 28%,transparent 72%,rgba(94,224,181,.05));
  opacity:.7;
}
.drawer-header{position:relative;display:flex;align-items:center;gap:12px;padding:20px 18px 16px;border-bottom:1px solid var(--glass-border)}
.logo{
  width:44px;height:44px;border-radius:15px;display:grid;place-items:center;flex:0 0 auto;
  color:var(--accent-ink);background:linear-gradient(145deg,var(--accent-3),var(--accent) 46%,var(--accent-2));
  box-shadow:0 10px 26px rgba(10,164,124,.3),inset 0 1px 0 rgba(255,255,255,.55);
  font-size:24px;position:relative;overflow:hidden;
}
.logo::after{content:"";position:absolute;inset:-40%;background:linear-gradient(115deg,transparent 42%,rgba(255,255,255,.55) 50%,transparent 58%);transform:translateX(-60%) rotate(12deg);animation:logoSweep 7s var(--smooth) infinite}
@keyframes logoSweep{0%,65%{transform:translateX(-70%) rotate(12deg)}85%,100%{transform:translateX(70%) rotate(12deg)}}
.drawer-header h1{font-size:16px;line-height:1.25;font-weight:750;letter-spacing:-.02em}
.drawer-header small{display:block;margin-top:3px;color:var(--muted);font-size:10px;font-weight:500;letter-spacing:.12em;text-transform:uppercase}
.drawer-nav{position:relative;flex:1;min-height:0;overflow-y:auto;padding:14px 10px}
.drawer-nav .grp{padding:14px 12px 7px;color:var(--muted-2);font-size:10px;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
.nav-item{
  position:relative;display:flex;align-items:center;gap:11px;width:100%;min-height:44px;
  padding:10px 12px;margin:2px 0;border:1px solid transparent;border-radius:14px;
  background:transparent;color:var(--muted);font-size:13.5px;font-weight:550;text-align:left;cursor:pointer;
  transition:transform .28s var(--spring),background .25s var(--ease),color .25s var(--ease),border-color .25s var(--ease);
}
.nav-item .ic{width:20px;height:20px;font-size:18px}
.nav-item:hover{background:var(--surface);color:var(--text);transform:translateX(2px)}
.nav-item:active{transform:scale(.97)}
.nav-item.active{color:var(--accent);background:linear-gradient(100deg,rgba(94,224,181,.17),rgba(94,224,181,.05));border-color:rgba(94,224,181,.2);box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.nav-item.active::after{content:"";position:absolute;right:10px;width:5px;height:5px;border-radius:50%;background:var(--accent);box-shadow:0 0 12px var(--accent)}
.nav-item .badge{margin-left:auto;min-width:20px;padding:1px 6px;border-radius:999px;background:rgba(255,129,120,.16);color:var(--danger);font-size:10px;text-align:center}
.drawer-brand{
  position:relative;flex:0 0 auto;display:grid;place-items:center;margin:0 10px 14px;
  padding:24px 12px 26px;border:1px solid var(--glass-border);border-radius:24px;overflow:hidden;
  background:radial-gradient(circle at 50% 48%,rgba(255,209,0,.12),transparent 58%),
             linear-gradient(155deg,var(--surface-2),var(--surface));
  box-shadow:var(--inner-highlight),0 12px 26px rgba(0,0,0,.16);
}
.drawer-brand::before{
  content:"";position:absolute;width:176px;height:176px;border-radius:50%;pointer-events:none;
  border:1px solid rgba(255,209,0,.14);box-shadow:0 0 28px rgba(255,209,0,.1);
}
html[data-theme="light"] .drawer-brand{
  background:radial-gradient(circle at 50% 48%,rgba(255,203,0,.16),transparent 60%),
             linear-gradient(155deg,rgba(255,255,255,.94),rgba(244,250,246,.75));
  box-shadow:var(--inner-highlight),0 12px 26px rgba(32,73,59,.1);
}
html[data-theme="light"] .drawer-brand::before{border-color:rgba(189,143,0,.2);box-shadow:0 0 28px rgba(255,203,0,.1)}
.seu-emblem{
  position:relative;z-index:1;display:block;width:166px;height:166px;object-fit:contain;
  user-select:none;-webkit-user-drag:none;pointer-events:none;filter:drop-shadow(0 10px 18px rgba(0,0,0,.28));
}
html[data-theme="light"] .seu-emblem{filter:drop-shadow(0 10px 18px rgba(32,73,59,.2))}
.drawer-footer{position:relative;padding:12px;border-top:1px solid var(--glass-border)}
.theme-btn{
  display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:42px;
  border:1px solid var(--glass-border);border-radius:14px;background:var(--surface);color:var(--text-2);
  font-size:12.5px;font-weight:600;cursor:pointer;transition:all .28s var(--spring);
}
.theme-btn:hover{border-color:var(--glass-border-strong);background:var(--surface-2);transform:translateY(-1px)}
.theme-btn:active{transform:scale(.97)}
.theme-icon{font-size:16px;color:var(--accent)}
.main{
  position:relative;flex:1;min-width:0;display:flex;flex-direction:column;overflow:hidden;
  background:linear-gradient(150deg,var(--surface),rgba(8,19,16,.32));
  border:1px solid var(--glass-border);border-radius:var(--radius-xl);
  box-shadow:var(--shadow),var(--inner-highlight);backdrop-filter:blur(24px) saturate(135%);
  -webkit-backdrop-filter:blur(24px) saturate(135%);view-transition-name:app-main;
}
html[data-theme="light"] .main{background:linear-gradient(150deg,rgba(255,255,255,.72),rgba(255,255,255,.38))}
.header{
  position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between;gap:16px;
  min-height:66px;padding:12px 22px;border-bottom:1px solid var(--glass-border);
  background:linear-gradient(180deg,var(--surface-2),transparent);view-transition-name:app-header;
}
.crumb{color:var(--muted);font-size:12.5px;white-space:nowrap}
.crumb b{color:var(--text);font-weight:700}
.header-right{display:flex;align-items:center;gap:9px;flex-wrap:wrap;justify-content:flex-end}
.clock{color:var(--muted);font-family:var(--mono);font-size:11.5px;font-variant-numeric:tabular-nums}
.status-dot{display:inline-flex;align-items:center;gap:7px;color:var(--accent);font-size:11.5px;font-weight:650;white-space:nowrap}
.status-dot .dot{width:7px;height:7px;border-radius:50%;background:currentColor;box-shadow:0 0 0 0 rgba(94,224,181,.5);animation:dotPulse 2.2s infinite}
@keyframes dotPulse{0%{box-shadow:0 0 0 0 rgba(94,224,181,.45)}70%{box-shadow:0 0 0 7px rgba(94,224,181,0)}100%{box-shadow:0 0 0 0 rgba(94,224,181,0)}}
.btn{
  display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:38px;padding:8px 15px;
  border:1px solid transparent;border-radius:13px;font-size:12.5px;font-weight:700;line-height:1.2;
  white-space:nowrap;cursor:pointer;transition:transform .3s var(--spring),background .25s var(--ease),border-color .25s var(--ease),box-shadow .25s var(--ease);
}
.btn:hover{transform:translateY(-1px)}
.btn:active{transform:scale(.96)}
.btn-primary{color:var(--accent-ink);background:linear-gradient(145deg,var(--accent),var(--accent-2));box-shadow:0 8px 22px rgba(10,164,124,.24),inset 0 1px 0 rgba(255,255,255,.4)}
.btn-primary:hover{box-shadow:0 12px 28px rgba(10,164,124,.32),inset 0 1px 0 rgba(255,255,255,.45)}
.btn-ghost{color:var(--text-2);background:var(--surface);border-color:var(--glass-border);box-shadow:var(--inner-highlight)}
.btn-ghost:hover{color:var(--accent);border-color:var(--glass-border-strong);background:var(--surface-2)}
.content{position:relative;flex:1;min-height:0;overflow-y:auto;overflow-x:hidden;padding:24px;scroll-behavior:smooth;scrollbar-gutter:stable}
.view{display:none}
.view.active{display:block}
.view.active>*{animation:viewItemIn .62s var(--smooth) both;animation-delay:calc(var(--stagger,0)*45ms)}
@keyframes viewItemIn{from{opacity:0;transform:translateY(14px) scale(.992)}to{opacity:1;transform:none}}
.section-title{display:flex;align-items:center;gap:9px;margin:0 0 16px;font-size:17px;font-weight:750;letter-spacing:-.02em;flex-wrap:wrap}
.section-title .h-icon{color:var(--accent);font-size:19px}
.section-title .hint{color:var(--muted);font-size:11.5px;font-weight:450;letter-spacing:0}

/* 仪表盘行星主视觉 */
.orbit-hero{
  position:relative;isolation:isolate;display:grid;grid-template-columns:minmax(0,1.35fr) minmax(280px,.65fr);
  gap:20px;min-height:246px;margin-bottom:18px;padding:30px 32px;overflow:hidden;
  border:1px solid var(--glass-border);border-radius:var(--radius-lg);
  background:radial-gradient(circle at 78% 45%,rgba(94,224,181,.16),transparent 34%),linear-gradient(135deg,var(--surface-2),var(--surface));
  box-shadow:var(--shadow-soft),var(--inner-highlight);backdrop-filter:blur(24px);-webkit-backdrop-filter:blur(24px);
}
.orbit-hero::after{content:"";position:absolute;inset:auto -10% -55% 35%;height:120%;border-radius:50%;background:radial-gradient(circle,rgba(94,224,181,.12),transparent 62%);z-index:-1}
.orbit-copy{position:relative;z-index:2;display:flex;flex-direction:column;justify-content:center;align-items:flex-start}
.eyebrow{display:inline-flex;align-items:center;gap:7px;color:var(--accent);font-size:10px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}
.eyebrow::before{content:"";width:18px;height:1px;background:currentColor}
.orbit-copy h2{margin:12px 0 10px;font-size:clamp(25px,3vw,38px);line-height:1.18;letter-spacing:-.045em;font-weight:800}
.orbit-copy h2 em{font-style:normal;color:var(--accent);background:linear-gradient(100deg,var(--accent),var(--accent-3));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.orbit-copy p{max-width:580px;margin:0;color:var(--muted);font-size:13px;line-height:1.75}
.hero-actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:20px}
.hero-stats{display:flex;gap:22px;margin-top:22px;flex-wrap:wrap}
.hero-stat{display:flex;flex-direction:column;gap:2px}
.hero-stat b{font-size:19px;line-height:1.1;font-variant-numeric:tabular-nums}
.hero-stat span{color:var(--muted);font-size:10.5px}
.planet-system{position:relative;align-self:center;justify-self:center;width:250px;height:250px;perspective:800px}
.planet-glow{position:absolute;inset:18%;border-radius:50%;background:radial-gradient(circle at 35% 30%,rgba(186,247,223,.9),var(--accent) 26%,var(--accent-2) 58%,#023d30 100%);box-shadow:0 0 50px rgba(94,224,181,.36),0 0 110px rgba(10,164,124,.22),inset -18px -20px 38px rgba(0,0,0,.42),inset 8px 8px 20px rgba(255,255,255,.22);animation:planetBreathe 7s var(--ease) infinite}
.planet-glow::before{content:"";position:absolute;inset:0;border-radius:50%;background:radial-gradient(circle at 30% 24%,rgba(255,255,255,.5),transparent 18%),radial-gradient(circle at 68% 70%,rgba(0,0,0,.22),transparent 30%)}
.planet-glow::after{content:"";position:absolute;left:12%;top:58%;width:80%;height:10%;border-radius:50%;background:rgba(2,49,38,.2);filter:blur(5px);transform:rotate(-8deg)}
.planet-ring{position:absolute;left:50%;top:50%;width:100%;height:38%;border:10px solid rgba(186,247,223,.34);border-left-color:rgba(186,247,223,.08);border-bottom-color:rgba(94,224,181,.18);border-radius:50%;transform:translate(-50%,-50%) rotate(-24deg);box-shadow:0 0 18px rgba(94,224,181,.18),inset 0 0 12px rgba(255,255,255,.12)}
.planet-ring.back{clip-path:inset(0 0 50% 0);animation:ringWobble 9s var(--ease) infinite}
.planet-ring.front{clip-path:inset(50% 0 0 0);animation:ringWobble 9s var(--ease) infinite reverse}
.planet-moon{position:absolute;width:13px;height:13px;border-radius:50%;background:linear-gradient(145deg,#eafff7,var(--accent));box-shadow:0 0 16px rgba(94,224,181,.7)}
.planet-moon.one{right:2%;top:24%;animation:moonOrbitOne 12s var(--smooth) infinite}
.planet-moon.two{left:7%;bottom:15%;width:7px;height:7px;opacity:.7;animation:moonOrbitTwo 16s var(--smooth) infinite}
@keyframes planetBreathe{0%,100%{transform:translateY(0) scale(1)}50%{transform:translateY(-5px) scale(1.025)}}
@keyframes ringWobble{0%,100%{transform:translate(-50%,-50%) rotate(-24deg) scaleX(1)}50%{transform:translate(-50%,-50%) rotate(-19deg) scaleX(1.035)}}
@keyframes moonOrbitOne{0%,100%{transform:translate(0,0)}50%{transform:translate(-14px,18px)}}
@keyframes moonOrbitTwo{0%,100%{transform:translate(0,0)}50%{transform:translate(18px,-12px)}}

/* Bento 与通用面板 */
.bento{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px}
.span-2{grid-column:span 2}.span-3{grid-column:span 3}.span-6{grid-column:span 6}
.panel{
  position:relative;display:flex;flex-direction:column;gap:9px;min-width:0;padding:19px;
  background:linear-gradient(145deg,var(--surface-2),var(--surface));border:1px solid var(--glass-border);
  border-radius:var(--radius);box-shadow:var(--shadow-soft),var(--inner-highlight);
  backdrop-filter:blur(18px) saturate(135%);-webkit-backdrop-filter:blur(18px) saturate(135%);
  transition:transform .38s var(--spring),box-shadow .38s var(--spring),border-color .25s var(--ease);
}
.panel:hover{transform:translateY(-3px);border-color:var(--glass-border-strong);box-shadow:0 18px 42px rgba(0,0,0,.2),var(--inner-highlight)}
html[data-theme="light"] .panel:hover{box-shadow:var(--shadow),var(--inner-highlight)}
.panel h3{display:flex;align-items:center;gap:7px;margin:0;color:var(--muted);font-size:12px;font-weight:700;letter-spacing:.02em}
.panel h3 .h-icon{font-size:15px;color:var(--accent)}
.panel .kpi{color:var(--text);font-size:34px;font-weight:800;line-height:1.05;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.panel .kpi small{color:var(--muted);font-size:12px;font-weight:600;letter-spacing:0}
.panel .sub{color:var(--muted);font-size:11.5px;line-height:1.6}
.panel .kpi.danger{color:var(--danger)}.panel .kpi.yellow{color:var(--warning)}
.panel-list{display:flex;flex-direction:column;gap:2px;flex:1;min-width:0}
.mini{display:flex;align-items:center;gap:8px;min-width:0;padding:7px 2px;border-bottom:1px solid var(--glass-border);font-size:12.5px}
.mini:last-child{border-bottom:0}
.mini .ic{display:inline-flex;flex:0 0 auto;color:var(--accent);font-size:14px}
.mini .name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mini .dl{flex:0 0 auto;color:var(--danger);font-size:11px;font-weight:650}
.mini .ok{flex:0 0 auto;color:var(--accent);font-size:11px;font-weight:650}
.mini .muted{flex:0 0 auto;color:var(--muted);font-size:11px}
.mini .warn{flex:0 0 auto;color:var(--warning);font-size:11px;font-weight:650}
.tag,.mini-tag{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border:1px solid rgba(94,224,181,.16);border-radius:999px;background:rgba(94,224,181,.1);color:var(--accent);font-size:10.5px;font-weight:750;line-height:1.5;white-space:nowrap}
.tag.y,.mini-tag.y{border-color:rgba(244,201,93,.2);background:rgba(244,201,93,.1);color:var(--warning)}
.tag.r,.mini-tag.r{border-color:rgba(255,129,120,.2);background:rgba(255,129,120,.1);color:var(--danger)}
.tags{display:flex;gap:5px;flex-wrap:wrap}
.bar{height:7px;border-radius:999px;background:rgba(127,160,146,.14);overflow:hidden}
.bar i{display:block;height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--accent-2),var(--accent));width:0;transition:width .9s var(--smooth)}
.bar.y i{background:linear-gradient(90deg,var(--accent),var(--warning))}

/* 表格 */
.table-wrap{position:relative;background:linear-gradient(145deg,var(--surface-2),var(--surface));border:1px solid var(--glass-border);border-radius:var(--radius);box-shadow:var(--shadow-soft),var(--inner-highlight);overflow:hidden;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{position:sticky;top:0;z-index:1;padding:12px 15px;color:var(--muted);font-weight:650;text-align:left;white-space:nowrap;border-bottom:1px solid var(--glass-border);background:var(--surface-3);backdrop-filter:blur(16px)}
td{padding:11px 15px;border-bottom:1px solid var(--glass-border);vertical-align:top}
tr:last-child td{border-bottom:0}
tbody tr{transition:background .2s var(--ease)}
tbody tr:hover{background:rgba(94,224,181,.055)}
.mono{font-family:var(--mono);font-size:11.5px;font-variant-numeric:tabular-nums}
td.err-cell{max-width:360px;color:var(--muted);white-space:normal;word-break:break-word;line-height:1.55}
.op{min-height:32px;padding:5px 10px;border:1px solid var(--glass-border);border-radius:10px;background:var(--surface);color:var(--text-2);font-size:11px;font-weight:650;cursor:pointer;transition:all .28s var(--spring)}
.op:hover{border-color:var(--glass-border-strong);color:var(--accent);transform:translateY(-1px)}
.op:active{transform:scale(.95)}
.op.danger{border-color:rgba(255,129,120,.16);background:rgba(255,129,120,.1);color:var(--danger)}
.op.danger:hover{border-color:var(--danger)}

/* 筛选与表单 */
.filter-bar{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:14px}
.fchip{min-height:36px;padding:7px 14px;border:1px solid var(--glass-border);border-radius:999px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:650;cursor:pointer;transition:all .3s var(--spring)}
.fchip:hover{color:var(--text);border-color:var(--glass-border-strong);transform:translateY(-1px)}
.fchip:active{transform:scale(.95)}
.fchip.active{color:var(--accent-ink);background:linear-gradient(145deg,var(--accent),var(--accent-2));border-color:transparent;box-shadow:0 7px 18px rgba(10,164,124,.2)}
.sub-form{display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin-top:14px}
.sub-form input,.sub-form select,.ctl input[type=text],.ctl input[type=password],.ctl input[type=number],.ctl select,.list-row input,.prior-row input,.college-row input,.rule-row input,.rule-row select,.src-row input[type=number],.yaml-editor{
  min-height:40px;padding:9px 12px;border:1px solid var(--glass-border);border-radius:12px;background:var(--surface);color:var(--text);font-size:12.5px;
  transition:border-color .22s var(--ease),box-shadow .22s var(--ease),background .22s var(--ease);
}
.sub-form input{min-width:130px}
.sub-form input:focus,.sub-form select:focus,.ctl input:focus,.ctl select:focus,.list-row input:focus,.prior-row input:focus,.college-row input:focus,.rule-row input:focus,.rule-row select:focus,.src-row input:focus,.yaml-editor:focus{outline:0;border-color:var(--accent);box-shadow:0 0 0 4px rgba(94,224,181,.12);background:var(--surface-2)}
input::placeholder,textarea::placeholder{color:var(--muted-2)}
.rule-list{display:flex;flex-direction:column;gap:11px;flex:1}
.rule{display:flex;align-items:flex-start;gap:10px;color:var(--text-2);font-size:12.5px}
.r-num{display:grid;place-items:center;width:24px;height:24px;flex:0 0 auto;border:1px solid rgba(94,224,181,.18);border-radius:8px;background:rgba(94,224,181,.1);color:var(--accent);font-size:10.5px;font-weight:800}
.cfg-item{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 2px;border-bottom:1px solid var(--glass-border);font-size:12.5px}
.cfg-item:last-child{border-bottom:0}
.cfg-item .key{color:var(--muted)}
pre.cfg-body{padding:12px;border:1px solid var(--glass-border);border-radius:12px;background:var(--surface);color:var(--text-2);font-family:var(--mono);font-size:11px;white-space:pre-wrap;word-break:break-all;max-height:220px;overflow:auto}

/* 配置页 */
.cfg-section{position:relative;margin-bottom:14px;padding:18px 20px;background:linear-gradient(145deg,var(--surface-2),var(--surface));border:1px solid var(--glass-border);border-radius:var(--radius);box-shadow:var(--shadow-soft),var(--inner-highlight);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
.cfg-section>h2{display:flex;align-items:center;gap:8px;margin:0 0 8px;font-size:14px;font-weight:750}
.cfg-section>h2 small{color:var(--muted);font-size:11px;font-weight:450}
.cfg-row{display:grid;grid-template-columns:230px minmax(0,1fr);gap:16px;align-items:center;padding:13px 0;border-bottom:1px dashed var(--glass-border)}
.cfg-row:last-child{border-bottom:0;padding-bottom:2px}
.cfg-label{color:var(--text-2);font-size:13px;font-weight:650}
.cfg-label small{display:block;margin-top:3px;color:var(--muted);font-size:11px;font-weight:450;line-height:1.55}
.ctl{display:flex;flex-wrap:wrap;align-items:center;gap:8px;min-width:0}
.opt{display:inline-flex;align-items:center;gap:7px;min-height:38px;padding:8px 11px;border:1px solid var(--glass-border);border-radius:12px;background:var(--surface);color:var(--muted);font-size:12.5px;cursor:pointer;user-select:none;transition:all .28s var(--spring)}
.opt:hover{border-color:var(--glass-border-strong);color:var(--text)}
.opt:has(input:checked){border-color:rgba(94,224,181,.34);background:rgba(94,224,181,.12);color:var(--accent);font-weight:650}
.opt input{accent-color:var(--accent)}
.switch{position:relative;display:inline-flex;width:46px;height:27px;flex:0 0 auto}
.switch input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
.switch span{position:absolute;inset:0;border-radius:999px;background:rgba(127,160,146,.26);box-shadow:inset 0 1px 3px rgba(0,0,0,.16);transition:background .3s var(--ease);pointer-events:none}
.switch span::before{content:"";position:absolute;left:3px;top:3px;width:21px;height:21px;border-radius:50%;background:#fff;box-shadow:0 2px 7px rgba(0,0,0,.24);transition:transform .42s var(--spring)}
.switch input:checked+span{background:linear-gradient(145deg,var(--accent),var(--accent-2))}
.switch input:checked+span::before{transform:translateX(19px)}
.switch input:focus-visible+span{outline:2px solid var(--accent);outline-offset:3px}
.slider{display:flex;align-items:center;gap:11px;flex:1;min-width:210px}
.slider input[type=range]{flex:1;accent-color:var(--accent)}
.slider output{min-width:76px;color:var(--accent);font-family:var(--mono);font-size:12px;text-align:right}
.src-row{display:grid;grid-template-columns:minmax(0,1fr) 90px 100px;gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--glass-border)}
.src-row:last-child{border-bottom:0}
.src-name{font-size:12.5px;font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.src-kind{margin-left:6px;color:var(--muted);font-size:10.5px;font-weight:450}
.list-row{display:grid;grid-template-columns:110px minmax(0,1fr) 160px 34px;gap:8px;align-items:center;margin-bottom:7px}
.list-row input{min-width:0;width:100%}
.del{display:grid;place-items:center;width:34px;height:34px;border:1px solid rgba(255,129,120,.14);border-radius:10px;background:rgba(255,129,120,.1);color:var(--danger);font-size:17px;cursor:pointer;transition:all .28s var(--spring)}
.del:hover{background:rgba(255,129,120,.18);border-color:var(--danger);transform:rotate(6deg)}
.del:active{transform:scale(.92)}
.yaml-editor{width:100%;min-height:230px;resize:vertical;font-family:var(--mono);font-size:11.5px;line-height:1.6;white-space:pre}
details.cfg-section summary{cursor:pointer;font-size:14px;font-weight:750;list-style:none}
details.cfg-section summary::-webkit-details-marker{display:none}
details.cfg-section summary::before{content:"›";display:inline-block;margin-right:8px;color:var(--accent);font-size:20px;line-height:1;transform:rotate(0);transition:transform .3s var(--spring)}
details.cfg-section[open] summary::before{transform:rotate(90deg)}
.cfg-section-toggle{margin-left:auto;display:flex;gap:7px}
.cfg-section-toggle .btn{min-height:32px;padding:5px 10px;font-size:11px}
.tree-cat-editor,.group-card,.college-card{margin-bottom:10px;padding:13px;border:1px solid var(--glass-border);border-radius:16px;background:var(--surface)}
.tree-cat-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tree-cat-head .cfg-label{min-width:150px}
.group-card summary,.college-card summary{cursor:pointer;font-size:13px;font-weight:750;list-style:none}
.group-card summary::-webkit-details-marker,.college-card summary::-webkit-details-marker{display:none}
.group-card summary::before,.college-card summary::before{content:"›";display:inline-block;margin-right:7px;color:var(--accent);font-size:18px;transition:transform .3s var(--spring)}
.group-card[open] summary::before,.college-card[open] summary::before{transform:rotate(90deg)}
.prior-row{display:grid;grid-template-columns:150px minmax(0,1fr) 34px;gap:8px;align-items:center;margin-bottom:7px}
.college-row{display:grid;grid-template-columns:80px minmax(0,1fr) minmax(0,1.4fr) minmax(0,1fr) 34px;gap:8px;align-items:center}
.college-cats{display:grid;grid-template-columns:150px minmax(0,1fr);gap:8px;align-items:center;margin-top:10px}
.college-secondary{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;color:var(--text-2);font-size:13px;font-weight:650}
.college-secondary small{width:100%;color:var(--muted);font-size:11px;font-weight:450}
.college-secondary input{flex:1;min-width:200px}
.hier-cats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;width:100%;min-width:0}
.hier-cat{min-width:0;border:1px solid var(--glass-border);border-radius:12px;background:var(--surface);overflow:hidden}
.hier-cat>summary{padding:5px;cursor:pointer;list-style:none}
.hier-cat>summary::-webkit-details-marker{display:none}
.hier-cat>summary::before{content:"›";display:inline-block;margin-right:5px;color:var(--accent);transition:transform .3s var(--spring)}
.hier-cat[open]>summary::before{transform:rotate(90deg)}
.hier-cat>summary .opt{width:100%;border:0;background:transparent}
.hier-children{display:flex;flex-wrap:wrap;gap:6px;padding:7px;border-top:1px dashed var(--glass-border)}
.hier-child{min-width:0;font-size:12px;overflow-wrap:anywhere}
.hier-child small{color:var(--muted);font-weight:450}
.hier-child input:disabled{opacity:.45}
.secondary-row{grid-template-columns:130px 150px minmax(0,1fr) 34px}
.secondary-row input{width:100%}
.rule-row{display:grid;grid-template-columns:110px 80px 60px 100px minmax(0,1fr) minmax(0,1fr) 34px;gap:6px;align-items:center;margin-bottom:7px}
.rule-row input,.rule-row select,.prior-row input,.college-row input{width:100%;min-width:0}
.cfg-section h3{margin:16px 0 9px;color:var(--muted);font-size:12.5px;font-weight:750}
.settings-bar{position:sticky;bottom:0;z-index:5;display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:14px 0 2px;background:linear-gradient(180deg,transparent,var(--bg) 46%)}
.dirty-badge{margin-right:auto;color:var(--warning);font-size:11px;opacity:0;transform:translateY(4px);transition:all .3s var(--spring)}
.dirty-badge.show{opacity:1;transform:none}
.footer{position:relative;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 22px;border-top:1px solid var(--glass-border);color:var(--muted);font-size:10.5px;flex-wrap:wrap}
.footer .hash{font-family:var(--mono)}
.toast{position:fixed;left:50%;bottom:28px;z-index:9999;max-width:min(520px,calc(100vw - 32px));padding:11px 18px;border:1px solid var(--glass-border-strong);border-radius:14px;background:var(--surface-3);color:var(--text);font-size:13px;box-shadow:var(--shadow);backdrop-filter:blur(22px);opacity:0;pointer-events:none;transform:translate(-50%,18px) scale(.96);transition:opacity .28s var(--ease),transform .42s var(--spring)}
.toast.show{opacity:1;transform:translate(-50%,0) scale(1)}
::-webkit-scrollbar{width:9px;height:9px}
::-webkit-scrollbar-thumb{border:2px solid transparent;border-radius:999px;background:rgba(127,160,146,.32);background-clip:padding-box}
::-webkit-scrollbar-thumb:hover{background:rgba(94,224,181,.5);background-clip:padding-box}
::-webkit-scrollbar-track{background:transparent}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}

/* View Transitions：共享外壳不闪，内容连续过渡 */
::view-transition-old(root){animation:vtOut .18s var(--ease) both}
::view-transition-new(root){animation:vtIn .5s var(--smooth) both}
::view-transition-old(orbital-backdrop),::view-transition-new(orbital-backdrop),::view-transition-old(app-drawer),::view-transition-new(app-drawer),::view-transition-old(app-header),::view-transition-new(app-header){animation:none;mix-blend-mode:normal}
@keyframes vtOut{to{opacity:0;transform:scale(.995)}}
@keyframes vtIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}

/* 响应式：窄屏底部玻璃导航 */
@media(max-width:1100px){
  .orbit-hero{grid-template-columns:minmax(0,1fr) 220px;padding:26px}
  .planet-system{width:220px;height:220px}
  .bento{grid-template-columns:repeat(4,minmax(0,1fr))}
  .span-2{grid-column:span 2}.span-3{grid-column:span 2}.span-6{grid-column:span 4}
}
@media(max-width:900px){
  .app{display:block;padding:0;height:100dvh}
  .drawer{position:fixed;left:12px;right:12px;bottom:12px;z-index:50;width:auto;height:72px;flex-direction:row;align-items:stretch;border-radius:24px;padding:6px}
  .drawer-header,.drawer-footer{display:none}
  .drawer-nav{display:flex;align-items:center;gap:3px;width:100%;padding:0;overflow-x:auto;overflow-y:hidden;scrollbar-width:none}
  .drawer-nav::-webkit-scrollbar{display:none}
  .drawer-nav .grp{display:none}
  .drawer-brand{display:none}
  .nav-item{width:auto;min-width:58px;min-height:56px;margin:0;padding:7px 9px;flex-direction:column;justify-content:center;gap:3px;border-radius:17px;font-size:10px;text-align:center}
  .nav-item .ic{width:20px;height:20px;font-size:19px}
  .nav-item:hover{transform:none}
  .nav-item.active::after{right:7px;top:7px;width:4px;height:4px}
  .nav-item .badge{display:none}
  .main{height:calc(100dvh - 96px);margin:0 0 96px;border-radius:0;border-left:0;border-right:0}
  .header{min-height:58px;padding:10px 16px}
  .content{padding:18px 16px 26px}
  .orbit-hero{grid-template-columns:1fr;min-height:0;padding:24px}
  .planet-system{position:absolute;right:-34px;top:18px;width:210px;height:210px;opacity:.32;pointer-events:none}
  .orbit-copy{max-width:82%}
  .hero-stats{gap:18px}
  .bento{grid-template-columns:repeat(2,minmax(0,1fr))}
  .span-2,.span-3,.span-6{grid-column:span 2}
  .panel{padding:17px}
  .footer{padding:8px 16px}
}
@media(max-width:620px){
  .header-right .clock{display:none}
  .header .btn{min-width:38px;padding:8px 10px}
  .header .btn .btn-label{display:none}
  .crumb{font-size:11.5px}
  .content{padding:16px 12px 24px}
  .orbit-hero{padding:22px 20px;border-radius:24px}
  .orbit-copy{max-width:100%}
  .orbit-copy h2{font-size:27px}
  .planet-system{right:-70px;top:-10px;opacity:.2}
  .hero-actions .btn{flex:1}
  .bento{grid-template-columns:1fr;gap:11px}
  .span-2,.span-3,.span-6{grid-column:span 1}
  .cfg-row{grid-template-columns:1fr;gap:7px}
  .src-row{grid-template-columns:minmax(0,1fr) 70px 92px}
  .list-row{grid-template-columns:minmax(0,1fr) 34px}
  .list-row input{grid-column:1}
  .list-row .del{grid-column:2;grid-row:1/5}
  .prior-row{grid-template-columns:minmax(0,1fr) 34px}
  .prior-row>.hier-cats{grid-column:1/-1;grid-row:2}
  .college-row{grid-template-columns:minmax(0,1fr) 34px}
  .college-row>input{grid-column:1}
  .college-row>.del{grid-column:2;grid-row:1/5}
  .college-cats,.hier-cats{grid-template-columns:1fr}
  .secondary-row{grid-template-columns:minmax(0,1fr) 34px}
  .secondary-row>input{grid-column:1}
  .secondary-row>.del{grid-column:2;grid-row:1/4}
  .rule-row{grid-template-columns:minmax(0,1fr) minmax(0,1fr) 34px}
  .rule-row input,.rule-row select{grid-column:span 1}
  .rule-row .del{grid-column:3;grid-row:1/5}
  .settings-bar{flex-wrap:wrap}
  .settings-bar .btn{flex:1}
  .table-wrap{overflow-x:auto}
  table{min-width:680px}
  .footer span:last-child{display:none}
}
@media(prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.001ms !important;animation-iteration-count:1 !important;transition-duration:.001ms !important;scroll-behavior:auto !important}
  .view.active>*{animation:none !important}
}
"""


HARMONY_REVIEW_CSS = r"""
/* ── 审核页纳入统一玻璃设计系统 ── */
.rv{
  --rv-canvas:transparent;--rv-canvas-subtle:var(--surface);--rv-surface:var(--surface);
  --rv-hover:var(--surface-2);--rv-ink-950:var(--text);--rv-ink-900:var(--text-2);
  --rv-ink-700:var(--text-2);--rv-ink-600:var(--muted);--rv-ink-500:var(--muted);
  --rv-ink-400:var(--muted-2);--rv-ink-300:var(--glass-border-strong);--rv-ink-200:var(--glass-border);--rv-ink-100:var(--surface);
  --rv-solid:var(--accent);--rv-solid-hover:var(--accent-2);--rv-on-solid:var(--accent-ink);
  --rv-accent:var(--accent);--rv-accent-solid:var(--accent-2);--rv-brand-subtle:rgba(94,224,181,.1);
  --rv-brand-border:rgba(94,224,181,.22);--rv-pass:var(--accent);--rv-pass-subtle:rgba(94,224,181,.09);--rv-pass-border:rgba(94,224,181,.2);
  --rv-warn:var(--warning);--rv-warn-subtle:rgba(244,201,93,.09);--rv-warn-border:rgba(244,201,93,.2);
  --rv-fail:var(--danger);--rv-fail-subtle:rgba(255,129,120,.09);--rv-fail-border:rgba(255,129,120,.2);
  --rv-mono:var(--mono);font-family:var(--font);gap:18px;
}
html[data-theme="light"] .rv{
  --rv-brand-subtle:rgba(7,139,104,.08);--rv-brand-border:rgba(7,139,104,.18);
  --rv-pass-subtle:rgba(7,139,104,.08);--rv-pass-border:rgba(7,139,104,.18);
  --rv-warn-subtle:rgba(169,104,0,.08);--rv-warn-border:rgba(169,104,0,.18);
  --rv-fail-subtle:rgba(216,75,67,.08);--rv-fail-border:rgba(216,75,67,.18);
}
.rv-head{padding:2px 2px 4px}
.rv-h1{font-size:25px;font-weight:800;letter-spacing:-.035em}
.rv-sub{color:var(--muted);font-size:12.5px;line-height:1.7}
.rv-panel,.rv-layer,.rv-job,.rv-result,.rv-correct,.rv-health,.rv-switch-row,.rv-toolbar,.rv-hot-line,.rv-stat,.rv-metric,.rv-empty{
  border:1px solid var(--glass-border);border-radius:var(--radius);background:linear-gradient(145deg,var(--surface-2),var(--surface));
  box-shadow:var(--shadow-soft),var(--inner-highlight);backdrop-filter:blur(18px) saturate(135%);-webkit-backdrop-filter:blur(18px) saturate(135%);
}
.rv-panel{position:relative;padding:20px;overflow:hidden}
.rv-layer{padding:18px}
.rv-job,.rv-result,.rv-correct,.rv-health,.rv-switch-row,.rv-toolbar,.rv-hot-line{border-radius:16px}
.rv-stat,.rv-metric,.rv-empty{border-radius:13px}
.rv-logo{width:44px;height:44px;border-radius:15px;color:var(--accent);background:linear-gradient(145deg,rgba(94,224,181,.18),rgba(94,224,181,.05));border:1px solid var(--rv-brand-border)}
.rv-card-title,.rv-section-title,.rv-row-title{color:var(--text)}
.rv-section-title{font-size:15px;font-weight:750}
.rv-pill{border-radius:999px;padding:3px 9px;font-weight:700}
.rv-chip{border-radius:999px;padding:2px 8px}
.rv-btn{min-height:40px;padding:0 15px;border-radius:13px;font-weight:700;transition:transform .3s var(--spring),background .25s var(--ease),border-color .25s var(--ease),box-shadow .25s var(--ease)}
.rv-btn:hover{transform:translateY(-1px)}
.rv-btn:active{transform:scale(.96)}
.rv-btn-primary{background:linear-gradient(145deg,var(--accent),var(--accent-2));border-color:transparent;box-shadow:0 8px 20px rgba(10,164,124,.22)}
.rv-btn-primary:hover{background:linear-gradient(145deg,var(--accent),var(--accent-2));border-color:transparent;box-shadow:0 11px 24px rgba(10,164,124,.3)}
.rv-btn-danger{border-radius:13px}
.rv-text-btn{min-height:36px;color:var(--accent);font-weight:650}
.rv-input,.rv-select{height:40px;border-radius:12px;background:var(--surface);font-size:12.5px;transition:all .25s var(--ease)}
.rv-input:focus,.rv-select:focus,.rv-textarea:focus{outline:0;border-color:var(--accent);box-shadow:0 0 0 4px rgba(94,224,181,.12)}
.rv-textarea{border-radius:14px;background:var(--surface);line-height:1.7}
.rv-range{accent-color:var(--accent)}
.rv-switch{width:46px;height:27px;background:rgba(127,160,146,.26)}
.rv-switch::after{left:3px;top:3px;width:21px;height:21px;transition:transform .42s var(--spring)}
.rv-switch[aria-checked="true"]{background:linear-gradient(145deg,var(--accent),var(--accent-2))}
.rv-switch[aria-checked="true"]::after{transform:translateX(19px)}
.rv-switch-row:hover{border-color:var(--glass-border-strong);background:var(--surface-2)}
.rv-seg{border-radius:14px;background:var(--surface);overflow:hidden}
.rv-seg button{min-height:38px;border-radius:0;font-weight:650;transition:all .28s var(--spring)}
.rv-seg button:active{transform:scale(.96)}
.rv-seg button.is-active{background:rgba(94,224,181,.13);color:var(--accent)}
.rv-tabs{gap:5px;border-bottom:0}
.rv-tab{min-height:42px;padding:0 14px;border:1px solid transparent;border-radius:13px;font-weight:650;transition:all .3s var(--spring)}
.rv-tab:hover{background:var(--surface)}
.rv-tab[aria-selected="true"]{border-color:var(--rv-brand-border);background:rgba(94,224,181,.11);color:var(--accent)}
.rv-toolbar{background:var(--surface)}
.rv-bar,.rv-mini-bar,.rv-dist-bar{background:rgba(127,160,146,.16)}
.rv-bar-fill{background:linear-gradient(90deg,var(--accent-2),var(--accent));transition:width .5s var(--smooth)}
.rv-pulse::after{animation-duration:2.2s}
.rv-line{border-bottom-color:var(--glass-border)}
.rv-job-line,.rv-result-row,.rv-flow-error,.rv-error-line{border-radius:11px}
.rv-health-action{border-radius:10px;background:var(--surface)}
.rv-toast{border:1px solid var(--glass-border-strong);border-radius:14px;background:var(--surface-3);color:var(--text);box-shadow:var(--shadow);backdrop-filter:blur(22px);transition:opacity .28s var(--ease),transform .42s var(--spring)}
.rv-toast.show{transform:translate(-50%,0) scale(1)}
.rv-enter{animation:rvHarmonyEnter .58s var(--smooth) both}
@keyframes rvHarmonyEnter{from{opacity:0;transform:translateY(10px) scale(.995)}to{opacity:1;transform:none}}
@media(max-width:760px){
  .rv-panel{padding:16px}
  .rv-layer{padding:15px}
  .rv-h1{font-size:22px}
}
"""


HARMONY_JS = r"""
(function () {
  'use strict';

  var root = document.documentElement;
  var motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  var themeQuery = window.matchMedia('(prefers-color-scheme: dark)');
  var themeKey = 'seu_alert-theme';

  function icon(name, size) {
    var s = Number(size) || 16;
    return '<svg class="h-icon" style="width:' + s + 'px;height:' + s + 'px" viewBox="0 0 24 24" aria-hidden="true"><use href="#h-' + name + '"></use></svg>';
  }

  function hydrateIcons(scope) {
    var list = (scope || document).querySelectorAll('[data-icon]');
    for (var i = 0; i < list.length; i++) {
      var el = list[i];
      if (el.getAttribute('data-icon-done')) continue;
      el.innerHTML = icon(el.getAttribute('data-icon'), el.getAttribute('data-icon-size') || 16);
      el.setAttribute('data-icon-done', '1');
    }
  }

  function savedTheme() {
    try { return localStorage.getItem(themeKey); } catch (e) { return null; }
  }

  function applyTheme(theme, persist) {
    theme = theme === 'light' ? 'light' : 'dark';
    root.dataset.theme = theme;
    if (persist !== false) { try { localStorage.setItem(themeKey, theme); } catch (e) {} }
    var btn = document.getElementById('themeToggle');
    if (btn) {
      btn.innerHTML = '<span class="theme-icon">' + icon(theme === 'dark' ? 'moon' : 'sun', 16) + '</span><span>' + (theme === 'dark' ? '深色模式' : '浅色模式') + '</span>';
      btn.setAttribute('aria-label', theme === 'dark' ? '切换到浅色模式' : '切换到深色模式');
      btn.setAttribute('title', theme === 'dark' ? '切换到浅色模式' : '切换到深色模式');
    }
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#050b0a' : '#eef5f1');
  }

  function stagger(scope) {
    if (motionQuery.matches) return;
    var host = scope || document.querySelector('.view.active');
    if (!host) return;
    var items = host.querySelectorAll(':scope > .orbit-hero, :scope > .bento, :scope > .section-title, :scope > .table-wrap, :scope > .filter-bar, :scope > .cfg-section, :scope > .rv > .rv-panel');
    for (var i = 0; i < items.length; i++) items[i].style.setProperty('--stagger', String(i));
  }

  function transition(update) {
    if (document.startViewTransition && !motionQuery.matches) {
      try { document.startViewTransition(update); return; } catch (e) {}
    }
    update();
  }

  function pointerGlow(e) {
    if (motionQuery.matches) return;
    var card = e.target.closest ? e.target.closest('.panel, .rv-panel, .orbit-hero, .cfg-section') : null;
    if (!card) return;
    var rect = card.getBoundingClientRect();
    card.style.setProperty('--pointer-x', (e.clientX - rect.left) + 'px');
    card.style.setProperty('--pointer-y', (e.clientY - rect.top) + 'px');
  }

  window.hIcon = icon;
  window.harmonyTransition = transition;
  window.harmonyStagger = stagger;
  window.harmonyApplyTheme = applyTheme;

  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('#themeToggle')) {
      transition(function () { applyTheme(root.dataset.theme === 'dark' ? 'light' : 'dark', true); });
    }
  });
  document.addEventListener('pointermove', pointerGlow, { passive: true });
  document.addEventListener('DOMContentLoaded', function () {
    hydrateIcons(document);
    applyTheme(root.dataset.theme || (themeQuery.matches ? 'dark' : 'light'), false);
  });
  if (document.readyState !== 'loading') hydrateIcons(document);

  var requestedTheme = null;
  try { requestedTheme = new URLSearchParams(window.location.search).get('theme'); } catch (e) {}
  applyTheme(requestedTheme || savedTheme() || (themeQuery.matches ? 'dark' : 'light'), false);
  if (themeQuery.addEventListener) {
    themeQuery.addEventListener('change', function (e) { if (!savedTheme()) applyTheme(e.matches ? 'dark' : 'light', false); });
  }
})();
"""
