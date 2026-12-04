"""Cover concurrent WebDAV reads that share an already open local file."""

from types import SimpleNamespace
from unittest import TestCase

from assemble_observations import qualify_concurrent_origin


def watch(start, finish, masks, inode=42):
    return {"valid": True, "device": 7, "inode": inode, "watchStartedMonotonicNs": start,
            "watchReadMonotonicNs": finish, "eventMasks": masks, "openNotifications": masks.count(32),
            "readNotifications": masks.count(1)}


class ConcurrentOriginTest(TestCase):
    def setUp(self):
        self.scene = SimpleNamespace(byte_count=128, checksum="fixture-sha256")
        self.result = {"serverProcessId": "33", "statusCode": 200, "responseBytes": 128,
                       "responseSha256": self.scene.checksum}
        self.first = {"processId": "51", "startedMonotonicNs": 12, "finishedMonotonicNs": 80}
        self.second = {"processId": "52", "startedMonotonicNs": 18, "finishedMonotonicNs": 88}
        self.events = {"concurrent_a": watch(10, 15, [32, 1]), "concurrent_b": watch(16, 22, [1]),
                       "concurrent_pair": watch(8, 25, [32, 1])}

    def qualify(self, events, second=None):
        operations = {"concurrent_a": (self.first, self.result), "concurrent_b": second or (self.second, self.result)}
        qualify_concurrent_origin(self.scene, {"concurrentOriginNotifications": events}, operations)

    def test_shared_live_descriptor(self):
        self.qualify(self.events)

    def test_separate_opens(self):
        self.qualify(self.events | {"concurrent_b": watch(16, 22, [32, 1]),
                                    "concurrent_pair": watch(8, 25, [32, 1, 32, 1])})

    def test_missing_or_inconsistent_origin(self):
        cases = {
            "closed source": ("concurrent_pair", watch(8, 25, [32, 1, 16])),
            "missing open": ("concurrent_pair", watch(8, 25, [1])),
            "separate inode": ("concurrent_b", watch(16, 22, [1], inode=43)),
            "missing access": ("concurrent_b", watch(16, 22, [])),
            "late watch": ("concurrent_b", watch(19, 22, [1])),
            "watch error": ("concurrent_b", {"valid": False}),
        }
        for name, (key, value) in cases.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                self.qualify(self.events | {key: value})

    def test_requests_are_distinct_and_complete(self):
        cases = {
            "same process": (self.second | {"processId": self.first["processId"]}, self.result),
            "different service": (self.second, self.result | {"serverProcessId": "34"}),
            "short response": (self.second, self.result | {"responseBytes": 127}),
            "no overlap": (self.second | {"startedMonotonicNs": 81}, self.result),
        }
        for name, pair in cases.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                self.qualify(self.events, pair)
