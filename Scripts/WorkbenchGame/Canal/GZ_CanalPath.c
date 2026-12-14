#ifdef WORKBENCH
//! Plan of a run of 1 m canal pieces (straights and 5 / 10 / 15 degree curves) from one open end to another, in plan view.
//! Neither end moves. What whole pieces miss by is taken up at the joints, mostly by what doesn't show: fractions of a
//! degree of turn and pieces running into each other. A sideways step shows as a slit, so it is all but ruled out.

class GZ_CanalNode
{
	float m_fX;
	float m_fZ;
	float m_fYaw;
	float m_fCost;
	float m_fTurn;		// of the piece that led here, degrees, right positive
	ref GZ_CanalNode m_Parent;
}

class GZ_CanalPath
{
	static const float MAX_LENGTH = 60;
	protected static const int BEAM = 80;
	protected static const int SAMPLES = 100;
	// how readily a joint gives: the smaller, the less of it the fit uses (degrees, metres, metres)
	protected static const float EASE_TURN = 0.6;
	protected static const float EASE_OVER = 0.015;
	protected static const float EASE_SIDE = 0.0015;
	protected static const float PREFER_OVER = 0.006;	// a little overlap everywhere: no hairline gaps

	ref array<float> m_aTurns = {};		// per piece
	ref array<vector> m_aJoints = {};	// pieces + 1, y unused. The last one is the far end
	ref array<float> m_aYaws = {};		// heading at each joint
	ref array<float> m_aRuns = {};		// per piece: metres from its joint to the next one, for the slope
	float m_fGap;						// metres the worst joint is off sideways or apart
	float m_fOverlap;					// metres the most a piece runs into the next
	float m_fWedge;						// degrees the worst joint is turned

	protected ref array<vector> m_aLine = {};	// the smooth curve the pieces follow
	protected ref array<float> m_aLength = {};

	//------------------------------------------------------------------------------------------------
	//! Where a piece of that turn ends, from its entry, heading +Z
	static vector Chord(float turn)
	{
		if (Math.AbsFloat(turn) < 0.1)
			return "0 0 1";

		float r = turn * Math.DEG2RAD;
		return Vector((1 - Math.Cos(r)) / r, 0, Math.Sin(r) / r);
	}

	//------------------------------------------------------------------------------------------------
	protected void MakeLine(vector p0, float yaw0, vector p1, float yaw1)
	{
		float reach = vector.Distance(p0, p1);
		vector t0 = GZ_TunnelGrower.Rot("0 0 1", yaw0) * reach;
		vector t1 = GZ_TunnelGrower.Rot("0 0 1", yaw1) * reach;
		m_aLine.Clear();
		m_aLength.Clear();
		float total = 0;
		vector last = p0;
		for (int i = 0; i <= SAMPLES; i++)
		{
			float u = i;
			u = u / SAMPLES;
			float u2 = u * u;
			float u3 = u2 * u;
			vector at = p0 * (2 * u3 - 3 * u2 + 1) + t0 * (u3 - 2 * u2 + u) + p1 * (3 * u2 - 2 * u3) + t1 * (u3 - u2);
			total += vector.Distance(last, at);
			last = at;
			m_aLine.Insert(at);
			m_aLength.Insert(total);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Point and heading of the curve at a share of its length
	protected void Along(float share, out vector at, out float yaw)
	{
		float want = share * m_aLength[SAMPLES];
		int i = 1;
		while (i < SAMPLES && m_aLength[i] < want)
		{
			i++;
		}

		at = m_aLine[i];
		yaw = GZ_TunnelGrower.YawOf(m_aLine[i] - m_aLine[i - 1]);
	}

	//------------------------------------------------------------------------------------------------
	//! p0, yaw0: the open end and the direction the run leaves it. p1, yaw1: the other end and the direction the run arrives.
	//! Both flat (y 0). False if no run keeps every joint within maxGap metres (sideways or open), maxOverlap metres of one
	//! piece running into the next (hidden, so it may be more than a gap) and maxWedge degrees
	bool Find(vector p0, float yaw0, vector p1, float yaw1, float maxGap, float maxOverlap, float maxWedge)
	{
		MakeLine(p0, yaw0, p1, yaw1);
		float length = m_aLength[SAMPLES];
		if (length > MAX_LENGTH)
			return false;

		int middle = Math.Round(length);
		vector target = p1 - p0;
		float bestScore = float.INFINITY;
		m_aTurns.Clear();
		for (int count = Math.Max(1, middle - 2); count <= middle + 3; count++)
		{
			GZ_CanalNode start = new GZ_CanalNode();
			start.m_fX = p0[0];
			start.m_fZ = p0[2];
			start.m_fYaw = yaw0;
			array<ref GZ_CanalNode> front = {};
			front.Insert(start);
			// more pieces than the way needs: they will overlap, so plan with that
			float each = length / count;
			float advance = Math.Clamp(each, 1 - 0.9 * maxOverlap, 1);
			for (int step = 1; step <= count; step++)
			{
				float share = step;
				share = share / count;
				vector aim;
				float aimYaw;
				Along(share, aim, aimYaw);
				front = Grow(front, aim, aimYaw, step < count, advance);
			}

			foreach (GZ_CanalNode node : front)
			{
				// too far off for the joints to take up
				if (vector.Distance(Vector(node.m_fX, 0, node.m_fZ), p1) > 0.1 + (count + 1) * maxOverlap)
					continue;

				if (Math.AbsFloat(GZ_TunnelConnect.Wrap(yaw1 - node.m_fYaw)) > (count + 1) * maxWedge)
					continue;

				array<float> turns = {};
				GZ_CanalNode back = node;
				while (back.m_Parent)
				{
					turns.InsertAt(back.m_fTurn, 0);
					back = back.m_Parent;
				}

				array<vector> give = {};
				if (!Solve(turns, yaw0, target, yaw1, give))
					continue;

				float turned = 0;
				float side = 0;
				float apart = 0;
				float over = 0;
				foreach (vector joint : give)
				{
					turned = Math.Max(turned, Math.AbsFloat(joint[0]) * Math.RAD2DEG);
					over = Math.Max(over, joint[1]);
					apart = Math.Max(apart, -joint[1]);
					side = Math.Max(side, Math.AbsFloat(joint[2]));
				}

				if (turned > maxWedge || side > maxGap || apart > maxGap || over > maxOverlap)
					continue;

				// the worst that shows, then how well the run keeps to the smooth curve
				float score = Math.Max(Math.Max(turned, side / 0.005), Math.Max(apart / 0.002, over / 0.05));
				score += 20 * node.m_fCost / count;
				if (score >= bestScore)
					continue;

				bestScore = score;
				m_fGap = Math.Max(side, apart);
				m_fOverlap = over;
				m_fWedge = turned;
				Keep(turns, p0, yaw0, give);
			}
		}

		return !m_aTurns.IsEmpty();
	}

	//------------------------------------------------------------------------------------------------
	//! Every node with every piece; of nodes that end up about the same, the one that kept nearest the curve
	protected array<ref GZ_CanalNode> Grow(array<ref GZ_CanalNode> front, vector aim, float aimYaw, bool prune, float advance)
	{
		array<ref GZ_CanalNode> next = {};
		map<int, int> seen = new map<int, int>();
		foreach (GZ_CanalNode node : front)
		{
			for (int t = -3; t <= 3; t++)
			{
				float turn = t * 5;
				vector to = Vector(node.m_fX, 0, node.m_fZ) + GZ_TunnelGrower.Rot(Chord(turn), node.m_fYaw) * advance;
				GZ_CanalNode child = new GZ_CanalNode();
				child.m_fX = to[0];
				child.m_fZ = to[2];
				child.m_fYaw = GZ_TunnelConnect.Wrap(node.m_fYaw + turn);
				child.m_fTurn = turn;
				child.m_Parent = node;
				float off = vector.DistanceSq(to, aim);
				float askew = GZ_TunnelConnect.Wrap(child.m_fYaw - aimYaw);
				float jerk = turn - node.m_fTurn;
				child.m_fCost = node.m_fCost + off + 0.0002 * askew * askew + 0.0001 * jerk * jerk;

				int qx = Math.Round(to[0] / 0.06);
				int qz = Math.Round(to[2] / 0.06);
				int qy = Math.Round(child.m_fYaw / 5);
				int key = (qx * 73856093) ^ (qz * 19349663) ^ (qy * 83492791);
				int at;
				if (!seen.Find(key, at))
				{
					seen.Insert(key, next.Count());
					next.Insert(child);
				}
				else if (child.m_fCost < next[at].m_fCost)
				{
					next.Set(at, child);
				}
			}
		}

		if (!prune || next.Count() <= BEAM)
			return next;

		array<float> costs = {};
		foreach (GZ_CanalNode candidate : next)
		{
			costs.Insert(candidate.m_fCost);
		}

		costs.Sort();
		float limit = costs[BEAM - 1];
		array<ref GZ_CanalNode> kept = {};
		foreach (GZ_CanalNode keep : next)
		{
			if (keep.m_fCost <= limit)
				kept.Insert(keep);
		}

		return kept;
	}

	//------------------------------------------------------------------------------------------------
	//! The chain laid with its joints giving as in `give` (turn in radians, overlap, sideways: one per joint, both ends
	//! included), from 0 0 0. ends: where each joint comes to lie; heads: the heading there, radians
	protected void Lay(notnull array<float> turns, float yaw0, notnull array<vector> give, notnull array<vector> ends, notnull array<float> heads)
	{
		ends.Clear();
		heads.Clear();
		vector at = vector.Zero;
		float head = yaw0 * Math.DEG2RAD;
		int count = turns.Count();
		for (int k = 0; k <= count; k++)
		{
			vector joint = give[k];
			head += joint[0];
			float sn = Math.Sin(head);
			float cs = Math.Cos(head);
			at = at + Vector(-joint[1] * sn + joint[2] * cs, 0, -joint[1] * cs - joint[2] * sn);
			ends.Insert(at);
			heads.Insert(head);
			if (k == count)
				return;

			vector chord = Chord(turns[k]);
			at = at + Vector(chord[0] * cs + chord[2] * sn, 0, -chord[0] * sn + chord[2] * cs);
			head += turns[k] * Math.DEG2RAD;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The smallest (by ease) giving of the joints that brings the chain exactly onto the far end
	protected bool Solve(notnull array<float> turns, float yaw0, vector target, float yaw1, notnull array<vector> give)
	{
		int joints = turns.Count() + 1;
		float easeTurn = EASE_TURN * Math.DEG2RAD;
		vector ease = Vector(easeTurn * easeTurn, EASE_OVER * EASE_OVER, EASE_SIDE * EASE_SIDE);
		vector prefer = Vector(0, PREFER_OVER, 0);
		give.Clear();
		for (int f = 0; f < joints; f++)
		{
			give.Insert(prefer);
		}

		array<vector> ends = {};
		array<float> heads = {};
		array<vector> byTurn = {};	// what each joint's turn, overlap and side step do to (x, z, heading) of the far end
		array<vector> byOver = {};
		array<vector> bySide = {};
		for (int pass = 0; pass < 3; pass++)
		{
			Lay(turns, yaw0, give, ends, heads);
			vector last = ends[joints - 1];
			float askew = GZ_TunnelConnect.Wrap(yaw1 - heads[joints - 1] * Math.RAD2DEG) * Math.DEG2RAD;
			vector rhs = Vector(target[0] - last[0], target[2] - last[2], askew);
			vector m0 = vector.Zero;
			vector m1 = vector.Zero;
			vector m2 = vector.Zero;
			byTurn.Clear();
			byOver.Clear();
			bySide.Clear();
			for (int k = 0; k < joints; k++)
			{
				float sn = Math.Sin(heads[k]);
				float cs = Math.Cos(heads[k]);
				vector arm = last - ends[k];
				byTurn.Insert(Vector(arm[2], -arm[0], 1));
				byOver.Insert(Vector(-sn, -cs, 0));
				bySide.Insert(Vector(cs, -sn, 0));
				vector joint = give[k];
				for (int v = 0; v < 3; v++)
				{
					vector does = byTurn[k];
					if (v == 1)
						does = byOver[k];
					else if (v == 2)
						does = bySide[k];

					rhs = rhs + does * (joint[v] - prefer[v]);
					m0 = m0 + does * (ease[v] * does[0]);
					m1 = m1 + does * (ease[v] * does[1]);
					m2 = m2 + does * (ease[v] * does[2]);
				}
			}

			// three equations (Cramer)
			float det = Det(m0, m1, m2);
			if (det == 0)
				return false;

			vector lambda = Vector(Det(rhs, m1, m2) / det, Det(m0, rhs, m2) / det, Det(m0, m1, rhs) / det);
			for (int n = 0; n < joints; n++)
			{
				float turn = ease[0] * Dot(byTurn[n], lambda);
				float over = prefer[1] + ease[1] * Dot(byOver[n], lambda);
				float side = ease[2] * Dot(bySide[n], lambda);
				give.Set(n, Vector(turn, over, side));
			}
		}

		Lay(turns, yaw0, give, ends, heads);
		float missed = vector.Distance(ends[joints - 1], Vector(target[0], 0, target[2]));
		return missed < 0.003 && Math.AbsFloat(GZ_TunnelConnect.Wrap(yaw1 - heads[joints - 1] * Math.RAD2DEG)) < 0.1;
	}

	//------------------------------------------------------------------------------------------------
	protected static float Dot(vector a, vector b)
	{
		return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
	}

	//------------------------------------------------------------------------------------------------
	protected static float Det(vector a, vector b, vector c)
	{
		return a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]);
	}

	//------------------------------------------------------------------------------------------------
	//! Keep this run: its joints in the world
	protected void Keep(notnull array<float> turns, vector p0, float yaw0, notnull array<vector> give)
	{
		array<vector> ends = {};
		array<float> heads = {};
		Lay(turns, yaw0, give, ends, heads);
		m_aTurns.Clear();
		m_aJoints.Clear();
		m_aYaws.Clear();
		m_aRuns.Clear();
		foreach (float turn : turns)
		{
			m_aTurns.Insert(turn);
		}

		foreach (int k, vector end : ends)
		{
			m_aJoints.Insert(p0 + end);
			m_aYaws.Insert(heads[k] * Math.RAD2DEG);
			if (k == 0)
				continue;

			vector joint = give[k];
			m_aRuns.Insert(1 - joint[1]);
		}
	}
}
#endif
