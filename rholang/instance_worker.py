"""Recover the profile from a verified ReadProfile without the installer or any local default."""
import json
import sys


def check_text(text):
    # This fixture uses a single printable Rholang string literal.
    if not (isinstance(text, str) and text.isascii() and text.isprintable() and text.strip()
            and '"' not in text and "\\" not in text):
        raise ValueError("invalid profile text")


def recover(reply, observation, run, installation):
    """The transport checks settlement, signer and term before supplying this receipt."""
    if not (isinstance(observation, str) and observation and isinstance(installation, str)
            and installation and observation != installation):
        raise ValueError("missing or repeated deploy ID")
    match reply:
        case {"run": current, "kind": "Profile", "effect": ["Quiet"],
              "details": [read, ["Profile", version, text]], **extra} if (
                not extra and (current, read, version) == (run, observation, installation)):
            check_text(text)
            return ["Profile", version, text]
        case _:
            raise ValueError("wrong profile observation")


if __name__ == "__main__":
    print(json.dumps(recover(*json.load(sys.stdin))))
