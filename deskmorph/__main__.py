"""Entry point: GUI without arguments, CLI with a sub-command."""

from __future__ import annotations

import argparse
import sys

from . import APP_NAME, VERSION


def _cli(argv: list[str]) -> int:
    from . import applier, assets, doctor, profiles

    parser = argparse.ArgumentParser(prog="deskmorph", description=f"{APP_NAME} {VERSION}: "
                                     "switch the whole GNOME desktop look and layout.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list available looks")
    ap = sub.add_parser("apply", help="apply a look")
    ap.add_argument("look", choices=[p.id for p in profiles.PROFILES])
    ap.add_argument("--variant", help="light / dark where supported")
    ap.add_argument("--no-gtk4", action="store_true", help="do not theme libadwaita apps")
    sub.add_parser("restore", help="restore your original layout")
    sub.add_parser("revert", help="undo the most recent apply")
    fp = sub.add_parser("fetch", help="download looks for offline use")
    fp.add_argument("--all", action="store_true", required=True)
    sub.add_parser("doctor", help="check environment and installation")
    sub.add_parser("status", help="show the current look")
    sub.add_parser("install-quick-switch", help="add the look switcher menu to the top bar")
    args = parser.parse_args(argv)

    def say(msg: str) -> None:
        print(msg, flush=True)

    if args.cmd == "list":
        cur = applier.current() or {}
        for p in profiles.PROFILES:
            mark = "*" if cur.get("profile") == p.id else " "
            variants = "/".join(v.id for v in p.variants)
            print(f"{mark} {p.id:<10} {p.label:<11} [{variants}]  inspired by {p.inspired_by}")
        return 0
    if args.cmd == "status":
        cur = applier.current()
        print(f"{cur['profile']} ({cur['variant']})" if cur else "original")
        return 0
    if args.cmd == "doctor":
        return doctor.print_report()
    if args.cmd == "fetch":
        assets.fetch_all(say)
        say("All looks downloaded. Switching now works offline.")
        return 0

    app = applier.Applier(progress=say)
    if args.cmd == "install-quick-switch":
        if app.install_companion():
            say("Quick switch installed. Log out and back in once to see it.")
        else:
            say("Quick switch enabled.")
        return 0
    if args.cmd == "apply":
        res = app.apply(args.look, args.variant, gtk4_override=False if args.no_gtk4 else None)
        for w in res.warnings:
            say(f"warning: {w}")
        if res.needs_logout:
            say("Log out and back in once to activate newly installed Shell extensions.")
        say("Restart open apps for the theme to apply everywhere.")
        return 0
    if args.cmd == "restore":
        app.restore_original()
        return 0
    if args.cmd == "revert":
        app.revert_last(None)
        return 0
    return 2


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and not argv[0].startswith("--gapplication"):
        try:
            return _cli(argv)
        except KeyboardInterrupt:
            return 130
        except Exception as exc:  # user-facing error, no traceback
            print(f"error: {exc}", file=sys.stderr)
            return 1
    from .app import run_gui

    return run_gui(argv)


if __name__ == "__main__":
    sys.exit(main())
