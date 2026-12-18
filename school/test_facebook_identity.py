import io
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from facebook_identity import verify_page


@patch.dict(os.environ, FB_PAGE_ID=" 1522993640895048 ", FB_PAGE_ACCESS_TOKEN=" example-token ")
@patch("facebook_identity.urllib.request.urlopen")
class PageTests(unittest.TestCase):
    def test_match(self, open_url):
        open_url.return_value = io.BytesIO(b'{"id":"1522993640895048"}')
        self.assertEqual(verify_page("v27.0"), ("1522993640895048", "example-token"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertNotIn("example-token", request.full_url)
        self.assertEqual(request.get_header("Authorization"), "Bearer example-token")

    def test_misdirected_configuration_stops_before_request(self, open_url):
        with patch.dict(os.environ, FB_PAGE_ID="61597924522955"):
            with self.assertRaisesRegex(RuntimeError, "FB_PAGE_ID does not match"):
                verify_page("v27.0")
        open_url.assert_not_called()

    def test_wrong_page(self, open_url):
        open_url.return_value = io.BytesIO(b'{"id":"456"}')
        with self.assertRaisesRegex(RuntimeError, "does not match"):
            verify_page("v27.0")

    def test_rejection_is_redacted(self, open_url):
        body = b'{"error":{"code":190,"error_subcode":492,"message":"example-token"}}'
        open_url.side_effect = HTTPError("url", 400, "bad", {}, io.BytesIO(body))
        with self.assertRaisesRegex(RuntimeError, "190.*492.*FB_PAGE_ACCESS_TOKEN") as raised:
            verify_page("v27.0")
        self.assertNotIn("example-token", str(raised.exception))
        open_url.assert_called_once()
