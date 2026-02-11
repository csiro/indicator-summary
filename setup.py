import setuptools
from setuptools import Extension
import sys

# Optional Cython support for high-performance spatial operations
USE_CYTHON = False
ext_modules = []

try:
    from Cython.Build import cythonize
    import numpy as np
    USE_CYTHON = True
    
    extensions = [
        Extension(
            "indicator_summary.spatial_cython",
            ["indicator_summary/spatial_cython.pyx"],
            include_dirs=[np.get_include()],
            extra_compile_args=["-O3"],
        ),
        Extension(
            "indicator_summary.scanline_cython",
            ["indicator_summary/scanline_cython.pyx"],
            include_dirs=[np.get_include()],
            extra_compile_args=["-O3"],
        ),
        Extension(
            "indicator_summary.clip_coverage_cython",
            ["indicator_summary/clip_coverage_cython.pyx"],
            include_dirs=[np.get_include()],
            extra_compile_args=["-O3"],
        ),
    ]
    ext_modules = cythonize(extensions, compiler_directives={'language_level': "3"})
    print("Cython extensions will be compiled for improved performance.")
except ImportError:
    print("Cython not found. Skipping compilation of performance extensions.")
    print("Install Cython for faster pixel coverage calculations: pip install cython")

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
    extras_require={
        'performance': ['cython'],
    },
    ext_modules=ext_modules,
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
