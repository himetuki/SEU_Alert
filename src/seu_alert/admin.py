"""后台管理界面（ADR-026 升级）：Flask API + 自包含单页（无构建、无外部静态文件）。

面向对象：校内运营人员（校内用户）。焦点能力：人文讲座/劳动教育等源的监控状态、
订阅管理（群 × 类别）、手动触发扫描、PushPlus 测试推送、配置概览（脱敏）。

前端视觉基因（哈希种子组）：
  94f3664b → cockpit-drawer（暗色驾驶舱骨架 + 脉冲呼吸）
  07985f25 → bento-dashboard（bento 信息面板，一目了然）
色系沿用东大黄绿：#057C66 #2CB497 #ddd000 #231815。

"只打基础"：可改的配置仍在 config/*.yml 与 .env；本页负责运行态操作。

    python -m seu_alert.admin          # 开发运行
    seu_alert.exe                      # 便携版（PyInstaller one-dir）
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hmac
import ipaddress
import os
import re
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from flask import Flask, jsonify, request, send_file

from .config import (
    CATS,
    ConfigError,
    Settings,
    load_subscriptions,
    load_web_sources,
    runtime_root,
)
from .deliver.pushplus import DeliverError, PushPlusDeliverer
from .adapters.web.errors import friendly_error
from . import settings_io
from .admin_review import (ReviewAdmin, register_routes as register_review_routes,
                           same_origin)
from .review_page import REVIEW_CSS, REVIEW_HTML, REVIEW_JS
from .ui_brand import SEU_EMBLEM_DATA_URI
from .ui_theme import (HARMONY_CSS, HARMONY_JS, HARMONY_REVIEW_CSS,
                       ICON_SPRITE, ORBIT_BACKDROP)
from .yamlio import atomic_write_yaml

_SECRET_RE = re.compile(r"((?:sk_|token|password|secret|api_key)\S*)\s*[:=]\s*\S+",
                        re.IGNORECASE)


def _mask(text: str) -> str:
    return _SECRET_RE.sub(lambda m: f"{m.group(1)}: ***（已隐藏）", text)


# ---------------------------------------------------------------- HTML 页面

_PAGE_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#050b0a">
<title>SEU 消息集散 · 后台管理</title>
<!----HARMONY_JS---->
<style>
:root{
  --bg:#0a1a16; --panel:#0d241f; --panel2:#0f2d26; --card:#103029;
  --border:#1a3a31; --text:#c8e6db; --muted:#7fbfa8;
  --accent:#2CB497; --accent2:#057C66; --yellow:#ddd000; --danger:#f87171;
  --shadow:0 4px 20px rgba(0,0,0,.25); --radius:12px; --pulse:6000ms;
}
html[data-theme="light"]{
  --bg:#f0f5f0; --panel:#ffffff; --panel2:#f7faf7; --card:#ffffff;
  --border:#d8e4d8; --text:#231815; --muted:#7a8a7a;
  --accent:#057C66; --accent2:#2CB497; --yellow:#ddd000; --danger:#d64541;
  --shadow:0 2px 12px rgba(5,124,102,.08);
}
*{box-sizing:border-box;margin:0;padding:0}
body{
  font-family:"Source Han Sans CN","Microsoft YaHei",system-ui,sans-serif;
  background:var(--bg);color:var(--text);line-height:1.6;
  height:100vh;display:flex;flex-direction:column;overflow:hidden;
  transition:background .3s,color .3s;
}
.pulse-glow{
  position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(circle at 12% -10%,rgba(44,180,151,.07),transparent 42%),
             radial-gradient(circle at 88% 90%,rgba(5,124,102,.05),transparent 40%);
  animation:breathe var(--pulse) ease-in-out infinite;
}
@keyframes breathe{0%,100%{opacity:.55;transform:scale(1)}50%{opacity:1;transform:scale(1.08)}}
.app{position:relative;z-index:1;display:flex;flex:1;overflow:hidden}

/* 侧栏（驾驶舱抽屉） */
.drawer{
  width:216px;background:var(--panel);border-right:1px solid var(--border);
  display:flex;flex-direction:column;flex-shrink:0;
}
.drawer-header{display:flex;align-items:center;gap:10px;padding:15px 16px;border-bottom:1px solid var(--border)}
.drawer-header .logo{
  width:32px;height:32px;border-radius:8px;flex-shrink:0;
  background:linear-gradient(135deg,var(--accent),var(--accent2));
  display:grid;place-items:center;font-size:17px;font-weight:900;color:#fff;
}
.drawer-header h1{font-size:14.5px;font-weight:700;letter-spacing:-.02em}
.drawer-nav{padding:10px;flex:1;overflow-y:auto}
.drawer-nav .grp{font-size:10px;color:var(--muted);letter-spacing:.1em;padding:10px 10px 4px;text-transform:uppercase}
.nav-item{
  display:flex;align-items:center;gap:10px;width:100%;
  padding:9px 12px;margin-bottom:2px;
  background:none;border:none;border-radius:8px;cursor:pointer;
  color:var(--muted);font-size:13.5px;text-align:left;
  transition:background .15s,color .15s;
}
.nav-item:hover{background:var(--panel2);color:var(--text)}
.nav-item.active{background:rgba(44,180,151,.16);color:var(--accent);font-weight:600}
.nav-item .ic{width:18px;text-align:center;flex-shrink:0}
.nav-item .badge{margin-left:auto;font-size:10px;background:rgba(248,113,113,.2);color:var(--danger);padding:1px 6px;border-radius:99px}
.drawer-footer{padding:12px;border-top:1px solid var(--border);display:flex;gap:8px}
.theme-btn{
  flex:1;padding:7px;border-radius:7px;font-size:12px;cursor:pointer;
  border:1px solid var(--border);background:var(--panel2);color:var(--muted);
  transition:border-color .15s,color .15s;
}
.theme-btn:hover{border-color:var(--accent);color:var(--accent)}

/* 主区 */
.main{flex:1;display:flex;flex-direction:column;overflow:hidden;min-width:0}
.header{
  height:52px;display:flex;align-items:center;justify-content:space-between;
  padding:0 18px;background:var(--panel);border-bottom:1px solid var(--border);flex-shrink:0;
}
.header .crumb{font-size:12.5px;color:var(--muted)}
.header .crumb b{color:var(--accent);font-weight:600}
.header-right{display:flex;align-items:center;gap:10px}
.clock{font-family:"JetBrains Mono","Consolas",monospace;font-size:12px;color:var(--muted)}
.status-dot{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;color:var(--accent)}
.status-dot .dot{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 0 rgba(44,180,151,.6);animation:dotPulse 2s infinite}
@keyframes dotPulse{0%{box-shadow:0 0 0 0 rgba(44,180,151,.5)}70%{box-shadow:0 0 0 8px rgba(44,180,151,0)}100%{box-shadow:0 0 0 0 rgba(44,180,151,0)}}
.btn{
  padding:7px 16px;border-radius:8px;font-size:12.5px;font-weight:600;cursor:pointer;
  border:1px solid transparent;transition:all .15s;white-space:nowrap;
}
.btn-primary{background:var(--accent);color:#fff}
.btn-primary:hover{background:var(--accent2)}
.btn-ghost{background:var(--panel2);color:var(--text);border-color:var(--border)}
.btn-ghost:hover{border-color:var(--accent);color:var(--accent)}

.content{flex:1;overflow-y:auto;padding:18px}
.view{display:none;animation:fadeIn .3s ease}
.view.active{display:block}
@keyframes fadeIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.section-title{font-size:15px;font-weight:700;margin:0 0 12px;display:flex;align-items:center;gap:8px}
.section-title .hint{font-size:11px;color:var(--muted);font-weight:400}

/* bento 信息面板 */
.bento{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}
.span-2{grid-column:span 2}.span-3{grid-column:span 3}.span-6{grid-column:span 6}
@media(max-width:1000px){.span-3{grid-column:span 6}.span-2{grid-column:span 3}}
@media(max-width:640px){.span-2{grid-column:span 6}}
.panel{
  background:var(--card);border:1px solid var(--border);border-radius:var(--radius);
  padding:16px;box-shadow:var(--shadow);
  display:flex;flex-direction:column;gap:8px;
  transition:transform .15s,box-shadow .15s;
}
.panel:hover{transform:translateY(-1px);box-shadow:0 6px 24px rgba(0,0,0,.18)}
.panel h3{font-size:12.5px;font-weight:700;color:var(--muted);letter-spacing:.02em}
.panel .kpi{font-size:32px;font-weight:800;color:var(--accent);line-height:1.1}
.panel .kpi small{font-size:13px;font-weight:600;color:var(--muted);margin-left:6px}
.panel .sub{font-size:11.5px;color:var(--muted)}
.panel .kpi.danger{color:var(--danger)}
.panel .kpi.yellow{color:var(--yellow)}
.panel-list{display:flex;flex-direction:column;gap:2px;flex:1}
.mini{display:flex;align-items:center;gap:8px;padding:5px 2px;font-size:12.5px;border-bottom:1px solid var(--border)}
.mini:last-child{border-bottom:none}
.mini .ic{flex-shrink:0}
.mini .name{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mini .dl{font-size:11px;color:var(--danger);flex-shrink:0}
.mini .ok{color:var(--accent);font-size:11px;flex-shrink:0}
.mini .muted{color:var(--muted);font-size:11px;flex-shrink:0}
.mini .warn{color:var(--yellow);font-size:11px;flex-shrink:0}
.tag{display:inline-block;padding:2px 8px;border-radius:5px;font-size:10.5px;font-weight:700;background:rgba(44,180,151,.14);color:var(--accent)}
.tag.y{background:rgba(221,208,0,.14);color:var(--yellow)}
.tag.r{background:rgba(248,113,113,.14);color:var(--danger)}
.tags{display:flex;gap:4px;flex-wrap:wrap}
.bar{height:6px;border-radius:99px;background:var(--panel2);overflow:hidden;margin-top:2px}
.bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,var(--accent2),var(--accent));width:0;transition:width .8s ease}
.bar.y i{background:linear-gradient(90deg,var(--accent),var(--yellow))}

.table-wrap{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);overflow:hidden;box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;padding:9px 14px;color:var(--muted);font-weight:500;border-bottom:1px solid var(--border);background:var(--panel2);white-space:nowrap}
td{padding:9px 14px;border-bottom:1px solid var(--border);vertical-align:top}
tr:last-child td{border-bottom:none}
tbody tr{transition:background .12s}
tbody tr:hover{background:var(--panel2)}
.mini-tag{display:inline-block;padding:1px 7px;border-radius:4px;font-size:10.5px;background:rgba(44,180,151,.13);color:var(--accent);font-weight:600;margin-right:4px}
.mono{font-family:"JetBrains Mono","Consolas",monospace;font-size:11.5px}
td.err-cell{max-width:340px;white-space:normal;word-break:break-word;color:var(--muted);line-height:1.5}
.op{padding:3px 9px;border-radius:5px;font-size:11px;cursor:pointer;border:1px solid var(--border);background:var(--panel2);color:var(--text);transition:all .12s}
.op:hover{border-color:var(--accent);color:var(--accent)}
.op.danger{border-color:transparent;background:rgba(248,113,113,.14);color:var(--danger)}
.op.danger:hover{border-color:var(--danger)}

.filter-bar{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.fchip{padding:5px 14px;border-radius:99px;font-size:12px;cursor:pointer;border:1px solid var(--border);background:var(--card);color:var(--muted);transition:all .12s}
.fchip:hover{border-color:var(--accent);color:var(--accent)}
.fchip.active{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
.sub-form{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:12px}
.sub-form input,.sub-form select{
  padding:8px 12px;border:1px solid var(--border);border-radius:8px;font-size:12.5px;
  background:var(--panel2);color:var(--text);min-width:120px;
}
.sub-form input:focus,.sub-form select:focus{outline:none;border-color:var(--accent)}
.rule-list{display:flex;flex-direction:column;gap:10px}
.rule{display:flex;gap:10px;align-items:flex-start;font-size:12.5px}
.rule .r-num{width:20px;height:20px;border-radius:50%;background:rgba(44,180,151,.15);color:var(--accent);display:grid;place-items:center;font-size:10.5px;font-weight:700;flex-shrink:0;margin-top:1px}
.cfg-item{display:flex;align-items:center;justify-content:space-between;padding:9px 2px;border-bottom:1px solid var(--border);font-size:12.5px;gap:12px}
.cfg-item:last-child{border-bottom:none}
.cfg-item .key{color:var(--muted);flex-shrink:0}
pre.cfg-body{background:var(--panel2);border:1px solid var(--border);border-radius:8px;padding:10px;font-size:11px;overflow:auto;max-height:200px;white-space:pre-wrap;word-break:break-all;font-family:"JetBrains Mono","Consolas",monospace;color:var(--text)}

/* ── 传统配置表单 ── */
.cfg-section{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:16px 18px;box-shadow:var(--shadow);margin-bottom:14px}
.cfg-section>h2{font-size:14px;font-weight:700;margin:0 0 6px;display:flex;align-items:center;gap:8px}
.cfg-section>h2 small{font-size:11px;color:var(--muted);font-weight:400}
.cfg-row{display:grid;grid-template-columns:230px 1fr;gap:16px;padding:12px 0;border-bottom:1px dashed var(--border);align-items:center}
.cfg-row:last-child{border-bottom:none;padding-bottom:2px}
.cfg-label{font-size:13px;font-weight:600}
.cfg-label small{display:block;font-weight:400;color:var(--muted);font-size:11px;margin-top:2px;line-height:1.5}
.ctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.ctl input[type=text],.ctl input[type=password],.ctl input[type=number],.ctl select{
  padding:8px 12px;border:1px solid var(--border);border-radius:8px;
  background:var(--panel2);color:var(--text);font-size:12.5px;min-width:130px;
}
.ctl input:focus,.ctl select:focus{outline:none;border-color:var(--accent)}
.opt{display:inline-flex;align-items:center;gap:6px;padding:7px 12px;border:1px solid var(--border);border-radius:8px;background:var(--panel2);font-size:12.5px;cursor:pointer;user-select:none}
.opt:has(input:checked){border-color:var(--accent);background:rgba(44,180,151,.14);color:var(--accent);font-weight:600}
.opt input{accent-color:var(--accent)}
.switch{position:relative;display:inline-block;width:42px;height:24px;flex-shrink:0}
.switch input{opacity:0;width:0;height:0}
.switch span{position:absolute;inset:0;background:var(--border);border-radius:99px;transition:.2s;cursor:pointer}
.switch span::before{content:"";position:absolute;width:18px;height:18px;left:3px;top:3px;background:#fff;border-radius:50%;transition:.2s}
.switch input:checked+span{background:var(--accent)}
.switch input:checked+span::before{transform:translateX(18px)}
.slider{display:flex;align-items:center;gap:10px;flex:1;min-width:200px}
.slider input[type=range]{flex:1;accent-color:var(--accent)}
.slider output{min-width:72px;text-align:right;font-family:"JetBrains Mono","Consolas",monospace;font-size:12px;color:var(--accent)}
.src-row{display:grid;grid-template-columns:1fr 90px 96px;gap:12px;align-items:center;padding:9px 0;border-bottom:1px solid var(--border)}
.src-row:last-child{border-bottom:none}
.src-row .src-name{font-size:12.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.src-row .src-kind{font-size:10.5px;color:var(--muted);font-weight:400;margin-left:6px}
.src-row input[type=number]{width:100%;padding:6px 8px;border:1px solid var(--border);border-radius:6px;background:var(--panel2);color:var(--text);font-size:12px}
.list-row{display:grid;grid-template-columns:110px 1fr 160px 34px;gap:8px;align-items:center;margin-bottom:6px}
.list-row input{padding:6px 8px;border:1px solid var(--border);border-radius:6px;background:var(--panel2);color:var(--text);font-size:12px;min-width:0}
.list-row .del{width:30px;height:30px;border-radius:6px;border:1px solid transparent;background:rgba(248,113,113,.14);color:var(--danger);cursor:pointer;font-size:14px}
.yaml-editor{width:100%;min-height:220px;background:var(--panel2);border:1px solid var(--border);border-radius:8px;padding:10px;color:var(--text);font-family:"JetBrains Mono","Consolas",monospace;font-size:11.5px;line-height:1.5;white-space:pre;overflow:auto;resize:vertical}
details.cfg-section summary{cursor:pointer;font-weight:700;font-size:14px;list-style:none}
details.cfg-section summary::-webkit-details-marker{display:none}
details.cfg-section summary::before{content:"▸ ";color:var(--accent)}
details.cfg-section[open] summary::before{content:"▾ "}
.cfg-section[open]{padding-bottom:16px}
.cfg-section-toggle{margin-left:auto;display:flex;gap:6px}
.cfg-section-toggle .btn{padding:3px 9px;font-size:11px}
.tree-cat-editor{border:1px solid var(--border);border-radius:10px;padding:12px;margin-bottom:10px;background:var(--panel2)}
.tree-cat-editor .cfg-row{align-items:flex-start}
.tree-cat-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tree-cat-head .cfg-label{min-width:150px}
.group-card{border:1px solid var(--border);border-radius:10px;padding:10px 12px;margin-bottom:8px;background:var(--panel2)}
.group-card summary{cursor:pointer;font-weight:700;font-size:13px;list-style:none}
.group-card summary::-webkit-details-marker{display:none}
.group-card summary::before{content:"▸ ";color:var(--accent)}
.group-card[open] summary::before{content:"▾ "}
.prior-row{display:grid;grid-template-columns:150px 1fr 34px;gap:8px;align-items:center;margin-bottom:6px}
.college-card{border:1px solid var(--border);border-radius:10px;padding:10px 12px;margin-bottom:8px;background:var(--panel2)}
.college-row{display:grid;grid-template-columns:80px 1fr 1.4fr 1fr 34px;gap:8px;align-items:center}
.college-cats{display:grid;grid-template-columns:150px 1fr;gap:8px;align-items:center;margin-top:10px}
.college-secondary{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;font-size:13px;font-weight:600}
.college-secondary small{width:100%;color:var(--muted);font-size:11px;font-weight:400}
.college-secondary input{flex:1;min-width:200px;padding:6px 8px;border:1px solid var(--border);border-radius:6px;background:var(--panel2);color:var(--text);font-size:12px}
.hier-cats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;width:100%;min-width:0}
.hier-cat{border:1px solid var(--border);border-radius:8px;background:var(--panel2);min-width:0}
.hier-cat>summary{cursor:pointer;padding:5px;list-style:none}
.hier-cat>summary::-webkit-details-marker{display:none}
.hier-cat>summary::before{content:"▸ ";color:var(--accent)}
.hier-cat[open]>summary::before{content:"▾ "}
.hier-cat>summary .opt{width:100%}
.hier-children{display:flex;flex-wrap:wrap;gap:6px;padding:5px;border-top:1px dashed var(--border)}
.hier-child{font-size:12px;min-width:0;overflow-wrap:anywhere}
.hier-child small{color:var(--muted);font-weight:400}
.hier-child input:disabled{opacity:.45}
.secondary-row{grid-template-columns:130px 150px 1fr 34px}
.secondary-row input{width:100%}
.rule-row{display:grid;grid-template-columns:110px 80px 60px 100px 1fr 1fr 34px;gap:6px;align-items:center;margin-bottom:6px}
.rule-row input,.rule-row select,.prior-row input,.college-row input{padding:6px 8px;border:1px solid var(--border);border-radius:6px;background:var(--panel2);color:var(--text);font-size:12px;min-width:0}
.cfg-section h3{font-size:12.5px;color:var(--muted);margin:14px 0 8px;font-weight:700}
.settings-bar{position:sticky;bottom:0;display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:12px 0 2px;background:linear-gradient(180deg,transparent,var(--bg) 40%);z-index:5}
.dirty-badge{font-size:11px;color:var(--yellow);margin-right:auto;opacity:0;transition:opacity .2s}
.dirty-badge.show{opacity:1}
@media(max-width:760px){
  .cfg-row{grid-template-columns:1fr;gap:6px}
  .src-row{grid-template-columns:1fr 70px 90px}
  .prior-row{grid-template-columns:1fr 34px}
  .prior-row>.hier-cats{grid-column:1/-1;grid-row:2}
  .college-row{grid-template-columns:1fr 34px}
  .college-row>input{grid-column:1}
  .college-row>.del{grid-column:2;grid-row:1/5}
  .college-cats{grid-template-columns:1fr}
  .hier-cats{grid-template-columns:1fr}
  .secondary-row{grid-template-columns:1fr 34px}
  .secondary-row>input{grid-column:1}
  .secondary-row>.del{grid-column:2;grid-row:1/4}
}
.footer{
  display:flex;align-items:center;justify-content:space-between;gap:10px;
  padding:7px 18px;background:var(--panel);border-top:1px solid var(--border);
  font-size:11px;color:var(--muted);flex-shrink:0;flex-wrap:wrap;
}
.footer .hash{font-family:"JetBrains Mono","Consolas",monospace}
.toast{
  position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);
  background:var(--accent);color:#fff;padding:10px 20px;border-radius:9px;
  font-size:13px;z-index:999;opacity:0;pointer-events:none;
  transition:opacity .25s,transform .25s;box-shadow:0 6px 24px rgba(0,0,0,.3);
}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
::-webkit-scrollbar{width:8px;height:8px}
::-webkit-scrollbar-thumb{background:var(--border);border-radius:99px}
::-webkit-scrollbar-track{background:transparent}

/* ── 窄屏：侧栏改为顶部横向导航条（整站外壳，各视图共用）── */
@media(max-width:900px){
  .app{flex-direction:column}
  .drawer{width:100%;height:auto;flex-direction:row;align-items:stretch;border-right:none;border-bottom:1px solid var(--border)}
  .drawer-header{padding:8px 10px;border-bottom:none;flex-shrink:0}
  .drawer-header h1{display:none}                      /* 窄屏只留 logo */
  .drawer-nav{display:flex;align-items:center;gap:2px;flex:1;min-width:0;padding:6px;
              overflow-x:auto;overflow-y:hidden;scrollbar-width:none}
  .drawer-nav::-webkit-scrollbar{display:none}
  .drawer-nav .grp{display:none}                       /* 分组标签让位给按钮 */
  .nav-item{width:auto;margin-bottom:0;white-space:nowrap;padding:7px 10px}
  .nav-item .badge{display:none}
  .drawer-footer{border-top:none;border-left:1px solid var(--border);padding:6px;flex-shrink:0}
  .theme-btn{white-space:nowrap;padding:6px 10px}
  .header{height:auto;min-height:48px;padding:8px 12px;flex-wrap:wrap;gap:6px 10px}
  .content{padding:12px}
  .bento{grid-template-columns:1fr}
  .span-2,.span-3,.span-6{grid-column:span 1}
  .table-wrap{overflow-x:auto}
  .section-title{flex-wrap:wrap}
  .footer{padding:6px 12px}
  .settings-bar{flex-wrap:wrap}
}
@media(max-width:520px){
  .drawer-header{display:none}
  .header .clock{display:none}
}
/*--HARMONY_CSS--*/
/*--REVIEW_CSS--*/
/*--HARMONY_REVIEW_CSS--*/
</style>
</head>
<body>
<!----ICON_SPRITE---->
<!----ORBIT_BACKDROP---->
<a class="skip-link" href="#mainContent">跳到主要内容</a>

<div class="pulse-glow"></div>

<div class="app">

  <aside class="drawer" aria-label="主导航">
    <div class="drawer-header">
      <div class="logo"><span data-icon="planet" data-icon-size="25"></span></div>
      <div><h1>SEU 消息集散</h1><small>Mission Control</small></div>
    </div>
    <nav class="drawer-nav" id="drawerNav">
      <div class="grp">概览</div>
      <button class="nav-item active" data-view="dashboard"><span class="ic" data-icon="dashboard"></span><span>仪表盘</span></button>
      <button class="nav-item" data-view="reminders"><span class="ic" data-icon="bell"></span><span>提醒调度</span><span class="badge" id="badgeUrgent">·</span></button>
      <button class="nav-item" data-view="stream"><span class="ic" data-icon="stream"></span><span>最近信息流</span></button>
      <div class="grp">管理</div>
      <button class="nav-item" data-view="sources"><span class="ic" data-icon="radar"></span><span>采集源</span></button>
      <button class="nav-item" data-view="subscriptions"><span class="ic" data-icon="users"></span><span>订阅管理</span></button>
      <!----REVIEW_NAV---->
      <div class="grp">系统</div>
      <button class="nav-item" data-view="config"><span class="ic" data-icon="settings"></span><span>配置概览</span></button>
    </nav>
    <div class="drawer-brand">
      <img class="seu-emblem" src="<!----SEU_EMBLEM---->" alt="东南大学校标" width="166" height="166" draggable="false">
    </div>
    <div class="drawer-footer">
      <button class="theme-btn" id="themeToggle" type="button"><span class="theme-icon" data-icon="sun"></span><span>切换主题</span></button>
    </div>
  </aside>

  <main class="main" id="mainContent">
    <header class="header">
      <div class="crumb">后台管理 / <b id="crumbNow">仪表盘</b></div>
      <div class="header-right">
        <span class="status-dot"><span class="dot" id="dot"></span><span id="dotTxt">…</span></span>
        <span class="clock" id="clock">--:--:--</span>
        <button class="btn btn-ghost" id="btnRestart" title="按当前配置文件重建后台运行时（采集/分发/提醒），无需退出进程"><span data-icon="restart"></span><span class="btn-label">重启后端</span></button>
        <button class="btn btn-ghost" id="btnRefresh"><span data-icon="refresh"></span><span class="btn-label">刷新</span></button>
      </div>
    </header>

    <div class="content">

      <!-- ═══ 仪表盘 ═══ -->
      <section class="view active" id="view-dashboard">
        <div class="orbit-hero">
          <div class="orbit-copy">
            <span class="eyebrow">SEU Alert · Orbital Intelligence</span>
            <h2>让每条重要消息，<br><em>准时进入轨道。</em></h2>
            <p>多源信息正在汇聚。分类、匹配与提醒持续运行，把散落的校园通知送到真正需要它的人手中。</p>
            <div class="hero-actions">
              <button class="btn btn-primary" type="button" onclick="goView('review')"><span data-icon="brain"></span>进入 AI 审核</button>
              <button class="btn btn-ghost" type="button" onclick="goView('stream')"><span data-icon="stream"></span>查看信息流</button>
            </div>
            <div class="hero-stats">
              <div class="hero-stat"><b id="heroPassed">·</b><span>累计入库</span></div>
              <div class="hero-stat"><b id="heroUrgent">·</b><span>临期事项</span></div>
              <div class="hero-stat"><b id="heroSources">·</b><span>活跃采集源</span></div>
            </div>
          </div>
          <div class="planet-system" aria-hidden="true">
            <div class="planet-glow"></div>
            <div class="planet-ring back"></div>
            <div class="planet-ring front"></div>
            <span class="planet-moon one"></span>
            <span class="planet-moon two"></span>
          </div>
        </div>
        <div class="bento">
          <div class="panel span-2">
            <h3><span data-icon="inbox"></span>累计入库</h3>
            <div class="kpi" id="kpiPassed">·</div>
            <div class="sub">事件 <span id="kpiEvents">·</span> · 丢弃 <span id="kpiDropped">·</span> · fan-in <span id="kpiFanned">·</span></div>
            <div class="bar"><i id="barPassed" style="width:0"></i></div>
            <div class="sub">今日新增（近 30 条内）<b id="kpiToday">·</b></div>
          </div>
          <div class="panel">
            <h3><span data-icon="alert"></span>临期提醒</h3>
            <div class="kpi danger" id="kpiUrgent">·</div>
            <div class="sub">未来 7 天待触发 DDL</div>
          </div>
          <div class="panel">
            <h3><span data-icon="users"></span>订阅数</h3>
            <div class="kpi" id="kpiSubs">·</div>
            <div class="sub">订阅配置条数</div>
          </div>
          <div class="panel span-2">
            <h3><span data-icon="send"></span>分发模式</h3>
            <div class="kpi yellow" id="kpiMode" style="font-size:20px">·</div>
            <div class="sub">file / pushplus / qq</div>
          </div>

          <div class="panel span-2">
            <h3><span data-icon="radar"></span>采集源健康</h3>
            <div class="panel-list" id="srcHealth"><div class="mini muted">加载中…</div></div>
          </div>

          <div class="panel span-2">
            <h3><span data-icon="layers"></span>分类分布（近 30 条）</h3>
            <div class="panel-list" id="catDist"><div class="mini muted">加载中…</div></div>
          </div>

          <div class="panel span-2">
            <h3><span data-icon="clock"></span>临期 DDL 轨道</h3>
            <div class="panel-list" id="ddlTrack"><div class="mini muted">加载中…</div></div>
          </div>

          <div class="panel span-6">
            <h3><span data-icon="sparkles"></span>最新信息 · <span style="font-weight:400">近 4 条</span></h3>
            <div class="panel-list" id="latestList"><div class="mini muted">加载中…</div></div>
          </div>
        </div>
      </section>

      <!-- ═══ 采集源 ═══ -->
      <section class="view" id="view-sources">
        <div class="section-title"><span data-icon="radar"></span>监控源</div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>源</th><th>方式</th><th>状态</th><th>上次扫描</th><th>累计新增</th><th>错误</th><th></th></tr></thead>
            <tbody id="sourcesBody"></tbody>
          </table>
        </div>
        <div class="panel" style="margin-top:12px">
          <div class="sub">💡 采集源在 <span class="mono">config/web-sources.yml</span> 配置，<span class="mono">enabled: false</span> 的源不参与轮询。讲座模块只监控、不代预约、不抢票。</div>
        </div>
      </section>

      <!-- ═══ 最近信息流 ═══ -->
      <section class="view" id="view-stream">
        <div class="section-title"><span data-icon="stream"></span>最近信息流 <span class="hint">类别：作业 考试 竞赛 科研 交流 讲座 任务 通知</span></div>
        <div class="filter-bar" id="filterBar"><button class="fchip active" data-filter="all">全部</button></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>时间</th><th>类别</th><th>题目</th><th>来源群</th><th>截止</th></tr></thead>
            <tbody id="streamBody"></tbody>
          </table>
        </div>
      </section>

      <!-- ═══ 提醒调度 ═══ -->
      <section class="view" id="view-reminders">
        <div class="section-title"><span data-icon="bell"></span>临期提醒调度 <span class="hint">带 DDL 的通知在截止前多轮提醒，到点即发、不重复发</span></div>
        <div class="bento">
          <div class="panel span-2">
            <h3><span data-icon="clock"></span>已排程</h3>
            <div class="kpi" id="rScheduled">·</div>
            <div class="sub">reminders 表累计写入</div>
          </div>
          <div class="panel">
            <h3><span data-icon="send"></span>已发送</h3>
            <div class="kpi" id="rSent">·</div>
            <div class="sub">提醒已送达</div>
          </div>
          <div class="panel">
            <h3><span data-icon="alert"></span>发送错误</h3>
            <div class="kpi danger" id="rErrors">·</div>
            <div class="sub">分发失败次数</div>
          </div>
          <div class="panel span-3">
            <h3><span data-icon="activity"></span>触发机制</h3>
            <div class="rule-list">
              <div class="rule"><span class="r-num">1</span><div><b>截止前 24h</b>：首轮提醒，推送「即将截止」摘要 + 直达链接。</div></div>
              <div class="rule"><span class="r-num">2</span><div><b>截止前 3h</b>：末轮提醒，高优先级强调，仅发一次。</div></div>
              <div class="rule"><span class="r-num">3</span><div><b>免打扰时段</b>内的触发顺延到下一个可发送窗口，不丢提醒。</div></div>
              <div class="rule"><span class="r-num">4</span><div>轮询调度为 <b>每分钟 tick</b>，检查 DDL 与发送状态，幂等去重。</div></div>
            </div>
          </div>
          <div class="panel span-3">
            <h3><span data-icon="clock"></span>未来 7 天 DDL 轨道</h3>
            <div class="panel-list" id="ddlTrackFull"><div class="mini muted">加载中…</div></div>
          </div>
        </div>
      </section>

      <!-- ═══ 订阅管理 ═══ -->
      <section class="view" id="view-subscriptions">
        <div class="section-title"><span data-icon="users"></span>订阅管理（群 × 类别） <span class="hint">保存后自动重启后台并生效</span></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>用户</th><th>群</th><th>类别</th><th>免打扰</th><th>粒度</th><th></th></tr></thead>
            <tbody id="subsBody"></tbody>
          </table>
        </div>
        <div class="panel" style="margin-top:14px">
          <h3><span data-icon="plus"></span>添加 / 修改订阅</h3>
          <div class="sub-form">
            <input id="fQq" aria-label="用户 QQ" placeholder="用户 QQ">
            <input id="fGroups" aria-label="群名或群号，逗号分隔" placeholder="群名 / 群号，逗号分隔" style="min-width:200px">
            <input id="fCats" aria-label="类别，逗号分隔" placeholder="类别，逗号分隔（如 讲座,任务）" style="min-width:200px">
            <select id="fGran" aria-label="订阅粒度"><option value="digest">Digest</option><option value="instant">即时</option></select>
            <button class="btn btn-primary" onclick="saveSub()">添加订阅</button>
          </div>
          <div class="sub" style="margin-top:10px">类别可选：作业 考试 竞赛 科研 交流 讲座 任务 通知；群名须与「配置概览」中画像群一致。</div>
        </div>
      </section>

      <!-- ═══ 配置概览 ═══ -->
      <section class="view" id="view-config">
        <div class="section-title"><span data-icon="settings"></span>配置 <span class="hint">全量配置；保存后自动重启后台并生效，密钥留空表示保持原值</span><span class="cfg-section-toggle"><button type="button" class="btn btn-ghost" onclick="setConfigSections(true)">全部展开</button><button type="button" class="btn btn-ghost" onclick="setConfigSections(false)">全部收起</button></span></div>
        <div id="settingsForm">

          <!-- .env 全量字段：按 schema 动态渲染 -->
          <div id="envSections"></div>

          <details class="cfg-section" data-config-section="sources"><summary><span data-icon="radar"></span>采集源 <small>开关控制是否轮询；间隔 60–86400 秒</small></summary>
            <div id="sSources"></div>
          </details>

          <details class="cfg-section" data-config-section="wechat"><summary><span data-icon="file"></span>公众号账号 <small>key 用于群标识；group_id 可并入讲座频道</small></summary>
            <div id="sWechatAccounts"></div>
            <button class="btn btn-ghost" style="margin-top:8px" onclick="addWx()">＋ 添加公众号</button>
            <div class="cfg-row" style="margin-top:8px">
              <div class="cfg-label">提取层</div>
              <div class="ctl" id="sWechatLayer">
                <label class="opt"><input type="radio" name="wechatLayer" value="big"> 大模型</label>
                <label class="opt"><input type="radio" name="wechatLayer" value="small"> 小模型</label>
              </div>
            </div>
            <div class="cfg-row">
              <div class="cfg-label">扫描间隔<small>秒（60–86400，建议 ≥900）</small></div>
              <div class="ctl"><input id="sWechatInterval" type="number" min="60" max="86400" step="60" style="width:140px"></div>
            </div>
          </details>

          <details class="cfg-section" data-config-section="jwc"><summary><span data-icon="file"></span>教务处栏目 <small>id 用于去重键；name 是推送【栏目】前缀</small></summary>
            <div class="cfg-row">
              <div class="cfg-label">Base URL</div>
              <div class="ctl"><input id="sJwcBase" type="text" style="min-width:280px"></div>
            </div>
            <div id="sJwcColumns"></div>
            <button class="btn btn-ghost" style="margin-top:8px" onclick="addJwc()">＋ 添加栏目</button>
          </details>

          <details class="cfg-section" data-config-section="lecture-site"><summary><span data-icon="bell"></span>讲座网站栏目 <small>文化素质教育 / 六朝松大师讲堂 等</small></summary>
            <div class="cfg-row">
              <div class="cfg-label">频道</div>
              <div class="ctl">
                <input id="sLsGroupId" type="text" placeholder="web-lecture" style="width:150px">
                <input id="sLsGroupName" type="text" placeholder="人文讲座" style="min-width:180px">
              </div>
            </div>
            <div id="sLsColumns"></div>
            <button class="btn btn-ghost" style="margin-top:8px" onclick="addLs()">＋ 添加栏目</button>
          </details>

          <details class="cfg-section" data-config-section="labor"><summary><span data-icon="settings"></span>劳动教育过滤 <small>逗号分隔；白名单空 = 不限</small></summary>
            <div class="cfg-row">
              <div class="cfg-label">地点白名单</div>
              <div class="ctl"><input id="sLaborLoc" type="text" style="min-width:300px" placeholder="如 九龙湖,四牌楼"></div>
            </div>
            <div class="cfg-row">
              <div class="cfg-label">类别黑名单</div>
              <div class="ctl"><input id="sLaborCat" type="text" style="min-width:300px" placeholder="如 讲座,活动"></div>
            </div>
          </details>

          <details class="cfg-section" data-config-section="lectures"><summary><span data-icon="bell"></span>人文讲座预约 <small>只监控标题含关键词的讲座，空 = 全部</small></summary>
            <div class="cfg-row">
              <div class="cfg-label">关键词</div>
              <div class="ctl"><input id="sLectureKeyword" type="text" placeholder="空 = 全部" style="min-width:260px"></div>
            </div>
          </details>

          <details class="cfg-section" data-config-section="push-test"><summary><span data-icon="send"></span>推送测试 <small>发一条测试消息验证通道</small></summary>
            <div class="cfg-row">
              <div class="cfg-label">测试推送</div>
              <div class="ctl">
                <input id="tQq" placeholder="接收人 QQ" style="min-width:130px">
                <input id="tToken" placeholder="临时 token（可空）" style="min-width:170px">
                <button class="btn btn-primary" onclick="testPush()">发送测试</button>
              </div>
            </div>
          </details>

          <details class="cfg-section" id="sec-groups" data-config-section="groups"><summary><span data-icon="users"></span>群画像 <small>groups.yml · 群号 / 类型 / 类别先验 / 角色 / 发送者过滤</small></summary>
            <div id="sGroups"></div>
            <button class="btn btn-ghost" style="margin-top:8px" onclick="addGroup()">＋ 添加群</button>
            <h2 style="margin-top:16px">🎭 角色先验 <small>role_prior：角色 → 类别</small></h2>
            <div id="sRolePrior"></div>
            <button class="btn btn-ghost" style="margin-top:8px" onclick="addRolePrior()">＋ 添加角色</button>
          </details>

          <details class="cfg-section" id="sec-colleges" data-config-section="colleges"><summary><span data-icon="radar"></span>学院采集 <small>colleges.yml · 33 个学院列表页</small></summary>
            <div id="sColleges"></div>
            <button class="btn btn-ghost" style="margin-top:8px" onclick="addCollege()">＋ 添加学院</button>
          </details>

          <details class="cfg-section" id="sec-tree" data-config-section="tree"><summary><span data-icon="layers"></span>JEV 分类树 <small>tree.yml · 类别定义 / 阈值 / 分支 / 提取字段</small></summary>
            <div id="sTree"></div>
          </details>

          <details class="cfg-section" id="sec-cls" data-config-section="classification"><summary><span data-icon="brain"></span>规则分类树 <small>classification.yml · 规则 / 覆盖词 / 来源与频道白名单</small></summary>
            <div id="sCls"></div>
          </details>

          <div class="settings-bar">
            <span class="dirty-badge" id="dirtyBadge">● 有未保存的修改</span>
            <button class="btn btn-ghost" onclick="resetSettings()">重置默认</button>
            <button class="btn btn-ghost" onclick="cancelSettings()">取消</button>
            <button class="btn btn-primary" onclick="saveSettings()">保存</button>
            <button class="btn btn-primary" onclick="confirmSettings()">确定</button>
          </div>
        </div>
      </section>

      <!----REVIEW_VIEW---->
    </div>

    <footer class="footer">
      <span>SEU_Alert · 校园信息聚合与强提醒引擎</span>
      <span class="hash">HarmonyOS Next · Liquid Glass · AGPL-3.0</span>
    </footer>
  </main>
</div>

<div class="toast" id="toast"></div>

<script>
const $=id=>document.getElementById(id);
const hIcon=window.hIcon||((name,size)=>`<span class="h-icon" style="font-size:${size||16}px">◈</span>`);
const ZH={homework:"作业",exam:"考试",competition:"竞赛",research:"科研",exchange:"交流",
          lecture:"讲座",task:"任务",notice:"通知",chat:"闲聊"};
const CATMAP={"作业":"homework","考试":"exam","竞赛":"competition","科研":"research",
              "交流":"exchange","讲座":"lecture","任务":"task","通知":"notice"};
const CATORDER=["lecture","homework","exam","competition","research","exchange","task","notice"];
const VIEW_TITLES={dashboard:"仪表盘",reminders:"提醒调度",stream:"最近信息流",
                   sources:"采集源",subscriptions:"订阅管理",review:"AI 语义审核",
                   config:"配置概览"};
let state={items:[],subs:[],st:null};

function toast(t){
  const e=$("toast");e.textContent=t;e.classList.add("show");
  clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove("show"),2600);
}
function esc(s){
  return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}
async function api(p,opt){
  const ctl=new AbortController();
  const timer=setTimeout(()=>ctl.abort(),12000);
  try{
    const r=await fetch(p,Object.assign({headers:{"Content-Type":"application/json"}},opt,{signal:ctl.signal}));
    return await r.json();
  }catch(e){
    return {ok:false,error:e.name==="AbortError"?"请求超时（12s）":"网络异常"};
  }finally{clearTimeout(timer)}
}
function fmtTs(ts){
  return ts?new Date(ts*1000).toLocaleString("zh-CN",{hour12:false}):"—";
}
function catZH(c){return ZH[c]||c||"?"}
function dlTime(deadline){
  if(!deadline)return null;
  const t=new Date(deadline.replace(" ","T")).getTime();
  return isNaN(t)?null:t;
}
function hoursLeft(deadline){
  const t=dlTime(deadline);
  if(!t)return null;
  return (t-Date.now())/3600000;
}
function dlLabel(deadline){
  const h=hoursLeft(deadline);
  if(h==null)return "—";
  if(h<=0)return "已截止";
  if(h<48)return Math.round(h)+"h 后";
  return Math.round(h/24)+"d 后";
}
function isToday(ts){
  const d=new Date(ts*1000),n=new Date();
  return d.getFullYear()===n.getFullYear()&&d.getMonth()===n.getMonth()&&d.getDate()===n.getDate();
}

/* ═══ 视图切换（每个视图一个地址：#dashboard / #review …，刷新不丢） ═══ */
function resolveView(v){
  const name=String(v||"").replace(/^#?\\/?/,"");
  return Object.prototype.hasOwnProperty.call(VIEW_TITLES,name)?name:"dashboard";
}
function activateView(v,animate=true){
  const raw=String(v||"").replace(/^#?\\/?/,"");
  v=resolveView(raw);
  const apply=()=>{
    // 地址与视图保持一致：未知/空 hash 归一到 #dashboard，且不新增历史记录
    if(raw!==v){
      try{history.replaceState(null,"","#"+v)}catch(e){location.hash=v}
    }
    document.querySelectorAll(".nav-item").forEach(n=>{
      const on=n.dataset.view===v;
      n.classList.toggle("active",on);
      if(on)n.setAttribute("aria-current","page");else n.removeAttribute("aria-current");
    });
    document.querySelectorAll(".view").forEach(s=>s.classList.remove("active"));
    const sec=$("view-"+v);
    if(sec)sec.classList.add("active");
    $("crumbNow").textContent=VIEW_TITLES[v]||v;
    if(window.harmonyStagger)window.harmonyStagger(sec);
    if(v==="config")loadSettings();
  };
  if(animate&&window.harmonyTransition)window.harmonyTransition(apply);else apply();
  return v;
}
function goView(v){
  v=resolveView(v);
  if(location.hash==="#"+v)activateView(v);
  else location.hash=v;            // 变化由 hashchange 统一处理，浏览器前进/后退也一致
}
$("drawerNav").addEventListener("click",e=>{
  const btn=e.target.closest(".nav-item");
  if(!btn)return;
  goView(btn.dataset.view);
});
window.addEventListener("hashchange",()=>activateView(location.hash.slice(1)));

/* ═══ 时钟 ═══ */
setInterval(()=>{
  const d=new Date(),p=n=>String(n).padStart(2,"0");
  $("clock").textContent=p(d.getHours())+":"+p(d.getMinutes())+":"+p(d.getSeconds());
},1000);

/* 主题由 ui_theme.py 在 head 中提前初始化，避免首屏闪烁。 */

/* ═══ 仪表盘渲染 ═══ */
function renderDashboard(){
  const st=state.st,its=state.items,subs=state.subs;
  const rn=st.runner||{};
  $("kpiPassed").textContent=(rn.passed||0)+"";
  $("heroPassed").textContent=(rn.passed||0)+"";
  $("kpiEvents").textContent=rn.events||0;
  $("kpiDropped").textContent=rn.dropped||0;
  $("kpiFanned").textContent=rn.fan_in||0;
  $("kpiToday").textContent=its.filter(i=>isToday(i.created_at)).length+" 条";
  const maxP=Math.max(1,rn.passed||0);
  $("barPassed").style.width=Math.min(100,Math.round((rn.delivered||0)/maxP*100))+"%";
  // 未来 7 天待触发
  const urgent=its.filter(i=>{const h=hoursLeft(i.deadline);return h!=null&&h>0&&h<168;});
  $("kpiUrgent").textContent=urgent.length+"";
  $("heroUrgent").textContent=urgent.length+"";
  $("badgeUrgent").textContent=urgent.length||"";
  $("kpiSubs").textContent=(subs||[]).length+"";
  $("kpiMode").textContent=st.deliver_mode||"—";
  // 采集源健康
  const srcs=st.sources||[];
  $("heroSources").textContent=srcs.filter(s=>s.enabled!==false).length+"";
  $("srcHealth").innerHTML=srcs.length?srcs.slice(0,8).map(s=>{
    const pending=!!s.pending_restart;
    const bad=s.last_error||(s.errors>0);
    const txt=pending?"待重启":bad?"异常":"正常";
    return `<div class="mini"><span class="ic">${hIcon(s.enabled===false?"radar":pending?"clock":bad?"alert":"check",14)}</span>`+
      `<span class="name">${esc(s.name)}${s.enabled===false?' <span class="muted">（停用）</span>':""}</span>`+
      `<span class="${pending||bad?"warn":"ok"}">${txt}</span>`+
      `<span class="muted">${s.enabled===false?"—":fmtTs(s.last_scan_at)}</span></div>`;
  }).join(""):'<div class="mini muted">暂无监控源</div>';
  // 分类分布
  const cnt={};its.forEach(i=>{cnt[i.cat]=(cnt[i.cat]||0)+1});
  const max=Math.max(1,...Object.values(cnt));
  const keys=Object.keys(cnt).sort((a,b)=>(CATORDER.indexOf(a)<0?99:CATORDER.indexOf(a))-(CATORDER.indexOf(b)<0?99:CATORDER.indexOf(b)));
  $("catDist").innerHTML=keys.length?keys.map(k=>{
    const n=cnt[k];
    return `<div class="mini"><span class="ic">${catZH(k)}</span><span style="flex:1"></span>`+
      `<span class="ok">${n}</span><span style="width:60px;flex-shrink:0"><div class="bar"><i style="width:${Math.round(n/max*100)}%"></i></div></span></div>`;
  }).join(""):'<div class="mini muted">暂无数据</div>';
  // 临期 DDL 轨道
  const dls=its.filter(i=>hoursLeft(i.deadline)!=null&&hoursLeft(i.deadline)>0)
    .sort((a,b)=>dlTime(a.deadline)-dlTime(b.deadline)).slice(0,4);
  $("ddlTrack").innerHTML=dls.length?dls.map(i=>
    `<div class="mini"><span class="ic">${hIcon("clock",14)}</span><span class="name">${esc(i.title.slice(0,18))}</span>`+
    `<span class="dl">${dlLabel(i.deadline)}</span></div>`).join("")
    :'<div class="mini muted">暂无待触发 DDL</div>';
  // 最新信息
  $("latestList").innerHTML=its.slice(0,4).map(i=>
    `<div class="mini"><span class="tag">${hIcon("file",11)}${catZH(i.cat)}</span>`+
    `<span class="name">${esc(i.title.slice(0,30))}</span>`+
    `<span class="muted">${esc((i.groups||[]).join("、"))}</span>`+
    `<span class="muted">${dlLabel(i.deadline)}</span></div>`).join("")
    ||'<div class="mini muted">暂无信息（等源扫描或点「立即扫描」）</div>';
}

/* ═══ 采集源视图 ═══ */
function renderSourceMonitor(){
  const st=state.st||{},srcs=st.sources||[];
  $("sourcesBody").innerHTML=srcs.map(s=>{
    const enabled=s.enabled!==false;
    const pending=!!s.pending_restart&&enabled;
    return `<tr><td>${esc(s.name)}${!enabled?' <span class="muted">（已停用）</span>':""}</td>`+
      `<td class="muted">${esc(s.kind)}</td>`+
      `<td>${!enabled?"<span class='tag y'>停用</span>":pending?"<span class='tag y'>待重启</span>":(s.last_error?'<span class="tag r">异常</span>':'<span class="tag">正常</span>')}</td>`+
      `<td class="mono">${enabled?fmtTs(s.last_scan_at):"—"}</td>`+
      `<td>${s.new||0}</td>`+
      `<td class="${s.last_error?"err-cell":"muted"}">${esc(s.last_error)||"—"}</td>`+
      `<td><button class="op" onclick="scan('${esc(s.id)}')"${pending?' title="点顶栏「重启后端」后开始轮询"':""}>立即扫描</button></td></tr>`;
  }).join("")||'<tr><td colspan="7" class="muted">暂无监控源</td></tr>';
}

/* ═══ 信息流视图 ═══ */
function renderStream(){
  const its=state.items||[];
  // 筛选 chips：按出现过的类别
  const seen={};its.forEach(i=>{seen[i.cat]=1});
  const cats=Object.keys(seen).sort((a,b)=>CATORDER.indexOf(a)-CATORDER.indexOf(b));
  $("filterBar").innerHTML='<button class="fchip active" data-filter="all">全部</button>'+
    cats.map(c=>`<button class="fchip" data-filter="${c}">${catZH(c)}</button>`).join("");
  renderStreamRows();
}
function renderStreamRows(){
  const f=(document.querySelector("#filterBar .fchip.active")||{}).dataset?.filter||"all";
  const its=state.items||[];
  $("streamBody").innerHTML=its.map(i=>
    `<tr data-cat="${i.cat}" style="${f==="all"||f===i.cat?"":"display:none"}">`+
    `<td class="mono">${fmtTs(i.created_at)}</td>`+
    `<td>${esc(catZH(i.cat))}${i.cat2&&i.cat2!==i.cat?'<span class="muted">+'+esc(catZH(i.cat2))+'</span>':""}</td>`+
    `<td>${esc((i.title||"").slice(0,42))}</td>`+
    `<td class="muted">${esc((i.groups||[]).join("、"))}</td>`+
    `<td class="mono">${i.deadline?esc(String(i.deadline).slice(0,16)):"—"}<span class="muted"> ${dlLabel(i.deadline)}</span></td></tr>`
  ).join("")||'<tr><td colspan="5" class="muted">暂无信息（等源扫描或点「立即扫描」）</td></tr>';
}
$("filterBar").addEventListener("click",e=>{
  const chip=e.target.closest(".fchip");
  if(!chip)return;
  document.querySelectorAll(".fchip").forEach(c=>c.classList.remove("active"));
  chip.classList.add("active");
  renderStreamRows();
});

/* ═══ 提醒视图 ═══ */
function renderReminders(){
  const rm=(state.st&&state.st.reminders)||{};
  $("rScheduled").textContent=rm.scheduled||0;
  $("rSent").textContent=rm.sent||0;
  $("rErrors").textContent=rm.errors||0;
  const its=state.items||[];
  const dls=its.filter(i=>hoursLeft(i.deadline)!=null&&hoursLeft(i.deadline)>0&&hoursLeft(i.deadline)<168)
    .sort((a,b)=>dlTime(a.deadline)-dlTime(b.deadline));
  $("ddlTrackFull").innerHTML=dls.length?dls.map(i=>
    `<div class="mini"><span class="ic">${hIcon("clock",14)}</span><span class="name">${esc(i.title.slice(0,26))}</span>`+
    `<span class="muted">${esc(String(i.deadline).slice(0,16))}</span>`+
    `<span class="dl">${dlLabel(i.deadline)}</span></div>`).join("")
    :'<div class="mini muted">未来 7 天无待触发 DDL</div>';
}

/* ═══ 订阅视图 ═══ */
function renderSubs(){
  const subs=state.subs||[];
  $("subsBody").innerHTML=subs.map(s=>
    `<tr><td class="mono">${esc(s.user_qq)}</td>`+
    `<td>${esc((s.groups||[]).join("、"))}</td>`+
    `<td>${(s.cats||[]).map(c=>`<span class="mini-tag">${esc(catZH(c))}</span>`).join("")}</td>`+
    `<td class="muted">${esc((s.quiet||[]).join(","))||"—"}</td>`+
    `<td>${s.digest?"Digest":"即时"}</td>`+
    `<td><button class="op danger" onclick="delSub('${esc(s.user_qq)}')">删除</button></td></tr>`
  ).join("")||'<tr><td colspan="6" class="muted">暂无订阅</td></tr>';
}

/* ═══ 配置页（全量配置） ═══ */
let settingsData=null, settingsDirty=false;
let CATS=["homework","exam","competition","research","exchange","lecture","task","notice","chat"];
let CATL={homework:"作业",exam:"考试",competition:"竞赛",research:"科研",exchange:"交流",lecture:"讲座",task:"任务",notice:"通知",chat:"闲聊"};
const DEFAULT_CATS=[...CATS];
function syncCategoryDirectory(tree){
  const defs=Array.isArray(tree?.categories)?tree.categories:[];
  CATS=[...new Set([...DEFAULT_CATS,...defs.map(c=>String(c.cat||"")).filter(Boolean)])];
  CATL={...CATL};
  defs.forEach(c=>{if(c.cat)CATL[c.cat]=c.label||c.cat});
  return CATS;
}
const KINDS=["course","grade","cadre","class","program","club","web","other"];
const KIND_L={course:"课程群",grade:"年级群",cadre:"班干部群",class:"班级群",program:"项目群",club:"社团群",web:"网站频道",other:"其他"};
const SCOPES=["course","grade","class","school"];
const SCOPE_L={course:"课程",grade:"年级",class:"班级",school:"全校"};
const ACTIONS=["submit","signup","attend","know"];
const ACTION_L={submit:"提交",signup:"报名",attend:"参加",know:"知晓"};
const FILTER_MODES=["off","whitelist","blacklist"];
const FILTER_L={off:"关闭",whitelist:"白名单",blacklist:"黑名单"};

function catBoxes(attr, selected){
  const sel=Array.isArray(selected)?selected:[];
  return '<div class="ctl">'+CATS.map(c=>
    `<label class="opt"><input type="checkbox" ${attr} value="${esc(c)}" ${sel.includes(c)?"checked":""}> ${esc(CATL[c])}</label>`
  ).join("")+'</div>';
}
function secondaryCatalog(catalog){
  const source=catalog&&typeof catalog==="object"?catalog:{};
  return Object.fromEntries(CATS.map(cat=>{
    const rows=Array.isArray(source[cat])?source[cat]:[];
    return [cat,rows.filter(x=>x&&typeof x==="object").map(x=>({
      id:String(x.id||""),label:String(x.label||x.id||""),criteria:String(x.criteria||""),
    }))];
  }));
}
function hierarchicalCatBoxes(attr, selected, catalog){
  const sel=Array.isArray(selected)?selected.map(String):[];
  const secondary=secondaryCatalog(catalog);
  return '<div class="hier-cats">'+CATS.map(cat=>{
    const open=sel.some(v=>v===cat||v.startsWith(cat+":"));
    return `<details class="hier-cat" data-hier-cat="${esc(cat)}" ${open?"open":""}>`+
      `<summary><label class="opt"><input type="checkbox" ${attr} value="${esc(cat)}" data-hier-parent ${sel.includes(cat)?"checked":""}> ${esc(CATL[cat])}</label></summary>`+
      '<div class="hier-children">'+(secondary[cat].length?secondary[cat].map(c=>{
        const value=cat+":"+c.id;
        return `<label class="opt hier-child" title="${esc(c.criteria)}"><input type="checkbox" ${attr} value="${esc(value)}" data-hier-child="${esc(cat)}" data-hier-id="${esc(c.id)}" ${sel.includes(value)?"checked":""}> ${esc(c.label||c.id)}<small>${esc(c.id)}</small></label>`;
      }).join(""):'<span class="sub">暂无次类别</span>')+'</div></details>';
  }).join("")+'</div>';
}
function collectHierarchical(container){
  if(!container)return [];
  const selected=container.querySelectorAll("[data-hier-parent]");
  const parents=new Set([...selected].filter(e=>e.checked).map(e=>e.value));
  const values=[];
  selected.forEach(e=>{if(e.checked)values.push(e.value)});
  container.querySelectorAll("[data-hier-child]").forEach(e=>{
    const parent=e.dataset.hierParent;
    if(e.checked&&parents.has(parent))values.push(e.value);
  });
  return values;
}
function syncHierarchical(container){
  if(!container)return;
  container.querySelectorAll("[data-hier-cat]").forEach(row=>{
    const parent=row.querySelector("[data-hier-parent]"), children=[...row.querySelectorAll("[data-hier-child]")];
    if(parent.checked)children.forEach(e=>{e.disabled=false});
    else{
      children.forEach(e=>{e.disabled=true});
      if(children.some(e=>e.checked)){parent.checked=true;children.forEach(e=>{e.disabled=false});row.open=true}
    }
  });
}
function secondaryRow(row){
  row=row||{};
  return `<div class="list-row secondary-row" data-secondary>`+
    `<input data-secondary-id placeholder="id" value="${esc(row.id||"")}" aria-label="次类别 ID">`+
    `<input data-secondary-label placeholder="名称" value="${esc(row.label||"")}" aria-label="次类别名称">`+
    `<input data-secondary-criteria placeholder="判定条件" value="${esc(row.criteria||"")}" aria-label="次类别判定条件">`+
    '<button type="button" class="del" aria-label="删除次类别" onclick="delRow(this)">×</button></div>';
}
function addSecondary(btn){
  const parent=btn.dataset.parent, rows=btn.closest("[data-secondary-parent]").querySelector("[data-secondary-rows]");
  if(!CATS.includes(parent)||rows.querySelectorAll("[data-secondary]").length>=16){toast("每个主类别最多 16 个次类别");return}
  rows.insertAdjacentHTML("beforeend",secondaryRow({}));
  setDirty(true);
}
function validateSecondaryCategories(catalog){
  for(const cat of CATS){
    const rows=catalog[cat]||[], seen=new Set();
    for(const row of rows){
      const id=String(row.id||"").trim();
      if(!id)return `${CATL[cat]} 的次类别 ID 不能为空`;
      if(seen.has(id))return `${CATL[cat]} 下次类别 ID 重复：${id}`;
      seen.add(id);
    }
  }
  return "";
}
function parseSecondaryCats(value){
  const out={};
  String(value||"").split(/[,，]/).map(x=>x.trim()).filter(Boolean).forEach(pair=>{
    const sep=pair.indexOf(":");
    if(sep<=0||sep===pair.length-1)return;
    const parent=pair.slice(0,sep).trim(), id=pair.slice(sep+1).trim();
    if(!CATS.includes(parent))return;
    (out[parent]=out[parent]||[]).push(id);
  });
  return out;
}
function secondaryCatsText(value){
  const source=value&&typeof value==="object"&&!Array.isArray(value)?value:{};
  return Object.entries(source).flatMap(([parent,ids])=>(Array.isArray(ids)?ids:[]).filter(Boolean).map(id=>parent+":"+id)).join(", ");
}
function optList(attr, items, value, labels){
  return `<select ${attr}>`+items.map(x=>
    `<option value="${x}" ${x===value?"selected":""}>${esc((labels&&labels[x])||x)}</option>`
  ).join("")+`</select>`;
}
function tags(arr){return (arr||[]).join(",")}

function setDirty(v){settingsDirty=v;$("dirtyBadge").classList.toggle("show",v)}

function envControl(item, values){
  const k=item.key, v=values[k];
  if(item.type==="multi"){
    return '<div class="ctl">'+(item.options||[]).map(([val,label])=>
      `<label class="opt"><input type="checkbox" data-env-key="${k}" data-multi value="${esc(val)}" ${(v||[]).includes(val)?"checked":""}> ${esc(label)}</label>`
    ).join("")+'</div>';
  }
  if(item.type==="radio"){
    return '<div class="ctl">'+(item.options||[]).map(([val,label])=>
      `<label class="opt"><input type="radio" data-env-key="${k}" name="env_${k}" value="${esc(val)}" ${v===val?"checked":""}> ${esc(label)}</label>`
    ).join("")+'</div>';
  }
  if(item.type==="offsets"){
    const a=Array.isArray(v)?v:[24,3];
    return '<div class="ctl">'+
      `<span class="sub">第一轮</span><input type="number" data-env-key="${k}" data-offset min="1" max="168" value="${a[0]??24}" style="width:88px">`+
      `<span class="sub">小时 · 第二轮</span><input type="number" data-env-key="${k}" data-offset min="1" max="168" value="${a[1]??""}" style="width:88px">`+
      '<span class="sub">小时</span></div>';
  }
  if(item.type==="slider"){
    return '<div class="ctl slider">'+
      `<input type="range" data-env-key="${k}" data-slider min="${item.min}" max="${item.max}" step="${item.step||1}" value="${v}">`+
      `<output data-out="${k}">${v} ${esc(item.unit||"")}</output></div>`;
  }
  const pwd=item.type==="password", num=item.type==="number";
  const ph=pwd?(values[k+"_SET"]?"已配置（留空保持原值）":"未配置"):(item.help||"");
  return '<div class="ctl">'+
    `<input type="${pwd?'password':num?'number':'text'}" data-env-key="${k}" value="${pwd?'':esc(v??'')}"`+
    (num?` min="${item.min??''}" max="${item.max??''}"`:"")+
    ` placeholder="${esc(ph)}" autocomplete="off" style="min-width:220px"></div>`;
}

const CONFIG_SECTION_STORAGE="seu_alert-config-sections-v1";
function configSectionState(){
  try{const value=JSON.parse(localStorage.getItem(CONFIG_SECTION_STORAGE)||"{}");return value&&typeof value==="object"&&!Array.isArray(value)?value:{}}
  catch(e){return {}}
}
function rememberConfigSection(key,open){
  if(!key)return;
  try{const state=configSectionState();state[key]=!!open;localStorage.setItem(CONFIG_SECTION_STORAGE,JSON.stringify(state))}catch(e){}
}
function restoreConfigSections(){
  const state=configSectionState();
  document.querySelectorAll("#settingsForm > details.cfg-section, #envSections > details.cfg-section").forEach(el=>{
    const key=el.dataset.configSection;
    el.open=state[key]===true;
    if(el.dataset.configBound!=="1"){
      el.dataset.configBound="1";
      el.addEventListener("toggle",()=>rememberConfigSection(key,el.open));
    }
  });
}
function renderEnv(d){
  const schema=d.env_schema||[], values=d.env||{}, secs=[];
  schema.forEach(i=>{if(!secs.includes(i.section))secs.push(i.section)});
  let html=secs.map(sec=>'<details class="cfg-section" data-config-section="env:'+esc(sec)+'"><summary>'+esc(sec)+'</summary>'+
    schema.filter(i=>i.section===sec).map(i=>
      '<div class="cfg-row"><div class="cfg-label">'+esc(i.label)+
      (i.help?`<small>${esc(i.help)}</small>`:"")+'</div>'+envControl(i,values)+'</div>'
    ).join("")+'</details>').join("");
  const extras=d.env_extras||[];
  if(extras.length){
    html+='<details class="cfg-section" data-config-section="env:其他"><summary>其他</summary>'+extras.map(e=>
      '<div class="cfg-row"><div class="cfg-label">'+esc(e.key)+'</div><div class="ctl">'+
      `<input type="${e.secret?'password':'text'}" data-env-key="${esc(e.key)}" value="${e.secret?'':esc(e.value)}"`+
      ` placeholder="${e.secret?(e.set?'已配置（留空保持原值）':'未配置'):''}" autocomplete="off" style="min-width:260px"></div></div>`
    ).join("")+'</details>';
  }
  $("envSections").innerHTML=html;
}

function renderSourceConfig(d){
  $("sSources").innerHTML=(d.sources||[]).map(s=>
    `<div class="src-row" data-id="${esc(s.id)}">`+
    `<div><span class="src-name">${esc(s.name)}</span><span class="src-kind">${esc(s.kind)}</span></div>`+
    `<label class="switch"><input type="checkbox" data-src-enabled ${s.enabled?"checked":""}><span></span></label>`+
    `<input type="number" min="60" max="86400" step="60" value="${s.interval}" data-src-interval title="扫描间隔（秒）"></div>`
  ).join("")||'<div class="sub">暂无采集源</div>';
}

function renderWechat(d){
  const w=d.yaml?.wechat||{};
  $("sWechatAccounts").innerHTML=(w.accounts||[]).map(a=>
    `<div class="list-row" data-wx>`+
    `<input data-wx-key placeholder="key" value="${esc(a.key)}">`+
    `<input data-wx-name placeholder="公众号名称" value="${esc(a.name)}">`+
    `<input data-wx-group placeholder="group_id（可空）" value="${esc(a.group_id)}">`+
    `<button class="del" onclick="delRow(this)">×</button></div>`
  ).join("")||'<div class="sub">暂无公众号账号</div>';
  document.querySelectorAll("#sWechatLayer input").forEach(el=>{el.checked=(w.extract_layer||"big")===el.value});
  $("sWechatInterval").value=w.interval??1800;
}

function renderJwc(d){
  const j=d.yaml?.jwc||{};
  $("sJwcBase").value=j.base_url||"https://jwc.seu.edu.cn";
  $("sJwcColumns").innerHTML=(j.columns||[]).map(c=>
    `<div class="list-row" data-jwc>`+
    `<input data-jwc-id placeholder="id" value="${esc(c.id)}">`+
    `<input data-jwc-name placeholder="栏目名" value="${esc(c.name)}">`+
    `<input data-jwc-url placeholder="列表页 URL" value="${esc(c.url)}">`+
    `<button class="del" onclick="delRow(this)">×</button></div>`
  ).join("");
}

function renderLs(d){
  const l=d.yaml?.lecture_site||{};
  $("sLsGroupId").value=l.group_id||"web-lecture";
  $("sLsGroupName").value=l.group_name||"人文讲座";
  $("sLsColumns").innerHTML=(l.columns||[]).map(c=>
    `<div class="list-row" data-ls>`+
    `<input data-ls-id placeholder="id" value="${esc(c.id)}">`+
    `<input data-ls-name placeholder="栏目名" value="${esc(c.name)}">`+
    `<input data-ls-url placeholder="列表页 URL" value="${esc(c.url)}">`+
    `<button class="del" onclick="delRow(this)">×</button></div>`
  ).join("");
}

function groupRoleRow(r){
  return `<div class="list-row" data-g-role><input data-g-role-id placeholder="user_id" value="${esc(r.user_id||"")}">`+
    `<input data-g-role-name placeholder="角色" value="${esc(r.role||"")}">`+
    `<input data-g-role-note placeholder="备注" value="${esc(r.note||"")}">`+
    `<button class="del" onclick="delRow(this)">×</button></div>`;
}

function groupCard(g){
  g=g||{};
  const kind=g.kind||"other", scope=g.scope||"school", mode=g.filter_mode||"off";
  return `<details class="group-card" data-group>`+
    `<summary>${esc(g.name||"(未命名)")} · ${esc(g.id||"新群")}</summary>`+
    '<div class="cfg-row"><div class="cfg-label">群号 / 群名</div><div class="ctl">'+
      `<input data-g-id placeholder="群号" value="${esc(g.id||"")}" style="width:150px">`+
      `<input data-g-name placeholder="群名" value="${esc(g.name||"")}" style="min-width:220px"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">类型 / 范围</div><div class="ctl">'+
      optList("data-g-kind",KINDS,kind,KIND_L)+optList("data-g-scope",SCOPES,scope,SCOPE_L)+
      `<input data-g-course placeholder="绑定课程（course）" value="${esc(g.course||"")}" style="min-width:160px"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">预筛词<small>逗号分隔</small></div><div class="ctl">'+
      `<input data-g-prefilter value="${esc(tags(g.prefilter))}" style="min-width:440px"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">默认类别<small>主类可全选，展开选择次类</small></div>'+hierarchicalCatBoxes("data-g-cats",g.default_cats,(settingsData?.tree||{}).secondary_categories)+'</div>'+
    '<div class="cfg-row"><div class="cfg-label">角色表<small>user_id → 角色/备注</small></div><div class="ctl" style="display:block">'+
      `<div data-g-roles>${(g.roles||[]).map(groupRoleRow).join("")}</div>`+
      '<button class="btn btn-ghost" onclick="addGroupRole(this)">＋ 角色</button></div></div>'+
    '<div class="cfg-row"><div class="cfg-label">发送者过滤</div><div class="ctl">'+
      optList("data-g-mode",FILTER_MODES,mode,FILTER_L)+
      `<input data-g-white placeholder="白名单 user_id" value="${esc(tags(g.whitelist))}" style="min-width:170px">`+
      `<input data-g-black placeholder="黑名单 user_id" value="${esc(tags(g.blacklist))}" style="min-width:170px"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">角色白/黑名单</div><div class="ctl">'+
      `<input data-g-allow placeholder="allow 角色" value="${esc(tags(g.roles_allow))}" style="min-width:170px">`+
      `<input data-g-deny placeholder="deny 角色" value="${esc(tags(g.roles_deny))}" style="min-width:170px">`+
      `<label class="opt"><input type="checkbox" data-g-dry ${g.dry_run?"checked":""}> dry-run</label>`+
      `<label class="opt"><input type="checkbox" data-g-log ${g.log_filtered!==false?"checked":""}> 记录过滤日志</label></div></div>`+
    '<div style="text-align:right"><button class="btn btn-ghost" onclick="delGroup(this)">删除该群</button></div>'+
  '</details>';
}

function priorRow(r){
  return `<div class="prior-row" data-prior><input data-prior-role placeholder="角色名" value="${esc(r.role||"")}" aria-label="角色名">`+
    hierarchicalCatBoxes("data-prior-cats",r.cats,(settingsData?.tree||{}).secondary_categories)+'<button class="del" onclick="delRow(this)">×</button></div>';
}

function renderGroups(d){
  const g=d.groups||{};
  $("sGroups").innerHTML=(g.groups||[]).map(groupCard).join("")||'<div class="sub">暂无群画像</div>';
  $("sRolePrior").innerHTML=(g.role_prior||[]).map(priorRow).join("")||'<div class="sub">暂无角色先验</div>';
}

function collegeRow(c){
  c=c||{};
  return `<div class="college-card" data-college>`+
    '<div class="college-row">'+
      `<input data-college-key placeholder="key" value="${esc(c.key||"")}" aria-label="学院 key">`+
      `<input data-college-name placeholder="学院名" value="${esc(c.name||"")}" aria-label="学院名">`+
      `<input data-college-list placeholder="列表页 URL" value="${esc(c.list||"")}" aria-label="学院列表页 URL">`+
      `<input data-college-pre placeholder="预筛词，逗号" value="${esc(tags(c.prefilter))}" aria-label="学院预筛词">`+
      '<button class="del" onclick="delRow(this)">×</button></div>'+
    '<div class="college-cats"><div class="cfg-label">主类白名单</div>'+catBoxes("data-college-cats",c.categories)+'</div>'+
    '<label class="college-secondary">次类白名单<small>逗号分隔 parent:id</small>'+
      `<input data-college-secondary placeholder="homework:problem_set, exam:past_paper" value="${esc(secondaryCatsText(c.secondary_categories))}" aria-label="学院次类白名单，逗号分隔 parent:id"></label></div>`;
}

function renderColleges(d){
  $("sColleges").innerHTML=(d.colleges||[]).map(collegeRow).join("")||'<div class="sub">暂无学院</div>';
}

function branchRow(b){
  b=b||{};
  return `<div class="group-card" data-branch>`+
    '<div class="cfg-row"><div class="cfg-label">触发类别</div>'+catBoxes("data-branch-cats",b.cats)+'</div>'+
    '<div class="cfg-row"><div class="cfg-label">问题 / 课程确认</div><div class="ctl">'+
      `<input data-branch-q placeholder="channel, exam_type" value="${esc(tags(b.questions))}" style="min-width:320px">`+
      `<input data-branch-note placeholder="course_noul_when（可选）" value="${esc(b.course_noul_when||"")}" style="min-width:240px"></div></div>`+
    '<div style="text-align:right"><button class="btn btn-ghost" onclick="delBranch(this)">删除分支</button></div></div>';
}

function treeCategoryEditor(cat, definition, secondary, editableId){
  const c=definition||{cat,label:CATL[cat]||cat,criteria:""};
  const label=c.label||CATL[cat]||cat;
  return `<div class="tree-cat-editor" data-tree-category="${esc(cat)}">`+
    `<div class="cfg-row" data-tree-cat="${esc(cat)}"><div class="cfg-label">${esc(label)}<small>${esc(cat)}</small></div><div class="ctl">`+
    `<input data-tree-id value="${esc(cat)}" aria-label="${esc(label)}主类 ID" style="width:150px" ${editableId?"":"readonly"}>`+
    `<input data-tree-label value="${esc(c.label)}" aria-label="${esc(label)}主类名称" style="width:150px">`+
    `<input data-tree-criteria value="${esc(c.criteria)}" aria-label="${esc(label)}主类判定条件" style="flex:1;min-width:280px"></div></div>`+
    `<div class="cfg-row" data-secondary-parent="${esc(cat)}"><div class="cfg-label">${esc(label)}次类别<small>id / 名称 / 判定条件 · 最多 16 个</small></div><div class="ctl" style="display:block">`+
    `<div data-secondary-rows>${secondary.map(secondaryRow).join("")}</div>`+
    `<button type="button" class="btn btn-ghost" data-parent="${esc(cat)}" onclick="addSecondary(this)" aria-label="添加${esc(label)}次类别">＋ 添加次类别</button></div></div></div>`;
}
function syncAddedCategoryUI(id){
  document.querySelectorAll(".hier-cats").forEach(host=>{
    if(host.querySelector(`[data-hier-cat="${CSS.escape(id)}"]`))return;
    const first=host.querySelector("[data-hier-cat]");
    if(!first)return;
    const parent=first.querySelector("[data-hier-parent]");
    const attr=parent?parent.getAttributeNames().find(a=>a.startsWith("data-")&&!a.startsWith("data-hier")):"";
    if(!attr)return;
    const box=document.createElement("details");
    box.className="hier-cat";box.dataset.hierCat=id;
    box.innerHTML=`<summary><label class="opt"><input type="checkbox" value="${esc(id)}" data-hier-parent ${attr}> ${esc(CATL[id])}</label></summary><div class="hier-children"><span class="sub">暂无次类别</span></div>`;
    host.appendChild(box);
  });
  document.querySelectorAll("#settingsForm .ctl").forEach(host=>{
    const sample=host.querySelector("input[type=checkbox][data-college-cats],input[type=checkbox][data-branch-cats],input[type=checkbox][data-source-cats],input[type=checkbox][data-gcat-cats],input[type=checkbox][data-tree-drop]");
    if(!sample||host.querySelector(`input[value="${CSS.escape(id)}"]`))return;
    host.insertAdjacentHTML("beforeend",`<label class="opt"><input type="checkbox" value="${esc(id)}" ${sample.getAttributeNames().filter(a=>a.startsWith("data-")).map(a=>`${a}="${esc(sample.getAttribute(a))}"`).join(" ")}> ${esc(CATL[id])}</label>`);
  });
  document.querySelectorAll("#sClsRules [data-rule-cat],#sClsPrefix [data-prefix-cat],#sClsFbCat").forEach(sel=>{
    if(![...sel.options].some(o=>o.value===id))sel.insertAdjacentHTML("beforeend",`<option value="${esc(id)}">${esc(CATL[id])}</option>`);
  });
}
function addPrimaryCategory(){
  if(CATS.length>=16){toast("主类别最多 16 个（JEV 每次分类限制）");return}
  const used=new Set(CATS);
  let n=CATS.length+1, id;
  do{id="custom_"+n++}while(used.has(id));
  CATS.push(id); CATL[id]="新类别";
  syncAddedCategoryUI(id);
  const host=$("sTreeCategories");
  host.insertAdjacentHTML("beforeend",treeCategoryEditor(id,{cat:id,label:"新类别",criteria:""},[{id:id+"_general",label:"通用",criteria:""}],true));
  $("sTreeFields").insertAdjacentHTML("beforeend",
    `<div class="cfg-row" data-field-row="${esc(id)}"><div class="cfg-label">${esc(CATL[id])}<small>${esc(id)}</small></div><div class="ctl">`+
    `<input data-field-list value="" style="min-width:460px" placeholder="deadline, place"></div></div>`);
  setDirty(true);
  host.lastElementChild.scrollIntoView({block:"nearest",behavior:"smooth"});
  host.lastElementChild.querySelector("[data-tree-label]").focus({preventScroll:true});
}
function renderTree(d){
  const t=d.tree||{}, th=t.thresholds||{}, root=t.root||{}, ex=t.extract||{};
  const catalog=secondaryCatalog(t.secondary_categories);
  const definitions=new Map((t.categories||[]).map(c=>[c.cat,c]));
  $("sTree").innerHTML=
    '<div class="rv-row-between"><h3>类别定义</h3><button type="button" class="btn btn-primary" onclick="addPrimaryCategory()" data-testid="add-primary-category">＋ 添加主类别</button></div>'+
    '<div id="sTreeCategories">'+CATS.map(cat=>{
      const c=definitions.get(cat)||{cat,label:CATL[cat],criteria:""};
      return treeCategoryEditor(cat,c,catalog[cat]);
    }).join("")+'</div>'+
    '<h3>阈值</h3><div class="cfg-row"><div class="cfg-label">is_info 丢弃 / low_conf 差值</div><div class="ctl">'+
      `<input id="sTreeIsInfo" type="number" min="0" max="1" step="0.05" value="${th.is_info_below??0.6}" style="width:100px">`+
      `<input id="sTreeMargin" type="number" min="0" max="1" step="0.05" value="${th.low_conf_margin??0.15}" style="width:100px"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">cat2 策略</div><div class="ctl">'+
      `<input id="sTreePolicy" value="${esc(t.cat2_policy||"")}" style="min-width:560px"></div></div>`+
    '<h3>根调用</h3><div class="cfg-row"><div class="cfg-label">call / questions</div><div class="ctl">'+
      `<input id="sTreeCall" value="${esc(root.call||"jev")}" style="width:100px">`+
      `<input id="sTreeQuestions" value="${esc(tags(root.questions))}" style="min-width:380px" placeholder="is_info,cat,cat2,urg,has_ddl,action"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">丢弃阈值 / 截断 / drop cats</div><div class="ctl">'+
      `<input id="sTreeRootInfo" type="number" min="0" max="1" step="0.05" value="${root.is_info_below??0.6}" style="width:90px">`+
      `<input id="sTreeMaxChars" type="number" min="200" max="5000" value="${root.state_max_chars??1500}" style="width:100px">`+
      catBoxes("data-tree-drop",root.drop_cats)+'</div></div>'+
    '<h3>分支</h3><div id="sTreeBranches">'+(t.branches||[]).map(branchRow).join("")+'</div>'+
    '<button class="btn btn-ghost" onclick="addBranch()">＋ 添加分支</button>'+
    '<h3>提取字段</h3><div id="sTreeFields">'+CATS.map(c=>
      `<div class="cfg-row" data-field-row="${c}"><div class="cfg-label">${CATL[c]}<small>${c}</small></div><div class="ctl">`+
      `<input data-field-list value="${esc(tags((ex.fields||{})[c]))}" style="min-width:460px" placeholder="deadline, place"></div></div>`).join("")+'</div>'+
    '<div class="cfg-row"><div class="cfg-label">触发条件 / 回落</div><div class="ctl">'+
      `<input id="sTreeTrigger" value="${esc(ex.trigger||"")}" style="min-width:360px">`+
      `<input id="sTreeFallback" value="${esc(ex.fallback||"")}" style="min-width:320px"></div></div>`;
}

function ruleRow(r){
  r=r||{cat:"notice",priority:10,urg:1,action:"know"};
  return `<div class="rule-row" data-rule>`+
    optList("data-rule-cat",CATS,r.cat,CATL)+
    `<input data-rule-prio type="number" value="${r.priority}" title="priority">`+
    `<input data-rule-urg type="number" min="0" max="3" value="${r.urg}" title="urg">`+
    optList("data-rule-action",ACTIONS,r.action,ACTION_L)+
    `<input data-rule-kw placeholder="关键词，逗号" value="${esc(tags(r.keywords))}">`+
    `<input data-rule-ex placeholder="排除词，逗号" value="${esc(tags(r.exclude))}">`+
    '<button class="del" onclick="delRow(this)">×</button></div>';
}
function sourceRow(s){
  return `<div class="prior-row" data-source><input data-source-name placeholder="来源" value="${esc(s.source||"")}">`+
    catBoxes("data-source-cats",s.cats)+'<button class="del" onclick="delRow(this)">×</button></div>';
}
function groupCatRow(g){
  return `<div class="prior-row" data-gcat><input data-gcat-name placeholder="频道 id" value="${esc(g.group||"")}">`+
    catBoxes("data-gcat-cats",g.cats)+'<button class="del" onclick="delRow(this)">×</button></div>';
}
function prefixRow(p){
  return `<div class="prior-row" data-prefix><input data-prefix-name placeholder="栏目前缀" value="${esc(p.prefix||"")}">`+
    optList("data-prefix-cat",CATS,p.cat,CATL)+'<button class="del" onclick="delRow(this)">×</button></div>';
}

function renderCls(d){
  const c=d.classification||{}, fb=c.fallback||{};
  $("sCls").innerHTML=
    '<h3>规则（priority 高者优先）</h3><div id="sClsRules">'+(c.rules||[]).map(ruleRow).join("")+'</div>'+
    '<button class="btn btn-ghost" onclick="addRule()">＋ 添加规则</button>'+
    '<h3>来源白名单</h3><div id="sClsSources">'+(c.source_categories||[]).map(sourceRow).join("")+'</div>'+
    '<button class="btn btn-ghost" onclick="addSource()">＋ 添加来源</button>'+
    '<h3>频道白名单</h3><div id="sClsGroups">'+(c.group_categories||[]).map(groupCatRow).join("")+'</div>'+
    '<button class="btn btn-ghost" onclick="addGroupCat()">＋ 添加频道</button>'+
    '<h3>标题覆盖</h3><div class="cfg-row"><div class="cfg-label">公示/名单类</div><div class="ctl">'+
      `<input id="sClsNotice" value="${esc(tags(c.notice_title))}" style="min-width:620px"></div></div>`+
    '<div class="cfg-row"><div class="cfg-label">新闻/报道类</div><div class="ctl">'+
      `<input id="sClsNews" value="${esc(tags(c.news_title))}" style="min-width:620px"></div></div>`+
    '<h3>栏目前缀</h3><div id="sClsPrefix">'+(c.prefix_categories||[]).map(prefixRow).join("")+'</div>'+
    '<button class="btn btn-ghost" onclick="addPrefix()">＋ 添加前缀</button>'+
    '<h3>默认类别</h3><div class="cfg-row"><div class="cfg-label">fallback</div><div class="ctl">'+
      optList('id="sClsFbCat"',CATS,fb.cat||"notice",CATL)+
      `<input id="sClsFbUrg" type="number" min="0" max="3" value="${fb.urg??1}" style="width:80px">`+
      optList('id="sClsFbAction"',ACTIONS,fb.action||"know",ACTION_L)+'</div></div>';
}

function addGroup(){
  $("sGroups").insertAdjacentHTML("afterbegin",groupCard({id:"",name:"",kind:"other",scope:"school",filter_mode:"off",default_cats:[],roles:[],prefilter:[]}));
  syncHierarchical($("sGroups").firstElementChild.querySelector(".hier-cats"));
  setDirty(true);
}
function addGroupRole(btn){
  btn.parentElement.querySelector("[data-g-roles]").insertAdjacentHTML("beforeend",groupRoleRow({}));
  setDirty(true);
}
function addRolePrior(){
  $("sRolePrior").insertAdjacentHTML("beforeend",priorRow({role:"",cats:[]}));
  syncHierarchical($("sRolePrior").lastElementChild.querySelector(".hier-cats"));
  setDirty(true);
}
function addCollege(){
  $("sColleges").insertAdjacentHTML("beforeend",collegeRow({key:"",name:"",list:"",prefilter:[]}));
  setDirty(true);
}
function addBranch(){
  $("sTreeBranches").insertAdjacentHTML("beforeend",branchRow({cats:[],questions:[],course_noul_when:""}));
  setDirty(true);
}
function addRule(){
  $("sClsRules").insertAdjacentHTML("beforeend",ruleRow({}));
  setDirty(true);
}
function addSource(){
  $("sClsSources").insertAdjacentHTML("beforeend",sourceRow({source:"",cats:[]}));
  setDirty(true);
}
function addGroupCat(){
  $("sClsGroups").insertAdjacentHTML("beforeend",groupCatRow({group:"",cats:[]}));
  setDirty(true);
}
function addPrefix(){
  $("sClsPrefix").insertAdjacentHTML("beforeend",prefixRow({prefix:"",cat:"notice"}));
  setDirty(true);
}
function delGroup(btn){btn.closest("details[data-group]").remove();setDirty(true)}
function delBranch(btn){btn.closest("div[data-branch]").remove();setDirty(true)}
function delCollege(btn){btn.closest("div[data-college]").remove();setDirty(true)}

function setConfigSections(open){
  document.querySelectorAll("#settingsForm > details.cfg-section, #envSections > details.cfg-section").forEach(el=>{
    el.open=open;
    rememberConfigSection(el.dataset.configSection,open);
  });
}
function fillSettings(d){
  syncCategoryDirectory(d.tree);
  settingsData=d;
  renderEnv(d); renderSourceConfig(d); renderWechat(d); renderJwc(d); renderLs(d);
  renderGroups(d); renderColleges(d); renderTree(d); renderCls(d);
  document.querySelectorAll(".hier-cats").forEach(syncHierarchical);
  const l=d.yaml?.labor||{}, lec=d.yaml?.seu_lectures||{};
  $("sLaborLoc").value=(l.location_whitelist||[]).join(",");
  $("sLaborCat").value=(l.category_blacklist||[]).join(",");
  $("sLectureKeyword").value=lec.keyword||"";
  restoreConfigSections();
  setDirty(false);
}

async function loadSettings(){
  const r=await api("/api/settings");
  if(!r.ok){toast("配置加载失败："+(r.error||""));return}
  fillSettings(r);
}

function collectSettings(){
  const env={};
  document.querySelectorAll("#envSections [data-env-key]").forEach(el=>{
    const k=el.dataset.envKey;
    if(el.dataset.multi!==undefined){
      if(el.checked)(env[k]=env[k]||[]).push(el.value);
    }else if(el.type==="radio"){
      if(el.checked)env[k]=el.value;
    }else if(el.type==="range"||el.dataset.slider!==undefined){
      env[k]=Number(el.value);
    }else if(el.dataset.offset!==undefined){
      if(el.value!=="")(env[k]=env[k]||[]).push(Number(el.value));
    }else{
      env[k]=el.value;
    }
  });
  const sources=[...document.querySelectorAll("#sSources .src-row")].map(row=>({
    id:row.dataset.id,
    enabled:row.querySelector("[data-src-enabled]").checked,
    interval:Number(row.querySelector("[data-src-interval]").value),
  }));
  const yaml={
    wechat:{
      accounts:[...document.querySelectorAll("#sWechatAccounts .list-row")].map(row=>({
        key:row.querySelector("[data-wx-key]").value.trim(),
        name:row.querySelector("[data-wx-name]").value.trim(),
        group_id:row.querySelector("[data-wx-group]").value.trim(),
      })).filter(a=>a.name),
      extract_layer:(document.querySelector("#sWechatLayer input:checked")||{}).value||"big",
      interval:Number($("sWechatInterval").value),
    },
    jwc:{
      base_url:$("sJwcBase").value.trim(),
      columns:[...document.querySelectorAll("#sJwcColumns .list-row")].map(row=>({
        id:row.querySelector("[data-jwc-id]").value.trim(),
        name:row.querySelector("[data-jwc-name]").value.trim(),
        url:row.querySelector("[data-jwc-url]").value.trim(),
      })).filter(c=>c.id&&c.name&&c.url),
    },
    lecture_site:{
      group_id:$("sLsGroupId").value.trim(),
      group_name:$("sLsGroupName").value.trim(),
      columns:[...document.querySelectorAll("#sLsColumns .list-row")].map(row=>({
        id:row.querySelector("[data-ls-id]").value.trim(),
        name:row.querySelector("[data-ls-name]").value.trim(),
        url:row.querySelector("[data-ls-url]").value.trim(),
      })).filter(c=>c.id&&c.name&&c.url),
    },
    labor:{
      location_whitelist:$("sLaborLoc").value.split(/[,，]/).map(x=>x.trim()).filter(Boolean),
      category_blacklist:$("sLaborCat").value.split(/[,，]/).map(x=>x.trim()).filter(Boolean),
    },
    seu_lectures:{keyword:$("sLectureKeyword").value.trim()},
  };
  const sp=v=>String(v||"").split(/[,，]/).map(x=>x.trim()).filter(Boolean);
  const groups=[...document.querySelectorAll("#sGroups details[data-group]")].map(g=>({
    id:g.querySelector("[data-g-id]").value.trim(),
    name:g.querySelector("[data-g-name]").value.trim(),
    kind:g.querySelector("[data-g-kind]").value,
    course:g.querySelector("[data-g-course]").value.trim(),
    scope:g.querySelector("[data-g-scope]").value,
    prefilter:sp(g.querySelector("[data-g-prefilter]").value),
    default_cats:collectHierarchical(g.querySelector(".hier-cats")),
    roles:[...g.querySelectorAll("[data-g-role]")].map(r=>({
      user_id:r.querySelector("[data-g-role-id]").value.trim(),
      role:r.querySelector("[data-g-role-name]").value.trim(),
      note:r.querySelector("[data-g-role-note]").value.trim(),
    })).filter(r=>r.user_id),
    filter_mode:g.querySelector("[data-g-mode]").value,
    whitelist:sp(g.querySelector("[data-g-white]").value),
    blacklist:sp(g.querySelector("[data-g-black]").value),
    roles_allow:sp(g.querySelector("[data-g-allow]").value),
    roles_deny:sp(g.querySelector("[data-g-deny]").value),
    dry_run:g.querySelector("[data-g-dry]").checked,
    log_filtered:g.querySelector("[data-g-log]").checked,
  })).filter(g=>g.id&&g.name);
  const role_prior=[...document.querySelectorAll("#sRolePrior [data-prior]")].map(r=>({
    role:r.querySelector("[data-prior-role]").value.trim(),
    cats:collectHierarchical(r.querySelector(".hier-cats")),
  })).filter(r=>r.role);
  const colleges=[...document.querySelectorAll("#sColleges [data-college]")].map(r=>{
    const item={
      key:r.querySelector("[data-college-key]").value.trim(),
      name:r.querySelector("[data-college-name]").value.trim(),
      list:r.querySelector("[data-college-list]").value.trim(),
      prefilter:sp(r.querySelector("[data-college-pre]").value),
    };
    const cats=[...r.querySelectorAll("[data-college-cats]:checked")].map(e=>e.value);
    const secondary=parseSecondaryCats(r.querySelector("[data-college-secondary]").value);
    if(cats.length)item.categories=cats;
    if(Object.keys(secondary).length)item.secondary_categories=secondary;
    return item;
  }).filter(c=>c.key&&c.name&&c.list);
  const secondary_categories={};
  document.querySelectorAll("#sTree [data-secondary-parent]").forEach(row=>{
    const cat=row.dataset.secondaryParent;
    const items=[...row.querySelectorAll("[data-secondary]")].map(r=>({
      id:r.querySelector("[data-secondary-id]").value.trim(),
      label:r.querySelector("[data-secondary-label]").value.trim(),
      criteria:r.querySelector("[data-secondary-criteria]").value.trim(),
    }));
    if(items.length)secondary_categories[cat]=items;
  });
  const tree={
    categories:[...document.querySelectorAll("#sTreeCategories [data-tree-category]")].map(row=>{
      const id=row.querySelector("[data-tree-id]").value.trim();
      CATL[row.dataset.treeCategory]=row.querySelector("[data-tree-label]").value.trim()||id;
      return {cat:id,label:row.querySelector("[data-tree-label]").value.trim(),
              criteria:row.querySelector("[data-tree-criteria]").value.trim()};
    }),
    secondary_categories,
    thresholds:{is_info_below:Number($("sTreeIsInfo").value),
                low_conf_margin:Number($("sTreeMargin").value)},
    cat2_policy:$("sTreePolicy").value.trim(),
    root:{call:$("sTreeCall").value.trim(),
          questions:sp($("sTreeQuestions").value),
          is_info_below:Number($("sTreeRootInfo").value),
          drop_cats:[...document.querySelectorAll("#sTree [data-tree-drop]:checked")].map(e=>e.value),
          state_max_chars:Number($("sTreeMaxChars").value)},
    branches:[...document.querySelectorAll("#sTreeBranches [data-branch]")].map(b=>({
      cats:[...b.querySelectorAll("[data-branch-cats]:checked")].map(e=>e.value),
      questions:sp(b.querySelector("[data-branch-q]").value),
      course_noul_when:b.querySelector("[data-branch-note]").value.trim(),
    })),
    extract:{trigger:$("sTreeTrigger").value.trim(), call:"chat",
             fields:Object.fromEntries([...document.querySelectorAll("#sTreeFields [data-field-row]")].map(r=>
               [r.dataset.fieldRow, sp(r.querySelector("[data-field-list]").value)])),
             fallback:$("sTreeFallback").value.trim()},
  };
  const classification={
    version:settingsData?.classification?.version||1,
    fallback:{cat:$("sClsFbCat").value, urg:Number($("sClsFbUrg").value),
              action:$("sClsFbAction").value},
    rules:[...document.querySelectorAll("#sClsRules [data-rule]")].map(r=>({
      cat:r.querySelector("[data-rule-cat]").value,
      priority:Number(r.querySelector("[data-rule-prio]").value),
      urg:Number(r.querySelector("[data-rule-urg]").value),
      action:r.querySelector("[data-rule-action]").value,
      keywords:sp(r.querySelector("[data-rule-kw]").value),
      exclude:sp(r.querySelector("[data-rule-ex]").value),
    })),
    source_categories:[...document.querySelectorAll("#sClsSources [data-source]")].map(r=>({
      source:r.querySelector("[data-source-name]").value.trim(),
      cats:[...r.querySelectorAll("[data-source-cats]:checked")].map(e=>e.value),
    })).filter(r=>r.source),
    group_categories:[...document.querySelectorAll("#sClsGroups [data-gcat]")].map(r=>({
      group:r.querySelector("[data-gcat-name]").value.trim(),
      cats:[...r.querySelectorAll("[data-gcat-cats]:checked")].map(e=>e.value),
    })).filter(r=>r.group),
    notice_title:sp($("sClsNotice").value),
    news_title:sp($("sClsNews").value),
    prefix_categories:[...document.querySelectorAll("#sClsPrefix [data-prefix]")].map(r=>({
      prefix:r.querySelector("[data-prefix-name]").value.trim(),
      cat:r.querySelector("[data-prefix-cat]").value,
    })).filter(r=>r.prefix),
  };
  return {env,sources,yaml,groups:{groups,role_prior},colleges,tree,classification};
}

async function saveSettings(){
  if(!settingsData)return false;
  // 没有改动就不写盘：整份 YAML 重写会规范化格式并丢内部注释，误触保存代价很高（ADR-036）
  if(!settingsDirty){toast("没有需要保存的修改");return false}
  const body=collectSettings();
  if(!body.env.DELIVER_MODE||!body.env.DELIVER_MODE.length){toast("分发方式至少选一个");return false}
  if(!body.tree.categories.length){toast("至少需要一个主类别");return false}
  const ids=new Set(body.tree.categories.map(c=>c.cat));
  if(body.tree.categories.some(c=>!c.cat||!c.label)){toast("主类别 ID 与名称不能为空");return false}
  if(ids.size!==body.tree.categories.length){toast("主类别 ID 不能重复");return false}
  if(body.tree.categories.some(c=>!/^[a-z][a-z0-9_]{0,47}$/.test(c.cat))){toast("主类别 ID 须为 2–48 位小写字母、数字或下划线，且以字母开头");return false}
  const catalog=secondaryCatalog(body.tree.secondary_categories);
  for(const cat of CATS){
    if((catalog[cat]||[]).length>16){toast(`${CATL[cat]} 的次类别最多 16 个`);return false}
  }
  const invalid=validateSecondaryCategories(catalog);
  if(invalid){toast(invalid);return false}
  const r=await api("/api/settings",{method:"POST",body:JSON.stringify(body)});
  if(!r.ok){toast("保存失败："+(r.error||""));return false}
  if(r.restarted===false){
    toast("已保存，但自动重启失败："+(r.restart_error||"未知原因")+"（请点右上角「重启后端」）");
  }else{
    toast("已保存并重启后台，新配置已生效");
  }
  await loadSettings(); refreshAll();
  return true;
}

async function confirmSettings(){
  if(settingsDirty && !(await saveSettings())) return;
  if(!settingsDirty) toast("没有需要保存的修改");
  goView("dashboard");
}

function addWx(){
  $("sWechatAccounts").insertAdjacentHTML("beforeend",
    '<div class="list-row" data-wx><input data-wx-key placeholder="key"><input data-wx-name placeholder="公众号名称">'+
    '<input data-wx-group placeholder="group_id（可空）"><button class="del" onclick="delRow(this)">×</button></div>');
  setDirty(true);
}
function addJwc(){
  $("sJwcColumns").insertAdjacentHTML("beforeend",
    '<div class="list-row" data-jwc><input data-jwc-id placeholder="id"><input data-jwc-name placeholder="栏目名">'+
    '<input data-jwc-url placeholder="列表页 URL"><button class="del" onclick="delRow(this)">×</button></div>');
  setDirty(true);
}
function addLs(){
  $("sLsColumns").insertAdjacentHTML("beforeend",
    '<div class="list-row" data-ls><input data-ls-id placeholder="id"><input data-ls-name placeholder="栏目名">'+
    '<input data-ls-url placeholder="列表页 URL"><button class="del" onclick="delRow(this)">×</button></div>');
  setDirty(true);
}
function delRow(btn){
  const row=btn.closest(".list-row");
  if(row&&row.matches("[data-college]")){delCollege(btn);return}
  row?.remove();setDirty(true);
}

function applyEnvDefaults(){
  const defs=settingsData?.defaults?.env||{};
  document.querySelectorAll("#envSections [data-env-key]").forEach(el=>{
    const k=el.dataset.envKey, v=defs[k];
    if(el.dataset.multi!==undefined){
      el.checked=Array.isArray(v)?v.includes(el.value):false;
    }else if(el.type==="radio"){
      el.checked=String(v??"")===el.value;
    }else if(el.type==="range"||el.dataset.slider!==undefined){
      if(v!==undefined){el.value=v;const out=document.querySelector(`[data-out="${k}"]`);if(out)out.textContent=v+" 秒";}
    }else if(el.dataset.offset!==undefined){
      const arr=Array.isArray(v)?v:[24,3];
      el.value=el===document.querySelectorAll(`[data-env-key="${k}"][data-offset]`)[0]?(arr[0]??24):(arr[1]??"");
    }else if(el.type==="password"){
      el.value="";
    }else if(v!==undefined){
      el.value=v;
    }
  });
}

function resetSettings(){
  if(!settingsData)return;
  if(!confirm("恢复默认配置？未保存前可通过「取消」放弃。"))return;
  applyEnvDefaults();
  const d=settingsData.defaults||{};
  document.querySelectorAll("#sSources .src-row").forEach(row=>{
    row.querySelector("[data-src-enabled]").checked=true;
    row.querySelector("[data-src-interval]").value=d.source_interval||900;
  });
  document.querySelectorAll("#sWechatLayer input").forEach(el=>{el.checked=el.value==="big"});
  $("sWechatInterval").value=1800;
  $("sLaborLoc").value="";$("sLaborCat").value="";
  $("sLectureKeyword").value="";
  setDirty(true);
  toast("已填入默认值，保存后生效");
}

async function cancelSettings(){
  if(settingsDirty&&!confirm("放弃未保存的修改？"))return;
  await loadSettings();
  toast("已取消未保存的修改");
}

document.getElementById("settingsForm").addEventListener("input",e=>{
  setDirty(true);
  if(e.target.dataset.slider!==undefined){
    const out=document.querySelector(`[data-out="${e.target.dataset.envKey}"]`);
    if(out)out.textContent=e.target.value+" 秒";
  }
  const hier=e.target.closest?.(".hier-cats");
  if(hier)syncHierarchical(hier);
});
document.getElementById("settingsForm").addEventListener("change",e=>{
  const hier=e.target.closest?.(".hier-cats");
  if(hier)syncHierarchical(hier);
  setDirty(true);
});

/* ═══ 全量刷新 ═══ */
async function refreshAll(){
  const st=await api("/api/status");
  if(st.ok)state.st=st;
  $("dot").style.background=st.running?"var(--accent)":"var(--danger)";
  $("dotTxt").textContent=st.running?"运行中":"已停止";
  const its=await api("/api/items?limit=30");
  if(its.ok)state.items=its.items||[];
  const sb=await api("/api/subs");
  if(sb.ok)state.subs=sb.subs||[];
  [renderDashboard,renderSourceMonitor,renderStream,renderReminders,renderSubs]
    .forEach(fn=>{try{fn()}catch(e){console.error(fn.name,e)}});
}
$("btnRefresh").addEventListener("click",()=>{refreshAll();toast("已刷新")});
$("btnRestart").addEventListener("click",async()=>{
  if(!confirm("按当前配置文件重建后台采集与分发？正在进行的扫描会被中断。"))return;
  toast("正在重启后台…");
  const r=await api("/api/restart",{method:"POST",body:"{}"});
  if(r.ok&&r.restarted){
    toast("后台已重启："+r.classifier+" · "+r.deliver_mode+" · 启用源 "+(r.sources||[]).length+" 个");
  }else{
    toast("重启失败："+(r.error||r.restart_error||"未知原因"));
  }
  refreshAll();
});

/* ═══ 操作 ═══ */
async function scan(id){
  toast("扫描中…");
  const r=await api("/api/scan/"+id,{method:"POST",body:"{}"});
  toast(r.ok?("新增 "+r.new+" 条"):("失败："+(r.error||"")));
  refreshAll();
}
async function saveSub(){
  const qq=$("fQq").value.trim(),groups=$("fGroups").value.trim(),
        cats=$("fCats").value.split(/[,，]/).map(s=>CATMAP[s.trim()]||s.trim()).filter(Boolean);
  if(!qq||!groups||!cats.length)return toast("请填全：用户QQ / 群 / 类别");
  const r=await api("/api/subs",{method:"POST",body:JSON.stringify({
    user_qq:qq,
    groups:groups.split(/[,，]/).map(s=>s.trim()).filter(Boolean),
    cats:cats,
    digest:$("fGran").value==="digest",
  })});
  toast(r.ok?(r.restarted===false
      ? ("已保存，但自动重启失败："+(r.restart_error||"未知原因")+"（请点「重启后端」）")
      : "已保存并重启后台"):("失败："+(r.error||"")));
  refreshAll();
}
async function delSub(qq){
  if(!confirm("删除 "+qq+" 的订阅？"))return;
  const r=await api("/api/subs/"+qq,{method:"DELETE"});
  toast(r.ok?(r.restarted===false
      ? ("已删除，但自动重启失败："+(r.restart_error||"未知原因")+"（请点「重启后端」）")
      : "已删除并重启后台"):("失败："+(r.error||"")));
  refreshAll();
}
async function testPush(){
  const r=await api("/api/test-push",{method:"POST",body:JSON.stringify({
    qq:$("tQq").value.trim()||"tester",
    token:$("tToken").value.trim()||null})});
  toast(r.ok?("已发送："+r.detail):("失败："+(r.error||"")));
}

/* ═══ 启动 ═══ */
refreshAll();
setInterval(refreshAll,15000);
activateView(location.hash.slice(1),false); // 直接刷新/收藏夹进入时停在同一视图
</script>
<!----REVIEW_JS---->
</body>
</html>"""


# 把「AI 语义审核」视图（ADR-035）拼进自包含单页：CSS / 侧栏入口 / 视图 / 脚本。
# 片段单独放在 review_page.py，保持 admin.py 的驾驶舱骨架不被撑大。
_REVIEW_NAV = ('<button class="nav-item" data-view="review">'
               '<span class="ic" data-icon="brain"></span><span>AI 语义审核</span></button>')
_PAGE = (_PAGE_TEMPLATE
         .replace("<!----HARMONY_JS---->", f"<script>\n{HARMONY_JS}\n</script>")
         .replace("<!----ICON_SPRITE---->", ICON_SPRITE)
         .replace("<!----ORBIT_BACKDROP---->", ORBIT_BACKDROP)
         .replace("<!----SEU_EMBLEM---->", SEU_EMBLEM_DATA_URI)
         .replace("/*--HARMONY_CSS--*/", HARMONY_CSS)
         .replace("/*--REVIEW_CSS--*/", REVIEW_CSS)
         .replace("/*--HARMONY_REVIEW_CSS--*/", HARMONY_REVIEW_CSS)
         .replace("<!----REVIEW_NAV---->", _REVIEW_NAV)
         .replace("<!----REVIEW_VIEW---->",
                  f'<section class="view" id="view-review">{REVIEW_HTML}</section>')
         .replace("<!----REVIEW_JS---->", f"<script>\n{REVIEW_JS}\n</script>"))


# ---------------------------------------------------------------- 上下文（可注入，便于测试）

class AdminContext(ReviewAdmin):
    """真实运行期上下文：包装 Runtime + 轮询器注册表。

    注意：items() 用**独立 SQLite 连接**读取，不与监控 loop 抢事件循环
    （学院源一轮扫描要几分钟，走 loop 会把页面查库堵死）。
    审核页的取数遵循同一模式（见 admin_review.ReviewAdmin）。
    """

    def __init__(self, runtime, pollers: dict, loop: asyncio.AbstractEventLoop,
                 port: int = 8000) -> None:
        self.runtime = runtime
        self.pollers = pollers
        self.loop = loop
        self.port = port
        self.started_at = time.time()
        self._restart_lock = threading.Lock()

    def status(self) -> dict:
        s = self.runtime.settings
        sources = []
        for src in load_web_sources(s.config_dir / "web-sources.yml").sources:
            p = self.pollers.get(src.id)
            st = dict(p.stats) if p else {}
            sources.append({
                "id": src.id, "name": src.name, "kind": src.kind,
                "interval": src.interval,
                "enabled": src.enabled,
                # 配置已启用但启动时未注册轮询器（改配置后未重启）→ 前端提示「待重启」
                "pending_restart": bool(src.enabled and p is None),
                "last_scan_at": st.get("last_scan_at", 0),
                "new": st.get("new", 0),
                "errors": st.get("errors", 0),
                "last_error": st.get("last_error", ""),
            })
        # 临期提醒调度统计（reminder.py：scheduled/sent/errors）
        sch = getattr(self.runtime, "scheduler", None)
        reminders = dict(sch.stats) if sch is not None else {}
        return {
            "ok": True, "running": True,
            "uptime_s": int(time.time() - self.started_at),
            "deliver_mode": s.deliver_mode,
            "sources": sources,
            "runner": self.runtime.runner.stats,
            "reminders": reminders,
        }

    def items(self, limit: int = 50) -> list[dict]:
        """每次调用开独立连接（独立线程 + 独立事件循环），绝不占用监控 loop。

        注意：aiosqlite 连接绑定创建它的事件循环，不能跨 loop 复用；
        因此这里每次都新建连接并在同一 loop 内关闭。
        """
        import json

        async def _q():
            from .store import db as store_db
            conn = await store_db.connect(self.runtime.settings)
            try:
                rows = await (await conn.execute(
                    "SELECT * FROM items ORDER BY created_at DESC LIMIT ?",
                    (limit,))).fetchall()
            finally:
                await conn.close()
            return [{
                "event_id": r["event_id"], "cat": r["cat"], "cat2": r["cat2"],
                "title": r["raw_text"].split("\n", 1)[0][:80],
                "groups": json.loads(r["groups_json"]),
                "deadline": r["deadline"], "created_at": r["created_at"],
            } for r in rows]

        # 用独立线程跑一次性 loop，避免与监控 loop 争抢
        import threading
        box: dict = {}

        def _worker():
            try:
                box["result"] = asyncio.run(_q())
            except Exception as e:                  # 读库失败不拖垮后台页面
                box["error"] = repr(e)

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        t.join(timeout=15)
        if "error" in box:
            print(f"[admin] 读取信息流失败: {box['error']}")
        return box.get("result", [])

    def subs(self) -> list[dict]:
        s = self.runtime.settings
        cfg = load_subscriptions(s.config_dir / "subscriptions.yml")
        return [{
            "user_qq": x.user_qq, "groups": list(x.groups), "cats": list(x.cats),
            "quiet": list(x.quiet), "instant_min_urg": x.instant_min_urg,
            "digest": x.digest,
        } for x in cfg.subs.values()]

    def save_sub(self, payload: dict) -> dict:
        qq = str(payload.get("user_qq") or "").strip()
        groups = [str(g).strip() for g in (payload.get("groups") or []) if str(g).strip()]
        cats = [str(c).strip() for c in (payload.get("cats") or []) if str(c).strip()]
        if not qq or not groups or not cats:
            raise ValueError("user_qq / groups / cats 均不能为空")
        bad = [c for c in cats if c not in CATS]
        if bad:
            raise ValueError(f"未知类别: {bad}（可选 {list(CATS)}）")
        s = self.runtime.settings
        path = s.config_dir / "subscriptions.yml"
        cfg = load_subscriptions(path)
        data = {"subscriptions": {}}
        for old in cfg.subs.values():
            data["subscriptions"][old.user_qq] = {
                "groups": list(old.groups), "cats": list(old.cats),
                "keywords": {"inc": list(old.inc), "exc": list(old.exc)},
                "quiet": list(old.quiet),
                "instant_min_urg": old.instant_min_urg, "digest": old.digest}
        data["subscriptions"][qq] = {
            "groups": groups, "cats": cats,
            "keywords": {"inc": [], "exc": []},
            "quiet": ["23:00-07:00"], "instant_min_urg": 2,
            "digest": bool(payload.get("digest", True))}
        atomic_write_yaml(path, data)
        return {"ok": True, **self._restart_soft()}

    def _restart_soft(self) -> dict:
        """订阅等结构化写入后的软重启：失败不影响已写入的数据，只回报原因。"""
        try:
            return {"restarted": True, **self.restart()}
        except Exception as e:
            return {"restarted": False, "restart_error": friendly_error(e)}

    def delete_sub(self, qq: str) -> dict:
        s = self.runtime.settings
        path = s.config_dir / "subscriptions.yml"
        cfg = load_subscriptions(path)
        if qq not in cfg.subs:
            raise ValueError(f"没有用户 {qq} 的订阅")
        data = {"subscriptions": {}}
        for old in cfg.subs.values():
            if old.user_qq == qq:
                continue
            data["subscriptions"][old.user_qq] = {
                "groups": list(old.groups), "cats": list(old.cats),
                "keywords": {"inc": list(old.inc), "exc": list(old.exc)},
                "quiet": list(old.quiet),
                "instant_min_urg": old.instant_min_urg, "digest": old.digest}
        atomic_write_yaml(path, data)
        return {"ok": True, **self._restart_soft()}

    def scan(self, source_id: str) -> dict:
        p = self.pollers.get(source_id)
        if p is None:
            raise ValueError(
                f"源 {source_id} 已启用但尚未注册：请点顶栏「重启后端」后重试。")
        try:
            fut = asyncio.run_coroutine_threadsafe(p.poll_once(), self.loop)
            return {"ok": True, "new": fut.result(timeout=120)}
        except Exception as e:
            # 手动扫描失败也写回状态，监控源表格能立即看到自然语言错误
            p.stats["errors"] = p.stats.get("errors", 0) + 1
            p.stats["last_error"] = friendly_error(e)
            raise

    def test_push(self, qq: str, token: Optional[str]) -> dict:
        s = self.runtime.settings
        from .contracts import ClassifiedEvent
        item = ClassifiedEvent(
            event_id="test-push", groups=["(测试)"], cat="notice", cat2="notice",
            is_info=1.0, urg=2, action="know", has_ddl=False,
            raw_text="这是一条来自「SEU 消息集散」后台的测试推送。如果你收到了它，"
                     "说明 PushPlus 通道工作正常。", created_at=int(time.time()))
        d = PushPlusDeliverer(default_token=token or s.pushplus_token)
        detail = asyncio.run_coroutine_threadsafe(
            d.deliver(qq, item, "instant"), self.loop).result(timeout=60)
        return {"ok": True, "detail": detail}

    # ------------------------------------------------------------ 结构化配置

    def settings_view(self) -> dict:
        """全量配置：.env 表单 schema + YAML 结构化字段 + 高级 YAML 原文。"""
        from . import settings_schema
        view = settings_schema.read_settings(
            runtime_root() / ".env", self.runtime.settings.config_dir)
        return {"ok": True, **view}

    def save_settings(self, payload: dict) -> dict:
        """全量校验后写回 .env / 各 YAML，然后**自动热重启**后台（ADR-037）。

        重启失败不会回滚已写入的文件（配置本身是合法的），但旧运行时继续工作，
        返回 restart_error 让界面提示手动处理。
        """
        from . import settings_schema
        result = settings_schema.save_settings(
            runtime_root() / ".env", self.runtime.settings.config_dir, payload)
        try:
            info = self.restart()
        except Exception as e:
            return {"ok": True, "restart_required": True, "restarted": False,
                    "restart_error": friendly_error(e), **result}
        return {"ok": True, "restart_required": False, "restarted": True,
                **result, **info}

    # ------------------------------------------------------------ 热重启（ADR-037）

    def restart(self) -> dict:
        """按新配置重建运行时（后台侧采集与分发），返回生效摘要。

        串行化：同一时间只允许一次重启，避免两套运行时并存。
        """
        if not self._restart_lock.acquire(blocking=False):
            raise ValueError("正在重启后台，请稍候")
        try:
            if self.loop is None or not self.loop.is_running():
                raise ValueError("当前运行时不支持热重启（缺少监控事件循环），请手动重启进程")
            fut = asyncio.run_coroutine_threadsafe(self._restart_async(), self.loop)
            return fut.result(timeout=90)
        finally:
            self._restart_lock.release()

    async def _restart_async(self) -> dict:
        from .config import Settings
        from .main import build_runtime, shutdown_runtime, start_background, validate_bootstrap
        # override=True：python-dotenv 默认不覆盖已存在的环境变量，否则读到的还是旧值
        new_settings = Settings.from_env(override=True)
        validate_bootstrap(new_settings)          # 先验证，起不来就别动旧的
        old = self.runtime
        old_telemetry = getattr(old, "telemetry", None)
        old_sink = getattr(old_telemetry, "sink", None)
        new_rt = None
        try:
            new_rt = await build_runtime(new_settings, with_server=False,
                                         telemetry=old_telemetry)
            await start_background(new_rt)
        except Exception:
            try:
                if new_rt is not None:
                    await shutdown_runtime(new_rt)
            finally:
                # 新运行时启动失败时旧运行时继续服务，恢复它原来的落库 sink。
                if old_telemetry is not None:
                    old_telemetry.sink = old_sink
            raise
        self.runtime = new_rt
        self.pollers = new_rt.pollers
        self.started_at = time.time()
        await shutdown_runtime(old)              # 新的起来了再收旧，避免空窗
        sources = [s.id for s in load_web_sources(
            new_settings.config_dir / "web-sources.yml").sources if s.enabled]
        print(f"[admin] 已按新配置热重启：分类器={new_settings.classifier} · "
              f"分发={new_settings.deliver_mode} · 启用源 {len(sources)} 个")
        return {"restarted": True, "classifier": new_settings.classifier,
                "deliver_mode": new_settings.deliver_mode,
                "sources": sources}

    def config_view(self) -> dict:
        root = self.runtime.settings.config_dir
        files = []
        for name in ("groups.yml", "tree.yml", "web-sources.yml",
                     "wechat-mp.yml", "labor.yml", "seu-lectures.yml",
                     "subscriptions.yml"):
            p = root / name
            if p.is_file():
                files.append({"name": name, "content": _mask(p.read_text(
                    encoding="utf-8"))})
        envp = runtime_root() / ".env"
        if envp.is_file():
            files.append({"name": ".env", "content": _mask(envp.read_text(
                encoding="utf-8"))})
        return {"ok": True, "files": files}


def _is_loopback_host(host: str) -> bool:
    value = str(host or "").strip().lower()
    if value == "localhost":
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def validate_admin_binding(host: str, admin_token: str) -> None:
    """非本机监听必须配置进程级令牌，避免服务器版默认裸奔。"""
    if not _is_loopback_host(host) and not str(admin_token or "").strip():
        raise ConfigError(
            "ADMIN_HOST 为非本机地址时必须设置 ADMIN_TOKEN；"
            "请使用高强度随机令牌后完整重启后台进程")


def _admin_credential_ok(header: str, token: str) -> bool:
    scheme, _, supplied = str(header or "").partition(" ")
    if scheme.lower() == "bearer":
        candidate = supplied
    elif scheme.lower() == "basic":
        try:
            raw = base64.b64decode(supplied, validate=True).decode("utf-8")
            username, candidate = raw.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            return False
        if username != "admin":
            return False
    else:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), token.encode("utf-8"))


def create_app(ctx: AdminContext, admin_token: str = "") -> Flask:
    app = Flask(__name__)
    admin_token = str(admin_token or "").strip()

    @app.before_request
    def require_admin_token():
        # identity 只含服务名/版本/端口，供本机启动器识别，保持公开。
        if not admin_token or request.path == "/api/identity":
            return None
        if not _admin_credential_ok(request.headers.get("Authorization", ""), admin_token):
            response = jsonify({"ok": False, "error": "未授权：需要有效管理令牌"})
            response.status_code = 401
            response.headers["WWW-Authenticate"] = 'Basic realm="SEU_Alert Admin"'
            return response
        return None

    def guard(fn):
        def wrapper(*a, **kw):
            try:
                return jsonify(fn(*a, **kw))
            except Exception as e:
                # 原始堆栈在服务端日志里；API 只回自然语言（DNS/超时/登录页等）
                return jsonify({"ok": False, "error": friendly_error(e)}), 400
        wrapper.__name__ = fn.__name__
        return wrapper

    @app.get("/")
    def index():
        return _PAGE

    @app.get("/api/identity")
    def _identity():
        return {"ok": True, "service": "SEU_Alert", "version": "1",
                "port": getattr(ctx, "port", 8000)}
    @app.post("/api/shutdown")
    def _shutdown():
        # 仅允许本机后台页面发来的同源请求；启动器与界面均使用同一 Origin。
        if request.headers.get("Origin", "") != request.host_url.rstrip("/"):
            return jsonify({"ok": False, "error": "仅允许同源关闭请求"}), 403
        threading.Timer(0.3, lambda: os._exit(0)).start()
        return {"ok": True}

    @app.get("/api/status")
    @guard
    def _status():
        return ctx.status()

    @app.get("/api/items")
    @guard
    def _items():
        return {"ok": True, "items": ctx.items(int(request.args.get("limit", 50)))}

    @app.get("/api/subs")
    @guard
    def _subs():
        return {"ok": True, "subs": ctx.subs()}

    @app.post("/api/subs")
    @guard
    def _save_sub():
        return ctx.save_sub(request.get_json(force=True))

    @app.delete("/api/subs/<qq>")
    @guard
    def _del_sub(qq):
        return ctx.delete_sub(qq)

    @app.post("/api/scan/<source_id>")
    @guard
    def _scan(source_id):
        return ctx.scan(source_id)

    @app.post("/api/test-push")
    @guard
    def _test_push():
        body = request.get_json(force=True)
        return ctx.test_push(str(body.get("qq") or "tester"),
                             body.get("token") or None)

    @app.get("/api/settings")
    @guard
    def _settings():
        return ctx.settings_view()

    @app.post("/api/settings")
    @guard
    def _save_settings():
        if not same_origin():
            raise ValueError("跨站请求已被拒绝（Origin 与后台地址不一致）")
        return ctx.save_settings(request.get_json(force=True))

    @app.post("/api/restart")
    @guard
    def _restart():
        if not same_origin():
            raise ValueError("跨站请求已被拒绝（Origin 与后台地址不一致）")
        return {"ok": True, **ctx.restart()}

    @app.get("/api/config")
    @guard
    def _config():
        return ctx.config_view()

    register_review_routes(app, ctx, guard)     # ADR-035：AI 语义审核接口

    return app


# ---------------------------------------------------------------- 启动

def main(host: str = "127.0.0.1", port: int = 8000, open_browser: bool = True) -> None:
    from .main import build_runtime, spawn_web_pollers

    s = Settings.from_env()
    validate_admin_binding(host, s.admin_token)
    s.ensure_dirs()

    loop = asyncio.new_event_loop()

    def _run_loop() -> None:
        asyncio.set_event_loop(loop)
        loop.run_forever()

    threading.Thread(target=_run_loop, daemon=True).start()
    fut = asyncio.run_coroutine_threadsafe(_build(s), loop)
    runtime = fut.result(timeout=60)

    ctx = AdminContext(runtime, runtime.pollers, loop, port=port)
    app = create_app(ctx, admin_token=s.admin_token)
    url = f"http://{host}:{port}"
    print(f"[admin] 后台管理 → {url} （数据目录：{runtime_root()}）")
    auto = open_browser and not os.environ.get("SEU_ALERT_NO_BROWSER")
    if auto:
        def _open() -> None:
            try:
                webbrowser.open(url)
            except Exception as e:          # 浏览器拒绝启动（如 Edge 以管理员运行）不影响服务
                print(f"[admin] 自动打开浏览器失败：{e!r}；请手动访问 {url}")
        threading.Timer(1.0, _open).start()
    else:
        print("[admin] 已禁用自动打开浏览器（--no-browser / SEU_ALERT_NO_BROWSER=1）")
    app.run(host=host, port=port, debug=False, use_reloader=False)


async def _build(s: Settings):
    from .main import build_runtime, start_background

    runtime = await build_runtime(s, with_server=False)
    await start_background(runtime)          # web 轮询 + 临期提醒调度（句柄记在 tasks）
    return runtime


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SEU_Alert 后台管理")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", type=int, default=8000, help="监听端口")
    args = parser.parse_args()
    main(host=args.host, port=args.port, open_browser=not args.no_browser)
