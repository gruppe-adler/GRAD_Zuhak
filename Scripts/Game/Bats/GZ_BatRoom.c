//! A closed way through the free space of a cave or tunnel room
class GZ_BatLoop
{
	ref array<vector> m_aPos = {};
	ref array<vector> m_aRight = {};	// level, square to the way
	ref array<float> m_aUp = {};		// m a bat may leave the way: up, down, right, left
	ref array<float> m_aDown = {};
	ref array<float> m_aToRight = {};
	ref array<float> m_aToLeft = {};
	ref array<float> m_aTime = {};		// s from the first point, slower in tight bends
	float m_fPeriod;

	// what At() found beside the place
	vector m_vRight;
	float m_fUp;
	float m_fDown;
	float m_fRight;
	float m_fLeft;

	//------------------------------------------------------------------------------------------------
	//! Place on the way
	//! \param time  s, any value
	//! \param at  where the search starts, the next one is faster with it
	vector At(float time, inout int at)
	{
		int n = m_aPos.Count();
		time = time - Math.Floor(time / m_fPeriod) * m_fPeriod;
		at = Math.ClampInt(at, 0, n - 1);
		int steps = 0;
		while (time < m_aTime[at] && steps < n)
		{
			at--;
			if (at < 0)
				at = n - 1;
			steps++;
		}
		while (at < n - 1 && time >= m_aTime[at + 1] && steps < n)
		{
			at++;
			steps++;
		}

		int b = (at + 1) % n;
		float end = m_fPeriod;
		if (at < n - 1)
			end = m_aTime[at + 1];
		float t = Math.Clamp((time - m_aTime[at]) / Math.Max(end - m_aTime[at], 0.001), 0, 1);
		vector p0 = m_aPos[(at + n - 1) % n];
		vector p1 = m_aPos[at];
		vector p2 = m_aPos[b];
		vector p3 = m_aPos[(at + 2) % n];
		m_vRight = m_aRight[at] * (1 - t) + m_aRight[b] * t;
		m_fUp = Math.Lerp(m_aUp[at], m_aUp[b], t);
		m_fDown = Math.Lerp(m_aDown[at], m_aDown[b], t);
		m_fRight = Math.Lerp(m_aToRight[at], m_aToRight[b], t);
		m_fLeft = Math.Lerp(m_aToLeft[at], m_aToLeft[b], t);
		return (p1 * 2 + (p2 - p0) * t + (p0 * 2 - p1 * 5 + p2 * 4 - p3) * (t * t) + (p1 * 3 - p0 - p2 * 3 + p3) * (t * t * t)) * 0.5;
	}
}

//! A place where bats of one group join a way or leave it
class GZ_BatGate
{
	int m_iLoop;
	int m_iPoint;
	int m_iSense = 1;	// 1 along the way, -1 against it
	float m_fTime;		// s of the way at this point
}

//! The free space around a roost. Measured with rays and balls once, a little in every frame, before the first bat flies.
//! The same room gives the same ways on every machine, because all chance comes from the seed of the roost.
class GZ_BatRoom
{
	float m_fWing = 0.24;		// m, half the span of a bat and a little more: nothing flies where a ball of this size touches
	protected static const float NARROW = 0.18;	// m, the same out of a niche that is closed for the larger ball
	protected static const float LOOK = 7;
	protected static const float STEP = 0.35;
	protected static const float SWERVE = 15;	// m/s2 in bends

	ref array<ref GZ_BatLoop> m_aLoops = {};
	ref array<ref array<ref GZ_BatGate>> m_aGates = {};	// for every group
	bool m_bReady;
	int m_iTraces;
	int m_iTight;		// ways given up because a ball touched

	protected ref array<vector> m_aNodes = {};
	protected ref array<float> m_aFree = {};
	protected ref array<ref array<int>> m_aNext = {};
	protected ref array<vector> m_aGroups = {};
	protected BaseWorld m_World;
	protected vector m_vHome;
	protected float m_fReach;
	protected float m_fSpeed;
	protected int m_iWish;
	protected int m_iPhase;
	protected ref array<vector> m_aStarts = {};
	protected int m_iStart;
	protected ref array<vector> m_aFound = {};
	protected ref array<float> m_aRoom = {};
	protected int m_iTry;
	protected int m_iEdge;
	protected ref RandomGenerator m_Rnd = new RandomGenerator();
	protected ref TraceSphere m_Ball = new TraceSphere();
	protected ref TraceParam m_Ray = new TraceParam();

	//------------------------------------------------------------------------------------------------
	void Start(BaseWorld world, vector home, notnull array<vector> groups, float reach, float speed, int loops, int seed)
	{
		m_World = world;
		m_fReach = reach;
		m_fSpeed = speed;
		m_iWish = loops;
		foreach (vector group : groups)
		{
			m_aGroups.Insert(group);
			m_aGates.Insert({});
		}
		foreach (vector place : groups)
		{
			m_aStarts.Insert(place - vector.Up * 0.5);
			m_aStarts.Insert(place - vector.Up * 1.1);
		}
		m_aStarts.Insert(home);
		m_vHome = home;
		m_Rnd.SetSeed(seed);
		m_Ball.Flags = TraceFlags.ENTS | TraceFlags.WORLD;
		m_Ball.LayerMask = EPhysicsLayerDefs.Projectile;
		m_Ray.Flags = TraceFlags.ENTS | TraceFlags.WORLD;
		m_Ray.LayerMask = EPhysicsLayerDefs.Projectile;
	}

	//------------------------------------------------------------------------------------------------
	//! One slice of the work
	//! \return true when all is done
	bool Work(int traces)
	{
		int until = m_iTraces + traces;
		while (!m_bReady && m_iTraces < until)
		{
			if (m_iPhase == 0)
				FindNode();
			else if (m_iPhase == 1)
				Connect();
			else if (m_iPhase == 2)
				MakeLoop();
			else
				FindGate();
		}
		return m_bReady;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsRock(IEntity e, vector start = "0 0 0", vector dir = "0 0 0")
	{
		return !ChimeraCharacter.Cast(e) && !Vehicle.Cast(e);
	}

	//------------------------------------------------------------------------------------------------
	//! \return free part of the way, 0..1
	float Ball(vector from, vector to, float radius)
	{
		m_iTraces++;
		m_Ball.Start = from;
		m_Ball.End = to;
		m_Ball.Radius = radius;
		return m_World.TraceMove(m_Ball, IsRock);
	}

	//------------------------------------------------------------------------------------------------
	//! \return free m in this direction
	float Ray(vector from, vector dir, float most)
	{
		m_iTraces++;
		m_Ray.Start = from;
		m_Ray.End = from + dir * most;
		return m_World.TraceMove(m_Ray, IsRock) * most;
	}

	//------------------------------------------------------------------------------------------------
	//! Moves a place to the middle between floor and ceiling and between the walls
	protected vector Middle(vector pos, out float free)
	{
		free = 3;
		array<vector> ways = {"0 1 0", "1 0 0", "0 0 1", "0.7071 0 0.7071", "0.7071 0 -0.7071"};
		for (int pass = 0; pass < 2; pass++)
		{
			vector shift = vector.Zero;
			free = 3;
			foreach (int i, vector way : ways)
			{
				float ahead = Ray(pos, way, 3);
				float back = Ray(pos, -way, 3);
				free = Math.Min(free, Math.Min(ahead, back));
				if (i == 0 && back >= 3)
					ahead = Math.Min(ahead, 3);
				float part = 0.5;
				if (i > 0)
					part = 0.25;
				shift = shift + way * ((ahead - back) * part);
			}
			float length = shift.Length();
			if (pass == 1 || length < 0.05)
				break;
			vector to = pos + shift;
			pos = vector.Lerp(pos, to, Ball(pos, to, 0.1) * 0.9);
		}
		return pos;
	}

	//------------------------------------------------------------------------------------------------
	//! Feels its way from the known places to new ones
	protected void FindNode()
	{
		float free;
		if (m_aNodes.IsEmpty())
		{
			// where to begin: under the groups and at the roost. A roost may hang over a niche with a narrow way out
			if (m_iStart < m_aStarts.Count())
			{
				vector begin = Middle(m_aStarts[m_iStart], free);
				m_iStart++;
				if (free < m_fWing + 0.04 || Ball(begin, begin + "0 0.05 0", m_fWing) < 1)
					return;
				foreach (vector known : m_aFound)
				{
					if (vector.DistanceSq(known, begin) < 1.1)
						return;
				}
				m_aFound.Insert(begin);
				m_aRoom.Insert(free);
				return;
			}
			if (m_aFound.IsEmpty())
			{
				m_bReady = true;
				return;
			}
			m_aNodes.Copy(m_aFound);
			m_aFree.Copy(m_aRoom);
			return;
		}

		m_iTry++;
		if (m_iTry == 150 && m_aNodes.Count() < 5)
			m_fWing = NARROW;
		if (m_aNodes.Count() >= 26 || m_iTry > 400 || (m_iTry > 150 && m_aNodes.Count() > 9))
		{
			foreach (vector node : m_aNodes)
			{
				m_aNext.Insert({});
			}
			m_iPhase = 1;
			return;
		}

		int k = m_Rnd.RandInt(0, m_aNodes.Count());
		vector from = m_aNodes[k];
		float yaw = m_Rnd.RandFloatXY(0, Math.PI2);
		float rise = m_Rnd.RandFloatXY(-0.45, 0.45);
		vector dir = Vector(Math.Cos(yaw), rise, Math.Sin(yaw));
		dir.Normalize();
		float way = Ball(from, from + dir * LOOK, m_fWing) * LOOK;
		float part = m_Rnd.RandFloatXY(0.45, 0.85);
		if (way < 1.2)
			return;

		vector pos = Middle(from + dir * (way * part), free);
		if (free < m_fWing + 0.06 || vector.Distance(pos, m_vHome) > m_fReach)
			return;
		if (Ray(pos, -vector.Up, 1.2) < 1.0)
			return;
		foreach (vector other : m_aNodes)
		{
			if (vector.DistanceSq(other, pos) < 1.1)
				return;
		}
		if (Ball(from, pos, m_fWing) < 1)
			return;

		m_aNodes.Insert(pos);
		m_aFree.Insert(free);
	}

	//------------------------------------------------------------------------------------------------
	//! One place with all later ones
	protected void Connect()
	{
		if (m_iEdge >= m_aNodes.Count())
		{
			m_iPhase = 2;
			m_iTry = 0;
			return;
		}

		for (int k = m_iEdge + 1; k < m_aNodes.Count(); k++)
		{
			if (vector.Distance(m_aNodes[m_iEdge], m_aNodes[k]) > LOOK || Ball(m_aNodes[m_iEdge], m_aNodes[k], m_fWing) < 1)
				continue;
			m_aNext[m_iEdge].Insert(k);
			m_aNext[k].Insert(m_iEdge);
		}
		m_iEdge++;
	}

	//------------------------------------------------------------------------------------------------
	//! Walks from place to place and back to the first one, then tries whether bats fit through
	protected void MakeLoop()
	{
		m_iTry++;
		if (m_aLoops.Count() >= m_iWish || m_iTry > m_iWish * 12 || m_aNodes.Count() < 2)
		{
			m_iPhase = 3;
			m_iTry = 0;
			m_bReady = m_aLoops.IsEmpty();
			return;
		}

		// half of the ways pass under the roost, the others start anywhere
		int start = m_Rnd.RandInt(0, m_aNodes.Count());
		if (m_iTry % 2 == 0)
			start = m_Rnd.RandInt(0, m_aFound.Count());
		if (m_aNext[start].IsEmpty())
			return;

		array<int> walk = {start};
		int before = -1;
		int here = start;
		int most = m_Rnd.RandInt(4, 10);
		for (int i = 0; i < 16; i++)
		{
			array<int> next = m_aNext[here];
			int pick = next[m_Rnd.RandInt(0, next.Count())];
			if (pick == before && next.Count() > 1)
				pick = next[m_Rnd.RandInt(0, next.Count())];
			if (walk.Count() >= most && next.Contains(start))
				pick = start;
			if (pick == start && walk.Count() >= 2)
				break;
			before = here;
			here = pick;
			walk.Insert(here);
		}
		if (!m_aNext[here].Contains(start))
			return;

		// every way passes the places at other points: a bat can turn round in a passage without flying back on its own line
		array<vector> knots = {};
		foreach (int node : walk)
		{
			float room = Math.Max(m_aFree[node] - m_fWing - 0.05, 0) * 0.75;
			float yaw = m_Rnd.RandFloatXY(0, Math.PI2);
			knots.Insert(m_aNodes[node] + Vector(Math.Cos(yaw) * room, m_Rnd.RandFloatXY(-0.5, 0.5) * room, Math.Sin(yaw) * room));
		}

		for (int soft = 2; soft >= 0; soft--)
		{
			GZ_BatLoop loop = Bend(knots, soft * 0.5);
			if (loop && Fits(loop))
			{
				Measure(loop);
				// small circles only where there is nothing better
				if (loop.m_fPeriod < 3.5 && m_iTry < m_iWish * 8)
					return;
				m_aLoops.Insert(loop);
				return;
			}
		}
		m_iTight++;
	}

	//------------------------------------------------------------------------------------------------
	//! Points along a smooth line through the knots
	protected GZ_BatLoop Bend(notnull array<vector> knots, float soft)
	{
		GZ_BatLoop loop = new GZ_BatLoop();
		int n = knots.Count();
		if (n < 2)
			return null;
		for (int i = 0; i < n; i++)
		{
			vector a = knots[i];
			vector b = knots[(i + 1) % n];
			float length = vector.Distance(a, b);
			if (length < 0.05)
				continue;
			vector ma = (b - knots[(i + n - 1) % n]) * (0.5 * soft);
			vector mb = (knots[(i + 2) % n] - a) * (0.5 * soft);
			// long stretches after short ones would swing out
			if (ma.Length() > length)
				ma = ma.Normalized() * length;
			if (mb.Length() > length)
				mb = mb.Normalized() * length;
			int parts = Math.Max(1, Math.Round(length / STEP));
			for (int k = 0; k < parts; k++)
			{
				float t = k / (1.0 * parts);
				float t2 = t * t;
				float t3 = t2 * t;
				loop.m_aPos.Insert(a * (2 * t3 - 3 * t2 + 1) + ma * (t3 - 2 * t2 + t) + b * (3 * t2 - 2 * t3) + mb * (t3 - t2));
			}
		}
		if (loop.m_aPos.Count() < 12)
			return null;

		// round the corners a little
		n = loop.m_aPos.Count();
		for (int pass = 0; pass < 3; pass++)
		{
			array<vector> old = {};
			old.Copy(loop.m_aPos);
			for (int i = 0; i < n; i++)
			{
				loop.m_aPos[i] = old[i] * 0.5 + (old[(i + n - 1) % n] + old[(i + 1) % n]) * 0.25;
			}
		}
		return loop;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Fits(notnull GZ_BatLoop loop)
	{
		int n = loop.m_aPos.Count();
		for (int i = 0; i < n; i++)
		{
			if (Ball(loop.m_aPos[i], loop.m_aPos[(i + 1) % n], m_fWing) < 1)
				return false;
		}
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! How far a bat may leave the way, and how long it takes
	protected void Measure(notnull GZ_BatLoop loop)
	{
		int n = loop.m_aPos.Count();
		array<float> up = {};
		array<float> down = {};
		array<float> right = {};
		array<float> left = {};
		array<float> speed = {};
		for (int i = 0; i < n; i++)
		{
			vector pos = loop.m_aPos[i];
			vector along = loop.m_aPos[(i + 1) % n] - loop.m_aPos[(i + n - 1) % n];
			vector side = Vector(along[2], 0, -along[0]);
			if (side.LengthSq() < 0.0001)
				side = "1 0 0";
			side.Normalize();
			loop.m_aRight.Insert(side);
			up.Insert(Ball(pos, pos + vector.Up * 1.6, m_fWing) * 1.6);
			down.Insert(Math.Max(Ball(pos, pos - vector.Up * 1.6, m_fWing) * 1.6 - 0.5, 0));
			right.Insert(Ball(pos, pos + side * 1.6, m_fWing) * 1.6);
			left.Insert(Ball(pos, pos - side * 1.6, m_fWing) * 1.6);

			vector a = pos - loop.m_aPos[(i + n - 2) % n];
			vector b = loop.m_aPos[(i + 2) % n] - pos;
			float bend = Math.Acos(Math.Clamp(vector.Dot(a.Normalized(), b.Normalized()), -1, 1)) / Math.Max((a.Length() + b.Length()) * 0.5, 0.05);
			speed.Insert(Math.Clamp(Math.Sqrt(SWERVE / Math.Max(bend, 0.01)), 1.3, m_fSpeed));
		}

		// where the way turns back on itself, right becomes left: no room aside there
		for (int i = 0; i < n; i++)
		{
			int next = (i + 1) % n;
			if (vector.Dot(loop.m_aRight[i], loop.m_aRight[next]) > 0.8)
				continue;
			right[i] = 0;
			left[i] = 0;
			right[next] = 0;
			left[next] = 0;
		}

		// neither the room beside the way nor the speed may jump
		for (int pass = 0; pass < 2; pass++)
		{
			for (int i = 0; i < 2 * n; i++)
			{
				int k = i % n;
				int p = (k + n - 1) % n;
				Slope(up, k, p, 0.25);
				Slope(down, k, p, 0.25);
				Slope(right, k, p, 0.25);
				Slope(left, k, p, 0.25);
				float way = vector.Distance(loop.m_aPos[k], loop.m_aPos[p]);
				speed[k] = Math.Min(speed[k], Math.Sqrt(speed[p] * speed[p] + 14 * way));
			}
			for (int i = 2 * n - 1; i >= 0; i--)
			{
				int k = i % n;
				int p = (k + 1) % n;
				Slope(up, k, p, 0.25);
				Slope(down, k, p, 0.25);
				Slope(right, k, p, 0.25);
				Slope(left, k, p, 0.25);
				float way = vector.Distance(loop.m_aPos[k], loop.m_aPos[p]);
				speed[k] = Math.Min(speed[k], Math.Sqrt(speed[p] * speed[p] + 14 * way));
			}
		}

		float time = 0;
		for (int i = 0; i < n; i++)
		{
			// aside and above at the same time: together they must stay inside
			loop.m_aUp.Insert(up[i] * 0.65);
			loop.m_aDown.Insert(down[i] * 0.65);
			loop.m_aToRight.Insert(right[i] * 0.65);
			loop.m_aToLeft.Insert(left[i] * 0.65);
			loop.m_aTime.Insert(time);
			time += vector.Distance(loop.m_aPos[i], loop.m_aPos[(i + 1) % n]) * 2 / (speed[i] + speed[(i + 1) % n]);
		}
		loop.m_fPeriod = time;
	}

	//------------------------------------------------------------------------------------------------
	protected void Slope(notnull array<float> values, int at, int from, float step)
	{
		values[at] = Math.Min(values[at], values[from] + step);
	}

	//------------------------------------------------------------------------------------------------
	//! Points of the ways that a bat can reach from a group on a smooth curve
	protected void FindGate()
	{
		int group = m_iTry / 60;
		if (group >= m_aGroups.Count())
		{
			m_bReady = true;
			return;
		}
		m_iTry++;
		if (m_aGates[group].Count() >= 10)
		{
			m_iTry = (group + 1) * 60;
			return;
		}

		GZ_BatGate gate = new GZ_BatGate();
		gate.m_iLoop = m_iTry % m_aLoops.Count();
		GZ_BatLoop loop = m_aLoops[gate.m_iLoop];
		gate.m_iPoint = m_Rnd.RandInt(0, loop.m_aPos.Count());
		if (m_Rnd.RandFloat01() < 0.5)
			gate.m_iSense = -1;
		gate.m_fTime = loop.m_aTime[gate.m_iPoint];

		vector from = Mouth(m_aGroups[group]);
		vector to = loop.m_aPos[gate.m_iPoint];
		float away = vector.Distance(from, to);
		if (away < 0.9 || away > 5.5 || Ball(from, to, 0.12) < 1)
			return;

		// both curves, off the ceiling and back to it
		vector speed = SpeedAt(loop, gate);
		float time = CurveTime(away);
		for (int back = 0; back < 2; back++)
		{
			vector last = from;
			if (back)
				last = to;
			for (int i = 1; i <= 8; i++)
			{
				vector pos;
				if (back)
					pos = Bow(to, speed, from, "0 0.9 0", time, i / 8.0);
				else
					pos = Bow(from, "0 -1.2 0", to, speed, time, i / 8.0);
				float radius = 0.2;
				if ((!back && i < 3) || (back && i > 6))
					radius = 0.1;
				if (Ball(last, pos, radius) < 1)
					return;
				last = pos;
			}
		}
		m_aGates[group].Insert(gate);
	}

	//------------------------------------------------------------------------------------------------
	//! Where the body of a hanging bat is
	static vector Mouth(vector claws)
	{
		return claws - vector.Up * 0.16;
	}

	//------------------------------------------------------------------------------------------------
	static float CurveTime(float away)
	{
		return Math.Clamp(away / 2.6, 0.6, 1.5);
	}

	//------------------------------------------------------------------------------------------------
	//! m/s along the way, in the sense the bat flies
	static vector SpeedAt(notnull GZ_BatLoop loop, notnull GZ_BatGate gate)
	{
		int n = loop.m_aPos.Count();
		int a = (gate.m_iPoint + n - 1) % n;
		int b = (gate.m_iPoint + 1) % n;
		float time = loop.m_aTime[b] - loop.m_aTime[a];
		if (time <= 0)
			time += loop.m_fPeriod;
		return (loop.m_aPos[b] - loop.m_aPos[a]) * (gate.m_iSense / Math.Max(time, 0.02));
	}

	//------------------------------------------------------------------------------------------------
	//! Smooth curve between two places with given speeds, t 0..1
	static vector Bow(vector a, vector speedA, vector b, vector speedB, float time, float t)
	{
		float t2 = t * t;
		float t3 = t2 * t;
		return a * (2 * t3 - 3 * t2 + 1) + speedA * (time * (t3 - 2 * t2 + t)) + b * (3 * t2 - 2 * t3) + speedB * (time * (t3 - t2));
	}

	//------------------------------------------------------------------------------------------------
	string Report()
	{
		float length = 0;
		float wide = 0;
		int points = 0;
		foreach (GZ_BatLoop loop : m_aLoops)
		{
			length += loop.m_fPeriod;
			for (int i = 0; i < loop.m_aPos.Count(); i++)
			{
				wide += loop.m_aToLeft[i] + loop.m_aToRight[i];
				points++;
			}
		}
		string gates = "";
		foreach (array<ref GZ_BatGate> list : m_aGates)
		{
			gates += " " + list.Count();
		}
		return string.Format("%1 places, %2 ways of %3 s on average, %4 m play, %5 ways too tight, gates:%6, %7 traces", m_aNodes.Count(), m_aLoops.Count(), length / Math.Max(m_aLoops.Count(), 1), wide / Math.Max(points, 1), m_iTight, gates, m_iTraces);
	}
}
