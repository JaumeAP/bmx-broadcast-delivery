#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""The delivery script and the broadcaster JSON files must agree with the shared profile table.
Usage: delivery_profiles_unit.py DELIVERY_DIR
"""

import glob
import json
import os
import re
import sys
import unittest

COLUMNS = ("profile", "clip", "channels", "rates", "bits24", "kag", "colour", "size", "scan", "chroma",
           "video_bits", "tc", "tc_start", "dolby_e_bits", "mbps", "dolby_e_tracks")

DIRECTORY = sys.argv[1] if len(sys.argv) > 1 else ""


def read(name):
    with open(os.path.join(DIRECTORY, name), encoding="utf-8") as f:
        return f.read()


def load_table():
    table = {}
    for line in read("profiles.tsv").splitlines():
        if line and not line.startswith("#"):
            fields = line.split("\t")
            table[fields[0]] = dict(zip(COLUMNS, fields))
    return table


class DeliveryProfiles(unittest.TestCase):
    def setUp(self):
        self.table = load_table()
        self.script = read("dolby_e_delivery.sh")

    def test_script_clip_types(self):
        block = re.search(r"^case \$\{profile\} in\n(.*?)^esac$", self.script, re.M | re.S)
        self.assertIsNotNone(block, "no profile case statement")
        clips = {}
        for names, clip in re.findall(r"^    ([a-z0-9 |-]+)\) clip=(\w+);", block.group(1), re.M):
            for name in names.split("|"):
                clips[name.strip()] = clip
        self.assertEqual(set(clips), set(self.table))
        for name, clip in clips.items():
            with self.subTest(profile=name):
                expected = self.table[name]["clip"]
                self.assertEqual(clip, "wave" if expected == "bwf" else expected)

    def test_script_profile_list(self):
        message = re.search(r'fail "profile must be (.*?)" ;;\n', self.script, re.S)
        self.assertIsNotNone(message, "no list of profiles in the error message")
        text = re.sub(r'" \\\n\s*"', " ", message.group(1))
        self.assertEqual(set(re.split(r", | or ", text)), set(self.table))

    def test_json_files(self):
        files = sorted(glob.glob(os.path.join(DIRECTORY, "profiles", "*", "*.json")))
        self.assertTrue(files, "no broadcaster JSON file")
        for path in files:
            with self.subTest(file=os.path.basename(path)):
                self.check_json(path)

    def check_json(self, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        wrapper, audio = data["wrapper"], data["audio"]
        self.assertEqual(os.path.basename(path), wrapper["profile"] + ".json")
        self.assertIn(wrapper["profile"], self.table)
        row = self.table[wrapper["profile"]]
        self.assertEqual(wrapper["clipType"], row["clip"])
        self.assertIn(wrapper["frameRate"] + "/1", row["rates"].split(","))
        self.assertIn(str(audio["tracks"]), row["channels"].split(","))
        self.assertEqual(row["bits24"], {24: "1", 16: "16"}[audio["wordLength"]])
        self.assertEqual(str(audio["nonAudioWordLength"]), row["dolby_e_bits"])
        marks = [v["marks"] for v in data["variants"]] if "variants" in data else [data["marks"]]
        self.assertLessEqual(set(marks), set(row["dolby_e_tracks"].split(",")))
        command = data["commands"]["wrap"].split()
        self.assertEqual(command[1], wrapper["profile"])
        options = dict(zip(command[2::2], command[3::2]))
        self.assertEqual(options["-f"], wrapper["frameRate"])
        self.assertIn(options["-m"], marks)
        self.assertEqual(options["-b"], str(audio["nonAudioWordLength"]))
        self.assertEqual(options["-e"], audio["dataFrameRate"])


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
