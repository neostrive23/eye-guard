"""Keep all GUI-test runtime files outside both the checkout and the user profile."""
import os
from tempfile import TemporaryDirectory

TEST_HOME = TemporaryDirectory(prefix='eye-guard-tests-')
os.environ['EYE_GUARD_HOME'] = TEST_HOME.name
