"""Adapted from the archived 202c4b4 Streamlit interface."""
import base64
import os
import uuid
import streamlit as st
import hmac
import hashlib
import threading
import time
from collections import deque
from gateway import QUESTION, invoke

st.set_page_config(page_title="因空制宜 Agent", page_icon="yinkong_icon_512.png",layout="wide",
                   initial_sidebar_state="expanded")
modes = {"原文简报":"brief","政府决策辅助":"goal_local","企业落地条件":"goal_local",
         "材料诊断":"file","专业问答":"policy_qa","模型规划":"model_goal_real","一般对话":"general_chat"}
state = st.session_state


def new_chat():
    cid = uuid.uuid4().hex
    state.chats[cid] = {"turns":[]}
    state.active_chat = cid


def setting(name):
    if os.getenv(name):
        return os.getenv(name)
    try:
        return st.secrets.get(name,"")
    except FileNotFoundError:
        return ""


@st.cache_resource
def limits():
    return threading.Lock(), deque(), deque()


def admit(login=False):
    lock, attempts, calls=limits()
    events=attempts if login else calls
    now=time.monotonic()
    with lock:
        while events and now-events[0]>=60:
            events.popleft()
        if len(events)>=(20 if login else 30):
            return False
        events.append(now)
        return True


def authorize():
    password=setting("REVIEW_PASSWORD")
    key=setting("AGENTARTS_API_KEY")
    if (not isinstance(password,str) or len(password)<12 or not isinstance(key,str)
            or not key.strip() or password==key):
        st.warning("评审入口尚未配置，请联系作品管理员。")
        st.stop()
    marker=hashlib.sha256(password.encode()).hexdigest()
    if state.get("authorized")==marker:
        return
    _,panel,_=st.columns([1,2,1])
    with panel:
        st.image("yinkong_logo_projectbook.png")
        st.title("因空制宜")
        st.caption("低空经济区域研判与场景决策 · 评审入口")
        with st.form("review",clear_on_submit=True):
            value=st.text_input("评审口令",type="password",max_chars=128)
            if st.form_submit_button("进入工作台",type="primary",width="stretch"):
                if not admit(True):
                    st.error("请求过多，请一分钟后重试。")
                elif hmac.compare_digest(value.encode(),password.encode()):
                    state.clear()
                    state["authorized"]=marker
                    st.rerun()
                else:
                    st.error("口令不正确。")
        st.caption("请使用作品方提供的评审口令。请勿提交个人信息或保密材料。")
    st.stop()


authorize()
if "chats" not in state:
    state.chats = {}
    new_chat()
with st.sidebar:
    st.image("yinkong_logo_projectbook.png")
    st.caption("低空智策 · Agent 工作台")
    st.button("＋ 新建对话",on_click=new_chat,width="stretch")
    labels={k:v.get("title","新对话") for k,v in state.chats.items()}
    sid=st.radio("对话",list(reversed(labels)),key="active_chat",format_func=labels.__getitem__)
    label=st.selectbox("任务",list(modes))
    mode=modes[label]
    region=st.selectbox("资料范围",["黑龙江省","全国","广州市"] if mode in ("brief","file") else ["黑龙江省","全国"])
    st.caption("精选简报覆盖 5 份公开来源。政府和企业任务调用平台资料库。")
    upload=st.file_uploader("材料 · 最大 128 KiB",type=["txt","csv","tsv"]) if mode=="file" else None
    if mode in ("general_chat","model_goal_real","policy_qa"):
        st.warning("此模式可能调用华为 MaaS，请勿提交敏感信息。")
    st.caption("华为云 AgentArts · 请勿上传敏感材料")
    if st.button("退出评审",width="stretch"):
        state.clear()
        st.rerun()

chat=state.chats[sid]
st.title("因空制宜 Agent")
st.caption("区域研判 · 场景落地 · 公开原文追溯")
center,right=st.columns([1.65,1],gap="large")
with center:
    st.subheader("对话与处理进程")
    preset=None
    if region=="黑龙江省" and mode in ("brief","goal_local"):
        with st.expander("试试这些示例",expanded=not chat["turns"]):
            for i,q in enumerate(("肇东农林植保有何地区条件？落地前需核实什么？",QUESTION)):
                if st.button(q,key=f"example-{i}",width="stretch"):
                    preset=q
    for question,response in chat["turns"]:
        st.chat_message("user").text(question)
        with st.chat_message("assistant"):
            st.text(response.get("reply") or "未返回正文")
            st.caption(str(response.get("status"))+" · "+str(response.get("execution_outcome") or "")+
                       " · 模型实调 "+str((response.get("model") or {}).get("real_call",False)))
    prompt=st.chat_input("输入问题或补充条件",max_chars=5600,disabled="pending" in chat)
    pending=chat.get("pending")
    poll=pending and st.button("查询任务进度")
    if (prompt or preset) and not pending:
        q=prompt or preset
        slot=label+region
        body=dict(message=(label+"："+q if mode=="goal_local" else q),mode=mode,
                  province=region,request_key=uuid.uuid4().hex)
        if slot in chat:
            body["conversation_id"]=chat[slot]
        if mode=="file":
            if not upload or not 0<upload.size<=131072:
                st.error("请选择不超过 128 KiB 的非空文本材料。")
                st.stop()
            body["upload"]={"name":upload.name,"data":base64.b64encode(upload.getvalue()).decode()}
    elif poll:
        q,slot,tid=pending
        body={"mode":"poll","task_id":tid}
    else:
        body=None
    if body:
        if not admit():
            st.warning("服务繁忙，请一分钟后再试。")
            st.stop()
        try:
            with st.spinner("正在查询任务…" if poll else "正在请求 Runtime…"):
                code,r=invoke(setting("AGENTARTS_API_KEY").strip(),sid,body)
            if code==202:
                chat["pending"]=(q,slot,r["task_id"])
                st.rerun()
            elif code!=200 or r.get("session_id")!=sid:
                st.error(f"HTTP {code} · "+{401:"检查入站认证和绑定",524:"请关联运行时日志",400:"请检查材料、地区和请求字段"}.get(code,"返回异常，请检查服务地址与会话"))
            else:
                chat.pop("pending",None)
                if r.get("conversation_id"):
                    chat[slot]=r["conversation_id"]
                chat.setdefault("title",q[:14])
                chat["turns"].append((q,r))
                st.rerun()
        except Exception as exc:
            st.error("无法完成请求，请检查服务端配置或网络。"+type(exc).__name__)
with right,st.container(border=True):
    st.subheader("依据与成果")
    if not chat["turns"]:
        st.info("提交问题后查看本次任务的原文、状态和报告。")
    else:
        r=chat["turns"][-1][1]
        st.caption("最近一次已完成请求 · "+str(r.get("request_id","")))
        for code in r.get("issue_codes",[]):
            st.caption(code)
        for i,item in enumerate(r.get("citations") or [],1):
            with st.expander(str(i)+" · "+str(item.get("title") or "引用") if isinstance(item,dict) else str(i)):
                st.json(item) if isinstance(item,dict) else st.text(item)
        if r.get("report"):
            st.download_button("下载 Markdown 简报",r["report"].encode("utf-8-sig"),"低空经济简报.md")
            st.text(r["report"])
