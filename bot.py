import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import json
import os
import shutil
import threading
import time
from datetime import datetime

# === KONFIGURASI ===
API_TOKEN = os.environ.get("BOT_TOKEN")
CHANNEL_ID = -1002930129168
LOG_ADMIN_CHANNEL = -1002824448972
FORCE_GROUP = -1003020506330
ADMIN_ID = int(os.environ.get("ADMIN_ID"))
bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

# === DATABASE USER ===
try:
    with open("users.json", "r") as f:
        users = json.load(f)
except:
    users = {}

def save_users():
    with open("users.json", "w") as f:
        json.dump(users, f, indent=2)

# === SETTINGS BOT ===
try:
    with open("settings.json", "r") as f:
        settings = json.load(f)
except:
    settings = {"rules": "Belum ada rules.", "info": "Belum ada info.",
                "triggers": ["#curhat"], "badwords": []}

def save_settings():
    with open("settings.json", "w") as f:
        json.dump(settings, f, indent=2)

# === LIMITS MEMBER/VIP ===
try:
    with open("limits.json", "r") as f:
        limits = json.load(f)
except:
    limits = {
        "member": {"cost_per_msg": 1, "daily_limit": 5},
        "vip": {"cost_per_msg": 1, "daily_limit": 20}
    }

def save_limits():
    with open("limits.json", "w") as f:
        json.dump(limits, f, indent=2)

# === DAILY COUNTER ===
try:
    with open("daily.json", "r") as f:
        daily_count = json.load(f)
except:
    daily_count = {}

def save_daily():
    with open("daily.json", "w") as f:
        json.dump(daily_count, f, indent=2)

def reset_daily_if_newday(uid):
    now = datetime.now()
    reset_hour = settings.get("reset_hour", 0)
    reset_date = now.strftime("%Y-%m-%d")

    if uid not in daily_count:
        daily_count[uid] = {"date": reset_date, "count": 0}
        save_daily()
        return

    last_date = daily_count[uid]["date"]
    last_day = datetime.strptime(last_date, "%Y-%m-%d")
    reset_time_today = datetime(now.year, now.month, now.day, reset_hour)

    # Reset kalau: sudah melewati jam reset + beda hari
    if now >= reset_time_today and (last_date != reset_date or last_day < reset_time_today):
        daily_count[uid] = {"date": reset_date, "count": 0}
        save_daily()

# === FORCE-SUB CHECK ===
def is_joined_group(user_id):
    try:
        member = bot.get_chat_member(FORCE_GROUP, user_id)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

# === MENU USER ===
def menu_user(uid):
    u = users[uid]
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("👤 User Info", callback_data="userinfo"),
        InlineKeyboardButton("📜 Rules", callback_data="rules")
    )
    kb.add(InlineKeyboardButton("ℹ️ Info Channel", callback_data="info"))
    if u["status"] == "non-member":
        kb.add(InlineKeyboardButton("⭐ Join Member", callback_data="join_info"))
    elif u["status"] == "member":
        kb.add(InlineKeyboardButton("⭐ Member Aktif", callback_data="join_info"))
    elif u["status"] == "vip":
        kb.add(InlineKeyboardButton("💎 VIP Aktif", callback_data="join_info"))

    if int(uid) == ADMIN_ID:
        kb.add(InlineKeyboardButton("🛠️ Admin Panel", callback_data="admin_menu"))

    return kb

# === MENU ADMIN ===
def menu_admin():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("📊 Statistik", callback_data="adm_stats"),
        InlineKeyboardButton("➕ Tambah Koin", callback_data="adm_addcoin")
    )
    kb.add(
        InlineKeyboardButton("🛠️ Atur Status", callback_data="adm_setstatus"),
        InlineKeyboardButton("🚫 Ban/Unban", callback_data="adm_ban")
    )
    kb.add(
        InlineKeyboardButton("📜 Rules & Info", callback_data="adm_rulesinfo"),
        InlineKeyboardButton("🎯 Trigger", callback_data="adm_trigger")
    )
    kb.add(
        InlineKeyboardButton("🚷 Kata Kasar", callback_data="adm_badword"),
        InlineKeyboardButton("📢 Broadcast", callback_data="adm_broadcast")
    )
    kb.add(
        InlineKeyboardButton("⚙️ Member Setting", callback_data="adm_memset"),
        InlineKeyboardButton("⚙️ VIP Setting", callback_data="adm_vipset")
    )
    kb.add(
        InlineKeyboardButton("⏰ Set Reset Daily", callback_data="adm_setreset")
    )
    kb.add(
        InlineKeyboardButton("✍️ Set Welcome", callback_data="adm_setwelcome")
    )
    kb.add(InlineKeyboardButton("⬅️ Back", callback_data="menu_user"))
    return kb

# === PENDING ACTION STORAGE ===
pending_action = {}

# === START COMMAND ===
@bot.message_handler(commands=["start"])
def start(msg):
    uid = str(msg.from_user.id)
    if uid not in users:
        users[uid] = {
            "id": uid,
            "username": msg.from_user.username,
            "status": "non-member",
            "coin": 0,
            "banned": False
        }
        save_users()

    # kalau user belum join group wajib
    if not is_joined_group(msg.from_user.id):
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("📌 Join Group Wajib", url="https://t.me/kawanbarugr"))
        bot.send_message(msg.chat.id, "⚠ Kamu harus join group dulu sebelum bisa menggunakan bot.", reply_markup=kb)
        return

    # ambil welcome message custom
    welcome_msg = settings.get("welcome_msg", "Halo {mention}, selamat datang di bot!")
    username = f"@{msg.from_user.username}" if msg.from_user.username else msg.from_user.full_name
    coin = users[uid]["coin"]

    # replace placeholder
    text = (welcome_msg
        .replace("{user_id}", uid)
        .replace("{fullname}", msg.from_user.full_name or "")
        .replace("{fname}", msg.from_user.first_name or "")
        .replace("{lname}", msg.from_user.last_name or "")
        .replace("{username}", username)
        .replace("{mention}", f"<a href='tg://user?id={uid}'>User</a>")
        .replace("{time}", str(datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        .replace("{coin}", str(coin))
        .replace("{status}", users[uid]["status"])
    )

    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("📋 Menu Utama", callback_data="menu_user"))
    bot.send_message(msg.chat.id, text, reply_markup=kb, parse_mode="HTML")

# === USER CALLBACK ===
@bot.callback_query_handler(func=lambda c: c.data=="menu_user")
def open_menu(c):
    bot.edit_message_text("🔰 Menu Utama:", c.message.chat.id, c.message.id,
                          reply_markup=menu_user(str(c.from_user.id)))

@bot.callback_query_handler(func=lambda c: c.data=="userinfo")
def userinfo(c):
    u = users[str(c.from_user.id)]
    txt = f"""
<b>👤 User Info</b>
ID: {u['id']}
Username: @{u['username']}
Status: {u['status']}
Koin: {u['coin']}
"""
    bot.edit_message_text(txt, c.message.chat.id, c.message.id,
                          reply_markup=menu_user(str(c.from_user.id)))

@bot.callback_query_handler(func=lambda c: c.data=="join_info")
def join_info(c):
    u = users[str(c.from_user.id)]
    if u["status"] == "non-member":
        bot.send_message(c.message.chat.id, "⭐ Untuk join member, hubungi admin.",
                         reply_markup=InlineKeyboardMarkup().add(
                             InlineKeyboardButton("💬 Chat Admin", url=f"tg://user?id={ADMIN_ID}")
                         ))
    elif u["status"] == "member":
        bot.answer_callback_query(c.id, "Kamu sudah Member aktif.")
    elif u["status"] == "vip":
        bot.answer_callback_query(c.id, "Kamu sudah VIP aktif.")

@bot.callback_query_handler(func=lambda c: c.data=="rules")
def show_rules(c):
    bot.send_message(c.message.chat.id, f"📜 Rules:\n\n{settings['rules']}")

@bot.callback_query_handler(func=lambda c: c.data=="info")
def show_info(c):
    bot.send_message(c.message.chat.id, f"ℹ️ Info Channel:\n\n{settings['info']}")

# === ADMIN CALLBACK (buka menu admin) ===
@bot.callback_query_handler(func=lambda c: c.data=="admin_menu")
def admin_menu_cb(c):
    if c.from_user.id != ADMIN_ID: return
    bot.edit_message_text("🛠️ Admin Panel:", c.message.chat.id, c.message.id, reply_markup=menu_admin())

# === ADMIN FEATURE CALLBACKS ===

@bot.callback_query_handler(func=lambda c: c.data=="adm_stats")
def adm_stats(c):
    if c.from_user.id != ADMIN_ID: return
    total = len(users)
    member = sum(1 for u in users.values() if u["status"]=="member")
    vip = sum(1 for u in users.values() if u["status"]=="vip")
    banned = sum(1 for u in users.values() if u["banned"])
    txt = f"""
📊 Statistik Bot
👥 Total User: {total}
⭐ Member: {member}
💎 VIP: {vip}
🚫 Banned: {banned}
"""
    bot.edit_message_text(txt, c.message.chat.id, c.message.id, reply_markup=menu_admin())

@bot.callback_query_handler(func=lambda c: c.data=="adm_addcoin")
def adm_addcoin(c):
    if c.from_user.id != ADMIN_ID: return
    bot.send_message(c.message.chat.id, "💰 Masukkan ID user yang mau ditambah koin:")
    pending_action[c.from_user.id] = {"action": "addcoin_id"}

@bot.callback_query_handler(func=lambda c: c.data=="adm_setstatus")
def adm_setstatus(c):
    if c.from_user.id != ADMIN_ID: return
    bot.send_message(c.message.chat.id, "🛠️ Masukkan ID user untuk atur status:")
    pending_action[c.from_user.id] = {"action": "setstatus_id"}

@bot.callback_query_handler(func=lambda c: c.data=="adm_ban")
def adm_ban(c):
    if c.from_user.id != ADMIN_ID: return
    bot.send_message(c.message.chat.id, "🚫 Masukkan ID user untuk Ban/Unban:")
    pending_action[c.from_user.id] = {"action": "ban_id"}

@bot.callback_query_handler(func=lambda c: c.data=="adm_rulesinfo")
def adm_rulesinfo(c):
    if c.from_user.id != ADMIN_ID: return
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("✏️ Edit Rules", callback_data="edit_rules"),
           InlineKeyboardButton("✏️ Edit Info", callback_data="edit_info"))
    kb.add(InlineKeyboardButton("⬅️ Back", callback_data="admin_menu"))
    bot.edit_message_text("📜 Atur Rules & Info:", c.message.chat.id, c.message.id, reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data in ["edit_rules","edit_info"])
def edit_text(c):
    if c.from_user.id != ADMIN_ID: return
    if c.data=="edit_rules":
        bot.send_message(c.message.chat.id, "Kirim teks rules baru:")
        pending_action[c.from_user.id] = {"action":"set_rules"}
    else:
        bot.send_message(c.message.chat.id, "Kirim teks info channel baru:")
        pending_action[c.from_user.id] = {"action":"set_info"}

@bot.callback_query_handler(func=lambda c: c.data=="adm_trigger")
def adm_trigger(c):
    if c.from_user.id != ADMIN_ID: return
    lst = "\n".join(settings["triggers"]) or "(kosong)"
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("➕ Tambah", callback_data="trigger_add"),
           InlineKeyboardButton("➖ Hapus", callback_data="trigger_del"))
    kb.add(InlineKeyboardButton("⬅️ Back", callback_data="admin_menu"))
    bot.edit_message_text(f"🎯 Trigger aktif:\n{lst}", c.message.chat.id, c.message.id, reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data in ["trigger_add","trigger_del"])
def trigger_action(c):
    if c.from_user.id != ADMIN_ID: return
    if c.data=="trigger_add":
        bot.send_message(c.message.chat.id,"Kirim trigger baru:")
        pending_action[c.from_user.id] = {"action":"add_trigger"}
    else:
        bot.send_message(c.message.chat.id,"Kirim trigger yang mau dihapus:")
        pending_action[c.from_user.id] = {"action":"del_trigger"}

@bot.callback_query_handler(func=lambda c: c.data=="adm_badword")
def adm_badword(c):
    if c.from_user.id != ADMIN_ID: return
    lst = "\n".join(settings["badwords"]) or "(kosong)"
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("➕ Tambah", callback_data="bad_add"),
           InlineKeyboardButton("➖ Hapus", callback_data="bad_del"))
    kb.add(InlineKeyboardButton("⬅️ Back", callback_data="admin_menu"))
    bot.edit_message_text(f"🚷 Kata larangan:\n{lst}", c.message.chat.id, c.message.id, reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data in ["bad_add","bad_del"])
def bad_action(c):
    if c.from_user.id != ADMIN_ID: return
    if c.data=="bad_add":
        bot.send_message(c.message.chat.id,"Kirim kata larangan baru:")
        pending_action[c.from_user.id] = {"action":"bad_add"}
    else:
        bot.send_message(c.message.chat.id,"Kirim kata larangan yang mau dihapus:")
        pending_action[c.from_user.id] = {"action":"bad_del"}

@bot.callback_query_handler(func=lambda c: c.data=="adm_broadcast")
def adm_broadcast(c):
    if c.from_user.id != ADMIN_ID: return
    bot.send_message(c.message.chat.id,"📢 Ketik pesan broadcast:")
    pending_action[c.from_user.id] = {"action":"broadcast"}

@bot.callback_query_handler(func=lambda c: c.data in ["adm_memset","adm_vipset"])
def adm_limit_menu(c):
    if c.from_user.id != ADMIN_ID: return
    status = "member" if c.data=="adm_memset" else "vip"
    data = limits[status]
    txt = f"""
⚙️ Setting {status.upper()}:

🔑 Biaya per Pesan: {data['cost_per_msg']}
📩 Limit Harian: {data['daily_limit']}
"""
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("✏️ Ubah Biaya Pesan", callback_data=f"setmin_{status}"),
           InlineKeyboardButton("✏️ Ubah Limit Harian", callback_data=f"setlimit_{status}"))
    kb.add(InlineKeyboardButton("⬅️ Back", callback_data="admin_menu"))
    bot.edit_message_text(txt, c.message.chat.id, c.message.id, reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("setmin_") or c.data.startswith("setlimit_"))
def adm_limit_edit(c):
    if c.from_user.id != ADMIN_ID: return
    if c.data.startswith("setmin_"):
        status = c.data.split("_")[1]
        bot.send_message(c.message.chat.id, f"Masukkan biaya per pesan untuk {status.upper()}:")
        pending_action[c.from_user.id] = {"action":"setmin","status":status}
    else:
        status = c.data.split("_")[1]
        bot.send_message(c.message.chat.id, f"Masukkan limit harian pesan untuk {status.upper()}:")
        pending_action[c.from_user.id] = {"action":"setlimit","status":status}

@bot.callback_query_handler(func=lambda c: c.data=="adm_setreset")
def adm_setreset(c):
    if c.from_user.id != ADMIN_ID: return
    bot.send_message(c.message.chat.id, "⏰ Masukkan jam reset harian (0-23):")
    pending_action[c.from_user.id] = {"action": "set_reset_hour"}

# === SET WELCOME MESSAGE ===
@bot.callback_query_handler(func=lambda c: c.data == "adm_setwelcome")
def adm_setwelcome(c):
    if c.from_user.id != ADMIN_ID: 
        return
    current = settings.get("welcome_msg", "(belum ada)")
    text = (
        "📩 *Set Welcome Message*\n\n"
        "Atur pesan sambutan otomatis ketika user mengetik /start.\n\n"
        "🔑 *Placeholder yang bisa dipakai:*\n"
        "{user_id}, {fullname}, {fname}, {lname}, {username}, {mention}, {time}, {coin}\n\n"
        f"📌 *Teks saat ini:*\n{current}\n\n"
        "_Kirim teks baru untuk mengganti, atau ketik 'Batal' untuk membatalkan._"
    )
    bot.send_message(c.message.chat.id, text, parse_mode="HTML")
    pending_action[c.from_user.id] = {"action": "set_welcome"}

# === HANDLER INPUT ADMIN GLOBAL ===
@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID and m.from_user.id in pending_action)
def admin_input_all(m):
    act = pending_action[m.from_user.id]

    # ADD COIN
    if act["action"] == "addcoin_id":
        pending_action[m.from_user.id] = {"action": "addcoin_amount", "uid": m.text}
        bot.send_message(m.chat.id, "Masukkan jumlah koin:")
    elif act["action"] == "addcoin_amount":
        uid = act["uid"]
        if uid in users:
            try:
                amt = int(m.text)
                users[uid]["coin"] += amt
                save_users()
                bot.send_message(m.chat.id, f"✅ {amt} koin ditambahkan ke {uid}.")
                bot.send_message(uid, f"💰 Koin kamu bertambah {amt}, total sekarang {users[uid]['coin']}.")
            except:
                bot.send_message(m.chat.id, "❌ Jumlah koin tidak valid.")
        else:
            bot.send_message(m.chat.id, "❌ User tidak ditemukan.")
        pending_action.pop(m.from_user.id, None)

    elif act["action"] == "set_welcome":
        new_text = m.text.strip()
        if new_text.lower() == "batal":
            bot.send_message(m.chat.id, "❌ Batal ubah welcome message.")
        else:
            settings["welcome_msg"] = new_text
            save_settings()
            bot.send_message(m.chat.id, "✅ Welcome message berhasil diperbarui!")
        pending_action.pop(m.from_user.id, None)

    # SET STATUS
    elif act["action"] == "setstatus_id":
        uid = m.text.strip()
        if uid not in users:
            bot.send_message(m.chat.id, "❌ User tidak ditemukan.")
            pending_action.pop(m.from_user.id, None)
        else:
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(
                InlineKeyboardButton("❌ Non-Member", callback_data=f"setstatus_non_{uid}"),
                InlineKeyboardButton("⭐ Member", callback_data=f"setstatus_member_{uid}"),
                InlineKeyboardButton("💎 VIP", callback_data=f"setstatus_vip_{uid}")
            )
            kb.add(InlineKeyboardButton("⬅️ Back", callback_data="admin_menu"))
            bot.send_message(m.chat.id, f"Pilih status baru untuk {uid}:", reply_markup=kb)
            pending_action.pop(m.from_user.id, None)

# === SET RESET HOUR ===
    elif act["action"] == "set_reset_hour":
        try:
            hour = int(m.text)
            if 0 <= hour <= 23:
                settings["reset_hour"] = hour
                save_settings()
                bot.send_message(m.chat.id, f"✅ Jam reset harian diubah ke {hour}:00 WIB.")
            else:
                bot.send_message(m.chat.id, "❌ Jam harus antara 0-23.")
        except:
            bot.send_message(m.chat.id, "❌ Input tidak valid, harus angka.")
        pending_action.pop(m.from_user.id, None)

    # BAN / UNBAN
    elif act["action"] == "ban_id":
        uid = m.text.strip()
        if uid not in users:
            bot.send_message(m.chat.id, "❌ User tidak ditemukan.")
            pending_action.pop(m.from_user.id, None)
        else:
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(
                InlineKeyboardButton("🚫 Ban", callback_data=f"ban_do_{uid}"),
                InlineKeyboardButton("✅ Unban", callback_data=f"unban_do_{uid}")
            )
            kb.add(InlineKeyboardButton("⬅️ Back", callback_data="admin_menu"))
            bot.send_message(m.chat.id, f"Pilih aksi untuk {uid}:", reply_markup=kb)
            pending_action.pop(m.from_user.id, None)

    # RULES & INFO
    elif act["action"]=="set_rules":
        settings["rules"] = m.text
        save_settings()
        bot.send_message(m.chat.id, "✅ Rules berhasil diubah.")
        pending_action.pop(m.from_user.id,None)
    elif act["action"]=="set_info":
        settings["info"] = m.text
        save_settings()
        bot.send_message(m.chat.id, "✅ Info channel berhasil diubah.")
        pending_action.pop(m.from_user.id,None)

    # TRIGGER
    elif act["action"]=="add_trigger":
        settings["triggers"].append(m.text)
        save_settings()
        bot.send_message(m.chat.id,"✅ Trigger ditambahkan.")
        pending_action.pop(m.from_user.id,None)
    elif act["action"]=="del_trigger":
        if m.text in settings["triggers"]:
            settings["triggers"].remove(m.text)
            save_settings()
            bot.send_message(m.chat.id,"✅ Trigger dihapus.")
        else:
            bot.send_message(m.chat.id,"❌ Trigger tidak ditemukan.")
        pending_action.pop(m.from_user.id,None)

    # BADWORDS
    elif act["action"]=="bad_add":
        settings["badwords"].append(m.text.lower())
        save_settings()
        bot.send_message(m.chat.id,"✅ Kata larangan ditambahkan.")
        pending_action.pop(m.from_user.id,None)
    elif act["action"]=="bad_del":
        if m.text.lower() in settings["badwords"]:
            settings["badwords"].remove(m.text.lower())
            save_settings()
            bot.send_message(m.chat.id,"✅ Kata larangan dihapus.")
        else:
            bot.send_message(m.chat.id,"❌ Kata tidak ada di list.")
        pending_action.pop(m.from_user.id,None)

    # BROADCAST
    elif act["action"]=="broadcast":
        sent, fail = 0, 0
        for uid in list(users.keys()):
            try:
                bot.send_message(uid, f"📢 Broadcast:\n\n{m.text}")
                sent += 1
            except:
                fail += 1
        bot.send_message(m.chat.id, f"✅ Broadcast selesai. Terkirim: {sent}, Gagal: {fail}")
        pending_action.pop(m.from_user.id,None)

    # MEMBER/VIP SETTING
    elif act["action"] in ["setmin","setlimit"]:
        try:
            val = int(m.text)
            status = act["status"]
            if act["action"]=="setmin":
                limits[status]["cost_per_msg"] = val
                save_limits()
                bot.send_message(m.chat.id, f"✅ Biaya pesan {status.upper()} diubah ke {val}.")
            else:
                limits[status]["daily_limit"] = val
                save_limits()
                bot.send_message(m.chat.id, f"✅ Limit harian {status.upper()} diubah ke {val}.")
        except:
            bot.send_message(m.chat.id,"❌ Input harus angka.")
        pending_action.pop(m.from_user.id,None)

# === HANDLER SET STATUS ===
@bot.callback_query_handler(func=lambda c: c.data.startswith("setstatus_"))
def do_setstatus(c):
    if c.from_user.id != ADMIN_ID: return
    _, status, uid = c.data.split("_", 2)
    if uid in users:
        users[uid]["status"] = status
        save_users()
        bot.send_message(c.message.chat.id, f"✅ Status user {uid} diubah ke {status.upper()}")
        try:
            bot.send_message(uid, f"📢 Status kamu diubah menjadi {status.upper()}.")
        except: pass
    else:
        bot.send_message(c.message.chat.id, "❌ User tidak ditemukan.")

# === HANDLER BAN / UNBAN ===
@bot.callback_query_handler(func=lambda c: c.data.startswith("ban_do_") or c.data.startswith("unban_do_"))
def do_ban_unban(c):
    if c.from_user.id != ADMIN_ID: return
    if c.data.startswith("ban_do_"):
        uid = c.data.split("_", 2)[2]
        if uid in users:
            users[uid]["banned"] = True
            save_users()
            bot.send_message(c.message.chat.id, f"🚫 User {uid} berhasil di-Ban.")
            try:
                bot.send_message(uid, "🚫 Kamu telah di-Ban oleh admin.")
            except: pass
        else:
            bot.send_message(c.message.chat.id, "❌ User tidak ditemukan.")
    else:
        uid = c.data.split("_", 2)[2]
        if uid in users:
            users[uid]["banned"] = False
            save_users()
            bot.send_message(c.message.chat.id, f"✅ User {uid} berhasil di-Unban.")
            try:
                bot.send_message(uid, "✅ Kamu telah di-Unban oleh admin.")
            except: pass
        else:
            bot.send_message(c.message.chat.id, "❌ User tidak ditemukan.")

from datetime import datetime

# === HANDLER PESAN USER (Menfess) ===
@bot.message_handler(func=lambda m: True)
def user_msg(m):
    uid = str(m.from_user.id)
    if uid not in users:
        bot.reply_to(m, "⚠️ Kamu belum terdaftar, ketik /start dulu.")
        return
    u = users[uid]
    if u["banned"]:
        bot.reply_to(m, "🚫 Kamu dibanned, hubungi admin.")
        return

    # Kalau pesan dikirim di group FORCE_GROUP = bebas tanpa syarat
    if m.chat.id == FORCE_GROUP:
        return

    # Kalau pesan lewat bot (private chat) = harus member/vip
    if u["status"] not in ["member", "vip"]:
        bot.reply_to(m, "⚠️ Hanya member/vip yang bisa kirim menfess lewat bot.")
        return

    reset_daily_if_newday(uid)
    today_count = daily_count[uid]["count"]

    # Timestamp sekarang
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Ambil username/fullname
    username = f"@{m.from_user.username}" if m.from_user.username else m.from_user.full_name

    # cek limit free quota
    if today_count < limits[u["status"]]["daily_limit"]:
        try:
            bot.send_message(CHANNEL_ID, m.text)
            daily_count[uid]["count"] += 1
            save_daily()
            bot.reply_to(m, f"✅ Pesan terkirim (FREE).\n📩 Pesan hari ini: {daily_count[uid]['count']}/{limits[u['status']]['daily_limit']}")
        except:
            bot.reply_to(m, "❌ Gagal kirim ke channel (FREE).")
            return

        # === LOG ADMIN (FREE) ===
        log_text = f"""
📩 Pesan Baru (FREE)
🕒 Waktu: {now}
🆔 ID: {uid}
👤 Pengguna: {username}
💳 Status: {u['status'].upper()}
🎟 Free Quota: {daily_count[uid]['count']}/{limits[u['status']]['daily_limit']}
🔗 <a href="tg://user?id={uid}">Chat User</a>
💬 Pesan:
{m.text}
"""
        bot.send_message(LOG_ADMIN_CHANNEL, log_text, parse_mode="HTML")
        return

    # === pakai koin ===
    cost = limits[u["status"]]["cost_per_msg"]
    if u["coin"] < cost:
        bot.reply_to(m, f"⚠️ Kamu butuh {cost} koin untuk kirim pesan. \nSisa koinmu {u['coin']}.")
        return

    try:
        bot.send_message(CHANNEL_ID, m.text)
        u["coin"] -= cost
        daily_count[uid]["count"] += 1
        save_users()
        save_daily()
        bot.reply_to(m, f"✅ Pesan terkirim!\n💰 -{cost} koin | Sisa koin: {u['coin']}\n📩 Pesan hari ini: {daily_count[uid]['count']}/{limits[u['status']]['daily_limit']}")
    except:
        bot.reply_to(m, "❌ Gagal kirim ke channel, koin tidak dipotong.")
        return

    # === LOG ADMIN (KOIN) ===
    log_text = f"""
📩 Pesan Baru (KOIN)
🕒 Waktu: {now}
🆔 ID: {uid}
👤 Pengguna: {username}
💳 Status: {u['status'].upper()}
💰 Potong: {cost} koin
🔗 <a href="tg://user?id={uid}">Chat User</a>
💬 Pesan:
{m.text}
"""
    bot.send_message(LOG_ADMIN_CHANNEL, log_text, parse_mode="HTML")

# === AUTO BACKUP ===
def auto_backup():
    while True:
        try:
            # Buat folder backup kalau belum ada
            if not os.path.exists("backup"):
                os.makedirs("backup")

            # Backup file users.json
            if os.path.exists("users.json"):
                shutil.copy("users.json", f"backup/users_backup.json")

            # Backup file daily.json
            if os.path.exists("daily.json"):
                shutil.copy("daily.json", f"backup/daily_backup.json")

            # Backup file limits.json
            if os.path.exists("limits.json"):
                shutil.copy("limits.json", f"backup/limits_backup.json")

            # Backup file settings.json
            if os.path.exists("settings.json"):
                shutil.copy("settings.json", f"backup/settings_backup.json")

            print("💾 Backup data selesai...")
        except Exception as e:
            print(f"⚠️ Backup error: {e}")

        # Backup tiap 24 jam sekali
        time.sleep(60 * 60 * 24)

# Jalankan backup di thread terpisah
threading.Thread(target=auto_backup, daemon=True).start()

# === JALANKAN BOT ===
print("🤖 Bot aktif...")
bot.infinity_polling(skip_pending=True)ķ
