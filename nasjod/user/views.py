from django.shortcuts import render

from rest_framework import viewsets, mixins
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from .models import User, UserContributor
from .serializers import UserContributorSerializer, UserSerializer
from authentification.authentication import AppTokenAuthentication
from core.permissions import FrontendAppPermission

class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    lookup_field = "identifier"
    permission_classes = [IsAdminUser]

    def get_permissions(self):
        if self.action in ('list', ):
            self.permission_classes = [IsAuthenticated, IsAdminUser]
        elif self.action in ('update', 'partial_update', 'destroy'):
            self.permission_classes = [IsAuthenticated, ]
        else:
            self.permission_classes = []
        return super().get_permissions()


class UserContributorViewset(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    queryset = UserContributor.objects.all()
    serializer_class = UserContributorSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return super().get_queryset().filter(accept_to_display=True).order_by('-contribution_date')
