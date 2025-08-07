import os

# Définition du chemin de base du projet
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INSTALLED_APPS = [
    # ... autres apps ...
    'django.contrib.sites',  # Requis pour allauth
    'django.contrib.auth',
    
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
]

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

SITE_ID = 1

# Paramètres allauth
ACCOUNT_EMAIL_VERIFICATION = 'none'  # Pour désactiver la vérification par email
LOGIN_REDIRECT_URL = '/'  # Redirection après connexion
ACCOUNT_LOGOUT_REDIRECT_URL = '/'  # Redirection après déconnexion 

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media') 