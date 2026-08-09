#!/usr/bin/env python3
import telebot
from telebot import types
import subprocess
import os
import sys
import zipfile
import sqlite3
import requests
from datetime import datetime

TOKEN = '8594036474:AAEf_mlIJE4UxrY4xyDZjSNiFUseVKdd_kM'
bot = telebot.TeleBot(TOKEN)

running_processes = {}
user_states = {}

WELCOME_PHOTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'welcome_photo.png')

# ============ BANCO DE DADOS DE USUÁRIOS ============
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'users.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        last_seen REAL,
        first_access REAL
    )''')
    conn.commit()
    return conn

def register_user(user):
    conn = get_db()
    username = user.username or ''
    first_name = user.first_name or ''
    last_name = user.last_name or ''
    conn.execute('''INSERT INTO users (user_id, username, first_name, last_seen, first_access)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        username = CASE WHEN excluded.username != '' THEN excluded.username ELSE users.username END,
                        first_name = CASE WHEN excluded.first_name != '' THEN excluded.first_name ELSE users.first_name END,
                        last_seen = ?''',
                 (user.id, username, first_name, time_now(), time_now()))
    conn.commit()
    conn.close()

def time_now():
    return datetime.now().timestamp()

def fmt_time(ts):
    if not ts:
        return 'Nunca'
    return datetime.fromtimestamp(ts).strftime('%d/%m/%Y %H:%M')

# ============ COMANDOS ============

def get_py_files():
    return [f for f in os.listdir('.') if f.endswith('.py') and f != 'telegram_bot_v3.py']

@bot.message_handler(commands=['start'])
def send_welcome(message):
    register_user(message.from_user)
    user = message.from_user
    nome = user.first_name or ''
    username = user.username or ''
    mention = f"@{username}" if username else nome
    first_id = get_first_access(user.id)

    caption = (
        f"👋 **Olá, {mention}!** Seja muito bem-vindo(a)!\n\n"
        f"🚀 **Bem-vindo ao Gerenciador de Bots Python**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 **Seu ID:** `{user.id}`\n"
        f"👤 **Nome:** {nome}\n"
        f"📅 **Acesso registrado:** {fmt_time(first_id)}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✨ Aqui você gerencia seus bots com facilidade:\n\n"
        f"📦 `/py` — Envie um novo script ou .zip\n"
        f"💻 `/terminal` — Terminal interativo\n"
        f"🗑️ `/delete` — Ver arquivos e deletar/parar\n"
        f"🚦 `/status` — Ver o que está rodando agora\n"
        f"👥 `/users` — Ver todos os usuários do bot\n\n"
        f"⚡ **CMX Host** — Seu bot sempre **ONLINE 24/7**!\n"
        f"📢 Venha para a **@Clientotobot** — *Tá top!*"
    )

    try:
        if os.path.exists(WELCOME_PHOTO):
            with open(WELCOME_PHOTO, 'rb') as photo:
                bot.send_photo(message.chat.id, photo, caption=caption,
                               parse_mode='Markdown', reply_to_message_id=message.message_id)
        else:
            bot.reply_to(message, caption, parse_mode='Markdown')
    except Exception as e:
        bot.reply_to(message, caption, parse_mode='Markdown')

def get_first_access(user_id):
    conn = get_db()
    row = conn.execute('SELECT first_access FROM users WHERE user_id = ?', (user_id,)).fetchone()
    conn.close()
    return row['first_access'] if row else None

@bot.message_handler(commands=['help'])
def send_help(message):
    register_user(message.from_user)
    help_text = (
        "🤖 **Gerenciador de Bots Python**\n\n"
        "/py - Enviar um novo script ou .zip\n"
        "/terminal - Entrar no modo terminal interativo\n"
        "/delete - Ver arquivos e deletar/parar\n"
        "/status - Ver o que está rodando agora\n"
        "/users - Ver usuários do bot (ativos e offline)"
    )
    bot.reply_to(message, help_text, parse_mode='Markdown')

@bot.message_handler(commands=['users'])
def show_users(message):
    register_user(message.from_user)
    conn = get_db()
    rows = conn.execute('SELECT * FROM users ORDER BY last_seen DESC').fetchall()
    conn.close()

    if not rows:
        bot.reply_to(message, "Nenhum usuário registrado ainda.")
        return

    online_users = []
    offline_users = []
    now = time_now()
    for r in rows:
        info = {
            'username': r['username'],
            'user_id': r['user_id'],
            'first_name': r['first_name'],
            'last_seen': r['last_seen'],
        }
        # Online: atividade nos últimos 10 minutos
        if (now - r['last_seen']) <= 600:
            online_users.append(info)
        else:
            offline_users.append(info)

    # Ordena offline por última atividade (mais recentes primeiro)
    offline_users.sort(key=lambda x: x['last_seen'], reverse=True)

    if not online_users and not offline_users:
        bot.reply_to(message, "Nenhum usuário registrado ainda.")
        return

    header = (
        "👥 **USUÁRIOS DO BOT**\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    )

    msg = header
    # ============ ONLINE ============
    if online_users:
        msg += f"🟢 **ONLINE** ({len(online_users)}):\n"
        for u in online_users:
            handle = f"@{u['username']}" if u['username'] else (u['first_name'] or 'Sem @')
            msg += f"\n▸ {handle}  |  🆔 `{u['user_id']}`\n"
            msg += "   🕒 Últ. atividade: *agora*"
        msg += "\n"
    # ============ OFFLINE ============
    if offline_users:
        msg += f"\n⚫ **OFFLINE** ({len(offline_users)}):\n"
        for u in offline_users:
            handle = f"@{u['username']}" if u['username'] else (u['first_name'] or 'Sem @')
            msg += f"\n▸ {handle}  |  🆔 `{u['user_id']}`\n"
            msg += "   🕒 Últ. atividade: *" + fmt_time(u['last_seen']) + "*"
        msg += "\n"

    msg += "\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    msg += f"📊 **Total de usuários:** {len(rows)}\n"
    msg += f"🟢 **Online:** {len(online_users)}  |  ⚫ **Offline:** {len(offline_users)}"

    if len(msg) > 3900:
        bot.send_document(message.chat.id, build_users_txt(rows), caption="📋 Lista completa de usuários")
    else:
        bot.reply_to(message, msg, parse_mode='Markdown')

def build_users_txt(rows):
    import tempfile
    lines = ["USUÁRIOS DO BOT", "=" * 40]
    for r in rows:
        status = "ONLINE" if (time_now() - r['last_seen']) <= 600 else "OFFLINE"
        lines.append(
            f"@{r['username'] or 'sem@'} | ID: {r['user_id']} | "
            f"Últ. atividade: {fmt_time(r['last_seen'])} | {status}"
        )
    fd, path = tempfile.mkstemp(suffix='.txt', prefix='usuarios_')
    with os.fdopen(fd, 'w') as f:
        f.write("\n".join(lines))
    return path

@bot.message_handler(commands=['terminal', 'term'])
def cmd_terminal(message):
    register_user(message.from_user)
    user_states[message.chat.id] = 'terminal'
    bot.reply_to(message, "💻 **Modo Terminal Ativado!**\n\nEnvie qualquer comando de shell.\nEnvie `/exit` ou `/sair` para sair.", parse_mode='Markdown')

@bot.message_handler(commands=['py'])
def ask_for_file(message):
    register_user(message.from_user)
    user_states[message.chat.id] = 'waiting_for_py'
    bot.reply_to(message, "Por favor, envie seu arquivo .py ou .zip para nós!")

@bot.message_handler(commands=['status'])
def show_status(message):
    register_user(message.from_user)
    if not running_processes:
        bot.reply_to(message, "Nenhum script rodando no momento.")
        return

    status_msg = "🚀 **Scripts Ativos:**\n"
    for name in running_processes:
        status_msg += f"- `{name}`\n"
    bot.reply_to(message, status_msg, parse_mode='Markdown')

@bot.message_handler(commands=['delete'])
def list_files_to_delete(message):
    register_user(message.from_user)
    files = get_py_files()
    if not files:
        bot.reply_to(message, "Não há arquivos .py para gerenciar.")
        return

    markup = types.InlineKeyboardMarkup()
    for f in files:
        markup.add(types.InlineKeyboardButton(f"❌ Deletar {f}", callback_data=f"del_{f}"))

    bot.reply_to(message, "Selecione o arquivo que deseja parar e deletar:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('del_'))
def handle_delete_callback(call):
    file_name = call.data[4:]
    user_id = call.from_user.id

    if file_name in running_processes:
        try:
            process = running_processes[file_name]
            process.terminate()
            del running_processes[file_name]
            stop_msg = f"✅ Script `{file_name}` parado."
        except Exception as e:
            stop_msg = f"❌ Erro ao parar `{file_name}`: {e}"
    else:
        stop_msg = ""

    try:
        if os.path.exists(file_name):
            os.remove(file_name)
            bot.answer_callback_query(call.id, f"{file_name} deletado!")
            bot.edit_message_text(f"{stop_msg}\n🗑️ Arquivo `{file_name}` removido com sucesso.\n👤 **Executado por ID:** `{user_id}`",
                                 call.message.chat.id, call.message.message_id, parse_mode='Markdown')
        else:
            bot.answer_callback_query(call.id, "Arquivo não encontrado.")
    except Exception as e:
        bot.reply_to(call.message, f"Erro ao deletar arquivo: {e}")

# Intercepta TODAS as mensagens para registrar atividade (sem atrapalhar os handlers existentes)
@bot.message_handler(func=lambda message: True)
def track_activity(message):
    try:
        register_user(message.from_user)
    except Exception:
        pass

@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'terminal')
def handle_terminal_input(message):
    chat_id = message.chat.id
    text = message.text.strip()
    if text in ['/exit', '/sair', 'exit', 'sair']:
        user_states[chat_id] = None
        bot.reply_to(message, "🚪 **Modo Terminal Encerrado.**", parse_mode='Markdown')
        return

    try:
        if text.startswith('cd '):
            new_dir = text[3:].strip()
            os.chdir(new_dir)
            bot.reply_to(message, f"📁 Diretório alterado para: `{os.getcwd()}`", parse_mode='Markdown')
            return

        result = subprocess.run(text, shell=True, capture_output=True, text=True, timeout=30)
        output = result.stdout + result.stderr
        if not output.strip():
            output = "[Comando executado com sucesso - sem output]"
        if len(output) > 3500:
            output = output[:3500] + "\n[... Output truncado]"
        bot.reply_to(message, f"💻 `$` `{text}`\n```\n{output}\n```", parse_mode='Markdown')
    except subprocess.TimeoutExpired:
        bot.reply_to(message, "⏱️ O comando excedeu o tempo limite (30s).")
    except Exception as e:
        bot.reply_to(message, f"❌ Erro ao executar: {e}")

@bot.message_handler(content_types=['document'])
def handle_docs(message):
    register_user(message.from_user)
    chat_id = message.chat.id

    if user_states.get(chat_id) == 'waiting_for_py':
        file_name = message.document.file_name
        if file_name.endswith('.py') or file_name.endswith('.zip'):
            if file_name in running_processes:
                running_processes[file_name].terminate()

            bot.reply_to(message, f"Recebido `{file_name}`! Processando...", parse_mode='Markdown')

            file_info = bot.get_file(message.document.file_id)
            downloaded_file = bot.download_file(file_info.file_path)

            with open(file_name, 'wb') as new_file:
                new_file.write(downloaded_file)

            target_to_run = file_name
            if file_name.endswith('.zip'):
                extract_dir = os.path.splitext(file_name)[0]
                os.makedirs(extract_dir, exist_ok=True)
                with zipfile.ZipFile(file_name, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)

                all_py_files = []
                req_paths = []
                for root_dir, dirs, files in os.walk(extract_dir):
                    for f in files:
                        if f.endswith('.py'):
                            all_py_files.append(os.path.abspath(os.path.join(root_dir, f)))
                        if f == 'requirements.txt':
                            req_paths.append(os.path.abspath(os.path.join(root_dir, f)))

                for req_path in req_paths:
                    subprocess.run([sys.executable, '-m', 'pip', 'install', '--break-system-packages', '-r', req_path], capture_output=True)

                target_to_run = None
                for pf in all_py_files:
                    basename = os.path.basename(pf).lower()
                    if basename == 'main.py' or basename == 'bot.py':
                        target_to_run = pf
                        break
                if not target_to_run and all_py_files:
                    target_to_run = all_py_files[0]

                if not target_to_run:
                    bot.reply_to(message, "❌ Nenhum arquivo .py encontrado dentro do .zip!", parse_mode='Markdown')
                    return

            try:
                script_dir = os.path.dirname(target_to_run) if os.path.dirname(target_to_run) else '.'
                process = subprocess.Popen(
                    [sys.executable, target_to_run],
                    cwd=script_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )

                running_processes[file_name] = process

                try:
                    stdout, stderr = process.communicate(timeout=2)
                    if stderr:
                        bot.reply_to(message, f"⚠️ O script `{file_name}` iniciou mas reportou um erro:\n\n`{stderr}`", parse_mode='Markdown')
                        del running_processes[file_name]
                    else:
                        bot.reply_to(message, f"✅ Script `{file_name}` finalizado com saída:\n`{stdout}`", parse_mode='Markdown')
                        del running_processes[file_name]
                except subprocess.TimeoutExpired:
                    bot.reply_to(message, f"🚀 O bot `{file_name}` está LIGADO e rodando agora!", parse_mode='Markdown')

            except Exception as e:
                bot.reply_to(message, f"❌ Erro crítico ao tentar ligar: {str(e)}")

            user_states[chat_id] = None
        else:
            bot.reply_to(message, "Por favor, envie um arquivo .py ou .zip.")
    else:
        bot.reply_to(message, "Use /py primeiro para enviar um script.")

if __name__ == "__main__":
    print("Bot principal iniciado...", flush=True)
    bot.infinity_polling()
