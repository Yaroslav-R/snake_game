# judge.py — ФИНАЛЬНЫЙ НЕУБИВАЕМЫЙ ВАРИАНТ (22 ноября 2025)
import asyncio
import logging
import shlex
import shutil
import os
import subprocess
import random
from collections import deque

SIZE = 30
APPLE = 1000
DIRECTIONS = {'U': (-1, 0), 'D': (1, 0), 'L': (0, -1), 'R': (0, 1)}
DEFAULT_MOVE = 'R'

logging.basicConfig(level=logging.INFO)

# добавляем класс змеи и симулятор ходов
class Snake:
    def __init__(self, x: int, y: int, sign: int):
        # sign: 1 для игрока, -1 для оппонента
        self.sign = sign
        self.body = deque()
        self.body.append((x, y))
        self.alive = True

    @property
    def head(self):
        # возвращает кортеж (x,y) головы
        return self.body[0]

    def length(self):
        return len(self.body)

def _move_from_char(ch):
    ch = (ch or "").strip().upper()
    if ch in DIRECTIONS:
        return DIRECTIONS[ch]
    return DIRECTIONS.get(DEFAULT_MOVE, (0, 1))

def apply_moves(field, snake1: Snake, snake2: Snake, move1: str, move2: str):
    """
    Применить одновременно ходы для двух змей.
    Обновляет field и тела змей. Возвращает dict с флагами живости.
    """
    H, W = SIZE, SIZE
    def inside(x, y): return 0 <= x < H and 0 <= y < W

    h1x, h1y = snake1.head
    h2x, h2y = snake2.head

    dx1, dy1 = _move_from_char(move1)
    dx2, dy2 = _move_from_char(move2)
    nx1, ny1 = h1x + dx1, h1y + dy1
    nx2, ny2 = h2x + dx2, h2y + dy2

    s1_will_die = not inside(nx1, ny1)
    s2_will_die = not inside(nx2, ny2)

    # head-on same cell
    if not s1_will_die and not s2_will_die and (nx1, ny1) == (nx2, ny2):
        snake1.alive = False
        snake2.alive = False
        for x, y in list(snake1.body): field[x][y] = 0
        for x, y in list(snake2.body): field[x][y] = 0
        return {'player_alive': False, 'opponent_alive': False, 'result': 'both_dead_headon'}

    # head-swap
    if (nx1, ny1) == (h2x, h2y) and (nx2, ny2) == (h1x, h1y):
        snake1.alive = False
        snake2.alive = False
        for x, y in list(snake1.body): field[x][y] = 0
        for x, y in list(snake2.body): field[x][y] = 0
        return {'player_alive': False, 'opponent_alive': False, 'result': 'both_dead_swap'}

    s1_grow = inside(nx1, ny1) and field[nx1][ny1] == APPLE
    s2_grow = inside(nx2, ny2) and field[nx2][ny2] == APPLE

    tail1 = snake1.body[-1]
    tail2 = snake2.body[-1]

    # collision with own body (exclude tail if it will move away)
    if not s1_will_die:
        body1_static = set(list(snake1.body)[:-1]) if not s1_grow else set(snake1.body)
        if (nx1, ny1) in body1_static:
            s1_will_die = True
    if not s2_will_die:
        body2_static = set(list(snake2.body)[:-1]) if not s2_grow else set(snake2.body)
        if (nx2, ny2) in body2_static:
            s2_will_die = True

    # collision into opponent static body
    if not s1_will_die:
        opp_static = set(list(snake2.body)[:-1]) if not s2_grow else set(snake2.body)
        if (nx1, ny1) in opp_static:
            s1_will_die = True
    if not s2_will_die:
        opp_static = set(list(snake1.body)[:-1]) if not s1_grow else set(snake1.body)
        if (nx2, ny2) in opp_static:
            s2_will_die = True

    # apply deaths
    if s1_will_die:
        snake1.alive = False
        for x, y in list(snake1.body): field[x][y] = 0
    if s2_will_die:
        snake2.alive = False
        for x, y in list(snake2.body): field[x][y] = 0

    if not snake1.alive and not snake2.alive:
        return {'player_alive': False, 'opponent_alive': False}

    # clear bodies before moving
    for x, y in list(snake1.body): field[x][y] = 0
    for x, y in list(snake2.body): field[x][y] = 0

    # advance
    if snake1.alive:
        snake1.body.appendleft((nx1, ny1))
        if not s1_grow:
            snake1.body.pop()
    if snake2.alive:
        snake2.body.appendleft((nx2, ny2))
        if not s2_grow:
            snake2.body.pop()

    # write back
    for x, y in snake1.body: field[x][y] = snake1.sign
    for x, y in snake2.body: field[x][y] = snake2.sign

    # respawn apple if eaten
    respawn = s1_grow or s2_grow
    if respawn:
        empty = [(i, j) for i in range(SIZE) for j in range(SIZE) if field[i][j] == 0]
        if empty:
            ax, ay = random.choice(empty)
            field[ax][ay] = APPLE

    return {'player_alive': snake1.alive, 'opponent_alive': snake2.alive}


async def play_match(player_cmd: str, opponent_cmd: str, match_id: str = "unknown") -> str:
    logging.info(f"[{match_id}] Запуск матча: {player_cmd} vs {opponent_cmd}")

    player = opponent = None
    try:
        async def _spawn(cmd, role):
            try:
                args = shlex.split(cmd)
                # если указан относительный путь (contains '/'), сделаем его абсолютным относительно cwd
                if os.path.sep in args[0] and not os.path.isabs(args[0]):
                    args[0] = os.path.join(os.getcwd(), args[0])
                # если найден в PATH — подменим на абсолютный путь
                found = shutil.which(args[0])
                if found:
                    args[0] = found
                # запускаем через exec (без shell) — безопаснее и предсказуемее
                proc = await asyncio.create_subprocess_exec(
                    *args,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=subprocess.STDOUT
                )
                logging.info(f"[{match_id}] spawned {role}: pid={getattr(proc,'pid',None)} resolved_cmd={args[0]}")
                return proc
            except FileNotFoundError as e:
                logging.error(f"[{match_id}] spawn {role} not found: {cmd} -> {e}")
                raise
            except Exception as e:
                logging.error(f"[{match_id}] spawn {role} error: {e}")
                raise

        player = await _spawn(player_cmd, "player")
        opponent = await _spawn(opponent_cmd, "opponent")
    except Exception:
        return "lose"

    # --- быстрый чек: вышли ли процессы сразу (executable not found / crash) ---
    await asyncio.sleep(0.05)
    if getattr(player, "returncode", None) is not None:
        out = ""
        try:
            out = (await asyncio.wait_for(player.stdout.read(), timeout=0.1)).decode(errors='ignore')
        except Exception:
            pass
        logging.error(f"[{match_id}] player exited immediately: returncode={player.returncode}, out={out[:200]!r}")
        return "lose"
    if getattr(opponent, "returncode", None) is not None:
        out = ""
        try:
            out = (await asyncio.wait_for(opponent.stdout.read(), timeout=0.1)).decode(errors='ignore')
        except Exception:
            pass
        logging.error(f"[{match_id}] opponent exited immediately: returncode={opponent.returncode}, out={out[:200]!r}")
        return "lose"

    field = [[0] * SIZE for _ in range(SIZE)]
    snake1 = Snake(4, 4, 1)
    snake2 = Snake(25, 25, -1)
    field[4][4] = 1
    field[25][25] = -1
    apple_timer = 0

    async def send_field(proc, name):
        if not proc or proc.stdin is None or proc.stdin.is_closing():
            logging.error(f"[{match_id}] send_field: proc {name} not ready")
            return False
        data = "\n".join(" ".join(map(str, row)) for row in field) + "\n\n"
        try:
            proc.stdin.write(data.encode())
            await proc.stdin.drain()
            logging.info(f"[{match_id}] field sent to {name} (pid={getattr(proc,'pid',None)})")
            return True
        except Exception as e:
            logging.error(f"[{match_id}] send_field error to {name}: {e}")
            return False
        
    # guard: чтобы не шлать поле несколько раз за один и тот же тур
    last_sent_turn = None

    async def send_fields_for(turn_label):
        nonlocal last_sent_turn
        # turn_label может быть 0 для начальной отправки или текущий номер хода
        if last_sent_turn == turn_label:
            logging.warning(f"[{match_id}] skip duplicate send_fields for turn={turn_label}")
            return True
        ok = True
        if not await send_field(player, "игрок"):
            ok = False
        if not await send_field(opponent, "противник"):
            ok = False
        if ok:
            last_sent_turn = turn_label
            logging.info(f"[{match_id}] field sent for turn={turn_label} (player_pid={getattr(player,'pid',None)}, opponent_pid={getattr(opponent,'pid',None)})")
            return True
        # cleanup on failure
        try:
            if player:
                player.kill(); await player.wait()
            if opponent:
                opponent.kill(); await opponent.wait()
        except:
            pass
        return False

    # Первая отправка поля — только один вызов (turn_label = 0)
    if not await send_fields_for(0):
        return "lose"

    # --- DIAG: короткий probe, но не шлём поле повторно здесь ---
    initial_probe = {"player": None, "opponent": None}
    for role, proc in (("player", player), ("opponent", opponent)):
        try:
            if proc and proc.stdout:
                probe = await asyncio.wait_for(proc.stdout.readline(), timeout=0.15)
                if probe:
                    initial_probe[role] = probe
                    logging.info(f"[{match_id}] probe output from {role} (pid={getattr(proc,'pid',None)}): {probe[:200]!r}")
                else:
                    logging.info(f"[{match_id}] probe: no output yet from {role} (pid={getattr(proc,'pid',None)})")
        except asyncio.TimeoutError:
            logging.info(f"[{match_id}] probe timeout reading from {role} (pid={getattr(proc,'pid',None)})")
        except Exception as e:
            logging.error(f"[{match_id}] probe read error from {role}: {e}")

    async def _read_move(role, proc, total_timeout=2.0):
        # если есть probe — вернуть его (оно может быть пустым/непустым)
        if initial_probe.get(role) is not None:
            data = initial_probe.pop(role)
        else:
            # читаем до первой непустой строки в пределах total_timeout
            loop = asyncio.get_event_loop()
            deadline = loop.time() + total_timeout
            data = b''
            while True:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    return b''  # таймаут — ничего не прочитали
                try:
                    chunk = await asyncio.wait_for(proc.stdout.readline(), timeout=min(0.5, remaining))
                except asyncio.TimeoutError:
                    return b''
                if not chunk:
                    return b''  # процесс закрылся / EOF
                # пропускаем чисто пустые строки (разделители)
                if chunk.strip() == b'':
                    continue
                data = chunk
                break

        # попытка съесть следующий разделитель (пустую строку) коротким таймаутом, не критично
        try:
            _ = await asyncio.wait_for(proc.stdout.readline(), timeout=0.02)
        except Exception:
            pass

        return data

    # игровой цикл — после обработки ходов отправляем поле ровно один раз (через send_fields_for(turn))
    for turn in range(1, 5001):
        apple_timer += 1

        try:
            p_task = asyncio.create_task(_read_move("player", player, total_timeout=2.0))
            o_task = asyncio.create_task(_read_move("opponent", opponent, total_timeout=2.0))
            p_bytes, o_bytes = await asyncio.wait_for(asyncio.gather(p_task, o_task), timeout=2.5)
        except asyncio.TimeoutError:
            logging.warning(f"[{match_id}] timeout waiting for moves (player_pid={getattr(player,'pid',None)}, opponent_pid={getattr(opponent,'pid',None)})")
            # debug + cleanup...
            try:
                if player: player.kill(); await player.wait()
                if opponent: opponent.kill(); await opponent.wait()
            except:
                pass
            return "lose"

        # проверка закрытия процессов...
        if not p_bytes or not o_bytes:
            # для дебага — читаем остаточный вывод оппонента
            rem = ""
            try:
                if opponent and opponent.stdout:
                    rem = (await asyncio.wait_for(opponent.stdout.read(), timeout=0.1)).decode(errors='ignore')
            except Exception:
                pass
            logging.error(f"[{match_id}] player process closed (returncode={player.returncode}), opponent rem_out={rem[:200]!r}")
            try:
                if opponent:
                    opponent.kill(); await opponent.wait()
            except:
                pass
            return "lose"
        if not o_bytes:
            rem = ""
            try:
                if player and player.stdout:
                    rem = (await asyncio.wait_for(player.stdout.read(), timeout=0.1)).decode(errors='ignore')
            except Exception:
                pass
            logging.error(f"[{match_id}] opponent process closed (returncode={opponent.returncode}), player rem_out={rem[:200]!r}")
            try:
                if player:
                    player.kill(); await player.wait()
            except:
                pass
            return "lose"

        # после await asyncio.gather(...)
        # логируем raw bytes и декодированную строку — это покажет пустые строки и прочие символы
        logging.debug(f"[{match_id}] raw player bytes: {p_bytes!r}, raw opponent bytes: {o_bytes!r}")
        p_line = p_bytes.decode(errors='ignore').strip()
        o_line = o_bytes.decode(errors='ignore').strip()

        # теперь p_line и o_line безопасно использовать
        # применяем ходы к симулятору
        res = apply_moves(field, snake1, snake2, p_line, o_line)

        # логируем длины и исход хода
        logging.info(f"[{match_id}] turn={turn} moves: player='{p_line}' opponent='{o_line}' len1={snake1.length()} len2={snake2.length()}")

        # проверяем результаты
        pa = res.get('player_alive', True)
        oa = res.get('opponent_alive', True)
        if not pa and not oa:
            # оба умерли
            try:
                if player: player.kill(); await player.wait()
                if opponent: opponent.kill(); await opponent.wait()
            except:
                pass
            return "draw"
        if not pa:
            try:
                if player: player.kill(); await player.wait()
                if opponent: opponent.kill(); await opponent.wait()
            except:
                pass
            return "lose"
        if not oa:
            try:
                if player: player.kill(); await player.wait()
                if opponent: opponent.kill(); await opponent.wait()
            except:
                pass
            return "win"

        # продолжим: отправить обновлённое поле ниже (send_fields_for(turn))
        if not await send_fields_for(turn):
            return "lose"