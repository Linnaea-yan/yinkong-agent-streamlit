"""Server-only client for the competition runtime."""
import json
import urllib.request as http
import urllib.error

URL = "https://defaultgw-mnrdqndfge.cn-southwest-2.huaweicloud-agentarts.com/runtimes/yinkong-agentarts-v0118-ci33/invocations"
QUESTION = "黑龙江省呼玛通用机场短途运输航线是否已开通运营？请区分计划与实绩。"


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def invoke(key, sid, body):
    headers = {"Content-Type":"application/json; charset=utf-8",
               "X-Hw-Agentarts-Session-Id":sid, "Authorization":"Bearer "+key}
    req = http.Request(URL, json.dumps(body,ensure_ascii=False).encode(),headers)
    try:
        with http.build_opener(NoRedirect).open(req, timeout=120) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        e.close()
        return e.code, {}
