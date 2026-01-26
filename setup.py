import setuptools

setuptools.setup(
    name="indicator_summary",
    author="CSIRO",
    author_email="chris.ware@csiro.au",
    description=f"Global biodiversity indicator summary calculations",
    packages=setuptools.find_packages(
        include=[
            "indicator_summary.*",
        ]
    ),
    package_data={
        'indicator_summary': [
            'data/*',
        ]
    },
    zip_safe=False,
    install_requires=[
        "rasterio",
        "numpy",
        "pandas",
        "geopandas",
    ],
    entry_points={
        'console_scripts': [
            'indicator-summary=indicator_summary.main:cli',
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: None",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.6",
    include_package_data=True,
)
