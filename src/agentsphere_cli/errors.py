import click


EXIT_OK = 0
EXIT_ERROR = 1
EXIT_INVALID_CONFIG = 2


class CliError(click.ClickException):
    def __init__(self, message: str, exit_code: int = EXIT_ERROR):
        super().__init__(message)
        self.exit_code = exit_code

    def show(self, file=None) -> None:
        click.echo(f"Error: {self.format_message()}", err=True, file=file)

    def format_message(self) -> str:
        return self.message


class ConfigError(CliError):
    def __init__(self, message: str):
        super().__init__(message, exit_code=EXIT_INVALID_CONFIG)


class ApiError(CliError):
    def __init__(self, message: str, status_code: int | None = None, error_code: str | None = None):
        super().__init__(message, exit_code=EXIT_ERROR)
        self.status_code = status_code
        self.error_code = error_code
