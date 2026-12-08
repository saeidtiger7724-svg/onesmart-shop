#!/usr/bin/env python3
from pathlib import Path
from datetime import datetime
import hashlib
import os
import shutil
import stat
import urllib.request

BOT = Path("/root/vpn_bot.py")
MODULE = Path("/root/onenet_support_bridge.py")
MODULE_URL = "https://raw.githubusercontent.com/saeidtiger7724-svg/onesmart-shop/feature/onenet-support-chat/server/onenet_support_bridge.py"

def once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count}")
    return src.replace(old, new, 1)

if not BOT.is_file():
    raise SystemExit("ERROR: /root/vpn_bot.py not found")

raw = urllib.request.urlopen(MODULE_URL, timeout=20).read()
module_text = raw.decode("utf-8")
compile(module_text, str(MODULE), "exec")

source = BOT.read_text(encoding="utf-8")
original_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()

if "from onenet_support_bridge import start_support, handle_support_text" in source:
    raise SystemExit("SKIP: support bridge import already exists")

source = once(
    source,
    "import html as html_mod\n",
    "import html as html_mod\nfrom onenet_support_bridge import start_support, handle_support_text\n",
    "module import",
)

old_cmd = '''@bot.message_handler(commands=['support'])
def cmd_support(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💬 چت با پشتیبانی", url=f"https://t.me/{SUPPORT_USERNAME}"))
    bot.send_message(message.chat.id, "📞 برای پشتیبانی:", reply_markup=markup)
'''
new_cmd = '''@bot.message_handler(commands=['support'])
def cmd_support(message):
    start_support(bot, message.chat.id, message.from_user)
'''
source = once(source, old_cmd, new_cmd, "support command")

source = once(
    source,
    "    register_user(message.from_user)\n\n    try:",
    "    register_user(message.from_user)\n\n"
    "    args = message.text.split()\n"
    "    if len(args) > 1 and args[1] == 'support':\n"
    "        start_support(bot, message.chat.id, message.from_user)\n"
    "        return\n\n"
    "    try:",
    "start deep link",
)

source = once(
    source,
    "        user_id = call.from_user.id\n\n        # ===== WALLET CALLBACKS =====",
    "        user_id = call.from_user.id\n\n"
    "        if call.data == 'open_support':\n"
    "            start_support(bot, chat_id, call.from_user)\n"
    "            bot.answer_callback_query(call.id)\n"
    "            return\n\n"
    "        # ===== WALLET CALLBACKS =====",
    "support callback",
)

support_button = 'url=f"https://t.me/{SUPPORT_USERNAME}"'
button_count = source.count(support_button)
if button_count < 2:
    raise RuntimeError(f"support buttons: expected at least 2, found {button_count}")
source = source.replace(support_button, 'callback_data="open_support"')

source = source.replace(
    'markup.add(types.InlineKeyboardButton("💬 پیام به پشتیبانی", url=f"{support_url}?text={msg}"))',
    'markup.add(types.InlineKeyboardButton("💬 پیام به پشتیبانی", callback_data="open_support"))',
)
source = source.replace(
    'markup.add(types.InlineKeyboardButton("💬 پیام به پشتیبانی", url=support_url))',
    'markup.add(types.InlineKeyboardButton("💬 پیام به پشتیبانی", callback_data="open_support"))',
)
source = source.replace(
    'url="https://t.me/onenet_supporter"',
    'url="https://t.me/onenet_vpn_bot?start=support"',
)
source = source.replace("@onenet_supporter", "/support")

source = once(
    source,
    "    if text.startswith('/'):\n        return\n\n    if user_id == ADMIN_ID:\n        return",
    "    if handle_support_text(bot, message):\n        return\n\n"
    "    if text.startswith('/'):\n        return\n\n"
    "    if user_id == ADMIN_ID:\n        return",
    "support message routing",
)

compile(source, str(BOT), "exec")
compile(module_text, str(MODULE), "exec")

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
backup_dir = Path("/root/onenet-bot-backups")
backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
backup = backup_dir / f"vpn_bot.py.{stamp}.{original_hash[:12]}.bak"
shutil.copy2(BOT, backup)

module_tmp = MODULE.with_suffix(".py.tmp")
module_tmp.write_text(module_text, encoding="utf-8")
os.chmod(module_tmp, 0o600)
os.replace(module_tmp, MODULE)

bot_tmp = BOT.with_suffix(".py.support.tmp")
bot_tmp.write_text(source, encoding="utf-8")
os.chmod(bot_tmp, stat.S_IMODE(BOT.stat().st_mode))
os.replace(bot_tmp, BOT)

print("SUPPORT_MODULE: INSTALLED")
print("BOT_SOURCE_PATCH: APPLIED")
print("PYTHON_SYNTAX: PASS")
print("BACKUP_CREATED: YES")
print("BACKUP_PATH:", backup)
print("BOT_TOKEN_ORIGINAL_LINE: PRESERVED")
print("DATABASE_CHANGED: NO")
print("SERVICE_RESTARTED: NO")
