'''Shared HTTP session and checked JSON requests'''

import os

import requests

from .errors import APIKeyMissingError, EODAPIError

DEFAULT_TIMEOUT = 10.0


def _api_key_is_missing(value):
    '''A key is missing when it is absent, empty or only whitespace'''
    return value is None or not str(value).strip()


EOD_API_KEY = os.environ.get('EOD_API_KEY', None)

if _api_key_is_missing(EOD_API_KEY):
    raise APIKeyMissingError()

EOD_API_KEY = EOD_API_KEY.strip()

session = requests.Session()
session.params = {}
session.params['api_token'] = EOD_API_KEY


def _require_api_key():
    '''Fail before the request is sent when the session has no token'''
    token = session.params.get('api_token')
    if _api_key_is_missing(token):
        raise APIKeyMissingError()


def get_timeout():
    '''Return the request timeout, configurable with EOD_TIMEOUT'''
    value = os.environ.get('EOD_TIMEOUT')
    if value is None:
        return DEFAULT_TIMEOUT

    try:
        timeout = float(value)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT

    if timeout <= 0:
        return DEFAULT_TIMEOUT

    return timeout


def _response_body(response):
    '''Return the response body as text for an exception preview'''
    try:
        return response.text
    except Exception:
        content = getattr(response, 'content', b'')
        return content.decode('utf-8', 'replace')


def _response_error(message, response):
    '''Build an EODAPIError from a response'''
    return EODAPIError(
        message,
        status_code=response.status_code,
        url=response.url,
        content_type=response.headers.get('Content-Type'),
        retry_after=response.headers.get('Retry-After'),
        body=_response_body(response),
    )


def get_json(path, params=None):
    '''GET a path and return its JSON payload

    Every transport, HTTP and decoding failure is raised as EODAPIError.
    '''
    _require_api_key()

    try:
        response = session.get(
            path,
            params=params,
            timeout=get_timeout()
        )
    except requests.RequestException as exc:
        request = getattr(exc, 'request', None)
        url = getattr(request, 'url', None) or path
        raise EODAPIError(
            f'EOD API GET request failed: { exc }',
            url=url,
        ) from exc

    if response.status_code >= 400:
        raise _response_error(
            f'EOD API returned HTTP { response.status_code }',
            response
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise _response_error(
            'EOD API returned a response that is not valid JSON',
            response
        ) from exc

    if isinstance(payload, dict) and 'error' in payload:
        raise _response_error(
            f'EOD API returned an error: { payload["error"] }',
            response
        )

    return payload
