import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from fastapi import HTTPException

from app.api import trends


class TwitterShutdownTests(unittest.IsolatedAsyncioTestCase):
    def mock_curl(self, body):
        # curl 默认在 HTTP 410 时也返回退出码 0。
        return patch(
            "app.services.working_social_media_service.subprocess.run",
            return_value=CompletedProcess(["curl"], 0, stdout=body, stderr=""),
        )

    async def test_shutdown_fails_connection_check(self):
        with self.mock_curl('{"status":"error","code":"service_discontinued"}'):
            self.assertFalse(await trends.social_media_service.test_connection())

    async def test_shutdown_does_not_analyze_simulated_reddit_posts_alone(self):
        body = '{"status":"error","code":"service_discontinued","message":"private"}'
        with self.mock_curl(body) as curl, patch.object(trends, "llm_provider") as llm:
            with self.assertRaises(HTTPException) as error:
                await trends.get_trends("test")
            self.assertEqual(error.exception.status_code, 424)
            self.assertIn("TwitterAPI.io", error.exception.detail)
            self.assertNotIn("private", error.exception.detail)
            curl.assert_called_once()
            llm.generate_insights_for_cluster.assert_not_called()

    async def test_empty_search_keeps_existing_analysis_path(self):
        with self.mock_curl('{"users":[]}'), patch.object(trends, "llm_provider") as llm:
            llm.generate_insights_for_cluster.return_value = {"title": "test"}
            self.assertEqual(await trends.get_trends("test"), [{"title": "test"}])
            llm.generate_insights_for_cluster.assert_called_once()
