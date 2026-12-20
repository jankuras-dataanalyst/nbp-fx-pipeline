"""Pipeline-specific exceptions. Any of them makes the scheduled run fail loudly."""


class PipelineError(RuntimeError):
    """Base class for all pipeline errors."""


class SchemaChangedError(PipelineError):
    """The NBP API returned JSON with a structure different from the expected one."""


class DataValidationError(PipelineError):
    """Fetched data failed a data-quality check."""


class StaleDataError(PipelineError):
    """No new data arrived for longer than expected (source down or URL changed)."""
