"""Observe which read capabilities the local WebDAV source can serve now."""

from .transport import SourceError


MAX_HEALTH_SAMPLE_BYTES = 4096


def observed_capabilities(connector, locator: str, sample: bytes) -> list[str]:
    """Check a small, known health object without reading a media asset."""
    if not isinstance(sample, bytes) or not 0 < len(sample) <= MAX_HEALTH_SAMPLE_BYTES:
        raise ValueError("The health object must contain at most 4096 known bytes")

    capabilities = []
    try:
        if connector.probe()["reachable"]:
            capabilities.append("LIST")
    except SourceError:
        pass

    try:
        version = connector.stat(locator)
    except SourceError:
        return capabilities
    capabilities.append("STAT")
    if version.size_bytes != len(sample):
        return capabilities

    try:
        if connector.read_range(version, 0, 0) == sample[:1]:
            capabilities.append("RANGE_READ")
    except SourceError:
        pass
    try:
        if connector.read_full(version) == sample:
            capabilities.append("FULL_READ")
    except SourceError:
        pass
    return capabilities
