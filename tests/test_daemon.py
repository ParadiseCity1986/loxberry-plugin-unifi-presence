"""The real daemon with a fake controller and a real MQTT broker (needs mosquitto and openssl)."""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from fake_controller import FakeController  # noqa: E402

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bin')
ANNA, BEN = 'aa:bb:cc:00:00:01', 'aa:bb:cc:00:00:02'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class DaemonTest(unittest.TestCase):
    def setUp(self):
        self.controller, self.port, self.home = FakeController(), free_port(), tempfile.mkdtemp()
        self.start_broker()
        self.config = {
            'unifi_host': '127.0.0.1', 'unifi_port': self.controller.port, 'unifi_user': 'loxberry', 'unifi_password': 'secret',
            'poll_interval': 5, 'absence_timeout': 6, 'mqtt_enabled': True, 'mqtt_topic_prefix': 'up', 'mqtt_retain': True,
            'mqtt_host': '127.0.0.1', 'mqtt_port': self.port,
            'tracked_devices': [{'alias': 'Anna', 'mac': ANNA}, {'alias': 'Ben', 'mac': BEN}],
        }
        self.save()
        self.controller.arrive(ANNA)
        self.start_daemon()

    def tearDown(self):
        for process in (self.daemon, self.broker):
            process.kill()
            process.wait()
        self.controller.close()
        shutil.rmtree(self.home)

    def start_broker(self):
        self.broker = subprocess.Popen(['mosquitto', '-p', str(self.port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def start_daemon(self):
        env = dict(os.environ, LBPCONFIGDIR=self.home, LBPDATADIR=self.home, LBPLOGDIR=self.home, LBHOMEDIR=self.home)
        self.daemon = subprocess.Popen([sys.executable, os.path.join(BIN, 'daemon.py')], env=env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def save(self, **changes):
        self.config.update(changes)
        with open(os.path.join(self.home, 'plugin.json'), 'w') as f:
            json.dump(self.config, f)

    def topics(self):
        """Everything that is retained in the broker, as the MQTT Gateway sees it after a restart."""
        out = subprocess.run(['mosquitto_sub', '-p', str(self.port), '-t', '#', '-v', '--retained-only', '-W', '1'], capture_output=True, text=True).stdout
        return dict(line.split(' ', 1) for line in out.splitlines() if ' ' in line)

    def expect(self, seconds=20, **values):
        values = {key.replace('__', '/'): value for key, value in values.items()}
        end = time.time() + seconds
        while time.time() < end:
            topics = self.topics()
            if all(topics.get(key) == value for key, value in values.items()):
                return topics
        with open(os.path.join(self.home, 'daemon.log')) as f:
            log = f.read()[-3000:]
        self.fail(f"expected {values}, got { {key: topics.get(key) for key in values} }\n{log}")

    def test_states(self):
        topics = self.expect(up__status='online', up__controller='1', up__Anna__presence='1', up__Ben__presence='0',
                             up__anyone='1', up__count='1', up__Anna__ap='AP Flur')
        self.assertIn('up/Anna/json', topics)
        self.controller.leave(ANNA)
        self.expect(up__Anna__presence='0', up__anyone='0', up__count='0')

    def test_nothing_is_lost_while_the_broker_is_away(self):
        self.expect(up__Anna__presence='1')
        self.broker.terminate()
        self.broker.wait()
        self.controller.leave(ANNA)
        time.sleep(14)
        self.start_broker()             # knows nothing any more
        self.expect(40, up__Anna__presence='0', up__Ben__presence='0', up__count='0', up__status='online')

    def test_controller_away(self):
        self.expect(up__Anna__presence='1', up__controller='1')
        self.controller.down = True
        topics = self.expect(up__controller='0')
        self.assertEqual(topics['up/Anna/presence'], '1', 'nobody leaves because the controller restarts')
        self.controller.down = False
        self.expect(40, up__controller='1', up__Anna__presence='1')

    def test_new_settings_without_a_restart(self):
        self.expect(up__Anna__presence='1')
        self.save(tracked_devices=[{'alias': 'Ben', 'mac': BEN}])
        end = time.time() + 20
        while time.time() < end and any(key.startswith('up/Anna/') for key in self.topics()):
            pass
        self.assertEqual([key for key in self.topics() if key.startswith('up/Anna/')], [], 'topics of a removed device')
        self.controller.password = 'new'
        self.save(unifi_password='new', mqtt_topic_prefix='home')
        self.daemon.send_signal(signal.SIGHUP)
        self.controller.arrive(BEN)
        topics = self.expect(home__Ben__presence='1', home__controller='1')
        self.assertNotIn('up/Ben/presence', topics, 'topics with the old prefix')

    def test_stop(self):
        self.expect(up__status='online')
        self.daemon.terminate()
        self.daemon.wait(10)
        self.assertEqual(self.topics().get('up/status'), 'offline')

    def test_without_retain(self):
        self.expect(up__status='online')
        self.save(mqtt_topic_prefix='quiet', mqtt_retain=False)
        self.daemon.send_signal(signal.SIGHUP)
        self.expect(quiet__status='online')
        time.sleep(6)
        self.assertEqual([key for key in self.topics() if key.startswith('quiet/') and key != 'quiet/status'], [])


if __name__ == '__main__':
    unittest.main()
