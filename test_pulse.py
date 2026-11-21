"""Run: python test_pulse.py"""
from common import keyword_tags
from pulse import detect_spikes

# Flat 2% share, then a jump to 10%: only the jump is flagged.
share = [0.02, 0.021, 0.019, 0.02, 0.022, 0.02, 0.10]
assert detect_spikes(share, [20] * 7, [1000] * 7) == [False] * 6 + [True]
# Same jump but too few mentions: not flagged.
assert detect_spikes(share, [5] * 7, [1000] * 7)[-1] is False
# Under 3 weeks of history: never flagged.
assert detect_spikes([0.01, 0.5], [50, 50], [100, 100]) == [False, False]

assert keyword_tags("Game keeps crashing and the FPS is awful") == [1, 1, 0, 0, 0]
assert keyword_tags("They nerfed my favorite gun") == [0, 0, 0, 1, 0]
assert keyword_tags("Easy Anti-Cheat broke my mods") == [0, 0, 0, 0, 1]
print("all tests passed")
