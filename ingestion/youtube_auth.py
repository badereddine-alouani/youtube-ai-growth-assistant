import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


def get_youtube_services():
    """
    Returns authenticated YouTube Data and YouTube Analytics service objects
    using the OAuth credentials from the .env file.
    """

    client_id = os.environ.get("CLIENT_ID")
    client_secret = os.environ.get("CLIENT_SECRET")
    refresh_token = os.environ.get("REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        raise ValueError(
            "Missing OAuth credentials in .env (CLIENT_ID, CLIENT_SECRET, or REFRESH_TOKEN)"
        )

    # Construct the credentials object directly using the refresh token
    creds = Credentials(
        token=None,  # We don't need a current access token, the library will refresh it automatically
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
    )

    # Build the Data API service (for video metadata, thumbnails, etc.)
    youtube_data = build("youtube", "v3", credentials=creds)

    # Build the Analytics API service (for views, retention, watch time, etc.)
    youtube_analytics = build("youtubeAnalytics", "v2", credentials=creds)

    return youtube_data, youtube_analytics
