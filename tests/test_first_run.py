import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.runtime import TEST_HOME
import common


class FirstRunTests(unittest.TestCase):
    def test_missing_settings_are_created_from_defaults(self):
        with TemporaryDirectory() as temporary, patch.object(common, 'APP_HOME', Path(temporary)):
            settings = common.load_settings()
            self.assertEqual((settings.reminder_minutes, settings.lock_minutes, settings.rest_minutes), (20, 60, 10))
            self.assertTrue((Path(temporary)/'settings.json').is_file())

    def test_data_home_override_is_explicit_and_not_cwd(self):
        with TemporaryDirectory() as temporary, patch.dict(os.environ, {'EYE_GUARD_HOME': temporary}):
            self.assertEqual(common.application_home(), Path(temporary).resolve())


if __name__ == '__main__':
    unittest.main()
