# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Root URL configuration."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts.views import whoami
from manage.views.translate import ManageTranslateView

urlpatterns = [
    path("admin/", admin.site.urls),
    # Participant login window (no Django user); before basicbar_auth's oidc/ routes.
    path("oidc/participant/", include("participants.urls")),
    # OIDC login/logout/silent/back-channel/callback and api/whoami/language/.
    path("", include("basicbar_auth.urls")),
    path("api/whoami/", whoami),
    path("api/public/", include("registrations.urls")),
    path("api/manage/", include("manage.urls")),
    path("api/translate/", ManageTranslateView.as_view()),
]

# Serve uploaded media and static files during local development. (Static
# needs explicit wiring because we run uvicorn, not `manage.py runserver`.)
if settings.DEBUG:
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
