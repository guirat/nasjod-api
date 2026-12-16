from django.shortcuts import render

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from .models import User, UserContributor
from .serializers import UserContributorSerializer, UserSerializer
from authentification.authentication import AppTokenAuthentication
from core.permissions import FrontendAppPermission

class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    lookup_field = "identifier"

    def get_permissions(self):
        if self.action in ('list', 'create'):
            return [IsAuthenticated(), IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        if self.request.user.is_staff:
            return User.objects.all()
        return User.objects.filter(pk=self.request.user.pk)


class UserContributorViewset(viewsets.ModelViewSet):
    queryset = UserContributor.objects.all()
    serializer_class = UserContributorSerializer

    def get_queryset(self):
        # Filter the queryset to include only instances where `accept_to_display` is True
        return super().get_queryset().filter(accept_to_display=True)
