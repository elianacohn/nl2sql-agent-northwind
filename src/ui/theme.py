"""Visual design for the Gradio app: calm professional palette, Hebrew RTL typography.

Kept in one file so the look can be changed without touching app logic.
"""
import gradio as gr

THEME = gr.themes.Soft(
    primary_hue=gr.themes.colors.indigo,
    secondary_hue=gr.themes.colors.slate,
    neutral_hue=gr.themes.colors.slate,
    font=[gr.themes.GoogleFont("Heebo"), "Arial", "sans-serif"],
    radius_size=gr.themes.sizes.radius_lg,
)

CSS = """
:root { --brand:#3b4cca; --brand-soft:#eef0ff; --ink:#1c2236; --muted:#5b6479; --line:#dfe3ee; }
body, .gradio-container { direction: rtl; font-family: 'Heebo', Arial, sans-serif !important; color: var(--ink); }
.gradio-container { max-width: 1180px !important; margin: 0 auto; }
footer { display: none !important; }
.hero { background: linear-gradient(135deg,#3b4cca 0%,#5a6cf0 100%); color:#fff; border-radius:18px;
        padding:22px 26px; margin-bottom:14px; }
.hero h1 { margin:0 0 6px 0; font-size:28px; font-weight:800; color:#fff; }
.hero p { margin:0; font-size:15px; opacity:.93; color:#fff; }
.hero .chips { margin-top:12px; display:flex; gap:8px; flex-wrap:wrap; }
.hero .chip { background:rgba(255,255,255,.18); border-radius:999px; padding:3px 12px; font-size:13px; color:#fff; }
.mock-banner { border-right:4px solid #d9822b; background:#fff6ea; padding:10px 14px; border-radius:10px; margin-bottom:8px; color:#5a3a10; }
.panel-title { font-weight:700; color:var(--ink); margin:6px 0; }
.example-row button { text-align:right !important; white-space:normal !important; border:1px solid var(--line) !important;
        background:#fff !important; color:var(--ink) !important; }
.example-row button:hover { background:var(--brand-soft) !important; border-color:var(--brand) !important; }
.warn-note { border-right:4px solid #c53030; background:#fff1f1; padding:8px 12px; border-radius:10px; color:#7a1f1f; }
.status-line { color:var(--muted); min-height:24px; }
table, .table-wrap { direction: rtl; }
table, td, th, .cell-wrap, .table-wrap * { font-family: 'Heebo', Arial, sans-serif !important; }
th { background: var(--brand-soft) !important; color: var(--ink) !important; font-weight:700 !important; }
td { font-variant-numeric: tabular-nums; }
td, th { text-align: right !important; }
.message, .prose { line-height:1.7; font-size:16px; }
"""
