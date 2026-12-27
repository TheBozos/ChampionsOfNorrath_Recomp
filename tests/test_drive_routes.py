import math
import os
import struct
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools', 'drive'))
import con_game as game
import con_route
from con_bot import Bot, Stuck, ahead
from con_drive import Game
from routes import act1, act2, act3, act4, act5, campaign, coop, levels, playcheck


class ControllerTests(unittest.TestCase):
    def test_press_releases_the_same_controller(self):
        client = Game.__new__(Game)
        client.command = Mock()
        client.run = Mock()
        client.press('CROSS', player=2, ly=255)
        self.assertEqual(client.command.call_args_list, [call('pad 2 4000 128 255 128 128'), call('pad 2 0 128 128 128 128')])

    def test_calls_share_one_frame_and_keep_result_order(self):
        client = Game.__new__(Game)
        client.frame = 10
        client.command = Mock(return_value='result 10 2.5 a -3')
        self.assertEqual(client.calls([(0x1010, 0x22, b'abc'), (0x1234, 2.0)]), [(16, 2.5), (10, -3.0)])
        client.command.assert_called_once_with('call 1010 22 @616263;1234 f2.0')
        self.assertEqual(client.frame, 11)

    def test_missing_call_does_not_shift_the_remaining_results(self):
        client = Game.__new__(Game)
        client.frame = 10
        client.command = Mock(return_value='result none 0 a -3')
        with self.assertRaises(RuntimeError):
            client.calls([(0x1,), (0x1234,)])
        self.assertEqual(client.frame, 11)

    def test_coop_detects_input_leaking_to_another_player(self):
        client = Mock()
        client.read.side_effect = [struct.pack('<2f', x, 0) for x in [0, 0, 50, 20]]
        with self.assertRaises(AssertionError), patch('builtins.print'):
            coop.check_pads(client, [10, 20])


class PlaycheckTests(unittest.TestCase):
    def test_follower_steers_around_the_bend_and_resets_on_load(self):
        client = playcheck.PartyGame.__new__(playcheck.PartyGame)
        client.command = Mock()
        snapshot = Mock()
        snapshot.busy.return_value = ''
        snapshot.camera_yaw.return_value = 0
        snapshot.level.return_value = 'kelethin'
        lead = SimpleNamespace(object=1, x=0, y=0, z=0)
        follower = SimpleNamespace(object=2, x=0, y=0, z=0)
        snapshot.players.return_value = [lead, follower]
        client.follow(SimpleNamespace(snapshot=snapshot))
        for lead.x, lead.y in [(0, 0), (0, 35), (0, 70), (40, 70), (80, 70), (140, 70)]:
            client.pad('CROSS', lx=255)
        x, y = game.stick_toward(0, 0, 70)
        client.command.assert_called_with(f'pad 1 4000 {round(x)} {round(y)} 128 128')
        snapshot.level.return_value = 'faydark1'
        snapshot.busy.return_value = 'loading'
        client.pad()
        self.assertFalse(client.trail)
        client.command.assert_called_with('pad 1 0 128 128 128 128')

    def test_each_party_member_must_earn_xp_and_advance(self):
        bot = Mock()
        party = [SimpleNamespace(slot=i, object=i + 1, dead=False, health=53, level=2, experience=1000,
                                 quests=Mock(return_value=[playcheck.ARMOR])) for i in range(2)]
        bot.look.return_value.players.return_value = party
        with patch('builtins.print'):
            playcheck.check_party(bot, 2, playcheck.ARMOR)
            party[1].experience = 0
            with self.assertRaises(AssertionError):
                playcheck.check_party(bot, 2, playcheck.ARMOR)
            party[1].experience = 1000
            party[1].quests.return_value = [playcheck.HUNT]
            with self.assertRaises(AssertionError):
                playcheck.check_party(bot, 2, playcheck.ARMOR)


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.bot = Bot.__new__(Bot)
        self.bot.snapshot = Mock()
        self.bot.me = lambda: SimpleNamespace(x=0, y=0, z=0)
        self.bot.avoid = {}
        self.bot.blockers = []
        self.bot.walls = []
        self.bot.spared = set()

    def test_lattice_filters_invalid_links_and_adds_reverse_links(self):
        data = bytearray(game.ROUTE_NODE_COUNT + 4)
        struct.pack_into('<i', data, game.ROUTE_NODE_COUNT, 3)
        first = game.ROUTE_NODES
        struct.pack_into('<4H', data, first + 12, 0, 0x8001, 2, 9)
        struct.pack_into('<h', data, first + 0x34, 4)
        for i in [0, 1]:
            struct.pack_into('<h', data, first + i * game.ROUTE_NODE_SIZE + 0x3a, -1)
        nodes = game.Snapshot(data, {}).route_nodes()
        self.assertEqual({i: node[3] for i, node in nodes.items()}, {0: [1], 1: [0]})

    def test_walk_keeps_clear_of_portals_that_pull_the_player_in(self):
        portal = SimpleNamespace(kind='JumpGate', x=4300, y=-4660, radius=24, tags={'hurt': '1'})
        self.bot.snapshot.objects.return_value = [portal]
        self.bot.blockers = None
        self.assertTrue(self.bot.blocked(4200, -4500, 4200, -4800))
        self.assertFalse(self.bot.blocked(4100, -4500, 4100, -4800))
        self.assertFalse(self.bot.blocked(4100, -4660, 4300, -4660, short=60))

    def test_wrong_automatic_exit_fails_at_the_crossing(self):
        bot = Mock()
        bot.snapshot.level.side_effect = ['desert', 'grass', 'grass']
        bot.look.return_value.level.return_value = 'grass'
        with self.assertRaisesRegex(RuntimeError, 'des2.*grass'):
            con_route.leave(bot, Mock(), 'des2', 12000)
        bot.travel.assert_not_called()

    def test_long_route_follows_bend_instead_of_crossing_wall(self):
        self.bot.snapshot.route_nodes.return_value = {
            0: (0, 0, 0, [1]), 1: (0, 180, 0, [0, 2]), 2: (180, 180, 0, [1, 3]),
            3: (360, 180, 0, [2, 4]), 4: (540, 180, 0, [3, 5]), 5: (540, 0, 0, [4]),
        }
        path = self.bot.lattice_path(540, 0)
        self.assertIn((180, 180), path)
        self.assertEqual(path[-1], (540, 0))

    def test_blocker_on_only_route_does_not_disconnect_graph(self):
        self.bot.snapshot.route_nodes.return_value = {i: (i * 200, 0, 0, []) for i in range(14)}
        self.bot.blockers = [(1300, 0, 60)]
        path = self.bot.lattice_path(2600, 0)
        self.assertEqual(path[-1], (2600, 0))

    def ground(self, solid):
        def answer(requests):
            for address, _, point, *rest in requests:
                x, y, _ = struct.unpack('<3f', point)
                if address == game.CAN_PASS:
                    yield int(solid(*struct.unpack('<3f', rest[0])[:2])), 0.0
                elif address == game.CLIP_MOTION:
                    dx, dy, _ = struct.unpack('<3f', rest[0])
                    yield 0, float(solid(x + dx, y + dy))
                else:
                    yield 0, 0.0 if solid(x, y) else -1000000.0

        self.bot.game, self.bot.log = Mock(frame=0), Mock()
        self.bot.game.calls.side_effect = lambda requests: list(answer(requests))
        self.bot.snapshot.objects.return_value = []

    def test_ground_search_routes_around_a_missing_floor(self):
        self.ground(lambda x, y: not (200 < x < 300 and abs(y) <= 100))
        path = self.bot.ground_path(960, 0)
        self.assertTrue(any(200 < x < 300 and abs(y) > 100 for x, y in path))
        self.assertEqual(path[-1], (960, 0))

    def test_search_can_start_at_the_top_of_a_ramp(self):
        self.ground(lambda x, y: 450 <= x <= 1000 and abs(y) < 70)
        self.assertEqual(self.bot.ground_search(48, 960, 0), [])
        path = self.bot.ground_search(48, 960, 0, origin=(480, 0, 0))
        self.assertEqual(path[-1], (960, 0))
        self.assertTrue(all(x >= 480 for x, _ in path))

    def test_ramp_must_connect_to_the_raised_portal(self):
        self.bot.snapshot.route_nodes.return_value = {
            0: (100, 0, 72, [1]), 1: (50, 0, 0, [0]),
            2: (800, 0, 72, [3, 4]), 3: (700, 0, 0, [2]), 4: (900, 0, 0, [2]),
        }
        self.bot.ground_search = Mock(side_effect=[[], [(150, 0)]])
        self.assertEqual(self.bot.ramp_to(SimpleNamespace(x=150, y=0, z=73)), ((700, 0, 0), (800, 0, 72)))
        self.assertEqual([c.kwargs['origin'] for c in self.bot.ground_search.call_args_list],
                         [(100, 0, 72), (800, 0, 72)])

    def test_ground_search_looks_closer_for_a_narrow_passage(self):
        self.ground(lambda x, y: abs(x) < 700 and abs(y) < 200 and (not 200 < x < 300 or 60 < y < 84))
        self.assertEqual(self.bot.ground_search(48.0, 600, 0), [])
        path = self.bot.ground_path(600, 0)
        self.assertTrue(any(200 < x < 300 and 60 < y < 84 for x, y in path))

    def test_quick_failed_search_does_not_rule_out_a_thorough_one(self):
        self.bot.dead_ends = {(600, 0): (0.0, 0.0, False)}
        self.assertTrue(self.bot.dead_end(600, 0))
        self.assertFalse(self.bot.dead_end(600, 0, thorough=True))
        self.bot.dead_ends = {(600, 0): (900.0, 0.0, True)}
        self.assertFalse(self.bot.dead_end(600, 0))

    def test_raft_pickup_cannot_stop_outside_prompt_range(self):
        self.ground(lambda x, y: True)
        self.bot.snapshot.route_nodes.return_value = {}
        self.bot.stand_height = Mock(return_value=21)
        self.bot.goto, self.bot.release = Mock(), Mock()
        self.bot.look = Mock(return_value=self.bot.snapshot)
        self.bot.snapshot.s32.return_value = 0
        self.bot.steer = Mock()
        part = SimpleNamespace(x=-222, y=-1810, z=22, radius=4, flags=0, kind='ItemProp', tags={})
        with self.assertRaises(Stuck):
            self.bot.poke(part)
        self.assertEqual(self.bot.goto.call_args.kwargs['short'], 50)

    def test_poke_goes_down_to_an_object_below_the_route_lattice(self):
        self.ground(lambda x, y: True)
        self.bot.snapshot.s32.return_value, self.bot.snapshot.route_nodes.return_value = 0, {}
        self.bot.floor_at, self.bot.stand_height = Mock(return_value=0.0), Mock(return_value=-114.0)
        self.bot.release, self.bot.steer, self.bot.look = Mock(), Mock(), Mock(return_value=self.bot.snapshot)
        self.bot.goto = Mock(return_value=False)
        target = SimpleNamespace(x=100.0, y=0.0, z=-128.0, radius=24.0, flags=0, kind='PushTrigger', tags={'icon': 'ladddown'},
                                 distance=lambda x, y: 100.0)
        with self.assertRaises(Stuck):
            self.bot.poke(target)
        exact = [c.args[:3] for c in self.bot.goto.call_args_list if c.kwargs.get('exact')]
        self.assertEqual(exact, [(100.0, 0.0, -114.0)])
        self.bot.steer.assert_called_with(100.0, 0.0)

    def test_ladder_approach_accepts_the_seabed_below_the_route_nodes(self):
        self.ground(lambda x, y: True)
        blocker = SimpleNamespace(kind='Blocker', radius=24, distance=lambda x, y: math.hypot(x - 100, y - 45))
        self.bot.snapshot.objects.return_value = [blocker]
        self.bot.snapshot.route_nodes.return_value = {0: (100, 0, -117, [])}
        self.bot.stand_height = Mock(return_value=-208)
        self.bot.goto = Mock()
        self.bot.release = Mock()
        self.bot.look = Mock()
        self.bot.look.return_value.level.return_value = 'oceanc2'
        target = SimpleNamespace(x=100, y=0, z=-208, radius=24, flags=0, kind='PushTrigger', tags={'icon': 'ladddown'})
        self.bot.poke(target)
        approach = self.bot.goto.call_args_list[0]
        self.assertEqual(approach.args[:3], (100, -120, None))
        self.assertTrue(approach.kwargs['exact'])

    def test_new_route_does_not_turn_back_to_the_point_behind(self):
        route = [(0, 0), (600, 0), (600, 400)]
        self.assertEqual(ahead(250, 10, route), route[1:])
        self.assertEqual(ahead(-50, 90, route), route)

    def test_large_gap_only_bridges_disconnected_parts(self):
        nodes = {0: (0, 0, 0, []), 1: (1600, 0, 0, [2]), 2: (1800, 0, 0, [1])}
        graph = self.bot.bridged(nodes)
        self.assertEqual(graph[0][3], [1])
        self.assertIn(0, graph[1][3])
        self.assertNotIn(0, graph[2][3])

    def test_stopping_short_allows_approach_to_blocked_ladder(self):
        self.bot.blockers = [(390, 0, 40)]
        self.assertTrue(self.bot.blocked(0, 0, 400, 0))
        self.assertFalse(self.bot.blocked(0, 0, 400, 0, short=60))
        self.bot.blockers.append((200, 0, 40))
        self.assertTrue(self.bot.blocked(0, 0, 400, 0, short=60))

    def test_stalled_player_attacks_in_a_web_and_stops_on_dialog(self):
        self.bot.game = Mock()
        self.bot.steer = Mock()
        self.bot.look = Mock(return_value=self.bot.snapshot)
        self.bot.snapshot.busy.side_effect = [False, True]
        self.assertEqual(self.bot.escape_web(100, 200), 36)
        self.assertEqual(self.bot.steer.call_args_list, [call(100, 200, buttons=['CROSS'])] * 2)
        self.assertEqual(self.bot.game.method_calls, [call.run(9), call.pad(), call.run(9)] * 2)

    def test_player_held_by_a_crowd_attacks_without_facing_its_target(self):
        monster = SimpleNamespace(kind='Demon', monster=True, x=-40.0, y=0.0, radius=16.0, address=42,
                                  distance=lambda x, y: 40.0)
        self.bot.me = lambda: SimpleNamespace(x=0, y=0, z=0, yaw=0)
        self.bot.snapshot.busy.return_value = ''
        self.bot.look, self.bot.game, self.bot.log = Mock(return_value=self.bot.snapshot), Mock(), Mock()
        self.bot.steer, self.bot.release = Mock(), Mock()
        with patch.object(game, 'Object', return_value=monster):
            self.bot.fight(monster, limit=60)
        self.assertIn(call(-40.0, 0.0, 0.6, ['CROSS']), self.bot.steer.call_args_list)

    def test_crate_is_smashed_once(self):
        self.bot.game, self.bot.steer, self.bot.release, self.bot.smashed = Mock(), Mock(), Mock(), set()
        self.assertEqual(self.bot.smash(SimpleNamespace(x=30.0, y=0.0, address=7)), 64)
        self.assertEqual(self.bot.steer.call_args_list.count(call(30.0, 0.0, 0.6, ['CROSS'])), 8)
        self.assertEqual(self.bot.smashed, {7})

    def test_hunt_retries_spared_enemy_after_others_are_gone(self):
        target = SimpleNamespace(address=42, distance=lambda x, y: 30, z=0)
        self.bot.spared.add(42)
        self.bot.game = SimpleNamespace(frame=0)
        self.bot.settle = Mock()
        self.bot.monsters = Mock(return_value=[target])
        self.bot.fight = Mock()
        self.bot.hunt(lambda: self.bot.fight.called)
        self.bot.fight.assert_called_once_with(target)
        self.assertNotIn(42, self.bot.spared)

    def test_gate_that_ignores_input_times_out(self):
        self.bot.snapshot.level.return_value = 'airhub'
        self.bot.snapshot.gate_destinations.return_value = ['hate4']
        self.bot.snapshot.s8.return_value = 0
        self.bot.look, self.bot.tap = Mock(return_value=self.bot.snapshot), Mock()
        with self.assertRaises(Stuck):
            self.bot.choose_gate('hate4', limit=48)
        self.assertEqual(self.bot.tap.call_count, 2)

    def test_route_query_skips_a_missing_player(self):
        self.bot.me = lambda: SimpleNamespace(object=0)
        self.bot.game = Mock()
        self.assertEqual(self.bot.route(10, 20), [])
        self.bot.game.call.assert_not_called()

    def test_campaign_joins_acts_and_individual_routes_load_previous_checkpoints(self):
        acts = [act1, act2, act3, act4, act5]
        self.assertEqual(campaign.STEPS, [step for act in acts for step in act.STEPS])
        for number, (previous, current) in enumerate(zip(acts, acts[1:]), 1):
            last = len(previous.STEPS) - 1
            source = f'act{number}_{last:02d}_{previous.STEPS[last].__name__}.state'
            with patch.object(con_route, 'main') as run:
                current.main()
                run.assert_called_once_with(f'act{number + 1}', current.STEPS, source)

    def test_route_rejects_a_missing_checkpoint_before_launch(self):
        with patch.object(sys, 'argv', ['act3', 'states']), patch('os.path.isfile', return_value=False), \
                patch('sys.stderr'), patch.object(con_route, 'Game') as launch, self.assertRaises(SystemExit) as error:
            act3.main()
        self.assertEqual(error.exception.code, 2)
        launch.assert_not_called()

    def test_normal_run_clears_all_cheats_and_uses_separate_checkpoints(self):
        argv = ['campaign', 'states', '--no-cheats', '--from', '1', '--to', '1']
        env = dict(CON_DRIVE_EXE='game', CON_DRIVE_ELF='elf', CON_DRIVE_ISO='disc', CON_GOLD='100')
        with patch.object(sys, 'argv', argv), patch.dict(os.environ, env), patch('os.makedirs'), \
                patch('os.path.isfile', return_value=True), patch.object(con_route, 'Game') as launch, \
                patch.object(con_route, 'Bot'), patch.object(con_route, 'play'), patch('sys.stdout'):
            con_route.main('campaign', campaign.STEPS)
        normal = os.path.join('states', 'normal')
        self.assertEqual(launch.call_args.kwargs['environment'], dict(
            CON_INVULNERABLE='', CON_ONE_HIT_KILL='', CON_GOLD='', CON_EXPERIENCE='',
            CON_INFINITE_MANA='', CON_DEBUG_MENU='', CON_WARP=''))
        self.assertEqual(launch.call_args.kwargs['load_state'], os.path.join(normal, 'campaign_00_new_game.state'))
        launch.return_value.__enter__.return_value.save.assert_called_once_with(
            os.path.join(normal, 'campaign_01_kelethin_guard.state'))

    def test_davel_already_spoke_on_arrival(self):
        bot = Mock()
        bot.flag.return_value = 1
        bot.me.return_value.quests.return_value = ['obtaint78ae']
        act3.beachhub_davel(bot)
        bot.talk.assert_not_called()
        bot.me.return_value.quests.return_value = []
        with self.assertRaises(AssertionError):
            act3.beachhub_davel(bot)

    def test_kerriel_gate_is_unlocked_before_leaving_the_island(self):
        bot = Mock()
        bot.snapshot.unlocked_gates.side_effect = [['beachhub'], ['beachhub', 'kerriel']]
        bot.find.return_value = [SimpleNamespace(x=4215, y=-720, z=0)]
        bot.floor_at.return_value = 0
        with patch.object(con_route, 'leave') as leave:
            act3.kerriel_caves(bot)
        bot.goto.assert_called_once()
        leave.assert_called_once()
        self.assertEqual(bot.snapshot.unlocked_gates.call_count, 2)

    def test_kerriel_ignores_a_nearer_cave_trigger_above_the_floor(self):
        bot = Mock()
        bot.snapshot.unlocked_gates.return_value = ['kerriel']
        high = SimpleNamespace(x=526, y=647, z=184)
        low = SimpleNamespace(x=608, y=1017, z=0)
        bot.find.return_value = [high, low]
        bot.floor_at.return_value = 0
        with patch.object(con_route, 'leave') as leave:
            act3.kerriel_caves(bot)
        leave.assert_called_once_with(bot, low, 'islcaves', limit=30000)

    def test_unlocked_gates_are_available_before_opening_the_menu(self):
        data = bytearray(game.GATE_NAMES + 2 * game.GATE_NAME_SIZE)
        data[game.GATE_COUNT] = 1
        data[game.GATE_NAMES:game.GATE_NAMES + 7] = b'kerriel'
        snapshot = game.Snapshot(data, {})
        self.assertEqual(snapshot.unlocked_gates(), ['kerriel'])
        self.assertEqual(snapshot.gate_destinations(), [])
        data[game.GATE_MENU] = 2
        self.assertEqual(snapshot.gate_destinations(), ['kerriel'])

    def test_hate_gate_round_trip_precedes_the_first_escort(self):
        bot = Mock()
        bot.snapshot.level.side_effect = ['hate1', 'hate4']
        with patch.object(act5, 'leave_by') as leave, patch.object(act5, 'jump') as jump:
            act5.hate1_leave(bot)
        leave.assert_called_once_with(bot, 'newWorld8f15', 'hate4', limit=40000)
        self.assertEqual(jump.call_args_list, [call(bot, 'airhub', limit=20000), call(bot, 'hate4', limit=20000)])

    def test_interrupted_gate_round_trip_resumes_in_airhub(self):
        bot = Mock()
        bot.snapshot.level.return_value = 'airhub'
        with patch.object(act5, 'leave_by') as leave, patch.object(act5, 'jump') as jump:
            act5.hate1_leave(bot)
        leave.assert_not_called()
        jump.assert_called_once_with(bot, 'hate4', limit=20000)

    def test_retry_escort_in_the_dungeon_before_waiting_for_farewell(self):
        bot = Mock()
        bot.snapshot.level.return_value = 'hate2'
        bot.flag.return_value = 1

        def finish_trip(current, step):
            self.assertIs(step, act5.hate2_souls)
            current.snapshot.level.return_value = 'airhub'

        with patch.object(con_route, 'play', side_effect=finish_trip) as play:
            act5.airhub_souls(bot)
        play.assert_called_once_with(bot, act5.hate2_souls)
        bot.await_flag.assert_called_once_with('hp_soulsAlive', 0)

    def test_leaving_hate_is_only_a_win_after_the_ending(self):
        bot = Mock()
        bot.snapshot.level.return_value = 'actintro'
        flags = {'whichAct': -2, 'sawFinal2': 0}
        bot.flag.side_effect = flags.get
        with self.assertRaises(AssertionError):
            act5.hate3_innoruuk(bot)
        flags['sawFinal2'] = 1
        act5.hate3_innoruuk(bot)

    def test_act_one_rejects_empty_or_out_of_range_runs(self):
        for start, stop in [(-1, 0), (3, 2), (0, len(act1.STEPS))]:
            with patch.object(sys, 'argv', ['act1', 'states', '--from', str(start), '--to', str(stop)]), \
                    patch('sys.stderr'), self.assertRaises(SystemExit) as error:
                act1.main()
            self.assertEqual(error.exception.code, 2)

    def test_warp_menu_ends_at_first_null_pointer(self):
        client = Mock()
        client.u32.side_effect = [100, 200, 0]
        client.text.side_effect = ['kelethin', 'islcaves_rondo']
        self.assertEqual(list(levels.warp_levels(client)), ['kelethin', 'islcaves_rondo'])

    def test_warp_menu_cannot_escape_run_directory(self):
        client = Mock()
        client.text.return_value = '../other'
        with self.assertRaises(ValueError):
            list(levels.warp_levels(client))
