import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from geojson_rewind import rewind
from geojson_rewind.rewind import main


class RewindTests(unittest.TestCase):
    maxDiff = None

    def get_fixture_path(self, filename):
        basedir = os.path.dirname(os.path.abspath(__file__))
        return os.path.abspath(os.path.join(basedir, "fixtures/", filename))

    def test_feature_collection(self):
        infile = self.get_fixture_path("featurecollection.input.geojson")
        outfile = self.get_fixture_path("featurecollection.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_both_reversed(self):
        # both rings are reversed in input file
        # outer = clockwise
        # inner = anti-clockwise
        infile = self.get_fixture_path("both_reversed.input.geojson")
        outfile = self.get_fixture_path("both_reversed.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_passthrough(self):
        # input file is already valid
        infile = self.get_fixture_path("passthrough.input.geojson")
        outfile = self.get_fixture_path("passthrough.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(infile)))

    def test_multipolygon(self):
        infile = self.get_fixture_path("multipolygon.input.geojson")
        outfile = self.get_fixture_path("multipolygon.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_polygon_with_tuple_coordinates(self):
        # Shapely's mapping() returns a tuple of rings for a Polygon.
        ring = ((0, 0), (1, 1), (1, 0), (0, 0))
        polygon = {"type": "Polygon", "coordinates": (ring,)}
        self.assertEqual(rewind(polygon)["coordinates"][0], ring[::-1])
        self.assertEqual(polygon["coordinates"], (ring,))

    def test_multipolygon_with_tuple_coordinates(self):
        outer = ((0, 0), (4, 0), (4, 4), (0, 4), (0, 0))
        hole = ((1, 1), (1, 2), (2, 2), (2, 1), (1, 1))
        geometry = {"type": "MultiPolygon", "coordinates": [(outer, hole)]}
        rings = rewind(geometry, rfc7946=False)["coordinates"][0]
        self.assertEqual(rings[0], outer[::-1])
        self.assertEqual(rings[1], hole[::-1])

    def test_inner_reversed(self):
        # inner ring is reversed in input file
        # outer = anti-clockwise
        # inner = anti-clockwise
        infile = self.get_fixture_path("inner_reversed.input.geojson")
        outfile = self.get_fixture_path("inner_reversed.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_geometry_collection(self):
        infile = self.get_fixture_path("geomcollection.input.geojson")
        outfile = self.get_fixture_path("geomcollection.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_near_zero_area(self):
        infile = self.get_fixture_path("near_zero.input.geojson")
        outfile = self.get_fixture_path("near_zero.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_empty(self):
        infile = self.get_fixture_path("empty.input.geojson")
        outfile = self.get_fixture_path("empty.output.geojson")
        self.assertDictEqual(rewind(json.load(open(infile))), json.load(open(outfile)))

    def test_str(self):
        # should convert str -> str
        infile = self.get_fixture_path("passthrough.input.geojson")
        output = rewind(open(infile).read())
        self.assertIsInstance(output, str)
        self.assertEqual(output, json.dumps(json.load(open(infile))))

    def test_no_mutate(self):
        # should not transform in-place
        infile = self.get_fixture_path("inner_reversed.input.geojson")
        _input = json.load(open(infile))
        output = rewind(_input)
        self.assertNotEqual(_input, output)

    def test_unexpected_crs_warning(self):
        infile = self.get_fixture_path("point_other_crs.input.geojson")
        _input = json.load(open(infile))

        with io.StringIO() as buf, redirect_stderr(buf):
            rewind(_input)
            self.assertIn(
                "Co-ordinates in the input data are assumed to be WGS84", buf.getvalue()
            )

    def test_crs84_no_warning(self):
        infile = self.get_fixture_path("point_crs84.input.geojson")
        _input = json.load(open(infile))
        with io.StringIO() as buf, redirect_stderr(buf):
            rewind(_input)
            self.assertEqual("", buf.getvalue())

    def test_no_crs_no_warning(self):
        infile = self.get_fixture_path("point_no_crs.input.geojson")
        _input = json.load(open(infile))
        with io.StringIO() as buf, redirect_stderr(buf):
            rewind(_input)
            self.assertEqual("", buf.getvalue())

    def test_cli(self):
        _input = open(self.get_fixture_path("featurecollection.input.geojson")).read()
        with patch("sys.stdin", io.StringIO(_input)):
            with io.StringIO() as buf, redirect_stdout(buf):
                self.assertEqual(0, main())
                self.assertEqual(buf.getvalue().strip(), rewind(_input))

    def test_cli_stdin_is_tty(self):
        with patch("sys.stdin.isatty", return_value=True):
            with io.StringIO() as buf, redirect_stdout(buf):
                self.assertEqual(0, main())
                self.assertIn(
                    "Enforce RFC 7946 ring winding order", buf.getvalue().strip()
                )
