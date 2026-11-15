from backend.engine.load_tournament_from_json import load_tournament_from_json
from backend.engine.pair_round import pair_round

# Load tournament
state = load_tournament_from_json("Schach im Schacht Weihnachtsturnier_After Round 4.json")

# Generate round 5 pairings
pairings = pair_round(state)

# Print results
for pairing in pairings:
    print(pairing)