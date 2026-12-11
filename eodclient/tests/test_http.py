import json
import os
import subprocess
import sys
import unittest
from unittest import mock

import requests
import responses

import eodclient
from eodclient import _http
from eodclient.errors import (
    APIKeyMissingError,
    EODAPIError,
    SymbolNotFoundError
)
from eodclient.exchange import Exchange
from eodclient.symbol import Symbol, SymbolSet

API_TOKEN = os.environ['EOD_API_KEY']
ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
REALTIME_URL = 'https://eodhistoricaldata.com/api/real-time/AAPL.US'
EOD_URL = 'https://eodhistoricaldata.com/api/eod/AAPL.US'
EXCHANGE_URL = 'https://eodhistoricaldata.com/api/exchanges/US'


def realtime_payload(code='AAPL.US'):
    '''Minimal real-time payload'''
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


class CompatibilityTests(unittest.TestCase):
    '''Existing imports and public behaviour must keep working'''

    def test_session_and_key_are_importable(self):
        from eodclient import EOD_API_KEY, session

        self.assertEqual(EOD_API_KEY, API_TOKEN)
        self.assertIsInstance(session, requests.Session)

    def test_exception_is_requests_exception(self):
        exc = EODAPIError('boom')
        self.assertIsInstance(exc, requests.RequestException)

    def test_exception_is_available_from_package(self):
        from eodclient import EODAPIError as package_error

        self.assertIs(package_error, EODAPIError)

    def test_missing_key_error_is_api_error(self):
        exc = APIKeyMissingError()

        self.assertIsInstance(exc, EODAPIError)
        self.assertIsInstance(exc, requests.RequestException)


class APIKeyTests(unittest.TestCase):
    '''A missing API key must fail before any request is made'''

    @staticmethod
    def _import_with_key(value):
        env = os.environ.copy()
        if value is None:
            env.pop('EOD_API_KEY', None)
        else:
            env['EOD_API_KEY'] = value

        return subprocess.run(
            [sys.executable, '-c', 'import eodclient'],
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    def test_missing_key_raises_at_import(self):
        result = self._import_with_key(None)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APIKeyMissingError', result.stderr)

    def test_empty_key_raises_at_import(self):
        result = self._import_with_key('')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APIKeyMissingError', result.stderr)

    def test_whitespace_key_raises_at_import(self):
        result = self._import_with_key('   ')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APIKeyMissingError', result.stderr)

    def test_valid_key_imports(self):
        result = self._import_with_key('test-api-token')
        self.assertEqual(result.returncode, 0, result.stderr)

    @mock.patch.object(_http.session, 'get')
    def test_missing_token_does_not_call(self, get):
        with mock.patch.dict(_http.session.params, {}, clear=True):
            with self.assertRaises(APIKeyMissingError):
                _http.get_json('https://example.com/api')

        get.assert_not_called()

    @mock.patch.object(_http.session, 'get')
    def test_empty_token_does_not_call(self, get):
        with mock.patch.dict(
            _http.session.params,
            {'api_token': ''},
            clear=True
        ):
            with self.assertRaises(APIKeyMissingError):
                _http.get_json('https://example.com/api')

        get.assert_not_called()

    @responses.activate
    def test_public_method_does_not_call_without_token(self):
        with mock.patch.dict(_http.session.params, {}, clear=True):
            with self.assertRaises(APIKeyMissingError):
                Symbol('AAPL', 'US').get_real_time()

        self.assertEqual(len(responses.calls), 0)


class EODAPIErrorTests(unittest.TestCase):
    '''Tests for the exception attributes and redaction'''

    def test_str_contains_status_and_redacted_url(self):
        exc = EODAPIError(
            'request failed',
            status_code=401,
            url=f'{ REALTIME_URL }?fmt=json&api_token={ API_TOKEN }',
            content_type='application/json',
        )

        self.assertIn('401', str(exc))
        self.assertIn(REALTIME_URL, str(exc))
        self.assertNotIn(API_TOKEN, str(exc))
        self.assertIn('api_token=REDACTED', exc.url)
        self.assertNotIn(API_TOKEN, exc.url)

    def test_body_is_redacted(self):
        exc = EODAPIError(
            'request failed',
            status_code=502,
            url=f'{ REALTIME_URL }?api_token={ API_TOKEN }',
            body=f'<html>token={ API_TOKEN }</html>',
        )

        self.assertNotIn(API_TOKEN, exc.body)
        self.assertIn('REDACTED', exc.body)
        self.assertNotIn(API_TOKEN, str(exc))

    def test_query_parameter_is_redacted_without_known_token(self):
        exc = EODAPIError(
            'request failed',
            url='https://example.com/api?api_token=a-secret&fmt=json',
        )

        self.assertEqual(
            exc.url,
            'https://example.com/api?api_token=REDACTED&fmt=json'
        )

    def test_json_body_parameter_is_redacted_without_known_token(self):
        exc = EODAPIError(
            'request failed',
            body='{"api_token": "a-secret", "fmt": "json"}',
        )

        self.assertEqual(
            exc.body,
            '{"api_token": "REDACTED", "fmt": "json"}'
        )

    def test_body_preview_is_capped(self):
        exc = EODAPIError('request failed', body='x' * 1000)

        self.assertEqual(len(exc.body), 500)


class HTTPErrorTests(unittest.TestCase):
    '''Transport, HTTP and decoding failures become EODAPIError'''

    @responses.activate
    def test_valid_single_real_time_dict(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json=realtime_payload(),
            status=200,
        )

        response = Symbol('AAPL', 'US').get_real_time()

        self.assertEqual(response['code'], 'AAPL.US')

    @responses.activate
    def test_valid_symbol_set_list(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json=[realtime_payload(), realtime_payload('MSFT.US')],
            status=200,
        )

        response = SymbolSet([
            {'code': 'AAPL', 'exchange_code': 'US'},
            {'code': 'MSFT', 'exchange_code': 'US'},
        ]).get_real_time()

        self.assertEqual(len(response), 2)
        self.assertEqual(response[1]['code'], 'MSFT.US')

    @responses.activate
    def test_valid_symbol_set_single_dict(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json=realtime_payload(),
            status=200,
        )

        response = SymbolSet([
            {'code': 'AAPL', 'exchange_code': 'US'},
        ]).get_real_time()

        self.assertIsInstance(response, list)
        self.assertEqual(response[0]['code'], 'AAPL.US')

    @responses.activate
    @mock.patch(
        'eodclient.exchange.get_exchange_codes',
        return_value=[{'code': 'US', 'name': 'USA Stocks'}]
    )
    def test_valid_exchange_symbols(self, get_exchange_codes):
        responses.add(
            responses.GET,
            EXCHANGE_URL,
            json=[{'Code': 'AAPL', 'Name': 'Apple Inc'}],
            status=200,
        )

        response = Exchange('US').get_symbols()

        self.assertEqual(response[0]['Code'], 'AAPL')

    @responses.activate
    def test_valid_end_of_day(self):
        responses.add(
            responses.GET,
            EOD_URL,
            json=[{'date': '2018-08-20', 'close': 215.0}],
            status=200,
        )

        response = Symbol('AAPL', 'US').get_end_of_day()

        self.assertEqual(response[0]['date'], '2018-08-20')

    @responses.activate
    def test_401_json_error_body(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json={'error': 'Invalid API key'},
            status=401,
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertEqual(exc.status_code, 401)
        self.assertIn('application/json', exc.content_type)
        self.assertIn('Invalid API key', exc.body)
        self.assertIn(REALTIME_URL, exc.url)
        self.assertIn('401', str(exc))

    @responses.activate
    def test_502_html_error_page(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body='<html><body>Bad gateway</body></html>',
            status=502,
            content_type='text/html',
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertEqual(exc.status_code, 502)
        self.assertTrue(exc.content_type.startswith('text/html'))
        self.assertIn('Bad gateway', exc.body)

    @responses.activate
    def test_200_response_with_html(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body='<html><body>Proxy error</body></html>',
            status=200,
            content_type='text/html',
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertEqual(exc.status_code, 200)
        self.assertTrue(exc.content_type.startswith('text/html'))
        self.assertIn('Proxy error', exc.body)
        self.assertIsInstance(exc.__cause__, ValueError)

    @responses.activate
    def test_200_response_with_empty_body(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body='',
            status=200,
            content_type='application/json',
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertEqual(exc.status_code, 200)
        self.assertIsInstance(exc.__cause__, ValueError)
        self.assertIsInstance(exc, requests.RequestException)

    @responses.activate
    def test_200_response_with_error_key(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json={'error': 'Symbol not found'},
            status=200,
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertEqual(exc.status_code, 200)
        self.assertIn('Symbol not found', str(exc))
        self.assertIn('Symbol not found', exc.body)

    @responses.activate
    def test_connection_refused(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body=requests.exceptions.ConnectionError('Connection refused'),
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertIsInstance(
            exc.__cause__,
            requests.exceptions.ConnectionError
        )
        self.assertIsNone(exc.status_code)
        self.assertIn('GET', str(exc))
        self.assertIn('Connection refused', str(exc))
        self.assertTrue(exc.url.startswith(REALTIME_URL))
        self.assertNotIn(API_TOKEN, exc.url)

    @responses.activate
    def test_request_timeout(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body=requests.exceptions.Timeout('Request timed out'),
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertIsInstance(exc.__cause__, requests.exceptions.Timeout)
        self.assertIsNone(exc.status_code)
        self.assertIn('Request timed out', str(exc))

    @responses.activate
    def test_404_end_of_day_raises_symbol_not_found(self):
        responses.add(
            responses.GET,
            EOD_URL,
            body='Not Found',
            status=404,
            content_type='text/html',
        )

        with self.assertRaises(SymbolNotFoundError) as context:
            Symbol('AAPL', 'US').get_end_of_day()

        cause = context.exception.__cause__
        self.assertIsInstance(cause, EODAPIError)
        self.assertEqual(cause.status_code, 404)
        self.assertIsInstance(cause, requests.RequestException)

    @responses.activate
    def test_error_can_be_caught_as_requests_exception(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json={'error': 'Invalid API key'},
            status=401,
        )

        with self.assertRaises(requests.RequestException):
            Symbol('AAPL', 'US').get_real_time()

    @responses.activate
    def test_retry_after_is_captured(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            json={'error': 'Rate limit reached'},
            status=429,
            headers={'Retry-After': '120'},
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertEqual(exc.status_code, 429)
        self.assertEqual(exc.retry_after, '120')
        self.assertIn('retry_after=120', str(exc))

    @responses.activate
    def test_token_redacted_from_response_error(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body=f'<html>api_token={ API_TOKEN }</html>',
            status=502,
            content_type='text/html',
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertNotIn(API_TOKEN, str(exc))
        self.assertNotIn(API_TOKEN, exc.url)
        self.assertNotIn(API_TOKEN, exc.body)
        self.assertIn('api_token=REDACTED', exc.url)
        self.assertIn('REDACTED', exc.body)

    @responses.activate
    def test_token_redacted_from_transport_error(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body=requests.exceptions.ConnectionError(
                f'Connection refused for { REALTIME_URL }'
                f'?api_token={ API_TOKEN }'
            ),
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        exc = context.exception
        self.assertNotIn(API_TOKEN, str(exc))
        self.assertNotIn(API_TOKEN, exc.url)

    @responses.activate
    def test_invalid_real_time_payload_shape(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body=json.dumps([realtime_payload()]),
            status=200,
            content_type='application/json',
        )

        with self.assertRaises(EODAPIError) as context:
            Symbol('AAPL', 'US').get_real_time()

        self.assertEqual(context.exception.status_code, 200)

    @responses.activate
    def test_invalid_symbol_set_payload_shape(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body=json.dumps('not a list or dict'),
            status=200,
            content_type='application/json',
        )

        with self.assertRaises(EODAPIError) as context:
            SymbolSet([
                {'code': 'AAPL', 'exchange_code': 'US'},
            ]).get_real_time()

        self.assertEqual(context.exception.status_code, 200)

    @responses.activate
    def test_no_raw_json_decode_error(self):
        responses.add(
            responses.GET,
            REALTIME_URL,
            body='not json',
            status=200,
            content_type='text/plain',
        )

        try:
            Symbol('AAPL', 'US').get_real_time()
        except EODAPIError:
            pass
        except ValueError:
            self.fail('a raw JSON decode error escaped get_real_time')


class TimeoutTests(unittest.TestCase):
    '''The default timeout is ten seconds and EOD_TIMEOUT overrides it'''

    def setUp(self):
        self.url = 'https://example.com/api'
        self.response = mock.Mock()
        self.response.status_code = 200
        self.response.url = self.url
        self.response.headers = {}
        self.response.json.return_value = {}

    @mock.patch.object(_http.session, 'get')
    def test_default_timeout(self, get):
        get.return_value = self.response

        _http.get_json(self.url)

        get.assert_called_once_with(
            self.url,
            params=None,
            timeout=10.0
        )

    @mock.patch.object(_http.session, 'get')
    def test_timeout_from_environment(self, get):
        get.return_value = self.response

        with mock.patch.dict(os.environ, {'EOD_TIMEOUT': '3.5'}):
            _http.get_json(self.url, params={'fmt': 'json'})

        get.assert_called_once_with(
            self.url,
            params={'fmt': 'json'},
            timeout=3.5
        )

    @mock.patch.object(_http.session, 'get')
    def test_invalid_timeout_falls_back_to_default(self, get):
        get.return_value = self.response

        with mock.patch.dict(os.environ, {'EOD_TIMEOUT': 'soon'}):
            _http.get_json(self.url)

        get.assert_called_once_with(
            self.url,
            params=None,
            timeout=10.0
        )

    def test_api_key_is_exported(self):
        self.assertEqual(eodclient.EOD_API_KEY, API_TOKEN)
