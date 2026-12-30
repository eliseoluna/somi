import threading
import time
from collections import OrderedDict


class Cache:
    def __init__(self, capacity=32, clock=time.monotonic):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self.capacity, self.clock = capacity, clock
        self.lock, self.entries, self.failures = threading.Lock(), OrderedDict(), OrderedDict()

    def _cooling(self, key, now):
        until = self.failures.get(key)
        if until is not None and until > now:
            self.failures.move_to_end(key)
            return True
        self.failures.pop(key, None)
        return False

    def get(self, key, load, ttl, stale=0):
        with self.lock:
            now = self.clock()
            entry = self.entries.get(key)
            cooling = self._cooling(key, now)
            if entry is not None:
                value, stamp = entry
                age = now - stamp
                if age < ttl:
                    self.entries.move_to_end(key)
                    return value, age, False
                if cooling:
                    if age < ttl + stale:
                        return value, age, True
                    raise OSError("cache failure cooldown")
            elif cooling:
                raise OSError("cache failure cooldown")
        try:
            value = load()
        except OSError:
            with self.lock:
                now = self.clock()
                entry = self.entries.get(key)
                if entry is not None:
                    value, stamp = entry
                    age = now - stamp
                    if age < ttl:
                        self.entries.move_to_end(key)
                        return value, age, False
                self.failures[key] = now + 30.0
                self.failures.move_to_end(key)
                while len(self.failures) > self.capacity:
                    self.failures.popitem(last=False)
                if entry is not None and age < ttl + stale:
                    return value, age, True
                raise OSError("cache load failed") from None
        with self.lock:
            now = self.clock()
            self.entries[key] = (value, now)
            self.entries.move_to_end(key)
            self.failures.pop(key, None)
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
        return value, 0.0, False
