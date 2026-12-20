# -*- coding: utf-8 -*-
import json
import time
import uuid
import urllib.request
import urllib.parse
import urllib.error
import sys

PROJECT_DIR = r"C:\DEV\PoreydimsyaBOT-dev"
sys.path.insert(0, PROJECT_DIR)

import os
MAIN_TOKEN = os.getenv("MAIN_BOT_TOKEN") # имя переменной для основного бота
TEST_TOKEN = os.getenv("TEST_BOT_TOKEN") # имя переменной для тестового бота
ADMIN_CHAT_ID = 8923218710

from content.class_images import CLASS_IMAGES

def tg_api(token, method, params=None, files=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    if files:
        boundary = "----Boundary" + uuid.uuid4().hex
        parts = []
        if params:
            for k, v in params.items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
        for field, (filename, data_bytes) in files.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\nContent-Type: image/jpeg\r\n\r\n'.encode("utf-8"))
            parts.append(data_bytes)
            parts.append(b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        body = b"".join(parts)
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        if params:
            body = urllib.parse.urlencode(params).encode("utf-8")
            req = urllib.request.Request(url, data=body)
        else:
            req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print("HTTP ERROR:", e.read().decode("utf-8", errors="ignore"))
        raise

def download_file(file_path):
    url = f"https://api.telegram.org/file/bot{MAIN_TOKEN}/{file_path}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()

def main():
    dev_dict = {}
    items = list(CLASS_IMAGES.items())
    total = len(items)
    for idx, (name, fid) in enumerate(items, 1):
        print(f"[{idx}/{total}] {name} ... ", end="", flush=True)
        r = tg_api(MAIN_TOKEN, "getFile", {"file_id": fid})
        if not r.get("ok"):
            print("ошибка getFile:", r)
            continue
        file_path = r["result"]["file_path"]
        img_bytes = download_file(file_path)
        up = tg_api(TEST_TOKEN, "sendPhoto", {"chat_id": ADMIN_CHAT_ID}, files={"photo": ("art.jpg", img_bytes)})
        if not up.get("ok"):
            print("ошибка sendPhoto:", up)
            continue
        msg = up["result"]
        new_fid = msg["photo"][-1]["file_id"]
        dev_dict[name] = new_fid
        try:
            tg_api(TEST_TOKEN, "deleteMessage", {"chat_id": ADMIN_CHAT_ID, "message_id": msg["message_id"]})
        except Exception:
            pass
        print("ok")
        time.sleep(0.2)

    out_path = PROJECT_DIR + r"\content\class_images_dev.py"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# -*- coding: utf-8 -*-\n")
        f.write("CLASS_IMAGES_DEV = {\n")
        for k, v in dev_dict.items():
            f.write(f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)},\n")
        f.write("}\n")
    print(f"Готово! Сохранено {len(dev_dict)} из {total} в {out_path}")

if __name__ == "__main__":
    main()