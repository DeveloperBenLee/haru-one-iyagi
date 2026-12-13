#!/usr/bin/env python3
import argparse, json, sys, urllib.request, urllib.parse, mimetypes, os, uuid
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import dynamic_credential_entry, read_json_response

BASE = "https://api.telegram.org/bot{}/{}"
ALLOWED = ["api.telegram.org"]
CRED = "custom.telegram"

def bot_url(method):
    # url_with_surrogate_path_segment percent-encodes the surrogate colon,
    # which breaks authd replacement for Telegram. Use the raw surrogate.
    entry = dynamic_credential_entry(CRED)
    surrogate = str(entry["surrogate"]).strip()
    return f"https://api.telegram.org/bot{surrogate}/{method}"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")

def call_json(method, data=None):
    url = bot_url(method)
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST" if data is not None else "GET")
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as resp:
        return read_json_response(resp)

def call_multipart(method, fields, file_field, file_path):
    url = bot_url(method)
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
    filename = os.path.basename(file_path)
    ctype = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    with open(file_path, "rb") as f:
        file_bytes = f.read()
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\nContent-Type: {ctype}\r\n\r\n".encode("utf-8") + file_bytes + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as resp:
        return read_json_response(resp)

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("getme")
    sub.add_parser("updates")
    sp = sub.add_parser("send-message")
    sp.add_argument("--chat-id", required=True)
    sp.add_argument("--text", required=True)
    sv = sub.add_parser("send-video")
    sv.add_argument("--chat-id", required=True)
    sv.add_argument("--file", required=True)
    sv.add_argument("--caption", default="")
    args = p.parse_args()
    if args.cmd == "getme":
        print(json.dumps(call_json("getMe"), ensure_ascii=False))
    elif args.cmd == "updates":
        print(json.dumps(call_json("getUpdates"), ensure_ascii=False))
    elif args.cmd == "send-message":
        print(json.dumps(call_json("sendMessage", {"chat_id": args.chat_id, "text": args.text}), ensure_ascii=False))
    elif args.cmd == "send-video":
        fields = {"chat_id": args.chat_id}
        if args.caption:
            fields["caption"] = args.caption
        print(json.dumps(call_multipart("sendVideo", fields, "video", args.file), ensure_ascii=False))

if __name__ == "__main__":
    main()
