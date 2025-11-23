import asyncio

FIELD_SIZE = 30

async def main():
    cmd = "./bots/wall_bot"  # <- попробуй ./bots/wall_bot и bots/wall_bot
    proc = await asyncio.create_subprocess_exec(
        cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    field = "\n".join(" ".join(["0"]*FIELD_SIZE) for _ in range(FIELD_SIZE)) + "\n\n"
    print("writing field...")
    proc.stdin.write(field.encode()); await proc.stdin.drain()
    try:
        out = await asyncio.wait_for(proc.stdout.readline(), timeout=2.0)
        print("stdout line:", out.decode(errors="ignore").rstrip())
    except asyncio.TimeoutError:
        print("timeout waiting for reply")
        # прочитаем stderr if any
        try:
            err = await asyncio.wait_for(proc.stderr.read(), timeout=0.1)
            print("stderr:", err.decode(errors="ignore"))
        except Exception:
            pass
    finally:
        try:
            proc.kill()
            await proc.wait()
        except:
            pass

if __name__ == "__main__":
    asyncio.run(main())