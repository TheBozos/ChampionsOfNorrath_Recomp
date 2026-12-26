"""The whole game played by the bot in one process, from the title screen to the ending: campaign.py STATES_DIR
[--from N] [--to N]. The steps are those of act1.py to act5.py, in order."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from routes import act1, act2, act3, act4, act5  # noqa: E402
import con_route  # noqa: E402

STEPS = [step for act in (act1, act2, act3, act4, act5) for step in act.STEPS]


if __name__ == '__main__':
    con_route.main('campaign', STEPS)
