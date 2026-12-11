# Raw Data Validation Fixture

This directory contains one small public MAST retrieval used to validate the
Kepler FITS retrieval and parsing path. It is not an evaluation case and must
not be used as a hidden-truth benchmark without an explicit case protocol.

- **Target:** KIC 11904151 (Kepler-10)
- **Product:** `kplr011904151-2009131105131_llc.fits` (Kepler long cadence)
- **MAST query name:** `kplr011904151`
- **MAST product URI:** `mast:KEPLER/url/missions/kepler/lightcurves/0119/011904151/kplr011904151-2009131105131_llc.fits`
- **Retrieved:** 2026-12-11
- **SHA-256:** `d14d76faf0bb4a245c1a728c5fbe3831c084570c0fed253b46d1b9b28837a337`
- **Parser check:** 476 table rows; 469 finite time/PDCSAP flux pairs; 439
  finite pairs have zero SAP quality flags.

Source references:

- [MAST Kepler public light curves](https://stdatu.stsci.edu/kepler/publiclightcurves.html)
- [MAST Astroquery Kepler retrieval example](https://spacetelescope.github.io/mast_notebooks/notebooks/Kepler/plotting_lightcurves/plotting_lightcurves.html)
- [NASA Exoplanet Archive Kepler-10 records](https://exoplanetarchive.ipac.caltech.edu/overview/KIC%2011904151)
