"""没有参数时打开窗口应用；带 --cli 时走命令行。"""
import sys


def main() -> int:
    if "--cli" in sys.argv:
        from weyear.cli import main as cli
        return cli([a for a in sys.argv[1:] if a != "--cli"])
    from weyear.app import main as gui
    return gui(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
