import os
import time
from collections import defaultdict


RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MINUTE", "30"))
request_times: dict[str, list[float]] = defaultdict(list)


def rate_limit_allowed(client_ip: str) -> bool:
    now = time.monotonic()
    times = request_times[client_ip]
    times[:] = [timestamp for timestamp in times if now - timestamp < 60]
    if len(times) >= RATE_LIMIT:
        return False
    times.append(now)
    return True
