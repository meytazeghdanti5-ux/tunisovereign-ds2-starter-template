(
    '\n'
    'URL configuration for config project.\n'
    '\n'
    'The `urlpatterns` list routes URLs to views. For more information please see:\n'
    '    https://docs.djangoproject.com/en/6.1/topics/http/urls/\n'
    'Examples:\n'
    'Function views\n'
    '    1. Add an import:  from my_app import views\n'
    "    2. Add a URL to urlpatterns:  path('', views.home, name='home')\n"
    'Class-based views\n'
    '    1. Add an import:  from other_app.views import Home\n'
    "    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')\n"
    'Including another URLconf\n'
    '    1. Import the include() function: from django.urls import include, path\n'
    "    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))\n"
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
from tunisovereign_core.api_rest import (
    StudentRecruitersView,
    StudentConsentView,
)
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from tunisovereign_core.api_rest import (
    InternshipOfferListView,
    MarketDataView,
    ProjectSubmissionCreateView,
    SkillReviewCreateView,
    StudentRegistrationView,
    SubmissionAccessUpdateView,
    DashboardEventsStreamView,
    DashboardEventsView,
)
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from tunisovereign_core.graphql_views import RecruiterGraphQLView
from tunisovereign_core.schema_graphql import schema

from tunisovereign_core.api_rest import (
    CurrentUserView,
    AdminSubmissionsView,
    AdminStakeholdersView,
    MentorSubmissionsView,
)
from tunisovereign_core.api_rest import (
    StudentCredentialView,
    StudentCredentialVerifyView,
)

def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/offers/", InternshipOfferListView.as_view(), name="internship-offer-list"),
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/submissions/", ProjectSubmissionCreateView.as_view(), name="project-submission-create"),
    path(
        "api/submissions/<str:reference>/reviews/",
        SkillReviewCreateView.as_view(),
        name="skill-review-create",
    ),
    path(
        "graphql/",
        csrf_exempt(
            RecruiterGraphQLView.as_view(
                schema=schema,
                graphql_ide=None,
                allow_queries_via_get=False,
            )
        ),
        name="graphql",
    ),
    path("api/auth/register/", StudentRegistrationView.as_view(), name="student-register"),
    path(
        "api/submissions/<str:reference>/access/",
        SubmissionAccessUpdateView.as_view(),
        name="submission-access-update",
    ),
    path("api/events/", DashboardEventsView.as_view(), name="dashboard-events"),
    path("api/events/stream/", DashboardEventsStreamView.as_view(), name="dashboard-events-stream"),
    path("api/market-data/", MarketDataView.as_view(), name="market-data"),
        path(
        "api/auth/me/",
        CurrentUserView.as_view(),
        name="current-user",
    ),
    path(
        "api/admin/submissions/",
        AdminSubmissionsView.as_view(),
        name="admin-submissions",
    ),
    path(
        "api/admin/stakeholders/",
        AdminStakeholdersView.as_view(),
        name="admin-stakeholders",
    ),
    path(
        "api/mentor/submissions/",
        MentorSubmissionsView.as_view(),
        name="mentor-submissions",
    ),
    path(
        "api/submissions/<str:reference>/credential/",
        StudentCredentialView.as_view(),
        name="student-credential",
    ),
    path(
        "api/submissions/<str:reference>/credential/verify/",
        StudentCredentialVerifyView.as_view(),
        name="student-credential-verify",
    ),
        path(
        "api/student/recruiters/",
        StudentRecruitersView.as_view(),
        name="student-recruiters",
    ),
    path(
        "api/submissions/<str:reference>/consent/",
        StudentConsentView.as_view(),
        name="student-consent",
    ),
] 
