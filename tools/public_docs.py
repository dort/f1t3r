"""Check public source revisions offline. Use --write to refresh the README and site."""
import argparse
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tomllib
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web/docs"
DATA = tomllib.loads((ROOT / "docs/versions.toml").read_text())
START, END = "<!-- versions:start -->", "<!-- versions:end -->"
DATE = DATA["date"]
escape = html.escape


def validate():
    directories = set()
    for item in DATA["source"]:
        repo = item["repo"]
        directory = item.get("directory", repo.split("/")[-1])
        if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*", repo):
            raise ValueError(f"invalid GitHub repository: {repo}")
        if not re.fullmatch(r"[a-f0-9]{40}", item["commit"]):
            raise ValueError(f"{repo} needs the full Git commit")
        if not re.fullmatch(r"[A-Za-z0-9][\w.-]*", directory) or directory in directories:
            raise ValueError(f"invalid or duplicate checkout directory: {directory}")
        directories.add(directory)
    for image in DATA["image"]:
        if not re.fullmatch(r"[a-z0-9][a-z0-9./_-]*@sha256:[0-9a-f]{64}", image["reference"]):
            raise ValueError(f"expected an immutable image reference for {image['name']}")
    shard = (ROOT / "test_shard/up.sh").read_text().splitlines()
    node = next(x for x in DATA["source"] if x["repo"] == "F1R3FLY-io/f1r3node-rust"
                and fields(x)[3] == "f1r3node-rust")
    if "UPSTREAM_COMMIT=" + node["commit"] not in shard or not any(
            "export F1R3FLY_RUST_IMAGE=" + i["reference"] in shard for i in DATA["image"]):
        raise ValueError("test_shard/up.sh and the published node snapshot disagree")


def fields(item):
    repo, commit = item["repo"], item["commit"]
    label = item["name"] + (" " + item["version"] if item.get("version") else "")
    return label, "https://github.com/" + repo, commit, item.get("directory", repo.split("/")[-1])


def markdown():
    yield "## Source revisions"
    yield ""
    yield f"Base snapshot {DATE} · [Exact checkout commands](web/docs/index.html) · [Version register](docs/versions.toml) · [Update or publish](docs/publishing.md)"
    yield ""
    yield "| Component | Repository | Full commit |"
    yield "|---|---|---|"
    for item in DATA["source"]:
        label, url, commit, _ = fields(item)
        yield f"| {label} | [{item['repo']}]({url}) | [`{commit}`]({url}/tree/{commit}) |"
    yield ""
    for image in DATA["image"]:
        yield f"- {image['name']} · `{image['reference']}`"
    yield ""
    yield "The test node supplies the Rholang interpreter. Its parser revision comes from Cargo.lock. Iter, GödelClaw and [p3r1meter R05](docs/dev_plans/p3r1meter_review.md) are references. The R05 runtime pins belong to the upstream experiment. The recorded Git inputs do not lock every package installed by Cargo or pip."


def snapshot():
    project = next(x for x in DATA["source"] if x["repo"] == "dort/f1t3r")
    _, url, commit, directory = fields(project)
    yield f'<p class="stamp">f1t3r <time datetime="{DATE}">{DATE}</time> · <a href="../index.html#{directory}">All revisions</a></p>'
    yield f'<p class="stamp"><a href="{url}/tree/{commit}"><code>{commit}</code></a></p>'


def webpage():
    yield f'<p class="stamp">Base snapshot <time datetime="{DATE}">{DATE}</time></p>'
    for group in dict.fromkeys(item["group"] for item in DATA["source"]):
        yield f'<section class="group">\n<h2>{escape(group)}</h2>'
        yield '<ul class="versions">'
        for item in DATA["source"]:
            if item["group"] != group:
                continue
            label, url, commit, directory = fields(item)
            yield f'<li id="{directory}">'
            yield f'<div><h3>{escape(label)}</h3><a class="repo" href="{url}">{item["repo"]}</a></div>'
            yield f'<p>{escape(item["role"])}</p>'
            yield '<div class="checkout">'
            yield f'<a class="sha" href="{url}/tree/{commit}"><code>{commit}</code></a>'
            yield f'<details><summary>Checkout commands<span class="sr"> for {escape(label)}</span></summary>'
            yield f'<pre><code>git clone --no-checkout {url}.git {directory} &amp;&amp;\ngit -C {directory} checkout --detach {commit}</code></pre>'
            yield '</details></div></li>'
        yield '</ul></section>'
    yield '<section class="group" id="images">\n<h2>Container images</h2>\n<ul class="images">'
    for image in DATA["image"]:
        yield f'<li><h3>{escape(image["name"])}</h3><p>{escape(image["role"])}</p>'
        yield f'<pre><code>docker pull {image["reference"]}</code></pre></li>'
    yield '</ul></section>'


def section(path, lines):
    text = path.read_text()
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError(f"missing version markers in {path}")
    before, after = text.split(START)[0], text.split(END)[1]
    return before + START + "\n\n" + "\n".join(lines) + "\n\n" + END + after


def refresh(write):
    outputs = {WEB / "versions.json": json.dumps(DATA, ensure_ascii=False, indent=2, default=str) + "\n"}
    for path, lines in [(ROOT / "README.md", markdown()), (WEB / "index.html", webpage()),
                        (WEB / "agents/index.html", snapshot()), (WEB / "humans/index.html", snapshot())]:
        outputs[path] = section(path, lines)
    stale = []
    for path, rendered in outputs.items():
        if path.exists() and path.read_text() == rendered:
            continue
        if write:
            path.write_text(rendered)
        else:
            stale.append(str(path.relative_to(ROOT)))
    if stale:
        raise SystemExit(f"Stale {', '.join(stale)}. Run python3 tools/public_docs.py --write")


class Page(HTMLParser):
    """Collect the local links and anchors of one static page."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.links = []
        self.ids = set()
        self.feed(path.read_text())
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" or any(key.startswith("on") for key in attrs):
            raise ValueError(f"keep {self.path} script-free")
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise ValueError(f"duplicate id in {self.path}: {attrs['id']}")
            self.ids.add(attrs["id"])
        if "href" in attrs and attrs["href"] != "data:,":
            self.links.append(attrs["href"])


def check_links():
    root = WEB.parent
    pages = {path: Page(path) for path in root.rglob("*.html")}
    for path, page in pages.items():
        for link in page.links:
            url = urlsplit(link)
            if url.scheme == "https" and url.netloc:
                continue
            target = (path.parent / url.path).resolve() if url.path else path
            if (url.scheme or url.netloc or not target.is_relative_to(root) or not target.is_file()
                    or (url.fragment and (target not in pages or url.fragment not in pages[target].ids))):
                raise ValueError(f"invalid link in {path.relative_to(ROOT)}: {link}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh marked sections and versions.json")
    args = parser.parse_args()
    validate()
    refresh(args.write)
    check_links()
