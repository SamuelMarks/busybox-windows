"""Unified typed error codes and exception hierarchy for ``busybox-windows`` scripts."""

from __future__ import annotations

from enum import Enum


class BusyBoxErrorCode(str, Enum):
    """Typed error codes for build, codegen, coverage, and test harness failures."""

    SOURCE_NOT_FOUND = "SOURCE_NOT_FOUND"
    BINARY_NOT_FOUND = "BINARY_NOT_FOUND"
    README_NOT_FOUND = "README_NOT_FOUND"
    COVERAGE_REPORT_ERROR = "COVERAGE_REPORT_ERROR"
    COVERAGE_BELOW_THRESHOLD = "COVERAGE_BELOW_THRESHOLD"
    APPLET_ASSERTION_FAILED = "APPLET_ASSERTION_FAILED"
    NETWORK_TIMEOUT = "NETWORK_TIMEOUT"


class BusyBoxToolingError(Exception):
    """Base typed exception carrying a :class:`BusyBoxErrorCode` discriminant.

    Attributes:
        code: Structured :class:`BusyBoxErrorCode` categorizing the failure.
        detail: Human-readable error message.
    """

    code: BusyBoxErrorCode
    detail: str

    def __init__(self, code: BusyBoxErrorCode, detail: str) -> None:
        """Initialize a typed tooling error.

        Args:
            code: Structured :class:`BusyBoxErrorCode` categorizing the failure.
            detail: Human-readable description of the error condition.
        """
        super().__init__(detail)
        self.code = code
        self.detail = detail


class BusyBoxNotFoundError(BusyBoxToolingError, FileNotFoundError):
    """Raised when a required directory, file, or compiled binary does not exist."""

    def __init__(
        self,
        detail: str,
        code: BusyBoxErrorCode = BusyBoxErrorCode.SOURCE_NOT_FOUND,
    ) -> None:
        """Initialize a typed file-or-directory not-found error.

        Args:
            detail: Human-readable path failure message.
            code: Specific not-found :class:`BusyBoxErrorCode`.
        """
        BusyBoxToolingError.__init__(self, code, detail)


class BusyBoxCoverageError(BusyBoxToolingError, RuntimeError):
    """Raised when docstring or test coverage computation or enforcement fails."""

    def __init__(
        self,
        detail: str,
        code: BusyBoxErrorCode = BusyBoxErrorCode.COVERAGE_REPORT_ERROR,
    ) -> None:
        """Initialize a typed coverage error.

        Args:
            detail: Human-readable coverage failure description.
            code: Specific coverage :class:`BusyBoxErrorCode`.
        """
        BusyBoxToolingError.__init__(self, code, detail)


class BusyBoxAppletAssertionError(BusyBoxToolingError, AssertionError):
    """Raised when a functional BusyBox applet invocation fails verification."""

    def __init__(self, detail: str) -> None:
        """Initialize a typed applet test assertion error.

        Args:
            detail: Diagnostic message including command arguments and output.
        """
        BusyBoxToolingError.__init__(self, BusyBoxErrorCode.APPLET_ASSERTION_FAILED, detail)


class BusyBoxNetworkError(BusyBoxToolingError, OSError):
    """Raised when a loopback TCP or UDP test probe exhausts its retries or timeout."""

    def __init__(self, detail: str) -> None:
        """Initialize a typed network timeout or socket probe error.

        Args:
            detail: Diagnostic description of the loopback endpoint timeout.
        """
        BusyBoxToolingError.__init__(self, BusyBoxErrorCode.NETWORK_TIMEOUT, detail)
