import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'bin'))
from presence_engine import PresenceEngine  # noqa: E402

PHONE = {'alias': 'Anna', 'mac': 'AA-BB-CC-00-00-01'}
WATCH = {'alias': 'Anna', 'mac': 'aa:bb:cc:00:00:02'}


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.engine, self.now = PresenceEngine(120), 1_800_000_000

    def update(self, seconds, *macs, devices=(PHONE,)):
        """Time goes on, then the controller lists these MACs."""
        self.now += seconds
        clients = [{'mac': mac, 'last_seen_epoch': self.now} for mac in macs]
        with mock.patch('presence_engine.time.time', return_value=self.now):
            self.engine.update(list(devices), clients)
        return self.engine.get_full_state()['Anna']['state']

    def test_arrive_and_leave(self):
        self.assertEqual(self.update(0, 'aa:bb:cc:00:00:01'), 'present', 'MAC in another notation')
        self.assertEqual(self.update(110), 'present', 'within the timeout')
        self.assertEqual(self.update(10), 'absent')
        self.assertEqual(self.update(10, 'aa:bb:cc:00:00:01'), 'present')

    def test_sleeping_phone_after_a_restart(self):
        self.assertEqual(self.update(0), 'unknown', 'not absent before the timeout is over')
        self.assertEqual(self.update(60), 'unknown')
        self.assertEqual(self.update(60), 'absent')

    def test_sleeping_phone_after_an_outage_of_the_controller(self):
        self.update(0, 'aa:bb:cc:00:00:01')
        self.engine.interrupt()
        self.assertEqual(self.update(3600), 'present', 'nobody was watching')
        self.assertEqual(self.update(119), 'present')
        self.assertEqual(self.update(1), 'absent')

    def test_long_interval(self):
        self.engine.set_timeout(30)
        self.update(0, 'aa:bb:cc:00:00:01')
        self.assertEqual(self.update(300), 'absent', 'interval longer than the timeout')

    def test_two_devices_of_one_person(self):
        both = (PHONE, WATCH)
        self.assertEqual(self.update(0, 'aa:bb:cc:00:00:02', devices=both), 'present')
        self.assertEqual(self.update(200, 'aa:bb:cc:00:00:01', devices=both), 'present')
        self.assertEqual(self.update(200, devices=both), 'absent')

    def test_new_device_of_an_absent_person(self):
        self.update(0)
        self.assertEqual(self.update(120), 'absent')
        self.assertEqual(self.update(10, devices=(PHONE, WATCH)), 'absent', 'stays absent, no flicker')

    def test_clock_of_the_controller_is_ahead(self):
        with mock.patch('presence_engine.time.time', return_value=self.now):
            self.engine.update([PHONE], [{'mac': 'aa:bb:cc:00:00:01', 'last_seen_epoch': self.now + 3600}])
        self.assertEqual(self.update(120), 'absent')


if __name__ == '__main__':
    unittest.main()
