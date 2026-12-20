import importlib.util
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location(
    'odhcpd_pin', Path(__file__).resolve().parents[1] / 'scripts/odhcpd_pin.py')
pin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pin)


class OdhcpdPinChecks(unittest.TestCase):
    def setUp(self):
        self.patch = pin.PATCH.read_text()
        self.readme = pin.README.read_text()

    def test_repository_pin_is_consistent(self):
        parsed = pin.validate(self.patch, self.readme)
        self.assertEqual(parsed['transform'], parsed['sha'])
        self.assertEqual(parsed['readme'], parsed['sha'][:8])

    def test_update_rewrites_every_reference(self):
        old = pin.validate(self.patch, self.readme)['sha']
        sha = '0123456789abcdef0123456789abcdef01234567'
        digest = 'ab' * 32
        patch, readme = pin.update_texts(self.patch, self.readme, sha, '2027-01-02', digest)
        parsed = pin.validate(patch, readme)
        self.assertEqual(parsed['version'], '2027.01.02~01234567')
        self.assertEqual(parsed['sha'], sha)
        self.assertEqual(parsed['transform'], sha)
        self.assertEqual(parsed['readme'], '01234567')
        self.assertEqual(parsed['hash'], digest)
        self.assertNotIn(old, patch)
        self.assertNotIn(old[:8], readme)

    def test_mismatched_transform_is_rejected(self):
        sha = pin.validate(self.patch, self.readme)['sha']
        broken = self.patch.replace(f'odhcpd-{sha},', 'odhcpd-' + '0' * 40 + ',', 1)
        with self.assertRaisesRegex(ValueError, 'transform'):
            pin.validate(broken, self.readme)

    def test_missing_pin_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'missing'):
            pin.validate('', '')


if __name__ == '__main__':
    unittest.main()
