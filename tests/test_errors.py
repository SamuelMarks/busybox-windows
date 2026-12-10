"""Unit tests for ``scripts.errors``."""

from __future__ import annotations

from scripts.errors import (
    BusyBoxAppletAssertionError,
    BusyBoxCoverageError,
    BusyBoxErrorCode,
    BusyBoxNetworkError,
    BusyBoxNotFoundError,
    BusyBoxToolingError,
)


def test_typed_error_hierarchy_and_codes() -> None:
    """Verify error codes, base class attributes, and standard library inheritance."""
    base_err = BusyBoxToolingError(BusyBoxErrorCode.BINARY_NOT_FOUND, "missing binary")
    assert base_err.code == BusyBoxErrorCode.BINARY_NOT_FOUND
    assert base_err.detail == "missing binary"
    assert str(base_err) == "missing binary"

    not_found = BusyBoxNotFoundError("no source tree")
    assert isinstance(not_found, BusyBoxToolingError)
    assert isinstance(not_found, FileNotFoundError)
    assert not_found.code == BusyBoxErrorCode.SOURCE_NOT_FOUND
    assert not_found.detail == "no source tree"

    readme_missing = BusyBoxNotFoundError("missing readme", code=BusyBoxErrorCode.README_NOT_FOUND)
    assert readme_missing.code == BusyBoxErrorCode.README_NOT_FOUND

    cov_err = BusyBoxCoverageError("bad json")
    assert isinstance(cov_err, BusyBoxToolingError)
    assert isinstance(cov_err, RuntimeError)
    assert cov_err.code == BusyBoxErrorCode.COVERAGE_REPORT_ERROR

    cov_low = BusyBoxCoverageError("below 100%", code=BusyBoxErrorCode.COVERAGE_BELOW_THRESHOLD)
    assert cov_low.code == BusyBoxErrorCode.COVERAGE_BELOW_THRESHOLD

    applet_err = BusyBoxAppletAssertionError("exit code 1")
    assert isinstance(applet_err, BusyBoxToolingError)
    assert isinstance(applet_err, AssertionError)
    assert applet_err.code == BusyBoxErrorCode.APPLET_ASSERTION_FAILED

    net_err = BusyBoxNetworkError("timed out")
    assert isinstance(net_err, BusyBoxToolingError)
    assert isinstance(net_err, OSError)
    assert net_err.code == BusyBoxErrorCode.NETWORK_TIMEOUT
