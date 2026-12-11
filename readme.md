# EOD-Historical-Data-client

A client for interacting with [https://eodhistoricaldata.com/](https://eodhistoricaldata.com/)

## Run the tests

The test suite is offline and uses `responses`; it does not need a real API
key or network access. `conftest.py` supplies a dummy key for pytest:

    python -m pytest

The original nose runner still works once a dummy key is set:

    EOD_API_KEY='test-api-token' nosetests -s

Use `-s` for stdout of `pdb` to be output immediately

## Structure

* Exchange - name, code
* Symbol - Code, Country, Currency, Exchange, Name

## Getting Started

    pip install eodclient

## API key

The package reads `EOD_API_KEY` when it is imported. A missing, empty or
whitespace-only value raises `APIKeyMissingError` immediately, before any
request is made. Set the variable before importing `eodclient`.
`APIKeyMissingError` is a subclass of `EODAPIError`, so one handler can cover
configuration and request failures.

## Usage

### Get Symbols

    from eodclient import exchange

    us_exchange = exchange.Exchange('US')
    us_exchange.get_symbols()

## Get Real time data for a single symbol

    from eodclient import Symbol

    apple_symbol = Symbol(code='AAPL', exchange_code='US')
    apple_data = apple_symbol.get_real_time()

# Get End of day daya for a single symbol

    from eodclient import Symbol

    apple_symbol = Symbol(code='AAPL', exchange_code='US')
    apple_data = apple_symbol.get_end_of_day()

## Get Real time data for multiple stocks

    from eodclient import SymbolSet

    symbols = SymbolSet(
        [
            {'code': 'AAPL', 'exchange_code': 'US'},
            {'code': 'PLKT', 'exchange_code': 'US'},
            {'code': 'WHL', 'exchange_code': 'JSE'},
        ]
    )
    data = symbols.get_real_time()

## Error handling

Every HTTP, connection, timeout and JSON decoding failure is raised as
`EODAPIError`. It carries the status code, redacted URL, content type,
`Retry-After` header and a body preview, and it subclasses
`requests.RequestException` so existing handlers keep working.

    import logging

    from eodclient import Symbol
    from eodclient.errors import EODAPIError

    logger = logging.getLogger(__name__)

    try:
        data = Symbol("AAPL", "US").get_real_time()
    except EODAPIError as exc:
        logger.warning(
            "EOD failed: status=%s url=%s body=%s",
            exc.status_code,
            exc.url,
            exc.body,
        )

The API token is removed from the exception message, `url` and `body`.
`get_end_of_day()` still raises `SymbolNotFoundError` on HTTP 404, chained
from the underlying `EODAPIError`.

The request timeout defaults to 10 seconds. Set `EOD_TIMEOUT` to override it.

## Uploading to pYpi

1. Update the readme and version in `setup.py`

2. Create the git tag locally

    git tag -a 1.0.5.dev1 -m "Real time data"
    git push origin 1.0.5.dev1

3. Distribute and update pypi

    python setup.py sdist upload

## Run a specific test

    nosetests eodclient/tests/test_data.py:DataTests.test_unknown_codes -s

To allow for debugging

    nosetests -s

## TODO

* Multithreaded requests