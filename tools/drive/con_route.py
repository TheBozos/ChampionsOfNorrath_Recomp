"""Runs a route: a list of steps the bot plays in order in one game, one checkpoint a step."""
import argparse
import os

from con_bot import Bot, Stuck
from con_drive import Ended, Game

CHEATS = {'CON_INVULNERABLE': '1', 'CON_ONE_HIT_KILL': '1'}
NORMAL = {f'CON_{key}': '' for key in ('INVULNERABLE', 'ONE_HIT_KILL', 'GOLD', 'EXPERIENCE',
                                       'INFINITE_MANA', 'DEBUG_MENU', 'WARP')}
ATTEMPTS = 3


def play(bot, step):
    """Plays a step. When the bot gets stuck it starts the step over from where it stands, in the same game."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return step(bot)
        except Stuck as error:
            if attempt == ATTEMPTS:
                raise
            print(f'  {step.__name__} again: {error}', flush=True)
            bot.release(2)
            bot.settle()
            for remembered in (bot.avoid, bot.doors, bot.walls, bot.dead_ends, bot.smashed, bot.spared):
                remembered.clear()


def leave(bot, target, level, limit):
    """Uses an exit; some take the player along as soon as it is close enough."""
    here = bot.snapshot.level()
    bot.poke(target, limit=limit)
    if bot.look().level() == here:
        bot.travel(level)
    bot.settle()
    if not bot.snapshot.level().startswith(level):
        raise RuntimeError(f'expected exit to {level}, arrived in {bot.snapshot.level()}')


def leave_by(bot, action, level, limit=12000):
    leave(bot, bot.find(kind='PushTrigger', tag=('action', action))[0], level, limit)


def trigger(bot, script, limit=12000, dialog=None):
    bot.enter(bot.find(kind='Trigger', tag=('t', script))[0], limit=limit, dialog=dialog)


def walk_out(bot, script, level, limit=12000):
    """Leaves through an exit that takes whoever walks into it."""
    trigger(bot, script, limit)
    if not bot.look().level().startswith(level):
        bot.travel(level)
    bot.settle()


def jump(bot, level, limit=12000):
    """Uses the level's jump gate that leads to `level`, unless standing near it was enough."""
    if bot.snapshot.level().startswith(level):
        return
    gate = bot.find(kind='JumpGate', tag=('destination', level)) or bot.find(kind='JumpGate')
    here = bot.snapshot.level()
    bot.poke(gate[0], limit=limit)
    if bot.look().level() == here:
        bot.choose_gate(level)
        bot.travel(level)
    bot.settle()


def lying(bot, item):
    return [o for o in bot.find(kind='ItemProp') if o.item == item]


def take(bot, item, limit=40000):
    """Picks up every quest item of this kind lying in the level."""
    assert lying(bot, item)
    while lying(bot, item):
        me = bot.me()
        bot.poke(min(lying(bot, item), key=lambda o: o.distance(me.x, me.y)), limit=limit)
        bot.wait(30)
        bot.settle()


def main(name, steps, start=None):
    """The command line of the route `name`: STATES_DIR [--from N] [--to N] [--survey]. A run from step N loads the
    checkpoint of step N-1 from STATES_DIR, and step 0 loads `start`, the last checkpoint of the route before it."""
    parser = argparse.ArgumentParser()
    parser.add_argument('states')
    parser.add_argument('--from', dest='first', type=int, default=0)
    parser.add_argument('--to', dest='last', type=int, default=len(steps) - 1)
    parser.add_argument('--survey', action='store_true', help='describe the level the last step ends in')
    parser.add_argument('--no-cheats', action='store_true',
                        help='disable all cheats and keep checkpoints in the normal subdirectory')
    arguments = parser.parse_args()
    if arguments.no_cheats:
        arguments.states = os.path.join(arguments.states, 'normal')
    if not 0 <= arguments.first <= arguments.last < len(steps):
        parser.error(f'choose an ordered range of steps from 0 to {len(steps) - 1}')
    checkpoint = lambda n: os.path.join(arguments.states, f'{name}_{n:02d}_{steps[n].__name__}.state')
    source = checkpoint(arguments.first - 1) if arguments.first else start and os.path.join(arguments.states, start)
    if source and not os.path.isfile(source):
        parser.error(f'missing checkpoint: {source}')
    run_dir = os.path.join(arguments.states, 'run')
    os.makedirs(run_dir, exist_ok=True)
    with Game(os.environ['CON_DRIVE_EXE'], os.environ['CON_DRIVE_ELF'], os.environ['CON_DRIVE_ISO'], run_dir,
              load_state=source, environment=NORMAL if arguments.no_cheats else CHEATS) as game:
        bot = Bot(game, os.environ['CON_DRIVE_ELF'], run_dir)
        for n in range(arguments.first, arguments.last + 1):
            start = game.frame
            print(f'step {n} {steps[n].__name__}: from frame {start} in {bot.snapshot.level()}', flush=True)
            try:
                if n or source:
                    bot.settle()
                play(bot, steps[n])
            except (Ended, BrokenPipeError):
                raise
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
