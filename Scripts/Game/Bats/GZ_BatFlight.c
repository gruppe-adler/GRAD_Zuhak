//! What leaves a group when it is startled: the same group with a bone for every bat, and a flying bat
class GZ_BatKind
{
	ResourceName m_sLeave;	// empty: a single bat, the group itself is hidden
	ResourceName m_sFly;

	//------------------------------------------------------------------------------------------------
	//! \param group  prefab of a hanging group
	//! \return null for groups that cannot fly
	static GZ_BatKind Of(ResourceName group)
	{
		GZ_BatKind kind = new GZ_BatKind();
		string name = FilePath.StripPath(group);
		bool grey = name.Contains("_Grey");
		if (name.Contains("RoostCluster_Patch"))
		{
			kind.m_sFly = "{6B3119AAD19A4A85}Prefabs/Animals/Bats/GZ_Bat_Fly_Myotis.et";
			kind.m_sLeave = "{6B31523402E473B8}Prefabs/Animals/Bats/GZ_Bat_Leave_Myotis_Patch_Brown.et";
			if (grey)
				kind.m_sLeave = "{6B31578E3F25317C}Prefabs/Animals/Bats/GZ_Bat_Leave_Myotis_Patch_Grey.et";
		}
		else if (name.Contains("RoostCluster_Crack"))
		{
			kind.m_sFly = "{6B3119AAD19A4A85}Prefabs/Animals/Bats/GZ_Bat_Fly_Myotis.et";
			kind.m_sLeave = "{6B31DAD57BB7554B}Prefabs/Animals/Bats/GZ_Bat_Leave_Myotis_Crack_Brown.et";
			if (grey)
				kind.m_sLeave = "{6B31B189D9AF3DD7}Prefabs/Animals/Bats/GZ_Bat_Leave_Myotis_Crack_Grey.et";
		}
		else if (name.Contains("RoostCluster_Loose"))
		{
			kind.m_sFly = "{6B3119AAD19A4A85}Prefabs/Animals/Bats/GZ_Bat_Fly_Myotis.et";
			kind.m_sLeave = "{6B31032CA1F7F2D3}Prefabs/Animals/Bats/GZ_Bat_Leave_Myotis_Loose_Brown.et";
			if (grey)
				kind.m_sLeave = "{6B316E9F78FEAEB3}Prefabs/Animals/Bats/GZ_Bat_Leave_Myotis_Loose_Grey.et";
		}
		else if (name.Contains("RoostCluster_Horseshoe"))
		{
			kind.m_sFly = "{6B31875C4764B2A7}Prefabs/Animals/Bats/GZ_Bat_Fly_Horseshoe.et";
			kind.m_sLeave = "{6B3177C44237010F}Prefabs/Animals/Bats/GZ_Bat_Leave_Horseshoe_Loose_Brown.et";
			if (grey)
				kind.m_sLeave = "{6B31DECFF942F859}Prefabs/Animals/Bats/GZ_Bat_Leave_Horseshoe_Loose_Grey.et";
		}
		else if (name.Contains("RoostCluster_Freetailed"))
		{
			kind.m_sFly = "{6B3165BE3B1C7A76}Prefabs/Animals/Bats/GZ_Bat_Fly_Freetailed.et";
			kind.m_sLeave = "{6B31B1B4B0C072F4}Prefabs/Animals/Bats/GZ_Bat_Leave_Freetailed_Crack_Brown.et";
			if (grey)
				kind.m_sLeave = "{6B31DD6AB954A67E}Prefabs/Animals/Bats/GZ_Bat_Leave_Freetailed_Crack_Grey.et";
		}
		else if (name.Contains("FreeHanger_Myotis"))
		{
			kind.m_sFly = "{6B3119AAD19A4A85}Prefabs/Animals/Bats/GZ_Bat_Fly_Myotis.et";
		}
		else if (name.Contains("FreeHanger_Horseshoe"))
		{
			kind.m_sFly = "{6B31875C4764B2A7}Prefabs/Animals/Bats/GZ_Bat_Fly_Horseshoe.et";
		}
		else if (name.Contains("FreeHanger_Freetailed"))
		{
			kind.m_sFly = "{6B3165BE3B1C7A76}Prefabs/Animals/Bats/GZ_Bat_Fly_Freetailed.et";
		}
		else
			return null;
		return kind;
	}
}

//! A hanging group
class GZ_BatGroup
{
	IEntity m_Still;					// what hangs there all day
	IEntity m_Leave;					// takes its place while bats are away
	ref GZ_BatKind m_Kind;
	vector m_vPos;
	ref array<vector> m_aSpots = {};	// claws of every bat
	ref array<int> m_aBones = {};
	ref array<bool> m_aAway = {};
	ref array<bool> m_aDead = {};
	int m_iAway;
	int m_iDead;

	//------------------------------------------------------------------------------------------------
	void Show(int bat, bool here)
	{
		if (m_aAway[bat] != here)
			return;
		m_aAway[bat] = !here;
		if (here)
			m_iAway--;
		else
			m_iAway++;

		if (m_Leave)
		{
			vector mat[4];
			Math3D.MatrixIdentity4(mat);
			if (!here)
			{
				for (int i = 0; i < 3; i++)
				{
					mat[i] = mat[i] * 0.001;
				}
			}
			Animation anim = m_Leave.GetAnimation();
			if (anim)
				anim.SetBoneMatrix(m_Leave, m_aBones[bat], mat);
			m_Leave.Update();
			Visible(m_Leave, m_iAway > 0);
		}
		Visible(m_Still, m_iAway == 0);
	}

	//------------------------------------------------------------------------------------------------
	static void Visible(IEntity entity, bool shown)
	{
		if (!entity)
			return;
		if (shown)
			entity.SetFlags(EntityFlags.VISIBLE, true);
		else
			entity.ClearFlags(EntityFlags.VISIBLE, true);
	}
}

//! One wing pose: left arm, left hand, right arm, right hand
class GZ_BatPose
{
	vector m_aArmL[4];
	vector m_aHandL[4];
	vector m_aArmR[4];
	vector m_aHandR[4];
}

//! All poses of the wings, worked out once
class GZ_BatWings
{
	static const int PHASES = 24;
	static const int LEVELS = 4;		// 0 = gliding .. 3 = full beat
	static const int FOLDS = 33;			// 0 = folded as a hanging bat .. 32 = open
	protected static ref array<ref GZ_BatPose> s_aBeat;
	protected static ref array<ref GZ_BatPose> s_aFold;

	//------------------------------------------------------------------------------------------------
	static GZ_BatPose Beat(float phase, float strength)
	{
		if (!s_aBeat)
			Make();
		int row = Math.ClampInt(Math.Round(strength * (LEVELS - 1)), 0, LEVELS - 1);
		int column = Math.Floor((phase - Math.Floor(phase)) * PHASES);
		return s_aBeat[row * PHASES + Math.ClampInt(column, 0, PHASES - 1)];
	}

	//------------------------------------------------------------------------------------------------
	static GZ_BatPose Fold(float open)
	{
		if (!s_aFold)
			Make();
		return s_aFold[Math.ClampInt(Math.Round(open * (FOLDS - 1)), 0, FOLDS - 1)];
	}

	//------------------------------------------------------------------------------------------------
	//! The wing goes down spread and a little forwards. On the way up the wrist bends and the hand comes in, that halves the span.
	//! The hand follows the arm late, so that the tips whip through
	protected static void Make()
	{
		s_aBeat = {};
		s_aFold = {};
		for (int row = 0; row < LEVELS; row++)
		{
			float s = row / (LEVELS - 1.0);
			for (int i = 0; i < PHASES; i++)
			{
				float a = Math.PI2 * i / PHASES;			// 0 = top, PI = bottom
				float rising = Math.Max(0, -Math.Sin(a - 0.35));
				float falling = Math.Max(0, Math.Sin(a));
				float arm = 9 + s * (44 * Math.Cos(a) - 5);
				float hand = -4 + s * 26 * Math.Cos(a - 1.0);
				float armBack = s * (16 * rising - 13 * falling);
				float handBack = 4 + s * 46 * rising;
				float twist = s * (14 * rising - 11 * falling);
				s_aBeat.Insert(Pose(arm, armBack, twist, hand, handBack));
			}
		}
		for (int i = 0; i < FOLDS; i++)
		{
			float shut = 1 - i / (FOLDS - 1.0);
			s_aFold.Insert(Pose(9 - 45 * shut, 62 * shut, 0, -4 - 20 * shut, 4 + 95 * shut));
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \param arm  degrees up
	//! \param back  degrees towards the tail
	//! \param twist  degrees, front edge up
	protected static GZ_BatPose Pose(float arm, float armBack, float twist, float hand, float handBack)
	{
		GZ_BatPose pose = new GZ_BatPose();
		// angles: around the vertical axis (+ to the right), the cross axis (+ nose down), the long axis
		Math3D.AnglesToMatrix(Vector(-armBack, -twist, -arm), pose.m_aArmL);
		Math3D.AnglesToMatrix(Vector(-handBack, 0, -hand), pose.m_aHandL);
		Math3D.AnglesToMatrix(Vector(armBack, -twist, arm), pose.m_aArmR);
		Math3D.AnglesToMatrix(Vector(handBack, 0, hand), pose.m_aHandR);
		return pose;
	}
}

//! One bat in the air. Where it is follows from its number, the seed and the time
class GZ_BatFlyer
{
	static const int IDLE = 0;
	static const int LEAVING = 1;
	static const int FLYING = 2;
	static const int LANDING = 3;
	protected static const float NEVER = 1000000;	// s

	IEntity m_Entity;
	protected bool m_bWings;
	protected int m_iArmL = -1;
	protected int m_iHandL = -1;
	protected int m_iArmR = -1;
	protected int m_iHandR = -1;

	int m_iState;
	int m_iSeed;
	bool m_bShown;
	GZ_BatGroup m_Group;
	ref array<int> m_aSpots = {};		// the bats of the group it stands for
	GZ_BatLoop m_Loop;
	GZ_BatGate m_Gate;
	vector m_vFrom;						// claws it leaves from
	int m_iTo;							// place in the group it lands at
	float m_fOff;						// s, takes off
	float m_fJoin;						// s, is on its way
	float m_fPass;						// s, passes the gate next time
	float m_fLandAt;					// s, leaves the way to land
	float m_fUntil;						// s, lands at the first pass after this
	float m_fCurve;
	float m_fRate = 1;
	float m_fBeat = 9;					// wing beats per s
	float m_fWild = 1;

	protected int m_iAt;
	vector m_vPos;
	protected vector m_vSpeed;
	protected vector m_vPull;			// m/s2, smoothed
	protected vector m_vHangSide;
	protected float m_fPhase;
	protected float m_fStrength = 1;
	protected bool m_bFresh = true;

	//------------------------------------------------------------------------------------------------
	//! 0..1, always the same for the same numbers
	static float Chance(int a, int b)
	{
		int n = a * 374761393 + b * 668265263;
		n = (n ^ (n >> 13)) * 1274126177;
		n = n ^ (n >> 16);
		int r = n & 1048575;
		return r / 1048575.0;
	}

	//------------------------------------------------------------------------------------------------
	//! -1..1: holds a value, then goes to another one within a part of the period. That gives the sudden turns
	protected float Jink(int layer, float time, float period, float quick)
	{
		float x = time / period + Chance(m_iSeed, layer);
		int k = Math.Floor(x);
		float t = x - k;
		float a = Chance(m_iSeed + layer * 7919, k - 1);
		float b = Chance(m_iSeed + layer * 7919, k);
		t = Math.Min(t / Math.Lerp(quick, 1, Chance(m_iSeed + layer * 104729, k)), 1);
		return 2 * (a + (b - a) * t * t * (3 - 2 * t)) - 1;
	}

	//------------------------------------------------------------------------------------------------
	void Take(IEntity entity)
	{
		m_Entity = entity;
		Animation anim = entity.GetAnimation();
		if (!anim)
			return;
		m_iArmL = anim.GetBoneIndex("ArmL");
		m_iHandL = anim.GetBoneIndex("HandL");
		m_iArmR = anim.GetBoneIndex("ArmR");
		m_iHandR = anim.GetBoneIndex("HandR");
		m_bWings = m_iArmL != -1 && m_iHandL != -1 && m_iArmR != -1 && m_iHandR != -1;
	}

	//------------------------------------------------------------------------------------------------
	void Wings(notnull GZ_BatPose left, notnull GZ_BatPose right)
	{
		if (!m_bWings || !m_Entity)
			return;
		Animation anim = m_Entity.GetAnimation();
		anim.SetBoneMatrix(m_Entity, m_iArmL, left.m_aArmL);
		anim.SetBoneMatrix(m_Entity, m_iHandL, left.m_aHandL);
		anim.SetBoneMatrix(m_Entity, m_iArmR, right.m_aArmR);
		anim.SetBoneMatrix(m_Entity, m_iHandR, right.m_aHandR);
	}

	//------------------------------------------------------------------------------------------------
	//! Faster from now on, without a jump: the same place on its way, the same place where it ends
	void Hurry(float now, float factor)
	{
		m_fWild = Math.Min(m_fWild * 1.5, 1.7);
		m_fBeat = Math.Min(m_fBeat * 1.15, 13);
		if (m_iState != FLYING || m_fLandAt < NEVER || m_fRate * factor > 1.6)
			return;
		m_fRate *= factor;
		m_fJoin = now - (now - m_fJoin) / factor;
		m_fPass = now + (m_fPass - now) / factor;
	}

	//------------------------------------------------------------------------------------------------
	void Leave(float now, vector claws, notnull GZ_BatLoop loop, notnull GZ_BatGate gate)
	{
		m_Loop = loop;
		m_Gate = gate;
		m_vFrom = claws;
		m_fOff = now;
		m_fCurve = GZ_BatRoom.CurveTime(vector.Distance(GZ_BatRoom.Mouth(claws), loop.m_aPos[gate.m_iPoint]));
		m_fJoin = now + m_fCurve;
		m_fPass = m_fJoin + loop.m_fPeriod / m_fRate;
		m_fLandAt = NEVER;
		m_iAt = gate.m_iPoint;
		m_iState = LEAVING;
		float yaw = Chance(m_iSeed, 77) * Math.PI2;
		m_vHangSide = Vector(Math.Cos(yaw), 0, Math.Sin(yaw));
		m_bFresh = true;
	}

	//------------------------------------------------------------------------------------------------
	//! Where it is at this time. Also moves it from one part of its flight to the next
	//! \return false when it has landed
	protected bool Where(float now, array<vector> people, out vector pos)
	{
		if (m_iState == LEAVING && now >= m_fJoin)
			m_iState = FLYING;

		if (m_iState == FLYING)
		{
			// it knows one round ahead whether it will land, so that it comes back to the middle of the way in time
			if (now > m_fPass - 1.2 && m_fLandAt >= NEVER)
			{
				if (m_fPass >= m_fUntil)
					m_fLandAt = m_fPass;
				else
					m_fPass += m_Loop.m_fPeriod / m_fRate;
			}
			if (now >= m_fLandAt)
				m_iState = LANDING;
		}

		vector speed = GZ_BatRoom.SpeedAt(m_Loop, m_Gate) * m_fRate;
		vector gate = m_Loop.m_aPos[m_Gate.m_iPoint];
		if (m_iState == LEAVING)
		{
			pos = GZ_BatRoom.Bow(GZ_BatRoom.Mouth(m_vFrom), "0 -1.2 0", gate, speed, m_fCurve, Math.Clamp((now - m_fOff) / m_fCurve, 0, 1));
			return true;
		}
		if (m_iState == LANDING)
		{
			float t = (now - m_fLandAt) / m_fCurve;
			pos = GZ_BatRoom.Bow(gate, speed, GZ_BatRoom.Mouth(m_Group.m_aSpots[m_iTo]), "0 0.9 0", m_fCurve, Math.Clamp(t, 0, 1));
			return t < 1;
		}

		pos = m_Loop.At(m_Gate.m_fTime + (now - m_fJoin) * m_fRate * m_Gate.m_iSense, m_iAt);
		float free = Math.Clamp(Math.Min(now - m_fJoin, m_fLandAt - now) / 1.1, 0, 1);
		free = free * free * (3 - 2 * free);
		float aside = Wander(1, now, Math.Min(m_Loop.m_fRight, m_Loop.m_fLeft));
		float above = Wander(4, now, Math.Min(m_Loop.m_fUp, m_Loop.m_fDown)) * 0.8;

		// round people
		foreach (vector person : people)
		{
			float dx = pos[0] - person[0];
			float dz = pos[2] - person[2];
			float dy = pos[1] - person[1];
			float d = Math.Sqrt(dx * dx + dz * dz);
			if (d > 1.3 || dy < -0.6 || dy > 2.6)
				continue;
			float push = (1.3 - d) / 1.3;
			push = push * push * (3 - 2 * push);
			vector away = m_Loop.m_vRight;
			float side = 1;
			if (dx * away[0] + dz * away[2] < 0)
				side = -1;
			aside += side * push * 1.0;
			above += push * 0.5;
		}
		aside = Math.Clamp(aside, -m_Loop.m_fLeft, m_Loop.m_fRight) * free;
		above = Math.Clamp(above, -m_Loop.m_fDown, m_Loop.m_fUp) * free;
		pos = pos + m_Loop.m_vRight * aside;
		pos[1] = pos[1] + above + 0.008 * Math.Sin(m_fPhase * Math.PI2);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! m beside the way: a slow drift, sudden turns every second, small twitches
	protected float Wander(int layer, float now, float room)
	{
		return Jink(layer, now, 3.7, 0.7) * room * 0.6 + (Jink(layer + 1, now, 1.15, 0.42) * Math.Min(room * 0.5, 0.42) + Jink(layer + 2, now, 0.52, 0.5) * Math.Min(room * 0.2, 0.11)) * m_fWild;
	}

	//------------------------------------------------------------------------------------------------
	//! \param detail  false: far away, the wings may stay as they are this time
	//! \return false when it has landed
	bool Move(float now, float dt, bool detail, notnull array<vector> people)
	{
		vector pos;
		bool up = Where(now, people, pos);
		if (m_bFresh)
		{
			m_vPos = pos;
			m_vSpeed = "0 -1.2 0";
			m_vPull = vector.Zero;
			m_fPhase = Chance(m_iSeed, 5);
		}
		if (dt > 0.0005 && !m_bFresh)
		{
			vector speed = (pos - m_vPos) * (1 / dt);
			float k = Math.Min(dt / 0.07, 1);
			vector pull = (speed - m_vSpeed) * (1 / dt);
			float hard = pull.Length();
			if (hard > 25)
				pull = pull * (25 / hard);
			m_vPull = m_vPull + (pull - m_vPull) * k;
			m_vSpeed = m_vSpeed + (speed - m_vSpeed) * Math.Min(dt / 0.05, 1);
		}
		m_bFresh = false;
		m_vPos = pos;
		if (!m_Entity)
			return up;

		// the back leans towards the inside of the bend, the slower the steeper the body
		float fast = m_vSpeed.Length();
		vector ahead = m_vSpeed;
		if (fast < 0.2)
			ahead = m_vHangSide * 0.2;
		ahead.Normalize();
		vector top = "0 9.81 0" + m_vPull * 0.85;
		top = top - ahead * vector.Dot(top, ahead);
		if (top.LengthSq() < 0.01)
			top = m_vHangSide;
		top.Normalize();
		float rear = Math.Lerp(0.45, 0.1, Math.Clamp((fast - 1) / 5, 0, 1));
		ahead = ahead + top * rear;

		// head down when it lets go and when it takes hold again: it turns over within a third of a second
		float hang = 0;
		if (m_iState == LEAVING)
			hang = 1 - Math.Clamp((now - m_fOff - 0.05) / 0.3, 0, 1);
		else if (m_iState == LANDING)
			hang = Math.Clamp((now - m_fLandAt - m_fCurve + 0.36) / 0.34, 0, 1);
		if (hang > 0)
		{
			float h = hang * hang * (3 - 2 * hang);
			ahead = ahead.Normalized() * (1 - h) - vector.Up * h;
			top = top * (1 - h) + m_vHangSide * h;
		}
		ahead.Normalize();
		vector mat[4];
		Math3D.DirectionAndUpMatrix(ahead, top, mat);
		mat[3] = pos;
		m_Entity.SetWorldTransform(mat);

		if (detail && m_bWings)
		{
			// climbing and slow flight cost more: faster beats. Now and then the wings pause for a moment
			float work = 1 + Math.Clamp(m_vSpeed[1] * 0.12, -0.25, 0.25) + Math.Clamp((3 - fast) * 0.08, 0, 0.2);
			m_fPhase += dt * m_fBeat * work;
			float want = 1;
			if (Chance(m_iSeed + 31, Math.Floor(now / 0.31)) < 0.1 && m_iState == FLYING)
				want = 0;
			else if (m_vSpeed[1] < -1.2 && m_iState == FLYING)
				want = 0.6;
			m_fStrength = m_fStrength + (want - m_fStrength) * Math.Min(dt / 0.05, 1);
			Animation anim = m_Entity.GetAnimation();
			GZ_BatPose pose;
			if (hang > 0.25)
				pose = GZ_BatWings.Fold(1 - (hang - 0.25) / 0.75);
			else
				pose = GZ_BatWings.Beat(m_fPhase, m_fStrength);
			anim.SetBoneMatrix(m_Entity, m_iArmL, pose.m_aArmL);
			anim.SetBoneMatrix(m_Entity, m_iHandL, pose.m_aHandL);
			anim.SetBoneMatrix(m_Entity, m_iArmR, pose.m_aArmR);
			anim.SetBoneMatrix(m_Entity, m_iHandR, pose.m_aHandR);
		}
		m_Entity.Update();
		return up;
	}

	//------------------------------------------------------------------------------------------------
	vector Speed()
	{
		return m_vSpeed;
	}
}

//! All bats of a roost once something has startled them
class GZ_BatFlight
{
	protected static const float BEHIND = 1.5;	// an explosion behind a rock counts as this much further away
	protected static const float NEAR = 28;		// m, wings beat closer than this
	protected static const float SPREAD = 45;	// s, within which they come back

	ref GZ_BatRoom m_Room = new GZ_BatRoom();
	ref array<ref GZ_BatGroup> m_aGroups = {};
	ref array<ref GZ_BatFlyer> m_aFlyers = {};
	ref GZ_BatHits m_Hits;
	ref array<int> m_aGone;		// all dead of this roost, kept by the roost while nobody is near
	float m_fPanic;				// 0..1, how hard the next fright is
	int m_iUp;					// bats in the air
	float m_fNow;				// s since the roost was set up, on the clock of the server
	float m_fCalmAt;			// s, from here on they may land

	protected BaseWorld m_World;
	protected GZ_EBatArchetype m_eKind;
	protected int m_iSeed;
	protected int m_iWave;
	protected int m_iMost;
	protected int m_iFrame;
	protected int m_iStart;				// ms on the clock of the server at which m_fNow is 0
	protected float m_fSpread = SPREAD;
	protected int m_iBig = 3;		// pieces of a torn bat: wings and halves
	protected int m_iSmall = 3;		// flesh, skin, bones
	protected int m_iFailed;

	//------------------------------------------------------------------------------------------------
	void Start(BaseWorld world, vector home, notnull array<IEntity> bats, notnull array<ResourceName> groups, GZ_EBatArchetype kind, int seed, int most, float reach)
	{
		m_World = world;
		m_Hits = new GZ_BatHits(world);
		m_eKind = kind;
		m_iSeed = seed;
		m_iMost = most;
		Rebase();
		array<vector> places = {};
		foreach (int i, IEntity bat : bats)
		{
			GZ_BatKind type = GZ_BatKind.Of(groups[i]);
			if (!bat || !type)
				continue;
			GZ_BatGroup group = new GZ_BatGroup();
			group.m_Still = bat;
			group.m_Kind = type;
			group.m_vPos = bat.GetOrigin();
			m_aGroups.Insert(group);
			places.Insert(group.m_vPos);
		}
		if (places.IsEmpty())
			return;

		float speed = 4.8;
		int loops = 7;
		if (kind == GZ_EBatArchetype.FLUTTERER)
			speed = 3.6;
		else if (kind == GZ_EBatArchetype.FAST_AIR)
			speed = 6;
		m_Room.Start(world, home, places, reach, speed, loops, seed);
	}

	//------------------------------------------------------------------------------------------------
	//! ms on the clock all machines share
	protected int Clock()
	{
		ChimeraWorld world = ChimeraWorld.CastFrom(m_World);
		if (!world)
			return m_World.GetWorldTime();
		return Math.Max(world.GetServerTimestamp().DiffMilliseconds(null), 0);
	}

	//------------------------------------------------------------------------------------------------
	//! Counts from the last full minute, while nobody flies: small numbers, and the same ones on every machine
	protected void Rebase()
	{
		int clock = Clock();
		m_iStart = clock - clock % 60000;
		m_fNow = (clock - m_iStart) * 0.001;
		m_fCalmAt = 0;
	}

	//------------------------------------------------------------------------------------------------
	bool CanFly()
	{
		return !m_aGroups.IsEmpty() && m_Room.m_bReady && !m_Room.m_aLoops.IsEmpty();
	}

	//------------------------------------------------------------------------------------------------
	//! \return true while something is left to prepare: the ways, then the bats, a few in every frame
	bool Prepare()
	{
		if (m_aGroups.IsEmpty())
			return false;
		foreach (int g, GZ_BatGroup group : m_aGroups)
		{
			if (group.m_aSpots.IsEmpty())
			{
				FindSpots(group);
				BuryAgain(g);
				return true;
			}
		}
		if (!m_Room.m_bReady)
		{
			m_Room.Work(24);
			return true;
		}
		if (m_Room.m_aLoops.IsEmpty())
			return false;

		int all = 0;
		foreach (GZ_BatGroup group : m_aGroups)
		{
			all += group.m_aSpots.Count();
		}
		if (m_aFlyers.Count() >= Math.Min(all, m_iMost) || m_iFailed > 5)
			return false;

		GZ_BatFlyer flyer = new GZ_BatFlyer();
		IEntity body = Spawn(m_aGroups[m_aFlyers.Count() % m_aGroups.Count()].m_Kind.m_sFly, null);
		if (!body)
		{
			m_iFailed++;
			return true;
		}
		GZ_BatGroup.Visible(body, false);
		flyer.Take(body);
		m_aFlyers.Insert(flyer);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected IEntity Spawn(ResourceName prefab, IEntity place)
	{
		Resource resource = Resource.Load(prefab);
		if (!resource || !resource.IsValid())
			return null;
		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		if (place)
			place.GetWorldTransform(params.Transform);
		else
			params.Transform[3] = m_aGroups[0].m_vPos;
		return GetGame().SpawnEntityPrefabLocal(resource, m_World, params);
	}

	//------------------------------------------------------------------------------------------------
	protected void FindSpots(notnull GZ_BatGroup group)
	{
		if (!group.m_Kind.m_sLeave.IsEmpty())
		{
			group.m_Leave = Spawn(group.m_Kind.m_sLeave, group.m_Still);
			if (group.m_Leave && group.m_Leave.GetAnimation())
			{
				Animation anim = group.m_Leave.GetAnimation();
				array<string> names = {};
				anim.GetBoneNames(names);
				foreach (string name : names)
				{
					int bone = anim.GetBoneIndex(name);
					vector mat[4];
					if (name.Length() != 3 || !name.StartsWith("b") || bone == -1 || !anim.GetBoneMatrix(bone, mat))
						continue;
					group.m_aBones.Insert(bone);
					group.m_aSpots.Insert(group.m_Leave.CoordToParent(mat[3]));
					group.m_aAway.Insert(false);
					group.m_aDead.Insert(false);
				}
			}
			GZ_BatGroup.Visible(group.m_Leave, false);
		}
		if (group.m_aSpots.IsEmpty())
		{
			group.m_aSpots.Insert(group.m_vPos);
			group.m_aAway.Insert(false);
			group.m_aDead.Insert(false);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Bats let go
	//! \param share  0..1 of the bats of every group
	//! \param from  they start there and the others follow
	//! \param only  this group alone, -1 = all
	//! \param last  s they stay in the air at least
	void Startle(float share, vector from, int only, float last)
	{
		if (!CanFly())
			return;
		if (!Any())
			Rebase();
		m_iWave++;
		// the same step of the clock on all machines, although they notice it a moment apart
		float start = Math.Ceil(m_fNow * 5) * 0.2;
		int left = 0;
		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState == GZ_BatFlyer.IDLE)
				left++;
		}

		int hanging = 0;
		foreach (int i, GZ_BatGroup group : m_aGroups)
		{
			if (only < 0 || only == i)
				hanging += group.m_aSpots.Count() - group.m_iAway;
		}
		if (hanging == 0)
			return;

		int seed = m_iSeed + m_iWave * 5003;
		float each = Math.Min(left / Math.Max(hanging * share, 1), 1);
		foreach (int i, GZ_BatGroup group : m_aGroups)
		{
			if (only >= 0 && only != i)
				continue;
			if (m_Room.m_aGates[i].IsEmpty())
				continue;

			array<int> going = {};
			for (int k = 0; k < group.m_aSpots.Count(); k++)
			{
				if (!group.m_aAway[k] && (share >= 1 || GZ_BatFlyer.Chance(seed + i, k) < share))
					going.Insert(k);
			}
			// one that hangs alone or in a small group: at least one lets go
			if (going.IsEmpty() && only == i)
			{
				int first = group.m_aAway.Find(false);
				if (first != -1)
					going.Insert(first);
			}
			if (going.IsEmpty())
				continue;

			int count = Math.ClampInt(Math.Round(going.Count() * each), 1, going.Count());
			array<GZ_BatFlyer> team = {};
			foreach (GZ_BatFlyer flyer : m_aFlyers)
			{
				if (team.Count() < count && flyer.m_iState == GZ_BatFlyer.IDLE)
					team.Insert(flyer);
			}
			if (team.IsEmpty())
				return;

			float delay = Math.Min(vector.Distance(from, group.m_vPos) / 9, 1.2);
			foreach (int n, int bat : going)
			{
				GZ_BatFlyer flyer = team[n % team.Count()];
				if (flyer.m_iState == GZ_BatFlyer.IDLE)
				{
					int id = seed + i * 131 + n;
					flyer.m_iSeed = id;
					flyer.m_Group = group;
					flyer.m_aSpots.Clear();
					flyer.m_iTo = bat;
					flyer.m_fRate = Math.Lerp(0.82, 1.18, GZ_BatFlyer.Chance(id, 1)) * (1 + 0.3 * m_fPanic);
					flyer.m_fUntil = start + last + GZ_BatFlyer.Chance(id, 2) * Math.Min(last, SPREAD);
					flyer.m_fBeat = 10 * Math.Lerp(0.9, 1.12, GZ_BatFlyer.Chance(id, 3));
					flyer.m_fWild = 1 + 0.7 * m_fPanic;
					if (m_eKind == GZ_EBatArchetype.FLUTTERER)
						flyer.m_fBeat *= 0.92;
					if (m_eKind == GZ_EBatArchetype.FAST_AIR)
						flyer.m_fWild *= 0.6;
					array<ref GZ_BatGate> gates = m_Room.m_aGates[i];
					GZ_BatGate gate = gates[Math.ClampInt(Math.Floor(GZ_BatFlyer.Chance(id, 4) * gates.Count()), 0, gates.Count() - 1)];
					flyer.Leave(start + (delay + GZ_BatFlyer.Chance(id, 6) * GZ_BatFlyer.Chance(id, 9) * 2.2) * (1 - 0.65 * m_fPanic), group.m_aSpots[bat], m_Room.m_aLoops[gate.m_iLoop], gate);
				}
				flyer.m_aSpots.Insert(bat);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Nobody lands before this time from now
	void Unrest(float last)
	{
		m_fCalmAt = Math.Max(m_fCalmAt, m_fNow + last);
		m_fSpread = Math.Min(last, SPREAD);
	}

	//------------------------------------------------------------------------------------------------
	void Frame(float dt, notnull array<vector> people)
	{
		// the clock of the server moves in steps, the bats must not: count frames and follow it slowly
		m_fNow += dt;
		float late = (Clock() - m_iStart) * 0.001 - m_fNow;
		if (Math.AbsFloat(late) > 0.5)
			m_fNow += late;
		else
			m_fNow += late * Math.Min(dt * 0.4, 0.05);
		m_iFrame++;
		m_Hits.Frame(dt);
		if (m_iUp == 0 && !Any())
			return;

		vector camera[4];
		m_World.GetCurrentCamera(camera);
		m_iUp = 0;
		foreach (int n, GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState == GZ_BatFlyer.IDLE || m_fNow < flyer.m_fOff)
				continue;

			// it has just let go
			if (!flyer.m_aSpots.IsEmpty() && !flyer.m_Group.m_aAway[flyer.m_aSpots[0]])
			{
				foreach (int bat : flyer.m_aSpots)
				{
					flyer.m_Group.Show(bat, false);
				}
			}
			if (!flyer.m_bShown)
			{
				flyer.m_bShown = true;
				GZ_BatGroup.Visible(flyer.m_Entity, true);
			}

			if (flyer.m_iState == GZ_BatFlyer.FLYING && flyer.m_fUntil < m_fCalmAt)
				flyer.m_fUntil = m_fCalmAt + GZ_BatFlyer.Chance(flyer.m_iSeed, 8) * m_fSpread;

			m_iUp++;
			bool near = vector.DistanceSq(flyer.m_vPos, camera[3]) < NEAR * NEAR;
			if (flyer.Move(m_fNow, dt, near || (n + m_iFrame) % 4 == 0, people))
				continue;

			// landed: this one hangs again. If the bat stands for others too, it goes round once more
			int spot = flyer.m_iTo;
			flyer.m_Group.Show(spot, true);
			flyer.m_aSpots.RemoveItem(spot);
			if (flyer.m_aSpots.IsEmpty())
			{
				flyer.m_iState = GZ_BatFlyer.IDLE;
				flyer.m_bShown = false;
				GZ_BatGroup.Visible(flyer.m_Entity, false);
				continue;
			}
			vector claws = flyer.m_Group.m_aSpots[spot];
			flyer.m_iTo = flyer.m_aSpots[0];
			flyer.m_iSeed += 17;
			flyer.Leave(m_fNow, claws, flyer.m_Loop, flyer.m_Gate);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool Any()
	{
		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState != GZ_BatFlyer.IDLE)
				return true;
		}
		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Middle of the bats in the air, for the sound
	vector Centre(vector other)
	{
		vector sum = vector.Zero;
		int n = 0;
		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState == GZ_BatFlyer.IDLE || m_fNow < flyer.m_fOff)
				continue;
			sum = sum + flyer.m_vPos;
			n++;
		}
		if (n == 0)
			return other;
		return sum * (1.0 / n);
	}

	//------------------------------------------------------------------------------------------------
	int Living()
	{
		int n = 0;
		foreach (GZ_BatGroup group : m_aGroups)
		{
			n += group.m_aSpots.Count() - group.m_iDead;
		}
		return n;
	}

	//------------------------------------------------------------------------------------------------
	//! Those that were killed before the player went away stay away
	protected void BuryAgain(int index)
	{
		if (!m_aGone)
			return;
		GZ_BatGroup group = m_aGroups[index];
		foreach (int key : m_aGone)
		{
			int spot = key % 1000;
			if (key / 1000 != index || spot >= group.m_aSpots.Count() || group.m_aDead[spot])
				continue;
			group.m_aDead[spot] = true;
			group.m_iDead++;
			group.Show(spot, false);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! This one is dead: it never hangs there again
	protected void Bury(notnull GZ_BatGroup group, int spot)
	{
		if (group.m_aDead[spot])
			return;
		group.m_aDead[spot] = true;
		group.m_iDead++;
		group.Show(spot, false);
		if (m_aGone)
			m_aGone.Insert(m_aGroups.Find(group) * 1000 + spot);

		// somebody was going to fly for it
		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState == GZ_BatFlyer.IDLE || flyer.m_Group != group || !flyer.m_aSpots.Contains(spot))
				continue;
			flyer.m_aSpots.RemoveItem(spot);
			if (flyer.m_aSpots.IsEmpty())
			{
				flyer.m_iState = GZ_BatFlyer.IDLE;
				flyer.m_bShown = false;
				GZ_BatGroup.Visible(flyer.m_Entity, false);
			}
			else if (flyer.m_iTo == spot)
			{
				flyer.m_iTo = flyer.m_aSpots[0];
				if (m_fNow < flyer.m_fOff)
					flyer.m_vFrom = group.m_aSpots[flyer.m_iTo];
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \param flutter  s it lives on, 0 = dead, less = torn up, nothing is left
	protected void KillHanging(notnull GZ_BatGroup group, int spot, vector vel, float flutter)
	{
		vector pos = GZ_BatRoom.Mouth(group.m_aSpots[spot]) + vector.Up * 0.08;
		Bury(group, spot);
		if (flutter < 0)
		{
			m_Hits.Tear(group.m_Kind.m_sFly, pos - vector.Up * 0.12, vel, 3, m_iBig, m_iSmall);
			return;
		}
		m_Hits.Later(group.m_Kind.m_sFly, pos, vel, flutter);
	}

	//------------------------------------------------------------------------------------------------
	protected void KillFlyer(notnull GZ_BatFlyer flyer, vector vel, float flutter)
	{
		GZ_BatGroup group = flyer.m_Group;
		int spot = flyer.m_iTo;
		vector pos = flyer.m_vPos;
		vector going = flyer.Speed();
		vector ahead = going;
		if (ahead.LengthSq() < 0.01)
			ahead = "0 0 1";
		ahead.Normalize();
		GZ_BatLoop loop = flyer.m_Loop;
		GZ_BatGate gate = flyer.m_Gate;
		array<int> rest = {};
		foreach (int other : flyer.m_aSpots)
		{
			if (other != spot)
				rest.Insert(other);
		}
		flyer.m_aSpots.Clear();
		flyer.m_iState = GZ_BatFlyer.IDLE;
		flyer.m_bShown = false;
		Bury(group, spot);

		if (flutter < 0)
		{
			GZ_BatGroup.Visible(flyer.m_Entity, false);
			m_Hits.Tear(group.m_Kind.m_sFly, pos, going * 0.4 + vel, 3, m_iBig, m_iSmall);
		}
		else
		{
			IEntity body = flyer.m_Entity;
			IEntity next = Spawn(group.m_Kind.m_sFly, null);
			if (next)
			{
				GZ_BatGroup.Visible(next, false);
				flyer.Take(next);
			}
			else
			{
				flyer.m_Entity = null;
			}
			if (body)
				m_Hits.Fall(body, pos, going * 0.6 + vel, ahead, flutter);
		}

		// it stood for others too: the next one of them comes off the ceiling
		if (rest.IsEmpty())
			return;
		flyer.m_aSpots.Copy(rest);
		flyer.m_iTo = rest[0];
		flyer.m_iSeed += 17;
		flyer.Leave(m_fNow + Math.RandomFloat(0.3, 2.5), group.m_aSpots[rest[0]], loop, gate);
	}

	//------------------------------------------------------------------------------------------------
	//! m from a place to the line of a shot
	protected float Off(vector pos, vector from, vector dir, float far)
	{
		float along = Math.Clamp(vector.Dot(pos - from, dir), 0, far);
		return vector.Distance(pos, from + dir * along);
	}

	//------------------------------------------------------------------------------------------------
	//! A bullet flies through the roost
	//! \return bats hit
	int Shot(vector from, vector dir, float far, bool heavy)
	{
		int hits = 0;
		vector push = dir * 2.5;
		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState == GZ_BatFlyer.IDLE || m_fNow < flyer.m_fOff || !flyer.m_bShown)
				continue;
			vector pos = flyer.m_vPos;
			float off = Off(pos, from, dir, far);
			if (off > 0.15)
				continue;
			hits++;
			m_Hits.Stain(pos, dir + Vector(0, -0.1, 0), 3, Math.RandomFloat(0.15, 0.3), true);
			if (off < 0.05)
			{
				m_Hits.Blood(pos, dir, 1);
				if (heavy)
					KillFlyer(flyer, push, -1);
				else
					KillFlyer(flyer, push, 0);
			}
			else
			{
				// only the wing
				m_Hits.Blood(pos, dir, 0.5);
				KillFlyer(flyer, vector.Zero, Math.RandomFloat(3, 9));
			}
		}

		foreach (GZ_BatGroup group : m_aGroups)
		{
			if (Off(group.m_vPos, from, dir, far) > 0.8)
				continue;
			int torn = 0;
			for (int k = 0; k < group.m_aSpots.Count() && torn < 6; k++)
			{
				if (group.m_aAway[k] || Off(GZ_BatRoom.Mouth(group.m_aSpots[k]) + vector.Up * 0.1, from, dir, far + 0.15) > 0.05)
					continue;
				torn++;
				if (torn == 1)
				{
					m_Hits.Blood(group.m_aSpots[k] - vector.Up * 0.06, -dir - vector.Up * 0.7, 1.2);
					m_Hits.Stain(group.m_aSpots[k] - vector.Up * 0.1, dir, 1, Math.RandomFloat(0.2, 0.35), true);
				}
				float flutter = 0;
				if (heavy)
					flutter = -1;
				else if (GZ_BatFlyer.Chance(m_iSeed + k, 11) < 0.35)
					flutter = 3 + 6 * GZ_BatFlyer.Chance(m_iSeed + k, 12);
				KillHanging(group, k, push * 0.4, flutter);
			}
			hits += torn;
		}
		return hits;
	}

	//------------------------------------------------------------------------------------------------
	//! What an explosion does to a bat. The same on every machine, because the numbers come from the seed
	//! \param chance  number of the bat
	//! \param flutter  as in KillHanging
	//! \return false when it gets away
	protected bool Struck(float away, float radius, int chance, out float flutter)
	{
		float luck = GZ_BatFlyer.Chance(m_iSeed + 97, chance);
		flutter = 0;
		if (away < radius)
		{
			// close by more than half are torn to pieces
			if (luck < 0.55)
				flutter = -1;
			return luck < 0.93;
		}
		if (away < radius * 1.6)
		{
			if (luck < 0.12)
				flutter = -1;
			else if (luck < 0.35)
				flutter = 3 + luck * 12;
			return luck < 0.72;
		}
		if (away < radius * 2.8)
		{
			// every second one is dead when it lands
			flutter = 0;
			if (luck > 0.22)
				flutter = 2 + luck * 16;
			return luck < 0.45;
		}
		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! \param radius  m, 4 = a hand grenade
	//! \return bats hit
	int Blast(vector centre, float radius)
	{
		// many at once: fewer pieces of each, or it gets slow
		m_iBig = 1;
		m_iSmall = 1;
		if (Living() < 100)
		{
			m_iBig = 2;
			m_iSmall = 3;
		}
		float reach = radius * 2.8;
		vector from = centre + vector.Up * 0.25;
		int hits = 0;
		int blood = GZ_BatHits.MostBlood();
		float flutter;
		foreach (int n, GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState == GZ_BatFlyer.IDLE || m_fNow < flyer.m_fOff || !flyer.m_bShown)
				continue;
			vector pos = flyer.m_vPos;
			float away = vector.Distance(pos, centre);
			if (away > reach)
				continue;
			if (m_Hits.Free(from, pos) < 0.97)
				away = away * BEHIND;
			if (!Struck(away, radius, flyer.m_iSeed + 3, flutter))
				continue;
			hits++;
			vector way = (pos - from).Normalized();
			if (blood > 0 && (flutter < 0 || n % 3 == 0))
			{
				blood--;
				m_Hits.Blood(pos, way, 1.6);
			}
			// it stands for others that are in the air too: most of them die with it
			vector push = way * (Math.Max(1 - away / reach, 0.1) * 11);
			for (int s = flyer.m_aSpots.Count() - 1; s >= 0; s--)
			{
				int other = flyer.m_aSpots[s];
				if (other == flyer.m_iTo || GZ_BatFlyer.Chance(m_iSeed + 31, flyer.m_iSeed + other) > 0.65)
					continue;
				flyer.m_aSpots.Remove(s);
				vector aside = pos + Vector(Math.RandomFloat(-0.6, 0.6), Math.RandomFloat(-0.2, 0.3), Math.RandomFloat(-0.6, 0.6));
				if (m_Hits.Free(pos, aside) < 1)
					aside = pos;
				Bury(flyer.m_Group, other);
				if (s % 2 == 0)
					m_Hits.Tear(flyer.m_Group.m_Kind.m_sFly, aside, push, 3, m_iBig, m_iSmall);
				else
					m_Hits.Later(flyer.m_Group.m_Kind.m_sFly, aside, push, 0);
				hits++;
			}
			KillFlyer(flyer, push, flutter);
		}

		foreach (int g, GZ_BatGroup group : m_aGroups)
		{
			if (vector.Distance(group.m_vPos, centre) > reach + 0.6)
				continue;
			int torn = 0;
			for (int k = 0; k < group.m_aSpots.Count(); k++)
			{
				if (group.m_aAway[k])
					continue;
				vector pos = GZ_BatRoom.Mouth(group.m_aSpots[k]);
				float away = vector.Distance(pos, centre);
				if (away > reach)
					continue;
				if (m_Hits.Free(from, pos) < 0.95)
					away = away * BEHIND;
				if (!Struck(away, radius, g * 1000 + k, flutter))
					continue;
				torn++;
				vector way = (pos - from).Normalized();
				if (torn % 7 == 1 && torn < 30)
					m_Hits.Stain(pos, way + Vector(Math.RandomFloat(-1, 1), Math.RandomFloat(-0.2, 0.6), Math.RandomFloat(-1, 1)), 2.5, Math.RandomFloat(0.2, 0.7), true);
				if (blood > 0 && torn % 9 == 1)
				{
					blood--;
					m_Hits.Blood(pos, -way - vector.Up, 2.2);
				}
				// flung off the ceiling: away from the blast and thrown back by the rock into the room
				float hard = 7 * Math.Max(1 - away / reach, 0.15);
				vector vel = Vector(way[0], 0, way[2]) * hard * Math.RandomFloat(-1.1, 0.7);
				vel = vel + Vector(Math.RandomFloat(-1, 1), Math.RandomFloat(-0.6, 0.2), Math.RandomFloat(-1, 1)) * hard;
				KillHanging(group, k, vel, flutter);
			}
			hits += torn;
		}

		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_iState != GZ_BatFlyer.IDLE)
				flyer.Hurry(m_fNow, 1.3);
		}
		m_iBig = 3;
		m_iSmall = 3;
		return hits;
	}

	//------------------------------------------------------------------------------------------------
	void Clear()
	{
		if (m_Hits)
			m_Hits.Clear();
		foreach (GZ_BatFlyer flyer : m_aFlyers)
		{
			if (flyer.m_Entity)
				SCR_EntityHelper.DeleteEntityAndChildren(flyer.m_Entity);
		}
		foreach (GZ_BatGroup group : m_aGroups)
		{
			if (group.m_Leave)
				SCR_EntityHelper.DeleteEntityAndChildren(group.m_Leave);
		}
		m_aFlyers.Clear();
		m_aGroups.Clear();
		m_iUp = 0;
	}
}
