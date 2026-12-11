import datetime
import unittest

import responses

from eodclient.errors import (
    EODAPIError,
    InvalidExchangeCodeError
)
from eodclient.exchange import Exchange
from eodclient.symbol import Symbol

EXCHANGE_URL = 'https://eodhistoricaldata.com/api/exchanges/JSE'


class ExchangeTests(unittest.TestCase):
    '''Tests for the exchange'''

    SYMBOL_KEYS = ['Code', 'Name', 'Country', 'Exchange', 'Currency', 'Type']

    @responses.activate
    def test_get_symbols(self):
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
        with self.assertRaises(TypeError):
            exchange_instance = Exchange()

    def test_init_bad_code(self):
        '''Ensure initialisng an exchange with a positional argument fails'''
        with self.assertRaises(InvalidExchangeCodeError):
            exchange_instance = Exchange('XXYP')

    def test_bad_code(self):
        with self.assertRaises(InvalidExchangeCodeError):
            Exchange_instance = Exchange(exchange_code='XXYP')

    @responses.activate
    def test_ticker_not_found(self):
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
