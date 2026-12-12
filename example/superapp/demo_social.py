"""Example project only: the socialaccount adapter that keeps demo apps (SocialApp.settings {"demo": true}, made by
seed_showcase, showcase/services/demo_security.py) out of every list of providers. Their made-up client IDs sign no one
in, so neither the sign-in page nor Personal details offers to start a sign-in with them; a demo account connected
through one still shows its provider."""

from allauth.socialaccount.adapter import DefaultSocialAccountAdapter


class DemoSocialAccountAdapter(DefaultSocialAccountAdapter):
    def list_providers(self, request):
        return [provider for provider in super().list_providers(request) if not provider.app.settings.get("demo")]
