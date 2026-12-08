from .settings import *

# Direct connections let Django drop its temporary test database cleanly. A
# serverless pool can retain backend sessions after the test clients disconnect.
if os.getenv('DATABASE_URL_UNPOOLED'):
    DATABASES = {'default': dj_database_url.parse(os.environ['DATABASE_URL_UNPOOLED'], conn_max_age=0)}
    DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
STORAGES['staticfiles'] = {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
