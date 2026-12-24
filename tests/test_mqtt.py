"""The connection to a real MQTT broker (needs mosquitto)."""
import os
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_daemon import BIN, free_port  # noqa: E402

sys.path.insert(0, BIN)
from mqtt_publisher import MQTTPublisher  # noqa: E402


class MQTTTest(unittest.TestCase):
    def setUp(self):
        self.port, self.broker = free_port(), None

    def tearDown(self):
        if self.broker:
            self.broker.kill()
            self.broker.wait()

    def start_broker(self):
        self.broker = subprocess.Popen(['mosquitto', '-p', str(self.port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def publisher(self):
        publisher = MQTTPublisher(prefix='up')
        publisher.host, publisher.port = '127.0.0.1', self.port
        self.addCleanup(publisher.disconnect)
        return publisher

    def wait(self, publisher, seconds):
        end = time.time() + seconds
        while not publisher.connected and time.time() < end:
            time.sleep(0.02)
        return publisher.connected

    def test_connect_again_while_connecting(self):
        """The main loop calls connect() as long as there is no connection."""
        self.start_broker()
        time.sleep(1)
        for attempt in range(20):
            publisher = self.publisher()
            publisher.connect()
            publisher.connect()
            self.assertTrue(self.wait(publisher, 5), f'no connection, attempt {attempt}')
            publisher.disconnect()

    def test_broker_starts_later(self):
        publisher = self.publisher()
        self.assertFalse(publisher.connect())
        self.start_broker()
        self.assertTrue(self.wait(publisher, 15))
        self.assertTrue(publisher.connect())


if __name__ == '__main__':
    unittest.main()
