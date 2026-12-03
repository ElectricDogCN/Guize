"""Observe which read capabilities the local WebDAV source can serve now."""

from time import monotonic

from .transport import SourceError


MAX_HEALTH_SAMPLE_BYTES = 4096


def observed_capabilities(connector, locator: str, sample: bytes, *, deadline=None) -> list[str]:
    """Check a small, known health object without reading a media asset."""
    if not isinstance(sample, bytes) or not 0 < len(sample) <= MAX_HEALTH_SAMPLE_BYTES:
        raise ValueError("The health object must contain at most 4096 known bytes")

    def time_remaining():
        return deadline is None or monotonic() < deadline

    options = {} if deadline is None else {"deadline": deadline}
    capabilities = []
    if not time_remaining():
        return capabilities
    try:
        if connector.probe(**options)["reachable"] and time_remaining():
            capabilities.append("LIST")
    except SourceError:
        pass

    if not time_remaining():
        return capabilities
    try:
        version = connector.stat(locator, **options)
    except SourceError:
        return capabilities
    if not time_remaining():
        return capabilities
    capabilities.append("STAT")
    if version.size_bytes != len(sample):
        return capabilities

    try:
        if connector.read_range(version, 0, 0, **options) == sample[:1] and time_remaining():
            capabilities.append("RANGE_READ")
    except SourceError:
        pass
    if not time_remaining():
        return capabilities
    try:
        if connector.read_full(version, **options) == sample and time_remaining():
            capabilities.append("FULL_READ")
    except SourceError:
        pass
    return capabilities
