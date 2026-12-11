"""Version constants and compatibility checks."""

APP_VERSION = "1.0.0"
MIN_SUPPORTED_CLIENT_VERSION = "1.0.0"
PRODUCT_NAME = "Combined Hospital & Pharmacy Management System"


def parse_semver(version: str) -> tuple[int, int, int]:
    """Parse a strict X.Y.Z semantic version string into an integer tuple."""
    parts = version.strip().split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"Invalid semantic version: {version!r}")
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def is_client_compatible(client_version: str, min_supported: str = MIN_SUPPORTED_CLIENT_VERSION) -> bool:
    """Return True if client_version >= min_supported."""
    return parse_semver(client_version) >= parse_semver(min_supported)
