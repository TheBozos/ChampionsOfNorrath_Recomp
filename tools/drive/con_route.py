"""Runs a route: a list of steps the bot plays in order in one game, one checkpoint a step."""
import argparse
import os

from con_bot import Bot
from con_drive import Game

CHEATS = {'CON_INVULNERABLE': '1', 'CON_ONE_HIT_KILL': '1'}


def main(name, steps):
    """The command line of the route `name`: STATES_DIR [--from N] [--to N] [--survey]. A run from step N loads the
    checkpoint of step N-1 from STATES_DIR."""
    parser = argparse.ArgumentParser()
    parser.add_argument('states')
    parser.add_argument('--from', dest='first', type=int, default=0)
    parser.add_argument('--to', dest='last', type=int, default=len(steps) - 1)
    parser.add_argument('--survey', action='store_true', help='describe the level the last step ends in')
    arguments = parser.parse_args()
    if not 0 <= arguments.first <= arguments.last < len(steps):
        parser.error(f'choose an ordered range of steps from 0 to {len(steps) - 1}')
    checkpoint = lambda n: os.path.join(arguments.states, f'{name}_{n:02d}_{steps[n].__name__}.state')
    source = checkpoint(arguments.first - 1) if arguments.first else None
    run_dir = os.path.join(arguments.states, 'run')
    os.makedirs(run_dir, exist_ok=True)
    with Game(os.environ['CON_DRIVE_EXE'], os.environ['CON_DRIVE_ELF'], os.environ['CON_DRIVE_ISO'], run_dir,
              load_state=source, environment=CHEATS) as game:
        bot = Bot(game, os.environ['CON_DRIVE_ELF'], run_dir)
        for n in range(arguments.first, arguments.last + 1):
            start = game.frame
            print(f'step {n} {steps[n].__name__}: from frame {start} in {bot.snapshot.level()}', flush=True)
            try:
                if n:
                    bot.settle()
                steps[n](bot)
            except Exception:
                game.pad()
                game.run(2)
                game.save(os.path.join(arguments.states, 'failed.state'))
                me = bot.look().players()[0]
                print(f'step {n} failed at frame {game.frame} in {bot.snapshot.level()} at ({me.x:.0f}, {me.y:.0f}, {me.z:.0f})',
                      flush=True)
                raise
            bot.release(2)
            game.save(checkpoint(n))
            me = bot.look().players()[0]
            print(f'step {n} passed: {game.frame - start} frames, level {me.level}, {me.experience} xp, {me.gold} gold',
                  flush=True)
        if arguments.survey:
            print('\n'.join(bot.survey()), flush=True)
