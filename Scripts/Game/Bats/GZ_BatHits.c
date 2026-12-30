//! A piece that waits for its turn, so that an explosion does not build all of them in one frame
class GZ_BatBit
{
	ResourceName m_sPrefab;
	vector m_vPos;
	vector m_vVel;
	float m_fMost;
	float m_fFlutter;
	bool m_bWhole;		// not a piece but a dead bat
}

//! A dead or wounded bat: falls, flutters on the ground for a while, lies still
class GZ_BatBody
{
	static const int FALLS = 0;
	static const int FLUTTERS = 1;
	static const int LIES = 2;

	ref GZ_BatFlyer m_Bat;
	int m_iState;
	vector m_vPos;
	vector m_vVel;
	vector m_vAhead;
	vector m_vUp = "0 1 0";
	vector m_vAxis;				// it tumbles around this
	float m_fSpin;				// rad/s
	float m_fAge;
	float m_fFlutter;			// s it still moves on the ground, 0 = dead before it falls
	float m_fHop;				// s, > 0 = it rests, < 0 = it struggles
	float m_fWhole;				// s, as long as it struggles in all
	float m_fPower;				// 0..1, how hard at the moment
	float m_fPhase;
	float m_fLimp;				// 0..1, how far the wings lie open in the end
	float m_fMost;				// m/s it falls at most, 0 = as a bat
	float m_fHigh;				// m, its middle above the ground
	bool m_bStain;				// leaves blood where it lands

	//------------------------------------------------------------------------------------------------
	void Pose()
	{
		if (m_iState != FALLS)
		{
			// half open wings that shiver and push, never a full beat; at rest they sink to where they stay
			float left = m_fLimp + m_fPower * 0.4 * Math.Sin(m_fPhase * 6.28);
			float right = 1 - m_fLimp * 0.6 + m_fPower * 0.3 * Math.Sin(m_fPhase * 6.28 + 2.2);
			m_Bat.Wings(GZ_BatWings.Fold(Math.Clamp(left, 0, 1)), GZ_BatWings.Fold(Math.Clamp(right, 0, 1)));
		}
		else if (m_fFlutter > 0)
			// one wing does not work any more
			m_Bat.Wings(GZ_BatWings.Beat(m_fPhase, 1), GZ_BatWings.Fold(0.3 + 0.3 * Math.Sin(m_fPhase * 9)));
		else
			m_Bat.Wings(GZ_BatWings.Fold(0.5 + 0.4 * Math.Sin(m_fAge * 11)), GZ_BatWings.Fold(0.5 + 0.4 * Math.Sin(m_fAge * 9 + 2)));
	}

	//------------------------------------------------------------------------------------------------
	void Place()
	{
		vector mat[4];
		vector up = m_vUp;
		vector pos = m_vPos;
		if (m_iState == FLUTTERS && m_fPower > 0)
		{
			// it rolls from side to side on its belly
			up = up + (m_vAhead * m_vUp) * (0.45 * m_fPower * Math.Sin(m_fPhase * 3.14 + 0.7));
			up.Normalize();
			pos = pos + m_vUp * (0.012 * m_fPower * Math.AbsFloat(Math.Sin(m_fPhase * 3.14)));
		}
		vector ahead = m_vAhead - up * vector.Dot(m_vAhead, up);
		if (ahead.LengthSq() < 0.001)
			ahead = Vector(up[1], -up[0], 0.01);
		ahead.Normalize();
		Math3D.DirectionAndUpMatrix(ahead, up, mat);
		mat[3] = pos;
		m_Bat.m_Entity.SetWorldTransform(mat);
		m_Bat.m_Entity.Update();
	}
}

//! The dead of one roost on this machine
class GZ_BatHits
{
	protected static const int MOST = 90;				// bodies of one roost
	protected static const int MOST_AT_ONCE = 60;		// dead bats of one explosion, the rest is torn to nothing
	protected static const int MOST_BLOOD = 14;			// effects of one explosion
	protected static const float HIGH = 0.018;			// m, middle of the body above the ground
	protected static const int MOST_BITS = 130;			// torn off pieces of one roost
	protected static const int BITS_FRAME = 9;			// built in one frame
	protected static const int MOST_STAINS = 60;		// on the rock around one roost
	protected static const float STAIN_SEC = 600;
	protected static const ref array<ResourceName> MYOTIS = {
		"{6B3145C614DEF84B}Prefabs/Animals/Bats/Bits/GZ_BatBit_Myotis_WingA.et",
		"{6B31017CE7EEB286}Prefabs/Animals/Bats/Bits/GZ_BatBit_Myotis_WingB.et",
		"{6B31F769AC4E8F60}Prefabs/Animals/Bats/Bits/GZ_BatBit_Myotis_Front.et",
		"{6B31D34A90B05E6C}Prefabs/Animals/Bats/Bits/GZ_BatBit_Myotis_Rear.et"
	};
	protected static const ref array<ResourceName> HORSESHOE = {
		"{6B3122C57DF0F990}Prefabs/Animals/Bats/Bits/GZ_BatBit_Horseshoe_WingA.et",
		"{6B31348F4CE3B78C}Prefabs/Animals/Bats/Bits/GZ_BatBit_Horseshoe_WingB.et",
		"{6B314B0A60549741}Prefabs/Animals/Bats/Bits/GZ_BatBit_Horseshoe_Front.et",
		"{6B31AEE1F5898823}Prefabs/Animals/Bats/Bits/GZ_BatBit_Horseshoe_Rear.et"
	};
	protected static const ref array<ResourceName> FREETAILED = {
		"{6B31335FE2C91616}Prefabs/Animals/Bats/Bits/GZ_BatBit_Freetailed_WingA.et",
		"{6B317999E03F0FA9}Prefabs/Animals/Bats/Bits/GZ_BatBit_Freetailed_WingB.et",
		"{6B311DFBED27C91F}Prefabs/Animals/Bats/Bits/GZ_BatBit_Freetailed_Front.et",
		"{6B31174D425CFA4D}Prefabs/Animals/Bats/Bits/GZ_BatBit_Freetailed_Rear.et"
	};
	//! Flesh, skin, bones: the same for all
	protected static const ref array<ResourceName> SMALL = {
		"{6B319ABEA1CCD72A}Prefabs/Animals/Bats/Bits/GZ_BatBit_Lump1.et",
		"{6B31A3DA7C4B9485}Prefabs/Animals/Bats/Bits/GZ_BatBit_Lump2.et",
		"{6B318FA90CB15AAE}Prefabs/Animals/Bats/Bits/GZ_BatBit_Lump3.et",
		"{6B31593F4F61632D}Prefabs/Animals/Bats/Bits/GZ_BatBit_Lump4.et",
		"{6B31691281F6BF7A}Prefabs/Animals/Bats/Bits/GZ_BatBit_Scrap1.et",
		"{6B315FA4B76EB20F}Prefabs/Animals/Bats/Bits/GZ_BatBit_Scrap2.et",
		"{6B31EDFF5A3A5718}Prefabs/Animals/Bats/Bits/GZ_BatBit_Scrap3.et",
		"{6B316B56D3809CD7}Prefabs/Animals/Bats/Bits/GZ_BatBit_Bone1.et",
		"{6B316BC10B37808B}Prefabs/Animals/Bats/Bits/GZ_BatBit_Bone2.et"
	};
	protected static const ref array<ResourceName> SPLASHES = {
		"{F11E9EF96AC392A7}Assets/Decals/Blood/Data/BloodStain_Large_01.emat",
		"{AFF6B7BAD54E1CA8}Assets/Decals/Blood/Data/BloodStain_Large_02.emat",
		"{83424B3A2650AC1F}Assets/Decals/Blood/Data/BloodStain_Wall_01.emat"
	};
	protected static const ref array<ResourceName> DROPS = {
		"{D49861D036BAD131}Assets/Decals/Blood/Data/BloodStain_Small_01.emat"
	};
	//! From GRAD Birds. Without that addon there is no blood, everything else works
	protected static const ResourceName BLOOD = "{6B2F714AEBE494CF}Particles/Animals/Feathers/GZ_Blood_Hit.ptc";

	ref array<ref GZ_BatBody> m_aBodies = {};
	ref array<ref GZ_BatBody> m_aBits = {};
	protected ref array<ref GZ_BatBit> m_aWaiting = {};
	protected ref array<Decal> m_aStains = {};
	protected static ref array<ref Resource> s_aLoaded;	// kept, else the first stain is a black square for a moment
	protected BaseWorld m_World;
	protected ref TraceParam m_Trace = new TraceParam();

	//------------------------------------------------------------------------------------------------
	void GZ_BatHits(BaseWorld world)
	{
		m_World = world;
		if (!s_aLoaded)
		{
			s_aLoaded = {};
			foreach (ResourceName splash : SPLASHES)
			{
				s_aLoaded.Insert(Resource.Load(splash));
			}
			foreach (ResourceName part : MYOTIS)
			{
				s_aLoaded.Insert(Resource.Load(part));
			}
			foreach (ResourceName small : SMALL)
			{
				s_aLoaded.Insert(Resource.Load(small));
			}
			foreach (ResourceName drop : DROPS)
			{
				s_aLoaded.Insert(Resource.Load(drop));
			}
		}
		m_Trace.Flags = TraceFlags.ENTS | TraceFlags.WORLD;
		m_Trace.LayerMask = EPhysicsLayerDefs.Projectile;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsRock(IEntity e, vector start = "0 0 0", vector dir = "0 0 0")
	{
		return !ChimeraCharacter.Cast(e) && !e.FindComponent(ProjectileMoveComponent);
	}

	//------------------------------------------------------------------------------------------------
	//! \param axis  length 1
	protected static vector Turn(vector v, vector axis, float angle)
	{
		float c = Math.Cos(angle);
		return v * c + (axis * v) * Math.Sin(angle) + axis * (vector.Dot(axis, v) * (1 - c));
	}

	//------------------------------------------------------------------------------------------------
	//! \return free part of the way, 0..1
	float Free(vector from, vector to)
	{
		m_Trace.Start = from;
		m_Trace.End = to;
		return m_World.TraceMove(m_Trace, IsRock);
	}

	//------------------------------------------------------------------------------------------------
	//! \param entity  a flying bat, belongs to this from now on
	//! \param flutter  s it still lives on the ground, 0 = dead
	void Fall(notnull IEntity entity, vector pos, vector vel, vector ahead, float flutter)
	{
		if (m_aBodies.Count() >= MOST)
		{
			if (m_aBodies[0].m_Bat.m_Entity)
				SCR_EntityHelper.DeleteEntityAndChildren(m_aBodies[0].m_Bat.m_Entity);
			m_aBodies.RemoveOrdered(0);
		}
		GZ_BatBody body = Make(entity, pos, vel, ahead, flutter);
		body.m_bStain = m_aBodies.Count() % 3 == 0;
		m_aBodies.Insert(body);
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_BatBody Make(notnull IEntity entity, vector pos, vector vel, vector ahead, float flutter)
	{
		GZ_BatBody body = new GZ_BatBody();
		body.m_Bat = new GZ_BatFlyer();
		body.m_Bat.Take(entity);
		body.m_vPos = pos;
		body.m_vVel = vel;
		body.m_vAhead = ahead;
		body.m_vAxis = Vector(Math.RandomFloat(-1, 1), Math.RandomFloat(-0.4, 0.4), Math.RandomFloat(-1, 1));
		if (body.m_vAxis.LengthSq() < 0.05)
			body.m_vAxis = "1 0 0";
		body.m_vAxis.Normalize();
		body.m_fSpin = Math.RandomFloat(6, 16);
		body.m_fFlutter = flutter;
		body.m_fPhase = Math.RandomFloat01();
		body.m_fLimp = Math.RandomFloat01();
		body.m_fHigh = HIGH;
		GZ_BatGroup.Visible(entity, true);
		body.Pose();
		body.Place();
		return body;
	}

	//------------------------------------------------------------------------------------------------
	//! A bat is torn to pieces
	//! \param fly  its flying model, tells the kind
	//! \param force  m/s the pieces fly apart with
	//! \param big  wings and halves of the body
	//! \param small  flesh, skin, bones
	void Tear(ResourceName fly, vector pos, vector vel, float force, int big, int small)
	{
		array<ResourceName> parts = MYOTIS;
		if (fly.Contains("Horseshoe"))
			parts = HORSESHOE;
		else if (fly.Contains("Freetailed"))
			parts = FREETAILED;
		int first = Math.RandomInt(0, parts.Count());
		for (int i = 0; i < big + small && m_aWaiting.Count() < MOST_BITS + MOST_AT_ONCE; i++)
		{
			GZ_BatBit bit = new GZ_BatBit();
			if (i < big)
			{
				int part = (first + i) % parts.Count();
				bit.m_sPrefab = parts[part];
				bit.m_fMost = 2.2;				// a wing sails
				if (part > 1)
					bit.m_fMost = 9;
			}
			else
			{
				int part = Math.RandomInt(0, SMALL.Count());
				bit.m_sPrefab = SMALL[part];
				bit.m_fMost = 10;
				if (part > 3 && part < 7)
					bit.m_fMost = 1.6;
			}
			bit.m_vPos = pos;
			vector apart = Vector(Math.RandomFloat(-1, 1), Math.RandomFloat(-0.7, 1), Math.RandomFloat(-1, 1));
			bit.m_vVel = vel * Math.RandomFloat(0.5, 1.2) + apart * force;
			m_aWaiting.Insert(bit);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A hanging bat dies: it is built with the next frames, and not at all when so many lie there that nobody would miss it
	void Later(ResourceName fly, vector pos, vector vel, float flutter)
	{
		int whole = 0;
		foreach (GZ_BatBit other : m_aWaiting)
		{
			if (other.m_bWhole)
				whole++;
		}
		if (whole >= MOST_AT_ONCE)
			return;
		GZ_BatBit bit = new GZ_BatBit();
		bit.m_sPrefab = fly;
		bit.m_vPos = pos;
		bit.m_vVel = vel;
		bit.m_fFlutter = flutter;
		bit.m_bWhole = true;
		if (whole % 2 == 0)
			m_aWaiting.InsertAt(bit, Math.Min(whole * 2, m_aWaiting.Count()));
		else
			m_aWaiting.Insert(bit);
	}

	//------------------------------------------------------------------------------------------------
	protected void Build(notnull GZ_BatBit bit)
	{
		Resource resource = Resource.Load(bit.m_sPrefab);
		if (!resource || !resource.IsValid())
			return;
		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		params.Transform[3] = bit.m_vPos;
		IEntity entity = GetGame().SpawnEntityPrefabLocal(resource, m_World, params);
		if (!entity)
			return;
		if (bit.m_bWhole)
		{
			Fall(entity, bit.m_vPos, bit.m_vVel, "0 -1 0.2", bit.m_fFlutter);
			return;
		}
		if (m_aBits.Count() >= MOST_BITS)
		{
			if (m_aBits[0].m_Bat.m_Entity)
				SCR_EntityHelper.DeleteEntityAndChildren(m_aBits[0].m_Bat.m_Entity);
			m_aBits.RemoveOrdered(0);
		}
		GZ_BatBody body = Make(entity, bit.m_vPos, bit.m_vVel, "0 0 1", 0);
		body.m_fMost = bit.m_fMost;
		body.m_fSpin = Math.RandomFloat(9, 26);
		body.m_fHigh = 0.007;
		if (bit.m_fMost == 9)
			body.m_fHigh = 0.013;
		body.m_bStain = bit.m_fMost > 5 && Math.RandomFloat01() < 0.4;
		m_aBits.Insert(body);
	}

	//------------------------------------------------------------------------------------------------
	//! Blood on the rock behind a bat
	//! \param way  the blood flies this way
	//! \param size  m
	void Stain(vector pos, vector way, float reach, float size, bool splash)
	{
		m_Trace.Start = pos;
		m_Trace.End = pos + way.Normalized() * reach;
		float part = m_World.TraceMove(m_Trace, IsRock);
		World world = m_World;
		if (part >= 1 || !m_Trace.TraceEnt || !world)
			return;
		vector normal = m_Trace.TraceNorm;
		vector at = vector.Lerp(m_Trace.Start, m_Trace.End, part) + normal * 0.08;
		ResourceName material = DROPS.GetRandomElement();
		if (splash)
			material = SPLASHES.GetRandomElement();
		if (m_aStains.Count() >= MOST_STAINS)
		{
			if (m_aStains[0])
				world.RemoveDecal(m_aStains[0]);
			m_aStains.RemoveOrdered(0);
		}
		Decal made = world.CreateDecal(m_Trace.TraceEnt, at, -normal, 0, 0.18, Math.RandomFloat(0, 360), size, 1, material, STAIN_SEC, -1);
		if (made)
			m_aStains.Insert(made);
	}

	//------------------------------------------------------------------------------------------------
	void Frame(float dt)
	{
		if (dt <= 0)
			return;
		for (int n = 0; n < BITS_FRAME && !m_aWaiting.IsEmpty(); n++)
		{
			Build(m_aWaiting[0]);
			m_aWaiting.RemoveOrdered(0);
		}
		foreach (GZ_BatBody piece : m_aBits)
		{
			piece.m_fAge += dt;
			if (piece.m_iState == GZ_BatBody.FALLS && piece.m_Bat.m_Entity)
				Drop(piece, dt);
		}
		for (int i = m_aBodies.Count() - 1; i >= 0; i--)
		{
			GZ_BatBody body = m_aBodies[i];
			if (!body.m_Bat.m_Entity)
			{
				m_aBodies.RemoveOrdered(i);
				continue;
			}
			body.m_fAge += dt;
			if (body.m_iState == GZ_BatBody.FALLS)
				Drop(body, dt);
			else if (body.m_iState == GZ_BatBody.FLUTTERS)
				Flutter(body, dt);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Drop(notnull GZ_BatBody body, float dt)
	{
		// open wings brake: a dead bat falls with 6 m/s at most, one that still flutters with 3
		float most = 6;
		if (body.m_fFlutter > 0)
			most = 3;
		if (body.m_fMost > 0)
			most = body.m_fMost;
		float speed = body.m_vVel.Length();
		body.m_vVel = body.m_vVel - body.m_vVel * Math.Min(speed * 9.81 / (most * most) * dt, 0.9) - vector.Up * (9.81 * dt);
		vector next = body.m_vPos + body.m_vVel * dt;
		float part = Free(body.m_vPos, next);
		if (part < 1)
		{
			vector normal = m_Trace.TraceNorm;
			next = vector.Lerp(body.m_vPos, next, part) + normal * body.m_fHigh;
			if (normal[1] > 0.5)
			{
				body.m_vPos = next;
				Lands(body, normal);
				return;
			}
			// off the wall and down
			body.m_vVel = body.m_vVel - normal * (vector.Dot(body.m_vVel, normal) * 1.25);
			body.m_vVel = body.m_vVel * 0.5;
		}
		body.m_vPos = next;
		body.m_fPhase += dt * 13;
		float turn = body.m_fSpin * dt;
		body.m_vAhead = Turn(body.m_vAhead, body.m_vAxis, turn);
		body.m_vUp = Turn(body.m_vUp, body.m_vAxis, turn);
		body.Pose();
		body.Place();
		if (body.m_fAge > 15)
			body.m_iState = GZ_BatBody.LIES;
	}

	//------------------------------------------------------------------------------------------------
	protected void Lands(notnull GZ_BatBody body, vector normal)
	{
		// on the back or on the belly, as it came
		float side = 1;
		if (body.m_vUp[1] < 0 && body.m_fFlutter <= 0)
			side = -1;
		body.m_vUp = normal * side;
		body.m_vVel = vector.Zero;
		body.m_iState = GZ_BatBody.LIES;
		if (body.m_fFlutter > 0)
			body.m_iState = GZ_BatBody.FLUTTERS;
		body.Pose();
		body.Place();
		if (body.m_bStain)
			Stain(body.m_vPos + normal * 0.1, -normal, 0.3, Math.RandomFloat(0.12, 0.25), false);
	}

	//------------------------------------------------------------------------------------------------
	//! Struggles in short bursts that get weaker and rarer: rolls on its belly, pushes itself along a little, then lies still
	protected void Flutter(notnull GZ_BatBody body, float dt)
	{
		if (body.m_fWhole <= 0)
			body.m_fWhole = body.m_fFlutter;
		body.m_fFlutter -= dt;
		float life = Math.Clamp(body.m_fFlutter / body.m_fWhole, 0, 1);
		body.m_fHop -= dt;
		if (body.m_fHop < -0.35 - 0.7 * life)
			body.m_fHop = Math.RandomFloat(0.25, 0.7) + 1.6 * (1 - life);
		float want = 0;
		if (body.m_fHop <= 0 && body.m_fFlutter > 0)
			want = 0.35 + 0.65 * life;
		body.m_fPower = Math.Lerp(body.m_fPower, want, Math.Min(dt * 9, 1));
		if (body.m_fFlutter <= 0 && body.m_fPower < 0.02)
		{
			body.m_fPower = 0;
			body.m_iState = GZ_BatBody.LIES;
			body.Pose();
			body.Place();
			return;
		}
		if (body.m_fPower < 0.01)
			return;

		body.m_fPhase += dt * (2.5 + 3.5 * life);
		vector up = body.m_vUp;
		float way = 1;
		if (body.m_fSpin > 11)
			way = -1;
		body.m_vAhead = Turn(body.m_vAhead, up, dt * way * 1.3 * body.m_fPower);
		vector start = body.m_vPos + up * 0.05;
		vector to = start + body.m_vAhead * (0.09 * body.m_fPower * dt) - up * 0.15;
		float part = Free(start, to);
		if (part < 1 && m_Trace.TraceNorm[1] > 0.5)
		{
			body.m_vPos = vector.Lerp(start, to, part) + m_Trace.TraceNorm * body.m_fHigh;
			body.m_vUp = vector.Lerp(up, m_Trace.TraceNorm, Math.Min(dt * 6, 1)).Normalized();
		}
		body.Pose();
		body.Place();
	}

	//------------------------------------------------------------------------------------------------
	//! \param size  1 = a bat hit by a bullet
	void Blood(vector pos, vector way, float size)
	{
		ParticleEffectEntitySpawnParams params = new ParticleEffectEntitySpawnParams();
		params.TargetWorld = m_World;
		params.TransformMode = ETransformMode.WORLD;
		params.UseFrameEvent = true;
		if (way.LengthSq() < 0.0001)
			way = vector.Up;
		way.Normalize();
		vector side = Vector(way[1], -way[0], 0);
		if (side.LengthSq() < 0.05)
			side = "1 0 0";
		side.Normalize();
		Math3D.DirectionAndUpMatrix(side * way, way, params.Transform);
		params.Transform[3] = pos;
		ParticleEffectEntity made = ParticleEffectEntity.SpawnParticleEffect(BLOOD, params);
		if (made && made.GetParticles())
			made.GetParticles().MultParam(-1, EmitterParam.SIZE, 0.6 * size);
	}

	//------------------------------------------------------------------------------------------------
	static int MostBlood()
	{
		return MOST_BLOOD;
	}

	//------------------------------------------------------------------------------------------------
	void Clear()
	{
		foreach (GZ_BatBody body : m_aBodies)
		{
			if (body.m_Bat.m_Entity)
				SCR_EntityHelper.DeleteEntityAndChildren(body.m_Bat.m_Entity);
		}
		m_aBodies.Clear();
		foreach (GZ_BatBody bit : m_aBits)
		{
			if (bit.m_Bat.m_Entity)
				SCR_EntityHelper.DeleteEntityAndChildren(bit.m_Bat.m_Entity);
		}
		m_aBits.Clear();
		m_aWaiting.Clear();
		m_aStains.Clear();
	}
}
