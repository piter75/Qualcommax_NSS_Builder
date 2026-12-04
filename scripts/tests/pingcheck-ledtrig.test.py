#!/usr/bin/env python3
"""Offline behavior checks for the packaged pingcheck LED helper."""
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

BUILDER = Path(__file__).resolve().parents[2]


class LedHelperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="orbi-app-tests-")
        cls.tree = Path(cls.temporary.name)
        patch = BUILDER / "patches/feeds/edma-nss/packages/0001-add-pingcheck-ledtrig.patch"
        subprocess.run(["patch", "-p1", "--forward", "-i", str(patch)],
                       cwd=cls.tree, check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.case = Path(tempfile.mkdtemp(dir=self.tree, prefix="case-"))
    def led_environment(self, **overrides):
        led = self.case / "leds/blue"
        led.mkdir(parents=True)
        (led / "brightness").write_text("0\n")
        (led / "max_brightness").write_text("255\n")
        (led / "trigger").write_text("[none]\n")
        functions = self.case / "functions.sh"
        functions.write_text('''
config_load() { :; }
config_get() {
    local selected="${4:-}"
    case "$3" in
        trigger) selected=pingcheck;; sysfs) selected=blue;;
        interface) selected="${TEST_INTERFACE-lan}";;
        online) selected=transient;; offline) selected=on;;
        brightness) selected=255;; duration) selected=1;;
    esac
    printf -v "$1" '%s' "$selected"
}
config_foreach() { "$1" ledtest "$3"; }
''')
        binary = self.case / "bin"
        binary.mkdir()
        for name, body in {"ubus": 'printf "%s\\n" "${TEST_STATE:-ONLINE}"', "jsonfilter": "cat", "logger": ":"}.items():
            p = binary / name
            p.write_text("#!/bin/sh\n" + body + "\n")
            p.chmod(0o755)
        source = (self.tree / "net/pingcheck-ledtrig/files/pingcheck-ledtrig").read_text()
        transformed = source.replace("RUNTIME_DIR=/run/pingcheck-ledtrig", "RUNTIME_DIR=" + str(self.case / "run"))
        transformed = transformed.replace("LED_ROOT=/sys/class/leds", "LED_ROOT=" + str(self.case / "leds"))
        transformed = transformed.replace("/lib/functions.sh", str(functions))
        script = self.case / "helper"
        script.write_text(transformed)
        env = dict(os.environ, PATH=str(binary) + os.pathsep + os.environ["PATH"], INTERFACE="lan", **overrides)
        return script, env, led / "brightness"

    def test_led_startup_does_not_synthesize_online_pulse(self):
        script, env, value = self.led_environment()
        subprocess.run(["bash", str(script), "setup", "ledtest", "blue"], env=env, check=True)
        self.assertEqual(value.read_text().strip(), "0")

    def test_led_offline_invalidates_old_online_timer(self):
        script, env, value = self.led_environment()
        subprocess.run(["bash", str(script), "event", "online"], env=env, check=True)
        self.assertEqual(value.read_text().strip(), "255")
        subprocess.run(["bash", str(script), "event", "offline"], env=env, check=True)
        time.sleep(1.3)
        self.assertEqual(value.read_text().strip(), "255")

    def test_led_missing_interface_fails_safe(self):
        script, env, value = self.led_environment(TEST_INTERFACE="")
        value.write_text("255\n")
        subprocess.run(["bash", str(script), "setup", "ledtest", "blue"], env=env, check=True)
        self.assertEqual(value.read_text().strip(), "0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
