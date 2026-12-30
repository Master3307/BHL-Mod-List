#!/usr/bin/env python3
"""Brings the list up to date: update.py [link of a new mod ...]

Asks GitHub for the newest release of every mod in mods.json, takes over its details and icon, and writes the table in README.md.
Players' mod managers install exactly the files whose fingerprints end up in mods.json. So look at a new version
before you commit it. That is also why this doesn't run by itself.
Needs GitHub's own tool "gh", signed in: without an account, GitHub answers only 60 questions an hour.
"""
import json, re, subprocess, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent


def load(link):
    with urllib.request.urlopen(link, timeout=30) as answer:
        return answer.read()


def newest(link):
    """One entry for the list, from the mod's newest release."""
    project = re.fullmatch(r"https://github\.com/([\w-]+/[\w.-]+?)/?", link)[1]
    release = json.loads(subprocess.check_output(["gh", "api", f"repos/{project}/releases/latest"]))
    files = [a for a in release["assets"] if a["name"].endswith(".dll")]
    if len(files) != 1 or not (files[0].get("digest") or "").startswith("sha256:"):
        raise SystemExit(f"{project}: the release needs exactly one .dll, with a fingerprint")
    # The details as they were in this release, not as they are now.
    raw = f"https://raw.githubusercontent.com/{project}/{release['tag_name']}/"
    about = json.loads(load(raw + "mod.json"))
    name = project.split("/")[1]
    (HERE / "icons" / f"{name}.png").write_bytes(load(raw + "icon.png"))
    entry = {"name": about["name"], "author": about["author"], "description": about["description"],
             "version": release["tag_name"].lstrip("v"), "link": f"https://github.com/{project}",
             "download": files[0]["browser_download_url"], "sha256": files[0]["digest"][7:], "icon": f"icons/{name}.png"}
    if about.get("game"):
        entry["game"] = about["game"]
    if (HERE / "pictures" / f"{name}.jpg").exists():
        entry["picture"] = f"pictures/{name}.jpg"
    if about.get("needs"):
        entry["needs"] = [{"guid": n["guid"], "name": n["name"]} for n in about["needs"]]
    return entry


def guid(entry):
    """The mod's own name for itself, from its code. Only asked for once, because it never changes."""
    answer = input(f"GUID of {entry['name']} (in [BepInPlugin], see {entry['link']}): ").strip()
    return answer or sys.exit("Without a GUID, the manager can't tell whether a player has the mod.")


def main():
    path = HERE / "mods.json"
    old = json.loads(path.read_text())["mods"] if path.exists() else []
    mods = []
    wanted = old + [{"link": link} for link in sys.argv[1:]]
    with ThreadPoolExecutor(6) as pool:
        entries = list(pool.map(newest, [w["link"] for w in wanted]))
    for before, entry in zip(wanted, entries):
        entry = {"guid": before.get("guid") or guid(entry), **entry}
        # Written here by hand, after the same version of the mod was tested again with a newer game.
        if before.get("game") and entry["sha256"] == before.get("sha256"):
            entry["game"] = before["game"]
        if entry.get("sha256") != before.get("sha256"):
            print(f"{entry['name']}: {before.get('version', 'new')} -> {entry['version']}, look at it before you commit: {entry['link']}")
        mods.append(entry)
    mods.sort(key=lambda m: m["name"].lower())
    path.write_text(json.dumps({"mods": mods}, indent=2, ensure_ascii=False) + "\n")

    rows = "\n".join(f"| <img src=\"{m['icon']}\" alt=\"\" width=\"64\"> | **[{m['name']}]({m['link']}#readme)**<br>{m['version']} by {m['author']} | {m['description']}"
                     f"{' *Needs ' + ', '.join(n['name'] for n in m['needs']) + '.*' if m.get('needs') else ''} | [README]({m['link']}#readme)<br>[Download]({m['download']}) |" for m in mods)
    readme = HERE / "README.md"
    text = readme.read_text()
    readme.write_text(re.sub(r"(<!-- mods -->\n).*?(<!-- /mods -->)", lambda found: found[1] + "\n| | Mod | What it does | |\n| :---: | :--- | :--- | :--- |\n" + rows + "\n\n" + found[2], text, flags=re.S))
    print(len(mods), "mods on the list")


main()
