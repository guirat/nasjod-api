#!/usr/bin/env python
"""
GUI-40 Performance Measurement Script (T3)

Seed 5,000 mosques and measure:
- Query count for various search operations
- Median and p95 response times over 10 runs
- Map payload size
- EXPLAIN ANALYZE for name icontains query

Usage:
    GUI40_PERF_ALLOW=1 python scripts/gui40_search_perf.py

Environment:
    - Requires PostgreSQL with PostGIS
    - Run against local test database only (never staging/production)
    - Set GUI40_PERF_ALLOW=1 to enable this script
    - Database host must be localhost/127.0.0.1
"""
import os
import sys
import django
import statistics
import json
import time
from datetime import datetime

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nasjod.settings")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'nasjod'))

django.setup()

from django.test import Client
from django.urls import reverse
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.contrib.gis.geos import Point
from django.conf import settings
from core.models import Address
from masjid.models import Masjid
from prayertime.models import IqamaTime, JumuahPrayerTime, PrayerTime
from core._helpers import get_next_friday


def check_safety():
    """Verify this script is only run against local databases."""
    if os.environ.get('GUI40_PERF_ALLOW') != '1':
        raise RuntimeError("GUI40_PERF_ALLOW=1 required to run this script")

    db_config = settings.DATABASES.get('default', {})
    db_host = db_config.get('HOST', 'localhost')
    db_name = db_config.get('NAME', 'unknown')

    if db_host not in ('localhost', '127.0.0.1', ''):
        raise RuntimeError(f"This script only runs on localhost, not {db_host}")

    print(f"Database: {db_name} on {db_host or 'socket'}")


def cleanup_test_mosques():
    """Remove any existing test mosques and their addresses."""
    perf_mosques = Masjid.objects.filter(name__startswith="Perf Test")
    address_ids = list(perf_mosques.values_list('address_id', flat=True))
    perf_mosques.delete()
    Address.objects.filter(id__in=address_ids).delete()
    print("Cleaned up existing test mosques and addresses")


def seed_mosques(count=5000):
    """
    Seed test database with count mosques.
    - 20% inactive
    - 80% with coordinates across Tunisia (all get coords, NOT NULL constraint)
    - Mix of Arabic and Latin names
    - Half have iqama and jumuah times
    """
    print(f"Seeding {count} mosques...")
    start_time = time.perf_counter()

    tunisian_cities = [
        ("Tunis", 36.8065, 10.1962),
        ("Sfax", 34.7405, 10.7603),
        ("Sousse", 35.8256, 10.6369),
        ("Kairouan", 35.6781, 9.9197),
        ("Bizerte", 37.2744, 9.8739),
        ("Gabes", 33.8869, 10.0994),
        ("Tozeur", 33.9196, 8.1331),
        ("Djerba", 33.8081, 10.9589),
        ("Hammamet", 36.3989, 10.6192),
        ("Monastir", 35.7695, 10.8161),
    ]

    mosque_names = [
        ("Jami", "جامع"),
        ("Masjid", "مسجد"),
        ("Zitouna", "الزيتونة"),
        ("Al Fateh", "الفاتح"),
        ("Al Kareem", "الكريم"),
        ("Al Haram", "الحرم"),
        ("Al Qubah", "القبة"),
        ("Al Nur", "النور"),
    ]

    friday = get_next_friday()

    addresses = []
    mosques = []
    iqamas = []
    jumahs = []

    for i in range(count):
        is_active = (i % 5) != 0
        city_idx = i % len(tunisian_cities)
        city_name, lat, lon = tunisian_cities[city_idx]

        offset_lat = lat + (i % 100) * 0.001
        offset_lon = lon + (i % 100) * 0.001

        name_idx = i % len(mosque_names)
        name_en, name_ar = mosque_names[name_idx]

        address = Address(
            street=f"Street {i}",
            city=city_name,
            state=f"{city_name} Governorate",
            zip_code=f"{1000 + (i % 100):04d}",
            country="Tunisia",
            coordinates=Point(offset_lon, offset_lat),
        )
        addresses.append(address)

    Address.objects.bulk_create(addresses, batch_size=500)
    created_addresses = list(Address.objects.filter(street__startswith="Street ").order_by('id')[count - count:])

    for i in range(count):
        is_active = (i % 5) != 0
        name_idx = i % len(mosque_names)
        name_en, name_ar = mosque_names[name_idx]

        masjid = Masjid(
            name=f"Perf Test {name_en} {i}",
            name_ar=f"{name_ar} {i}" if i % 2 == 0 else None,
            address=created_addresses[i],
            is_active=is_active,
            size="M",
        )
        mosques.append(masjid)

    Masjid.objects.bulk_create(mosques, batch_size=500)
    created_mosques = list(Masjid.objects.filter(name__startswith="Perf Test").order_by('id'))

    for i, masjid in enumerate(created_mosques):
        if masjid.is_active and i % 2 == 0:
            iqamas.append(IqamaTime(
                masjid=masjid,
                date=friday,
                fajr_iqama=30
            ))
            jumahs.append(JumuahPrayerTime(
                masjid=masjid,
                date=friday,
                jumuah_time="13:00"
            ))

    IqamaTime.objects.bulk_create(iqamas, batch_size=500)
    JumuahPrayerTime.objects.bulk_create(jumahs, batch_size=500)

    prayer_time = PrayerTime.objects.create(
        date=friday,
        fajr="05:00",
        sunrise="06:30",
        dhuhr="12:00",
        asr="15:30",
        maghrib="18:00",
        isha="19:30"
    )
    prayer_time.masjids.set(Masjid.objects.filter(name__startswith="Perf Test", is_active=True)[:100])

    elapsed = time.perf_counter() - start_time
    print(f"Seeding complete: {count} mosques created in {elapsed:.2f}s")


def measure_query_performance():
    """Measure query counts and response times for various searches."""
    client = Client()
    test_cases = [
        ("Search for 'jam' (expected many results)", {'name': 'jam'}, 'name_search'),
        ("Search for 'zzz' (empty result)", {'name': 'zzz'}, 'empty_search'),
        ("City filter 'sfax'", {'city': 'sfax'}, 'city_filter'),
        ("Map endpoint", {}, 'map_endpoint'),
    ]

    results = {}

    for description, params, key in test_cases:
        print(f"\nMeasuring: {description}")
        times = []
        query_counts = []

        for run in range(10):
            if key == 'map_endpoint':
                url = reverse('masjid-map-data')
            else:
                url = reverse('masjid-list')

            with CaptureQueriesContext(connection) as queries:
                start_time = datetime.now()
                response = client.get(url, params)
                elapsed = (datetime.now() - start_time).total_seconds()

            if response.status_code == 200:
                times.append(elapsed)
                query_counts.append(len(queries))
                print(f"  Run {run + 1}: {len(queries)} queries, {elapsed:.3f}s, {response.data.get('count', len(response.data)) if isinstance(response.data, dict) else len(response.data)} results")
            else:
                print(f"  Run {run + 1}: ERROR {response.status_code}")

        if times:
            results[key] = {
                'description': description,
                'query_count': {
                    'mean': statistics.mean(query_counts),
                    'min': min(query_counts),
                    'max': max(query_counts),
                },
                'response_time': {
                    'median': statistics.median(times),
                    'p95': sorted(times)[int(len(times) * 0.95)] if len(times) > 1 else times[0],
                    'mean': statistics.mean(times),
                },
            }

    return results


def measure_map_payload():
    """Measure map endpoint response payload size."""
    client = Client()
    response = client.get(reverse('masjid-map-data'))

    if response.status_code == 200:
        payload_json = json.dumps(response.data, default=str)
        payload_kb = len(payload_json.encode('utf-8')) / 1024
        print(f"\nMap payload size: {payload_kb:.2f} KB for {len(response.data)} mosques")
        return payload_kb
    return 0


def analyze_name_query():
    """Run EXPLAIN ANALYZE on the name icontains query."""
    print("\nRunning EXPLAIN ANALYZE on name icontains query...")

    with connection.cursor() as cursor:
        explain_sql = """
        EXPLAIN ANALYZE
        SELECT "masjid_masjid"."uuid", "masjid_masjid"."name"
        FROM "masjid_masjid"
        WHERE "masjid_masjid"."name" ILIKE %s
        LIMIT 20;
        """
        cursor.execute(explain_sql, ['%jam%'])
        explain_output = cursor.fetchall()

        print("EXPLAIN ANALYZE output:")
        for line in explain_output:
            print(f"  {line[0]}")


def print_summary(results, payload_kb):
    """Print performance summary."""
    print("\n" + "=" * 70)
    print("PERFORMANCE SUMMARY (T3)")
    print("=" * 70)

    for key, data in results.items():
        print(f"\n{data['description']}:")
        print(f"  Query Count: {data['query_count']['mean']:.1f} avg (min: {data['query_count']['min']}, max: {data['query_count']['max']})")
        print(f"  Response Time (Median): {data['response_time']['median']:.3f}s")
        print(f"  Response Time (p95): {data['response_time']['p95']:.3f}s")

    print(f"\nMap Payload: {payload_kb:.2f} KB")
    print("\nEnvironment Information:")
    print(f"  Database: PostgreSQL with PostGIS")
    print(f"  Test Mosques: {Masjid.objects.filter(name__startswith='Perf Test').count()}")
    print("=" * 70)


def main():
    """Main entry point."""
    print("GUI-40 Performance Measurement Script (T3)\n")

    check_safety()

    cleanup_test_mosques()
    seed_mosques(5000)

    results = measure_query_performance()
    payload_kb = measure_map_payload()
    analyze_name_query()

    print_summary(results, payload_kb)

    cleanup_test_mosques()
    print("\nCleaned up test data.")


if __name__ == '__main__':
    main()
