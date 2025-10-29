from setuptools import find_packages, setup

setup(
    name="cex-data-feeds",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "ccxt>=4.1.0",
    ],
    extras_require={
        "pro": ["ccxtpro>=4.1.0"],
        "test": ["pytest>=7.0.0", "pytest-asyncio>=0.21.0"],
    },
    python_requires=">=3.10",
)
