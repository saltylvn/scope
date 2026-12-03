import scope_common


def test_package_imports_with_version():
    assert scope_common.__version__ == "0.0.0"
