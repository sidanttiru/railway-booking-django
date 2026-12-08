"""Initialize a fresh local-only environment; never overwrite existing secrets."""
import secrets
from pathlib import Path

root = Path(__file__).resolve().parent.parent
env_path = root / '.env.local'
if env_path.exists():
    raise SystemExit('Existing .env.local preserved. No changes made.')
passwords = {role: secrets.token_urlsafe(18) for role in ('customer', 'rep', 'admin')}
environment = {
    'DJANGO_SECRET_KEY': secrets.token_urlsafe(48), 'CRON_SECRET': secrets.token_urlsafe(32),
    'DJANGO_DEBUG': '1', 'DATABASE_URL': '',
    **{f'DEMO_{role.upper()}_PASSWORD': password for role, password in passwords.items()},
}
with env_path.open('x', encoding='utf-8') as stream:
    stream.write('\n'.join(f'{key}={value}' for key, value in environment.items()) + '\n')
with (root / 'LOCAL-ACCESS.txt').open('x', encoding='utf-8') as stream:
    stream.write('Railwise local demonstration accounts\nKeep this file private.\n\n')
    for role, password in passwords.items():
        stream.write(f'{role}: {password}\n')
print('Created private .env.local and LOCAL-ACCESS.txt. No credentials printed.')
