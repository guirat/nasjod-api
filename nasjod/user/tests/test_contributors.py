import pytest
from datetime import datetime, timezone
from django.urls import reverse
from rest_framework import status
from user.models import UserContributor


@pytest.mark.django_db
def test_get_contributors_returns_exact_keys(api_client):
    """Test that GET returns 200 with exactly {name, masjids, contribution_date} keys and no email string in response."""
    UserContributor.objects.create(
        name="Ali",
        email="ali@example.com",
        masjids="Masjid A",
        accept_to_display=True
    )

    response = api_client.get(reverse('user-contributors'))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data['results']) == 1

    item = response.data['results'][0]
    assert set(item.keys()) == {'name', 'masjids', 'contribution_date'}
    assert 'email' not in item
    assert 'ali@example.com' not in response.content.decode('utf-8')


@pytest.mark.django_db
def test_get_contributors_excludes_non_display(api_client):
    """Test that GET does not list rows with accept_to_display=False."""
    UserContributor.objects.create(
        name="Ali",
        email="ali@example.com",
        masjids="Masjid A",
        accept_to_display=True
    )
    UserContributor.objects.create(
        name="Bob",
        email="bob@example.com",
        masjids="Masjid B",
        accept_to_display=False
    )

    response = api_client.get(reverse('user-contributors'))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data['results']) == 1
    assert response.data['results'][0]['name'] == "Ali"


@pytest.mark.django_db
def test_post_contributors_returns_201_without_email(api_client):
    """Test that POST returns 201 with no email/accept_to_display in response. Email and flag are stored in DB."""
    payload = {
        "name": "Ali",
        "email": "ali@example.com",
        "masjids": "Masjid A",
        "accept_to_display": True
    }

    response = api_client.post(reverse('user-contributors'), payload)

    assert response.status_code == status.HTTP_201_CREATED
    assert 'email' not in response.data
    assert 'accept_to_display' not in response.data
    assert response.data['name'] == "Ali"
    assert response.data['masjids'] == "Masjid A"

    # Verify DB stores email and flag
    contributor = UserContributor.objects.get(name="Ali")
    assert contributor.email == "ali@example.com"
    assert contributor.accept_to_display is True


@pytest.mark.django_db
def test_post_upsert_appends_masjids(api_client):
    """Test that a second POST with same name+email appends masjids and row count stays at 1."""
    payload1 = {
        "name": "Ali",
        "email": "ali@example.com",
        "masjids": "Masjid A",
        "accept_to_display": True
    }

    response1 = api_client.post(reverse('user-contributors'), payload1)
    assert response1.status_code == status.HTTP_201_CREATED

    payload2 = {
        "name": "Ali",
        "email": "ali@example.com",
        "masjids": "Masjid B",
        "accept_to_display": True
    }

    response2 = api_client.post(reverse('user-contributors'), payload2)
    assert response2.status_code == status.HTTP_201_CREATED
    assert response2.data['masjids'] == "Masjid A;Masjid B"

    # Verify row count stays at 1
    assert UserContributor.objects.filter(name="Ali", email="ali@example.com").count() == 1


@pytest.mark.django_db
def test_post_invalid_email_returns_400(api_client):
    """Test that POST with invalid email returns 400 with email key."""
    payload = {
        "name": "Ali",
        "email": "not-an-email",
        "masjids": "Masjid A",
        "accept_to_display": True
    }

    response = api_client.post(reverse('user-contributors'), payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert 'email' in response.data


@pytest.mark.django_db
def test_put_patch_delete_return_405(api_client):
    """Test that PUT, PATCH and DELETE return 405."""
    UserContributor.objects.create(
        name="Ali",
        email="ali@example.com",
        masjids="Masjid A",
        accept_to_display=True
    )

    # Test PUT
    response = api_client.put(reverse('user-contributors'), {})
    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    # Test PATCH
    response = api_client.patch(reverse('user-contributors'), {})
    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    # Test DELETE
    response = api_client.delete(reverse('user-contributors'))
    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db
def test_get_contributors_ordered_newest_first(api_client):
    """Test that GET results are ordered newest first by contribution_date."""
    contributor1 = UserContributor.objects.create(
        name="Ali",
        email="ali@example.com",
        masjids="Masjid A",
        accept_to_display=True
    )
    contributor2 = UserContributor.objects.create(
        name="Bob",
        email="bob@example.com",
        masjids="Masjid B",
        accept_to_display=True
    )

    # Set explicit, clearly different dates: Ali is newest, Bob is oldest
    UserContributor.objects.filter(pk=contributor1.pk).update(
        contribution_date=datetime(2026, 12, 10, tzinfo=timezone.utc)
    )
    UserContributor.objects.filter(pk=contributor2.pk).update(
        contribution_date=datetime(2026, 12, 1, tzinfo=timezone.utc)
    )

    response = api_client.get(reverse('user-contributors'))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data['results']) == 2
    # Verify ordered by newest first (Ali has newer date, should be first)
    assert [r['name'] for r in response.data['results']] == ['Ali', 'Bob']
