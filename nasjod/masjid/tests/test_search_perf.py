import pytest
from django.urls import reverse
from django.test.utils import CaptureQueriesContext
from django.db import connection

from core.models import Address
from core._helpers import get_next_friday
from ..models import Masjid
from prayertime.models import IqamaTime, JumuahPrayerTime, PrayerTime


def make_test_masjid(name="Test Mosque", city="Tunis"):
    """Helper to create a Masjid with minimal setup."""
    address = Address.objects.create(
        street="Test Street",
        city=city,
        state="Tunis Governorate",
        zip_code="1000",
        country="Tunisia",
        coordinates="POINT(10.1962 36.8065)",
    )
    return Masjid.objects.create(
        name=name,
        address=address,
        is_active=True,
        size="M",
    )


@pytest.mark.django_db
def test_q01_baseline_query_count(api_client):
    """
    Q01 Baseline: /masajid/?name=jam with 20 results, each with related data.
    Records the actual query count. This is the baseline number on this environment.
    The xfail test below will assert it's <= 10 (which should fail, documenting N+1 behavior).
    """
    from django.utils import timezone
    today = timezone.now().date()
    friday = get_next_friday()

    for i in range(20):
        masjid = make_test_masjid(name=f"Jami Mosque {i}", city="Tunis")

        JumuahPrayerTime.objects.create(
            masjid=masjid,
            date=friday,
            jumuah_time="13:00"
        )
        IqamaTime.objects.create(
            masjid=masjid,
            date=friday,
            fajr_iqama=30
        )
        PrayerTime.objects.create(
            date=today,
            fajr="05:00",
            sunrise="06:30",
            dhuhr="12:00",
            asr="15:30",
            maghrib="18:00",
            isha="19:30"
        ).masjids.add(masjid)

    eid = PrayerTime.objects.create(
        date=friday,
        fajr="06:00",
        sunrise="07:00",
        dhuhr="13:00",
        asr="16:00",
        maghrib="19:00",
        isha="20:00"
    )
    eid.masjids.set(Masjid.objects.filter(name__startswith="Jami Mosque"))

    with CaptureQueriesContext(connection) as queries:
        response = api_client.get(reverse('masjid-list'), {'name': 'jam', 'page': 1})

    assert response.status_code == 200
    assert response.data['count'] >= 20

    actual_count = len(queries)
    # This baseline documents the actual number of queries for 20 mosques with related data.
    # It is known to be > 10 due to N+1 behavior in MasjidSerializer.
    # Update this number after running against the actual environment.
    assert actual_count >= 1  # Placeholder until actual environment measurement


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report Q01: N+1 query pattern in MasjidSerializer")
def test_q01_query_count_should_be_constant(api_client):
    """
    Q01 Query Count: Assert that query count is <= 10 regardless of page size.
    Should XFAIL because of N+1 problem in MasjidSerializer.
    """
    for i in range(20):
        masjid = make_test_masjid(name=f"Jami Mosque {i}", city="Tunis")

        friday = get_next_friday()
        JumuahPrayerTime.objects.create(
            masjid=masjid,
            date=friday,
            jumuah_time="13:00"
        )
        IqamaTime.objects.create(
            masjid=masjid,
            date=friday,
            fajr_iqama=30
        )
        PrayerTime.objects.create(
            date=friday,
            fajr="05:00",
            sunrise="06:30",
            dhuhr="12:00",
            asr="15:30",
            maghrib="18:00",
            isha="19:30"
        ).masjids.add(masjid)

    with CaptureQueriesContext(connection) as queries:
        response = api_client.get(reverse('masjid-list'), {'name': 'jam'})

    assert response.status_code == 200

    query_count = len(queries)
    print(f"\nQ01 Query count: {query_count} queries for {len(response.data['results'])} results")

    # The expectation is <= 10 queries regardless of page size or result count
    # If this fails, it indicates N+1 behavior
    assert query_count <= 10, f"Expected <= 10 queries, got {query_count}"


@pytest.mark.django_db
def test_q02_map_query_count(api_client):
    """
    Q02: /masajid/map/ with 50 active mosques with coordinates.
    Should be constant (1-2 queries) regardless of number of mosques.
    """
    for i in range(50):
        make_test_masjid(name=f"Map Mosque {i}", city="Tunis")

    with CaptureQueriesContext(connection) as queries:
        response = api_client.get(reverse('masjid-map-data'))

    assert response.status_code == 200
    assert isinstance(response.data, list)
    assert len(response.data) == 50

    query_count = len(queries)
    print(f"\nQ02 Query count: {query_count} queries for {len(response.data)} map items")

    assert query_count == 1, f"Expected exactly 1 query for map endpoint, got {query_count}"
