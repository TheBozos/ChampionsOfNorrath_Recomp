"""Normal combat and card persistence from boot, or local co-op through the first shared quest."""
import argparse
from collections import deque
import math
import os
from pathlib import Path
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from con_bot import Bot
from con_drive import Game
from con_game import stick_toward
import con_route
from routes import act1, coop

NORMAL = {f'CON_{key}': '' for key in ('INVULNERABLE', 'ONE_HIT_KILL', 'GOLD', 'EXPERIENCE',
                                       'INFINITE_MANA', 'DEBUG_MENU', 'WARP')}
HUNT = 'vanquish9a8e'
ARMOR = 'upgrade2502'


class PartyGame(Game):
    leader = None

    def follow(self, bot):
        self.leader = bot
        self.trail = deque(maxlen=80)
        self.level = None

    def follower_stick(self, snapshot, lead, follower, lx, ly):
        if not follower.object or not lead.object or snapshot.busy():
            return 128, 128
        dx, dy = lead.x - follower.x, lead.y - follower.y
        distance = math.hypot(dx, dy)
        if distance <= 68:
            return lx, ly
        if distance > 125 and self.trail:
            here = (follower.x, follower.y, follower.z)
            near = min(range(len(self.trail)), key=lambda i: math.dist(here, self.trail[i]))
            tx, ty, _ = self.trail[min(near + 2, len(self.trail) - 1)]
            dx, dy = tx - follower.x, ty - follower.y
        return stick_toward(snapshot.camera_yaw(), dx, dy)

    def pad(self, buttons=(), lx=128, ly=128, rx=128, ry=128, player=0):
        super().pad(buttons, lx, ly, rx, ry, player)
        if self.leader is None or player:
            return
        snapshot = self.leader.snapshot
        party = snapshot.players()
        if snapshot.level() != self.level:
            self.level = snapshot.level()
            self.trail.clear()
        if party and party[0].object and not snapshot.busy():
            point = (party[0].x, party[0].y, party[0].z)
            if not self.trail or math.dist(point, self.trail[-1]) >= 30:
                self.trail.append(point)
        for slot, follower in enumerate(party[1:], 1):
            x, y = self.follower_stick(snapshot, party[0], follower, lx, ly)
            super().pad(buttons, x, y, rx, ry, slot)


def boot(folder, card):
    return PartyGame(os.environ['CON_DRIVE_EXE'], os.environ['CON_DRIVE_ELF'], os.environ['CON_DRIVE_ISO'],
                     folder, arguments=['--card-dir', str(card)], environment=NORMAL)


def check_party(bot, count, quest):
    party = bot.look().players()
    assert len(party) == count and len({p.object for p in party}) == count
    for p in party:
        print(f'{bot.game.frame} {bot.snapshot.level()} P{p.slot + 1} level {p.level}, {p.experience} XP, '
              f'{p.health:.1f} HP, quests {p.quests()}', flush=True)
        assert p.object and not p.dead and p.health > 0
        if quest:
            assert quest in p.quests()
        if quest != HUNT:
            assert p.experience > 0 and HUNT not in p.quests()


def enter_faydark(bot, count):
    con_route.play(bot, act1.kelethin_exit)
    bot.release(3)
    con_route.play(bot, act1.faydark1_scene)
    check_party(bot, count, ARMOR)


def multiplayer(folder, count):
    with boot(folder, folder / 'cards') as game:
        coop.start(game, count)
        bot = Bot(game, os.environ['CON_DRIVE_ELF'], folder)
        game.follow(bot)
        con_route.play(bot, act1.kelethin_guard)
        bot.release(3)
        check_party(bot, count, HUNT)
        con_route.play(bot, act1.kelethin_goblins)
        bot.release(3)
        check_party(bot, count, None)
        enter_faydark(bot, count)


def resurrection(bot):
    bot.settle()
    maximum = bot.me().health_max
    enemy = bot.monsters()[0]
    bot.goto(enemy.x, enemy.y, enemy.z, 60, fight=False, until=lambda: bot.me().health < maximum)
    hurt = False
    for _ in range(100):
        bot.release(90)
        bot.look()
        p = bot.me()
        hurt |= 0 < p.health < maximum
        if p.dead:
            break
    assert hurt and p.dead and p.health <= 0, 'expected damage and death'
    print(f'{bot.game.frame} died at {p.health:.1f} HP', flush=True)
    bot.release(722)
    bot.settle()
    check_party(bot, 1, HUNT)
    assert bot.snapshot.level() == 'kelethin' and bot.me().health == maximum


def progress(bot):
    p = bot.me()
    return dict(area=bot.snapshot.level(), name=bot.snapshot.text(p.record, 32), level=p.level, xp=p.experience,
                gold=p.gold, max_hp=p.health_max, quests=p.quests(), guard=bot.flag('ke_talkedToGuard'),
                completed=bot.flag('ke_goblinQuestDone'))


def save_game(bot, overwrite=False):
    bot.settle()
    bot.poke(bot.find(kind='Savepoint')[0])
    bot.release(150)
    bot.look()
    expected = progress(bot)
    bot.tap('CROSS', 6, 240)
    if overwrite:
        bot.tap('CROSS', 6, 160)
    bot.tap('CROSS', 6, 160)
    return expected


def load_game(bot, expected):
    game = bot.game
    for frame, button, held in act1.NEW_GAME[:5]:
        game.run(frame - game.frame)
        game.press(button, held, 0)
    game.run(870 - game.frame)
    bot.tap('DOWN', 6, 45)
    bot.tap('CROSS', 6, 200)
    bot.tap('CROSS', 6, 215)
    bot.settle()
    loaded = progress(bot)
    assert loaded == expected, (loaded, expected)
    print('Restored', loaded, flush=True)


def solo(folder):
    card = folder / 'original'
    with boot(folder / 'start', card) as game:
        bot = Bot(game, os.environ['CON_DRIVE_ELF'], folder / 'start')
        act1.new_game(bot)
        bot.release(2)
        act1.kelethin_guard(bot)
        bot.release(3)
        resurrection(bot)
        active = save_game(bot)

    slot = Path('mc0/BASLUS-20565/BASLUS-20565_slot0')
    first = (card / slot).read_bytes()
    assert first, 'empty game save'
    existing = folder / 'existing'
    shutil.copytree(card, existing)
    with boot(folder / 'resume', existing) as game:
        bot = Bot(game, os.environ['CON_DRIVE_ELF'], folder / 'resume')
        load_game(bot, active)
        check_party(bot, 1, HUNT)
        con_route.play(bot, act1.kelethin_goblins)
        bot.release(3)
        check_party(bot, 1, None)
        assert bot.me().level > active['level']
        completed = save_game(bot, overwrite=True)

    updated = (existing / slot).read_bytes()
    assert updated and updated != first, 'slot did not update'
    with boot(folder / 'continue', existing) as game:
        bot = Bot(game, os.environ['CON_DRIVE_ELF'], folder / 'continue')
        load_game(bot, completed)
        check_party(bot, 1, None)
        enter_faydark(bot, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--players', type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    args.directory.mkdir(parents=True)
    if args.players == 1:
        solo(args.directory)
    else:
        multiplayer(args.directory, args.players)


if __name__ == '__main__':
    main()
