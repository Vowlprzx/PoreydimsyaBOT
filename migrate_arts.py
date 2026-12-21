# -*- coding: utf-8 -*-
import os
import json
import time
import uuid
import urllib.request
import urllib.parse
import urllib.error
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)

MAIN_TOKEN = os.getenv("MAIN_BOT_TOKEN")
TEST_TOKEN = os.getenv("TEST_BOT_TOKEN")
ADMIN_CHAT_ID = 8923218710

if not MAIN_TOKEN or not TEST_TOKEN:
    print("ОШИБКА: нет переменных MAIN_BOT_TOKEN или TEST_BOT_TOKEN в окружении")
    sys.exit(1)

from content.class_images import CLASS_IMAGES

def tg_api(token, method, params=None, files=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    for attempt in range(1, 4):
        try:
            if files:
                boundary = "----Boundary" + uuid.uuid4().hex
                parts = []
                if params:
                    for k, v in params.items():
                        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
                for field, (filename, data_bytes) in files.items():
                    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode("utf-8"))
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
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            print(f" [попытка {attempt}/3: {e}] ", end="", flush=True)
            if attempt == 3:
                raise
            time.sleep(3)

def download_file(file_path):
    url = f"https://api.telegram.org/file/bot{MAIN_TOKEN}/{file_path}"
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except Exception as e:
            print(f" [download {attempt}/3: {e}] ", end="", flush=True)
            if attempt == 3:
                raise
            time.sleep(3)

def main():
    dev_dict = {}
    items = list(CLASS_IMAGES.items())
    total = len(items)
    failed = []
    for idx, (name, fid) in enumerate(items, 1):
        print(f"[{idx}/{total}] {name} ... ", end="", flush=True)
        try:
            r = tg_api(MAIN_TOKEN, "getFile", {"file_id": fid})
            if not r.get("ok"):
                print("ошибка getFile:", r)
                failed.append(name)
                continue
            file_path = r["result"]["file_path"]
            img_bytes = download_file(file_path)
            up = tg_api(TEST_TOKEN, "sendPhoto", {"chat_id": ADMIN_CHAT_ID}, files={"photo": ("art.jpg", img_bytes)})
            if not up.get("ok"):
                print("ошибка sendPhoto:", up)
                failed.append(name)
                continue
            msg = up["result"]
            new_fid = msg["photo"][-1]["file_id"]
            dev_dict[name] = new_fid
            try:
                tg_api(TEST_TOKEN, "deleteMessage", {"chat_id": ADMIN_CHAT_ID, "message_id": msg["message_id"]})
            except Exception:
                pass
            print("ok")
        except Exception as e:
            print(f"ПРОПУЩЕНА ({e})")
            failed.append(name)
        time.sleep(0.5)

    out_path = os.path.join(PROJECT_DIR, "content", "class_images_dev.py")
    content_lines = ["# -*- coding: utf-8 -*-", "CLASS_IMAGES_DEV = {"]
    for k, v in dev_dict.items():
        content_lines.append(f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)},")
    content_lines.append("}")
    content = "\n".join(content_lines) + "\n"

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)

    try:
        tg_api(TEST_TOKEN, "sendDocument", {"chat_id": ADMIN_CHAT_ID}, files={"document": ("class_images_dev.py", content.encode("utf-8"))})
    except Exception as e:
        print("Не удалось отправить файл в Telegram:", e)

    print(f"Готово! Сохранено {len(dev_dict)} из {total} в {out_path}")
    if failed:
        print(f"Не удалось: {len(failed)} -> {', '.join(failed)}")

if __name__ == "__main__":
    main()