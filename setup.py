from pathlib import Path

from setuptools import setup

HERE = Path(__file__).resolve().parent
LONG_DESCRIPTION = (HERE / 'README.md').read_text(encoding='utf-8')

setup(
    name='eodclient',
    packages=['eodclient'],
    version='1.2.0',
    description='A Python client for the EOD Historical Data API',
    long_description=LONG_DESCRIPTION,
    long_description_content_type='text/markdown',
    author='surfer190',
    url='https://github.com/surfer190/EOD-Historical-Data-client',
    project_urls={
        'Source': 'https://github.com/surfer190/EOD-Historical-Data-client',
        'Issues': (
            'https://github.com/surfer190/'
            'EOD-Historical-Data-client/issues'
        ),
    },
    keywords=['api', 'client', 'eod'],
    classifiers=[
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3 :: Only',
    ],
    license='MIT',
    install_requires=['requests>=2,<3'],
    python_requires='>=3.6',
    extras_require={
        'test': ['pytest', 'responses'],
    },
)
