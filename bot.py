# bot.py — РАБОЧАЯ ВЕРСИЯ ДЕКАБРЬ 2025 (исправлено всё)
import asyncio
import logging
import os
import re
import subprocess
import time
from datetime import datetime
import uuid
import shutil

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton,
    FSInputFile, ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy import select, func, delete, update

import config
from database import AsyncSessionLocal
from models import User, Team, TeamMember, Submission
from judge import play_match
from database import engine

logging.basicConfig(level=logging.INFO)
bot = Bot(token=config.BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
router = Router()

SUBMISSIONS_DIR = "submissions"
os.makedirs(SUBMISSIONS_DIR, exist_ok=True)

# список текстов кнопок, которые не должны трактоваться как название команды
RESERVED_BUTTONS = {
    "Информация о конкурсе", "Информация о задаче", "Команды: создать / вступить",
    "Моя команда", "Покинуть команду", "Отправить решение", "Моя статистика",
    "Топ-10 игроков/команд", "Создать свою команду", "Назад в главное меню"
}

# === FSM для создания команды ===
class CreateTeam(StatesGroup):
    waiting_name = State()

# === Клавиатура ===
def main_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="Информация о конкурсе")],
        [KeyboardButton(text="Информация о задаче")],
        [KeyboardButton(text="Команды: создать / вступить")],
        [KeyboardButton(text="Моя команда")],
        [KeyboardButton(text="Покинуть команду")],
        [KeyboardButton(text="Отправить решение")],
        [KeyboardButton(text="Моя статистика")],
        [KeyboardButton(text="Топ-10 игроков/команд")]
    ], resize_keyboard=True)

# === Вспомогательное ===
async def get_user(session, user):
    u = await session.get(User, user.id)
    if not u:
        u = User(id=user.id, username=user.username, full_name=user.full_name or "NoName")
        session.add(u)
        await session.commit()
    return u

async def get_user_team(session, user_id):
    logging.debug(f"[db] get_user_team: user_id={user_id}")
    res = await session.execute(
        select(Team).join(TeamMember, TeamMember.team_id == Team.id).where(TeamMember.user_id == user_id)
    )
    team = res.scalar_one_or_none()
    logging.info(f"[db] get_user_team -> team_id={(team.id if team else None)} for user_id={user_id}")
    return team

async def get_submission_stats(session, user_id):
    logging.debug(f"[db] get_submission_stats: user_id={user_id}")
    team = await get_user_team(session, user_id)
    if team:
        member_ids = [m.user_id for m in team.members]
        logging.info(f"[db] get_submission_stats: team_id={team.id} members={member_ids}")
        stmt = select(func.sum(Submission.wins), func.sum(Submission.games)).where(Submission.user_id.in_(member_ids))
    else:
        logging.info(f"[db] get_submission_stats: personal stats for user_id={user_id}")
        stmt = select(func.sum(Submission.wins), func.sum(Submission.games)).where(Submission.user_id == user_id)
    res = await session.execute(stmt)
    wins, games = res.first()
    logging.info(f"[db] get_submission_stats -> wins={wins} games={games} for user_id={user_id} team_id={(team.id if team else None)}")
    return (wins or 0), (games or 0)

# @router.message()
# async def _debug_all_messages(message: Message):
#     logging.info(f"[debug_msg] from={message.from_user.id} user='{message.from_user.full_name}' text={message.text!r} chat_id={message.chat.id}")
#     # не ответим здесь, только логируем

# === Старт ===
@router.message(CommandStart())
async def start(message: Message):
    async with AsyncSessionLocal() as session:
        await get_user(session, message.from_user)
    await message.answer(
        "⚔ Змейка 30×30\n\n"
        "• Команды до 3 человек или личное участие\n"
        "• .cpp / .py\n"
        "• Победа — 250 длины\n"
        "• Яблоко ≈ раз в 10 ходов\n\n"
        "Сообщить об ошибке @YarSlv3",
        reply_markup=main_kb()
    )

@router.message(F.text == "Информация о конкурсе")
async def rules(message: Message):
    await message.answer(
        "⚔ Змейка 30×30\n\n"
        "• Команды до 3 человек или личное участие\n"
        "• .cpp / .py\n"
        "• Победа — 250 длины\n"
        "• Яблоко ≈ раз в 10 ходов\n\n"
        "Сообщить об ошибке @YarSlv3",
        reply_markup=main_kb()
    )

@router.message(F.text == "Информация о задаче")
async def rules(message: Message):
    await message.answer_document(FSInputFile("problem.pdf"))

# === Команды ===
@router.message(F.text == "Команды: создать / вступить")
async def team_menu(message: Message, state: FSMContext):
    kb = ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="Создать свою команду")],
        [KeyboardButton(text="Назад в главное меню")]
    ], resize_keyboard=True)
    await message.answer("Что хочешь сделать?", reply_markup=kb)

@router.message(F.text == "Создать свою команду")
async def create_team_start(message: Message, state: FSMContext):
    async with AsyncSessionLocal() as session:
        if await get_user_team(session, message.from_user.id):
            await message.answer("Ты уже в команде!", reply_markup=main_kb())
            return
    await state.set_state(CreateTeam.waiting_name)
    await message.answer("Введи название команды (3–20 символов):", reply_markup=ReplyKeyboardRemove())

@router.message(CreateTeam.waiting_name)
async def create_team_finish(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 3 or len(name) > 20:
        await message.answer("Название должно быть от 3 до 20 символов!")
        return

    async with AsyncSessionLocal() as session:
        exists = await session.execute(select(Team).where(Team.name == name))
        if exists.scalar_one_or_none():
            await message.answer("Команда с таким именем уже существует!")
            return

        team = Team(name=name, captain_id=message.from_user.id)
        session.add(team)
        session.add(TeamMember(team=team, user_id=message.from_user.id))
        await session.commit()

    await state.clear()
    await message.answer(f"Команда «{name}» создана! Ты — капитан.", reply_markup=main_kb())

@router.message(F.text == "Назад в главное меню")
async def back_to_main(message: Message):
    await message.answer("Главное меню", reply_markup=main_kb())

# === Вступить в команду (по названию) ===
@router.message(lambda message: (
    isinstance(message.text, str)
    and re.fullmatch(r'^[A-Za-zА-Яа-я0-9_\-\s]{3,20}$', message.text.strip())
    and message.text.strip() not in RESERVED_BUTTONS
))
async def try_join_team(message: Message):
    name = message.text.strip()
    async with AsyncSessionLocal() as session:
        team = (await session.execute(select(Team).where(Team.name == name))).scalar_one_or_none()
        if not team:
            return  # молчим, неверное имя

        if await get_user_team(session, message.from_user.id):
            await message.answer("Ты уже в команде!")
            return

        members_count = await session.execute(select(func.count()).select_from(TeamMember).where(TeamMember.team_id == team.id))
        if members_count.scalar_one() >= 3:
            await message.answer("Команда уже полная!")
            return

        session.add(TeamMember(team_id=team.id, user_id=message.from_user.id))
        await session.commit()

        await message.answer(f"Добро пожаловать в «{name}»!", reply_markup=main_kb())
        try:
            await bot.send_message(team.captain_id, f"Новый боец!\n{message.from_user.full_name} в команде «{name}»")
        except:
            pass

# === Моя команда, покинуть ===
@router.message(F.text == "Моя команда")
async def my_team(message: Message):
    logging.info(f"[my_team] called by user_id={message.from_user.id}")
    try:
        async with AsyncSessionLocal() as session:
            team = await get_user_team(session, message.from_user.id)
            if not team:
                logging.info(f"[my_team] user_id={message.from_user.id} has no team")
                await message.answer("Ты не в команде", reply_markup=main_kb())
                return

            # явный запрос участников через TeamMember
            res = await session.execute(
                select(User).join(TeamMember, TeamMember.user_id == User.id).where(TeamMember.team_id == team.id)
            )
            members = res.scalars().all()
            member_ids = [u.id for u in members]
            logging.info(f"[my_team] team_id={team.id} captain_id={team.captain_id} members={member_ids}")

            text_lines = [f"Команда: <b>{team.name}</b>", f"Участников: {len(members)}/3"]
            if team.captain_id == message.from_user.id:
                text_lines.append("Ты — капитан 👑")
            text_lines.append("\nУчастники:")
            for u in members:
                role = " 👑" if u.id == team.captain_id else ""
                username = f" @{u.username}" if u.username else ""
                text_lines.append(f"• {u.full_name}{username}{role}")

            await message.answer("\n".join(text_lines), parse_mode="HTML", reply_markup=main_kb())
    except Exception:
        logging.exception("[my_team] error")
        await message.answer("Не удалось получить информацию о команде. Попробуй позже.", reply_markup=main_kb())

@router.message(F.text == "Покинуть команду")
async def leave_team(message: Message):
    logging.info(f"[leave_team] called by user_id={message.from_user.id}")
    try:
        async with AsyncSessionLocal() as session:
            team = await get_user_team(session, message.from_user.id)
            if not team:
                logging.info(f"[leave_team] user_id={message.from_user.id} not in any team")
                await message.answer("Ты не в команде", reply_markup=main_kb())
                return

            logging.info(f"[leave_team] deleting TeamMember for user_id={message.from_user.id} team_id={team.id}")
            await session.execute(delete(TeamMember).where(TeamMember.user_id == message.from_user.id))
            # commit to make deletion visible and stable for subsequent selects/logic
            await session.commit()
            logging.debug(f"[leave_team] deletion committed for user_id={message.from_user.id}")

            # получаем оставшихся участников
            res = await session.execute(
                select(TeamMember.user_id).where(TeamMember.team_id == team.id)
            )
            remaining = [r[0] for r in res.all()]
            logging.info(f"[leave_team] remaining members for team_id={team.id}: {remaining}")

            if not remaining:
                # больше никого — удаляем команду
                # reload team to attach to session (after commit team may be detached)
                team_obj = await session.get(Team, team.id)
                if team_obj:
                    await session.delete(team_obj)
                    await session.commit()
                logging.info(f"[leave_team] team_id={team.id} removed (no remaining members)")
                await message.answer("Покинул команду. Команда распущена (больше нет участников).", reply_markup=main_kb())
                return

            # если уходящий был капитаном — назначаем нового
            if team.captain_id == message.from_user.id:
                new_cap = remaining[0]
                logging.info(f"[leave_team] transferring captaincy of team_id={team.id} to user_id={new_cap}")
                team_obj = await session.get(Team, team.id)
                team_obj.captain_id = new_cap
                await session.commit()
                try:
                    await bot.send_message(new_cap, f"Ты теперь капитан «{team.name}»")
                except Exception:
                    logging.exception("[leave_team] notify new captain failed")
                await message.answer("Покинул команду. Капитанство передано.", reply_markup=main_kb())
                return

            # просто покинул, есть другие участники
            await session.commit()
            logging.info(f"[leave_team] user_id={message.from_user.id} left team_id={team.id}")
            await message.answer("Покинул команду", reply_markup=main_kb())
    except Exception:
        logging.exception("[leave_team] error")
        try:
            await message.answer("Не удалось покинуть команду — попробуй позже.", reply_markup=main_kb())
        except:
            pass

# === Приём решений ===
@router.message(F.text == "Отправить решение")
async def ask_code(message: Message):
    await message.answer(
        "Пришли свой код как <b>документ</b>:\n\n"
        "• Скрепка → Документ\n"
        "• Поддерживается: .cpp, .py, .exe\n"
        "• Можно .txt → переименуй в .cpp"
    )

@router.message(F.document)
async def receive_code(message: Message):
    file = message.document
    file_name = file.file_name or f"unknown_{message.from_user.id}.bin"
    ext = file_name.split(".")[-1].lower()

    if ext not in ["cpp", "c", "cc", "cxx", "py", "exe"]:
        await message.answer("Поддерживаются только .cpp, .py, .exe")
        return

    await message.answer("Скачиваю твой код...")

    file_path = f"{SUBMISSIONS_DIR}/{message.from_user.id}_{int(time.time())}_{file_name}"
    
    try:
        await bot.download(file, destination=file_path)
    except Exception as e:
        await message.answer("Не удалось скачать файл. Попробуй ещё раз.")
        logging.error(f"Download failed: {e}")
        return


    # Тестируем против wall_bot и random_bot
    opponents = [
        "bots/wall_bot",
        "bots/random_bot",
        "python3 bots/greedy_bot.py"
    ]
    results = []

    for opp in opponents:
        match_id = str(uuid.uuid4())[:8]
        if ext in ["cpp", "c", "cc", "cxx"]:
            exe = file_path.rsplit(".", 1)[0]
            compile_res = subprocess.run(
                ["g++", "-O2", "-static", "-std=c++17", "-o", exe, file_path],
                capture_output=True, text=True, timeout=20
            )
            if compile_res.returncode != 0:
                await message.answer(f"Ошибка компиляции:\n<pre>{compile_res.stderr[-1400:]}</pre>", parse_mode="HTML")
                os.remove(file_path)
                return
            cmd = exe
        elif ext == "py":
            cmd = f"python3 {file_path}"
        else:  # exe
            os.chmod(file_path, 0o755)
            cmd = file_path

        result = await play_match(cmd, opp, match_id)
        results.append(result)

        if os.path.exists(cmd) and cmd != file_path:
            os.remove(cmd)

    wins = results.count("win")
    games = len(results)

    async with AsyncSessionLocal() as session:
        sub = Submission(
            user_id=message.from_user.id,
            filename=file.file_name,
            language=ext,
            wins=wins,
            games=games
        )
        session.add(sub)
        await session.commit()

    stats = "\n".join([
        "Против wall_bot: " + ("Победа ✅" if results[0] == "win" else "Поражение ❌"),
        "Против random_bot: " + ("Победа ✅" if results[1] == "win" else "Поражение ❌"),
        "Против greedy_bot: " + ("Победа ✅" if results[2] == "win" else "Поражение ❌"),
        f"\nИтого: {wins}/{games} побед"
    ])

    await message.answer(f"Решение принято!\n\n{stats}", reply_markup=main_kb())

# === Статистика ===
@router.message(F.text == "Моя статистика")
async def my_stats(message: Message):
    logging.info(f"[my_stats] invoked by user_id={message.from_user.id!r} text={message.text!r}")
    try:
        async with AsyncSessionLocal() as session:
            wins, games = await get_submission_stats(session, message.from_user.id)
            team = await get_user_team(session, message.from_user.id)
        if games:
            winrate = f"{wins/games:.1%}"
            text = f"Твоя статистика:\nПобед: {wins}\nИгр: {games}\nВинрейт: {winrate}"
        else:
            text = "Ещё нет отправок"
        if team:
            text = f"Команда «{team.name}»\n" + text
        await message.answer(text, reply_markup=main_kb())
    except Exception:
        logging.exception("[my_stats] error")
        try:
            await message.answer("Не удалось получить статистику. Попробуй позже.", reply_markup=main_kb())
        except:
            pass

@router.message(F.text == "Топ-10 игроков/команд")
async def top10(message: Message):
    async with AsyncSessionLocal() as session:
        # Личный зачёт
        personal = await session.execute(
            select(User.full_name, func.sum(Submission.wins), func.sum(Submission.games))
            .join(Submission)
            .group_by(User.id)
            .order_by(func.sum(Submission.wins).desc())
            .limit(10)
        )
        lines = ["🏆 ТОП-10 игроков:"]
        for name, w, g in personal:
            lines.append(f"{w}/{g} — {name}")

        # Командный зачёт
        teams = await session.execute(
            select(Team.name, func.sum(Submission.wins), func.sum(Submission.games))
            .join(TeamMember)
            .join(Submission, Submission.user_id == TeamMember.user_id)
            .group_by(Team.id)
            .order_by(func.sum(Submission.wins).desc())
            .limit(10)
        )
        lines.append("\n🏆 ТОП-10 команд:")
        for name, w, g in teams:
            lines.append(f"{w}/{g} — {name}")

        await message.answer("\n".join(lines) or "Пока нет данных", reply_markup=main_kb())

# === Запуск ===
async def on_startup():
    from models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Бот запущен — всё работает!")

async def main():
    dp.startup.register(on_startup)
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())