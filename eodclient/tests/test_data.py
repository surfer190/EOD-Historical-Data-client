import json
import re
import unittest
from urllib.parse import parse_qs, urlsplit

import responses

from eodclient import *
from eodclient.errors import (
    IncorrectDateFormatError,
    SymbolNotFoundError
)

REALTIME_BASE = 'https://eodhistoricaldata.com/api/real-time'
EOD_BASE = 'https://eodhistoricaldata.com/api/eod'


def realtime_payload(code='AAPL.US'):
    '''Build a real-time payload in the order EOD returns its keys'''
    return {
        'code': code,
        'timestamp': 1531932050,
        'gmtoffset': 0,
        'open': 191.76,
        'high': 191.8,
        'low': 189.93,
        'close': 190.045,
        'volume': 9184018,
        'previousClose': 191.45,
        'change': -1.405,
        'change_p': -0.73,
    }


def eod_payload(date='1980-12-12'):
    '''Build an end of day payload in the order EOD returns its keys'''
    return {
        'date': date,
        'open': 28.75,
        'high': 28.87,
        'low': 28.75,
        'close': 28.75,
        'adjusted_close': 0.4179,
        'volume': 117258517,
    }


def realtime_callback(request):
    '''Echo a real-time payload for every symbol in the request'''
    path = urlsplit(request.url).path
    query = parse_qs(urlsplit(request.url).query)
    codes = [path.rsplit('/', 1)[-1]]
    if query.get('s') and query['s'][0]:
        codes.extend(query['s'][0].split(','))

    body = [realtime_payload(code) for code in codes]
    return 200, {'Content-Type': 'application/json'}, json.dumps(body)


class DataTests(unittest.TestCase):
    '''Tests for getting the live data'''

    REALTIME_KEYS = [
        'code', 'timestamp', 'gmtoffset', 'open', 'high', 'low',
        'close', 'volume', 'previousClose', 'change', 'change_p']
    EOD_KEYS = [
        'date', 'open', 'high', 'low', 'close',
        'adjusted_close', 'volume', ]

    @responses.activate
    def test_get_single_symbol(self):
        '''Test get a single symbol live data'''
        responses.add(
            responses.GET,
            f'{ REALTIME_BASE }/AAPL.US',
            json=realtime_payload(),
            status=200,
        )

        symbol_instance = Symbol(code='AAPL', exchange_code='US')
        response = symbol_instance.get_real_time()

        self.assertIsInstance(response, dict)
        self.assertEqual(
            list(response.keys()),
            self.REALTIME_KEYS
        )

    @responses.activate
    def test_get_eod_symbol(self):
        '''Test get a single symbol end of day data'''
        responses.add(
            responses.GET,
            f'{ EOD_BASE }/AAPL.US',
            json=[eod_payload(), eod_payload('1980-12-15')],
            status=200,
        )

        symbol_instance = Symbol(code='AAPL', exchange_code='US')
        response = symbol_instance.get_end_of_day()

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            list(response[0].keys()),
            self.EOD_KEYS
        )

    @responses.activate
    def test_get_eod_symbol_year(self):
        '''Test get a single symbol end of day data
        Since 2016-01-01
        '''
        responses.add(
            responses.GET,
            f'{ EOD_BASE }/AAPL.US',
            json=[eod_payload('2016-01-04'), eod_payload('2016-01-05')],
            status=200,
        )

        symbol_instance = Symbol(code='AAPL', exchange_code='US')
        response = symbol_instance.get_end_of_day(from_date='2016-01-01')

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            list(response[0].keys()),
            self.EOD_KEYS
        )
        self.assertEqual(
            response[0]['date'],
            '2016-01-04'
        )

    @responses.activate
    def test_get_eod_symbol_tfg(self):
        '''Test get a single symbol end of day data
        Since 2018-02-04
        '''
        responses.add(
            responses.GET,
            f'{ EOD_BASE }/TFG.JSE',
            json=[eod_payload('2018-02-05'), eod_payload('2018-02-06')],
            status=200,
        )

        symbol_instance = Symbol(code='TFG', exchange_code='JSE')
        response = symbol_instance.get_end_of_day(from_date='2018-02-04')

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            list(response[0].keys()),
            self.EOD_KEYS
        )
        self.assertEqual(
            response[0]['date'],
            '2018-02-05'
        )

    @responses.activate
    def test_symbol_not_found_eod(self):
        '''Test get a single symbol end of day data
        with no json (decodeError)
        '''
        responses.add(
            responses.GET,
            f'{ EOD_BASE }/J055.JSE',
            body='Not Found',
            status=404,
            content_type='text/html',
        )

        symbol_instance = Symbol(code='J055', exchange_code='JSE')
        with self.assertRaises(SymbolNotFoundError):
            symbol_instance.get_end_of_day(from_date='2018-02-04')

    @responses.activate
    def test_get_eod_bad_from(self):
        '''Test get a single symbol with a bad from
        '''
        symbol_instance = Symbol(code='AAPL', exchange_code='US')
        with self.assertRaises(IncorrectDateFormatError):
            symbol_instance.get_end_of_day(from_date='01-01-2016')
        self.assertEqual(len(responses.calls), 0)

    def test_init_without_params(self):
        '''Ensure a no code exception is raised when initialising without
        a share code'''
        with self.assertRaises(TypeError):
            symbol_instance = Symbol(code='whl')

    def test_init_without_exchange_code(self):
        '''Ensure a no code exception is raised when initialising without
        an exchange code'''
        with self.assertRaises(TypeError):
            symbol_instance = Symbol()

    @responses.activate
    def test_get_many_symbols(self):
        '''Test getting multiple symbol data'''
        responses.add_callback(
            responses.GET,
            re.compile(re.escape(REALTIME_BASE) + r'/.*'),
            callback=realtime_callback,
        )

        symbol_set_instance = SymbolSet(
            [
                {'code': 'AAPL', 'exchange_code': 'US'},
                {'code': 'PLKT', 'exchange_code': 'US'},
                {'code': 'WHL', 'exchange_code': 'JSE'},
            ]
        )
        response = symbol_set_instance.get_real_time()

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            list(response[0].keys()),
            self.REALTIME_KEYS
        )
        self.assertEqual(len(response), 3)

    @responses.activate
    def test_more_than_15_split(self):
        '''Ensure a symbol list splits queries if more than 15'''
        responses.add_callback(
            responses.GET,
            re.compile(re.escape(REALTIME_BASE) + r'/.*'),
            callback=realtime_callback,
        )

        symbol_set_instance = SymbolSet(
            [
                {'code': 'AAPL', 'exchange_code': 'US'},
                {'code': 'ABT', 'exchange_code': 'US'},
                {'code': 'ACCO', 'exchange_code': 'US'},
                {'code': 'AEF', 'exchange_code': 'US'},
                {'code': 'PLKT', 'exchange_code': 'US'},
                {'code': 'BBY', 'exchange_code': 'LSE'},
                {'code': 'BGS', 'exchange_code': 'LSE'},
                {'code': 'BLV', 'exchange_code': 'LSE'},
                {'code': 'CASH', 'exchange_code': 'LSE'},
                {'code': 'CLP', 'exchange_code': 'LSE'},
                {'code': 'BB', 'exchange_code': 'TO'},
                {'code': 'ATI', 'exchange_code': 'V'},
                {'code': 'AMT', 'exchange_code': 'BE'},
                {'code': 'COK', 'exchange_code': 'HM'},
                {'code': 'BAS', 'exchange_code': 'XETRA'},
                {'code': 'ALE', 'exchange_code': 'DU'},
                {'code': 'CCL', 'exchange_code': 'MU'},
                {'code': 'CVA', 'exchange_code': 'STU'},
                {'code': '8BI', 'exchange_code': 'F'},
                {'code': 'PAL', 'exchange_code': 'VI'},
                {'code': 'BO', 'exchange_code': 'MI'},
                {'code': 'ATO', 'exchange_code': 'PA'},
                {'code': 'FP', 'exchange_code': 'BR'},
                {'code': 'LLN', 'exchange_code': 'MC'},
                {'code': 'KA', 'exchange_code': 'AS'},
                {'code': 'ROG', 'exchange_code': 'VX'},
                {'code': 'GPA', 'exchange_code': 'LS'},
                {'code': 'GE', 'exchange_code': 'SW'},
                {'code': 'CE', 'exchange_code': 'ST'},
                {'code': 'SPU', 'exchange_code': 'OL'},
                {'code': 'DANT', 'exchange_code': 'CO'},
                {'code': 'AM1', 'exchange_code': 'HE'},
                {'code': 'WHL', 'exchange_code': 'JSE'},
            ]
        )
        response = symbol_set_instance.get_real_time()

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            len(response),
            33
        )
        self.assertEqual(len(responses.calls), 2)

    @responses.activate
    def test_16_codes(self):
        '''Ensure a symbol list splits queries for 16'''
        responses.add_callback(
            responses.GET,
            re.compile(re.escape(REALTIME_BASE) + r'/.*'),
            callback=realtime_callback,
        )

        symbol_set_instance = SymbolSet(
            [
                {'code': 'AAPL', 'exchange_code': 'US'},
                {'code': 'ABT', 'exchange_code': 'US'},
                {'code': 'ACCO', 'exchange_code': 'US'},
                {'code': 'AEF', 'exchange_code': 'US'},
                {'code': 'PLKT', 'exchange_code': 'US'},
                {'code': 'BBY', 'exchange_code': 'LSE'},
                {'code': 'BGS', 'exchange_code': 'LSE'},
                {'code': 'BLV', 'exchange_code': 'LSE'},
                {'code': 'CASH', 'exchange_code': 'LSE'},
                {'code': 'CLP', 'exchange_code': 'LSE'},
                {'code': 'BB', 'exchange_code': 'TO'},
                {'code': 'ATI', 'exchange_code': 'V'},
                {'code': 'AMT', 'exchange_code': 'BE'},
                {'code': 'COK', 'exchange_code': 'HM'},
                {'code': 'BAS', 'exchange_code': 'XETRA'},
                {'code': 'ALE', 'exchange_code': 'DU'},
            ]
        )
        response = symbol_set_instance.get_real_time()

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            len(response),
            16
        )
        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_correct_code_queried(self):
        '''Ensure the correct code is queried'''
        responses.add_callback(
            responses.GET,
            re.compile(re.escape(REALTIME_BASE) + r'/.*'),
            callback=realtime_callback,
        )

        symbolset = SymbolSet([
            {'code': 'SGL', 'exchange_code': 'JSE'},
            {'code': 'CML', 'exchange_code': 'JSE'},
            {'code': 'AAPL', 'exchange_code': 'US'}
        ])
        response = symbolset.get_real_time()
        self.assertEqual(
            response[0]['code'],
            'SGL.JSE'
        )
        self.assertEqual(
            response[1]['code'],
            'CML.JSE'
        )
        self.assertEqual(
            response[2]['code'],
            'AAPL.US'
        )

    def test_init_without_list(self):
        '''Ensure a list of dicts is required'''
        with self.assertRaises(TypeError):
            symbol_set_instance = SymbolSet()

    def test_init_no_exchange(self):
        '''Error when no exchange given'''
        with self.assertRaises(TypeError):
            symbol_set_instance = SymbolSet(
                [
                    {'code': 'AAPL'},
                    {'code': 'PLKT'},
                    {'code': 'WHL'},
                ]
            )

    @responses.activate
    def test_unknown_codes(self):
        responses.add_callback(
            responses.GET,
            re.compile(re.escape(REALTIME_BASE) + r'/.*'),
            callback=realtime_callback,
        )

        symbol_set_instance = SymbolSet(
            [
                {'code': 'AAPL', 'exchange_code': 'BBL'},
                {'code': 'E4RNH', 'exchange_code': 'US'},
                {'code': 'ZBLN1', 'exchange_code': 'US'},
            ]
        )
        response = symbol_set_instance.get_real_time()

        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            len(response),
            3
        )

    @responses.activate
    def test_single_symbolset(self):
        '''Test getting a single symbol with a set'''
        responses.add(
            responses.GET,
            f'{ REALTIME_BASE }/AAPL.US',
            json=realtime_payload(),
            status=200,
        )

        symbol_set_instance = SymbolSet(
            [
                {'code': 'AAPL', 'exchange_code': 'US'},
            ]
        )
        response = symbol_set_instance.get_real_time()
        self.assertIsInstance(response, list)
        self.assertIsInstance(response[0], dict)
        self.assertEqual(
            list(response[0].keys()),
            self.REALTIME_KEYS
        )
