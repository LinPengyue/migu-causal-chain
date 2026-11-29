import sys
import unittest
from pathlib import Path
from audit_virtual_story_observation import map_request

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"11.20sstory_chain"/"algo"))
from story_video_agent_v3.story_timeline import build_story_timeline,story_time_to_media


class VirtualObservationMappingTests(unittest.TestCase):
    def setUp(self):
        self.timeline=build_story_timeline([
            {"segment_id":"one","media_in":100,"media_out":105},
            {"segment_id":"two","media_in":800,"media_out":804}])

    def test_source_time_mapping(self):
        x=map_request(self.timeline,2,story_time_to_media)
        self.assertEqual(x["source_request_sec"],102)
        self.assertEqual(x["segment_id"],"one")

    def test_seam_belongs_to_following_segment(self):
        x=map_request(self.timeline,5,story_time_to_media)
        self.assertEqual(x["segment_id"],"two")
        self.assertEqual(x["source_request_sec"],800)
        self.assertEqual(x["distance_to_cut_seam_sec"],0)

    def test_terminal_endpoint_is_not_inside_media(self):
        x=map_request(self.timeline,9,story_time_to_media)
        self.assertEqual(x["status"],"OUTSIDE_HALF_OPEN_SOURCE_WINDOW")

    def test_out_of_range_and_placeholder_do_not_get_synthetic_frames(self):
        self.assertEqual(map_request(self.timeline,10,story_time_to_media)["status"],
                         "UNSUPPORTED_STORY_POSITION")
        tl=build_story_timeline([{"segment_id":"title","placeholder_sec":2}])
        self.assertEqual(map_request(tl,1,story_time_to_media)["status"],
                         "UNSUPPORTED_STORY_POSITION")

    def test_nonfinite_request_rejected(self):
        with self.assertRaises(ValueError):
            map_request(self.timeline,float("nan"),story_time_to_media)


if __name__=="__main__":
    unittest.main()
