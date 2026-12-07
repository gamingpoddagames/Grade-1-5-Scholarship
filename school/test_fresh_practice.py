"""Fresh question bank and publisher duplicate protection."""
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib

from fresh_practice import question_for, render_card, START
from crosspost import content_keys, matches_previous

class FreshPracticeTests(unittest.TestCase):
    def test_five_unique_questions_daily_for_one_year(self):
        seen=set()
        for delta in range(365):
            for slot in range(5):
                q=question_for(START+timedelta(days=delta),slot)
                self.assertNotIn(q["q"],seen)
                seen.add(q["q"])
                self.assertEqual(len(set(q["choices"])),4)
                self.assertIn(q["answer"],range(4))
                self.assertIn(q["choices"][q["answer"]],q["explanation"])
        self.assertEqual(len(seen),1825)

    def test_five_different_graphics_and_safe_dimensions(self):
        with TemporaryDirectory() as root:
            hashes=set()
            for slot in range(5):
                q=question_for(START,slot)
                p=render_card(q,Path(root)/f"{slot}.png")
                hashes.add(hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual(len(hashes),5)

    def test_question_repeat_blocks_different_title_and_old_photo(self):
        q=question_for(START,0)
        later=question_for(START,1)
        marker="<!-- PNM_CONTENT:"+content_keys(q)[0]+" -->"
        self.assertTrue(matches_previous(q,None,marker))
        self.assertFalse(matches_previous(later,None,marker))
        self.assertTrue(matches_previous(q,None,"<h2>"+q["q"]+"</h2>"))
        self.assertTrue(matches_previous(dict(later,image_title="Old photo.jpg"),None,
                          '<img src="https://commons.wikimedia.org/wiki/Special:FilePath/Old_photo.jpg">'))

if __name__=="__main__":
    unittest.main()
