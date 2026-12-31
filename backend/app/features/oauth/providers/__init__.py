"""対応しているSNS。"""

from app.features.oauth.providers.base import Provider
from app.features.oauth.providers.google import GoogleProvider
from app.features.oauth.providers.line import LineProvider
from app.features.oauth.providers.x import XProvider

PROVIDERS: dict[str, Provider] = {
    provider.name: provider for provider in (GoogleProvider(), LineProvider(), XProvider())
}
