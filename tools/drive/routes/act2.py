"""Act II played by the bot, one checkpoint a step, from the last checkpoint of act1.py: act2.py STATES_DIR
[--from N] [--to N]."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import con_route  # noqa: E402
from con_route import leave_by, trigger  # noqa: E402


def gnomehub_olak(bot):
    bot.talk(bot.find(name='g_olak')[0], wanted={'setvafd6'}, limit=12000)
    if not bot.flag('g_metBuilder'):
        trigger(bot, 'callScri91aa')
    assert bot.flag('g_metOlak') and 'killgiaf51d' in bot.me().quests()


def gnomehub_caves(bot):
    leave_by(bot, 'newWorld715f', 'anthill1', limit=20000)


def anthill1_down(bot):
    leave_by(bot, 'newWorld4e20', 'anthill2', limit=40000)


def anthill2_queen(bot):
    trigger(bot, 'eggsack', limit=30000)
    bot.hunt(lambda: bot.flag('g_killedAntQueen'), match=lambda monster: monster.kind == 'AntQueen', limit=9000)
    assert 'killgiaf51d' not in bot.me().quests()


def anthill2_leave(bot):
    leave_by(bot, 'newWorlda418', 'gnomehub')


def gnomehub_builder(bot):
    bot.talk(bot.find(name='g_boatbu')[0], wanted={'addQuesta8d9'}, limit=20000)
    assert 'helpkole9ea' in bot.me().quests()


def gnomehub_noble(bot):
    bot.talk(bot.find(name='g_nobman')[0], wanted={'setv7280'}, limit=20000)
    assert bot.flag('g_talkedToNoble') and 'returnn8e42' in bot.me().quests()


def gnomehub_lava(bot):
    leave_by(bot, 'newWorld6d3', 'lava2', limit=20000)


def lava2_kol(bot):
    bot.talk(bot.find(name='g_assist')[0], wanted={'setvde5'}, limit=12000)
    assert bot.flag('g_metAss') and 'fixpump7a41' in bot.me().quests()


def lava2_down(bot):
    leave_by(bot, 'newWorld703e', 'lava1')


def lava1_exchanger(bot):
    bot.poke(bot.find(tag=('item', 'exchanger'))[0], limit=12000)
    bot.settle()
    assert not bot.find(tag=('item', 'exchanger'))


def lava1_up(bot):
    leave_by(bot, 'newWorld6d3', 'lava2')


def lava2_pump(bot):
    bot.poke(bot.find(name='pumpswitch')[0], limit=12000)
    bot.await_flag('g_repairedGenerator')
    assert 'fixpump7a41' not in bot.me().quests()


def lava2_wizard(bot):
    trigger(bot, 'callScri63f9')
    bot.await_flag('g_sawWiz')


def lava2_leave(bot):
    leave_by(bot, 'newWorld98c2', 'battle1')


def battle1_tenya(bot):
    trigger(bot, 'callScri7ccb', dialog={'addQuesta694'})
    assert bot.flag('g_metTenya') and 'returntc76' in bot.me().quests()


def battle1_kittens(bot):
    mound = bot.find(kind='Trigger', tag=('t', 'return523c'))[0]
    left, bottom, right, top = bot.snapshot.unpack('4f', mound.address + 0x4C)
    for number in (4, 2, 1, 3, 0):
        if bot.flag(f'kitten{number}'):
            continue
        kitten = bot.find(name=f'kitten{number}')[0]
        bot.goto(kitten.x, kitten.y, kitten.z, 45.0, limit=15000, until=lambda: bot.flag(f'g_fouKit{number}'))
        bot.lead(f'kitten{number}', (left + right) / 2, (bottom + top) / 2, 0.0, done=lambda: bot.flag(f'kitten{number}'))
    for _ in range(4):
        bot.settle(dialog={'removeQue93'})
        if bot.flag('g_returnedDaughter'):
            break
        bot.talk(bot.find(name='g_dauter')[0], wanted={'removeQue93'})
    bot.await_flag('g_returnedDaughter')


def battle1_leave(bot):
    leave_by(bot, 'newWorld8164', 'battle3')


def battle3_army(bot):
    trigger(bot, 'callScria0f1', limit=30000)
    bot.await_flag('s_armycome')


def battle3_knight(bot):
    def match(monster):
        return monster.name == ('undeadknight' if bot.flag('s_deadArmyDead') else 'deadarmy')

    bot.hunt(lambda: bot.flag('s_killedHorsemen'), limit=60000, match=match)


def battle3_leave(bot):
    leave_by(bot, 'setEntraaa72', 'gothic1')


def gothic1_sylea(bot):
    trigger(bot, 'callScri2d3c', limit=20000)
    bot.await_flag('g_metSylea')


def gothic1_shore(bot):
    leave_by(bot, 'newWorlda418', 'gnomehub', limit=20000)


def gnomehub_bloodvine(bot):
    vine = bot.find(tag=('item', 'bloodvine'))[0]
    bot.poke(vine, limit=20000)
    bot.await_flag('g_gotBloodvine')


def gnomehub_forest(bot):
    leave_by(bot, 'setEntra39cc', 'gothic1', limit=20000)


def gothic1_meeting(bot):
    trigger(bot, 'callScriff40', limit=20000)
    bot.await_flag('g_sawMeeting')


def gothic1_canal(bot):
    leave_by(bot, 'setEntradb56', 'gothic2', limit=20000)


def gothic2_drop(bot):
    if not bot.snapshot.level().startswith('nas'):
        bot.enter(bot.find(kind='Trigger', tag=('t', 'callScriadd4'))[0], limit=20000)
    if not bot.snapshot.level().startswith('nas'):
        bot.travel('nas')


def nas_leave(bot):
    leave_by(bot, 'setEntra11f0', 'gothic2', limit=20000)


def gothic2_vanarhost(bot):
    trigger(bot, 'callScrif064', limit=30000)
    bot.hunt(lambda: bot.flag('g_killedVanarhost'), match=lambda monster: monster.name == 'vanarhost', limit=12000)


def gothic2_leave(bot):
    leave_by(bot, 'setEntra93f0', 'gothic1', limit=20000)


def gothic1_cells(bot):
    bot.poke(bot.find(kind='PushTrigger', tag=('action', 'callScri7dc0'))[0], limit=20000)
    bot.await_flag('g_openedCell')


def gothic1_navigator(bot):
    way_out = bot.find(kind='Trigger', tag=('t', 'navExitScript'))[0]
    bot.lead('g_naviga', *bot.middle(way_out), done=lambda: bot.flag('g_exitNav'), limit=60000)


def gnomehub_navigator(bot):
    dock = bot.find(kind='Trigger', tag=('t', 'callScri9fed'))[0]
    bot.lead('g_naviga', *bot.middle(dock), done=lambda: bot.flag('g_broughtNavigator'), limit=40000)


def gnomehub_boat(bot):
    if not bot.flag('g_noBoat'):
        bot.talk(bot.find(name='g_boatbu')[0], wanted={'setv7d9d'})
    bot.talk(bot.find(name='g_nobman')[0], wanted={'setvb2cc'})
    bot.talk(bot.find(name='g_boatbu')[0], wanted={'setv4d14', 'setv4e8f'})
    if not bot.look().level().startswith('beachhub'):
        bot.travel('beachhub', limit=9000)
    bot.settle()
    assert bot.flag('whichAct') == 3


STEPS = [gnomehub_olak, gnomehub_caves, anthill1_down, anthill2_queen, anthill2_leave, gnomehub_builder, gnomehub_noble,
         gnomehub_lava, lava2_kol, lava2_down, lava1_exchanger, lava1_up, lava2_pump, lava2_wizard,
         lava2_leave, battle1_tenya, battle1_kittens, battle1_leave, battle3_army, battle3_knight, battle3_leave,
         gothic1_sylea, gothic1_shore, gnomehub_bloodvine, gnomehub_forest, gothic1_meeting, gothic1_canal,
         gothic2_drop, nas_leave, gothic2_vanarhost, gothic2_leave, gothic1_cells, gothic1_navigator, gothic1_shore,
         gnomehub_navigator, gnomehub_boat]


def main():
    con_route.main('act2', STEPS, 'act1_32_enter_act2.state')


if __name__ == '__main__':
    main()
