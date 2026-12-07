"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from asgiref.sync import sync_to_async
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from strawberry.django.views import AsyncGraphQLView


class RecruiterGraphQLView(AsyncGraphQLView):
    async def get_context(self, request, response):
        try:
            authenticated = await sync_to_async(
                JWTAuthentication().authenticate
            )(request)
        except AuthenticationFailed:
            authenticated = None

        user = authenticated[0] if authenticated else None
        return {"user": user}