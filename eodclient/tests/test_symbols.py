import datetime
import unittest
from unittest import mock

import responses

import eodclient.exchange as exchange_module
from eodclient.errors import (
    EODAPIError,
    ExchangeCodeRequiredError,
    InvalidExchangeCodeError
)
from eodclient.exchange import Exchange
from eodclient.symbol import Symbol

EXCHANGE_LIST_URL = 'https://eodhistoricaldata.com/api/exchanges-list/'
EXCHANGE_URL = 'https://eodhistoricaldata.com/api/exchanges/JSE'

EXCHANGE_CODES = [
    {'code': 'JSE', 'name': 'Johannesburg Exchange'},
    {'code': 'NZ', 'name': 'New Zealand Exchange'},
    {'code': 'US', 'name': 'USA Stocks'},
]


class ExchangeCodeTests(unittest.TestCase):
    '''Tests for loading exchange codes from EOD'''

    def setUp(self):
        exchange_module._exchange_codes = None

    def tearDown(self):
        exchange_module._exchange_codes = None

    @responses.activate
    def test_codes_are_fetched_and_cached(self):
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json=[
                {'Code': 'US', 'Name': 'USA Stocks'},
                {'Code': 'JSE', 'Name': 'Johannesburg Exchange'},
            ],
            status=200,
        )

        codes = exchange_module.get_exchange_codes()

        self.assertEqual(
            codes,
            [
                {'code': 'US', 'name': 'USA Stocks'},
                {'code': 'JSE', 'name': 'Johannesburg Exchange'},
            ]
        )
        self.assertIs(exchange_module.get_exchange_codes(), codes)
        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_refresh_refetches_codes(self):
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json=[{'Code': 'US', 'Name': 'USA Stocks'}],
            status=200,
        )
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json=[{'Code': 'LSE', 'Name': 'London Exchange'}],
            status=200,
        )

        first = exchange_module.get_exchange_codes()
        second = exchange_module.get_exchange_codes(refresh=True)

        self.assertEqual(first[0]['code'], 'US')
        self.assertEqual(second[0]['code'], 'LSE')
        self.assertEqual(len(responses.calls), 2)

    @responses.activate
    def test_exchange_uses_fetched_codes(self):
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json=[{'Code': 'US', 'Name': 'USA Stocks'}],
            status=200,
        )

        exchange_instance = Exchange('US')

        self.assertEqual(exchange_instance.exchange_code, 'US')
        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_unknown_code_raises_after_fetch(self):
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json=[{'Code': 'US', 'Name': 'USA Stocks'}],
            status=200,
        )

        with self.assertRaises(InvalidExchangeCodeError):
            Exchange('XXYP')

    def test_function_is_exported(self):
        from eodclient import get_exchange_codes

        self.assertIs(
            get_exchange_codes,
            exchange_module.get_exchange_codes
        )

    @responses.activate
    def test_non_list_payload_raises(self):
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json={'Code': 'US'},
            status=200,
        )

        with self.assertRaises(EODAPIError):
            exchange_module.get_exchange_codes()

    @responses.activate
    def test_empty_list_raises(self):
        responses.add(
            responses.GET,
            EXCHANGE_LIST_URL,
            json=[],
            status=200,
        )

        with self.assertRaises(EODAPIError):
            exchange_module.get_exchange_codes()


class ExchangeTests(unittest.TestCase):
    '''Tests for the exchange'''

    SYMBOL_KEYS = ['Code', 'Name', 'Country', 'Exchange', 'Currency', 'Type']

    @responses.activate
    @mock.patch(
        'eodclient.exchange.get_exchange_codes',
        return_value=EXCHANGE_CODES
    )
    def test_get_symbols(self, get_exchange_codes):
        '''Ensure symbols are returned in correct format from the exchange'''
        responses.add(
            responses.GET,
            EXCHANGE_URL,
            json=[
                {
                    'Code': 'ABSP',
                    'Name': 'Absa Bank Limited',
                    'Country': 'South Africa',
                    'Exchange': 'JSE',
                    'Currency': 'ZAR',
                    'Type': 'Common Stock',
                },
                {
                    'Code': 'ACE',
                    'Name': 'Accentuate Limited',
                    'Country': 'South Africa',
                    'Exchange': 'JSE',
                    'Currency': 'ZAR',
                    'Type': 'Common Stock',
                },
            ],
            status=200,
        )

        exchange_instance = Exchange('JSE')
        response = exchange_instance.get_symbols()

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            list(response[0].keys()),
            self.SYMBOL_KEYS
        )
        self.assertEqual(len(responses.calls), 1)

    def test_init_without_exchange_code(self):
        '''Ensure a no code exception is raised when initialising without
        a share code'''
        with self.assertRaises(ExchangeCodeRequiredError):
            exchange_instance = Exchange()

    @mock.patch(
        'eodclient.exchange.get_exchange_codes',
        return_value=EXCHANGE_CODES
    )
    def test_init_bad_code(self, get_exchange_codes):
        '''Ensure initialisng an exchange with a positional argument fails'''
        with self.assertRaises(InvalidExchangeCodeError):
            exchange_instance = Exchange('XXYP')

    @mock.patch(
        'eodclient.exchange.get_exchange_codes',
        return_value=EXCHANGE_CODES
    )
    def test_bad_code(self, get_exchange_codes):
        with self.assertRaises(InvalidExchangeCodeError):
            Exchange_instance = Exchange(exchange_code='XXYP')

    @responses.activate
    @mock.patch(
        'eodclient.exchange.get_exchange_codes',
        return_value=EXCHANGE_CODES
    )
    def test_ticker_not_found(self, get_exchange_codes):
        '''Ensure an HTTP error for an exchange is raised as EODAPIError'''
        responses.add(
            responses.GET,
            'https://eodhistoricaldata.com/api/exchanges/NZ',
            body='Ticker Not Found',
            status=404,
            content_type='text/html',
        )

        exchange_instance = Exchange('NZ')
        with self.assertRaises(EODAPIError) as context:
            exchange_instance.get_symbols()

        self.assertEqual(context.exception.status_code, 404)
        self.assertIn('Ticker Not Found', context.exception.body)


class SymbolTests(unittest.TestCase):
    '''Tests for the symbol'''

    def test_formatted_date(self):
        '''Ensure formatted date works'''
        str_date = '2018-08-20'
        date_object = Symbol.get_date(str_date)
        self.assertEqual(
            date_object,
            datetime.datetime(2018, 8, 20)
        )

    def test_unformatted_date(self):
        '''Ensure unformatted date fails'''
        str_date = '20-08-2018'
        with self.assertRaises(Exception):
            date_object = Symbol.get_date(str_date)

    def test_int_date(self):
        '''Ensure int date fails'''
        str_date = 2018
        with self.assertRaises(Exception):
            date_object = Symbol.get_date(str_date)
