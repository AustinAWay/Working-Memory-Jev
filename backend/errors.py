class AnalysisError(Exception):
    """An intentionally sanitized error suitable for the local HTTP response."""
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
