from datetime import datetime, timedelta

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

    _, youtube_analytics = get_youtube_services()

    end_date = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=32)).strftime("%Y-%m-%d")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT video_id FROM videos")
            video_ids = [row["video_id"] for row in cur.fetchall()]

            for video_id in video_ids:
                try:
                    response = (
                        youtube_analytics.reports()
                        .query(
                            ids="channel==MINE",
                            startDate=start_date,
                            endDate=end_date,
                            metrics="views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
                            dimensions="day",
                            filters=f"video=={video_id}",
                        )
                        .execute()
                    )

                    headers = [col["name"] for col in response.get("columnHeaders", [])]
                    rows = response.get("rows", [])

                    for row in rows:
                        data = dict(zip(headers, row))

                        day = data["day"]
                        views = data["views"]
                        engaged_views = data["engagedViews"]
                        watch_time_min = data["estimatedMinutesWatched"]
                        avg_view_duration_s = data["averageViewDuration"]
                        avg_view_percentage = data["averageViewPercentage"] / 100
                        subscribers_gained = data["subscribersGained"]

                        cur.execute(
                            """INSERT INTO daily_metrics (video_id, date, views, engaged_views, watch_time_min, avg_view_duration_s, avg_view_percentage, subscribers_gained) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (video_id, date) DO UPDATE SET
        views = EXCLUDED.views,
        engaged_views = EXCLUDED.engaged_views,
        watch_time_min = EXCLUDED.watch_time_min,
        avg_view_duration_s = EXCLUDED.avg_view_duration_s,
        avg_view_percentage = EXCLUDED.avg_view_percentage,
        subscribers_gained = EXCLUDED.subscribers_gained""",
                            (
                                video_id,
                                day,
                                views,
                                engaged_views,
                                watch_time_min,
                                avg_view_duration_s,
                                avg_view_percentage,
                                subscribers_gained,
                            ),
                        )
                except Exception as e:
                    print(f"Error fetching analytics for video {video_id}: {e}")
                    continue

            conn.commit()


if __name__ == "__main__":
    print("Starting YouTube Ingestion...")
    fetch_and_save_videos()
    fetch_and_save_analytics()
    print("Done!")
