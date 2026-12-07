(
    '\n'
    'WSGI config for config project.\n'
    '\n'
    'It exposes the WSGI callable as a module-level variable named ``application``.\n'
    '\n'
    'For more information on this file, see\n'
    'https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
