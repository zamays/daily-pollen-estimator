import pollen
from pollen import data


def test_package_imports():
    assert pollen.__version__


def test_data_dirs_exist():
    assert data.RAW_DIR.exists()
    assert data.PROCESSED_DIR.exists()
