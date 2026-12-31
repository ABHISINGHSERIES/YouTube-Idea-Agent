import unittest

from creator_engine import lint_package, outlier_report, parse_transcript, retention_report, score_hook, transcript_report, to_seconds

class CreatorEngineTests(unittest.TestCase):
    def test_hook_score_empty_and_specific(self):
        self.assertEqual(score_hook("")["score"], 0)
        self.assertGreaterEqual(score_hook("ISRO ने चाँद पर यह कदम क्यों उठाया?")["score"], 55)

    def test_package_detects_repetition(self):
        result = lint_package("India's Moon Mission Explained", "Moon Mission")
        self.assertIn("mission", result["title_thumbnail_overlap"])

    def test_timestamp_conversion(self):
        self.assertEqual(to_seconds("00:01:02,500"), 62.5)

    def test_transcript_chapters_and_gaps(self):
        srt = "1\n00:00:00,000 --> 00:00:32,000\nयह एक लंबा शुरुआती सेगमेंट है जिसमें विषय का परिचय और मुख्य सवाल दिया गया है।\n\n2\n00:00:36,000 --> 00:01:10,000\nअब हम कहानी के दूसरे हिस्से में जाते हैं और इसके पीछे के विज्ञान को समझते हैं।\n"
        self.assertEqual(len(parse_transcript(srt)), 2)
        report = transcript_report(srt, chapter_minutes=1)
        self.assertEqual(report["segments"], 2)
        self.assertEqual(report["edit_decisions"][0]["gap_seconds"], 4.0)

    def test_retention_finds_material_drop(self):
        report = retention_report([{"time":"00:00:00","retention":"100"},{"time":"00:01:00","retention":"88"},{"time":"00:02:00","retention":"84"}])
        self.assertEqual(report["drop_zones"][0]["drop_percentage_points"], -12.0)

    def test_outlier_uses_per_channel_median(self):
        report = outlier_report([{"channel":"A","views":100},{"channel":"A","views":200},{"channel":"A","views":1000},{"channel":"B","views":50},{"channel":"B","views":100}])
        self.assertEqual(report["outliers"][0]["outlier_multiple"], 5.0)

if __name__ == "__main__":
    unittest.main()
