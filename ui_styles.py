"""RAG 学习实验室的柔雾极光视觉系统。"""

import streamlit as st


ENTERPRISE_FONT_FACE_CSS = """html,body,.stApp,button,input,textarea,select,[data-testid='stMarkdownContainer']{font-family:Inter,'Noto Sans SC','Microsoft YaHei',sans-serif!important;}"""


def inject_enterprise_theme(theme: str = "aurora") -> None:
    """注入低对比深色基底与雾紫、极光青点缀。"""
    st.markdown(
        """<style>
        :root{--canvas:#0d0c16;--surface:#151324;--surface-raised:#1c1930;--ink:#f5f2ff;--muted:#aaa6c3;--soft:#77718f;--line:rgba(190,179,255,.14);--violet:#a78bfa;--violet-deep:#7866d8;--cyan:#54d8d2;--rose:#ef9fc3;}
        #MainMenu,footer,[data-testid='stBaseButton-header']{display:none!important}
        html,body,.stApp,[data-testid='stAppViewContainer']{background:radial-gradient(800px 500px at 78% -12%,rgba(124,95,226,.22),transparent 64%),radial-gradient(560px 380px at -8% 48%,rgba(65,197,197,.12),transparent 68%),var(--canvas)!important;color:var(--ink)!important}
        [data-testid='stHeader']{background:rgba(13,12,22,.72)!important;border-bottom:1px solid var(--line)!important;backdrop-filter:blur(16px)}
        [data-testid='stSidebar']{background:rgba(16,15,29,.92)!important;border-right:1px solid var(--line)!important;box-shadow:18px 0 48px rgba(0,0,0,.16)!important}
        [data-testid='stSidebar'] .block-container{padding:30px 20px!important}
        [data-testid='stMainBlockContainer']{max-width:860px!important;padding:54px 28px 120px!important}
        .lab-brand{display:flex;gap:10px;align-items:center;margin:0 0 46px}.lab-brand p{margin:0;color:var(--soft)!important;font-size:11px;font-weight:800;letter-spacing:.12em}.lab-brand strong{display:block;color:var(--ink)!important;font-size:16px;margin-top:2px}
        .lab-nav-label{margin:25px 0 7px!important;color:var(--soft)!important;font-size:11px;font-weight:800;letter-spacing:.12em}
        [data-testid='stSidebar'] button{height:39px!important;margin:2px 0!important;border-radius:9px!important;box-shadow:none!important;font-size:14px!important;text-align:left!important;transition:background .18s ease,color .18s ease!important}
        [data-testid='stSidebar'] button[kind='secondary']{background:transparent!important;border:0!important;color:var(--muted)!important}
        [data-testid='stSidebar'] button[kind='secondary']:hover{background:rgba(167,139,250,.11)!important;color:var(--ink)!important}
        [data-testid='stSidebar'] button[kind='primary']{background:linear-gradient(100deg,var(--violet-deep),var(--violet))!important;border:0!important;text-align:center!important;box-shadow:0 8px 24px rgba(120,102,216,.25)!important}
        [data-testid='stSidebar'] button[kind='primary'] *{color:#fff!important}[data-testid='stSidebar'] hr{border-color:var(--line)!important;margin:22px 0!important}
        [data-testid='stSidebar'] [data-baseweb='select']>div{background:var(--surface)!important;border-color:var(--line)!important;color:var(--ink)!important}[data-testid='stSidebar'] [data-baseweb='select'] span,[data-testid='stSidebar'] [data-baseweb='select'] svg{color:var(--ink)!important;fill:var(--muted)!important}
        [data-testid='stSidebar'] [data-testid='stExpander']{background:transparent!important;border-color:var(--line)!important}
        .lab-welcome{margin:82px auto 34px;max-width:600px;text-align:center}.lab-bot{width:56px;height:56px;display:grid;place-items:center;margin:0 auto 19px;border-radius:18px;background:linear-gradient(145deg,rgba(167,139,250,.32),rgba(84,216,210,.16));border:1px solid rgba(191,175,255,.2);color:#e5deff;font-size:24px;box-shadow:0 12px 35px rgba(103,78,194,.2)}.lab-kicker{margin:0 0 10px!important;color:var(--cyan)!important;font-size:11px;font-weight:800;letter-spacing:.16em}.lab-welcome h1{margin:0;color:var(--ink)!important;font-size:38px;letter-spacing:-.055em;line-height:1.1}.lab-welcome p:last-child{max-width:460px;margin:15px auto 0!important;color:var(--muted)!important;line-height:1.75}.lab-welcome strong{color:#ded5ff!important}
        .lab-section-label{margin:0 0 10px!important;color:var(--soft)!important;font-size:12px;font-weight:700}
        [data-testid='stMainBlockContainer'] div[data-testid='stVerticalBlock']>div>div[data-testid='stColumn'] button{background:rgba(28,25,48,.74)!important;border:1px solid var(--line)!important;border-radius:12px!important;color:#e4e0f5!important;min-height:54px!important;box-shadow:0 5px 18px rgba(0,0,0,.1)!important}.lab-page-head{display:flex;justify-content:space-between;align-items:baseline;margin:0 0 28px}.lab-page-head p{margin:0!important;font-size:24px;font-weight:750;color:var(--ink)!important;letter-spacing:-.04em}.lab-page-head span{font-size:12px;color:var(--muted)!important}
        .knowledge-metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:0 0 34px}.knowledge-metrics div{min-height:112px;padding:18px 20px;border:1px solid var(--line);border-radius:14px;background:linear-gradient(145deg,rgba(31,28,52,.96),rgba(22,20,37,.96));box-shadow:inset 0 1px rgba(255,255,255,.025)}.knowledge-metrics span{display:block;color:var(--muted)!important;font-size:12px;font-weight:700}.knowledge-metrics strong{display:block;margin-top:14px;color:var(--ink)!important;font-size:26px;letter-spacing:-.04em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.knowledge-file-list{padding:0;margin:14px 0;list-style:none;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:rgba(20,18,33,.86)}.knowledge-file-list li{padding:13px 16px;border-bottom:1px solid var(--line);color:#d9d4eb!important;font-size:14px}.knowledge-file-list li:last-child{border-bottom:0}
        [data-testid='stChatMessage']{border:1px solid var(--line)!important;border-radius:14px!important;background:rgba(23,21,39,.9)!important;box-shadow:0 12px 32px rgba(0,0,0,.1)!important;margin-bottom:12px!important}[data-testid='stChatMessage']:has([data-testid='stChatMessageAvatarUser']){background:linear-gradient(135deg,rgba(104,86,194,.32),rgba(40,36,76,.55))!important;border-color:rgba(167,139,250,.26)!important}[data-testid='stChatMessage'] p,[data-testid='stChatMessage'] li{color:var(--ink)!important;line-height:1.75}
        [data-testid='stBottom']{background:rgba(13,12,22,.9)!important;border-top:1px solid var(--line)!important;backdrop-filter:blur(16px)}[data-testid='stBottom']>div{max-width:860px!important;margin:auto!important;padding:14px 28px!important;background:transparent!important}[data-testid='stChatInput']>div{background:var(--surface)!important;border:1px solid rgba(190,179,255,.23)!important;border-radius:12px!important;box-shadow:0 8px 28px rgba(0,0,0,.16)!important}[data-testid='stChatInput'] textarea{color:var(--ink)!important}[data-testid='stChatInput'] textarea::placeholder{color:var(--soft)!important}
        [data-testid='stExpander']{background:rgba(23,21,39,.86)!important;border-color:var(--line)!important;border-radius:12px!important}[data-testid='stExpander'] summary,[data-testid='stExpander'] p{color:var(--ink)!important}
        .learn-intro,.learn-reading{background:linear-gradient(145deg,rgba(29,26,50,.94),rgba(20,18,33,.94))!important;border:1px solid var(--line)!important;box-shadow:0 18px 52px rgba(0,0,0,.13)!important;border-radius:16px!important}.learn-intro{padding:34px!important}.learn-intro h1,.learn-reading h1,.stMarkdown h1,.stMarkdown h2,.stMarkdown h3{color:var(--ink)!important}.learn-intro p,.learn-reading p,.learn-reading li,.stMarkdown p,.stMarkdown li{color:#d0cbe1!important;line-height:1.8!important}
        ::selection{background:rgba(167,139,250,.5);color:#fff}
        @media(max-width:640px){[data-testid='stMainBlockContainer']{padding:32px 18px 100px!important}.lab-welcome{margin:44px auto 26px}.lab-welcome h1{font-size:30px}.lab-page-head span{display:none}.knowledge-metrics{grid-template-columns:1fr}}
        </style>""",
        unsafe_allow_html=True,
    )
