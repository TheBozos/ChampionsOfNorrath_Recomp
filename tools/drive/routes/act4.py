"""Act IV played by the bot, one checkpoint a step, from the last checkpoint of act3.py: act4.py STATES_DIR
[--from N] [--to N]."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import con_route  # noqa: E402
from con_route import leave_by, take, trigger, walk_out  # noqa: E402


def elfhub_gol(bot):
    bot.talk(bot.find(name='gol')[0], wanted={'setvada1', 'setvafbf', 'addQuest3f83', 'addQuestac2'}, limit=20000)
    assert 'gathertc95' in bot.me().quests()


def trinkets(bot):
    take(bot, 'trinketpart')


def elfhub_katone(bot):
    leave_by(bot, 'setEntra28ce', 'khathuun', limit=20000)


def katone_leave(bot):
    """Comes out on the terrace of the elves' town, where the second tunnel starts."""
    leave_by(bot, 'setEntrae878', 'elfhub', limit=40000)


def elfhub_kattwo(bot):
    leave_by(bot, 'setEntra23cf', 'khathuun', limit=20000)


def kattwo_leave(bot):
    leave_by(bot, 'setEntra2e95', 'elfhub', limit=40000)


def elfhub_stairs(bot):
    """Lowers the stairs from the terrace to the rest of the town."""
    me = bot.me()
    stairs = min((o for o in bot.find(kind='AutoProp') if o.tags.get('lumpname') == 'ehubanim'),
                 key=lambda o: o.distance(me.x, me.y)).address

    def lowered():
        return any(o.address == stairs and o.state for o in bot.look().objects())

    bot.goto(-1300, -684, 45, 20.0, limit=20000, until=lowered)
    if not lowered():
        bot.poke(next(o for o in bot.find(kind='AutoProp') if o.address == stairs))
    bot.wait(180)
    assert lowered()
    bot.settle()


def elfhub_katnn(bot):
    leave_by(bot, 'setEntrac08b', 'khathuun', limit=20000)


def katnn_leave(bot):
    leave_by(bot, 'setEntra78da', 'elfhubn', limit=40000)


def elfhubn_katne(bot):
    leave_by(bot, 'setEntra286f', 'khathuun', limit=20000)


def katne_leave(bot):
    leave_by(bot, 'setEntra1962', 'elfhub', limit=40000)


def elfhub_shard(bot):
    bot.talk(bot.find(name='gol')[0], wanted={'callScri1b2c', 'callScri6550', 'setvdf3a'}, limit=30000)
    bot.await_flag('eh_finishedGolQuest')


def elfhub_arena(bot):
    if not bot.flag('eh_seenDoors'):
        trigger(bot, 'if187', limit=20000)
        bot.await_flag('eh_seenDoors')
    walk_out(bot, 'ifdbe3', 'arena1', limit=20000)


def arena1_beast(bot):
    bot.hunt(lambda: bot.flag('eh_killedBeast'), limit=60000)


def arena1_leave(bot):
    leave_by(bot, 'setEntra9711', 'elfhub', limit=20000)


def elfhub_gate(bot):
    bot.poke(bot.find(kind='PushTrigger', tag=('action', 'callScri1d9f'))[0], limit=20000)
    bot.await_flag('eh_opendhate')


def elfhub_garden(bot):
    leave_by(bot, 'newWorld35ce', 'garden', limit=20000)


def garden_fall(bot):
    walk_out(bot, 'callScri19ac', 'airhub', limit=60000)
    assert bot.flag('whichAct') == 5


STEPS = [elfhub_gol, elfhub_katone, trinkets, katone_leave, trinkets, elfhub_kattwo, trinkets, kattwo_leave,
         elfhub_stairs, elfhub_katnn, trinkets, katnn_leave, trinkets, elfhubn_katne, trinkets, katne_leave,
         elfhub_shard, elfhub_arena, arena1_beast, arena1_leave, elfhub_gate, elfhub_garden, garden_fall]


def main():
    con_route.main('act4', STEPS, 'act3_40_beachhub_horn.state')


if __name__ == '__main__':
    main()
