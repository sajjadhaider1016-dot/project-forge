import argparse
from pathlib import Path

from todo.store import Store


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="todo")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("text")
    sub.add_parser("list")
    args = p.parse_args(argv)
    store = Store(Path.home() / ".todo.json")
    if args.cmd == "add":
        print(store.add(args.text)["id"])
    else:
        for t in store.load():
            print(f"[{'x' if t['done'] else ' '}] {t['id']} {t['text']}")
    return 0
