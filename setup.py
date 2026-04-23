from setuptools import setup, find_packages

setup(
    name="oracle-datagen",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "oracledb>=2.0.0",
        "faker>=24.0.0",
        "click>=8.1.0",
        "questionary>=2.0.0",
        "cryptography>=42.0.0",
    ],
    entry_points={
        "console_scripts": [
            "datagen=datagen.cli:cli",
        ],
    },
    python_requires=">=3.10",
)
