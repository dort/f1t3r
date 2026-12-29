"""Read the request specified by a verified versioned claim before Note."""
import json
import sys

from . import model_clients_worker, model_encoding_worker
from .probe import require


def recover(receipt, run, read, client):
    projected, recipe = model_encoding_worker.project(receipt)
    view = model_clients_worker.recover(projected, run, read, [], client)
    require(view["claim"], "no winning Start")
    holder, start, _ = view["claim"]
    fields = [view["priority"], view["through"], view["claim"]]
    expected = model_encoding_worker.reconstruct(run, view["wait"], fields, recipe)
    # The claimant could have stopped on either side of dispatch. Return
    # the expected bytes for comparison without any live request or grant.
    return dict(key=[expected["request_id"], start], client=holder, recipe=recipe,
                request_body=expected["payload"].hex(), provider=None)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
