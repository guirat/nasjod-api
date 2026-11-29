import pytest
import warnings
from django.urls import reverse
from rest_framework import status
from django.core.paginator import UnorderedObjectListWarning

from core.models import Address
from core._helpers import get_next_friday
from ..models import Masjid
from prayertime.models import IqamaTime, JumuahPrayerTime, PrayerTime


def make_masjid(
    name="Test Mosque",
    name_ar=None,
    city="Tunis",
    state="Tunis Governorate",
    is_active=True,
    coords="POINT(10.1962 36.8065)",
    **kwargs
):
    """Helper to create a Masjid with minimal setup."""
    if coords is None:
        coords = "POINT(10.1962 36.8065)"
    address_data = {
        "street": kwargs.get("street", "Test Street"),
        "city": city,
        "state": state,
        "zip_code": kwargs.get("zip_code", "1000"),
        "country": "Tunisia",
        "coordinates": coords,
    }
    address = Address.objects.create(**address_data)

    masjid_data = {
        "name": name,
        "address": address,
        "is_active": is_active,
        "size": "M",
    }
    if name_ar:
        masjid_data["name_ar"] = name_ar

    masjid_data.update(kwargs)
    return Masjid.objects.create(**masjid_data)


@pytest.mark.django_db
def test_s01_basic_latin_search(api_client):
    """S01: ?name=sakiet on 'Sakiet Eddayer Mosque' - should find"""
    sakiet = make_masjid(name="Sakiet Eddayer Mosque")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'sakiet'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(sakiet.uuid)


@pytest.mark.django_db
def test_s02_case_insensitive_search(api_client):
    """S02: ?name=SAKIET (uppercase) - should find"""
    sakiet = make_masjid(name="Sakiet Eddayer Mosque")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'SAKIET'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(sakiet.uuid)


@pytest.mark.django_db
def test_s03_arabic_name_search(api_client):
    """S03: ?name=الجامع on mosque with Arabic name"""
    arabic_masjid = make_masjid(name="الجامع الكبير")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'الجامع'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(arabic_masjid.uuid)


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S04: name_ar not searched in filter")
def test_s04_arabic_name_ar_found_by_name_filter(api_client):
    """S04: ?name=الجامع on mosque with Latin name and Arabic only in name_ar - should find"""
    arabic_masjid = make_masjid(name="Test Mosque", name_ar="الجامع الكبير", is_active=True)
    make_masjid(name="Other Mosque", is_active=True)

    response = api_client.get(reverse('masjid-list'), {'name': 'الجامع'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(arabic_masjid.uuid)


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S05: Hamza normalization not supported")
def test_s05_hamza_normalization(api_client):
    """S05: Hamza: stored 'جامع أسامة', search 'اسامة' - should find"""
    hamza_masjid = make_masjid(name="جامع أسامة")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'اسامة'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(hamza_masjid.uuid)


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S06: Taa marbuta normalization not supported")
def test_s06_taa_marbuta_normalization(api_client):
    """S06: Taa marbuta: stored 'جامع الرحمة', search 'الرحمه' - should find"""
    taa_masjid = make_masjid(name="جامع الرحمة")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'الرحمه'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(taa_masjid.uuid)


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S07: Diacritics not normalized")
def test_s07_diacritics_normalization(api_client):
    """S07: Diacritics: stored 'الجَامِع الكَبِير', search 'الجامع الكبير' - should find"""
    diacritic_masjid = make_masjid(name="الجَامِع الكَبِير")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'الجامع الكبير'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(diacritic_masjid.uuid)


@pytest.mark.django_db
def test_s08_transliteration_substring(api_client):
    """S08: Transliteration: stored 'Ezzitouna', search 'zitouna' - should find (substring)"""
    ezzitouna = make_masjid(name="Ezzitouna Mosque")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'zitouna'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(ezzitouna.uuid)


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S09: Different transliterations not matched")
def test_s09_transliteration_variants(api_client):
    """S09: Transliteration: stored 'Zitouna', search 'Ezzitouna' / 'Zaytuna' - should find"""
    make_masjid(name="Zitouna Mosque")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'Ezzitouna'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S10: French accents not unaccented")
def test_s10_french_accents(api_client):
    """S10: French accents: stored 'Mosquée El Fath', search 'mosquee' - should find"""
    make_masjid(name="Mosquée El Fath")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'mosquee'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S11: Word order not supported")
def test_s11_word_order(api_client):
    """S11: Word order: search 'mosque sakiet' on 'Sakiet Eddayer Mosque' - should find"""
    make_masjid(name="Sakiet Eddayer Mosque")
    make_masjid(name="Other Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'mosque sakiet'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1


@pytest.mark.django_db
def test_s12_city_filter(api_client):
    """S12: ?city=sfax (stored lowercased by Address.save) - only Sfax mosques"""
    make_masjid(name="Sfax Mosque 1", city="Sfax")
    make_masjid(name="Sfax Mosque 2", city="Sfax")
    make_masjid(name="Tunis Mosque", city="Tunis")

    response = api_client.get(reverse('masjid-list'), {'city': 'sfax'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 2
    for result in response.data['results']:
        assert result['address']['city'].lower() == 'sfax'


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S13: Arabic state/governorate not found")
def test_s13_state_arabic_name(api_client):
    """S13: ?state=sfax on 'sfax governorate' and Arabic 'صفاقس' - both should find"""
    sfax1 = make_masjid(name="Sfax Mosque 1", state="Sfax Governorate")
    sfax2 = make_masjid(name="Sfax Mosque 2", state="صفاقس")
    tunis = make_masjid(name="Tunis Mosque", state="Tunis Governorate")

    response = api_client.get(reverse('masjid-list'), {'state': 'sfax'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 2

    result_uuids = {r['uuid'] for r in response.data['results']}
    assert str(sfax1.uuid) in result_uuids
    assert str(sfax2.uuid) in result_uuids
    assert str(tunis.uuid) not in result_uuids


@pytest.mark.django_db
def test_s14_service_filters_and(api_client):
    """S14: ?parking=true&woman_space=true - AND of both"""
    full = make_masjid(
        name="Full Mosque",
        parking=True,
        woman_space=True,
    )
    make_masjid(
        name="Parking Only",
        parking=True,
        woman_space=False,
    )
    make_masjid(
        name="Woman Space Only",
        parking=False,
        woman_space=True,
    )

    response = api_client.get(
        reverse('masjid-list'),
        {'parking': 'true', 'woman_space': 'true'}
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(full.uuid)


@pytest.mark.django_db
def test_s15_invalid_service_value(api_client):
    """S15: ?parking=maybe - with django-filter's NullBooleanSelect, 'maybe' is ignored (no value)"""
    parking_true = make_masjid(name="With Parking", parking=True)
    parking_false = make_masjid(name="No Parking", parking=False)

    response = api_client.get(reverse('masjid-list'), {'parking': 'maybe'})
    assert response.status_code == status.HTTP_200_OK

    result_uuids = {r['uuid'] for r in response.data['results']}
    assert str(parking_true.uuid) in result_uuids
    assert str(parking_false.uuid) in result_uuids


@pytest.mark.django_db
def test_s16_jumuah_time_filter(api_client):
    """S16: ?jumuah_time_from=13:00 - filter by jumuah time"""
    masjid1 = make_masjid(name="Early Jumuah")
    masjid2 = make_masjid(name="Late Jumuah")
    masjid3 = make_masjid(name="First Timeslot")

    friday = get_next_friday()
    JumuahPrayerTime.objects.create(masjid=masjid1, date=friday, jumuah_time="12:30")
    JumuahPrayerTime.objects.create(masjid=masjid2, date=friday, jumuah_time="13:30")
    JumuahPrayerTime.objects.create(masjid=masjid3, date=friday, jumuah_time="12:15", first_timeslot=True)
    PrayerTime.objects.create(
        date=friday,
        fajr="05:00",
        sunrise="06:30",
        dhuhr="12:15",
        asr="15:30",
        maghrib="18:00",
        isha="19:30"
    ).masjids.add(masjid3)

    response = api_client.get(reverse('masjid-list'), {'jumuah_time_from': '13:00'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 1
    assert response.data['results'][0]['uuid'] == str(masjid2.uuid)


@pytest.mark.django_db
def test_s17_invalid_jumuah_time_format(api_client):
    """S17: ?jumuah_time_from=abc - should be 400"""
    make_masjid(name="Test Mosque")

    response = api_client.get(reverse('masjid-list'), {'jumuah_time_from': 'abc'})
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_s18_infos_complete_partition(api_client):
    """S18: ?are_infos_complete=true/false - partition: complete in true, incomplete in false"""
    friday = get_next_friday()

    complete = make_masjid(
        name="Complete Mosque",
        cover="test.jpg",
        size="L",
    )
    IqamaTime.objects.create(masjid=complete, date=friday, fajr_iqama=30)
    JumuahPrayerTime.objects.create(masjid=complete, date=friday, jumuah_time="13:00")

    incomplete = make_masjid(
        name="Incomplete Mosque",
        cover=None,
    )
    IqamaTime.objects.create(masjid=incomplete, date=friday, fajr_iqama=30)

    response_true = api_client.get(reverse('masjid-list'), {'are_infos_complete': 'true'})
    response_false = api_client.get(reverse('masjid-list'), {'are_infos_complete': 'false'})

    assert response_true.status_code == status.HTTP_200_OK
    assert response_false.status_code == status.HTTP_200_OK

    true_uuids = {r['uuid'] for r in response_true.data['results']}
    false_uuids = {r['uuid'] for r in response_false.data['results']}

    assert str(complete.uuid) in true_uuids
    assert str(incomplete.uuid) in false_uuids
    assert str(complete.uuid) not in false_uuids
    assert str(incomplete.uuid) not in true_uuids

    all_uuids = true_uuids | false_uuids
    assert len(all_uuids) == 2


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S18b: are_infos_complete field missing for complete mosques")
def test_s18b_are_infos_complete_field_in_output(api_client):
    """S18b: are_infos_complete field present in output even for complete mosques"""
    complete = make_masjid(
        name="Complete Mosque",
        cover="test.jpg",
        size="L",
    )
    friday = get_next_friday()
    IqamaTime.objects.create(masjid=complete, date=friday, fajr_iqama=30)
    JumuahPrayerTime.objects.create(masjid=complete, date=friday, jumuah_time="13:00")

    response = api_client.get(reverse('masjid-list'))
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] >= 1

    for result in response.data['results']:
        if result['uuid'] == str(complete.uuid):
            assert 'are_infos_complete' in result
            assert result['are_infos_complete'] is True
            break
    else:
        pytest.fail("Complete mosque not found in results")


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S19: Inactive mosques listed by default")
def test_s19_inactive_hidden_by_default(api_client):
    """S19: List hides inactive mosques by default"""
    make_masjid(name="Active Mosque", is_active=True)
    make_masjid(name="Inactive Mosque", is_active=False)

    response = api_client.get(reverse('masjid-list'))
    assert response.status_code == status.HTTP_200_OK

    names = [r['name'] for r in response.data['results']]
    assert "Active Mosque" in names
    assert "Inactive Mosque" not in names


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S20: Anonymous can list inactive mosques")
def test_s20_inactive_filter_anonymous_denied(api_client):
    """S20: ?is_active=false from anonymous client - should be denied"""
    make_masjid(name="Active Mosque", is_active=True)
    make_masjid(name="Inactive Mosque", is_active=False)

    response = api_client.get(reverse('masjid-list'), {'is_active': 'false'})
    assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_200_OK]

    if response.status_code == status.HTTP_200_OK:
        names = [r['name'] for r in response.data['results']]
        assert "Inactive Mosque" not in names


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S21: Ordering ignored")
def test_s21_ordering_by_name(api_client):
    """S21: ?ordering=name and ?ordering=-name - should sort"""
    make_masjid(name="Zebra Mosque")
    make_masjid(name="Apple Mosque")
    make_masjid(name="Beta Mosque")

    response_asc = api_client.get(reverse('masjid-list'), {'ordering': 'name'})
    response_desc = api_client.get(reverse('masjid-list'), {'ordering': '-name'})

    assert response_asc.status_code == status.HTTP_200_OK
    assert response_desc.status_code == status.HTTP_200_OK

    names_asc = [r['name'] for r in response_asc.data['results']]
    names_desc = [r['name'] for r in response_desc.data['results']]

    assert names_asc == sorted(names_asc)
    assert names_desc == sorted(names_desc, reverse=True)


@pytest.mark.django_db
def test_s22_pagination_no_gaps(api_client):
    """S22: 45 mosques, pages 1..3 have no duplicate and no gap, union = all"""
    for i in range(45):
        make_masjid(name=f"Mosque {i:03d}")

    page1 = api_client.get(reverse('masjid-list'), {'page': 1})
    page2 = api_client.get(reverse('masjid-list'), {'page': 2})
    page3 = api_client.get(reverse('masjid-list'), {'page': 3})

    assert page1.status_code == status.HTTP_200_OK
    assert page2.status_code == status.HTTP_200_OK
    assert page3.status_code == status.HTTP_200_OK

    ids_p1 = {r['uuid'] for r in page1.data['results']}
    ids_p2 = {r['uuid'] for r in page2.data['results']}
    ids_p3 = {r['uuid'] for r in page3.data['results']}

    assert len(ids_p1 & ids_p2) == 0, "Page 1 and 2 have overlap"
    assert len(ids_p2 & ids_p3) == 0, "Page 2 and 3 have overlap"

    all_uuids = ids_p1 | ids_p2 | ids_p3
    assert len(all_uuids) == 45, "Union of pages should cover all 45 mosques"
    assert page1.data['count'] == 45


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S22: No default ordering causes UnorderedObjectListWarning")
def test_s22_unordered_warning(api_client):
    """S22: Request page 1 without default ordering should trigger UnorderedObjectListWarning"""
    for i in range(45):
        make_masjid(name=f"Mosque {i:03d}")

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        response = api_client.get(reverse('masjid-list'), {'page': 1})

    assert response.status_code == status.HTTP_200_OK

    unordered_warnings = [
        warning for warning in w
        if issubclass(warning.category, UnorderedObjectListWarning)
    ]
    assert len(unordered_warnings) > 0, "Expected UnorderedObjectListWarning when paginating without default ordering"


@pytest.mark.django_db
def test_s23_page_not_found(api_client):
    """S23: ?page=999 - should be 404 with DRF error"""
    make_masjid(name="Test Mosque")

    response = api_client.get(reverse('masjid-list'), {'page': 999})
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_s24_empty_result(api_client):
    """S24: ?name=zzzzzz - empty result should be 200 with count=0"""
    make_masjid(name="Test Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': 'zzzzzz'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 0
    assert response.data['results'] == []


@pytest.mark.django_db
def test_s25_special_chars_no_injection(api_client):
    r"""S25: Special chars: %, _, ', ", \, <script>, emoji, long string - matched literally"""
    make_masjid(name="Test Mosque")

    response = api_client.get(reverse('masjid-list'), {'name': '%'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 0

    response = api_client.get(reverse('masjid-list'), {'name': '_'})
    assert response.status_code == status.HTTP_200_OK
    assert response.data['count'] == 0

    for query in ["'", '"', '\\', '<script>', '😀', 'a' * 1000]:
        response = api_client.get(reverse('masjid-list'), {'name': query})
        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.data, dict)


@pytest.mark.django_db
def test_s26_map_endpoint(api_client):
    """S26: /masajid/map/ - active + with coordinates, filters apply, fields uuid/name/address"""
    visible = make_masjid(name="Active Visible", is_active=True, city="Sfax")
    make_masjid(name="Inactive Hidden", is_active=False, city="Sfax")

    response = api_client.get(reverse('masjid-map-data'))
    assert response.status_code == status.HTTP_200_OK

    assert isinstance(response.data, list)
    result_uuids = {r['uuid'] for r in response.data}

    for result in response.data:
        assert 'uuid' in result
        assert 'name' in result
        assert 'address' in result

    assert str(visible.uuid) in result_uuids
    names = [r['name'] for r in response.data]
    assert "Inactive Hidden" not in names


@pytest.mark.django_db
def test_s26_map_endpoint_city_filter(api_client):
    """S26: /masajid/map/ with city filter"""
    make_masjid(name="Sfax Mosque", is_active=True, city="Sfax")
    make_masjid(name="Tunis Mosque", is_active=True, city="Tunis")

    response = api_client.get(reverse('masjid-map-data'), {'city': 'sfax'})
    assert response.status_code == status.HTTP_200_OK

    names = [r['name'] for r in response.data]
    assert "Sfax Mosque" in names
    assert "Tunis Mosque" not in names


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S27: Nearby filter not implemented")
def test_s27_nearby_list(api_client):
    """S27: ?lat=34.74&lon=10.76&radius=2000 on list - only mosques within 2 km"""
    make_masjid(
        name="Near Mosque",
        coords="POINT(10.760 34.741)"
    )
    make_masjid(
        name="Far Mosque",
        coords="POINT(10.000 34.000)"
    )

    response = api_client.get(
        reverse('masjid-list'),
        {'lat': '34.74', 'lon': '10.76', 'radius': '2000'}
    )
    assert response.status_code == status.HTTP_200_OK

    names = [r['name'] for r in response.data['results']]
    assert "Near Mosque" in names
    assert "Far Mosque" not in names


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S27: Nearby filter not implemented")
def test_s27_nearby_map(api_client):
    """S27: ?lat=34.74&lon=10.76&radius=2000 on map - only mosques within 2 km"""
    make_masjid(
        name="Near Mosque",
        is_active=True,
        coords="POINT(10.760 34.741)"
    )
    make_masjid(
        name="Far Mosque",
        is_active=True,
        coords="POINT(10.000 34.000)"
    )

    response = api_client.get(
        reverse('masjid-map-data'),
        {'lat': '34.74', 'lon': '10.76', 'radius': '2000'}
    )
    assert response.status_code == status.HTTP_200_OK

    names = [r['name'] for r in response.data]
    assert "Near Mosque" in names
    assert "Far Mosque" not in names


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="GUI-40 report S28: Arabic name not found after import")
def test_s28_import_shaped_masjid(api_client):
    """S28: GUI-22 import shape - found by both Latin and Arabic names, visible on map"""
    masjid = make_masjid(
        name="Zitouna",
        name_ar="جامع الزيتونة",
        is_active=True,
    )

    response_latin = api_client.get(reverse('masjid-list'), {'name': 'Zitouna'})
    response_arabic = api_client.get(reverse('masjid-list'), {'name': 'الزيتونة'})

    assert response_latin.status_code == status.HTTP_200_OK
    assert response_latin.data['count'] == 1
    assert response_latin.data['results'][0]['uuid'] == str(masjid.uuid)

    assert response_arabic.status_code == status.HTTP_200_OK
    assert response_arabic.data['count'] == 1
    assert response_arabic.data['results'][0]['uuid'] == str(masjid.uuid)

    map_response = api_client.get(reverse('masjid-map-data'))
    assert map_response.status_code == status.HTTP_200_OK
    map_uuids = {r['uuid'] for r in map_response.data}
    assert str(masjid.uuid) in map_uuids
