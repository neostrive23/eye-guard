from tests.runtime import TEST_HOME

import ctypes
import hashlib
import unittest
from unittest.mock import Mock, patch

from common import APP_HOME
from windows_platform import Windows


class SingletonTests(unittest.TestCase):
    def setUp(self):
        self.windows = Windows.__new__(Windows)
        self.windows.k = Mock()
        self.windows.u = Mock()
        self.windows.show_event = None
        self.windows.desktop_identity = Mock(return_value='WinSta0\\Default')
        self.windows.k.CreateEventW.return_value = 101
        self.windows.k.CreateMutexW.return_value = 102

    def test_first_launch_creates_desktop_and_profile_scoped_mutex(self):
        with patch.object(ctypes, 'get_last_error', return_value=0):
            self.assertEqual(self.windows.singleton(), 102)
        suffix = hashlib.sha256((str(APP_HOME).casefold()+'|winsta0\\default').encode()).hexdigest()[:16]
        self.windows.k.CreateMutexW.assert_called_once_with(None, False, 'Local\\EyeGuardOSS_'+suffix)
        self.windows.k.CreateEventW.assert_called_once_with(None, False, False, 'Local\\EyeGuardOSS_Show_'+suffix)

    def test_second_launch_signals_existing_instance_and_closes_its_handles(self):
        self.windows.u.FindWindowW.return_value = 0
        with patch.object(ctypes, 'get_last_error', return_value=183):
            self.assertIsNone(self.windows.singleton())
        self.windows.k.SetEvent.assert_called_once_with(101)
        self.assertEqual([call.args[0] for call in self.windows.k.CloseHandle.call_args_list], [102, 101])
        self.assertIsNone(self.windows.show_event)

    def test_isolated_desktop_is_rejected_before_creating_handles(self):
        self.windows.desktop_identity.return_value = 'WinSta0\\Isolated'
        with self.assertRaisesRegex(RuntimeError, '正常Windows桌面'):
            self.windows.singleton()
        self.windows.k.CreateMutexW.assert_not_called()


if __name__ == '__main__':
    unittest.main()
