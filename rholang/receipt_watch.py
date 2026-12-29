"""Report a missing command receipt without changing the pinned MM2 runner build."""
from . import deploy


def main():
    # evidence.FILES includes deploy.py. Keep its original settlement and
    # polling code intact so historical installations remain replayable.
    try:
        deploy.main()
    except TimeoutError as error:
        if not str(error).startswith("no receipt at the finalized block for "):
            raise
        raise TimeoutError(f"{error}. Possible stranded cell or incomplete read. "
                           "Stop and retain the deploy ID.") from error


if __name__ == "__main__":
    main()
