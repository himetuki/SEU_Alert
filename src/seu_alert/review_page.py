"""后台「AI 语义审核」视图的页面片段（ADR-035）：CSS / HTML / JS，由 admin.py 拼入 _PAGE。"""


REVIEW_CSS = r"""
/* ── AI 语义审核视图 · ADR-035 · 全部样式限定在 .rv 作用域 ── */
.rv{
  --rv-canvas:#0e1015;
  --rv-canvas-subtle:#171a21;
  --rv-surface:#12151b;
  --rv-hover:#1a1e26;
  --rv-ink-950:#f1f4f9;
  --rv-ink-900:#e4e8ef;
  --rv-ink-700:#c2c9d5;
  --rv-ink-600:#a7afbc;
  --rv-ink-500:#949dab;
  --rv-ink-400:#8a93a1;
  --rv-ink-300:#3b404b;
  --rv-ink-200:#2b3038;
  --rv-ink-100:#22262d;
  --rv-solid:#4f46e5;
  --rv-solid-hover:#6366f1;
  --rv-on-solid:#ffffff;
  --rv-accent:#aab6ff;
  --rv-accent-solid:#4f46e5;
  --rv-brand-subtle:#1d2440;
  --rv-brand-border:#37416b;
  --rv-pass:#34d399;
  --rv-pass-subtle:#08291f;
  --rv-pass-border:#14532d;
  --rv-warn:#fbbf24;
  --rv-warn-subtle:#2b2210;
  --rv-warn-border:#4a3812;
  --rv-fail:#f87171;
  --rv-fail-subtle:#2c1416;
  --rv-fail-border:#4c1d1d;
  --rv-knob:#ffffff;
  --rv-mono:ui-monospace,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace;
  display:flex;flex-direction:column;gap:16px;
  width:100%;max-width:100%;min-width:0;
  color:var(--rv-ink-600);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif;
  font-size:13px;line-height:1.5;overflow-wrap:anywhere;
}
html[data-theme="light"] .rv{
  --rv-canvas:#f6f7f9;
  --rv-canvas-subtle:#eceef2;
  --rv-surface:#ffffff;
  --rv-hover:#f7f8fb;
  --rv-ink-950:#111318;
  --rv-ink-900:#1b1e26;
  --rv-ink-700:#374151;
  --rv-ink-600:#4b5563;
  --rv-ink-500:#525c6b;
  --rv-ink-400:#646f80;
  --rv-ink-300:#d1d5de;
  --rv-ink-200:#e6e8ec;
  --rv-ink-100:#f1f3f6;
  --rv-solid:#111318;
  --rv-solid-hover:#272b36;
  --rv-on-solid:#ffffff;
  --rv-accent:#312e81;
  --rv-accent-solid:#312e81;
  --rv-brand-subtle:#eef0ff;
  --rv-brand-border:#c7d0f8;
  --rv-pass:#047857;
  --rv-pass-subtle:#ecfdf5;
  --rv-pass-border:#a7f3d0;
  --rv-warn:#92400e;
  --rv-warn-subtle:#fef3c7;
  --rv-warn-border:#fde68a;
  --rv-fail:#dc2626;
  --rv-fail-subtle:#fef2f2;
  --rv-fail-border:#fecaca;
  --rv-knob:#ffffff;
  --rv-mono:ui-monospace,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace;
}
.rv *{min-width:0}
.rv [hidden]{display:none !important}
.rv-c-pass{color:var(--rv-pass)}
.rv-c-warn{color:var(--rv-warn)}
.rv-c-fail{color:var(--rv-fail)}
.rv-c-muted{color:var(--rv-ink-400)}
.rv-pass-text{color:var(--rv-pass)}
.rv-warn-text{color:var(--rv-warn)}
.rv-fail-text{color:var(--rv-fail)}
.rv button,.rv select,.rv [role="switch"],.rv label.rv-clickable{cursor:pointer}
.rv :focus-visible{outline:2px solid var(--rv-accent);outline-offset:2px}
.rv-head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap}
.rv-h1{font-size:22px;font-weight:600;line-height:1.2;color:var(--rv-ink-950);letter-spacing:-.01em}
.rv-sub{margin-top:4px;font-size:12px;color:var(--rv-ink-500);max-width:760px}
.rv-panel{border:1px solid var(--rv-ink-200);border-radius:8px;background:var(--rv-surface);padding:16px;display:flex;flex-direction:column;gap:16px}
.rv-grid-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.rv-grid-4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.rv-grid-2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.rv-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rv-row-between{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.rv-col{display:flex;flex-direction:column;gap:8px;min-width:0}
.rv-section-title{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:var(--rv-ink-900);flex-wrap:wrap}
.rv-card-title{font-size:14px;font-weight:600;color:var(--rv-ink-950)}
.rv-row-title{font-size:13px;font-weight:600;color:var(--rv-ink-900)}
.rv-note{font-size:12px;color:var(--rv-ink-500)}
.rv-hint{font-size:11px;color:var(--rv-ink-500)}
.rv-mono{font-family:var(--rv-mono);font-variant-numeric:tabular-nums}
.rv-ellip{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}
.rv-reason{max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--rv-ink-500);font-size:11px}
.rv-err-chip{max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rv-pill{display:inline-flex;align-items:center;gap:4px;border:1px solid transparent;border-radius:6px;padding:2px 7px;font-size:11px;line-height:1.4;white-space:nowrap;background:var(--rv-ink-100);color:var(--rv-ink-700)}
.rv-pill-pass{background:var(--rv-pass-subtle);border-color:var(--rv-pass-border);color:var(--rv-pass)}
.rv-pill-warn{background:var(--rv-warn-subtle);border-color:var(--rv-warn-border);color:var(--rv-warn)}
.rv-pill-fail{background:var(--rv-fail-subtle);border-color:var(--rv-fail-border);color:var(--rv-fail)}
.rv-pill-brand{background:var(--rv-brand-subtle);border-color:var(--rv-brand-border);color:var(--rv-accent)}
.rv-chip{display:inline-flex;align-items:center;gap:3px;border-radius:4px;padding:1px 6px;font-size:11px;line-height:1.5;white-space:nowrap;background:var(--rv-ink-100);color:var(--rv-ink-700)}
.rv-chip-brand{background:var(--rv-brand-subtle);color:var(--rv-accent)}
.rv-chip-pass{background:var(--rv-pass-subtle);color:var(--rv-pass)}
.rv-chip-warn{background:var(--rv-warn-subtle);color:var(--rv-warn)}
.rv-chip-fail{background:var(--rv-fail-subtle);color:var(--rv-fail)}
.rv-chip-solid{background:var(--rv-ink-300);color:var(--rv-ink-950)}
.rv-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--rv-ink-200);border-radius:6px;background:var(--rv-surface);color:var(--rv-ink-700);font-size:12px;font-weight:500;white-space:nowrap;transition:background-color .2s,border-color .2s,color .2s}
.rv-btn:hover{background:var(--rv-hover);border-color:var(--rv-ink-300);color:var(--rv-ink-950)}
.rv-btn-primary{background:var(--rv-solid);border-color:var(--rv-solid);color:var(--rv-on-solid)}
.rv-btn-primary:hover{background:var(--rv-solid-hover);border-color:var(--rv-solid-hover);color:var(--rv-on-solid)}
.rv-btn-danger{background:var(--rv-fail-subtle);border-color:var(--rv-fail-border);color:var(--rv-fail)}
.rv-btn-danger:hover{background:var(--rv-fail);border-color:var(--rv-fail);color:var(--rv-surface)}
.rv-btn:disabled{opacity:.5;cursor:not-allowed}
.rv-btn-dirty{background:var(--rv-solid-hover);border-color:var(--rv-solid-hover)}
.rv-btn-dirty:hover{background:var(--rv-solid);border-color:var(--rv-solid)}
.rv-text-btn{height:32px;padding:0;border:0;background:none;color:var(--rv-accent);font-size:12px;transition:color .2s}
.rv-text-btn:hover{text-decoration:underline}
.rv-input,.rv-select{height:32px;padding:0 8px;border:1px solid var(--rv-ink-200);border-radius:6px;background:var(--rv-surface);color:var(--rv-ink-950);font-size:12px;max-width:100%}
.rv-input::placeholder{color:var(--rv-ink-400)}
.rv-select{cursor:pointer}
.rv-number{width:68px}
.rv-textarea{width:100%;padding:8px;border:1px solid var(--rv-ink-200);border-radius:6px;background:var(--rv-surface);color:var(--rv-ink-950);font-size:12px;line-height:1.5;resize:vertical}
.rv-textarea-mono{font-family:var(--rv-mono)}
.rv-checkbox{width:14px;height:14px;accent-color:var(--rv-accent);cursor:pointer}
.rv-label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--rv-ink-700)}
.rv-label-inline{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--rv-ink-600)}
.rv-range{flex:1 1 160px;height:32px;accent-color:var(--rv-accent);min-width:120px}
.rv-range-out{min-width:44px;text-align:right;font-family:var(--rv-mono);font-size:12px;color:var(--rv-accent)}
.rv-switch{position:relative;display:inline-flex;width:36px;height:20px;flex-shrink:0;padding:0;border:1px solid transparent;border-radius:999px;background:var(--rv-ink-300);transition:background-color .2s}
.rv-switch[aria-checked="true"]{background:var(--rv-solid)}
.rv-switch::after{content:"";position:absolute;left:2px;top:2px;width:14px;height:14px;border-radius:999px;background:var(--rv-knob);transition:transform .2s}
.rv-switch[aria-checked="true"]::after{transform:translateX(16px)}
.rv-switch:disabled{opacity:.5;cursor:not-allowed}
.rv-seg{display:inline-flex;flex-wrap:wrap;border:1px solid var(--rv-ink-200);border-radius:6px;background:var(--rv-canvas-subtle);overflow:hidden}
.rv-seg button{height:32px;padding:0 10px;border:1px solid transparent;border-right-color:var(--rv-ink-200);background:transparent;color:var(--rv-ink-600);font-size:12px;transition:background-color .2s,color .2s,border-color .2s}
.rv-seg button:last-child{border-right-color:transparent}
.rv-seg button:hover{background:var(--rv-hover);color:var(--rv-ink-950)}
.rv-seg button.is-active{background:var(--rv-brand-subtle);border-color:var(--rv-brand-border);color:var(--rv-accent);font-weight:600}
.rv-seg-pass button.is-active{background:var(--rv-pass-subtle);border-color:var(--rv-pass-border);color:var(--rv-pass)}
.rv-seg-warn button.is-active{background:var(--rv-warn-subtle);border-color:var(--rv-warn-border);color:var(--rv-warn)}
.rv-tabs{display:flex;flex-wrap:wrap;gap:4px;border-bottom:1px solid var(--rv-ink-200)}
.rv-tab{height:32px;padding:0 12px;border:0;border-bottom:2px solid transparent;background:none;color:var(--rv-ink-600);font-size:13px;transition:background-color .2s,color .2s}
.rv-tab:hover{background:var(--rv-hover);color:var(--rv-ink-950)}
.rv-tab[aria-selected="true"]{background:var(--rv-brand-subtle);border-bottom-color:var(--rv-accent);color:var(--rv-accent);font-weight:600}
.rv-tab-dot{display:inline-block;width:5px;height:5px;margin-left:5px;border-radius:999px;background:var(--rv-accent);vertical-align:middle}
.rv-engine-top{display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap}
.rv-logo{display:grid;place-items:center;width:36px;height:36px;flex-shrink:0;border-radius:8px;background:var(--rv-brand-subtle);color:var(--rv-accent)}
.rv-engine-main{flex:1 1 320px;min-width:0;display:flex;flex-direction:column;gap:4px}
.rv-toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px 12px;border:1px solid var(--rv-ink-200);border-radius:8px;background:var(--rv-hover)}
.rv-toolbar-note{flex:1 1 260px;font-size:12px;color:var(--rv-ink-700)}
.rv-trial{display:flex;flex-wrap:wrap;gap:8px}
.rv-trial .rv-input{flex:1 1 320px}
.rv-result{display:flex;flex-direction:column;gap:8px;padding:12px;border:1px solid var(--rv-pass-border);border-radius:6px;background:var(--rv-pass-subtle);font-size:12px}
.rv-result-fail{border-color:var(--rv-fail-border);background:var(--rv-fail-subtle)}
.rv-result-head{display:flex;align-items:center;gap:6px;color:var(--rv-pass);font-weight:600}
.rv-result-fail .rv-result-head{color:var(--rv-fail)}
.rv-result-row{display:flex;flex-wrap:wrap;align-items:center;gap:6px;padding:6px 8px;border-radius:4px;background:var(--rv-surface)}
.rv-bar{position:relative;height:8px;border:1px solid var(--rv-brand-border);border-radius:999px;background:var(--rv-ink-300);overflow:hidden}
.rv-bar-fill{position:relative;height:100%;min-width:6%;border-radius:999px;background:var(--rv-accent-solid);overflow:hidden;transition:width .3s ease-out}
.rv-bar-fill::after{content:"";position:absolute;left:0;top:0;bottom:0;width:45%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.45),transparent)}
.rv-pulse{position:relative;display:inline-flex;width:8px;height:8px;flex-shrink:0;border-radius:999px;background:var(--rv-accent-solid)}
.rv-pulse::after{content:"";position:absolute;inset:0;border-radius:999px;background:var(--rv-accent-solid);animation:rv-pulse-ring 1.9s cubic-bezier(.22,1,.36,1) infinite}
.rv-pulse-idle{background:var(--rv-pass)}
.rv-pulse-idle::after{display:none}
.rv-job{display:flex;flex-direction:column;gap:8px;padding:12px;border:1px solid var(--rv-brand-border);border-radius:8px;background:color-mix(in srgb,var(--rv-brand-subtle) 40%,transparent)}
.rv-job-line{display:flex;flex-direction:column;gap:4px;padding:6px 8px;border-radius:4px;background:var(--rv-surface)}
.rv-list{border-top:1px solid var(--rv-ink-200)}
.rv-line{display:flex;flex-direction:column;gap:4px;padding:8px 0;border-bottom:1px solid var(--rv-ink-200)}
.rv-line:last-child{border-bottom:0}
.rv-line-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rv-mini-bar{width:56px;height:6px;flex-shrink:0;border-radius:999px;background:var(--rv-ink-300);overflow:hidden}
.rv-mini-bar i{display:block;height:100%;border-radius:999px;background:var(--rv-pass)}
.rv-dist-bar{display:flex;height:8px;border-radius:999px;background:var(--rv-ink-300);overflow:hidden}
.rv-dist-bar span{display:block;height:100%;transition:width .5s ease-out}
.rv-dist-pass{background:var(--rv-pass)}
.rv-dist-warn{background:var(--rv-warn)}
.rv-dist-fail{background:var(--rv-fail)}
.rv-stat{display:flex;flex-direction:column;gap:4px;padding:10px;border-radius:6px;background:var(--rv-hover)}
.rv-stat-num{font-family:var(--rv-mono);font-size:18px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.2;color:var(--rv-ink-950)}
.rv-stat-label{font-size:12px;color:var(--rv-ink-500)}
.rv-layer{display:flex;flex-direction:column;gap:12px;padding:16px;border:1px solid var(--rv-ink-200);border-radius:8px;background:var(--rv-surface)}
.rv-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.rv-metric{display:flex;flex-direction:column;gap:2px;padding:8px;border-radius:6px;background:var(--rv-hover)}
.rv-metric-num{font-family:var(--rv-mono);font-size:18px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.2;color:var(--rv-ink-950)}
.rv-error-line{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:4px 8px;border-radius:4px;background:var(--rv-fail-subtle);color:var(--rv-fail);font-size:11px}
.rv-switch-row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:10px 12px;border:1px solid var(--rv-ink-200);border-radius:8px;background:var(--rv-hover);transition:border-color .2s,background-color .2s}
.rv-switch-row:hover{border-color:var(--rv-ink-300);background:var(--rv-canvas-subtle)}
.rv-sample-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;padding-top:10px;border-top:1px solid var(--rv-ink-200)}
.rv-pane{display:none;flex-direction:column;gap:12px}
.rv-pane.is-on{display:flex}
.rv-adv{border-top:1px solid var(--rv-ink-200);padding-top:12px;display:flex;flex-direction:column;gap:8px}
.rv-hot-line{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 12px;border:1px solid var(--rv-ink-200);border-radius:8px;background:var(--rv-hover);font-size:12px;color:var(--rv-ink-600)}
.rv-item{display:flex;flex-direction:column;gap:6px;padding:10px 0;border-bottom:1px solid var(--rv-ink-200)}
.rv-item:last-child{border-bottom:0}
.rv-item-top{display:flex;align-items:flex-start;gap:8px}
.rv-flow-error{display:flex;flex-direction:column;gap:3px;width:100%;padding:6px 8px;border-radius:4px;background:var(--rv-fail-subtle)}
.rv-flow-error.rv-warning{background:var(--rv-warn-subtle)}
.rv-hr{border:0;border-top:1px solid var(--rv-ink-200);margin:4px 0}
.rv-health{display:flex;flex-direction:column;gap:6px;padding:10px 12px;border:1px solid var(--rv-ink-200);border-radius:8px;background:var(--rv-hover);font-size:12px;color:var(--rv-ink-600)}
.rv-health[hidden]{display:none}
.rv-health-title{display:flex;align-items:center;gap:6px;font-weight:600;color:var(--rv-ink-900)}
.rv-health-action{padding:6px 8px;border-radius:4px;background:var(--rv-surface);color:var(--rv-ink-700)}
.rv-correct{display:flex;flex-direction:column;gap:10px;margin-top:10px;padding:12px;border:1px solid var(--rv-brand-border);border-radius:8px;background:var(--rv-brand-subtle)}
.rv-correct[hidden]{display:none}
.rv-empty{padding:16px;border:1px dashed var(--rv-ink-200);border-radius:6px;background:var(--rv-hover);color:var(--rv-ink-500);font-size:12px;text-align:center}
.rv-toast{position:fixed;left:50%;bottom:24px;z-index:9999;max-width:min(420px,calc(100vw - 32px));padding:8px 14px;border-radius:6px;background:var(--rv-solid);color:var(--rv-on-solid);font-size:12px;opacity:0;pointer-events:none;transform:translate(-50%,12px);transition:opacity .2s,transform .2s}
.rv-toast.show{opacity:1;transform:translate(-50%,0)}
.rv-toast-fail{background:var(--rv-fail);color:var(--rv-surface)}
.rv-enter{animation:rv-enter 260ms cubic-bezier(.22,1,.36,1) both}
.rv-shimmer{animation:rv-shimmer 1.8s cubic-bezier(.4,0,.2,1) infinite}
@keyframes rv-shimmer{0%{transform:translateX(-100%)}100%{transform:translateX(220%)}}
@keyframes rv-enter{0%{opacity:0;transform:translateY(4px)}100%{opacity:1;transform:translateY(0)}}
@keyframes rv-pulse-ring{0%{transform:scale(.85);opacity:.75}70%{transform:scale(1.95);opacity:0}100%{transform:scale(1.95);opacity:0}}
@media (max-width:760px){
  .rv-head,.rv-engine-top,.rv-toolbar,.rv-trial,.rv-row-between{flex-direction:column;align-items:stretch}
  /* 转成纵向排列后，桌面端作为「宽度基准」的 flex-basis 会变成高度，撑出大片空白 */
  .rv-engine-main,.rv-toolbar-note,.rv-trial .rv-input{flex:1 1 auto;width:100%}
  .rv-grid-3{grid-template-columns:1fr}
  .rv-grid-4{grid-template-columns:repeat(2,minmax(0,1fr))}
  .rv-grid-2{grid-template-columns:1fr}
  .rv-sample-grid{grid-template-columns:1fr}
  .rv-toolbar>*{width:100%}
  .rv-seg,.rv-tabs{width:100%}
  .rv-switch-row{align-items:flex-start}
  .rv-reason{max-width:100%}
}
@media (prefers-reduced-motion:reduce){
  .rv *,.rv *::before,.rv *::after{animation:none !important;transition:none !important}
}
"""

REVIEW_HTML = r"""
<div class="rv" id="rv-root">
  <div class="rv-head">
    <div class="rv-col">
      <h2 class="rv-h1">AI 语义审核</h2>
      <p class="rv-sub">JEV 分类树 · 大模型 · 小模型三条审核工作流的实时进度、状态与结果；口径与偏向保存即生效</p>
    </div>
    <button type="button" class="rv-btn" id="rv-refresh" data-act="refresh" data-testid="rv-refresh" title="重新拉取引擎、统计、设置与样本"><span data-rv-icon="refresh" data-rv-size="13"></span>刷新</button>
  </div>

  <div class="rv-panel" id="rv-engine-panel">
    <div class="rv-engine-top">
      <div class="rv-logo" aria-hidden="true"><span data-rv-icon="bot" data-rv-size="18"></span></div>
      <div class="rv-engine-main">
        <div class="rv-row">
          <span class="rv-card-title">AI 语义审核引擎</span>
          <span class="rv-pill" id="rv-engine-state" data-testid="rv-engine-state">读取中…</span>
          <span class="rv-pill" id="rv-engine-classifier">分类器：—</span>
          <span class="rv-pill rv-mono" id="rv-engine-queue">活动任务 0 · 待复核 0</span>
        </div>
        <p class="rv-note" id="rv-engine-models">正在读取引擎配置…</p>
      </div>
      <button type="button" class="rv-btn" id="rv-test-draft" data-act="test-draft" data-testid="rv-test-draft" title="用当前表单里未保存的口径与偏向跑内置样例，不写回"><span data-rv-icon="flask" data-rv-size="13"></span>测试草稿配置</button>
    </div>

    <div class="rv-toolbar" id="rv-rerun-bar">
      <span class="rv-toolbar-note">历史重审：改完口径、偏向或阈值后，可立即拿历史条目复审验证</span>
      <label class="rv-label-inline" for="rv-rerun-mode">模式
        <select class="rv-select" id="rv-rerun-mode" aria-label="历史重审模式">
          <option value="low_conf">仅低置信条目</option>
          <option value="recent">最近条目重审</option>
          <option value="dropped">复核被 JEV 丢弃的</option>
        </select>
      </label>
      <label class="rv-label-inline" for="rv-rerun-layer">层数
        <select class="rv-select" id="rv-rerun-layer" aria-label="重审执行层">
          <option value="auto">按引擎编排（完整递进流水线）</option>
          <option value="jev">仅 JEV</option>
          <option value="big">大模型</option>
          <option value="small">小模型</option>
        </select>
      </label>
      <label class="rv-label-inline" for="rv-rerun-limit">条数
        <select class="rv-select rv-mono" id="rv-rerun-limit" aria-label="重审条数">
          <option value="20">20</option>
          <option value="50" selected>50</option>
          <option value="100">100</option>
          <option value="200">200</option>
        </select>
      </label>
      <label class="rv-label-inline" id="rv-restore-wrap" hidden for="rv-rerun-restore"><input type="checkbox" class="rv-checkbox" id="rv-rerun-restore">恢复入库（只把复核为信息的写回信息流，不补发推送）</label>
      <label class="rv-label-inline" for="rv-rerun-dry"><input type="checkbox" class="rv-checkbox" id="rv-rerun-dry">仅预览不写回</label>
      <button type="button" class="rv-btn rv-btn-primary" id="rv-rerun-run" data-act="rerun" data-testid="rv-rerun-run" title="启动历史重审任务；同一时间只允许一个"><span data-rv-icon="zap" data-rv-size="13"></span><span id="rv-rerun-run-text">立即执行</span></button>
    </div>

    <div class="rv-trial">
      <input type="text" class="rv-input" id="rv-trial-text" aria-label="试算消息文本" placeholder="粘贴一条消息，看三层模型各自怎么判…">
      <button type="button" class="rv-btn" id="rv-trial-run" data-act="trial" data-testid="rv-trial-run" title="用当前草稿与输入文本试算三层判定"><span data-rv-icon="flask" data-rv-size="13"></span>试算</button>
    </div>
    <div class="rv-result" id="rv-result" data-testid="rv-result" role="status" aria-live="polite" hidden></div>
  </div>

  <div class="rv-panel" id="rv-monitor-panel">
    <div class="rv-row-between">
      <div class="rv-row">
        <span class="rv-pulse rv-pulse-idle" id="rv-live-dot" aria-hidden="true"></span>
        <h3 class="rv-section-title" id="rv-live-title">AI 执行监控</h3>
        <span class="rv-note" id="rv-live-note">等待采集触发、影子抽样或手动重审</span>
      </div>
      <button type="button" class="rv-btn" id="rv-flow-toggle" data-act="flow-toggle" data-testid="rv-flow-toggle" aria-expanded="false" title="展开或收起最近执行流水"><span data-rv-icon="chevron-down" data-rv-size="13"></span><span>最近执行流水 (<span id="rv-flow-count">0</span>)</span></button>
    </div>
    <div class="rv-health" id="rv-health" data-testid="rv-health" aria-live="polite"></div>
    <div class="rv-row-between"><span class="rv-hint" id="rv-last-update">等待监控数据…</span><span class="rv-hint">活动期 400ms 刷新 · 空闲 4s</span></div>
    <div class="rv-col" id="rv-jobs" data-testid="rv-jobs"></div>
    <div class="rv-col" id="rv-calls-wrap">
      <div class="rv-row-between"><span class="rv-note">刚完成的调用</span><span class="rv-hint" id="rv-calls-count">0 条</span></div>
      <div class="rv-list" id="rv-calls" data-testid="rv-calls"></div>
    </div>
    <div class="rv-col" id="rv-flow-wrap">
      <div class="rv-list" id="rv-flow" data-testid="rv-flow"></div>
    </div>
  </div>

  <div class="rv-panel" id="rv-dist-panel">
    <div class="rv-row-between">
      <div class="rv-row"><span data-rv-icon="activity" data-rv-size="14" aria-hidden="true"></span><h3 class="rv-section-title">判定分布</h3><span class="rv-note" id="rv-dist-total">共 0 条已入库信息</span></div>
      <span class="rv-note" id="rv-dist-dropped"></span>
      <span class="rv-note rv-warn-text" id="rv-dist-low-note"></span>
    </div>
    <div class="rv-dist-bar" id="rv-dist-bar" role="img" aria-label="判定分布比例">
      <span class="rv-dist-pass" id="rv-seg-pass" style="width:0" title="已入库 0"></span>
      <span class="rv-dist-warn" id="rv-seg-warn" style="width:0" title="低置信待复核 0"></span>
      <span class="rv-dist-fail" id="rv-seg-fail" style="width:0" title="被模型丢弃 0"></span>
    </div>
    <div class="rv-grid-4">
      <div class="rv-stat"><span class="rv-stat-num rv-c-pass" id="rv-stat-pass">0</span><span class="rv-stat-label">已入库</span></div>
      <div class="rv-stat"><span class="rv-stat-num rv-c-warn" id="rv-stat-low">0</span><span class="rv-stat-label">低置信待复核</span></div>
      <div class="rv-stat"><span class="rv-stat-num rv-c-fail" id="rv-stat-dropped">0</span><span class="rv-stat-label">被模型丢弃</span></div>
      <div class="rv-stat"><span class="rv-stat-num rv-c-muted" id="rv-stat-filtered">0</span><span class="rv-stat-label">预筛拦截(近7天)</span></div>
    </div>
    <div class="rv-row" id="rv-cat-chips" data-testid="rv-cat-chips" aria-label="类别分布"></div>
  </div>

  <div class="rv-panel" id="rv-layers-panel">
    <div class="rv-col"><h3 class="rv-section-title">三模型层监控</h3><span class="rv-note">JEV 分类树 · 大模型 · 小模型；开关、熔断与性能参数即时生效</span></div>
    <div class="rv-grid-3" id="rv-layers">
      <div class="rv-layer" id="rv-layer-jev" data-layer="jev">
        <div class="rv-row-between">
          <div class="rv-row"><span class="rv-card-title">JEV 分类树</span><span class="rv-pill" id="rv-jev-state">读取中</span></div>
          <button type="button" class="rv-switch" role="switch" aria-checked="false" id="rv-sw-jev" data-act="layer-switch" data-layer="jev" data-testid="rv-sw-jev" aria-label="启用或暂停 JEV 分类树层" title="启用或暂停 JEV 分类树层"></button>
        </div>
        <div class="rv-row" id="rv-jev-extra"></div>
        <div class="rv-metrics" id="rv-jev-metrics"></div>
        <div class="rv-col" id="rv-jev-errors"></div>
        <div class="rv-row" id="rv-jev-ctl">
          <label class="rv-label-inline" for="rv-conc-jev">并发上限<input type="number" class="rv-input rv-number" id="rv-conc-jev" min="1" max="16" step="1" data-act="layer-num" data-layer="jev" data-key="concurrency" aria-label="JEV 并发上限"></label>
          <label class="rv-label-inline" for="rv-timeout-jev">超时(秒)<input type="number" class="rv-input rv-number" id="rv-timeout-jev" min="5" max="120" step="1" data-act="layer-num" data-layer="jev" data-key="timeout_sec" aria-label="JEV 超时秒数"></label>
          <button type="button" class="rv-btn rv-btn-danger" id="rv-reset-jev" data-act="reset-breaker" data-layer="jev" title="复位该层熔断" hidden>复位熔断</button>
        </div>
      </div>
      <div class="rv-layer" id="rv-layer-big" data-layer="big">
        <div class="rv-row-between">
          <div class="rv-row"><span class="rv-card-title">大模型</span><span class="rv-pill" id="rv-big-state">读取中</span></div>
          <button type="button" class="rv-switch" role="switch" aria-checked="false" id="rv-sw-big" data-act="layer-switch" data-layer="big" data-testid="rv-sw-big" aria-label="启用或暂停大模型层" title="启用或暂停大模型层"></button>
        </div>
        <div class="rv-row" id="rv-big-extra"></div>
        <div class="rv-metrics" id="rv-big-metrics"></div>
        <div class="rv-col" id="rv-big-errors"></div>
        <div class="rv-row" id="rv-big-ctl">
          <label class="rv-label-inline" for="rv-conc-big">并发上限<input type="number" class="rv-input rv-number" id="rv-conc-big" min="1" max="8" step="1" data-act="layer-num" data-layer="big" data-key="concurrency" aria-label="大模型并发上限"></label>
          <label class="rv-label-inline" for="rv-timeout-big">超时(秒)<input type="number" class="rv-input rv-number" id="rv-timeout-big" min="5" max="180" step="1" data-act="layer-num" data-layer="big" data-key="timeout_sec" aria-label="大模型超时秒数"></label>
          <button type="button" class="rv-btn rv-btn-danger" id="rv-reset-big" data-act="reset-breaker" data-layer="big" title="复位该层熔断" hidden>复位熔断</button>
        </div>
      </div>
      <div class="rv-layer" id="rv-layer-small" data-layer="small">
        <div class="rv-row-between">
          <div class="rv-row"><span class="rv-card-title">小模型</span><span class="rv-pill" id="rv-small-state">读取中</span></div>
          <button type="button" class="rv-switch" role="switch" aria-checked="false" id="rv-sw-small" data-act="layer-switch" data-layer="small" data-testid="rv-sw-small" aria-label="启用或暂停小模型层" title="启用或暂停小模型层"></button>
        </div>
        <div class="rv-row" id="rv-small-extra"></div>
        <div class="rv-metrics" id="rv-small-metrics"></div>
        <div class="rv-col" id="rv-small-errors"></div>
        <div class="rv-row" id="rv-small-ctl">
          <label class="rv-label-inline" for="rv-conc-small">并发上限<input type="number" class="rv-input rv-number" id="rv-conc-small" min="1" max="8" step="1" data-act="layer-num" data-layer="small" data-key="concurrency" aria-label="小模型并发上限"></label>
          <label class="rv-label-inline" for="rv-timeout-small">超时(秒)<input type="number" class="rv-input rv-number" id="rv-timeout-small" min="5" max="180" step="1" data-act="layer-num" data-layer="small" data-key="timeout_sec" aria-label="小模型超时秒数"></label>
          <button type="button" class="rv-btn rv-btn-danger" id="rv-reset-small" data-act="reset-breaker" data-layer="small" title="复位该层熔断" hidden>复位熔断</button>
        </div>
      </div>
    </div>
  </div>

  <div class="rv-panel" id="rv-settings-panel">
    <div class="rv-col">
      <h3 class="rv-section-title"><span data-rv-icon="settings-2" data-rv-size="14" aria-hidden="true"></span>审核口径与偏向</h3>
      <p class="rv-note">偏向、阈值与提示词保存即热生效；模型端点与密钥在「配置概览」页修改。</p>
    </div>

    <div class="rv-col" id="rv-bias-sec">
      <div class="rv-row-between">
        <div class="rv-col"><span class="rv-card-title">审核偏向</span><span class="rv-note">拿不准时倾向判非信息，还是倾向判信息</span></div>
        <div class="rv-seg" id="rv-bias-seg" role="group" aria-label="审核偏向">
          <button type="button" class="is-active" id="rv-bias-strict" data-act="bias" data-value="strict" data-testid="rv-bias-strict" aria-pressed="true">宁漏勿误</button>
          <button type="button" id="rv-bias-balanced" data-act="bias" data-value="balanced" data-testid="rv-bias-balanced" aria-pressed="false">均衡</button>
          <button type="button" id="rv-bias-recall" data-act="bias" data-value="recall" data-testid="rv-bias-recall" aria-pressed="false">宁误勿漏</button>
        </div>
      </div>
      <p class="rv-hint" id="rv-bias-note">strict：拿不准判非信息，紧急度就低不就高</p>
      <div class="rv-grid-2" id="rv-thresholds">
        <label class="rv-label" for="rv-th-is-info">is_info 丢弃阈值（低于则丢弃）
          <span class="rv-row"><input type="range" class="rv-range" id="rv-th-is-info" min="0" max="1" step="0.05" data-testid="rv-th-is-info"><output class="rv-range-out" id="rv-th-is-info-out" for="rv-th-is-info">0.60</output></span>
        </label>
        <label class="rv-label" for="rv-th-low-conf">低置信差值（前两名概率差小于此值）
          <span class="rv-row"><input type="range" class="rv-range" id="rv-th-low-conf" min="0" max="1" step="0.05" data-testid="rv-th-low-conf"><output class="rv-range-out" id="rv-th-low-conf-out" for="rv-th-low-conf">0.15</output></span>
        </label>
      </div>
      <div class="rv-grid-4">
        <label class="rv-label" for="rv-escalate">低置信时交给
          <select class="rv-select" id="rv-escalate"><option value="auto">自动递进（大模型 → 小模型）</option><option value="none">不升级</option><option value="small">仅小模型</option><option value="big">仅大模型</option></select>
        </label>
        <label class="rv-label" for="rv-fallback">失败时兜底
          <select class="rv-select" id="rv-fallback"><option value="auto">自动递进（大模型 → 小模型 → 规则）</option><option value="rules">规则分类器</option><option value="small">小模型</option><option value="big">大模型</option></select>
        </label>
        <label class="rv-label" for="rv-conflict">JEV 与复核不一致
          <select class="rv-select" id="rv-conflict"><option value="jev">以 JEV 为准</option><option value="llm">以复核为准</option><option value="review">保持 JEV 并标低置信</option></select>
        </label>
        <label class="rv-label" for="rv-confidence-floor">置信度下限
          <input type="number" class="rv-input" id="rv-confidence-floor" min="0" max="1" step="0.05" aria-label="置信度下限">
        </label>
      </div>
      <div class="rv-switch-row" id="rv-learn-row">
        <div class="rv-col"><span class="rv-row-title">从管理员纠偏中学习</span><span class="rv-hint" id="rv-learn-note">正样本 0 条 · 负样本 0 条，作为 few-shot 注入大/小模型复核口径</span></div>
        <div class="rv-row">
          <label class="rv-label-inline" for="rv-sample-limit">各取最近<input type="number" class="rv-input rv-number" id="rv-sample-limit" min="0" max="15" step="1" aria-label="各取最近样本条数">条</label>
          <button type="button" class="rv-btn" id="rv-samples-btn" data-act="samples-toggle" aria-expanded="false" data-testid="rv-samples-btn" title="展开或收起纠偏样本"><span data-rv-icon="chevron-down" data-rv-size="13"></span>查看样本</button>
          <button type="button" class="rv-switch" role="switch" aria-checked="false" id="rv-sw-learn" data-act="learn-switch" data-testid="rv-sw-learn" aria-label="从管理员纠偏中学习" title="从管理员纠偏中学习"></button>
        </div>
      </div>
      <div class="rv-sample-grid" id="rv-samples" hidden>
        <div class="rv-col"><span class="rv-hint rv-c-pass">正样本</span><div class="rv-list" id="rv-positive-samples"></div></div>
        <div class="rv-col"><span class="rv-hint rv-c-fail">负样本</span><div class="rv-list" id="rv-negative-samples"></div></div>
      </div>
      <div class="rv-switch-row" id="rv-shadow-row">
        <div class="rv-col"><span class="rv-row-title">影子抽样</span><span class="rv-hint">规则树判定后按比例送模型，只记录不生效，用于对照规则与模型的分歧</span></div>
        <div class="rv-row">
          <input type="number" class="rv-input rv-number" id="rv-shadow-rate" min="0" max="1" step="0.05" aria-label="影子抽样比例">
          <select class="rv-select" id="rv-shadow-layer" aria-label="影子抽样层"><option value="jev">JEV</option><option value="big">大模型</option><option value="small">小模型</option></select>
          <button type="button" class="rv-switch" role="switch" aria-checked="false" id="rv-shadow-on" data-act="shadow-switch" data-testid="rv-shadow-on" aria-label="影子抽样开关" title="影子抽样开关"></button>
        </div>
      </div>
      <div class="rv-row" id="rv-scope-row">
        <span class="rv-note">送审范围</span>
        <div class="rv-seg" id="rv-scope-seg" role="group" aria-label="送审范围">
          <button type="button" class="is-active" id="rv-scope-all" data-act="scope" data-value="all" aria-pressed="true">全部来源</button>
          <button type="button" id="rv-scope-exclude" data-act="scope" data-value="exclude" aria-pressed="false">排除指定来源</button>
          <button type="button" id="rv-scope-only" data-act="scope" data-value="only" aria-pressed="false">仅审指定来源</button>
        </div>
      </div>
      <div class="rv-row" id="rv-scope-sources" hidden>
        <label class="rv-label-inline"><input type="checkbox" class="rv-checkbox" data-act="scope-source" data-source="qq_group">qq_group QQ 群</label>
        <label class="rv-label-inline"><input type="checkbox" class="rv-checkbox" data-act="scope-source" data-source="web_crawl">web_crawl 网站采集</label>
        <label class="rv-label-inline"><input type="checkbox" class="rv-checkbox" data-act="scope-source" data-source="user_report">user_report 用户投稿</label>
      </div>
      <div class="rv-row" id="rv-breaker-row">
        <span class="rv-note">熔断</span>
        <label class="rv-label-inline" for="rv-breaker-failures">连续失败<input type="number" class="rv-input rv-number" id="rv-breaker-failures" min="0" max="50" step="1" aria-label="连续失败熔断次数">次熔断（0 = 关闭）</label>
        <label class="rv-label-inline" for="rv-breaker-cooldown">冷却<input type="number" class="rv-input rv-number" id="rv-breaker-cooldown" min="5" max="3600" step="1" aria-label="熔断冷却秒数">秒</label>
      </div>
    </div>

    <div class="rv-col" id="rv-prompt-sec">
      <div class="rv-hot-line"><span data-rv-icon="zap" data-rv-size="13" aria-hidden="true"></span>口径与偏向保存后热生效，下一次模型调用即采用；模型端点与密钥在「配置概览」页修改（重启生效）。</div>
      <div class="rv-row-between">
        <span class="rv-card-title">审核口径（提示词）</span>
        <span class="rv-hint">切换标签不丢草稿，保存后下一次调用即生效</span>
      </div>
      <div class="rv-tabs" role="tablist" aria-label="审核口径标签">
        <button type="button" class="rv-tab" role="tab" id="rv-tab-jev" data-act="prompt-tab" data-tab="jev" data-testid="rv-tab-jev" aria-selected="true" aria-controls="rv-pane-jev">JEV<span class="rv-tab-dot" id="rv-dot-jev" hidden></span></button>
        <button type="button" class="rv-tab" role="tab" id="rv-tab-big" data-act="prompt-tab" data-tab="big" data-testid="rv-tab-big" aria-selected="false" aria-controls="rv-pane-big">大模型<span class="rv-tab-dot" id="rv-dot-big" hidden></span></button>
        <button type="button" class="rv-tab" role="tab" id="rv-tab-small" data-act="prompt-tab" data-tab="small" data-testid="rv-tab-small" aria-selected="false" aria-controls="rv-pane-small">小模型<span class="rv-tab-dot" id="rv-dot-small" hidden></span></button>
      </div>
      <div class="rv-pane is-on" id="rv-pane-jev" data-pane="jev" role="tabpanel" aria-labelledby="rv-tab-jev">
        <label class="rv-label" for="rv-extra-jev">补充审核规则（推荐 · 自动追加在默认口径之后，优先级高于默认）
          <textarea class="rv-textarea" id="rv-extra-jev" rows="4" placeholder="例如：实验室组会通知一律按讲座处理；转发的不含截止时间的通知不要标紧急"></textarea>
        </label>
        <p class="rv-hint">可随时追加偏好，保存即生效</p>
        <label class="rv-label" for="rv-preamble">审核口径（注入 state 开头；留空用内置默认）<input type="text" class="rv-input" id="rv-preamble"></label>
        <label class="rv-label" for="rv-is-info-instr">is_info 题干覆写（留空用内置默认）<input type="text" class="rv-input" id="rv-is-info-instr"></label>
        <label class="rv-label" for="rv-has-ddl-instr">has_ddl 题干覆写（留空用内置默认）<input type="text" class="rv-input" id="rv-has-ddl-instr"></label>
        <div class="rv-adv">
          <div class="rv-row-between">
            <button type="button" class="rv-btn" id="rv-adv-jev" data-act="adv-toggle" data-tab="jev" aria-expanded="false" data-testid="rv-adv-jev" title="展开或收起完整主提示词">高级：自定义完整主提示词</button>
            <span class="rv-hint" id="rv-prompt-state-jev">（当前使用内置默认，留空可随时吃满版本更新）</span>
          </div>
          <div class="rv-col" id="rv-advbody-jev" hidden>
            <div class="rv-row-between"><span class="rv-hint">留空 = 使用内置默认，可随时吃满版本更新</span><button type="button" class="rv-text-btn" id="rv-restore-jev" data-act="restore-prompt" data-tab="jev" title="恢复内置默认提示词">恢复默认</button></div>
            <textarea class="rv-textarea rv-textarea-mono" id="rv-prompt-jev" rows="11" aria-label="JEV 完整主提示词"></textarea>
          </div>
        </div>
      </div>
      <div class="rv-pane" id="rv-pane-big" data-pane="big" role="tabpanel" aria-labelledby="rv-tab-big">
        <label class="rv-label" for="rv-extra-big">补充审核规则（推荐 · 自动追加在默认口径之后，优先级高于默认）
          <textarea class="rv-textarea" id="rv-extra-big" rows="4" placeholder="例如：辅导员发的收集类消息判 task；拿不准是否作业时判 notice 并降低置信度"></textarea>
        </label>
        <p class="rv-hint">可随时追加偏好，保存即生效</p>
        <label class="rv-label" for="rv-temp-big">温度（0–2，留空 = 不发送该参数）<input type="number" class="rv-input" id="rv-temp-big" min="0" max="2" step="0.1"></label>
        <div class="rv-adv">
          <div class="rv-row-between">
            <button type="button" class="rv-btn" id="rv-adv-big" data-act="adv-toggle" data-tab="big" aria-expanded="false" data-testid="rv-adv-big" title="展开或收起完整主提示词">高级：自定义完整主提示词</button>
            <span class="rv-hint" id="rv-prompt-state-big">（当前使用内置默认，留空可随时吃满版本更新）</span>
          </div>
          <div class="rv-col" id="rv-advbody-big" hidden>
            <div class="rv-row-between"><span class="rv-hint">留空 = 使用内置默认，可随时吃满版本更新</span><button type="button" class="rv-text-btn" id="rv-restore-big" data-act="restore-prompt" data-tab="big" title="恢复内置默认提示词">恢复默认</button></div>
            <textarea class="rv-textarea rv-textarea-mono" id="rv-prompt-big" rows="11" aria-label="大模型完整主提示词"></textarea>
          </div>
        </div>
      </div>
      <div class="rv-pane" id="rv-pane-small" data-pane="small" role="tabpanel" aria-labelledby="rv-tab-small">
        <label class="rv-label" for="rv-extra-small">补充审核规则（推荐 · 自动追加在默认口径之后，优先级高于默认）
          <textarea class="rv-textarea" id="rv-extra-small" rows="4" placeholder="例如：辅导员发的收集类消息判 task；拿不准是否作业时判 notice 并降低置信度"></textarea>
        </label>
        <p class="rv-hint">可随时追加偏好，保存即生效</p>
        <label class="rv-label" for="rv-temp-small">温度（0–2，留空 = 不发送该参数）<input type="number" class="rv-input" id="rv-temp-small" min="0" max="2" step="0.1"></label>
        <div class="rv-adv">
          <div class="rv-row-between">
            <button type="button" class="rv-btn" id="rv-adv-small" data-act="adv-toggle" data-tab="small" aria-expanded="false" data-testid="rv-adv-small" title="展开或收起完整主提示词">高级：自定义完整主提示词</button>
            <span class="rv-hint" id="rv-prompt-state-small">（当前使用内置默认，留空可随时吃满版本更新）</span>
          </div>
          <div class="rv-col" id="rv-advbody-small" hidden>
            <div class="rv-row-between"><span class="rv-hint">留空 = 使用内置默认，可随时吃满版本更新</span><button type="button" class="rv-text-btn" id="rv-restore-small" data-act="restore-prompt" data-tab="small" title="恢复内置默认提示词">恢复默认</button></div>
            <textarea class="rv-textarea rv-textarea-mono" id="rv-prompt-small" rows="11" aria-label="小模型完整主提示词"></textarea>
          </div>
        </div>
      </div>
      <div class="rv-row-between">
        <span class="rv-hint">只提交已改动项；保存后自动刷新引擎状态与判定分布。</span>
        <button type="button" class="rv-btn rv-btn-primary" id="rv-settings-save" data-act="save-settings" data-testid="rv-settings-save" title="保存当前口径与偏向"><span data-rv-icon="check" data-rv-size="13"></span>保存口径</button>
      </div>
    </div>
  </div>

  <div class="rv-panel" id="rv-items-panel">
    <div class="rv-row-between">
      <div class="rv-col"><h3 class="rv-section-title">最近判定样本</h3><span class="rv-note" id="rv-items-hint">按入库时间倒序，展示最近 40 条</span></div>
      <div class="rv-row">
        <div class="rv-seg" id="rv-items-filter" role="group" aria-label="样本筛选">
          <button type="button" class="is-active" id="rv-filter-all" data-act="item-filter" data-value="all" data-testid="rv-filter-all" aria-pressed="true">全部 <span id="rv-cnt-all">0</span></button>
          <button type="button" id="rv-filter-low_conf" data-act="item-filter" data-value="low_conf" data-testid="rv-filter-low_conf" aria-pressed="false">低置信 <span id="rv-cnt-low">0</span></button>
          <button type="button" id="rv-filter-corrected" data-act="item-filter" data-value="corrected" data-testid="rv-filter-corrected" aria-pressed="false">已纠偏 <span id="rv-cnt-corrected">0</span></button>
          <button type="button" id="rv-filter-locked" data-act="item-filter" data-value="locked" data-testid="rv-filter-locked" aria-pressed="false">已锁定 <span id="rv-cnt-locked">0</span></button>
        </div>
        <label class="rv-label-inline" for="rv-items-q"><span data-rv-icon="search" data-rv-size="13" aria-hidden="true"></span><input type="search" class="rv-input" id="rv-items-q" data-testid="rv-items-q" placeholder="搜标题 / 类别 / 来源" aria-label="搜索判定样本"></label>
      </div>
    </div>
    <p class="rv-note" id="rv-items-total">共 0 条</p>
    <div class="rv-list" id="rv-items-list" data-testid="rv-items-list"></div>
    <div class="rv-empty" id="rv-items-empty" hidden>还没有判定记录</div>
  </div>

  <div class="rv-toast" id="rv-toast" role="status" aria-live="polite"></div>
</div>
"""

REVIEW_JS = r"""
(function () {
  'use strict';

  /* ── 自有工具：全部 rv 前缀，不触碰宿主的 $ / api / esc / state / toast ── */
  var V = {
    active: false, full: null, live: null, items: [],
    draft: null, savedSettings: null, savedThresholds: null,
    tab: 'jev', flowAll: false, itemFilter: 'all', itemQ: '',
    skewMs: 0, pollTimer: null, tickTimer: null, debounceTimer: null,
    toastTimer: null, searchTimer: null, ctrls: [],
    forceActiveUntil: 0, correcting: null, saving: false,
    lastUpdate: null, pollFailures: 0
  };

  var RV_CAT_FALLBACK = {
    homework: '作业', exam: '考试', competition: '竞赛', research: '科研',
    exchange: '交流', lecture: '讲座', task: '任务', notice: '通知', chat: '闲聊'
  };
  // ADR-042：运行时 taxonomy 优先；旧接口或异常结构时退回固定九类。
  var RV_CAT = rvClone(RV_CAT_FALLBACK);
  var RV_SECONDARY = {};
  var RV_LABELS = rvClone(RV_CAT_FALLBACK);
  var RV_LAYER = { jev: 'JEV', big: '大模型', small: '小模型', vision: '视觉', rules: '规则树' };
  var RV_STAGE = {
    root: '根调用', branch: '分支', secondary: '次类判定', review: '复核', normalize: '整理',
    ocr: '识图', wechat: '代读', extract: '提取', test: '试算', rerun: '重审'
  };
  var RV_KIND = { rerun: '历史重审', test: '连通试算' };
  var RV_BIAS_NOTE = {
    strict: 'strict：拿不准判非信息、紧急度就低不就高',
    balanced: 'balanced：按原文事实判断',
    recall: 'recall：拿不准判信息、紧急度就高，仅校准验证后使用'
  };
  var RV_ICONS = {
    check: '<path d="M20 6 9 17l-5-5"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/>',
    'chevron-down': '<path d="m6 9 6 6 6-6"/>',
    'chevron-up': '<path d="m6 15 6-6 6 6"/>',
    zap: '<path d="M13 2 4 14h7l-1 8 9-12h-7l1-8z"/>',
    flask: '<path d="M9 3h6M10 3v6l-5 10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1l-5-10V3"/><path d="M7 16h10"/>',
    sparkles: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z"/><path d="M19 17l.7 2.3L22 20l-2.3.7L19 23l-.7-2.3L16 20l2.3-.7L19 17z"/>',
    activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    filter: '<path d="M22 3H2l8 9.5V19l4 2v-8.5L22 3z"/>',
    pause: '<path d="M7 4h4v16H7zM14 4h4v16h-4z"/>',
    play: '<path d="m7 4 13 8-13 8V4z"/>',
    'shield-alert': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M12 8v5M12 17h.01"/>',
    alert: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
    bot: '<path d="M9 3h6v3H9z"/><path d="M6 8h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2z"/><path d="M9 14h.01M15 14h.01M9 18h6"/>',
    'settings-2': '<circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1"/>',
    undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>'
  };

  function rv$(id) { return document.getElementById(id); }
  function rvS(v) { return v === null || v === undefined ? '' : String(v); }
  function rvO(v) { return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; }
  function rvA(v) { return Array.isArray(v) ? v : []; }
  function rvN(v, d) { var n = Number(v); return isFinite(n) ? n : (d || 0); }
  function rvBool(v) { return v === true || v === 1 || v === 'true'; }
  function rvClone(o) { try { return JSON.parse(JSON.stringify(o || {})); } catch (e) { return {}; } }
  function rvEsc(v) {
    if (v === null || v === undefined) return '';
    return String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function rvIcon(name, size) {
    var s = Number(size) || 13;
    return '<svg viewBox="0 0 24 24" width="' + s + '" height="' + s + '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (RV_ICONS[name] || RV_ICONS.activity) + '</svg>';
  }
  function rvHydrateIcons(root) {
    var list = (root || document).querySelectorAll('[data-rv-icon]');
    for (var i = 0; i < list.length; i++) {
      var el = list[i];
      if (el.getAttribute('data-rv-done')) continue;
      el.innerHTML = rvIcon(el.getAttribute('data-rv-icon'), el.getAttribute('data-rv-size') || 13);
      el.setAttribute('data-rv-done', '1');
    }
  }
  function rvSetText(id, text) { var el = rv$(id); if (el) el.textContent = rvS(text); }
  function rvSetVal(id, val) { var el = rv$(id); if (el) el.value = val === null || val === undefined ? '' : String(val); }
  function rvValStr(id, d) { var el = rv$(id); return el ? el.value : (d || ''); }
  function rvValNum(id, d) { var el = rv$(id); if (!el || el.value === '') return d; var n = Number(el.value); return isFinite(n) ? n : d; }
  function rvSetTaxonomy(tax) {
    tax = rvO(tax);
    var cats = rvA(tax.primary), sec = rvO(tax.secondary);
    var nextCats = {}, nextSec = {}, nextLabels = {};
    cats.forEach(function (row) {
      row = rvO(row);
      var id = rvS(row.id);
      if (!id) return;
      var label = rvS(row.label) || id;
      nextCats[id] = label;
      nextLabels[id] = label;
      var subs = [];
      rvA(sec[id]).forEach(function (sub) {
        sub = rvO(sub);
        var sid = rvS(sub.id);
        if (!sid || sid === id) return;
        var slabel = rvS(sub.label) || sid;
        subs.push({ id: sid, label: slabel, criteria: rvS(sub.criteria) });
        nextLabels[sid] = slabel;
      });
      nextSec[id] = subs;
    });
    if (!Object.keys(nextCats).length) return;
    RV_CAT = nextCats;
    RV_SECONDARY = nextSec;
    RV_LABELS = nextLabels;
  }
  function rvCat(c) { return RV_CAT[c] || RV_LABELS[c] || c || '—'; }
  function rvCat2(parent, value) {
    var subs = RV_SECONDARY[parent] || [];
    var normalized = value === null || value === undefined || value === '' || value === parent ? '' : rvS(value);
    for (var i = 0; i < subs.length; i++) if (subs[i].id === normalized) return subs[i].label;
    return subs.length ? subs[0].label : '';
  }
  function rvCatChips(item) {
    var cat = rvS(item.cat), cat2 = rvS(item.cat2);
    var html = rvCat(cat) ? '<span class="rv-chip rv-chip-brand" title="主类别：' + rvEsc(rvCat(cat)) + '">' + rvEsc(rvCat(cat)) + '</span>' : '';
    var sub = rvCat2(cat, cat2);
    if (sub) html += '<span class="rv-chip" title="次类别：' + rvEsc(sub) + '">' + rvEsc(sub) + '</span>';
    return html;
  }
  function rvCatOption(row, selected) {
    var title = row.criteria ? rvEsc(row.label + '：' + row.criteria) : rvEsc(row.label);
    return '<option value="' + rvEsc(row.id) + '" title="' + title + '"' + (selected ? ' selected' : '') + '>' + rvEsc(row.label) + '</option>';
  }
  function rvRebuildCorrectSecondary(selected, root) {
    root = root || document;
    var sel = root.querySelector('[data-correct-cat2]');
    if (!sel) return;
    var subs = RV_SECONDARY[selected] || [];
    var old = V.correctingCat2 || '';
    sel.innerHTML = subs.map(function (row) { return rvCatOption(row, row.id === old); }).join('');
    if (!subs.length) sel.innerHTML = '<option value="">暂无次类别</option>';
  }
  function rvLayer(l) { return RV_LAYER[l] || l || '—'; }
  function rvStage(s) { return RV_STAGE[s] || s || '—'; }
  function rvKind(k) { return RV_KIND[k] || k || '任务'; }
  function rvTrunc(s, n) { var t = rvS(s); return t.length > n ? t.slice(0, n) + '…' : t; }
  function rvPct(v) {
    if (typeof v === 'boolean') return v ? '是' : '否';
    var n = Number(v);
    if (!isFinite(n)) return '—';
    if (n >= 0 && n <= 1) n = n * 100;
    return (Math.round(n * 10) / 10) + '%';
  }
  function rvPctNum(v) { var n = Number(v); if (!isFinite(n)) return 0; return n >= 0 && n <= 1 ? n * 100 : n; }
  function rvMs(v) { var n = Number(v); return (isFinite(n) ? Math.round(n) : 0) + ' ms'; }
  function rvSecs(v) { var n = Number(v) || 0; return n < 1000 ? Math.round(n) + ' ms' : (n / 1000).toFixed(1) + 's'; }
  function rvDur(ms) {
    var n = Math.max(0, Number(ms) || 0) / 1000;
    return n < 10 ? (Math.round(n * 10) / 10) + 's' : Math.round(n) + 's';
  }
  function rvParseTs(ts) {
    if (ts === null || ts === undefined || ts === '') return NaN;
    if (typeof ts === 'number') return ts < 1e11 ? ts * 1000 : ts;
    return Date.parse(ts);
  }
  function rvAgo(ts) {
    var t = rvParseTs(ts);
    if (!isFinite(t)) return '—';
    var d = (Date.now() + V.skewMs - t) / 1000;
    if (d < 0) d = 0;
    if (d < 60) return Math.floor(d) + ' 秒前';
    if (d < 3600) return Math.floor(d / 60) + ' 分钟前';
    if (d < 86400) return Math.floor(d / 3600) + ' 小时前';
    if (d < 2592000) return Math.floor(d / 86400) + ' 天前';
    return new Date(t).toLocaleDateString('zh-CN');
  }
  function rvHHMMSS(ts) {
    var t = rvParseTs(ts);
    if (!isFinite(t)) return '—';
    var d = new Date(t), p = function (n) { return String(n).padStart(2, '0'); };
    return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
  }

  /* ── 请求与提示 ── */
  function rvDropCtrl(ctl) { for (var i = V.ctrls.length - 1; i >= 0; i--) if (V.ctrls[i] === ctl) V.ctrls.splice(i, 1); }
  function rvApi(path, opt, timeoutMs) {
    opt = opt || {};
    var limit = timeoutMs || 20000, ctl = new AbortController();
    var timer = setTimeout(function () { ctl.abort(); }, limit);
    V.ctrls.push(ctl);
    var init = { method: opt.method || 'GET', headers: { 'Content-Type': 'application/json' }, signal: ctl.signal };
    if (opt.body !== undefined) init.body = JSON.stringify(opt.body);
    return fetch(path, init)
      .then(function (r) {
        return r.json().catch(function () {
          return { ok: false, error: '后台返回的不是有效 JSON（HTTP ' + r.status + '），请确认接口已启用后重试' };
        });
      })
      .then(function (j) {
        if (!j || j.ok === false) throw new Error(rvS((j && j.error) || '请求未成功，请稍后重试'));
        return j;
      })
      .catch(function (e) {
        if (e && e.name === 'AbortError') throw new Error('请求超时（' + Math.round(limit / 1000) + 's），请检查后台服务后重试');
        if (e instanceof TypeError) throw new Error('网络连接失败，请确认后台服务正在运行后重试');
        throw e;
      })
      .then(function (j) { clearTimeout(timer); rvDropCtrl(ctl); return j; }, function (e) { clearTimeout(timer); rvDropCtrl(ctl); throw e; });
  }
  function rvToast(msg, kind) {
    var el = rv$('rv-toast');
    if (!el) return;
    el.textContent = rvS(msg);
    if (kind === 'fail') el.classList.add('rv-toast-fail'); else el.classList.remove('rv-toast-fail');
    el.classList.add('show');
    clearTimeout(V.toastTimer);
    V.toastTimer = setTimeout(function () { el.classList.remove('show'); }, 2600);
  }
  function rvShowResult(ok, title, bodyHtml) {
    var el = rv$('rv-result');
    if (!el) return;
    el.className = 'rv-result' + (ok ? '' : ' rv-result-fail');
    el.innerHTML = '<div class="rv-result-head">' + rvIcon(ok ? 'check' : 'x', 13) + rvEsc(title) + '</div>' + bodyHtml;
    el.hidden = false;
  }
  function rvFail(where, err) {
    if (!V.active) return;
    var msg = where + '失败：' + rvS(err && err.message ? err.message : err) + '。请按提示调整后重试';
    rvShowResult(false, '操作未完成', '<div>' + rvEsc(msg) + '</div>');
    rvToast(msg, 'fail');
  }
  function rvSetPill(el, kind, html) {
    if (!el) return;
    el.className = 'rv-pill' + (kind ? ' rv-pill-' + kind : '');
    el.innerHTML = html;
  }

  /* ── 草稿与表单 ── */
  function rvStripThresholds(d) {
    var o = rvClone(d);
    delete o.thresholds;
    return o;
  }
  function rvDeepAssign(dst, src) {
    if (!src || typeof src !== 'object') return dst;
    Object.keys(src).forEach(function (k) {
      if (src[k] && typeof src[k] === 'object' && !Array.isArray(src[k])) {
        if (!dst[k] || typeof dst[k] !== 'object') dst[k] = {};
        rvDeepAssign(dst[k], src[k]);
      } else dst[k] = src[k];
    });
    return dst;
  }
  function rvDiff(base, cur) {
    var out = {};
    Object.keys(cur || {}).forEach(function (k) {
      var a = base ? base[k] : undefined, b = cur[k];
      if (b && typeof b === 'object' && !Array.isArray(b)) {
        var sub = rvDiff(a && typeof a === 'object' ? a : null, b);
        if (Object.keys(sub).length) out[k] = sub;
      } else if (JSON.stringify(a) !== JSON.stringify(b)) out[k] = b;
    });
    return out;
  }
  function rvSegValue(groupId, fallback) {
    var box = rv$(groupId), el = box ? box.querySelector('.is-active') : null;
    return el ? (el.getAttribute('data-value') || fallback) : fallback;
  }
  function rvSetSeg(groupId, value) {
    var box = rv$(groupId);
    if (!box) return;
    var list = box.querySelectorAll('button[data-value]');
    for (var i = 0; i < list.length; i++) {
      var on = list[i].getAttribute('data-value') === value;
      list[i].classList.toggle('is-active', on);
      list[i].setAttribute('aria-pressed', on ? 'true' : 'false');
    }
  }
  function rvSetSwitch(id, on, disabled, title) {
    var el = rv$(id);
    if (!el) return;
    el.setAttribute('aria-checked', on ? 'true' : 'false');
    if (disabled !== undefined) el.disabled = !!disabled;
    if (title) el.title = title;
  }
  function rvSyncForm() {
    if (!V.draft) return;
    var d = V.draft;
    if (!d.bias) d.bias = {};
    var b = d.bias;
    b.escalate_on_low_conf = rvValStr('rv-escalate', 'auto');
    b.fallback_on_error = rvValStr('rv-fallback', 'auto');
    b.conflict = rvValStr('rv-conflict', 'jev');
    b.confidence_floor = rvValNum('rv-confidence-floor', 0);
    b.learn_from_review = rv$('rv-sw-learn') && rv$('rv-sw-learn').getAttribute('aria-checked') === 'true';
    b.sample_limit = rvValNum('rv-sample-limit', 0);
    b.shadow_rate = rvValNum('rv-shadow-rate', 0);
    b.shadow_layer = rvValStr('rv-shadow-layer', 'jev');
    b.breaker_failures = rvValNum('rv-breaker-failures', 0);
    b.breaker_cooldown_sec = rvValNum('rv-breaker-cooldown', 60);
    b.scope_mode = rvSegValue('rv-scope-seg', 'all');
    var srcs = [];
    var srcBox = rv$('rv-scope-sources');
    if (srcBox) {
      var boxes = srcBox.querySelectorAll('input[data-source]');
      for (var i = 0; i < boxes.length; i++) if (boxes[i].checked) srcs.push(boxes[i].getAttribute('data-source'));
    }
    b.scope_sources = srcs;
    if (!d.thresholds) d.thresholds = {};
    d.thresholds.is_info_below = rvValNum('rv-th-is-info', 0.6);
    d.thresholds.low_conf_margin = rvValNum('rv-th-low-conf', 0.15);
    ['jev', 'big', 'small'].forEach(function (l) {
      if (!d[l]) d[l] = {};
      d[l].extra_prompt = rvValStr('rv-extra-' + l, '');
      d[l].system_prompt = rvValStr('rv-prompt-' + l, '');
      if (l === 'jev') {
        d.jev.preamble = rvValStr('rv-preamble', '');
        d.jev.is_info_instructions = rvValStr('rv-is-info-instr', '');
        d.jev.has_ddl_instructions = rvValStr('rv-has-ddl-instr', '');
      } else {
        var t = rvValStr('rv-temp-' + l, '');
        d[l].temperature = t === '' ? null : rvValNum('rv-temp-' + l, 0);
      }
    });
    rvMarkDirty();
  }
  function rvFillForm() {
    var d = V.draft || {}, b = d.bias || {}, th = d.thresholds || {};
    rvSetBias(b.stance || 'strict', true);
    rvSetVal('rv-escalate', b.escalate_on_low_conf || 'auto');
    rvSetVal('rv-fallback', b.fallback_on_error || 'auto');
    rvSetVal('rv-conflict', b.conflict || 'jev');
    rvSetVal('rv-confidence-floor', b.confidence_floor === undefined ? 0 : b.confidence_floor);
    rvSetSwitch('rv-sw-learn', !!b.learn_from_review);
    rvSetVal('rv-sample-limit', b.sample_limit === undefined ? 0 : b.sample_limit);
    rvSetVal('rv-shadow-rate', b.shadow_rate === undefined ? 0 : b.shadow_rate);
    rvSetVal('rv-shadow-layer', b.shadow_layer || 'jev');
    rvSetSwitch('rv-shadow-on', rvN(b.shadow_rate, 0) > 0);
    rvSetVal('rv-breaker-failures', b.breaker_failures === undefined ? 0 : b.breaker_failures);
    rvSetVal('rv-breaker-cooldown', b.breaker_cooldown_sec === undefined ? 60 : b.breaker_cooldown_sec);
    rvSetSeg('rv-scope-seg', b.scope_mode || 'all');
    var srcBox = rv$('rv-scope-sources');
    if (srcBox) {
      var srcs = rvA(b.scope_sources), boxes = srcBox.querySelectorAll('input[data-source]');
      for (var i = 0; i < boxes.length; i++) boxes[i].checked = srcs.indexOf(boxes[i].getAttribute('data-source')) >= 0;
      srcBox.hidden = (b.scope_mode || 'all') === 'all';
    }
    rvSetVal('rv-th-is-info', th.is_info_below === undefined ? 0.6 : th.is_info_below);
    rvSetVal('rv-th-low-conf', th.low_conf_margin === undefined ? 0.15 : th.low_conf_margin);
    rvSetText('rv-th-is-info-out', Number(rvValNum('rv-th-is-info', 0.6)).toFixed(2));
    rvSetText('rv-th-low-conf-out', Number(rvValNum('rv-th-low-conf', 0.15)).toFixed(2));
    ['jev', 'big', 'small'].forEach(function (l) {
      var cfg = d[l] || {};
      rvSetVal('rv-extra-' + l, cfg.extra_prompt || '');
      rvSetVal('rv-prompt-' + l, cfg.system_prompt || '');
      if (l === 'jev') {
        rvSetVal('rv-preamble', cfg.preamble || '');
        rvSetVal('rv-is-info-instr', cfg.is_info_instructions || '');
        rvSetVal('rv-has-ddl-instr', cfg.has_ddl_instructions || '');
      } else {
        rvSetVal('rv-temp-' + l, cfg.temperature === null || cfg.temperature === undefined ? '' : cfg.temperature);
      }
      rvSetText('rv-prompt-state-' + l, cfg.system_prompt ? '（已完全自定义覆盖）' : '（当前使用内置默认，留空可随时吃满版本更新）');
    });
    rvMarkDirty();
  }
  function rvSetBias(value, quiet) {
    if (!V.draft) V.draft = {};
    if (!V.draft.bias) V.draft.bias = {};
    V.draft.bias.stance = value;
    ['strict', 'balanced', 'recall'].forEach(function (k) {
      var el = rv$('rv-bias-' + k);
      if (!el) return;
      var on = k === value;
      el.classList.toggle('is-active', on);
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    rvSetText('rv-bias-note', RV_BIAS_NOTE[value] || '');
    if (!quiet) rvMarkDirty();
  }
  function rvMarkDirty() {
    var sp = rvDiff(V.savedSettings || {}, rvStripThresholds(V.draft || {}));
    var tp = rvDiff(V.savedThresholds || {}, (V.draft && V.draft.thresholds) || {});
    var dirty = Object.keys(sp).length > 0 || Object.keys(tp).length > 0;
    var btn = rv$('rv-settings-save');
    if (btn) btn.classList.toggle('rv-btn-dirty', dirty);
    ['jev', 'big', 'small'].forEach(function (l) {
      var dot = rv$('rv-dot-' + l);
      if (dot) dot.hidden = !(sp[l] !== undefined || sp.bias !== undefined || Object.keys(tp).length > 0);
    });
  }
  function rvSwitchTab(tab) {
    rvSyncForm();
    V.tab = tab;
    ['jev', 'big', 'small'].forEach(function (l) {
      var pane = rv$('rv-pane-' + l), btn = rv$('rv-tab-' + l);
      if (pane) pane.classList.toggle('is-on', l === tab);
      if (btn) btn.setAttribute('aria-selected', l === tab ? 'true' : 'false');
    });
  }

  /* ── 渲染 ── */
  function rvDiagnosis(text) {
    var s = rvS(text).toLowerCase();
    if (s.indexOf('404') >= 0) return { cause: '接口地址不存在或路径不完整', fix: '到「配置概览 → 模型」填写完整接口地址：JEV 以 /v1/systemone 结尾，Chat 以 /v1/chat/completions 结尾；客户端不会自动补路径。保存后会自动重启。' };
    if (s.indexOf('403') >= 0 || s.indexOf('may not use') >= 0 || s.indexOf('权限') >= 0) return { cause: '当前 API Key 没有该模型的使用权限', fix: '到模型网关的 Key 权限页放行对应模型，再回本页点「重启后端」；JEV 需要 decision 类模型，Chat 需要对话模型。' };
    if (s.indexOf('401') >= 0) return { cause: 'API Key 无效或已过期', fix: '到「配置概览 → 模型」重新填写对应层的 API Key，保存后会自动重启。' };
    if (s.indexOf('429') >= 0) return { cause: '请求被模型服务限流', fix: '降低该层并发、稍后重试；若持续限流，检查网关额度或更换模型。' };
    if (s.indexOf('timeout') >= 0 || s.indexOf('超时') >= 0) return { cause: '模型服务响应超时', fix: '在下方调大该层超时秒数并重试；若持续超时，检查模型服务负载与网络。' };
    if (s.indexOf('契约') >= 0 || s.indexOf('json') >= 0 || s.indexOf('字段') >= 0) return { cause: '模型输出未通过审核契约', fix: '查看最近调用的具体字段错误；可重试该批，或在「审核口径与偏向」补充输出要求。该层不会因此熔断。' };
    return { cause: '模型调用失败', fix: '查看下方原始错误；检查端点、密钥与模型权限，修好后点「重启后端」。' };
  }
  function rvRenderHealth() {
    var box = rv$('rv-health');
    if (!box) return;
    var layers = rvA((V.live && V.live.telemetry && V.live.telemetry.layers) || (V.full && V.full.layers));
    var issues = [];
    layers.forEach(function (l) {
      l = rvO(l);
      var name = rvLayer(l.layer), state = rvS(l.state), err = rvS(l.config_error || l.last_error);
      if (state === 'breaker') issues.push({ tone: 'fail', title: name + ' 已熔断：连续失败 ' + rvN(l.consecutive_failures, 0) + ' 次', cause: rvS(l.last_error), fix: '冷却结束后自动恢复；也可点该层「复位熔断」。若错误是 429/5xx，请先降低并发或检查服务。', layer: l.layer });
      else if (l.config_error) issues.push({ tone: 'warn', title: name + ' 配置待修正', cause: l.config_error, fix: rvDiagnosis(l.config_error).fix, layer: l.layer });
      else if (state === 'unconfigured') issues.push({ tone: 'warn', title: name + ' 未配置', cause: '端点、API Key 或模型名缺失，该层不会参与审核。', fix: '到「配置概览 → 模型」补齐连接信息；若只需 JEV 或规则树，可在审核配置中停用该层。', layer: l.layer });
      else if (state === 'disabled') issues.push({ tone: '', title: name + ' 已停用', cause: '该层在审核配置中被关闭，不会调用模型。', fix: '如需恢复，在该层卡片打开开关。', layer: l.layer });
      else if (state === 'paused') issues.push({ tone: '', title: name + ' 已暂停', cause: '管理员暂停了该层，新请求会跳过它并走降级链。', fix: '确认无任务运行后，在该层卡片打开开关恢复。', layer: l.layer });
      else if (err) issues.push({ tone: 'warn', title: name + ' 最近调用失败（当前可重试）', cause: err, fix: rvDiagnosis(err).fix, layer: l.layer });
    });
    if (!issues.length) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    box.innerHTML = issues.map(function (x, i) {
      return '<div class="rv-health-title rv-c-' + x.tone + '">' + rvIcon(x.tone === 'fail' ? 'x' : (x.tone === 'warn' ? 'alert' : 'info'), 13) + rvEsc(x.title) + '</div>' +
        '<div><b>原因：</b>' + rvEsc(x.cause || '未知') + '</div>' +
        '<div class="rv-health-action"><b>如何修复：</b>' + rvEsc(x.fix) + '</div>' +
        (x.layer ? '<div class="rv-row"><button type="button" class="rv-btn" data-act="focus-layer" data-layer="' + rvEsc(x.layer) + '">定位到该层</button><button type="button" class="rv-btn" data-act="goto-config">打开模型配置</button></div>' : '');
    }).join('<hr class="rv-hr">');
  }
  function rvRenderEngine() {
    var data = V.full || {};
    var layers = rvA((V.live && V.live.telemetry && V.live.telemetry.layers) || data.layers);
    var breaker = layers.some(function (l) { return rvS(l && l.state) === 'breaker'; });
    // 配置 / 权限类错误（401/403/404/422）不是"运行故障"，单独提示且不触发熔断（ADR-040）
    var cfgErr = layers.filter(function (l) { return l && rvS(l.config_error); });
    var anyOn = layers.some(function (l) {
      var s = rvS(l && l.state);
      return l && l.enabled !== false && l.configured !== false && (s === 'running' || s === 'idle' || s === 'breaker');
    });
    var statePill = rv$('rv-engine-state');
    if (cfgErr.length) {
      rvSetPill(statePill, 'warn', rvIcon('shield-alert', 11) + ' 配置待修正');
      statePill.title = rvS(cfgErr[0].config_error);
    } else if (breaker) {
      rvSetPill(statePill, 'fail', rvIcon('shield-alert', 11) + ' 存在异常');
      statePill.title = '连续请求失败触发熔断，冷却后自动恢复';
    } else if (anyOn) {
      rvSetPill(statePill, 'pass', rvIcon('check', 11) + ' 整体运行中');
      statePill.title = '';
    } else {
      rvSetPill(statePill, 'warn', rvIcon('x', 11) + ' 全部暂停或未配置');
      statePill.title = '';
    }
    rvSetPill(rv$('rv-engine-classifier'), '', '分类器：' + (data.classifier === 'tree' ? 'JEV 分类树' : '规则树'));
    var models = rvO(data.models);
    function line(key, label) {
      var m = rvO(models[key]);
      if (!m.configured) return '<span class="rv-warn-text">' + rvEsc(label + ' · 未配置') + '</span>';
      return rvEsc(label + ' · ' + (m.model || '—') + ' @ ' + (m.host || '—') + ' · Key ' + (m.key_hint || '—'));
    }
    var el = rv$('rv-engine-models');
    if (el) el.innerHTML = line('jev', 'JEV') + '<br>' + line('big', '大模型') + '<br>' + line('small', '小模型');
    rvRenderHealth();
    rvRenderQueue();
  }
  function rvRenderQueue() {
    var jobs = rvA(V.live && V.live.telemetry && V.live.telemetry.active).length;
    var pending = rvN((V.full && V.full.pending_review) || (V.full && V.full.stats && V.full.stats.low_conf_unlocked), 0);
    rvSetText('rv-engine-queue', '活动任务 ' + jobs + ' · 待复核 ' + pending);
  }
  function rvHasActiveJob() {
    var live = rvA(V.live && V.live.telemetry && V.live.telemetry.active);
    return live.length > 0 || V.forceActiveUntil > Date.now();
  }
  function rvRenderLive() {
    var tel = rvO(V.live && V.live.telemetry);
    var jobs = rvA(tel.active), hist = rvA(tel.history), recent = rvA(tel.recent);
    var on = rvHasActiveJob();
    var dot = rv$('rv-live-dot');
    if (dot) dot.classList.toggle('rv-pulse-idle', !on);
    rvSetText('rv-live-title', on ? 'AI 实时审核进行中' : 'AI 执行监控');
    rvSetText('rv-live-note', on ? '每 400ms 刷新；每完成一批立即更新' : (hist.length ? '最近记录 ' + hist.length + ' 轮执行' : '等待采集触发、影子抽样或手动重审'));
    rvSetText('rv-flow-count', hist.length);
    rvRenderJobs(jobs);
    rvRenderCalls(recent);
    rvRenderFlow(hist);
    rvRenderQueue();
    rvSetText('rv-last-update', '监控更新于 ' + new Date().toLocaleTimeString('zh-CN', { hour12: false }));
    rvToggleRerunButton();
  }
  function rvVerdictIcon(v) {
    v = rvO(v);
    if (v.dropped) return rvIcon('x', 12);
    if (v.low_conf) return rvIcon('shield-alert', 12);
    return rvIcon('check', 12);
  }
  function rvVerdictTone(v) { v = rvO(v); return v.dropped ? 'rv-fail-text' : (v.low_conf ? 'rv-warn-text' : 'rv-pass-text'); }
  function rvRenderJobs(jobs) {
    var host = rv$('rv-jobs');
    if (!host) return;
    if (!jobs.length) { host.innerHTML = ''; return; }
    var html = '';
    jobs.forEach(function (j) {
      j = rvO(j);
      var total = rvN(j.total, 0), done = rvN(j.done, 0), failed = rvN(j.failed, 0);
      var changed = rvN(j.changed, 0), passed = Math.max(0, done - changed - failed);
      var pct = total > 0 ? Math.min(100, Math.round(((done + failed) / total) * 100)) : 0;
      var tb = rvN(j.total_batches, 0), db = rvN(j.done_batches, 0);
      if (tb > 0 && total === 0) pct = Math.min(100, Math.round(db / tb * 100));
      var batch = Math.min(db + 1, Math.max(tb, 1));
      html += '<div class="rv-job rv-enter" data-job-id="' + rvEsc(j.id) + '" data-testid="rv-job">';
      html += '<div class="rv-row-between"><div class="rv-row">';
      html += '<span class="rv-pill ' + (j.kind === 'test' ? 'rv-pill-pass' : '') + '">' + rvEsc(rvKind(j.kind)) + '</span>';
      html += '<span class="rv-row-title rv-ellip">' + rvEsc(j.label || '重审任务') + '</span>';
      html += '<span class="rv-chip rv-chip-brand">' + rvEsc(rvLayer(j.layer)) + '</span>';
      html += '<span class="rv-chip rv-mono">' + rvEsc(j.model || rvLayer(j.layer)) + '</span>';
      html += '</div><div class="rv-row rv-mono">';
      html += '<span>第 ' + rvEsc(batch) + ' / ' + rvEsc(tb) + ' 批</span><span>·</span>';
      html += '<span class="rv-row">' + rvIcon('clock', 11) + '<span data-rv-start="' + rvEsc(j.started_at || '') + '">0s</span></span>';
      html += '</div></div>';
      html += '<div class="rv-bar" title="' + rvEsc('进度 ' + pct + '%') + '"><div class="rv-bar-fill rv-shimmer" style="width:' + Math.max(6, pct) + '%"></div></div>';
      html += '<div class="rv-row rv-mono">';
      html += '<span>进度 ' + done + '/' + total + '（' + pct + '%）</span>';
      html += '<span class="rv-pass-text">通过 ' + passed + '</span>';
      html += '<span class="rv-warn-text">改判 ' + changed + '</span>';
      if (failed > 0) html += '<span class="rv-fail-text">失败 ' + failed + '</span>';
      html += '<span class="rv-hint">' + (failed > 0 ? '已有 ' + failed + ' 条失败，详见执行流水' : '正在处理，完成后自动更新结果') + '</span>';
      html += '</div>';
      var lastError = rvA(j.recent).map(function (ev) { return rvS(rvO(ev).reason); }).filter(Boolean)[0] || '';
      if (failed > 0) {
        var errText = rvS(j.last_error || lastError), diag = rvDiagnosis(errText);
        html += '<div class="rv-flow-error"><div class="rv-fail-text"><b>失败原因：</b>' + (errText ? rvEsc(rvTrunc(errText, 160)) : '已处理 ' + failed + ' 条，模型未返回可采纳结果。') + '</div>' +
          '<div class="rv-hint"><b>如何修复：</b>' + rvEsc(diag.fix) + '</div></div>';
      }
      var evs = rvA(j.recent).slice(-4).reverse();
      if (evs.length) {
        html += '<div class="rv-col"><span class="rv-hint">刚完成的判定</span>';
        evs.forEach(function (ev) {
          ev = rvO(ev);
          html += '<div class="rv-job-line rv-enter"><span class="' + rvVerdictTone(ev) + '">' + rvVerdictIcon(ev) + '</span>';
          html += '<span class="rv-row-title rv-ellip">' + rvEsc(ev.title || '—') + '</span>';
          html += '<span class="rv-chip">' + rvEsc(rvCat(ev.cat)) + '</span>';
          html += '<span class="rv-chip rv-chip-brand">' + rvEsc(rvLayer(ev.by)) + '</span>';
          html += '<span class="rv-reason" title="' + rvEsc(ev.reason || '') + '">' + rvEsc(rvTrunc(ev.reason || '', 30)) + '</span></div>';
        });
        html += '</div>';
      }
      html += '</div>';
    });
    host.innerHTML = html;
    rvTickRuntime();
  }
  function rvLayerPill(layer) {
    if (layer === 'jev') return 'rv-pill-pass';
    if (layer === 'big') return 'rv-pill-brand';
    if (layer === 'small') return 'rv-pill-warn';
    return '';
  }
  function rvRenderCalls(recent) {
    var host = rv$('rv-calls');
    if (!host) return;
    rvSetText('rv-calls-count', recent.length + ' 条');
    if (!recent.length) { host.innerHTML = '<div class="rv-empty">还没有模型调用记录</div>'; return; }
    var html = '';
    recent.slice(0, 8).forEach(function (c) {
      c = rvO(c);
      var ok = c.ok !== false, v = rvO(c.verdict);
      html += '<div class="rv-line rv-enter"><div class="rv-line-row">';
      html += '<span class="rv-pill ' + rvLayerPill(c.layer) + '">' + rvEsc(rvLayer(c.layer)) + '</span>';
      html += '<span class="rv-chip">' + rvEsc(rvStage(c.stage)) + '</span>';
      html += '<span class="' + (ok ? 'rv-pass-text' : 'rv-fail-text') + '">' + rvIcon(ok ? 'check' : 'x', 12) + '</span>';
      html += '<span class="rv-row-title rv-ellip">' + rvEsc(c.title || c.ref || '—') + '</span>';
      if (v.cat || v.is_info !== undefined) {
        html += '<span class="rv-chip ' + (v.dropped ? 'rv-chip-fail' : '') + '">' + rvEsc(rvCat(v.cat)) + ' · is_info ' + rvEsc(rvPct(v.is_info)) + '</span>';
      }
      html += '<span class="rv-mono rv-hint">' + rvEsc(rvMs(c.latency_ms)) + '</span>';
      if (rvN(c.in_tokens, 0) !== 0 || rvN(c.out_tokens, 0) !== 0) {
        html += '<span class="rv-mono rv-hint">in ' + rvN(c.in_tokens, 0) + ' / out ' + rvN(c.out_tokens, 0) + '</span>';
      }
      html += '</div>';
      if (c.err) {
        var d = rvDiagnosis(c.err);
        html += '<div class="rv-flow-error"><div class="rv-fail-text" title="' + rvEsc(c.err) + '"><b>失败原因：</b>' + rvEsc(rvTrunc(c.err, 120)) + '</div><div class="rv-hint"><b>如何修复：</b>' + rvEsc(d.fix) + '</div></div>';
      }
      html += '</div>';
    });
    host.innerHTML = html;
  }
  function rvRenderFlow(hist) {
    var host = rv$('rv-flow');
    if (!host) return;
    if (!hist.length) { host.innerHTML = '<div class="rv-empty">还没有执行流水</div>'; return; }
    var list = V.flowAll ? hist : hist.slice(0, 4), html = '';
    list.forEach(function (r) {
      r = rvO(r);
      var done = rvN(r.done, 0), changed = rvN(r.changed, 0), failed = rvN(r.failed, 0);
      var succeeded = Math.max(0, done - failed);
      var passed = Math.max(0, succeeded - changed);
      var ratio = done > 0 ? Math.round(succeeded / done * 100) : 0;
      var status = r.status || (r.error ? (failed > 0 && succeeded > 0 ? 'partial' : 'failed')
        : failed > 0 && succeeded > 0 ? 'partial' : failed > 0 ? 'failed' : 'success');
      var statusMeta = status === 'success' ? ['rv-pass-text', 'check', '全部成功']
        : status === 'partial' ? ['rv-warn-text', 'alert', '部分失败']
        : status === 'empty' ? ['rv-warn-text', 'x', '无待审条目']
        : status === 'cancelled' ? ['rv-warn-text', 'x', '已取消']
        : ['rv-fail-text', 'x', '执行失败'];
      html += '<div class="rv-line rv-enter"><div class="rv-line-row">';
      html += '<span class="' + statusMeta[0] + '" title="' + rvEsc(statusMeta[2]) + '">' + rvIcon(statusMeta[1], 13) + '</span>';
      html += '<span class="rv-pill ' + (r.kind === 'test' ? 'rv-pill-pass' : '') + '">' + rvEsc(rvKind(r.kind)) + '</span>';
      html += '<span class="rv-row-title rv-ellip">' + rvEsc(r.label || '—') + '</span>';
      html += '<span class="rv-chip rv-chip-brand">' + rvEsc(rvLayer(r.layer)) + '</span>';
      html += '<div class="rv-mini-bar" title="' + rvEsc('成功 ' + succeeded + ' / 失败 ' + failed + ' / 改判 ' + changed) + '"><i style="width:' + ratio + '%"></i></div>';
      html += '<span class="rv-mono">' + done + ' 条（成功 ' + succeeded + ' / 失败 ' + failed + ' / 改判 ' + changed + '）</span>';
      if (rvN(r.skipped, 0) > 0) html += '<span class="rv-hint rv-mono">跳过 ' + rvN(r.skipped, 0) + '</span>';
      if (r.dry_run) html += '<span class="rv-chip">预览</span>';
      if (r.error) {
        var diag = rvDiagnosis(r.error);
        html += '<div class="rv-flow-error"><div class="rv-fail-text" title="' + rvEsc(r.error) + '"><b>失败原因：</b>' + rvEsc(rvTrunc(r.error, 160)) + '</div>' +
          '<div class="rv-hint"><b>如何修复：</b>' + rvEsc(diag.fix) + '</div></div>';
      }
      if (status === 'partial' && !r.error) {
        html += '<div class="rv-flow-error rv-warning"><div class="rv-warn-text"><b>为什么警告：</b>' + failed + ' 条失败，其余 ' + succeeded + ' 条已完成' + (r.dry_run ? '；当前为预览，未写回数据库' : '') + '。</div>' +
          '<div class="rv-hint"><b>如何修复：</b>查看「刚完成的调用」中的具体错误；修复端点、权限或输出契约后重新执行失败范围。</div></div>';
      } else if (status === 'partial') {
        html += '<div class="rv-hint rv-warn-text"><b>为什么警告：</b>' + failed + ' 条失败，其余 ' + succeeded + ' 条已完成' + (r.dry_run ? '；当前为预览，未写回数据库' : '') + '。</div>';
      } else if (status === 'empty') {
        if (r.mode === 'low_conf') {
          var lowReady = rvN(V.full && V.full.stats && V.full.stats.low_conf_unlocked, 0);
          var lowLocked = rvN(V.full && V.full.stats && V.full.stats.low_conf_locked, 0);
          html += lowReady > 0
            ? '<div class="rv-hint rv-warn-text"><b>为什么警告：</b>当前可重审的低置信条目已变化，请刷新后重试。</div>'
            : '<div class="rv-hint rv-warn-text"><b>为什么警告：</b>没有可重审的低置信条目' + (lowLocked ? '（' + lowLocked + ' 条已锁定，自动跳过；如需重审请先解除锁定）' : '') + '；不会调用模型，也不会改写数据。</div>';
        } else if (r.mode === 'dropped') {
          html += '<div class="rv-hint rv-warn-text"><b>为什么警告：</b>没有待恢复的被 JEV 丢弃条目；不会调用模型，也不会改写数据。</div>';
        } else {
          html += '<div class="rv-hint rv-warn-text"><b>为什么警告：</b>所选范围内没有待审条目；不会调用模型，也不会改写数据。</div>';
        }
      } else if (status === 'cancelled') {
        html += '<div class="rv-hint rv-warn-text"><b>为什么警告：</b>任务被管理员取消，未完成的条目保持原判定；确认任务可以继续时，重新执行即可。</div>';
      }
      html += '<span class="rv-mono rv-hint">' + rvEsc(rvAgo(r.finished_at)) + '</span>';
      html += '</div></div>';
    });
    host.innerHTML = html;
  }
  function rvRenderDist() {
    var st = rvO(V.full && V.full.stats);
    var lowTotal = rvN(st.low_conf, 0), lowReady = rvN(st.low_conf_unlocked, lowTotal);
    var pass = rvN(st.items_total, 0), low = lowReady, drop = rvN(st.dropped_jev, 0);
    var lockedLow = rvN(st.low_conf_locked, Math.max(0, lowTotal - lowReady));
    var f = rvO(st.filtered_7d);
    var filtered = rvN(f.keyword, 0) + rvN(f.dedup, 0) + rvN(f.sender_filter, 0);
    rvSetText('rv-stat-pass', pass); rvSetText('rv-stat-low', low);
    rvSetText('rv-stat-dropped', drop); rvSetText('rv-stat-filtered', filtered);
    rvSetText('rv-dist-total', '共 ' + pass + ' 条已入库信息');
    rvSetText('rv-dist-low-note', lowTotal > lowReady ? '低置信共 ' + lowTotal + ' 条，其中 ' + lockedLow + ' 条已锁定，不参与重审' : '');
    rvSetText('rv-dist-dropped', drop > 0 ? '另有 ' + drop + ' 条被 JEV 丢弃' : '');
    var sum = pass + low + drop;
    var wp = sum ? pass / sum * 100 : 0, wl = sum ? low / sum * 100 : 0, wf = sum ? drop / sum * 100 : 0;
    [['rv-seg-pass', wp, '已入库 ' + pass], ['rv-seg-warn', wl, '低置信待复核 ' + low + (lockedLow ? '（另有 ' + lockedLow + ' 条已锁定，不参与重审）' : '')], ['rv-seg-fail', wf, '被模型丢弃 ' + drop]].forEach(function (x) {
      var el = rv$(x[0]);
      if (!el) return;
      el.style.width = Math.round(x[1] * 10) / 10 + '%';
      el.title = x[2];
    });
    var by = rvA(st.by_cat).slice().sort(function (a, b) { return rvN(b && b.n, 0) - rvN(a && a.n, 0); });
    var host = rv$('rv-cat-chips');
    if (!host) return;
    if (!by.length) { host.innerHTML = '<span class="rv-hint">暂无类别分布</span>'; return; }
    host.innerHTML = by.map(function (c) {
      c = rvO(c);
      var label = rvCat(c.cat);
      return '<button type="button" class="rv-chip" data-act="cat-filter" data-cat="' + rvEsc(c.cat) + '" data-testid="rv-cat-' + rvEsc(c.cat) + '" title="点击在最近判定样本中筛选" aria-label="筛选主类别 ' + rvEsc(label) + '">' + rvEsc(label) + ' <span class="rv-mono">' + rvN(c.n, 0) + '</span></button>';
    }).join('');
    rvRenderItemCounts();
  }
  function rvRenderItemCounts() {
    var st = rvO(V.full && V.full.stats);
    rvSetText('rv-cnt-all', rvN(st.items_total, 0));
    rvSetText('rv-cnt-low', rvN(st.low_conf, 0));
    rvSetText('rv-cnt-locked', rvN(st.locked, 0));
    rvSetText('rv-cnt-corrected', rvN(st.corrected, 0));
    var lowFilter = rv$('rv-filter-low_conf');
    if (lowFilter) {
      var ready = rvN(st.low_conf_unlocked, rvN(st.low_conf, 0));
      var locked = rvN(st.low_conf_locked, Math.max(0, rvN(st.low_conf, 0) - ready));
      var label = rvN(st.low_conf, 0) + (locked ? '（可重审 ' + ready + '）' : '');
      if (lowFilter.lastChild && lowFilter.lastChild.nodeType === 3) lowFilter.lastChild.nodeValue = label;
      lowFilter.title = '低置信共 ' + rvN(st.low_conf, 0) + ' 条；可重审 ' + ready + ' 条' + (locked ? '；已锁定 ' + locked + ' 条不参与重审' : '');
    }
  }
  var RV_STATE_META = {
    running: ['pass', '运行中'], idle: ['', '空闲'], paused: ['', '已暂停'],
    breaker: ['fail', '熔断中'], unconfigured: ['warn', '未配置'], disabled: ['', '已停用']
  };
  function rvRenderLayers() {
    var tel = rvO(V.live && V.live.telemetry);
    var layers = rvA(tel.layers);
    if (!layers.length) layers = rvA(V.full && V.full.layers);
    if (!layers.length) return;
    layers.forEach(function (l) {
      l = rvO(l);
      var key = rvS(l.layer);
      if (['jev', 'big', 'small'].indexOf(key) < 0) return;
      var meta = RV_STATE_META[rvS(l.state)] || ['', rvS(l.state) || '—'];
      var pill = rv$('rv-' + key + '-state');
      if (pill) {
        rvSetPill(pill, meta[0], rvEsc(meta[1]));
        if (l.state === 'breaker') pill.title = '连续失败 ' + rvN(l.consecutive_failures, 0) + ' 次，冷却至 ' + rvHHMMSS(l.breaker_until);
        else pill.title = '';
      }
      var unconfigured = l.state === 'unconfigured' || l.configured === false;
      rvSetSwitch('rv-sw-' + key, !!l.enabled && !l.paused && l.state !== 'disabled' && l.state !== 'paused', unconfigured, unconfigured ? '端点或密钥未配置，请到「配置」页填写' : '启用或暂停该层');
      var reset = rv$('rv-reset-' + key);
      if (reset) reset.hidden = l.state !== 'breaker';
      var extra = rv$('rv-' + key + '-extra');
      if (extra) {
        extra.innerHTML = '<span class="rv-chip rv-mono">' + rvEsc(l.model || '—') + '</span>' +
          '<span class="rv-chip rv-chip-brand">进行中 ' + rvN(l.inflight, 0) + '</span>' +
          '<span class="rv-chip">并发 ' + rvN(l.concurrency, 0) + '</span>';
      }
      var calls = rvN(l.calls, 0);
      // 还没调用过时成功率/耗时没有意义：显示「—」而不是误导性的 0%
      var hasRate = calls > 0 && l.success_rate !== null && l.success_rate !== undefined;
      var rate = hasRate ? rvN(l.success_rate, 0) * 100 : 0;
      var rateTone = hasRate ? (rate < 50 ? 'rv-c-fail' : (rate < 80 ? 'rv-c-warn' : '')) : '';
      var hasLat = l.avg_ms !== null && l.avg_ms !== undefined;
      var metrics = [
        ['累计调用', calls, ''], ['成功率', hasRate ? (Math.round(rate * 10) / 10) + '%' : '—', rateTone],
        ['平均耗时', hasLat ? Math.round(rvN(l.avg_ms, 0)) + ' ms' : '—', ''],
        ['P95', l.p95_ms !== null && l.p95_ms !== undefined ? Math.round(rvN(l.p95_ms, 0)) + ' ms' : '—', ''],
        ['输入 token', rvN(l.in_tokens, 0), ''], ['输出 token', rvN(l.out_tokens, 0), '']
      ];
      var mh = rv$('rv-' + key + '-metrics');
      if (mh) mh.innerHTML = metrics.map(function (m) {
        return '<div class="rv-metric"><span class="rv-metric-num ' + m[2] + '">' + rvEsc(m[1]) + '</span><span class="rv-stat-label">' + rvEsc(m[0]) + '</span></div>';
      }).join('');
      var errBox = rv$('rv-' + key + '-errors');
      if (errBox) {
        var eh = '';
        if (l.config_error) {
          eh += '<div class="rv-error-line" title="' + rvEsc(l.config_error) + '">配置类：' + rvEsc(rvTrunc(l.config_error, 90)) + ' · ' + rvEsc(rvAgo(l.last_error_at)) + '</div>' +
            '<div class="rv-hint">改好端点 / 模型 / 权限后点「重启后端」即可；这类错误不会触发熔断</div>';
        } else if (l.last_error) {
          eh += '<div class="rv-error-line" title="' + rvEsc(l.last_error) + '">' + rvEsc(l.last_error) + ' · ' + rvEsc(rvAgo(l.last_error_at)) + '</div>';
        }
        eh += '<div class="rv-hint">上次成功 ' + rvEsc(rvAgo(l.last_ok_at)) + '</div>';
        errBox.innerHTML = eh;
      }
      [['conc', 'concurrency'], ['timeout', 'timeout_sec']].forEach(function (pair) {
        var el = rv$('rv-' + pair[0] + '-' + key);
        if (el && document.activeElement !== el) el.value = String(rvN(l[pair[1]], pair[0] === 'conc' ? 1 : 30));
      });
    });
  }
  function rvRenderFeedback() {
    var fb = rvO(V.full && V.full.feedback);
    rvSetText('rv-learn-note', '正样本 ' + rvN(fb.positive, 0) + ' 条 · 负样本 ' + rvN(fb.negative, 0) + ' 条，作为 few-shot 注入大/小模型复核口径');
    var samples = rvA(fb.samples), pos = [], neg = [];
    samples.forEach(function (s) { s = rvO(s); (s.wrong ? neg : pos).push(s); });
    function fill(id, list) {
      var el = rv$(id);
      if (!el) return;
      if (!list.length) { el.innerHTML = '<div class="rv-empty">暂无样本</div>'; return; }
      el.innerHTML = list.map(function (s) {
        return '<div class="rv-line"><span class="rv-row-title rv-ellip" title="' + rvEsc(s.text || '') + '">' + rvEsc(rvTrunc(s.text || '—', 40)) + '</span>' + rvCatChips(s) + '</div>';
      }).join('');
    }
    fill('rv-positive-samples', pos);
    fill('rv-negative-samples', neg);
  }
  function rvRenderItems(total) {
    var host = rv$('rv-items-list'), empty = rv$('rv-items-empty');
    if (!host) return;
    var list = V.items;
    rvSetText('rv-items-total', '共 ' + (total === undefined ? list.length : total) + ' 条');
    if (!list.length) {
      host.innerHTML = '';
      if (empty) { empty.hidden = false; empty.textContent = V.itemQ || V.itemFilter !== 'all' ? '没有匹配的样本' : '还没有判定记录'; }
      return;
    }
    if (empty) empty.hidden = true;
    var html = '';
    list.forEach(function (it) {
      it = rvO(it);
      var id = rvS(it.event_id), title = rvS(it.title || it.text || '—');
      var urgency = rvN(it.urg, 0), ip = rvPctNum(it.is_info);
      html += '<div class="rv-item rv-enter" data-event-id="' + rvEsc(id) + '" data-testid="rv-item">';
      html += '<div class="rv-item-top"><span class="' + (it.low_conf ? 'rv-warn-text' : 'rv-pass-text') + '">' + rvIcon(it.low_conf ? 'shield-alert' : 'check', 13) + '</span>';
      html += '<div class="rv-col"><div class="rv-line-row"><span class="rv-row-title rv-ellip" title="' + rvEsc(title) + '">' + rvEsc(title) + '</span>';
      html += '<span class="rv-hint rv-mono">' + rvEsc(rvAgo(it.created_at)) + '</span></div><div class="rv-row">';
      rvA(it.groups).slice(0, 2).forEach(function (g) { html += '<span class="rv-chip">' + rvEsc(g) + '</span>'; });
      html += rvCatChips(it);
      html += '<span class="rv-chip ' + (urgency >= 3 ? 'rv-chip-fail' : (urgency === 2 ? 'rv-chip-warn' : '')) + '">urg ' + rvEsc(urgency) + '</span>';
      html += '<span class="rv-chip ' + (ip < 60 ? 'rv-chip-warn' : '') + '">is_info ' + rvEsc(rvPct(it.is_info)) + '</span>';
      rvA(it.model_calls).slice(0, 3).forEach(function (c) { html += '<span class="rv-chip rv-mono">' + rvEsc(c) + '</span>'; });
      if (it.shadow_cat && it.shadow_cat !== it.cat) html += '<span class="rv-chip rv-chip-warn">影子：模型判 ' + rvEsc(rvCat(it.shadow_cat)) + '</span>';
      if (it.review_lock) html += '<span class="rv-chip rv-chip-solid">已锁定</span>';
      if (it.corrected) html += '<span class="rv-chip rv-chip-pass">已纠偏</span>';
      if (it.review_note) html += '<span class="rv-reason" title="' + rvEsc(it.review_note) + '">' + rvEsc(rvTrunc(it.review_note, 60)) + '</span>';
      html += '</div></div></div>';
      html += '<div class="rv-row"><button type="button" class="rv-btn" data-act="item-ok" data-event-id="' + rvEsc(id) + '" data-testid="rv-item-ok-' + rvEsc(id) + '" title="确认该判定正确并锁定">判对</button>';
      html += '<button type="button" class="rv-btn" data-act="correct-open" data-event-id="' + rvEsc(id) + '" data-title="' + rvEsc(title) + '" data-testid="rv-correct-open-' + rvEsc(id) + '" title="展开纠偏面板">纠偏</button></div></div>';
    });
    host.innerHTML = html;
  }
  function rvToggleRerunButton() {
    var btn = rv$('rv-rerun-run'), label = rv$('rv-rerun-run-text');
    if (!btn) return;
    var on = rvHasActiveJob();
    btn.setAttribute('data-act', on ? 'cancel' : 'rerun');
    if (label) label.textContent = on ? '取消任务' : '立即执行';
    btn.classList.toggle('rv-btn-danger', on);
    btn.classList.toggle('rv-btn-primary', !on);
  }

  /* ── 数据加载 ── */
  function rvApplyFull(data, keepDraft) {
    V.full = data || {};
    rvSetTaxonomy(V.full.taxonomy);
    if (V.correcting) {
      var openRow = document.querySelector('#rv-items-list [data-event-id="' + (window.CSS && CSS.escape ? CSS.escape(V.correcting) : V.correcting) + '"]');
      if (openRow) rvRebuildCorrectSecondary(rvS(openRow.querySelector('[data-correct-cat]') && openRow.querySelector('[data-correct-cat]').value), openRow);
    }
    if (typeof data.server_time === 'number') V.skewMs = data.server_time * 1000 - Date.now();
    if (!keepDraft) {
      V.savedSettings = rvClone(V.full.settings || {});
      V.savedThresholds = rvClone(V.full.thresholds || {});
      V.draft = rvClone(V.savedSettings);
      V.draft.thresholds = rvClone(V.savedThresholds);
      rvFillForm();
    }
    rvRenderEngine();
    rvRenderDist();
    rvRenderLayers();
    rvRenderFeedback();
  }
  function rvLoadFull(keepDraft) {
    return rvApi('/api/review').then(function (j) { rvApplyFull(j, !!keepDraft); return j; });
  }
  function rvLoadLive() {
    return rvApi('/api/review/live').then(function (j) {
      V.live = j;
      V.lastUpdate = Date.now();
      V.pollFailures = 0;
      if (typeof j.server_time === 'number') V.skewMs = j.server_time * 1000 - Date.now();
      rvRenderLive();
      rvRenderLayers();
      rvRenderEngine();
      return j;
    });
  }
  function rvLoadItems() {
    var q = V.itemQ ? '&q=' + encodeURIComponent(V.itemQ) : '';
    return rvApi('/api/review/items?limit=40&filter=' + encodeURIComponent(V.itemFilter) + q).then(function (j) {
      V.items = rvA(j.items);
      rvRenderItems(rvN(j.total, V.items.length));
      return j;
    });
  }
  function rvReloadAll() { return Promise.all([rvLoadFull(), rvLoadLive(), rvLoadItems()]); }
  function rvSchedule() {
    clearTimeout(V.pollTimer);
    V.pollTimer = null;
    if (!V.active || document.hidden) return;
    var delay = rvHasActiveJob() ? 400 : (V.pollFailures ? 2000 : 4000);
    V.pollTimer = setTimeout(function () {
      rvLoadLive().catch(function (e) {
        V.pollFailures++;
        if (V.active) {
          rvSetText('rv-last-update', '监控连接异常：' + rvS(e && e.message) + '，正在重试');
          rvToast('监控刷新失败，正在重试', 'fail');
        }
      }).then(function () { rvSchedule(); });
    }, delay);
  }
  function rvTickRuntime() {
    if (!V.active) return;
    var list = document.querySelectorAll('#rv-root [data-rv-start]');
    for (var i = 0; i < list.length; i++) {
      var el = list[i], t = rvParseTs(el.getAttribute('data-rv-start'));
      el.textContent = rvDur(isFinite(t) ? Math.max(0, Date.now() - t) : 0);
    }
  }
  function rvStart() {
    if (V.active) return;
    V.active = true;
    rvHydrateIcons(rv$('rv-root'));
    rvLoadFull().catch(function (e) { rvFail('读取审核配置', e); });
    rvLoadItems().catch(function (e) { rvFail('读取判定样本', e); });
    rvLoadLive().catch(function (e) { rvFail('读取实时状态', e); }).then(function () { rvSchedule(); });
    clearInterval(V.tickTimer);
    V.tickTimer = setInterval(rvTickRuntime, 250);
  }
  function rvStop() {
    V.active = false;
    clearTimeout(V.pollTimer); V.pollTimer = null;
    clearInterval(V.tickTimer); V.tickTimer = null;
    clearTimeout(V.debounceTimer); V.debounceTimer = null;
    clearTimeout(V.searchTimer); V.searchTimer = null;
    clearTimeout(V.toastTimer); V.toastTimer = null;
    V.ctrls.forEach(function (c) { try { c.abort(); } catch (e) {} });
    V.ctrls = [];
    var t = rv$('rv-toast');
    if (t) t.classList.remove('show');
  }

  /* ── 操作 ── */
  function rvSaveSettings() {
    if (V.saving) return;
    rvSyncForm();
    var patch = rvDiff(V.savedSettings || {}, rvStripThresholds(V.draft || {}));
    var th = rvDiff(V.savedThresholds || {}, (V.draft && V.draft.thresholds) || {});
    if (!Object.keys(patch).length && !Object.keys(th).length) { rvToast('没有需要保存的修改'); return; }
    var body = { settings: patch };
    if (Object.keys(th).length) body.thresholds = th;
    V.saving = true;
    rvApi('/api/review/settings', { method: 'PATCH', body: body }).then(function (j) {
      V.savedSettings = rvClone(j.settings || V.savedSettings);
      V.savedThresholds = rvClone(j.thresholds || V.savedThresholds);
      V.draft = rvClone(V.savedSettings);
      V.draft.thresholds = rvClone(V.savedThresholds);
      rvFillForm();
      rvToast('口径与偏向已保存并热生效');
      return rvLoadFull(true);
    }).catch(function (e) { rvFail('保存口径', e); }).then(function () { V.saving = false; });
  }
  function rvSaveThresholdsDebounced() {
    clearTimeout(V.debounceTimer);
    V.debounceTimer = setTimeout(function () { if (V.active) rvSaveSettings(); }, 400);
  }
  function rvControl(layer, action) {
    rvApi('/api/review/control', { method: 'POST', body: { layer: layer, action: action } }).then(function (j) {
      var ls = rvA(j.layers);
      if (ls.length) {
        if (V.full) V.full.layers = ls;
        if (V.live && V.live.telemetry) V.live.telemetry.layers = ls;
      }
      rvRenderLayers();
      rvRenderEngine();
      rvToast(action === 'pause' ? '已暂停该层' : (action === 'reset_breaker' ? '熔断已复位' : '已启用该层'));
      return rvLoadFull(true);
    }).catch(function (e) { rvFail('层调控', e); });
  }
  function rvSaveLayerNum(el) {
    var layer = el.getAttribute('data-layer'), key = el.getAttribute('data-key');
    if (!layer || !key || el.disabled) return;
    var min = Number(el.min), max = Number(el.max);
    var n = rvValNum(el.id, min);
    if (isFinite(min)) n = Math.max(min, n);
    if (isFinite(max)) n = Math.min(max, n);
    el.value = String(n);
    var inner = {}; inner[key] = n;
    var settings = {}; settings[layer] = inner;
    el.disabled = true;
    rvApi('/api/review/settings', { method: 'PATCH', body: { settings: settings } }).then(function (j) {
      if (j.settings) {
        if (V.full) rvDeepAssign(V.full.settings = V.full.settings || {}, j.settings);
        rvDeepAssign(V.savedSettings || {}, j.settings);
        rvDeepAssign(V.draft || {}, j.settings);
      }
      rvToast('已生效');
    }).catch(function (e) { rvFail('保存性能参数', e); }).then(function () { el.disabled = false; });
  }
  function rvRenderTestResult(j) {
    var html = '';
    html += '<div class="rv-result-head">' + rvIcon(checkOrFail(j.ok), 13) + rvEsc(j.ok ? '连通正常' : '调用失败') + ' · ' + rvEsc(j.model || 'auto') + ' · ' + rvEsc(rvMs(j.ms)) + '</div>';
    if (j.error) html += '<div class="rv-fail-text">' + rvEsc(j.error) + '</div>';
    rvA(j.results).forEach(function (r) {
      r = rvO(r);
      var v = rvO(r.verdict);
      html += '<div class="rv-result-row"><span class="' + rvVerdictTone(v) + '">' + rvVerdictIcon(v) + '</span>';
      html += '<span class="rv-row-title rv-ellip" title="' + rvEsc(r.title || r.text || '') + '">' + rvEsc(rvTrunc(r.title || r.text || '—', 40)) + '</span>';
      html += '<span class="rv-chip rv-chip-brand">' + rvEsc(rvLayer(r.by)) + '</span>';
      html += rvCatChips(v);
      html += '<span class="rv-chip">urg ' + rvEsc(rvN(v.urg, 0)) + '</span>';
      html += '<span class="rv-chip">is_info ' + rvEsc(rvPct(v.is_info)) + '</span>';
      html += '<span class="rv-chip">置信度 ' + rvEsc(rvPct(v.confidence)) + '</span>';
      if (v.low_conf) html += '<span class="rv-chip rv-chip-warn">低置信</span>';
      if (v.dropped) html += '<span class="rv-chip rv-chip-fail">丢弃</span>';
      html += '<span class="rv-reason" title="' + rvEsc(v.reason || '') + '">' + rvEsc(rvTrunc(v.reason || '', 30)) + '</span>';
      html += '<span class="rv-mono rv-hint">' + rvEsc(rvMs(r.ms)) + '</span></div>';
    });
    if (!j.ok && !j.error) html += '<div>未返回结果，请检查所选层是否已配置后重试。</div>';
    rvShowResult(!!j.ok, '试算结果', html);
  }
  function checkOrFail(ok) { return ok ? 'check' : 'x'; }
  function rvDoTest(text, layer) {
    rvSyncForm();
    var body = { layer: layer || 'auto', draft: rvStripThresholds(V.draft || {}), thresholds: rvClone((V.draft && V.draft.thresholds) || {}) };
    if (text) body.text = text;
    V.forceActiveUntil = Date.now() + 8000;
    rvRenderLive();
    rvApi('/api/review/test', { method: 'POST', body: body }, 120000).then(function (j) {
      rvRenderTestResult(j);
      V.forceActiveUntil = Date.now() + 4000;
      rvToast('试算完成');
      return rvLoadLive();
    }).catch(function (e) { rvFail('试算', e); }).then(function () { rvSchedule(); });
  }
  function rvDoRerun() {
    if (rvHasActiveJob()) { rvToast('已有重审任务在执行，请先取消或等待完成', 'fail'); return; }
    var body = {
      mode: rvValStr('rv-rerun-mode', 'low_conf'),
      limit: rvN(rvValStr('rv-rerun-limit', '50'), 50),
      layer: rvValStr('rv-rerun-layer', 'auto'),
      dry_run: !!(rv$('rv-rerun-dry') && rv$('rv-rerun-dry').checked),
      restore: !!(rv$('rv-rerun-restore') && rv$('rv-rerun-restore').checked)
    };
    rvApi('/api/review/rerun', { method: 'POST', body: body }).then(function (j) {
      V.forceActiveUntil = Date.now() + 10000;
      rvShowResult(true, '重审任务已启动', '<div>任务 <span class="rv-mono">' + rvEsc(j.job_id) + '</span> 已入队，进度将在实时审核台更新。</div>');
      rvToast('重审任务已启动');
      return Promise.all([rvLoadFull(), rvLoadLive()]);
    }).catch(function (e) { rvFail('启动重审', e); }).then(function () { rvSchedule(); });
  }
  function rvCancelJob() {
    var jobs = rvA(V.live && V.live.telemetry && V.live.telemetry.active);
    var id = jobs.length ? rvS(jobs[0].id) : '';
    if (!id) { rvToast('没有可取消的活动任务', 'fail'); return; }
    rvApi('/api/review/cancel', { method: 'POST', body: { job_id: id } }).then(function () {
      V.forceActiveUntil = 0;
      rvToast('已取消任务');
      return Promise.all([rvLoadFull(), rvLoadLive()]);
    }).catch(function (e) { rvFail('取消任务', e); }).then(function () { rvSchedule(); });
  }
  function rvCorrectHtml(item) {
    var cat = rvS(item.cat);
    return '<div class="rv-correct" data-correct-panel hidden>' +
      '<div class="rv-row-between"><span class="rv-card-title">就地纠偏 <span class="rv-mono">' + rvEsc(item.event_id) + '</span></span><button type="button" class="rv-btn" data-act="correct-cancel" aria-label="关闭纠偏面板">取消</button></div>' +
      '<div class="rv-grid-4">' +
      '<label class="rv-label">主类别<select class="rv-select" data-correct-cat aria-label="纠偏主类别">' + Object.keys(RV_CAT).map(function (k) { return rvCatOption({ id: k, label: RV_CAT[k], criteria: '' }, k === cat); }).join('') + '</select></label>' +
      '<label class="rv-label">次类别<select class="rv-select" data-correct-cat2 aria-label="纠偏次类别"></select></label>' +
      '<label class="rv-label">紧急度<select class="rv-select" data-correct-urg aria-label="纠偏紧急度"><option value="0">0</option><option value="1">1</option><option value="2">2</option><option value="3">3</option></select></label>' +
      '<label class="rv-label">备注<input type="text" class="rv-input" data-correct-note aria-label="纠偏备注"></label>' +
      '</div><div class="rv-row"><button type="button" class="rv-btn" data-act="correct-mark" data-testid="rv-correct-mark">仅标注</button><button type="button" class="rv-btn rv-btn-primary" data-act="correct-apply" data-testid="rv-correct-apply">标注并改写</button></div></div>';
  }
  function rvOpenCorrect(id, title) {
    var row = document.querySelector('#rv-items-list [data-event-id="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]');
    if (!row) return;
    rvCloseCorrect();
    V.correcting = id;
    var item = null;
    for (var i = 0; i < V.items.length; i++) if (rvS(V.items[i].event_id) === id) item = rvO(V.items[i]);
    item = item || { event_id: id };
    row.insertAdjacentHTML('beforeend', rvCorrectHtml(item));
    var panel = row.querySelector('[data-correct-panel]');
    if (panel) panel.hidden = false;
    var cat = rvS(item.cat);
    V.correctingCat2 = rvS(item.cat2);
    rvRebuildCorrectSecondary(cat, row);
    var urg = row.querySelector('[data-correct-urg]'), note = row.querySelector('[data-correct-note]');
    if (urg) urg.value = String(rvN(item.urg, 0));
    if (note) note.value = rvS(item.review_note);
    var container = row.closest('.content') || row.parentElement;
    if (container && container.scrollTo) {
      var view = container.getBoundingClientRect(), rect = row.getBoundingClientRect();
      var topDelta = rect.top < view.top ? rect.top - view.top - 12 : (rect.bottom > view.bottom ? rect.bottom - view.bottom + 12 : 0);
      if (topDelta) container.scrollTop = Math.max(0, container.scrollTop + topDelta);
    } else {
      row.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    var first = row.querySelector('[data-correct-cat]');
    if (first) first.focus({ preventScroll: true });
  }
  function rvCloseCorrect() {
    V.correcting = null;
    document.querySelectorAll('#rv-items-list [data-correct-panel]').forEach(function (p) { p.remove(); });
  }
  function rvSubmitCorrect(apply) {
    if (!V.correcting) { rvToast('请先选择一条样本', 'fail'); return; }
    var row = document.querySelector('#rv-items-list [data-event-id="' + (window.CSS && CSS.escape ? CSS.escape(V.correcting) : V.correcting) + '"]');
    if (!row) return;
    function val(name, d) { var el = row.querySelector('[data-correct-' + name + ']'); return el ? el.value : (d || ''); }
    var cat = val('cat', ''), cat2 = val('cat2', '');
    var subs = RV_SECONDARY[cat] || [];
    var validCat2 = subs.some(function (r) { return r.id === cat2; });
    if (!RV_CAT[cat]) { rvToast('请选择有效的主类别', 'fail'); return; }
    if (!validCat2) { rvToast('次类别不属于所选主类别，请重新选择', 'fail'); rvRebuildCorrectSecondary(cat, row); return; }
    var body = { event_id: V.correcting, verdict: 'wrong', cat: cat, cat2: cat2,
      urg: rvN(val('urg', '0'), 0), note: val('note', ''), apply: !!apply };
    rvApi('/api/review/correct', { method: 'POST', body: body }).then(function () {
      rvCloseCorrect();
      rvToast(apply ? '已改写判定并注入样本' : '已记录纠偏标注');
      return Promise.all([rvLoadFull(), rvLoadItems()]);
    }).catch(function (e) { rvFail('提交纠偏', e); });
  }

  /* ── 事件委托 ── */
  function rvOnClick(e) {
    var t = e.target;
    if (!t || !t.closest) return;
    var el = t.closest('[data-act]'), root = rv$('rv-root');
    if (!el || !root || !root.contains(el)) return;
    var act = el.getAttribute('data-act');
    if (act === 'refresh') rvReloadAll().catch(function (err) { rvFail('刷新', err); });
    else if (act === 'test-draft') rvDoTest('', 'auto');
    else if (act === 'trial') rvDoTest(rvValStr('rv-trial-text', ''), 'auto');
    else if (act === 'rerun') rvDoRerun();
    else if (act === 'cancel') rvCancelJob();
    else if (act === 'flow-toggle') {
      V.flowAll = !V.flowAll;
      el.setAttribute('aria-expanded', V.flowAll ? 'true' : 'false');
      rvRenderFlow(rvA(V.live && V.live.telemetry && V.live.telemetry.history));
    } else if (act === 'bias') rvSetBias(el.getAttribute('data-value'));
    else if (act === 'scope') {
      var mode = el.getAttribute('data-value') || 'all';
      rvSetSeg('rv-scope-seg', mode);
      var sb = rv$('rv-scope-sources');
      if (sb) sb.hidden = mode === 'all';
      rvSyncForm();
    }
    else if (act === 'prompt-tab') rvSwitchTab(el.getAttribute('data-tab'));
    else if (act === 'adv-toggle') {
      var body = rv$('rv-advbody-' + el.getAttribute('data-tab'));
      if (body) { body.hidden = !body.hidden; el.setAttribute('aria-expanded', body.hidden ? 'false' : 'true'); }
    } else if (act === 'restore-prompt') {
      rvSetVal('rv-prompt-' + el.getAttribute('data-tab'), '');
      rvSyncForm();
      rvToast('已恢复内置默认，保存后生效');
    } else if (act === 'samples-toggle') {
      var sp = rv$('rv-samples');
      if (sp) { sp.hidden = !sp.hidden; el.setAttribute('aria-expanded', sp.hidden ? 'false' : 'true'); }
    } else if (act === 'learn-switch') {
      var learnOn = el.getAttribute('aria-checked') !== 'true';
      el.setAttribute('aria-checked', learnOn ? 'true' : 'false');
      rvSyncForm();
      rvToast(learnOn ? '已开启纠偏样本学习，保存后生效' : '已关闭纠偏样本学习，保存后生效');
    } else if (act === 'shadow-switch') {
      var shadowOn = el.getAttribute('aria-checked') !== 'true';
      el.setAttribute('aria-checked', shadowOn ? 'true' : 'false');
      var rateEl = rv$('rv-shadow-rate');
      if (rateEl) rateEl.value = shadowOn ? (Number(rateEl.value) > 0 ? rateEl.value : '0.1') : '0';
      rvSyncForm();
      rvToast(shadowOn ? '已开启影子抽样（只记录不生效）' : '已关闭影子抽样');
    } else if (act === 'layer-switch') {
      rvControl(el.getAttribute('data-layer'), el.getAttribute('aria-checked') === 'true' ? 'pause' : 'resume');
    } else if (act === 'reset-breaker') rvControl(el.getAttribute('data-layer'), 'reset_breaker');
    else if (act === 'save-settings') rvSaveSettings();
    else if (act === 'item-filter') {
      V.itemFilter = el.getAttribute('data-value') || 'all';
      var seg = rv$('rv-items-filter'), bs = seg ? seg.querySelectorAll('button[data-value]') : [];
      for (var k = 0; k < bs.length; k++) bs[k].classList.toggle('is-active', bs[k] === el);
      for (var m = 0; m < bs.length; m++) bs[m].setAttribute('aria-pressed', bs[m] === el ? 'true' : 'false');
      rvLoadItems().catch(function (err) { rvFail('筛选样本', err); });
    } else if (act === 'cat-filter') {
      V.itemFilter = 'all';
      rvSetSeg('rv-items-filter', 'all');
      rvSetVal('rv-items-q', rvCat(el.getAttribute('data-cat')));
      V.itemQ = rvValStr('rv-items-q', '');
      var panel = rv$('rv-items-panel');
      if (panel) panel.scrollIntoView({ block: 'start' });
      rvLoadItems().catch(function (err) { rvFail('类别筛选', err); });
    } else if (act === 'item-ok') {
      rvApi('/api/review/correct', { method: 'POST', body: { event_id: el.getAttribute('data-event-id'), verdict: 'ok', cat: null, cat2: null, urg: null, note: '', apply: true } }).then(function () {
        rvToast('已确认判定并锁定');
        return Promise.all([rvLoadFull(), rvLoadItems()]);
      }).catch(function (err) { rvFail('确认判定', err); });
    } else if (act === 'correct-open') rvOpenCorrect(el.getAttribute('data-event-id'), el.getAttribute('data-title'));
    else if (act === 'correct-mark') rvSubmitCorrect(false);
    else if (act === 'correct-apply') rvSubmitCorrect(true);
    else if (act === 'correct-cancel') rvCloseCorrect();
    else if (act === 'focus-layer') {
      var layer = rv$('rv-layer-' + el.getAttribute('data-layer'));
      if (layer) { layer.scrollIntoView({ block: 'center', behavior: 'smooth' }); layer.style.outline = '2px solid var(--rv-accent)'; setTimeout(function () { layer.style.outline = ''; }, 1600); }
    } else if (act === 'goto-config') {
      if (typeof goView === 'function') goView('config');
      else location.hash = 'config';
    }
  }
  function rvOnChange(e) {
    var el = e.target;
    if (!el || !el.getAttribute) return;
    var act = el.getAttribute('data-act');
    if (act === 'scope-source') { rvSyncForm(); }
    else if (act === 'layer-num') rvSaveLayerNum(el);
    else if (el.id === 'rv-rerun-mode') rv$('rv-restore-wrap').hidden = el.value !== 'dropped';
    else if (el.hasAttribute('data-correct-cat')) {
      V.correctingCat2 = '';
      rvRebuildCorrectSecondary(el.value, el.closest('.rv-item'));
    } else rvSyncForm();
  }
  function rvOnInput(e) {
    var el = e.target;
    if (!el || !el.id) return;
    if (el.id === 'rv-th-is-info' || el.id === 'rv-th-low-conf') {
      rvSetText(el.id + '-out', Number(el.value).toFixed(2));
      rvSyncForm();
      rvSaveThresholdsDebounced();
    } else if (el.id === 'rv-items-q') {
      clearTimeout(V.searchTimer);
      V.searchTimer = setTimeout(function () { V.itemQ = rvValStr('rv-items-q', ''); rvLoadItems().catch(function (err) { rvFail('搜索样本', err); }); }, 300);
    } else rvSyncForm();
  }
  function rvOnKeydown(e) {
    var el = e.target;
    if (!el || e.key !== 'Enter') return;
    if (el.getAttribute && el.getAttribute('data-act') === 'layer-num') { rvSaveLayerNum(el); el.blur(); }
    else if (el.id === 'rv-trial-text') rvDoTest(rvValStr('rv-trial-text', ''), 'auto');
  }
  function rvOnBlur(e) {
    var el = e.target;
    if (el && el.getAttribute && el.getAttribute('data-act') === 'layer-num') rvSaveLayerNum(el);
  }

  function rvInit() {
    rvHydrateIcons(rv$('rv-root'));
    var root = rv$('rv-root');
    if (root) {
      root.addEventListener('click', rvOnClick);
      root.addEventListener('change', rvOnChange);
      root.addEventListener('input', rvOnInput);
      root.addEventListener('keydown', rvOnKeydown);
      root.addEventListener('blur', rvOnBlur, true);
    }
    document.addEventListener('visibilitychange', function () {
      if (!V.active) return;
      if (document.hidden) {
        clearTimeout(V.pollTimer); V.pollTimer = null;
        clearInterval(V.tickTimer); V.tickTimer = null;
        V.ctrls.forEach(function (c) { try { c.abort(); } catch (e) {} });
        V.ctrls = [];
      } else {
        rvLoadLive().catch(function (e) { if (V.active) rvToast(rvS(e && e.message), 'fail'); }).then(function () {
          if (!V.active) return;
          clearInterval(V.tickTimer);
          V.tickTimer = setInterval(rvTickRuntime, 250);
          rvSchedule();
        });
      }
    });
    var view = document.getElementById('view-review');
    if (view && window.MutationObserver) {
      new MutationObserver(function () {
        var on = view.classList.contains('active');
        if (on && !V.active) rvStart();
        else if (!on && V.active) rvStop();
      }).observe(view, { attributes: true, attributeFilter: ['class'] });
      if (view.classList.contains('active')) rvStart();
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', rvInit);
  else rvInit();
})();
"""
