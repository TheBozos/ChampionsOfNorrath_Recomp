from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ImageTests(unittest.TestCase):
    def test_drive_letters_and_libsd_suffix(self):
        script = Path(__file__).resolve().parents[1] / 'tools' / 'con_irx_images.py'
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'images.cpp'
            (Path(folder) / 'recompile.py').write_text("""
class Module:
    hash = '1'
    base = entry = gp = 0
    image = b'x'

    def __init__(self, path):
        self.name = path

    def tables(self):
        return {}, {}
""", encoding='utf-8')
            paths = ['C:/My Games/libsd.json:libsd', 'D:/My Games/hello.json', '/tmp/libsd.json:libsd']
            subprocess.run([sys.executable, '-I', script, folder, out, *paths], check=True)
            generated = out.read_text(encoding='utf-8')
            self.assertIn('"C:/My Games/libsd.json"', generated)
            self.assertIn('"D:/My Games/hello.json"', generated)
            self.assertIn('"/tmp/libsd.json"', generated)
            self.assertEqual([line.strip() for line in generated.splitlines() if line.endswith('});')],
                             ['true});', 'false});', 'true});'])
