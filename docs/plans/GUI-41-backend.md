# GUI-41: Mosque search check, backend (plan)

Parent: GUI-40 (brief `docs/briefs/GUI-40.md`). Roadmap: GUI-37 step 1.
Branch: `feature/GUI-40-search-check` (from `staging`). Merge to `staging` only after Tech Lead APPROVED.

## Approach

Audit only. **No change to production code** (`nasjod/**` outside `tests/`, settings, migrations, CI).
The Tech Lead reviewed the code and wrote down the expected result and the *suspected* actual result
for each case below. The Backend Developer turns each case into a pytest test that checks the
**expected** behaviour. If the test fails on the current code, mark it
`@pytest.mark.xfail(strict=True, reason="GUI-40 report S<nn>: <short reason>")`. `strict=True` makes
sure we notice when a later fix makes it pass. The test result is the "actual" column of the report.

No API contract change. Nothing to publish to the Frontend Tech Lead beyond the findings.

## Files read

- `nasjod/masjid/filters.py` `MasjidFilter`: every text filter is `icontains`. `name` only looks at `Masjid.name`, never at `name_ar`.
- `nasjod/masjid/views.py` `MasjidViewSet`: `queryset = Masjid.objects.all()` (no `is_active` filter, no `select_related`/`prefetch_related`, no default ordering). `ordering_fields` is set but `DEFAULT_FILTER_BACKENDS` only has `DjangoFilterBackend`, so `?ordering=` is ignored.
- `/masajid/map/`: active + has coordinates, `select_related('address')`, no pagination, filters applied.
- `nasjod/masjid/serializers.py` `MasjidSerializer`: per mosque, `address` (FK, not joined), `jumuah_prayer_times`, `eid_prayer_times`, `iqamas`, `today_prayer_times` (query), `jumuah_prayer_time_this_week` (query + `get_jumuah_time()` may query again), `are_infos_complete` (property, 2 `EXISTS`). Expect a big N+1. `name_ar` is not in the output.
- `core.services.staged_import._create_masjid` (GUI-22): imported mosques get `is_active=True` (model default), `name` = Latin name when present, Arabic only in `name_ar`, `state`/`city` copied raw from the source.
- `settings.REST_FRAMEWORK`: `PageNumberPagination`, `PAGE_SIZE=20`, no `page_size` query param.
- No lat/lon/radius ("nearby") filter anywhere.

## Cases (S01..S28)

`S` id = report line id. Severity is the Tech Lead's first guess, final in the report.

| id | case | expected | suspected actual | sev |
|---|---|---|---|---|
| S01 | `?name=sakiet` on "Sakiet Eddayer Mosque" | found | OK | high |
| S02 | `?name=SAKIET` (case) | found | OK | medium |
| S03 | `?name=الجامع` on mosque whose `name` is Arabic | found | OK | high |
| S04 | `?name=الجامع` on mosque with Latin `name` and Arabic only in `name_ar` (GUI-22 import shape) | found | KO, `name_ar` not searched | high |
| S05 | Hamza: stored "جامع أسامة", search "اسامة" | found | KO | medium |
| S06 | Taa marbuta: stored "جامع الرحمة", search "الرحمه" | found | KO | medium |
| S07 | Diacritics: stored "الجَامِع الكَبِير", search "الجامع الكبير" | found | KO | low |
| S08 | Transliteration: stored "Ezzitouna", search "zitouna" | found | OK (substring) | medium |
| S09 | Transliteration: stored "Zitouna", search "Ezzitouna" / "Zaytuna" | found | KO | medium |
| S10 | French accents: stored "Mosquée El Fath", search "mosquee" | found | KO (no unaccent) | medium |
| S11 | Word order: search "mosque sakiet" on "Sakiet Eddayer Mosque" | found | KO | low |
| S12 | `?city=sfax` (stored lowercased by `Address.save`) | only Sfax mosques | OK | high |
| S13 | `?state=sfax` on "sfax governorate" and an import-shaped "Gouvernorat de Sfax" / "صفاقس" | both found | KO for the Arabic one | medium |
| S14 | Services: `?parking=true&woman_space=true` | AND of both | OK | high |
| S15 | Services invalid value `?parking=maybe` | 400 or ignored, documented | check, record behaviour | low |
| S16 | `?jumuah_time_from=13:00`: fixed 13:30 in, fixed 12:30 out, first-timeslot with Dhuhr 12:15 on next Friday out | as said | OK | medium |
| S17 | `?jumuah_time_from=abc` | 400 | check | low |
| S18 | `?are_infos_complete=true` / `false` partition: complete mosque only in `true`, mosque without cover only in `false`, no overlap, union = all | as said | check | medium |
| S19 | List hides inactive mosques by default (`is_active=False` created by anonymous user) | not in `/masajid/` | KO, inactive listed | high |
| S20 | `?is_active=false` from anonymous client | not allowed / empty | KO, lists unmoderated mosques | high |
| S21 | `?ordering=name` and `?ordering=-name` | sorted | KO, ignored | medium |
| S22 | Pagination stability: 45 mosques, pages 1..3 have no duplicate and no gap, `count=45` | as said | KO risk (no default ordering) | medium |
| S23 | `?page=999` | 404 with DRF error body | OK | low |
| S24 | Empty result `?name=zzzzzz` | 200, `count=0`, `results=[]` | OK | medium |
| S25 | Special chars: `%`, `_`, `'`, `"`, `\`, `<script>`, 1000-char string, emoji | 200, no 500, `%`/`_` matched literally | OK | high |
| S26 | `/masajid/map/`: active + with coordinates only, filters applied (`?city=`), no pagination, fields `uuid,name,address` | as said | OK | high |
| S27 | Nearby: `?lat=34.74&lon=10.76&radius=2000` (list and map) | only mosques within 2 km, ordered by distance | KO, params ignored, feature missing | high |
| S28 | GUI-22 import: row imported by `import_staged_mosques` (or a Masjid built the same way: Latin `name`, Arabic `name_ar`, raw `state`) is found by `?name=<latin>`, `?name=<arabic>`, shown on map | found | Latin OK, Arabic KO (= S04), visible right after import (no extra moderation) | medium |

Query count cases (assert, not xfail-only, so regressions show):

| id | case | expected | suspected actual |
|---|---|---|---|
| Q01 | `/masajid/?name=…` with 20 results, each with address, 1 iqama, 1 jumuah (first timeslot), 1 eid, today prayer time | constant, ≤ 10 queries whatever the page size | KO, grows with results (~7-9 per mosque) |
| Q02 | `/masajid/map/` with 50 mosques | constant (1-2 queries) | OK |

Q01 as two tests: one that records the real number (asserts it equals the measured value, comment explains it is the baseline), one `xfail(strict=True)` asserting ≤ 10.

## Task breakdown (Backend Developer)

Work in `nasjod/masjid/tests/` only. You may add fixtures to `nasjod/masjid/tests/conftest.py`. Do not touch any other file except the measurement script below.

1. **T1. Search tests** `nasjod/masjid/tests/test_search.py`: S01–S28 (S27 nearby: one test on list, one on map). One test per case, test name starts with the id (`test_s04_arabic_name_ar_found_by_name_filter`). Small local fixtures/factory helper (`make_masjid(name=..., name_ar=..., city=..., state=..., is_active=..., coords=...)`), not the big `masjid` fixture that creates 4 users.
   - AC: `pytest masjid/tests/test_search.py` green (passes + xfails, zero failures, zero XPASS). Each xfail `reason` starts with `GUI-40 report S<nn>`.
   - AC: tests assert on response data (`uuid`s in `results`), not only on status code.
   - AC: S28 uses `core.services.staged_import._create_masjid` with a dict row if it can run without network (`image_url=None`); otherwise build the Masjid with the same fields and say so in a comment.
2. **T2. Query count tests** `nasjod/masjid/tests/test_search_perf.py`: Q01, Q02 with `django_assert_num_queries` / `CaptureQueriesContext`.
   - AC: baseline numbers in the test match a real run; the ≤ 10 test is `xfail(strict=True, reason="GUI-40 report Q01: N+1 in MasjidSerializer")`.
3. **T3. Real-size measurement** `scripts/gui40_search_perf.py` (or a pytest test skipped unless `GUI40_PERF=1`, your choice, say which). Seeds **5,000** mosques (assumption for Tunisia; 20% inactive, 80% with coordinates spread over Tunisia, Arabic + Latin names, 1 iqama + 1 jumuah for half, today PrayerTime linked by city), then measures over 10 runs: query count, median and p95 time for `/masajid/?name=jam`, `/masajid/?name=zzz` (empty), `/masajid/?city=sfax`, `/masajid/map/`, plus map payload size in KB. Also `EXPLAIN ANALYZE` of the `name icontains` query.
   - Use a PostGIS database: local if you can get one (no Docker on the host; micromamba `postgresql postgis` from conda-forge works without root), or a CI run on the PR. Never production. Staging only if GUI-28 is done.
   - AC: numbers pasted in the PR description / your handoff comment with the environment (machine, PG version, N).
4. **T4. Handoff**: push to `feature/GUI-40-search-check`, open a PR to `staging`, comment on GUI-41 with: test summary (passed / xfailed counts), the actual behaviour of S15, S17, S18, S22 (the "check" ones), Q01 baseline, T3 numbers.

## Security / performance notes for the review

- S19/S20 are moderation issues (anonymous-created mosques are `is_active=False` since GUI-6 and still public in search). Treat as high.
- No user data in tests output; no real tokens; no network calls in tests.
- Do not log or print in tests except T3.

## Test expectations

- Every case has a failure-side assertion (something must *not* be in the results), not only "found".
- No sleep, no network, no dependency on today's weekday (use `core._helpers.get_next_friday()` for jumuah dates).
- Full suite `cd nasjod && pytest` stays green.
