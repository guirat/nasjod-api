import pytest
from django.urls import reverse
from rest_framework import status
from django.contrib.auth import get_user_model
from datetime import datetime

User = get_user_model()


@pytest.fixture
def other_user(user_model, address):
    user = user_model.objects.create_user(
        username="otheruser",
        email="otheruser@example.com",
        sex="Female",
        birth_date=datetime(2000, 1, 1),
        first_name="Other",
        last_name="User",
        phone_number="+21624123457",
        is_active=True,
        is_staff=False,
        address=address,
    )
    user.set_password("otherpassword123")
    user.save()
    return user


class TestAC1_AnonymousAccess:
    """AC1: anonymous GET/PUT/PATCH/DELETE on detail and POST on list → 401"""

    @pytest.mark.django_db
    def test_anonymous_get_list(self, api_client):
        response = api_client.get(reverse('user-list'))
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.django_db
    def test_anonymous_post_list(self, api_client):
        response = api_client.post(reverse('user-list'), {})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.django_db
    def test_anonymous_get_detail(self, api_client, user):
        response = api_client.get(reverse('user-detail', args=[user.identifier]))
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.django_db
    def test_anonymous_put_detail(self, api_client, user):
        response = api_client.put(reverse('user-detail', args=[user.identifier]), {})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.django_db
    def test_anonymous_patch_detail(self, api_client, user):
        response = api_client.patch(reverse('user-detail', args=[user.identifier]), {})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.django_db
    def test_anonymous_delete_detail(self, api_client, user):
        response = api_client.delete(reverse('user-detail', args=[user.identifier]))
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestAC2_NonStaffOtherUserAccess:
    """AC2: non-staff → other user's detail, GET/PUT/PATCH/DELETE → 404.
    Afterwards, other_user still exists, password unchanged, fields unchanged.
    Non-existent identifier → 404."""

    @pytest.mark.django_db
    def test_nonstaff_get_other_user_404(self, api_client, user, other_user):
        api_client.force_authenticate(user=user)
        response = api_client.get(reverse('user-detail', args=[other_user.identifier]))
        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.django_db
    def test_nonstaff_put_other_user_404(self, api_client, user, other_user):
        api_client.force_authenticate(user=user)
        original_first_name = other_user.first_name
        original_email = other_user.email
        original_password_hash = other_user.password

        response = api_client.put(
            reverse('user-detail', args=[other_user.identifier]),
            {"first_name": "Hacked", "email": "hacked@example.com"}
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

        other_user.refresh_from_db()
        assert other_user.first_name == original_first_name
        assert other_user.email == original_email
        assert other_user.password == original_password_hash

    @pytest.mark.django_db
    def test_nonstaff_patch_other_user_404(self, api_client, user, other_user):
        api_client.force_authenticate(user=user)
        original_first_name = other_user.first_name
        original_email = other_user.email
        original_password_hash = other_user.password

        response = api_client.patch(
            reverse('user-detail', args=[other_user.identifier]),
            {"first_name": "Hacked"}
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

        other_user.refresh_from_db()
        assert other_user.first_name == original_first_name
        assert other_user.email == original_email
        assert other_user.password == original_password_hash

    @pytest.mark.django_db
    def test_nonstaff_delete_other_user_404(self, api_client, user, other_user):
        api_client.force_authenticate(user=user)
        response = api_client.delete(reverse('user-detail', args=[other_user.identifier]))
        assert response.status_code == status.HTTP_404_NOT_FOUND

        assert User.objects.filter(id=other_user.id).exists()

    @pytest.mark.django_db
    def test_nonexistent_identifier_404(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.get(reverse('user-detail', args=['nonexistent-identifier']))
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestAC3_NonStaffOwnAccess:
    """AC3: non-staff own GET → 200 with own email. Own PATCH first_name → 200, persisted.
    Own PATCH password+confirm → 200, check_password true. Own DELETE → 204, row gone."""

    @pytest.mark.django_db
    def test_nonstaff_get_own_user_200(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.get(reverse('user-detail', args=[user.identifier]))
        assert response.status_code == status.HTTP_200_OK
        assert response.data['email'] == user.email

    @pytest.mark.django_db
    def test_nonstaff_patch_own_first_name_200(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('user-detail', args=[user.identifier]),
            {"first_name": "NewFirstName"}
        )
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.first_name == "NewFirstName"

    @pytest.mark.django_db
    def test_nonstaff_patch_own_password_200(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('user-detail', args=[user.identifier]),
            {"password": "newpassword456", "confirm_password": "newpassword456"}
        )
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password("newpassword456")

    @pytest.mark.django_db
    def test_nonstaff_delete_own_user_204(self, api_client, user):
        api_client.force_authenticate(user=user)
        user_id = user.id
        response = api_client.delete(reverse('user-detail', args=[user.identifier]))
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not User.objects.filter(id=user_id).exists()


class TestAC4_NonStaffListForbidden:
    """AC4: non-staff GET list → 403, POST list → 403, no new user created."""

    @pytest.mark.django_db
    def test_nonstaff_get_list_403(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.get(reverse('user-list'))
        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.django_db
    def test_nonstaff_post_list_403(self, api_client, user):
        api_client.force_authenticate(user=user)
        initial_count = User.objects.count()
        response = api_client.post(
            reverse('user-list'),
            {
                "username": "newuser",
                "email": "newuser@example.com",
                "password": "password123",
                "confirm_password": "password123"
            }
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert User.objects.count() == initial_count


class TestAC5_StaffFullAccess:
    """AC5: staff GET list → 200 including both users. Staff GET/PATCH/DELETE other user → 200/200/204.
    Staff POST → 201."""

    @pytest.mark.django_db
    def test_staff_get_list_200(self, api_client, admin_user, user, other_user):
        api_client.force_authenticate(user=admin_user)
        response = api_client.get(reverse('user-list'))
        assert response.status_code == status.HTTP_200_OK
        user_ids = [u['id'] for u in response.data['results']]
        assert user.id in user_ids
        assert other_user.id in user_ids

    @pytest.mark.django_db
    def test_staff_get_other_user_200(self, api_client, admin_user, other_user):
        api_client.force_authenticate(user=admin_user)
        response = api_client.get(reverse('user-detail', args=[other_user.identifier]))
        assert response.status_code == status.HTTP_200_OK
        assert response.data['email'] == other_user.email

    @pytest.mark.django_db
    def test_staff_patch_other_user_200(self, api_client, admin_user, other_user):
        api_client.force_authenticate(user=admin_user)
        response = api_client.patch(
            reverse('user-detail', args=[other_user.identifier]),
            {"first_name": "StaffModified"}
        )
        assert response.status_code == status.HTTP_200_OK
        other_user.refresh_from_db()
        assert other_user.first_name == "StaffModified"

    @pytest.mark.django_db
    def test_staff_delete_other_user_204(self, api_client, admin_user, other_user):
        api_client.force_authenticate(user=admin_user)
        other_user_id = other_user.id
        response = api_client.delete(reverse('user-detail', args=[other_user.identifier]))
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not User.objects.filter(id=other_user_id).exists()

    @pytest.mark.django_db
    def test_staff_post_list_authenticated_201(self, api_client, admin_user):
        api_client.force_authenticate(user=admin_user)
        response = api_client.post(
            reverse('user-list'),
            {
                "username": "staffcreated",
                "email": "staffcreated@example.com",
                "password": "password123",
                "confirm_password": "password123"
            }
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert 'id' in response.data


class TestAC6_ProtectedFields:
    """AC6: (a) non-staff own PATCH with privileged fields → 200, but fields unchanged.
    (b) Allowlist test: writable fields only."""

    @pytest.mark.django_db
    def test_nonstaff_cannot_set_privileged_fields(self, api_client, user, user_model):
        api_client.force_authenticate(user=user)
        original_is_staff = user.is_staff
        original_is_superuser = user.is_superuser
        original_is_active = user.is_active

        response = api_client.patch(
            reverse('user-detail', args=[user.identifier]),
            {
                "is_staff": True,
                "is_superuser": True,
                "is_active": not user.is_active,
                "identifier": "hacked-identifier"
            }
        )
        assert response.status_code == status.HTTP_200_OK

        user.refresh_from_db()
        assert user.is_staff == original_is_staff
        assert user.is_superuser == original_is_superuser
        assert user.is_active == original_is_active
        assert user.identifier != "hacked-identifier"

    @pytest.mark.django_db
    def test_writable_fields_allowlist(self):
        from nasjod.user.serializers import UserSerializer
        writable_fields = {n for n, f in UserSerializer().fields.items() if not f.read_only}
        expected_writable = {
            'username', 'email', 'sex', 'birth_date', 'first_name',
            'last_name', 'phone_number', 'address', 'photo', 'password', 'confirm_password'
        }
        assert writable_fields == expected_writable


class TestAC7_PasswordValidation:
    """AC7: own PATCH with password only → 400 with confirm_password key, password unchanged.
    Mismatched pair → 400, unchanged. Same rule on admin POST create without confirm_password → 400."""

    @pytest.mark.django_db
    def test_nonstaff_patch_password_missing_confirm_400(self, api_client, user):
        api_client.force_authenticate(user=user)
        original_password_hash = user.password

        response = api_client.patch(
            reverse('user-detail', args=[user.identifier]),
            {"password": "newpassword456"}
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'confirm_password' in response.data

        user.refresh_from_db()
        assert user.password == original_password_hash

    @pytest.mark.django_db
    def test_nonstaff_patch_password_mismatch_400(self, api_client, user):
        api_client.force_authenticate(user=user)
        original_password_hash = user.password

        response = api_client.patch(
            reverse('user-detail', args=[user.identifier]),
            {"password": "newpassword456", "confirm_password": "wrongpassword"}
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'password' in response.data

        user.refresh_from_db()
        assert user.password == original_password_hash

    @pytest.mark.django_db
    def test_staff_post_password_missing_confirm_400(self, api_client, admin_user):
        api_client.force_authenticate(user=admin_user)
        response = api_client.post(
            reverse('user-list'),
            {
                "username": "newuser",
                "email": "newuser@example.com",
                "password": "password123"
            }
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'confirm_password' in response.data


class TestAC8_FullTestSuite:
    """AC8: cd nasjod && pytest passes in full"""

    @pytest.mark.django_db
    def test_existing_test_create_user_password_mismatch(self, api_client, admin_user, user_payload):
        api_client.force_authenticate(user=admin_user)
        user_payload["confirm_password"] = "wrongpassword"
        response = api_client.post(reverse('user-list'), user_payload)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data == {"password": ["Passwords must match."]}

    @pytest.mark.django_db
    def test_existing_test_partial_update_user(self, api_client, admin_user, user):
        api_client.force_authenticate(user=admin_user)
        update_data = {
            "first_name": "PartiallyUpdated",
            "last_name": "User",
            "password": "newpassword123",
            "confirm_password": "newpassword123"
        }
        response = api_client.patch(reverse('user-detail', args=[user.identifier]), update_data)
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password("newpassword123")
        assert user.first_name == "PartiallyUpdated"
        assert user.last_name == "User"
