'''Exceptions raised by the eod client'''

import re

import requests

REDACTED = 'REDACTED'
BODY_PREVIEW_LIMIT = 500
API_KEY_MISSING_MESSAGE = (
    "All methods require an EOD_API_KEY env variable from "
    "https://eodhistoricaldata.com/. Ensure it is set."
)

_TOKEN_QUERY_RE = re.compile(
    r'(api_token\s*=\s*)[^&\s"\'<>]+',
    re.IGNORECASE
)
_TOKEN_JSON_RE = re.compile(
    r'(["\']api_token["\']\s*:\s*["\'])([^"\']*)(["\'])',
    re.IGNORECASE
)


class Error(Exception):
    '''Base class for all exceptions raised by this module'''


class IncorrectDateFormatError(Error):
    '''The Date entered is formatted incorrectly'''


class SymbolListRequiredError(Error):
    '''A symbol list is required'''


class SymbolNotFoundError(Error):
    '''No Symbol Data'''


class SymbolDictRequiredError(Error):
    '''A symbol dict is required'''


class ExchangeCodeRequiredError(Error):
    '''An exchange code is required'''


class InvalidExchangeCodeError(Error):
    '''Exception raised for invalid exchange code supplied

        Attributes:
        expression -- input expression in which the error occurred
        message -- explanation of the error
    '''

    def __init__(self, expression, message):
        super().__init__()
        self.expression = expression
        self.message = message


def _api_token():
    '''Return the configured token without a circular import at load time'''
    try:
        import eodclient
        return getattr(eodclient, 'EOD_API_KEY', None)
    except Exception:
        return None


def redact(value, api_token=None):
    '''Remove the api token from a URL or body before it is stored'''
    if value is None:
        return None

    text = str(value)
    text = _TOKEN_QUERY_RE.sub(r'\1' + REDACTED, text)
    text = _TOKEN_JSON_RE.sub(r'\1' + REDACTED + r'\3', text)

    if api_token is None:
        api_token = _api_token()

    if api_token:
        text = text.replace(api_token, REDACTED)

    return text


def _body_preview(body):
    '''Cap a response body so exceptions stay small'''
    if body is None:
        return None

    text = str(body)
    return text[:BODY_PREVIEW_LIMIT]


class EODAPIError(Error, requests.RequestException):
    '''An EOD API request failed

    Subclasses requests.RequestException so callers that already catch
    requests errors keep working.

        Attributes:
        status_code -- HTTP status of the failed response, if there was one
        url -- the requested URL with the api token removed
        content_type -- the response Content-Type header, if present
        retry_after -- the response Retry-After header, if present
        body -- a redacted, truncated preview of the response body
    '''

    def __init__(
        self,
        message,
        *,
        status_code=None,
        url=None,
        content_type=None,
        retry_after=None,
        body=None,
    ):
        self.status_code = status_code
        self.url = redact(url)
        self.content_type = content_type
        self.retry_after = retry_after
        self.body = _body_preview(redact(body))

        details = []
        if status_code is not None:
            details.append(f'status={ status_code }')
        if self.url:
            details.append(f'url={ self.url }')
        if content_type:
            details.append(f'content_type={ content_type }')
        if retry_after:
            details.append(f'retry_after={ retry_after }')

        full_message = redact(message)
        if details:
            full_message = f'{ full_message } ({ ", ".join(details) })'

        self.message = full_message
        super().__init__(self.message)


class APIKeyMissingError(EODAPIError):
    '''All API calls require a non-empty EOD_API_KEY'''

    def __init__(self, message=API_KEY_MISSING_MESSAGE, **kwargs):
        super().__init__(message, **kwargs)
