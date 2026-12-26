"""A bot that plays Champions of Norrath through con_drive: walks along the game's own routes, fights, talks, uses
exits. It reads the game's memory and answers with pad input only (plus the game's route and floor queries)."""
import heapq
import math
import os
import random
import struct
import weakref

import con_game as G
from con_drive import RAM_SIZE

STEP = 6
DOORS = {'DoorSwing', 'RollDoor', 'DoorSecret', 'AutoProp'}
GROUND_STEPS, BRAWL, FEW_WALLS = (48.0, 8.0), 1200, 12
AROUND = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


class Stuck(Exception):
    pass


def reach(waypoints):
    """How near to the first point of a route the player turns to the next one: a route in small steps leads through
    a narrow place."""
    return 14.0 if len(waypoints) > 1 and math.dist(*waypoints[:2]) < 30 else 36.0


def ahead(x, y, points):
    """The rest of a route for someone already standing on one of its legs: a new route starts at the nearest route
    point, which can be behind."""
    for index in range(len(points) - 1, 0, -1):
        (ax, ay), (bx, by) = points[index - 1], points[index]
        dx, dy = bx - ax, by - ay
        along = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1.0)))
        if math.hypot(ax + dx * along - x, ay + dy * along - y) < min(30.0, reach(points)):
            return points[index:]
    return points


class Bot:
    def __init__(self, game, elf, run_dir, log=print):
        self.game, self.log = game, log
        self.classes = G.class_names(elf)
        self.snapshot_path = os.path.join(run_dir, 'ram.bin')
        self.random = random.Random(1)
        self.snapshot, self.level, self.buffers = None, None, []
        self.avoid, self.walls, self.spared, self.doors, self.clock, self.blockers = {}, [], set(), {}, 0, None
        self.astray = False
        self.dead_ends, self.smashed = {}, set()
        self.look()

    def look(self):
        self.game.dump(self.snapshot_path)
        data = self.buffers.pop() if self.buffers else bytearray(RAM_SIZE)
        with open(self.snapshot_path, 'rb') as file:
            file.readinto(data)
        self.snapshot = G.Snapshot(data, self.classes)
        weakref.finalize(self.snapshot, self.buffers.append, data)
        clock = self.snapshot.clock()
        if self.snapshot.level() != self.level or clock < self.clock:
            self.avoid, self.walls, self.spared, self.doors, self.astray, self.dead_ends = {}, [], set(), {}, False, {}
            self.smashed = set()
            self.level = self.snapshot.level()
        self.clock = clock
        self.blockers = None
        return self.snapshot

    def me(self):
        return self.snapshot.players()[0]

    def flag(self, name):
        return self.snapshot.flags().get(name.lower(), 0)

    def find(self, kind=None, name=None, placed=None, tag=None, near=None):
        """Objects by class, `name=` tag, placed class name or (key, value) tag, nearest first."""
        me = self.me()
        x, y = near or (me.x, me.y)
        out = [o for o in self.snapshot.objects()
               if (kind is None or o.kind == kind) and (name is None or o.name == name)
               and (placed is None or o.placed == placed)
               and (tag is None or (o.tags.get(tag[0]) is not None and (tag[1] is None or o.tags.get(tag[0]) == tag[1])))]
        return sorted(out, key=lambda o: o.distance(x, y))

    def survey(self):
        """What a route's author needs to know of the level: the story state, then exits, triggers, NPCs and named
        or scripted objects, nearest first (at most two of a kind with the same tags)."""
        snapshot, me = self.snapshot, self.me()
        yield f'level {snapshot.level()} at ({me.x:.0f}, {me.y:.0f}, {me.z:.0f}), character level {me.level}'
        yield f'flags {snapshot.flags()}'
        yield f'quests {me.quests()}'
        told, seen = ('t', 'action', 'action1', 'key', 'name', 'level', 'icon', 'message', 'deathscript', 'initscript'), {}
        for thing in sorted(snapshot.objects(), key=lambda o: o.distance(me.x, me.y)):
            tags = {key: value for key, value in thing.tags.items() if key in told}
            if thing.kind in ('PushTrigger', 'Trigger', 'NPC', 'JumpGate') or 'name' in tags or 'deathscript' in tags:
                seen[thing.kind, str(tags)] = seen.get((thing.kind, str(tags)), 0) + 1
                if seen[thing.kind, str(tags)] <= 2:
                    yield f'  {thing.kind} {thing.placed} ({thing.x:.0f}, {thing.y:.0f}, {thing.z:.0f}) {tags}'

    def release(self, frames=1):
        self.game.pad()
        self.game.run(frames)

    def wait(self, frames):
        self.game.run(frames)
        return frames

    def tap(self, button, hold=4, after=8):
        self.game.pad(button)
        self.game.run(hold)
        self.game.pad()
        self.game.run(after)

    def settle(self, limit=3600, dialog=None):
        """Runs until the player has control: skips cutscenes, waits for loads, answers dialogs."""
        waited = 0
        while waited < limit:
            busy = self.look().busy()
            if not busy:
                return
            waited += self.pass_(busy, dialog)
        raise Stuck(f'no control after {limit} frames: {self.snapshot.busy()}')

    def pass_(self, busy, dialog=None):
        """One step through what holds the player: skips a cutscene, answers a dialog, confirms a message, leaves a
        shop, waits for a load. Returns the frames it took."""
        if busy == 'cutscene':
            self.tap('START', 4, 20)
            return 24
        if busy == 'dialog':
            self.answer(dialog)
            return 12
        if busy == 'message':
            self.tap('CROSS', 4, 20)
            return 24
        if busy == 'shop':
            self.tap('CIRCLE', 4, 20)
            return 24
        self.game.run(30)
        return 30

    def answer(self, wanted=None):
        """One step of a dialog: confirms the text, or picks the reply whose script is in `wanted` (else the first
        reply that runs a script, else the first)."""
        dialog = self.snapshot.dialog()
        if not dialog:
            return
        options = dialog['options']
        if not options:
            self.tap('CROSS', 4, 8)
            return
        choice = next((i for i, script in enumerate(options) if wanted and script in wanted), None)
        if choice is None:
            choice = next((i for i, script in enumerate(options) if script), 0)
        if dialog['index'] != choice:
            self.tap('DOWN' if dialog['index'] < choice else 'UP', 3, 6)
            return
        self.log(f'  reply {choice} of {options}')
        self.tap('CROSS', 4, 8)

    def route(self, x, y, z=None, close=24.0):
        me = self.me()
        if not me.object:
            return []
        game, buffer = self.game, me.object + 0x244
        game.write(buffer, struct.pack('<2i', 0x5A5A5A5A, 0x5A5A5A5A))
        game.call(G.PLOT_ROUTE, self.snapshot.u32(G.WORLD), struct.pack('<3f', me.x, me.y, me.z),
                  struct.pack('<3f', x, y, me.z if z is None else z), me.object, buffer, 16, float(close))
        for _ in range(20):
            points = struct.unpack('<32i', game.read(buffer, 128))
            if points[0] != 0x5A5A5A5A:
                break
            game.run(2)
        else:
            return []
        out = []
        for i in range(0, 32, 2):
            if points[i] == -1 and points[i + 1] == -1:
                break
            out.append((float(points[i]), float(points[i + 1])))
        return out

    def floor_at(self, x, y, z=None):
        """The height of the floor to stand on near (x, y, z), from the route lattice: an object's own z can be a
        ladder's foot or a box in the air. Without z, the floor of the nearest route point."""
        nodes = self.snapshot.route_nodes().values()
        weight = 0 if z is None else 4
        best = min(nodes, key=lambda n: math.hypot(n[0] - x, n[1] - y) + weight * abs(n[2] - (z or 0)), default=None)
        if best is None or math.hypot(best[0] - x, best[1] - y) > 700:
            return z
        return best[2]

    def stand_height(self, x, y, z):
        """The height the player would stand at if it came down at (x, y, z), None when there is no floor."""
        world = self.look().u32(G.WORLD)
        _, height = self.game.calls([(G.FIND_STAND_HEIGHT, world, struct.pack('<3f', x, y, z), 6.0)])[0]
        return height if height > -5000 else None

    def off_lattice(self, x, y):
        """Whether the route lattice, which some levels lack, comes nowhere near the player or (x, y)."""
        me, nodes = self.me(), self.snapshot.route_nodes().values()
        return any(all(math.hypot(n[0] - px, n[1] - py) > 500 for n in nodes) for px, py in ((me.x, me.y), (x, y)))

    def game_path(self, x, y, z=None, close=24.0):
        """The game's own route to (x, y), whole: a long one comes back without its beginning, which is asked for in
        turn. [] when the game finds none."""
        points = self.route(x, y, z, close)
        for _ in range(8):
            self.look()
            me = self.me()
            if not points:
                return []
            if math.hypot(points[0][0] - me.x, points[0][1] - me.y) < 80:
                return points
            head = self.route(points[0][0], points[0][1], self.floor_at(points[0][0], points[0][1]))
            if not head:
                return []
            points = head + points
        return []

    def barriers(self):
        """The circles to walk around: a Blocker, unless it is a standable one, which is a step to walk over, and a
        portal that takes the player along when touched."""
        objects = self.snapshot.objects()
        return ([(o.x, o.y, o.radius + 14.0) for o in objects if o.kind == 'Blocker' and o.radius > 0 and 'standable' not in o.tags]
                + [(o.x, o.y, o.radius + 120.0) for o in objects if o.kind == 'JumpGate' and o.tags.get('hurt') == '1'])

    def blocked(self, ax, ay, bx, by, short=0.0):
        """Whether the straight walk from a to b crosses a Blocker: the collision circles of scenery put there at run
        time (a catapult, a story gate), which the route lattice does not know. With `short`, b is an object to walk
        up to: the walk stops that far from it, and the blockers that are part of it do not count."""
        if self.blockers is None:
            self.blockers = self.barriers()
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if length <= short:
            return False
        reach = (length - short) / length
        for cx, cy, radius in self.blockers + self.walls:
            if short and math.hypot(cx - bx, cy - by) < 90:
                continue
            along = max(0.0, min(reach, ((cx - ax) * dx + (cy - ay) * dy) / (length * length)))
            if math.hypot(ax + dx * along - cx, ay + dy * along - cy) < radius:
                return True
        return False

    def lattice_path(self, x, y, z=None, close=24.0):
        """The way to (x, y) along the level's route lattice, ending at (x, y); [] when there is none."""
        me = self.me()
        z = me.z if z is None else z
        nodes = self.snapshot.route_nodes()
        linked = {index: set(node[3]) for index, node in nodes.items()}
        self.bridged(nodes)

        def near(px, py, pz, short):
            nearest = heapq.nsmallest(12, ((math.hypot(n[0] - px, n[1] - py) + 4 * abs(n[2] - pz), i)
                                          for i, n in nodes.items()))
            return sorted((dist + max(0, dist - 200) * 12 + self.avoid.get(i, 0)
                           + (3000 if self.blocked(*nodes[i][:2], px, py, short) else 0), i)
                          for dist, i in nearest)[:5]

        goals = {index: cost for cost, index in near(x, y, z, close + 40.0)}
        queue = [(cost, index, -1) for cost, index in near(me.x, me.y, me.z, 0.0)]
        heapq.heapify(queue)
        came, best, end = {}, None, None
        while queue:
            cost, index, previous = heapq.heappop(queue)
            if index in came:
                continue
            came[index] = previous
            if index in goals and (best is None or cost + goals[index] < best):
                best, end = cost + goals[index], index
            if best is not None and cost > best:
                break
            node = nodes[index]
            for link in node[3]:
                if link not in came:
                    step = math.hypot(nodes[link][0] - node[0], nodes[link][1] - node[1])
                    if link not in linked[index]:
                        step += 100 * max(0, step - 400)
                    step += self.avoid.get(link, 0)
                    if self.blocked(node[0], node[1], nodes[link][0], nodes[link][1]):
                        step += 3000
                    heapq.heappush(queue, (cost + step, link, index))
        direct = math.hypot(x - me.x, y - me.y) + (3000 if self.blocked(me.x, me.y, x, y, close + 40.0) else 0)
        if end is not None and direct < 280 and direct <= best and abs(z - me.z) < 55:
            return [(float(x), float(y))]
        if end is None:
            return []
        out = []
        while end != -1:
            out.append((nodes[end][0], nodes[end][1]))
            end = came[end]
        out.reverse()
        if len(out) > 1 and math.hypot(out[0][0] - me.x, out[0][1] - me.y) < 60:
            out.pop(0)
        return out + [(float(x), float(y))]

    @staticmethod
    def bridged(nodes):
        """The lattice with its separate parts joined at their closest points: the game links only what it can check
        as passable, and a level can be walked across such a gap. A drop counts as a wide gap: it is only crossed when
        nothing else joins the parts."""
        part, parts = {}, []
        for start in nodes:
            if start in part:
                continue
            part[start], members, stack = len(parts), [start], [start]
            while stack:
                for link in nodes[stack.pop()][3]:
                    if link not in part:
                        part[link] = len(parts)
                        members.append(link)
                        stack.append(link)
            parts.append(members)
        gaps = []
        for first in range(len(parts)):
            for second in range(first + 1, len(parts)):
                gap, a, b = min((math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1])
                                 + 40 * max(0, abs(nodes[i][2] - nodes[j][2]) - 70), i, j)
                                for i in parts[first] for j in parts[second])
                gaps.append((gap, a, b))
        for gap, a, b in sorted(gaps):
            if gap >= 1500 and part[a] == part[b]:
                continue
            nodes[a][3].append(b)
            nodes[b][3].append(a)
            if part[a] != part[b]:
                first, second = part[a], part[b]
                for index in parts[second]:
                    part[index] = first
                parts[first].extend(parts[second])
                parts[second].clear()
        return nodes

    def plan(self, x, y, z=None, close=24.0, lattice=False):
        """Waypoints to (x, y): the game's own route, or (when it has none, or `lattice` asks) the route lattice."""
        if not lattice:
            points = self.game_path(x, y, z, close)
            if points:
                while len(points) > 1 and math.hypot(points[-1][0] - x, points[-1][1] - y) < close + 40.0:
                    points.pop()
                if not any(self.blocked(*a, *b) for a, b in zip(points, points[1:])):
                    if not self.blocked(*points[-1], x, y, close + 40.0):
                        return points + [(float(x), float(y))]
        return self.lattice_path(x, y, z, close)

    def ramp_to(self, target):
        """Finds a climb whose upper end has a walkable path to the target, even beyond the last route node."""
        nodes = self.snapshot.route_nodes()
        for top in nodes.values():
            if abs(top[2] - target.z) > 30:
                continue
            feet = [nodes[i] for i in top[3] if top[2] - nodes[i][2] > 55]
            if feet and self.ground_search(GROUND_STEPS[0], target.x, target.y, target.z, limit=2500, origin=top[:3]):
                me = self.me()
                foot = min(feet, key=lambda n: math.hypot(n[0] - me.x, n[1] - me.y))
                return foot[:3], top[:3]
        return None

    def ground_path(self, x, y, z=None, near=60.0, thorough=True):
        """A way to (x, y) over the level's floor, for a level (or a part of one) without a route lattice, around the
        spots where the player stalled before if there is one. When `thorough`, looks again in small steps, which
        takes long, for a passage the large ones miss. [] when there is none."""
        coarse, fine = GROUND_STEPS
        tries = [(coarse, self.walls), (fine, self.walls)]
        if self.walls:
            tries.insert(1 if len(self.walls) <= FEW_WALLS else 2, (coarse, []))
            tries.append((fine, []))
        for size, walls in tries if thorough else [t for t in tries if t[0] == coarse]:
            frame = self.game.frame
            path = self.ground_search(size, x, y, z, near, walls)
            if path:
                return path
            self.log(f'  no way to ({x:.0f}, {y:.0f}) in steps of {size:.0f} around {len(walls)} walls, searched for '
                     f'{self.game.frame - frame} frames')
        return []

    def ground_search(self, size, x, y, z=None, near=60.0, walls=(), limit=40000, origin=None):
        """A way to (x, y) in steps of `size`, by the game's own tests of where a character stands and what stops it.
        [] when there is none."""
        me, world = self.me(), self.snapshot.u32(G.WORLD)
        start_x, start_y, start_z = origin or (me.x, me.y, me.z)
        self.game.pad()
        blocked = self.barriers()
        blocked = [b for b in [*blocked, *walls] if math.hypot(b[0] - x, b[1] - y) > 90]

        def place(cell):
            return start_x + cell[0] * size, start_y + cell[1] * size

        def point(cell, height):
            return struct.pack('<3f', *place(cell), height)

        def calls(requests):
            return [result for i in range(0, len(requests), 64) for result in self.game.calls(requests[i:i + 64])]

        def between(a, b, part):
            return [p + (q - p) * part for p, q in zip(a, b)]

        def strides(steps):
            """Which of the steps the game allows, by its test for a long way."""
            passes = calls([(G.CAN_PASS, world, point(a, low + 2), point(b, high + 2), 12.0, 3) for a, low, b, high in steps])
            slopes = calls([(G.FIND_STAND_HEIGHT, world, point(between(a, b, part / 4), max(low, high) + 20), 6.0)
                            for a, low, b, high in steps for part in (1, 2, 3)])
            for n, ((passed, _), (_, low, _, high)) in enumerate(zip(passes, steps)):
                rise = [low, *(slope for _, slope in slopes[3 * n:3 * n + 3]), high]
                yield passed and all(b - a < 24 for a, b in zip(rise, rise[1:]))

        def shuffles(steps):
            """The same for steps too short for that test. On a ledge just as wide as the player (radius 12) no step
            hits its exact middle; a slimmer body finds the way, and the player slides along the walls."""
            for (_, low, _, high), (_, share) in zip(steps, calls([
                    (G.CLIP_MOTION, world, point(a, low), struct.pack('<3f', (b[0] - a[0]) * size, (b[1] - a[1]) * size, 0.0),
                     10.0, 3, 0) for a, low, b, high in steps])):
                yield share >= 1 and high - low <= 12

        above, foot, allowed = (20, 6.0, strides) if size > 12 else (60, 8.0, shuffles)
        queue, came, floors = [(0.0, 0.0, ((0, 0), round(start_z / 36)), start_z, None)], {}, {}
        while queue and len(came) < limit:
            batch = []
            while queue and len(batch) < 24:
                _, cost, key, height, previous = heapq.heappop(queue)
                if key in came:
                    continue
                came[key] = previous
                px, py = place(key[0])
                if math.hypot(px - x, py - y) < near and (z is None or abs(height - z) < 60):
                    path = []
                    while key:
                        path.append(place(key[0]))
                        key = came[key]
                    return path[-2::-1] + [(float(x), float(y))]
                batch.append((cost, key, height))
            steps = [(cost, key, height, cell) for cost, key, height in batch for dx, dy in AROUND
                     for cell in [(key[0][0] + dx, key[0][1] + dy)]
                     if not any(math.dist(place(cell), b[:2]) < b[2] for b in blocked)]
            asked = list({(cell, round(height / 12)) for _, _, height, cell in steps} - floors.keys())
            floors.update(zip(asked, (floor for _, floor in calls(
                [(G.FIND_STAND_HEIGHT, world, point(cell, level * 12 + above), foot) for cell, level in asked]))))
            steps = [(*step, floors[step[3], round(step[2] / 12)]) for step in steps]
            steps = [step for step in steps
                     if abs(step[4] - step[2]) <= 50 and (step[3], round(step[4] / 36)) not in came]
            for (cost, key, height, cell, floor), passed in zip(steps, allowed([(s[1][0], s[2], s[3], s[4]) for s in steps])):
                if passed:
                    cost += size * math.dist(cell, key[0])
                    heapq.heappush(queue, (cost + 1.3 * math.dist(place(cell), (x, y)), cost, (cell, round(floor / 36)), floor, key))
        return []

    def steer(self, x, y, strength=1.0, buttons=()):
        me = self.me()
        lx, ly = G.stick_toward(self.snapshot.camera_yaw(), x - me.x, y - me.y, strength)
        self.game.pad(buttons, lx=lx, ly=ly)

    def monsters(self, within=None, include_spared=False):
        me = self.me()
        out = [o for o in self.snapshot.objects() if o.monster and (include_spared or o.address not in self.spared)
               and (within is None or (o.distance(me.x, me.y) <= within and abs(o.z - me.z) < 150))]
        return sorted(out, key=lambda o: o.distance(me.x, me.y))

    def fight(self, target, limit=600):
        """Attacks one monster until it is dead or gone. One it cannot get to or kill (behind a gate, say) is left
        alone for the rest of the level. Returns the frames it took."""
        spent, closest, since, turning = 0, 10 ** 9, 0, 0
        while spent < limit:
            snapshot = self.look()
            if snapshot.busy():
                self.release()
                return spent
            monster = G.Object(snapshot, target.address)
            if monster.kind != target.kind or not monster.monster:
                self.release()
                return spent
            me = self.me()
            distance = monster.distance(me.x, me.y)
            if distance > max(70, monster.radius + 32):
                if distance < closest - 10:
                    closest, since = distance, spent
                elif spent - since > 150:
                    break
                self.steer(monster.x, monster.y)
                self.game.run(4)
                spent += 4
                continue
            turn = me.yaw * 2 * math.pi / 65536 - math.atan2(monster.y - me.y, monster.x - me.x)
            turning = turning + 1 if distance > 8 and abs(math.remainder(turn, 2 * math.pi)) > 0.6 else 0
            if turning % 4:
                self.steer(monster.x, monster.y, 0.6)
                self.game.run(4)
                spent += 4
                continue
            self.steer(monster.x, monster.y, 0.6, ['CROSS'])
            self.game.run(4)
            self.steer(monster.x, monster.y, 0.6)
            self.game.run(4)
            spent += 8
        self.spared.add(target.address)
        self.log(f'  leaving {target} alone')
        self.release()
        return spent

    def goto(self, x, y, z=None, radius=40.0, fight=True, limit=7200, dialog=None, until=None, short=0.0, exact=False):
        """Walks to (x, y), on the floor at height `z` when the level has several. True when there, or when `until()`
        says so; False when it stays stuck within `short` of it. Raises Stuck after `limit` frames. Without `fight`,
        monsters are left alone unless they stop the player. `exact`: `z` is the floor's own height, which the route
        lattice does not have."""
        waypoints, planned, spent, stuck, told = [], -10 ** 9, 0, 0, 0
        history, trail, target_z, lattice = [], [], z, False
        level, anchor, fought = self.snapshot.level(), None, 0
        z = target_z if exact else self.floor_at(x, y, target_z)
        while spent < limit:
            snapshot = self.look()
            if snapshot.level() != level:
                self.release()
                return True
            if spent - told >= 600:
                told = spent
                me = self.me()
                self.log(f'  at ({me.x:.0f}, {me.y:.0f}, {me.z:.0f}) toward ({x:.0f}, {y:.0f}), next {waypoints[:2]}')
            if snapshot.busy():
                self.release()
                self.settle(dialog=dialog)
                waypoints, planned = [], -10 ** 9
                continue
            me = self.me()
            if math.hypot(x - me.x, y - me.y) <= radius and (z is None or abs(z - me.z) < 55) or until and until():
                self.release()
                return True
            if stuck >= 2 and math.hypot(x - me.x, y - me.y) <= short:
                self.release()
                return False
            if anchor is None or math.hypot(me.x - anchor[0], me.y - anchor[1]) > 300:
                anchor, fought = (me.x, me.y), 0
            if fight and fought < BRAWL:
                near = self.monsters(160)
                if near:
                    frames = self.fight(near[0]) + STEP
                    spent, fought = spent + frames, fought + frames
                    if spent >= planned:
                        waypoints, planned = [], -10 ** 9
                    history.clear()
                    continue
            if self.open_door(stuck):
                spent += 14
                history.clear()
                continue
            history.append((me.x, me.y))
            if not trail or math.hypot(me.x - trail[-1][0], me.y - trail[-1][1]) > 40:
                trail.append((me.x, me.y))
            if len(history) > 8 and math.hypot(me.x - history[-8][0], me.y - history[-8][1]) < 6:
                stuck += 1
                self.spared -= {o.address for o in snapshot.objects() if o.distance(me.x, me.y) < 70}
                near = self.monsters(70) if fight and fought < BRAWL else self.monsters(160)
                crates = [o for o in snapshot.objects() if o.kind == 'AutoContainer' and o.tags.get('breakable') == '1'
                          and o.address not in self.smashed and abs(o.z - me.z) < 55
                          and o.distance(me.x, me.y) < o.radius + 55]
                if crates:
                    spent += self.smash(min(crates, key=lambda o: o.distance(me.x, me.y)))
                elif near:
                    spent += self.fight(near[0])
                elif fight and any(o.kind == 'WebTrap' and o.distance(me.x, me.y) < 120 and abs(o.z - me.z) < 55
                                   for o in snapshot.objects()):
                    spent += self.escape_web(*(waypoints[0] if waypoints else (x, y)))
                else:
                    spent += self.back_off(trail, waypoints or [(float(x), float(y))], stuck)
                history.clear()
                waypoints, planned, lattice = [], -10 ** 9, not lattice
                continue
            if spent - planned >= 180 or not waypoints:
                z = target_z if exact else self.floor_at(x, y, target_z)
                lost = self.astray or stuck >= 4 or spent > 3000 or self.off_lattice(x, y)
                waypoints = []
                thorough = stuck >= 8 or self.off_lattice(x, y)
                if lost and not self.dead_end(x, y, thorough):
                    waypoints = self.ground_path(x, y, z, thorough=thorough)
                    if not waypoints:
                        self.dead_ends[x, y] = me.x, me.y, thorough
                self.astray = self.astray or bool(waypoints)
                planned = spent + len(waypoints) * 36
                if not waypoints:
                    self.look()
                    waypoints = self.plan(x, y, z, max(radius - 8, 24.0), lattice)
                self.look()
                me = self.me()
                waypoints = ahead(me.x, me.y, waypoints)
            while waypoints and math.hypot(waypoints[0][0] - me.x, waypoints[0][1] - me.y) < reach(waypoints):
                waypoints.pop(0)
            tx, ty = waypoints[0] if waypoints else (x, y)
            if len(waypoints) > 1 and math.hypot(tx - me.x, ty - me.y) > 800 and not self.dead_end(tx, ty):
                path = self.ground_path(tx, ty)
                self.look()
                if path:
                    waypoints = path + waypoints[1:]
                    planned = spent + len(path) * 36
                    continue
                self.dead_ends[tx, ty] = me.x, me.y, True
            self.steer(tx, ty)
            self.game.run(STEP)
            spent += STEP
        self.release()
        raise Stuck(f'did not reach ({x:.0f}, {y:.0f}) in {limit} frames, at ({self.me().x:.0f}, {self.me().y:.0f})')

    def dead_end(self, x, y, thorough=False):
        """Whether the search over the floor, at least as thorough as this, found no way to (x, y) from about here."""
        me, tried = self.me(), self.dead_ends.get((x, y))
        return tried is not None and tried[2] >= thorough and math.hypot(me.x - tried[0], me.y - tried[1]) < 400

    def open_door(self, stuck):
        """Uses a closed door the player stands at, once, and again each time it gets stuck there."""
        me = self.me()
        if not self.snapshot.s32(G.POKE_PROMPT):
            return False
        for door in self.snapshot.objects():
            if door.kind in DOORS and door.pokeable and door.distance(me.x, me.y) < 90 and abs(door.z - me.z) < 55 \
                    and self.doors.get(door.address, -1) < stuck:
                self.doors[door.address] = stuck
                self.tap('SQUARE', 4, 10)
                return True
        return False

    def escape_web(self, x, y):
        for attempt in range(1, 13):
            self.steer(x, y, buttons=['CROSS'])
            self.game.run(9)
            self.game.pad()
            self.game.run(9)
            if self.look().busy():
                break
        return attempt * 18

    def smash(self, crate):
        """Hits a crate or a barrel in the player's way, once a level: the pieces stay in the object list. Returns the
        frames it took."""
        self.smashed.add(crate.address)
        for _ in range(8):
            self.steer(crate.x, crate.y, 0.6, ['CROSS'])
            self.game.run(4)
            self.steer(crate.x, crate.y, 0.6)
            self.game.run(4)
        self.release()
        return 64

    def back_off(self, trail, waypoints, count):
        """Out of a spot where the player no longer moves: back along the way it came, or (every third time) off in a
        random direction. The route point it was heading for costs more from now on, and unless monsters held the player
        the spot counts as a wall. Returns the frames it took."""
        me = self.me()
        if waypoints:
            nodes = self.snapshot.route_nodes()
            index = min(nodes, key=lambda i: math.hypot(nodes[i][0] - waypoints[0][0], nodes[i][1] - waypoints[0][1]), default=None)
            if index is not None and math.hypot(nodes[index][0] - waypoints[0][0], nodes[index][1] - waypoints[0][1]) < 40:
                self.avoid[index] = self.avoid.get(index, 0) + 400
            away = math.hypot(waypoints[0][0] - me.x, waypoints[0][1] - me.y)
            crowded = any(o.monster and o.distance(me.x, me.y) < 80 and abs(o.z - me.z) < 55 for o in self.snapshot.objects())
            if away > 40 and not crowded:
                ahead_by = min(44.0, away / 2)
                self.walls.append((me.x + (waypoints[0][0] - me.x) * ahead_by / away,
                                   me.y + (waypoints[0][1] - me.y) * ahead_by / away, ahead_by - 4.0))
        while trail and math.hypot(trail[-1][0] - me.x, trail[-1][1] - me.y) < 60:
            trail.pop()
        frames = 20 + 10 * min(count, 6)
        if trail and count % 3:
            self.steer(*trail[-1])
        else:
            angle = self.random.uniform(0, 2 * math.pi)
            self.steer(me.x + 100 * math.cos(angle), me.y + 100 * math.sin(angle))
        self.game.run(frames)
        return frames

    def poke(self, target, limit=7200, dialog=None, front=None):
        """Walks to an object and uses it with the action button. `front`: stand on the side the object faces (NPCs).
        An object the first way does not reach (a ladder in a pit) is tried from the route points around it."""
        if front is None:
            front = bool(target.flags & G.CREATURE)
        x, y, reach, level = target.x, target.y, 46 + target.radius, self.snapshot.level()
        if front:
            angle = target.yaw * 2 * math.pi / 65536
            x, y = x + 42 * math.cos(angle), y + 42 * math.sin(angle)

        def ready():
            me = self.me()
            return self.snapshot.s32(G.POKE_PROMPT) != 0 and abs(target.x - me.x) <= reach and abs(target.y - me.y) <= reach

        blockers = [o for o in self.snapshot.objects() if o.kind == 'Blocker' and o.distance(target.x, target.y) < 600]
        nodes = [n for n in self.snapshot.route_nodes().values()
                 if not any(blocker.distance(n[0], n[1]) < blocker.radius + 14 for blocker in blockers)]
        height = self.floor_at(x, y, target.z)
        sides = sorted(nodes, key=lambda n: math.hypot(n[0] - target.x, n[1] - target.y) + 4 * abs(n[2] - height))
        approaches = [None]
        if target.tags.get('icon') == 'ladddown':
            local = [o for o in blockers if o.distance(x, y) < 90]
            if local:
                choices = [(x + dx, y + dy) for dx, dy in [(120, 0), (-120, 0), (0, 120), (0, -120)]]
                px, py = max(choices, key=lambda a: min(o.distance(*a) - o.radius for o in local))
                approaches.insert(0, (px, py, None))
        foot = self.stand_height(x, y, target.z + 30)
        sunken = foot is not None and abs(foot - target.z) < 40 and abs(foot - height) > 55
        for side in approaches + [(x, y, foot)] * sunken + sides[:4]:
            if side is not None:
                self.log(f'  approaching {target} from ({side[0]:.0f}, {side[1]:.0f})')
                try:
                    self.goto(side[0], side[1], side[2], 16.0 if side[2] is None else 45.0,
                              limit=limit if side[2] is None else min(limit, 2400), dialog=dialog, until=ready,
                              exact=side[2] is None or side == (x, y, foot))
                except Stuck as error:
                    self.log(f'  {error}')
                    continue
            self.goto(x, y, target.z, 26.0 if front else 30.0, limit=limit, dialog=dialog, until=ready,
                      short=reach if target.kind == 'ItemProp' else 250.0)
            for attempt in range(10):
                self.release(4)
                if self.look().level() != level:
                    return True
                if ready():
                    me = self.me()
                    distance = target.distance(me.x, me.y)
                    if not front and attempt < 5 and distance > 20 and any(
                            o.pokeable and o.address != target.address and o.distance(me.x, me.y) < distance + 10
                            and not (target.tags.get('action') and o.tags.get('action') == target.tags['action'])
                            for o in self.snapshot.objects()):
                        self.steer(x, y)
                        self.game.run(4)
                        continue
                    self.tap('SQUARE', 4, 10)
                    return True
                if attempt >= 3:
                    self.steer(target.x, target.y)
                    self.game.run(4)
        raise Stuck(f'no prompt at {target}')

    def talk(self, target, wanted=None, limit=7200):
        """Talks to an NPC until the dialog ends."""
        self.poke(target, limit, front=True)
        for _ in range(40):
            if self.look().dialog():
                break
            self.game.run(5)
        else:
            raise Stuck(f'no dialog from {target}')
        spent = 0
        while self.look().busy() and spent < 3600:
            spent += self.pass_(self.snapshot.busy(), wanted)
        self.release(30)

    def middle(self, trigger):
        left, bottom, right, top = self.snapshot.unpack('4f', trigger.address + 0x4C)
        return (left + right) / 2, (bottom + top) / 2

    def enter(self, trigger, limit=7200, dialog=None):
        """Walks into a Trigger's box."""
        self.goto(*self.middle(trigger), None, 30.0, limit=limit, dialog=dialog)
        self.release(30)
        self.settle(dialog=dialog)

    def hunt(self, done, limit=36000, within=None, match=None):
        """Kills monsters, nearest first, until `done()` is true. With `match`, only those it accepts: the others are
        fought when they are in the way."""
        deadline = self.game.frame + limit
        while self.game.frame < deadline:
            self.settle()
            if done():
                return True
            monsters = [m for m in self.monsters(within, include_spared=True) if match is None or match(m)]
            if not monsters:
                self.game.run(30)
                continue
            target = next((m for m in monsters if m.address not in self.spared), None)
            if target is None:
                self.spared.difference_update(m.address for m in monsters)
                target = monsters[0]
            if target.distance(self.me().x, self.me().y) <= 60 and abs(target.z - self.me().z) < 55:
                self.fight(target)
                continue
            def moved():
                now = G.Object(self.snapshot, target.address)
                return done() or not now.monster or now.distance(target.x, target.y) > 200

            try:
                self.goto(target.x, target.y, target.z, 60.0, fight=match is None, limit=3000, until=moved)
            except Stuck as error:
                self.log(f'  {error}')
                self.spared.add(target.address)
        raise Stuck('the hunt did not finish')

    def lead(self, name, x, y, z=None, done=None, limit=20000, apart=260.0):
        """Leads the character called `name`, who follows the player, to (x, y): waits for it, or goes back for it,
        until `done()`."""
        deadline = self.game.frame + limit
        while self.game.frame < deadline:
            self.settle()
            if done():
                return
            follower = self.find(name=name)
            if not follower:
                raise Stuck(f'{name} is gone')
            follower, me = follower[0], self.me()

            def lost():
                return any(o.distance(self.me().x, self.me().y) > apart for o in self.find(name=name))

            if follower.distance(me.x, me.y) > apart / 2:
                self.goto(follower.x, follower.y, follower.z, 50.0, limit=4000, until=done)
            elif math.hypot(x - me.x, y - me.y) > 40:
                self.goto(x, y, z, 32.0, limit=limit, until=lambda: done() or lost())
            self.release(30)
        raise Stuck(f'{name} was not led to ({x:.0f}, {y:.0f}) in {limit} frames')

    def escort(self, kind, x, y, z=None, done=None, limit=40000, apart=360.0, guard=420.0):
        """Leads every character of a kind that follows the player to (x, y), all together, killing whatever comes
        within `guard` of one of them first."""
        deadline, side, out_of_reach = self.game.frame + limit, 1, {}

        def threats():
            followers = self.find(kind=kind)
            found = [(min(m.distance(o.x, o.y) for o in followers), m) for m in self.monsters(900, include_spared=True)
                     if out_of_reach.get(m.address, 0) < self.game.frame] if followers else []
            return [m for distance, m in sorted(found, key=lambda f: f[0]) if distance < guard]

        def strays():
            me = self.me()
            return sorted((o for o in self.find(kind=kind) if o.distance(me.x, me.y) > apart), key=lambda o: -o.distance(me.x, me.y))

        while self.game.frame < deadline:
            self.settle()
            if done():
                return
            followers, near, me = self.find(kind=kind), threats(), self.me()
            if not followers:
                raise Stuck(f'every {kind} is gone')
            if near:
                target = near[0]
                try:
                    self.goto(target.x, target.y, target.z, 70.0, limit=600, until=lambda: not G.Object(self.snapshot, target.address).monster)
                except Stuck as error:
                    self.log(f'  {error}')
                    out_of_reach[target.address] = self.game.frame + 900
                    continue
                self.fight(target, 240)
                if target.address in self.spared:
                    self.spared.discard(target.address)
                    angle = math.atan2(target.y - self.me().y, target.x - self.me().x) + side * math.pi / 2
                    self.steer(self.me().x + 100 * math.cos(angle), self.me().y + 100 * math.sin(angle))
                    self.game.run(24)
                    side = -side
            elif strays():
                stray = strays()[0]
                self.goto(stray.x, stray.y, stray.z, 60.0, limit=2000, until=lambda: done() or threats())
                self.release(20)
            elif math.hypot(x - me.x, y - me.y) > 40:
                self.goto(x, y, z, 32.0, limit=limit, until=lambda: done() or threats() or strays())
            else:
                self.release(30)
        raise Stuck(f'the {kind} group was not led to ({x:.0f}, {y:.0f}) in {limit} frames')

    def travel(self, level=None, limit=3600):
        """Waits for the level to change (to `level`, a name prefix, when given) and for control in the new one."""
        spent, clock, name, left = 0, self.snapshot.clock(), self.snapshot.level(), False
        while spent < limit:
            snapshot = self.look()
            left = left or snapshot.clock() < clock or snapshot.level() != name or snapshot.busy() == 'loading'
            there = not level or snapshot.level().startswith(level)
            if left and there and not snapshot.busy() and snapshot.clock() >= 60 and self.me().object:
                return
            spent += self.pass_(snapshot.busy()) if snapshot.busy() else self.wait(15)
        raise Stuck(f'no level change after {limit} frames (in {self.snapshot.level()}, {self.snapshot.busy()})')

    def choose_gate(self, level, limit=600):
        """Picks `level` in the menu a jump gate opens. False when no menu lists it."""
        spent = 0
        while spent < limit and self.look().level() and not self.snapshot.gate_destinations():
            if self.snapshot.busy():
                return False
            spent += self.wait(10)
        names = self.snapshot.gate_destinations()
        wanted = next((i for i, name in enumerate(names) if name.startswith(level)), None)
        while wanted is not None and self.snapshot.gate_destinations():
            if spent >= limit:
                raise Stuck(f'jump gate did not take the player to {level}')
            choice = self.snapshot.s8(G.GATE_CHOICE)
            self.tap('CROSS' if choice == wanted else 'DOWN' if choice < wanted else 'UP', after=20)
            spent += 24
            self.look()
        return wanted is not None

    def leave(self, to):
        """Takes the exit next to where the player arrives from level `to`, and waits for that level."""
        arrival = self.find(tag=('from', to))[0]
        self.poke(self.find(kind='PushTrigger', near=(arrival.x, arrival.y))[0])
        self.travel(to)

    def await_flag(self, name, value=1, limit=3600):
        """Waits for a story flag, passing whatever comes up meanwhile."""
        spent = 0
        while spent < limit:
            self.settle()
            if self.flag(name) == value:
                return
            spent += self.wait(30)
        raise Stuck(f'{name} is {self.flag(name)}, not {value}, after {limit} frames')
