//! Destroyed door leaves: spawns the free rigid-body copy of the leaf (DirtWall_01_Door_*_Fallen.et) where the door
//! stood, with a gentle push, and writes to the log what became of it, so a leaf that is "not there" can be told from
//! one that never spawned or fell through the ground. The base game's debris is deleted after 5-10 s.
[BaseContainerProps()]
class GZ_FallenDoorSpawnable : SCR_PrefabSpawnable
{
	[Attribute("0", UIWidgets.Auto, "Seconds the fallen leaf stays before it is removed (0 = never). The base game's debris goes after 5-10 s.")]
	protected float m_fLifetime;

	[Attribute("0", UIWidgets.CheckBox, "The prefabs are the pieces of one leaf (each keeps the leaf's own frame): they are all spawned where the door stood and thrown apart.")]
	protected bool m_bChunks;

	[Attribute("", UIWidgets.Auto, "Per piece (in the order of the prefabs): where its middle is in the leaf's frame, as 'x up thin'. The origin of a piece is its middle, because that is where the engine puts its centre of mass.")]
	protected ref array<string> m_PieceOffsets;

	protected static const float CHUNK_THROW_MIN = 1.5;		//!< m/s: away from the blast
	protected static const float CHUNK_THROW_MAX = 4.0;
	protected static const float CHUNK_SPREAD = 1.6;		//!< m/s: outwards from the middle of the leaf
	protected static const float CHUNK_SPIN = 4.0;			//!< rad/s about a random axis
	protected static const int SETTLE_FIRST_MS = 3000;		//!< when a piece that stands on its edge is first tipped over
	protected static const int SETTLE_NEXT_MS = 1500;
	protected static const int SETTLE_TRIES = 4;
	protected static const float SETTLE_NORMAL = 0.85;		//!< a piece lies when its thin axis points this far up or down

	[Attribute("0", UIWidgets.CheckBox, "The leaf (a static body) is tipped over by script instead of by the physics: the wide gate's leaves jammed against the frame when simulated.")]
	protected bool m_bScriptedFall;

	[Attribute("0", UIWidgets.CheckBox, "Log 25 debug position/velocity snapshots over 12 s after a leaf spawns")]
	protected bool m_bDebugReport;

	protected static const float KICK_MIN = 2.0;		//!< m/s of the leaf's mass, as an impulse near its top
	protected static const float KICK_MAX = 3.0;
	protected static const float KICK_HEIGHT = 1.7;		//!< m above the lower edge where the kick lands
	protected static const float CLEAR_OFFSET = 0.32;	//!< m: the leaf starts this far out from the frame, along the way it falls
	protected static const float START_TILT = 0.2;		//!< rad: and already leans that far, so gravity alone finishes the fall

	//------------------------------------------------------------------------------------------------
	override IEntity Spawn(IEntity owner, Physics parentPhysics, SCR_HitInfo hitInfo, bool snapToTerrain = false)
	{
		Print("GZ door: destroyed, spawning the fallen leaf");
		if (!hitInfo || !m_Prefabs || !owner)
		{
			Print("GZ door: no hit info or prefab, nothing spawned");
			return null;
		}

		for (int i = 0, count = m_Prefabs.Count(); i < count; i++)
		{
			Resource resource = Resource.Load(m_Prefabs[i]);
			if (!resource || !resource.IsValid())
			{
				Print("GZ door: cannot load " + m_Prefabs[i], LogLevel.ERROR);
				continue;
			}

			vector mat[4];
			GetSpawnTransform(owner, mat);

			// The leaf's box collider reaches a few cm into the frame posts on both sides: spawned in place it is
			// pushed out of one post into the other and stays wedged upright, whatever velocity it gets. So it starts
			// clear of the posts, on the side the blast pushes it to, already leaning that way.
			vector d = mat[2];
			float side = vector.Dot(hitInfo.m_HitDirection, d);
			if (Math.AbsFloat(side) < 0.1)
				side = Math.RandomFloat(-1, 1);
			float sgn = 1;
			if (side < 0)
			{
				d = -d;
				sgn = -1;
			}

			d[1] = 0;
			d.Normalize();
			if (m_bChunks)
			{
				SpawnChunk(resource, owner, mat, d, parentPhysics, i);
				continue;
			}

			if (m_bScriptedFall)
			{
				EntitySpawnParams still = new EntitySpawnParams();
				still.TransformMode = ETransformMode.WORLD;
				still.Transform[0] = mat[0];
				still.Transform[1] = mat[1];
				still.Transform[2] = mat[2];
				still.Transform[3] = mat[3];
				IEntity standing = GetGame().SpawnEntityPrefab(resource, owner.GetWorld(), still);
				if (!standing)
				{
					Print("GZ door: the fallen leaf could not be spawned", LogLevel.ERROR);
					continue;
				}

				GZ_FallenDoorFall.Start(standing, mat, d, sgn);
				Print(string.Format("GZ door: scripted fall of the leaf at %1 towards %2", standing.GetOrigin(), d));
				continue;
			}

			vector up = mat[1];
			float c = Math.Cos(START_TILT);
			float sn = Math.Sin(START_TILT);
			vector newUp = up * c + d * sn;							// the top leans along d
			vector newNormal = mat[2] * c - up * (sgn * sn);		// the normal turns with it: still a pure rotation about the width axis
			mat[1] = newUp;
			mat[2] = newNormal;
			mat[3] = mat[3] + d * CLEAR_OFFSET + up * 0.03;

			EntitySpawnParams params = new EntitySpawnParams();
			params.TransformMode = ETransformMode.WORLD;
			params.Transform[0] = mat[0];
			params.Transform[1] = mat[1];
			params.Transform[2] = mat[2];
			params.Transform[3] = mat[3];
			IEntity leaf = GetGame().SpawnEntityPrefab(resource, owner.GetWorld(), params);
			if (!leaf)
			{
				Print("GZ door: the fallen leaf could not be spawned", LogLevel.ERROR);
				continue;
			}

			Physics body = leaf.GetPhysics();
			string state = "no physics";
			if (body)
			{
				state = string.Format("dynamic %1, mass %2", body.IsDynamic(), body.GetMass());
				if (body.IsDynamic())
				{
					// The kick is an impulse at the upper part of the leaf, away from the blast: the engine works out the
					// rotation itself (no angular-velocity sign to get wrong), and the leaf is thrown over, not just leaned.
					float kick = Math.RandomFloat(KICK_MIN, KICK_MAX);
					float tip = kick;
					if (parentPhysics)
						body.SetVelocity(parentPhysics.GetVelocity());

					// The leaf's origin is on its hinge edge: a push there would spin the leaf round that edge like a
					// swinging door (the wide gate leaves did, and jammed against the posts). The push lands over the
					// middle of the leaf's width instead, so it only tips it.
					vector mins, maxs;
					leaf.GetWorldBounds(mins, maxs);
					vector middle = (mins + maxs) * 0.5;
					vector at = Vector(middle[0], leaf.GetOrigin()[1] + KICK_HEIGHT, middle[2]);
					body.ApplyImpulseAt(at, d * (body.GetMass() * kick));
					state = state + string.Format(", kicked towards %1 at %2 m/s", d, tip);
				}
			}

			Print(string.Format("GZ door: spawned at %1, %2", leaf.GetOrigin(), state));
			if (m_bDebugReport)
			{
				for (int k = 1; k <= 24; k++)
					GetGame().GetCallqueue().CallLater(Report, k * 250, false, leaf, string.Format("%1 ms", k * 250));
				GetGame().GetCallqueue().CallLater(Report, 12000, false, leaf, "12000 ms");
			}
			if (m_fLifetime > 0)
				GetGame().GetCallqueue().CallLater(RemoveLeaf, m_fLifetime * 1000, false, leaf);
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	//! One piece of the broken leaf: spawned in the leaf's own frame (so the pieces together are the whole leaf), thrown
	//! away from the blast and outwards from the middle of the leaf, with a random spin (its sign does not matter).
	protected void SpawnChunk(Resource resource, IEntity owner, vector mat[4], vector away, Physics parentPhysics, int index)
	{
		vector offset = vector.Zero;
		if (m_PieceOffsets && index < m_PieceOffsets.Count())
			offset = m_PieceOffsets[index].ToVector();

		vector at = mat[3] + mat[0] * offset[0] + mat[1] * offset[1] + mat[2] * offset[2];
		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		params.Transform[0] = mat[0];
		params.Transform[1] = mat[1];
		params.Transform[2] = mat[2];
		params.Transform[3] = at;
		IEntity piece = GetGame().SpawnEntityPrefab(resource, owner.GetWorld(), params);
		if (!piece)
		{
			Print("GZ door: a piece of the leaf could not be spawned", LogLevel.ERROR);
			return;
		}

		Physics body = piece.GetPhysics();
		if (body && body.IsDynamic())
		{
			vector mins, maxs;
			piece.GetWorldBounds(mins, maxs);
			vector middle = (mins + maxs) * 0.5;
			vector centre = mat[3] + mat[0] * 0.7 + mat[1] * 1.25;		// about the middle of the standing leaf
			vector outward = middle - centre;
			outward.Normalize();
			vector velocity = away * Math.RandomFloat(CHUNK_THROW_MIN, CHUNK_THROW_MAX) + outward * CHUNK_SPREAD;
			velocity[1] = velocity[1] + Math.RandomFloat(0.3, 1.5);
			if (parentPhysics)
				velocity += parentPhysics.GetVelocity();

			body.SetVelocity(velocity);
			vector axis = Vector(Math.RandomFloat(-1, 1), Math.RandomFloat(-1, 1), Math.RandomFloat(-1, 1));
			axis.Normalize();
			body.SetAngularVelocity(axis * Math.RandomFloat(0.4, 1.0) * CHUNK_SPIN);
		}

		string collider = "no physics";
		if (body)
		{
			// what the physics body is made of: the geometry's own bounds (at scale 1, in the piece's frame) next to the
			// bounds of the visible mesh, to tell a collider that does not match the model from a plain physics problem
			vector vmin, vmax;
			piece.GetBounds(vmin, vmax);
			collider = string.Format("mass %1, centre of mass %2, mesh bounds %3 .. %4", body.GetMass(), body.GetCenterOfMass(), vmin, vmax);
			for (int g = 0, geoms = body.GetNumGeoms(); g < geoms; g++)
			{
				vector gmin, gmax;
				body.GetGeomDirectBounds(g, gmin, gmax);
				collider = collider + string.Format(", geom %1 bounds %2 .. %3 at %4", g, gmin, gmax, body.GetGeomPosition(g));
			}
		}

		Print(string.Format("GZ door: piece at %1, %2", piece.GetOrigin(), collider));
		GetGame().GetCallqueue().CallLater(Settle, SETTLE_FIRST_MS, false, piece, 1);
		if (m_fLifetime > 0)
			GetGame().GetCallqueue().CallLater(RemoveLeaf, m_fLifetime * 1000, false, piece);
	}

	//------------------------------------------------------------------------------------------------
	//! A thin piece that has come to rest on its edge is tipped over: a push at its top, across its thin side.
	static void Settle(IEntity piece, int attempt)
	{
		if (GZ_Play.Gone() || !piece || piece.IsDeleted() || !piece.GetWorld())
			return;

		Physics body = piece.GetPhysics();
		if (!body || !body.IsDynamic())
			return;

		vector pose[4];
		piece.GetTransform(pose);
		float lying = Math.AbsFloat(pose[2][1]);
		if (lying >= SETTLE_NORMAL)
		{
			Print(string.Format("GZ door: piece at %1 lies (thin axis %2 up)", piece.GetOrigin(), lying));
			return;
		}

		vector across = pose[2];
		across[1] = 0;
		if (across.Length() < 0.1)
			across = Vector(Math.RandomFloat(-1, 1), 0, Math.RandomFloat(-1, 1));

		across.Normalize();
		if (Math.RandomFloat(-1, 1) < 0)
			across = -across;

		vector mins, maxs;
		piece.GetWorldBounds(mins, maxs);
		vector top = Vector((mins[0] + maxs[0]) * 0.5, maxs[1], (mins[2] + maxs[2]) * 0.5);
		body.ApplyImpulseAt(top, across * (body.GetMass() * Math.RandomFloat(0.8, 1.4)));
		Print(string.Format("GZ door: piece at %1 stands on its edge (thin axis %2 up), tipped over, try %3", piece.GetOrigin(), lying, attempt));
		if (attempt < SETTLE_TRIES)
			GetGame().GetCallqueue().CallLater(Settle, SETTLE_NEXT_MS, false, piece, attempt + 1);
	}

	//------------------------------------------------------------------------------------------------
	static void RemoveLeaf(IEntity leaf)
	{
		if (GZ_Play.Gone() || !leaf || leaf.IsDeleted() || !leaf.GetWorld())
			return;

		Print("GZ door: the fallen leaf is removed");
		RplComponent.DeleteRplEntity(leaf, false);
	}

	//------------------------------------------------------------------------------------------------
	static void Report(IEntity leaf, string when)
	{
		if (GZ_Play.Gone() || !leaf || leaf.IsDeleted() || !leaf.GetWorld())
		{
			Print("GZ door: after " + when + " the fallen leaf no longer exists");
			return;
		}

		float ground = leaf.GetWorld().GetSurfaceY(leaf.GetOrigin()[0], leaf.GetOrigin()[2]);
		Physics body = leaf.GetPhysics();
		string speed = "no physics";
		if (body)
			speed = string.Format("speed %1 m/s", body.GetVelocity().Length());

		vector pose[4];
		leaf.GetTransform(pose);
		string spin = "";
		if (body)
			spin = string.Format(", spin %1", body.GetAngularVelocity());
		Print(string.Format("GZ door: %1 at %2 (ground %3 m), %4%5, up-axis %6, normal %7", when, leaf.GetOrigin(), ground, speed, spin, pose[1], pose[2]));
	}
}


//! The scripted fall of a leaf: one hinge gives way a moment before the other, so it tips about an axis that is a few
//! degrees off the leaf's width (it ends skewed, not squared to the frame), falls like a plank (accelerating), hits the
//! ground, hops twice and lies on the slope of the ground. Each leaf draws its own delay, speed, skew and slide. It
//! ends as a static body: nothing in the physics can wedge it.
class GZ_FallenDoorFall
{
	protected static ref array<ref GZ_FallenDoorFall> s_Active = {};

	protected static const int STEP_MS = 25;
	protected static const float HEIGHT = 2.40;			//!< m: the leaf's height, for the ground check where it ends
	protected static const float WIDTH = 1.66;
	protected static const float CLEARANCE = 0.10;		//!< m: the leaf's thickness above the ground it lies on
	protected static const float HOP_TIME = 0.30;		//!< s: one hop after the impact
	protected static const float HOP_COUNT = 2.4;		//!< hops (the last one is cut short)
	protected static const float HOP_ANGLE = 0.13;		//!< rad: how far the free end jumps up on the first hop

	protected IEntity m_Leaf;
	protected vector m_Base[4];
	protected vector m_Axis;				//!< the horizontal axis the leaf turns about
	protected float m_Turn;					//!< +1 or -1: the turning direction that takes the top along the fall direction
	protected vector m_Dir;
	protected float m_ThetaEnd;				//!< rad: how far it turns until it lies (90 degrees minus the slope of the ground)
	protected float m_EndY;
	protected float m_Push;					//!< m the lower edge slides out from the frame
	protected float m_Delay;				//!< s the leaf hangs before it lets go
	protected float m_Duration;				//!< s from letting go to the impact
	protected int m_Start;

	//------------------------------------------------------------------------------------------------
	static void ForgetWorld()
	{
		if (!s_Active)
			return;

		ArmaReforgerScripted game = GetGame();
		if (game && game.GetCallqueue())
		{
			foreach (GZ_FallenDoorFall fall : s_Active)
			{
				if (fall)
					game.GetCallqueue().Remove(fall.Step);
			}
		}

		s_Active.Clear();
	}

	//------------------------------------------------------------------------------------------------
	protected static vector Cross(vector a, vector b)
	{
		return Vector(a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]);
	}

	//------------------------------------------------------------------------------------------------
	static void Start(IEntity leaf, vector base[4], vector dir, float sign)
	{
		GZ_FallenDoorFall fall = new GZ_FallenDoorFall();
		fall.m_Leaf = leaf;
		for (int i = 0; i < 4; i++)
			fall.m_Base[i] = base[i];

		fall.m_Dir = dir;
		fall.m_Delay = Math.RandomFloat(0, 0.14);
		fall.m_Duration = Math.RandomFloat(0.70, 1.00);
		fall.m_Push = Math.RandomFloat(0.30, 0.60);

		// the axis: the leaf's width turned a few degrees about the vertical
		float skew = Math.RandomFloat(0.04, 0.12);
		if (Math.RandomFloat(-1, 1) < 0)
			skew = -skew;

		vector up = base[1];
		vector axis = base[0] * Math.Cos(skew) + Cross(up, base[0]) * Math.Sin(skew);
		axis[1] = 0;
		axis.Normalize();
		fall.m_Axis = axis;
		fall.m_Turn = 1;
		if (vector.Dot(Cross(axis, up), dir) < 0)
			fall.m_Turn = -1;

		// where it ends: on the slope of the ground under it
		vector end = base[3] + dir * fall.m_Push;
		float near = -1000;
		for (int a = 0; a <= 2; a++)
		{
			vector atNear = end + base[0] * (WIDTH * 0.5 * a) + dir * 0.1;
			near = Math.Max(near, leaf.GetWorld().GetSurfaceY(atNear[0], atNear[2]));
		}

		vector atFar = end + base[0] * (WIDTH * 0.5) + dir * HEIGHT;
		float far = leaf.GetWorld().GetSurfaceY(atFar[0], atFar[2]);
		float pitch = Math.Clamp(Math.Atan2(far - near, HEIGHT), -0.3, 0.3);
		fall.m_ThetaEnd = Math.PI_HALF - pitch;
		fall.m_EndY = near + CLEARANCE;
		fall.m_Start = System.GetTickCount();
		s_Active.Insert(fall);
		GetGame().GetCallqueue().CallLater(fall.Step, STEP_MS, false);
	}

	//------------------------------------------------------------------------------------------------
	protected vector Turn(vector v, float c, float sn)
	{
		return v * c + Cross(m_Axis, v) * sn + m_Axis * (vector.Dot(m_Axis, v) * (1 - c));
	}

	//------------------------------------------------------------------------------------------------
	void Step()
	{
		if (GZ_Play.Gone() || !m_Leaf || m_Leaf.IsDeleted() || !m_Leaf.GetWorld())
		{
			s_Active.RemoveItem(this);
			return;
		}

		float time = (System.GetTickCount() - m_Start) / 1000 - m_Delay;
		float fallen = Math.Clamp(time / m_Duration, 0, 1);
		float e = fallen * fallen;								// falls the faster the further it has gone
		float theta = e * m_ThetaEnd;
		float hopTime = time - m_Duration;
		bool done = hopTime > HOP_TIME * HOP_COUNT;
		if (hopTime > 0 && !done)
		{
			// the hops: the free end jumps up and comes down again, each hop lower
			float hop = Math.AbsFloat(Math.Sin(Math.PI * hopTime / HOP_TIME));
			theta = m_ThetaEnd - HOP_ANGLE * Math.Pow(0.03, hopTime) * hop;
		}

		float c = Math.Cos(theta * m_Turn);
		float sn = Math.Sin(theta * m_Turn);
		vector pose[4];
		pose[0] = Turn(m_Base[0], c, sn);
		pose[1] = Turn(m_Base[1], c, sn);
		pose[2] = Turn(m_Base[2], c, sn);
		vector at = m_Base[3] + m_Dir * (m_Push * e);
		at[1] = m_Base[3][1] + (m_EndY - m_Base[3][1]) * e;
		pose[3] = at;
		m_Leaf.SetTransform(pose);
		m_Leaf.Update();

		if (!done)
		{
			GetGame().GetCallqueue().CallLater(Step, STEP_MS, false);
			return;
		}

		Print(string.Format("GZ door: the leaf lies at %1, ground %2 m, turned %3 rad", at, m_Leaf.GetWorld().GetSurfaceY(at[0], at[2]), m_ThetaEnd));
		s_Active.RemoveItem(this);
	}
}
