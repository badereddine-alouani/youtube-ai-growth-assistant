from dotenv import load_dotenv
from ingestion.utils import parse_duration
from app.database import get_db_connection

load_dotenv()

from ingestion.youtube_auth import get_youtube_services


def fetch_and_save_videos():
    """
    Fetches the latest videos from the channel and saves their metadata to the database.
    """
    youtube_data, _ = get_youtube_services()

    channel_response = (
        youtube_data.channels().list(part="contentDetails", mine=True).execute()
    )

    uploads_playlist_id = channel_response["items"][0]["contentDetails"][
        "relatedPlaylists"
    ]["uploads"]

    next_token = None
    video_ids = []

    while True:
        uploads_response = (
            youtube_data.playlistItems()
            .list(
                part="contentDetails",
                playlistId=uploads_playlist_id,
                maxResults=50,
                pageToken=next_token,
            )
            .execute()
        )

        for item in uploads_response["items"]:
            video_ids.append(item["contentDetails"]["videoId"])

        if "nextPageToken" not in uploads_response:
            break

        next_token = uploads_response["nextPageToken"]

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            for i in range(0, len(video_ids), 50):
                batch_ids = ",".join(video_ids[i : i + 50])
                meta_data_response = (
                    youtube_data.videos()
                    .list(part="snippet,contentDetails", id=batch_ids)
                    .execute()
                )

                for item in meta_data_response["items"]:
                    video_id = item["id"]
                    title = item["snippet"]["title"]
                    published_at = item["snippet"]["publishedAt"]
                    duration_sec = parse_duration(item["contentDetails"]["duration"])
                    tags = item["snippet"].get("tags", [])

                    cur.execute(
                        """INSERT INTO videos (video_id, title, published_at, duration_sec, tags)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (video_id) DO UPDATE SET
        title = EXCLUDED.title,
        duration_sec = EXCLUDED.duration_sec,
        tags = EXCLUDED.tags""",
                        (video_id, title, published_at, duration_sec, tags),
                    )

            conn.commit()


def fetch_and_save_analytics():
    """
    Fetches daily metrics from the Analytics API and saves them to the DB.
    """
    pass


if __name__ == "__main__":
    print("Starting YouTube Ingestion...")
    fetch_and_save_videos()
    # fetch_and_save_analytics()
    print("Done!")
