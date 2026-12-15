#!/usr/bin/env python3
"""Gerçek SkorHane AI uç testi (ölçülü: 4 sohbet isteği). Yalnız uygulamanın herkese açık yayımlanabilir anahtarını kullanır."""
import json, time, urllib.request
URL="https://olhrzxtwpxdwsnifpnlu.supabase.co/functions/v1/skorhane-ai-plus"; KEY="sb_publishable_yugKEUspLS25dVbtBQygNw__w-tRGr-"
def call(action, token="", **data):
    body=json.dumps({"action":action,**data,"session_token":token}).encode()
    h={"Content-Type":"application/json","apikey":KEY}
    if token: h["X-Skorhane-AI-Session"]=token
    t0=time.time(); req=urllib.request.Request(URL,data=body,headers=h,method="POST")
    try:
        with urllib.request.urlopen(req,timeout=90) as r: return r.status, json.loads(r.read() or b"{}"), time.time()-t0
    except urllib.error.HTTPError as e:
        try: j=json.loads(e.read() or b"{}")
        except Exception: j={}
        return e.code, j, time.time()-t0
s,j,dt=call("session"); tok=j.get("session_token",""); print("session",s,round(dt,2),"token",bool(tok))
s,j,dt=call("chat",tok,conversation_id="",message="Ofsayt kuralı nedir? Kısaca anlat.",answer_length="short",match_context=None,images=[])
conv=j.get("conversation_id"); print("chat1",s,round(dt,2),"conv",bool(conv),"reply_len",len(j.get("reply") or ""),"reply_start",(j.get("reply") or "")[:120].replace("\n"," "),"err",j.get("error"))
s,j,dt=call("chat",tok,conversation_id=conv,message="Peki pasif ofsayt ne demek?",answer_length="short",match_context=None,images=[])
print("chat2",s,round(dt,2),"same_conv",j.get("conversation_id")==conv,"reply_len",len(j.get("reply") or ""),"err",j.get("error"))
s,j,dt=call("messages",tok,conversation_id=conv); roles=[m.get("role") for m in j.get("messages",[])]; print("messages",s,round(dt,2),roles)
s,j,dt=call("chat",tok,conversation_id="",message="Galatasaray hangi şehrin takımı?",answer_length="short",match_context=None,images=[])
print("chat_new",s,round(dt,2),"new_conv_differs",bool(j.get("conversation_id")) and j.get("conversation_id")!=conv,"reply_len",len(j.get("reply") or ""))
s,j,dt=call("chat",tok,conversation_id="00000000-0000-0000-0000-000000000000",message="test",answer_length="short",images=[])
print("chat_badconv",s,j.get("code"),j.get("error"))
s,j,dt=call("chat",tok,conversation_id="",message="",answer_length="short",images=[])
print("chat_empty",s,j.get("code"),(j.get("error") or "")[:80])
