class SqlSyntaxError(Exception):
    pass


class SqlSemanticError(Exception):
    def __init__(self, message: str, details: list[str] | None = None):
        super().__init__(message)
        self.details = details or []


class ForbiddenStatementError(Exception):
    pass


class QueryExecutionError(Exception):
    pass


class LlmError(Exception):
    pass
