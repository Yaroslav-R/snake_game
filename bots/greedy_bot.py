# bots/greedy_bot.py
import sys
import random

SZ = 30
APPLE = 1000

def read_field():
    field = []
    while len(field) < SZ:
        line = sys.stdin.readline()
        if not line:
            return None  # EOF
        line = line.strip()
        if not line:
            continue
        field.append(list(map(int, line.split())))
    # consume one separating empty line if present
    _ = sys.stdin.readline()
    return field

def decide_move(field):
    hx = hy = -1
    ax = ay = -1
    for i in range(SZ):
        for j in range(SZ):
            if field[i][j] == 1:
                hx, hy = i, j
            if field[i][j] == APPLE:
                ax, ay = i, j
    if ax == -1:
        return random.choice("ULRD")
    if abs(ax - hx) > abs(ay - hy):
        return "D" if ax > hx else "U"
    else:
        return "R" if ay > hy else "L"

def main():
    while True:
        field = read_field()
        if field is None:
            break
        move = decide_move(field)
        print(move)
        print()
        sys.stdout.flush()

if __name__ == "__main__":
    main()