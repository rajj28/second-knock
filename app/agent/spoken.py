"""Where the talk around an address begins and ends.

"bhaiya dhyan dena kutta hai, flat 302 sai residency aur haan cash ready rakhunga": the word lists of words.py know what a customer can mean,
but nobody can list everything people say beside their address. The words they say it with are few, though, and hardly ever a part of a name.
"""
import re
from pathlib import Path

from app.agent.text import plain

SPOKEN = frozenset(plain(word).strip() for line in (Path(__file__).parent / "spoken_words.txt").read_text(encoding="utf8").splitlines()
                   if not line.startswith("#") for word in line.split())

# Small words that stand in names too ("Bank of Baroda", "Chandni Chowk ka Tila"). They are talk only beside other talk.
WEAK = frozenset("""of and the in on at by to for from with my our a an ka ke ki ko ne me mein mai pe par la le se ek hi bhi ya or as so s t m
का के की को ने में पे पर से एक भी ही और या ல லே ஒரு""".split())

# These say something about the words beside them ("not 12", "remove Lake Road"). address.py reads them first.
ABOUT_THE_REST = frozenset("""not no nahi nahin nhi nai na mat without instead remove delete erase hatao hata hatado nikal nikalo wrong galat glt incorrect old purana correct right sahi
नहीं नही नई मत हटाओ हटा निकाल निकालो गलत ग़लत पुराना सही illa illai vendam venam eduthudunga thappu தப்பு தவறு இல்ல இல்லை வேண்டாம் வேணாம் எடுங்க எடுத்துடுங்க நீக்குங்க பழைய சரியான
change changed badlo badal बदल बदलो மாத்துங்க maathunga add jodo जोड़ो சேருங்க""".split())


def parts(tokens: list, chunk: list) -> list[list]:
    """The chunk without its runs of two or more spoken words: "near Ratnadeep [aur haan cash ready rakhunga]"."""
    if any(tokens[place] in ABOUT_THE_REST for place in chunk):
        return [chunk]
    talk = [tokens[place] in SPOKEN for place in chunk]
    found, start, place = [], 0, 0
    while place < len(chunk):
        if not talk[place]:
            place += 1
            continue
        end, spoken = place, 0
        while end < len(chunk) and (talk[end] or tokens[chunk[end]] in WEAK):
            spoken += talk[end]
            end += 1
        if spoken > 1:
            while place > start and tokens[chunk[place - 1]] in WEAK:
                place -= 1
            found.append(chunk[start:place])
            start = end
        place = end
    return [part for part in found + [chunk[start:]] if part]


def without_talk(tokens: list, places: list, names_a_place) -> list:
    """The part of these words that is the address. names_a_place(place): a number, "road", "nagar"."""
    talk = [tokens[place] in SPOKEN for place in places]
    if not any(talk):
        return places
    known = [names_a_place(place) for place in places]
    if not any(known):
        return []
    first, last = known.index(True), len(known) - known[::-1].index(True)
    start = max((number + 1 for number in range(first) if talk[number]), default=0)
    while start and start < first and tokens[places[start]] in WEAK:
        start += 1
    end = next((number for number in range(last, len(places)) if talk[number]), len(places))
    while last < end < len(places) and tokens[places[end - 1]] in WEAK:
        end -= 1
    return places[start:end]


def name_only(tokens: list, places: list) -> list:
    """The name of a landmark, up to the first word that is talk: "ratnadeep supermarket [aur haan ...]"."""
    talk = [tokens[place] in SPOKEN for place in places]
    start = next((number for number, spoken in enumerate(talk) if not spoken and tokens[places[number]] not in WEAK), None)
    if start is None:
        return []
    end = next((number for number in range(start, len(places)) if talk[number]), len(places))
    while end < len(places) and end > start + 1 and tokens[places[end - 1]] in WEAK:
        end -= 1
    return places[start:end]
