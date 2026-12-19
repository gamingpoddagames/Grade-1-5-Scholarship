import os
import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

from daily_education import daily_short_question, publish_youtube
from quiz_topics import select
from tiktok_publish import delivery_marker
from youtube_shorts import assert_not_duplicate, build_metadata


class ConnectorRoutes(unittest.TestCase):
    day = date(2026, 12, 20)

    def test_daily_slots(self):
        slots = "image image-bonus image-extra quiz quiz-bonus lesson lesson-bonus paper short".split()
        markers = [delivery_marker(self.day, slot) for slot in slots]
        self.assertEqual(len(set(markers)), len(slots))
        self.assertEqual(delivery_marker(self.day, "adult"), "PNM-TIKTOK-2026-12-20")
        with self.assertRaises(ValueError):
            delivery_marker(self.day, "invalid")

    def test_questions(self):
        yesterday = self.day - timedelta(days=1)
        self.assertEqual(daily_short_question(yesterday), select(yesterday, offset=3))
        titles = set()
        for i in range(365):
            day = self.day + timedelta(days=i)
            q = daily_short_question(day)
            self.assertEqual(q, daily_short_question(day))
            self.assertEqual(len(set(q["choices"])), 4)
            self.assertEqual(int(q["choices"][q["answer"]]), 5 + i // 8)
            self.assertNotIn(q["q"], [select(day, n)["q"] for n in range(4)])
            titles.add(build_metadata(q, day, privacy="private")["snippet"]["title"])
        self.assertEqual(len(titles), 365)

    @patch.dict(os.environ, YOUTUBE_UPLOAD_ENABLED="true", YOUTUBE_PRIVACY="private")
    @patch("daily_education.append_outro")
    @patch("daily_education.upload")
    def test_daily_marker(self, upload, outro):
        publish_youtube("short", self.day, "", daily_short_question(self.day), "clip", ".", "blog")
        meta = upload.call_args.args[1]
        self.assertEqual(meta["_marker"], "PNM-DAILY-QUIZ-20261220")
        self.assertIn(meta["_marker"], meta["snippet"]["description"])
        self.assertNotIn("PNM-SHORT-", meta["snippet"]["description"])
        self.assertTrue(meta["status"]["selfDeclaredMadeForKids"])
        self.assertEqual(meta["status"]["privacyStatus"], "private")

    def test_lesson_marker(self):
        service = Mock()
        marker = "PNM-LESSON-20261220"
        channel = {"contentDetails": {"relatedPlaylists": {"uploads": "playlist"}}}
        snippet = {"description": marker + "-BONUS", "resourceId": {"videoId": "bonus"}}
        service.playlistItems().list().execute.return_value = {"items": [{"snippet": snippet}]}
        self.assertIsNone(assert_not_duplicate(service, channel, marker, "lesson", reuse_existing=True))
        self.assertEqual(assert_not_duplicate(service, channel, marker + "-BONUS", "bonus", reuse_existing=True), "bonus")
