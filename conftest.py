import os

# The package reads EOD_API_KEY at import time. Tests never use the network,
# so a dummy key is enough and an explicitly supplied key is respected.
os.environ.setdefault('EOD_API_KEY', 'test-api-token')
