from ._http import get_json
from .errors import (
    EODAPIError,
    ExchangeCodeRequiredError,
    InvalidExchangeCodeError
)

__all__ = ['Exchange', 'get_exchange_codes']

EXCHANGE_LIST_URL = 'https://eodhistoricaldata.com/api/exchanges-list/'

_exchange_codes = None


def get_exchange_codes(refresh=False):
    '''Return the exchanges supported by EOD, cached for this process'''
    global _exchange_codes

    if _exchange_codes is None or refresh:
        payload = get_json(
            EXCHANGE_LIST_URL,
            params={'fmt': 'json'}
        )
        if not isinstance(payload, list):
            raise EODAPIError(
                'Expected a list of exchanges from EOD',
                status_code=200,
                url=EXCHANGE_LIST_URL,
            )

        codes = []
        for exchange in payload:
            if not isinstance(exchange, dict):
                continue
            code = exchange.get('Code')
            if not code:
                continue
            codes.append({
                'code': code,
                'name': exchange.get('Name') or code,
            })

        if not codes:
            raise EODAPIError(
                'EOD returned no usable exchange codes',
                status_code=200,
                url=EXCHANGE_LIST_URL,
            )

        _exchange_codes = codes

    return _exchange_codes


class Exchange(object):
    '''Exchange object for interacting with the EOD exchange'''
    def __init__(self, exchange_code=None):
        '''The exchange code from
        https://eodhistoricaldata.com/knowledgebase/list-supported-exchanges/
        is required'''
        if exchange_code is None:
            raise ExchangeCodeRequiredError(
                'An exchange code is required to initialise an exchange'
            )
        codes = [exchange['code'] for exchange in get_exchange_codes()]
        if exchange_code not in codes:
            codes = ', '.join(codes)
            raise InvalidExchangeCodeError(
                expression=exchange_code,
                message=f'Ensure exchange code is in: { codes }'
            )
        self.exchange_code = exchange_code

    def get_symbols(self):
        '''Get all the symbols in the exchange'''
        path = (
            'https://eodhistoricaldata.com/api/exchanges/'
            f'{ self.exchange_code }'
        )
        return get_json(
            path,
            params={'fmt': 'json'}
        )
