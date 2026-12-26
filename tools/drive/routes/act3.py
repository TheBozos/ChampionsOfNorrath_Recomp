"""Act III played by the bot, one checkpoint a step, from the last checkpoint of act2.py: act3.py STATES_DIR
[--from N] [--to N]."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import con_route  # noqa: E402
from con_route import jump, leave_by, lying, take, trigger, walk_out  # noqa: E402


def beachhub_davel(bot):
    if not bot.flag('bh_talkedtoDavel'):
        bot.talk(bot.find(name='davel')[0], wanted={'setvce93'})
    assert bot.flag('bh_talkedtoDavel') and 'obtaint78ae' in bot.me().quests()


def beachhub_caves(bot):
    leave_by(bot, 'newWorld8e12', 'islcaves', limit=20000)


def rondo_ambush(bot):
    trigger(bot, 'callScriabde', limit=20000)
    bot.talk(bot.find(name='rondo')[0], wanted={'callScri4c9d', 'callScric1b9'})
    bot.hunt(lambda: bot.flag('is_savedRondo'), match=lambda monster: monster.name == 'darkelf', limit=20000)


def rondo_portal(bot):
    trigger(bot, 'callScri2afb', limit=20000)
    jump(bot, 'kerriel')


def kerriel_mermaid(bot):
    trigger(bot, 'callScri5fe6', limit=20000, dialog={'setvaf74'})
    if not bot.flag('ki_metKerriel'):
        bot.talk(bot.find(name='mermaid')[0], wanted={'setvaf74'})
    assert 'findacd51d' in bot.me().quests()


def kerriel_caves(bot):
    if 'kerriel' not in bot.snapshot.unlocked_gates():
        gate = bot.find(kind='JumpGate')[0]
        bot.goto(gate.x, gate.y, gate.z, 36.0, until=lambda: 'kerriel' in bot.snapshot.unlocked_gates())
        bot.settle()
        assert 'kerriel' in bot.snapshot.unlocked_gates()
    entrances = bot.find(kind='PushTrigger', tag=('action', 'newWorldea33'))
    cave = min(entrances, key=lambda o: abs(o.z - bot.floor_at(o.x, o.y, o.z)))
    con_route.leave(bot, cave, 'islcaves', limit=30000)


def caves_island2(bot):
    leave_by(bot, 'newWorld557', 'island2', limit=30000)


def island2_babik(bot):
    trigger(bot, 'callScri3a3c', limit=20000, dialog={'callScri4924'})
    if not bot.flag('is_onSlaverQuest'):
        bot.talk(bot.find(name='g_naviga')[0], wanted={'callScri4924'})
    assert 'killthe4646' in bot.me().quests()


def clean(bot, name, flag, value=1):
    bot.hunt(lambda: bot.flag(flag) == value, match=lambda monster: monster.name == name, limit=40000)


def island2_slavers(bot):
    clean(bot, 'slaver', 'is_islandclean')


def island2_cave2(bot):
    leave_by(bot, 'newWorldf626', 'islcaves', limit=20000)
    clean(bot, 'slaver2', 'is_slaver2count', 9)


def island2_cave4(bot):
    leave_by(bot, 'newWorldff72', 'islcaves', limit=20000)
    clean(bot, 'slaver4', 'is_slaver4count', 12)


def island2_cage(bot):
    bot.talk(bot.find(name='g_naviga')[0], wanted={'callScri9f12'}, limit=20000)
    bot.await_flag('is_babikHome')


def island2_portal(bot):
    jump(bot, 'beachhub', limit=20000)


def beachhub_shell(bot):
    bot.talk(bot.find(name='g_naviga')[0], wanted={'if3411'})
    bot.await_flag('sweet')


def beachhub_portal(bot):
    jump(bot, 'kerriel', limit=20000)


def kerriel_blessing(bot):
    bot.talk(bot.find(name='mermaid')[0], wanted={'callScric037'}, limit=20000)
    bot.await_flag('ki_gotblessing')


def kerriel_ocean(bot):
    leave_by(bot, 'newWorld79ba', 'oceanc1', limit=30000)


def oceanc1_desert(bot):
    jump(bot, 'desert', limit=40000)


def desert_temple(bot):
    leave_by(bot, 'newWorld2611', 'des2', limit=30000)


def des2_mormaz(bot):
    trigger(bot, 'callScri9578', limit=30000)
    bot.await_flag('mt_metMormaz')


def des2_leave(bot):
    leave_by(bot, 'newWorlda327', 'desert', limit=30000)


def desert_grass(bot):
    jump(bot, 'grass', limit=30000)


def grass_des1(bot):
    gate = bot.find(kind='JumpGate', tag=('destination', 'des1'))[0]
    if gate.z - bot.me().z > 55:
        ramp = bot.ramp_to(gate)
        if ramp:
            for point in ramp:
                bot.goto(*point, limit=16000, exact=True)
            bot.astray = True
            bot.goto(gate.x, gate.y, gate.z, 30, limit=12000, exact=True)
            if not bot.look().level().startswith('des1'):
                bot.travel('des1')
            bot.settle()
            return
    jump(bot, 'des1', limit=30000)


def des1_braziers(bot):
    while not bot.flag('st_UnlockedTemple'):
        me = bot.me()
        lit = [o for o in bot.snapshot.objects() if o.placed == 'DT_Brazier' and o.state == 0]
        brazier = min(lit, key=lambda o: o.distance(me.x, me.y))
        bot.poke(brazier, limit=20000)
        bot.settle()


def des1_leave(bot):
    leave_by(bot, 'newWorlda327', 'desert', limit=30000)


def des2_fight(bot):
    bot.talk(bot.find(name='mumyking')[0], wanted={'callScria158'}, limit=30000)
    bot.hunt(lambda: bot.flag('mt_killedMormaz'), match=lambda monster: monster.name == 'mumyking', limit=20000)


def des2_clouds(bot):
    jump(bot, 'cloudt', limit=30000)


def cloudt_giant(bot):
    trigger(bot, 'callScri9391', limit=30000)
    bot.hunt(lambda: bot.flag('ct_killedGiant'), match=lambda monster: monster.name == 'giant', limit=30000)


def cloudt_lazlo(bot):
    """Walks Lazlo to the portal: he only moves with the player around."""
    bot.await_flag('ct_seenLaztCut')
    if not bot.flag('ct_freedLazlo'):
        bot.talk(bot.find(name='lazlo')[0], wanted={'followPae3c7'}, limit=20000)
    portal = bot.middle(bot.find(kind='Trigger', tag=('t', 'callScri63e6'))[0])
    while not bot.flag('ct_LazloAtPortal'):
        lazlo = bot.find(name='lazlo')[0]
        x, y = portal if lazlo.distance(*portal) < 250 else (lazlo.x, lazlo.y)
        bot.goto(x, y, None, 90.0, limit=6000, until=lambda: bot.flag('ct_LazloAtPortal'))
        bot.wait(60)
        bot.settle()


def cloudt_sea(bot):
    jump(bot, 'frozesea', limit=20000)


def frozesea_raft(bot):
    take(bot, 'raftpart')
    bot.await_flag('fs_fullraft')


def frozesea_lazlo(bot):
    bot.talk(bot.find(name='lazlo')[0], wanted={'changeSw7a26'}, limit=30000)
    bot.await_flag('fs_lazloHome')


def frozesea_bay(bot):
    walk_out(bot, 'newWorld1f16', 'bronzeht', limit=20000)


def bronzeht_raft(bot):
    leave_by(bot, 'callScri172b', 'ocefloor', limit=20000)


def ocefloor_leave(bot):
    leave_by(bot, 'newWorld7cc4', 'oceanc2', limit=40000)


def oceanc2_horn(bot):
    bot.hunt(lambda: lying(bot, 'horn'), match=lambda monster: monster.kind == 'SeaMonster', limit=40000)
    take(bot, 'horn')


def oceanc2_portal(bot):
    jump(bot, 'beachhub', limit=20000)


def beachhub_horn(bot):
    bot.talk(bot.find(name='davel')[0], wanted={'removeQu4c76'}, limit=20000)
    if not bot.look().level().startswith('elfhub'):
        bot.travel('elfhub', limit=40000)
    bot.settle()
    assert bot.flag('whichAct') == 4


STEPS = [beachhub_davel, beachhub_caves, rondo_ambush, rondo_portal, kerriel_mermaid, kerriel_caves, caves_island2,
         island2_babik, island2_slavers, island2_cave2, caves_island2, island2_cave4, caves_island2, island2_cage,
         island2_portal, beachhub_shell, beachhub_portal, kerriel_blessing, kerriel_ocean, oceanc1_desert,
         desert_temple, des2_mormaz, des2_leave, desert_grass, grass_des1, des1_braziers, des1_leave, desert_temple,
         des2_fight, des2_clouds, cloudt_giant, cloudt_lazlo, cloudt_sea, frozesea_raft, frozesea_lazlo, frozesea_bay,
         bronzeht_raft, ocefloor_leave, oceanc2_horn, oceanc2_portal, beachhub_horn]


def main():
    con_route.main('act3', STEPS, 'act2_35_gnomehub_boat.state')


if __name__ == '__main__':
    main()
