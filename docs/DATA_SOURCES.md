# Data sources, terms and coverage

## Source and permitted local scope

Primary source: [StatsBomb Open Data](https://github.com/statsbomb/open-data).
The URL redirects to `hudl/open-data`; the pinned objects use commit
`4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`.
No scraping or paid/login-only API is used. Public GitHub JSON and a pinned
repository archive are downloaded. Job adverts are manually reviewed through
web retrieval for documentation, never collected as an analysis dataset.

Pinned [README](https://github.com/statsbomb/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/README.md)
asks: “please state the data source as StatsBomb and use our logo”.
The logo link is [StatsBomb Media Pack](https://statsbomb.com/media-pack/).
No publication is authorized and no logo has been downloaded yet.

Pinned [LICENSE.pdf](https://github.com/statsbomb/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/LICENSE.pdf)
is the StatsBomb Public Data User Agreement, last updated 8 September 2023.
All five pages were text-extracted and reviewed; page 1 was also rendered and
visually inspected. Relevant exact extracts:

* 1.1: “to be used for analysis, research and to facilitate the shared ideas &
  understanding of the data”.
* 1.2.1 (the User may not): “edit, distort, distribute, reproduce, sell or in any
  way provide the data to any external or third party”.
* 1.2.2 (the User may not): “commercially exploit the data or any analysis derived
  from the use of the Service”.
* 1.4: “The User is required to accredit any publication of analysis formed from
  StatsBomb Data with the StatsBomb brand logo.”
* 2.2: “StatsBomb asks that all Users provide details of their personal
  information (name and email address only) before they access the Service”.

Clause 1.2.4 also restricts defamatory or damaging published material. The
service is provided as-is without completeness/accuracy warranties, and access
can be suspended. These are additional conditions beyond attribution.

The PDF is stricter than the initial README summary. Clause 7 also reserves
ownership and restricts modification, transfer and distribution absent permission.
The research permission and modification wording merit careful review before
sharing derived datasets or using the tool commercially. No personal details
were submitted. Local research proceeds under the stated research purpose;
no promise is made about permission for future commercial or public uses.
This documents source wording and project scope, rather than providing legal advice.

## Live layout verification

The downloaded recursive Git tree is not truncated. It lists competition catalog,
match catalogs, events, lineups and selected 360 JSON files in the paths requested.
The importer verifies retained bytes against pinned Git blob IDs and sizes.
The coverage script reads the downloaded competition and match catalogs and
validates all match event payloads. No counts below are estimates from memory.

The field-coverage table checks observed `type`, `play_pattern`, `pass.type`,
locations/end locations, pass height/body part, `under_pressure`, `counterpress`,
possession IDs/teams, related events, shot freeze frames and pressure durations.
Pressure duration is top-level `duration`, not a nested `pressure.duration`.
360 file presence is measured from the pinned downloaded tree, not inferred
from the competition catalog's advertised availability or from event shot frames.

## Reproduction and interpretation

Run `make data` after obtaining the explicitly announced pinned archive and
inventory. See `scripts/import_archive.py` and `scripts/coverage_report.py`.
CSV tables and provenance are local/ignored; this document embeds the generated
Markdown coverage for code review. `make data` never silently initiates downloads.
These are descriptive counts over available open data. Confidence intervals
are `NaN`, reason `NOT_APPLICABLE_DESCRIPTIVE_CENSUS`; no pattern is being inferred.
Coverage gaps and low match volume remain explicit. All future tactical patterns
must report repeats and intervals; clustering will be described as a hypothesis.

## Stage 1 recommendation — adopted as the Stage 2 default

Recommend **La Liga 2015/2016, Barcelona**, competition_id **11**, season_id
**27**, team_id **217**. The downloaded catalog contains 380 matches; Barcelona
has 38, including 221 corners and 4,659 pressures. This is a historical worked
example, not current opposition intelligence. There are no 360 files for this
season, so off-ball features will remain missing where snapshots are insufficient.
Scope provenance: `32fcf5f6-75b8-446d-9df9-8f6840110e48`.

Alternatives: FA Women's Super League 2023/2024 (37/281), Chelsea FCW (971),
22 matches, 157 corners, 3,814 pressures, in a 132-match catalog, no 360 files;
provenance `6660caeb-942e-4187-afea-16e0abad48fe`. Bayer Leverkusen 2023/2024
(9/281), team 904, 34 matches, 236 corners and 4,786 pressures, with 34 360
files; provenance `b25ed062-05a4-4782-925b-ff78a61a4497`. The latter catalog
contains only Leverkusen fixtures, so a competition average would be conditional
on those games and must not be presented as an unbiased league baseline.

These are exact coverage counts. Volume supports exploration, not a promise of
stable routines. The owner instructed “begin stage 2”; this recommendation is used as the Stage 2 default.
All rows resolve match IDs, source/code commits and retrieval timestamps through
the provenance table and companion team/match coverage CSVs.

<!-- GENERATED_COVERAGE -->

# Downloaded data coverage

Source: StatsBomb Open Data. Exact descriptive counts; no tactical inference or sampling intervals. A complete open-data census is not full league coverage.

Data commit: `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`. Retrieved (UTC): 2026-11-28T08:19:48.913851+00:00.
Code commit: `cae1ca711a943f4ce2b556d7404459f32dc20bb6`; dirty: False; source digest: `66f39ea9752bcb560eef5a50e99b0fa2c61961a3f96932def9a5f24c44759efa`.

24 competitions; 80 competition/seasons; 3961 unique matches; 426 have a 360 file.
360 counts mean file presence in the downloaded pinned Git tree; frame contents were not extracted or validated. Event data for every listed match was validated.
Additionally, 274 event files lack match-catalog entries. They are validated and counted separately in unlinked_event_coverage.csv with NaN competition/season and MATCH_NOT_IN_CATALOG, never guessed into a league. Total event files validated: 4235.

Free kicks = explicitly typed free-kick passes + direct free-kick shots. Counts do not count every event in a From Free Kick possession as a restart.

| Competition (ID) | Season (ID) | Matches | 360 files | Corners | FK passes | Direct FK shots | Throw-ins | Goal kicks | Pressures | Provenance |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Premier League (2) | 2015/2016 (27) | 380 | 0 | 4107 | 9150 | 401 | 17559 | 6341 | 115402 | eed87bd2-ed2c-44b7-8fad-7eb9b7318e9e |
| Premier League (2) | 2003/2004 (44) | 38 | 0 | 406 | 1258 | 83 | 1891 | 670 | 11451 | 3aec55f9-b001-4916-a9a3-1886ca67f1e8 |
| Ligue 1 (7) | 2015/2016 (27) | 377 | 0 | 3588 | 11159 | 460 | 18346 | 6098 | 130733 | 5abc874c-c99d-4e96-83fb-d4d4bcba1a8d |
| Ligue 1 (7) | 2021/2022 (108) | 26 | 26 | 223 | 635 | 31 | 758 | 397 | 8094 | 5e660176-99da-4bac-9c16-2e59200962b2 |
| Ligue 1 (7) | 2022/2023 (235) | 32 | 32 | 288 | 756 | 38 | 756 | 411 | 10614 | 4984fd24-10ec-49d8-a047-ec28ae5097e9 |
| 1. Bundesliga (9) | 2015/2016 (27) | 34 | 0 | 355 | 1149 | 52 | 1736 | 482 | 12386 | 689a1774-3d26-4c45-9a6c-5bef62581437 |
| 1. Bundesliga (9) | 2023/2024 (281) | 34 | 34 | 348 | 730 | 26 | 1079 | 476 | 11419 | b25ed062-05a4-4782-925b-ff78a61a4497 |
| La Liga (11) | 2017/2018 (1) | 36 | 0 | 351 | 1006 | 73 | 1217 | 518 | 11803 | 626b38ad-f7ee-4d2a-a26e-cefbc57b551e |
| La Liga (11) | 2016/2017 (2) | 34 | 0 | 325 | 1022 | 67 | 1183 | 510 | 11293 | 64b91470-5a52-46ac-aa42-ffcbe0b414a4 |
| La Liga (11) | 2018/2019 (4) | 34 | 0 | 331 | 926 | 65 | 1066 | 481 | 11500 | 48e4deb9-e69f-4dcf-aab7-ae865cbc2ceb |
| La Liga (11) | 2009/2010 (21) | 35 | 0 | 357 | 1255 | 63 | 1492 | 534 | 11343 | 37bf33a3-dbaa-49e8-8e61-51cf1c0988e7 |
| La Liga (11) | 2010/2011 (22) | 33 | 0 | 346 | 993 | 41 | 1302 | 478 | 10755 | 80b336ef-4dc9-4c4f-a52f-e7a3a5d639b4 |
| La Liga (11) | 2011/2012 (23) | 37 | 0 | 370 | 1161 | 67 | 1516 | 497 | 12426 | 388c8b77-f694-4b91-9f58-215c40707b3f |
| La Liga (11) | 2012/2013 (24) | 32 | 0 | 284 | 912 | 58 | 1284 | 430 | 10606 | 0025b561-5e29-4f7a-a993-582100ef5bf4 |
| La Liga (11) | 2013/2014 (25) | 31 | 0 | 355 | 890 | 49 | 1231 | 510 | 10119 | a3f720aa-e284-4fae-96a8-0eced24705c2 |
| La Liga (11) | 2014/2015 (26) | 38 | 0 | 373 | 1072 | 58 | 1398 | 599 | 12229 | eb40cde8-3ea6-4756-8c0d-fb3a90756715 |
| La Liga (11) | 2015/2016 (27) | 380 | 0 | 3841 | 11653 | 409 | 17597 | 6141 | 114081 | 32fcf5f6-75b8-446d-9df9-8f6840110e48 |
| La Liga (11) | 2004/2005 (37) | 7 | 0 | 85 | 267 | 18 | 315 | 133 | 1315 | d69fa216-a747-418f-9a44-e3f0cb20f390 |
| La Liga (11) | 2005/2006 (38) | 17 | 0 | 148 | 707 | 43 | 782 | 270 | 5050 | b797e9b0-8fd8-4cd8-b5f2-1cbfe7eed651 |
| La Liga (11) | 2006/2007 (39) | 26 | 0 | 219 | 942 | 69 | 1038 | 450 | 7925 | 11e98a67-2a23-4a87-8849-7ec5b324f6f1 |
| La Liga (11) | 2007/2008 (40) | 27 | 0 | 259 | 878 | 67 | 1069 | 435 | 7882 | 4f71e998-f37e-4d5e-a112-32dc2ac44875 |
| La Liga (11) | 2008/2009 (41) | 31 | 0 | 294 | 1063 | 61 | 1322 | 510 | 9268 | 9fac90b3-d4c1-4a3e-ac06-14f3d5960596 |
| La Liga (11) | 2019/2020 (42) | 33 | 0 | 283 | 899 | 60 | 1028 | 444 | 10667 | 7cb55fe2-7438-4b46-b9b6-68bc269a3c91 |
| La Liga (11) | 2020/2021 (90) | 35 | 35 | 329 | 892 | 54 | 1052 | 474 | 10832 | 2250affb-70d7-4ec0-80e7-86090bae8074 |
| La Liga (11) | 1973/1974 (278) | 1 | 0 | 9 | 56 | 0 | 41 | 20 | 256 | faed7e7b-2d6c-4a88-b344-0e071de039f3 |
| Serie A (12) | 2015/2016 (27) | 380 | 0 | 3939 | 12706 | 479 | 16758 | 6701 | 130888 | 91338cbf-fdf8-461a-a8c0-f6ceeaa86d0e |
| Serie A (12) | 1986/1987 (86) | 1 | 0 | 21 | 55 | 3 | 29 | 21 | 274 | 4717de24-b7f5-40bb-b66d-1d0738c9d1a5 |
| Champions League (16) | 2017/2018 (1) | 1 | 0 | 14 | 32 | 0 | 35 | 11 | 226 | 1227b386-5614-4505-820c-aabba8c28813 |
| Champions League (16) | 2016/2017 (2) | 1 | 0 | 2 | 43 | 2 | 33 | 12 | 194 | 14796e5e-2879-4fba-809b-fe3115bbc054 |
| Champions League (16) | 2018/2019 (4) | 1 | 0 | 17 | 14 | 1 | 54 | 19 | 314 | d5c442eb-8fe9-45cc-b604-ec1fc05db7fe |
| Champions League (16) | 2009/2010 (21) | 1 | 0 | 8 | 23 | 6 | 36 | 19 | 356 | e5353e2d-63b2-493e-8c29-9400af94bad0 |
| Champions League (16) | 2010/2011 (22) | 1 | 0 | 6 | 28 | 0 | 36 | 18 | 389 | ab1163f6-a9ae-4bc3-807c-d699a6dc635b |
| Champions League (16) | 2011/2012 (23) | 1 | 0 | 21 | 38 | 3 | 42 | 29 | 373 | af4ac65d-4f74-4aa3-ac9f-45cae8592c8c |
| Champions League (16) | 2012/2013 (24) | 1 | 0 | 14 | 23 | 0 | 40 | 13 | 282 | 30f71fb9-a1d5-4268-9449-dde44c7ff836 |
| Champions League (16) | 2013/2014 (25) | 1 | 0 | 18 | 45 | 4 | 57 | 25 | 282 | 11f7aa46-31e6-4a00-a8d8-667c4c2390d3 |
| Champions League (16) | 2014/2015 (26) | 1 | 0 | 14 | 37 | 1 | 28 | 25 | 266 | f33074b6-76bd-4528-8541-8b6bb7596138 |
| Champions League (16) | 2015/2016 (27) | 1 | 0 | 13 | 33 | 2 | 55 | 23 | 300 | dfec247a-4de5-4c94-a12a-e34bb4eedde5 |
| Champions League (16) | 2004/2005 (37) | 1 | 0 | 14 | 51 | 1 | 66 | 25 | 411 | 4b98050a-f0cd-45fa-8d47-0f6c453081dd |
| Champions League (16) | 2006/2007 (39) | 1 | 0 | 10 | 42 | 2 | 45 | 21 | 253 | 205ec013-d736-42cf-ac8f-ed0f661732e0 |
| Champions League (16) | 2008/2009 (41) | 1 | 0 | 11 | 18 | 4 | 58 | 18 | 231 | 292544bf-b5fa-4cbc-aa46-83fa682df1bb |
| Champions League (16) | 2003/2004 (44) | 1 | 0 | 8 | 44 | 0 | 65 | 15 | 243 | bcd0685a-e7e5-4ded-b9e1-fa4a231f92de |
| Champions League (16) | 1971/1972 (71) | 1 | 0 | 12 | 52 | 5 | 36 | 19 | 205 | efa781a4-ce6d-4675-bd7f-3f815f9d8f23 |
| Champions League (16) | 1999/2000 (76) | 1 | 0 | 6 | 32 | 0 | 36 | 20 | 193 | 85de1d47-1e76-422b-ada9-0245328ccc67 |
| Champions League (16) | 1970/1971 (276) | 1 | 0 | 11 | 34 | 1 | 39 | 27 | 276 | 7f01334d-08aa-4b7a-b935-ec96c0ee5d67 |
| Champions League (16) | 1972/1973 (277) | 1 | 0 | 8 | 54 | 1 | 46 | 27 | 254 | 74438c2d-dada-43b8-a193-f1dbf7d93423 |
| UEFA Europa League (35) | 1988/1989 (75) | 3 | 0 | 35 | 149 | 3 | 126 | 71 | 852 | 27c1204a-04fa-4f51-ba9b-b61a617549df |
| FA Women's Super League (37) | 2018/2019 (4) | 107 | 0 | 975 | 2255 | 96 | 6501 | 1910 | 33996 | 2dbfbb79-1fc5-4d4f-86cb-20dd5a245c9d |
| FA Women's Super League (37) | 2019/2020 (42) | 87 | 0 | 839 | 1888 | 70 | 5110 | 1595 | 29640 | 1eced923-f071-4791-9886-3eba38c1befd |
| FA Women's Super League (37) | 2020/2021 (90) | 131 | 0 | 1244 | 2686 | 94 | 7361 | 2300 | 42287 | 81e953ef-cdb3-41f6-a5a2-a8c8f6f1d8f6 |
| FA Women's Super League (37) | 2023/2024 (281) | 132 | 0 | 1307 | 2714 | 64 | 6272 | 1945 | 51705 | 6660caeb-942e-4187-afea-16e0abad48fe |
| FIFA World Cup (43) | 2018 (3) | 64 | 0 | 579 | 1221 | 82 | 2204 | 701 | 23461 | d85994cd-73c2-4a75-889a-78fda23d3382 |
| FIFA World Cup (43) | 1974 (51) | 6 | 0 | 60 | 274 | 16 | 180 | 117 | 1572 | 44fe9ecc-28bc-4599-99bc-43523b4771d5 |
| FIFA World Cup (43) | 1986 (54) | 3 | 0 | 35 | 126 | 13 | 119 | 54 | 637 | 76955b86-a0b2-4ec3-b7eb-4463a45dfd62 |
| FIFA World Cup (43) | 1990 (55) | 1 | 0 | 15 | 52 | 3 | 26 | 17 | 308 | 86e98a5e-b2f0-439f-8736-e400a716a463 |
| FIFA World Cup (43) | 2022 (106) | 64 | 64 | 569 | 1768 | 46 | 2617 | 1002 | 16554 | fc6fe0a6-549b-495a-aa24-9ff88ba069c1 |
| FIFA World Cup (43) | 1958 (269) | 2 | 0 | 34 | 51 | 6 | 87 | 36 | 754 | b488dd92-8e01-468e-9195-f38010334596 |
| FIFA World Cup (43) | 1962 (270) | 1 | 0 | 9 | 26 | 4 | 37 | 32 | 358 | 17676516-42b7-4be7-8d61-54837c5ab7e8 |
| FIFA World Cup (43) | 1970 (272) | 6 | 0 | 62 | 198 | 32 | 167 | 145 | 1569 | 4db8e0e8-7eb3-40e5-83ca-091cfc8a3e44 |
| Major League Soccer (44) | 2023 (107) | 6 | 6 | 57 | 158 | 11 | 181 | 84 | 1934 | aa43bc48-7efc-4210-9e0e-fe015a908a05 |
| NWSL (49) | 2018 (3) | 36 | 0 | 318 | 651 | 25 | 1765 | 514 | 11180 | e0deed5f-751c-4e75-b401-c2b04a3143f8 |
| NWSL (49) | 2023 (107) | 137 | 0 | 1360 | 3187 | 69 | 6925 | 2177 | 50360 | eaeb9d90-a84a-4c49-b473-4943f165ec03 |
| UEFA Women's Euro (53) | 2022 (106) | 31 | 31 | 327 | 636 | 10 | 1491 | 526 | 9364 | 6dc4f415-88b8-449f-a856-1dab9b68f1f0 |
| UEFA Women's Euro (53) | 2025 (315) | 31 | 31 | 305 | 719 | 11 | 1533 | 569 | 11775 | cbcaee78-fbe7-444d-86f3-f92c4c0e8713 |
| UEFA Euro (55) | 2020 (43) | 51 | 51 | 461 | 1307 | 41 | 1948 | 768 | 15958 | 6d0bf9c7-a43d-4a47-baa8-0e937be68b4c |
| UEFA Euro (55) | 2024 (282) | 51 | 51 | 508 | 1230 | 43 | 1683 | 799 | 14534 | 7dab8823-f8f9-488e-9821-dbc0b0f566b3 |
| Women's World Cup (72) | 2019 (30) | 52 | 0 | 475 | 1190 | 36 | 2805 | 913 | 16510 | 07694283-6d14-479e-9134-8a2c45f0567b |
| Women's World Cup (72) | 2023 (107) | 64 | 64 | 602 | 1392 | 41 | 3696 | 1143 | 24443 | f5249c7f-7409-4111-b36e-a75e42b8ec1a |
| Liga Profesional (81) | 1997/1998 (48) | 1 | 0 | 11 | 41 | 0 | 49 | 24 | 338 | 423175a2-e156-4ed8-bf4d-b1ff0d799320 |
| Liga Profesional (81) | 1981 (275) | 1 | 0 | 8 | 61 | 8 | 25 | 11 | 351 | c3126247-eab2-4647-9c45-c670aea805ca |
| Copa del Rey (87) | 1983/1984 (84) | 1 | 0 | 13 | 55 | 0 | 39 | 13 | 184 | b0b549e5-d234-4b51-9b8a-bc9110ffedba |
| Copa del Rey (87) | 1982/1983 (268) | 1 | 0 | 7 | 49 | 5 | 19 | 23 | 245 | 52467f70-6fdf-48fd-a0f7-2c206c1e5fbe |
| Copa del Rey (87) | 1977/1978 (279) | 1 | 0 | 3 | 53 | 3 | 41 | 17 | 279 | 20596498-a3a5-4b9f-90a3-0856f82d2e16 |
| North American League (116) | 1977 (68) | 1 | 0 | 17 | 23 | 2 | 35 | 33 | 310 | 18e61dd1-d811-4c95-9709-fa90f730de97 |
| Serie A Women (131) | 2023/2024 (281) | 130 | 0 | 1273 | 3256 | 127 | 6363 | 2173 | 43352 | cf2fda25-026c-41af-aa60-0ab68df1b9ca |
| Frauen Bundesliga (135) | 2023/2024 (281) | 132 | 0 | 1241 | 3206 | 109 | 7836 | 2209 | 48722 | 80d9a6c8-ca62-4f07-9c30-23c4b258cfe3 |
| Liga F (182) | 2023/2024 (281) | 240 | 0 | 2151 | 5371 | 173 | 12400 | 4238 | 86729 | 536ca438-51cb-481d-8cc3-79c65cb720fc |
| Copa America (223) | 2024 (282) | 32 | 0 | 271 | 892 | 32 | 1261 | 504 | 9151 | b7fd7213-d649-4075-8d6b-4e18822a9f85 |
| Indian Super league (1238) | 2021/2022 (108) | 115 | 0 | 1117 | 3287 | 169 | 5655 | 2138 | 31016 | 4533cd74-910c-40dd-a5f9-8873e0c797d5 |
| African Cup of Nations (1267) | 2023 (107) | 52 | 1 | 460 | 1612 | 75 | 2140 | 838 | 14930 | 7e334fbd-bf44-4c88-97f4-c3036daa58b3 |
| FIFA U20 World Cup (1470) | 1979 (274) | 1 | 0 | 10 | 43 | 2 | 42 | 16 | 262 | e2df7d25-7759-4487-8100-ee8de3d7d5b9 |

Negative durations are invalid measurements: raw values are retained, loaders return NaN + INVALID_NEGATIVE_DURATION, and annotation_anomalies.csv lists event IDs.

## Candidate datasets by team volume

Candidates below have recorded pressure events. Selection needs user approval. A high match count alone says nothing about routine stability.

| Team | Competition / season IDs | Matches | Corners | Pressures | Provenance |
|---|---|---:|---:|---:|---|
| Liverpool | 2 / 27 | 38 | 266 | 6540 | eed87bd2-ed2c-44b7-8fad-7eb9b7318e9e |
| Manchester City | 2 / 27 | 38 | 257 | 5403 | eed87bd2-ed2c-44b7-8fad-7eb9b7318e9e |
| Real Madrid | 11 / 27 | 38 | 257 | 5016 | 32fcf5f6-75b8-446d-9df9-8f6840110e48 |
| Tottenham Hotspur | 2 / 27 | 38 | 254 | 6021 | eed87bd2-ed2c-44b7-8fad-7eb9b7318e9e |
| Sevilla | 11 / 27 | 38 | 252 | 5307 | 32fcf5f6-75b8-446d-9df9-8f6840110e48 |
| Inter Milan | 12 / 27 | 38 | 243 | 6639 | 91338cbf-fdf8-461a-a8c0-f6ceeaa86d0e |
| Lazio | 12 / 27 | 38 | 240 | 6682 | 91338cbf-fdf8-461a-a8c0-f6ceeaa86d0e |
| Chelsea | 2 / 27 | 38 | 239 | 5812 | eed87bd2-ed2c-44b7-8fad-7eb9b7318e9e |
| Barcelona | 11 / 26 | 38 | 237 | 4592 | eb40cde8-3ea6-4756-8c0d-fb3a90756715 |
| AS Roma | 12 / 27 | 38 | 233 | 5798 | 91338cbf-fdf8-461a-a8c0-f6ceeaa86d0e |
| AC Milan | 12 / 27 | 38 | 229 | 6308 | 91338cbf-fdf8-461a-a8c0-f6ceeaa86d0e |
| Manchester United | 2 / 27 | 38 | 228 | 5656 | eed87bd2-ed2c-44b7-8fad-7eb9b7318e9e |

Companion tables: `data/derived/{coverage,team_coverage,match_coverage,field_coverage}.csv`. Match membership and all source/code versions are in the SQLite `provenance` table. Raw SHA-256 / Git blob hashes are in `data/raw/manifest.json`. Counts sharing a match across catalogs must not be summed without deduplication; summary totals above deduplicate match IDs.

## Ten-season result archive (historical dashboard)

The dashboard now reads **real OpenFootball CC0 results** for La Liga and the Champions
League main tournament, 2015/16 through 2024/25. Qualifiers are excluded. La Liga has
3,800 fixtures; Champions League has 1,308, including the shortened 2019/20 knockouts
and the expanded 2024/25 format. These records provide scores, not tactical events,
player minutes, goal scorers, xG, squad lists or tracking.

Pinned sources:

- `openfootball/football.json`, commit `e6744429ee395bc86f247348c6184bb08d4eb361`:
  La Liga 2015/16–2023/24, UCL 2015/16–2019/20; its two 2024/25 JSON exports are
  retained for audit only.
- `openfootball/champions-league`, commit `abfaeddc2ee3d14f99ecc163c9ddb46cb4d67cef`:
  upstream `cl.txt` for 2020/21–2024/25.
- `openfootball/espana`, commit `80035a93dd4920985af52aa097a54a6fb888563b`:
  upstream `2024-25/1-liga.txt`.

The ignored `data/raw/results/manifest.json` records all 25 original files, exact
pinned URLs, bytes, Git blob hashes, SHA256 and per-file UTC retrieval times. Every
build verifies every cached byte before parsing. All three source licences are
cached. Both entire 2024/25 upstream text datasets are selected because the JSON
exports contained eleven missing final scores and two tied penalty totals. The
13 affected records have a source-to-source reconciliation log. No hand-filled
scores are introduced. All 380 2015/16 La Liga fixture dates, pairings and scores
were independently matched to the pinned StatsBomb catalog, with zero differences.

New clubs have explicitly derived UI identifiers (`of-...`), never fabricated
StatsBomb IDs. Declared aliases retain original names. Palettes use the cached
published digital reference collection; unmatched palettes are explicitly neutral.
The existing twenty clubs retain their cited 2015/16 reference motifs. This does
not claim season-specific or manufacturer-certified textile HEX values.

## La Liga 2021/22 to 2025/26 (openplay)

Set-piece, shot and defensive-action summaries for these five seasons come from
[openplay](https://github.com/nlbair/openplay), release data-v0.1.0 (one person's
open event data with xG). Its LICENSE allows sharing and adapting with credit, and
says the underlying events "were collected from public match pages". The terms of
that original source were not verified. This is a deliberate owner decision (29 Nov
2026) and differs from the no-scraping rule used for the StatsBomb data above.

* Numbers use a different provider and xG model than the StatsBomb 2015/16 data and
  are not comparable with it.
* The feed has no pressure events, so pressing is not measured for these seasons.
* `scripts/openplay_laliga.py <download dir> <output dir>` writes one JSON per season
  plus `openplay-index.json`. Goals for and against reconcile with the openplay match
  table for all 100 club-seasons (own goals credited to the opponent).
* 2021/22 has 379 of 380 matches (one has no events on the source).
* La Liga 2025/26 results (the OpenFootball files stop at 2024/25) come from the same
  match table, via `scripts/openplay_results.py <download dir> <site dir>`, which adds
  `results/laliga-2025-26.json` and the season entry in `history-index.json`. They are
  labelled third party in the site. The final table (points, W/D/L, goals) matches the
  RSSSF table for all 20 clubs: https://www.rsssf.org/tabless/span2026.html. Real Oviedo
  is added to the club registry with the neutral colour theme. Matchdays are not in the
  source and show as "Matchday not in source".
