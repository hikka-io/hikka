from . import constants as summary_constants
from collections import Counter
from bisect import bisect_left


# Share of values below given one, equal values share lowest rank
def percent_rank(sorted_values, value):
    if len(sorted_values) < 2:
        return 0

    return round(
        bisect_left(sorted_values, value) / (len(sorted_values) - 1), 2
    )


# Readers who completed something and came back on several days
def is_ranked(stats, reader):
    active_days = stats.get("activity", {}).get("active_days", 0)

    return (
        len(reader["completed"]) >= summary_constants.PERSONA_MIN_COMPLETED
        and active_days >= summary_constants.PERSONA_MIN_ACTIVE_DAYS
    )


# Raw trait values, trait is left out when reader has too little data
def find_traits(stats, reader):
    votes = stats.get("community", {}).get("votes", {})
    edits = stats.get("contrib", {}).get("edits", {})
    activity = stats.get("activity", {})
    scores = stats.get("scores", {})
    gems = stats.get("gems", {})

    favourites = reader["collections"]["favourites"]
    accepted = edits.get("accepted", 0)
    traits = {}

    if scores.get("compared", 0) >= summary_constants.CRITIC_MIN_TITLES:
        traits["critic"] = {"value": scores["mean_gap"]}

    if gems:
        traits["gems"] = {"value": gems["count"]}

    if (
        accepted >= summary_constants.MAKER_MIN_EDITS
        or reader["collections"]["public"]
    ):
        traits["maker"] = {
            "value": accepted + favourites,
            "edits": accepted,
            "favourites": favourites,
        }

    actions = sum(sum(row) for row in activity.get("heatmap", []))

    if actions >= summary_constants.NIGHT_MIN_ACTIONS:
        traits["night"] = {"value": activity["night_share"]}

    if votes.get("received", 0) >= summary_constants.VOICE_MIN_VOTES:
        traits["voice"] = {"value": votes["received"]}

    genres = len(stats.get("taste", {}).get("genres", []))
    extra_types = max(len(reader["types"]) - 1, 0)

    traits["marathon"] = {"value": activity.get("streak", {}).get("length", 0)}
    traits["breadth"] = {
        "value": genres + summary_constants.BREADTH_TYPE_BONUS * extra_types
    }

    return traits


# Strict and generous readers both rank by distance from community
def rank_value(key, trait):
    return abs(trait["value"]) if key == "critic" else trait["value"]


# Ties between percentiles keep trait order
def find_persona(traits, ranked_values):
    ranked = [
        {"key": key}
        | traits[key]
        | {
            "percentile": percent_rank(
                ranked_values[key], rank_value(key, traits[key])
            )
        }
        for key in summary_constants.TRAITS
        if key in traits
    ]

    strongest = sorted(ranked, key=lambda trait: -trait["percentile"])

    persona_type = None
    suffix = None

    if strongest[0]["percentile"] >= summary_constants.TYPE_MIN_PERCENTILE:
        persona_type = strongest[0]["key"]

        if (
            strongest[1]["percentile"]
            >= summary_constants.SUFFIX_MIN_PERCENTILE
        ):
            suffix = strongest[1]["key"]

    badges = [
        trait["key"]
        for trait in strongest
        if trait["key"] not in [persona_type, suffix]
        and trait["percentile"] >= summary_constants.BADGE_MIN_PERCENTILE
    ]

    return {
        "traits": ranked,
        "type": persona_type,
        "suffix": suffix,
        "badges": badges,
    }


# Traits ranked among readers who have them, rarity of type and suffix pair
def summarize_personas(reader_traits):
    ranked_values = {
        key: sorted(
            rank_value(key, traits[key])
            for traits in reader_traits.values()
            if key in traits
        )
        for key in summary_constants.TRAITS
    }

    personas = {
        user_ref: find_persona(traits, ranked_values)
        for user_ref, traits in reader_traits.items()
    }

    pairs = Counter(
        (persona["type"], persona["suffix"]) for persona in personas.values()
    )

    for persona in personas.values():
        persona["rarity"] = round(
            pairs[(persona["type"], persona["suffix"])] / len(personas), 4
        )

    return personas
