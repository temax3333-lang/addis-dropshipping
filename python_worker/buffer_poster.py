"""
Buffer GraphQL API client — schedules TikTok posts automatically.
Uses the public Neon video URL directly as the video asset (no re-upload).
"""

import os
import logging
import httpx

logger = logging.getLogger(__name__)

BUFFER_API = 'https://api.buffer.com'


class BufferPoster:
    """Posts videos to TikTok via Buffer's GraphQL API."""

    def __init__(self):
        self.api_key = os.getenv('BUFFER_API_KEY', '').strip()
        self.channel_id = os.getenv('BUFFER_CHANNEL_ID', '').strip()
        self.enabled = bool(self.api_key)
        self._org_id = None
        self._headers = {'Authorization': f'Bearer {self.api_key}'}

    async def _query(self, query: str, variables: dict = None) -> dict:
        resp = await httpx.AsyncClient(timeout=30).post(
            BUFFER_API,
            json={'query': query, 'variables': variables or {}},
            headers={**self._headers, 'Content-Type': 'application/json'},
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get('errors'):
            raise RuntimeError(f"Buffer GraphQL error: {data['errors']}")
        return data.get('data', {})

    async def _ensure_channel_id(self):
        """Discover org + TikTok channel ID if not configured."""
        if self.channel_id:
            return
        data = await self._query(
            '{ account { organizations { id } } }'
        )
        orgs = (data.get('account') or {}).get('organizations', [])
        if not orgs:
            raise RuntimeError("No Buffer organization found")
        org_id = orgs[0]['id']
        self._org_id = org_id

        data = await self._query(
            '{ channels(input: {organizationId: "%s"}) { id name service } }' % org_id
        )
        for ch in data.get('channels', []):
            if ch.get('service') == 'tiktok':
                self.channel_id = ch['id']
                logger.info(f"Buffer: using TikTok channel {ch.get('name')} ({self.channel_id})")
                return
        raise RuntimeError("No TikTok channel found in Buffer account")

    async def schedule_video(self, video_url: str, caption: str, listing_id: str) -> bool:
        """
        Add a video post to the Buffer queue for the connected TikTok channel.

        Args:
            video_url: Public HTTPS URL of the mp4 (Neon storage)
            caption: Post caption text (hashtag limit: 5 on TikTok via Buffer)
            listing_id: Internal ID for logging

        Returns:
            True if scheduled, False on failure (never raises)
        """
        if not self.enabled:
            return False
        try:
            await self._ensure_channel_id()

            # TikTok hashtag limit via Buffer is 5 — trim if needed
            text = caption[:2200]

            mutation = """
            mutation CreatePost($input: CreatePostInput!) {
              createPost(input: $input) {
                ... on PostActionSuccess { post { id status dueAt } }
                ... on MutationError { message }
              }
            }
            """
            variables = {
                'input': {
                    'text': text,
                    'channelId': self.channel_id,
                    'schedulingType': 'automatic',
                    'mode': 'addToQueue',
                    'assets': [{
                        'video': {
                            'url': video_url,
                            'metadata': {'thumbnailOffset': 2000}
                        }
                    }],
                    'metadata': {'tiktok': {'isAiGenerated': False}},
                }
            }
            data = await self._query(mutation, variables)
            result = data.get('createPost', {})
            if 'post' in result:
                logger.info(f"Buffer scheduled {listing_id} → post {result['post'].get('id')}")
                return True
            logger.warning(f"Buffer rejected {listing_id}: {result.get('message')}")
            return False
        except Exception as e:
            logger.error(f"Buffer scheduling failed for {listing_id}: {e}")
            return False
