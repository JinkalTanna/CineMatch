"""Build the bundled fictional catalog, without modifying accounts."""
import json

from config import ROOT

ROWS = [
    ("movie", "The Quiet Orbit", "Science Fiction|Adventure", "en", "2025", "orbit",
     "A survey pilot follows a signal into a remote valley beneath a ringed planet. The expedition finds a habitat that remembers everyone who came before.", "expedition|deep space|discovery|first contact"),
    ("movie", "The Last Signal", "Science Fiction|Mystery", "en", "2024", "signal",
     "On a silent deep-space relay, an engineer decodes messages from a crew that has never launched.", "deep space|investigation|first contact"),
    ("tv", "Parallel City", "Thriller|Science Fiction", "ko", "2025", "parallel",
     "Two detectives trade cases across parallel versions of Seoul when a train arrives with passengers who don't exist.", "parallel worlds|investigation|chase"),
    ("movie", "Saltwater Requiem", "Drama|Mystery", "fr", "2023", "water",
     "An ocean archivist returns home and finds a drowned piano with a letter her father never sent.", "grief|hometown|investigation"),
    ("tv", "Neon Horizon", "Adventure|Science Fiction", "ja", "2024", "horizon",
     "A young navigator leaves a floating city to guide a crew through an aurora that changes the maps overnight.", "expedition|exploration|friendship"),
    ("movie", "Midnight Bloom", "Romance|Drama", "en", "2025", "bloom",
     "Two florists on opposite sides of a night market realize their rival stalls are keeping both businesses alive.", "second chance|romantic comedy|small town"),
    ("movie", "Ashes of Summer", "Drama|History", "es", "2022", "cinema",
     "Siblings rebuild their cinema after a fire and discover a reel that changes the story of their hometown.", "hometown|reconciliation|resilience"),
    ("tv", "Paper Lanterns", "Comedy|Family", "hi", "2025", "lantern",
     "An extended family mistakes a family reunion for a neighborhood festival and decides to run both at once.", "celebration|friendship|cooking"),
    ("movie", "Sunday at Six", "Comedy|Romance", "gu", "2021", "kitchen",
     "At a weekly cooking class, a retired teacher and her old debating rival form an unlikely team.", "cooking|second chance|small town"),
    ("tv", "Saffron Courtyard", "Drama|Family", "hi", "2023", "lantern",
     "A family runs a courtyard café while each generation tries to write the same recipe book.", "cooking|hometown|reconciliation"),
    ("movie", "The Glass Heist", "Crime|Thriller", "ta", "2025", "city",
     "A crew breaks into a mirrored museum to trade a stolen sculpture for the original before dawn.", "heist|chase|friendship"),
    ("tv", "Map of Tides", "Documentary|Adventure", "ml", "2024", "water",
     "A survey team documents how fishing communities adapt to the changing shoreline.", "exploration|discovery|resilience"),
    ("movie", "Cloud Postal Service", "Animation|Family", "ja", "2022", "orbit",
     "A courier apprentice delivers letters to towns hidden on top of clouds and learns to read the weather.", "coming of age|friendship|exploration"),
    ("tv", "Archive of Rain", "Documentary|History", "en", "2020", "water",
     "Restored weather journals trace how three communities rebuilt after record floods.", "history|resilience|discovery"),
    ("movie", "The Brass Compass", "Adventure|Fantasy", "te", "2024", "cabin",
     "A clockmaker borrows a compass that points to the places its owner is afraid to visit.", "expedition|exploration|coming of age"),
    ("tv", "The Violet Hour", "Mystery|Thriller", "ko", "2022", "neon",
     "A radio host hears callers describe crimes that won't take place until the same hour tomorrow.", "investigation|chase|parallel worlds"),
    ("movie", "Small Wins", "Documentary|Drama", "en", "2024", "cinema",
     "An amateur track club rebuilds a public running lane and trains for its first relay together.", "biography|resilience|friendship"),
    ("tv", "Friends of the Orchard", "Comedy|Family", "fr", "2021", "kitchen",
     "Four friends return to their hometown to rescue an orchard by opening the world's smallest roadside café.", "small town|cooking|hometown"),
    ("movie", "Six Minutes to Dawn", "Action|Thriller", "en", "2020", "parallel",
     "A railway electrician races a runaway night train toward a turnout she once wired herself.", "chase|resilience"),
    ("tv", "Starlight Workshop", "Animation|Fantasy", "es", "2023", "horizon",
     "Three children apprentice with a maker who repairs constellations that fall out of the sky.", "friendship|discovery|coming of age"),
]


def main():
    counts = {"movie": 0, "tv": 0}
    data = []
    for index, (kind, title, genres, lang, year, art, overview, keywords) in enumerate(ROWS):
        counts[kind] += 1
        data.append(dict(
            tmdb_id=counts[kind], content_type=kind, title=title, art=art,
            genres=genres.split("|"), original_language=lang, release_date=f"{year}-05-16",
            overview=overview, keywords=keywords.split("|"), vote_average=round(8.8 - index * .11, 1),
            vote_count=600 - index * 17, popularity=100 - index * 4,
            runtime=108 + index if kind == "movie" else None,
            seasons=2 if kind == "tv" else None, episodes=16 if kind == "tv" else None,
            tagline="Some signals are meant to be followed." if index == 0 else "",
        ))
    path = ROOT / "data/demo/catalog.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(data)} fictional titles.")


if __name__ == "__main__":
    main()
