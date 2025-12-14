import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, ChatMemberHandler, MessageHandler, filters
from telegram.constants import ParseMode
from datetime import datetime, timedelta
import re
import asyncio
import subprocess
import json

# Telethon для работы с user аккаунтом
from telethon import TelegramClient
from telethon.tl.types import MessageEntityCustomEmoji

# Настройки
ADMIN_ID = 7511735897
ADMIN_CHAT_ID = -1003179267285
BOT_TOKEN = "7554495209:AAEgU1vy9qPkMxH7xqQqnblId0Ildf8AZlI"

# === Telethon настройки ===
API_ID = '37314209'
API_HASH = '3d3bf8075054e9c189de0a2474389f0c'
PHONE = '+37125270628'
SESSION_NAME = 'cybercold'
PASSWORD = 'melonrust'

# === Настройки для постов ===
POSTS_CHANNEL_ID = -1003301620577  # ID канала для постов
POSTS_CHAT_ID = -1003301620577     # ID чата где можно писать /work

# === ID Premium эмодзи ===
EMOJI_IDS = {
    "wave": 5345935236301598703,
    "clock": 5368324170671202286,
    "warning": 5213134259098761044,
    "cart": 5431499171045581032,
    "money": 5440321619567490601,
    "brain": 5440408535286659068,
    "ok": 5440519367144825584,
    "wink": 5440636805045319508,
    "point_right": 5440750151272190229,
    "point_left": 5440750151272190230,
}

# Хранилище данных
contests = {}
user_invites = {}
admin_states = {}

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)


class Contest:
    def __init__(self, contest_id, target_chat, duration_hours, message_text, prizes_text):
        self.id = contest_id
        self.target_chat = target_chat
        self.start_time = datetime.now()
        self.end_time = datetime.now() + timedelta(hours=duration_hours)
        self.duration = duration_hours
        self.message_text = message_text
        self.prizes_text = prizes_text
        self.participants = {}
        self.active = True
        self.announcement_message_id = None


# === Шаблоны постов (БЕЗ тегов, просто текст с плейсхолдерами) ===
USER_POST_TEMPLATES = {
    "HypaaHypaa": """Всем привет {wave}
Сегодня работаем с {time}{clock}
Строго 18+ {warning}

Выбираем вкусы/Делаем заказы {cart}{cart}{cart}
                🫷Только наличные ‼️🫸

Я не всегда имею возможность разменять Кэш {money} позаботьтесь об этом сами {brain}
Если я не ответил вам сразу, не переживайте я вам отвечу{ok}

Всем хорошего дня {wink}

Ассортимент
{point_right}@SParadisebot {point_left}

По поводу заказов
@{username}

Данный пост не имеет рекламного характера и цели продажи, данный пост строго в ознакомительных целях. 18+{warning}""",
    
    "CamipaMamaa": """Всем привет {wave}
Сегодня работаем с {time}{clock}
Доставка до дома бесплатная‼️
Строго 18+ {warning}

Выбираем вкусы/Делаем заказы {cart}{cart}{cart}
                🫷Только наличные ‼️🫸

Я не всегда имею возможность разменять Кэш {money} позаботьтесь об этом сами {brain}
Если я не ответил вам сразу, не переживайте я вам отвечу{ok}

Всем хорошего дня {wink}

Ассортимент
{point_right}@SParadisebot {point_left}

По поводу заказов
@{username}

Данный пост не имеет рекламного характера и цели продажи, данный пост строго в ознакомительных целях. 18+{warning}""",
    
    "7511735897": """Всем привет {wave}
Сегодня работаем с {time}{clock}
Доставка до дома бесплатная‼️
Строго 18+ {warning}

Выбираем вкусы/Делаем заказы {cart}{cart}{cart}
                🫷Только наличные ‼️🫸

Я не всегда имею возможность разменять Кэш {money} позаботьтесь об этом сами {brain}
Если я не ответил вам сразу, не переживайте я вам отвечу{ok}

Всем хорошего дня {wink}

Ассортимент
{point_right}@SParadisebot {point_left}

По поводу заказов
@{username}

Данный пост не имеет рекламного характера и цели продажи, данный пост строго в ознакомительных целях. 18+{warning}"""
}


def create_message_with_custom_emojis(text, emoji_positions):
    """
    Создает список entities для кастомных эмодзи
    
    Args:
        text: текст сообщения
        emoji_positions: список словарей вида {'emoji_id': int, 'offset': int, 'length': int}
    
    Returns:
        список MessageEntityCustomEmoji
    """
    entities = []
    for pos in emoji_positions:
        entities.append(MessageEntityCustomEmoji(
            offset=pos['offset'],
            length=pos['length'],
            document_id=pos['emoji_id']
        ))
    return entities


def prepare_post_with_emojis(template, time, username):
    """
    Подготавливает текст поста и позиции Premium эмодзи
    
    Returns:
        (text, emoji_positions) - текст сообщения и список позиций эмодзи
    """
    # Маркеры для эмодзи (будут заменены на специальные символы)
    emoji_markers = {
        "wave": "👋",
        "clock": "⏰",
        "warning": "⚠️",
        "cart": "🛒",
        "money": "💸",
        "brain": "🧠",
        "ok": "👌",
        "wink": "😉",
        "point_right": "👉",
        "point_left": "👈",
    }
    
    # СНАЧАЛА подставляем время и username (используем .replace чтобы не конфликтовать с .format)
    text = template.replace("{time}", time).replace("{username}", username)
    
    # ПОТОМ заменяем плейсхолдеры эмодзи на маркеры
    for emoji_name, marker in emoji_markers.items():
        text = text.replace("{" + emoji_name + "}", marker)
    
    # Теперь находим позиции этих маркеров и создаем список для замены
    emoji_positions = []
    
    for emoji_name, marker in emoji_markers.items():
        emoji_id = EMOJI_IDS[emoji_name]
        
        # Находим все вхождения маркера
        offset = 0
        while True:
            pos = text.find(marker, offset)
            if pos == -1:
                break
            
            # Добавляем позицию эмодзи
            emoji_positions.append({
                'emoji_id': emoji_id,
                'offset': pos,
                'length': len(marker)
            })
            
            offset = pos + len(marker)
    
    return text, emoji_positions


async def send_post_with_telethon_client(client, channel_id, text, emoji_positions):
    """Отправляет пост через Telethon клиент с Premium эмодзи"""
    # Создаем entities для кастомных эмодзи
    entities = create_message_with_custom_emojis(text, emoji_positions)
    
    # Отправляем сообщение
    await client.send_message(
        channel_id,
        text,
        formatting_entities=entities
    )


# === Команда /work ===
async def work_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /work для создания постов"""
    if update.effective_chat.id != POSTS_CHAT_ID:
        logger.info(f"Команда /work из неправильного чата: {update.effective_chat.id}")
        return
    
    user = update.effective_user
    username = user.username or str(user.id)
    
    logger.info(f"Команда /work от {username} (ID: {user.id})")
    
    if not context.args:
        await update.message.reply_text("❌ Укажите время! Пример: /work 17:30")
        return
    
    time = context.args[0]
    
    if not re.match(r'^\d{1,2}:\d{2}$', time):
        await update.message.reply_text("❌ Неверный формат времени! Используйте ЧЧ:ММ (например: 17:30)")
        return
    
    if username not in USER_POST_TEMPLATES:
        await update.message.reply_text(f"❌ Для @{username} не настроен шаблон поста")
        return
    
    try:
        # Подготавливаем текст и позиции эмодзи
        template = USER_POST_TEMPLATES[username]
        text, emoji_positions = prepare_post_with_emojis(template, time, username)
        
        logger.info(f"Текст поста подготовлен: {text[:200]}...")
        
        # Создаём временный скрипт для отправки через Telethon
        script_content = f'''
import asyncio
from telethon import TelegramClient
from telethon.tl.types import MessageEntityCustomEmoji
import json

async def send_post():
    client = TelegramClient(
        '{SESSION_NAME}',
        '{API_ID}',
        '{API_HASH}'
    )
    await client.start(phone='{PHONE}', password='{PASSWORD}')
    
    text = {json.dumps(text)}
    emoji_positions = {json.dumps(emoji_positions)}
    
    entities = []
    for pos in emoji_positions:
        entities.append(MessageEntityCustomEmoji(
            offset=pos['offset'],
            length=pos['length'],
            document_id=pos['emoji_id']
        ))
    
    await client.send_message(
        {POSTS_CHANNEL_ID},
        text,
        formatting_entities=entities
    )
    
    await client.disconnect()
    print("SUCCESS")

asyncio.run(send_post())
'''
        
        # Сохраняем скрипт
        script_path = '/tmp/send_post_temp.py'
        with open(script_path, 'w') as f:
            f.write(script_content)
        
        # Запускаем в отдельном процессе
        result = subprocess.run(
            ['python3', script_path],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if 'SUCCESS' in result.stdout:
            await update.message.reply_text(f"✅ Пост отправлен в канал \nВремя:{time}")
        else:
            raise Exception(f"Ошибка: {result.stderr}")
        
    except Exception as e:
        error_msg = f"❌ Ошибка при отправке: {str(e)}"
        logger.error(f"Ошибка отправки поста: {e}")
        await update.message.reply_text(error_msg)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    user = update.effective_user
    
    if context.args and context.args[0] == "concurs":
        await concurs(update, context)
    else:
        await update.message.reply_text(
            f"👋 Привет, {user.first_name}!\n\n"
            f"👉 Слева снизу кнопочка Paradise, нажми на неё!\n\n"
            f"Для участия в конкурсах используй команду /concurs"
        )


async def concurs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /concurs - основной функционал конкурса"""
    user = update.effective_user
    active_contests = [c for c in contests.values() if c.active and datetime.now() < c.end_time]

    if not active_contests:
        await update.message.reply_text(
            f"👋 Привет, {user.first_name}!\n\n"
            f"Сейчас нет активных конкурсов. Следи за объявлениями в канале!\n\n"
        )
        return

    message = f"👋 Привет, {user.first_name}!\n\n🎉 Доступные конкурсы:\n\n"
    keyboard = []

    for contest in active_contests:
        time_left = contest.end_time - datetime.now()
        hours_left = int(time_left.total_seconds() / 3600)

        if user.id in contest.participants:
            invites = contest.participants[user.id]["invites"]
            message += f"✅ Ты участвуешь\n⏱ Осталось: {hours_left}ч\n👥 Твои приглашения: {invites}\n\n"
            
            keyboard.append([InlineKeyboardButton(
                f"🔗 Моя ссылка для приглашений", 
                callback_data=f"getlink_{contest.id}"
            )])
            keyboard.append([InlineKeyboardButton(
                f"📊 Таблица лидеров", 
                callback_data=f"leaders_{contest.id}"
            )])
        else:
            message += f"⏱ Осталось: {hours_left}ч\n\n"
            keyboard.append([InlineKeyboardButton(
                f"🎯 Получить ссылку для участия", 
                callback_data=f"join_{contest.id}"
            )])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(message, reply_markup=reply_markup)


async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Админ панель"""
    if update.effective_user.id != ADMIN_ID or update.effective_chat.id != ADMIN_CHAT_ID:
        return

    keyboard = [
        [InlineKeyboardButton("➕ Создать конкурс", callback_data="admin_create")],
        [InlineKeyboardButton("📋 Список конкурсов", callback_data="admin_list")],
        [InlineKeyboardButton("⏹ Завершить конкурс", callback_data="admin_stop")],
        [InlineKeyboardButton("🏆 Показать итоги", callback_data="admin_winners")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "🔧 АДМИН ПАНЕЛЬ\n\nВыбери действие:",
        reply_markup=reply_markup
    )


async def handle_admin_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех текстовых сообщений от админа в админ-чате"""
    logger.info(f"!!! Получено сообщение: '{update.message.text}' от {update.effective_user.id} в чате {update.effective_chat.id}")
    
    if update.effective_user.id != ADMIN_ID or update.effective_chat.id != ADMIN_CHAT_ID:
        logger.warning(f"!!! Сообщение проигнорировано: неверный user или chat")
        return
    
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if user_id not in admin_states:
        logger.info(f"!!! Админ не в процессе создания конкурса, игнорирую")
        return
    
    state = admin_states[user_id]
    
    logger.info(f"Админ состояние: {state['step']}, текст: {text}")
    
    try:
        await update.message.delete()
    except Exception as e:
        logger.error(f"Не удалось удалить сообщение: {e}")
    
    if state['step'] == 'waiting_chat_id':
        state['target_chat'] = text
        state['step'] = 'waiting_duration'
        
        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=state['message_id'],
            text=f"✅ Чат сохранен: {text}\n\n"
                 "Шаг 2/4: Сколько часов будет длиться конкурс?\n\n"
                 "Например: 48\n\n"
                 "Для отмены напиши: /cancel"
        )
    
    elif state['step'] == 'waiting_duration':
        try:
            duration = int(text)
            if duration <= 0:
                raise ValueError
            state['duration'] = duration
            state['step'] = 'waiting_message'
            
            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=state['message_id'],
                text=f"✅ Длительность сохранена: {duration} часов\n\n"
                     "Шаг 3/4: Напиши текст сообщения для объявления конкурса\n\n"
                     "Это сообщение увидят участники в канале.\n"
                     "Можешь использовать эмодзи и форматирование.\n\n"
                     "Для отменя напиши: /cancel"
            )
        except ValueError:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="❌ Введи корректное число больше 0! Например: 48\n\n"
                     "Это сообщение самоуничтожится через 5 секунд.",
                reply_to_message_id=state['message_id']
            )
    
    elif state['step'] == 'waiting_message':
        state['message_text'] = text
        state['step'] = 'waiting_prizes'
        
        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=state['message_id'],
            text=f"✅ Текст сохранен!\n\n"
                 "Шаг 4/4: Напиши призы за 3 первых места\n\n"
                 "📌 Формат (каждая строка - отдельное место):\n\n"
                 "Пример 1 (подробно):\n"
                 "🥇 1 место: 1000₽\n"
                 "🥈 2 место: 500₽\n"
                 "🥉 3 место: 300₽\n\n"
                 "Пример 2 (просто):\n"
                 "2 ореха\n"
                 "1 орех\n"
                 "ничего\n\n"
                 "Для отмены напиши: /cancel"
        )
    
    elif state['step'] == 'waiting_prizes':
        if not text or len(text.strip()) < 3:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="❌ Текст призов слишком короткий!\n\n"
                     "Напиши призы для 3 мест, например:\n"
                     "🥇 1 место: 1000₽\n"
                     "🥈 2 место: 500₽\n"
                     "🥉 3 место: 300₽\n\n"
                     "Это сообщение самоуничтожится через 5 секунд.",
                reply_to_message_id=state['message_id']
            )
            return
        
        state['prizes_text'] = text
        
        contest_id = f"contest_{int(datetime.now().timestamp())}"
        contest = Contest(
            contest_id,
            state['target_chat'],
            state['duration'],
            state['message_text'],
            state['prizes_text']
        )
        contests[contest_id] = contest
        
        summary = f"✅ Конкурс создан!\n\n"
        summary += f"🆔 ID: {contest_id}\n"
        summary += f"💬 Чат: {contest.target_chat}\n"
        summary += f"⏱ Длительность: {state['duration']} часов\n"
        summary += f"📅 Завершится: {contest.end_time.strftime('%d.%m.%Y %H:%M')}\n\n"
        summary += f"Публикую в канале..."
        
        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=state['message_id'],
            text=summary
        )
        
        try:
            bot_username = (await context.bot.get_me()).username
            keyboard = [[InlineKeyboardButton(
                "🎯 Участвовать и получить ссылку", 
                url=f"https://t.me/{bot_username}?start=concurs"
            )]]
            
            full_message = f"{contest.message_text}\n\n"
            full_message += f"🎁 ПРИЗЫ:\n{contest.prizes_text}\n\n"
            full_message += f"⏱ Длительность: {state['duration']} часов\n"
            full_message += f"📅 Окончание: {contest.end_time.strftime('%d.%m.%Y %H:%M')}\n\n"
            full_message += f"👇 Нажми кнопку, чтобы получить свою уникальную ссылку!"
            
            msg = await context.bot.send_message(
                chat_id=contest.target_chat,
                text=full_message,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            contest.announcement_message_id = msg.message_id
            
            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=state['message_id'],
                text=f"✅ Конкурс создан и опубликован в канале!\n\n"
                     f"🆔 ID: {contest_id}\n"
                     f"💬 Чат: {contest.target_chat}\n"
                     f"⏱ Длительность: {contest.duration} часов\n"
                     f"📅 Завершится: {contest.end_time.strftime('%d.%m.%Y %H:%M')}\n\n"
                     f"Сообщение в канале: {msg.message_id}\n\n"
                     f"🎁 Призы:\n{contest.prizes_text}"
            )
        except Exception as e:
            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=state['message_id'],
                text=f"⚠️ Ошибка публикации в канале: {e}\n\n"
                     f"Конкурс сохранен, но не опубликован.\n"
                     f"ID конкурса: {contest_id}"
            )
        
        del admin_states[user_id]


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    user = query.from_user
    
    if data.startswith("join_"):
        contest_id = data.split("_", 1)[1]
        contest = contests.get(contest_id)
        
        if not contest or not contest.active:
            await query.edit_message_text("❌ Конкурс не найден или завершен")
            return
        
        if datetime.now() > contest.end_time:
            await query.edit_message_text("❌ Конкурс уже завершен")
            return
        
        if user.id in contest.participants:
            existing_link = contest.participants[user.id]["invite_link"]
            invites = contest.participants[user.id]["invites"]
            
            await query.edit_message_text(
                f"✅ Ты уже участвуешь!\n\n"
                f"🔗 Твоя пригласительная ссылка:\n{existing_link}\n\n"
                f"👥 Приглашено: {invites}\n\n"
                f"📤 Отправь эту ссылку друзьям!"
            )
            return
        
        try:
            invite_link = await context.bot.create_chat_invite_link(
                chat_id=contest.target_chat,
                name=f"User_{user.id}_{int(datetime.now().timestamp())}"
            )
            
            contest.participants[user.id] = {
                "username": user.username or user.first_name,
                "invites": 0,
                "invite_link": invite_link.invite_link,
                "join_time": datetime.now()
            }
            
            user_invites[invite_link.invite_link] = {
                "user_id": user.id, 
                "contest_id": contest_id
            }
            
            await query.edit_message_text(
                f"🎉 Отлично! Ты в конкурсе!\n\n"
                f"🔗 Твоя УНИКАЛЬНАЯ ссылка:\n{invite_link.invite_link}\n\n"
                f"📤 Отправь эту ссылку друзьям!\n"
                f"Каждый, кто присоединится, будет засчитан ТЕБЕ.\n\n"
                f"👥 Текущие приглашения: 0\n\n"
                f"🏆 У кого больше приглашений - тот победит!\n"
                f"Удачи! 💪"
            )
            
            try:
                await context.bot.send_message(
                    chat_id=ADMIN_CHAT_ID,
                    text=f"➕ Новый участник!\n"
                         f"👤 @{user.username or user.first_name} (ID: {user.id})\n"
                         f"🎯 Конкурс: {contest_id}"
                )
            except:
                pass
                
        except Exception as e:
            await query.edit_message_text(
                f"❌ Ошибка создания ссылки!\n\n"
                f"Причина: {e}\n\n"
                f"Проверь:\n"
                f"• Бот админ в канале?\n"
                f"• Есть права на создание ссылок?"
            )
            logger.error(f"Ошибка создания invite link: {e}")
    
    elif data.startswith("getlink_"):
        contest_id = data.split("_", 1)[1]
        contest = contests.get(contest_id)
        
        if not contest or user.id not in contest.participants:
            await query.edit_message_text("❌ Ты не участвуешь в этом конкурсе")
            return
        
        participant = contest.participants[user.id]
        sorted_p = sorted(contest.participants.items(), key=lambda x: x[1]["invites"], reverse=True)
        position = next((i for i, (uid, _) in enumerate(sorted_p, 1) if uid == user.id), 0)
        
        await query.edit_message_text(
            f"🔗 Твоя пригласительная ссылка:\n{participant['invite_link']}\n\n"
            f"👥 Приглашено: {participant['invites']}\n"
            f"📊 Твоё место: {position} из {len(contest.participants)}\n\n"
            f"📤 Продолжай делиться ссылкой! 💪"
        )
    
    elif data.startswith("leaders_"):
        contest_id = data.split("_", 1)[1]
        contest = contests.get(contest_id)
        
        if not contest:
            await query.edit_message_text("❌ Конкурс не найден")
            return
        
        if not contest.participants:
            await query.edit_message_text("😔 Пока нет участников")
            return
        
        sorted_participants = sorted(
            contest.participants.items(), 
            key=lambda x: x[1]["invites"], 
            reverse=True
        )[:10]
        
        time_left = contest.end_time - datetime.now()
        hours_left = int(time_left.total_seconds() / 3600)
        
        leaderboard = f"🏆 ТОП-10 УЧАСТНИКОВ\n\n"
        leaderboard += f"⏱ Осталось: {hours_left}ч\n\n"
        
        for i, (uid, data) in enumerate(sorted_participants, 1):
            emoji = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
            username = data['username']
            invites = data['invites']
            leaderboard += f"{emoji} @{username}: {invites}\n"
        
        leaderboard += f"\n🎁 ПРИЗЫ:\n{contest.prizes_text}"
        
        await query.edit_message_text(leaderboard)
    
    elif data == "admin_create":
        if user.id != ADMIN_ID:
            return
        
        msg = await query.edit_message_text(
            "📝 Создание конкурса\n\n"
            "Шаг 1/4: Отправь ID чата/канала где будет конкурс\n\n"
            "Например: -1003301620577\n"
            "(Узнать ID можно через @raw_info_bot)\n\n"
            "Для отмены напиши: /cancel"
        )
        
        admin_states[user.id] = {
            'step': 'waiting_chat_id',
            'target_chat': None,
            'duration': None,
            'message_text': None,
            'prizes_text': None,
            'message_id': msg.message_id
        }
    
    elif data == "admin_list":
        if user.id != ADMIN_ID:
            return
        
        if not contests:
            await query.edit_message_text("📋 Конкурсов пока нет")
            return
        
        contest_list = "📋 ВСЕ КОНКУРСЫ:\n\n"
        for c in contests.values():
            status = "✅ Активен" if c.active else "⏹ Завершен"
            time_left = c.end_time - datetime.now()
            hours_left = max(0, int(time_left.total_seconds() / 3600))
            contest_list += f"{status}\n"
            contest_list += f"🆔 ID: {c.id}\n"
            contest_list += f"💬 Чат: {c.target_chat}\n"
            contest_list += f"⏱ Часов осталось: {hours_left}\n"
            contest_list += f"👥 Участников: {len(c.participants)}\n"
            contest_list += f"📊 Всего приглашений: {sum(p['invites'] for p in c.participants.values())}\n"
            
            if c.participants:
                top = max(c.participants.items(), key=lambda x: x[1]["invites"])
                contest_list += f"🏆 Лидер: @{top[1]['username']} ({top[1]['invites']})\n"
            
            contest_list += "\n"
        
        await query.edit_message_text(contest_list)
    
    elif data == "admin_stop":
        if user.id != ADMIN_ID:
            return
        
        active = [c for c in contests.values() if c.active]
        if not active:
            await query.edit_message_text("📋 Нет активных конкурсов")
            return
        
        keyboard = [[InlineKeyboardButton(
            f"Конкурс #{c.id[-8:]} (участников: {len(c.participants)})", 
            callback_data=f"stop_{c.id}"
        )] for c in active]
        
        await query.edit_message_text(
            "Выбери конкурс для завершения:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("stop_"):
        if user.id != ADMIN_ID:
            return
        
        contest_id = data.split("_", 1)[1]
        contest = contests.get(contest_id)
        
        if contest:
            await end_contest(context, contest)
            await query.edit_message_text(f"✅ Конкурс {contest_id} завершен!\n\nПобедители объявлены в канале.")
    
    elif data == "admin_winners":
        if user.id != ADMIN_ID:
            return
        
        finished = [c for c in contests.values() if not c.active]
        if not finished:
            await query.edit_message_text("📋 Нет завершенных конкурсов")
            return
        
        keyboard = [[InlineKeyboardButton(
            f"Конкурс #{c.id[-8:]}", 
            callback_data=f"showwin_{c.id}"
        )] for c in finished]
        
        await query.edit_message_text(
            "Выбери конкурс:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("showwin_"):
        if user.id != ADMIN_ID:
            return
        
        contest_id = data.split("_", 1)[1]
        contest = contests.get(contest_id)
        
        if not contest or not contest.participants:
            await query.edit_message_text("❌ Нет данных")
            return
        
        sorted_p = sorted(
            contest.participants.items(), 
            key=lambda x: x[1]["invites"], 
            reverse=True
        )
        
        result = f"🏆 ИТОГИ КОНКУРСА {contest_id[-8:]}\n\n"
        result += f"📊 Всего участников: {len(contest.participants)}\n"
        result += f"📊 Всего приглашений: {sum(p['invites'] for p in contest.participants.values())}\n\n"
        
        result += "🏅 ТОП-5:\n"
        for i, (uid, data) in enumerate(sorted_p[:5], 1):
            emoji = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
            result += f"{emoji} @{data['username']}: {data['invites']} приглашений\n"
            result += f"   ID для связи: {uid}\n"
        
        await query.edit_message_text(result)


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена создания конкурса"""
    if update.effective_user.id != ADMIN_ID or update.effective_chat.id != ADMIN_CHAT_ID:
        return
    
    user_id = update.effective_user.id
    if user_id in admin_states:
        state = admin_states[user_id]
        
        try:
            await context.bot.delete_message(
                chat_id=update.effective_chat.id,
                message_id=state['message_id']
            )
        except:
            pass
        
        del admin_states[user_id]
        
        msg = await update.message.reply_text("❌ Создание конкурса отменено")
        
        try:
            await update.message.delete()
        except:
            pass
        
        async def delete_msg():
            try:
                await context.bot.delete_message(
                    chat_id=update.effective_chat.id,
                    message_id=msg.message_id
                )
            except:
                pass
        
        context.job_queue.run_once(delete_msg, 3)
    else:
        msg = await update.message.reply_text("Нечего отменять")
        
        try:
            await update.message.delete()
        except:
            pass
        
        async def delete_msg():
            try:
                await context.bot.delete_message(
                    chat_id=update.effective_chat.id,
                    message_id=msg.message_id
                )
            except:
                pass
        
        context.job_queue.run_once(delete_msg, 3)


async def end_contest(context: ContextTypes.DEFAULT_TYPE, contest: Contest):
    """Завершение конкурса"""
    contest.active = False
    if not contest.participants:
        await context.bot.send_message(
            chat_id=contest.target_chat,
            text=f"🏁 Конкурс завершен!\n\n😔 К сожалению, участников не было."
        )
        return

    sorted_participants = sorted(
        contest.participants.items(), 
        key=lambda x: x[1]["invites"], 
        reverse=True
    )

    result = f"🏁 КОНКУРС ЗАВЕРШЕН!\n\n"
    result += f"📊 Участников: {len(contest.participants)}\n"
    result += f"📊 Всего приглашений: {sum(p['invites'] for p in contest.participants.values())}\n\n"

    result += f"🎁 ПРИЗЫ:\n{contest.prizes_text}\n\n"

    result += f"🏆 ПОБЕДИТЕЛИ:\n\n"
    for i, (uid, data) in enumerate(sorted_participants[:5], 1):
        emoji = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"][i-1]
        result += f"{emoji} @{data['username']} — {data['invites']} приглашений\n"

    result += f"\n🎉 Поздравляем победителей!"

    await context.bot.send_message(chat_id=contest.target_chat, text=result)

    admin_msg = f"✅ Конкурс завершен: {contest.id}\n\n{result}\n\n"
    admin_msg += "📱 Контакты победителей:\n"
    for i, (uid, data) in enumerate(sorted_participants[:3], 1):
        admin_msg += f"{i}. @{data['username']} (ID: {uid})\n"

    await context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=admin_msg)

    for i, (uid, data) in enumerate(sorted_participants[:3], 1):
        try:
            place = ["🥇 1-е", "🥈 2-е", "🥉 3-е"][i-1]
            await context.bot.send_message(
                chat_id=uid,
                text=f"🎉 ПОЗДРАВЛЯЕМ!\n\n"
                     f"Ты занял {place} место в конкурсе!\n"
                     f"👥 Твои приглашения: {data['invites']}\n\n"
                     f"Админ скоро свяжется с тобой для вручения приза! 🎁"
            )
        except:
            pass


async def track_new_members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отслеживание новых участников"""
    result = update.chat_member
    if result.new_chat_member.status not in ["member", "administrator"]:
        return

    if result.old_chat_member.status in ["member", "administrator"]:
        return

    if result.invite_link:
        invite_link = result.invite_link.invite_link
        
        if invite_link in user_invites:
            data = user_invites[invite_link]
            contest = contests.get(data["contest_id"])
            
            if contest and contest.active:
                inviter_id = data["user_id"]
                
                if inviter_id in contest.participants:
                    contest.participants[inviter_id]["invites"] += 1
                    new_count = contest.participants[inviter_id]["invites"]
                    
                    try:
                        sorted_p = sorted(contest.participants.items(), key=lambda x: x[1]["invites"], reverse=True)
                        position = next((i for i, (uid, _) in enumerate(sorted_p, 1) if uid == inviter_id), 0)
                        
                        await context.bot.send_message(
                            chat_id=inviter_id,
                            text=f"✅ +1 новое приглашение!\n\n"
                                 f"👥 Всего: {new_count}\n"
                                 f"📊 Твоё место: {position} из {len(contest.participants)}\n\n"
                                 f"Так держать! 💪"
                        )
                    except:
                        pass
                    
                    logger.info(f"User {inviter_id} +1 invite. Total: {new_count}")


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех ошибок"""
    logger.error(f"!!! ОШИБКА: {context.error}")
    logger.error(f"!!! Update: {update}")
    import traceback
    logger.error(f"!!! Traceback: {traceback.format_exc()}")


async def init_telethon_for_post():
    """Создаёт новое подключение Telethon для отправки поста"""
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start(phone=PHONE, password=PASSWORD)
    return client


def main():
    """Запуск бота"""
    # Создаем приложение
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_error_handler(error_handler)

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("concurs", concurs))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CommandHandler("work", work_command))

    # Обработчики
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(ChatMemberHandler(track_new_members, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_admin_messages))

    logger.info("🚀 Бот запущен с поддержкой конкурсов и постов через Telethon!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
