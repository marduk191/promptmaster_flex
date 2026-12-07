import sys
sys.path.insert(0, r"L:/hermes/home/skills/wildcard-prompt-forge/scripts")
from wildcard_search import suggest_for_subject, load_index

index = load_index(r"L:/hermes/home/cache/scratch/wildcard_index.json")
results = suggest_for_subject(index, "duck", limit=3)
for r in results:
    print(r)
