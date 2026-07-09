# ==============================================
# 〆 𝐓𝐡𝐚𝐫𝐦𝐮𝐱 𝐁𝐨𝐭 𝐏𝐫𝐨
# ⌬ Author  : Pp  ◈ Telegram: @ROCKY_BHAI787
# ⌬ Version : 7.1
# ⌬ Features:
#   ✓ Remote Shell + File Editor (Browser IDE)
#   ✓ System Monitor + Multi-User Support
#   ✓ GitHub Vault (Secure File Manager)
#   ✓ File Install — .py/.js/.zip bot mein add karo
#   ✓ Groq AI Assistant
#   ✓ NEW: /upload — Telegram se seedha file install
#   ✓ NEW: /urlget — URL se file download + install
#   ✓ NEW: /filemanager — Browser se file upload+create+run
# ==============================================


import subprocess
import urllib.request

def install_cloudflared():
    if not os.path.exists("./cloudflared"):
        print("📥 Cloudflared download ho raha hai...")
        # Linux x86_64 ke liye binary URL (Simran Hosting/Linux servers ke liye)
        url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"
        urllib.request.urlretrieve(url, "./cloudflared")
        
        # Isko chalane ki permission (executable) dena
        os.chmod("./cloudflared", 0o755)
        print("✅ Cloudflared successfully install ho gaya!")

# Isko call karein taaki bot chalne se pehle install ho jaye
install_cloudflared()

import os
import pty
import threading
import uuid
import select
import json
import time
import signal
import psutil
import subprocess
import base64
import zipfile
import io
import requests as _gh_requests
import urllib.request as _urllib_req
from datetime import datetime, timedelta
from flask import Flask, request, render_template_string, jsonify
import telebot
from telebot import types
import traceback
import logging
from logging.handlers import RotatingFileHandler

# ══════════════════════════════════════════
# ⌬ CONFIGURATION
# ══════════════════════════════════════════
BOT_TOKEN = os.getenv("BOT_TOKEN")
MAIN_ADMIN_ID  = 7981894574
PORT           = 8080
BASE_DIR       = os.getcwd()
DATA_FILE      = "bot_data.json"
USER_DATA_DIR  = os.path.join(BASE_DIR, "user_data")
TEMP_DIR       = os.path.join(BASE_DIR, "temp_files")
LOG_FILE       = "bot.log"
MAX_LOG_SIZE   = 5 * 1024 * 1024
BACKUP_COUNT   = 3

# ══════════════════════════════════════════
# ⌬ GITHUB BACKUP CONFIG
# ══════════════════════════════════════════
GITHUB_TOKEN    = ""
GITHUB_REPO     = "indorandar-dot/Tharmux-bot-backup-"
GITHUB_BRANCH   = "main"
BACKUP_INTERVAL = 120

# ══════════════════════════════════════════
# ⌬ CLOUDFLARED PUBLIC URL
# ══════════════════════════════════════════
PUBLIC_URL = ""  # Startup pe automatically set hoga

def start_cloudflared_tunnel(port, admin_id):
    global PUBLIC_URL
    import re
    try:
        proc = subprocess.Popen(
            ["cloudflared", "tunnel", "--url", f"http://localhost:{port}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )
        print("⏳ Cloudflared tunnel shuru ho raha hai...")
        for line in proc.stdout:
            print("[CLOUDFLARED]", line.strip())
            match = re.search(r'https://[a-zA-Z0-9\-]+\.trycloudflare\.com', line)
            if match:
                PUBLIC_URL = match.group(0)
                print(f"✅ Public URL mila: {PUBLIC_URL}")
                try:
                    bot.send_message(admin_id,
                        f"〆 *Cloudflared Tunnel Active* ✓\n\n"
                        f"🌐 Public URL:\n`{PUBLIC_URL}`\n\n"
                        f"◈ /nano aur /filemanager ab is URL se kaam karenge.",
                        parse_mode="Markdown"
                    )
                except Exception as e:
                    print(f"[CLOUDFLARED] Admin notify fail: {e}")
                break
    except FileNotFoundError:
        print("❌ cloudflared install nahi hai! 'pip install cloudflared' ya binary download karo.")
    except Exception as e:
        print(f"[CLOUDFLARED] Error: {e}")
# ══════════════════════════════════════════
# ⌬ GROQ AI CONFIG
# ══════════════════════════════════════════
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL   = "llama-3.3-70b-versatile"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# ══════════════════════════════════════════
# ⌬ FILE INSTALL CONFIG
# ══════════════════════════════════════════
# Ye extensions bot ke user_data mein directly install honge
INSTALLABLE_EXTENSIONS = {'.py', '.js', '.ts', '.sh', '.txt', '.json', '.env',
                           '.yaml', '.yml', '.toml', '.cfg', '.ini', '.md',
                           '.html', '.css', '.zip', '.tar', '.gz'}

# Per-user AI conversation history (last 10 messages)
ai_histories = {}

PROCESS_TRACK_FILENAME = "running_processes.json"
BACKUP_FILES   = [DATA_FILE, PROCESS_TRACK_FILENAME]
BACKUP_DIRS    = [USER_DATA_DIR]
_STARTUP_RESTORED = False

# Create directories
os.makedirs(USER_DATA_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "logs"), exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# ══════════════════════════════════════════
# ⌬ LOGGING SETUP
# ══════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        RotatingFileHandler(
            os.path.join(BASE_DIR, "logs", LOG_FILE),
            maxBytes=MAX_LOG_SIZE,
            backupCount=BACKUP_COUNT
        ),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════
# ✓ GITHUB BACKUP SYSTEM
# ══════════════════════════════════════════════════════

def _gh_headers():
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }

def _gh_get_file_sha(path_in_repo):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path_in_repo}"
        r = _gh_requests.get(url, headers=_gh_headers(), timeout=15)
        if r.status_code == 200:
            return r.json().get("sha")
    except Exception as e:
        logger.error(f"[GH-SHA] Error: {e}")
    return None

def _gh_upload_file(local_path, repo_path, commit_msg):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False
    try:
        with open(local_path, 'rb') as f:
            content_b64 = base64.b64encode(f.read()).decode('utf-8')
        sha = _gh_get_file_sha(repo_path)
        payload = {"message": commit_msg, "content": content_b64, "branch": GITHUB_BRANCH}
        if sha:
            payload["sha"] = sha
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
        r = _gh_requests.put(url, headers=_gh_headers(), json=payload, timeout=30)
        if r.status_code in (200, 201):
            logger.info(f"[GH-BACKUP] Uploaded: {repo_path}")
            return True
        else:
            logger.error(f"[GH-BACKUP] Upload failed {repo_path}: {r.status_code}")
            return False
    except Exception as e:
        logger.error(f"[GH-BACKUP] Exception: {e}")
        return False

def _gh_download_file(repo_path, local_path):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
        r = _gh_requests.get(url, headers=_gh_headers(), timeout=15)
        if r.status_code == 200:
            content_b64 = r.json().get("content", "")
            content = base64.b64decode(content_b64.replace("\n", ""))
            os.makedirs(os.path.dirname(local_path), exist_ok=True) if os.path.dirname(local_path) else None
            with open(local_path, 'wb') as f:
                f.write(content)
            logger.info(f"[GH-RESTORE] Downloaded: {repo_path}")
            return True
        elif r.status_code == 404:
            return False
        else:
            logger.error(f"[GH-RESTORE] {repo_path}: HTTP {r.status_code}")
            return False
    except Exception as e:
        logger.error(f"[GH-RESTORE] Exception: {e}")
        return False

def _gh_delete_file(repo_path):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False
    try:
        sha = _gh_get_file_sha(repo_path)
        if not sha:
            return False
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
        payload = {"message": f"[FM-DELETE] {repo_path}", "sha": sha, "branch": GITHUB_BRANCH}
        r = _gh_requests.delete(url, headers=_gh_headers(), json=payload, timeout=15)
        return r.status_code == 200
    except Exception as e:
        logger.error(f"[GH-DELETE] Exception: {e}")
        return False

def _gh_list_repo_files(prefix=""):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return []
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/git/trees/{GITHUB_BRANCH}?recursive=1"
        r = _gh_requests.get(url, headers=_gh_headers(), timeout=15)
        if r.status_code == 200:
            tree = r.json().get("tree", [])
            return [item["path"] for item in tree if item["type"] == "blob" and item["path"].startswith(prefix)]
    except Exception as e:
        logger.error(f"[GH-LIST] Error: {e}")
    return []

def backup_all_to_github():
    if not GITHUB_TOKEN or not GITHUB_REPO:
        logger.warning("[GH-BACKUP] Token/Repo missing — backup skip")
        return False
    # Ensure running_processes.json exists before backup
    if not os.path.exists(PROCESS_TRACK_FILENAME):
        try:
            with open(PROCESS_TRACK_FILENAME, 'w') as f:
                json.dump({}, f)
        except Exception as e:
            logger.error(f"[GH-BACKUP] Could not create running_processes.json: {e}")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    success_count = 0
    fail_count = 0
    for fpath in BACKUP_FILES:
        if os.path.exists(fpath):
            ok = _gh_upload_file(fpath, fpath, f"[AUTO-BACKUP] {fpath} | {ts}")
            if ok: success_count += 1
            else: fail_count += 1
    for dir_path in BACKUP_DIRS:
        if not os.path.exists(dir_path):
            continue
        for root, dirs, files in os.walk(dir_path):
            for fname in files:
                local_full = os.path.join(root, fname)
                repo_rel = os.path.relpath(local_full, BASE_DIR).replace("\\", "/")
                ok = _gh_upload_file(local_full, repo_rel, f"[AUTO-BACKUP] {repo_rel} | {ts}")
                if ok: success_count += 1
                else: fail_count += 1
    logger.info(f"[GH-BACKUP] Done {success_count} uploaded, {fail_count} failed | {ts}")
    return fail_count == 0

def restore_all_from_github():
    global _STARTUP_RESTORED
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False
    logger.info("[GH-RESTORE] Restoring data from GitHub...")
    restored = 0
    for fpath in BACKUP_FILES:
        ok = _gh_download_file(fpath, fpath)
        if ok:
            restored += 1
            logger.info(f"[GH-RESTORE] Restored: {fpath}")
        else:
            logger.warning(f"[GH-RESTORE] Not found in GitHub (skip): {fpath}")
    # Ensure running_processes.json exists even if not in GitHub
    if not os.path.exists(PROCESS_TRACK_FILENAME):
        try:
            with open(PROCESS_TRACK_FILENAME, 'w') as f:
                json.dump({}, f)
            logger.info("[GH-RESTORE] Created empty running_processes.json")
        except Exception as e:
            logger.error(f"[GH-RESTORE] Could not create running_processes.json: {e}")
    user_data_files = _gh_list_repo_files(prefix="user_data/")
    for repo_path in user_data_files:
        # ✅ FIX: Sirf clean repo_path use karo, duplicate path avoid karo
        # repo_path already "user_data/userid/file.py" format mein hai
        clean_repo_path = repo_path.replace("\\", "/")
        
        # ✅ FIX: Duplicate path check — agar path mein user_data baar baar aa raha ho to skip
        parts = clean_repo_path.split("/")
        if parts.count("user_data") > 1:
            logger.warning(f"[GH-RESTORE] Skipping duplicate path: {clean_repo_path}")
            continue
        
        local_path = os.path.join(BASE_DIR, clean_repo_path)
        
        # ✅ FIX: Ensure local path BASE_DIR ke andar hi hai
        if not local_path.startswith(os.path.join(BASE_DIR, "user_data")):
            logger.warning(f"[GH-RESTORE] Skipping invalid path: {local_path}")
            continue
        
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        ok = _gh_download_file(clean_repo_path, local_path)
        if ok:
            restored += 1
    logger.info(f"[GH-RESTORE] {restored} files restored")
    _STARTUP_RESTORED = True
    return restored > 0

def _backup_loop():
    logger.info(f"[GH-BACKUP] Auto-backup thread started (every {BACKUP_INTERVAL}s)")
    while True:
        time.sleep(BACKUP_INTERVAL)
        try:
            backup_all_to_github()
        except Exception as e:
            logger.error(f"[GH-BACKUP] Loop error: {e}")

def schedule_github_backup():
    t = threading.Thread(target=_backup_loop, daemon=True, name="gh_backup_loop")
    t.start()

# Ensure running_processes.json exists at startup
if not os.path.exists(PROCESS_TRACK_FILENAME):
    try:
        with open(PROCESS_TRACK_FILENAME, 'w') as _f:
            json.dump({}, _f)
        logger.info("[STARTUP] Created running_processes.json")
    except Exception as _e:
        logger.error(f"[STARTUP] Could not create running_processes.json: {_e}")

# ══════════════════════════════════════════════════════
# ✓ FILE MANAGER — GitHub Vault System
# ══════════════════════════════════════════════════════

AUTO_DELETE_SECONDS = 30

def get_fm_jail_path(user_id):
    return f"vault/{user_id}"

def fm_is_path_safe(user_id, requested_path):
    jail = get_fm_jail_path(user_id)
    clean = requested_path.replace("../", "").replace("..\\", "").strip("/")
    return clean.startswith(f"vault/{user_id}") or not clean.startswith("vault/")

def fm_schedule_delete(filepath, delay=AUTO_DELETE_SECONDS):
    def _del():
        time.sleep(delay)
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
                logger.info(f"[FM-AUTODEL] Deleted temp: {filepath}")
        except Exception as e:
            logger.error(f"[FM-AUTODEL] Error: {e}")
    threading.Thread(target=_del, daemon=True).start()

def fm_cleanup_temp():
    try:
        for f in os.listdir(TEMP_DIR):
            fp = os.path.join(TEMP_DIR, f)
            try:
                os.remove(fp)
            except:
                pass
        logger.info("[FM-STARTUP] Temp folder cleaned!")
    except Exception as e:
        logger.error(f"[FM-STARTUP] Cleanup error: {e}")

def fm_list_user_files(user_id):
    jail = get_fm_jail_path(user_id)
    all_files = _gh_list_repo_files(prefix=jail + "/")
    return [f.replace(jail + "/", "") for f in all_files]

def fm_upload_file(bot, message):
    user_id = message.from_user.id
    if not message.document:
        bot.send_message(user_id, "❌ Sirf documents support hain")
        return
    filename = message.document.file_name
    filename = os.path.basename(filename).replace("..", "").strip()
    if not filename:
        bot.send_message(user_id, "❌ Invalid filename!")
        return
    msg = bot.send_message(user_id, f"⏳ Uploading `{filename}` to your secure vault...", parse_mode="Markdown")
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded = bot.download_file(file_info.file_path)
        local_path = os.path.join(TEMP_DIR, f"{user_id}_{uuid.uuid4().hex}_{filename}")
        with open(local_path, 'wb') as f:
            f.write(downloaded)
        jail = get_fm_jail_path(user_id)
        repo_path = f"{jail}/{filename}"
        success = _gh_upload_file(local_path, repo_path, f"[FM-UPLOAD] user={user_id} file={filename}")
        try:
            os.remove(local_path)
        except:
            pass
        if success:
            bot.edit_message_text(
                f"✅ *File Saved in Vault!*\n\n"
                f"◈ Name: `{filename}`\n"
                f"⚑ Stored in your private vault\n"
                f"✓ Local copy deleted immediately\n"
                f"📥 Get: `/fget {filename}`",
                user_id, msg.message_id, parse_mode="Markdown"
            )
            logger.info(f"[FM-UPLOAD] user={user_id} file={filename} saved to GitHub")
        else:
            bot.edit_message_text("❌ Upload failed! Try again.", user_id, msg.message_id)
    except Exception as e:
        logger.error(f"[FM-UPLOAD] Error: {e}")
        try:
            bot.edit_message_text(f"❌ Error: {str(e)[:100]}", user_id, msg.message_id)
        except:
            pass

def fm_download_file(bot, message, filename):
    user_id = message.from_user.id
    filename = os.path.basename(filename).replace("..", "").strip()
    jail = get_fm_jail_path(user_id)
    repo_path = f"{jail}/{filename}"
    if not fm_is_path_safe(user_id, repo_path):
        bot.send_message(user_id, "🚫 Access denied!")
        return
    msg = bot.send_message(user_id, f"⏳ Fetching `{filename}` from vault...", parse_mode="Markdown")
    local_path = os.path.join(TEMP_DIR, f"{user_id}_{uuid.uuid4().hex}_{filename}")
    success = _gh_download_file(repo_path, local_path)
    if not success:
        bot.edit_message_text("❌ File not found in your vault!", user_id, msg.message_id)
        return
    try:
        with open(local_path, 'rb') as f:
            bot.send_document(user_id, f, caption=f"◈ `{filename}` — from your vault", parse_mode="Markdown")
    except Exception as e:
        bot.edit_message_text(f"❌ Send error: {str(e)[:100]}", user_id, msg.message_id)
        return
    finally:
        try:
            os.remove(local_path)
        except:
            pass
    bot.edit_message_text(f"✅ Sent! Local copy deleted.", user_id, msg.message_id)

def fm_list_files(bot, message):
    user_id = message.from_user.id
    msg = bot.send_message(user_id, "⏳ Fetching your vault files...")
    files = fm_list_user_files(user_id)
    if not files:
        bot.edit_message_text(
            "〆 𝐕𝐚𝐮𝐥𝐭 𝐄𝐦𝐩𝐭𝐲\n\nUpload a file to get started.",
            user_id, msg.message_id
        )
        return
    file_list = "\n".join([f"◈ `{f}`" for f in files])
    bot.edit_message_text(
        f"〆 𝐕𝐚𝐮𝐥𝐭 𝐅𝐢𝐥𝐞𝐬 ({len(files)} total)\n\n{file_list}\n\n"
        f"📥 Download: `/fget filename`\n"
        f"🗑️ Delete: `/fdel filename`",
        user_id, msg.message_id, parse_mode="Markdown"
    )

def fm_delete_file(bot, message, filename):
    user_id = message.from_user.id
    filename = os.path.basename(filename).replace("..", "").strip()
    jail = get_fm_jail_path(user_id)
    repo_path = f"{jail}/{filename}"
    if not fm_is_path_safe(user_id, repo_path):
        bot.send_message(user_id, "🚫 Access denied!")
        return
    msg = bot.send_message(user_id, f"⏳ Deleting `{filename}`...", parse_mode="Markdown")
    success = _gh_delete_file(repo_path)
    if success:
        bot.edit_message_text(f"🗑️ `{filename}` deleted from vault!", user_id, msg.message_id, parse_mode="Markdown")
    else:
        bot.edit_message_text("❌ Delete failed or file not found.", user_id, msg.message_id)

# ══════════════════════════════════════════════════════
# ✓ FILE INSTALL SYSTEM — Bot ke andar file add karo
# ══════════════════════════════════════════════════════

def install_file_to_bot(bot, message, file_id, filename, file_bytes, user_id):
    """
    File ko user ke bot directory mein install karo.
    .zip files automatically extract hoti hain.
    """
    safe_filename = os.path.basename(filename).replace("..", "").strip()
    if not safe_filename:
        bot.send_message(user_id, "❌ Invalid filename!")
        return

    ext = os.path.splitext(safe_filename)[1].lower()
    user_dir = get_user_directory(user_id)

    # ── ZIP extract ──
    if ext == '.zip':
        try:
            zf = zipfile.ZipFile(io.BytesIO(file_bytes))
            extracted = []
            skipped = []
            for member in zf.namelist():
                member_ext = os.path.splitext(member)[1].lower()
                # Safety: no path traversal
                member_clean = member.replace("../", "").replace("..\\", "").lstrip("/")
                if not member_clean:
                    continue
                dest = os.path.join(user_dir, member_clean)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                if os.path.isdir(dest):
                    continue
                with zf.open(member) as src, open(dest, 'wb') as dst:
                    dst.write(src.read())
                extracted.append(f"◈ `{member_clean}`")
            zf.close()
            file_list = "\n".join(extracted[:20])
            if len(extracted) > 20:
                file_list += f"\n...aur {len(extracted)-20} files"
            bot.send_message(
                user_id,
                f"〆 𝐙𝐢𝐩 𝐄𝐱𝐭𝐫𝐚𝐜𝐭𝐞𝐝 ✓\n\n"
                f"⌬ Total: *{len(extracted)} files* installed\n"
                f"{file_list}\n\n"
                f"⚑ Run karo: `python filename.py`",
                parse_mode="Markdown"
            )
        except zipfile.BadZipFile:
            bot.send_message(user_id, "❌ Invalid ZIP file!")
        except Exception as e:
            bot.send_message(user_id, f"❌ ZIP extract error: {str(e)[:100]}")
        return

    # ── TAR/GZ extract ──
    if ext in ('.tar', '.gz', '.tgz'):
        try:
            import tarfile
            tf = tarfile.open(fileobj=io.BytesIO(file_bytes))
            extracted = []
            for member in tf.getmembers():
                if member.isfile():
                    member_clean = member.name.replace("../", "").replace("..\\", "").lstrip("/")
                    dest = os.path.join(user_dir, member_clean)
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with tf.extractfile(member) as src, open(dest, 'wb') as dst:
                        dst.write(src.read())
                    extracted.append(f"◈ `{member_clean}`")
            tf.close()
            file_list = "\n".join(extracted[:20])
            bot.send_message(
                user_id,
                f"〆 𝐓𝐚𝐫 𝐄𝐱𝐭𝐫𝐚𝐜𝐭𝐞𝐝 ✓\n\n"
                f"⌬ Total: *{len(extracted)} files* installed\n"
                f"📁 {file_list}",
                parse_mode="Markdown"
            )
        except Exception as e:
            bot.send_message(user_id, f"❌ TAR extract error: {str(e)[:100]}")
        return

    # ── Regular file install ──
    dest_path = os.path.join(user_dir, safe_filename)
    try:
        with open(dest_path, 'wb') as f:
            f.write(file_bytes)

        file_size = len(file_bytes)
        size_str = f"{file_size/1024:.1f} KB" if file_size > 1024 else f"{file_size} B"

        # Auto-run suggestion
        run_hint = ""
        if ext == '.py':
            run_hint = f"\n⚑ Run: `python3 {safe_filename}`"
        elif ext == '.js':
            run_hint = f"\n⚑ Run: `node {safe_filename}`"
        elif ext == '.sh':
            run_hint = f"\n⚑ Run: `bash {safe_filename}`"
            # Make executable
            os.chmod(dest_path, 0o755)

        bot.send_message(
            user_id,
            f"〆 𝐅𝐢𝐥𝐞 𝐈𝐧𝐬𝐭𝐚𝐥𝐥𝐞𝐝 ✓\n\n"
            f"◈ Name : `{safe_filename}`\n"
            f"⌬ Size : `{size_str}`\n"
            f"📁 Path : `{dest_path}`{run_hint}\n\n"
            f"✓ Edit: `/nano {safe_filename}`\n"
            f"✓ List: `📁 my files`",
            parse_mode="Markdown"
        )
        logger.info(f"[FILE-INSTALL] user={user_id} installed={safe_filename} size={file_size}")
    except Exception as e:
        bot.send_message(user_id, f"❌ Install error: {str(e)[:100]}")
        logger.error(f"[FILE-INSTALL] Error: {e}")

# ══════════════════════════════════════════════════════
# ✓ GROQ AI ASSISTANT
# ══════════════════════════════════════════════════════

AI_SYSTEM_PROMPT = """You are Tharmux AI Assistant — an expert helper for the Tharmux Bot Pro admin panel.
You help admins with:
- Linux commands and shell scripting
- Bot configuration and troubleshooting
- Server management (CPU, memory, disk)
- Python/Telegram bot development
- GitHub backup system questions
- File manager vault usage
- Security best practices

Be concise, helpful, and give practical examples. Respond in the same language the user uses (Hindi/English mix is fine).
"""

def ai_ask_groq(user_id, user_message):
    if not GROQ_API_KEY:
        return "❌ GROQ_API_KEY set nahi hai! Environment variable mein add karo."
    if user_id not in ai_histories:
        ai_histories[user_id] = []
    ai_histories[user_id].append({"role": "user", "content": user_message})
    if len(ai_histories[user_id]) > 10:
        ai_histories[user_id] = ai_histories[user_id][-10:]
    messages = [{"role": "system", "content": AI_SYSTEM_PROMPT}] + ai_histories[user_id]
    try:
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": GROQ_MODEL,
            "messages": messages,
            "max_tokens": 1024,
            "temperature": 0.7
        }
        r = _gh_requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
        if r.status_code == 200:
            reply = r.json()["choices"][0]["message"]["content"]
            ai_histories[user_id].append({"role": "assistant", "content": reply})
            return reply
        else:
            logger.error(f"[AI] Groq error {r.status_code}: {r.text[:200]}")
            return f"❌ AI Error: {r.status_code} — {r.text[:100]}"
    except Exception as e:
        logger.error(f"[AI] Exception: {e}")
        return f"❌ AI Exception: {str(e)[:100]}"

def ai_clear_history(user_id):
    ai_histories.pop(user_id, None)

# ══════════════════════════════════════════════════════
# ✓ PROCESS TRACKER
# ══════════════════════════════════════════════════════

PROCESS_TRACK_FILE = os.path.join(BASE_DIR, PROCESS_TRACK_FILENAME)

def _load_tracked_processes():
    try:
        if os.path.exists(PROCESS_TRACK_FILE):
            with open(PROCESS_TRACK_FILE, 'r') as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"[PROC-TRACK] Load error: {e}")
    return {}

def _save_tracked_processes(data):
    try:
        with open(PROCESS_TRACK_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        if GITHUB_TOKEN and GITHUB_REPO:
            threading.Thread(
                target=_gh_upload_file,
                args=(PROCESS_TRACK_FILENAME, PROCESS_TRACK_FILENAME,
                      f"[PROC-TRACK] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"),
                daemon=True
            ).start()
    except Exception as e:
        logger.error(f"[PROC-TRACK] Save error: {e}")

def register_process(user_id, chat_id, command, label=None):
    data = _load_tracked_processes()
    uid = str(user_id)
    if uid not in data:
        data[uid] = []
    existing_cmds = [p['command'] for p in data[uid]]
    if command not in existing_cmds:
        data[uid].append({
            'command': command,
            'chat_id': str(chat_id),
            'label': label or command[:40],
            'started_at': datetime.now().isoformat(),
            'auto_resume': True
        })
        _save_tracked_processes(data)

def unregister_process(user_id, command):
    data = _load_tracked_processes()
    uid = str(user_id)
    if uid in data:
        before = len(data[uid])
        data[uid] = [p for p in data[uid] if p['command'] != command]
        if len(data[uid]) != before:
            _save_tracked_processes(data)
        if not data[uid]:
            del data[uid]
            _save_tracked_processes(data)

def resume_all_processes():
    data = _load_tracked_processes()
    if not data:
        return
    total = sum(len(v) for v in data.values())
    logger.info(f"[PROC-RESUME] {total} processes resume kar raha hun...")
    for uid, proc_list in data.items():
        for proc in proc_list:
            if not proc.get('auto_resume', True):
                continue
            cmd     = proc['command']
            chat_id = int(proc['chat_id'])
            label   = proc.get('label', cmd[:30])
            user_id = int(uid)
            try:
                bot.send_message(chat_id,
                    f"〆 𝐁𝐨𝐭 𝐑𝐞𝐬𝐭𝐚𝐫𝐭 𝐃𝐞𝐭𝐞𝐜𝐭𝐞𝐝 ⌬\n\n▶️ Auto-resume:\n`{label}`\n\n⏳ Starting...",
                    parse_mode="Markdown")
            except Exception as e:
                logger.error(f"[PROC-RESUME] Notify failed for {uid}: {e}")
            time.sleep(2)
            try:
                if ("python" in cmd and "bot.py" in cmd) or ("python3" in cmd and "bot.py" in cmd):
                    run_bot_py_with_monitor(cmd, user_id, chat_id)
                else:
                    session_id = generate_session_id()
                    run_cmd(cmd, user_id, chat_id, session_id)
            except Exception as e:
                logger.error(f"[PROC-RESUME] Failed: {uid} {e}")
            time.sleep(1)

print("⌬ Configuration loaded:")
print(f"   PORT: {PORT}")
print(f"   BOT_TOKEN present: {'Yes' if BOT_TOKEN != 'BOT_TOKEN' else 'No'}")
print(f"   MAIN_ADMIN_ID: {MAIN_ADMIN_ID}")
print(f"   GROQ_AI: {'Enabled' if GROQ_API_KEY else 'Disabled (set GROQ_API_KEY)'}")

# ══════════════════════════════════════════
# ⌬ INITIALIZE BOT
# ══════════════════════════════════════════
bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

# ══════════════════════════════════════════
# ⌬ DATA STRUCTURES
# ══════════════════════════════════════════
edit_sessions    = {}
processes        = {}
input_wait       = {}
active_sessions  = {}
admins           = set()
user_stats       = {}
system_alerts    = []
MAX_ALERTS       = 50
authorized_users = set()
ai_mode_users    = set()

# Pending file uploads — file_id -> (filename, action)
# action: 'vault' or 'install'
_pending_files = {}

# Pending admin actions — user_id -> action string
# e.g. 'add_admin', 'remove_admin', 'authorize_user', 'deauthorize_user'
_pending_actions = {}

# Upload mode — user_ids waiting to send a file via /upload
_upload_pending = set()

# ══════════════════════════════════════════
# ⌬ HELPER FUNCTIONS
# ══════════════════════════════════════════
def get_user_directory(user_id):
    user_dir = os.path.join(USER_DATA_DIR, str(user_id))
    os.makedirs(user_dir, exist_ok=True)
    return user_dir

def is_admin(user_id):
    return str(user_id) == str(MAIN_ADMIN_ID) or user_id in admins

def is_authorized(user_id):
    return is_admin(user_id)

def sanitize_path(user_id, path):
    user_dir = get_user_directory(user_id)
    if not os.path.isabs(path):
        clean_path = os.path.join(user_dir, path)
    else:
        clean_path = path
    clean_path = os.path.normpath(clean_path)
    if not clean_path.startswith(os.path.abspath(user_dir)):
        return None
    return clean_path

def get_user_dict(user_id, dict_obj):
    if user_id not in dict_obj:
        dict_obj[user_id] = {}
    return dict_obj[user_id]

def generate_session_id():
    return str(uuid.uuid4())

def get_system_stats():
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_bars = int(cpu_percent / 10)
        cpu_bar = "▒" * cpu_bars + "░" * (10 - cpu_bars)
        memory = psutil.virtual_memory()
        mem_percent = memory.percent
        mem_bars = int(mem_percent / 10)
        mem_bar = "▒" * mem_bars + "░" * (10 - mem_bars)
        disk = psutil.disk_usage('/')
        disk_percent = disk.percent
        disk_bars = int(disk_percent / 10)
        disk_bar = "▒" * disk_bars + "░" * (10 - disk_bars)
        boot_time = datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.now() - boot_time
        uptime_str = str(uptime).split('.')[0]
        processes_count = len(psutil.pids())
        return {
            'cpu': cpu_percent, 'cpu_bar': cpu_bar,
            'memory': mem_percent, 'memory_bar': mem_bar,
            'disk': disk_percent, 'disk_bar': disk_bar,
            'uptime': uptime_str, 'processes': processes_count,
            'boot_time': boot_time.strftime("%Y-%m-%d %H:%M:%S")
        }
    except Exception as e:
        logger.error(f"Error getting system stats: {e}")
        return {'cpu': 0, 'cpu_bar': "░"*10, 'memory': 0, 'memory_bar': "░"*10,
                'disk': 0, 'disk_bar': "░"*10, 'uptime': "N/A", 'processes': 0, 'boot_time': "N/A"}

def add_system_alert(alert_type, message):
    system_alerts.append({'type': alert_type, 'message': message, 'time': datetime.now().strftime("%H:%M:%S")})
    if len(system_alerts) > MAX_ALERTS:
        system_alerts.pop(0)

def load_data():
    global admins, user_stats, authorized_users
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, 'r') as f:
                data = json.load(f)
                admins = set(data.get('admins', []))
                user_stats = data.get('user_stats', {})
                authorized_users = set(data.get('authorized_users', []))
        admins.add(MAIN_ADMIN_ID)
        logger.info(f"Data loaded. Admins: {len(admins)}")
    except Exception as e:
        logger.error(f"Load data failed: {e}")
        admins = {MAIN_ADMIN_ID}
        user_stats = {}
        authorized_users = set()

def save_data():
    try:
        data = {'admins': list(admins), 'user_stats': user_stats, 'authorized_users': list(authorized_users)}
        with open(DATA_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        # Ensure running_processes.json exists
        if not os.path.exists(PROCESS_TRACK_FILENAME):
            with open(PROCESS_TRACK_FILENAME, 'w') as f:
                json.dump({}, f)
        # Turant bot_data.json GitHub pe upload karo (separate thread)
        if GITHUB_TOKEN and GITHUB_REPO:
            def _upload_data():
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                _gh_upload_file(DATA_FILE, DATA_FILE, f"[DATA-SAVE] admins/users | {ts}")
            threading.Thread(target=_upload_data, daemon=True, name="data_upload").start()
    except Exception as e:
        logger.error(f"Save data failed: {e}")

def update_user_stats(user_id, username):
    user_id_str = str(user_id)
    if user_id_str not in user_stats:
        user_stats[user_id_str] = {'commands': 0, 'first_seen': datetime.now().isoformat(), 'username': username, 'user_id': user_id}
    user_stats[user_id_str]['commands'] += 1
    user_stats[user_id_str]['last_seen'] = datetime.now().isoformat()
    user_stats[user_id_str]['username'] = username
    save_data()

def run_cmd(cmd, user_id, chat_id, session_id):
    def task():
        # ── GitHub Auto-Delete on rm command ──
        import re as _re
        rm_match = _re.match(r'rm\s+(-rf?\s+|-f\s+|-r\s+)?(.+)', cmd.strip())
        if rm_match:
            targets = rm_match.group(2).strip().split()
            user_dir = get_user_directory(user_id)
            for target in targets:
                target_clean = target.strip("'\"")
                if not os.path.isabs(target_clean):
                    local_full = os.path.join(user_dir, target_clean)
                else:
                    local_full = target_clean
                try:
                    repo_rel = os.path.relpath(local_full, BASE_DIR).replace("\\", "/")
                except:
                    repo_rel = target_clean
                if GITHUB_TOKEN and GITHUB_REPO:
                    threading.Thread(
                        target=_gh_delete_file,
                        args=(repo_rel,),
                        daemon=True
                    ).start()
                    logger.info(f"[RM-GH] Deleting from GitHub: {repo_rel}")
        try:
            proc_dict = get_user_dict(user_id, processes)
            sess_dict = get_user_dict(user_id, active_sessions)
            input_dict = get_user_dict(user_id, input_wait)
            user_dir = get_user_directory(user_id)
            pid, fd = pty.fork()
            if pid == 0:
                os.chdir(user_dir)
                os.execvp("bash", ["bash", "-c", cmd])
            else:
                start_time = datetime.now().strftime("%H:%M:%S")
                proc_dict[session_id] = (pid, fd, start_time, cmd)
                sess_dict[session_id] = time.time()
                try:
                    while True:
                        rlist, _, _ = select.select([fd], [], [], 0.1)
                        if fd in rlist:
                            try:
                                out = os.read(fd, 1024).decode(errors="ignore")
                            except OSError:
                                break
                            if out:
                                for i in range(0, len(out), 3500):
                                    chunk = out[i:i+3500]
                                    try:
                                        bot.send_message(chat_id, f"```\n{chunk}\n```", parse_mode="Markdown")
                                    except Exception as e:
                                        logger.error(f"Error sending: {e}")
                            if out.strip().endswith(":"):
                                input_dict[session_id] = fd
                        try:
                            os.kill(pid, 0)
                        except OSError:
                            break
                        time.sleep(0.1)
                except Exception as e:
                    logger.error(f"Error in command execution: {e}")
                finally:
                    if session_id in proc_dict: del proc_dict[session_id]
                    if session_id in input_dict: del input_dict[session_id]
                    if session_id in sess_dict: del sess_dict[session_id]
                    try:
                        os.close(fd)
                    except:
                        pass
        except Exception as e:
            logger.error(f"Fatal error in run_cmd: {e}")
            try:
                bot.send_message(chat_id, f"❌ Error: {str(e)[:200]}")
            except:
                pass
    threading.Thread(target=task, daemon=True).start()

# ══════════════════════════════════════════
# ⌬ KEYBOARDS
# ══════════════════════════════════════════
def main_menu_keyboard(is_admin_user=False):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    buttons = [
        "⌬ ls -la", "◈ pwd",
        "💿 df -h", "📊 system stats",
        "📝 nano", "🛑 stop",
        "🗑️ clear", "📁 my files",
        "ℹ️ my info", "📜 ps aux | head -20",
        "🌐 ifconfig", "🔄 ping 8.8.8.8 -c 4",
        "🤖 AI Chat", "📦 vault files"
    ]
    if is_admin_user:
        buttons.extend(["👑 admin panel", "📈 performance"])
    markup.add(*buttons)
    return markup

def admin_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⌬ System Status", callback_data="status"),
        types.InlineKeyboardButton("🛑 Stop All", callback_data="stop_all"),
        types.InlineKeyboardButton("◈ Admin List", callback_data="admin_list"),
        types.InlineKeyboardButton("➕ Add Admin", callback_data="add_admin"),
        types.InlineKeyboardButton("➖ Remove Admin", callback_data="remove_admin"),
        types.InlineKeyboardButton("📁 Browse Files", callback_data="list_files"),
        types.InlineKeyboardButton("🗑️ Clean Logs", callback_data="clean_logs"),
        types.InlineKeyboardButton("📊 User Stats", callback_data="user_stats"),
        types.InlineKeyboardButton("⚑ Alerts", callback_data="system_alerts"),
        types.InlineKeyboardButton("📈 Performance", callback_data="performance"),
        types.InlineKeyboardButton("✓ Auth User", callback_data="authorize_user"),
        types.InlineKeyboardButton("🚫 Deauth User", callback_data="deauthorize_user")
    )
    return markup

# ══════════════════════════════════════════
# ⌬ AUTO RESTART
# ══════════════════════════════════════════
def run_bot_py_with_monitor(cmd, user_id, chat_id):
    def task():
        while True:
            try:
                proc_dict = get_user_dict(user_id, processes)
                sess_dict = get_user_dict(user_id, active_sessions)
                input_dict = get_user_dict(user_id, input_wait)
                user_dir = get_user_directory(user_id)
                pid, fd = pty.fork()
                if pid == 0:
                    os.chdir(user_dir)
                    os.execvp("bash", ["bash", "-c", cmd])
                else:
                    session_id = generate_session_id()
                    start_time = datetime.now()
                    proc_dict[session_id] = (pid, fd, start_time, cmd)
                    sess_dict[session_id] = time.time()
                    auto_restart = False
                    thirty_min_msg_sent = False
                    try:
                        while True:
                            current_time = datetime.now()
                            if not auto_restart:
                                elapsed = current_time - start_time
                                if elapsed.total_seconds() >= 1800 and not thirty_min_msg_sent:
                                    auto_restart = True
                                    thirty_min_msg_sent = True
                                    bot.send_message(chat_id, "✅ *30 min complete!*\n🔄 Auto restart ENABLED!", parse_mode="Markdown")
                            rlist, _, _ = select.select([fd], [], [], 0.1)
                            if fd in rlist:
                                try:
                                    out = os.read(fd, 1024).decode(errors="ignore")
                                except OSError:
                                    break
                                if out:
                                    for i in range(0, len(out), 3500):
                                        chunk = out[i:i+3500]
                                        try:
                                            bot.send_message(chat_id, f"```\n{chunk}\n```", parse_mode="Markdown")
                                        except:
                                            pass
                            try:
                                os.kill(pid, 0)
                            except OSError:
                                if auto_restart:
                                    bot.send_message(chat_id, "⚠️ *Crashed!*\n🔄 Restarting in 3s...", parse_mode="Markdown")
                                    break
                                else:
                                    bot.send_message(chat_id, "❌ *Crashed!* (30 min nahi hua — auto restart off)", parse_mode="Markdown")
                                    return
                            time.sleep(0.1)
                    except Exception as e:
                        logger.error(f"Error in monitor: {e}")
                    finally:
                        if session_id in proc_dict: del proc_dict[session_id]
                        if session_id in input_dict: del input_dict[session_id]
                        if session_id in sess_dict: del sess_dict[session_id]
                        try:
                            os.close(fd)
                        except:
                            pass
                    if auto_restart:
                        time.sleep(3)
                    else:
                        return
            except Exception as e:
                logger.error(f"Fatal in monitor: {e}")
                time.sleep(3)
    threading.Thread(target=task, daemon=True).start()

# ══════════════════════════════════════════════════════
# ✓ MESSAGE HANDLERS
# ══════════════════════════════════════════════════════

@bot.message_handler(commands=["start"])
def start(m):
    cid = m.chat.id
    username = m.from_user.username or "Unknown"
    first_name = m.from_user.first_name or "User"
    if not is_admin(cid):
        bot.send_message(cid,
            "╭━━━━━━━━━━━━━━━━━━◈\n"
            "│  〆 𝐀𝐜𝐜𝐞𝐬𝐬 𝐃𝐞𝐧𝐢𝐞𝐝  ⚑\n"
            "╰━━━━━━━━━━━━━━━━━━◈\n\n"
            "🔒 Sirf admins use kar sakte hain.\n"
            "👤 DM owner: @ROCKY_BHAI787"
        )
        return
    authorized_users.add(cid)
    update_user_stats(cid, username)
    stats = get_system_stats()
    ai_status = "✅ Enabled" if GROQ_API_KEY else "❌ Set GROQ_API_KEY"
    welcome_msg = (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━◈\n"
        "│  〆 𝐓𝐇𝐀𝐑𝐌𝐔𝐗 𝐁𝐎𝐓 𝐏𝐑𝐎  ⌬  v7\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━◈\n\n"
        f"✓ Welcome, *{first_name}!*\n\n"
        "⌬ ━━━ 𝐒𝐲𝐬𝐭𝐞𝐦 𝐒𝐭𝐚𝐭𝐮𝐬 ━━━ ⌬\n\n"
        f"🖥️  CPU    : `{stats['cpu_bar']}`  {stats['cpu']:.1f}%\n"
        f"💾  Memory : `{stats['memory_bar']}`  {stats['memory']:.1f}%\n"
        f"💿  Disk   : `{stats['disk_bar']}`  {stats['disk']:.1f}%\n\n"
        f"◈ AI Assistant : {ai_status}\n"
        f"◈ File Vault   : {'✅ Ready' if GITHUB_TOKEN else '❌ Set GITHUB_TOKEN'}\n\n"
        "⌬ ━━━ 𝐍𝐞𝐰 𝐢𝐧 𝐯𝟕 ━━━ ⌬\n\n"
        "⚑ File Install — .py/.js/.zip directly bot mein!\n"
        "⚑ `/finstall` — File install command\n"
        "⚑ Upload any file → choose Install or Vault\n\n"
        "◈ /ai — AI Assistant\n"
        "◈ /flist — Vault files\n"
        "◈ /nano — Browser IDE\n"
        "◈ /myid — Apna User ID\n"
        "◈ /help — All commands\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━◈"
    )
    bot.send_message(cid, welcome_msg, parse_mode="Markdown", reply_markup=main_menu_keyboard(True))

@bot.message_handler(commands=["backup"])
def cmd_backup(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Sirf admins backup le sakte hain!")
        return
    if not GITHUB_TOKEN or not GITHUB_REPO:
        bot.send_message(cid,
            "❌ *GitHub backup setup nahi hai!*\n\n"
            "◈ `GITHUB_TOKEN` env variable set karo\n"
            "◈ `GITHUB_REPO` env variable set karo (format: `username/repo`)",
            parse_mode="Markdown")
        return
    msg = bot.send_message(cid, "⏳ *GitHub backup chal raha hai...*", parse_mode="Markdown")
    ok = backup_all_to_github()
    if ok:
        bot.edit_message_text(
            f"〆 𝐁𝐚𝐜𝐤𝐮𝐩 𝐒𝐮𝐜𝐜𝐞𝐬𝐬𝐟𝐮𝐥 ✓\n\n"
            f"⌬ Repo: `{GITHUB_REPO}`\n"
            f"◈ Branch: `{GITHUB_BRANCH}`\n"
            f"⚑ Time: `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
            cid, msg.message_id, parse_mode="Markdown"
        )
    else:
        bot.edit_message_text(
            "⚠️ *Backup partially failed!*\n\n"
            "◈ Logs check karo ya GITHUB_TOKEN verify karo.",
            cid, msg.message_id, parse_mode="Markdown"
        )

@bot.message_handler(commands=["restore"])
def cmd_restore(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Sirf admins restore kar sakte hain!")
        return
    if not GITHUB_TOKEN or not GITHUB_REPO:
        bot.send_message(cid,
            "❌ *GitHub backup setup nahi hai!*\n\n"
            "◈ `GITHUB_TOKEN` env variable set karo\n"
            "◈ `GITHUB_REPO` env variable set karo (format: `username/repo`)",
            parse_mode="Markdown")
        return
    msg = bot.send_message(cid, "⏳ *GitHub se restore ho raha hai...*", parse_mode="Markdown")
    ok = restore_all_from_github()
    load_data()
    if ok:
        bot.edit_message_text(
            f"〆 𝐑𝐞𝐬𝐭𝐨𝐫𝐞 𝐒𝐮𝐜𝐜𝐞𝐬𝐬𝐟𝐮𝐥 ✓\n\n"
            f"⌬ Repo: `{GITHUB_REPO}`\n"
            f"◈ Branch: `{GITHUB_BRANCH}`\n"
            f"⚑ Time: `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`\n\n"
            f"✓ Data loaded!",
            cid, msg.message_id, parse_mode="Markdown"
        )
    else:
        bot.edit_message_text(
            "⚠️ *Kuch restore nahi hua.*\n\n"
            "◈ GitHub repo mein data hai?\n"
            "◈ GITHUB_TOKEN valid hai?",
            cid, msg.message_id, parse_mode="Markdown"
        )

# ══════════════════════════════════════════
# ✓ AI COMMANDS
# ══════════════════════════════════════════

@bot.message_handler(commands=["ai"])
def ai_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    parts = m.text.strip().split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(cid,
            "〆 𝐓𝐡𝐚𝐫𝐦𝐮𝐱 𝐀𝐈 𝐀𝐬𝐬𝐢𝐬𝐭𝐚𝐧𝐭 🤖\n\n"
            "◈ Usage: `/ai <your question>`\n"
            "◈ Example: `/ai how to check disk space?`\n\n"
            "⌬ Or press *🤖 AI Chat* button.\n"
            "⚑ Use `/aiclear` to reset history.",
            parse_mode="Markdown")
        return
    question = parts[1].strip()
    msg = bot.send_message(cid, "🤖 *AI soch raha hai...*", parse_mode="Markdown")
    reply = ai_ask_groq(cid, question)
    if len(reply) > 4000:
        reply = reply[:3990] + "\n...(truncated)"
    try:
        bot.edit_message_text(f"〆 𝐀𝐈 𝐑𝐞𝐩𝐥𝐲 ⌬\n\n{reply}", cid, msg.message_id, parse_mode="Markdown")
    except:
        bot.edit_message_text(f"AI Reply:\n\n{reply}", cid, msg.message_id)

@bot.message_handler(commands=["aiclear"])
def ai_clear_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        return
    ai_clear_history(cid)
    ai_mode_users.discard(cid)
    bot.send_message(cid, "✓ AI conversation history cleared!")

# ══════════════════════════════════════════
# ✓ FILE MANAGER COMMANDS
# ══════════════════════════════════════════

@bot.message_handler(commands=["flist"])
def flist_cmd(m):
    if not is_admin(m.chat.id):
        bot.send_message(m.chat.id, "🚫 Access denied!")
        return
    fm_list_files(bot, m)

@bot.message_handler(commands=["fget"])
def fget_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    parts = m.text.strip().split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(cid, "◈ Usage: `/fget filename`", parse_mode="Markdown")
        return
    fm_download_file(bot, m, parts[1].strip())

@bot.message_handler(commands=["fdel"])
def fdel_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    parts = m.text.strip().split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(cid, "◈ Usage: `/fdel filename`", parse_mode="Markdown")
        return
    fm_delete_file(bot, m, parts[1].strip())

@bot.message_handler(commands=["finstall"])
def finstall_help_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    bot.send_message(cid,
        "〆 𝐅𝐢𝐥𝐞 𝐈𝐧𝐬𝐭𝐚𝐥𝐥 𝐆𝐮𝐢𝐝𝐞 ⌬\n\n"
        "◈ Koi bhi file bhejo — bot automatically option dega:\n\n"
        "⚑ *Install to Bot* — file tumhare bot directory mein add ho jati hai\n"
        "⚑ *Save to Vault* — file GitHub vault mein secure save hoti hai\n\n"
        "✓ Supported for Install:\n"
        "`.py` `.js` `.ts` `.sh` `.json` `.env`\n"
        "`.yaml` `.txt` `.md` `.html` `.css`\n"
        "`.zip` (auto-extract!) `.tar` `.gz`\n\n"
        "⌬ Installed files ka path:\n"
        f"`user_data/<your_id>/filename`\n\n"
        "◈ Run karo: `python3 filename.py`\n"
        "◈ Edit karo: `/nano filename`",
        parse_mode="Markdown"
    )

def _get_file_info_from_message(m):
    if m.document:
        return m.document.file_id, m.document.file_name or "file", m.document.file_size or 0
    elif m.photo:
        ph = m.photo[-1]
        return ph.file_id, f"photo_{ph.file_unique_id}.jpg", ph.file_size or 0
    elif m.video:
        v = m.video
        fname = v.file_name if v.file_name else f"video_{v.file_unique_id}.mp4"
        return v.file_id, fname, v.file_size or 0
    elif m.audio:
        a = m.audio
        fname = a.file_name if a.file_name else f"audio_{a.file_unique_id}.mp3"
        return a.file_id, fname, a.file_size or 0
    elif m.voice:
        vo = m.voice
        return vo.file_id, f"voice_{vo.file_unique_id}.ogg", vo.file_size or 0
    elif m.video_note:
        vn = m.video_note
        return vn.file_id, f"videonote_{vn.file_unique_id}.mp4", vn.file_size or 0
    elif m.animation:
        an = m.animation
        fname = an.file_name if an.file_name else f"animation_{an.file_unique_id}.gif"
        return an.file_id, fname, an.file_size or 0
    elif m.sticker:
        st = m.sticker
        ext = ".webm" if st.is_video else ".tgs" if st.is_animated else ".webp"
        return st.file_id, f"sticker_{st.file_unique_id}{ext}", st.file_size or 0
    return None, None, None

@bot.message_handler(commands=["upload"])
def upload_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    _upload_pending.add(cid)
    bot.send_message(cid,
        "〆 𝐅𝐢𝐥𝐞 𝐔𝐩𝐥𝐨𝐚𝐝 𝐌𝐨𝐝𝐞 ✓\n\n"
        "📤 Ab apni file bhejo!\n\n"
        "◈ Supported: `.py` `.js` `.sh` `.zip` `.txt` `.json` aur sab\n"
        "◈ File directly `user_data` mein save hogi\n"
        "◈ Run karo: `python3 filename.py`\n"
        "◈ /cancel — Cancel karo",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=["urlget"])
def urlget_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    parts = m.text.strip().split(maxsplit=2)
    if len(parts) < 2:
        bot.send_message(cid,
            "〆 𝐔𝐑𝐋 𝐃𝐨𝐰𝐧𝐥𝐨𝐚𝐝𝐞𝐫 ⌬\n\n"
            "◈ Usage:\n"
            "`/urlget https://example.com/bot.py`\n"
            "`/urlget https://example.com/bot.py myname.py`\n\n"
            "⚑ GitHub raw links bhi kaam karte hain!",
            parse_mode="Markdown"
        )
        return
    url = parts[1].strip()
    if len(parts) >= 3:
        filename = os.path.basename(parts[2].strip())
    else:
        filename = os.path.basename(url.split("?")[0])
    if not filename or "." not in filename:
        filename = f"downloaded_{uuid.uuid4().hex[:6]}.py"
    filename = filename.replace("..", "").strip()
    user_dir = get_user_directory(cid)
    save_path = os.path.join(user_dir, filename)
    msg = bot.send_message(cid,
        f"⏳ *Downloading...*\n\n"
        f"◈ URL : `{url[:60]}{'...' if len(url)>60 else ''}`\n"
        f"◈ File: `{filename}`",
        parse_mode="Markdown"
    )
    def download_task():
        try:
            req = _urllib_req.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with _urllib_req.urlopen(req, timeout=30) as resp:
                content = resp.read()
            if len(content) > 20 * 1024 * 1024:
                bot.edit_message_text("❌ *File bahut badi hai!*\n◈ Max 20MB allowed.", cid, msg.message_id, parse_mode="Markdown")
                return
            os.makedirs(user_dir, exist_ok=True)
            with open(save_path, 'wb') as f:
                f.write(content)
            size_str = f"{len(content)/1024:.1f} KB" if len(content) > 1024 else f"{len(content)} B"
            ext = os.path.splitext(filename)[1].lower()
            run_hint = f"\n⚑ Run: `python3 {filename}`" if ext == '.py' else \
                       f"\n⚑ Run: `node {filename}`" if ext == '.js' else \
                       f"\n⚑ Run: `bash {filename}`" if ext == '.sh' else ""
            bot.edit_message_text(
                f"〆 𝐅𝐢𝐥𝐞 𝐃𝐨𝐰𝐧𝐥𝐨𝐚𝐝𝐞𝐝 ✓\n\n"
                f"◈ File : `{filename}`\n"
                f"◈ Size : `{size_str}`\n"
                f"◈ Path : `user_data/{cid}/{filename}`\n\n"
                f"✅ *Saved!*{run_hint}",
                cid, msg.message_id, parse_mode="Markdown"
            )
        except _urllib_req.HTTPError as e:
            bot.edit_message_text(f"❌ *HTTP Error {e.code}!*\n◈ URL check karo.", cid, msg.message_id, parse_mode="Markdown")
        except Exception as e:
            bot.edit_message_text(f"❌ *Download Failed!*\n\n◈ `{str(e)[:150]}`", cid, msg.message_id, parse_mode="Markdown")
    threading.Thread(target=download_task, daemon=True).start()

@bot.message_handler(commands=["filemanager"])
def filemanager_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    sid = str(uuid.uuid4())
    edit_sessions[sid] = {"user_id": cid, "type": "filemanager", "timestamp": time.time()}
    BASE_URL = PUBLIC_URL or os.environ.get("BASE_URL", f"http://localhost:{PORT}")
    bot.send_message(cid,
        f"〆 𝐅𝐢𝐥𝐞 𝐌𝐚𝐧𝐚𝐠𝐞𝐫 ✓\n\n"
        f"◈ Browser mein kholo:\n"
        f"`{BASE_URL}/fm/{sid}`\n\n"
        f"⚑ Yahan se kar sako:\n"
        f"• File upload karo (Telegram ya website se)\n"
        f"• URL se file download karo\n"
        f"• Naya file banao (code editor)\n"
        f"• Files list + run karo\n\n"
        f"⏰ Session: 1 hour valid",
        parse_mode="Markdown"
    )

@bot.message_handler(content_types=['document', 'photo', 'video', 'audio', 'voice', 'video_note', 'animation', 'sticker'])
def handle_document(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return

    file_id, filename, filesize = _get_file_info_from_message(m)
    if not file_id:
        bot.send_message(cid, "❌ File type support nahi hai!")
        return

    filename = os.path.basename(filename or "file").strip() or "file"
    ext = os.path.splitext(filename)[1].lower()

    # ── /upload mode — directly user_data mein install ──
    if cid in _upload_pending:
        _upload_pending.discard(cid)
        user_dir = get_user_directory(cid)
        save_path = os.path.join(user_dir, filename)
        msg = bot.send_message(cid, f"⏳ *Installing* `{filename}`...", parse_mode="Markdown")
        try:
            file_info = bot.get_file(file_id)
            downloaded = bot.download_file(file_info.file_path)
            os.makedirs(user_dir, exist_ok=True)
            if ext == '.zip':
                with zipfile.ZipFile(io.BytesIO(downloaded)) as zf:
                    zf.extractall(user_dir)
                bot.edit_message_text(
                    f"〆 𝐙𝐈𝐏 𝐄𝐱𝐭𝐫𝐚𝐜𝐭𝐞𝐝 ✓\n\n"
                    f"◈ File : `{filename}`\n"
                    f"◈ Path : `user_data/{cid}/`\n\n"
                    f"✅ *Extracted!*\n⚑ `ls user_data/{cid}/`",
                    cid, msg.message_id, parse_mode="Markdown"
                )
            else:
                with open(save_path, 'wb') as f:
                    f.write(downloaded)
                size_str = f"{len(downloaded)/1024:.1f} KB" if len(downloaded) > 1024 else f"{len(downloaded)} B"
                run_hint = f"\n⚑ Run: `python3 {filename}`" if ext == '.py' else \
                           f"\n⚑ Run: `node {filename}`" if ext == '.js' else \
                           f"\n⚑ Run: `bash {filename}`" if ext == '.sh' else ""
                bot.edit_message_text(
                    f"〆 𝐅𝐢𝐥𝐞 𝐈𝐧𝐬𝐭𝐚𝐥𝐥𝐞𝐝 ✓\n\n"
                    f"◈ File : `{filename}`\n"
                    f"◈ Size : `{size_str}`\n"
                    f"◈ Path : `user_data/{cid}/{filename}`\n\n"
                    f"✅ *Saved!*{run_hint}",
                    cid, msg.message_id, parse_mode="Markdown"
                )
            logger.info(f"[UPLOAD] user={cid} file={filename} installed")
        except Exception as e:
            bot.edit_message_text(f"❌ Error: `{str(e)[:150]}`", cid, msg.message_id, parse_mode="Markdown")
        return

    # ── Normal mode — Install/Vault choice dikhao ──
    can_install = ext in INSTALLABLE_EXTENSIONS
    _pending_files[file_id] = filename
    size_str = f"{filesize/1024:.1f} KB" if filesize > 1024 else f"{filesize} B"
    if m.photo: icon = "🖼️ Photo"
    elif m.video: icon = "🎬 Video"
    elif m.audio: icon = "🎵 Audio"
    elif m.voice: icon = "🎤 Voice"
    elif m.sticker: icon = "🎯 Sticker"
    elif m.animation: icon = "🎞️ GIF"
    elif m.video_note: icon = "📹 Video Note"
    elif ext == '.zip': icon = "🗜️ ZIP Archive"
    elif ext in ('.tar', '.gz', '.tgz'): icon = "🗜️ Archive"
    elif ext == '.py': icon = "🐍 Python File"
    elif ext == '.js': icon = "📜 JS File"
    elif ext == '.sh': icon = "⚙️ Shell Script"
    else: icon = "◈ Document"
    forward_note = "📨 *Forwarded File*\n" if (m.forward_from or m.forward_from_chat or m.forward_sender_name) else ""
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton("📦 Save to Vault", callback_data=f"vup_{file_id}")]
    if can_install:
        buttons.insert(0, types.InlineKeyboardButton("⚑ Install to Bot", callback_data=f"inst_{file_id}"))
    buttons.append(types.InlineKeyboardButton("❌ Cancel", callback_data="vault_cancel"))
    markup.add(*buttons)
    bot.send_message(cid,
        f"〆 𝐅𝐢𝐥𝐞 𝐑𝐞𝐜𝐞𝐢𝐯𝐞𝐝 ✓\n\n"
        f"{forward_note}"
        f"⌬ Type : {icon}\n"
        f"◈ Name : `{filename}`\n"
        f"⚑ Size : `{size_str}`\n\n"
        + ("*⚑ Install to Bot* — bot directory mein add karo\n" if can_install else "")
        + "*📦 Save to Vault* — GitHub vault mein secure save karo\n\n"
        + "⬇️ Neeche se option chuno:",
        parse_mode="Markdown", reply_markup=markup)

@bot.message_handler(commands=["help"])
def help_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    help_msg = (
        "╭━━━━━━━━━━━━━━━━━━━━━━◈\n"
        "│  〆 𝐇𝐞𝐥𝐩 & 𝐂𝐨𝐦𝐦𝐚𝐧𝐝𝐬  v7.1\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━◈\n\n"
        "⌬ ━━ 🤖 𝐀𝐈 𝐀𝐬𝐬𝐢𝐬𝐭𝐚𝐧𝐭 ━━ ⌬\n"
        "◈ /ai <question> — Ask AI anything\n"
        "◈ /aiclear — Clear AI chat history\n"
        "◈ 🤖 AI Chat — AI mode on/off\n\n"
        "⌬ ━━ 📤 𝐅𝐢𝐥𝐞 𝐔𝐩𝐥𝐨𝐚𝐝 ━━ ⌬\n"
        "◈ /upload — File bhejo, seedha install hogi\n"
        "◈ /urlget <url> — URL se file download\n"
        "◈ /filemanager — Browser se upload+create+run\n"
        "◈ /finstall — Install guide\n\n"
        "⌬ ━━ 📦 𝐕𝐚𝐮𝐥𝐭 ━━ ⌬\n"
        "◈ /flist — List vault files\n"
        "◈ /fget filename — Download from vault\n"
        "◈ /fdel filename — Delete from vault\n\n"
        "⌬ ━━ 🖥️ 𝐒𝐡𝐞𝐥𝐥 ━━ ⌬\n"
        "◈ Type any Linux command\n"
        "◈ /nano filename — Browser IDE\n"
        "◈ /stop — Stop running processes\n\n"
        "⌬ ━━ 🔄 𝐁𝐚𝐜𝐤𝐮𝐩 ━━ ⌬\n"
        "◈ Manual GitHub backup\n"
        "◈ Restore from GitHub\n\n"
        "⌬ ━━ 👑 𝐀𝐝𝐦𝐢𝐧 ━━ ⌬\n"
        "◈ /admin — Admin panel\n"
        "◈ /addadmin <id> — Admin add karo\n"
        "◈ /removeadmin <id> — Admin remove karo\n"
        "◈ /myid — Apna User ID dekho\n"
        "◈ /status — System status\n"
        "◈ /sessions — Active sessions\n"
        "◈ /cancel — Pending action cancel karo\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━◈"
    )
    bot.send_message(cid, help_msg, parse_mode="Markdown")

@bot.message_handler(commands=["admin"])
def admin_panel(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    bot.send_message(cid,
        "╭━━━━━━━━━━━━━━━━━━◈\n"
        "│  〆 𝐀𝐝𝐦𝐢𝐧 𝐏𝐚𝐧𝐞𝐥  ⌬\n"
        "╰━━━━━━━━━━━━━━━━━━◈",
        parse_mode="Markdown", reply_markup=admin_keyboard()
    )

@bot.message_handler(commands=["status"])
def status_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    stats = get_system_stats()
    total_processes = sum(len(procs) for procs in processes.values())
    total_sessions = sum(len(sess) for sess in active_sessions.values())
    total_users = len(set(active_sessions.keys()) | set(processes.keys()))
    status_msg = (
        "╭━━━━━━━━━━━━━━━━━━━━━━◈\n"
        "│  〆 𝐒𝐲𝐬𝐭𝐞𝐦 𝐒𝐭𝐚𝐭𝐮𝐬  v7\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━◈\n\n"
        f"🖥️  CPU    : `{stats['cpu_bar']}`  {stats['cpu']:.1f}%\n"
        f"💾  Memory : `{stats['memory_bar']}`  {stats['memory']:.1f}%\n"
        f"💿  Disk   : `{stats['disk_bar']}`  {stats['disk']:.1f}%\n\n"
        f"⏱️  Uptime  : `{stats['uptime']}`\n"
        f"🔄  Procs   : `{stats['processes']}`\n"
        f"🤖  AI      : {'✅' if GROQ_API_KEY else '❌'}\n"
        f"📦  Vault   : {'✅' if GITHUB_TOKEN else '❌'}\n\n"
        f"◈ Admins   : `{len(admins)}`\n"
        f"◈ Active   : `{total_users}`\n"
        f"◈ Sessions : `{total_sessions}`\n"
        f"▶️  Running  : `{total_processes}`\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━◈"
    )
    bot.send_message(cid, status_msg, parse_mode="Markdown")

@bot.message_handler(commands=["sessions"])
def sessions_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    sessions_msg = "〆 𝐀𝐜𝐭𝐢𝐯𝐞 𝐒𝐞𝐬𝐬𝐢𝐨𝐧𝐬 ⌬\n\n"
    has_sessions = False
    for user_id, sess_dict in active_sessions.items():
        if sess_dict:
            has_sessions = True
            sessions_msg += f"◈ User `{user_id}`:\n"
            for session_id, last_active in sess_dict.items():
                elapsed = int(time.time() - last_active)
                sessions_msg += f"  ⚑ `{session_id[:8]}`: {elapsed}s ago\n"
    if not has_sessions:
        sessions_msg += "📭 No active sessions"
    bot.send_message(cid, sessions_msg, parse_mode="Markdown")

@bot.message_handler(commands=["stop"])
def stop_cmd(m):
    cid = m.chat.id
    text = m.text.strip()
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    if len(text.split()) > 1 and "bot.py" in text:
        proc_dict = get_user_dict(cid, processes)
        input_dict = get_user_dict(cid, input_wait)
        sess_dict = get_user_dict(cid, active_sessions)
        stopped = 0
        for session_id in list(proc_dict.keys()):
            pid, fd, _, cmd = proc_dict[session_id]
            if "bot.py" in cmd:
                try:
                    os.kill(pid, signal.SIGKILL)
                    stopped += 1
                    unregister_process(cid, cmd)
                    if session_id in proc_dict: del proc_dict[session_id]
                    if session_id in input_dict: del input_dict[session_id]
                    if session_id in sess_dict: del sess_dict[session_id]
                    bot.send_message(cid, "✅ *bot.py Stopped*", parse_mode="Markdown")
                except:
                    pass
        if stopped == 0:
            bot.send_message(cid, "❌ bot.py is not running!")
    else:
        proc_dict = get_user_dict(cid, processes)
        input_dict = get_user_dict(cid, input_wait)
        sess_dict = get_user_dict(cid, active_sessions)
        stopped = 0
        stopped_cmds = []
        for session_id in list(proc_dict.keys()):
            try:
                pid, fd, _, cmd = proc_dict[session_id]
                os.kill(pid, signal.SIGKILL)
                stopped += 1
                stopped_cmds.append(cmd)
            except:
                pass
            if session_id in proc_dict: del proc_dict[session_id]
            if session_id in input_dict: del input_dict[session_id]
            if session_id in sess_dict: del sess_dict[session_id]
        for cmd in stopped_cmds:
            unregister_process(cid, cmd)
        if stopped > 0:
            bot.send_message(cid, f"〆 Stopped `{stopped}` processes ✓", parse_mode="Markdown")
        else:
            bot.send_message(cid, "⚠️ No running processes.")

@bot.message_handler(commands=["nano"])
def nano_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    args = m.text.strip().split(maxsplit=1)
    if len(args) < 2:
        bot.send_message(cid, "📝 *Usage:* `/nano <filename>`", parse_mode="Markdown")
        return
    filename = args[1].strip()
    safe_path = sanitize_path(cid, filename)
    if not safe_path:
        bot.send_message(cid, "❌ Invalid path!")
        return
    try:
        if not os.path.exists(safe_path):
            open(safe_path, 'w').close()
    except Exception as e:
        bot.send_message(cid, f"❌ Error creating file: {e}")
        return
    sid = str(uuid.uuid4())
    edit_sessions[sid] = {"file": safe_path, "user_id": cid, "timestamp": time.time(), "filename": filename}
    BASE_URL = PUBLIC_URL or os.environ.get("BASE_URL", f"http://localhost:{PORT}")
    link = f"{BASE_URL}/edit/{sid}"
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✏️ Edit in Browser", url=link),
        types.InlineKeyboardButton("◈ View Content", callback_data=f"view_{filename}"),
        types.InlineKeyboardButton("📁 Browse Directory", callback_data=f"browse_{os.path.dirname(filename) or '.'}")
    )
    bot.send_message(cid,
        f"〆 𝐄𝐝𝐢𝐭 𝐅𝐢𝐥𝐞 ⌬\n\n"
        f"◈ `{filename}`\n"
        f"⚑ Size: `{os.path.getsize(safe_path)} bytes`",
        parse_mode="Markdown", reply_markup=markup
    )

@bot.message_handler(commands=["autorestart"])
def autorestart_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        return
    args = m.text.strip().split()
    if len(args) < 2:
        bot.send_message(cid,
            "◈ Usage:\n`/autorestart on`\n`/autorestart off`\n`/autorestart status`",
            parse_mode="Markdown")
        return
    cmd = args[1].lower()
    if str(cid) not in user_stats:
        user_stats[str(cid)] = {}
    if 'auto_restart' not in user_stats[str(cid)]:
        user_stats[str(cid)]['auto_restart'] = False
    if cmd == "on":
        user_stats[str(cid)]['auto_restart'] = True
        save_data()
        bot.send_message(cid, "〆 𝐀𝐮𝐭𝐨 𝐑𝐞𝐬𝐭𝐚𝐫𝐭 *ENABLED* ✓", parse_mode="Markdown")
    elif cmd == "off":
        user_stats[str(cid)]['auto_restart'] = False
        save_data()
        bot.send_message(cid, "〆 𝐀𝐮𝐭𝐨 𝐑𝐞𝐬𝐭𝐚𝐫𝐭 *DISABLED* ⌬", parse_mode="Markdown")
    elif cmd == "status":
        status = "✅ ON" if user_stats[str(cid)].get('auto_restart') else "❌ OFF"
        bot.send_message(cid, f"〆 𝐀𝐮𝐭𝐨 𝐑𝐞𝐬𝐭𝐚𝐫𝐭: {status}", parse_mode="Markdown")

@bot.message_handler(commands=["addadmin"])
def addadmin_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    parts = m.text.strip().split()
    if len(parts) < 2:
        _pending_actions[cid] = "add_admin"
        bot.send_message(cid, "➕ *Admin Add Karo*\n\nUser ID bhejo:", parse_mode="Markdown")
        return
    try:
        target_id = int(parts[1])
    except ValueError:
        bot.send_message(cid, "❌ Invalid User ID!")
        return
    if target_id in admins:
        bot.send_message(cid, f"◈ `{target_id}` pehle se admin hai!", parse_mode="Markdown")
        return
    admins.add(target_id)
    save_data()
    bot.send_message(cid, f"✅ *Admin Add Ho Gaya!*\n\n◈ `{target_id}`", parse_mode="Markdown")
    try:
        bot.send_message(target_id,
            "✅ Tumhe Tharmux Bot ka *Admin* bana diya gaya!\n◈ /start karo.",
            parse_mode="Markdown")
    except:
        pass

@bot.message_handler(commands=["removeadmin"])
def removeadmin_cmd(m):
    cid = m.chat.id
    if not is_admin(cid):
        bot.send_message(cid, "🚫 Access denied!")
        return
    parts = m.text.strip().split()
    if len(parts) < 2:
        _pending_actions[cid] = "remove_admin"
        bot.send_message(cid, "➖ *Admin Remove Karo*\n\nUser ID bhejo:", parse_mode="Markdown")
        return
    try:
        target_id = int(parts[1])
    except ValueError:
        bot.send_message(cid, "❌ Invalid User ID!")
        return
    if target_id == MAIN_ADMIN_ID:
        bot.send_message(cid, "❌ Main Admin ko remove nahi kar sakte!")
        return
    admins.discard(target_id)
    save_data()
    bot.send_message(cid, f"✅ *Admin Remove Ho Gaya!*\n\n◈ `{target_id}`", parse_mode="Markdown")

@bot.message_handler(commands=["myid"])
def myid_cmd(m):
    cid = m.chat.id
    bot.send_message(cid,
        f"〆 𝐘𝐨𝐮𝐫 𝐈𝐧𝐟𝐨 ⌬\n\n"
        f"◈ User ID : `{cid}`\n"
        f"◈ Username: @{m.from_user.username or 'N/A'}\n"
        f"◈ Name    : {m.from_user.first_name or ''} {m.from_user.last_name or ''}\n"
        f"◈ Admin   : {'✅ Yes' if is_admin(cid) else '❌ No'}",
        parse_mode="Markdown")

@bot.message_handler(commands=["cancel"])
def cancel_cmd(m):
    cid = m.chat.id
    if cid in _pending_actions:
        _pending_actions.pop(cid, None)
        bot.send_message(cid, "✓ Action cancel ho gaya.", reply_markup=main_menu_keyboard(is_admin(cid)))
    else:
        bot.send_message(cid, "◈ Koi pending action nahi tha.")

@bot.message_handler(func=lambda m: True)
def handle_all_messages(m):
    cid = m.chat.id
    text = (m.text or "").strip()
    username = m.from_user.username or "Unknown"

    # ── Agar text empty hai toh kuch nahi karo ──
    if not text:
        return

    if not is_admin(cid):
        bot.send_message(cid,
            "╭━━━━━━━━━━━━━━━━━━◈\n"
            "│  〆 𝐀𝐜𝐜𝐞𝐬𝐬 𝐃𝐞𝐧𝐢𝐞𝐝  ⚑\n"
            "╰━━━━━━━━━━━━━━━━━━◈\n\n"
            "🔒 Sirf admins use kar sakte hain.\n"
            "👤 DM: @ROCKY_BHAI787"
        )
        return

    # ── Pending admin action handle karo ──
    if cid in _pending_actions:
        action = _pending_actions.pop(cid)
        try:
            target_id = int(text.strip())
        except ValueError:
            bot.send_message(cid, "❌ *Invalid User ID!*\nSirf number bhejo. Try again ya /cancel karo.", parse_mode="Markdown")
            _pending_actions[cid] = action  # restore
            return

        if action == "add_admin":
            if target_id == MAIN_ADMIN_ID:
                bot.send_message(cid, "◈ Yeh pehle se Main Admin hai!")
            elif target_id in admins:
                bot.send_message(cid, f"◈ `{target_id}` pehle se admin hai!", parse_mode="Markdown")
            else:
                admins.add(target_id)
                save_data()
                bot.send_message(cid, f"✅ *Admin Add Ho Gaya!*\n\n◈ User ID: `{target_id}`", parse_mode="Markdown")
                try:
                    bot.send_message(target_id,
                        "╭━━━━━━━━━━━━━━━━━━◈\n"
                        "│  〆 𝐀𝐝𝐦𝐢𝐧 𝐀𝐜𝐜𝐞𝐬𝐬 ✓\n"
                        "╰━━━━━━━━━━━━━━━━━━◈\n\n"
                        "✅ Tumhe Tharmux Bot ka *Admin* bana diya gaya!\n"
                        "◈ /start karo aur use karo.",
                        parse_mode="Markdown")
                except:
                    pass

        elif action == "remove_admin":
            if target_id == MAIN_ADMIN_ID:
                bot.send_message(cid, "❌ Main Admin ko remove nahi kar sakte!")
            elif target_id not in admins:
                bot.send_message(cid, f"❌ `{target_id}` admin nahi hai!", parse_mode="Markdown")
            else:
                admins.discard(target_id)
                save_data()
                bot.send_message(cid, f"✅ *Admin Remove Ho Gaya!*\n\n◈ User ID: `{target_id}`", parse_mode="Markdown")

        elif action == "authorize_user":
            authorized_users.add(target_id)
            save_data()
            bot.send_message(cid, f"✅ *User Authorized!*\n\n◈ User ID: `{target_id}`", parse_mode="Markdown")

        elif action == "deauthorize_user":
            authorized_users.discard(target_id)
            save_data()
            bot.send_message(cid, f"✅ *User Deauthorized!*\n\n◈ User ID: `{target_id}`", parse_mode="Markdown")

        return

    # ── AI Mode check ──
    if cid in ai_mode_users:
        if text.lower() in ["/exit", "exit ai", "🚪 exit ai"]:
            ai_mode_users.discard(cid)
            bot.send_message(cid, "✓ AI mode exit. Normal shell mode.", reply_markup=main_menu_keyboard(True))
            return
        msg = bot.send_message(cid, "🤖 *AI soch raha hai...*", parse_mode="Markdown")
        reply = ai_ask_groq(cid, text)
        if len(reply) > 4000:
            reply = reply[:3990] + "\n...(truncated)"
        try:
            bot.edit_message_text(f"⌬ 𝐀𝐈 \n\n{reply}", cid, msg.message_id, parse_mode="Markdown")
        except:
            bot.edit_message_text(f"AI:\n\n{reply}", cid, msg.message_id)
        return

    shell(m)

def shell(m):
    cid = m.chat.id
    text = m.text.strip()
    username = m.from_user.username or "Unknown"

    # ── Unknown /commands ko shell mein mat chalao ──
    if text.startswith("/"):
        # Known bot commands list
        known_commands = {
            "/start", "/help", "/admin", "/status", "/sessions", "/stop",
            "/nano", "/backup", "/restore", "/ai", "/aiclear", "/flist",
            "/fget", "/fdel", "/finstall", "/addadmin", "/removeadmin",
            "/cancel", "/autorestart", "/myid", "/upload", "/urlget", "/filemanager"
        }
        cmd = text.split()[0].lower().split("@")[0]
        if cmd not in known_commands:
            bot.send_message(cid,
                f"❓ *Unknown command:* `{cmd}`\n\n"
                f"◈ /help se saari commands dekho.",
                parse_mode="Markdown")
            return

    update_user_stats(cid, username)
    get_user_dict(cid, active_sessions)
    input_dict = get_user_dict(cid, input_wait)
    if input_dict:
        for session_id, fd in list(input_dict.items()):
            try:
                os.write(fd, (text + "\n").encode())
                del input_dict[session_id]
                return
            except Exception as e:
                del input_dict[session_id]
    quick_map = {
        "⌬ ls -la": "ls -la", "◈ pwd": "pwd", "💿 df -h": "df -h",
        "📊 system stats": None, "📜 ps aux | head -20": "ps aux | head -20",
        "🗑️ clear": None, "🛑 stop": None, "📝 nano": None,
        "🔄 ping 8.8.8.8 -c 4": "ping -c 4 8.8.8.8", "🌐 ifconfig": "ifconfig || ip addr",
        "📁 my files": None, "ℹ️ my info": None,
        "👑 admin panel": None, "📈 performance": None,
        "🤖 AI Chat": None, "📦 vault files": None
    }
    if text in quick_map:
        if text == "🗑️ clear":
            bot.send_message(cid, "✓ Cleared")
            return
        elif text == "🛑 stop":
            stop_cmd(m)
            return
        elif text == "📝 nano":
            bot.send_message(cid, "📝 Usage: `/nano filename`", parse_mode="Markdown")
            return
        elif text == "📊 system stats":
            stats = get_system_stats()
            bot.send_message(cid,
                "╭━━━━━━━━━━━━━━━━━━━━━━◈\n"
                "│  〆 𝐒𝐲𝐬𝐭𝐞𝐦 𝐒𝐭𝐚𝐭𝐢𝐬𝐭𝐢𝐜𝐬\n"
                "╰━━━━━━━━━━━━━━━━━━━━━━◈\n\n"
                f"🖥️  CPU    : `{stats['cpu_bar']}`  {stats['cpu']:.1f}%\n"
                f"💾  Memory : `{stats['memory_bar']}`  {stats['memory']:.1f}%\n"
                f"💿  Disk   : `{stats['disk_bar']}`  {stats['disk']:.1f}%\n"
                f"⏱️  Uptime : `{stats['uptime']}`\n"
                "╰━━━━━━━━━━━━━━━━━━━━━━◈",
                parse_mode="Markdown")
            return
        elif text == "📁 my files":
            user_dir = get_user_directory(cid)
            try:
                files = os.listdir(user_dir)
                if not files:
                    bot.send_message(cid, "◈ Directory is empty.")
                else:
                    file_list = []
                    for f in files[:15]:
                        full_path = os.path.join(user_dir, f)
                        size = os.path.getsize(full_path) if os.path.isfile(full_path) else 0
                        icon = "◈" if os.path.isfile(full_path) else "📁"
                        file_list.append(f"{icon} `{f}` ({size}b)")
                    bot.send_message(cid,
                        "〆 𝐌𝐲 𝐅𝐢𝐥𝐞𝐬 ⌬\n\n" + "\n".join(file_list),
                        parse_mode="Markdown")
            except Exception as e:
                bot.send_message(cid, f"❌ Error: {e}")
            return
        elif text == "ℹ️ my info":
            user_dir = get_user_directory(cid)
            user_data = user_stats.get(str(cid), {})
            bot.send_message(cid,
                "╭━━━━━━━━━━━━━━━━━━◈\n"
                "│  〆 𝐔𝐬𝐞𝐫 𝐈𝐧𝐟𝐨  ⌬\n"
                "╰━━━━━━━━━━━━━━━━━━◈\n\n"
                f"◈ ID: `{cid}`\n"
                f"⚑ @{m.from_user.username or 'N/A'}\n"
                f"✓ Commands: `{user_data.get('commands', 0)}`",
                parse_mode="Markdown")
            return
        elif text == "👑 admin panel":
            admin_panel(m)
            return
        elif text == "📈 performance":
            show_performance(cid)
            return
        elif text == "🤖 AI Chat":
            ai_mode_users.add(cid)
            ai_markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
            ai_markup.add("🚪 Exit AI")
            bot.send_message(cid,
                "〆 𝐀𝐈 𝐂𝐡𝐚𝐭 𝐌𝐨𝐝𝐞 ✓\n\n"
                "⌬ Ab jo bhi type karo, AI ko jata hai.\n"
                "⚑ Exit: `exit ai` ya `/exit`\n\n"
                "◈ AI help kar sakta hai:\n"
                "• Linux commands\n• Bot troubleshooting\n• Server issues\n• Python/coding help",
                parse_mode="Markdown", reply_markup=ai_markup)
            return
        elif text == "📦 vault files":
            fm_list_files(bot, m)
            return
        elif text == "🚪 Exit AI":
            ai_mode_users.discard(cid)
            bot.send_message(cid, "✓ AI mode exit.", reply_markup=main_menu_keyboard(True))
            return
        else:
            text = quick_map[text]
    if text is None:
        return
    if ("python" in text and "bot.py" in text) or ("python3" in text and "bot.py" in text):
        bot.send_message(cid,
            f"〆 𝐛𝐨𝐭.𝐩𝐲 𝐒𝐭𝐚𝐫𝐭𝐞𝐝 ✓\n```\n$ {text}\n```\n"
            f"⌬ 30 min baad auto restart on\n🛑 `/stop bot.py`",
            parse_mode="Markdown")
        register_process(cid, cid, text)
        run_bot_py_with_monitor(text, cid, cid)
    elif text.startswith(("python", "python3", "node", "bash ", "sh ")):
        bot.send_message(cid, f"▶️ *Process Started*\n```\n$ {text}\n```\n🛑 `/stop`", parse_mode="Markdown")
        register_process(cid, cid, text)
        session_id = generate_session_id()
        run_cmd(text, cid, cid, session_id)
    else:
        session_id = generate_session_id()
        bot.send_message(cid, f"```\n$ {text}\n```", parse_mode="Markdown")
        run_cmd(text, cid, cid, session_id)

def show_performance(cid):
    stats = get_system_stats()
    processes_list = []
    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
        try:
            processes_list.append(proc.info)
        except:
            pass
    processes_list.sort(key=lambda x: x['cpu_percent'], reverse=True)
    perf_msg = (
        "╭━━━━━━━━━━━━━━━━━━━━━━◈\n"
        "│  〆 𝐏𝐞𝐫𝐟𝐨𝐫𝐦𝐚𝐧𝐜𝐞 𝐌𝐞𝐭𝐫𝐢𝐜𝐬\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━◈\n\n"
        f"⌬ CPU    : {stats['cpu']:.1f}% | Cores: {psutil.cpu_count()}\n"
        f"◈ Memory : {psutil.virtual_memory().used/(1024**3):.1f}/"
        f"{psutil.virtual_memory().total/(1024**3):.1f} GB\n"
        f"◈ Disk   : {psutil.disk_usage('/').used/(1024**3):.1f}/"
        f"{psutil.disk_usage('/').total/(1024**3):.1f} GB\n\n"
        "⚑ 𝐓𝐨𝐩 𝐏𝐫𝐨𝐜𝐞𝐬𝐬𝐞𝐬:\n"
    )
    for proc in processes_list[:5]:
        perf_msg += f"◈ {proc['name']}: {proc['cpu_percent']:.1f}% CPU\n"
    bot.send_message(cid, perf_msg, parse_mode="Markdown")

# ══════════════════════════════════════════════════════
# ✓ CALLBACK HANDLERS
# ══════════════════════════════════════════════════════
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    cid = call.message.chat.id
    try:
        # ── File Install (new) ──
        if call.data.startswith("inst_"):
            file_id = call.data[5:]
            filename = _pending_files.get(file_id, "file")
            bot.answer_callback_query(call.id, "⚑ Installing...")
            try:
                file_info = bot.get_file(file_id)
                downloaded = bot.download_file(file_info.file_path)
                _pending_files.pop(file_id, None)
                bot.edit_message_text(
                    f"⏳ *Installing* `{filename}`...",
                    cid, call.message.message_id, parse_mode="Markdown"
                )
                # Delete the "installing" message, then send result
                try:
                    bot.delete_message(cid, call.message.message_id)
                except:
                    pass
                # Use a fake message object to pass user_id
                class FakeMsg:
                    pass
                fake = FakeMsg()
                fake.from_user = call.from_user
                install_file_to_bot(bot, fake, file_id, filename, downloaded, cid)
            except Exception as e:
                bot.edit_message_text(f"❌ Install error: {str(e)[:100]}", cid, call.message.message_id)
            return

        # ── Vault upload (new safe format) ──
        if call.data.startswith("vup_"):
            file_id = call.data[4:]
            filename = _pending_files.get(file_id, "file")
            bot.answer_callback_query(call.id, "⏳ Uploading...")
            try:
                file_info = bot.get_file(file_id)
                downloaded = bot.download_file(file_info.file_path)
                safe_filename = os.path.basename(filename).replace("..", "").strip()
                if not safe_filename:
                    safe_filename = f"file_{uuid.uuid4().hex[:8]}"
                local_path = os.path.join(TEMP_DIR, f"{cid}_{uuid.uuid4().hex}_{safe_filename}")
                with open(local_path, 'wb') as f:
                    f.write(downloaded)
                jail = get_fm_jail_path(cid)
                repo_path = f"{jail}/{safe_filename}"
                success = _gh_upload_file(local_path, repo_path, f"[FM-UPLOAD] user={cid} file={safe_filename}")
                try:
                    os.remove(local_path)
                except:
                    pass
                _pending_files.pop(file_id, None)
                if success:
                    bot.edit_message_text(
                        f"〆 𝐕𝐚𝐮𝐥𝐭 𝐒𝐚𝐯𝐞𝐝 ✓\n\n"
                        f"◈ `{safe_filename}`\n"
                        f"⚑ Local copy deleted\n"
                        f"📥 `/fget {safe_filename}` se download karo",
                        cid, call.message.message_id, parse_mode="Markdown"
                    )
                else:
                    bot.edit_message_text("❌ Upload failed! GitHub token/repo check karo.", cid, call.message.message_id)
            except Exception as e:
                bot.edit_message_text(f"❌ Error: {str(e)[:100]}", cid, call.message.message_id)
            return

        if call.data == "vault_cancel":
            bot.edit_message_text("❌ Cancelled.", cid, call.message.message_id)
            bot.answer_callback_query(call.id)
            return

        if call.data == "status":
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return
            status_cmd(call.message)
            bot.answer_callback_query(call.id)

        elif call.data == "stop_all":
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return
            proc_dict = get_user_dict(cid, processes)
            input_dict = get_user_dict(cid, input_wait)
            sess_dict = get_user_dict(cid, active_sessions)
            stopped = 0
            for session_id in list(proc_dict.keys()):
                try:
                    pid, fd, _, cmd = proc_dict[session_id]
                    os.kill(pid, signal.SIGKILL)
                    stopped += 1
                    unregister_process(cid, cmd)
                except:
                    pass
                proc_dict.pop(session_id, None)
                input_dict.pop(session_id, None)
                sess_dict.pop(session_id, None)
            bot.answer_callback_query(call.id, f"✓ Stopped {stopped} processes")
            bot.send_message(cid, f"〆 Stopped `{stopped}` processes ✓", parse_mode="Markdown")

        elif call.data == "admin_list":
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return
            admin_list = "\n".join([f"◈ `{a}`" for a in admins])
            bot.send_message(cid, f"〆 𝐀𝐝𝐦𝐢𝐧 𝐋𝐢𝐬𝐭 ⌬\n\n{admin_list}", parse_mode="Markdown")
            bot.answer_callback_query(call.id)

        elif call.data == "system_alerts":
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return
            if not system_alerts:
                bot.send_message(cid, "✓ No system alerts")
            else:
                alerts_msg = "〆 𝐒𝐲𝐬𝐭𝐞𝐦 𝐀𝐥𝐞𝐫𝐭𝐬 ⌬\n\n"
                for a in system_alerts[-10:]:
                    icon = "⚑" if a['type'] == "WARNING" else "◈" if a['type'] == "INFO" else "❌"
                    alerts_msg += f"{icon} `{a['time']}` — {a['message']}\n"
                bot.send_message(cid, alerts_msg, parse_mode="Markdown")
            bot.answer_callback_query(call.id)

        elif call.data == "performance":
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return
            show_performance(cid)
            bot.answer_callback_query(call.id)

        elif call.data == "user_stats":
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return
            stats_msg = "〆 𝐔𝐬𝐞𝐫 𝐒𝐭𝐚𝐭𝐬 ⌬\n\n"
            if not user_stats:
                stats_msg += "◈ No user data yet"
            else:
                for uid, udata in list(user_stats.items())[:10]:
                    stats_msg += f"◈ @{udata.get('username','?')} (`{uid}`): {udata.get('commands',0)} cmds\n"
            bot.send_message(cid, stats_msg, parse_mode="Markdown")
            bot.answer_callback_query(call.id)

        elif call.data in ("add_admin", "remove_admin", "authorize_user", "deauthorize_user", "list_files", "clean_logs"):
            if not is_admin(cid): bot.answer_callback_query(call.id, "❌ Not authorized!"); return

            if call.data == "list_files":
                user_dir = get_user_directory(cid)
                try:
                    files = os.listdir(user_dir)
                    if not files:
                        bot.send_message(cid, "◈ Directory empty.")
                    else:
                        fl = "\n".join([f"◈ `{f}`" for f in files[:20]])
                        bot.send_message(cid, f"〆 𝐅𝐢𝐥𝐞𝐬 ⌬\n\n{fl}", parse_mode="Markdown")
                except Exception as e:
                    bot.send_message(cid, f"❌ Error: {e}")

            elif call.data == "clean_logs":
                try:
                    log_dir = os.path.join(BASE_DIR, "logs")
                    count = 0
                    for lf in os.listdir(log_dir):
                        if lf.endswith(".log"):
                            open(os.path.join(log_dir, lf), 'w').close()
                            count += 1
                    bot.send_message(cid, f"〆 Cleaned `{count}` log files ✓", parse_mode="Markdown")
                except Exception as e:
                    bot.send_message(cid, f"❌ Error: {e}")

            elif call.data == "add_admin":
                _pending_actions[cid] = "add_admin"
                bot.send_message(cid,
                    "➕ *Admin Add Karo*\n\n"
                    "◈ Jis user ko admin banana hai uska *User ID* bhejo:\n"
                    "_(Example: `1234567890`)_\n\n"
                    "⚑ Cancel: /cancel",
                    parse_mode="Markdown")

            elif call.data == "remove_admin":
                _pending_actions[cid] = "remove_admin"
                admin_list = "\n".join([f"◈ `{a}`" for a in admins if a != MAIN_ADMIN_ID])
                bot.send_message(cid,
                    f"➖ *Admin Remove Karo*\n\n"
                    f"Admins:\n{admin_list}\n\n"
                    "◈ Jis admin ko remove karna hai uska *User ID* bhejo:\n\n"
                    "⚑ Cancel: /cancel",
                    parse_mode="Markdown")

            elif call.data == "authorize_user":
                _pending_actions[cid] = "authorize_user"
                bot.send_message(cid,
                    "✓ *User Authorize Karo*\n\n"
                    "◈ User ID bhejo jise authorize karna hai:\n\n"
                    "⚑ Cancel: /cancel",
                    parse_mode="Markdown")

            elif call.data == "deauthorize_user":
                _pending_actions[cid] = "deauthorize_user"
                bot.send_message(cid,
                    "🚫 *User Deauthorize Karo*\n\n"
                    "◈ User ID bhejo jise deauthorize karna hai:\n\n"
                    "⚑ Cancel: /cancel",
                    parse_mode="Markdown")

            bot.answer_callback_query(call.id)

    except Exception as e:
        logger.error(f"Callback error: {e}\n{traceback.format_exc()}")
        try:
            bot.answer_callback_query(call.id, "❌ Error occurred")
        except:
            pass

# ══════════════════════════════════════════════════════
# ✓ WEB INTERFACE
# ══════════════════════════════════════════════════════
@app.route("/edit/<sid>", methods=["GET", "POST"])
def edit(sid):
    if sid not in edit_sessions:
        return "<html><body style='background:#111;color:#f00;padding:20px;'><h2>❌ Session expired</h2></body></html>"
    session_data = edit_sessions[sid]
    file = session_data.get("file")
    user_id = session_data.get("user_id")
    filename = session_data.get("filename", os.path.basename(file))
    user_dir = get_user_directory(user_id)
    abs_path = os.path.abspath(file)
    if not abs_path.startswith(os.path.abspath(user_dir)):
        return "<html><body style='background:#111;color:#f00;padding:20px;'><h2>❌ Unauthorized</h2></body></html>"
    if request.method == "POST":
        try:
            code_content = request.form.get("code", "")
            with open(abs_path, "w", encoding='utf-8') as f:
                f.write(code_content)
            return "<html><head><style>body{background:#0d1117;color:#c9d1d9;font-family:Arial;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;}.box{text-align:center;padding:40px;background:#161b22;border-radius:10px;}</style></head><body><div class='box'><h1 style='color:#3fb950'>✅ Saved!</h1><p>You can close this tab.</p></div></body></html>"
        except Exception as e:
            return f"<html><body><h2>❌ Error: {e}</h2></body></html>"
    try:
        with open(abs_path, "r", encoding='utf-8', errors='ignore') as f:
            code = f.read()
    except:
        code = "# Error loading file"
    return render_template_string("""
<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Tharmux IDE - {{ filename }}</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/ace/1.23.0/ace.js"></script>
<style>:root{--bg:#0d1117;--card:#161b22;--accent:#58a6ff;--border:#30363d;--text:#c9d1d9;}*{margin:0;padding:0;box-sizing:border-box;}body{background:var(--bg);color:var(--text);font-family:-apple-system,sans-serif;}.header{background:var(--card);padding:12px 24px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);}.logo{font-size:18px;font-weight:600;color:var(--accent);}#editor{width:100%;height:calc(100vh - 110px);font-size:14px;}.footer{padding:12px 24px;background:var(--card);border-top:1px solid var(--border);display:flex;justify-content:flex-end;gap:12px;}.btn{padding:8px 24px;border-radius:6px;font-weight:500;cursor:pointer;border:none;font-size:14px;display:flex;align-items:center;gap:8px;}.btn-save{background:#238636;color:white;}.btn-save:hover{background:#2ea043;}.btn-cancel{background:transparent;color:var(--text);border:1px solid var(--border);}</style>
</head><body>
<div class="header"><div class="logo"><i class="fas fa-terminal"></i> Tharmux IDE v7.1</div><span style="color:var(--accent);font-size:14px;">{{ filename }}</span></div>
<div id="editor">{{ code }}</div>
<form id="saveForm" method="post"><input type="hidden" name="code" id="hiddenCode">
<div class="footer">
<button type="button" onclick="window.close()" class="btn btn-cancel"><i class="fas fa-times"></i> Cancel</button>
<button type="button" onclick="saveData()" class="btn btn-save"><i class="fas fa-save"></i> Save (Ctrl+S)</button>
</div></form>
<script>
var editor=ace.edit("editor");editor.setTheme("ace/theme/one_dark");editor.setShowPrintMargin(false);editor.setFontSize(14);
var ext="{{ filename }}".split('.').pop().toLowerCase();
var modeMap={py:'python',js:'javascript',html:'html',css:'css',json:'json',sh:'sh',bash:'sh',md:'markdown',yml:'yaml',yaml:'yaml'};
if(modeMap[ext])editor.session.setMode("ace/mode/"+modeMap[ext]);
editor.setOptions({enableBasicAutocompletion:true,enableLiveAutocompletion:true,showLineNumbers:true,tabSize:4});
function saveData(){var btn=document.querySelector('.btn-save');btn.innerHTML='<i class="fas fa-spinner fa-spin"></i> Saving...';btn.disabled=true;document.getElementById('hiddenCode').value=editor.getValue();document.getElementById('saveForm').submit();}
editor.commands.addCommand({name:'save',bindKey:{win:'Ctrl-S',mac:'Command-S'},exec:function(){saveData();}});
</script></body></html>
""", code=code, filename=filename, sid=sid)

# ══════════════════════════════════════════════════════
# ✓ FILE MANAGER WEB ROUTES
# ══════════════════════════════════════════════════════

@app.route("/fm/<sid>", methods=["GET"])
def web_filemanager(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return "<html><body style='background:#111;color:#f00;padding:20px'><h2>❌ Session expired or invalid</h2></body></html>"
    user_id = edit_sessions[sid]["user_id"]
    user_dir = get_user_directory(user_id)
    os.makedirs(user_dir, exist_ok=True)
    files = []
    try:
        for f in sorted(os.listdir(user_dir)):
            fp = os.path.join(user_dir, f)
            if os.path.isfile(fp):
                size = os.path.getsize(fp)
                size_s = f"{size/1024:.1f} KB" if size > 1024 else f"{size} B"
                files.append({"name": f, "size": size_s})
    except:
        pass
    file_rows = "".join([
        f'<tr><td><span class="icon">📄</span>{f["name"]}</td><td>{f["size"]}</td>'
        f'<td><button onclick="runFile(\'{f["name"]}\')" class="btn btn-run">▶ Run</button></td></tr>'
        for f in files
    ]) or '<tr><td colspan="3" style="color:#666;text-align:center;padding:20px">No files yet</td></tr>'
    return f"""<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Tharmux File Manager v7.1</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/ace/1.23.0/ace.js"></script>
<style>
:root{{--bg:#0d1117;--card:#161b22;--accent:#58a6ff;--green:#3fb950;--border:#30363d;--text:#c9d1d9;--red:#f85149;}}
*{{margin:0;padding:0;box-sizing:border-box;}}
body{{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;height:100vh;display:flex;flex-direction:column;overflow:hidden;}}
.header{{background:var(--card);padding:12px 20px;display:flex;align-items:center;gap:12px;border-bottom:1px solid var(--border);flex-shrink:0;}}
.logo{{font-size:16px;font-weight:700;color:var(--accent);}}
.badge{{background:rgba(63,185,80,.15);color:var(--green);padding:3px 10px;border-radius:20px;font-size:12px;border:1px solid rgba(63,185,80,.3);margin-left:auto;}}
.main{{display:flex;flex:1;overflow:hidden;}}
.sidebar{{width:290px;background:var(--card);border-right:1px solid var(--border);display:flex;flex-direction:column;overflow:hidden;flex-shrink:0;}}
.sidebar-section{{padding:10px 14px;border-bottom:1px solid var(--border);}}
.sidebar-title{{font-size:11px;font-weight:600;color:#8b949e;text-transform:uppercase;letter-spacing:.5px;margin-bottom:8px;}}
.file-table{{width:100%;border-collapse:collapse;font-size:13px;}}
.file-table th{{padding:6px 12px;text-align:left;color:#8b949e;font-weight:500;border-bottom:1px solid var(--border);font-size:11px;text-transform:uppercase;}}
.file-table td{{padding:7px 12px;border-bottom:1px solid rgba(48,54,61,.4);}}
.file-table tr:hover td{{background:rgba(88,166,255,.05);}}
.files-scroll{{overflow-y:auto;flex:1;}}
.editor-area{{flex:1;display:flex;flex-direction:column;overflow:hidden;}}
.editor-toolbar{{background:var(--card);padding:10px 14px;display:flex;align-items:center;gap:8px;border-bottom:1px solid var(--border);flex-wrap:wrap;}}
.inp{{background:#0d1117;border:1px solid var(--border);color:var(--text);padding:6px 10px;border-radius:6px;font-size:13px;outline:none;}}
.inp:focus{{border-color:var(--accent);}}
#editor{{flex:1;font-size:14px;}}
.footer-bar{{background:var(--card);padding:8px 14px;display:flex;gap:8px;border-top:1px solid var(--border);flex-shrink:0;align-items:center;}}
.btn{{padding:7px 14px;border-radius:6px;font-size:13px;font-weight:500;cursor:pointer;border:none;display:inline-flex;align-items:center;gap:5px;transition:.15s;}}
.btn-primary{{background:#238636;color:#fff;}}.btn-primary:hover{{background:#2ea043;}}
.btn-accent{{background:rgba(88,166,255,.15);color:var(--accent);border:1px solid rgba(88,166,255,.3);}}.btn-accent:hover{{background:rgba(88,166,255,.25);}}
.btn-run{{background:rgba(63,185,80,.15);color:var(--green);border:1px solid rgba(63,185,80,.3);padding:4px 9px;font-size:12px;}}.btn-run:hover{{background:rgba(63,185,80,.25);}}
.btn-danger{{background:rgba(248,81,73,.15);color:var(--red);border:1px solid rgba(248,81,73,.3);}}.btn-danger:hover{{background:rgba(248,81,73,.25);}}
.btn-url{{background:rgba(210,153,34,.15);color:#e3b341;border:1px solid rgba(210,153,34,.3);}}.btn-url:hover{{background:rgba(210,153,34,.25);}}
.drop-area{{border:2px dashed var(--border);border-radius:8px;padding:14px;text-align:center;cursor:pointer;font-size:12px;color:#8b949e;transition:.2s;}}
.drop-area:hover,.drop-area.drag{{border-color:var(--accent);color:var(--accent);background:rgba(88,166,255,.05);}}
.progress-bar{{width:100%;height:3px;background:var(--border);border-radius:2px;margin-top:6px;display:none;}}
.progress-fill{{height:100%;background:var(--accent);border-radius:2px;width:0%;transition:.3s;}}
.url-row{{display:flex;gap:6px;margin-top:6px;}}
.url-inp{{flex:1;}}
.toast{{position:fixed;bottom:20px;right:20px;padding:10px 18px;border-radius:8px;font-size:13px;font-weight:500;z-index:9999;transition:.25s;opacity:0;transform:translateY(8px);pointer-events:none;}}
.toast.show{{opacity:1;transform:translateY(0);}}
.toast.success{{background:#238636;color:#fff;}}
.toast.error{{background:#da3633;color:#fff;}}
.toast.info{{background:#1f6feb;color:#fff;}}
.current-file{{color:#8b949e;font-size:12px;margin-left:auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:200px;}}
</style></head><body>
<div class="header">
  <div class="logo"><i class="fas fa-terminal"></i> Tharmux File Manager <span style="color:#8b949e;font-size:13px">v7.1</span></div>
  <div class="badge"><i class="fas fa-circle" style="font-size:8px;color:#3fb950"></i> Online</div>
</div>
<div class="main">
  <div class="sidebar">
    <div class="sidebar-section">
      <div class="sidebar-title">📤 Upload File</div>
      <div class="drop-area" id="dropArea" onclick="document.getElementById('fileInput').click()">
        <i class="fas fa-cloud-upload-alt" style="font-size:22px;margin-bottom:6px;display:block"></i>
        Click ya file drag karo
        <input type="file" id="fileInput" style="display:none" multiple onchange="uploadFiles(this.files)">
      </div>
      <div class="progress-bar" id="progressBar"><div class="progress-fill" id="progressFill"></div></div>
    </div>
    <div class="sidebar-section">
      <div class="sidebar-title">🌐 URL se Download</div>
      <div class="url-row">
        <input class="inp url-inp" id="urlInput" placeholder="https://example.com/bot.py">
        <button class="btn btn-url" onclick="downloadFromUrl()"><i class="fas fa-download"></i></button>
      </div>
    </div>
    <div class="sidebar-section" style="display:flex;align-items:center;justify-content:space-between;padding:8px 14px;">
      <div class="sidebar-title" style="margin:0">📁 Files</div>
      <button class="btn btn-accent" style="padding:3px 8px;font-size:11px" onclick="refreshFiles()"><i class="fas fa-sync-alt"></i></button>
    </div>
    <div class="files-scroll">
      <table class="file-table">
        <thead><tr><th>Name</th><th>Size</th><th>Run</th></tr></thead>
        <tbody id="fileTableBody">{file_rows}</tbody>
      </table>
    </div>
  </div>
  <div class="editor-area">
    <div class="editor-toolbar">
      <input class="inp" id="newFilename" placeholder="filename.py" style="width:150px">
      <button class="btn btn-accent" onclick="newFile()"><i class="fas fa-file"></i> New</button>
      <button class="btn btn-accent" onclick="loadFile()"><i class="fas fa-folder-open"></i> Load</button>
      <button class="btn btn-run" onclick="runCurrentFile()"><i class="fas fa-play"></i> Run</button>
      <span class="current-file" id="currentFileLabel">No file open</span>
    </div>
    <div id="editor"></div>
    <div class="footer-bar">
      <button class="btn btn-primary" onclick="saveFile()"><i class="fas fa-save"></i> Save <span style="color:rgba(255,255,255,.5);font-size:11px">Ctrl+S</span></button>
      <button class="btn btn-danger" onclick="clearEditor()"><i class="fas fa-trash"></i> Clear</button>
    </div>
  </div>
</div>
<div class="toast" id="toast"></div>
<script>
var editor = ace.edit("editor");
editor.setTheme("ace/theme/one_dark");
editor.setShowPrintMargin(false);
editor.setFontSize(14);
editor.setOptions({{enableBasicAutocompletion:true,enableLiveAutocompletion:true,showLineNumbers:true,tabSize:4}});
editor.commands.addCommand({{name:'save',bindKey:{{win:'Ctrl-S',mac:'Command-S'}},exec:saveFile}});
var currentFilename = null;
var sid = "{sid}";
function toast(msg, type) {{
  type = type || 'success';
  var t = document.getElementById('toast');
  t.textContent = msg; t.className = 'toast '+type+' show';
  setTimeout(function(){{t.className='toast';}}, 2800);
}}
function setEditorMode(filename) {{
  var ext = (filename||'').split('.').pop().toLowerCase();
  var m={{py:'python',js:'javascript',ts:'typescript',html:'html',css:'css',json:'json',sh:'sh',bash:'sh',md:'markdown',yml:'yaml',yaml:'yaml',toml:'toml'}};
  editor.session.setMode(m[ext] ? "ace/mode/"+m[ext] : "ace/mode/text");
}}
function newFile() {{
  var fn = document.getElementById('newFilename').value.trim();
  if(!fn){{toast('Filename daalo!','error');return;}}
  currentFilename=fn; editor.setValue(''); setEditorMode(fn);
  document.getElementById('currentFileLabel').textContent='📝 '+fn+' (new)';
  toast('New file: '+fn,'info');
}}
function loadFile() {{
  var fn = document.getElementById('newFilename').value.trim();
  if(!fn){{toast('Filename daalo!','error');return;}}
  fetch('/fm/'+sid+'/read?file='+encodeURIComponent(fn))
    .then(function(r){{return r.json();}})
    .then(function(d){{
      if(d.success){{
        currentFilename=fn; editor.setValue(d.content,-1); setEditorMode(fn);
        document.getElementById('currentFileLabel').textContent='📂 '+fn;
        toast('Loaded: '+fn);
      }} else toast(d.error||'File not found','error');
    }}).catch(function(e){{toast('Error: '+e,'error');}});
}}
function saveFile() {{
  if(!currentFilename){{toast('Pehle file name daalo!','error');return;}}
  fetch('/fm/'+sid+'/save',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{filename:currentFilename,content:editor.getValue()}})}})
    .then(function(r){{return r.json();}})
    .then(function(d){{
      if(d.success){{document.getElementById('currentFileLabel').textContent='✅ '+currentFilename;toast('Saved: '+currentFilename);refreshFiles();}}
      else toast(d.error||'Save failed','error');
    }}).catch(function(e){{toast('Error: '+e,'error');}});
}}
function runCurrentFile() {{
  if(!currentFilename){{toast('Pehle file save karo!','error');return;}}
  runFile(currentFilename);
}}
function runFile(filename) {{
  fetch('/fm/'+sid+'/run',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{filename:filename}})}})
    .then(function(r){{return r.json();}})
    .then(function(d){{
      if(d.success) toast('▶ Running: '+filename+' | Telegram check karo','info');
      else toast(d.error||'Run failed','error');
    }}).catch(function(e){{toast('Error: '+e,'error');}});
}}
function clearEditor() {{editor.setValue('');currentFilename=null;document.getElementById('currentFileLabel').textContent='No file open';}}
function refreshFiles() {{
  fetch('/fm/'+sid+'/list').then(function(r){{return r.json();}}).then(function(d){{
    if(!d.success) return;
    var tbody=document.getElementById('fileTableBody');
    if(!d.files.length){{tbody.innerHTML='<tr><td colspan="3" style="color:#666;text-align:center;padding:20px">No files yet</td></tr>';return;}}
    tbody.innerHTML=d.files.map(function(f){{
      return '<tr><td style="cursor:pointer" onclick="loadByName(\\''+f.name+'\\')"><span class="icon">📄</span>'+f.name+'</td><td>'+f.size+'</td><td><button onclick="event.stopPropagation();runFile(\\''+f.name+'\\');" class="btn btn-run">▶</button></td></tr>';
    }}).join('');
  }});
}}
function loadByName(name) {{
  document.getElementById('newFilename').value = name;
  loadFile();
}}
function uploadFiles(files) {{
  if(!files.length) return;
  var bar=document.getElementById('progressBar'), fill=document.getElementById('progressFill');
  bar.style.display='block'; fill.style.width='0%';
  var uploaded=0, total=files.length;
  Array.from(files).forEach(function(file){{
    var fd=new FormData(); fd.append('file',file);
    fetch('/fm/'+sid+'/upload',{{method:'POST',body:fd}})
      .then(function(r){{return r.json();}})
      .then(function(d){{
        uploaded++; fill.style.width=(uploaded/total*100)+'%';
        if(d.success) toast('✅ Uploaded: '+d.filename);
        else toast(d.error||'Upload failed','error');
        if(uploaded===total){{setTimeout(function(){{bar.style.display='none';}},1000);refreshFiles();}}
      }}).catch(function(e){{toast('Error: '+e,'error');}});
  }});
}}
function downloadFromUrl() {{
  var url = document.getElementById('urlInput').value.trim();
  if(!url){{toast('URL daalo!','error');return;}}
  toast('Downloading...','info');
  fetch('/fm/'+sid+'/urldownload',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{url:url}})}})
    .then(function(r){{return r.json();}})
    .then(function(d){{
      if(d.success){{toast('✅ Downloaded: '+d.filename);document.getElementById('urlInput').value='';refreshFiles();}}
      else toast(d.error||'Download failed','error');
    }}).catch(function(e){{toast('Error: '+e,'error');}});
}}
var dropArea=document.getElementById('dropArea');
dropArea.addEventListener('dragover',function(e){{e.preventDefault();dropArea.classList.add('drag');}});
dropArea.addEventListener('dragleave',function(){{dropArea.classList.remove('drag');}});
dropArea.addEventListener('drop',function(e){{e.preventDefault();dropArea.classList.remove('drag');uploadFiles(e.dataTransfer.files);}});
</script></body></html>"""

@app.route("/fm/<sid>/save", methods=["POST"])
def fm_save_file(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return jsonify({"success": False, "error": "Session expired"})
    user_id = edit_sessions[sid]["user_id"]
    user_dir = get_user_directory(user_id)
    try:
        data = request.get_json()
        filename = os.path.basename((data.get("filename") or "").strip())
        content = data.get("content", "")
        if not filename:
            return jsonify({"success": False, "error": "Filename missing"})
        save_path = os.path.join(user_dir, filename)
        if not os.path.abspath(save_path).startswith(os.path.abspath(user_dir)):
            return jsonify({"success": False, "error": "Unauthorized path"})
        os.makedirs(user_dir, exist_ok=True)
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"[FM-SAVE] user={user_id} file={filename}")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route("/fm/<sid>/read")
def fm_read_file(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return jsonify({"success": False, "error": "Session expired"})
    user_id = edit_sessions[sid]["user_id"]
    user_dir = get_user_directory(user_id)
    filename = os.path.basename((request.args.get("file") or "").strip())
    if not filename:
        return jsonify({"success": False, "error": "Filename missing"})
    file_path = os.path.join(user_dir, filename)
    if not os.path.abspath(file_path).startswith(os.path.abspath(user_dir)):
        return jsonify({"success": False, "error": "Unauthorized"})
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return jsonify({"success": True, "content": f.read()})
    except FileNotFoundError:
        return jsonify({"success": False, "error": f"'{filename}' not found"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route("/fm/<sid>/upload", methods=["POST"])
def fm_upload_web(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return jsonify({"success": False, "error": "Session expired"})
    user_id = edit_sessions[sid]["user_id"]
    user_dir = get_user_directory(user_id)
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file"})
    file = request.files["file"]
    filename = os.path.basename((file.filename or "file").strip())
    if not filename:
        filename = f"file_{uuid.uuid4().hex[:6]}"
    save_path = os.path.join(user_dir, filename)
    if not os.path.abspath(save_path).startswith(os.path.abspath(user_dir)):
        return jsonify({"success": False, "error": "Unauthorized"})
    try:
        os.makedirs(user_dir, exist_ok=True)
        file.save(save_path)
        if filename.endswith(".zip"):
            with zipfile.ZipFile(save_path, 'r') as zf:
                zf.extractall(user_dir)
            os.remove(save_path)
            return jsonify({"success": True, "filename": filename + " (extracted)"})
        logger.info(f"[FM-WEB-UPLOAD] user={user_id} file={filename}")
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route("/fm/<sid>/urldownload", methods=["POST"])
def fm_url_download(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return jsonify({"success": False, "error": "Session expired"})
    user_id = edit_sessions[sid]["user_id"]
    user_dir = get_user_directory(user_id)
    try:
        data = request.get_json()
        url = (data.get("url") or "").strip()
        if not url:
            return jsonify({"success": False, "error": "URL missing"})
        filename = os.path.basename(url.split("?")[0]) or f"file_{uuid.uuid4().hex[:6]}.py"
        filename = filename.replace("..", "").strip()
        save_path = os.path.join(user_dir, filename)
        req = _urllib_req.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with _urllib_req.urlopen(req, timeout=30) as resp:
            content = resp.read()
        if len(content) > 20 * 1024 * 1024:
            return jsonify({"success": False, "error": "File too large (max 20MB)"})
        os.makedirs(user_dir, exist_ok=True)
        with open(save_path, 'wb') as f:
            f.write(content)
        logger.info(f"[FM-URL-DL] user={user_id} url={url} file={filename}")
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)[:150]})

@app.route("/fm/<sid>/list")
def fm_list_web(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return jsonify({"success": False, "error": "Session expired"})
    user_id = edit_sessions[sid]["user_id"]
    user_dir = get_user_directory(user_id)
    try:
        files = []
        for f in sorted(os.listdir(user_dir)):
            fp = os.path.join(user_dir, f)
            if os.path.isfile(fp):
                size = os.path.getsize(fp)
                files.append({"name": f, "size": f"{size/1024:.1f} KB" if size > 1024 else f"{size} B"})
        return jsonify({"success": True, "files": files})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route("/fm/<sid>/run", methods=["POST"])
def fm_run_file(sid):
    if sid not in edit_sessions or edit_sessions[sid].get("type") != "filemanager":
        return jsonify({"success": False, "error": "Session expired"})
    user_id = edit_sessions[sid]["user_id"]
    try:
        data = request.get_json()
        filename = os.path.basename((data.get("filename") or "").strip())
        if not filename:
            return jsonify({"success": False, "error": "Filename missing"})
        ext = os.path.splitext(filename)[1].lower()
        user_dir = get_user_directory(user_id)
        file_path = os.path.join(user_dir, filename)
        if not os.path.exists(file_path):
            return jsonify({"success": False, "error": "File not found"})
        if ext == ".py": cmd = f"python3 {file_path}"
        elif ext == ".js": cmd = f"node {file_path}"
        elif ext in (".sh", ".bash"): cmd = f"bash {file_path}"
        else: return jsonify({"success": False, "error": f"Cannot run {ext} files directly"})
        bot.send_message(user_id,
            f"▶️ *Running from File Manager*\n\n"
            f"◈ File: `{filename}`\n"
            f"◈ Cmd : `{cmd}`\n\n"
            f"🛑 Stop: `/stop`",
            parse_mode="Markdown"
        )
        session_id = str(uuid.uuid4())[:8]
        register_process(user_id, user_id, cmd)
        threading.Thread(target=run_cmd, args=(cmd, user_id, user_id, session_id), daemon=True).start()
        logger.info(f"[FM-RUN] user={user_id} file={filename}")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/')
def home():
    stats = get_system_stats()
    return f"""
<!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>THARMUX BOT v7.1</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<style>*{{margin:0;padding:0;box-sizing:border-box;}}body{{background:#0a0c0f;min-height:100vh;display:flex;justify-content:center;align-items:center;font-family:'Segoe UI',sans-serif;}}.card{{background:rgba(22,27,34,0.95);border-radius:24px;padding:40px;max-width:700px;width:90%;box-shadow:0 20px 40px rgba(0,0,0,0.5);border:1px solid rgba(255,255,255,0.05);}}.bot-icon{{width:90px;height:90px;margin:0 auto 20px;background:linear-gradient(135deg,#00d4ff,#0066ff);border-radius:24px;display:flex;align-items:center;justify-content:center;font-size:44px;color:white;}}.stats{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:30px 0;}}.stat{{background:rgba(255,255,255,0.03);border-radius:16px;padding:20px;text-align:center;border:1px solid rgba(255,255,255,0.05);}}.stat-val{{color:white;font-size:24px;font-weight:600;}}.stat-label{{color:#8b949e;font-size:12px;text-transform:uppercase;margin-bottom:8px;}}.bar{{width:100%;height:5px;background:rgba(255,255,255,0.1);border-radius:3px;overflow:hidden;margin-top:8px;}}.bar-fill{{height:100%;border-radius:3px;}}.cpu{{background:linear-gradient(90deg,#00d4ff,#0066ff);}}.mem{{background:linear-gradient(90deg,#00ff88,#00cc66);}}.dsk{{background:linear-gradient(90deg,#ff6b6b,#ff4757);}}.badge{{display:inline-block;padding:6px 18px;background:rgba(0,212,255,0.1);border:1px solid rgba(0,212,255,0.3);border-radius:50px;color:#00d4ff;font-size:13px;margin-top:8px;}}.btn-tg{{display:flex;align-items:center;justify-content:center;gap:10px;background:linear-gradient(135deg,#00d4ff,#0066ff);color:white;border:none;padding:14px 32px;border-radius:50px;text-decoration:none;font-size:15px;font-weight:600;margin-top:24px;width:100%;}}h1{{color:white;font-size:28px;text-align:center;}}p.sub{{color:#8b949e;text-align:center;font-size:13px;margin-top:30px;}}</style>
</head><body><div class="card">
<div class="bot-icon"><i class="fas fa-robot"></i></div>
<h1>THARMUX BOT v7.1</h1>
<div style="text-align:center"><div class="badge"><i class="fas fa-circle" style="color:#3fb950;font-size:9px"></i> ONLINE</div></div>
<div class="stats">
<div class="stat"><div class="stat-label">CPU</div><div class="stat-val">{stats['cpu']:.1f}%</div><div class="bar"><div class="bar-fill cpu" style="width:{stats['cpu']}%"></div></div></div>
<div class="stat"><div class="stat-label">MEMORY</div><div class="stat-val">{stats['memory']:.1f}%</div><div class="bar"><div class="bar-fill mem" style="width:{stats['memory']}%"></div></div></div>
<div class="stat"><div class="stat-label">DISK</div><div class="stat-val">{stats['disk']:.1f}%</div><div class="bar"><div class="bar-fill dsk" style="width:{stats['disk']}%"></div></div></div>
</div>
<a href="https://t.me/Advancesvouts_bot" class="btn-tg" target="_blank"><i class="fab fa-telegram-plane"></i> OPEN TELEGRAM BOT</a>
<p class="sub">⌬ Tharmux v7.1 — AI + Vault + Shell + File Install | @ROCKY_BHAI787</p>
</div></body></html>
"""

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat(), 'version': '7.0', 'ai': bool(GROQ_API_KEY), 'vault': bool(GITHUB_TOKEN)})

@app.route('/api/stats')
def api_stats():
    stats = get_system_stats()
    stats.update({
        'active_users': len(set(active_sessions.keys()) | set(processes.keys())),
        'active_sessions': sum(len(sess) for sess in active_sessions.values()),
        'total_admins': len(admins),
        'edit_sessions': len(edit_sessions),
        'ai_enabled': bool(GROQ_API_KEY),
        'vault_enabled': bool(GITHUB_TOKEN)
    })
    return jsonify(stats)

# ══════════════════════════════════════════
# ⌬ MAIN
# ══════════════════════════════════════════
if __name__ == "__main__":
    print("〆 Starting THARMUX v7.1 ⌬")
    print(f"◈ Main Admin: {MAIN_ADMIN_ID}")
    print(f"◈ AI: {'Enabled' if GROQ_API_KEY else 'Disabled'}")
    print(f"◈ Vault: {'Enabled' if GITHUB_TOKEN else 'Disabled'}")
    print(f"⚑ Web: http://0.0.0.0:{PORT}")

    if BOT_TOKEN == "BOT_TOKEN":
        print("❌ ERROR: Set BOT_TOKEN env variable!")
        exit(1)
    if not MAIN_ADMIN_ID:
        print("❌ ERROR: Set MAIN_ADMIN_ID env variable!")
        exit(1)

    fm_cleanup_temp()

    # ── GitHub Restore first (before load_data) ──
    if GITHUB_TOKEN and GITHUB_REPO:
        print("🔄 GitHub se data restore ho raha hai...")
        try:
            restore_all_from_github()
        except Exception as e:
            logger.error(f"[GH-RESTORE] Startup restore failed: {e}")
            print(f"⚠️ Restore failed: {e}")

    load_data()
    schedule_github_backup()

    if not _STARTUP_RESTORED and GITHUB_TOKEN and GITHUB_REPO:
        print("🔄 Startup restore retry...")
        restore_all_from_github()
        load_data()
    print("✓ GitHub backup system ready!")

    def run_flask():
        try:
            print(f"⚑ Flask on port {PORT}...")
            app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False, threaded=True)
        except Exception as e:
            logger.error(f"Flask error: {e}")
            time.sleep(5)
            run_flask()

    def run_bot():
        print("〆 Starting Telegram bot...")
        while True:
            try:
                bot.infinity_polling(timeout=60, long_polling_timeout=60, skip_pending=True)
            except Exception as e:
                logger.error(f"Bot error: {e}")
                add_system_alert("ERROR", f"Bot error: {str(e)[:80]}")
                time.sleep(5)

    flask_thread = threading.Thread(target=run_flask, daemon=True)
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    flask_thread.start()
    bot_thread.start()
    add_system_alert("INFO", "Tharmux v7.1 started")

    # Cloudflared tunnel — background mein start karo
    tunnel_thread = threading.Thread(
        target=start_cloudflared_tunnel,
        args=(PORT, MAIN_ADMIN_ID),
        daemon=True
    )
    tunnel_thread.start()

    def _delayed_resume():
        time.sleep(8)
        try:
            resume_all_processes()
        except Exception as e:
            logger.error(f"[PROC-RESUME] Error: {e}")

    threading.Thread(target=_delayed_resume, daemon=True, name="proc_resume").start()

    try:
        while True:
            time.sleep(60)
            current_time = time.time()
            for sid in list(edit_sessions.keys()):
                if current_time - edit_sessions[sid].get('timestamp', 0) > 3600:
                    edit_sessions.pop(sid, None)
            stats = get_system_stats()
            if stats['cpu'] > 80:
                add_system_alert("WARNING", f"High CPU: {stats['cpu']:.1f}%")
            if stats['memory'] > 80:
                add_system_alert("WARNING", f"High Memory: {stats['memory']:.1f}%")
            if stats['disk'] > 90:
                add_system_alert("WARNING", f"Low Disk: {stats['disk']:.1f}%")
    except KeyboardInterrupt:
        print("\n〆 Shutting down...")
        save_data()
