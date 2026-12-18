import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

from rsvp_parser import parse_rsvp  # noqa: E402


def test_hinglish_with_wheelchair():
    r = parse_rsvp("Malhotra family ke 5 log aur aa rahe hain, ek wheelchair par")
    assert (r["family"], r["size"], r["wheelchairs"], r["elders"]) == ("Malhotra", 5, 1, 0)
    assert r["missing"] == []


def test_english_with_numbers():
    r = parse_rsvp("Sharma family 6 guests, 2 elders, 1 wheelchair")
    assert (r["family"], r["size"], r["wheelchairs"], r["elders"]) == ("Sharma", 6, 1, 2)


def test_dada_dadi_count_as_two_elders():
    r = parse_rsvp("Gupta parivar ke 4 log, dada dadi bhi aa rahe hain")
    assert (r["family"], r["size"], r["wheelchairs"], r["elders"]) == ("Gupta", 4, 0, 2)


def test_unclear_text_reports_missing():
    r = parse_rsvp("hello there")
    assert "size" in r["missing"]
