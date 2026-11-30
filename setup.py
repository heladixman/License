from setuptools import find_packages, setup

setup(
    name="license-guard",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.10",
    install_requires=[],
    entry_points={
        "console_scripts": [
            "license-guard=license_guard.__main__:main",
        ],
    },
)
