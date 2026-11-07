"""Space's quiet, conversation-first visual system. Works completely offline."""

BRAND_MARK = """<svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><path d="M16 3.5 19.2 12.8 28.5 16 19.2 19.2 16 28.5 12.8 19.2 3.5 16 12.8 12.8 16 3.5Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M16 10.5 17.4 14.6 21.5 16 17.4 17.4 16 21.5 14.6 17.4 10.5 16 14.6 14.6 16 10.5Z" fill="currentColor"/></svg>"""

# Kept for older importers; Space's chat interface deliberately uses no hero artwork.
ORBIT = ""

CSS = """
<style>
:root {
 --ink:#ECECEC; --muted:#A5A5A5; --subtle:#808080; --accent:#ECECEC;
 --bg:#212121; --sidebar:#171717; --panel:#2F2F2F; --line:#3B3B3B;
}
html,body,.stApp,[data-testid="stApp"] {
 font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
 color:var(--ink); -webkit-font-smoothing:antialiased;
}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"] {background:var(--bg);color:var(--ink);}
[data-testid="stMain"] {min-width:0;}
[data-testid="stHeader"] {background:transparent;height:3rem;pointer-events:none;}
[data-testid="stHeader"] button {pointer-events:auto;}
#MainMenu,footer,[data-testid="stDecoration"] {display:none;}
/* Keep the native expand control; deployment actions share its toolbar. */
[data-testid="stToolbar"] {display:flex;pointer-events:none;}
[data-testid="stToolbar"] > div > div:not(:has([data-testid="stExpandSidebarButton"])) {display:none;}
[data-testid="stExpandSidebarButton"] {position:fixed;top:14px;left:14px;width:28px;height:28px;min-height:28px;border-radius:7px;background:transparent;color:#B4B4B4;pointer-events:auto;}
[data-testid="stExpandSidebarButton"]:hover {background:#2A2A2A;}
body:has([data-testid="stSidebar"][data-collapsed="true"]) .topbar {margin-left:32px;}
[data-testid="stMainBlockContainer"] {max-width:1280px;padding:1.1rem 2.4rem 1.5rem;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {gap:.75rem;}
[data-testid="stSidebar"] {background:var(--sidebar);border-right:1px solid #292929;}
[data-testid="stSidebar"][data-collapsed="false"] {min-width:264px;max-width:264px;}
[data-testid="stSidebar"][data-collapsed="true"] {min-width:0!important;max-width:0!important;}
/* Remove Streamlit's reserved logo row and duplicate horizontal gutters. */
[data-testid="stSidebarContent"] {padding:0!important;scrollbar-gutter:auto;overflow:hidden;display:flex;flex-direction:column;}
[data-testid="stSidebarHeader"] {height:0;min-height:0;margin:0;padding:0;position:relative;flex-shrink:0;}
[data-testid="stSidebar"] [data-testid="stLogoSpacer"] {display:none;}
[data-testid="stSidebarCollapseButton"] {position:absolute;top:20px;right:13px;display:flex;visibility:visible;z-index:3;margin:0;}
[data-testid="stSidebarCollapseButton"] button {width:28px;height:28px;min-height:28px;border-radius:7px;color:#A5A5A5;}
[data-testid="stSidebarCollapseButton"] button:hover {background:#2A2A2A;color:#ECECEC;}
[data-testid="stSidebarUserContent"] {padding:12px 12px 10px;flex:1;min-height:0;display:flex;flex-direction:column;}
[data-testid="stSidebarUserContent"] > div {flex:1;min-height:0;display:flex;flex-direction:column;}
[data-testid="stSidebarUserContent"] > [data-testid="stVerticalBlock"] {height:100%;min-height:0;flex:1;gap:0;}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] {height:100%;min-height:0;flex:1;gap:0;}
[data-testid="stSidebarUserContent"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_shell) {height:100%;min-height:0;flex:1;}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_shell) {height:100%;min-height:0;flex:1;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:3px;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {margin-bottom:0!important;}
[data-testid="stSidebarCollapsedControl"] {color:var(--ink);background:var(--bg);}
h1,h2,h3 {font-family:inherit!important;color:var(--ink)!important;letter-spacing:-.025em!important;font-weight:600!important;}
h1 {font-size:30px!important;} h2 {font-size:24px!important;} h3 {font-size:19px!important;}
p {line-height:1.65;}
a {color:#DADADA;text-underline-offset:3px;}
button,input,textarea {font-family:inherit!important;}
button {transition:background .13s,border-color .13s!important;}
button:focus-visible,[role="button"]:focus-visible {outline:2px solid #C7C7C7!important;outline-offset:2px;}
[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"] {
 color:#171717!important;background:#ECECEC!important;border:1px solid #ECECEC!important;
 border-radius:10px!important;font-weight:550!important;min-height:39px;
}
[data-testid="stBaseButton-primary"]:hover,[data-testid="stBaseButton-primaryFormSubmit"]:hover {background:#D5D5D5!important;border-color:#D5D5D5!important;}
[data-testid="stBaseButton-secondary"],[data-testid="stBaseButton-secondaryFormSubmit"],[data-testid="stBaseButton-tertiary"],
[data-testid="stBaseButton-pills"],[data-testid="stPopoverButton"] {
 background:transparent;color:var(--ink);border-color:#444;border-radius:10px;font-size:13px;
}
[data-testid="stBaseButton-secondary"]:hover,[data-testid="stBaseButton-secondaryFormSubmit"]:hover,
[data-testid="stBaseButton-tertiary"]:hover,[data-testid="stPopoverButton"]:hover {background:#343434;border-color:#5B5B5B;color:#FFF;}
[data-testid="stBaseButton-tertiary"] {border-color:transparent;}
button:disabled {opacity:.45!important;}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea {background:#262626!important;color:var(--ink)!important;font-size:14px!important;}
[data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div {background:#262626!important;border-color:#444!important;border-radius:9px!important;}
[data-baseweb="select"] {font-size:13px;}
[data-baseweb="popover"] {color:var(--ink);}
[data-testid="stWidgetLabel"] p {font-size:12px;color:#C3C3C3;font-weight:500;}
[data-testid="stCaptionContainer"] {color:var(--muted);font-size:12px;}
[data-testid="stExpander"] {border-color:#404040!important;border-radius:12px;background:transparent;}
[data-testid="stExpander"] summary p {font-size:13px;}
[data-testid="stExpanderDetails"] {padding:.65rem 1rem 1rem;}
[data-testid="stVerticalBlockBorderWrapper"] > div {border-color:#3B3B3B!important;border-radius:12px;}
[data-testid="stNotification"] {border-radius:10px;font-size:13px;}
[data-testid="stAlertContainer"] p {font-size:13px;}
hr {border-color:#3A3A3A!important;margin:1rem 0!important;}
[data-testid="stDialog"] [role="dialog"] {background:#212121;border:1px solid #444;color:var(--ink);border-radius:18px;}
[data-testid="stDialog"] h2 {font-size:21px!important;}
/* A stable sidebar: actions first, scrollable history, workspace controls below. */
.st-key-sidebar_shell {height:100%!important;min-height:0;flex:1;gap:0!important;}
.st-key-sidebar_shell > [data-testid="stLayoutWrapper"] {flex-shrink:0;}
.st-key-sidebar_shell > [data-testid="stElementContainer"] {flex-shrink:0;}
.st-key-sidebar_shell > [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_history) {flex:1;min-height:0;overflow:hidden;}
.st-key-sidebar_history {height:100%;min-height:0;overflow-y:auto!important;overflow-x:hidden!important;padding:0 2px 8px 0;gap:2px!important;scrollbar-width:thin;scrollbar-color:#3D3D3D transparent;}
.st-key-sidebar_history > [data-testid="stElementContainer"] {flex-shrink:0;}
.st-key-sidebar_history::-webkit-scrollbar {width:4px;}
.st-key-sidebar_history::-webkit-scrollbar-thumb {background:#3D3D3D;border-radius:8px;}
.st-key-sidebar_primary {gap:2px!important;margin:2px 0 0;}
.st-key-sidebar_account {gap:0!important;padding-top:8px;}
.st-key-sidebar_shell > [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_account) {margin-top:auto;}
.st-key-sidebar_header {align-items:center;gap:6px!important;padding-right:34px;margin-bottom:14px;min-height:44px;}
.st-key-sidebar_header > [data-testid="stElementContainer"] {flex:1;min-width:0;}
.st-key-sidebar_header > [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_search) {flex:0 0 32px!important;width:32px!important;min-width:32px;}
.sidebar-brand {display:flex;align-items:center;height:44px;min-height:44px;color:#ECECEC;padding:0 10px;font-size:21px;letter-spacing:-.6px;font-weight:600;line-height:1.2;}
.st-key-sidebar_search {width:32px!important;min-width:32px;}
.st-key-sidebar_search [data-testid="stPopoverButton"] {width:32px;min-width:32px;height:32px;min-height:32px;padding:6px;border:0;border-radius:7px;background:transparent;color:#AFAFAF;}
.st-key-sidebar_search [data-testid="stPopoverButton"]:hover {background:#2A2A2A;color:#ECECEC;}
/* Keep the accessible label while showing only the search icon. */
.st-key-sidebar_search button [data-testid="stMarkdownContainer"] {position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap;}
.st-key-sidebar_search button > div > div[aria-hidden="true"] {display:none;}
.brand {display:flex;align-items:center;gap:9px;color:var(--ink);padding:2px 9px 12px;margin:0;}
.brand svg {width:27px;height:27px;flex-shrink:0;}
.brand-name {font-size:20px;letter-spacing:-.6px;font-weight:600;line-height:1.2;}
.brand-caption {display:none;}
.sidebar-section-heading {font-size:12px;font-weight:500;color:#939393;line-height:1.5;margin:28px 10px 10px;}
.sidebar-empty {color:#999;font-size:13px;line-height:1.65;padding:10px;}
.sidebar-empty small {display:block;color:#777;font-size:12px;line-height:1.65;margin-top:4px;}
[data-testid="stSidebar"] .st-key-new_chat button,[data-testid="stSidebar"] [class*="st-key-nav_"] button {
 width:100%;justify-content:flex-start!important;text-align:left;min-height:40px;
 padding:8px 10px!important;border:0!important;background:transparent!important;box-shadow:none;
 color:#D0D0D0!important;font-size:14px;font-weight:400!important;border-radius:8px!important;
}
[data-testid="stSidebar"] .st-key-new_chat button:hover,[data-testid="stSidebar"] [class*="st-key-nav_"] button:hover {background:#2A2A2A!important;color:#ECECEC!important;}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"] {background:#2F2F2F!important;color:#ECECEC!important;}
[data-testid="stSidebar"] .st-key-new_chat button p,[data-testid="stSidebar"] [class*="st-key-nav_"] button p {font-size:14px;line-height:1.4;font-weight:inherit;}
[data-testid="stSidebar"] .st-key-new_chat button [data-testid="stIconMaterial"],[data-testid="stSidebar"] [class*="st-key-nav_"] button [data-testid="stIconMaterial"] {font-size:20px;}
[data-testid="stSidebar"] [class*="st-key-session_"] button {
 width:100%;justify-content:flex-start!important;text-align:left;padding:8px 10px!important;
 min-height:36px;border:0!important;background:transparent;color:#C4C4C4;font-size:14px;border-radius:8px;
}
[data-testid="stSidebar"] [class*="st-key-session_"] button p {overflow:hidden;white-space:nowrap;text-overflow:ellipsis;max-width:217px;font-size:14px;line-height:1.4;color:inherit;}
[data-testid="stSidebar"] [class*="st-key-session_"] button:hover {background:#2A2A2A;color:#ECECEC;}
[data-testid="stSidebar"] [class*="st-key-session_"] button[kind="secondary"] {background:#2F2F2F;color:#ECECEC;box-shadow:none;}
.st-key-new_chat button > div,[class*="st-key-nav_"] button > div,[data-testid="stSidebar"] [class*="st-key-session_"] button > div {
 width:100%;min-width:0;justify-content:flex-start!important;text-align:left!important;gap:9px;
}
.st-key-new_chat button span[data-has-shortcut],[class*="st-key-nav_"] button span[data-has-shortcut],
[data-testid="stSidebar"] [class*="st-key-session_"] button span[data-has-shortcut] {justify-content:flex-start!important;text-align:left!important;}
.st-key-new_chat button [data-testid="stMarkdownContainer"],[class*="st-key-nav_"] button [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] [class*="st-key-session_"] button [data-testid="stMarkdownContainer"] {text-align:left!important;}
.st-key-history_search {margin:0;}
.st-key-history_search input {background:#262626!important;font-size:14px!important;height:36px!important;min-height:36px!important;padding:8px 10px!important;}
.st-key-history_search input::placeholder {color:#939393;}
.st-key-history_search [data-baseweb="input"] {min-height:36px!important;background:#262626!important;border-color:#444!important;border-radius:8px!important;}
.st-key-history_search [data-baseweb="input"]:focus-within {border-color:#AAA!important;box-shadow:none;}
.st-key-history_search [data-testid="stWidgetLabel"] {display:none;}
.st-key-clear_history_search button {font-size:12px;min-height:30px;padding:4px 10px;color:#AAA;}
.status-dot {display:inline-block;width:5px;height:5px;border-radius:50%;background:#B4C7B9;margin-right:6px;vertical-align:2px;}
/* The main header stays out of the reading column. */
.topbar {display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:41px;padding:0 0 5px;margin:0 0 8px;}
.topbar-brand {font-size:19px;font-weight:550;letter-spacing:-.5px;color:#ECECEC;display:flex;align-items:center;gap:10px;}
.topbar-brand span {color:#A1A1A1;font-size:13px;font-weight:400;letter-spacing:0;}
.topbar-status {display:flex;align-items:center;gap:7px;font-size:12px;color:#9E9E9E;white-space:nowrap;}
.topbar-status svg {width:13px;height:13px;}
.topbar-right {display:flex;align-items:center;gap:12px;}
.breadcrumbs {display:flex;align-items:center;gap:12px;font-size:13px;color:#8F8F8F;}
.breadcrumbs strong {font-weight:400;color:#BEBEBE;}
.mini-brand {font-size:19px;font-weight:550;color:#ECECEC;}
.private-pill {font-size:12px;color:#AAA;white-space:nowrap;}
.workspace-avatar {display:none;}
.st-key-mobile_navigation {display:none;}
/* Empty chat: a clear question, a real composer, three useful starting points. */
.st-key-chat_home {max-width:800px!important;margin:clamp(65px,16vh,175px) auto 0!important;width:100%;}
/* Streamlit keeps stale blocks until a rerun ends. Hide the old welcome block
   as soon as the conversation is mounted, including during the first reply. */
[data-testid="stMain"]:has(.st-key-chat_thread) .st-key-chat_home {display:none!important;}
.st-key-chat_home > [data-testid="stVerticalBlock"] {gap:1rem;}
.home-intro {text-align:center;margin:0 0 21px;}
.home-intro h1 {font-size:32px!important;line-height:1.3!important;font-weight:550!important;letter-spacing:-.9px!important;margin:0 0 10px!important;padding:0!important;}
.home-intro p {font-size:14px;color:#A6A6A6;line-height:1.65;margin:0;}
.st-key-home_intro {margin-bottom:8px;}
.st-key-home_composer {width:100%;margin:0 auto;}
.st-key-starter_grid {margin:6px auto 0;max-width:700px;width:100%;}
.st-key-starter_grid[data-testid="stHorizontalBlock"] {gap:8px;justify-content:center;}
.st-key-starter_grid > [data-testid="stVerticalBlock"] {gap:4px;}
.st-key-starter_grid [data-testid="stHorizontalBlock"] {gap:8px;}
.st-key-starter_grid button {
 width:100%;min-height:46px;text-align:left;justify-content:flex-start!important;
 background:transparent;border:1px solid transparent;border-radius:12px;padding:10px 13px;
 color:#BDBDBD;font-weight:400;font-size:13px;
}
.st-key-starter_grid button:hover {background:#2C2C2C;border-color:transparent;color:#EFEFEF;}
.st-key-starter_grid button p {white-space:normal;font-size:13px;font-weight:400;line-height:1.5;text-align:left;color:inherit;}
.st-key-starter_grid button p strong {font-weight:450;color:inherit;}
.st-key-starter_grid button span[data-testid="stIconMaterial"] {color:#ABABAB;font-size:20px;}
.home-footnote,.composer-hint {text-align:center;font-size:11px;color:#898989;line-height:1.6;margin:5px 0 0;}
.st-key-composer_hint {max-width:800px;margin:0 auto;}
.st-key-composer_hint [data-testid="stCaptionContainer"] {text-align:center;font-size:11px;color:#939393;}
/* A consistent, native upload-capable composer in both home and conversation. */
[data-testid="stChatInput"] {
 background:#303030!important;border:1px solid #414141!important;border-radius:26px!important;
 box-shadow:0 3px 10px #0000000D!important;min-height:65px;color:var(--ink)!important;
}
[data-testid="stChatInput"]:focus-within {border-color:#626262!important;box-shadow:0 0 0 1px #62626240!important;}
[data-testid="stChatInput"] > div {background:transparent!important;border-radius:inherit!important;}
[data-testid="stChatInput"] textarea {font-size:15px!important;line-height:1.55!important;color:#EFEFEF!important;background:transparent!important;min-height:44px!important;padding-top:11px!important;padding-bottom:10px!important;}
[data-testid="stChatInput"] textarea::placeholder {color:#A9A9A9!important;}
[data-testid="stChatInputSubmitButton"] {background:#ECECEC!important;color:#272727!important;border-radius:50%!important;width:34px!important;height:34px!important;margin:5px!important;}
[data-testid="stChatInputSubmitButton"]:disabled {background:#565656!important;color:#9C9C9C!important;opacity:1!important;}
[data-testid="stChatInput"] [data-testid="stFileUploader"] {background:transparent!important;}
[data-testid="stChatInput"] button {border-radius:50%;}
[data-testid="stBottomBlockContainer"] {max-width:850px!important;padding:.45rem 1.5rem 1.15rem!important;margin:0 auto!important;}
[data-testid="stBottom"]>div {background:linear-gradient(0deg,#212121 88%,#21212100)!important;}
.st-key-thread_composer {gap:10px!important;align-items:center;}
.st-key-thread_composer > [data-testid="stElementContainer"]:has([data-testid="stChatInput"]) {flex:1;min-width:0;}
.st-key-thread_composer > [data-testid="stElementContainer"]:has(.st-key-stop_reply),
.st-key-thread_composer > [data-testid="stElementContainer"]:has(button[kind]) {flex-shrink:0;}
.st-key-stop_reply button {min-height:44px;border:1px solid #686868!important;background:#353535!important;border-radius:12px!important;white-space:nowrap;}
.st-key-stop_reply button:hover {background:#464646!important;border-color:#999!important;}
/* Messages use the same calm, centered reading column as the composer. */
.st-key-chat_thread,.st-key-chat_header,.st-key-chat_options {width:100%;max-width:760px!important;margin-left:auto!important;margin-right:auto!important;}
.st-key-chat_thread {padding:16px 0 32px;gap:28px!important;}
.st-key-chat_thread > :not(:first-child):has([aria-label="Chat message from user"]) {margin-top:8px;}
.st-key-chat_header {margin-bottom:2px;}
.st-key-chat_header [data-testid="stHorizontalBlock"] {align-items:center;}
.chat-heading {font-size:18px;font-weight:500;letter-spacing:-.35px;margin:6px 0;color:#D8D8D8;line-height:1.4;overflow-wrap:anywhere;}
.chat-subtitle {font-size:12px;color:#969696;margin:0 0 10px;}
.st-key-chat_options {margin-bottom:10px;}
.st-key-chat_options[data-testid="stHorizontalBlock"] {justify-content:flex-end;gap:5px;}
.st-key-chat_options > [data-testid="stHorizontalBlock"],.st-key-chat_options > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] {justify-content:flex-end;gap:5px;}
.st-key-chat_options [data-testid="stColumn"] {flex:0 0 auto!important;width:auto!important;min-width:0!important;}
.st-key-chat_options [data-testid="stCaptionContainer"] {font-size:11px;}
.st-key-chat_options [data-testid="stPopoverButton"],.st-key-chat_header [data-testid="stPopoverButton"] {border:0;background:transparent;color:#B0B0B0;min-height:32px;padding:4px 8px;font-size:12px;}
/* Keep switch tracks dark so the moving thumb and its state remain distinct. */
label:has(input[role="switch"]) > div:first-of-type {
 background:#303030!important;border:1px solid #595959!important;
 width:40px!important;min-width:40px!important;height:24px!important;box-sizing:border-box;
 border-radius:20px!important;transition:background .15s ease,border-color .15s ease;
}
label:has(input[role="switch"]:checked) > div:first-of-type {background:#4D5C54!important;border-color:#798E80!important;}
label:has(input[role="switch"]) > div:first-of-type > div {
 background:#B0B0B0!important;width:16px!important;height:16px!important;
 border-radius:50%!important;box-shadow:0 1px 3px #0005!important;
}
label:has(input[role="switch"]:checked) > div:first-of-type > div {background:#E0E7E2!important;}
label:has(input[role="switch"]:focus-visible) > div:first-of-type {outline:2px solid #B3C2B8;outline-offset:3px;}
.research-mode-state {display:flex;align-items:center;gap:9px;margin:3px 0 5px;color:#B6B6B6;font-size:12px;line-height:1.5;}
.mode-indicator {display:inline-flex;align-items:center;justify-content:center;min-width:30px;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:600;}
.mode-indicator.enabled {background:#303C34;color:#C3D4C8;border:1px solid #52665A;}
.mode-indicator.disabled {background:#303030;color:#B5B5B5;border:1px solid #4A4A4A;}
[data-testid="stChatMessage"] {background:transparent;border:0;padding:0;gap:0;margin:0 auto;min-width:0;width:100%;max-width:760px;}
[data-testid="stChatMessageAvatarAssistant"],[data-testid="stChatMessageAvatarUser"] {display:none!important;}
[data-testid="stChatMessage"] > :is(svg,img) {display:none!important;}
[data-testid="stChatMessageContent"] {min-width:0;width:100%;max-width:100%;padding:0;overflow-wrap:anywhere;}
[data-testid="stChatMessageContent"] p {font-size:15px;line-height:1.8;color:#E7E7E7;margin:0 0 1rem;}
[data-testid="stChatMessageContent"] p:last-child {margin-bottom:0;}
[data-testid="stChatMessageContent"] li {font-size:15px;line-height:1.8;margin:0 0 .3rem;}
[data-testid="stChatMessageContent"] li p {margin:.3rem 0;}
[data-testid="stChatMessageContent"] :is(ul,ol) {margin:.8rem 0 1rem;padding-left:1.4rem;}
[data-testid="stChatMessageContent"] pre {max-width:100%;overflow:auto;border:1px solid #414141;border-radius:10px;}
[data-testid="stChatMessageContent"][aria-label="Chat message from assistant"] {width:100%;flex:1 1 auto;margin:0!important;text-align:left;}
[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] {margin-bottom:0!important;}
/* Native content has auto margins on both sides; reset both to anchor questions right. */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {justify-content:flex-end;}
[data-testid="stChatMessageContent"][aria-label="Chat message from user"] {
 width:fit-content!important;max-width:78%;flex:0 1 auto!important;margin:0 0 0 auto!important;
 background:#303030;border-radius:22px;padding:12px 20px;box-sizing:border-box;
}
[data-testid="stChatMessageContent"][aria-label="Chat message from user"] [data-testid="stMarkdownContainer"] {margin:0!important;}
[data-testid="stChatMessageContent"][aria-label="Chat message from user"] p {margin:0 0 .6rem;line-height:1.65;}
[data-testid="stChatMessageContent"][aria-label="Chat message from user"] p:last-child {margin-bottom:0;}
.answer-tag {font-size:11px;color:#9A9A9A;letter-spacing:0;margin:0 0 8px;font-weight:500;text-transform:none;}
.answer-tag.refusal {color:#AAAAAA;}
[class*="st-key-chat_controls_"] {margin-top:5px;}
[class*="st-key-chat_controls_"] [data-testid="stHorizontalBlock"] {gap:7px;justify-content:flex-start;}
[class*="st-key-chat_controls_"] [data-testid="stColumn"] {flex:0 0 auto!important;width:auto!important;min-width:0!important;}
[class*="st-key-chat_controls_"] button {font-size:11px;min-height:29px;padding:4px 8px;color:#AAA;border:0!important;background:transparent;}
[class*="st-key-chat_controls_"] button:hover {color:#FFF;background:#303030;}
.st-key-session_actions button {font-size:12px;}
/* Sources appear when requested, with legible, restrained passage previews. */
.st-key-evidence_rail {background:#262626;border:1px solid #3D3D3D;border-radius:14px;padding:18px!important;margin:8px 0;}
.rail-eyebrow {font-size:11px;color:#999;margin-bottom:12px;letter-spacing:0;}
.rail-title {font-size:18px;color:#E3E3E3;font-weight:500;margin-bottom:8px;letter-spacing:-.3px;}
.rail-caption {font-size:12px;line-height:1.75;color:#A5A5A5;margin:0 0 15px;}
.evidence-quote {border-left:2px solid #747474;padding:2px 0 2px 13px;margin:12px 0;font-size:13px;line-height:1.85;color:#D0D0D0;white-space:pre-wrap;overflow-wrap:anywhere;}
.source-meta {font-size:11px;line-height:1.6;color:#A1A1A1;margin:7px 0 12px;overflow-wrap:anywhere;}
.rail-empty {padding:16px 0;color:#9D9D9D;font-size:13px;line-height:1.8;}
/* Library and settings share the same type scale and neutral surfaces. */
.eyebrow {font-size:11px;color:#9C9C9C;letter-spacing:0;font-weight:500;margin:25px 0 12px;}
.page-heading {font-size:30px;font-weight:550;letter-spacing:-.9px;line-height:1.3;margin:8px 0 10px;color:var(--ink);}
.page-subtitle {font-size:14px;color:#A3A3A3;line-height:1.75;margin:0 0 24px;max-width:720px;}
.stat-grid {display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0 25px;}
.stat-card {background:transparent;border:1px solid #3A3A3A;border-radius:12px;padding:19px;}
.stat-value {font-size:27px;font-weight:500;letter-spacing:-.7px;color:#E2E2E2;line-height:1.25;margin-bottom:6px;}
.stat-label {font-size:12px;color:#A3A3A3;}
.file-row {display:flex;align-items:center;gap:13px;padding:6px 0;}
.file-tile {font-size:9px;font-weight:500;color:#CCC;background:#333;border:1px solid #444;width:38px;height:43px;display:flex;align-items:center;justify-content:center;border-radius:8px;flex-shrink:0;}
.file-name {font-size:14px;font-weight:500;color:#E1E1E1;overflow-wrap:anywhere;}
.file-info {font-size:11px;color:#999;margin-top:4px;}
.file-state {color:#B8B8B8;font-size:11px;margin-top:5px;}
.file-state.pending {color:#C9BAA1;}
[class*="st-key-filecard_"] {border:1px solid #3B3B3B;border-radius:12px;padding:13px 17px!important;background:transparent;margin:0 0 10px;}
[class*="st-key-filecard_"] [data-testid="stVerticalBlock"] {gap:.5rem;}
.st-key-upload_panel {border:1px dashed #555;padding:18px!important;border-radius:12px;background:#252525;margin:5px 0 23px;}
[data-testid="stFileUploaderDropzone"] {background:#292929;border:1px dashed #545454;border-radius:12px;}
.settings-section {border:1px solid #3B3B3B;padding:22px;border-radius:12px;background:transparent;margin:10px 0 20px;}
.settings-label {font-size:17px;letter-spacing:-.3px;color:#E0E0E0;margin-bottom:6px;font-weight:500;}
.settings-copy {font-size:13px;color:#A1A1A1;line-height:1.8;margin-bottom:18px;}
/* Small screens retain native sidebar controls and an additional compact menu. */
@media(max-width:1100px) {
 [data-testid="stMainBlockContainer"] {padding:1.1rem 1.6rem 1.4rem;}
 .st-key-chat_home {margin-top:clamp(55px,12vh,135px)!important;}
}
@media(max-width:760px) {
 [data-testid="stMainBlockContainer"] {padding:1rem 1rem 1.25rem;}
 [data-testid="stBottomBlockContainer"] {padding:.4rem .8rem .8rem!important;}
 .st-key-mobile_navigation {display:block;}
 .st-key-mobile_navigation [data-testid="stPopoverButton"] {min-height:32px;border:0;background:transparent;padding:4px 7px;}
 .topbar {min-height:38px;margin-left:33px;margin-bottom:0;gap:8px;}
 .topbar-brand {font-size:18px;}
 .topbar-status {font-size:11px;}
 .topbar-brand span {display:none;}
 .st-key-chat_home {margin-top:clamp(45px,9vh,100px)!important;}
 .home-intro {margin-bottom:14px;}
 .home-intro h1 {font-size:27px!important;letter-spacing:-.6px!important;}
 .home-intro p {font-size:13px;max-width:325px;margin:0 auto;}
 .st-key-starter_grid {max-width:450px;}
 .st-key-starter_grid [data-testid="stHorizontalBlock"] {flex-direction:column;gap:0;}
 .st-key-starter_grid[data-testid="stHorizontalBlock"] {flex-direction:column;align-items:stretch;gap:0;}
 .st-key-starter_grid [data-testid="stColumn"] {width:100%!important;flex:1 1 auto!important;min-width:0!important;}
 .st-key-starter_grid button {min-height:44px;padding:10px 12px;}
 .st-key-chat_thread {padding-top:12px;gap:24px!important;}
 .st-key-chat_thread > :not(:first-child):has([aria-label="Chat message from user"]) {margin-top:8px;}
 [data-testid="stChatMessageContent"] p,[data-testid="stChatMessageContent"] li {font-size:14px;line-height:1.8;}
 [data-testid="stChatMessageContent"][aria-label="Chat message from user"] {max-width:90%;padding:10px 16px;border-radius:20px;}
 [data-testid="stChatInput"] {border-radius:22px!important;}
 [data-testid="stChatInput"] textarea {font-size:14px!important;}
 .stat-grid {gap:8px;}
 .stat-card {padding:14px 10px;}
 .stat-value {font-size:23px;}
 .stat-label {font-size:10px;line-height:1.5;}
 .page-heading {font-size:26px;}
 .page-subtitle {font-size:13px;}
 .settings-section {padding:17px;}
}
@media(max-width:420px) {
 .topbar-status {display:none;}
 .home-intro h1 {font-size:25px!important;}
 .home-intro p {max-width:285px;}
 .st-key-chat_home {margin-top:40px!important;}
 .stat-grid {grid-template-columns:1fr;gap:7px;}
 .stat-card {display:flex;gap:10px;align-items:center;padding:10px 13px;}
 .stat-value {font-size:20px;margin:0;min-width:30px;}
}
@media(max-height:700px) and (min-width:761px) {
 .st-key-chat_home {margin-top:clamp(25px,7vh,55px)!important;}
 .home-intro {margin-bottom:12px;}
}
@media(prefers-reduced-motion:reduce) {button {transition:none!important;}}
</style>
"""
