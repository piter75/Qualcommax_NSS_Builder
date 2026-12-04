#!/usr/bin/env python3
"""Exercise feed-patch discovery through the real preparation entry point."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]


class PreparationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="builder preparation ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.builder = self.root / "builder"
        self.source = self.root / "openwrt"
        self.bin = self.root / "bin"
        for path in (self.builder, self.source, self.bin):
            path.mkdir()
        for rel in ("scripts/prepare-build.sh", "scripts/lib/log.sh",
                    "devices/common/config.mesh", "devices/ipq807x-1g/config",
                    "patches/feeds/edma-nss/packages/0001-add-pingcheck-ledtrig.patch"):
            target = self.builder / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, target)
        self.write(self.builder / "devices/common/config", "CONFIG_BASE_FIXTURE=y\n")
        self.write(self.source / "feeds.conf.default", "src-git packages https://example.invalid/packages.git\n")
        (self.source / "feeds/packages").mkdir(parents=True)
        # Model the real feeds index: install cannot discover a newly patched
        # package until update -i has regenerated its metadata.
        self.write(self.source / "scripts/feeds", '''#!/usr/bin/env python3
import pathlib, sys
args = sys.argv[1:]
with open('feed-operations', 'a') as log: log.write(' '.join(args) + '\\n')
recipe = pathlib.Path('feeds/packages/net/pingcheck-ledtrig/Makefile')
index = pathlib.Path('feeds/packages.index')
if args[:2] == ['update', '-i']:
    assert recipe.is_file()
    index.touch()
if args[0] == 'install' and index.exists():
    link = pathlib.Path('package/feeds/packages/pingcheck-ledtrig')
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.is_symlink(): link.symlink_to('../../../feeds/packages/net/pingcheck-ledtrig')
''', True)
        self.write(self.bin / "make", '''#!/usr/bin/env python3
import os, pathlib, sys
assert sys.argv[1:] == ['defconfig']
assert pathlib.Path('package/feeds/packages/pingcheck-ledtrig/Makefile').is_file(), 'new package was not indexed and installed'
p = pathlib.Path('.config')
drop = os.environ.get('FIXTURE_DROP_SYMBOL')
if drop: p.write_text(''.join(line for line in p.read_text().splitlines(True) if not line.startswith(drop + '=')))
''', True)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CONFIG_FRAGMENT", "COMMON", "FEEDS", "FIXTURE_DROP_SYMBOL")}
        self.env.update(OPENWRT_DIR=str(self.source), BUILDER_REPO=str(self.builder),
                        VARIANT="edma-nss", DEVICE="ipq807x-1g",
                        PATH=str(self.bin) + os.pathsep + self.env["PATH"])

    @staticmethod
    def write(path, content, executable=False):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        if executable:
            path.chmod(0o755)

    def prepare(self, **env):
        return subprocess.run(["bash", str(self.builder / "scripts/prepare-build.sh")],
                              env=dict(self.env, **env), text=True, capture_output=True)

    def assert_applications(self):
        config = (self.source / ".config").read_text()
        for name in ("adguardhome", "pingcheck", "pingcheck-ledtrig", "iputils-arping"):
            self.assertIn(f"CONFIG_PACKAGE_{name}=y\n", config)
        return config

    def test_default_and_mesh_discover_applications_without_wrapper(self):
        for fragment in ("", "devices/common/config.mesh"):
            result = self.prepare(CONFIG_FRAGMENT=fragment)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            config = self.assert_applications()
            self.assertEqual("CONFIG_ATH11K_NSS_MESH_SUPPORT=y" in config, bool(fragment))
        self.assertIn("already applied", result.stdout)

    def test_upstream_mesh_changes_are_inherited(self):
        mesh = self.builder / "devices/common/config.mesh"
        mesh.write_text(mesh.read_text() + "CONFIG_NEW_UPSTREAM_SETTING=y\n")
        result = self.prepare(CONFIG_FRAGMENT="devices/common/config.mesh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("CONFIG_NEW_UPSTREAM_SETTING=y\n", self.assert_applications())

    def test_missing_requested_package_stops_preparation(self):
        result = self.prepare(FIXTURE_DROP_SYMBOL="CONFIG_PACKAGE_pingcheck-ledtrig")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("defconfig dropped", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
