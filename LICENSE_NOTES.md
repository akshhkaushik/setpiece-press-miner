# License notes — pending owner decision

Code license: **not selected**. Recommendation: MIT for original project code,
subject to owner confirmation. No LICENSE is issued in Stage 1.

Data: StatsBomb Public Data User Agreement, last updated 8 September 2023,
at the pinned repository commit. This is not an MIT/CC0 data license.
See the clause quotations and source URLs in `docs/DATA_SOURCES.md`.

The README requests source credit and the StatsBomb logo for published research,
analysis or insights. The PDF additionally restricts data redistribution and
commercial exploitation of data or derived analysis, and asks users to register
their interest. Clause 1.2.4 also restricts defamatory or damaging material.
Local research is the present scope. Nothing is uploaded or
published. Revisit these conditions before portfolio publication or club use;
attribution alone does not resolve all the PDF restrictions.

Dependency licenses are separate: pandas (BSD-3-Clause), NumPy (BSD-3-Clause),
pytest (MIT), pytest-cov (MIT), ruff (MIT), setuptools (MIT). Installed package
metadata is retained in the local environment. Future libraries and StatsBomb
logo assets will be reviewed when introduced.

Stage 2 adds Matplotlib 3.10.1 (PSF-based Matplotlib license) for manual pitch
geometry drawing; its installed distribution includes its license. Dependencies
and transitive versions are pinned in requirements.lock and captured in provenance.
No mplsoccer, logo asset, tracking feed or additional match data is introduced.

Stages 3–4 add scikit-learn 1.7.2, SciPy 1.16.3, joblib 1.5.2 and threadpoolctl
3.6.0, all under BSD-style open-source licenses included with their installed
distributions. Exact versions are locked. The original StatsBomb logo asset is
read from the pinned local source archive and checked against its Git blob hash;
it is an attribution asset, not project-owned code or newly generated artwork.
Attribution does not remove the data agreement's other restrictions.
