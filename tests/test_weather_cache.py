import threading
import unittest
from somi.tools.weather.cache import Cache

class Clock:
    now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

class CacheTests(unittest.TestCase):

    def setUp(self):
        self.clock, self.calls = (Clock(), [])
        self.cache = Cache(clock=self.clock)

    def test_hit_age_and_expiry(self):

        def load():
            self.calls.append(self.clock.now)
            return len(self.calls)
        self.assertEqual(self.cache.get('k', load, 10), (1, 0.0, False))
        self.clock.advance(4)
        self.assertEqual(self.cache.get('k', load, 10), (1, 4.0, False))
        self.clock.advance(6)
        self.assertEqual(self.cache.get('k', load, 10), (2, 0.0, False))
        self.assertEqual(self.calls, [0.0, 10.0])

    def test_failure_stale_window_and_cooldown(self):
        self.cache.get('k', lambda: 'old', 10, stale=5)
        self.clock.advance(10)

        def fail():
            self.calls.append(self.clock.now)
            raise FileNotFoundError('boom')
        self.assertEqual(self.cache.get('k', fail, 10, stale=5), ('old', 10.0, True))
        self.clock.advance(4.5)
        self.assertEqual(self.cache.get('k', fail, 10, stale=5), ('old', 14.5, True))
        self.clock.advance(0.5)
        with self.assertRaises(OSError) as caught:
            self.cache.get('k', fail, 10, stale=5)
        self.assertIs(type(caught.exception), OSError)
        self.assertEqual(self.calls, [10.0])
        self.clock.advance(29.5)
        self.assertEqual(self.cache.get('k', lambda: 'new', 10, stale=5), ('new', 0.0, False))

    def test_miss_failure_raises_generic_oserror(self):

        def fail():
            raise FileNotFoundError('boom')
        with self.assertRaises(OSError) as caught:
            self.cache.get('x', fail, 10)
        self.assertIs(type(caught.exception), OSError)

    def test_capacity_bounded_lru(self):
        names = iter(('a', 'b', 'c', 'b'))

        def load():
            name = next(names)
            self.calls.append(name)
            return name
        cache = Cache(capacity=2, clock=self.clock)
        self.assertEqual([cache.get(n, load, 100)[0] for n in 'abacab'], list('abacab'))
        self.assertEqual(self.calls, ['a', 'b', 'c', 'b'])

    def test_load_does_not_hold_lock(self):
        started, release, done = (threading.Event(), threading.Event(), threading.Event())

        def slow():
            started.set()
            release.wait(2)
            return 'slow'

        def other():
            self.cache.get('b', lambda: 'fast', 10)
            done.set()
        worker = threading.Thread(target=lambda: self.cache.get('a', slow, 10))
        worker.start()
        self.assertTrue(started.wait(2))
        threading.Thread(target=other).start()
        try:
            self.assertTrue(done.wait(0.5))
        finally:
            release.set()
            worker.join(2)
        self.assertFalse(worker.is_alive())
if __name__ == '__main__':
    unittest.main()
