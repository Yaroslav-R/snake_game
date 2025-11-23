# ...existing code...
import sys
import collections

SZ = 30
APPLE = 1000
DIRECTIONS = {'U': (-1, 0), 'D': (1, 0), 'L': (0, -1), 'R': (0, 1)}
DIR_KEYS = ['U', 'D', 'L', 'R']

def read_field():
    field = []
    while len(field) < SZ:
        line = sys.stdin.readline()
        if line == '':
            return None
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < SZ:
            # try to skip malformed line
            continue
        field.append([int(x) for x in parts[:SZ]])
    # consume one separating empty line if present
    _ = sys.stdin.readline()
    return field

def inside(x, y):
    return 0 <= x < SZ and 0 <= y < SZ

def find_head_and_apple(field):
    head = None
    apple = None
    for i in range(SZ):
        for j in range(SZ):
            if field[i][j] == 1:
                head = (i, j)
            if field[i][j] == APPLE:
                apple = (i, j)
    return head, apple

def bfs_path(field, start, goal):
    q = collections.deque([start])
    prev = {start: None}
    while q:
        cur = q.popleft()
        if cur == goal:
            # reconstruct
            path = []
            node = cur
            while prev[node] is not None:
                path.append(node)
                node = prev[node]
            path.reverse()
            return path
        for d in DIR_KEYS:
            dx, dy = DIRECTIONS[d]
            nx, ny = cur[0] + dx, cur[1] + dy
            if not inside(nx, ny):
                continue
            # walkable if empty or apple (apple cell)
            if (nx, ny) not in prev and (field[nx][ny] == 0 or field[nx][ny] == APPLE):
                prev[(nx, ny)] = cur
                q.append((nx, ny))
    return None

def flood_count(field, start):
    if not inside(*start):
        return 0
    if field[start[0]][start[1]] != 0 and field[start[0]][start[1]] != APPLE:
        return 0
    seen = set([start])
    q = collections.deque([start])
    while q:
        x, y = q.popleft()
        for d in DIR_KEYS:
            dx, dy = DIRECTIONS[d]
            nx, ny = x + dx, y + dy
            if inside(nx, ny) and (nx, ny) not in seen and (field[nx][ny] == 0 or field[nx][ny] == APPLE):
                seen.add((nx, ny))
                q.append((nx, ny))
    return len(seen)

def best_safe_move(field, head):
    # try path to apple
    head_pos, apple = find_head_and_apple(field)
    if head_pos is None:
        return 'R'
    if apple:
        path = bfs_path(field, head_pos, apple)
        if path:
            next_cell = path[0]
            # simulate stepping into next_cell (mark head cell free, next occupied)
            sim = [row[:] for row in field]
            # free current head (we assume body movement frees tail; conservative: leave as empty)
            sim[head_pos[0]][head_pos[1]] = 0
            # occupy next
            sim[next_cell[0]][next_cell[1]] = 1
            area = flood_count(sim, next_cell)
            if area > 10:  # threshold, can be tuned
                # return move that leads to next_cell
                dx = next_cell[0] - head_pos[0]
                dy = next_cell[1] - head_pos[1]
                for k, v in DIRECTIONS.items():
                    if v == (dx, dy):
                        return k
    # else: try candidate moves sorted by reachable area
    best = None
    best_area = -1
    for k, (dx, dy) in DIRECTIONS.items():
        nx, ny = head_pos[0] + dx, head_pos[1] + dy
        if not inside(nx, ny):
            continue
        if field[nx][ny] != 0 and field[nx][ny] != APPLE:
            continue
        sim = [row[:] for row in field]
        sim[head_pos[0]][head_pos[1]] = 0
        sim[nx][ny] = 1
        area = flood_count(sim, (nx, ny))
        if area > best_area:
            best_area = area
            best = k
    if best is None:
        return 'R'
    return best

def main():
    while True:
        field = read_field()
        if field is None:
            break
        head, _ = find_head_and_apple(field)
        if head is None:
            print('R')
            print()
            sys.stdout.flush()
            continue
        move = best_safe_move(field, head)
        print(move)
        print()
        sys.stdout.flush()

if __name__ == "__main__":
    main()
# ...existing code...