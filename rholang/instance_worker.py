"""Recover context from a verified observation without the installer or any local default."""
import json
import sys


def check_text(text):
    # This fixture uses a single printable Rholang string literal.
    if not (isinstance(text, str) and text.isascii() and text.isprintable() and text.strip()
            and '"' not in text and "\\" not in text):
        raise ValueError("invalid profile text")


def distinct(*ids):
    if not all(isinstance(value, str) and value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("missing or repeated deploy ID")


def recover(reply, observation, run, installation):
    """The transport checks settlement, signer and term before supplying this receipt."""
    distinct(observation, installation)
    match reply:
        case {"run": current, "kind": "Profile", "effect": ["Quiet"],
              "details": [read, ["Profile", version, text]], **extra} if (
                not extra and (current, read, version) == (run, observation, installation)):
            check_text(text)
            return ["Profile", version, text]
        case _:
            raise ValueError("wrong profile observation")


def recover_prompt(reply, observation, run, installation):
    """Reconstruct a waiting question for reconciliation. Never emit a dispatch or an Answer."""
    return _recover_wait(reply, observation, run, installation, tools=False)


def recover_pending(reply, observation, run, installation):
    """Identify one model or tool wait. A model-only Prompt cannot exclude a tool wait."""
    return _recover_wait(reply, observation, run, installation, tools=True)


def supported_row(value):
    match value:
        case ["Row", str(), "Waiting" | "Active" | "Delivered" | "Superseded", "Now" | "Later"]:
            return True
    return False


def _recover_wait(reply, observation, run, installation, *, tools):
    expected = "Pending" if tools else "Prompt"
    match reply:
        case {"run": current, "kind": kind, "effect": ["Quiet"],
              "details": [read, ["Profile", origin, text] as profile,
                          ["Prompt", version, writer, body] as prompt, pending], **extra} if (
                not extra and kind == expected and (current, read, origin) == (run, observation, installation)
                and version in ("1", "2", "3") and (version == "1") == (writer == installation)):
            check_text(text)
            check_text(body)
        case _:
            raise ValueError("wrong prompt observation")
    ids = [observation, installation]
    if version != "1":
        ids.append(writer)
    distinct(*ids)
    match pending:
        case []:
            return ["NoCall" if tools else "NoQuestion", profile, prompt]
        case ["Waiting", step, number, history]:
            distinct(*ids, step)
            waiting = ["Waiting", step, number]
        case ["Tool", [step, act, refused] as writers, number, str() as tool, history] if tools:
            distinct(*ids, step, act)
            if refused != []:
                if tool != "ledger":
                    raise ValueError("unexpected row refusal")
                distinct(*ids, step, act, refused)
            waiting = ["WaitingTool", writers, number, tool]
        case _:
            raise ValueError("wrong pending record")
    counter = number
    while isinstance(counter, list) and len(counter) == 2 and counter[0] == "Next":
        counter = counter[1]
    if counter != ["Zero"] or history == ["Nil"]:
        raise ValueError("wrong question")
    cursor = history
    while cursor != ["Nil"]:
        match cursor:
            case ["Add", ["Did", "ledger", value], _] if tools and not supported_row(value):
                raise ValueError("unsupported ledger history")
            case ["Add", ["User", _] | ["Did", _, _] | ["Nagged", _] | ["Rested"], tail]:
                cursor = tail
            case _:
                raise ValueError("wrong history")
    return [*waiting, ["Context", profile, ["WithPrompt", prompt, history]]]


if __name__ == "__main__":
    readers = {"--prompts": recover_prompt, "--pending": recover_pending}
    read = readers[sys.argv[1]] if len(sys.argv) > 1 else recover
    print(json.dumps(read(*json.load(sys.stdin))))
