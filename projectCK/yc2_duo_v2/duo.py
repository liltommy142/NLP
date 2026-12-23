"""Run the existing YC2 V2 commands with independent stores for groups A and B."""

import argparse
import subprocess
import sys
import threading
import time
from contextlib import ExitStack
from pathlib import Path

from yc2_v2.browser import load_cookies
from yc2_v2.cli import parser as v2_parser
from yc2_v2.config import load_config
from yc2_v2.checkpoint import WriterLock
from yc2_v2.export import export_merged
from yc2_v2.storage import Store


ROOT = Path(__file__).resolve().parent
GROUPS = {"A": ("322453387859386", "group_a.toml"),
          "B": ("410695995676821", "group_b.toml")}


def check_accounts(configs):
    accounts = set()
    for label, config in configs.items():
        try:
            cookies = load_cookies(config.paths.cookies)
        except (OSError, ValueError) as error:
            raise ValueError(f"Group {label}: {error}") from None
        ids = {item["value"] for item in cookies if item["name"] == "c_user" and item["value"]}
        if len(ids) != 1:
            raise ValueError(f"Group {label}: cookie file must identify one Facebook account")
        if accounts & ids:
            raise ValueError("Groups A and B must use distinct Facebook accounts")
        accounts.update(ids)


def forward_output(label, stream):
    for line in stream:
        print(f"[{label}] {line}", end="" if line.endswith("\n") else "\n", flush=True)


def stop_children(children):
    # Ctrl+C is delivered to every process attached to the same console. Give
    # V2 time to finish its cleanup before terminating a child that stays open.
    deadline = time.monotonic() + 15
    for child in children.values():
        try:
            child.wait(timeout=max(0, deadline - time.monotonic()))
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if child.poll() is None:
                child.terminate()


def run_groups(commands):
    children = {}
    readers = []
    with ExitStack() as stack:
        try:
            for label, command in commands.items():
                child = stack.enter_context(subprocess.Popen(
                    command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    encoding="utf-8", errors="replace",
                ))
                children[label] = child
                reader = threading.Thread(target=forward_output, args=(label, child.stdout), daemon=True)
                reader.start()
                readers.append(reader)
            results = {label: child.wait() for label, child in children.items()}
        except KeyboardInterrupt:
            stop_children(children)
            return 130
        except OSError:
            for child in children.values():
                if child.poll() is None:
                    child.terminate()
            raise
        finally:
            for reader in readers:
                reader.join(timeout=2)
    if len(results) > 1:
        print("Exit codes: " + ", ".join(f"{label}={code}" for label, code in results.items()), flush=True)
    for code in (130, 1, 2):
        if code in results.values():
            return code
    return int(any(results.values()))


def sync_totals(configs):
    failed = False
    for label, config in configs.items():
        try:
            with WriterLock(config.paths.session / "totals"), Store(config.paths.database, config.group_id) as store:
                with store.db:
                    store.db.execute("BEGIN")
                    result = export_merged(store, ROOT, store.status()["unique_known_ids"], group_filename=True)
            print(f"[{label}] {result['rows']:,} ID | {result['output'] or 'Kho trống'}", flush=True)
        except (OSError, ValueError) as error:
            print(f"[{label}] Không đồng bộ được file tổng: {error}", file=sys.stderr)
            failed = True
    return int(failed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "status", "stats", "plan", "doctor", "validate", "export",
                                            "backup", "import-legacy", "sync"))
    parser.add_argument("--group", choices=("A", "B", "both"), default="both")
    parser.add_argument("--once", action="store_true", help="run one workers batch per group")
    parser.add_argument("--two-accounts", action="store_true", help="use both accounts for group B")
    args, options = parser.parse_known_args(argv)
    if args.once and args.command != "run":
        parser.error("--once only applies to run")
    if args.command == "sync" and options:
        parser.error("sync only accepts --group")
    if args.two_accounts and (args.command != "run" or args.group != "B"):
        parser.error("--two-accounts requires run --group B")
    labels = list(GROUPS) if args.group == "both" else [args.group]
    command = "workers" if args.command == "run" else args.command
    if command == "export":
        options = ["--group-filename", *options]
    if args.command == "run" and not args.once:
        options = ["--auto", "--wait-on-limit", *options]
    if args.command == "run":
        if not any(option == "--log-format" or option.startswith("--log-format=") for option in options):
            options = ["--log-format", "pretty", *options]
        if "--show-posts" not in options:
            options.append("--show-posts")
    commands = {}
    configs = {}
    try:
        for label in labels:
            group_id, filename = GROUPS[label]
            path = ROOT / filename
            config = load_config(path)
            if config.group_id != group_id:
                raise ValueError(f"Group {label} must use Facebook group {group_id}")
            configs[label] = config
            if command == "sync":
                continue
            if args.two_accounts:
                secondary = load_config(ROOT / GROUPS["A"][1])
                check_accounts({"A": secondary, "B": config})
                options = ["--mode", "new", *options, "--secondary-cookies", str(secondary.paths.cookies)]
            forwarded = ["--config", str(path), command, *options]
            v2_parser().parse_args(forwarded)
            commands[label] = [sys.executable, "-X", "utf8", "-u", "-m", "yc2_v2", *forwarded]
        if len({config.paths.runs for config in configs.values()}) != len(configs):
            raise ValueError("Each group must use a separate runs directory")
        if command in {"workers", "doctor"} and not args.two_accounts:
            check_accounts(configs)
        if command == "sync":
            return sync_totals(configs)
        result = run_groups(commands)
        if command == "workers":
            sync_result = sync_totals(configs)
            return result or sync_result
        return result
    except (OSError, ValueError) as error:
        print(f"YC2 Duo V2: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
