import time


STALE_RUN_MS = 30 * 60 * 1000


def timestamp_ms():
    return time.time_ns() // 1_000_000
