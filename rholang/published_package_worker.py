"""Read a verified publication snapshot without suggesting a command or a retry."""
import json
import sys

from . import idle_package_worker, package_worker


def recover(receipt, run, read):
    value = idle_package_worker.observation(receipt, run, read, "PublishedPackage")
    if value in ([], ["Incomplete"]):
        return value
    match value:
        case [record, reports]:
            ids = package_worker.report_writers(reports)
            files = idle_package_worker.unpack(record, run, read, report_ids=ids)
            if sum(status == "Ready" for status, _ in reports.values()) < 2:
                raise ValueError("missing publication reports")
            return dict(files, reports=reports)
    raise ValueError("malformed publication")


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
