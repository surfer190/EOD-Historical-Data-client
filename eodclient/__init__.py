'''Initialise the eod client with api token in session'''

from ._http import EOD_API_KEY, session
from .errors import EODAPIError

__all__ = ['EODAPIError']

from .symbol import *
__all__ += symbol.__all__
from .exchange import *
__all__ += exchange.__all__
