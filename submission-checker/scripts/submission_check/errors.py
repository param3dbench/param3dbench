"""Transport-neutral admission errors; HTTP mapping belongs to the platform."""
class SubmissionError(ValueError):
    def __init__(self, message, code='invalid_request', status=400):
        super().__init__(message)
        self.code, self.status = code, status


class OutputBoundaryError(ValueError):
    pass
