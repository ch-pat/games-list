#!/usr/bin/env python3
"""Manage the game catalogue and publish its updated site."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
GAMES_FILE = ROOT / "data" / "games.json"


def add_game(title, catalog_path=GAMES_FILE):
    title = title.strip()
    if not title:
        raise ValueError("The game title cannot be empty.")

    catalog_path = Path(catalog_path)
    games = json.loads(catalog_path.read_text(encoding="utf-8"))
    if not isinstance(games, list):
        raise ValueError("The catalogue must be a list of games.")
    if any(
        isinstance(game, dict)
        and isinstance(game.get("title"), str)
        and game["title"].strip().casefold() == title.casefold()
        for game in games
    ):
        raise ValueError(f'"{title}" is already in the catalogue.')

    games.append({"title": title, "play_year": date.today().year})
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=catalog_path.parent,
            prefix=".games.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(games, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
        os.chmod(temporary_path, stat.S_IMODE(catalog_path.stat().st_mode))
        os.replace(temporary_path, catalog_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return title


def git(*arguments, capture_output=False, check=True):
    return subprocess.run(
        ["git", "-C", str(ROOT), *arguments],
        check=check,
        capture_output=capture_output,
        text=True,
    )


def git_output(*arguments):
    return git(*arguments, capture_output=True).stdout.strip()


def run_command(*arguments):
    subprocess.run(arguments, cwd=ROOT, check=True)


def add_and_publish(title):
    branch = git_output("branch", "--show-current")
    if branch != "main":
        raise RuntimeError(
            f"Run this command from the main branch (currently {branch})."
        )
    if git_output("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("The working tree must be clean before adding a game.")

    remote = os.environ.get("DEPLOY_REMOTE", "origin")
    git_output("remote", "get-url", remote)
    git("fetch", "--no-tags", remote, "refs/heads/main")
    up_to_date = git("merge-base", "--is-ancestor", "FETCH_HEAD", "HEAD", check=False)
    if up_to_date.returncode:
        raise RuntimeError(
            f"Local main is behind {remote}/main or has diverged; update it and retry."
        )

    title = add_game(title)
    run_command(sys.executable, "scripts/enrich_games.py")

    hugo_base_url = os.environ.get("HUGO_BASE_URL")
    hugo_command = ["hugo", "--minify"]
    if hugo_base_url:
        hugo_command.extend(["--baseURL", hugo_base_url])
    run_command(*hugo_command)

    git("add", "--", "data/games.json", "data/enrichment.json", "static/images/covers/")
    git("commit", "-m", "Add game to catalogue")
    git("push", remote, "HEAD:refs/heads/main")
    run_command(sys.executable, "scripts/deploy.py")
    print(f'Added "{title}" and published the site.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add_parser = commands.add_parser("add", help="add a game and publish the site")
    add_parser.add_argument("title", nargs="+", help="game title")
    add_parser.set_defaults(
        handler=lambda args: add_and_publish(" ".join(args.title))
    )
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        RuntimeError,
        ValueError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"gamelist: {error}", file=sys.stderr)
        sys.exit(1)
