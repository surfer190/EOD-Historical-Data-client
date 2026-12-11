# eodclient

A small Python client for the [EOD Historical Data](https://eodhistoricaldata.com/)
API.

## Installation

    pip install eodclient

Set your API key before importing the package:

    export EOD_API_KEY="your-key"

The package reads `EOD_API_KEY` when it is imported. A missing, empty or
whitespace-only value raises `APIKeyMissingError` immediately, before any
request is made. `APIKeyMissingError` is a subclass of `EODAPIError`, so one
handler covers configuration and request failures.

## Quick start

### Real-time quote

    from eodclient import Symbol

    apple = Symbol("AAPL", "US")
    quote = apple.get_real_time()
    print(quote)

### End-of-day data

    from eodclient import Symbol

    apple = Symbol("AAPL", "US")
    history = apple.get_end_of_day(from_date="2024-01-01")
    print(history)

### Several symbols in one request

    from eodclient import SymbolSet

    symbols = SymbolSet([
        {"code": "AAPL", "exchange_code": "US"},
        {"code": "MSFT", "exchange_code": "US"},
    ])
    quotes = symbols.get_real_time()
    print(quotes)

### Exchange symbols

    from eodclient import Exchange

    us = Exchange("US")
    symbols = us.get_symbols()
    print(symbols)

`Exchange` validates its code against EOD's supported exchange list. The list
is fetched from `/api/exchanges-list/` the first time an exchange is created
and cached for the rest of the process. Call `get_exchange_codes(refresh=True)`
to reload it:

    from eodclient import get_exchange_codes

    codes = get_exchange_codes(refresh=True)
    print(codes)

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

## Contributing

Clone the repository and install it in editable mode with the test
dependencies:

    git clone https://github.com/surfer190/EOD-Historical-Data-client.git
    cd EOD-Historical-Data-client

    python -m venv .venv
    source .venv/bin/activate
    pip install -e ".[test]"

Run the test suite:

    pytest

The tests are offline and use `responses`, so they do not need a real API key
or network access. `conftest.py` supplies a dummy key.

Run a single test:

    pytest eodclient/tests/test_data.py::DataTests::test_unknown_codes

## License

MIT. See
[LICENSE.txt](https://github.com/surfer190/EOD-Historical-Data-client/blob/master/LICENSE.txt).
