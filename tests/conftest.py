import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.environ.get("WM_TEST_INSTALLED"):     # test the source tree, or the installed package
    sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_home = tempfile.mkdtemp(prefix="wm-test-home-")
for var, sub in (("HOME", ""), ("XDG_CONFIG_HOME", ".config"), ("XDG_DATA_HOME", ".local/share"),
                 ("XDG_CACHE_HOME", ".cache")):
    os.environ[var] = os.path.join(_home, sub) if sub else _home

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    from witchmountain import app as appmod
    return appmod.make_app(["test"])


@pytest.fixture
def sample():
    from witchmountain import bundle
    adv = bundle.Adventure.load(bundle.builtin_adventures()[0])
    yield adv
    adv.close()
