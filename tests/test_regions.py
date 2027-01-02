"""Regional build checks using synthetic data only."""
import hashlib
import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import con_build
import con_region


class RegionTests(unittest.TestCase):
    def test_european_disc_requires_its_matching_overlay(self):
        for name, region in con_region.EUROPE.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as work:
                build = object.__new__(con_build.Build)
                build.args = SimpleNamespace(disc=work)
                build.state, build.disc_dir = {}, str(Path(work) / 'extracted')
                boot = Path(work) / name
                boot.write_bytes(b'boot')
                psrs = Path(work) / con_build.OVERLAY
                psrs.parent.mkdir(parents=True)
                release = con_build.release_of(name)._replace(sha1=hashlib.sha1(b'boot').hexdigest())
                fixture = region._replace(overlay_sha1=hashlib.sha1(b'overlay').hexdigest())
                with patch.object(con_build, 'RELEASES', (release,)), patch.dict(con_region.EUROPE, {name: fixture}), \
                        redirect_stdout(io.StringIO()):
                    with self.assertRaisesRegex(con_build.BuildError, 'PSRS'):
                        build.step_verify()
                    psrs.write_bytes(b'overlay')
                    self.assertEqual(build.step_verify(), name)
                    self.assertTrue(build.wanted('bg/data/psrs.bin'))
                    dest = Path(build.disc_dir) / con_build.OVERLAY
                    dest.parent.mkdir(parents=True)
                    dest.write_bytes(b'invalid')
                    build.extract_files(work)
                    self.assertEqual(dest.read_bytes(), b'overlay')
                    psrs.write_bytes(b'wrong')
                    with self.assertRaisesRegex(con_build.BuildError, 'PSRS'):
                        build.step_verify()

    def test_runtime_image_preserves_input_and_maps_code_data_and_symbols(self):
        elf = bytearray(224)
        struct.pack_into('<II', elf, 28, 52, 96)
        struct.pack_into('<5H', elf, 42, 32, 1, 40, 3, 2)
        con_region.SEGMENT.pack_into(elf, 52, 1, 0, 0, con_region.SRS, 0, 0, 7, 4)
        con_region.SECTION.pack_into(elf, 176, 0, 3, 0, 0, 216, 1, 0, 0, 1, 0)
        region = SimpleNamespace(data_start=con_region.SRS + 4, data_end=con_region.SRS + 8)
        overlay = b'codeDATAcode'
        raw = bytes(elf)
        out = con_region.image(elf, overlay, [(0x100008, 'main'), (con_region.SRS, 'movie')], region)
        self.assertEqual(elf, raw)
        _, offset, address, _, size, mem, _, _ = con_region.SEGMENT.unpack_from(out, 52)
        self.assertEqual((address, size, mem), (con_region.SRS, len(overlay), len(overlay)))
        self.assertEqual(out[offset:offset + size], overlay)
        shoff, = struct.unpack_from('<I', out, 32)
        sections = [con_region.SECTION.unpack_from(out, shoff + 40 * i) for i in range(6)]
        self.assertEqual(sections[3][2:6], (7, address, offset, size))
        self.assertEqual(sections[5][6], 4)
        entries = list(struct.iter_unpack('<IIIBBH', out[sections[5][4]:sections[5][4] + sections[5][5]]))
        self.assertEqual(entries[1][1:], (address + 4, 4, 0x11, 0, 3))
        self.assertEqual(entries[2][1:], (0x100008, 0, 0x12, 0, 1))
        self.assertEqual(entries[3][1:], (address, 0, 0x12, 0, 3))
        self.assertEqual(out[sections[4][4]:sections[4][4] + sections[4][5]], b'\0main\0movie\0')

    def test_region_overrides_include_only_present_sites(self):
        with tempfile.TemporaryDirectory() as work:
            for name, draw, network in [('SLUS_205.65', 0x15faa0, None), ('SLES_523.25', 0x161d00, 0x2e3bd0),
                                        ('SLES_523.73', 0x161d98, 0x2e46d8)]:
                out = Path(work) / name
                cmd = [sys.executable, '-I', ROOT / 'tools/con_overrides_list.py', ROOT / 'runtime', out]
                if network:
                    cmd += [name, ROOT / 'recomp/regions.txt']
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
                rows = [line.split() for line in out.read_text().splitlines() if not line.startswith('#')]
                registered = {int(row[1], 16) for row in rows if row[0] == 'override'}
                self.assertIn(draw, registered)
                self.assertNotIn(0, [int(row[1], 16) for row in rows])
                if network:
                    self.assertIn(network, registered)
                    self.assertNotIn(0x15faa0, registered)
                else:
                    self.assertNotIn(0x10bfb50, registered)

    def test_staged_iso_of_same_size_is_replaced_on_region_change(self):
        with tempfile.TemporaryDirectory() as work:
            build = object.__new__(con_build.Build)
            build.game = work
            src, dest = Path(work) / 'new.iso', Path(work) / 'disc.iso'
            src.write_bytes(b'a' * 2048)
            dest.write_bytes(b'b' * 2048)
            fake = SimpleNamespace(image=SimpleNamespace(size=2048, sector_size=2048,
                                                         read_sectors=lambda *_: src.read_bytes()), close=lambda: None)
            with patch.object(con_build, 'ps2_disc', SimpleNamespace(Disc=lambda _: fake)):
                build.place_image(src)
                build.place_image(dest)
            self.assertEqual(dest.read_bytes(), src.read_bytes())
