"""Act V played by the bot, one checkpoint a step, from the last checkpoint of act4.py: act5.py STATES_DIR
[--from N] [--to N]."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import con_route  # noqa: E402
from con_route import jump, leave_by, trigger  # noqa: E402


def airhub_gate(bot):
    """Natasla opens the way to the Plane of Hate."""
    for _ in range(4):
        if bot.snapshot.level().startswith('hate'):
            break
        bot.talk(bot.find(name='natasla')[0], wanted={'changeSw15d0'}, limit=20000)
        bot.wait(120)
        bot.settle()
    if not bot.snapshot.level().startswith('hate1'):
        bot.travel('hate1')
    bot.settle()


def airhub_portal(bot):
    jump(bot, 'hate4', limit=20000)


def hate1_minion(bot):
    if not bot.flag('hp_doorcheck'):
        trigger(bot, 'door', limit=40000)
    if not bot.flag('hp_sawminion'):
        trigger(bot, 'minion', limit=20000)
    bot.hunt(lambda: bot.flag('hp_minionDead'), limit=40000)


def hate1_leave(bot):
    """Use the gate once so the game's checkpoint keeps it when every soul dies."""
    if bot.snapshot.level().startswith('hate1'):
        leave_by(bot, 'newWorld8f15', 'hate4', limit=40000)
    if bot.snapshot.level().startswith('hate4'):
        jump(bot, 'airhub', limit=20000)
    airhub_portal(bot)


def hate4_souls(bot):
    leave_by(bot, 'newWorld154e', 'hate2', limit=20000)


def hate2_souls(bot):
    """Leads the souls to the pool. When they all die the game goes back to where they were met."""
    while not (bot.snapshot.level().startswith('hate2') and bot.flag('hp_unlockAirDoor')):
        if bot.snapshot.level().startswith('hate4'):
            hate4_souls(bot)
        gathering = bot.find(kind='Trigger', tag=('t', 'callScri7ff5'))[0]
        bot.escort('Soul', *bot.middle(gathering), limit=60000,
                   done=lambda: bot.flag('hp_unlockAirDoor') or not bot.snapshot.level().startswith('hate2'))
    leave_by(bot, 'newWorld2d91', 'airhub', limit=20000)


def farewell(bot):
    """Waits for the souls to fade: they stand around Natasla until then."""
    bot.await_flag('hp_soulsAlive', 0)
    bot.wait(300)
    bot.settle()


def airhub_souls(bot):
    """Leads more souls out, until there are enough of them to break the barrier."""
    while True:
        if bot.snapshot.level().startswith('airhub'):
            farewell(bot)
            if bot.flag('ap_freedAllSouls'):
                return
            con_route.play(bot, airhub_portal)
        if bot.snapshot.level().startswith('hate4'):
            con_route.play(bot, hate4_souls)
        con_route.play(bot, hate2_souls)


def hate4_barrier(bot):
    bot.settle()
    leave_by(bot, 'newWorld491c', 'hate3', limit=20000)


def hate3_seals(bot):
    """Breaks the five seals that hold Firiona."""
    seals = [o for o in bot.find(kind='AutoPropLP') if o.tags.get('breakable')]
    while seals and not bot.flag('hp_sealBroken'):
        me = bot.me()
        seal = min(seals, key=lambda o: o.distance(me.x, me.y))
        seals.remove(seal)
        smash(bot, seal)
    bot.await_flag('hp_sealBroken')


def smash(bot, prop, blows=30):
    count = bot.flag('hp_sealCounter')
    bot.goto(prop.x, prop.y, prop.z, prop.radius + 50.0, limit=6000)
    for _ in range(blows):
        bot.steer(prop.x, prop.y, 0.6, ['CROSS'])
        bot.game.run(4)
        bot.steer(prop.x, prop.y, 0.6)
        bot.game.run(8)
        bot.settle()
        if bot.flag('hp_sealCounter') != count:
            break
    bot.release()


def hate3_firiona(bot):
    trigger(bot, 'callScrib4cf', limit=20000)
    if not bot.snapshot.level().startswith('airhub'):
        bot.travel('airhub')
    bot.settle()


def airhub_weapon(bot):
    if not bot.flag('ap_talkedToFiriona'):
        bot.talk(bot.find(name='firiona')[0], limit=20000)
        bot.await_flag('ap_talkedToFiriona')
    me = bot.me()
    steel = min(bot.find(kind='PushTrigger', tag=('action', 'callScriaefc')), key=lambda o: math.hypot(o.x - me.x, o.y - me.y))
    bot.poke(steel, limit=20000)
    bot.await_flag('ap_gotWeapon')


def airhub_battle(bot):
    """Firiona speaks up unasked once the player has the weapon, and sends the player to Innoruuk."""
    if not bot.snapshot.level().startswith('hate3'):
        bot.travel('hate3')
    bot.settle()


def hate3_innoruuk(bot):
    bot.hunt(lambda: not bot.snapshot.level().startswith('hate3'), limit=60000)
    assert bot.flag('sawFinal2') and bot.flag('whichAct') == -2


STEPS = [airhub_gate, hate1_minion, hate1_leave, hate4_souls, hate2_souls, airhub_souls, airhub_portal,
         hate4_barrier, hate3_seals, hate3_firiona, airhub_weapon, airhub_battle, hate3_innoruuk]


def main():
    con_route.main('act5', STEPS, 'act4_22_garden_fall.state')


if __name__ == '__main__':
    main()
