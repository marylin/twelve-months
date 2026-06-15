"""Input safety for player free-text. Uses Azure Content Safety when configured, else a no-op pass.

Absurd-but-harmless input ("I become a dragon") is handled in-fiction by the Storyteller's resolve
prompt; this module only blocks genuinely harmful content. It never raises into the game loop.
"""
import os

_HARMFUL_THRESHOLD = 4  # Azure Content Safety severity 0-7; block at 4+


def check_input(text: str) -> tuple[bool, str]:
    text = (text or "").strip()
    if not text:
        return False, "say or do something first"
    endpoint = os.getenv("AZURE_CONTENT_SAFETY_ENDPOINT")
    if not endpoint:
        return True, ""
    try:
        from azure.ai.contentsafety import ContentSafetyClient
        from azure.ai.contentsafety.models import AnalyzeTextOptions

        # Key auth for the hosted container (no gcloud/managed-identity there); fall back to the
        # default credential locally (az login) when no key is set.
        key = os.getenv("AZURE_CONTENT_SAFETY_KEY")
        if key:
            from azure.core.credentials import AzureKeyCredential
            cred = AzureKeyCredential(key)
        else:
            from azure.identity import DefaultAzureCredential
            cred = DefaultAzureCredential(exclude_managed_identity_credential=True)
        client = ContentSafetyClient(endpoint, cred)
        res = client.analyze_text(AnalyzeTextOptions(text=text))
        worst = max((c.severity for c in res.categories_analysis), default=0)
        if worst >= _HARMFUL_THRESHOLD:
            return False, "that goes somewhere this story won't"
        return True, ""
    except Exception:
        # safety service hiccup must never block play
        return True, ""
