# 因空制宜 Agent

Streamlit 评审前端。由服务端访问华为云 AgentArts。入口为 app.py，Python 3.13。
在 Community Cloud 的 Secrets 中分别配置 AGENTARTS_API_KEY（仅供服务端使用的 Runtime 入站密钥）与 REVIEW_PASSWORD（12 至 128 字符独立随机评审口令）。请勿在仓库中保存凭据。评委只需评审口令。

先验证登录、呼玛原文简报和退出。若需允许无 Streamlit 账号的评审访问，在确认口令保护和费用限额后只调整应用可见性，保留仓库私有。进程内每分钟限制 20 次登录尝试和 30 次业务请求，重启后重置，无法替代云端费用上限。
