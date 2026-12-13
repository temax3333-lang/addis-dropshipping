"""
Neon Object Storage integration for uploading videos.
Provides S3-compatible storage that branches with the database.
"""
import os
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
import logging

logger = logging.getLogger(__name__)


class NeonStorage:
    """Upload videos to Neon Object Storage."""

    def __init__(self):
        """Initialize Neon Object Storage client."""
        self.endpoint_url = os.getenv('NEON_STORAGE_ENDPOINT')
        self.access_key = os.getenv('NEON_STORAGE_ACCESS_KEY')
        self.secret_key = os.getenv('NEON_STORAGE_SECRET_KEY')
        self.bucket_name = os.getenv('NEON_STORAGE_BUCKET', 'delala-videos')

        if not all([self.endpoint_url, self.access_key, self.secret_key]):
            logger.warning("Neon Storage credentials not configured. Skipping storage uploads.")
            self.enabled = False
            return

        self.enabled = True
        self.s3_client = boto3.client(
            's3',
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            config=Config(s3={'addressing_style': 'path'})
        )

    def upload_video(self, video_path: str, key: str) -> str:
        """
        Upload a video to Neon Object Storage.

        Args:
            video_path: Local path to the video file
            key: Storage key (filename) for the uploaded file

        Returns:
            Public URL of the uploaded video, or None if upload fails
        """
        if not self.enabled:
            logger.warning("Neon Storage not enabled, skipping upload")
            return None

        try:
            self.s3_client.upload_file(
                video_path,
                self.bucket_name,
                key,
                ExtraArgs={
                    'ContentType': 'video/mp4',
                    'ContentDisposition': f'inline; filename="{key}"'
                }
            )
            # Construct public URL for Neon Storage (path-style access)
            # Format: {endpoint_url}/{bucket_name}/{key}
            public_url = f"{self.endpoint_url}/{self.bucket_name}/{key}"
            logger.info(f"Uploaded video to storage: {public_url}")
            return public_url
        except ClientError as e:
            logger.error(f"Error uploading video to storage: {e}")
            return None
